"""#2355: the shark fin you carry (the web's #1769: src/shark.js SharkFin, src/fishing.js addFin / landShark, keep.js `fins`),
part of BP_LundenRiverFishing (build_river_fishing.py).

SHARK.keepFins fins stand ready on the fishing level (`Fins`: the swimming fin's mesh, river-fish-shark-fin, scaled back to
SHARK.fin by shark-contract.json fin.meshScale, each with a grab box tagged `carry:river_fishing_fin_<n>` round the web's pick,
hidden while unused). They are ordinary carry items of the hand (fishing_hand.py fin_items: the web's POCKET has SharkFin):
taken, carried, stowed in the five places, put down and saved with the hand.

- AddFin(Take): Fishing.addFin: a free fin, else the oldest one neither in the hand nor in a place (the web removes the
  oldest lying about once more than keepFins are alive); laid by the feet (LandNearPlayer), shown, and with Take into the
  hand (BPC_LundenHand.TryTake), as landShark's fin.take(). The press that landed it is not a use of it (FinSwallow).
- FinSwallow(Held) -> Yes: called by UseCatch for a held thing that is no catch: the fin's own landing press (KeepFresh, as
  a catch's) or a use within river_fishing_keep.SETTLE s of its being taken into the hand is swallowed.
- TickFin: an unused fin waits hidden and out of reach; restores the fins once the hand has (RestoreFin).
- Save: the active player's KitchenValues keep fishing.fin.<n>.{used, id} and fishing.fin.next; the hand keeps where each lies
  or which place carries it. Återställ hemmet clears KitchenValues, so the fins are gone, as the web's reset drops keep.js.
"""

import json
from pathlib import Path

import unreal as u

import player_parts as pp
from river_fishing_input import ACTOR, HAND, ME, game_time, pawn, typed_component
from river_fishing_keep import LIBRARY, SAVE, SETTLE

CONTRACT_FILE = Path(__file__).resolve().parents[1] / "shark-contract.json"
ARRAY = "KismetArrayLibrary:"
MAP = "/Script/Engine.BlueprintMapLibrary:"
TEXT = "KismetStringLibrary:"
TAG = "river-fishing:fin"
MESH = "/Game/Lunden/Generated/river-fish/river-fish-shark-fin"  # (river_shark.py: the swimming fin, finGeometry(SHARK.fin x 1.15))
FIELDS = ("used", "id")
LAND_LIFT = 4.0  # cm: river_fishing_play.py LandNearPlayer lays a thing this far over the ground
METHODS = ("FinInHand", "FinSwallow", "SaveFin", "RestoreFin", "AddFin", "TickFin")
VARIABLES = {"Fins": pp.array(ACTOR), "FinBoxes": pp.array(ACTOR), "FinUsed": pp.array(pp.BOOL), "FinId": pp.array(pp.INT),
             "NextFinId": pp.INT, "FinLoaded": pp.BOOL, "FinProfile": pp.STRING, "FinIndex": pp.INT, "FinOldest": pp.INT,
             "FinTaken": pp.array(pp.REAL), "FinWasHeld": pp.array(pp.BOOL), "FinsAdded": pp.INT,
             "FinRest": pp.ROT, "FinLift": pp.REAL}
EDITABLE = ("Fins", "FinBoxes", "FinUsed", "FinId", "FinsAdded", "FinRest", "FinLift")


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))["fin"]


def item(g, name, index):
    return g.item(g.get(name), index)


def put(g, name, index, value):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=index, Item=value, bSizeToFit=True)


def hand(g):
    return typed_component(g, pawn(g), HAND)


def box_on(g, index, on):
    g.run("Actor:SetActorEnableCollision", item(g, "FinBoxes", index), bNewActorEnableCollision=on)


def last(g):
    return g.op("Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Fins")), B=1)


def key(g, index, field):
    return g.pure(TEXT + "Concat_StrStr", A=g.pure(TEXT + "Concat_StrStr", A="fishing.fin.", B=g.pure(TEXT + "Conv_IntToString", InInt=index)),
                  B="." + field)


def in_hand(bp):
    """FinInHand(Index) -> Yes: in the hand or in one of its places (as river_fishing_keep InHand)."""
    g, p = pp.function(bp, "FinInHand", [("Index", pp.INT)], [("Yes", pp.BOOL)])
    h = hand(g)
    slot = g.pure(ARRAY + "Array_Find", TargetArray=g.get("SlotActors", HAND, h), ItemToFind=item(g, "Fins", p["Index"]))
    found = g.op("GreaterEqual_IntInt", A=slot, B=0)
    filled = g.op("GreaterEqual_IntInt", A=g.item(g.get("SlotItems", HAND, h), g.op("Max", A=slot, B=0)), B=0)
    g.ret(Yes=g.op("BooleanAND", A=found, B=filled))


def swallow(bp):
    g, p = pp.function(bp, "FinSwallow", [("Held", ACTOR)], [("Yes", pp.BOOL)])
    g.set("FinIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("Fins"), ItemToFind=p["Held"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=g.get("FinIndex"), B=0)), 300).ret(Yes=False)
    fresh = g.op("BooleanAND", A=g.get("KeepFresh"),
                 B=g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=game_time(g), B=g.get("KeptAt")), B=1.5))
    settling = g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=game_time(g), B=item(g, "FinTaken", g.get("FinIndex"))), B=SETTLE)
    g.ret(Yes=g.op("BooleanOR", A=fresh, B=settling))


def save_fin(bp):
    g, _ = pp.function(bp, "SaveFin")
    g.branch(g.get("FinLoaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(TEXT + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("FinProfile")))
    row = g.get("KitchenValues", SAVE, saved)
    g.run(MAP + "Map_Add", TargetMap=row, Key="fishing.fin.next", Value=g.op("Conv_IntToDouble", InInt=g.get("NextFinId")))
    n, done = g.count(0, last(g))
    g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, n, "used"), Value=g.op("SelectFloat", A=1, B=0, bPickA=item(g, "FinUsed", n)))
    g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, n, "id"), Value=g.op("Conv_IntToDouble", InInt=item(g, "FinId", n)))
    g = g.fork(done, 700)
    g.run(LIBRARY + ":WriteSave", Save=saved)


def restore_fin(bp):
    """After the hand has restored where things lie (HomeReady): which fins are in the world, shown and in reach."""
    g, _ = pp.function(bp, "RestoreFin")
    h = hand(g)
    g.branch(g.get("HomeReady", HAND, h))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("FinProfile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    nxt = g.node_of(MAP + "Map_Find", TargetMap=row, Key="fishing.fin.next")
    g.set("NextFinId", g.op("Round", A=pp.out(nxt, "Value")))
    n, done = g.count(0, last(g))
    used_ = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, n, "used"))
    id_ = g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, n, "id"))
    used = g.op("Greater_DoubleDouble", A=pp.out(used_, "Value"), B=.5)
    put(g, "FinUsed", n, used)
    put(g, "FinId", n, g.op("Round", A=pp.out(id_, "Value")))
    put(g, "FinTaken", n, -10.0)
    put(g, "FinWasHeld", n, g.pure(ME + "FinInHand", result="Yes", Index=n))
    g.branch(used)
    g.branch(g.op("Not_PreBool", A=g.pure(ME + "FinInHand", result="Yes", Index=n)))
    g.run("Actor:SetActorHiddenInGame", item(g, "Fins", n), bNewHidden=False)
    box_on(g, n, True)
    finish = g.fork(done, 900)
    finish.set("FinLoaded", True)


def add_fin(bp):
    """AddFin(Take): Fishing.addFin, and with Take landShark's fin.take()."""
    g, p = pp.function(bp, "AddFin", [("Take", pp.BOOL)])
    g.set("FinIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("FinUsed"), ItemToFind=False))
    free = g.branch(g.op("Less_IntInt", A=g.get("FinIndex"), B=0))
    # every fin is in the world: the oldest (lowest serial) that is neither in the hand nor in a place goes
    g.set("FinOldest", 2147483647)
    n, done = g.count(0, last(g))
    g.branch(g.op("Not_PreBool", A=g.pure(ME + "FinInHand", result="Yes", Index=n)))
    g.branch(g.op("Less_IntInt", A=item(g, "FinId", n), B=g.get("FinOldest")))
    g.set("FinOldest", item(g, "FinId", n))
    g.set("FinIndex", n)
    g = g.fork(done, 700)
    start = g.named("Utilities|FlowControl|Sequence")
    g.step(start, exec_out="then_0")
    pp.link(free, pp.inp(start, "execute"))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("FinIndex"), B=0))
    i = g.get("FinIndex")
    put(g, "FinUsed", i, True)
    g.set("NextFinId", g.op("Add_IntInt", A=g.get("NextFinId"), B=1))
    put(g, "FinId", i, g.get("NextFinId"))
    g.set("FinsAdded", g.op("Add_IntInt", A=g.get("FinsAdded"), B=1))
    actor = item(g, "Fins", i)
    g.run(ME + "LandNearPlayer", Item=actor, Side=50)
    # (on its side, as Holdable.placeAt's rest pose, turned with the view; LandNearPlayer lays it upright LAND_LIFT cm up)
    yaw = g.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=g.pure("Actor:K2_GetActorRotation", target=actor))
    g.run("Actor:K2_SetActorLocationAndRotation", actor,
          NewLocation=g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=actor),
                           B=g.op("MakeVector", X=0, Y=0, Z=g.op("Subtract_DoubleDouble", A=g.get("FinLift"), B=LAND_LIFT))),
          NewRotation=g.op("ComposeRotators", A=g.get("FinRest"), B=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw)),
          bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=False)
    box_on(g, i, True)
    laid = g.branch(p["Take"])
    h = hand(g)
    g.set("HitActor", item(g, "FinBoxes", i), HAND, h)
    g.node_of(pp.class_path("/Game/Lunden/Player/BPC_LundenHand") + ":TryTake", target=h)
    # (the press that landed it must not also reach the hand's own use, which would lay it down again: FinSwallow)
    g.set("LastUse", game_time(g), HAND, h)
    g.set("KeepFresh", True)
    g.set("KeptAt", game_time(g))
    g.run(ME + "SaveFin")
    g.fork(laid, g.y + 300).run(ME + "SaveFin")


def tick_fin(bp):
    g, _ = pp.function(bp, "TickFin")
    loading = g.fork(g.branch(g.get("FinLoaded")), 250)
    loading.run(ME + "RestoreFin")
    n, _ = g.count(0, last(g))
    used = g.fork(g.branch(g.op("Not_PreBool", A=item(g, "FinUsed", n))), 300)
    g.run("Actor:SetActorHiddenInGame", item(g, "Fins", n), bNewHidden=True)
    box_on(g, n, False)
    g = used
    held = g.pure(ME + "FinInHand", result="Yes", Index=n)
    taken = g.fork(g.branch(g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=item(g, "FinWasHeld", n)))), g.y + 250)
    put(g, "FinTaken", n, game_time(g))
    step = g.named("Utilities|FlowControl|Sequence")
    g.step(step, exec_out="then_0")
    pp.link(taken.exec, pp.inp(step, "execute"))
    put(g, "FinWasHeld", n, held)


def build(bp):
    """After LandNearPlayer; before the kept catches' UseCatch (FinSwallow) and LandShark (AddFin)."""
    in_hand(bp)
    swallow(bp)
    save_fin(bp)
    restore_fin(bp)
    add_fin(bp)
    tick_fin(bp)


def place(spawner, home, depth):
    """SHARK.keepFins fin actors, hidden and out of reach until a fin is kept in one, each with a grab box (a visibility-only
    TriggerBox tagged carry:<id> round the web's pick, attached so it moves with the fin). Returns (fins, boxes)."""
    c = contract()
    mesh = u.EditorAssetLibrary.load_asset(MESH)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Build the river fish and the shark first: {MESH} is missing")
    home = home - u.Vector(0, 0, depth)
    s = float(c["meshScale"])
    fins, boxes = [], []
    for n, id_ in enumerate(c["ids"]):
        fin = spawner.spawn_actor_from_class(u.StaticMeshActor, home, u.Rotator())
        fin.set_actor_label(f"River fishing fin {n}")
        fin.tags = [u.Name(TAG), u.Name(f"{TAG}:{n}")]
        comp = fin.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        comp.set_collision_profile_name("NoCollision")
        fin.set_actor_scale3d(u.Vector(s, s, s))
        fin.set_actor_hidden_in_game(True)
        box = spawner.spawn_actor_from_class(u.TriggerBox, home + u.Vector(*c["grab"]["centre"]))
        box.set_actor_label(f"River fishing fin {n} grab")
        box.tags = [u.Name("carry:" + id_)]
        shape = box.get_component_by_class(u.BoxComponent)
        shape.set_mobility(u.ComponentMobility.MOVABLE)
        shape.set_box_extent(u.Vector(*c["grab"]["half"]))
        shape.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
        shape.set_editor_property("generate_overlap_events", False)
        shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        shape.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
        box.attach_to_actor(fin, u.Name(), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        box.set_actor_enable_collision(False)
        fins.append(fin)
        boxes.append(box)
    return fins, boxes, mesh


def properties():
    """FinRest / FinLift: the fin's rest pose (shark-contract.json fin.rest, Holdable's restPose: on its side)."""
    c = contract()["rest"]
    axes = c["axes"]
    rest = u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))
    return {"FinRest": rest, "FinLift": float(c["lift"])}
