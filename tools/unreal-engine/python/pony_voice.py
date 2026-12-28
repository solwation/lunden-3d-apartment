"""#2951: the ponies' ambient voices and their breath in the cold (web #2188) on BP_LundenPaddockPony.

The web (src/ponysound.js stepPonyVoice / stepPonyBreath / breathCold, run per pony and frame by src/paddock.js
voices) schedules per state a snort, a shuffle, grass tearing, hoof beats while walking, a greeting nicker when a
visitor makes a pony look up at the fence and now and then a whinny (a soft nicker when the visitor is within 4 m);
src/audio.js ponySound plays it under a two-voice cap. In the cold the pony breathes out through both nostrils as a
short plume of puffs in the avatars' shared puff pool (src/avatarbreath.js BreathPuffs, effort 1, `scale` the plume's
size). Here:

- the sounds: snort, step, shuffle and tear from src/audio.js ponySound and the nicker from sfx.nicker, baked per pony
  pitch with lift_audio.py's primitives and pony_audio.py's band-limited sawtooth (the whinny is pony_audio.py's own
  wave, the pat's), with PONY_VOICE.gain inside the wave. Not baked: the master gain, the room send and the panner (the
  Effects class and the storage attenuation, as the whinny). TRANSCRIBED holds the SHA-256 of both web bodies: bake()
  refuses to run when src/audio.js changed;
- StepVoice(Delta) runs the schedule line by line in pony_motion.Seq (VOICE: the web's code with its timers per
  state, the greeting's cooldown, the hoof stride and the whinny's priority) on the pony's web state (pet, watch, walk,
  graze/feed, idle: pony_share.py's mapping) and the visitor's distance, and plays the sound due at the muzzle when this
  pony's last sound has ended. The web's cap is two voices for both ponies; one voice a pony keeps it within two and
  only differs when one pony would make two sounds at once while the other is silent (*guess*, not audible);
- the breath: the same schedule's exhales (breathCold from BP_LundenSky's Temperature and Snow) emit the web's six
  puffs (two nostrils, PONY_VOICE.breath.plume) into the component `Breath`, a ring of PUFFS instances of the engine
  plane (one draw call, as the web's one point cloud). M_LundenPonyBreath moves each in closed form (BreathPuffs.update:
  drag, buoyancy, growth, fade-in and fade-out) at the component's clock (custom primitive data 0) from its custom data
  and turns it to the view. The vapour is lit translucency (Unreal's light instead of the web's scene level, #2952) with
  a faint glow (PUFF_GLOW, *guess*) so it reads against a dark coat. The muzzle is the web's point in the head bone's
  frame (PONY_VOICE.breath.muzzle / snout), mapped to Unreal's bone axes (web x, y, z -> Unreal X, Z, Y; pony_motion.py).
"""
import hashlib
from pathlib import Path

import unreal as u

import player_parts as pp
from lift_audio import write
from pony_voice_audio import DURATION, KINDS, bake, check_web
from pony_motion import SEQ_PREFIX, Seq

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
FOLDER = "/Game/Lunden/Generated/PaddockPonies/Audio"
MATERIAL = "/Game/Lunden/Generated/PaddockPonies/M_LundenPonyBreath"
PLANE = "/Engine/BasicShapes/Plane"
SPEC_TAG = "Lunden.PonyVoiceSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
PUFFS = 24  # the ring: an exhale is 6 puffs, one every >= 2.2 s * 0.85 per pony, each lives 1.1 s
TINY = 0.001
PUFF_GLOW = 0.3  # *guess*: a faint self-light, so the vapour reads on the bay coat in the low winter sun
FUNCTIONS = ("StepVoice", "StepVoiceNow", "PlayVoice", "Exhale", "EmitPuff", "BreathPool", "BreathTick")
R, I, B, V = pp.REAL, pp.INT, pp.BOOL, pp.VEC
VARS = {
    "VoiceSounds": pp.array(BP.get_object_reference_type(u.SoundBase.static_class())), "VoiceEnd": R, "VoiceHeard": pp.array(I),
    "HeadBone": pp.NAME, "TempNow": R, "SnowFall": R, "VoiceDist": R, "BreathClock": R, "BreathLast": R, "BreathI": I,
    "BreathPuffs": I, "VoiceQuiet": B,
}


def build_sounds(project, pitches, gains, whinnies):
    """Per pony the six sounds in KINDS order (the whinny its pat's wave). Effects class, storage attenuation."""
    from tap_audio import EFFECTS
    import storage_audio

    check_web(project.parents[1])
    tools = u.AssetToolsHelpers.get_asset_tools()
    effects = ASSETS.load_asset(EFFECTS)
    attenuation = ASSETS.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    if not effects or not attenuation:
        raise RuntimeError("Missing the Effects class or the storage attenuation (build_audio.py, storage_audio.py)")
    staging = project / "Saved" / "LundenPonyAudio"
    staging.mkdir(parents=True, exist_ok=True)
    rows = []
    for pitch, whinny in zip(pitches, whinnies):
        row = []
        for kind in KINDS:
            if kind == "whinny":
                row.append(whinny)
                continue
            name = f"SW_LundenPony{kind.capitalize()}{round(pitch * 100)}"
            path = FOLDER + "/" + name
            spec = hashlib.sha256((SPEC + repr((kind, float(pitch), gains[kind] if kind != 'nicker' else 1))).encode()).hexdigest()
            sound = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
            if not sound or ASSETS.get_metadata_tag(sound, SPEC_TAG) != spec:
                wav = staging / (name + ".wav")
                write(wav, bake(kind, pitch, gains))
                task = u.AssetImportTask()
                for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                             "automated": True, "replace_existing": True}.items():
                    task.set_editor_property(k, v)
                tools.import_asset_tasks([task])
                sound = ASSETS.load_asset(path)
                if not isinstance(sound, u.SoundWave):
                    raise RuntimeError(f"Could not import {wav}")
                sound.set_editor_property("looping", False)
                sound.set_editor_property("sound_class_object", effects)
                sound.set_editor_property("attenuation_settings", attenuation)
                ASSETS.set_metadata_tag(sound, SPEC_TAG, spec)
                if not ASSETS.save_loaded_asset(sound, only_if_is_dirty=False):
                    raise RuntimeError(f"Could not save {path}")
            row.append(sound)
        rows.append(row)
    return rows


# The schedule (src/ponysound.js stepPonyVoice and stepPonyBreath), line by line. Inputs: dt (<= 0.25 s), T (game s),
# K (0 idle, 1 walk, 2 graze or feed, 3 watch, 4 pet), Feed (at the hay: the web's `feed` state, whose breath has the idle
# period), Dist (m), Temp (deg C), Snowing.
VOICE = """
# breathCold
CoT = clamp((Temp - coldC) / (warmC - coldC), 0, 1)
Cold = max(1 - CoT * CoT * (3 - 2 * CoT), select(Snowing, snowMin, 0))
Idle = K < 0.5
Walk = K > 0.5 and K < 1.5
Graze = K > 1.5 and K < 2.5
Watch = K > 2.5 and K < 3.5
Pet = K > 3.5
Ch = abs(K - VState) > 0.5
Greet = Ch and Watch and VState > -0.5 and VGreet <= 0 and Dist < greetRange
VGreet = select(Greet, cooldown, VGreet)
Snorty = 1 - 0.35 * Cold
Ts = select(Ch, select(Idle, idleS0 + rand() * (idleS1 - idleS0), select(Graze, grazeS0 + rand() * (grazeS1 - grazeS0), watchS0 + rand() * (watchS1 - watchS0))) * Snorty, Ts)
Th = select(Ch, select(Idle, idleH0 + rand() * (idleH1 - idleH0), select(Graze, grazeH0 + rand() * (grazeH1 - grazeH0), watchH0 + rand() * (watchH1 - watchH0))), Th)
Tw = select(Ch, idleW0 + rand() * (idleW1 - idleW0), Tw)
Tt = select(Ch, grazeT0 + rand() * (grazeT1 - grazeT0), Tt)
VState = K
VGreet = select(Greet, VGreet, max(0, VGreet - dt))
Live = Dist < range and not Pet and dt > 0 and not Greet
HasS = Idle or Graze or Watch
HasW = K < 0.5
StepOn = Live and Walk
VStep = select(StepOn, VStep - dt, VStep)
FireStep = StepOn and VStep <= 0
VStep = select(FireStep, VStep + stride * (0.9 + 0.2 * rand()), VStep)
On = Live and HasS
Ts = select(On, Ts - dt, Ts)
Th = select(On, Th - dt, Th)
Tw = select(On and HasW, Tw - dt, Tw)
Tt = select(On and Graze, Tt - dt, Tt)
FireW = On and HasW and Tw <= 0
FireT = On and Graze and Tt <= 0
FireH = On and Th <= 0
FireS = On and Ts <= 0
Due = select(FireW, 3, select(Graze, select(FireT, 6, select(FireH, 5, select(FireS, 1, 0))), select(FireS, 1, select(FireH, 5, 0))))
Tw = select(Due > 2.5 and Due < 3.5, idleW0 + rand() * (idleW1 - idleW0), Tw)
Tt = select(Due > 5.5, grazeT0 + rand() * (grazeT1 - grazeT0), Tt)
Th = select(Due > 4.5 and Due < 5.5, select(Idle, idleH0 + rand() * (idleH1 - idleH0), select(Graze, grazeH0 + rand() * (grazeH1 - grazeH0), watchH0 + rand() * (watchH1 - watchH0))), Th)
Ts = select(Due > 0.5 and Due < 1.5, select(Idle, idleS0 + rand() * (idleS1 - idleS0), select(Graze, grazeS0 + rand() * (grazeS1 - grazeS0), watchS0 + rand() * (watchS1 - watchS0))) * Snorty, Ts)
Due = select(Due > 2.5 and Due < 3.5 and Dist < 4, 2, Due)
Ev = select(Greet, 2, select(FireStep, 4, Due))
Play = Ev > 0.5 and T >= VoiceEndAt
Dur = select(Ev < 1.5, dSnort, select(Ev < 2.5, dNicker, select(Ev < 3.5, dWhinny, select(Ev < 4.5, dStep, select(Ev < 5.5, dShuffle, dTear)))))
VEnd = select(Play, T + Dur, VoiceEndAt)
# stepPonyBreath
BK = select(Dist < range, Cold, 0)
BOn = BK > 0.02
Per = select(Pet, perPet, select(Walk, perWalk, select(Graze and not Feed, perGraze, select(Watch, perWatch, perIdle))))
Snort = Ev > 0.5 and Ev < 1.5
Bt = select(BOn, Bt - dt, 0)
Due2 = BOn and not Snort and Bt <= 0
Bk = select(Due2, wrap(Bk * 9301 + 0.211, 0, 1), Bk)
Puff = select(BOn, select(Snort, snortK * BK, select(Due2, BK, 0)), 0)
Bt = select(BOn and Snort, Per * 0.8, select(Due2, Per * (0.85 + 0.3 * Bk), Bt))
"""


def constants(spec):
    every, br = spec["every"], spec["breath"]
    k = {"coldC": br["cold"], "warmC": br["warm"], "snowMin": br["snowMin"], "cooldown": spec["cooldown"],
         "greetRange": spec["greetRange"], "range": spec["range"], "stride": spec["stride"], "snortK": br["snort"],
         **{f"d{kind.capitalize()}": DURATION[kind] for kind in KINDS}}
    for state, keys in (("idle", ("snort", "shuffle", "whinny")), ("graze", ("tear", "shuffle", "snort")), ("watch", ("snort", "shuffle"))):
        for key in keys:
            letter = {"snort": "S", "shuffle": "H", "whinny": "W", "tear": "T"}[key]
            k[f"{state}{letter}0"], k[f"{state}{letter}1"] = every[state][key]
    for state in ("idle", "graze", "watch", "walk", "pet"):
        k["per" + state.capitalize()] = br["period"][state]
    if set(every["walk"]) or set(every.get("pet", {})):
        raise RuntimeError("PONY_VOICE.every has sounds while walking or petted: StepVoice schedules none (#2951)")
    return k


def seq_vars():
    return {SEQ_PREFIX + "V" + n: (B if boolean else R) for n, boolean in Seq.names(VOICE).items()}


def defaults(seed):
    """Start state (src/ponysound.js newPonyVoice): timers staggered, no state yet (the first state arms them)."""
    import random
    rnd = random.Random(seed * 131 + 2188)
    values = {name: (False if kind == B else 0.0) for name, kind in seq_vars().items()}
    values.update({SEQ_PREFIX + "VVState": -1.0, SEQ_PREFIX + "VVStep": rnd.random() * 0.56, SEQ_PREFIX + "VBt": rnd.random() * 3,
                   SEQ_PREFIX + "VBk": 0.37, "VoiceEnd": 0.0, "VoiceHeard": [0] * (len(KINDS) + 1), "BreathI": -1, "BreathPuffs": 0,
                   "BreathLast": -100.0, "BreathClock": 0.0, "VoiceQuiet": False})
    return values


class VSeq(Seq):
    """Seq with its own names under `MoV…` (the motion's names stay apart)."""

    def run(self, text):
        g = self.g
        for name in self.names(text):
            self.ext.setdefault(name, lambda n=name: g.get(SEQ_PREFIX + "V" + n))
        import ast
        for line in self.lines(text):
            name, expr = (s.strip() for s in line.split("=", 1))
            v = self.ev(ast.parse(expr, mode="eval").body)
            g.set(SEQ_PREFIX + "V" + name, float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v)
            self.ext[name] = lambda n=name: g.get(SEQ_PREFIX + "V" + n)
        return self


# The muzzle: PONY_VOICE.breath muzzle / snout in the web's Joint_Head frame (x left, y up, z nose) -> Unreal bone (X, Z, Y)
def _bone(v, scale=1.0):
    return "%.4f,%.4f,%.4f" % (v[0] * scale, v[2] * scale, v[1] * scale)


def component(bp, material):
    """The puffs' ring `Breath` (unborn, no collision, no shadow)."""
    sub, lib = u.get_engine_subsystem(u.SubobjectDataSubsystem), u.SubobjectDataBlueprintFunctionLibrary
    handles = sub.k2_gather_subobject_data_for_blueprint(bp)
    names = {str(lib.get_variable_name(sub.k2_find_subobject_data_from_handle(h))): h for h in handles}
    handle = names.get("Breath")
    if handle is None:
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(
            parent_handle=names.get("DefaultSceneRoot", handles[0]), new_class=u.InstancedStaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text("Breath")):
            raise RuntimeError(f"Could not add the pony's breath: {reason}")
    ism = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
    ism.set_editor_property("static_mesh", ASSETS.load_asset(PLANE))
    ism.set_editor_property("num_custom_data_floats", 8)
    ism.set_editor_property("cast_shadow", False)
    ism.set_collision_profile_name("NoCollision")
    ism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    ism.set_editor_property("can_character_step_up_on", u.CanBeCharacterBase.ECB_NO)
    ism.set_editor_property("can_ever_affect_navigation", False)
    ism.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
    ism.set_material(0, material)


def material(spec, puff):
    """M_LundenPonyBreath (BreathPuffs's motion and look in closed form; see the module doc)."""
    from river_fish import custom, expr, primitive
    import asset_reuse
    import river_material
    stamp = hashlib.sha256((SPEC + repr(sorted(puff.items()))).encode()).hexdigest()
    if ASSETS.does_asset_exist(MATERIAL) and ASSETS.get_metadata_tag(ASSETS.load_asset(MATERIAL), SPEC_TAG) == stamp:
        return ASSETS.load_asset(MATERIAL)
    mel, kinds = u.MaterialEditingLibrary, u.CustomMaterialOutputType
    m = asset_reuse.fresh_material(MATERIAL)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    m.set_editor_property("max_world_position_offset_displacement", 300.0)
    f = lambda v: "%.6f" % v  # noqa: E731
    drag, lift = puff["drag"], puff["buoyancy"] * 100.0
    clock = """float t = Now - Birth;
if (t < 0 || t >= Life) return %s;
float u = t / Life;
"""
    move = clock % "float3(0, 0, 0)" + f"""float e = 1 - exp(-{f(drag)} * t);
float3 p = float3(VX, VY, VZ) * e / {f(drag)};
p.z += {f(lift / drag)} * (t - e / {f(drag)});
float s = Size * ({f(puff['grow'][0])} + {f(puff['grow'][1] - puff['grow'][0])} * sqrt(u));
return p + ((UV.x - 0.5) * ResolvedView.ViewRight + (0.5 - UV.y) * ResolvedView.ViewUp) * s;"""
    alpha = clock % "0" + f"""float2 c = UV * 2 - 1;
float r2 = dot(c, c);
if (r2 > 1) return 0;
float lump = 0.8 + 0.2 * sin(c.x * 4.7 + Seed * 6.28) * sin(c.y * 3.9 - Seed * 4.1);
float k = saturate(u / {f(puff['fadeIn'])});
return saturate(Alpha * k * k * (3 - 2 * k) * pow(1 - u, 1.2) * exp(-r2 * 2.6) * (1 - r2) * lump);"""
    pins = {"UV": (expr(m, u.MaterialExpressionTextureCoordinate, -1200, -100, coordinate_index=0), ""),
            "Now": (primitive(m, "Now", 0, -1200, 0), "")}
    for i, name in enumerate(("VX", "VY", "VZ", "Birth", "Life", "Size", "Alpha", "Seed")):
        pins[name] = (expr(m, u.MaterialExpressionPerInstanceCustomData, -1200, 100 + 90 * i, data_index=i, const_default_value=0.0), "")
    way = custom(m, "Lunden pony breath's way", move, {k: pins[k] for k in ("UV", "Now", "VX", "VY", "VZ", "Birth", "Life", "Size")},
                 -600, 0, kinds.CMOT_FLOAT3)
    see = custom(m, "Lunden pony breath's opacity", alpha, {k: pins[k] for k in ("UV", "Now", "Birth", "Life", "Alpha", "Seed")},
                 -600, 300, kinds.CMOT_FLOAT1)
    colour = expr(m, u.MaterialExpressionConstant3Vector, -600, 500, constant=u.LinearColor(*puff["color"], 1.0))
    glow = expr(m, u.MaterialExpressionMultiply, -300, 600, const_b=PUFF_GLOW * river_material.display_gain())
    if not mel.connect_material_expressions(colour, "", glow, "A"):
        raise RuntimeError("Cannot wire the breath's glow")
    rough = expr(m, u.MaterialExpressionConstant, -600, 700, r=1.0)
    for node, prop in ((way, u.MaterialProperty.MP_WORLD_POSITION_OFFSET), (see, u.MaterialProperty.MP_OPACITY),
                       (colour, u.MaterialProperty.MP_BASE_COLOR), (glow, u.MaterialProperty.MP_EMISSIVE_COLOR),
                       (rough, u.MaterialProperty.MP_ROUGHNESS)):
        if not mel.connect_material_property(node, "", prop):
            raise RuntimeError(f"Cannot wire {prop} of {MATERIAL}")
    mel.recompile_material(m)
    ASSETS.set_metadata_tag(m, SPEC_TAG, stamp)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MATERIAL)
    return m


def _f(g, name, a, b):
    return g.op(name + "_DoubleDouble", A=a, B=b)


def functions(bp, me, spec, sky, sky_class, mode_is, gaits):
    """BreathPool, EmitPuff, Exhale, PlayVoice, BreathTick, StepVoice (called each tick after StepMotion)."""
    br, puff = spec["breath"], spec["puff"]
    ism = "InstancedStaticMeshComponent:"

    # BreathPool: the ring's instances, once
    g, _ = pp.function(bp, "BreathPool")
    g.branch(g.op("Less_IntInt", A=g.pure(ism + "GetInstanceCount", g.get("Breath")), B=PUFFS))
    g.run("PrimitiveComponent:SetCollisionEnabled", g.get("Breath"), NewType="NoCollision")
    g.count(1, PUFFS)
    g.run(ism + "AddInstance", g.get("Breath"), InstanceTransform=g.op(
        "MakeTransform", Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Bird")), Scale=g.op("MakeVector", X=TINY, Y=TINY, Z=TINY)),
        bWorldSpace=True)

    # EmitPuff(At, Vel, Size, Alpha): the next slot of the ring (BreathPuffs.emit at effort 1)
    g, p = pp.function(bp, "EmitPuff", [("At", V), ("Vel", V), ("Size", R), ("Alpha", R)])
    g.set("BreathI", g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.get("BreathI"), B=1), B=PUFFS))
    g.set("BreathPuffs", g.op("Add_IntInt", A=g.get("BreathPuffs"), B=1))
    g.run(ism + "UpdateInstanceTransform", g.get("Breath"), InstanceIndex=g.get("BreathI"), NewInstanceTransform=g.op(
        "MakeTransform", Location=p["At"], Scale=g.op("MakeVector", X=TINY, Y=TINY, Z=TINY)), bWorldSpace=True,
        bMarkRenderStateDirty=False, bTeleport=True)
    vel = g.node_of("KismetMathLibrary:BreakVector", InVec=p["Vel"])
    data = (pp.out(vel, "X"), pp.out(vel, "Y"), pp.out(vel, "Z"), g.get("BreathClock"), float(puff["life"][1]), p["Size"], p["Alpha"],
            g.op("RandomFloat"))
    for k, value in enumerate(data):
        g.run(ism + "SetCustomDataValue", g.get("Breath"), InstanceIndex=g.get("BreathI"), CustomDataIndex=k, CustomDataValue=value,
              bMarkRenderStateDirty=k == len(data) - 1)

    # Exhale(K): two nostrils, a short plume each (src/paddock.js voices)
    g, p = pp.function(bp, "Exhale", [("K", R)])
    g.run(me + "BreathPool")
    head = g.pure("SceneComponent:GetSocketTransform", target=g.get("Figure"), InSocketName=g.get("HeadBone"), TransformSpace="RTS_World")
    at = g.op("TransformLocation", T=head, Location=_bone(br["muzzle"], 100.0))
    way = g.op("Normal", A=g.op("TransformDirection", T=head, Direction=_bone(br["snout"])), Tolerance=0.0001)
    d = g.node_of("KismetMathLibrary:BreakVector", InVec=way)
    side = g.op("Normal", A=g.op("MakeVector", X=pp.out(d, "Y"), Y=_f(g, "Multiply", pp.out(d, "X"), -1.0), Z=0.0), Tolerance=0.0001)
    vel = g.op("Add_VectorVector", A=g.op("Multiply_VectorFloat", A=way, B=puff["speed"][1] * 100.0), B="0,0,%.4f" % (puff["rise"] * 100.0))
    alpha = g.op("FMin", A=1.0, B=_f(g, "Multiply", p["K"], br["alpha"]))
    g.set("BreathLast", g.get("BreathClock"))
    for e in (-1, 1):
        for j, z in enumerate(br["plume"]):
            spot = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=at, B=g.op("Multiply_VectorFloat", A=side, B=e * br["nostril"] * 100.0)),
                        B=g.op("Multiply_VectorFloat", A=way, B=j * br["gap"] * 100.0))
            g.run(me + "EmitPuff", At=spot, Vel=vel, Size=puff["size"][1] * 100.0 * br["size"] * z, Alpha=alpha)

    # PlayVoice(Ev): the sound due, at the muzzle, when this pony's last one has ended
    g, p = pp.function(bp, "PlayVoice", [("Ev", I)])
    g.branch(g.op("BooleanAND", A=g.get(SEQ_PREFIX + "VPlay"), B=g.op("Not_PreBool", A=g.get("VoiceQuiet"))))
    head = g.pure("SceneComponent:GetSocketTransform", target=g.get("Figure"), InSocketName=g.get("HeadBone"), TransformSpace="RTS_World")
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("VoiceSounds"), g.op("Subtract_IntInt", A=p["Ev"], B=1)),
          Location=g.op("TransformLocation", T=head, Location=_bone(br["muzzle"], 100.0)), VolumeMultiplier=1.0, PitchMultiplier=1.0)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("VoiceHeard"), Index=p["Ev"],
          Item=g.op("Add_IntInt", A=g.item(g.get("VoiceHeard"), p["Ev"]), B=1), bSizeToFit=True)

    # BreathTick(Delta): the ring's clock while a puff lives
    g, p = pp.function(bp, "BreathTick", [("Delta", R)])
    g.set("BreathClock", _f(g, "Add", g.get("BreathClock"), p["Delta"]))
    g.branch(_f(g, "Less", _f(g, "Subtract", g.get("BreathClock"), g.get("BreathLast")), puff["life"][1] + 0.2))
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", g.get("Breath"), DataIndex=0, Value=g.get("BreathClock"))

    g, p = pp.function(bp, "StepVoiceNow", [("Delta", R)])
    here = g.pure("Actor:K2_GetActorLocation", target=g.get("Bird"))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    g.set("VoiceDist", _f(g, "Divide", g.op("Vector_Distance2D", V1=here, V2=eye), 100.0))
    gait = lambda name: g.op("EqualEqual_IntInt", A=g.get("ActiveGait"), B=gaits.index(name))  # noqa: E731
    k_of = g.op("SelectFloat", A=4.0, B=g.op("SelectFloat", A=3.0, B=g.op("SelectFloat", A=1.0, B=g.op(
        "SelectFloat", A=2.0, B=0.0, bPickA=gait("graze")), bPickA=gait("walk")), bPickA=mode_is(g, "watch")),
        bPickA=_f(g, "Greater", g.get("PetT"), 0.0))
    ext = {"dt": lambda: g.op("FClamp", Value=p["Delta"], Min=0.0, Max=0.25), "T": lambda: g.pure("GameplayStatics:GetTimeSeconds"),
           "K": lambda: k_of, "Dist": lambda: g.get("VoiceDist"), "Temp": lambda: g.get("TempNow"),
           "Snowing": lambda: _f(g, "Greater", g.get("SnowFall"), 0.05), "VoiceEndAt": lambda: g.get("VoiceEnd"),
           # (pony_share.report_share's `feed`: at its hay box on the day)
           "Feed": lambda: g.op("BooleanAND", A=mode_is(g, "patrol"), B=g.op("GreaterEqual_IntInt", A=g.item(
               g.get("Feeds"), g.op("FFloor", A=g.get("Cursor"))), B=0))}
    VSeq(g, constants(spec), ext).run(VOICE)
    g.set("VoiceEnd", g.get(SEQ_PREFIX + "VVEnd"))
    g.run(me + "PlayVoice", Ev=g.op("Round", A=g.get(SEQ_PREFIX + "VEv")))
    g.branch(_f(g, "Greater", g.get(SEQ_PREFIX + "VPuff"), 0.0))
    g.run(me + "Exhale", K=g.get(SEQ_PREFIX + "VPuff"))

    # StepVoice(Delta)
    g, p = pp.function(bp, "StepVoice", [("Delta", R)])
    g.run(me + "BreathTick", Delta=p["Delta"])
    has_sky = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky"))), 400)
    s = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    g.set("TempNow", g.get("Temperature", sky, s))
    g.set("SnowFall", g.get("Snow", sky, s))
    g.run(me + "StepVoiceNow", Delta=p["Delta"])
    has_sky.run(me + "StepVoiceNow", Delta=p["Delta"])
