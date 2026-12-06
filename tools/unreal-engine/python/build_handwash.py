"""Build #2653's hand washing and drying (src/handwash.js, #437) for the Windows game.

    run-python.ps1 tools/unreal-engine/python/build_handwash.py [<measurements.json>] [--check | --force]

BPC_LundenHandWash (character row `HandWash` in player-extensions.json) follows the web's HandWash:
- At a running basin tap (measurements.json interaction.taps, not the showers) with a free hand, E washes the hands:
  both hands rub in the stream for HANDWASH.wash s. The web offers "Tvätta händerna" as the marked first row of the tap's
  choice menu, so E does it; the game has no choice menu, so E is that marked row. While a job runs or within 5 s of
  washing (`wet > wetFor - 5`), the tap's only row is "stänga av" and E shuts it; a shut tap's row is "sätta på" and E
  opens it (both through the tap's own OpenDoor / CloseDoor, as the watering can does). With something in the hand the
  hand's other uses and the ordinary toggle decide, as before.
- Washed hands are wet for HANDWASH.wetFor s and dry by themselves; the skin is glossier and a little darker while wet
  (src/hand.js setWet: colour x 0.88, roughness 0.62 -> 0.24, by min(1, wet / fade)).
- E on a bathroom hand towel (furnishing `towelhooks`) with wet, free hands dries them against it for HANDWASH.dry s.
  Dry hands at a towel: nothing happens ("Händerna är redan torra").
- Each finished wash counts `handwash` and each drying `handdry` in the statistics (BPC_LundenStats.Bump).
Not saved, as on the web. handwash_hand.py gives the component its turn in BPC_LundenHand.TryUse.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import river_material  # noqa: E402
from build_network_peers import local_value  # noqa: E402

ROOT = "/Game/Lunden/HandWash"
COMPONENT = ROOT + "/BPC_LundenHandWash"
MATERIAL = ROOT + "/M_LundenHandWet"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
HAND_MESHES = "/Game/Lunden/Player/Hand"
STATS = "/Game/Lunden/Stats/BPC_LundenStats"
TAP = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
SPEC_TAG = "Lunden.HandWashSpec"
ME = pp.class_path(COMPONENT) + ":"
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
S = "KismetStringLibrary:"
G = "GameplayStatics:"
MEL = u.MaterialEditingLibrary
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
PART = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMesh.static_class())
MATERIAL_REF = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
STRINGS = pp.array(pp.STRING)
FUNCTIONS = ("TryUse", "Finish", "ApplyWet", "MakeRub", "PoseRub", "Step", "CacheTowels", "AimTowel")

# src/config.js HANDWASH (wash, dry, wetFor, fade) and src/hand.js SKIN (wet colour x 0.88, roughness 0.62 -> 0.24);
# HandWash.update / tapRows / Hand.rub. The export carries no HANDWASH block, so `web_drift` reads both web lines and
# refuses to build when they no longer say this.
WEB = {"wash": 2.2, "dry": 1.6, "wetFor": 60, "fade": 20, "wetShade": .88, "wetRough": .24, "justWashed": 5}
# Hand.rub: the hands go out from below and come back over 0.3 s; the point kept within 46 cm, at least 30 cm ahead,
# 8 cm .. 0.42 x ahead below the eye and within 0.32 x ahead to the side; the circling wobble (cm, rad/s).
RUB = {"ease": .3, "reach": 46, "ahead": 30, "above": -8, "below": .42, "side": .32,
       "wobble": ((2.2, 15), (.8, 11), (.8, 7.5)), "right": 2.5, "left": (-3.5, -1.2), "low": -60}
RUB_CURL = .3  # Hand.rub's grip; the nearest exported curl's mesh is used
TOWEL_MARGIN = 4.0  # cm round a towel mesh's bounds (*guess*, as the watering can's pick margin)
REACH = 220.0  # cm: HOLD.reach, the hand's reach
DROP = 12.0  # cm: HandWash.wash: min(0.12 m, (outlet - basin) x 0.55) under the spout (the export has no spout direction)


def web_drift():
    repo = PROJECT.resolve().parents[1]
    config = (repo / "src/config.js").read_text(encoding="utf-8")
    hand = (repo / "src/hand.js").read_text(encoding="utf-8")
    line = "export const HANDWASH = { wash: %g, dry: %g, wetFor: %g, fade: %g," % (WEB["wash"], WEB["dry"], WEB["wetFor"], WEB["fade"])
    skin = "wet: new THREE.Color(H.skin).multiplyScalar(%g), rough: 0.62, wetRough: %g }" % (WEB["wetShade"], WEB["wetRough"])
    washed = "this.wet > C.wetFor - %g) return [off]" % WEB["justWashed"]
    handwash = (repo / "src/handwash.js").read_text(encoding="utf-8")
    missing = [t for t, src in ((line, config), (skin, hand), (washed, handwash)) if t not in src]
    if missing:
        raise RuntimeError("The web's hand washing changed; update build_handwash.py WEB: " + " | ".join(missing))


def read_spec(m):
    web_drift()
    interaction = m["interaction"]
    taps = [t for t in interaction["taps"] if not t["shower"]]
    if not taps:
        raise RuntimeError("The export has no basin taps")
    towels = sorted(i["id"] for i in m["furnishing"]["items"] if i["name"] == "towelhooks")
    # every exported mesh of those pieces (id__N); they have no collision, so the hand's trace passes them and the
    # towels are aimed at by their bounds, as the watering can aims at plants
    meshes = sorted({x["id"] for t in m["furnishing"]["textures"] for x in t["meshes"]
                     if any(x["id"].startswith(p + "__") for p in towels)})
    if not towels or not meshes:
        raise RuntimeError("The export has no towel hooks (furnishing towelhooks) or none of their meshes")
    hands = [i for i in interaction["carry"]["items"] if i.get("hand")]
    if not hands:
        raise RuntimeError("The export has no hand poses (interaction.carry.items[].hand, #2619)")
    item = min(hands, key=lambda i: (abs(float(i["hand"]["curl"]) - RUB_CURL), i["id"]))
    pose = item["hand"]
    rub = []
    for t in taps:
        out, land = t["outlet"]["unreal"], t["landing"]["unreal"]
        k = min(DROP, (out[2] - land[2]) * .55)
        rub.append([out[0], out[1], out[2] - k])
    return {"taps": [t["id"] for t in taps], "rub": rub, "towels": towels, "towelMeshes": meshes, "curl": float(pose["curl"]),
            "item": interaction["carry"]["items"].index(item),
            "hand": pose["parts"]["hand"], "skin": interaction["carry"]["hand"]["colours"],
            "roughness": interaction["carry"]["hand"]["roughness"]["skin"]}


def save(asset):
    if not pp.ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_name()}")


def linear(rgb):
    def channel(c):
        c /= 255
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    return u.LinearColor(channel((rgb >> 16) & 255), channel((rgb >> 8) & 255), channel(rgb & 255), 1)


def wet_material(spec):
    """hand_arm.py's skin (colour x vertex shade, roughness, the small glow) with a `Wet` parameter that darkens the colour
    to x 0.88 and lowers the roughness to 0.24, as src/hand.js setWet lerps the shared skin material."""
    if pp.ASSETS.does_asset_exist(MATERIAL):
        pp.ASSETS.delete_asset(MATERIAL)
    folder, name = MATERIAL.rsplit("/", 1)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    if not m:
        raise RuntimeError("Could not create " + MATERIAL)
    wet = MEL.create_material_expression(m, u.MaterialExpressionScalarParameter, -900, 300)
    wet.set_editor_property("parameter_name", "Wet")
    wet.set_editor_property("default_value", 0.0)
    dry_c = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -900, 0)
    dry_c.set_editor_property("constant", linear(spec["skin"]["skin"]))
    c = linear(spec["skin"]["skin"])
    wet_c = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -900, 120)
    wet_c.set_editor_property("constant", u.LinearColor(c.r * WEB["wetShade"], c.g * WEB["wetShade"], c.b * WEB["wetShade"], 1))
    tint = MEL.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -600, 0)
    vc = MEL.create_material_expression(m, u.MaterialExpressionVertexColor, -600, 160)
    base = MEL.create_material_expression(m, u.MaterialExpressionMultiply, -300, 0)
    r0 = MEL.create_material_expression(m, u.MaterialExpressionConstant, -900, 420)
    r0.set_editor_property("r", float(spec["roughness"]))
    r1 = MEL.create_material_expression(m, u.MaterialExpressionConstant, -900, 520)
    r1.set_editor_property("r", WEB["wetRough"])
    rough = MEL.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -300, 300)
    g = linear(spec["skin"]["skinGlow"])
    k = river_material.display_gain()
    emit = MEL.create_material_expression(m, u.MaterialExpressionConstant3Vector, -300, 500)
    emit.set_editor_property("constant", u.LinearColor(g.r * k, g.g * k, g.b * k, 1))
    ok = all((MEL.connect_material_expressions(dry_c, "", tint, "A"), MEL.connect_material_expressions(wet_c, "", tint, "B"),
              MEL.connect_material_expressions(wet, "", tint, "Alpha"), MEL.connect_material_expressions(tint, "", base, "A"),
              MEL.connect_material_expressions(vc, "", base, "B"), MEL.connect_material_expressions(r0, "", rough, "A"),
              MEL.connect_material_expressions(r1, "", rough, "B"), MEL.connect_material_expressions(wet, "", rough, "Alpha"),
              MEL.connect_material_property(base, "", u.MaterialProperty.MP_BASE_COLOR),
              MEL.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS),
              MEL.connect_material_property(emit, "", u.MaterialProperty.MP_EMISSIVE_COLOR)))
    if not ok:
        raise RuntimeError("Could not wire " + MATERIAL)
    MEL.recompile_material(m)
    save(m)
    return m


def is_valid(g, obj):
    return g.pure(K + "IsValid", Object=obj)


def install(bp, hand_class):
    hc = pp.class_path(HAND)

    # CacheTowels(): each towel piece mesh's world bounds, once its level is in
    g, _ = pp.function(bp, "CacheTowels")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("TowelCentres")), B=0))
    tag, _, _ = g.loop(g.get("TowelTags"))
    actor, _, _ = g.loop(g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag))
    bounds = g.node_of("Actor:GetActorBounds", target=actor, bOnlyCollidingComponents=False)
    g.run(A + "Array_Add", TargetArray=g.get("TowelCentres"), NewItem=pp.out(bounds, "Origin"))
    g.run(A + "Array_Add", TargetArray=g.get("TowelExtents"), NewItem=g.op("Add_VectorFloat", A=pp.out(bounds, "BoxExtent"), B=TOWEL_MARGIN))

    # AimTowel(Eye, Ahead, Distance) -> Towel, At: the view ray meets a towel mesh's box before the first blocking hit
    g, p = pp.function(bp, "AimTowel", [("Eye", pp.VEC), ("Ahead", pp.VEC), ("Distance", pp.REAL)], [("Towel", pp.BOOL), ("At", pp.VEC)])
    g.run(ME + "CacheTowels")
    centre, i, done = g.loop(g.get("TowelCentres"))
    reach = g.op("FMin", A=g.op("Add_DoubleDouble", A=p["Distance"], B=TOWEL_MARGIN), B=REACH)
    far = g.op("Add_VectorVector", A=p["Eye"], B=g.op("Multiply_VectorFloat", A=p["Ahead"], B=reach))
    point = local_value(g, "Point", pp.VEC, g.op("FindClosestPointOnSegment", Point=centre, SegmentStart=p["Eye"], SegmentEnd=far))
    g.branch(g.op("IsPointInBox", Point=point, BoxOrigin=centre, BoxExtent=g.item(g.get("TowelExtents"), i)))
    g.ret(Towel=True, At=point)
    g.fork(done, 500).ret(Towel=False, At=p["Eye"])

    # TryUse(HasHeld, HitActor, Eye, Ahead, Distance) -> Used: HandWash.tapRows' marked row / E on a towel (main.js handWash.dry)
    g, p = pp.function(bp, "TryUse", [("HasHeld", pp.BOOL), ("HitActor", ACTOR), ("Eye", pp.VEC), ("Ahead", pp.VEC),
                                      ("Distance", pp.REAL)], [("Used", pp.BOOL)])
    held = g.branch(g.op("Not_PreBool", A=p["HasHeld"]))
    missed = g.branch(is_valid(g, p["HitActor"]))
    parent = g.pure("Actor:GetAttachParentActor", target=p["HitActor"])
    cast = g.at(g.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), u.load_class(None, TAP)):
        raise RuntimeError("Could not cast to the basin tap")
    g.step(cast)
    pp.link(parent, pp.inp(cast, "Object"))
    tap = pp.cast_out(cast)
    index = g.pure(A + "Array_Find", TargetArray=g.get("TapIds"), ItemToFind=g.get("Id", TAP, tap))
    shower = g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
    # The tap's rows are run here, as the watering can does: E reaches TryUse twice per press (the controller's use and
    # the rest's E), and only a press that was used is not repeated. A shut tap: "sätta på".
    shut = g.branch(g.get("TargetOpen", TAP, tap))
    # running, but busy or just washed: its only row is "stänga av"
    free = g.op("BooleanAND", A=g.op("LessEqual_IntInt", A=g.get("Job"), B=0),
                B=g.op("LessEqual_DoubleDouble", A=g.get("Wet"), B=WEB["wetFor"] - WEB["justWashed"]))
    off = g.branch(free)
    g.set("Job", 1)
    g.set("JobDuration", WEB["wash"])
    g.set("JobLeft", WEB["wash"])
    g.set("RubAt", g.item(g.get("TapRub"), index))
    g.set("Washes", g.op("Add_IntInt", A=g.get("Washes"), B=1))
    g.ret(Used=True)
    g.fork(held, 230).ret(Used=False)
    on = g.fork(shut, 460)
    on.run(TAP + ":OpenDoor", target=tap)
    on.ret(Used=True)
    close = g.fork(off, 690)
    close.run(TAP + ":CloseDoor", target=tap)
    close.ret(Used=True)
    # not a basin tap: a towel?
    merge = g.at(g.g.add_branch_node())
    pp.feed(merge, "Condition", True)
    for pin in (missed, pp.out(cast, "CastFailed"), shower):
        pp.link(pin, pp.inp(merge, "execute"))
    t = g.fork(pp.out(merge, "then"), 1000)
    aimed = t.node_of(ME + "AimTowel", Eye=p["Eye"], Ahead=p["Ahead"], Distance=p["Distance"])
    other = t.branch(pp.out(aimed, "Towel"))
    dry = t.branch(t.op("BooleanAND", A=t.op("Greater_DoubleDouble", A=t.get("Wet"), B=0), B=t.op("LessEqual_IntInt", A=t.get("Job"), B=0)))
    t.set("Job", 2)
    t.set("JobDuration", WEB["dry"])
    t.set("JobLeft", WEB["dry"])
    t.set("RubAt", pp.out(aimed, "At"))
    t.ret(Used=True)
    t.fork(dry, 1230).ret(Used=True)  # "Händerna är redan torra" (or a job runs): the press is spent on the towel
    t.fork(other, 1460).ret(Used=False)

    # Finish(): HandWash.update when the job's time is up
    g, _ = pp.function(bp, "Finish")
    # (read the job into a local first: a pure getter would be read after the reset below)
    wash = local_value(g, "Washed", pp.BOOL, g.op("EqualEqual_IntInt", A=g.get("Job"), B=1))
    g.set("Job", 0)
    g.set("Wet", g.op("SelectFloat", A=WEB["wetFor"], B=0.0, bPickA=wash))
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    g.branch(is_valid(g, pc))
    stats = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(STATS)), STATS)
    g.run(pp.class_path(STATS) + ":Bump", stats, Key=g.op("SelectString", A="handwash", B="handdry", bPickA=wash), Amount=1)

    # ApplyWet(K): the wet look on the rubbing hands and on the hand that holds things (src/hand.js setWet)
    g, p = pp.function(bp, "ApplyWet", [("K", pp.REAL)])
    g.branch(is_valid(g, g.get("WetLook")))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", target=g.get("WetLook"), ParameterName="Wet", Value=p["K"])
    g.set("WetShown", p["K"])
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                       ComponentClass=pp.class_path(HAND)), HAND)
    parts = g.get("HandParts", hc, hand)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=parts), B=0))
    skin = g.item(parts, 0)
    look = g.op("Greater_DoubleDouble", A=p["K"], B=.02)  # (src/hand.js: the drops show above 0.02)
    g.branch(g.op("NotEqual_BoolBool", A=look, B=g.get("HeldWet")))
    g.set("HeldWet", look)
    dry = g.branch(look)
    g.set("DrySkin", g.pure("PrimitiveComponent:GetMaterial", target=skin, ElementIndex=0))
    g.run("PrimitiveComponent:SetMaterial", target=skin, ElementIndex=0, Material=g.get("WetLook"))
    back = g.fork(dry, 500)
    back.branch(is_valid(back, back.get("DrySkin")))
    back.run("PrimitiveComponent:SetMaterial", target=skin, ElementIndex=0, Material=back.get("DrySkin"))

    # MakeRub(): two hand meshes on the player, attached to the camera manager as the held hand, hidden
    g, _ = pp.function(bp, "MakeRub")
    g.branch(g.op("Less_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("RubParts")), B=2))
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.branch(is_valid(g, cam))
    hand = pp.cast_component(g, g.pure("Actor:GetComponentByClass", target=g.pure("ActorComponent:GetOwner"),
                                       ComponentClass=pp.class_path(HAND)), HAND)
    g.set("WetLook", g.pure("KismetMaterialLibrary:CreateDynamicMaterialInstance", Parent=g.get("WetMaterial")))
    root = g.pure("Actor:K2_GetRootComponent", target=cam)
    owner = g.pure("ActorComponent:GetOwner")
    for _ in range(2):
        add = g.node_of("Actor:AddComponentByClass", target=owner, Class="/Script/Engine.StaticMeshComponent",
                        bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
        part = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
        g.run("SceneComponent:SetMobility", target=part, NewMobility="Movable")
        g.run("SceneComponent:K2_AttachToComponent", target=part, Parent=root, SocketName="None", LocationRule="SnapToTarget",
              RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
        g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="NoCollision")
        g.run("PrimitiveComponent:SetCastShadow", target=part, NewCastShadow=False)
        # (the hand's own mesh for that item's curl: build_hand.py remakes its meshes, so no reference is kept here)
        g.run("StaticMeshComponent:SetStaticMesh", target=part, NewMesh=g.item(g.get("HandPartMeshes", hc, hand), g.get("RubItem3")))
        g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0, Material=g.get("WetLook"))
        g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=False, bPropagateToChildren=False)
        g.run(A + "Array_Add", TargetArray=g.get("RubParts"), NewItem=part)

    # PoseRub(): Hand.rub's pose in the camera's frame: towards the point, kept low in the view, circling; out and back
    g, _ = pp.function(bp, "PoseRub")
    g.branch(g.op("GreaterEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("RubParts")), B=2))
    right_part, left_part = g.item(g.get("RubParts"), 0), g.item(g.get("RubParts"), 1)
    idle = g.branch(g.op("Greater_IntInt", A=g.get("Job"), B=0))
    g.run("SceneComponent:SetVisibility", target=right_part, bNewVisibility=True, bPropagateToChildren=False)
    g.run("SceneComponent:SetVisibility", target=left_part, bNewVisibility=True, bPropagateToChildren=False)
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.branch(is_valid(g, cam))
    local = g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=cam), Location=g.get("RubAt"))
    size = g.op("VSize", A=local)
    at = g.op("Multiply_VectorFloat", A=local, B=g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=RUB["reach"], B=g.op("FMax", A=size, B=.01)),
                                                       B=1.0, bPickA=g.op("Greater_DoubleDouble", A=size, B=RUB["reach"])))
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=at)
    ahead = g.op("FMax", A=pp.out(parts, "X"), B=RUB["ahead"])
    up = g.op("FMin", A=RUB["above"], B=g.op("FMax", A=pp.out(parts, "Z"), B=g.op("Multiply_DoubleDouble", A=ahead, B=-RUB["below"])))
    lim = g.op("Multiply_DoubleDouble", A=ahead, B=RUB["side"])
    side = g.op("FClamp", Value=pp.out(parts, "Y"), Min=g.op("Multiply_DoubleDouble", A=lim, B=-1.0), Max=lim)
    point = g.op("MakeVector", X=ahead, Y=side, Z=up)
    t = g.op("Subtract_DoubleDouble", A=g.get("JobDuration"), B=g.get("JobLeft"))
    ease = g.op("FMin", A=1.0, B=g.op("FMin", A=g.op("Divide_DoubleDouble", A=t, B=RUB["ease"]),
                                      B=g.op("Divide_DoubleDouble", A=g.get("JobLeft"), B=RUB["ease"])))

    def wave(amp_rate, fn):
        amp, rate = amp_rate
        return g.op("Multiply_DoubleDouble", A=g.op(fn, A=g.op("Multiply_DoubleDouble", A=t, B=rate)), B=amp)
    # web wobble (x, y, z) = (sin 15t x 2.2, cos 11t x 0.8, sin 7.5t x 0.8) cm; Unreal's camera frame is (-z, x, y)
    wx, wy, wz = (wave(RUB["wobble"][0], "Sin"), wave(RUB["wobble"][1], "Cos"), wave(RUB["wobble"][2], "Sin"))
    wob = g.op("MakeVector", X=g.op("Multiply_DoubleDouble", A=wz, B=-1.0), Y=wx, Z=wy)
    # (HandWash.wash and .dry both rub with both hands: Hand.rub(p, secs, true))
    right = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=point, B=wob), B=g.op("MakeVector", X=0, Y=RUB["right"], Z=0))
    left = g.op("Subtract_VectorVector", A=g.op("Add_VectorVector", A=point, B=g.op("MakeVector", X=0, Y=RUB["left"][0], Z=RUB["left"][1])), B=wob)
    low = g.op("MakeVector", X=ahead, Y=side, Z=RUB["low"])
    for part, spot, rot, scale in ((right_part, right, "RightRotation", "1,1,1"), (left_part, left, "LeftRotation", "1,-1,1")):
        where = g.op("Add_VectorVector", A=g.op("VLerp", A=low, B=spot, Alpha=ease), B=g.get("RubOffset" if scale == "1,1,1" else "RubOffsetLeft"))
        g.run("SceneComponent:K2_SetRelativeTransform", target=part, bSweep=False, bTeleport=True,
              NewTransform=g.op("MakeTransform", Location=where, Rotation=g.get(rot), Scale=scale))
    hide = g.fork(idle, 700)
    hide.run("SceneComponent:SetVisibility", target=right_part, bNewVisibility=False, bPropagateToChildren=False)
    hide.run("SceneComponent:SetVisibility", target=left_part, bNewVisibility=False, bPropagateToChildren=False)

    # Step(Delta): HandWash.update, then the look
    g, p = pp.function(bp, "Step", [("Delta", pp.REAL)])
    g.run(ME + "MakeRub")
    working = g.op("Greater_IntInt", A=g.get("Job"), B=0)
    g.set("JobLeft", g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.get("JobLeft"), B=p["Delta"]), B=g.get("JobLeft"), bPickA=working))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    f = g.fork(pp.out(seq, "then_0"), 400)
    f.branch(f.op("BooleanAND", A=f.op("Greater_IntInt", A=f.get("Job"), B=0), B=f.op("LessEqual_DoubleDouble", A=f.get("JobLeft"), B=0)))
    f.run(ME + "Finish")
    washing = g.op("EqualEqual_IntInt", A=g.get("Job"), B=1)
    dried = g.op("FMax", A=0.0, B=g.op("Subtract_DoubleDouble", A=g.get("Wet"), B=p["Delta"]))
    g.set("Wet", g.op("SelectFloat", A=g.get("Wet"), B=dried, bPickA=washing))
    progress = g.op("FMin", A=1.0, B=g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble",
               A=g.op("Subtract_DoubleDouble", A=WEB["wash"], B=g.get("JobLeft")), B=WEB["wash"]), B=1.5))
    k = g.op("SelectFloat", A=progress, B=g.op("FMin", A=1.0, B=g.op("Divide_DoubleDouble", A=g.get("Wet"), B=WEB["fade"])), bPickA=washing)
    g.run(ME + "ApplyWet", K=k)
    g.run(ME + "PoseRub")

    ev = pp.events(bp)
    tick = pp.event(ev, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    ev.run(ME + "Step", Delta=pp.out(tick, "DeltaSeconds"))


def camera_rotation(axes, mirror=False):
    x, y, z = (u.Vector(*axes[k]) for k in "xyz")
    if mirror:  # mirrored across the camera's Y (right) plane, with the local Y scale -1 that keeps it a rotation
        x, y, z = u.Vector(x.x, -x.y, x.z), u.Vector(-y.x, y.y, -y.z), u.Vector(z.x, -z.y, z.z)
    return u.MathLibrary.make_rotation_from_axes(x, y, z)


def build(spec):
    if not u.load_class(None, pp.class_path(STATS)):
        raise RuntimeError("Build the statistics (build_stats.py) first")
    hand_class = u.load_class(None, pp.class_path(HAND))
    if not hand_class:
        raise RuntimeError("Build the hand (build_hand.py) first")
    mesh_path = f"{HAND_MESHES}/SM_LundenHand_{round(100 * spec['curl']):03d}"
    if not pp.ASSETS.does_asset_exist(mesh_path):
        raise RuntimeError("Missing the hand mesh " + mesh_path + " (build_hand.py)")
    if not pp.ASSETS.does_directory_exist(ROOT):
        pp.ASSETS.make_directory(ROOT)
    material = wet_material(spec)
    bp = pp.fresh_component(COMPONENT, FUNCTIONS)
    pp.variables(bp, {"TapIds": STRINGS, "TapRub": pp.array(pp.VEC), "TowelTags": pp.array(pp.NAME), "TowelCentres": pp.array(pp.VEC), "TowelExtents": pp.array(pp.VEC), "Job": pp.INT,
                      "JobLeft": pp.REAL, "JobDuration": pp.REAL, "RubAt": pp.VEC, "Wet": pp.REAL, "Washes": pp.INT,
                      "RubParts": pp.array(PART), "RubItem3": pp.INT, "RightRotation": pp.ROT, "LeftRotation": pp.ROT,
                      "RubOffset": pp.VEC, "RubOffsetLeft": pp.VEC, "WetMaterial": MATERIAL_REF, "WetLook": MID,
                      "WetShown": pp.REAL, "HeldWet": pp.BOOL, "DrySkin": MATERIAL_REF})
    install(bp, hand_class)
    pp.compiled(bp)
    d = u.get_default_object(bp.generated_class())
    axes = spec["hand"]["axes"]
    # RubOffset / RubOffsetLeft: from the web's contact point to the hand mesh's origin in the camera frame (*guess*:
    # none; the comparison pictures in docs/verification/2653 show the result)
    for name, value in {"TapIds": spec["taps"], "TapRub": [u.Vector(*p) for p in spec["rub"]], "TowelTags": [u.Name(t) for t in spec["towelMeshes"]],
                        "RubItem3": 3 * spec["item"], "WetMaterial": material,
                        "RightRotation": camera_rotation(axes), "LeftRotation": camera_rotation(axes, True),
                        "RubOffset": u.Vector(0, 0, 0), "RubOffsetLeft": u.Vector(0, 0, 0)}.items():
        d.set_editor_property(name, value)
    return bp


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    m = json.loads((Path(args[0]) if args else PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    spec = read_spec(m)
    stamp = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + json.dumps(spec, sort_keys=True).encode()).hexdigest()
    asset = pp.ASSETS.load_asset(COMPONENT) if pp.ASSETS.does_asset_exist(COMPONENT) else None
    if asset and pp.ASSETS.get_metadata_tag(asset, SPEC_TAG) == stamp and pp.ASSETS.does_asset_exist(MATERIAL) and "--force" not in argv:
        pp.compiled(asset)
    elif "--check" in argv:
        raise RuntimeError("Rebuild the hand washing from the current export (build_handwash.py)")
    else:
        asset = build(spec)
        pp.ASSETS.set_metadata_tag(asset, SPEC_TAG, stamp)
        save(asset)
    u.log(f"LUNDEN_HANDWASH_OK taps={len(spec['taps'])} towels={len(spec['towels'])} curl={spec['curl']} spec={stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
