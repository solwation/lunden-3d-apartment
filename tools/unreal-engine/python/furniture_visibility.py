"""#3409: the local furniture switch on WBP_LundenMenu.

The imports keep a web node's id as first actor tag. The interaction builder also attaches
picks, covers and blockers to their movable parent. Visit those actual trees, never every
mesh whose *kind* happens to be furniture. Don't touch save slots, shared layout or transforms.
"""
import json
from pathlib import Path

import unreal as u
import player_parts as pp
import furniture_interrupt
import furniture_boxes
import furniture_items
import furniture_kitchen
import furniture_media

MANIFEST = Path(__file__).resolve().parents[1] / "furniture-visibility.json"
LAYOUT = pp.class_path("/Game/Lunden/Furniture/BP_LundenFurnitureLayout")
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
ARRAY = "KismetArrayLibrary:Array_"
KEY = "furniture"
SEASONS = "/Game/Lunden/Seasons/BPC_LundenSeasons"


def variables():
    # Loading a game class can load the menu transitively. Defer that until the
    # UI builder's removal pass is over so Windows can release all four files.
    return {
        **furniture_boxes.variables(),
        "FurnitureReady": pp.BOOL, "FurnitureOff": pp.BOOL, "FurnitureCameraCut": pp.BOOL,
        "FurnitureRoots": pp.array(pp.NAME), "FurnitureParts": pp.array(pp.NAME),
        "FurnitureHidden": pp.array(ACTOR), "FurnitureDisabled": pp.array(ACTOR),
        "FurnitureSeasonal": pp.array(ACTOR),
        "FurnitureTowels": pp.array(pp.NAME),
        "FurnitureHub": pp.BP.get_object_reference_type(u.load_class(None, LAYOUT)),
    }


def defaults(menu):
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    furniture_boxes.defaults(menu, manifest)
    for name in ("Roots", "Parts"):
        menu.set_editor_property("Furniture" + name, [u.Name(i) for i in manifest[name.lower()]])


def valid(g, actor):
    return g.pure("KismetSystemLibrary:IsValid", Object=actor)


def tag(g, hidden):
    # rest_use.py filters its geometric spots using the local controller, even after respawn.
    tags = g.get("Tags", "/Script/Engine.Actor", g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    if hidden:
        g.run(ARRAY + "AddUnique", TargetArray=tags, NewItem="lunden:furniture-off")
    else:
        g.run(ARRAY + "RemoveItem", TargetArray=tags, Item="lunden:furniture-off")


def tree_graphs(bp, me):
    # The two original states are independent. In particular a pick is usually hidden
    # already, and decorative or seasonal meshes may have no collision.
    g, p = pp.function(bp, "HideFurnitureActor", [("Thing", ACTOR)])
    actor = p["Thing"]
    g.branch(g.op("Not_PreBool", A=g.get("bHidden", "/Script/Engine.Actor", actor)))
    g.run(ARRAY + "Add", TargetArray=g.get("FurnitureHidden"), NewItem=actor)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)

    g, p = pp.function(bp, "DisableFurnitureActor", [("Thing", ACTOR)])
    actor = p["Thing"]
    # The calendar writes both flags. Suspend only its furniture entries while
    # hidden, so an hour, day or season boundary cannot bring one back early.
    season = furniture_interrupt.side(g)
    season.branch(season.pure("Actor:ActorHasTag", actor, Tag="seasonal"))
    season.run(ARRAY + "Add", TargetArray=season.get("FurnitureSeasonal"), NewItem=actor)
    season.run(ARRAY + "RemoveItem", TargetArray=season.get("Tags", "/Script/Engine.Actor", actor), Item="seasonal")
    g.run(me + ":HideFurnitureActor", Thing=actor)
    g.branch(g.pure("Actor:GetActorEnableCollision", actor))
    g.run(ARRAY + "Add", TargetArray=g.get("FurnitureDisabled"), NewItem=actor)
    g.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=False)

    g, p = pp.function(bp, "HideFurnitureTree", [("Root", ACTOR)])
    g.run(me + ":DisableFurnitureActor", Thing=p["Root"])
    child, _, _ = g.loop(g.pure("Actor:GetAttachedActors", p["Root"], result="OutActors",
                                bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    g.run(me + ":DisableFurnitureActor", Thing=child)



def hide_graphs(bp, me):
    furniture_media.build(bp)
    furniture_kitchen.build(bp)
    g, _ = pp.function(bp, "HideFurniture")
    g.branch(g.op("Not_PreBool", A=g.get("FurnitureOff")))
    g.run(me + ":SetFurnitureItems", Hidden=True)
    g.run(me + ":SetFurnitureMedia", Hidden=True)
    g.run(me + ":SetFurnitureKitchen", Hidden=True)
    tag(g, True)
    # One world scan per imported zone rather than one per piece. The four door signs
    # and kitchen towel have only part tags; their fixed parents must never disappear.
    for n, zone in enumerate(("l1007", "l1007-uteplats", "l1007-entre")):
        actor, _, done = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag="zone:" + zone))
        node = g.item(g.get("Tags", "/Script/Engine.Actor", actor), 0)
        g.branch(g.pure(ARRAY + "Contains", TargetArray=g.get("FurnitureRoots"), ItemToFind=node))
        g.run(me + ":HideFurnitureTree", Root=actor)
        g = g.fork(done, 500 * (n + 1))
    # build_harpoon.py owns the shore box and its separate lid pivot. The
    # box uses BlockAll and the pivot owns the leaf and storage pick.
    for name in ("harpoon:3066:box", "interact:furn_harpoon_lid"):
        shore = furniture_interrupt.side(g)
        actor, _, _ = shore.loop(shore.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=name))
        shore.run(me + ":HideFurnitureTree", Root=actor)
    part, _, done = g.loop(g.get("FurnitureParts"))
    actor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=part))
    g.run(me + ":HideFurnitureTree", Root=actor)
    g.fork(done, 1500).set("FurnitureOff", True)

    g, _ = pp.function(bp, "RestoreFurniture")
    for n, (field, method, args) in enumerate((
            ("FurnitureHidden", "SetActorHiddenInGame", {"bNewHidden": False}),
            ("FurnitureDisabled", "SetActorEnableCollision", {"bNewActorEnableCollision": True}))):
        actor, _, done = g.loop(g.get(field))
        g.branch(valid(g, actor))
        g.run("Actor:" + method, actor, **args)
        g = g.fork(done, 500 * (n + 1))
        g.run(ARRAY + "Clear", TargetArray=g.get(field))
    season, _, done = g.loop(g.get("FurnitureSeasonal"))
    g.branch(valid(g, season))
    g.run(ARRAY + "AddUnique", TargetArray=g.get("Tags", "/Script/Engine.Actor", season), NewItem="seasonal")
    g = g.fork(done, 1500)
    g.run(ARRAY + "Clear", TargetArray=g.get("FurnitureSeasonal"))
    # Re-evaluate the current clock, including a date change in a shared room.
    # An explicit date (e.g. ApplySeasonAt in a test) stays pinned.
    refresh = furniture_interrupt.side(g)
    pc = refresh.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    raw = refresh.pure("Actor:GetComponentByClass", pc, ComponentClass=pp.class_path(SEASONS))
    clock = pp.cast_component(refresh, raw, SEASONS)
    refresh.branch(refresh.get("ClockDriven", pp.class_path(SEASONS), clock))
    refresh.set("CalendarDate", 0, pp.class_path(SEASONS), clock)
    refresh.run(pp.class_path(SEASONS) + ":ApplyClock", clock)
    tag(g, False)
    g.run(me + ":SetFurnitureItems", Hidden=False)
    g.run(me + ":SetFurnitureKitchen", Hidden=False)
    g.run(me + ":SetFurnitureMedia", Hidden=False)
    g.set("FurnitureOff", False)


def build(bp, me, settings, save):
    furniture_boxes.build(bp, me)
    tree_graphs(bp, me)
    furniture_items.build(bp)
    hide_graphs(bp, me)
    furniture_interrupt.build(bp)
    g, _ = pp.function(bp, "ShowFurniture")
    g.run(me + ":RestoreFurniture")
    g.run(save + ":SetSetting", Key=KEY, Value="true")

    # The interaction map (including the layout hub), entrance and patio stream independently.
    g, _ = pp.function(bp, "FurnitureLevelsReady", outputs=[("Ready", pp.BOOL)])
    packages = ("Interaction/Level_l1007_interaction", "Interaction/Level_kvarteret_interaction",
                "l1007-entre/Level_l1007-entre", "l1007-uteplats/Level_l1007-uteplats",
                "Nest/Level_Nest", "Sonos/Level_Sonos",
                "RiverFishing/Level_RiverFishing", "Laundry/Level_l1007_laundry",
                "Dishwasher/Level_l1007_dishwasher", "Lighting/Level_lighting",
                *("Kitchen/Level_l1007_" + name for name in (
                    "hob", "oven", "microwave", "coffee", "drinks", "toaster", "fruit")))
    for n, package in enumerate(packages):
        level = g.pure("GameplayStatics:GetStreamingLevel", PackageName="/Game/Lunden/Generated/" + package)
        g.fork(g.branch(valid(g, level)), n * 600 + 300).ret(Ready=False)
        g.fork(g.branch(g.pure("LevelStreaming:IsLevelVisible", target=level)), n * 600 + 600).ret(Ready=False)
    g.ret(Ready=True)

    # Release the old snapshots without committing a preference change when a map leaves.
    g, _ = pp.function(bp, "ForgetFurniture")
    g.branch(g.get("FurnitureReady"))
    g.set("FurnitureReady", False)
    g.branch(g.get("FurnitureOff"))
    g.run(me + ":RestoreFurniture")

    g, _ = pp.function(bp, "ToggleFurniture")
    g.branch(pp.out(g.run(me + ":FurnitureLevelsReady"), "Ready"))
    g.branch(valid(g, g.get("FurnitureHub")))
    g.branch(g.get("FurnitureReady"))
    g.branch(g.op("Not_PreBool", A=g.get("Editing", LAYOUT, g.get("FurnitureHub"))))
    g.branch(pp.out(g.run(me + ":PrepareFurnitureItems"), "Allowed"))
    g.branch(pp.out(g.run(me + ":PrepareFurnitureOff"), "Allowed"))
    g.set("FurnitureCameraCut", True)
    hide = g.branch(g.get("FurnitureOff"))
    g.run(me + ":ShowFurniture")
    g.run(me + ":RefreshLabels")
    h = g.fork(hide, 420)
    h.run(me + ":HideFurniture")
    h.run(save + ":SetSetting", Key=KEY, Value="false")
    h.run(me + ":RefreshLabels")

    # Wait for the streamed interaction level. Cache only its edit hub.
    g, _ = pp.function(bp, "CheckFurniture")
    wait = g.branch(pp.out(g.run(me + ":FurnitureLevelsReady"), "Ready"))
    g.fork(wait, 1000).run(me + ":ForgetFurniture")
    startup = g.branch(g.get("FurnitureReady"))
    stale = g.branch(valid(g, g.get("FurnitureHub")))
    g.fork(stale, 720).run(me + ":ForgetFurniture")
    g.branch(g.get("FurnitureOff"))
    g.run(me + ":HideFurniturePosters")
    g.branch(g.get("Editing", LAYOUT, g.get("FurnitureHub")))
    g.run(me + ":ShowFurniture")
    g.run(me + ":RefreshLabels")
    h = g.fork(startup, 460)
    piece = h.pure("GameplayStatics:GetActorOfClass", ActorClass=LAYOUT)
    h.branch(valid(h, piece))
    receiver = h.cast(piece, ["CastToActor"], u.Actor.static_class(), u.load_class(None, LAYOUT))
    h.set("FurnitureHub", h.get("Hub", LAYOUT, receiver))
    h.branch(valid(h, h.get("FurnitureHub")))
    shown = h.pure(settings + ":ReadFlag", result="Value", Key=KEY, Default=True)
    on = h.branch(h.op("Not_PreBool", A=shown))
    start = h.fork(on, 1400)
    start.run(me + ":InstallFurnitureBoxes")
    start.set("FurnitureReady", True)
    h.branch(pp.out(h.run(me + ":PrepareFurnitureItems"), "Allowed"))
    h.run(me + ":InstallFurnitureBoxes")
    h.set("FurnitureReady", True)
    h.run(me + ":HideFurniture")
