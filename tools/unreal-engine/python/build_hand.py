"""#2613: take a thing in the hand, hold it in the view and put it down, /Game/Lunden/Player/BPC_LundenHand
(player-extensions.json row Hand), after src/holdable.js Holdable and src/main.js floorSpot / snapSpot / placeYaw.

    run-python.ps1 tools/unreal-engine/python/build_hand.py [<measurements.json>] [--check | --force]

TryUse() -> Used is what E, the left mouse button and the pad's X do first (the controller's UseDoor and the rest): an
empty hand takes the thing under the view (its grab box, build_interaction.py, tag "carry:<id>"), a full hand puts it home
(looking at its home), else on the nearest top or the floor under the view, on the web's grid and turn. A second call
within 0.1 s answers Used again without acting: one press reaches both callers. The held thing hangs on the player camera
manager, so it follows the view of the same frame. Every number comes from the export's `interaction.carry`.
#2626 restores changed placements and the held item from the active player's save, using the exported item IDs.

Run before build_player.py (its row loads this class). Logs LUNDEN_HAND_OK.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import player_parts as pp  # noqa: E402

PATH = "/Game/Lunden/Player/BPC_LundenHand"
REPO = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve().parents[1]
SPEC_TAG = "Lunden.SpecHash"
REACH_SLACK, HOME_RADIUS, REPEAT = 5.0, 6.0, 0.1  # cm past the first hit; cm round the home beyond the grab box; s
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
STRING = pp.BP.get_basic_type_by_name("string")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
LEVEL = "L_Lunden"
INTERACTION_LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
VARIABLES = {"ItemTags": pp.array(pp.NAME), "HeldLocation": pp.array(pp.VEC), "HeldRotation": pp.array(pp.ROT),
             "RestRotation": pp.array(pp.ROT), "RestLift": pp.array(pp.REAL), "GrabRadius": pp.array(pp.REAL),
             "TopMin": pp.array(pp.VEC), "TopMax": pp.array(pp.VEC), "RugCentre": pp.array(pp.VEC), "RugHalf": pp.array(pp.VEC),
             "RugRound": pp.array(pp.BOOL), "Floors": pp.array(pp.REAL), "PlanMax": pp.VEC, "HoleMin": pp.VEC, "HoleMax": pp.VEC,
             "Reach": pp.REAL, "Grid": pp.REAL, "FloorGrid": pp.REAL, "Margin": pp.REAL, "Turn": pp.REAL,
             "Held": pp.INT, "HeldActor": ACTOR, "HeldBox": ACTOR, "HomeLocation": pp.array(pp.VEC),
             "HomeRotation": pp.array(pp.ROT), "HomeKnown": pp.array(pp.BOOL), "Eye": pp.VEC, "Ahead": pp.VEC, "HitDistance": pp.REAL,
             "HitActor": ACTOR, "SpotDistance": pp.REAL, "Spot": pp.VEC, "SpotTop": pp.INT, "LastUse": pp.REAL,
             "HomeReady": pp.BOOL, "HomeProfile": STRING,
             "Count": pp.INT, "Along": pp.REAL, "DX": pp.REAL, "DY": pp.REAL, "Radius": pp.REAL, "Rel": pp.VEC}  # (the last five: one promotable output per use)
FUNCTIONS = ("Look", "FindSpot", "CacheHome", "Take", "RememberHome", "Release", "RestoreHome", "TryUse")


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


def defaults(bp, c, plan):
    for r in c["rugs"]:
        if r["yaw"]:
            raise RuntimeError("A turned rug: FindSpot only knows straight ones")
    d = u.get_default_object(bp.generated_class())
    items, n = c["items"], len(c["items"])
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
            "Turn": float(c["turn"]), "Held": -1, "LastUse": -1.0, "HomeLocation": [u.Vector()] * n, "HomeRotation": [u.Rotator()] * n,
            "HomeKnown": [False] * n}.items():
        d.set_editor_property(name, v)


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


def item_tag(g, item):
    return g.pure("KismetStringLibrary:Conv_StringToName",
                  InString=g.pure("KismetStringLibrary:Concat_StrStr", A="carry:",
                                  B=g.pure("KismetStringLibrary:Conv_NameToString", InName=item)))


def placement_key(g, item):
    return g.pure("KismetStringLibrary:Concat_StrStr", A=LEVEL + ":",
                  B=g.pure("KismetStringLibrary:Conv_NameToString", InName=item))


def restore_home(bp, me, camera):
    g, _ = pp.function(bp, "RestoreHome")
    g.branch(g.op("Not_PreBool", A=g.get("HomeReady")))
    owner = g.pure("ActorComponent:GetOwner")
    g.branch(g.op("EqualEqual_ObjectObject", A=owner,
                  B=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera(g)))
    other = g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=LEVEL,
                           B=g.pure("GameplayStatics:GetCurrentLevelName", bRemovePrefixString=True)))
    off_map = g.fork(other, 1700)
    off_map.set("HomeReady", True)
    off_map.run("KismetSystemLibrary:K2_ClearTimer", FunctionName="RestoreHome")

    # The carry boxes are in the streamed interaction level. Apply the saved poses before enabling input.
    streaming = g.pure("GameplayStatics:GetStreamingLevel", PackageName=INTERACTION_LEVEL)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=streaming))
    g.branch(g.pure("LevelStreaming:IsLevelVisible", target=streaming))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("HomeProfile", g.get("PlayerId", SAVE, saved))
    held = g.node_of(MAP + "Map_Find", TargetMap=g.get("HandItems", SAVE, saved), Key=LEVEL)
    item, index, done = g.loop(g.get("ItemTags"))
    pose = g.node_of(MAP + "Map_Find", TargetMap=g.get("HomeTransforms", SAVE, saved), Key=placement_key(g, item))
    in_hand = both(g, pp.out(held, "ReturnValue"),
                   g.op("EqualEqual_NameName", A=pp.out(held, "Value"), B=item))
    g.branch(g.op("BooleanOR", A=pp.out(pose, "ReturnValue"), B=in_hand))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=item_tag(g, item))
    box, _, _ = g.loop(boxes)
    thing = g.pure("Actor:GetAttachParentActor", target=box)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=thing))
    g.run(me + ":CacheHome", Index=index, Thing=thing)
    no_pose = g.branch(pp.out(pose, "ReturnValue"))
    unpack = g.node_of("KismetMathLibrary:BreakTransform", InTransform=pp.out(pose, "Value"))
    g.run("Actor:K2_SetActorLocationAndRotation", target=thing, NewLocation=pp.out(unpack, "Location"),
          NewRotation=pp.out(unpack, "Rotation"), bSweep=False, bTeleport=True)
    after_pose = g.named("Utilities|FlowControl|Sequence")
    g.step(after_pose, exec_out="then_0")
    pp.link(no_pose, pp.inp(after_pose, "execute"))
    g.branch(in_hand)
    g.run(me + ":Take", Index=index, Thing=thing, Box=box)

    finish = g.fork(done, 2400)
    finish.set("HomeReady", True)
    finish.run("KismetSystemLibrary:K2_ClearTimer", FunctionName="RestoreHome")


def remember_home(bp):
    g, p = pp.function(bp, "RememberHome", [("Index", pp.INT), ("Thing", ACTOR),
                                            ("PickedUp", pp.BOOL), ("Returned", pp.BOOL)])
    profile = g.get("HomeProfile")
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=profile, B=""))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=profile))
    hands = g.get("HandItems", SAVE, saved)
    item = g.item(g.get("ItemTags"), p["Index"])
    put_down = g.branch(p["PickedUp"])
    g.run(MAP + "Map_Add", TargetMap=hands, Key=LEVEL, Value=item)
    g.run(LIBRARY + ":WriteSave", Save=saved)

    release = g.fork(put_down, 900)
    release.run(MAP + "Map_Remove", TargetMap=hands, Key=LEVEL)
    poses = release.get("HomeTransforms", SAVE, saved)
    key = placement_key(release, item)
    moved = release.branch(p["Returned"])
    release.run(MAP + "Map_Remove", TargetMap=poses, Key=key)
    after_pose = release.named("Utilities|FlowControl|Sequence")
    release.step(after_pose, exec_out="then_0")
    release.run(LIBRARY + ":WriteSave", Save=saved)
    place = release.fork(moved, 1550)
    place.run(MAP + "Map_Add", TargetMap=poses, Key=key, Value=place.pure("Actor:GetTransform", target=p["Thing"]))
    pp.link(place.exec, pp.inp(after_pose, "execute"))


def build(carry, plan):
    bp = pp.fresh_component(PATH, FUNCTIONS)
    pp.variables(bp, VARIABLES)
    me = pp.class_path(PATH)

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
    square = both(f, inside(f, dx, neg[0], half[0]), inside(f, dy, neg[1], half[1]))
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

    # Take(Index, Thing, Box)
    g, p = pp.function(bp, "Take", [("Index", pp.INT), ("Thing", ACTOR), ("Box", ACTOR)])
    g.run(me + ":CacheHome", Index=p["Index"], Thing=p["Thing"])
    g.set("Held", p["Index"])
    g.set("HeldActor", p["Thing"])
    g.set("HeldBox", p["Box"])
    g.set("Count", g.op("Add_IntInt", A=g.get("Count"), B=1))
    g.run("Actor:SetActorEnableCollision", target=p["Box"], bNewActorEnableCollision=False)
    g.run("Actor:K2_AttachToActor", target=p["Thing"], ParentActor=camera(g), LocationRule="SnapToTarget", RotationRule="SnapToTarget",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=p["Thing"], NewRelativeLocation=g.item(g.get("HeldLocation"), p["Index"]), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=p["Thing"], NewRelativeRotation=g.item(g.get("HeldRotation"), p["Index"]), bSweep=False, bTeleport=True)

    remember_home(bp)

    # Release(Location, Rotation, Returned)
    g, p = pp.function(bp, "Release", [("Location", pp.VEC), ("Rotation", pp.ROT), ("Returned", pp.BOOL)])
    g.run("Actor:K2_DetachFromActor", target=g.get("HeldActor"), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=g.get("HeldActor"), NewLocation=p["Location"], NewRotation=p["Rotation"],
          bSweep=False, bTeleport=True)
    g.run("Actor:SetActorEnableCollision", target=g.get("HeldBox"), bNewActorEnableCollision=True)
    g.run(me + ":RememberHome", Index=g.get("Held"), Thing=g.get("HeldActor"), PickedUp=False, Returned=p["Returned"])
    g.set("Held", -1)

    restore_home(bp, me, camera)

    # TryUse() -> Used
    g, _ = pp.function(bp, "TryUse", [], [("Used", pp.BOOL)])

    def answer(h, used):
        h.ret(Used=used)

    def acted(h):
        h.set("LastUse", h.pure("GameplayStatics:GetTimeSeconds"))
        answer(h, True)
    loading = g.branch(g.get("HomeReady"))
    answer(g.fork(loading, 450), False)
    again = g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("LastUse")), B=REPEAT)
    fresh = g.branch(g.op("BooleanAND", A=again, B=g.op("GreaterEqual_DoubleDouble", A=g.get("LastUse"), B=0)))
    answer(g, True)
    h = g.fork(fresh, 700)
    h.run(me + ":Look")
    empty = h.branch(h.op("GreaterEqual_IntInt", A=h.get("Held"), B=0))
    # full hand: home?
    held = h.get("Held")
    home = h.item(h.get("HomeLocation"), held)
    h.set("Rel", h.op("Subtract_VectorVector", A=home, B=h.get("Eye")))
    rel = h.get("Rel")
    h.set("Along", h.op("Dot_VectorVector", A=rel, B=h.get("Ahead")))
    along = h.get("Along")
    across = h.op("VSize", A=h.op("Subtract_VectorVector", A=rel, B=h.op("Multiply_VectorFloat", A=h.get("Ahead"), B=along)))
    h.set("Radius", h.op("Add_DoubleDouble", A=h.item(h.get("GrabRadius"), held), B=HOME_RADIUS))
    radius = h.get("Radius")
    limit = h.op("Add_DoubleDouble", A=h.get("HitDistance"), B=radius)
    away = h.branch(both(h, inside(h, along, 0, limit), h.op("Less_DoubleDouble", A=along, B=h.get("Reach")), h.op("Less_DoubleDouble", A=across, B=radius)))
    h.run(me + ":Release", Location=h.item(h.get("HomeLocation"), h.get("Held")),
          Rotation=h.item(h.get("HomeRotation"), h.get("Held")), Returned=True)
    acted(h)
    d = h.fork(away, 1400)
    d.run(me + ":FindSpot")
    seen = d.op("LessEqual_DoubleDouble", A=d.get("SpotDistance"), B=d.op("Add_DoubleDouble", A=d.get("HitDistance"), B=REACH_SLACK))
    nothing = d.branch(d.op("BooleanAND", A=d.op("GreaterEqual_DoubleDouble", A=d.get("SpotDistance"), B=0), B=seen))
    lift = d.op("MakeVector", X=0, Y=0, Z=d.item(d.get("RestLift"), d.get("Held")))
    _, _, view_yaw = None, None, d.call("KismetMathLibrary:BreakRotator")
    pp.feed(view_yaw, "InRot", d.pure("PlayerCameraManager:GetCameraRotation", target=camera(d)))
    steps = d.op("Round", A=d.op("Divide_DoubleDouble", A=d.op("Add_DoubleDouble", A=pp.out(view_yaw, "Yaw"), B=90), B=d.get("Turn")))
    yaw = d.op("Multiply_DoubleDouble", A=d.op("Conv_IntToDouble", InInt=steps), B=d.get("Turn"))
    turned = d.op("ComposeRotators", A=d.item(d.get("RestRotation"), d.get("Held")), B=d.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw))
    d.run(me + ":Release", Location=d.op("Add_VectorVector", A=d.get("Spot"), B=lift), Rotation=turned, Returned=False)
    acted(d)
    answer(h.fork(nothing, 2000), False)
    # empty hand: the grab box under the view
    e = h.fork(empty, 2600)
    miss = e.branch(e.pure("KismetSystemLibrary:IsValid", Object=e.get("HitActor")))
    thing = e.pure("Actor:GetAttachParentActor", target=e.get("HitActor"))
    lone = e.branch(e.pure("KismetSystemLibrary:IsValid", Object=thing))
    element, index, none = e.loop(e.get("ItemTags"))
    box_tag = item_tag(e, element)
    e.branch(e.pure("Actor:ActorHasTag", target=e.get("HitActor"), Tag=box_tag))
    e.run(me + ":Take", Index=index, Thing=thing, Box=e.get("HitActor"))
    e.run(me + ":RememberHome", Index=index, Thing=thing, PickedUp=True, Returned=False)
    acted(e)
    for pin in (miss, lone, none):
        answer(h.fork(pin, 3200), False)
    ev = pp.events(bp)
    pp.event(ev, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    ev.run("KismetSystemLibrary:K2_SetTimer", FunctionName="RestoreHome", Time=0.1, bLooping=True)
    pp.compiled(bp)
    defaults(bp, carry, plan)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    m = json.loads((Path(args[0]) if args else REPO / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))
    carry = m["interaction"]["carry"]
    spec = hashlib.sha256((Path(__file__).read_bytes() + Path(pp.__file__).read_bytes()).replace(b"\r\n", b"\n")
                          + json.dumps([carry, m["plan"]["size"]], sort_keys=True).encode()).hexdigest()
    exists = pp.ASSETS.does_asset_exist(PATH)
    stored = pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), SPEC_TAG) if exists else ""
    if "--check" in argv:
        if stored != spec:
            raise RuntimeError(f"{PATH} is not built from these inputs (stored {stored[:16]}, want {spec[:16]})")
    elif stored == spec and "--force" not in argv:
        u.log(f"LUNDEN_HAND {PATH}: unchanged, nothing saved")
    else:
        bp = build(carry, m["plan"])
        pp.ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
        if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + PATH)
    u.log("LUNDEN_HAND_OK")


main(sys.argv[1:])
