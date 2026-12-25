"""#2355: the shark catch's pling from src/audio.js, baked into a mono wave for BP_LundenRiverFishing (river_fishing_shark.py).

sfx.pling(null, 0.8) (src/main.js fishing.onSharkCatch, when the rod's shark lands or the harpoon's fin lies at your feet):
four sine tones at 880 x 0.8 x (1, 1.26, 1.5, 2) Hz, 50 ms apart, each 0.35 s from 0.06, through out(null, 0.8). The web plays
it without a position (no panner), so the wave has no attenuation and the station plays it in 2D (as tasks_audio.py's pling).

Not baked: the master gain and the room send, which the project's Effects class does in Unreal.
"""
import hashlib
from pathlib import Path

from lift_audio import Mix, write

FOLDER = "/Game/Lunden/Generated/RiverFishing/Audio"
NAME = "SW_LundenSharkPling"
SPEC_TAG = "Lunden.FishingAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
PITCH = 0.8  # src/main.js onSharkCatch: sfx.pling?.(null, 0.8)


def bake():
    """sfx.pling at PITCH, out()'s 0.8 included."""
    m = Mix(0.55, 2355)
    for i, k in enumerate((1, 1.26, 1.5, 2)):
        m.tone(i * 0.05, 0.35, 880 * PITCH * k, gain=0.06)
    return [v * 0.8 for v in m.out]


def build(project):
    """The wave as a SoundWave asset (Effects class, no attenuation); returns it."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS

    assets = u.EditorAssetLibrary
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    path = FOLDER + "/" + NAME
    sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
    if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
        staging = project / "Saved" / "LundenFishingAudio"
        staging.mkdir(parents=True, exist_ok=True)
        wav = staging / (NAME + ".wav")
        write(wav, bake())
        task = u.AssetImportTask()
        for k, v in {"filename": str(wav), "destination_path": FOLDER, "destination_name": NAME,
                     "automated": True, "replace_existing": True}.items():
            task.set_editor_property(k, v)
        u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        sound = assets.load_asset(path)
        if not isinstance(sound, u.SoundWave):
            raise RuntimeError(f"Could not import {wav}")
        sound.set_editor_property("sound_class_object", effects)
        assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
        if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save {path}")
    return sound
