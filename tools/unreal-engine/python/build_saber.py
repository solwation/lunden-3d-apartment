"""#3064: the lightsaber on the Nerf pegboard in Sovrum 2 (#78, #324; the web's src/saber.js Saber, a Holdable).

    run-python.ps1 tools/unreal-engine/python/build_saber.py [--check]

Inputs: tools/unreal-engine/saber-contract.json (saber-contract.mjs, from the web's own modules: the model's triangles, the
hooks, the home pose, the carry row, the swing's poses, the hum's numbers) and audio-params.json (the master gain).
Committed (Git LFS, Content/Lunden/Saber; BPC_LundenHand calls the controller): BP_LundenSaber and its baked sounds.
Generated (Content/Lunden/Generated/Saber): the hilt, core and glow meshes and their materials. In Level_l1007_interaction
(tag saber:3064): the saber (the hilt's actor, the carry thing `furn_saber`, with its blade's core and glow attached at the
hilt's top and its grab box `carry:furn_saber`) on the two pegboard hooks, the hooks, and the controller.

The hand (build_hand.py, saber_hand.py) takes, pockets and hangs it back as a carry item: E takes it, E aimed at its home on
the hooks hangs it back. BP_LundenSaber follows the web:
  - taken (Saber.onTake): the blade's glow gets one of SABER.colors at random, the blade grows from the hilt over 0.25 s
    (Saber.tick), the snap-hiss (sfx.saberOn) and the hum start (sfx.saberHum: fading in, then bent up in pitch and level by
    how fast the view turns, min(1, speed / (2 x SABER.swingSpeed)), following with a 0.05 s time constant);
  - a click or the pad's RT (SwingHeld, clickIsUse: the click never puts it down) or looking round faster than
    SABER.swingSpeed rad/s swings it (Holdable.use: at most once per 0.3 s): the arc across the view and back (Saber.tick's
    rotation (-1 - 0.6k, 0.5k, -0.25 + 1.2k), k = sin(pi swingT), swingT falling 3.5 a second; the contract's 21 held poses,
    interpolated), the hand following the hilt, and the whoosh (sfx.saberSwing at k = min(1, speed / (3 x swingSpeed)),
    baked at four strengths);
  - out of the hand (put down, hung back or pocketed; Saber.onPut): the hum fades out over 0.2 s, the falling hiss
    (sfx.saberOff), the blade goes.
#3246 (saber_burn.py): the burn marks with their hot edge, smoke puff and sizzle, `cuts`, the lawn target rising for the
saber and scoring its cuts (#96, #179), and cups, glasses and bottles breaking (#263, #3240). The cat's hiss is
cat_weapons.py's (#2344) and other players see the saber through peer_torch.py (#3079). Ends with LUNDEN_SABER_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import basket_flight as v  # noqa: E402
import lift_audio  # noqa: E402
import player_parts as pp  # noqa: E402
import source_parts  # noqa: E402  #3334
import tracked_assets  # noqa: E402
import saber_burn  # noqa: E402  #3246
from build_stats import count_function  # noqa: E402  #3246
from build_interaction import GRAB_MIN, attach, visibility_pick  # noqa: E402
from build_jetpack import build_mesh, fresh_material, wire  # noqa: E402
from build_nerf import import_file  # noqa: E402
from build_network_peers import local_value  # noqa: E402
from river_fish import expr, linear  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
CONTRACT_FILE = PROJECT.parents[1] / "tools/unreal-engine/saber-contract.json"
AUDIO_PARAMS = PROJECT.parents[1] / "tools/unreal-engine/audio-params.json"
FOLDER = "/Game/Lunden/Saber"
ACTOR = FOLDER + "/BP_LundenSaber"
SOUNDS = FOLDER + "/Audio"
GEN = "/Game/Lunden/Generated/Saber"
SURFACE = GEN + "/M_LundenSaberSurface"
GLOW_MAT = GEN + "/M_LundenSaberGlow"
CORE_MAT = GEN + "/M_LundenSaberCore"
HILT_MESH, CORE_MESH, GLOW_MESH = GEN + "/SM_LundenSaberHilt", GEN + "/SM_LundenSaberCore", GEN + "/SM_LundenSaberGlow"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
ATTENUATION = "/Game/Lunden/Audio/ATT_LundenWindowWind"  # (window_audio.py: the web panner's inverse model, ref 1.2 m)
HAND = "/Game/Lunden/Player/BPC_LundenHand"
NERF = "/Game/Lunden/Nerf/BP_LundenNerf"  # #3246: target raising/scoring and cup breaking
FLAG = "Lunden.Saber"
TAG = "saber:3064"
ITEM = "furn_saber"
# Unreal-side looks (#2952: the web's blade is MeshBasicMaterial with toneMapped false, so its core is pure white and its
# additive glow full strength on screen; under Unreal's tonemapper an emissive of 1 is not, so both are lifted. *guess*)
CORE_EMISSIVE = 4.0
GLOW_GAIN = 2.0
SWING_LEVELS = (0.35, 0.5, 0.75, 1.0)  # sfx.saberSwing's k for the four baked whooshes (a click is 0.5)
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
K, A = "KismetSystemLibrary:", "KismetArrayLibrary:"
OBJECT = BP.get_object_reference_type(u.Actor.static_class())
MESH_ACTOR = BP.get_object_reference_type(u.StaticMeshActor.static_class())
COLOR = BP.get_struct_type(u.LinearColor.static_struct())
TRANSFORM = BP.get_struct_type(u.Transform.static_struct())
SR = lift_audio.SAMPLE_RATE

# the web bodies this file transcribes (saber-contract.json transcribed); a changed body fails the build until re-transcribed
TRANSCRIBED = {
    "buildSaber": "ed0f07b629a4223559f6267d1d86ed6683bb2d5f7be4703346ef127771c95a69",
    "constructor": "6eea8a9933a538f0e2da89952ada11086b59d5428b05b3dc76e19b17529b7f61",
    "onTake": "11fe98062eb72a4cbafb79e69ed4b07a86f2a0b82c382f427477824b53f6ae2e",
    "onPut": "0f0457f408a679960f488879df991f0d004d985a420c011a8505f9c25270734a",
    "onUse": "723826cbc146d7c41509a87216a33d4376101ba043ac2a3e3eeb9d47b5d2eb52",
    "tick": "587ed47da7db71cf1ee57b65621332147202743eec83847ea2c16cc93e607f73",
    "use": "1bc044ebc56dd649a510165103a0fa95e74a23bd8be74d1a797d91283d71bb66",
    "update": "de827e5422cf3f01bea5cb753d518f0cd34063d2b3caa33bbedd601e820aef7f",
    "saberOn": "86addc0c6a565ccba333bf2b89348dfd1b630b136fd6ae5b5515ec062bd59deb",
    "saberOff": "e6761f62682facb0e4aaac10a3da698e4a19bac431691cd34503f26aecbdc63b",
    "saberHum": "6e1766c71022f755d6862cd8f444580cd0b7508fc80e55f1bbd43435f0c9721a",
    "saberSwing": "87bf5fc6f926fcd89e7348c24932fed90360cf48911ab5275c7162716387135c",
}


def contract():
    C = json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))
    if C.get("issue") != 3064:
        raise RuntimeError(f"{CONTRACT_FILE}: not the #3064 saber contract (run saber-contract.mjs)")
    for key, sha in TRANSCRIBED.items():
        if C["transcribed"].get(key) != sha:
            raise RuntimeError(f"The web's {key} changed: re-transcribe it in build_saber.py, then update TRANSCRIBED")
    return C


def rotator(axes):
    return u.MathLibrary.make_rotation_from_axes(u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"]))


# ---------- the sounds (src/audio.js sfx.saberOn / saberOff / saberSwing / saberHum) ----------

def _saw(hz):
    return lift_audio.saw_table(4096, hz)


def saw_tone(m, table, start, duration, first, last, gain):
    """tone({ type: 'sawtooth', from, to, gain }): an exponential frequency ramp and an exponential gain ramp to 0.0001."""
    offset, phase, n = round(start * SR), 0.0, len(table)
    for i in range(min(round(duration * SR), len(m.out) - offset)):
        t = i / SR
        m.out[offset + i] += table[int(phase * n) % n] * gain * (0.0001 / gain) ** (t / duration)
        phase = (phase + first * (last / first) ** (t / duration) / SR) % 1.0


def saber_on(table):
    m = lift_audio.Mix(0.42, 3064)
    m.noise(0, 0.05, "highpass", 2500, 1.0, 0.3)
    saw_tone(m, table, 0, 0.35, 80, 140, 0.12)
    m.noise(0.02, 0.3, "bandpass", 1800, 1.0, 0.15, attack=0.05)
    return [x * 0.9 for x in m.out]


def saber_off(table):
    m = lift_audio.Mix(0.35, 3065)
    saw_tone(m, table, 0, 0.3, 140, 50, 0.1)
    m.noise(0, 0.25, "bandpass", 1200, 1.0, 0.1)
    return [x * 0.9 for x in m.out]


def saber_swing(table, k):
    m = lift_audio.Mix(0.33, 3066)
    m.noise(0, 0.28, "bandpass", 500 + 900 * k, 1.2, 0.12 + 0.18 * k, attack=0.06)
    saw_tone(m, table, 0, 0.25, 110 + 60 * k, 80, 0.05 + 0.05 * k)
    return [x * 0.9 for x in m.out]


def saber_hum(H):
    """The hum at rest (k = 0): two sawtooths through the low-pass at the hum's gain and out(pos, 0.7). 0.4 s holds 36 and
    37 whole periods of 90 and 92.5 Hz, so the third pass of the filter is a seamless loop."""
    n = round(0.4 * SR)
    a, b = _saw(H["hz"][0]), _saw(H["hz"][1])
    mixed = [a[int(((i * H["hz"][0] / SR) % 1.0) * len(a))] + b[int(((i * H["hz"][1] / SR) % 1.0) * len(b))] for i in range(n)]
    filtered = lift_audio.biquad(mixed * 3, "lowpass", H["lowpass"], 1.0)[2 * n:]
    return [x * H["gain"] * H["out"] for x in filtered]


def sounds(C, stamp):
    effects = ASSETS.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = PROJECT / "Saved" / "LundenSaber"
    staging.mkdir(parents=True, exist_ok=True)
    table = _saw(80)
    made = {}
    bakes = [("On", lambda: saber_on(table), False), ("Off", lambda: saber_off(table), False), ("Hum", lambda: saber_hum(C["hum"]), True)]
    bakes += [(f"Swing{i}", (lambda k=k: saber_swing(table, k)), False) for i, k in enumerate(SWING_LEVELS)]
    bakes += [("Sizzle", saber_burn.sizzle, False)]  # #3246
    for key, samples, loop in bakes:
        name = "SW_LundenSaber" + key
        path = f"{SOUNDS}/{name}"
        sound = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
        if not sound or ASSETS.get_metadata_tag(sound, FLAG) != stamp:
            if sound and tracked_assets.keep_committed(path, ASSETS.get_metadata_tag(sound, FLAG), stamp, "saber sound"):
                made[key] = sound
                continue
            wav = staging / (name + ".wav")
            lift_audio.write(wav, samples())
            sound = import_file(wav, SOUNDS, name)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("looping", loop)
            ASSETS.set_metadata_tag(sound, FLAG, stamp)
            if not ASSETS.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError("Could not save " + path)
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
    """M_LundenSaberSurface (lit: Colour, Roughness, Metallic) with the hilt's metal, grip and button and the hooks' paint;
    M_LundenSaberGlow (unlit, additive: Colour x Strength, the web's AdditiveBlending glow) and M_LundenSaberCore (unlit
    white)."""
    if not _stamped(SURFACE, stamp):
        m = fresh_material(SURFACE)
        wire(expr(m, u.MaterialExpressionVectorParameter, -500, 0, parameter_name="Colour", default_value=u.LinearColor(1, 1, 1, 1)),
             u.MaterialProperty.MP_BASE_COLOR, "RGB")
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 200, parameter_name="Roughness", default_value=0.5), u.MaterialProperty.MP_ROUGHNESS)
        wire(expr(m, u.MaterialExpressionScalarParameter, -500, 300, parameter_name="Metallic", default_value=0.0), u.MaterialProperty.MP_METALLIC)
        MEL.recompile_material(m)
        _save(m, stamp)
    surface = ASSETS.load_asset(SURFACE)
    looks = dict(C["model"]["looks"], hook={**C["hookLook"], "metalness": 0})
    made = {}
    for key, look in looks.items():
        path = f"{GEN}/MI_LundenSaber{key.capitalize()}"
        mi = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else u.AssetToolsHelpers.get_asset_tools().create_asset(
            path.rsplit("/", 1)[1], GEN, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", surface)
        MEL.set_material_instance_vector_parameter_value(mi, "Colour", linear(look["colour"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Roughness", float(look["roughness"]))
        MEL.set_material_instance_scalar_parameter_value(mi, "Metallic", float(look["metalness"]))
        _save(mi, stamp)
        made[key] = mi
    if not _stamped(GLOW_MAT, stamp):
        m = fresh_material(GLOW_MAT)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
        colour = expr(m, u.MaterialExpressionVectorParameter, -700, 0, parameter_name="Colour", default_value=linear(C["saber"]["colors"][0]))
        strength = expr(m, u.MaterialExpressionScalarParameter, -700, 200, parameter_name="Strength",
                        default_value=float(C["model"]["glowOpacity"]) * GLOW_GAIN)
        times = expr(m, u.MaterialExpressionMultiply, -400, 100)
        MEL.connect_material_expressions(colour, "RGB", times, "A")
        MEL.connect_material_expressions(strength, "", times, "B")
        wire(times, u.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(m)
        _save(m, stamp)
    if not _stamped(CORE_MAT, stamp):
        m = fresh_material(CORE_MAT)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        wire(expr(m, u.MaterialExpressionConstant3Vector, -500, 0, constant=u.LinearColor(CORE_EMISSIVE, CORE_EMISSIVE, CORE_EMISSIVE, 1)),
             u.MaterialProperty.MP_EMISSIVE_COLOR)
        MEL.recompile_material(m)
        _save(m, stamp)
    made["glow"], made["core"] = ASSETS.load_asset(GLOW_MAT), ASSETS.load_asset(CORE_MAT)
    # #3246: the burn marks' decals (saber_burn.py), generated with the other materials
    staging = PROJECT / "Saved" / "LundenSaber"
    staging.mkdir(parents=True, exist_ok=True)
    save = lambda asset: ASSETS.save_loaded_asset(asset, only_if_is_dirty=False)  # noqa: E731
    made["burn"] = saber_burn.decal_material(GEN + "/M_LundenSaberBurn", GEN + "/T_LundenSaberBurn", staging, import_file, save, FLAG,
                                             stamp, saber_burn.burn_png, False)
    made["hot"] = saber_burn.decal_material(GEN + "/M_LundenSaberHot", GEN + "/T_LundenSaberHot", staging, import_file, save, FLAG,
                                            stamp, saber_burn.glow_png, True)
    return made


def meshes(C, mats, stamp):
    hilt = C["model"]["hilt"]
    return (build_mesh(HILT_MESH, [(k.capitalize(), mats[k], hilt[k]) for k in ("metal", "grip", "red")], stamp),
            build_mesh(CORE_MESH, [("Core", mats["core"], C["model"]["core"])], stamp),
            build_mesh(GLOW_MESH, [("Glow", mats["glow"], C["model"]["glow"])], stamp))


# ---------- BP_LundenSaber ----------

def variables(hand_class, nerf_class):
    snd = BP.get_object_reference_type(u.SoundBase.static_class())
    return {
        # constants (instance-editable, set by place from the contract)
        "Saber": OBJECT, "Core": MESH_ACTOR, "Glow": MESH_ACTOR, "Colors": pp.array(COLOR), "SwingRot": pp.array(pp.ROT),
        "HeldLocation": pp.VEC, "Extend": pp.REAL, "SwingDecay": pp.REAL, "Cooldown": pp.REAL, "SwingSpeed": pp.REAL,
        "ClickSpeed": pp.REAL, "SwingFull": pp.REAL, "HumFull": pp.REAL, "HumFollow": pp.REAL, "HumPitchBend": pp.REAL,
        "HumGainBend": pp.REAL, "HumFadeIn": pp.REAL, "HumFadeOut": pp.REAL, "SwingLevels": pp.array(pp.REAL),
        "OnSound": snd, "OffSound": snd, "HumSound": snd, "SwingSounds": pp.array(snd), "Volume": pp.REAL,
        "Attenuation": BP.get_object_reference_type(u.SoundAttenuation.static_class()),
        # state
        "Hand": BP.get_object_reference_type(hand_class), "Nerf": BP.get_object_reference_type(nerf_class),
        "Prereq": pp.BOOL, "Held": pp.BOOL, "T": pp.REAL, "SwingT": pp.REAL,
        "LastUse": pp.REAL, "LastYaw": pp.REAL, "LastPitch": pp.REAL, "Speed": pp.REAL, "HumK": pp.REAL, "BladeScale": pp.REAL,
        "Hum": BP.get_object_reference_type(u.AudioComponent.static_class()),
        "GlowMID": BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class()), "Color": COLOR,
        # test log
        "Swings": pp.INT, "Takes": pp.INT, "Puts": pp.INT, "Asks": pp.INT, "LastSwingLevel": pp.INT, "SwingK": pp.REAL,
        **saber_burn.variables(OBJECT),  # #3246: the burn marks
    }


def play(g, sound, at):
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=sound, Location=at, VolumeMultiplier=g.get("Volume"),
          AttenuationSettings=g.get("Attenuation"))


def _camera_angles(g):
    rot = g.pure("PlayerCameraManager:GetCameraRotation", g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    br = g.node_of("KismetMathLibrary:BreakRotator", InRot=rot)
    return pp.out(br, "Yaw"), pp.out(br, "Pitch")


def _blade(g, hidden, scale):
    for name in ("Core", "Glow"):
        g.run("Actor:SetActorHiddenInGame", target=g.get(name), bNewHidden=hidden)
        g.run("Actor:SetActorRelativeScale3D", target=g.get(name), NewRelativeScale=v.vec(g, 1.0, 1.0, scale))


def graphs(bp, base, hand_class, nerf_class):
    hand_cp = pp.class_path(HAND)
    nerf_cp = pp.class_path(NERF)
    count_function(bp)  # #3246: CountStat(Key, Amount), the statistics' `cuts`
    saber_burn.graphs(bp, base, nerf_cp)  # #3246: OnTarget, BurnDecal, BurnCheck, BurnFrame

    # FindHand(): the local player's hand, and this controller ticks after it (the arm follows the swing)
    g, _ = pp.function(bp, "FindHand")
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=hand_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Hand", pp.cast_component(g, found, HAND))
    g.branch(g.op("Not_PreBool", A=g.get("Prereq")))
    g.run("Actor:AddTickPrerequisiteComponent", PrerequisiteComponent=g.get("Hand"))
    g.set("Prereq", True)

    # FindNerf(): the Nerf target's controller (Level_kvarteret_interaction); the saber raises its target while held (#179, #3246)
    g, _ = pp.function(bp, "FindNerf")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Nerf"))))
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=nerf_cp)
    g.branch(g.pure(K + "IsValid", Object=found))
    g.set("Nerf", g.cast(found, ["CastToActor"], u.Actor.static_class(), nerf_class))
    raisers = local_value(g, "Raise", pp.array(OBJECT), g.get("Raisers", nerf_cp, g.get("Nerf")))
    g.run(A + "Array_AddUnique", TargetArray=raisers, NewItem=g.get("Saber"))
    g.set("Raisers", raisers, nerf_cp, g.get("Nerf"))

    # Use(Speed) -> Used: Holdable.use (at most once per Cooldown) and Saber.onUse (the swing and its whoosh)
    g, p = pp.function(bp, "Use", [("Speed", pp.REAL)], [("Used", pp.BOOL)])
    now = g.pure("GameplayStatics:GetTimeSeconds")
    ready = g.branch(g.op("GreaterEqual_DoubleDouble", A=v.f(g, "Subtract", A=now, B=g.get("LastUse")), B=g.get("Cooldown")))
    g.fork(ready, g.y + 300).ret(Used=False)
    g.set("LastUse", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("Swings", g.op("Add_IntInt", A=g.get("Swings"), B=1))
    g.set("SwingT", 1.0)
    k = local_value(g, "K", pp.REAL, g.op("FMin", A=1.0, B=v.f(g, "Divide", A=p["Speed"], B=g.get("SwingFull"))))
    g.set("SwingK", k)
    levels = g.get("SwingLevels")
    # the nearest baked strength: one step up past each midpoint
    level = g.op("Conv_BoolToInt", InBool=g.op("GreaterEqual_DoubleDouble", A=k, B=v.f(g, "Multiply", A=v.f(g, "Add", A=g.item(levels, 0), B=g.item(levels, 1)), B=0.5)))
    for i in (1, 2):
        mid = v.f(g, "Multiply", A=v.f(g, "Add", A=g.item(levels, i), B=g.item(levels, i + 1)), B=0.5)
        level = g.op("Add_IntInt", A=level, B=g.op("Conv_BoolToInt", InBool=g.op("GreaterEqual_DoubleDouble", A=k, B=mid)))
    level = local_value(g, "Level", pp.INT, level)
    g.set("LastSwingLevel", level)
    play(g, g.item(g.get("SwingSounds"), level), g.pure("Actor:K2_GetActorLocation", target=g.get("Saber")))
    g.ret(Used=True)

    # SwingHeld(Held) -> Used: BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, saber_hand.py). The saber in the hand
    # always takes the click (clickIsUse: within the cooldown nothing happens, as the web's use()).
    g, p = pp.function(bp, "SwingHeld", [("Held", OBJECT)], [("Used", pp.BOOL)])
    g.set("Asks", g.op("Add_IntInt", A=g.get("Asks"), B=1))
    mine = g.branch(g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Saber")))
    g.fork(mine, g.y + 300).ret(Used=False)
    g.run(base + "Use", Speed=g.get("ClickSpeed"))
    g.ret(Used=True)

    # TakeOn(): Saber.onTake (and Holdable.take's t = 0)
    g, _ = pp.function(bp, "TakeOn")
    g.set("Held", True)
    g.set("T", 0.0)
    g.set("SwingT", 0.0)
    g.set("HumK", 0.0)
    g.set("BladeScale", 0.0)
    g.set("Takes", g.op("Add_IntInt", A=g.get("Takes"), B=1))
    last = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("Colors")), B=1)
    g.set("Color", g.item(g.get("Colors"), g.op("RandomIntegerInRange", Min=0, Max=last)))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("GlowMID"), ParameterName="Colour", Value=g.get("Color"))
    _blade(g, False, 0.0001)
    at = g.pure("Actor:K2_GetActorLocation", target=g.get("Saber"))
    play(g, g.get("OnSound"), at)
    root = g.pure("Actor:K2_GetRootComponent", target=g.get("Saber"))
    hum = g.pure("GameplayStatics:SpawnSoundAttached", Sound=g.get("HumSound"), AttachToComponent=root, LocationType="KeepRelativeOffset",
                 bStopWhenAttachedToDestroyed=True, VolumeMultiplier=g.get("Volume"), AttenuationSettings=g.get("Attenuation"),
                 bAutoDestroy=True)
    g.set("Hum", hum)
    playing = g.branch(g.pure(K + "IsValid", Object=g.get("Hum")))
    g.run("AudioComponent:FadeIn", target=g.get("Hum"), FadeInDuration=g.get("HumFadeIn"), FadeVolumeLevel=1.0, StartTime=0.0)
    g = g.fork(playing, g.y + 300)
    yaw, pitch = _camera_angles(g)
    g.set("LastYaw", yaw)
    g.set("LastPitch", pitch)

    # PutOff(): Saber.onPut (put down, hung back or pocketed: out of the hand)
    g, _ = pp.function(bp, "PutOff")
    g.set("Held", False)
    g.set("SwingT", 0.0)
    g.set("BladeScale", 0.0)
    g.set("Puts", g.op("Add_IntInt", A=g.get("Puts"), B=1))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    h = g.fork(pp.out(seq, "then_0"), g.y + 300)
    h.branch(h.pure(K + "IsValid", Object=h.get("Hum")))
    h.run("AudioComponent:FadeOut", target=h.get("Hum"), FadeOutDuration=h.get("HumFadeOut"), FadeVolumeLevel=0.0)
    h.set("Hum", None)
    play(g, g.get("OffSound"), g.pure("Actor:K2_GetActorLocation", target=g.get("Saber")))
    _blade(g, True, 0.0001)

    # HeldFrame(Dt): Holdable.update (a fast look swings) and Saber.tick (the blade, the hum, the swing's arc)
    g, p = pp.function(bp, "HeldFrame", [("Dt", pp.REAL)])
    dt = p["Dt"]
    g.set("T", v.f(g, "Add", A=g.get("T"), B=dt))
    g.set("BladeScale", g.op("FMin", A=1.0, B=v.f(g, "Divide", A=g.get("T"), B=g.get("Extend"))))
    for name in ("Core", "Glow"):
        g.run("Actor:SetActorRelativeScale3D", target=g.get(name), NewRelativeScale=v.vec(g, 1.0, 1.0, g.op("FMax", A=g.get("BladeScale"), B=0.0001)))
    yaw, pitch = _camera_angles(g)
    yaw, pitch = local_value(g, "Yaw", pp.REAL, yaw), local_value(g, "Pitch", pp.REAL, pitch)
    turn = g.op("NormalizeAxis", Angle=v.f(g, "Subtract", A=yaw, B=g.get("LastYaw")))
    nod = v.f(g, "Subtract", A=pitch, B=g.get("LastPitch"))
    spin = g.op("Sqrt", A=v.f(g, "Add", A=g.op("Square", A=turn), B=g.op("Square", A=nod)))
    g.set("Speed", v.f(g, "Divide", A=v.f(g, "Multiply", A=spin, B=math.pi / 180), B=g.op("FMax", A=dt, B=1e-4)))
    g.set("LastYaw", yaw)
    g.set("LastPitch", pitch)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    s = g.fork(pp.out(seq, "then_0"), g.y + 300)
    s.branch(s.op("Greater_DoubleDouble", A=dt, B=0))
    s.branch(s.op("Greater_DoubleDouble", A=s.get("Speed"), B=s.get("SwingSpeed")))
    s.run(base + "Use", Speed=s.get("Speed"))
    # the hum follows min(1, speed / humFull) (setTargetAtTime, time constant HumFollow)
    want = g.op("FMin", A=1.0, B=v.f(g, "Divide", A=g.get("Speed"), B=g.get("HumFull")))
    follow = v.f(g, "Subtract", A=1.0, B=g.op("Exp", A=v.f(g, "Divide", A=v.f(g, "Multiply", A=dt, B=-1.0), B=g.get("HumFollow"))))
    g.set("HumK", v.f(g, "Add", A=g.get("HumK"), B=v.f(g, "Multiply", A=v.f(g, "Subtract", A=want, B=g.get("HumK")), B=follow)))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    hh = g.fork(pp.out(seq, "then_0"), g.y + 600)
    hh.branch(hh.pure(K + "IsValid", Object=hh.get("Hum")))
    hh.run("AudioComponent:SetPitchMultiplier", target=hh.get("Hum"),
           NewPitchMultiplier=v.f(hh, "Add", A=1.0, B=v.f(hh, "Multiply", A=hh.get("HumK"), B=hh.get("HumPitchBend"))))
    hh.run("AudioComponent:SetVolumeMultiplier", target=hh.get("Hum"),
           NewVolumeMultiplier=v.f(hh, "Multiply", A=hh.get("Volume"), B=v.f(hh, "Add", A=1.0, B=v.f(hh, "Multiply", A=hh.get("HumK"), B=hh.get("HumGainBend")))))
    # the swing's arc: the held pose for k = sin(pi swingT), between the contract's two nearest poses
    g.set("SwingT", g.op("FMax", A=0.0, B=v.f(g, "Subtract", A=g.get("SwingT"), B=v.f(g, "Multiply", A=dt, B=g.get("SwingDecay")))))
    steps = g.op("Subtract_IntInt", A=g.pure(A + "Array_Length", TargetArray=g.get("SwingRot")), B=1)
    at = local_value(g, "At", pp.REAL, v.f(g, "Multiply", A=g.op("Sin", A=v.f(g, "Multiply", A=g.get("SwingT"), B=math.pi)), B=g.op("Conv_IntToDouble", InInt=steps)))
    i0 = local_value(g, "I0", pp.INT, g.op("Min", A=g.op("FFloor", A=at), B=steps))
    i1 = g.op("Min", A=g.op("Add_IntInt", A=i0, B=1), B=steps)
    rot = local_value(g, "Rot", pp.ROT, g.op("RLerp", A=g.item(g.get("SwingRot"), i0), B=g.item(g.get("SwingRot"), i1),
                                              Alpha=v.f(g, "Subtract", A=at, B=g.op("Conv_IntToDouble", InInt=i0)), bShortestPath=True))
    g.branch(g.pure(K + "IsValid", Object=g.pure("Actor:GetAttachParentActor", target=g.get("Saber"))))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("Saber"), NewRelativeRotation=rot, bSweep=False, bTeleport=True)
    # the hand follows the hilt (src/hand.js poses the hand on the held thing's grip every frame): the hand's own pose for
    # the held item, moved by the saber's turn away from its held pose
    g.branch(g.op("Greater_DoubleDouble", A=g.get("SwingT"), B=0))
    hand = g.get("Hand")
    g.branch(g.pure(K + "IsValid", Object=hand))
    held = g.get("Held", hand_cp, hand)
    g.branch(g.op("GreaterEqual_IntInt", A=held, B=0))
    rest = g.op("MakeTransform", Location=g.get("HeldLocation"), Rotation=g.item(g.get("SwingRot"), 0), Scale=v.vec(g, 1.0, 1.0, 1.0))
    now_t = g.op("MakeTransform", Location=g.get("HeldLocation"), Rotation=rot, Scale=v.vec(g, 1.0, 1.0, 1.0))
    delta = local_value(g, "Delta", TRANSFORM, g.op("ComposeTransforms", A=g.op("InvertTransform", T=rest), B=now_t))
    index, _ = g.count(0, 2)
    part = g.item(g.get("HandParts", hand_cp, g.get("Hand")), index)
    pose = g.item(g.get("HandPartTransforms", hand_cp, g.get("Hand")),
                  g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.get("Held", hand_cp, g.get("Hand")), B=3), B=index))
    g.run("SceneComponent:K2_SetRelativeTransform", target=part, NewTransform=g.op("ComposeTransforms", A=pose, B=delta),
          bSweep=False, bTeleport=True)

    # Frame(Dt): taken, out of the hand, held
    g, p = pp.function(bp, "Frame", [("Dt", pp.REAL)])
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    f = g.fork(pp.out(seq, "then_0"), g.y + 300)
    f.branch(f.op("Not_PreBool", A=f.pure(K + "IsValid", Object=f.get("Hand"))))
    f.run(base + "FindHand")
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    fn = g.fork(pp.out(seq, "then_0"), g.y + 600)
    fn.branch(fn.op("Not_PreBool", A=fn.pure(K + "IsValid", Object=fn.get("Nerf"))))
    fn.run(base + "FindNerf")
    g.branch(g.pure(K + "IsValid", Object=g.get("Hand")))
    hand = g.get("Hand")
    held_now = local_value(g, "HeldNow", pp.BOOL, g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("Held", hand_cp, hand), B=0),
                                                        B=g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", hand_cp, hand), B=g.get("Saber"))))
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    t = g.fork(pp.out(seq, "then_0"), g.y + 300)
    t.branch(t.op("BooleanAND", A=held_now, B=t.op("Not_PreBool", A=t.get("Held"))))
    t.run(base + "TakeOn")
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_1")
    o = g.fork(pp.out(seq, "then_0"), g.y + 600)
    o.branch(o.op("BooleanAND", A=o.op("Not_PreBool", A=held_now), B=o.get("Held")))
    o.run(base + "PutOff")
    g.branch(g.get("Held"))
    g.run(base + "HeldFrame", Dt=p["Dt"])
    g.run(base + "BurnFrame", Dt=p["Dt"])  # #3246

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.set("LastUse", -10.0)
    _blade(events, True, 0.0001)
    comp = events.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", events.get("Glow"))
    events.set("GlowMID", events.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=comp, ElementIndex=0))
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 600)
    events.run(base + "Frame", Dt=pp.out(tick, "DeltaSeconds"))
    events.run(base + "SmokeFrame", Dt=pp.out(tick, "DeltaSeconds"))  # #3246: the puffs' clock


def make_controller(digest):
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest:
        return existing.generated_class()
    if existing and tracked_assets.keep_committed(ACTOR, ASSETS.get_metadata_tag(existing, FLAG), digest, "saber"):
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
    nerf_class = u.load_class(None, pp.class_path(NERF))
    if not nerf_class:
        raise RuntimeError("BP_LundenNerf is required (build_nerf.py)")
    # #3246: the smoke puffs' instances (saber_burn.py), before the graphs that use them
    saber_burn.smoke_component(bp, saber_burn.smoke_material(GEN + "/M_LundenSaberSmoke", fresh_material, _save, digest, _stamped))
    vars_ = variables(hand_class, nerf_class)
    pp.variables(bp, vars_)
    for name in vars_:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    graphs(bp, pp.class_path(ACTOR) + ":", hand_class, nerf_class)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    _save(bp, digest)
    return bp.generated_class()


# ---------- the level ----------

def mesh_actor(actors, label, role, mesh, material, location, rotation, scale=(1, 1, 1), shadow=True):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, location, rotation)
    a.set_actor_label(label)
    a.tags = [u.Name(TAG), u.Name(f"{TAG}:{role}")]
    comp = a.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    if material:
        comp.set_material(0, material)
    comp.set_collision_profile_name("NoCollision")  # (the held saber must not catch the hand's view ray)
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", shadow)
    a.set_actor_scale3d(u.Vector(*scale))
    return a


def place(actors, cls, C, mats, hilt_mesh, core_mesh, glow_mesh, sounds_, digest):
    home = C["home"]
    turn = rotator(home["axes"])
    root = mesh_actor(actors, "Lightsabern", "model", hilt_mesh, None, u.Vector(*home["location"]), turn)
    root.tags = [*root.tags, u.Name(ITEM)]
    top = u.MathLibrary.transform_location(root.get_actor_transform(), u.Vector(0, 0, C["saber"]["hilt"]))
    core = mesh_actor(actors, "Lightsabern klinga", "core", core_mesh, mats["core"], top, turn, (1, 1, 0.0001), shadow=False)
    glow = mesh_actor(actors, "Lightsabern sken", "glow", glow_mesh, mats["glow"], top, turn, (1, 1, 0.0001), shadow=False)
    for part in (core, glow):
        part.set_actor_hidden_in_game(True)
        attach(part, root)
    cube = ASSETS.load_asset("/Engine/BasicShapes/Cube")
    hooks = [mesh_actor(actors, f"Lightsaberkrok {i}", "hook", cube, mats["hook"], u.Vector(*h["centre"]), u.Rotator(),
                        tuple(2 * x / 100 for x in h["half"])) for i, h in enumerate(C["hooks"])]
    grab = C["carry"]["grab"]
    centre = u.MathLibrary.transform_location(root.get_actor_transform(), u.Vector(*grab["centre"]))
    pick = visibility_pick(actors, root, ITEM + " grab", "carry:" + ITEM, (centre.x, centre.y, centre.z),
                           [max(h, GRAB_MIN) for h in grab["half"]], turn)
    pick.tags = [*pick.tags, u.Name(TAG)]
    S, H = C["saber"], C["hum"]
    master = json.loads(AUDIO_PARAMS.read_text(encoding="utf-8"))["masterGain"]
    ctl = actors.spawn_actor_from_class(cls, u.Vector(*home["location"]))
    ctl.set_actor_label("Lightsaber controller")
    ctl.tags = [u.Name(TAG), u.Name("saber:controller"), u.Name(digest)]
    ctl.set_editor_properties({
        "Saber": root, "Core": core, "Glow": glow, "Colors": [linear(c) for c in S["colors"]],
        "SwingRot": [rotator(a) for a in C["swing"]], "HeldLocation": u.Vector(*C["carry"]["held"]["location"]),
        "Extend": S["extendSeconds"], "SwingDecay": S["swingDecay"], "Cooldown": S["cooldown"], "SwingSpeed": S["swingSpeed"],
        "ClickSpeed": S["clickSpeed"], "SwingFull": S["swingFull"], "HumFull": S["humFull"], "HumFollow": H["follow"],
        "HumPitchBend": H["bend"][0] / H["hz"][0], "HumGainBend": H["gainBend"] / H["gain"], "HumFadeIn": H["fadeIn"],
        "HumFadeOut": H["fadeOut"], "SwingLevels": list(SWING_LEVELS),
        "OnSound": sounds_["On"], "OffSound": sounds_["Off"], "HumSound": sounds_["Hum"],
        "SwingSounds": [sounds_[f"Swing{i}"] for i in range(len(SWING_LEVELS))], "Volume": master,
        "Attenuation": ASSETS.load_asset(ATTENUATION), "LastUse": -10.0,
        # #3246: the burn marks (the tip at the hilt's top plus the blade; the decals built with the generated materials)
        "TipLocal": u.Vector(0, 0, S["hilt"] + S["blade"]), "BurnIgnore": [root, core, glow], "LastMarkT": -10.0,
        "LastMarkAt": u.Vector(0, 0, -1e6), "SizzleSound": sounds_["Sizzle"], "BurnMaterial": mats["burn"], "HotMaterial": mats["hot"],
    })
    return 1 + 2 + len(hooks) + 1 + 1


def build(check=False):
    C = contract()
    stamp = hashlib.sha256(json.dumps(C, sort_keys=True).encode())
    for path in (Path(__file__), Path(lift_audio.__file__), Path(saber_burn.__file__)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    digest = stamp.hexdigest()
    if check:
        cls = u.load_class(None, pp.class_path(ACTOR))
        if not cls or ASSETS.get_metadata_tag(ASSETS.load_asset(ACTOR), FLAG) != digest:
            if not (cls and tracked_assets.locked_out(ACTOR)):
                raise RuntimeError("BP_LundenSaber is missing or stale: run build_saber.py")
    else:
        cls = make_controller(digest)
        # #3249: the assets are (re)built before the level is loaded, as the jetpack's: with the level open a stale mesh
        # was deleted and the sounds re-imported under the old saber's actors, and the editor intermittently crashed in
        # its shutdown purge after a rebuild in place. Each asset keeps its own stamp, so a current one is left as it is.
        # #3334: the sounds are stamped with only the functions that bake them, so the rest of this builder can change
        audio = source_parts.function_signature(Path(__file__), ("sounds",), (Path(lift_audio.__file__), Path(saber_burn.__file__)),
                                                json.dumps(C["hum"]).encode())
        mats = materials(C, digest)
        built = (mats, *meshes(C, mats, digest), sounds(C, audio))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level (build_interaction.py) before the saber")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    mounts = [a for a in current if a.actor_has_tag("saber:controller")]
    expected = 1 + 2 + len(C["hooks"]) + 1 + 1
    exact = len(current) == expected and len(mounts) == 1 and mounts[0].actor_has_tag(digest) and mounts[0].get_class() == cls
    if not exact:
        if check:
            raise RuntimeError("Level_l1007_interaction must hold the exact saber: run build_saber.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old saber")
        placed = place(actors, cls, C, *built, digest)
        if placed != expected:
            raise RuntimeError(f"Placed {placed} saber actors, expected {expected}")
        if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError("Could not save the saber")
        # (#3249: the replaced actors and assets are purged now, with the editor whole, not in its shutdown purge)
        del world, current, mounts, built
        u.EditorLoadingAndSavingUtils.new_blank_map(False)
        u.SystemLibrary.collect_garbage()
    u.log(f"LUNDEN_SABER_OK digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
