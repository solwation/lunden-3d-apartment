"""#3232: the jetpack's sounds from src/audio.js, baked into mono waves for BP_LundenJetpack (build_jetpack.py).

- SW_LundenJetpackRoar  sfx.jetRoar() on your own back (out(null, 1)): the 2 s noise buffer, looped, through the low-pass
                        (Q 1 dB) at 0.32 and the 2400 Hz band-pass (Q 0.7) at 0.07, and the 48 Hz sawtooth rumble at 0.05
                        (2 s: 96 whole cycles, a seamless loop). Baked at full thrust (set(1): the low-pass at 500 + 900 =
                        1400 Hz); the pack sets the volume to k each frame (set(k) scales all three gains by k). Not baked:
                        the low-pass sliding down to 500 Hz as k falls (heard only while it fades out).
- SW_LundenJetpackWarn  sfx.jetWarn() (out(null, 0.5)): two 2100 Hz square beeps of 0.08 s at 0.04, 0.12 s apart; Jetpack.lift
                        plays it every 0.5 s while it thrusts above the warn heat.
- SW_LundenJetpackHiss  sfx.hiss(null, 1.6) (Jetpack.lift when it cuts out at heat 1): cat_audio's hiss with the growl at
                        pitch 1.6 (the web's pitch moves only the growl).
All three play in 2D (the web's pos null is right at the listener). Not baked: the master gain and the room send, which the
project's Effects class does in Unreal. WEB_HASH guards the transcription (check_web).
"""
import hashlib
from pathlib import Path
import random
import re

from car_audio import square
from cat_audio import triangle
from lift_audio import SAMPLE_RATE, Mix, biquad, saw_table, write

FOLDER = "/Game/Lunden/Generated/Jetpack/Audio"
SPEC_TAG = "Lunden.JetpackAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Roar", "Warn", "Hiss", "PeerJet")  # (PeerJet: another player's, audio.js playAt 'jet')
LOOPS = ("Roar",)
RUMBLE_HZ = 48.0
WARN_EVERY = 0.5      # s: Jetpack.lift's warnT
ROAR_OFF_K = 0.02     # Jetpack.update: the roar stops once k falls under this (and it does not thrust)
ROAR_FADE = 0.24      # s: stop()'s setTargetAtTime(0, 0.08) to about 5 % (3 time constants)
HISS_PITCH = 1.6


def bodies(audio_js):
    """The web's jetRoar ... jetWarn text (both methods), normalised."""
    text = audio_js.replace("\r\n", "\n")
    m = re.search(r"\n  jetRoar\(pos = null\) \{.*?\n  fridgeBeep\(", text, re.S)
    if not m:
        raise RuntimeError("src/audio.js has no jetRoar/jetWarn block")
    return m.group(0)


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Roar":  # the 2 s noise buffer, looped: the third pass of each filter is periodic
        n = 2 * SAMPLE_RATE
        rng = random.Random(3232)
        white = [rng.uniform(-1, 1) for _ in range(n)]
        low = biquad(white * 3, "lowpass", 500 + 900, 1.0)[2 * n:]
        band = biquad(white * 3, "bandpass", 2400, 0.7)[2 * n:]
        saw = saw_table(size=round(SAMPLE_RATE / RUMBLE_HZ), hz=RUMBLE_HZ)
        return [0.32 * a + 0.07 * b + 0.05 * saw[i % len(saw)] for i, (a, b) in enumerate(zip(low, band))]
    if effect == "Warn":
        m = Mix(0.12 + 0.08 + 0.02, 3233)
        for i in (0, 1):
            square(m, i * 0.12, 0.08, 2100, 0.04)
        return [v * 0.5 for v in m.out]
    if effect == "Hiss":
        m = Mix(1.05, 3234)
        m.noise(0, 0.9, "highpass", 2800, 1.0, 0.35, attack=0.04)
        m.noise(0, 0.7, "bandpass", 5200, 2.0, 0.2, attack=0.03)
        triangle(m, 0.55, 0.45, 210 * HISS_PITCH, 160 * HISS_PITCH, 0.08, wave="sawtooth")
        return m.out
    if effect == "PeerJet":
        m = Mix(0.55, 3235)
        m.noise(0, 0.5, "lowpass", 1100, 1.0, 0.3, attack=0.04)
        m.noise(0, 0.4, "bandpass", 2400, 0.7, 0.05, attack=0.04)
        return m.out
    raise ValueError(effect)


def build(project):
    """The waves as SoundWave assets (Effects class, 2D); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS

    check_web(project)
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    staging = project / "Saved" / "LundenJetpackAudio"
    staging.mkdir(parents=True, exist_ok=True)
    built = {}
    for effect in EFFECTS:
        name = "SW_LundenJetpack" + effect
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
            sound.set_editor_property("looping", effect in LOOPS)
            sound.set_editor_property("sound_class_object", effects)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        built[effect] = sound
    return built


WEB_HASH = "c0e98d0a"  # the first hex digits of bodies(src/audio.js)'s SHA-256 at transcription


def check_web(project):
    """Refuse to bake when src/audio.js's jetRoar / jetWarn changed since the transcription."""
    text = (Path(project).parents[1] / "src/audio.js").read_text(encoding="utf-8")
    digest = hashlib.sha256(bodies(text).encode()).hexdigest()
    for line in ("noise(t, 0.5, d, { type: 'lowpass', freq: 1100, gain: 0.3, attack: 0.04 });",
                 "noise(t, 0.4, d, { type: 'bandpass', freq: 2400, q: 0.7, gain: 0.05, attack: 0.04 });"):
        if line not in text:
            raise RuntimeError("src/audio.js playAt 'jet' changed: update jetpack_audio.py")
    if not digest.startswith(WEB_HASH):
        raise RuntimeError(f"src/audio.js jetRoar/jetWarn changed ({digest[:8]}): update jetpack_audio.py")
