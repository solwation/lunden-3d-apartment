"""#2995: the kiss's sound and hearts (src/audio.js sfx.kiss, src/pingping.js Hearts at KISS.hearts / KISS.scale), for
BPC_LundenSharedRoom (shared_social.py); built by build_network_shared.py into /Game/Lunden/Network/Shared:

  SW_LundenKiss          sfx.kiss baked at 48 kHz: a closed-lip hum (sine KISS.humHz -> 0.8 x over KISS.hum s at humGain
                         and its octave at overtoneGain), then at KISS.hum the smack (band-passed noise at smackHz, Q
                         smackQ, smackDuration s, attack smackAttack) and the pop (sine popHz[0] -> popHz[1] over popDuration
                         s), times out(pos, soundGain). The room plays it at the pair's mouths KISS.hum s before contact.
  ATT_LundenKiss         out()'s panner: inverse distance within 1.2 m (as ATT_LundenStorage, kept beside the kiss so the
                         versioned room never needs a generated asset).
  M_LundenKissHeart      the ponies' pink heart (paddock_ponies.heart_material), versioned here.
  BP_LundenKissHearts    an actor with KISS.hearts heart planes: Burst(At) is src/pingping.js Hearts.burst at KISS.scale
                         (paddock_ponies.burst), its tick StepHearts moves, turns to the camera and fades them
                         (paddock_ponies.step_hearts, on components). The room spawns one when it first needs it.
Not baked: the master gain and the occlusion (BFL_LundenAudio.PlayRoomSound plays it with the web's wall losses).
"""
import hashlib
import math
from pathlib import Path

import unreal as u

import lift_audio
import paddock_ponies
import player_parts as pp

FOLDER = "/Game/Lunden/Network/Shared"
SOUND = FOLDER + "/SW_LundenKiss"
ATTENUATION = FOLDER + "/ATT_LundenKiss"
HEART = FOLDER + "/M_LundenKissHeart"
HEARTS = FOLDER + "/BP_LundenKissHearts"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
TAG = "Lunden.KissEffects"
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
ME = pp.class_path(HEARTS) + ":"
GOLDEN = 2.39996  # src/pingping.js burst: heart i starts i x this many rad round the point


def spec(kiss):
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n") + repr(sorted(kiss.items())).encode()
                          + Path(paddock_ponies.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def samples(kiss):
    """sfx.kiss into one mono buffer (lift_audio.Mix: Web Audio's sine with exponential glide and release, biquad noise)."""
    s = kiss["sound"]
    hum = float(kiss["hum"])
    m = lift_audio.Mix(hum + max(s["smackDuration"], s["popDuration"]) + 0.06, 2995)
    m.tone(0.0, hum, s["humHz"], s["humHz"] * 0.8, s["humGain"])
    m.tone(0.0, hum, s["humHz"] * 2, s["humHz"] * 1.6, s["overtoneGain"])
    m.noise(hum, s["smackDuration"], "bandpass", s["smackHz"], s["smackQ"], s["smackGain"], attack=s["smackAttack"])
    m.tone(hum, s["popDuration"], s["popHz"][0], s["popHz"][1], s["popGain"])
    return [v * s["soundGain"] for v in m.out]


def _save(asset, stamp):
    ASSETS.set_metadata_tag(asset, TAG, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def build_sound(kiss, stamp, project):
    tools = u.AssetToolsHelpers.get_asset_tools()
    att = ASSETS.load_asset(ATTENUATION) if ASSETS.does_asset_exist(ATTENUATION) else None
    if not att:
        att = tools.create_asset(ATTENUATION.rsplit("/", 1)[1], FOLDER, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
    settings.set_editor_property("attenuation_shape_extents", u.Vector(120, 0, 0))  # out(pos)'s refDistance 1.2 m
    settings.set_editor_property("falloff_distance", 5000.0)
    att.set_editor_property("attenuation", settings)
    _save(att, stamp)
    staging = project / "Saved" / "LundenKissAudio"
    staging.mkdir(parents=True, exist_ok=True)
    wav = staging / "SW_LundenKiss.wav"
    lift_audio.write(wav, samples(kiss))
    task = u.AssetImportTask()
    for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": SOUND.rsplit("/", 1)[1],
                 "automated": True, "replace_existing": True, "save": False}.items():
        task.set_editor_property(k, v)
    tools.import_asset_tasks([task])
    sound = ASSETS.load_asset(SOUND)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError("Could not import " + str(wav))
    sound.set_editor_property("sound_class_object", ASSETS.load_asset(EFFECTS))
    sound.set_editor_property("attenuation_settings", att)
    _save(sound, stamp)
    return sound


def build_heart_material():
    """The ponies' heart material under this folder (paddock_ponies.heart_material writes HEART in GENERATED)."""
    saved = paddock_ponies.HEART, paddock_ponies.GENERATED
    paddock_ponies.HEART, paddock_ponies.GENERATED = HEART, FOLDER
    try:
        return paddock_ponies.heart_material()
    finally:
        paddock_ponies.HEART, paddock_ponies.GENERATED = saved


def step_hearts(bp):
    """StepHearts: paddock_ponies.step_hearts on the actor's own heart planes (scene components, not actors)."""
    op = lambda g, name, **a: g.op(name, **a)  # noqa: E731
    now = lambda g: g.pure("GameplayStatics:GetTimeSeconds")  # noqa: E731
    g, _ = pp.function(bp, "StepHearts")
    g.branch(g.get("HeartsLive"))
    g.set("HeartNow", now(g))
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    heart, index, done = g.loop(g.get("Hearts"))
    born = op(g, "Add_DoubleDouble", A=g.get("HeartStart"), B=g.item(g.get("HeartDelay"), index))
    g.set("HeartT", op(g, "Subtract_DoubleDouble", A=g.get("HeartNow"), B=born))
    t = g.get("HeartT")
    k = op(g, "Divide_DoubleDouble", A=t, B=g.get("HeartLife"))
    alive = op(g, "InRange_FloatFloat", Value=t, Min=0.0, Max=g.get("HeartLife"), InclusiveMin=True, InclusiveMax=False)
    rise = op(g, "MultiplyByPi", Value=op(g, "FMin", A=op(g, "Multiply_DoubleDouble", A=k, B=1.4), B=1.0))
    fade = op(g, "Multiply_DoubleDouble", A=op(g, "Sin", A=rise), B=op(g, "Lerp", A=1.0, B=0.6, Alpha=k))
    g.set("HeartWobble", op(g, "Multiply_DoubleDouble", A=op(g, "Sin", A=op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=5.0),
                                                                                B=g.item(g.get("HeartPhase"), index))), B=2.0))
    at = op(g, "Add_VectorVector", A=op(g, "Add_VectorVector", A=g.item(g.get("HeartFrom"), index),
                                        B=op(g, "Multiply_VectorFloat", A=g.item(g.get("HeartVel"), index), B=g.get("HeartT"))),
            B=op(g, "MakeVector", X=g.get("HeartWobble"), Y=0.0, Z=0.0))
    g.run("SceneComponent:SetHiddenInGame", target=heart, NewHidden=op(g, "Not_PreBool", A=alive), bPropagateToChildren=False)
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", target=heart, NewLocation=at,
          NewRotation=op(g, "MakeRotFromZ", Z=op(g, "Subtract_VectorVector", A=eye, B=at)), bSweep=False, bTeleport=True)
    g.set("HeartFade", fade)
    size = op(g, "FMax", A=op(g, "Multiply_DoubleDouble", A=op(g, "FMax", A=g.get("HeartFade"), B=0.0),
                              B=op(g, "Multiply_DoubleDouble", A=g.get("HeartCm"), B=0.01)), B=0.001)
    g.run("SceneComponent:SetWorldScale3D", target=heart, NewScale=op(g, "MakeVector", X=size, Y=size, Z=size))
    d = g.fork(done, 700)
    span = op(d, "Add_DoubleDouble", A=d.get("HeartLife"), B=op(d, "Multiply_DoubleDouble", A=d.get("HeartStagger"),
              B=op(d, "Conv_IntToDouble", InInt=d.pure("KismetArrayLibrary:Array_Length", TargetArray=d.get("Hearts")))))
    d.set("HeartsLive", op(d, "Less_DoubleDouble", A=op(d, "Subtract_DoubleDouble", A=d.get("HeartNow"), B=d.get("HeartStart")),
                           B=op(d, "Add_DoubleDouble", A=span, B=0.1)))


def build_hearts(kiss, material, stamp):
    """BP_LundenKissHearts: KISS.hearts planes, Burst(At), and its tick's StepHearts."""
    count = int(kiss["hearts"])
    if ASSETS.does_asset_exist(HEARTS):
        ASSETS.delete_asset(HEARTS)
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", u.Actor)
    bp = u.AssetToolsHelpers.get_asset_tools().create_asset(HEARTS.rsplit("/", 1)[1], FOLDER, u.Blueprint, factory)
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    lib = u.SubobjectDataBlueprintFunctionLibrary
    root = sub.k2_gather_subobject_data_for_blueprint(bp)[0]
    plane = ASSETS.load_asset(paddock_ponies.PLANE)
    for i in range(count):
        handle, reason = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=root, new_class=u.StaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle) or not sub.rename_subobject(handle, u.Text(f"Heart{i}")):
            raise RuntimeError(f"Could not add Heart{i}: {reason}")
        c = lib.get_object(sub.k2_find_subobject_data_from_handle(handle))
        c.set_editor_property("static_mesh", plane)
        c.set_editor_property("override_materials", [material])
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_editor_property("cast_shadow", False)
        c.set_editor_property("hidden_in_game", True)
        c.set_editor_property("relative_scale3d", u.Vector(.001, .001, .001))
    V, R, B = pp.VEC, pp.REAL, pp.BOOL
    scene = pp.BP.get_object_reference_type(u.SceneComponent.static_class())
    pp.variables(bp, {"Hearts": pp.array(scene), "HeartDir": pp.array(V), "HeartFrom": pp.array(V), "HeartVel": pp.array(V),
                      "HeartStart": R, "HeartLife": R, "HeartStagger": R, "HeartCm": R, "HeartScale": R, "HeartsLive": B,
                      "HeartNow": R, "HeartDelay": pp.array(R), "HeartPhase": pp.array(R), "HeartFade": R, "HeartT": R,
                      "HeartWobble": R, "HeartOut": R, "HeartDrift": R})
    BP.compile_blueprint(bp)
    paddock_ponies.burst(bp)
    step_hearts(bp)
    # BeginPlay: the planes into Hearts; Tick: StepHearts
    g, _ = pp.function(bp, "CollectHearts")
    found = g.pure("Actor:K2_GetComponentsByClass", ComponentClass="/Script/Engine.StaticMeshComponent")
    item, _, _ = g.loop(found)
    typed = g.cast(item, ["CastToSceneComponent"], u.SceneComponent.static_class())
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Hearts"), NewItem=typed)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.run(ME + "CollectHearts")
    pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 300)
    graph.run(ME + "StepHearts")
    pp.compiled(bp)
    d = u.get_default_object(bp.generated_class())
    # src/pingping.js burst: heart i at angle i x 2.39996 round the point, 0.03 s after the one before
    d.set_editor_property("HeartDir", [u.Vector(math.cos(i * GOLDEN), math.sin(i * GOLDEN), 0.0) for i in range(count)])
    d.set_editor_property("HeartFrom", [u.Vector() for _ in range(count)])
    d.set_editor_property("HeartVel", [u.Vector() for _ in range(count)])
    d.set_editor_property("HeartDelay", [i * float(kiss["heartStagger"]) for i in range(count)])
    d.set_editor_property("HeartPhase", [float(i) for i in range(count)])
    for name, value in (("HeartLife", float(kiss["heartLife"])), ("HeartStagger", float(kiss["heartStagger"])),
                        ("HeartCm", float(kiss["heartCm"])), ("HeartScale", float(kiss["scale"])), ("HeartsLive", False)):
        d.set_editor_property(name, value)
    tick_settings = d.get_editor_property("primary_actor_tick")
    tick_settings.set_editor_property("start_with_tick_enabled", True)
    d.set_editor_property("primary_actor_tick", tick_settings)
    _save(bp, stamp)
    return bp


def build(kiss, project, check=False):
    """The kiss's sound and hearts; returns (SoundWave, hearts class path). Unchanged inputs (Lunden.KissEffects) save nothing."""
    stamp = spec(kiss)
    paths = (SOUND, ATTENUATION, HEART, HEARTS)
    current = all(ASSETS.does_asset_exist(p) and ASSETS.get_metadata_tag(ASSETS.load_asset(p), TAG) == stamp for p in paths)
    if check and not current:
        raise RuntimeError("The kiss's sound and hearts need rebuilding (build_network_shared.py)")
    if not current:
        sound = build_sound(kiss, stamp, project)
        material = build_heart_material()
        _save(material, stamp)
        build_hearts(kiss, material, stamp)
    return ASSETS.load_asset(SOUND), pp.class_path(HEARTS)
