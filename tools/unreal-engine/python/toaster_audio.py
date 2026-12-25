"""#2341: the toaster's sounds from src/audio.js (sfx.toasterDown, toasterHum, toasterPop, click), baked into mono waves for
BP_LundenToaster (build_toaster.py) with lift_audio.py's primitives, each with the web's out() gain. The hum is a 2 s loop
with the timer's four ticks (the web ticks every 0.5 s until stop()). The triangle tones are baked as sines (*deviation*).
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, bake as lift_bake, biquad, write

FOLDER = "/Game/Lunden/Generated/Kitchen/ToasterAudio"
SPEC_TAG = "Lunden.ToasterAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Down", "Hum", "Pop", "Click")


def bake(effect):
    if effect == "Click":  # sfx.click (the plug in and out)
        return lift_bake("Click")
    if effect == "Down":  # out 0.8: the lever's clack and the latch 0.07 s later
        m = Mix(0.16, 401)
        m.noise(0, 0.06, "bandpass", 1800, 1.5, 0.25)
        m.tone(0, 0.08, 700, 300, 0.08)
        m.noise(0.07, 0.03, "highpass", 2500, 1.0, 0.35)
        m.tone(0.07, 0.05, 1900, 1500, 0.35 * 0.25)
        return [v * 0.8 for v in m.out]
    if effect == "Hum":  # out 0.5: the element's hum (band-passed noise at 180 Hz) and the timer's tick
        m = Mix(2.0, 402)
        m.out = biquad([0.05 * m.rng.uniform(-1, 1) for _ in m.out], "bandpass", 180, 3.0)
        for k in range(4):
            m.noise(0.25 + 0.5 * k, 0.012, "highpass", 4000, 1.0, 0.07, 0.001)
        return [v * 0.5 for v in m.out]
    if effect == "Pop":  # out 0.9: the spring and the "pling"
        m = Mix(0.7, 404)
        m.noise(0, 0.05, "bandpass", 1200, 1.0, 0.35, 0.002)
        m.tone(0, 0.12, 260, 520, 0.12)
        m.tone(0.08, 0.6, 1760, None, 0.06)
        m.tone(0.08, 0.5, 2640, None, 0.025)
        return [v * 0.9 for v in m.out]
    raise ValueError(effect)


def build(project):
    """{effect: SoundWave}: imported as coffee_audio.py does (Effects class, the storage attenuation)."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    assets = u.EditorAssetLibrary
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    if not effects or not attenuation:
        raise RuntimeError("Missing the Effects sound class (build_audio.py)")
    staging = project / "Saved" / "LundenToasterAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in EFFECTS:
        name = "SW_LundenToaster" + effect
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
            sound.set_editor_property("looping", effect == "Hum")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds[effect] = sound
    return sounds
