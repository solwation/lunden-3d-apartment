"""Build BPC_LundenHand and WBP_LundenInventory for the local player's loose items.

    run-python.ps1 tools/unreal-engine/python/build_hand.py [<measurements.json>] [--check | --force] [--reuse-art]

TryUse() is called by E, left mouse and pad X. A carry box takes priority; otherwise the hand can put its item
down on its authored anchor, the nearest top or the floor. The active item attaches to the camera. #2614
adds five places, the desktop web's HUD and selection keys. The active player's save restores the placed poses
and inventory before enabling interactions. #2619: an arm and hand hold the active item in the view (hand_arm.py, the
web's src/hand.js as exported in interaction.carry.hand). #2827: the pad's RT toggles a held flashlight as the left mouse
button does (pad_input.py), and the lamp's hint names RT while the pad was used last (#2816's Lunden.Pad). #2623: outdoors
on the ground, roofs and patios, turned in steps with R or the pad's RB, and a ghost of the thing where it will land
(hand_place.py). #2656: the indoor cat answers first (cat_hand.py): pet, take up, put down (#2956: a click hugs it, and
carried its ring shows where E puts it down). #2659: then a paddock pony
under the view ray is patted (pony_hand.py), #2939: a mallard fed (duck_hand.py). #2672: then E on another player's figure runs the marked row of their
choice menu (peer_hand.py, shared_social.py). #2685: a click
with the basketball in the hand shoots it (basket_hand.py, build_basketball.py, which builds before this). #2714: a click
with a Nerf blaster fires a dart and E on the Nerf target clears it (nerf_hand.py, build_nerf.py, which builds before this). Build after build_save.py, build_indoor_cats.py and build_site.py, and
before build_player.py. Use --reuse-art when only the carry rows or hand graph changed and the installed inventory widget,
scope, hand meshes and materials are current. That mode compiles and saves the component without rewriting those assets.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402
import hand_inventory as inventory  # noqa: E402
import hand_arm  # noqa: E402
import hand_bite  # noqa: E402  #2341
import hand_look  # noqa: E402
import hand_motion  # noqa: E402
import hand_place  # noqa: E402
import hand_soft  # noqa: E402  #3383
import pad_input  # noqa: E402
import watering_hand  # noqa: E402
import hand_stores  # noqa: E402
import laundry_hand  # noqa: E402
import dishwasher_hand  # noqa: E402
import handwash_hand  # noqa: E402
import dishes_hand  # noqa: E402
import toilet_hand  # noqa: E402  #3346
import cat_hand  # noqa: E402
import pony_hand  # noqa: E402
import duck_hand  # noqa: E402  #2939
import picnic_hand  # noqa: E402  #3029
import peer_hand  # noqa: E402
import basket_hand  # noqa: E402
import nerf_hand  # noqa: E402
import saber_hand  # noqa: E402
import harpoon_hand  # noqa: E402
import rifle_hand  # noqa: E402
import spray_hand  # noqa: E402
import balloon_hand  # noqa: E402  #3343: the balloon's basket beers
import lounge_beer_hand  # noqa: E402  #3413: the lounge sofa's big beer
import santa_hand  # noqa: E402  #3239
import pingping_hand  # noqa: E402  #3097
import gift_stack  # noqa: E402  #3097
import binoculars_hand  # noqa: E402
import grill_hand  # noqa: E402  #2873
import digging_hand  # noqa: E402
import fishing_hand  # noqa: E402
import tv_hand  # noqa: E402
import waste_hand  # noqa: E402  #2898
import squirrel_nut_hand  # noqa: E402  #2947
import hall_hand  # noqa: E402  #2899
import secretary_hand  # noqa: E402  #2837
import hand_tops  # noqa: E402  #3352
import mess_hand  # noqa: E402  #2900
import sandwich_hand  # noqa: E402  #2916
import fish_share  # noqa: E402  #2341: another player's fish finger taken over
import fryer_fries  # noqa: E402
import frozen_hand  # noqa: E402  #2933
import toaster_hand  # noqa: E402  #2341
import chicken_hand  # noqa: E402  #2341
import popcorn_hand  # noqa: E402  #2352
import cue_hand  # noqa: E402  #3000
import flute_hand  # noqa: E402  #3237
import say_hud  # noqa: E402  #3000

PATH = "/Game/Lunden/Player/BPC_LundenHand"
COFFEE = "/Game/Lunden/Kitchen/BP_LundenCoffee"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob"  # #2642, build_hob.py
DRINKS = "/Game/Lunden/Kitchen/BP_LundenDrinks"  # #2641, build_drinks.py
MICROWAVE = "/Game/Lunden/Kitchen/BP_LundenMicrowave"  # #2640, build_microwave.py
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven"  # #2872, build_oven.py
SAUSAGES = "/Game/Lunden/Kitchen/BP_LundenSausages"  # #2873, build_sausages.py
REPO = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve().parents[1]
SPEC_TAG = "Lunden.SpecHash"
HOME_RADIUS, REPEAT = 6.0, 0.1  # cm round the home beyond the grab box; s
ACTOR = inventory.ACTOR
VARIABLES = {"ItemTags": pp.array(pp.NAME), "HeldLocation": pp.array(pp.VEC), "HeldRotation": pp.array(pp.ROT),
             "RestRotation": pp.array(pp.ROT), "RestLift": pp.array(pp.REAL), "GrabRadius": pp.array(pp.REAL),
             "TopMin": pp.array(pp.VEC), "TopMax": pp.array(pp.VEC), "TopSoft": pp.array(pp.BOOL), "ItemSoft": pp.array(pp.BOOL), "RugCentre": pp.array(pp.VEC), "RugHalf": pp.array(pp.VEC),
             "RugRound": pp.array(pp.BOOL), "Floors": pp.array(pp.REAL), "PlanMax": pp.VEC, "HoleMin": pp.VEC, "HoleMax": pp.VEC,
             "Reach": pp.REAL, "Grid": pp.REAL, "FloorGrid": pp.REAL, "Margin": pp.REAL, "Turn": pp.REAL,
             "Held": pp.INT, "HeldActor": ACTOR, "HeldBox": ACTOR, "HomeLocation": pp.array(pp.VEC),
             "HomeRotation": pp.array(pp.ROT), "HomeKnown": pp.array(pp.BOOL), "Eye": pp.VEC, "Ahead": pp.VEC, "HitDistance": pp.REAL,
             "HitActor": ACTOR, "SpotDistance": pp.REAL, "Spot": pp.VEC, "SpotTop": pp.INT, "LastUse": pp.REAL,
             "FurnitureMask": pp.array(pp.NAME), "FurnitureExtras": pp.array(ACTOR), "FurnitureUpdates": pp.array(ACTOR), "FurnitureInvisible": pp.array(ACTOR),
             "HomeReady": pp.BOOL, "HomeProfile": inventory.STRING,
             "SlotItems": pp.array(pp.INT), "EmptySlots": pp.array(pp.INT), "ActiveSlot": pp.INT,
             "SlotActors": pp.array(ACTOR), "SlotBoxes": pp.array(ACTOR), "TakeSlot": pp.INT, "ReleaseItem": pp.INT,
             "FlashlightIndex": pp.INT, "FlashlightOwned": pp.BOOL, "FlashlightOn": pp.BOOL,
             "FlashlightClickHeld": pp.BOOL, "FlashlightCooldown": pp.REAL, "LastFlashlightClick": pp.REAL,
             "HintPad": pp.BOOL, "PadTriggerHeld": pp.BOOL,  # #2827
             "SheetHeld": pp.BOOL,  # #2340: the drawing in the hand (BPC_LundenDrawings sets it); not pocketable, as the web's HeldDrawing
             "Pocketable": pp.array(pp.BOOL), "ItemIconTextures": pp.array(inventory.TEXTURE), "InventoryDirty": pp.BOOL,
             "Count": pp.INT, "Along": pp.REAL, "DX": pp.REAL, "DY": pp.REAL, "Radius": pp.REAL, "Rel": pp.VEC}  # (the last five: one promotable output per use)

FUNCTIONS = (("Look", "FindSpot", "CacheHome", "AimsHome", "Take", "Release", "TryUse", "IsFlashlightHeld", "TryFlashlightClick",
              pad_input.FUNCTION) + binoculars_hand.FUNCTIONS + inventory.FUNCTIONS + hand_arm.FUNCTIONS + hand_stores.FUNCTIONS + hand_tops.FUNCTIONS + hand_place.FUNCTIONS
             + hall_hand.FUNCTIONS + secretary_hand.FUNCTIONS + santa_hand.FUNCTIONS + gift_stack.FUNCTIONS + laundry_hand.FUNCTIONS + cue_hand.FUNCTIONS + tv_hand.FUNCTIONS + waste_hand.FUNCTIONS + squirrel_nut_hand.FUNCTIONS + hand_bite.FUNCTIONS + ("CleanUp", "ReturnRiverItems"))
RETIRED = ("FrontShut",)  # #2814: replaced by hand_stores.py (any free slot of any store); removed from an older asset


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def defaults(bp, c, plan, icons, flashlight, meshes, ghost, materials=None, contract=None):
    d = u.get_default_object(bp.generated_class())
    items, n = c["items"], len(c["items"])
    fallback = icons[inventory.FALLBACK_ICON]
    for name, v in {
            "ItemTags": [u.Name(i["id"]) for i in items], "HeldLocation": [u.Vector(*i["held"]["location"]) for i in items],
            "HeldRotation": [rotator(i["held"]["axes"]) for i in items], "RestRotation": [rotator(i["rest"]["axes"]) for i in items],
            "RestLift": [float(i["rest"]["lift"]) + 0.1 for i in items],  # Holdable.poseAt's millimetre
            "GrabRadius": [float(max(i["grab"]["half"])) for i in items],
            "TopMin": [u.Vector(*s["min"]["unreal"]) for s in c["surfaces"]], "TopMax": [u.Vector(*s["max"]["unreal"]) for s in c["surfaces"]],
            "RugCentre": [u.Vector(*r["centre"]["unreal"]) for r in c["rugs"]],
            "RugHalf": [u.Vector(*r["half"], 0) for r in c["rugs"]], "RugRound": [r["round"] for r in c["rugs"]],
            "Floors": [float(f["unreal"][2]) for f in c["floors"]], "PlanMax": u.Vector(100 * plan["size"]["x"], 100 * plan["size"]["z"], 0),
            "HoleMin": u.Vector(*c["hole"]["min"]["unreal"]), "HoleMax": u.Vector(*c["hole"]["max"]["unreal"]),
            "Reach": float(c["reach"]), "Grid": float(c["grid"]), "FloorGrid": float(c["floorGrid"]), "Margin": float(c["margin"]),
            "Turn": float(c["turn"]), "Held": -1, "SheetHeld": False,
            "SlotItems": [-1] * inventory.SLOTS, "EmptySlots": [-1] * inventory.SLOTS,
            "Pocketable": [i["pocketable"] for i in items], "ItemIconTextures": [None, *(icons.get(i["icon"], fallback) for i in items)],
            "FlashlightIndex": next((i for i, item in enumerate(items) if item["id"] == flashlight.get("id")), -1),
            "FlashlightCooldown": float(flashlight.get("cooldown", 0.0)), "LastFlashlightClick": -1.0,
            "InventoryDirty": True, "LastUse": -1.0, "HomeLocation": [u.Vector()] * n, "HomeRotation": [u.Rotator()] * n,
            "HomeKnown": [False] * n, **hand_soft.defaults(c)}.items():
        d.set_editor_property(name, v)
    # #3000: + the cue's arm; #3237: + the New Year flute's
    hand_arm.defaults(d, flute_hand.with_flute(cue_hand.with_cue(items)), meshes, rotator, materials, contract)
    cue_hand.defaults(d, items)
    flute_hand.defaults(d, cue_hand.with_cue(items))
    if any(i["id"].startswith(santa_hand.ITEM) for i in items):
        for name, v in gift_stack.defaults(items).items():  # #3097
            d.set_editor_property(name, v)
    hand_stores.defaults(d, c, rotator)
    hand_tops.defaults(d, c)  # #3352
    hand_place.defaults(d, c, ghost)


def put(g, array, index, source):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=source, bSizeToFit=False)


def split(g, vector):
    node = g.call("KismetMathLibrary:BreakVector")
    pp.feed(node, "InVec", vector)
    return [pp.out(node, k) for k in "XYZ"]


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def inside(g, value, low, high):
    return g.op("InRange_FloatFloat", Value=value, Min=low, Max=high, InclusiveMin=True, InclusiveMax=True)


def kitchen_actor(g, coffee, path=COFFEE):
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(path))
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    return g.cast(found, ["CastToActor"], u.Actor.static_class(), coffee), absent


def hob_refresh(g, hob, thing):
    """#2642: the hob's pan and eggs follow what the hand took or let go of (RefreshMovedHob)."""
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(HOB))
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), hob)
    g.run(pp.class_path(HOB) + ":RefreshMovedHob", target=typed, Thing=thing)
    return absent


def oven_refresh(g, oven, thing):
    """#2872: the oven's food follows what the hand took or let go of (RefreshMovedOven: on or off the tray)."""
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(OVEN))
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), oven)
    g.run(pp.class_path(OVEN) + ":RefreshMovedOven", target=typed, Thing=thing)
    return absent


def front_first(n, door_cls, answer):
    """#2341: E on a door, a front or a switch works it with food in the hand, as on the web (src/main.js: `focused` comes
    before the held item's use): no bite then. Returns the chain that goes on when nothing of the kind is aimed at."""
    hit = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=n.get("HitActor")))
    cast = n.at(n.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
    if not n.g.retarget_node_class(cast, u.Actor.static_class(), door_cls):
        raise RuntimeError("Could not cast to BP_LundenSwingDoor for the bite")
    n.step(cast)
    pp.link(n.pure("Actor:GetAttachParentActor", target=n.get("HitActor")), pp.inp(cast, "Object"))
    answer(n, False)
    onward = n.at(n.g.add_branch_node())
    pp.feed(onward, "Condition", True)
    pp.link(hit, pp.inp(onward, "execute"))
    pp.link(pp.out(cast, "CastFailed"), pp.inp(onward, "execute"))
    return n.fork(pp.out(onward, "then"), n.y + 200)


def build(bp, carry, plan, hud, icons, coffee, watering, flashlight, meshes, ghost, hob=None, handwash=False, dishes=False, drinks=None,
          microwave=None, oven=None, laundry=False, dishwasher=False, cat=False, pony=False, peer=False, basket=False, remote=False, fish=False, digging=False, nerf=False, saber=False, harpoon=False, rifle=False, spray=False,
          materials=None, contract=None, binoculars=None, hall=None, drawer=None, sausages=None, frozen=False, chicken=False, toaster=False, popcorn=False,
          santa=False):
    hud_class = hud.generated_class()
    pp.variables(bp, {**VARIABLES, **hand_stores.VARIABLES, **hand_tops.VARIABLES, **hand_place.VARIABLES, **cue_hand.VARIABLES, **flute_hand.VARIABLES, **hand_bite.VARIABLES, **digging_hand.VARIABLES, **sandwich_hand.VARIABLES,
                      **({**santa_hand.VARIABLES, **gift_stack.VARIABLES} if santa else {}), **pingping_hand.VARIABLES,
                      "InventoryHud": pp.BP.get_object_reference_type(hud_class)})
    me = pp.class_path(PATH)
    hand_bite.build(bp, me)  # #2341: our own bite
    say_hud.build(bp)  # #3000: Say(Text), the badge line (TryTake's refusal while the cue is held)
    hand_tops.build(bp, me)  # #3352: gated tops (the open flap's desk), before FindSpot and TryUse

    def camera(g):
        return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)

    # Look(): the view ray and the first thing it hits
    g, _ = pp.function(bp, "Look")
    cam = camera(g)
    g.set("Eye", g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    g.set("Ahead", g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam)))
    far = g.op("Add_VectorVector", A=g.get("Eye"), B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=g.get("Reach")))
    trace = g.node_of("KismetSystemLibrary:LineTraceSingle", Start=g.get("Eye"), End=far, TraceChannel="TraceTypeQuery1",
                      bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    g.set("HitDistance", g.op("SelectFloat", A=pp.out(hit, "Distance"), B=g.get("Reach"), bPickA=pp.out(trace, "ReturnValue")))
    g.set("HitActor", pp.out(hit, "HitActor"))
    g.set("HitPoint", g.op("Add_VectorVector", A=g.get("Eye"), B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=g.get("HitDistance"))))
    hand_place.look_extra(g, trace, hit)

    # FindSpot(): the nearest top under the view, else the floor (SpotDistance < 0: none)
    g, _ = pp.function(bp, "FindSpot")
    g.set("SpotDistance", -1.0)
    g.set("SpotTop", -1)
    ax, ay, az = split(g, g.get("Ahead"))
    g.branch(g.op("Less_DoubleDouble", A=az, B=-0.001))
    element, index, done = g.loop(g.get("TopMin"))

    def crossing(h, height):
        _, _, dz = split(h, h.get("Ahead"))
        _, _, ez = split(h, h.get("Eye"))
        return h.op("Divide_DoubleDouble", A=h.op("Subtract_DoubleDouble", A=height, B=ez), B=dz)

    def at(h, along):
        return h.op("Add_VectorVector", A=h.get("Eye"), B=h.op("Multiply_VectorFloat", A=h.get("Ahead"), B=along))
    x0, y0, z = split(g, element)
    x1, y1, _ = split(g, g.item(g.get("TopMax"), index))
    g.set("Along", crossing(g, z))
    along = g.get("Along")
    px, py, _ = split(g, at(g, along))
    none = g.op("Less_DoubleDouble", A=g.get("SpotDistance"), B=0)
    nearer = g.op("BooleanOR", A=none, B=g.op("Less_DoubleDouble", A=along, B=g.get("SpotDistance")))
    g.branch(both(g, inside(g, along, 0, g.get("Reach")), inside(g, px, x0, x1), inside(g, py, y0, y1), nearer))
    g.branch(g.pure(me + ":TopShown", result="Shown", Top=index))  # #3352: a gated top only while its front rests in its state
    soft = both(g, g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0), g.item(g.get("ItemSoft"), g.op("Max", A=g.get("Held"), B=0)))
    g.branch(g.op("BooleanOR", A=g.op("Not_PreBool", A=g.item(g.get("TopSoft"), index)), B=soft))  # #3383: a bed / a sofa only for a soft thing
    g.set("SpotDistance", along)
    g.set("SpotTop", index)

    def snapped(h, value, grid):
        return h.op("Multiply_DoubleDouble", A=h.op("Conv_IntToDouble", InInt=h.op("Round", A=h.op("Divide_DoubleDouble", A=value, B=grid))), B=grid)
    t = g.fork(done, 900)
    floor = t.branch(t.op("GreaterEqual_IntInt", A=t.get("SpotTop"), B=0))
    top = t.get("SpotTop")
    low, high = split(t, t.item(t.get("TopMin"), top)), split(t, t.item(t.get("TopMax"), top))
    p = split(t, at(t, t.get("SpotDistance")))
    placed = []
    for k in (0, 1):
        half = t.op("Multiply_DoubleDouble", A=t.op("Subtract_DoubleDouble", A=high[k], B=low[k]), B=0.5)
        m = t.op("FMin", A=t.get("Margin"), B=half)
        placed.append(t.op("FClamp", Value=snapped(t, p[k], t.get("Grid")), Min=t.op("Add_DoubleDouble", A=low[k], B=m),
                           Max=t.op("Subtract_DoubleDouble", A=high[k], B=m)))
    t.set("Spot", t.op("MakeVector", X=placed[0], Y=placed[1], Z=low[2]))
    # the floor the player stands on, inside the plan and not over the stair opening
    f = t.fork(floor, 1500)
    who = pp.owner_character(f)
    _, _, az = split(f, f.pure("Actor:K2_GetActorLocation", target=who))
    half = f.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=f.get("CapsuleComponent", "/Script/Engine.Character", target=who))
    f.set("DX", f.op("Subtract_DoubleDouble", A=az, B=half))
    fz = f.get("DX")
    element, index, _ = f.loop(f.get("Floors"))
    f.branch(inside(f, f.op("Subtract_DoubleDouble", A=fz, B=element), -5, 5))
    f.set("Along", crossing(f, element))
    along = f.get("Along")
    point = at(f, along)
    px, py, _ = split(f, point)
    mx, my, _ = split(f, f.get("PlanMax"))
    f.branch(both(f, inside(f, along, 0, f.get("Reach")), inside(f, px, 0, mx), inside(f, py, 0, my)))
    hx0, hy0, _ = split(f, f.get("HoleMin"))
    hx1, hy1, _ = split(f, f.get("HoleMax"))
    over = both(f, f.op("EqualEqual_IntInt", A=index, B=1), inside(f, px, hx0, hx1), inside(f, py, hy0, hy1))
    f.branch(f.op("Not_PreBool", A=over))
    f.set("SpotDistance", along)
    sx, sy = snapped(f, px, f.get("FloorGrid")), snapped(f, py, f.get("FloorGrid"))
    f.set("Spot", f.op("MakeVector", X=sx, Y=sy, Z=element))
    centre, rug, _ = f.loop(f.get("RugCentre"))
    cx, cy, cz = split(f, centre)
    half = split(f, f.item(f.get("RugHalf"), rug))
    qx, qy, qz = split(f, f.get("Spot"))
    f.set("DX", f.op("Subtract_DoubleDouble", A=qx, B=cx))
    f.set("DY", f.op("Subtract_DoubleDouble", A=qy, B=cy))
    dx, dy = f.get("DX"), f.get("DY")
    neg = [f.op("Multiply_DoubleDouble", A=h, B=-1) for h in half[:2]]
    # #2623: a rug turned by its yaw (src/rugs.js onRug: |c dx - s dz| < w/2, |s dx + c dz| < d/2; Unreal y is the web's z)
    turn = f.item(f.get("RugYaw"), rug)
    c, s = f.op("DegCos", A=turn), f.op("DegSin", A=turn)
    rx = f.op("Subtract_DoubleDouble", A=f.op("Multiply_DoubleDouble", A=c, B=dx), B=f.op("Multiply_DoubleDouble", A=s, B=dy))
    ry = f.op("Add_DoubleDouble", A=f.op("Multiply_DoubleDouble", A=s, B=dx), B=f.op("Multiply_DoubleDouble", A=c, B=dy))
    square = both(f, inside(f, rx, neg[0], half[0]), inside(f, ry, neg[1], half[1]))
    ring = f.op("Less_DoubleDouble", A=f.op("VSizeXY", A=f.op("MakeVector", X=dx, Y=dy, Z=0)), B=half[0])
    round_one = f.item(f.get("RugRound"), rug)
    on = both(f, inside(f, f.op("Subtract_DoubleDouble", A=cz, B=qz), 0, 10), square, f.op("BooleanOR", A=f.op("Not_PreBool", A=round_one), B=ring))
    f.branch(on)
    f.set("Spot", f.op("MakeVector", X=qx, Y=qy, Z=cz))

    # Cache the authored pose before a saved pose or camera attachment can change it.
    g, p = pp.function(bp, "CacheHome", [("Index", pp.INT), ("Thing", ACTOR)])
    g.branch(g.op("Not_PreBool", A=g.item(g.get("HomeKnown"), p["Index"])))
    put(g, "HomeLocation", p["Index"], g.pure("Actor:K2_GetActorLocation", target=p["Thing"]))
    put(g, "HomeRotation", p["Index"], g.pure("Actor:K2_GetActorRotation", target=p["Thing"]))
    put(g, "HomeKnown", p["Index"], True)

    # AimsHome(): the view (Look) points at the held thing's home: within its grab radius (+HOME_RADIUS) across the ray,
    # in reach and not beyond the first hit by more than that radius.
    g, _ = pp.function(bp, "AimsHome", [], [("Aims", pp.BOOL)])
    holding = g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0)
    held = g.op("Max", A=g.get("Held"), B=0)  # (no out-of-range read while the hand is empty)
    g.set("Rel", g.op("Subtract_VectorVector", A=g.item(g.get("HomeLocation"), held), B=g.get("Eye")))
    rel = g.get("Rel")
    g.set("Along", g.op("Dot_VectorVector", A=rel, B=g.get("Ahead")))
    along = g.get("Along")
    across = g.op("VSize", A=g.op("Subtract_VectorVector", A=rel, B=g.op("Multiply_VectorFloat", A=g.get("Ahead"), B=along)))
    g.set("Radius", g.op("Add_DoubleDouble", A=g.item(g.get("GrabRadius"), held), B=HOME_RADIUS))
    radius = g.get("Radius")
    limit = g.op("Add_DoubleDouble", A=g.get("HitDistance"), B=radius)
    g.ret(Aims=both(g, holding, inside(g, along, 0, limit),
                    g.op("Less_DoubleDouble", A=along, B=g.get("Reach")), g.op("Less_DoubleDouble", A=across, B=radius)))

    inventory.visibility_function(bp)
    g, _ = pp.function(bp, "IsFlashlightHeld", outputs=[("Active", pp.BOOL)], pure=True)
    g.ret(Active=both(g, g.op("GreaterEqual_IntInt", A=g.get("Held"), B=0),
                      g.op("EqualEqual_IntInt", A=g.get("Held"), B=g.get("FlashlightIndex"))))

    pad_input.add_pad_active(bp)  # #2827: the inventory hint names RT while the pad was used last

    hand_stores.build_core(bp, me)

    # Take(Index, Thing, Box)
    g, p = pp.function(bp, "Take", [("Index", pp.INT), ("Thing", ACTOR), ("Box", ACTOR)])
    g.run(me + ":CacheHome", Index=p["Index"], Thing=p["Thing"])
    g.run(me + ":Unsettle", Index=p["Index"])  # #2814: out of its store slot
    g.set("Held", p["Index"])
    g.set("HeldActor", p["Thing"])
    g.set("HeldBox", p["Box"])
    g.set("Count", g.op("Add_IntInt", A=g.get("Count"), B=1))
    g.run("Actor:SetActorEnableCollision", target=p["Box"], bNewActorEnableCollision=False)
    g.run(me + ":SetCarryHidden", Thing=p["Thing"], GrabBox=p["Box"], Hidden=False)
    g.run("Actor:K2_AttachToActor", target=p["Thing"], ParentActor=camera(g), LocationRule="SnapToTarget", RotationRule="SnapToTarget",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=p["Thing"], NewRelativeLocation=g.item(g.get("HeldLocation"), p["Index"]), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=p["Thing"], NewRelativeRotation=g.item(g.get("HeldRotation"), p["Index"]), bSweep=False, bTeleport=True)
    first_lift = g.branch(both(g, g.op("EqualEqual_IntInt", A=p["Index"], B=g.get("FlashlightIndex")),
                               g.op("Not_PreBool", A=g.get("FlashlightOwned"))))
    g.set("FlashlightOwned", True)
    g.set("FlashlightOn", True)
    onward = g.named("Utilities|FlowControl|Sequence")
    g.step(onward, exec_out="then_0")
    pp.link(first_lift, pp.inp(onward, "execute"))
    if coffee:
        kitchen, _ = kitchen_actor(g, coffee)
        g.run(pp.class_path(COFFEE) + ":RefreshMovedCoffee", target=kitchen, Thing=p["Thing"])
    if hob:
        thing = p["Thing"]
        tail = g.named("Utilities|FlowControl|Sequence")
        g.step(tail, exec_out="then_0")
        h = g.fork(pp.out(tail, "then_1"), g.y + 300)
        hob_refresh(h, hob, thing)
    if oven:
        thing = p["Thing"]
        tail = g.named("Utilities|FlowControl|Sequence")
        g.step(tail, exec_out="then_0")
        h = g.fork(pp.out(tail, "then_1"), g.y + 600)
        oven_refresh(h, oven, thing)

    if waste_hand.present():
        waste_hand.build_busy(bp)
    if squirrel_nut_hand.present():
        squirrel_nut_hand.build_helpers(bp)
    inventory.build(bp, me, camera)
    if santa:
        santa_hand.build(bp, me)  # #3239: TakeThing, christmasGifts.give's take
    inventory.widget_functions(bp, me, hud_class.get_path_name())
    hand_arm.build(bp, me, camera, contract)
    if remote:
        tv_hand.build(bp, carry["items"])  # #3220: RemoteOnTv, the ghost's veto while the remote aims at a TV
    if santa:
        gift_stack.build(bp, me)  # #3097
    hand_place.build(bp, me, camera, veto="RemoteOnTv" if remote else None, stack=gift_stack if santa else None)

    # Release(Location, Rotation, Returned)
    g, p = pp.function(bp, "Release", [("Location", pp.VEC), ("Rotation", pp.ROT), ("Returned", pp.BOOL)])
    g.run("Actor:K2_DetachFromActor", target=g.get("HeldActor"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("HeldActor"), NewLocation=p["Location"], NewRotation=p["Rotation"],
          bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", target=g.get("HeldBox"), bNewActorEnableCollision=True)
    g.set("ReleaseItem", g.get("Held"))
    if santa:
        # #3409: ChristmasGift.placeAt makes the last placement the destination
        # of putBack. Give already set the initial floor pose for a new parcel.
        onward = g.named("Utilities|FlowControl|Sequence")
        g.step(onward, exec_out="then_1")
        gift = g.fork(pp.out(onward, "then_0"), g.y + 400)
        gift.branch(gift.op("Not_PreBool", A=p["Returned"]))
        index = gift.get("ReleaseItem")
        gift.branch(gift.op("GreaterEqual_IntInt", A=index, B=0))
        name = gift.pure("KismetStringLibrary:Conv_NameToString", InName=gift.item(gift.get("ItemTags"), index))
        gift.branch(gift.pure("KismetStringLibrary:StartsWith", SourceString=name, InPrefix=santa_hand.ITEM))
        put(gift, "HomeLocation", index, p["Location"])
        put(gift, "HomeRotation", index, p["Rotation"])
    g.set("Held", -1)
    inventory.hide_released(g, me)
    put(g, "SlotItems", g.get("ActiveSlot"), -1)
    g.set("InventoryDirty", True)
    g.run(me + ":RememberHome", Placed=True, Index=g.get("ReleaseItem"), Thing=g.get("HeldActor"), Returned=p["Returned"])
    other = g.branch(g.op("EqualEqual_IntInt", A=g.get("ReleaseItem"), B=g.get("FlashlightIndex")))
    g.set("FlashlightOn", False)
    g.set("FlashlightOwned", False)
    onward = g.named("Utilities|FlowControl|Sequence")
    g.step(onward, exec_out="then_0")
    pp.link(other, pp.inp(onward, "execute"))
    if coffee:
        kitchen, _ = kitchen_actor(g, coffee)
        g.run(pp.class_path(COFFEE) + ":RefreshMovedCoffee", target=kitchen, Thing=g.get("HeldActor"))
    if hob:
        tail = g.named("Utilities|FlowControl|Sequence")
        g.step(tail, exec_out="then_0")
        h = g.fork(pp.out(tail, "then_1"), g.y + 300)
        hob_refresh(h, hob, h.get("HeldActor"))
    if oven:
        tail = g.named("Utilities|FlowControl|Sequence")
        g.step(tail, exec_out="then_0")
        h = g.fork(pp.out(tail, "then_1"), g.y + 600)
        oven_refresh(h, oven, h.get("HeldActor"))

    hand_stores.build_put(bp, me)
    fishing_hand.return_river_items(bp, me, fish)

    # TryFlashlightClick() -> Used (after Release: #2685 releases a shot basketball)
    g, _ = pp.function(bp, "TryFlashlightClick", outputs=[("Used", pp.BOOL)])
    unrelated = g.branch(g.pure(me + ":IsFlashlightHeld", result="Active"))
    n = g.fork(unrelated, 650)
    if cat:
        n = cat_hand.click(n)  # #2956: the indoor cat in the arms is hugged
    if sandwich_hand.present():
        n = sandwich_hand.click(n, me)  # #2916: the sandwich's tools and food, and the empty hand's take / bite
    # #3118: HeldActor still names the last thing after it is put down, so an empty hand never reaches the things' clicks
    empty = n.branch(n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0))
    n.fork(empty, 1100).ret(Used=False)
    if basket:
        n = basket_hand.click(n, me)  # #2685: the basketball in the hand is shot
    if nerf:
        n = nerf_hand.click(n, me)  # #2714: a Nerf blaster in the hand fires a dart
    if saber:
        n = saber_hand.click(n, me)  # #3064: the lightsaber in the hand swings
    if harpoon:
        n = harpoon_hand.click(n, me)  # #3066: the harpoon gun in the hand shoots its spear
    if rifle:
        n = rifle_hand.click(n, me)  # #3069: the AK-47 in the hand pulls its trigger
    if spray:
        n = spray_hand.click(n, me)  # #3078: a spray can in the hand sprays
    if mess_hand.present():
        n = mess_hand.click(n)  # #2900: the vacuum in the hand starts or stops
    if remote:
        n = tv_hand.click(n, carry["items"])  # #2687: the TV remote's click works the TV it points at
    if drinks:
        # #2641: a click / the pad's RT with a drinking glass in the hand takes a sip (src/dishes.js drink, the web's
        # "Dricka"), not while loading, paused or in a menu
        pc = n.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        idle = n.branch(both(n, n.get("HomeReady"), n.op("GreaterEqual_IntInt", A=n.get("Held"), B=0),
                             n.op("Not_PreBool", A=n.pure("GameplayStatics:IsGamePaused")),
                             n.op("Not_PreBool", A=n.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
        found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(DRINKS))
        missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), drinks)
        sip = n.run(pp.class_path(DRINKS) + ":DrinkHeld", target=typed, Held=n.get("HeldActor"))
        n.ret(Used=pp.out(sip, "Used"))
        n = n.fork(idle, 800)
        pp.link(missing, pp.inp(n.ret(Used=False), "execute"))
    else:
        n.ret(Used=False)
    # Consume the held lamp's click even during cooldown, so it cannot fall through to putting the lamp down.
    repeated = g.branch(g.op("Not_PreBool", A=g.get("FlashlightClickHeld")))
    g.fork(repeated, 750).ret(Used=True)
    g.set("FlashlightClickHeld", True)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    now = g.pure("GameplayStatics:GetTimeSeconds")
    skip = g.branch(both(g, g.get("HomeReady"),
                         g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                         g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc)),
                         g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("LastFlashlightClick")),
                              B=g.get("FlashlightCooldown"))))
    g.fork(skip, 900).ret(Used=True)
    g.set("LastFlashlightClick", now)
    g.set("FlashlightOn", g.op("Not_PreBool", A=g.get("FlashlightOn")))
    g.ret(Used=True)

    # TryUse() -> Used
    g, _ = pp.function(bp, "TryUse", [], [("Used", pp.BOOL)])

    def answer(h, used):
        h.ret(Used=used)

    def acted(h):
        h.set("LastUse", h.pure("GameplayStatics:GetTimeSeconds"))
        answer(h, True)

    def acted_reach(h):
        # #2823: reaching out toward a used interactable with an empty hand (src/main.js hand.reach)
        skip_r = h.branch(h.op("Less_IntInt", A=h.get("Held"), B=0))
        h.run(me + ":StartReach", WorldPoint=h.get("HitPoint"))
        m_ar = h.at(h.g.add_branch_node())
        pp.feed(m_ar, "Condition", True)
        h.step(m_ar, exec_out="then")
        pp.link(skip_r, pp.inp(m_ar, "execute"))
        acted(h)

    def return_home(h):
        held = h.get("Held")
        h.run(me + ":Release", Location=h.item(h.get("HomeLocation"), held),
              Rotation=h.item(h.get("HomeRotation"), held), Returned=True)
        acted(h)

    loading = g.branch(g.get("HomeReady"))
    answer(g.fork(loading, 450), False)
    again = g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("LastUse")), B=REPEAT)
    fresh = g.branch(g.op("BooleanAND", A=again, B=g.op("GreaterEqual_DoubleDouble", A=g.get("LastUse"), B=0)))
    answer(g, True)
    h = g.fork(fresh, 700)
    h.run(me + ":Look")
    h = hand_tops.try_use(h, me, acted)  # #3352: E on an open flap with something on it: its refusal
    if santa:
        h = santa_hand.try_use(h, acted)  # #3239: Santa's E (greet, open the parcel, the clip), counted for BP_LundenSanta
    if picnic_hand.present():
        h = picnic_hand.try_use(h, acted)  # #3029: the roof picnic has a use for E (its claim marker): its press
    if waste_hand.present():
        h = waste_hand.shared_use(h, me, acted_reach)  # #2898: shared room bags (reserve hand, take, put, drop)
    if squirrel_nut_hand.present():
        h = squirrel_nut_hand.shared_use(h, me, acted_reach)  # #2947: shared squirrel nuts (reserve hand, take, put)
    if cat:
        h = cat_hand.try_use(h, acted, me)  # #2656: the indoor cat in the arms, or petted / taken up when aimed at
    if pony:
        h = pony_hand.try_use(h, acted_reach)  # #2659: pat the paddock pony under the view ray
    if duck_hand.present():
        h = duck_hand.try_use(h, acted_reach)  # #2939: feed the mallard under the view ray a bite of bread
    if peer:
        h = peer_hand.try_use(h, acted)  # #2672: greet another player's figure under the view ray
    if nerf:
        h = nerf_hand.try_use(h, acted_reach)  # #2714: E on the Nerf target clears its score
    if basket:
        h = basket_hand.try_use(h, me, acted)  # #3007: E on the free throw line shoots a free throw
    if grill_hand.present():
        h = grill_hand.try_use(h, acted_reach)  # #2873: E with an empty hand lights or puts out a kettle grill
    if toaster:
        h = toaster_hand.use(h, me, acted_reach)  # #2341: the bread into the slot, the plug, the lever
    if sandwich_hand.present():
        # #2341: the sandwich's E (BP_LundenSandwich.Use): a slice out of the bag, the tools at the food, a slice or a cheese /
        # cucumber slice taken, laid on the board, a plate or a worktop; the hand's lock while it holds one
        h = sandwich_hand.use(h, me, acted)
    if oven and pp.ASSETS.does_asset_exist(fish_share.OVEN_PATH):
        h = fish_share.hand_use(h, oven, acted)  # #2341: another player's fish finger lying somewhere taken over
    if coffee:
        kitchen, missing = kitchen_actor(h, coffee)
        uses = h.run(pp.class_path(COFFEE) + ":UseCoffee", target=kitchen, Hit=h.get("HitActor"),
                     HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
        unused = h.branch(pp.out(uses, "Used"))
        acted_reach(h)
        h = h.fork(unused, 950)
        usual = h.branch(pp.out(uses, "PutBack"))
        return_home(h)
        h = h.fork(usual, 1130)
        grab = pp.out(uses, "GrabOverride")
        same = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
        h.set("HitActor", grab)
        converge = h.named("Utilities|FlowControl|Sequence")
        h.step(converge, exec_out="then_0")
        pp.link(same, pp.inp(converge, "execute"))
        pp.link(missing, pp.inp(converge, "execute"))
    if fish:
        h = fishing_hand.use(h, me, acted)  # #2697: a kept catch into the pan on the hob, or back into the river
    if sausages:
        # #2873: the grill sausages and buns (build_sausages.py UseSausages): one out of the pack or the bag, a sausage onto a
        # kettle's grate or into a bun put down; before the oven's (the chicken's grill refusals ask the same kettle)
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(SAUSAGES))
        missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), sausages)
        uses = h.run(pp.class_path(SAUSAGES) + ":UseSausages", target=typed, Hit=h.get("HitActor"),
                     HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
        unused = h.branch(pp.out(uses, "Used"))
        acted_reach(h)
        h = h.fork(unused, h.y + 250)
        placing = h.branch(pp.out(uses, "Place"))
        h.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
        acted(h)
        h = h.fork(placing, h.y + 200)
        usual = h.branch(pp.out(uses, "PutBack"))
        return_home(h)
        h = h.fork(usual, h.y + 200)
        grab = pp.out(uses, "GrabOverride")
        same = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
        h.set("HitActor", grab)  # a sausage (a bun) out of its pack (bag)
        converge = h.named("Utilities|FlowControl|Sequence")
        h.step(converge, exec_out="then_0")
        pp.link(same, pp.inp(converge, "execute"))
        pp.link(missing, pp.inp(converge, "execute"))
    if frozen:
        h = frozen_hand.use(h, me, acted, acted_reach)  # #2933: a wrapped piece out of its box, a piece onto a plate
    if chicken:
        h = chicken_hand.use(h)  # #2341: E on a part of the cooked bird takes that piece off
    if popcorn:
        h = popcorn_hand.use(h, acted_reach)  # #2352: the popcorn cart's button, case, stack and bin
    if oven:
        # #2872: the oven (build_oven.py UseOven), before the hob's: the tray back into the open oven, food onto the tray, a
        # fried fish finger kept out of its pack, the cooking rule's refusals
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(OVEN))
        missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), oven)
        uses = h.run(pp.class_path(OVEN) + ":UseOven", target=typed, Hit=h.get("HitActor"),
                     HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
        unused = h.branch(pp.out(uses, "Used"))
        acted_reach(h)
        h = h.fork(unused, h.y + 250)
        placing = h.branch(pp.out(uses, "Place"))
        h.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
        acted(h)
        h = h.fork(placing, h.y + 200)
        usual = h.branch(pp.out(uses, "PutBack"))
        return_home(h)
        h = h.fork(usual, h.y + 200)
        grab = pp.out(uses, "GrabOverride")
        same = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
        h.set("HitActor", grab)  # food on the tray rather than the tray
        converge = h.named("Utilities|FlowControl|Sequence")
        h.step(converge, exec_out="then_0")
        pp.link(same, pp.inp(converge, "execute"))
        pp.link(missing, pp.inp(converge, "execute"))
    if hob:
        # #2642: the hob, the pan and the eggs (build_hob.py UseHob): a place on the hob, a put-back, a grab of another box
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(HOB))
        missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), hob)
        uses = h.run(pp.class_path(HOB) + ":UseHob", target=typed, Hit=h.get("HitActor"),
                     HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
        unused = h.branch(pp.out(uses, "Used"))
        acted_reach(h)
        h = h.fork(unused, h.y + 250)
        placing = h.branch(pp.out(uses, "Place"))
        h.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
        acted(h)
        h = h.fork(placing, h.y + 200)
        usual = h.branch(pp.out(uses, "PutBack"))
        return_home(h)
        h = h.fork(usual, h.y + 200)
        grab = pp.out(uses, "GrabOverride")
        same = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=grab))
        h.set("HitActor", grab)
        converge = h.named("Utilities|FlowControl|Sequence")
        h.step(converge, exec_out="then_0")
        pp.link(same, pp.inp(converge, "execute"))
        pp.link(missing, pp.inp(converge, "execute"))
    if drinks:
        # #2641: the milk carton in the hand aimed at a drinking glass pours (build_drinks.py UseDrinks)
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(DRINKS))
        missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), drinks)
        uses = h.run(pp.class_path(DRINKS) + ":UseDrinks", target=typed, Hit=h.get("HitActor"),
                     HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
        unused = h.branch(pp.out(uses, "Used"))
        acted_reach(h)
        converge = h.named("Utilities|FlowControl|Sequence")
        h = h.fork(unused, h.y + 250)
        h.step(converge, exec_out="then_0")
        pp.link(missing, pp.inp(converge, "execute"))
    if waste_hand.present():
        h = waste_hand.use(h, acted_reach, return_home)  # #2898: a bin under the sink, a bag tied or put in, a drop-off container
    if microwave:
        # #2640: the microwave (build_microwave.py UseMicrowave): its panel and time button, a plate onto the turntable
        found = h.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(MICROWAVE))
        missing = h.branch(h.pure("KismetSystemLibrary:IsValid", Object=found))
        typed = h.cast(found, ["CastToActor"], u.Actor.static_class(), microwave)
        uses = h.run(pp.class_path(MICROWAVE) + ":UseMicrowave", target=typed, Hit=h.get("HitActor"),
                     HasHeld=h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), Held=h.get("HeldActor"))
        unused = h.branch(pp.out(uses, "Used"))
        acted_reach(h)
        h = h.fork(unused, h.y + 250)
        placing = h.branch(pp.out(uses, "Place"))
        h.run(me + ":Release", Location=pp.out(uses, "PlaceLocation"), Rotation=pp.out(uses, "PlaceRotation"), Returned=False)
        acted(h)
        converge = h.named("Utilities|FlowControl|Sequence")
        h = h.fork(placing, h.y + 200)
        h.step(converge, exec_out="then_0")
        pp.link(missing, pp.inp(converge, "execute"))
    if laundry:
        h = laundry_hand.use(h, me, acted_reach)  # #2891: a laundry panel; a garment's refusals and its fold at a wardrobe shelf
    if dishwasher:
        h = dishwasher_hand.use(h, me, acted_reach)  # #2892: the dishwasher's panel; nothing into its racks while it runs
    if watering:
        h = watering_hand.try_use(h, acted)
    if dishes:
        h = dishes_hand.try_use(h, acted)  # #2651: a washable thing at a wash tap, before the stores and the put-down
    if handwash:
        h = handwash_hand.try_use(h, acted_reach)  # #2653: a free hand opens, washes at or shuts a basin tap, or dries on a towel (#2823: the rub ends the reach, as Hand.rub does)
    if toilet_hand.present():
        h = toilet_hand.try_use(h, acted_reach)  # #3346: a toilet's lid or flush button, a paper roll or strip, the paper thrown in
    # #2814: a stored thing (src/stores.js) goes into the free slot of any store nearest the view, before TryTake (a plate
    # aimed at its stack is not swapped for the one under it); at a shut front E opens it and the thing stays in the
    # hand, as the web's store target only exists while open; the press still counts as a use, so its repeats within
    # REPEAT do not put the thing in through the front it just opened
    if santa:
        h = gift_stack.use(h, me, acted)  # #3097: a parcel onto another one's top
    storable = h.op("GreaterEqual_IntInt", A=h.item(h.get("ItemSizes"), h.op("Max", A=h.get("Held"), B=0)), B=0)
    other_aim = h.branch(both(h, h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0), storable))
    aimed = pp.out(h.node_of(me + ":AimSlot"), "Slot")
    no_slot = h.branch(h.op("GreaterEqual_IntInt", A=aimed, B=0))
    shut = h.branch(h.pure(me + ":PutInSlot", result="Used", Slot=aimed))
    acted(h)
    s = h.fork(shut, h.y + 120)
    s.set("LastUse", s.pure("GameplayStatics:GetTimeSeconds"))
    answer(s, False)
    onward = h.at(h.g.add_branch_node())
    pp.feed(onward, "Condition", True)
    pp.link(other_aim, pp.inp(onward, "execute"))
    pp.link(no_slot, pp.inp(onward, "execute"))
    h = h.fork(pp.out(onward, "then"), 1080)
    if fish:
        fishing_hand.guard_pick(h)
    if santa:
        h.run(me + ":AimGift")  # #3097
    taken = h.pure(me + ":TryTake", result="Targeted")
    place = h.branch(taken)
    if santa:
        h.run(me + ":SettleGifts")  # #3097: the parcels that stood on it come down
    acted(h)
    h = h.fork(place, 1150)
    empty = h.branch(h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0))
    # full hand: home?
    # (a stored thing's home is its slot: AimSlot above; its authored pose may hold another thing now)
    away = h.branch(both(h, h.pure(me + ":AimsHome", result="Aims"),
                         h.op("Less_IntInt", A=h.item(h.get("ItemSizes"), h.get("Held")), B=0)))
    return_home(h)
    d = h.fork(away, 1400)
    # a top, the floor indoors or the ground outdoors, turned with the view and the R / RB steps (#2623, hand_place.py)
    d.run(me + ":PlaceSpot")
    nothing = d.branch(d.get("PlaceValid"))
    if digging:
        d = digging_hand.use(d, acted)  # #3581: the sandbox's spade digs on a lawn instead of being put down there
    d.run(me + ":Release", Location=d.get("PlaceLocation"), Rotation=d.get("PlaceRotation"), Returned=False)
    acted(d)
    n = h.fork(nothing, 2000)
    door_cls = u.load_class(None, pp.class_path(hand_stores.DOOR)) if pp.ASSETS.does_asset_exist(hand_stores.DOOR) else None
    if door_cls:
        n = front_first(n, door_cls, answer)
    n = pingping_hand.click(n, acted)  # #3097: a click with nothing in focus hugs Pingping
    if fish:
        n = fishing_hand.eat(n, me, acted, return_home)  # #2697: a bite of a cooked catch
    if hob:
        # #2642: no place for the held thing: a bite of the fried egg (src/cooking.js eat, the held thing's own action)
        found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(HOB))
        missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
        answer(n.fork(missing, 2100), False)
        typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), hob)
        bite = n.run(pp.class_path(HOB) + ":EatHeld", target=typed, Held=n.get("HeldActor"))
        none = n.branch(pp.out(bite, "Used"))
        whole = n.branch(pp.out(bite, "Gone"))
        return_home(n)
        acted(n.fork(whole, 2200))
        n = n.fork(none, 2300)
    if sausages:
        # #2873: a bite of the sausage or the bun / hot dog (build_sausages.py EatSausages; the last bite sends it home, hidden)
        found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(SAUSAGES))
        missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
        answer(n.fork(missing, 2350), False)
        typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), sausages)
        bite = n.run(pp.class_path(SAUSAGES) + ":EatSausages", target=typed, Held=n.get("HeldActor"))
        none = n.branch(pp.out(bite, "Used"))
        whole = n.branch(pp.out(bite, "Gone"))
        return_home(n)
        acted(hand_bite.after(n.fork(whole, 2450), me, pp.out(bite, "Bit"), n.get("HeldActor"), hand_bite.MEAL))
        n = n.fork(none, 2550)
    if frozen:
        n = frozen_hand.eat(n, me, acted, return_home)  # #2933: unwrap, the frozen refusal or a bite of the held piece
    if oven:
        # #2872: a bite of the fish finger (build_oven.py EatOven; the last bite sends it home to its pack, hidden)
        found = n.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(OVEN))
        missing = n.branch(n.pure("KismetSystemLibrary:IsValid", Object=found))
        answer(n.fork(missing, 2400), False)
        typed = n.cast(found, ["CastToActor"], u.Actor.static_class(), oven)
        bite = n.run(pp.class_path(OVEN) + ":EatOven", target=typed, Held=n.get("HeldActor"))
        none = n.branch(pp.out(bite, "Used"))
        whole = n.branch(pp.out(bite, "Gone"))
        return_home(n)
        acted(hand_bite.after(n.fork(whole, 2500), me, pp.out(bite, "Bit"), n.get("HeldActor"), hand_bite.STICK))
        n = n.fork(none, 2600)
    answer(n, False)
    # #2823: empty hand falling through to UseDoor/UseClick on a BP_LundenSwingDoor (door, cabinet, tap, switch, button) -> reach
    ef = h.fork(empty, 2600)
    if door_cls:
        no_hit = ef.branch(ef.pure("KismetSystemLibrary:IsValid", Object=ef.get("HitActor")))
        parent = ef.pure("Actor:GetAttachParentActor", target=ef.get("HitActor"))
        cast_d = ef.at(ef.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
        if not ef.g.retarget_node_class(cast_d, u.Actor.static_class(), door_cls):
            raise RuntimeError("Could not cast to BP_LundenSwingDoor for hand reach")
        ef.step(cast_d)
        pp.link(parent, pp.inp(cast_d, "Object"))
        ef.run(me + ":StartReach", WorldPoint=ef.get("HitPoint"))
        m_ef = ef.at(ef.g.add_branch_node())
        pp.feed(m_ef, "Condition", True)
        ef.step(m_ef, exec_out="then")
        pp.link(no_hit, pp.inp(m_ef, "execute"))
        pp.link(pp.out(cast_d, "CastFailed"), pp.inp(m_ef, "execute"))
    answer(ef, False)
    binoculars_hand.build(bp, me)  # #2897: the binoculars' scope (right mouse, wheel)
    if hall:
        hall_hand.build(bp, me)  # #2899: the hall's jacket and shoes (shown once tidyHall is known, the hook's pose, the task)
    if drawer:
        secretary_hand.build(bp, me)  # #2837
    if laundry:
        laundry_hand.build_cleanup(bp, me)
    if hall or laundry:
        tidy, args = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
        tidy.branch(args["Everything"])
        if laundry:
            tidy.run(me + ":TidyLaundry")
        if hall:
            tidy.run(me + ":TidyHall")
    ev = pp.events(bp)
    pp.event(ev, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    if squirrel_nut_hand.present():
        ev.run(me + ":EnsureSharedNuts")
    ev.run("KismetSystemLibrary:K2_SetTimer", FunctionName="RestoreHome", Time=0.1, bLooping=True)
    binoculars_hand.begin(ev)  # #2897: ticks when paused, only to lower the scope in the menu
    if drawer:
        secretary_hand.begin(ev)  # #2837
    if hall:
        hall_hand.begin(ev)  # #2899
    tick_ev = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 450)
    ev = binoculars_hand.paused(ev, me)  # #2897: paused, only the scope goes down; the rest of the tick waits
    ev.run(me + ":UpdateInventoryHud")
    ev.run(me + ":TickBite")  # #2341: before the arm is posed
    if digging:
        ev = digging_hand.tick(ev)  # #3581: the arm goes along with the spade
    ev.run(me + ":PoseHand", Delta=pp.out(tick_ev, "DeltaSeconds"))
    ev.run(me + ":UpdatePlacement")
    ev.run(me + ":PoseGhost")
    if cat:
        ev = cat_hand.tick(ev, me)  # #2956: carried, the indoor cat's ring where E puts it down
    if basket:
        ev = basket_hand.tick(ev, me)  # #3007: the basketball's dribble and catch
    if flashlight:
        tick = ev.named("Utilities|FlowControl|Sequence")
        ev.step(tick, exec_out="then_1")
        release = ev.fork(pp.out(tick, "then_0"), 1000)
        release.branch(release.get("FlashlightClickHeld"))
        pc = release.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        release.branch(release.pure("KismetSystemLibrary:IsValid", Object=pc))
        down = pad_input.key(release, pc, "LeftMouseButton", "IsInputKeyDown")
        release.branch(release.op("Not_PreBool", A=down))
        release.set("FlashlightClickHeld", False)
        # #2827: the pad's RT is the left mouse button here; the controller's click binding knows only the mouse. A press
        # (just pressed or down: an injected console key reports them a frame apart) counts once until RT is let go.
        trigger = ev.named("Utilities|FlowControl|Sequence")
        ev.step(trigger, exec_out="then_1")
        pull = ev.fork(pp.out(trigger, "then_0"), 1300)
        pc = pull.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        pull.branch(pull.pure("KismetSystemLibrary:IsValid", Object=pc))
        rt = pad_input.PAD["LeftMouseButton"]
        pressed = pull.op("BooleanOR", A=pull.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=rt),
                          B=pull.pure("PlayerController:IsInputKeyDown", target=pc, Key=rt))
        edge = pull.branch(pull.op("BooleanAND", A=pressed, B=pull.op("Not_PreBool", A=pull.get("PadTriggerHeld"))))
        pull.set("PadTriggerHeld", True)
        pull.run(me + ":TryFlashlightClick")
        idle = pull.fork(edge, 1500)
        idle.set("PadTriggerHeld", idle.pure("PlayerController:IsInputKeyDown", target=pc, Key=rt))
    if peer:
        ev = peer_hand.menu_keys(ev)  # #2672: another player's choice menu takes the number keys and the wheel while it shows
    ev = binoculars_hand.tick(ev, me)  # #2897: while raised the wheel is the scope's
    inventory.tick(ev, me, carry["keys"])
    pp.compiled(bp)
    defaults(bp, carry, plan, icons, flashlight, meshes, ghost, materials, contract)
    binoculars_hand.defaults(u.get_default_object(bp.generated_class()), carry["items"], binoculars)
    if hall:
        hall_hand.defaults(u.get_default_object(bp.generated_class()), carry, hall)  # #2899
    if drawer:
        secretary_hand.defaults(u.get_default_object(bp.generated_class()), carry, drawer)  # #2837
    if laundry:
        laundry_hand.defaults(u.get_default_object(bp.generated_class()), carry, laundry)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    m = json.loads((Path(args[0]) if args else REPO / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))
    carry = hand_soft.extend(m["interaction"]["carry"], m)  # #3383: + the soft tops, after the hard ones
    # #3412: preserve the indices read by the hand, cats and mess. Stamp only the surface mask.
    mask = json.loads((REPO / "tools/unreal-engine/furniture-visibility.json").read_text(encoding="utf-8"))["topMask"]
    if len(mask) != len(carry["surfaces"]) or not all(isinstance(value, bool) for value in mask):
        raise RuntimeError("Re-export furniture-visibility.json and the matching hard and soft tops")
    carry["looseTops"] = mask
    flashlight = m["interaction"].get("flashlight", {})
    binoculars = m["interaction"].get("binoculars")  # #2897
    coffee = m["interaction"].get("coffee")
    if coffee:
        carry["deskCups"] = [cup["id"] for cup in coffee["cups"]]
        items = [coffee["jug"], coffee["scoop"], *coffee["cups"]]
        carry["items"].extend({
            "id": tool["id"], "held": tool["held"], "pocketable": tool in coffee["cups"],
            "grab": {"half": tool["pick"]["halfCm"]}, "icon": inventory.WEB_ICONS["cup"] if tool in coffee["cups"] else inventory.FALLBACK_ICON,
            "hand": tool["held"].get("hand"), "rest": {"lift": 0, "axes": {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}},
        } for tool in items)
        coffee = u.load_class(None, pp.class_path(COFFEE))
        if not coffee:
            raise RuntimeError("Build the kitchen Blueprint before the hand (build_coffee.py)")
    hob = m["interaction"].get("hob")
    if hob:
        # #2642: the pan (a stored thing whose one slot rides in its drawer), the raw egg and the fried egg
        identity = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}
        pan = hob["pan"]
        carry.setdefault("stores", []).append({"id": "panDrawer", "name": "lådan under hällen", "front": pan["drawer"], "slots": [
            {"location": {"unreal": pan["location"]}, "axes": pan["axes"], "size": pan["size"], "accepts": "pan", "rides": True}]})
        for tool, icon, store in ((pan, inventory.FALLBACK_ICON, {"id": "panDrawer", "front": pan["drawer"], "slot": 0, "size": pan["size"], "type": "pan"}),
                                  (hob["rawEgg"], "\U0001F95A", None), (hob["egg"], inventory.WEB_ICONS["friedEgg"], None),
                                  *(((hob["fish"], inventory.WEB_ICONS["fishFinger"], None),) if "fish" in hob else ())):  # #2847
            carry["items"].append({"id": tool["id"], "held": {k: v for k, v in tool["held"].items() if k != "hand"}, "pocketable": False,  # (UpdateHob shows the pan's and the eggs' parts by state, so none goes into a pocket)
                                  
                                   "grab": {"half": tool["pick"]["halfCm"]}, "icon": icon, "hand": tool["held"].get("hand"),
                                   "rest": {"lift": 0, "axes": identity}, **({"store": store} if store else {})})
        hob = u.load_class(None, pp.class_path(HOB))
        if not hob:
            raise RuntimeError("Build the hob Blueprint before the hand (build_hob.py)")
    fish = fishing_hand.present() and bool(fishing_hand.items(m))
    if fish:
        carry["items"].extend(fishing_hand.items(m))  # #2697: the kept catches
        inventory.EXTRA_LEVELS.append(fishing_hand.LEVEL)  # (restored once their level is visible too)
    digging = digging_hand.present(m)
    if digging:
        carry["items"].extend(digging_hand.items(m))  # #3581: the sandboxes' toys and the worms
        inventory.EXTRA_LEVELS.append(digging_hand.LEVEL)
    drinks = m["interaction"].get("drinks")
    if drinks:
        # #2641: the milk carton (a carry item whose home is its fridge shelf; it goes into a pocket, as the web's Milk)
        c = drinks["carton"]
        carry["items"].append({"id": c["id"], "held": {k: v for k, v in c["held"].items() if k != "hand"}, "pocketable": True,
                               "grab": {"half": c["pick"]["halfCm"]}, "icon": inventory.WEB_ICONS["milk"], "hand": c["held"].get("hand"),
                               "rest": {"lift": 0, "axes": {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}}})
        drinks = u.load_class(None, pp.class_path(DRINKS))
        if not drinks:
            raise RuntimeError("Build the drinks Blueprint before the hand (build_drinks.py)")
    if waste_hand.present() and m["interaction"].get("waste"):
        import build_waste  # (#2898: the three tied bags; their level must be visible before the hand restores them)
        carry["items"].extend(build_waste.carry_items(m))
        inventory.EXTRA_LEVELS.append(waste_hand.LEVEL)
    microwave = None
    if m["interaction"].get("microwave"):
        microwave = u.load_class(None, pp.class_path(MICROWAVE))  # #2640
        if not microwave:
            raise RuntimeError("Build the microwave Blueprint before the hand (build_microwave.py)")
    sausages = m["interaction"].get("sausages")
    if sausages and pp.ASSETS.does_asset_exist(SAUSAGES):
        # #2873: the sausages and the buns (carry items that wait hidden at their pack's / bag's home, BP_LundenSausages
        # shows them by state, so none goes into a pocket)
        for row, icon in (*((r, "sausage") for r in sausages["sausages"]), *((r, "hotdogBun") for r in sausages["buns"])):
            carry["items"].append({"id": row["id"], "held": {k: v for k, v in row["held"].items() if k != "hand"}, "pocketable": False,
                                   "grab": {"half": row["pick"]["halfCm"]}, "icon": inventory.WEB_ICONS[icon], "hand": row["held"].get("hand"),
                                   "rest": {"lift": 0, "axes": {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}}})
        sausages = u.load_class(None, pp.class_path(SAUSAGES))
        inventory.EXTRA_LEVELS.append("/Game/Lunden/Generated/Kitchen/Level_l1007_sausages")
    else:
        sausages = None
    toaster = toaster_hand.present(m)
    if toaster:  # #2341: the toaster and its drawer (Level_l1007_toaster)
        carry.setdefault("stores", []).extend(toaster_hand.stores(m))
        carry["items"].extend(toaster_hand.items(m))
        inventory.EXTRA_LEVELS.append(toaster_hand.LEVEL)
    frozen = frozen_hand.present(m)
    if frozen:
        carry["items"].extend(frozen_hand.items(m))  # #2933: the frozen meals' pieces
        inventory.EXTRA_LEVELS.append(frozen_hand.LEVEL)
    chicken = chicken_hand.present(m)
    if chicken:
        carry["items"].extend(chicken_hand.items(m))  # #2341: the pieces off the cooked bird
        inventory.EXTRA_LEVELS.append(chicken_hand.LEVEL)
    popcorn = popcorn_hand.present(m)
    if popcorn:
        carry["items"].extend(popcorn_hand.items(m))  # #2352: the popcorn tubs
        inventory.EXTRA_LEVELS.append(popcorn_hand.LEVEL)
    saber = saber_hand.present()
    if saber:
        carry["items"].extend(saber_hand.items())  # #3064: the lightsaber (Level_l1007_interaction, build_saber.py)
    harpoon = harpoon_hand.present()
    if harpoon:
        carry["items"].extend(harpoon_hand.items())  # #3066: the harpoon gun (Level_l1007_interaction, build_harpoon.py)
    rifle = rifle_hand.present()
    if rifle:  # #3069: the AK-47 and its drawer (Level_l1007_interaction, build_rifle.py)
        carry.setdefault("stores", []).extend(rifle_hand.stores())
        carry["items"].extend(rifle_hand.items())
    spray = spray_hand.present()
    if spray:
        carry["items"].extend(spray_hand.items())  # #3078: the spray cans (Level_l1007_interaction, build_spray.py)
    balloon = balloon_hand.present()
    if balloon:
        carry["items"].extend(balloon_hand.items())  # #3343: the balloon's basket beers (Level_kvarteret_interaction, build_balloon.py)
    lounge = lounge_beer_hand.present()
    if lounge:
        carry["items"].extend(lounge_beer_hand.items())  # #3413 (Level_l1007_interaction, build_lounge_beer.py)
    santa = santa_hand.present(m)
    if santa:
        carry["items"].extend(santa_hand.items())  # #3239: the gifts Santa hands out (Level_l1007_interaction, build_santa.py)
    oven = None
    if m["interaction"].get("oven"):
        oven = u.load_class(None, pp.class_path(OVEN))  # #2872
        if not oven:
            raise RuntimeError("Build the oven Blueprint before the hand (build_oven.py)")
    fries = m["interaction"].get("airFryer", {}).get("fries")
    if fries:
        carry["items"].extend(fryer_fries.carry_items(fries["bunch"], inventory.WEB_ICONS["fries"]))
        inventory.EXTRA_LEVELS.append(fryer_fries.LEVEL)
    if len(carry["keys"]) != inventory.SLOTS:
        raise RuntimeError("The web's inventory keys must name all five slots")
    watering = bool(m["interaction"].get("watering"))
    if "hand" not in carry:
        raise RuntimeError("measurements.json interaction.carry.hand is missing: re-export with this commit (#2619, export-hand.js)")
    if "outdoor" not in carry:
        raise RuntimeError("measurements.json interaction.carry.outdoor is missing: re-export with this commit (#2623)")
    # #2865: the walkable roofs' boxes, where a steeper support may take a thing (hand_place.py OnRoof)
    carry["outdoor"]["roofs"] = [[r["min"], r["max"]] for r in m["spawn"]["roofs"]["rows"]]
    sources = (Path(__file__), Path(pp.__file__), Path(inventory.__file__), Path(hand_arm.__file__),
               Path(hand_look.__file__), Path(hand_motion.__file__), hand_arm.CONTRACT_PATH,
               Path(pad_input.__file__), Path(hand_stores.__file__), Path(hand_place.__file__), Path(cue_hand.__file__), Path(flute_hand.__file__),
               Path(say_hud.__file__), Path(hand_bite.__file__), Path(hand_tops.__file__), Path(hand_soft.__file__))
    if watering:
        sources += (Path(watering_hand.__file__),)
    handwash = pp.ASSETS.does_asset_exist(handwash_hand.COMPONENT)
    if handwash:
        sources += (Path(handwash_hand.__file__),)
    dishes = pp.ASSETS.does_asset_exist(dishes_hand.COMPONENT)
    if dishes:
        sources += (Path(dishes_hand.__file__),)
    if toilet_hand.present():  # #3346
        sources += (Path(toilet_hand.__file__),)
    laundry = m["interaction"].get("laundry") if laundry_hand.present() else None  # #2891
    if laundry:
        laundry = {key: laundry[key] for key in ("garments", "wardrobes")}
        sources += (Path(laundry_hand.__file__),)
    dishwasher = dishwasher_hand.present()  # #2892
    if dishwasher:
        sources += (Path(dishwasher_hand.__file__),)
    cat = pp.ASSETS.does_asset_exist(cat_hand.CONTROL)
    if cat:
        sources += (Path(cat_hand.__file__),)
    pony = pp.ASSETS.does_asset_exist(pony_hand.CONTROL)
    if pony:
        sources += (Path(pony_hand.__file__),)
    if duck_hand.present():  # #2939
        sources += (Path(duck_hand.__file__),)
    if picnic_hand.present():  # #3029
        sources += (Path(picnic_hand.__file__),)
    peer = all(pp.ASSETS.does_asset_exist(p) for p in (peer_hand.PEER, peer_hand.SHARED))
    if peer:
        sources += (Path(peer_hand.__file__),)
    if fish:
        sources += (Path(fishing_hand.__file__), fishing_hand.SHARK, fishing_hand.MUSSELS)  # (#2355: the fins' carry row; #2969: the mussels')
    if digging:
        sources += (Path(digging_hand.__file__),)  # #3581
    basket = basket_hand.present()  # #2685
    if basket:
        sources += (Path(basket_hand.__file__),)
    nerf = nerf_hand.present()  # #2714
    if nerf:
        sources += (Path(nerf_hand.__file__),)
    if saber:  # #3064
        sources += (Path(saber_hand.__file__),)
    if harpoon:  # #3066
        sources += (Path(harpoon_hand.__file__),)
    if rifle:  # #3069
        sources += (Path(rifle_hand.__file__), rifle_hand.CONTRACT)
    if spray:  # #3078
        sources += (Path(spray_hand.__file__), spray_hand.CONTRACT)
    if santa:
        sources += (Path(santa_hand.__file__), Path(gift_stack.__file__))  # (its carry rows are in `carry` below)
    if balloon:  # #3343 (its carry rows are in `carry` below)
        sources += (Path(balloon_hand.__file__),)
    if lounge:  # #3413
        sources += (Path(lounge_beer_hand.__file__),)
    sources += (Path(binoculars_hand.__file__), Path(pingping_hand.__file__))  # #2897, #3097
    if mess_hand.present():  # #2900
        sources += (Path(mess_hand.__file__),)
    if sandwich_hand.present():  # #2916
        sources += (Path(sandwich_hand.__file__),)
    if waste_hand.present():  # #2898
        sources += (Path(waste_hand.__file__),)
    if squirrel_nut_hand.present():  # #2947
        sources += (Path(squirrel_nut_hand.__file__),)
    if grill_hand.present():  # #2873
        sources += (Path(grill_hand.__file__),)
    if frozen:  # #2933
        sources += (Path(frozen_hand.__file__),)
    if toaster:  # #2341
        sources += (Path(toaster_hand.__file__),)
    if chicken:  # #2341
        sources += (Path(chicken_hand.__file__),)
    if popcorn:  # #2352
        sources += (Path(popcorn_hand.__file__),)
    if fries:
        sources += (Path(fryer_fries.__file__),)
    remote = tv_hand.present()  # #2687
    if remote:
        sources += (Path(tv_hand.__file__), tv_hand.CONTRACT)  # #3220: the remote's reach
    hall = m["interaction"].get("hallCare")  # #2899
    if hall:
        sources += (Path(hall_hand.__file__),)
    drawer = m["interaction"].get("secretary", {}).get("drawer")  # #2837
    if drawer:
        sources += (Path(secretary_hand.__file__),)
        import tasks_audio  # (the pling it plays: built here when build_tasks.py has not run yet)
        tasks_audio.build(Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())))
    files = inventory.icon_files(carry["items"])
    image_hashes = {symbol: hashlib.sha256(file.read_bytes()).hexdigest() for symbol, file in files.items()}
    spec = hashlib.sha256(b"".join(p.read_bytes() for p in sources).replace(b"\r\n", b"\n")
                          + json.dumps([carry, m["plan"]["size"], image_hashes, flashlight, binoculars, cue_hand.pose_item(), flute_hand.pose_item()]
                                                      + ([hall] if hall else []) + ([laundry] if laundry else []), sort_keys=True).encode()).hexdigest()
    exists = all(pp.ASSETS.does_asset_exist(p) for p in (PATH, inventory.WIDGET, binoculars_hand.HUD))
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    check = "--check" in argv
    reuse_art = "--reuse-art" in argv
    icons = inventory.icon_textures(files, check)  # (#2355: --reuse-art imports a new item's icon texture too; the widget stays)
    curls = hand_arm.curls_of(flute_hand.with_flute(cue_hand.with_cue(carry["items"])))
    if check:
        if stored != spec:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {spec[:16]})")
        hand_arm.loaded(curls)
        hand_place.loaded()
    elif stored == spec and "--force" not in argv:
        u.log(f"LUNDEN_HAND {PATH}: unchanged, nothing saved")
    else:
        if reuse_art:
            if not all(pp.ASSETS.does_asset_exist(p) for p in (inventory.WIDGET, binoculars_hand.HUD, binoculars_hand.MASK)):
                raise RuntimeError("Run build_hand.py without --reuse-art to generate the HUD and scope")
            hud = pp.ASSETS.load_asset(inventory.WIDGET)
            hand_arm.suit_art()  # #3233: the suit's hand mesh and glove finish, once
            meshes = hand_arm.loaded(curls)
            ghost = hand_place.loaded()
            materials, contract = None, hand_arm.load_contract()
            bp = pp.fresh_component(PATH, FUNCTIONS + RETIRED)
        else:
            # Disconnect the previous Hand graphs before replacing the widget function they call.
            bp = pp.fresh_component(PATH, FUNCTIONS + RETIRED)
            hud = inventory.widget(carry["keys"], flashlight.get("useLabel", ""))
            if not pp.ASSETS.save_loaded_asset(hud, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + inventory.WIDGET)
            binoculars_hand.build_assets(binoculars or {})  # #2897: build the typed scope overlay before the hand
            meshes, materials, contract = hand_arm.build_assets(carry["hand"], curls)
            ghost = hand_place.ghost_material()
        build(bp, carry, m["plan"], hud, icons, coffee, watering, flashlight, meshes, ghost, hob, handwash=handwash, dishes=dishes,
              drinks=drinks, microwave=microwave, oven=oven, laundry=laundry, dishwasher=dishwasher, cat=cat, pony=pony, peer=peer, basket=basket, remote=remote, fish=fish, digging=digging, nerf=nerf, saber=saber, harpoon=harpoon, rifle=rifle, spray=spray,
              materials=materials, contract=contract, binoculars=binoculars, hall=hall, drawer=drawer, sausages=sausages, frozen=frozen, chicken=chicken, toaster=toaster,
              popcorn=popcorn, santa=santa)
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
    u.log("LUNDEN_HAND_OK")


main(sys.argv[1:])
