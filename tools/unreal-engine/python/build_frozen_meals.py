"""Build Billys pan pizzas, Gorby's pirogs (#2933) and ice cream cones (#2341) out of the freezer (src/frozenmealmodels.js,
src/icecreammodels.js,
src/cooking.js dispense / eat, src/life.js open, src/microwave.js heatOne, src/config.js FROZEN_MEALS, MICROWAVE, ITEMS).

    run-python.ps1 tools/unreal-engine/python/build_frozen_meals.py [<measurements.json>] [--force | --check]

measurements.json interaction.frozenMeals (export-frozen-meals.js) carries FROZEN_MEALS.billys.count pizzas waiting at the Billys
box's home in the top freezer drawer and FROZEN_MEALS.gorbys.count pirogs at the Gorby's box's, each with its baked body parts
(the crust first, the pizza's top print) and its clear film, their held poses and grab boxes, the freezer's box, the plates,
MICROWAVE.heat / clock, the bites, colours and the web's texts. This builder copies the imported l1007-frozen-meals level to
Generated/Kitchen/Level_l1007_frozen_meals and gives it one BP_LundenFrozenMeals actor:

- E with an empty hand on a box put down outside the freezer takes one wrapped piece into the hand (dispense; the web opens the
  box first, Unreal treats a box outside the freezer as open, as the sausage pack). Empty: "Billys-kartongen är tom".
- E with the piece in the hand and no place in view: a wrapped piece is unwrapped (src/life.js open, `unwrap`; the film does
  not go back on); a frozen one refuses ("Pizzan är djupfryst – värm den först"); a warmed one is bitten: four bites for the
  pizza, three for the pirog, each shorter, the last eats it (src/cooking.js eat).
- The piece in the hand, E on a plate: onto the plate's middle (src/life.js putOn), riding it (also into and out of the
  microwave and round on its turntable); the plate is used (BPC_LundenDishes.Soil 1). E with an empty hand takes it off.
- On a plate standing on the running microwave's turntable (BP_LundenMicrowave.Live), an unwrapped piece gathers heat:
  MICROWAVE.clock display seconds per second, "varm" at heat.warm (eatable), "het" at hot, "bränd" at burn (heatOne; capped
  at burn + 30). While below warm it looks frosty (src/frozenmealmodels.js look: the crust towards the frost colour by
  FROZEN_MEALS.frost, the top by 0.6 of it).
- A bite of a piece taken from a plate leaves that plate dirty (src/cooking.js eat: crumbs, #383). No web task counts the
  frozen meals (src/tasks.js), so no CompleteGoal is called.
- Ice cream cones (#2341): the box hands out vanilla, strawberry, chocolate in turn (the web asks which; deviation). E with
  no place takes the paper off, then four bites: the swirl, the scoop and at last the waffle shrink as in the web. A cone is
  eaten frozen and the microwave leaves it alone.
Save (KitchenValues, the web saves the life items with their place, pkg and machine): l1007.frozen.p<i>.state (0 in its box,
1 out, 2 on a plate, 3 eaten), .open, .heat, .bites, .plate (+1), .from (+1). The boxes' counts follow from the states. The
hand's own save keeps the places. Build after build_microwave.py, before build_hand.py.
#2341 (the shared room, unreal/Launcher/SharedLife.cs `fm` rows): the pizzas, pirogs and ice cream cones out of their boxes
(in the hand, on a plate, lying loose; unwrapped, heat and bites) and the boxes' counts follow the room's rows; the game tells
what it has five times a second when it changed (`shared fm`). A cone's flavour is its place among the cones (the export's
CONE_TYPES in turn): on the wire it is kind 2 + flavour, so a room's chocolate cone takes one of the game's chocolate ones.
#3172 (frozen-box-contract.json from frozen-box-contract.mjs): a box outside the freezer stands open as the web's box().show:
its lid (the export's hinge part) turned by the web's angle, and the Billys / Gorby's pieces still in it shown wrapped at
the web's slots inside (ShowBoxes, InBox; the ice cream box only opens its lid: the web's miniature stand-in cones are not
exported). Taking one rustles (sfx.rustle, the waste's baked wave), a bite chews (sfx.chew at 0.7, the hob's baked wave).
PieceName(Index) is the web's namer ("den inplastade pizzan", "den frysta pizzan", "den varma pizzan (het)").
Not ported: the eating animation, the crumbs on the surface under a bite (#2900's crumbs); Unreal's HUD names no held piece
(E's simple actions show no prompt, #3154), so PieceName has no place on screen yet.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import shared_mouth  # #3224
import say_hud  # noqa: E402
import source_parts  # noqa: E402  #3334
import tracked_assets  # noqa: E402
from build_pilot_doors import attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_network import join as join_text  # noqa: E402  #2341: the shared room's frozen meals
from build_network_peers import local_value, split as split_text, string_eq  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenFrozenMeals"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_frozen_meals"
MICROWAVE = "/Game/Lunden/Kitchen/BP_LundenMicrowave"
VISIBILITY = "/Game/Lunden/Generated/Interaction/BFL_LundenCurtainLighting"  # build_curtains.py IsLampVisible (an actor shown)
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"  # #2341: the shared room's table and commands
ROOM = pp.class_path(ROOM_PATH)
SHARED_KINDS = 3  # #2341: KINDS shared with the room (SharedLife.FrozenBoxes: billys, gorbys, the cones' box)
CONE, FLAVOURS = 2, 3  # #2341: KINDS.index("cone"); export-frozen-meals.js CONE_TYPES (the wire's kinds 2, 3, 4)
HEAT_STEP = 5  # SharedLife.FrozenHeatStep: heat on the wire in steps (MICROWAVE.heat warm / hot / burn are steps)
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
KL, AL, K = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic)
KEY = "l1007.frozen.p"
KINDS = ("billys", "gorbys", "cone")
LIFT_CM = 8.0  # a piece taken out of its box appears this far over it before the hand takes it (as the sausage)
PLATE_LIFT = 0.7  # cm: src/lifemodels.js plate anchors[0] (the middle spot over the plate's foot, as build_hob.py)
PLATE_AIM = 6.0  # cm: the view ray this close to a piece on a plate takes the piece (*guess*, within the 13 cm piece)
ON_TURNTABLE = 4.0  # cm: a plate this close to the turntable's spot stands in the microwave (build_microwave.py)
SAVE_EVERY = 5.0  # s: heating is checkpointed this often (*guess*, as the sausages' grilling)
CONTRACT = Path(__file__).resolve().parents[1] / "frozen-box-contract.json"  # #3172 (frozen-box-contract.mjs)
RUSTLE = "/Game/Lunden/Generated/Kitchen/Audio/SW_LundenWasteRustle"  # #3172: sfx.rustle (waste_audio.py, build_waste.py)
CHEW = "/Game/Lunden/Generated/Kitchen/HobAudio/SW_LundenHobChew"  # #3172: sfx.chew (hob_audio.py, build_hob.py)
CHEW_K = 0.7  # src/cooking.js eat: sfx.chew(where, 0.7)
FUNCTIONS = ("Refuse", "FindFixtures", "Held", "Inside", "PieceOf", "FirstIn", "PlateActor", "SoilPlate", "Ride", "SaveMeals",
             "RestoreMeals", "UseFrozenMeals", "EatFrozenMeals", "TickMeals", "ShowBoxes", "InBox", "Sound", "PieceName",
             "FrozenReport", "ShareFrozen", "ApplySharedFrozen", "SyncSharedFrozen")


def microwave_class():
    cls = u.load_class(None, pp.class_path(MICROWAVE))
    if not cls:
        raise RuntimeError("Build BP_LundenMicrowave (build_microwave.py) before the frozen meals")
    return cls


def variables(micro):
    return {
        "Pieces": pp.array(ACTOR), "PBoxes": pp.array(ACTOR), "Wraps": pp.array(ACTOR), "PKind": pp.array(pp.INT),
        "Parts": pp.array(ACTOR), "PartOf": pp.array(pp.INT), "PartTop": pp.array(pp.BOOL), "Mids": pp.array(MID),
        "PartWraps": pp.array(pp.BOOL), "PartShape": pp.array(pp.INT), "ShapeShow": pp.array(pp.BOOL),
        "ShapeScale": pp.array(pp.VEC), "ShapePos": pp.array(pp.VEC), "KindCooks": pp.array(pp.BOOL),
        "PState": pp.array(pp.INT), "POpen": pp.array(pp.INT), "PHeat": pp.array(pp.REAL), "PBites": pp.array(pp.INT),
        "PPlate": pp.array(pp.INT), "PFrom": pp.array(pp.INT), "PShown": pp.array(pp.BOOL),
        "BoxTags": pp.array(pp.NAME), "BoxBoxes": pp.array(ACTOR), "Boxes": pp.array(ACTOR),
        "KindBites": pp.array(pp.INT), "Crusts": pp.array(COLOR), "EmptyTexts": pp.array(pp.STRING), "CookTexts": pp.array(pp.STRING),
        "PlateTags": pp.array(pp.NAME), "PlateIds": pp.array(pp.STRING), "PlateBoxes": pp.array(ACTOR),
        "FreezerMin": pp.VEC, "FreezerMax": pp.VEC, "Frost": pp.REAL, "FrostColour": COLOR,
        "Warm": pp.REAL, "Hot": pp.REAL, "Burn": pp.REAL, "Clock": pp.REAL,
        "Microwave": pp.BP.get_object_reference_type(micro),
        "Microwaved": pp.INT, "Unwraps": pp.INT, "Heating": pp.BOOL, "Was": pp.REAL, "Busy": pp.BOOL,
        "LastRefusal": pp.STRING, "Profile": pp.STRING, "Loaded": pp.BOOL, "NextSave": pp.REAL,
        # #2341: the shared room's frozen meals (unreal/Launcher/SharedLife.cs): its rows live, the rev shown, the report last sent
        "ShareLive": pp.BOOL, "ShareRevText": pp.STRING, "ShareSent": pp.STRING, "ShareCommand": pp.STRING, "SharePacket": pp.STRING,
        "ShareText": pp.STRING, "ShareRows": pp.array(pp.STRING), "ShareRevRow": pp.INT, "ShareOrder": pp.array(pp.INT),
        "ShareW": pp.INT, "ShareAt": pp.INT, "ShareLeft": pp.array(pp.INT), "ShareApplied": pp.INT, "ShareShared": pp.INT,
        # #3172: the boxes open (their hinges, the lid's turn), the pieces left shown in them, the rustle and the chew, the names
        "HingeTags": pp.array(pp.NAME), "Hinges": pp.array(ACTOR), "LidPitch": pp.REAL, "BoxOpen": pp.array(pp.BOOL),
        "SlotPos": pp.array(pp.VEC), "SlotFirst": pp.array(pp.INT), "SlotCount": pp.array(pp.INT), "BoxRank": pp.array(pp.INT),
        "PInBox": pp.array(pp.BOOL), "RustleSound": pp.BP.get_object_reference_type(u.SoundBase),
        "ChewSound": pp.BP.get_object_reference_type(u.SoundBase), "Rustles": pp.INT, "Chews": pp.INT,
        "WrappedNames": pp.array(pp.STRING), "FrozenNames": pp.array(pp.STRING), "HotNames": pp.array(pp.STRING),
        "HotWord": pp.STRING, "BurntWord": pp.STRING,
    }


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def either(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanOR", A=first, B=other)
    return first


def same(g, a, b):
    return g.op("EqualEqual_ObjectObject", A=a, B=b)


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def parent(g, actor):
    return g.pure("Actor:GetAttachParentActor", target=actor)


def join(g, *pins):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def due(g, var, every=1.0):
    """#3318: continue at most once per `every` game seconds (sets `var`, the next allowed time); returns the skip pin.
    A fixture that never streams in (or was eaten, or removed) was searched for on every tick, a scan of the whole world."""
    now = g.pure("GameplayStatics:GetTimeSeconds")
    skip = g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get(var)))
    g.set(var, g.op("Add_DoubleDouble", A=now, B=every))
    return skip


def put(g, array, index, value):
    g.run(AL + "Array_Set", TargetArray=g.get(array), Index=index, Item=value, bSizeToFit=False)


def key(g, index, field):
    return g.pure(KL + "Concat_StrStr", A=g.pure(KL + "Concat_StrStr", A=KEY, B=g.pure(KL + "Conv_IntToString", InInt=index)),
                  B="." + field)


def helpers(bp, me):
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # (#2874: on the badge line, the web's life.say)

    # FindFixtures(): the two boxes (their grab boxes by tag, the things their parents), the plates' grab boxes (one per
    # PlateIds row, an unfound one None so the rows keep their places), the microwave and, once, the parts' dynamic
    # materials. The tick asks again until the boxes and the microwave are there.
    g, _ = pp.function(bp, "FindFixtures")
    g.run(AL + "Array_Clear", TargetArray=g.get("BoxBoxes"))
    g.run(AL + "Array_Clear", TargetArray=g.get("Boxes"))
    tag, _, done = g.loop(g.get("BoxTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(AL + "Array_Length", TargetArray=found), B=0))
    g.run(AL + "Array_Add", TargetArray=g.get("BoxBoxes"), NewItem=g.item(found, 0))
    g.run(AL + "Array_Add", TargetArray=g.get("Boxes"), NewItem=parent(g, g.item(found, 0)))
    g.exec = done
    g.run(AL + "Array_Clear", TargetArray=g.get("PlateBoxes"))
    tag, _, done = g.loop(g.get("PlateTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.run(AL + "Array_Add", TargetArray=g.get("PlateBoxes"), NewItem=g.item(found, 0))
    g.exec = done
    g.run(AL + "Array_Clear", TargetArray=g.get("Hinges"))  # #3172: the lids' hinges (None where a box has none)
    tag, _, done = g.loop(g.get("HingeTags"))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.run(AL + "Array_Add", TargetArray=g.get("Hinges"), NewItem=g.item(found, 0))
    g.exec = done
    g.set("Microwave", g.cast(g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(MICROWAVE)), ["CastToActor"],
                              u.Actor.static_class(), microwave_class()))
    g.branch(ieq(g, g.pure(AL + "Array_Length", TargetArray=g.get("Mids")), 0))
    part, _, done = g.loop(g.get("Parts"))
    mesh = g.cast(part, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    component = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh)
    g.run(AL + "Array_Add", TargetArray=g.get("Mids"),
          NewItem=g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=component, ElementIndex=0))
    g.exec = done

    # Held(Thing): in the hand (attached to the camera)
    g, p = pp.function(bp, "Held", [("Thing", ACTOR)], [("Yes", pp.BOOL)])
    missing = g.branch(valid(g, p["Thing"]))
    g.ret(Yes=same(g, parent(g, p["Thing"]), g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)))
    g.fork(missing, 300).ret(Yes=False)

    # Inside(Location, Min, Max): within the freezer's box
    g, p = pp.function(bp, "Inside", [("Location", pp.VEC), ("Min", pp.VEC), ("Max", pp.VEC)], [("Yes", pp.BOOL)], pure=True)
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Location"])
    lo = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Min"])
    hi = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Max"])
    g.ret(Yes=both(g, *[g.op("InRange_FloatFloat", Value=pp.out(at, k), Min=pp.out(lo, k), Max=pp.out(hi, k), InclusiveMin=True,
                                  InclusiveMax=True) for k in "XYZ"]))

    # PieceOf(Thing) -> Index: the piece whose root it is, or -1
    g, p = pp.function(bp, "PieceOf", [("Thing", ACTOR)], [("Index", pp.INT)])
    thing, i, done = g.loop(g.get("Pieces"))
    g.branch(both(g, valid(g, p["Thing"]), same(g, thing, p["Thing"])))
    g.ret(Index=i)
    g.exec = done
    g.ret(Index=-1)

    # FirstIn(Kind) -> Index: the first piece of that kind still in its box (state 0), or -1
    g, p = pp.function(bp, "FirstIn", [("Kind", pp.INT)], [("Index", pp.INT)])
    state, i, done = g.loop(g.get("PState"))
    g.branch(both(g, ieq(g, state, 0), ieq(g, g.item(g.get("PKind"), i), p["Kind"])))
    g.ret(Index=i)
    g.exec = done
    g.ret(Index=-1)

    # PlateActor(Index) -> Plate: the plate thing of that PlateIds row (the parent of its grab box), or None
    g, p = pp.function(bp, "PlateActor", [("Index", pp.INT)], [("Plate", ACTOR)])
    inside = g.branch(g.op("InRange_IntInt", Value=p["Index"], Min=0, InclusiveMin=True, InclusiveMax=False,
                           Max=g.pure(AL + "Array_Length", TargetArray=g.get("PlateBoxes"))))
    box = g.item(g.get("PlateBoxes"), p["Index"])
    missing = g.branch(valid(g, box))
    g.ret(Plate=parent(g, box))
    g.fork(missing, 300).ret(Plate=None)
    g.fork(inside, 450).ret(Plate=None)

    # SoilPlate(Index, Level): BPC_LundenDishes on the player's pawn (its Soil: used 1, dirty 2, never cleaner)
    g, p = pp.function(bp, "SoilPlate", [("Index", pp.INT), ("Level", pp.INT)])
    g.branch(g.op("GreaterEqual_IntInt", A=p["Index"], B=0))
    dishes = g.pure("Actor:GetComponentByClass", target=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    g.branch(valid(g, dishes))
    typed = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed, Id=g.item(g.get("PlateIds"), p["Index"]), Level=p["Level"])

    # Ride(Thing, Parent, Location, Rotation): lying on a plate, a child of it at its middle (as build_sausages.py Ride)
    g, p = pp.function(bp, "Ride", [("Thing", ACTOR), ("Parent", ACTOR), ("Location", pp.VEC), ("Rotation", pp.ROT)])
    g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=p["Thing"])))
    other = g.branch(g.op("NotEqual_ObjectObject", A=parent(g, p["Thing"]), B=p["Parent"]))
    g.run("Actor:K2_AttachToActor", target=p["Thing"], ParentActor=p["Parent"], LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    join(g, g.exec, other)
    g.run("Actor:K2_SetActorRelativeLocation", target=p["Thing"], NewRelativeLocation=p["Location"], bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=p["Thing"], NewRelativeRotation=p["Rotation"], bSweep=False, bTeleport=True)


def box_functions(bp, me):
    """#3172: the boxes standing open (src/frozenmealmodels.js box().show), the rustle and the chew, the web's names."""
    # Sound(Kind, At): 0 sfx.rustle (src/cooking.js dispense), 1 sfx.chew at CHEW_K (eat); counted for the tests
    g, p = pp.function(bp, "Sound", [("Kind", pp.INT), ("At", pp.VEC)])
    chew = g.branch(ieq(g, p["Kind"], 0))
    g.set("Rustles", g.op("Add_IntInt", A=g.get("Rustles"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("RustleSound"), Location=p["At"], VolumeMultiplier=1.0)
    c = g.fork(chew, 300)
    c.set("Chews", c.op("Add_IntInt", A=c.get("Chews"), B=1))
    c.run("GameplayStatics:PlaySoundAtLocation", Sound=c.get("ChewSound"), Location=p["At"], VolumeMultiplier=CHEW_K)

    # ShowBoxes(): a box outside the freezer is open (Unreal's rule for dispense): its lid turned up about the hinge
    # (hinge.rotation.z = open ? -1.9 : 0, the web's z being Unreal's Y: a pitch), and its count of pieces shown restarts
    g, _ = pp.function(bp, "ShowBoxes")
    _, k, done = g.loop(g.get("Boxes"))
    thing = g.item(g.get("Boxes"), k)
    open_ = both(g, valid(g, thing), g.op("Not_PreBool", A=g.pure(me + ":Inside", result="Yes", Location=g.pure(
        "Actor:K2_GetActorLocation", target=thing), Min=g.get("FreezerMin"), Max=g.get("FreezerMax"))))
    put(g, "BoxOpen", k, open_)
    put(g, "BoxRank", k, 0)
    g.branch(g.op("Less_IntInt", A=k, B=g.pure(AL + "Array_Length", TargetArray=g.get("Hinges"))))
    hinge = g.item(g.get("Hinges"), k)
    g.branch(valid(g, hinge))
    g.run("Actor:K2_SetActorRelativeRotation", target=hinge, NewRelativeRotation=g.op(
        "MakeRotator", Roll=0, Yaw=0, Pitch=g.op("SelectFloat", A=g.get("LidPitch"), B=0, bPickA=g.item(g.get("BoxOpen"), k))),
        bSweep=False, bTeleport=True)
    g.exec = done

    # InBox(Index): a piece still in an open, shown box lies wrapped at its slot in it (the web's piece i < amount, in order);
    # out of it, or the box shut, it leaves the box (hidden in it, as before)
    g, p = pp.function(bp, "InBox", [("Index", pp.INT)])
    i = p["Index"]
    kind = g.item(g.get("PKind"), i)
    box = g.item(g.get("Boxes"), kind)
    root = g.item(g.get("Pieces"), i)
    shown = both(g, ieq(g, g.item(g.get("PState"), i), 0), g.item(g.get("BoxOpen"), kind),
                 g.op("Greater_IntInt", A=g.item(g.get("SlotCount"), kind), B=0))
    if pp.ASSETS.does_asset_exist(VISIBILITY):  # (a pocketed box is hidden: so are its pieces)
        shown = both(g, shown, g.pure(pp.class_path(VISIBILITY) + ":IsLampVisible", result="Visible", Lamp=box))
    out = g.branch(shown)
    rank = g.item(g.get("BoxRank"), kind)
    put(g, "BoxRank", kind, g.op("Add_IntInt", A=rank, B=1))
    full = g.branch(g.op("Less_IntInt", A=g.op("Subtract_IntInt", A=g.item(g.get("BoxRank"), kind), B=1), B=g.item(g.get("SlotCount"), kind)))
    put(g, "PInBox", i, True)
    put(g, "PShown", i, True)
    other = g.branch(g.op("NotEqual_ObjectObject", A=parent(g, root), B=box))
    g.run("Actor:K2_AttachToActor", target=root, ParentActor=box, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    join(g, g.exec, other)
    slot = g.item(g.get("SlotPos"), g.op("Add_IntInt", A=g.item(g.get("SlotFirst"), kind),
                                          B=g.op("Subtract_IntInt", A=g.item(g.get("BoxRank"), kind), B=1)))
    g.run("Actor:K2_SetActorRelativeLocation", target=root, NewRelativeLocation=slot, bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=root, NewRelativeRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0),
          bSweep=False, bTeleport=True)
    # not in an open box: off it (KeepWorld), where it was
    o = g.fork(out, 600)
    join(o, o.exec, full)
    put(o, "PInBox", i, False)
    o.branch(both(o, valid(o, box), same(o, parent(o, root), box)))
    o.run("Actor:K2_DetachFromActor", target=root, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")

    # PieceName(Index) -> Name: the web's namer (src/cooking.js wrappedName / hotName / frozenName, src/microwave.js
    # nameHeated: " (het)", " (bränd)" after the hot name); a cone has none here ("")
    g, p = pp.function(bp, "PieceName", [("Index", pp.INT)], [("Name", pp.STRING)], pure=True)
    i = p["Index"]
    kind = g.item(g.get("PKind"), i)
    heat = g.item(g.get("PHeat"), i)
    warm = both(g, g.item(g.get("KindCooks"), kind), g.op("GreaterEqual_DoubleDouble", A=heat, B=g.get("Warm")))
    word = g.op("SelectString", A=g.get("BurntWord"), B=g.op("SelectString", A=g.get("HotWord"), B="",
                bPickA=g.op("GreaterEqual_DoubleDouble", A=heat, B=g.get("Hot"))), bPickA=g.op("GreaterEqual_DoubleDouble", A=heat, B=g.get("Burn")))
    hot = g.op("SelectString", A=g.pure(KL + "Concat_StrStr", A=g.item(g.get("HotNames"), kind), B=g.pure(
        KL + "Concat_StrStr", A=" (", B=g.pure(KL + "Concat_StrStr", A=word, B=")"))), B=g.item(g.get("HotNames"), kind),
        bPickA=g.pure(KL + "NotEqual_StrStr", A=word, B=""))
    name = g.op("SelectString", A=g.item(g.get("WrappedNames"), kind), B=g.op("SelectString", A=hot, B=g.item(g.get("FrozenNames"), kind),
                bPickA=warm), bPickA=ieq(g, g.item(g.get("POpen"), i), 0))
    g.ret(Name=name)


FIELDS = (("PState", "state", pp.INT, 0), ("POpen", "open", pp.INT, 0), ("PHeat", "heat", pp.REAL, 0), ("PBites", "bites", pp.INT, 0),
          ("PPlate", "plate", pp.INT, 1), ("PFrom", "from", pp.INT, 1))


def save_functions(bp, me):
    g, _ = pp.function(bp, "SaveMeals")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    row = g.get("KitchenValues", SAVE, saved)
    _, i, done = g.loop(g.get("Pieces"))
    for var, field, kind, shift in FIELDS:
        value = g.item(g.get(var), i)
        if shift:
            value = g.op("Add_IntInt", A=value, B=shift)  # (0: none)
        number = value if kind == pp.REAL else g.op("Conv_IntToDouble", InInt=value)
        g.run(MAP + "Map_Add", TargetMap=row, Key=key(g, i, field), Value=number)
    g.exec = done
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # RestoreMeals(): what the profile kept (missing = in its box, wrapped, frozen, whole)
    g, _ = pp.function(bp, "RestoreMeals")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    row = g.get("KitchenValues", SAVE, saved)
    _, i, done = g.loop(g.get("Pieces"))
    for var, field, kind, shift in FIELDS:
        value = pp.out(g.node_of(MAP + "Map_Find", TargetMap=row, Key=key(g, i, field)), "Value")
        if kind == pp.INT:
            value = g.op("Round", A=value)
            if shift:
                value = g.op("Subtract_IntInt", A=value, B=shift)
        put(g, var, i, value)
    g.exec = done
    g.set("Loaded", True)


def use(bp, me):
    g, p = pp.function(bp, "UseFrozenMeals", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT),
                        ("GrabOverride", ACTOR)])
    hit, held, has = p["Hit"], p["Held"], p["HasHeld"]
    landed = g.branch(valid(g, hit))
    g.fork(landed, 300).ret(Used=False)
    # 0. an empty hand aimed at a plate within PLATE_AIM of a piece lying on it: the piece, not the plate (as the egg,
    #    build_hob.py); further out the plate is taken with the piece riding it
    plate = g.pure(AL + "Array_Find", TargetArray=g.get("PlateBoxes"), ItemToFind=hit)
    z = g.branch(both(g, g.op("Not_PreBool", A=has), g.op("GreaterEqual_IntInt", A=plate, B=0)))
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    ahead = g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam))
    root, i, done = g.loop(g.get("Pieces"))
    g.branch(both(g, ieq(g, g.item(g.get("PState"), i), 2), ieq(g, g.item(g.get("PPlate"), i), plate)))
    rel = g.op("Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=root),
               B=g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=rel, B=g.op("Multiply_VectorFloat", A=ahead,
                                                                         B=g.op("Dot_VectorVector", A=rel, B=ahead))))
    g.branch(g.op("Less_DoubleDouble", A=across, B=PLATE_AIM))
    g.ret(Used=False, GrabOverride=g.item(g.get("PBoxes"), i))
    g.exec = done
    join(g, g.exec, z)
    y = 500
    # 1. an empty hand on a box put down outside the freezer: one wrapped piece into the hand (src/cooking.js dispense)
    for k in range(len(KINDS)):
        a = g.branch(both(g, g.op("Not_PreBool", A=has), g.op("Greater_IntInt", B=k, A=g.pure(AL + "Array_Length",
                                                                                              TargetArray=g.get("BoxBoxes")))))
        b = g.branch(same(g, hit, g.item(g.get("BoxBoxes"), k)))
        thing = g.item(g.get("Boxes"), k)
        stored = g.branch(both(g, valid(g, thing), g.op("Not_PreBool", A=valid(g, parent(g, thing)))))
        inside = g.branch(g.op("Not_PreBool", A=g.pure(me + ":Inside", result="Yes", Location=g.pure("Actor:K2_GetActorLocation", target=thing),
                                              Min=g.get("FreezerMin"), Max=g.get("FreezerMax"))))
        index = pp.out(g.node_of(me + ":FirstIn", Kind=k), "Index")
        left = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
        put(g, "PState", index, 1)
        put(g, "POpen", index, 0)
        put(g, "PHeat", index, 0.0)
        put(g, "PBites", index, 0)
        put(g, "PPlate", index, -1)
        put(g, "PFrom", index, -1)
        root = g.item(g.get("Pieces"), index)
        g.run("Actor:K2_SetActorLocation", target=root, NewLocation=g.op("Add_VectorVector", A=g.pure(
            "Actor:K2_GetActorLocation", target=thing), B=g.op("MakeVector", X=0, Y=0, Z=LIFT_CM)), bSweep=False, bTeleport=True)
        g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=1, Y=1, Z=1))
        g.run(me + ":Sound", Kind=0, At=g.pure("Actor:K2_GetActorLocation", target=thing))  # #3172: sfx.rustle
        g.run(me + ":SaveMeals")
        g.ret(Used=False, GrabOverride=g.item(g.get("PBoxes"), index))
        r = g.fork(left, y + 150)
        r.run(me + ":Refuse", Text=r.item(r.get("EmptyTexts"), k))
        r.ret(Used=True)
        miss = g.at(g.g.add_branch_node())  # (any "no" above: the next kind)
        pp.feed(miss, "Condition", True)
        for pin in (a, b, stored, inside):
            pp.link(pin, pp.inp(miss, "execute"))
        y += 450
        g.exec = pp.out(miss, "then")
    # 2. a piece in the hand, E on a plate: onto its middle (src/life.js putOn); it rides the plate, which is used
    i = pp.out(g.node_of(me + ":PieceOf", Thing=held), "Index")
    c = g.branch(both(g, has, g.op("GreaterEqual_IntInt", A=i, B=0)))
    plate = g.pure(AL + "Array_Find", TargetArray=g.get("PlateBoxes"), ItemToFind=hit)
    d = g.branch(g.op("GreaterEqual_IntInt", A=plate, B=0))
    thing = pp.out(g.node_of(me + ":PlateActor", Index=plate), "Plate")
    e = g.branch(valid(g, thing))
    put(g, "PState", i, 2)
    put(g, "PPlate", i, plate)
    g.run(me + ":SoilPlate", Index=plate, Level=1)
    g.run(me + ":SaveMeals")
    frame = g.pure("Actor:GetTransform", target=thing)
    g.ret(Used=False, Place=True, PlaceLocation=g.op("TransformLocation", T=frame, Location=g.op("MakeVector", X=0, Y=0, Z=PLATE_LIFT)),
          PlaceRotation=g.pure("Actor:K2_GetActorRotation", target=thing))
    for pin, yy in ((e, y + 150), (d, y + 300), (c, y + 450)):
        g.fork(pin, yy).ret(Used=False)


def eat(bp, me):
    """EatFrozenMeals(Held) -> Used, Gone: the held piece's own action (src/life.js open, src/cooking.js eat)."""
    g, p = pp.function(bp, "EatFrozenMeals", [("Held", ACTOR)], [("Used", pp.BOOL), ("Gone", pp.BOOL), ("Bit", pp.BOOL)])
    i = pp.out(g.node_of(me + ":PieceOf", Thing=p["Held"]), "Index")
    other = g.branch(g.op("GreaterEqual_IntInt", A=i, B=0))
    # wrapped: unwrap it ("packa upp pizzan"; the film does not go back on)
    wrapped = g.branch(g.op("NotEqual_IntInt", A=g.item(g.get("POpen"), i), B=0))
    # frozen: "Pizzan är djupfryst – värm den först" (needsCooking, machine.cooked from heat >= warm)
    frozen = g.branch(either(g, g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("PHeat"), i), B=g.get("Warm")),
                             g.op("Not_PreBool", A=g.item(g.get("KindCooks"), g.item(g.get("PKind"), i)))))  # (a cone is eaten cold)
    kind = g.item(g.get("PKind"), i)
    put(g, "PBites", i, g.op("Add_IntInt", A=g.item(g.get("PBites"), i), B=1))
    g.run(me + ":Sound", Kind=1, At=g.pure("Actor:K2_GetActorLocation", target=p["Held"]))  # #3172: sfx.chew(where, 0.7)
    g = shared_mouth.send(g, "bite")  # #3224: src/cooking.js eat: sfx.mouth('bite')
    g.run(me + ":SoilPlate", Index=g.item(g.get("PFrom"), i), Level=2)  # (the plate it was taken from: crumbs, dirty)
    left = g.branch(g.op("Less_IntInt", A=g.item(g.get("PBites"), i), B=g.item(g.get("KindBites"), kind)))
    g.run(me + ":SaveMeals")
    g.ret(Used=True, Bit=True)
    e = g.fork(left, 500)
    put(e, "PState", i, 3)
    e.run(me + ":SaveMeals")
    e.ret(Used=True, Gone=True)
    r = g.fork(frozen, 700)
    r.run(me + ":Refuse", Text=r.item(r.get("CookTexts"), r.item(r.get("PKind"), i)))
    r.ret(Used=True)
    w = g.fork(wrapped, 900)
    put(w, "POpen", i, 1)
    w.set("Unwraps", w.op("Add_IntInt", A=w.get("Unwraps"), B=1))
    w.run(me + ":SaveMeals")
    w.ret(Used=True)
    g.fork(other, 1100).ret(Used=False)


def tick(bp, me, micro):
    mp = micro.get_path_name()
    g, p = pp.function(bp, "TickMeals", [("Delta", pp.REAL)])

    def ready(h):
        return both(h, ieq(h, h.pure(AL + "Array_Length", TargetArray=h.get("Boxes")), len(KINDS)), valid(h, h.get("Microwave")),
                    h.op("Greater_IntInt", A=h.pure(AL + "Array_Length", TargetArray=h.get("Mids")), B=0))
    missing = g.branch(ready(g))
    f = g.fork(missing, 2400)
    later = due(f, "FindAt")
    f.run(me + ":FindFixtures")
    join(g, g.exec, f.exec, later)
    g.branch(ready(g))  # (the levels stream in their own order: nothing until all are there)
    g.run(me + ":ShowBoxes")  # #3172
    g.set("Heating", False)
    live = g.get("Live", mp, g.get("Microwave"))
    root, i, done = g.loop(g.get("Pieces"))
    held = g.pure(me + ":Held", result="Yes", Thing=root)
    # taken off its plate into the hand (src/life.js take): out, remembering the plate (crumbs on it when bitten)
    taken = g.branch(both(g, ieq(g, g.item(g.get("PState"), i), 2), held))
    put(g, "PState", i, 1)
    put(g, "PFrom", i, g.item(g.get("PPlate"), i))
    put(g, "PPlate", i, -1)
    g.run(me + ":SaveMeals")
    join(g, g.exec, taken)
    state = g.item(g.get("PState"), i)
    put(g, "PShown", i, either(g, ieq(g, state, 1), ieq(g, state, 2)))
    g.run(me + ":InBox", Index=i)  # #3172: or wrapped in its open box
    # on a plate: it lies on its middle (riding it into the microwave and round on the turntable); hidden with the plate
    # (a pocketed plate); on the running microwave's turntable an unwrapped piece warms (src/microwave.js heatOne)
    lying = g.branch(ieq(g, g.item(g.get("PState"), i), 2))
    plate = pp.out(g.node_of(me + ":PlateActor", Index=g.item(g.get("PPlate"), i)), "Plate")
    found = g.branch(valid(g, plate))
    g.run(me + ":Ride", Thing=root, Parent=plate, Location=g.op("MakeVector", X=0, Y=0, Z=PLATE_LIFT),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0))
    if pp.ASSETS.does_asset_exist(VISIBILITY):  # (an Actor graph's bHidden getter always means self: build_curtains.py)
        put(g, "PShown", i, g.pure(pp.class_path(VISIBILITY) + ":IsLampVisible", result="Visible", Lamp=plate))
    cold = g.branch(both(g, live, g.op("NotEqual_IntInt", A=g.item(g.get("POpen"), i), B=0),
                         g.item(g.get("KindCooks"), g.item(g.get("PKind"), i))))
    away = g.branch(g.op("Less_DoubleDouble", B=ON_TURNTABLE, A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=plate),
                                                                 V2=g.get("Turntable", mp, g.get("Microwave")))))
    g.set("Heating", True)
    was = g.item(g.get("PHeat"), i)
    g.set("Was", was)
    put(g, "PHeat", i, g.op("FMin", A=g.op("Add_DoubleDouble", A=g.get("Burn"), B=30),
                            B=g.op("Add_DoubleDouble", A=g.get("Was"), B=g.op("Multiply_DoubleDouble", A=p["Delta"], B=g.get("Clock")))))
    now = g.item(g.get("PHeat"), i)
    crossed = [g.op("SelectInt", A=1, B=0, bPickA=both(g, g.op("Less_DoubleDouble", A=g.get("Was"), B=g.get(t)),
                                                         g.op("GreaterEqual_DoubleDouble", A=now, B=g.get(t))))
               for t in ("Warm", "Hot", "Burn")]
    g.set("Microwaved", g.op("Add_IntInt", A=g.get("Microwaved"), B=g.op("Add_IntInt", A=crossed[0], B=g.op(
        "Add_IntInt", A=crossed[1], B=crossed[2]))))  # (src/microwave.js: a 'microwaved' event per threshold)
    join(g, g.exec, lying, found, cold, away)
    # what shows: out or on a shown plate (the hand shows every part of a thing it shows; the root and the box never)
    shown = g.item(g.get("PShown"), i)
    g.run("Actor:SetActorHiddenInGame", target=root, bNewHidden=True)
    box = g.item(g.get("PBoxes"), i)
    g.run("Actor:SetActorHiddenInGame", target=box, bNewHidden=True)
    on_held = g.pure(me + ":Held", result="Yes", Thing=parent(g, root))  # (on a plate in the hand: not in the hand's way)
    g.run("Actor:SetActorEnableCollision", target=box, bNewActorEnableCollision=both(g, shown, g.op("Not_PreBool", A=held),
                                                                                  g.op("Not_PreBool", A=on_held),
                                                                                  g.op("Not_PreBool", A=g.item(g.get("PInBox"), i))))
    g.run("Actor:SetActorHiddenInGame", target=g.item(g.get("Wraps"), i),
          bNewHidden=g.op("Not_PreBool", A=both(g, shown, ieq(g, g.item(g.get("POpen"), i), 0))))
    # shorter by its bites (src/frozenmealmodels.js look: body.scale.x, at least 0.15)
    bites = g.op("Conv_IntToDouble", InInt=g.item(g.get("PBites"), i))
    most = g.op("Conv_IntToDouble", InInt=g.item(g.get("KindBites"), g.item(g.get("PKind"), i)))
    long = g.op("FMax", A=0.15, B=g.op("Subtract_DoubleDouble", A=1, B=g.op("Divide_DoubleDouble", A=bites, B=most)))
    g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=g.op(  # (a cone shrinks by its parts)
        "SelectFloat", A=long, B=1, bPickA=g.item(g.get("KindCooks"), g.item(g.get("PKind"), i))), Y=1, Z=1))
    g.exec = done
    # the parts: shown with their piece, frosty until warm (src/frozenmealmodels.js look: cold = frost while not cooked)
    part, n, done = g.loop(g.get("Parts"))
    of = g.item(g.get("PartOf"), n)
    # a cone's swirl, scoop and waffle: what is left after its bites (src/icecreammodels.js look), the collar with the paper
    shaped = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("PartShape"), n), B=0))
    at = g.op("Add_IntInt", A=g.item(g.get("PartShape"), n),
              B=g.op("Min", A=g.item(g.get("PBites"), of), B=g.op("Subtract_IntInt", A=g.item(g.get("KindBites"), 2), B=1)))
    g.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=g.op("Not_PreBool", A=both(
        g, g.item(g.get("PShown"), of), g.item(g.get("ShapeShow"), at))))
    g.run("Actor:K2_SetActorRelativeLocation", target=part, NewRelativeLocation=g.item(g.get("ShapePos"), at), bSweep=False,
          bTeleport=True)
    g.run("Actor:SetActorRelativeScale3D", target=part, NewRelativeScale=g.item(g.get("ShapeScale"), at))
    f = g.fork(shaped, g.y + 250)
    f.run("Actor:SetActorHiddenInGame", target=part, bNewHidden=f.op("Not_PreBool", A=both(
        f, f.item(f.get("PShown"), of), either(f, f.op("Not_PreBool", A=f.item(f.get("PartWraps"), n)),
                                              ieq(f, f.item(f.get("POpen"), of), 0)))))
    join(g, g.exec, f.exec)
    g.branch(g.item(g.get("KindCooks"), g.item(g.get("PKind"), of)))  # (the frost tint: only what is cooked)
    cold = g.op("SelectFloat", A=0, B=g.get("Frost"), bPickA=g.op("GreaterEqual_DoubleDouble", A=g.item(g.get("PHeat"), of), B=g.get("Warm")))
    crust = g.op("LinearColorLerp", A=g.item(g.get("Crusts"), g.item(g.get("PKind"), of)), B=g.get("FrostColour"), Alpha=cold)
    top = g.op("LinearColorLerp", A=g.op("MakeColor", R=1, G=1, B=1, A=1), B=g.get("FrostColour"),
               Alpha=g.op("Multiply_DoubleDouble", A=cold, B=0.6))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.item(g.get("Mids"), n), ParameterName="BaseColorFactor",
          Value=g.op("SelectColor", A=top, B=crust, bPickA=g.item(g.get("PartTop"), n)))
    g.exec = done
    # heating is checkpointed every SAVE_EVERY s
    g.branch(g.get("Heating"))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextSave")))
    g.set("NextSave", g.op("Add_DoubleDouble", A=now, B=SAVE_EVERY))
    g.run(me + ":SaveMeals")


def select_int(g, value, pairs, default):
    """The int of the first (match, result) pair whose match equals `value`, else `default` (nested SelectInt)."""
    result = default
    for match, out_ in reversed(pairs):
        result = g.op("SelectInt", A=out_, B=result, bPickA=ieq(g, value, match))
    return result


def int_text(g, value):
    return g.pure(KL + "Conv_IntToString", InInt=value)


def wire_kind(g, i):
    """#2341: piece i's kind on the wire (SharedLife.Frozen): its PKind, a cone's plus its flavour (its place among the cones,
    which the export gives the flavours in turn)."""
    kind = g.item(g.get("PKind"), i)
    first = g.pure(AL + "Array_Find", TargetArray=g.get("PKind"), ItemToFind=g.pure(KL + "Conv_StringToInt", InString=str(CONE)))  # (a typed int for the wildcard)
    flavour = g.op("Percent_IntInt", A=g.op("Subtract_IntInt", A=i, B=first), B=FLAVOURS)
    return g.op("Add_IntInt", A=kind, B=g.op("SelectInt", A=flavour, B=0, bPickA=ieq(g, kind, CONE)))


def share_functions(bp, me):
    """#2341: the pizzas, pirogs and ice cream cones and their boxes' counts in the shared room (unreal/Launcher/SharedLife.cs, its comment has
    the wire). The game knows no room ids: it tells what it has (ShareFrozen, five times a second when it changed) and rebuilds
    its pieces from the room's rows whenever their rev is new (ApplySharedFrozen): the one in the hand takes the first row of
    its kind, the box the last free ones. Offline nothing changes."""
    # FrozenReport() -> Text: `<billys> <gorbys> <cones>` (the pieces still in each box) and `k,w,o,h,n,p,x,y,z,yaw` per piece out of
    # its box (w 1 in the hand, 4 on a plate, 7 lying loose); its heat in HEAT_STEP steps, so a warming one is told about once
    # a second
    g, _ = pp.function(bp, "FrozenReport", [], [("Text", pp.STRING)])
    texts = []
    for k in range(SHARED_KINDS):
        g.set("ShareW", 0)
        state, i, done = g.loop(g.get("PState"))
        g.branch(both(g, ieq(g, state, 0), ieq(g, g.item(g.get("PKind"), i), k)))
        g.set("ShareW", g.op("Add_IntInt", A=g.get("ShareW"), B=1))
        g.exec = done
        g.set("ShareText", int_text(g, g.get("ShareW")) if k == 0 else join_text(g, [g.get("ShareText"), int_text(g, g.get("ShareW"))], "\t"))
    root, i, done = g.loop(g.get("Pieces"))
    g.branch(g.op("Less_IntInt", A=g.item(g.get("PKind"), i), B=SHARED_KINDS))
    state = g.item(g.get("PState"), i)
    held = g.pure(me + ":Held", result="Yes", Thing=root)
    g.set("ShareW", select_int(g, state, ((1, g.op("SelectInt", A=1, B=7, bPickA=held)), (2, 4)), 0))
    w = g.get("ShareW")
    plate = g.item(g.get("PPlate"), i)
    g.branch(both(g, g.op("Greater_IntInt", A=w, B=0), either(g, g.op("NotEqual_IntInt", A=w, B=4), g.op("GreaterEqual_IntInt", A=plate, B=0))))
    at = g.node_of("KismetMathLibrary:BreakVector", InVec=g.pure("Actor:K2_GetActorLocation", target=root))
    yaw = pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", target=root)), "Yaw")
    loose = ieq(g, w, 7)

    def only(cond, value):
        return g.op("SelectInt", A=value, B=0, bPickA=cond)

    heat = g.op("Multiply_IntInt", A=g.op("FTrunc", A=g.op("Divide_DoubleDouble", A=g.item(g.get("PHeat"), i), B=float(HEAT_STEP))), B=HEAT_STEP)
    fields = [wire_kind(g, i), w, g.op("SelectInt", A=1, B=0, bPickA=g.op("NotEqual_IntInt", A=g.item(g.get("POpen"), i), B=0)),
              heat, g.item(g.get("PBites"), i), only(ieq(g, w, 4), plate),
              *[only(loose, g.op("Round", A=pp.out(at, k))) for k in "XYZ"], only(loose, g.op("Round", A=yaw))]
    g.set("ShareText", join_text(g, [g.get("ShareText"), join_text(g, [int_text(g, f) for f in fields], ",")], "\t"))
    g.exec = done
    g.ret(Text=g.get("ShareText"))

    def room(h):
        found = h.pure("Actor:GetComponentByClass", target=h.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), ComponentClass=ROOM)
        missing = h.branch(valid(h, found))
        return pp.cast_component(h, found, ROOM_PATH), missing

    # ShareFrozen(): what we have now, told once (`shared fm <rev> <report>`) while the room's frozen meals are live
    g, _ = pp.function(bp, "ShareFrozen")
    g.branch(g.get("Loaded"))
    g.branch(g.get("ShareLive"))
    report = local_value(g, "Report", pp.STRING, pp.out(g.run(me + ":FrozenReport"), "Text"))
    g.branch(g.pure(KL + "NotEqual_StrStr", A=report, B=g.get("ShareSent")))
    g.set("ShareCommand", join_text(g, ["shared\tfm", g.get("ShareRevText"), report], "\t"))
    shared, _ = room(g)
    g.branch(pp.out(g.run(ROOM + ":SendShared", target=shared, Command=g.get("ShareCommand")), "Sent"))
    g.set("ShareSent", report)
    g.set("ShareShared", g.op("Add_IntInt", A=g.get("ShareShared"), B=1))

    # ApplySharedFrozen(Packet): the Shared table's `fm-rev <rev> <billys> <gorbys> <cones>` and `fm k w o h n p x y z yaw` rows;
    # a new rev rebuilds the pizzas, pirogs and cones and the boxes' counts from them
    g, p = pp.function(bp, "ApplySharedFrozen", [("Packet", pp.STRING)])
    g.branch(g.pure(KL + "NotEqual_StrStr", A=p["Packet"], B=g.get("SharePacket")))
    g.set("SharePacket", p["Packet"])
    rows = local_value(g, "Rows", pp.array(pp.STRING), split_text(g, p["Packet"], "\n"))
    g.set("ShareRevRow", -1)
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareRows"))
    row, i, done = g.loop(rows)
    fields = local_value(g, "Fields", pp.array(pp.STRING), split_text(g, row, "\t"))
    count = g.pure(AL + "Array_Length", TargetArray=fields)
    not_rev = g.branch(both(g, ieq(g, count, 2 + SHARED_KINDS), string_eq(g, g.item(fields, 0), "fm-rev")))
    g.set("ShareRevRow", i)
    g = g.fork(not_rev, 300)
    g.branch(both(g, ieq(g, count, 11), string_eq(g, g.item(fields, 0), "fm")))
    g.run(AL + "Array_Add", TargetArray=g.get("ShareRows"), NewItem=row)
    g.exec = done
    offline = g.branch(g.op("GreaterEqual_IntInt", A=g.get("ShareRevRow"), B=0))
    g.set("ShareLive", True)
    head = local_value(g, "Head", pp.array(pp.STRING), split_text(g, g.item(rows, g.get("ShareRevRow")), "\t"))
    g.branch(g.pure(KL + "NotEqual_StrStr", A=g.item(head, 1), B=g.get("ShareRevText")))
    g.set("ShareRevText", g.item(head, 1))
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareLeft"))
    for k in range(SHARED_KINDS):
        g.run(AL + "Array_Add", TargetArray=g.get("ShareLeft"), NewItem=g.pure(KL + "Conv_StringToInt", InString=g.item(head, 2 + k)))
    # the pieces the room may place, the one in the hand first
    g.run(AL + "Array_Clear", TargetArray=g.get("ShareOrder"))
    root, i, done = g.loop(g.get("Pieces"))
    g.branch(g.op("Less_IntInt", A=g.item(g.get("PKind"), i), B=SHARED_KINDS))
    loose = g.branch(g.pure(me + ":Held", result="Yes", Thing=root))
    g.run(AL + "Array_Insert", TargetArray=g.get("ShareOrder"), NewItem=i, Index=0)
    g.fork(loose, g.y + 200).run(AL + "Array_Add", TargetArray=g.get("ShareOrder"), NewItem=i)
    g.exec = done
    # each row: the first piece of its kind (a cone: of its flavour) still free
    row, _, done = g.loop(g.get("ShareRows"))
    f = local_value(g, "F", pp.array(pp.STRING), split_text(g, row, "\t"))
    n = [g.pure(KL + "Conv_StringToInt", InString=g.item(f, j)) for j in range(1, 11)]  # k w o h n p x y z yaw
    g.set("ShareW", -1)
    g.set("ShareAt", -1)
    s, j, inner = g.loop(g.get("ShareOrder"))
    g.branch(both(g, ieq(g, g.get("ShareW"), -1), ieq(g, wire_kind(g, s), n[0])))
    g.set("ShareW", s)
    g.set("ShareAt", j)
    g.exec = inner
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("ShareW"), B=0))  # (more rows of a kind than the game has pieces: the rest unseen)
    g.run(AL + "Array_Remove", TargetArray=g.get("ShareOrder"), IndexToRemove=g.get("ShareAt"))
    s = g.get("ShareW")
    put(g, "PState", s, g.op("SelectInt", A=2, B=1, bPickA=ieq(g, n[1], 4)))
    put(g, "POpen", s, g.op("Clamp", Value=n[2], Min=0, Max=1))
    put(g, "PHeat", s, g.op("Conv_IntToDouble", InInt=n[3]))
    put(g, "PBites", s, g.op("Clamp", Value=n[4], Min=0, Max=g.op("Subtract_IntInt", A=g.item(g.get("KindBites"), g.item(g.get("PKind"), s)), B=1)))
    put(g, "PPlate", s, g.op("SelectInt", A=n[5], B=-1, bPickA=ieq(g, n[1], 4)))
    put(g, "PFrom", s, -1)
    thing = g.item(g.get("Pieces"), s)
    g.branch(both(g, ieq(g, n[1], 7), g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing))))
    g.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, bSweep=False, bTeleport=True,
          NewLocation=g.op("MakeVector", X=g.op("Conv_IntToDouble", InInt=n[6]), Y=g.op("Conv_IntToDouble", InInt=n[7]),
                           Z=g.op("Conv_IntToDouble", InInt=n[8])),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("Conv_IntToDouble", InInt=n[9])))
    g.exec = done
    # the pieces without a row, from the back: the box's last ones are in it (its count), the rest gone; without the room's
    # box the game keeps what is in its own
    total = g.pure(AL + "Array_Length", TargetArray=g.get("ShareOrder"))
    _, j, done = g.loop(g.get("ShareOrder"))
    s = g.item(g.get("ShareOrder"), g.op("Subtract_IntInt", A=g.op("Subtract_IntInt", A=total, B=1), B=j))
    g.set("ShareW", s)
    kind = g.item(g.get("PKind"), g.get("ShareW"))
    left = g.item(g.get("ShareLeft"), kind)
    kept = g.op("Less_IntInt", A=left, B=0)
    was = g.item(g.get("PState"), g.get("ShareW"))
    put(g, "PState", g.get("ShareW"), g.op("SelectInt", A=g.op("SelectInt", A=0, B=3, bPickA=ieq(g, was, 0)),
                                           B=g.op("SelectInt", A=0, B=3, bPickA=g.op("Greater_IntInt", A=left, B=0)), bPickA=kept))
    put(g, "ShareLeft", kind, g.op("Subtract_IntInt", A=left, B=g.op("SelectInt", A=1, B=0, bPickA=g.op("Greater_IntInt", A=left, B=0))))
    for var, value in (("POpen", 0), ("PHeat", 0.0), ("PBites", 0), ("PPlate", -1), ("PFrom", -1)):
        put(g, var, g.get("ShareW"), value)
    thing = g.item(g.get("Pieces"), g.get("ShareW"))
    g.branch(g.op("Not_PreBool", A=g.pure(me + ":Held", result="Yes", Thing=thing)))
    g.run("Actor:K2_DetachFromActor", target=thing, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.exec = done
    g.set("ShareSent", pp.out(g.run(me + ":FrozenReport"), "Text"))  # (what the room says is no news to tell it)
    g.run(me + ":SaveMeals")
    g.set("ShareApplied", g.op("Add_IntInt", A=g.get("ShareApplied"), B=1))
    g.run(K + "PrintString", InString=g.pure(KL + "Concat_StrStr", A="LUNDEN_FROZEN_MEALS_SHARED ", B=g.get("ShareRevText")),
          bPrintToScreen=False, bPrintToLog=True)
    g.fork(offline, g.y + 900).set("ShareLive", False)

    # SyncSharedFrozen(): the shared room's table, five times a second (BeginPlay's timer); then what changed here
    g, _ = pp.function(bp, "SyncSharedFrozen")
    g.branch(g.get("Loaded"))
    shared, missing = room(g)
    offline = g.branch(g.get("Joined", ROOM, shared))
    g.run(me + ":ApplySharedFrozen", Packet=g.get("Previous", ROOM, shared))
    g.run(me + ":ShareFrozen")
    off = g.fork(missing, g.y + 400)
    join(off, off.exec, offline)
    off.set("ShareLive", False)


def build_blueprint():
    # #3334: of the shared modules only the parts this builder uses
    signature = source_parts.signature((Path(__file__),),
                                       (Path(__file__).with_name("build_network_peers.py"), Path(__file__).with_name("build_network.py"),
                                        Path(__file__).with_name("say_hud.py"), Path(pp.__file__)))  # (#2341)
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    have = bp and pp.ASSETS.get_metadata_tag(bp, STAMP)
    if bp and source_parts.matches(PATH, have, signature) and "--force" not in sys.argv:
        return bp.generated_class(), have
    if bp and tracked_assets.keep_committed(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature, "frozen meals"):
        return bp.generated_class(), pp.ASSETS.get_metadata_tag(bp, STAMP)
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    micro = microwave_class()
    wanted = variables(micro)
    wanted["FindAt"] = pp.REAL  # #3318: next FindFixtures retry
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    helpers(bp, me)
    box_functions(bp, me)  # #3172
    save_functions(bp, me)
    use(bp, me)
    eat(bp, me)
    tick(bp, me, micro)
    share_functions(bp, me)  # #2341
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":FindFixtures")
    g.run(me + ":RestoreMeals")
    g.run(K + "K2_SetTimer", FunctionName="SyncSharedFrozen", Time=0.2, bLooping=True)  # #2341
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickMeals", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveMeals")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class(), signature


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def sound(path, builder):
    found = u.load_asset(path)
    if not found:
        raise RuntimeError(f"Missing {path} ({builder})")
    return found


def box_contract():
    """#3172: frozen-box-contract.json (node tools/unreal-engine/frozen-box-contract.mjs)."""
    box = json.loads(CONTRACT.read_text(encoding="utf-8"))
    if box.get("kind") != "lunden-frozen-box-contract" or box.get("formatVersion") != 1:
        raise RuntimeError("Invalid frozen box contract (run frozen-box-contract.mjs)")
    return box


def hinge_tags(spec):
    """#3172: each box's lid hinge, the exported part of the box thing that carries the lid (src/frozenmealmodels.js box():
    a group at the far top edge holding the lid and its print), found in the imported glTF the box came from: a part of the
    box with children and no mesh. "" when a box has none."""
    import struct
    wanted, tags = {spec["kinds"][k]["box"] for k in KINDS}, {}
    for glb in sorted((PROJECT / "Import").glob("*.glb")):
        with glb.open("rb") as f:  # (only the JSON chunk)
            head = f.read(20)
            chunk = f.read(struct.unpack("<I", head[12:16])[0])
        if not any(w.encode() in chunk for w in wanted):
            continue
        nodes = json.loads(chunk).get("nodes", [])
        for node in nodes:
            extras = node.get("extras") or {}
            if extras.get("parent") in wanted and "mesh" not in node and node.get("children"):
                tags.setdefault(extras["parent"], node["name"])
    return [tags.get(spec["kinds"][k]["box"], "") for k in KINDS]


def build_level(cls, spec):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    zone = spec["zone"]
    source = f"/Game/Lunden/Generated/{zone}/Level_{zone}"
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    imported = maps.load_map(source)
    if not imported or not maps.save_map(imported, LEVEL):
        raise RuntimeError(f"Could not copy {source} to {LEVEL}")
    world = maps.load_map(LEVEL)
    by_id = {a.get_actor_label(): a for a in actors.get_all_level_actors() if a.tags}
    for actor in by_id.values():
        if isinstance(actor, u.StaticMeshActor):
            component = actor.static_mesh_component
            component.set_mobility(u.ComponentMobility.MOVABLE)
            component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    control = actors.spawn_actor_from_class(cls, u.Vector())
    control.set_actor_label("L1007 frozen meals")
    control.tags = [u.Name("lunden:frozen-meals")]
    pieces, boxes, wraps, kinds, parts, part_of, part_top = [], [], [], [], [], [], []
    part_wraps, part_shape, shapes = [], [], []
    for i, row in enumerate(spec["pieces"]):
        anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*row["location"]), rotator(row["axes"]))
        anchor.set_actor_label(row["id"])
        anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        for k, id_ in enumerate([*row["parts"], *row.get("wrapParts", []), row["wrap"]]):
            actor = by_id[id_]
            attach(actor, anchor)
            actor.set_actor_hidden_in_game(True)
            if id_ == row["wrap"]:
                wraps.append(actor)
            else:
                parts.append(actor)
                part_of.append(i)
                part_top.append(k > 0)  # (the crust first, then the pizza's top print)
                part_wraps.append(id_ in row.get("wrapParts", []))
                if k < len(row.get("shapes", [])):
                    part_shape.append(len(shapes))
                    shapes.extend(row["shapes"][k])
                else:
                    part_shape.append(-1)
        pick = row["pick"]
        box = visibility_pick(actors, anchor, row["id"] + " grab", "carry:" + row["id"], pick["centre"], [max(2.0, a) for a in pick["halfCm"]])
        box.set_actor_enable_collision(False)
        pieces.append(anchor)
        boxes.append(box)
        kinds.append(KINDS.index(row["kind"]))
    n = len(pieces)
    K_ = [spec["kinds"][k] for k in KINDS]
    box = box_contract()
    values = {
        "Pieces": pieces, "PBoxes": boxes, "Wraps": wraps, "PKind": kinds, "Parts": parts, "PartOf": part_of, "PartTop": part_top,
        "PState": [0] * n, "POpen": [0] * n, "PHeat": [0.0] * n, "PBites": [0] * n, "PPlate": [-1] * n, "PFrom": [-1] * n,
        "PShown": [False] * n, "PartWraps": part_wraps, "PartShape": part_shape, "KindCooks": [bool(k["cooks"]) for k in K_],
        "ShapeShow": [bool(s["show"]) for s in shapes], "ShapeScale": [u.Vector(*s["scale"]) for s in shapes],
        "ShapePos": [u.Vector(*s["position"]) for s in shapes],
        "BoxTags": [u.Name("carry:" + k["box"]) for k in K_], "KindBites": [int(k["bites"]) for k in K_],
        "Crusts": [u.LinearColor(*k["crust"], 1.0) for k in K_], "EmptyTexts": [k["texts"]["empty"] for k in K_],
        "CookTexts": [k["texts"]["cook"] for k in K_],
        "PlateTags": [u.Name("carry:" + i) for i in spec["plates"]], "PlateIds": spec["plates"],
        "FreezerMin": u.Vector(*spec["freezer"]["min"]), "FreezerMax": u.Vector(*spec["freezer"]["max"]),
        "Frost": float(spec["frost"]), "FrostColour": u.LinearColor(*spec["frostColour"], 1.0),
        "Warm": float(spec["heat"]["warm"]), "Hot": float(spec["heat"]["hot"]), "Burn": float(spec["heat"]["burn"]),
        "Clock": float(spec["clock"]),
        # #3172
        "HingeTags": [u.Name(t) for t in hinge_tags(spec)], "LidPitch": math.degrees(box["lidRadians"]), "BoxOpen": [False] * len(KINDS),
        "SlotPos": [u.Vector(*v) for k in KINDS for v in box["boxes"].get(k, {}).get("slots", [])],
        "SlotFirst": [sum(len(box["boxes"].get(j, {}).get("slots", [])) for j in KINDS[:n_]) for n_ in range(len(KINDS))],
        "SlotCount": [len(box["boxes"].get(k, {}).get("slots", [])) for k in KINDS], "BoxRank": [0] * len(KINDS),
        "PInBox": [False] * n, "RustleSound": sound(RUSTLE, "build_waste.py"), "ChewSound": sound(CHEW, "build_hob.py"),
        "WrappedNames": [k["texts"].get("wrapped", "") for k in K_], "FrozenNames": [k["texts"].get("frozen", "") for k in K_],
        "HotNames": [k["texts"].get("hot", "") for k in K_], "HotWord": box["heatWords"]["hot"], "BurntWord": box["heatWords"]["burnt"],
    }
    for name, value in values.items():
        control.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["frozenMeals"]
    cls, signature = build_blueprint()
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Kitchen/Level_l1007_frozen_meals.umap"
    stamp = level.with_name("build-stamp-frozen-meals.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec,
              "boxes": box_contract(), "hinges": hinge_tags(spec)}  # #3172
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_FROZEN_MEALS_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_FROZEN_MEALS_BUILD_OK (unchanged)")
            return
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_FROZEN_MEALS_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
