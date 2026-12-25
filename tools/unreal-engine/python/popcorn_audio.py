"""#2352: the popcorn cart's sounds from src/audio.js (sfx.click, crackle, pling, pourFries), baked into mono waves for
BP_LundenPopcorn (build_popcorn.py) with lift_audio.py's primitives, each with the web's out() gain. The pops are one
crackle cluster with a fixed seed (the web draws a new one each time; BP_LundenPopcorn varies its pitch). *Deviation*:
the pling's sines start as lift_audio.py's tones do.
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, bake as lift_bake, write

FOLDER = "/Game/Lunden/Generated/Clubhouse/PopcornAudio"
SPEC_TAG = "Lunden.PopcornAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Click", "Crackle", "Pour", "Pling")


def bake(effect):
    if effect == "Click":
        return lift_bake("Click")
    if effect == "Crackle":  # out 0.9: a few pops within 0.12 s
        m = Mix(0.16, 1567)
        for _ in range(3):
            m.noise(m.rng.uniform(0, 0.12), m.rng.uniform(0.006, 0.018), "highpass", m.rng.uniform(1500, 4000), 1.0,
                    m.rng.uniform(0.25, 0.6), 0.001)
        return [v * 0.9 for v in m.out]
    if effect == "Pour":  # sfx.pourFries, out 0.8
        m = Mix(0.82, 301)
        m.noise(0, 0.7, "bandpass", 3200, 0.6, 0.08, 0.05)
        for _ in range(26):
            m.noise(m.rng.uniform(0.15, 0.75), 0.02, "bandpass", m.rng.uniform(1400, 3200), 2.0,
                    m.rng.uniform(0.08, 0.2), 0.001)
        return [v * 0.8 for v in m.out]
    if effect == "Pling":  # sfx.pling at pitch 1.5, out 0.8
        m = Mix(0.55, 15)
        for i, k in enumerate((1, 1.26, 1.5, 2)):
            m.tone(i * 0.05, 0.35, 880 * 1.5 * k, None, 0.06)
        return [v * 0.8 for v in m.out]
    raise ValueError(effect)


def build(project):
    """{effect: SoundWave}: imported as toaster_audio.py does (Effects class, the storage attenuation)."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    assets = u.EditorAssetLibrary
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    if not effects or not attenuation:
        raise RuntimeError("Missing the Effects sound class (build_audio.py)")
    staging = project / "Saved" / "LundenPopcornAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in EFFECTS:
        name = "SW_LundenPopcorn" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = staging / (name + ".wav")
            write(wav, bake(effect))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds[effect] = sound
    return sounds
