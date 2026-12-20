"""#2900: the stick vacuum's sounds from src/audio.js for BP_LundenMess (build_mess.py).

The attached MS_LundenVacuumRun synthesizes the sawtooth motor and the fixed band of suction noise. Slurp and Click
remain baked mono waves. All use the storage attenuation (inverse within 1.2 m; the web motor starts at 1.5 m)
and the project's Effects sound class and room send.
"""
import hashlib
import math
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/Mess/Audio"
SPEC_TAG = "Lunden.VacuumAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Slurp", "Click")
# A level already loaded in the editor can hold a previous generated source by reference.
MOTOR = FOLDER + "/MS_LundenVacuumRun_" + SPEC[:12]
STOP = "StopMotor"
START_HZ, RUN_HZ, STOP_HZ = 160.0, 580.0, 80.0
GAIN_ATTACK, PITCH_ATTACK, RELEASE, TAIL = 0.25, 0.35, 0.35, 0.4


def web_guard(repo):
    source = (repo / "src/audio.js").read_text(encoding="utf-8")
    motor = source[source.index("  vacuum(pos) {"):source.index("  vacuumSlurp(pos) {")]
    for rule in (
        f"g.gain.linearRampToValueAtTime(0.25, t + {GAIN_ATTACK});",
        f"g.gain.linearRampToValueAtTime(0, t1 + {RELEASE});",
        "whine.type = 'sawtooth';",
        f"whine.frequency.setValueAtTime({START_HZ:g}, t);",
        f"whine.frequency.exponentialRampToValueAtTime({RUN_HZ:g}, t + {PITCH_ATTACK});",
        "whine.frequency.setValueAtTime(whine.frequency.value, t1);",
        f"whine.frequency.exponentialRampToValueAtTime({STOP_HZ:g}, t1 + {RELEASE});",
        f"whine.stop(t1 + {TAIL});",
        "whineLp.frequency.value = 1800;", "wg.gain.value = 0.04;",
        "bp.frequency.value = 1100; bp.Q.value = 2.0;", "ng.gain.value = 0.14;",
    ):
        if rule not in motor:
            raise RuntimeError(f"src/audio.js changed the vacuum motor: {rule}")


def make_motor(effects, attenuation):
    from build_audio import BANDPASS, LOWPASS, MetaSound, OK, save

    ms = MetaSound(MOTOR.rsplit("/", 1)[1], True)
    # Each voice starts with the parameter at 0. Switching it to 1 triggers this voice's release once.
    release = ms.node("Trigger On Value Change", "Float", Value=ms.input(STOP, 0.0))
    released = ms.out(release, "Trigger")

    def envelope(attack):
        node = ms.node("ADSR Envelope", "Audio", "ADSR Envelope", **{
            "Trigger Attack": ms.on_play, "Trigger Release": released,
            "Attack Time": attack, "Decay Time": 0.0, "Sustain Level": 1.0, "Release Time": RELEASE,
            "Attack Curve": 1.0, "Release Curve": 1.0,
        })
        return ms.out(node, "Out Envelope")

    # Linear envelopes in log-frequency give exponential sweeps in Hz. Both pitch envelopes release from their
    # current level, so a stop during the 350 ms spin-up continues from the frequency already being played.
    start = ms.gain(envelope(0.0), math.log2(START_HZ / STOP_HZ))
    rise = ms.gain(envelope(PITCH_ATTACK), math.log2(RUN_HZ / START_HZ))
    log_hz = ms.out(ms.node("ConversionAudioToFloat", In=ms.mix(start, rise)), "Out")
    hz = ms.f("Multiply", STOP_HZ, ms.f("Power", 2.0, log_hz))
    saw = ms.out(ms.node("Saw", "Audio", Frequency=hz), "Audio")
    whine = ms.gain(ms.biquad(saw, LOWPASS, 1800.0, ms.q_to_bandwidth(0.7071)), 0.04)
    air = ms.gain(ms.biquad(ms.noise(), BANDPASS, 1100.0, ms.q_to_bandwidth(2.0)), 0.14)
    body = ms.gain(ms.mix(whine, air), 0.25)
    # Audio-rate gain keeps the start and end quiet without using an AudioComponent fade.
    gain = envelope(GAIN_ATTACK)
    mixed = ms.node("Multiply", "Audio", PrimaryOperand=body, AdditionalOperands=gain)
    ms.finish(ms.out(mixed, "Out"))
    done = ms.node("Trigger Delay", In=released, **{"Delay Time": TAIL})
    if ms.b.connect_nodes(ms.out(done, "Out"), ms.on_finished) != OK:
        raise RuntimeError(f"{MOTOR}: could not finish the stopped voice")

    motor = ms.save(MOTOR, effects)
    motor.set_editor_property("attenuation_settings", attenuation)
    save(motor)
    return motor


def bake(effect):
    if effect == "Slurp":
        m = Mix(0.12, 2901)
        m.tone(0, 0.09, 480, 1200, 0.15)
        m.noise(0, 0.07, "bandpass", 1600, 3, 0.25)
        return [v * 0.6 for v in m.out]
    if effect == "Click":
        m = Mix(0.04, 2902)
        m.noise(0, 0.02, "highpass", 3000, gain=0.4)
        m.tone(0, 0.03, 2400, 1800, 0.08)
        return [v * 0.6 for v in m.out]
    raise ValueError(effect)


def build(project):
    """The motor MetaSound and the two SoundWave one-shots."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenVacuumAudio"
    staging.mkdir(parents=True, exist_ok=True)
    motor = assets.load_asset(MOTOR) if assets.does_asset_exist(MOTOR) else None
    built = {"Run": motor or make_motor(effects, attenuation)}
    for effect in EFFECTS:
        name = "SW_LundenVacuum" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = staging / (name + ".wav")
            write(wav, bake(effect))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        built[effect] = sound
    return built
