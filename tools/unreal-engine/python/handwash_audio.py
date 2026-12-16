"""#2908: the hand washing's sounds from src/audio.js, baked into mono waves for BPC_LundenHandWash (build_handwash.py).

sfx.handwash(pos, HANDWASH.wash) at out(pos, 0.9): wet, splashy band-pass swishes every 0.16-0.24 s, sometimes a short
high-pass splash on top. sfx.towelRub(pos, HANDWASH.dry) at out(pos, 0.8): soft band-pass cloth rubs every 0.22-0.28 s.
The web draws fresh random swishes each time; the game plays one fixed draw (seeded), so only their statistics match.
Not baked: the master gain, the room send and the panner, which the project's Effects class and the storage
attenuation (as the coffee's sounds) do. TRANSCRIBED holds the SHA-256 of the two web bodies; `web_drift` fails when
src/audio.js differs, so a changed web sound is noticed.
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/HandWash/Audio"
SPEC_TAG = "Lunden.HandWashAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
TRANSCRIBED = {
    "handwash": "  handwash(pos, dur = 2) {\n    if (!ready()) return;\n    const t = ctx.currentTime, d = out(pos, 0.9);\n"
                "    for (let s = 0; s < dur - 0.1; s += 0.16 + Math.random() * 0.08) {\n"
                "      noise(t + s, 0.14, d, { type: 'bandpass', freq: 1700 + Math.random() * 1600, q: 1.2, gain: 0.16 + Math.random() * 0.08, attack: 0.02 });\n"
                "      if (Math.random() < 0.35) noise(t + s + 0.05, 0.05, d, { type: 'highpass', freq: 4200, gain: 0.08 }); // a splash\n",
    "towelRub": "  towelRub(pos, dur = 1.5) {\n    if (!ready()) return;\n    const t = ctx.currentTime, d = out(pos, 0.8);\n"
                "    for (let s = 0; s < dur - 0.1; s += 0.22 + Math.random() * 0.06) noise(t + s, 0.2, d, { type: 'bandpass', freq: 700 + Math.random() * 300, q: 0.8, gain: 0.14, attack: 0.06 });\n",
}
EFFECTS = ("Wash", "Rub")


def web_drift(repo):
    audio = (Path(repo) / "src/audio.js").read_text(encoding="utf-8")
    missing = [k for k, body in TRANSCRIBED.items() if body not in audio]
    if missing:
        raise RuntimeError("The web's hand washing sounds changed (src/audio.js " + ", ".join(missing) + "); update handwash_audio.py")


def bake(effect, seconds):
    """The float samples (-1..1) of one effect lasting `seconds` (the job's time), out()'s gain included."""
    m = Mix(seconds + 0.3, 2908 if effect == "Wash" else 2909)
    s = 0.0
    if effect == "Wash":
        while s < seconds - 0.1:
            m.noise(s, 0.14, "bandpass", 1700 + m.rng.random() * 1600, 1.2, 0.16 + m.rng.random() * 0.08, 0.02)
            if m.rng.random() < 0.35:
                m.noise(s + 0.05, 0.05, "highpass", 4200, 1.0, 0.08, 0.005)
            s += 0.16 + m.rng.random() * 0.08
        return [v * 0.9 for v in m.out]
    if effect == "Rub":
        while s < seconds - 0.1:
            m.noise(s, 0.2, "bandpass", 700 + m.rng.random() * 300, 0.8, 0.14, 0.06)
            s += 0.22 + m.rng.random() * 0.06
        return [v * 0.8 for v in m.out]
    raise ValueError(effect)


def build(project, seconds):
    """The waves as SoundWave assets (Effects class, storage attenuation); `seconds` = {effect: duration}.
    Returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    web_drift(Path(project).resolve().parents[1])
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = Path(project) / "Saved" / "LundenHandWashAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in EFFECTS:
        spec = hashlib.sha256((SPEC + repr(float(seconds[effect]))).encode()).hexdigest()
        name = "SW_LundenHandWash" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(effect, seconds[effect]))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds[effect] = sound
    return sounds
