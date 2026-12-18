"""#2900: the stick vacuum's sounds from src/audio.js, baked into mono waves for BP_LundenMess (build_mess.py).

- SW_LundenVacuumRun    sfx.vacuum while it runs (src/vacuum.js use): a 580 Hz sawtooth whine low-passed at 1800 Hz at 0.04
                        and band-passed noise (1100 Hz, Q 2) at 0.14, through the vacuum's gain 0.25. Looping: one second
                        (whole whine cycles), the tail blended into the head. The web sweeps the whine up from 160 Hz over
                        0.35 s at the start and down to 80 Hz at the stop; Unreal fades the steady wave in over 0.25 s and
                        out over 0.35 s (deviation: no pitch sweep).
- SW_LundenVacuumSlurp  sfx.vacuumSlurp when it sucks something up: a 480 → 1200 Hz sine of 0.09 s at 0.15 and band-passed
                        noise (1600 Hz, Q 3, 0.07 s) at 0.25, through out(pos, 0.6).
- SW_LundenVacuumClick  sfx.click when it is switched on or off, at out 0.6 (as hob_audio.py's).

All carry the storage attenuation (inverse within 1.2 m; the web's vacuum panner starts at 1.5 m). Not baked: the master
gain and the room send, which the project's Effects class does in Unreal.
"""
import hashlib
from pathlib import Path
import random

from lift_audio import SAMPLE_RATE, Mix, biquad, write

FOLDER = "/Game/Lunden/Generated/Mess/Audio"
SPEC_TAG = "Lunden.VacuumAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Run", "Slurp", "Click")
FADE_IN, FADE_OUT = 0.25, 0.35  # s: the web's gain ramps


def run():
    n, fade = SAMPLE_RATE, SAMPLE_RATE // 5
    total = n + fade
    saw = [2 * ((580 * i / SAMPLE_RATE) % 1.0) - 1 for i in range(total)]
    whine = biquad(saw, "lowpass", 1800, 0.7071)
    rng = random.Random(2900)
    band = biquad([rng.uniform(-1, 1) for _ in range(total)], "bandpass", 1100, 2.0)
    raw = [(whine[i] * 0.04 + band[i] * 0.14) * 0.25 for i in range(total)]
    out = raw[:n]
    for i in range(fade):
        k = i / fade
        out[i] = raw[i] * k + raw[n + i] * (1 - k)
    return out


def bake(effect):
    if effect == "Run":
        return run()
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
    """The waves as SoundWave assets (Effects class, storage attenuation); returns {effect: SoundWave}."""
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
    built = {}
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
            sound.set_editor_property("looping", effect == "Run")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        built[effect] = sound
    return built
