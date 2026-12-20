"""#3078 (part of #2715): the spray cans in the grey electrical cabinet by Sankt Lars väg (#1707; the web's src/elcabinet.js,
src/spraycan.js SprayCan, a Holdable, and src/graffiti.js Graffiti.add).

    run-python.ps1 tools/unreal-engine/python/build_spray.py [--check]

Inputs: tools/unreal-engine/spray-contract.json (spray-contract.mjs, from the web's own modules: the door's and the cans'
triangles, the door's storage row, the cans' homes and carry rows, SPRAY's numbers) and audio-params.json (the master gain).
Committed (Git LFS, Content/Lunden/Spray; BPC_LundenHand calls the controller): BP_LundenSpray. Generated
(Content/Lunden/Generated/Spray): the meshes, their materials and the two baked sounds. In Level_l1007_interaction (tag
spray:3078): the cabinet's door (a storage row `furn_spray_door`, so E opens and shuts it like a cupboard's front), the six
cans (the carry things `furn_spray_0` … `furn_spray_5`, their grab boxes `carry:furn_spray_<i>`) and the controller. The
cabinet's body is street.js's pole batch, which the world export already draws.

The hand (build_hand.py, spray_hand.py) takes, pockets and puts the cans back as carry items. BP_LundenSpray follows the web:
  - on the shelf a can is seen and can be taken only while the door is open (SprayCan.target / idle);
  - taken (Holdable.take, SprayCan.onTake) the clink; put down, back or pocketed (onPut) it stops spraying;
  - a click or the pad's RT with a can in the hand (SprayHeld, `clickIsUse`: the click never puts it down) starts spraying
    (SprayCan.trigger(true) / start), and it sprays while the left mouse button or RT stays down (trigger(false) on release);
  - spraying (SprayCan.tick / sprayOnce): every SPRAY.every s a ray from the eye along the view with up to SPRAY.jitter rad of
    random aim, SPRAY.range long (complex, Camera channel, past the pawn and the cans); where it meets something that stays put
    (not a moving thing, as graffiti.js `movable`) a spot of the can's colour, (SPRAY.size + SPRAY.grow x the distance in m)
    x 0.85-1.15 across, unless the last spot of the same can lies within SPRAY.gap (Graffiti.add). The spot goes to
    BP_LundenGraffiti.AddSpot (#2992), which draws it and sends it to the launcher, so the other players see it; the hiss
    (sfx.spray) every 0.28 s at the can.
  - each started second of spraying costs SCORE.penalties.spray (#3252's BPC_LundenStats.Penalize('spray'), paid when it
    starts, the first at once); with no points (TotalScore 0) the click does not spray and the web's words show
    ("Du har inga poäng …", "Slut på poäng …"; the web's say at most every 1.5 s).
Not ported: a click without a press (E or a tap: SprayCan.use's SPRAY.tap burst):
E takes and puts things here, and a click is a press; the phones' collision fallback (collisionHit; Unreal always traces).
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basket_flight as v  # noqa: E402
import lift_audio  # noqa: E402
import pad_input  # noqa: E402
import player_parts as pp  # noqa: E402
import say_hud  # noqa: E402
import build_stats as stats  # noqa: E402
import tracked_assets  # noqa: E402
from build_interaction import DOOR, GRAB_MIN, build_storage, visibility_pick  # noqa: E402
from build_jetpack import build_mesh, fresh_material, wire  # noqa: E402
from build_nerf import import_file  # noqa: E402
from build_network_peers import local_value  # noqa: E402
from river_fish import expr, linear  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/spray-contract.json"
AUDIO_PARAMS = PROJECT.parents[1] / "tools/unreal-engine/audio-params.json"
ACTOR = "/Game/Lunden/Spray/BP_LundenSpray"
GEN = "/Game/Lunden/Generated/Spray"
SURFACE = GEN + "/M_LundenSpraySurface"
DOOR_MESH = GEN + "/SM_LundenSprayDoor"
CAN_MESH = GEN + "/SM_LundenSprayCan"  # + the can's index
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
GRAFFITI = "/Game/Lunden/Generated/Graffiti/BP_LundenGraffiti"
HAND = "/Game/Lunden/Player/BPC_LundenHand"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (window_audio.py: the web panner's inverse model, ref 1.2 m)
FLAG = "Lunden.Spray"
TAG = "spray:3078"
DOOR_ID = "furn_spray_door"
ITEM = "furn_spray_"  # + the can's index
# the web's words without its 🎨 (the UI font cannot draw it, as river_fishing_quest.py's notice)
NO_POINTS = "Du har inga poäng – att spraya kostar 1 poäng i sekunden"  # SprayCan.start (TRANSCRIBED start)
OUT_OF_POINTS = "Slut på poäng – sprayburken går inte att använda"  # SprayCan.tick (TRANSCRIBED tick)
SAY_GAP = 1.5  # s: main.js sprayHooks.say speaks at most every 1.5 s
PASSES = 3  # SprayCan.tick's `while (this.every <= 0)`: at most this many spots in one frame (a slow frame)
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
K, A = "KismetSystemLibrary:", "KismetArrayLibrary:"
OBJECT = BP.get_object_reference_type(u.Actor.static_class())

# the web bodies this file transcribes (spray-contract.json transcribed); a changed body fails the build until re-transcribed
TRANSCRIBED = {
    "target": "123642c31bb6292dc34286f1bae3a35d59d903dfef496279c0a1cf283ce0fa44",
    "trigger": "e34d39c54eb0a0c0457bd0c93db90b698b5f9bc94e2d12f29775cca2a5054b66",
    "start": "3a627ff07653021ccc826ad4897ee94cf9a493f7e2c63414004fa4b4949f16a0",
    "sprayOnce": "ee667b743ca65343b0ddac48e3388798a15c5444f447175c671fe303937d3af5",
    "tick": "755e8333b4dfcb4f371212d31fcc8dfa0bd0d32a4abe7c443a8a5a81fb50835b",
    "add": "b4bc254f8a330bbb0c22727eb59682b16f44041393ecb7c16ab42edadb779b55",
    "spray": "aaee3bcb965eaae8268d4e3b166b993d38467bd78f74bb7ef7b89990d51053b3",
    "clink": "6c299e4adf75640277d69485e987ff4eeeab5a48910536a6ad8e49c99b9d60f4",
}


def contract():
    C = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    if C.get("issue") != 3078:
        raise RuntimeError(f"{CONTRACT_FILE}: not the #3078 spray contract (run spray-contract.mjs)")
    for key, sha in TRANSCRIBED.items():
        if C["transcribed"].get(key) != sha:
            raise RuntimeError(f"The web's {key} changed: re-transcribe it in build_spray.py, then update TRANSCRIBED")
    return C


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


# ---------- the sounds (src/audio.js sfx.spray / sfx.clink) ----------

def hiss():
    """sfx.spray: high-passed noise (4200 Hz) over 0.3 s at 0.14 (attack 20 ms); out(pos, 0.6)."""
    m = lift_audio.Mix(0.32, 3078)
    m.noise(0, 0.3, "highpass", 4200, 1.0, 0.14, attack=0.02)
    return [x * 0.6 for x in m.out]


def clink():
    """sfx.clink (a can taken): from 0.1 s high-passed noise (4000 Hz) over 0.02 s at 0.2 and three sines 2350 -> 2330 Hz
    (0.5 s, 0.1), 3520 -> 3500 Hz (0.35 s, 0.06) and from 0.07 s 2790 -> 2770 Hz (0.4 s, 0.05), all x p; out(pos, 0.9).
    The web's random pitch p (0.95-1.05) is baked at 1."""
    m = lift_audio.Mix(0.62, 30781)
    m.noise(0.1, 0.02, "highpass", 4000, 1.0, 0.2)
    m.tone(0.1, 0.5, 2350, 2330, 0.1)
    m.tone(0.1, 0.35, 3520, 3500, 0.06)
    m.tone(0.17, 0.4, 2790, 2770, 0.05)
    return [x * 0.9 for x in m.out]


def sounds(stamp):
    effects = ASSETS.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = PROJECT / "Saved" / "LundenSpray"
    staging.mkdir(parents=True, exist_ok=True)
    made = {}
    for key, samples in (("Hiss", hiss), ("Clink", clink)):
        name = "SW_LundenSpray" + key
        path = f"{GEN}/{name}"
        sound = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not sound or ASSETS.get_metadata_tag(sound, FLAG) != stamp:
            wav = staging / (name + ".wav")
            lift_audio.write(wav, samples())
            sound = import_file(wav, GEN, name)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            _save(sound, stamp)
        made[key] = sound
    return made


# ---------- materials and meshes ----------

def _stamped(path, stamp):
    return ASSETS.does_asset_exist(path) and ASSETS.get_metadata_tag(ASSETS.load_asset(path), FLAG) == stamp


def _save(asset, stamp):
    ASSETS.set_metadata_tag(asset, FLAG, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def materials(C, stamp):
    """M_LundenSpraySurface (lit: Colour, Roughness, Metallic) and an instance per colour: the door's (the web's one
    vertex-coloured MeshStandardMaterial, roughness .55, metalness .35) and the cans' (.35, .45)."""
    if not _stamped(SURFACE, stamp):
        m = fresh_material(SURFACE)
        wire(expr(m, u.MaterialExpressionVectorParameter, -500, 0, parameter_name="Colour", default_value=u.LinearColor(1, 1, 1, 1)),
             u.MaterialProperty.MP_BASE_COLOR, "RGB")
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 200, parameter_name="Roughness", default_value=0.5), u.MaterialProperty.MP_ROUGHNESS)
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 300, parameter_name="Metallic", default_value=0.0), u.MaterialProperty.MP_METALLIC)
        MEL.recompile_material(m)
        _save(m, stamp)
    surface = ASSETS.load_asset(SURFACE)
    looks = {("door", c): C["door"]["look"] for c in C["door"]["triangles"]}
    looks.update({("can", c): C["canLook"] for can in C["cans"] for c in can["triangles"]})
    made = {}
    for (part, colour), look in looks.items():
        name = f"MI_LundenSpray{part.capitalize()}{colour.lstrip('#')}"
        path = f"{GEN}/{name}"
        if _stamped(path, stamp):
            made[(part, colour)] = ASSETS.load_asset(path)
            continue
        mi = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
            name, GEN, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", surface)
        MEL.set_material_instance_vector_parameter_value(mi, "Colour", linear(colour))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(look["roughness"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(look["metalness"]))
        _save(mi, stamp)
        made[(part, colour)] = mi
    return made


def meshes(C, mats, stamp):
    made = {"door": build_mesh(DOOR_MESH, [(c.lstrip("#"), mats[("door", c)], tris) for c, tris in C["door"]["triangles"].items()], stamp)}
    for can in C["cans"]:
        made[can["index"]] = build_mesh(f"{CAN_MESH}{can['index']}",
                                        [(c.lstrip("#"), mats[("can", c)], tris) for c, tris in can["triangles"].items()], stamp)
    return made


# ---------- BP_LundenSpray ----------

def variables(hand_class, door_class, graffiti_class):
    snd = BP.get_object_reference_type(u.SoundBase.static_class())
    return {
        # constants (instance-editable, set by place from the contract)
        "Cans": pp.array(OBJECT), "Picks": pp.array(OBJECT), "Homes": pp.array(pp.VEC), "Door": BP.get_object_reference_type(door_class),
        "Range": pp.REAL, "Size": pp.REAL, "Grow": pp.REAL, "Every": pp.REAL, "Gap": pp.REAL, "Jitter": pp.REAL, "HissEvery": pp.REAL,
        "SizeLow": pp.REAL, "SizeSpread": pp.REAL, "HissSound": snd, "ClinkSound": snd, "Volume": pp.REAL,
        "Attenuation": BP.get_object_reference_type(u.SoundAttenuation.static_class()),
        # state
        "Hand": BP.get_object_reference_type(hand_class), "Graffiti": BP.get_object_reference_type(graffiti_class),
        "HeldCan": pp.INT, "Firing": pp.BOOL, "HoldOverride": pp.BOOL, "EveryT": pp.REAL, "HissT": pp.REAL, "Shown": pp.BOOL,
        "LastAt": pp.VEC, "LastCan": pp.INT, "PressT": pp.REAL, "Paid": pp.INT, "SaidAt": pp.REAL,
        # test log
        "Spots": pp.INT, "Skipped": pp.INT, "Misses": pp.INT, "Sprays": pp.INT, "Takes": pp.INT, "Puts": pp.INT, "Asks": pp.INT,
        "Hisses": pp.INT, "Payments": pp.INT, "Refusals": pp.INT, "LastSpot": pp.VEC, "LastNormal": pp.VEC, "LastSize": pp.REAL, "LastSent": pp.BOOL,
    }


def play(g, sound, at):
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get(sound), Location=at, VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))


def side(g, y):
    """A Sequence: returns the branch run first (then_0, drawn on row y); `g` goes on after it (then_1)."""
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    return g.fork(pp.out(seq, "then_0"), y)


def add1(g, name):
    g.set(name, g.op("Add_IntInt", A=g.get(name), B=1))


def graphs(bp, base, hand_cp, door_cp, graffiti_cp):
    # FindHand(): the local player's hand, and this controller ticks after it (the can is where the hand holds it)
    g, _ = pp.function(bp, "FindHand")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=hand_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Hand", pp.cast_component(g, found, HAND))
    g.run("Actor:AddTickPrerequisiteComponent", PrerequisiteComponent=g.get("Hand"))

    # FindGraffiti(): the shared paint (BP_LundenGraffiti on the courtyard's interaction level, build_graffiti.py)
    g, _ = pp.function(bp, "FindGraffiti")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Graffiti"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=graffiti_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Graffiti", g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, graffiti_cp)))

    # Points() -> Total: hooks.score, the score total (#3252 BPC_LundenStats.TotalScore); without the component spraying is free
    g, _ = pp.function(bp, "Points", [], [("Total", pp.INT)])
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.fork(g.branch(g.pure(K + "IsValid", Object=pc)), g.y + 300).ret(Total=1)
    found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(stats.COMPONENT))
    g.fork(g.branch(g.pure(K + "IsValid", Object=found)), g.y + 450).ret(Total=1)
    g.ret(Total=g.pure(stats.ME + "TotalScore", pp.cast_component(g, found, stats.COMPONENT), result="Total"))

    # Pay(): hooks.pay, penalize('spray')
    g, _ = pp.function(bp, "Pay")
    add1(g, "Payments")
    g.run(stats.ME + "Penalize", stats.local_stats(g), Key="spray")

    # SayOnce(Text): hooks.say: the badge at most every SAY_GAP s
    g, p = pp.function(bp, "SayOnce", [("Text", pp.STRING)])
    now = g.pure("GameplayStatics:GetRealTimeSeconds")
    g.branch(g.op("Greater_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("SaidAt")), B=SAY_GAP))
    g.set("SaidAt", now)
    add1(g, "Refusals")
    say_hud.notice(g, p["Text"])

    # Stop(): SprayCan.stop
    g, _ = pp.function(bp, "Stop")
    g.set("Firing", False)

    # SprayOnce(): SprayCan.sprayOnce and Graffiti.add: a ray from the eye along the view with a little random aim; a spot
    # where it meets something that stays put, unless the last spot of this can lies within Gap
    g, _ = pp.function(bp, "SprayOnce")
    add1(g, "Sprays")
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", cam))
    view = g.pure("PlayerCameraManager:GetCameraRotation", cam)
    rnd = lambda: v.f(g, "Multiply", A=v.f(g, "Subtract", A=g.op("RandomFloat"), B=0.5), B=v.f(g, "Multiply", A=g.get("Jitter"), B=2.0))  # noqa: E731
    aim = v.add(g, v.add(g, g.op("GetForwardVector", InRot=view), v.mul(g, g.op("GetRightVector", InRot=view), rnd())),
                v.mul(g, g.op("GetUpVector", InRot=view), rnd()))
    dir_ = local_value(g, "Dir", pp.VEC, g.op("Normal", A=aim, Tolerance=1e-8))
    if not g.g.add_local_variable("Passed", pp.array(OBJECT), ""):
        raise RuntimeError("Could not add the spray trace ignore list")
    passed = pp.out(g.at(g.g.add_get_local_variable_node("Passed")), "Passed")
    g.run(A + "Array_Append", TargetArray=passed, SourceArray=g.get("Cans"))
    g.run(A + "Array_Add", TargetArray=passed, NewItem=g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0))
    trace = g.node_of(K + "LineTraceSingle", Start=eye, End=v.add(g, eye, v.mul(g, dir_, g.get("Range"))), TraceChannel="TraceTypeQuery2",
                      bTraceComplex=True, ActorsToIgnore=passed, DrawDebugType="None", bIgnoreSelf=True)
    miss = g.branch(pp.out(trace, "ReturnValue"))
    m = g.fork(miss, g.y + 300)
    add1(m, "Misses")
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    moving = g.branch(g.op("NotEqual_ByteByte", B=2,  # (EComponentMobility::Movable: graffiti.js `movable`, paint would hang in the air)
                           A=g.get("Mobility", "/Script/Engine.SceneComponent", pp.out(hit, "HitComponent"))))
    mv = g.fork(moving, g.y + 450)
    add1(mv, "Misses")
    point = local_value(g, "Point", pp.VEC, pp.out(hit, "ImpactPoint"))
    can = g.get("HeldCan")
    near = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.get("LastAt"), V2=point), B=g.get("Gap"))
    close = side(g, g.y + 600)
    close.branch(close.op("EqualEqual_IntInt", A=close.get("LastCan"), B=close.get("HeldCan")))
    close.branch(close.op("Less_DoubleDouble", A=close.op("Vector_Distance", V1=close.get("LastAt"), V2=point), B=close.get("Gap")))
    add1(close, "Skipped")
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.get("LastCan"), B=can), B=near)))
    metres = v.f(g, "Divide", A=pp.out(hit, "Distance"), B=100.0)
    size = local_value(g, "Across", pp.REAL, v.f(g, "Multiply", A=v.f(g, "Add", A=g.get("Size"), B=v.f(g, "Multiply", A=g.get("Grow"), B=metres)),
                                                 B=v.f(g, "Add", A=g.get("SizeLow"), B=v.f(g, "Multiply", A=g.op("RandomFloat"), B=g.get("SizeSpread")))))
    g.run(base + "FindGraffiti")
    g.branch(g.pure(K + "IsValid", Object=g.get("Graffiti")))
    normal = pp.out(hit, "ImpactNormal")
    sent = g.node_of(graffiti_cp + ":AddSpot", target=g.get("Graffiti"), Location=point, Normal=normal, Can=can, Size=size)
    g.set("LastSent", pp.out(sent, "Sent"))
    g.set("LastAt", point)
    g.set("LastCan", can)
    g.set("LastSpot", point)
    g.set("LastNormal", normal)
    g.set("LastSize", size)
    add1(g, "Spots")

    # SprayHeld(Held) -> Used: BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, spray_hand.py): SprayCan.trigger(true).
    # A can in the hand always takes the click (clickIsUse); the press starts the spray (the first spot at once).
    g, p = pp.function(bp, "SprayHeld", [("Held", OBJECT)], [("Used", pp.BOOL)])
    add1(g, "Asks")
    index = local_value(g, "Index", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("Cans"), ItemToFind=p["Held"]))
    g.fork(g.branch(g.op("GreaterEqual_IntInt", A=index, B=0)), g.y + 300).ret(Used=False)
    g.fork(g.branch(g.op("Not_PreBool", A=g.get("Firing"))), g.y + 450).ret(Used=True)
    g.set("HeldCan", index)
    broke = g.branch(g.op("Greater_IntInt", A=g.pure(base + "Points", result="Total"), B=0))
    b = g.fork(broke, g.y + 600)
    b.run(base + "SayOnce", Text=NO_POINTS)
    b.run(base + "Stop")
    b.ret(Used=True)
    g.set("Firing", True)
    g.set("PressT", 0.0)
    g.set("Paid", 0)
    g.set("EveryT", 0.0)
    g.set("HissT", 0.0)
    g.ret(Used=True)

    # Hold(Dt): SprayCan.tick while held: the trigger let go stops it; a spot every Every s (at most PASSES in one frame), the hiss
    g, p = pp.function(bp, "Hold", [("Dt", pp.REAL)])
    dt = p["Dt"]
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    up = side(g, g.y + 200)  # the button let go (SprayCan.trigger(false): the mouse button or the pad's RT no longer down)
    up.branch(up.get("Firing"))
    up.branch(up.op("Not_PreBool", A=up.get("HoldOverride")))
    up.branch(up.pure(K + "IsValid", Object=pc))
    up.branch(up.op("Not_PreBool", A=pad_input.key(up, pc, "LeftMouseButton", "IsInputKeyDown")))
    up.run(base + "Stop")
    g.branch(g.get("Firing"))
    # each started second is paid for when it starts (the first at once); with no points left it stops
    g.set("PressT", v.f(g, "Add", A=g.get("PressT"), B=dt))
    pay = side(g, g.y + 300)
    pay.branch(pay.op("LessEqual_DoubleDouble", A=pay.op("Conv_IntToDouble", InInt=pay.get("Paid")), B=pay.get("PressT")))
    broke = pay.branch(pay.op("Greater_IntInt", A=pay.pure(base + "Points", result="Total"), B=0))
    pay.run(base + "Pay")
    pay.set("Paid", pay.op("Add_IntInt", A=pay.get("Paid"), B=1))
    out = pay.fork(broke, pay.y + 150)
    out.run(base + "SayOnce", Text=OUT_OF_POINTS)
    out.run(base + "Stop")
    g.branch(g.get("Firing"))
    g.set("EveryT", v.f(g, "Subtract", A=g.get("EveryT"), B=dt))
    _, done = g.count(1, PASSES)
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("EveryT"), B=0.0))
    g.set("EveryT", v.f(g, "Add", A=g.get("EveryT"), B=g.get("Every")))
    g.run(base + "SprayOnce")
    h = g.fork(done, g.y + 400)
    h.set("EveryT", h.op("FMax", A=h.get("EveryT"), B=0.0))  # (a long hitch does not owe spots)
    h.set("HissT", v.f(h, "Subtract", A=h.get("HissT"), B=dt))
    h.branch(h.op("LessEqual_DoubleDouble", A=h.get("HissT"), B=0.0))
    h.set("HissT", h.get("HissEvery"))
    add1(h, "Hisses")
    play(h, "HissSound", h.pure("Actor:K2_GetActorLocation", target=h.item(h.get("Cans"), h.get("HeldCan"))))

    # Idle(): SprayCan.target / idle: on the shelf the cans are seen and can be taken only while the door is open (only at
    # home: put down elsewhere or in a pocket a can is the hand's, which hides a pocketed thing itself)
    g, _ = pp.function(bp, "Idle")
    show = local_value(g, "Show", pp.BOOL, g.get("TargetOpen", door_cp, g.get("Door")))
    g.branch(g.op("NotEqual_BoolBool", A=show, B=g.get("Shown")))
    g.set("Shown", show)
    can, i, _ = g.loop(g.get("Cans"))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=can),
                                                   V2=g.item(g.get("Homes"), i)), B=2.0))
    g.run("Actor:SetActorHiddenInGame", target=can, bNewHidden=g.op("Not_PreBool", A=show))
    g.run("Actor:SetActorEnableCollision", target=g.item(g.get("Picks"), i), bNewActorEnableCollision=show)

    # TakeOn(Index) / PutOff(): Holdable.take with SprayCan.onTake (the clink), SprayCan.onPut (stop)
    g, p = pp.function(bp, "TakeOn", [("Index", pp.INT)])
    g.set("HeldCan", p["Index"])
    add1(g, "Takes")
    play(g, "ClinkSound", g.pure("Actor:K2_GetActorLocation", target=g.item(g.get("Cans"), p["Index"])))
    g, _ = pp.function(bp, "PutOff")
    g.set("HeldCan", -1)
    add1(g, "Puts")
    g.run(base + "Stop")
    g.set("Shown", g.op("Not_PreBool", A=g.get("Shown")))  # (Idle looks at every can at home again: one may be back on the shelf)

    # Frame(Dt): taken, out of the hand, held (Hold); every frame Idle (the cans on the shelf)
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    f = side(g, g.y + 300)
    f.branch(f.op("Not_PreBool", A=f.pure(K + "IsValid", Object=f.get("Hand"))))
    f.run(base + "FindHand")
    g.branch(g.pure(K + "IsValid", Object=g.get("Hand")))
    hand = g.get("Hand")
    found = g.pure(A + "Array_Find", TargetArray=g.get("Cans"), ItemToFind=g.get("HeldActor", hand_cp, hand))
    now = local_value(g, "Now", pp.INT, g.op("SelectInt", A=found, B=-1, bPickA=g.op("GreaterEqual_IntInt", A=g.get("Held", hand_cp, g.get("Hand")), B=0)))
    o = side(g, g.y + 450)
    o.branch(o.op("BooleanAND", A=o.op("GreaterEqual_IntInt", A=o.get("HeldCan"), B=0), B=o.op("NotEqual_IntInt", A=now, B=o.get("HeldCan"))))
    o.run(base + "PutOff")
    t = side(g, g.y + 600)
    t.branch(t.op("BooleanAND", A=t.op("GreaterEqual_IntInt", A=now, B=0), B=t.op("NotEqual_IntInt", A=now, B=t.get("HeldCan"))))
    t.run(base + "TakeOn", Index=now)
    h = side(g, g.y + 750)
    h.branch(h.op("GreaterEqual_IntInt", A=h.get("HeldCan"), B=0))
    h.run(base + "Hold", Dt=p["Dt"])
    g.run(base + "Idle")

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.set("HeldCan", -1)
    events.set("LastCan", -1)
    events.set("Shown", True)
    events.set("SaidAt", -10.0)
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 600)
    events.run(base + "Frame", Dt=pp.out(tick, "DeltaSeconds"))


def make_controller(digest):
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest:
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(ACTOR, ASSETS.get_metadata_tag(existing, FLAG), digest, "spray"):
        return existing.generated_class()
    if existing:  # rebuild in place: the saved level holds an instance
        names = [str(n) for n in BP.list_graph_names(existing)]
        if "EventGraph" in names:
            editor = pp.GRAPH.get_graph_editor_by_name(existing, "EventGraph")
            editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, u.Actor.static_class())
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    hand_class = u.load_class(None, pp.class_path(HAND))
    if not hand_class:
        raise RuntimeError("BPC_LundenHand is required (build_hand.py once, then again after this builder)")
    door_class = u.load_class(None, pp.class_path(DOOR))
    if not door_class:
        raise RuntimeError("BP_LundenSwingDoor is required (build_interaction.py before this builder)")
    graffiti_class = u.load_class(None, pp.class_path(GRAFFITI))
    if not graffiti_class:
        raise RuntimeError("BP_LundenGraffiti is required (build_graffiti.py before this builder)")
    vars_ = variables(hand_class, door_class, graffiti_class)
    pp.variables(bp, vars_)
    for name in vars_:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    graphs(bp, pp.class_path(ACTOR) + ":", pp.class_path(HAND), pp.class_path(DOOR), pp.class_path(GRAFFITI))
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    _save(bp, digest)
    return bp.generated_class()


# ---------- the level ----------

def mesh_actor(actors, label, role, mesh, location, rotation):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, location, rotation)
    a.set_actor_label(label)
    a.tags = [u.Name(TAG), u.Name(f"{TAG}:{role}")]
    comp = a.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    comp.set_collision_profile_name("NoCollision")  # (a can must not catch the hand's view ray or the paint's)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    return a


def place(actors, cls, C, door_cls, made, sounds_, digest):
    D, S = C["door"], C["spray"]
    leaf = mesh_actor(actors, "Elskåpets dörr", "door", made["door"], u.Vector(*D["pose"]["location"]), rotator(D["pose"]["axes"]))
    door = build_storage(actors, door_cls, {DOOR_ID: leaf}, [D["row"]])[DOOR_ID]
    # the door stops the paint (the web's ray meets it, but a moving thing takes none) and not the hand's view ray
    comp = leaf.static_mesh_component
    comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_CAMERA, u.CollisionResponseType.ECR_BLOCK)
    for a in [door, *door.get_attached_actors()]:
        if not a.actor_has_tag(TAG):
            a.tags = [*a.tags, u.Name(TAG)]
    cans, picks, homes = [], [], []
    for can in C["cans"]:
        i, home = can["index"], can["home"]
        turn = rotator(home["axes"])
        a = mesh_actor(actors, can["carry"]["name"].capitalize(), f"can{i}", made[i], u.Vector(*home["location"]), turn)
        a.tags = [*a.tags, u.Name(ITEM + str(i))]
        grab = can["carry"]["grab"]
        centre = u.MathLibrary.transform_location(a.get_actor_transform(), u.Vector(*grab["centre"]))
        pick = visibility_pick(actors, a, f"{ITEM}{i} grab", f"carry:{ITEM}{i}", (centre.x, centre.y, centre.z),
                               [max(h, GRAB_MIN) for h in grab["half"]], turn)
        pick.tags = [*pick.tags, u.Name(TAG)]
        cans.append(a)
        picks.append(pick)
        homes.append(u.Vector(*home["location"]))
    master = json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"]
    ctl = actors.spawn_actor_from_class(cls, homes[0])
    ctl.set_actor_label("Spray controller")
    ctl.tags = [u.Name(TAG), u.Name("spray:controller"), u.Name(digest)]
    ctl.set_editor_properties({
        "Cans": cans, "Picks": picks, "Homes": homes, "Door": door,
        "Range": S["range"], "Size": S["size"], "Grow": S["grow"], "Every": S["every"], "Gap": S["gap"], "Jitter": S["jitter"],
        "HissEvery": S["hiss"], "SizeLow": S["sizeRandom"][0], "SizeSpread": S["sizeRandom"][1],
        "HissSound": sounds_["Hiss"], "ClinkSound": sounds_["Clink"], "Volume": master,
        "Attenuation": ASSETS.load_asset(ATTENUATION), "HeldCan": -1, "LastCan": -1, "Shown": True, "SaidAt": -10.0,
    })
    return len([a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)])


def build(check=False):
    C = contract()
    stamp = hashlib.sha256(json.dumps(C, sort_keys=True).encode())
    for path in (Path(__file__), Path(lift_audio.__file__), Path(say_hud.__file__)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    digest = stamp.hexdigest()
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
        if not cls or ASSETS.get_metadata_tag(ASSETS.load_asset(ACTOR), FLAG) != digest:
            if not (cls and tracked_assets.locked_out(ACTOR)):
                raise RuntimeError("BP_LundenSpray is missing or stale: run build_spray.py")
    else:
        cls = make_controller(digest)
        # (#3249: the assets are made before the level is opened, as the saber's)
        audio = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        mats = materials(C, digest)
        made = meshes(C, mats, digest)
        sounds_ = sounds(audio)
    door_cls = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level (build_interaction.py) before the spray cans")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    mounts = [a for a in current if a.actor_has_tag("spray:controller")]
    exact = len(mounts) == 1 and mounts[0].actor_has_tag(digest) and mounts[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("Level_l1007_interaction must hold the exact spray cans: run build_spray.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old spray cans")
        placed = place(actors, cls, C, door_cls, made, sounds_, digest)
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the spray cans")
        u.log(f"LUNDEN_SPRAY_PLACED {placed}")
        del world, current, mounts
        u.EditorLoadingAndSavingUtils.new_blank_map(False)
        u.SystemLibrary.collect_garbage()
    u.log(f"LUNDEN_SPRAY_OK digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
