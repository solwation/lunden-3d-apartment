"""#2898: the rubbish's sounds from src/audio.js, baked into mono waves for BP_LundenWaste (build_waste.py).

- SW_LundenWasteRustle  sfx.rustle (src/waste.js tieBag and newBag): band-passed noise (900 Hz, Q 0.7, 0.4 s, attack 0.1)
                        at 0.16 and a falling triangle 140 → 95 Hz from 0.15 s for 0.2 s at 0.04, through out(pos, 0.8).
- SW_LundenWasteLid     sfx.lid(p, true) (src/waste.js dropBag, the container's lid opening): 0.4 s later a high-passed
                        tick (1800 Hz, 0.04 s) at 0.2 and a 900 → 600 Hz tone of 0.06 s at 0.08, through out(p + 0.5 m, 0.8).
- SW_LundenWasteShut    sfx.lid(p, false) (src/waste.js buildDropoff update: the lid lands shut again): the same parts,
                        louder (the tick at 0.35, the tone at 0.14).

Both carry the storage attenuation (inverse within 1.2 m, as the web's out() panner). Not baked: the master gain and the
room send, which the project's Effects class does in Unreal.
"""
import hashlib
import math
from pathlib import Path

from lift_audio import SAMPLE_RATE, Mix, write

FOLDER = "/Game/Lunden/Generated/Kitchen/Audio"
SPEC_TAG = "Lunden.WasteAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Rustle", "Lid", "Shut")


def triangle(m, start, duration, first, last, gain):
    """tone() with type 'triangle': the web's exponential fall from gain over the duration."""
    offset, phase = round(start * SAMPLE_RATE), 0.0
    for i in range(min(round(duration * SAMPLE_RATE), len(m.out) - offset)):
        t = i / SAMPLE_RATE
        m.out[offset + i] += (2 / math.pi) * math.asin(math.sin(phase)) * gain * (0.0001 / gain) ** (t / duration)
        phase += math.tau * first * (last / first) ** (t / duration) / SAMPLE_RATE


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Rustle":
        m = Mix(0.45, 2898)
        m.noise(0, 0.4, "bandpass", 900, 0.7, 0.16, 0.1)
        triangle(m, 0.15, 0.2, 140, 95, 0.04)
        return [v * 0.8 for v in m.out]
    if effect in ("Lid", "Shut"):  # sfx.lid(p, opening): the opening soft, the shutting louder
        opening = effect == "Lid"
        m = Mix(0.48, 2899 if opening else 2900)
        m.noise(0.4, 0.04, "highpass", 1800, gain=0.2 if opening else 0.35)
        m.tone(0.4, 0.06, 900, 600, 0.08 if opening else 0.14)
        return [v * 0.8 for v in m.out]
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
    staging = project / "Saved" / "LundenWasteAudio"
    staging.mkdir(parents=True, exist_ok=True)
    built = {}
    for effect in EFFECTS:
        name = "SW_LundenWaste" + effect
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
