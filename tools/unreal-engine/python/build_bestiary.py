"""Build the bestiary: Kanel's in-game photo (#2347) and the web's cards and sight rules for every ported animal (#2666).

SG_LundenBestiary holds a profile's collection (SeenIds, web card ids) and Kanel's photo. BPC_LundenBestiary looks for
the placed animals of its watch list (actor tags from the animal ports, card ids and aim heights from the export) as
src/bestiaryworld.js BestiaryObserver does: every observeSeconds, near, in frame and not occluded, at most
occlusionChecks sight traces a tick. WBP_LundenBestiary shows a card per watched variant, Sedd or Oupptäckt.

#2667: Hittad. src/bestiarystore.js record(id, action): an ordinary play action (discoverCreature from the animal's own
interaction) makes the card seen and found and counts the action. ObserveActs reads the real interactions' own counters
(the paddock ponies' and the indoor cat's Pets, which only the local player's E raises) and records each new pat once
in the profile's FoundIds and ActionKeys/ActionCounts.

#2668: the encounter-photo album. src/bestiarystore.js keeps at most maxPhotos photos per card, newest first, and a new
one drops the oldest; src/bestiaryphotos.js BestiaryPhotoQueue asks for a photo on a card's first sighting and on every
play action (at most one per card per perEntrySeconds, one in all per globalSeconds, queue of `queue`), and takes it only
if the animal is still in sight. Each photo is its own SaveGame slot (LundenBestiaryPhoto-<profile>-<serial>, the
#2347 BMP encoding in SG_LundenBestiary.PhotoBytes); the book lists PhotoIds/PhotoSlots/PhotoTimes and each card's first
meeting (FirstIds/FirstTimes). #2347's single Kanel photo in the book is moved into the album on Restore.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bestiary_store as store
import player_parts as pp
from hand_place import join  # #3183
from bestiary_photo import begin, encode_batch
import menu_dialog
import menu_look
from bestiary_ui import ART, WIDGET, build_widget
from build_drawings import ensure_asset, save

ROOT = "/Game/Lunden/Bestiary"
SAVE = ROOT + "/SG_LundenBestiary"
CAPTURE = ROOT + "/BP_LundenBestiaryCamera"
COMPONENT = ROOT + "/BPC_LundenBestiary"
ME = pp.class_path(COMPONENT) + ":"
PROJECT = Path(__file__).resolve().parents[3] / "unreal/Lunden"
SPEC_TAG = "Lunden.BestiarySpec"
SYS = "KismetSystemLibrary:"
METHODS = ("WatchActors", "Restore", "Resolve", "MarkSeen", "AddAction", "Record", "RecordBest", "Track", "CountPets", "ObserveActs", "InDrawRange", "Visible", "VisibleCat", "ClearPhotoWork", "FinishPhoto", "EncodePhoto", "TakePhoto",
           "ObservePhoto", "ObserveAll", "Observe",
           # #2668 (VisibleCat and ObservePhoto above are #2347's Kanel-only photo, removed by it)
           "SaveBook", "Meet", "StorePhoto", "MigratePhoto", "SinceLast", "RequestPhoto", "RememberShot", "Locate",
           "ObservePhotos")
ARRAY = "KismetArrayLibrary:"
SIGHT_PASSES = 4  # see-through hits passed per sight line (Unreal only: the web filters its list of meshes first)
RIVER_MATERIALS = "/Game/Lunden/Generated/RiverMaterials/"  # material-map.json graph "river" (Höje å)
RESOLVE_SECONDS = 2.0  # how often streamed-in animal actors are picked up (Unreal only; the web reads its live lists)
RESOLVE_REFRESH_SECONDS = 30.0  # #3364: every watched tag is looked up again at least this often (*guess*, Unreal only)
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
AVATAR = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
LOOK = "/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C"
PONY = pp.class_path("/Game/Lunden/Paddock/BP_LundenPaddockPony")  # paddock_ponies.py: Pets, DiscoveryId (#2659)
DUCK = pp.class_path("/Game/Lunden/Outdoor/BP_LundenRiverDuck")  # river_ducks.py: Feeds, DiscoveryId (#2939)
WANDS = pp.class_path("/Game/Lunden/Nerf/BP_LundenNerf")  # wand_magic.py: FlyActors and successful Magics
INDOOR_CAT = pp.class_path("/Game/Lunden/Cats/BP_LundenIndoorCat")  # build_indoor_cats.py: Pets, Figure, FigureActors (#2656)
OUTDOOR_CAT = pp.class_path("/Game/Lunden/Generated/OutdoorCats/BP_LundenOutdoorCat")  # build_outdoor_cats.py: Fed, DiscoveryId (#3097)
SANTA_TAG, SANTA_PARTS, OLOF_TAG = "santa:l1007", "santa:part", "car:olof"  # #3183: build_santa.py, build_olof.py
PINGPING_TAG = "furn_pingping"  # #3383: the export's carry item (export-home-things.js)
KEY_SEPARATOR = "|"  # ActionKeys rows are "<card id>|<action>" (the web keeps row.actions[action] per card)


def new_blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return ensure_asset(path, u.Blueprint, factory)


def create_save():
    bp = new_blueprint(SAVE, u.SaveGame)
    pp.variables(bp, {"SeenEntry": pp.STRING, "PhotoBytes": store.BYTES, "SeenIds": pp.array(pp.STRING),
                      # #2667: found cards and the counted actions (src/bestiarystore.js row.found, row.actions)
                      "FoundIds": pp.array(pp.STRING), "ActionKeys": pp.array(pp.STRING), "ActionCounts": pp.array(pp.INT),
                      # #2668: the album (each photo its own slot; this class with PhotoBytes and SeenEntry = card id)
                      # and each card's first meeting (src/bestiarystore.js row.photos, row.firstSeen)
                      "PhotoIds": pp.array(pp.STRING), "PhotoSlots": pp.array(pp.STRING), "PhotoTimes": pp.array(store.DATE),
                      "PhotoSerial": pp.INT, "FirstIds": pp.array(pp.STRING), "FirstTimes": pp.array(store.DATE),
                      # #2355: each card's longest catch in cm (src/bestiarystore.js row.best.cm)
                      "BestIds": pp.array(pp.STRING), "BestCm": pp.array(pp.INT)})
    pp.BP.set_blueprint_variable_instance_editable(bp, "PhotoBytes", True)
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def create_camera():
    bp = new_blueprint(CAPTURE, u.Actor)
    subobjects = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    handles = subobjects.k2_gather_subobject_data_for_blueprint(bp)
    by_name = {str(lib.get_variable_name(subobjects.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = by_name.get("Lens")
    if handle is None:
        handle, reason = subobjects.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=by_name.get("DefaultSceneRoot", handles[0]), new_class=u.SceneCaptureComponent2D,
            blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not subobjects.rename_subobject(handle, u.Text("Lens")):
            raise RuntimeError(f"Could not add the bestiary camera lens: {reason}")
    lens = lib.get_object(subobjects.k2_find_subobject_data_from_handle(handle))
    # #3303: the game's ambient light, window daylight, weather and tone mapping are post-process materials on the sky's
    # Weather volume (build_window_light.py, neutral_tonemap.py; the sky light is 0 and there is no Lumen). Unreal applies a
    # post-process material only to a view with a view state (UMaterialInterface::OverrideBlendableSettings), and a capture
    # taken once keeps one only with bAlwaysPersistRenderingState. Without it the photo had the sun alone: black shadows,
    # and a cat resting in the shade came out black. The same rule as the mirror and render_view (#2904, #2396).
    for key, value in {"capture_every_frame": False, "capture_on_movement": False,
                       "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                       "always_persist_rendering_state": True,
                       "use_custom_projection_matrix": True}.items():
        lens.set_editor_property(key, value)
    pp.compiled(bp)
    save(bp)


def controller(g):
    return g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())


def restore(bp, save_class, spec):
    g, _ = pp.function(bp, "Restore")
    pc = controller(g)
    g.branch(g.pure("Controller:IsLocalController", pc))
    profile, valid = store.active_profile(g)
    g.branch(valid)
    g.set("Profile", profile)
    fresh = g.pure(store.GAME + "CreateSaveGameObject", SaveGameClass=save_class.get_path_name())
    g.set("Book", g.cast(fresh, ["CastToSaveGame"], u.SaveGame.static_class(), save_class))
    g.run(SYS + "K2_SetTimer", FunctionName="Observe", Time=spec["observeSeconds"], bLooping=True)
    g.run(SYS + "K2_SetTimer", FunctionName="Resolve", Time=RESOLVE_SECONDS, bLooping=True)
    present = g.pure(store.GAME + "DoesSaveGameExist", SlotName=store.slot(g, profile), UserIndex=0)
    g.branch(present)
    saved = store.load(g, profile, save_class)
    g.set("Book", saved)
    kanel = spec["entry"]["id"]
    ids = g.get("SeenIds", save_class.get_path_name(), saved)
    legacy = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("SeenEntry", save_class.get_path_name(), saved), B=kanel)
    seen = g.op("BooleanOR", A=legacy, B=g.pure(ARRAY + "Array_Contains", TargetArray=ids, ItemToFind=kanel))
    g.set("Seen", seen)
    g.run(ME + "MigratePhoto")
    # #2347's book kept Kanel only in SeenEntry: carry it into the collection.
    g.branch(legacy)
    g.run(ARRAY + "Array_AddUnique", TargetArray=g.get("SeenIds", save_class.get_path_name(), g.get("Book")), NewItem=kanel)


def watch_actors(bp):
    """The spell's pool shares a level tag with unrelated effects. Its controller owns the exact butterfly actors."""
    g, p = pp.function(bp, "WatchActors", [("Tag", pp.NAME)], [("Targets", pp.array(ACTOR))])
    if u.load_class(None, WANDS):
        ordinary = g.fork(g.branch(g.op("EqualEqual_NameName", A=p["Tag"], B="bestiary:wand-butterflies")), 600)
        caster = g.pure(store.GAME + "GetActorOfClass", ActorClass=WANDS)
        g.branch(g.pure(SYS + "IsValid", Object=caster))
        typed = g.cast(caster, ["CastToActor"], u.Actor.static_class(), u.load_class(None, WANDS))
        g.ret(Targets=g.get("FlyActors", WANDS, typed))
        g = ordinary
    g.ret(Targets=pp.out(g.node_of(store.GAME + "GetAllActorsWithTag", Tag=p["Tag"]), "OutActors"))


def resolve(bp, save_class, per_call, always):
    """The placed actors of the animals not yet in the book (#2666). Streaming adds actors, so it runs on a timer.
    #3364: every GetAllActorsWithTag walks the whole world, and one per watched tag every RESOLVE_SECONDS was about 80 ms
    of one PIE frame. The candidates are kept per tag (ActorTags: the WatchTags index of each), and a tag is looked up again
    only while it is due (not Known): at the start, when one of its actors is gone, while it found none, `per_call` tags
    in turn (so each is fresh within RESOLVE_REFRESH_SECONDS) and the wand's butterflies (`always`, a cheap lookup)."""
    owner = save_class.get_path_name()
    seen = lambda h, entry: h.pure(ARRAY + "Array_Contains", TargetArray=h.get("SeenIds", owner, h.get("Book")),  # noqa: E731
                                   ItemToFind=entry)
    lists = ("Actors", "ActorIds", "ActorAims", "ActorTags")

    def known(h, index, value):  # (Known = not due, so the tags Array_Resize adds start due)
        h.run(ARRAY + "Array_Set", TargetArray=h.get("Known"), Index=index, Item=value, bSizeToFit=True)

    is_due = lambda h, index: h.op("Not_PreBool", A=h.item(h.get("Known"), index))  # noqa: E731

    g, _ = pp.function(bp, "Resolve")
    g.run(ARRAY + "Array_Resize", TargetArray=g.get("Known"), Size=g.pure(ARRAY + "Array_Length", TargetArray=g.get("WatchTags")))
    lost = g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    f = g.fork(lost, 300)  # (no book: no candidates, and every tag due again for the next book)
    for array in lists + ("Known",):
        f.run(ARRAY + "Array_Clear", TargetArray=f.get(array))
    # 1. a tag whose actor is gone is due
    actor, index, done = g.loop(g.get("Actors"))
    g.branch(g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=actor)))
    known(g, g.item(g.get("ActorTags"), index), False)
    # 2. per_call tags in turn, and the wand's
    g = g.fork(done, 600)
    count = lambda h: h.pure(ARRAY + "Array_Length", TargetArray=h.get("WatchTags"))  # noqa: E731
    step, turned = g.count(0, per_call - 1)
    known(g, g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("ResolveCursor"), B=step), B=count(g)), False)
    g = g.fork(turned, 900)
    g.set("ResolveCursor", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("ResolveCursor"), B=per_call), B=count(g)))
    if always >= 0:
        known(g, always, False)
    # 3. drop the kept actors that are gone, seen or due (from the end, so the indices below stay put)
    g.set("Left", g.pure(ARRAY + "Array_Length", TargetArray=g.get("Actors")))
    step, kept = g.count(0, g.op("Subtract_IntInt", A=g.get("Left"), B=1))
    at = g.op("Subtract_IntInt", A=g.op("Subtract_IntInt", A=g.get("Left"), B=1), B=step)
    gone = g.op("Not_PreBool", A=g.pure(SYS + "IsValid", Object=g.item(g.get("Actors"), at)))
    stale = is_due(g, g.item(g.get("ActorTags"), at))
    g.branch(g.op("BooleanOR", A=g.op("BooleanOR", A=gone, B=stale), B=seen(g, g.item(g.get("ActorIds"), at))))
    known(g, g.item(g.get("ActorTags"), at), False)  # (a seen card's tag too: another profile looks it up at once)
    for array in lists:
        g.run(ARRAY + "Array_Remove", TargetArray=g.get(array), IndexToRemove=at)
    # 4. look up the due tags of the animals not yet seen
    g = g.fork(kept, 1200)
    tag, index, _ = g.loop(g.get("WatchTags"))
    g.branch(is_due(g, index))  # (a seen card's tag stays due)
    entry = g.item(g.get("WatchIds"), index)
    g.branch(g.op("Not_PreBool", A=seen(g, entry)))
    found = pp.out(g.node_of(ME + "WatchActors", Tag=tag), "Targets")
    g.set("Found", found)
    known(g, index, g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Found")), B=0))
    actor, _, _ = g.loop(g.get("Found"))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Actors"), NewItem=actor)
    g.run(ARRAY + "Array_Add", TargetArray=g.get("ActorIds"), NewItem=g.item(g.get("WatchIds"), index))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("ActorAims"), NewItem=g.item(g.get("WatchAims"), index))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("ActorTags"), NewItem=index)


def mark_seen(bp, save_class, kanel):
    g, p = pp.function(bp, "MarkSeen", [("Id", pp.STRING)])
    book = g.get("Book")
    g.branch(g.pure(SYS + "IsValid", Object=book))
    ids = g.get("SeenIds", save_class.get_path_name(), book)
    g.branch(g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=ids, ItemToFind=p["Id"])))
    g.run(ARRAY + "Array_Add", TargetArray=ids, NewItem=p["Id"])
    g.run(ME + "Meet", Id=p["Id"])
    g.run(ME + "SaveBook")
    g.run(ME + "RequestPhoto", Id=p["Id"])  # src/main.js onRecord: a first sighting asks for a photo
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Id"], B=kanel))
    g.set("Seen", True)


def record(bp, save_class):
    """Record(Id, Action, Times): src/bestiarystore.js record(id, action) for an action: the card is seen and found, and
    the action counts Times more. Saved at once, like a new sighting."""
    owner = save_class.get_path_name()
    g, p = pp.function(bp, "AddAction", [("Key", pp.STRING)])
    keys = g.get("ActionKeys", owner, g.get("Book"))
    g.branch(g.op("Less_IntInt", A=g.pure(ARRAY + "Array_Find", TargetArray=keys, ItemToFind=p["Key"]), B=0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("ActionKeys", owner, g.get("Book")), NewItem=p["Key"])
    g.run(ARRAY + "Array_Add", TargetArray=g.get("ActionCounts", owner, g.get("Book")), NewItem=0)

    g, p = pp.function(bp, "Record", [("Id", pp.STRING), ("Action", pp.STRING), ("Times", pp.INT)])
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetStringLibrary:Len", S=p["Id"]), B=0))
    g.run(ARRAY + "Array_AddUnique", TargetArray=g.get("SeenIds", owner, g.get("Book")), NewItem=p["Id"])
    g.run(ARRAY + "Array_AddUnique", TargetArray=g.get("FoundIds", owner, g.get("Book")), NewItem=p["Id"])
    g.run(ME + "Meet", Id=p["Id"])
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=p["Id"], B=KEY_SEPARATOR),
                 B=p["Action"])
    g.set("ActionKey", key)
    g.run(ME + "AddAction", Key=g.get("ActionKey"))
    at = g.pure(ARRAY + "Array_Find", TargetArray=g.get("ActionKeys", owner, g.get("Book")), ItemToFind=g.get("ActionKey"))
    g.set("ActionAt", at)
    g.run(ARRAY + "Array_Set", TargetArray=g.get("ActionCounts", owner, g.get("Book")), Index=g.get("ActionAt"),
          Item=g.op("Add_IntInt", A=g.item(g.get("ActionCounts", owner, g.get("Book")), g.get("ActionAt")), B=p["Times"]),
          bSizeToFit=False)
    g.run(ME + "SaveBook")
    g.run(ME + "RequestPhoto", Id=p["Id"])  # src/main.js onRecord: every play action asks for a photo
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Id"], B=g.get("KanelId")))
    g.set("Seen", True)


def record_best(bp, save_class):
    """#2355: RecordBest(Id, Cm): src/bestiarystore.js record(..., { cm }): the card keeps its longest catch. Called
    before Record('catch'), which saves the book."""
    owner = save_class.get_path_name()
    g, p = pp.function(bp, "RecordBest", [("Id", pp.STRING), ("Cm", pp.INT)])
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    g.branch(g.op("Greater_IntInt", A=p["Cm"], B=0))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetStringLibrary:Len", S=p["Id"]), B=0))
    seen = g.pure(ARRAY + "Array_Find", TargetArray=g.get("BestIds", owner, g.get("Book")), ItemToFind=p["Id"])
    known = g.branch(g.op("Less_IntInt", A=seen, B=0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("BestIds", owner, g.get("Book")), NewItem=p["Id"])
    g.run(ARRAY + "Array_Add", TargetArray=g.get("BestCm", owner, g.get("Book")), NewItem=p["Cm"])
    k = g.fork(known, g.y + 300)
    at = k.pure(ARRAY + "Array_Find", TargetArray=k.get("BestIds", owner, k.get("Book")), ItemToFind=p["Id"])
    k.branch(k.op("Greater_IntInt", A=p["Cm"], B=k.item(k.get("BestCm", owner, k.get("Book")), at)))
    k.run(ARRAY + "Array_Set", TargetArray=k.get("BestCm", owner, k.get("Book")),
          Index=k.pure(ARRAY + "Array_Find", TargetArray=k.get("BestIds", owner, k.get("Book")), ItemToFind=p["Id"]),
          Item=p["Cm"], bSizeToFit=False)


def count_pets(bp):
    """CountPets(Doer, Pets, Id, Action): the interaction's own pat counter against the last one read; every new pat is one
    record(id, Action), as discoverCreature on a fresh pat ('pet', #2939: a mallard's 'feed', #2975: the indoor cat's 'hug').
    An empty Id (the indoor cat gone again) only moves the counter. Each doer's action has its own counter."""
    g, p = pp.function(bp, "Track", [("Doer", pp.STRING)])
    g.branch(g.op("Less_IntInt", A=g.pure(ARRAY + "Array_Find", TargetArray=g.get("DoerKeys"), ItemToFind=p["Doer"]), B=0))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("DoerKeys"), NewItem=p["Doer"])
    g.run(ARRAY + "Array_Add", TargetArray=g.get("DoerPets"), NewItem=0)  # a world starts with no pats

    g, p = pp.function(bp, "CountPets", [("Doer", ACTOR), ("Pets", pp.INT), ("Id", pp.STRING), ("Action", pp.STRING)])
    # #2975: one counter per animal and action ("<actor path>|<action>"): the indoor cat counts its Pets and its Hugs.
    key = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure(SYS + "GetPathName", Object=p["Doer"]), B=KEY_SEPARATOR)
    g.set("DoerKey", g.pure("KismetStringLibrary:Concat_StrStr", A=key, B=p["Action"]))
    g.run(ME + "Track", Doer=g.get("DoerKey"))
    g.set("DoerAt", g.pure(ARRAY + "Array_Find", TargetArray=g.get("DoerKeys"), ItemToFind=g.get("DoerKey")))
    g.set("NewPets", g.op("Subtract_IntInt", A=p["Pets"], B=g.item(g.get("DoerPets"), g.get("DoerAt"))))
    g.branch(g.op("Greater_IntInt", A=g.get("NewPets"), B=0))
    g.run(ARRAY + "Array_Set", TargetArray=g.get("DoerPets"), Index=g.get("DoerAt"), Item=p["Pets"], bSizeToFit=False)
    g.run(ME + "Record", Id=p["Id"], Action=p["Action"], Times=g.get("NewPets"))


def observe_acts(bp):
    """ObserveActs: the ponies' and the indoor cat's pats since the last tick (#2667), the mallards' feeds (#2939), the cats'
    fish (#3097) and the indoor cat's hugs (#2975: cat_care.py Hugs, src/main.js discoverCreature(currentCatId(), 'hug'))."""
    g, _ = pp.function(bp, "ObserveActs")
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    ponies = pp.out(g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=PONY), "OutActors")
    actor, _, done = g.loop(ponies)
    cats = g.fork(done, 700)
    pony = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, PONY))
    g.run(ME + "CountPets", Doer=pony, Pets=g.get("Pets", PONY, pony), Id=g.get("DiscoveryId", PONY, pony), Action="pet")

    if u.load_class(None, DUCK):  # #2939 (built with the site, build_site.py)
        g = cats
        ducks = pp.out(g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=DUCK), "OutActors")
        actor, _, done = g.loop(ducks)
        cats = g.fork(done, 850)
        duck = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, DUCK))
        g.run(ME + "CountPets", Doer=duck, Pets=g.get("Feeds", DUCK, duck), Id=g.get("DiscoveryId", DUCK, duck), Action="feed")

    if u.load_class(None, OUTDOOR_CAT):  # #3097: a caught fish eaten (src/outdoorcats.js eat: discoverCreature(catEntryId(...), 'feed'))
        g = cats
        outdoor = pp.out(g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=OUTDOOR_CAT), "OutActors")
        actor, _, done = g.loop(outdoor)
        cats = g.fork(done, 1150)
        cat = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, OUTDOOR_CAT))
        g.run(ME + "CountPets", Doer=cat, Pets=g.get("Fed", OUTDOOR_CAT, cat), Id=g.get("DiscoveryId", OUTDOOR_CAT, cat), Action="feed")

    if u.load_class(None, WANDS):
        g = cats
        casters = pp.out(g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=WANDS), "OutActors")
        actor, _, done = g.loop(casters)
        cats = g.fork(done, 1000)
        wand = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, WANDS))
        g.run(ME + "CountPets", Doer=wand, Pets=g.get("Magics", WANDS, wand), Id="butterfly:magic", Action="find")

    g = cats
    found = pp.out(g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=INDOOR_CAT), "OutActors")
    actor, _, _ = g.loop(found)
    cat = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, INDOOR_CAT))
    meals = lambda h: h.op("Add_IntInt", A=h.get("FishEaten", INDOOR_CAT, cat), B=h.get("CatchesEaten", INDOOR_CAT, cat))  # noqa: E731 (fried and caught)
    gone = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Figure", INDOOR_CAT, cat), B=0)), 1000)
    gone.run(ME + "CountPets", Doer=cat, Pets=gone.get("Pets", INDOOR_CAT, cat), Id="", Action="pet")
    gone.run(ME + "CountPets", Doer=cat, Pets=gone.get("Hugs", INDOOR_CAT, cat), Id="", Action="hug")
    gone.run(ME + "CountPets", Doer=cat, Pets=meals(gone), Id="", Action="feed")
    # The shown figure's tags (build_indoor_cats.py): cat-breed:<breed>, cat-coat:<coat>, cat-age:<kitten|adult> -> src/bestiary.js
    # catEntryId (#3183: a kitten's own card).
    model = g.item(g.get("FigureActors", INDOOR_CAT, cat), g.get("Figure", INDOOR_CAT, cat))
    tags = g.get("Tags", "/Script/Engine.Actor", model)

    def part(index, prefix):
        name = g.pure("KismetStringLibrary:Conv_NameToString", InName=g.item(tags, index))
        return g.pure("KismetStringLibrary:Replace", SourceString=name, From=prefix, To="")

    ident = g.pure("KismetStringLibrary:Concat_StrStr", A="cat:", B=part(1, "cat-breed:"))
    ident = g.pure("KismetStringLibrary:Concat_StrStr", A=ident, B=":")
    ident = g.pure("KismetStringLibrary:Concat_StrStr", A=ident, B=part(2, "cat-coat:"))
    ident = g.pure("KismetStringLibrary:Concat_StrStr", A=ident, B=":")
    ident = g.pure("KismetStringLibrary:Concat_StrStr", A=ident, B=part(3, "cat-age:"))
    g.run(ME + "CountPets", Doer=cat, Pets=g.get("Pets", INDOOR_CAT, cat), Id=ident, Action="pet")
    g.run(ME + "CountPets", Doer=cat, Pets=g.get("Hugs", INDOOR_CAT, cat), Id=ident, Action="hug")
    g.run(ME + "CountPets", Doer=cat, Pets=meals(g), Id=ident, Action="feed")  # #3097: main.js cat.onFishEaten


def in_frame(g, pc, point, limit, require):
    project = g.node_of("PlayerController:ProjectWorldLocationToScreen", pc, WorldLocation=point)
    require(pp.out(project, "ReturnValue"))
    size = g.node_of("PlayerController:GetViewportSize", pc)
    screen = g.node_of("KismetMathLibrary:BreakVector2D", InVec=pp.out(project, "ScreenLocation"))
    for axis in ("X", "Y"):
        span = g.op("Conv_IntToDouble", InInt=pp.out(size, "Size" + axis))
        offset = g.op("Subtract_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=2, B=pp.out(screen, axis)), B=span)
        edge = g.op("Multiply_DoubleDouble", A=limit, B=span)
        require(g.op("Less_DoubleDouble", A=g.op("Abs", A=offset), B=edge))


def in_draw_range(bp, near_cm):
    """The cat butterflies' existing mesh cull distance, applied before a sighting or a photograph."""
    g, p = pp.function(bp, "InDrawRange", [("Id", pp.STRING), ("Target", ACTOR)], [("Drawn", pp.BOOL)])
    match = lambda ident: g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Id"], B=ident)
    g.fork(g.branch(g.op("BooleanOR", A=match("butterfly:yellow"), B=match("butterfly:orange"))), 400).ret(Drawn=True)
    manager = g.get("PlayerCameraManager", "/Script/Engine.PlayerController", controller(g))
    for obj in (manager, p["Target"]):
        g.fork(g.branch(g.pure(SYS + "IsValid", Object=obj)), 600).ret(Drawn=False)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", manager)
    point = g.pure("Actor:K2_GetActorLocation", p["Target"])
    g.ret(Drawn=g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=eye, V2=point), B=near_cm))


def visible(bp, spec):
    """src/bestiaryworld.js observable() and main.js's sight test: near, in frame and nothing in between."""
    g, p = pp.function(bp, "Visible", [("Target", ACTOR), ("Aim", pp.REAL)],
                       outputs=[("Visible", pp.BOOL), ("Traced", pp.BOOL), ("Eye", pp.VEC), ("Point", pp.VEC)])
    failure = g.g.add_return_node()
    pp.BP.set_node_pos(failure, u.IntPoint(4200, 650))
    pp.feed(failure, "Visible", False)
    pp.feed(failure, "Traced", False)

    def require(condition):
        pp.link(g.branch(condition), pp.inp(failure, "execute"))

    pc = controller(g)
    pawn = g.pure("Controller:K2_GetPawn", pc)
    require(g.pure(SYS + "IsValid", Object=pawn))
    target = p["Target"]
    require(g.pure(SYS + "IsValid", Object=target))
    require(g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", target)))
    manager = g.get("PlayerCameraManager", "/Script/Engine.PlayerController", pc)
    require(g.pure(SYS + "IsValid", Object=manager))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", manager)
    location = g.pure("Actor:K2_GetActorLocation", target)
    point = g.op("Add_VectorVector", A=location, B=g.op("MakeVector", X=0, Y=0, Z=p["Aim"]))
    distance = g.op("Vector_Distance", V1=eye, V2=point)
    require(g.op("LessEqual_DoubleDouble", A=distance, B=spec["maxDistanceCm"]))
    in_frame(g, pc, point, spec["frameLimit"], require)
    if not g.g.add_local_variable("Ignored", pp.array(ACTOR), ""):
        raise RuntimeError("Could not add the bestiary trace ignore list")
    ignored = pp.out(g.at(g.g.add_get_local_variable_node("Ignored")), "Ignored")
    g.run(ARRAY + "Array_Add", TargetArray=ignored, NewItem=pawn)
    g.run(ARRAY + "Array_Add", TargetArray=ignored, NewItem=target)
    # #3183: Santa's own body is in front of his aim point: it does not hide him
    others = g.branch(g.pure("Actor:ActorHasTag", target=target, Tag=SANTA_TAG))
    g.run(ARRAY + "Array_Append", TargetArray=ignored, SourceArray=pp.out(g.node_of(store.GAME + "GetAllActorsWithTag", Tag=SANTA_PARTS), "OutActors"))
    join(g, others)
    # src/marks.js sightBlocked: only an opaque drawn mesh blocks. A hit on a part that draws nothing (the ponies' pick
    # box), on a translucent material or on Höje å's surface (the web looks at its fish under it, *guess*) is passed
    # through and traced again, at most SIGHT_PASSES times.
    g.set("SightClear", False)
    g.set("SightDone", False)
    _, done = g.count(1, SIGHT_PASSES)
    after = g.fork(done, 1100)
    g.branch(g.op("Not_PreBool", A=g.get("SightDone")))
    trace = g.node_of(SYS + "LineTraceSingle", Start=eye, End=point, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=True, ActorsToIgnore=ignored, DrawDebugType="None", bIgnoreSelf=True)
    clear = g.fork(g.branch(pp.out(trace, "ReturnValue")), 700)
    clear.set("SightClear", True)
    clear.set("SightDone", True)
    hit = g.node_of(store.GAME + "BreakHitResult", Hit=pp.out(trace, "OutHit"))
    material = g.pure("PrimitiveComponent:GetMaterial", pp.out(hit, "HitComponent"), ElementIndex=0)
    bare = g.fork(g.branch(g.pure(SYS + "IsValid", Object=material)), 900)
    bare.run(ARRAY + "Array_Add", TargetArray=ignored, NewItem=pp.out(hit, "HitActor"))
    blend = g.op("Conv_ByteToInt", InByte=g.pure("MaterialInterface:GetBlendMode", material))
    base = g.pure(SYS + "GetPathName", Object=g.pure("MaterialInterface:GetBaseMaterial", material))
    water = g.pure("KismetStringLibrary:Contains", SearchIn=base, Substring=RIVER_MATERIALS)
    solid = g.op("BooleanAND", A=g.op("LessEqual_IntInt", A=blend, B=1), B=g.op("Not_PreBool", A=water))
    through = g.fork(g.branch(solid), 1000)
    through.run(ARRAY + "Array_Add", TargetArray=ignored, NewItem=pp.out(hit, "HitActor"))
    g.set("SightDone", True)
    after.fork(after.branch(after.get("SightClear")), 1300).ret(Visible=False, Traced=True, Eye=eye, Point=point)
    after.ret(Visible=True, Traced=True, Eye=eye, Point=point)


def camera_projection(g, eye, point, spec):
    distance = g.op("Vector_Distance", V1=eye, V2=point)
    ratio = g.op("Divide_DoubleDouble", A=spec["radiusCm"], B=g.op("FMax", A=distance, B=1))
    vertical = g.op("FClamp", Value=g.op("DegAtan", A=ratio), Min=spec["minFov"] / 2, Max=spec["maxFov"] / 2)
    y = g.op("Divide_DoubleDouble", A=1, B=g.op("DegTan", A=vertical))
    x = g.op("Multiply_DoubleDouble", A=y, B=spec["height"] / spec["width"])
    # Unreal's reversed-Z perspective uses row vectors. The web uses a 5 cm near plane and vertical FOV.
    base = "(XPlane=(X=1,Y=0,Z=0,W=0),YPlane=(X=0,Y=1,Z=0,W=0),ZPlane=(X=0,Y=0,Z=0,W=1),WPlane=(X=0,Y=0,Z=5,W=0))"
    if not g.g.add_local_variable("Projection", pp.BP.get_struct_type(u.Matrix.static_struct()), base):
        raise RuntimeError("Could not add the bestiary photo projection")
    matrix = pp.out(g.at(g.g.add_get_local_variable_node("Projection")), "Projection")
    g.run("KismetMathLibrary:Matrix_SetColumn", M=matrix, Column="First", Value=g.op("MakeVector", X=x, Y=0, Z=0))
    g.run("KismetMathLibrary:Matrix_SetColumn", M=matrix, Column="Second", Value=g.op("MakeVector", X=0, Y=y, Z=0))
    return matrix


def hide_player(g, pc, lens):
    pawn = g.pure("Controller:K2_GetPawn", pc)
    g.run("SceneCaptureComponent:HideActorComponents", lens, InActor=pawn, bIncludeFromChildActors=True)
    # The mirror's copy of this player is capture-only. Preserve the actual visitors and objects in the scene.
    avatars = g.node_of(store.GAME + "GetAllActorsOfClass", ActorClass=AVATAR)
    actor, _, done = g.loop(pp.out(avatars, "OutActors"))
    avatar = g.cast(actor, ["CastToActor"], u.Actor.static_class(), u.load_class(None, AVATAR))
    look = g.get("Look", AVATAR, avatar)
    g.branch(g.pure(SYS + "IsValid", Object=look))
    g.branch(g.get("CaptureOnly", LOOK, look))
    g.run("SceneCaptureComponent:HideActorComponents", lens, InActor=avatar, bIncludeFromChildActors=True)
    return g.fork(done, 400)


def album(bp, save_class, spec, album):
    """#2668: the book's helpers for the album (SaveBook, Meet, StorePhoto, MigratePhoto) and the photo queue."""
    owner = save_class.get_path_name()
    g, _ = pp.function(bp, "SaveBook")
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    g.run(store.GAME + "SaveGameToSlot", SaveGameObject=g.get("Book"), SlotName=store.slot(g, g.get("Profile")), UserIndex=0)

    # src/bestiarystore.js row.firstSeen: the first sighting or action.
    g, p = pp.function(bp, "Meet", [("Id", pp.STRING)])
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    g.branch(g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("FirstIds", owner, g.get("Book")),
                                           ItemToFind=p["Id"])))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("FirstIds", owner, g.get("Book")), NewItem=p["Id"])
    g.run(ARRAY + "Array_Add", TargetArray=g.get("FirstTimes", owner, g.get("Book")), NewItem=g.op("Now"))

    # writePhoto: the photo in PhotoBytes for PhotoId goes into a slot of its own; the card keeps its newest maxPhotos.
    g, _ = pp.function(bp, "StorePhoto")
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("PhotoBytes")), B=0))
    g.set("PhotoSerial", g.op("Add_IntInt", A=g.get("PhotoSerial", owner, g.get("Book")), B=1), owner, g.get("Book"))
    name = g.pure("KismetStringLibrary:Concat_StrStr", A=store.PHOTO_PREFIX, B=g.pure(
        "KismetStringLibrary:Concat_StrStr", A=g.get("Profile"), B=g.pure("KismetStringLibrary:Concat_StrStr", A="-",
                                                                          B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("PhotoSerial", owner, g.get("Book"))))))
    g.set("PhotoSlot", name)
    fresh = g.pure(store.GAME + "CreateSaveGameObject", SaveGameClass=owner)
    shot = g.cast(fresh, ["CastToSaveGame"], u.SaveGame.static_class(), save_class)
    g.set("PhotoBytes", g.get("PhotoBytes"), owner, shot)
    g.set("SeenEntry", g.get("PhotoId"), owner, shot)
    g.branch(g.pure(store.GAME + "SaveGameToSlot", SaveGameObject=shot, SlotName=g.get("PhotoSlot"), UserIndex=0))
    for field, item in (("PhotoIds", g.get("PhotoId")), ("PhotoSlots", g.get("PhotoSlot")), ("PhotoTimes", g.op("Now"))):
        g.run(ARRAY + "Array_Add", TargetArray=g.get(field, owner, g.get("Book")), NewItem=item)
    g.set("Matches", 0)
    each, _, done = g.loop(g.get("PhotoIds", owner, g.get("Book")))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=each, B=g.get("PhotoId")))
    g.set("Matches", g.op("Add_IntInt", A=g.get("Matches"), B=1))
    g = g.fork(done, 900)
    keep = g.fork(g.branch(g.op("Greater_IntInt", A=g.get("Matches"), B=album["maxPhotos"])), 1300)
    keep.run(ME + "SaveBook")
    # The oldest of this card's photos is its first in the list (photos are appended as they are taken).
    g.set("OldestAt", g.pure(ARRAY + "Array_Find", TargetArray=g.get("PhotoIds", owner, g.get("Book")), ItemToFind=g.get("PhotoId")))
    g.run(store.GAME + "DeleteGameInSlot", SlotName=g.item(g.get("PhotoSlots", owner, g.get("Book")), g.get("OldestAt")), UserIndex=0)
    for field in ("PhotoIds", "PhotoSlots", "PhotoTimes"):
        g.run(ARRAY + "Array_Remove", TargetArray=g.get(field, owner, g.get("Book")), IndexToRemove=g.get("OldestAt"))
    g.run(ME + "SaveBook")

    # #2347 kept Kanel's one photo in the book: it becomes the first photo of Kanel's album.
    g, _ = pp.function(bp, "MigratePhoto")
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("PhotoBytes", owner, g.get("Book"))), B=0))
    g.set("PhotoBytes", g.get("PhotoBytes", owner, g.get("Book")))
    g.set("PhotoId", spec["entry"]["id"])
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("PhotoBytes", owner, g.get("Book")))
    g.run(ME + "StorePhoto")
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("PhotoBytes"))

    # BestiaryPhotoQueue.request: not within perEntrySeconds of the card's last photo, once in the queue, queue not full.
    g, p = pp.function(bp, "SinceLast", [("Id", pp.STRING)], [("Seconds", pp.REAL)])
    at = g.pure(ARRAY + "Array_Find", TargetArray=g.get("LastIds"), ItemToFind=p["Id"])
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=at, B=0)), 500).ret(Seconds=1e9)
    g.ret(Seconds=g.op("Subtract_DoubleDouble", A=g.pure(store.GAME + "GetTimeSeconds"),
                       B=g.item(g.get("LastTimes"), g.pure(ARRAY + "Array_Find", TargetArray=g.get("LastIds"), ItemToFind=p["Id"]))))

    g, p = pp.function(bp, "RequestPhoto", [("Id", pp.STRING)])
    since = pp.out(g.node_of(ME + "SinceLast", Id=p["Id"]), "Seconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=since, B=album["perEntrySeconds"]))
    g.branch(g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("Queue"), ItemToFind=p["Id"])))
    g.branch(g.op("Less_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Queue")), B=album["queue"]))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("Queue"), NewItem=p["Id"])

    g, p = pp.function(bp, "RememberShot", [("Id", pp.STRING)])
    at = g.pure(ARRAY + "Array_Find", TargetArray=g.get("LastIds"), ItemToFind=p["Id"])
    g.set("LastAt", at)
    fresh = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("LastAt"), B=0)), 600)
    g.run(ARRAY + "Array_Set", TargetArray=g.get("LastTimes"), Index=g.get("LastAt"), Item=g.pure(store.GAME + "GetTimeSeconds"),
          bSizeToFit=False)
    fresh.run(ARRAY + "Array_Add", TargetArray=fresh.get("LastIds"), NewItem=p["Id"])
    fresh.run(ARRAY + "Array_Add", TargetArray=fresh.get("LastTimes"), NewItem=fresh.pure(store.GAME + "GetTimeSeconds"))

    # The card's placed animals (several rows may share a card) and the first of them in sight now.
    g, p = pp.function(bp, "Locate", [("Id", pp.STRING)], [("Visible", pp.BOOL), ("Eye", pp.VEC), ("Point", pp.VEC)])
    each, index, done = g.loop(g.get("WatchIds"))
    g.fork(done, 1200).ret(Visible=False)
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=each, B=p["Id"]))
    actors = pp.out(g.node_of(ME + "WatchActors", Tag=g.item(g.get("WatchTags"), index)), "Targets")
    actor, _, _ = g.loop(actors)
    g.branch(pp.out(g.node_of(ME + "InDrawRange", Id=each, Target=actor), "Drawn"))
    view = g.node_of(ME + "Visible", Target=actor, Aim=g.item(g.get("WatchAims"), index))
    g.branch(pp.out(view, "Visible"))
    g.ret(Visible=True, Eye=pp.out(view, "Eye"), Point=pp.out(view, "Point"))

    # BestiaryPhotoQueue.update: one photo in all per globalSeconds, of the first queued card still in sight (a card
    # out of sight leaves the queue, as the web's `continue`; Unreal looks at one card per observe tick).
    g, _ = pp.function(bp, "ObservePhotos")
    g.branch(g.op("Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Queue")), B=0))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.pure(store.GAME + "GetTimeSeconds"), B=g.get("NextPhoto")))
    g.set("PhotoId", g.item(g.get("Queue"), 0))
    g.run(ARRAY + "Array_Remove", TargetArray=g.get("Queue"), IndexToRemove=0)
    view = g.node_of(ME + "Locate", Id=g.get("PhotoId"))
    g.branch(pp.out(view, "Visible"))
    g.run(ME + "RememberShot", Id=g.get("PhotoId"))
    g.set("NextPhoto", g.op("Add_DoubleDouble", A=g.pure(store.GAME + "GetTimeSeconds"), B=album["globalSeconds"]))
    g.run(ME + "TakePhoto", Eye=pp.out(view, "Eye"), Point=pp.out(view, "Point"))


def finish_photo(bp, save_class, entry_id, spec):
    g, _ = pp.function(bp, "ClearPhotoWork")
    for array in ("PhotoSamples", "PhotoBytes"):
        g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get(array))
    g.set("PhotoPending", False)

    g, _ = pp.function(bp, "FinishPhoto")
    g.run(SYS + "K2_ClearTimer", FunctionName="EncodePhoto")
    active, valid = store.active_profile(g)
    same = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=active, B=g.get("Profile"))
    g.fork(g.branch(g.op("BooleanAND", A=valid, B=same)), 550).run(ME + "ClearPhotoWork")
    image = g.get("PhotoBytes")
    texture = g.pure(store.RENDER + "ImportBufferAsTexture2D", Buffer=image)
    g.fork(g.branch(g.pure(SYS + "IsValid", Object=texture)), 750).run(ME + "ClearPhotoWork")
    g.run(ME + "StorePhoto")
    g.run(ME + "ClearPhotoWork")

    g, _ = pp.function(bp, "EncodePhoto")
    g = encode_batch(g, spec["width"], spec["height"])
    g.run(ME + "FinishPhoto")


def take_photo(bp, spec):
    g, p = pp.function(bp, "TakePhoto", [("Eye", pp.VEC), ("Point", pp.VEC)])
    pc = controller(g)
    source = next(str(node) for node in g.g.list_available_nodes([])
                  if str(node).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(source)
    aim = g.op("FindLookAtRotation", Start=p["Eye"], Target=p["Point"])
    pp.feed(spawn, "Class", pp.class_path(CAPTURE))
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Location=p["Eye"], Rotation=aim, Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    camera = pp.out(spawn, "ReturnValue")
    g.branch(g.pure(SYS + "IsValid", Object=camera))
    lens = g.get("Lens", pp.class_path(CAPTURE), camera)
    target = g.pure(store.RENDER + "CreateRenderTarget2D", Width=spec["width"], Height=spec["height"], Format="RTF_RGBA8")
    owner = "/Script/Engine.SceneCaptureComponent2D"
    g.set("TextureTarget", target, owner, lens)
    g.set("CustomProjectionMatrix", camera_projection(g, p["Eye"], p["Point"], spec), owner, lens)
    g = hide_player(g, pc, lens)
    # (#3095: twice, as the report's picture (#3050, build_report.py): the sky's materials read the exposure of the view's
    # previous frame, which a first frame does not have, so its sky came out dark. The second picture is the one read.)
    g.run("SceneCaptureComponent2D:CaptureScene", lens)
    g.run("SceneCaptureComponent2D:CaptureScene", lens)
    read = g.node_of(store.RENDER + "ReadRenderTargetRaw", TextureRenderTarget=target, bNormalize=False)
    g.run("Actor:K2_DestroyActor", camera)
    g.branch(pp.out(read, "ReturnValue"))
    begin(g, pp.out(read, "OutLinearSamples"), spec["width"], spec["height"])
    g.set("PhotoPending", True)
    g.run(SYS + "K2_SetTimer", FunctionName="EncodePhoto", Time=.001, bLooping=True, bMaxOncePerFrame=True)


def observe(bp, save_class, spec):
    # BestiaryObserver.update: a cursor over the candidates, at most occlusionChecks sight traces a tick.
    g, _ = pp.function(bp, "ObserveAll")
    g.set("Checks", 0)
    g.branch(g.pure(SYS + "IsValid", Object=g.get("Book")))
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get("Actors"))
    g.branch(g.op("Greater_IntInt", A=count, B=0))
    index, done = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    after = g.fork(done, 900)
    after.set("Cursor", after.op("Percent_IntInt", A=after.op("Add_IntInt", A=after.get("Cursor"), B=spec["occlusionChecks"]),
                                 B=after.pure(ARRAY + "Array_Length", TargetArray=after.get("Actors"))))
    at = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("Cursor"), B=index), B=count)
    g.branch(g.op("Less_IntInt", A=g.get("Checks"), B=spec["occlusionChecks"]))
    entry = g.item(g.get("ActorIds"), at)
    ids = g.get("SeenIds", save_class.get_path_name(), g.get("Book"))
    g.branch(g.op("Not_PreBool", A=g.pure(ARRAY + "Array_Contains", TargetArray=ids, ItemToFind=entry)))
    actor = g.item(g.get("Actors"), at)
    g.branch(pp.out(g.node_of(ME + "InDrawRange", Id=entry, Target=actor), "Drawn"))
    view = g.node_of(ME + "Visible", Target=actor, Aim=g.item(g.get("ActorAims"), at))
    g.branch(pp.out(view, "Traced"))
    g.set("Checks", g.op("Add_IntInt", A=g.get("Checks"), B=1))
    g.branch(pp.out(view, "Visible"))
    g.run(ME + "MarkSeen", Id=g.item(g.get("ActorIds"), at))

    g, _ = pp.function(bp, "Observe")
    g.run(ME + "ObserveActs")
    g.branch(g.op("Not_PreBool", A=g.get("PhotoPending")))
    g.run(ME + "ObservePhotos")
    g.run(ME + "ObserveAll")


def build_component(save_class, spec, watch):
    bp = pp.fresh_component(COMPONENT, METHODS)
    pp.variables(bp, {"Profile": pp.STRING, "Seen": pp.BOOL, "NextPhoto": pp.REAL,
                      "PhotoPending": pp.BOOL, "PhotoOffset": pp.INT, "PhotoBytes": store.BYTES,
                      "PhotoSamples": pp.array(pp.BP.get_struct_type(u.LinearColor.static_struct())),
                      # #2666
                      "Book": pp.BP.get_object_reference_type(save_class),
                      "WatchTags": pp.array(pp.NAME), "WatchIds": pp.array(pp.STRING), "WatchAims": pp.array(pp.REAL),
                      "Actors": pp.array(ACTOR), "ActorIds": pp.array(pp.STRING), "ActorAims": pp.array(pp.REAL),
                      # #3364
                      "ActorTags": pp.array(pp.INT), "Known": pp.array(pp.BOOL), "ResolveCursor": pp.INT, "Left": pp.INT,
                      "Found": pp.array(ACTOR),
                      "Cursor": pp.INT, "Checks": pp.INT, "SightClear": pp.BOOL, "SightDone": pp.BOOL,
                      # #2667
                      "DoerKeys": pp.array(pp.STRING), "DoerKey": pp.STRING, "DoerPets": pp.array(pp.INT), "NewPets": pp.INT, "DoerAt": pp.INT,
                      "ActionKey": pp.STRING, "ActionAt": pp.INT, "KanelId": pp.STRING,
                      # #2668
                      "PhotoId": pp.STRING, "PhotoSlot": pp.STRING, "Matches": pp.INT, "OldestAt": pp.INT, "LastAt": pp.INT,
                      "Queue": pp.array(pp.STRING), "LastIds": pp.array(pp.STRING), "LastTimes": pp.array(pp.REAL)})
    watch_actors(bp)
    in_draw_range(bp, spec["catButterflyDistanceCm"])
    visible(bp, spec)
    take_photo(bp, spec["photo"])
    album(bp, save_class, spec, spec["album"])
    restore(bp, save_class, spec)
    tags = [row[0] for row in watch]
    resolve(bp, save_class, max(1, math.ceil(len(watch) * RESOLVE_SECONDS / RESOLVE_REFRESH_SECONDS)),
            tags.index("bestiary:wand-butterflies") if "bestiary:wand-butterflies" in tags and u.load_class(None, WANDS) else -1)
    mark_seen(bp, save_class, spec["entry"]["id"])
    record(bp, save_class)
    record_best(bp, save_class)
    count_pets(bp)
    observe_acts(bp)
    finish_photo(bp, save_class, spec["entry"]["id"], spec["photo"])
    observe(bp, save_class, spec)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(ME + "Restore")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    defaults.set_editor_property("WatchTags", [u.Name(row[0]) for row in watch])
    defaults.set_editor_property("WatchIds", [row[1] for row in watch])
    defaults.set_editor_property("WatchAims", [float(row[2]) for row in watch])
    defaults.set_editor_property("KanelId", spec["entry"]["id"])
    return bp


def watch_rows(measurements, spec):
    """(actor tag, web card id, aim cm) for every placed animal the book can see; the tags are those the ports give them."""
    interaction, site, aim = measurements["interaction"], measurements["site"], spec["aimCm"]
    cat = lambda row: f"cat:{row['breed']}:{row['coat']}:adult"  # src/bestiary.js catEntryId, the adult form
    rows = [(spec["entry"]["actorTag"], spec["entry"]["id"], spec["entry"]["aimCm"])]
    rows += [(f"outdoor-cat:{c['name']}", cat(c), aim["cat"]) for c in interaction.get("outdoorCats", {}).get("cats", [])]
    rows += [(f"outdoor-cat-butterfly:{c['name']}", "butterfly:yellow" if c["area"] == "innergården" else "butterfly:orange", 0)
             for c in interaction.get("outdoorCats", {}).get("cats", [])]
    rows.append(("bestiary:wand-butterflies", "butterfly:magic", 0))
    rows += [(f"indoor-cat-model:{c['zone']}", f"cat:{c['breed']}:{c['coat']}:{'kitten' if c.get('kitten') else 'adult'}", aim["cat"])
             for c in interaction.get("indoorCats", {}).get("cats", [])]  # #3183: a kitten model sees its kitten card
    rows += [(f"river-duck:{b['id']}", "duck:female" if b["female"] else "duck:male", aim["duck"])
             for b in site.get("riverDucks", {}).get("birds", [])]
    rows += [(f"squirrel:{a['name']}", f"squirrel:{a['name']}", aim["squirrelPerScale"] * a["scale"])
             for a in site.get("squirrels", {}).get("animals", [])]
    rows += [(f"paddock-pony:{p['name']}", f"pony:{p['name']}", aim["pony"]) for p in site.get("paddockPonies", {}).get("ponies", [])]
    rows += [(f"river-fish-species:{f['node']}", f"fish:{f['name']}", aim["fish"]) for f in site.get("riverFish", {}).get("species", [])]
    shark = site.get("riverFish", {}).get("shark")
    if shark:  # #2965: src/bestiaryworld.js add('fish:shark', shark.fin): the weekly shark's controller (river_shark.py: at its fin
        # on the water line while it is up, else far away) and the swimmer's attacking shark's fin (river_shark_attack.py, hidden
        # in game while there is none), each aimed at the middle of the fin
        rows += [("river-shark:controller", "fish:shark", shark["finHeightCm"] / 2 - shark["finSinkCm"]),
                 ("river-shark:hunter-fin", "fish:shark", shark["finHeightCm"] / 2)]
    # #3183: the figures (src/bestiaryworld.js figure:santa 0.6 m over him, figure:olof 0.8 m over his seat): tags of
    # build_santa.py's controller (at his head, hidden while he is away) and build_olof.py's figure (hidden until he comes)
    rows += [(SANTA_TAG, "figure:santa", 0), (OLOF_TAG, "figure:olof", 80)]
    # #3383: Pingping (src/bestiaryworld.js figure:pingping 0.12 m over his model): the hand's carry item, tagged by its id
    if any(i["id"] == PINGPING_TAG for i in interaction["carry"]["items"]):
        rows.append((PINGPING_TAG, "figure:pingping", 12))
    # #3581: src/bestiaryworld.js add('hedgehog', ...): hedgehogs.py's figures, hidden while they are at home
    rows += [(f"hedgehog:{a['name']}", "hedgehog", aim["hedgehog"]) for a in (site.get("hedgehogs") or {}).get("animals", [])]
    known = {c["id"] for c in spec["cards"]}
    missing = sorted({row[1] for row in rows} - known)
    if missing:
        raise RuntimeError(f"Placed animals without a web bestiary card: {missing}")
    return rows


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    measurements = json.loads(path.read_text(encoding="utf-8"))
    spec = measurements["interaction"]["bestiary"]
    if spec["version"] != 3 or spec["photo"]["minFov"] > spec["photo"]["maxFov"]:
        raise RuntimeError("Invalid bestiary export contract")
    spec["catButterflyDistanceCm"] = measurements["interaction"]["outdoorCats"]["butterflies"]["drawDistanceCm"]
    watch = watch_rows(measurements, spec)
    shown = {row[1] for row in watch}
    cards = [card for card in spec["cards"] if card["id"] in shown]
    source = [Path(__file__).with_name(name) for name in
              ("build_bestiary.py", "bestiary_store.py", "bestiary_ui.py", "bestiary_photo.py")]
    source += [Path(menu_dialog.__file__), Path(menu_look.__file__), ART / "art.json"]  # #3122: the binder's look and pictures
    digest = hashlib.sha256(json.dumps([spec, watch], sort_keys=True).encode())
    for file in source:
        digest.update(file.read_text(encoding="utf-8").encode())
    digest.update(b"ducks" if pp.ASSETS.does_asset_exist(DUCK.rsplit(".", 1)[0]) else b"")  # #2939: ObserveActs reads them
    digest.update(b"wand-butterflies" if pp.ASSETS.does_asset_exist(WANDS.rsplit(".", 1)[0]) else b"")
    stamp = digest.hexdigest()
    present = all(pp.ASSETS.does_asset_exist(path) for path in (SAVE, CAPTURE, COMPONENT, WIDGET))
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if stored == stamp and "--force" not in argv:
        for path in (SAVE, CAPTURE, COMPONENT, WIDGET):
            pp.compiled(pp.ASSETS.load_asset(path))
    elif "--check" in argv:
        raise RuntimeError("Rebuild the bestiary from the current measurements")
    else:
        save_class = create_save()
        create_camera()
        bp = build_component(save_class, spec, watch)
        build_widget(save_class, spec["entry"], cards, spec["album"])
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, stamp)
        save(bp)
    u.log(f"LUNDEN_BESTIARY_OK {spec['entry']['id']} {len(cards)} cards {len(watch)} watched tags {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
