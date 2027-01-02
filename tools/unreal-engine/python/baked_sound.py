"""#3581: SoundWaves from samples made in Python (lift_audio.Mix), for new features instead of one more copy of this loop.

    takes = {"SW_Name": [floats at lift_audio.SAMPLE_RATE], ...}
    sounds = baked_sound.place(project, folder, takes, spec)   # the SoundWaves in the order of `takes`

Each goes into the Effects class with the storage attenuation (web audio's out() panner) and is imported again only when
`spec` (a hash of what made it) has changed.
"""
import unreal as u

from lift_audio import write

SPEC_TAG = "Lunden.BakedSoundSpec"


def place(project, folder, takes, spec):
    import storage_audio
    from tap_audio import EFFECTS
    assets, tools = u.EditorAssetLibrary, u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects, attenuation = assets.load_asset(EFFECTS), assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    if not effects or not attenuation:
        raise RuntimeError("Build the audio (build_audio.py) first: the sound class or the attenuation is missing")
    staging = project / "Saved" / "LundenBakedSounds"
    staging.mkdir(parents=True, exist_ok=True)
    out = []
    for name, samples in takes.items():
        path = folder + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, samples)
            task = u.AssetImportTask()
            for key, v in {"filename": str(wav), "destination_path": folder, "destination_name": name, "automated": True, "replace_existing": True}.items():
                task.set_editor_property(key, v)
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
        out.append(sound)
    return out
