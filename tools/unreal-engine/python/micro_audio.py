"""#2934: the microwave's sounds from src/audio.js, baked into mono waves for BP_LundenMicrowave (build_microwave.py).

- SW_LundenMicroHum    sfx.microHum while it runs with the door shut and the mains on (src/microwave.js update): a 100 Hz
                       sawtooth low-passed at 420 Hz at 0.05, through out(pos, 0.5). Looping: one second (whole cycles).
                       The web ramps it in over 0.4 s and out over 0.3 s; the Blueprint fades the same.
- SW_LundenMicroDing   sfx.microDing(pos, MICROWAVE.beeps) at 0:00: `beeps` 1760 Hz sines of 0.7 s, 0.5 s apart, at 0.09,
                       through out(pos, 0.8).
- SW_LundenMicroClick  sfx.click on the panel and the time button, at out 0.6 (as hob_audio.py's).

All carry the storage attenuation (inverse within 1.2 m, as the web's out() panner). Not baked: the master gain and the
room send, which the project's Effects class does in Unreal.
"""
import hashlib
from pathlib import Path

from lift_audio import SAMPLE_RATE, Mix, biquad, write

FOLDER = "/Game/Lunden/Generated/Kitchen/Audio"
SPEC_TAG = "Lunden.MicroAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Hum", "Ding", "Click")
FADE_IN, FADE_OUT = 0.4, 0.3  # s: the web's gain ramps
BEEPS = 1  # src/config.js MICROWAVE.beeps


def hum():
    n = SAMPLE_RATE  # one second: 100 whole cycles
    saw = [2 * ((100 * i / SAMPLE_RATE) % 1.0) - 1 for i in range(2 * n)]
    low = biquad(saw, "lowpass", 420, 0.7071)
    return [v * 0.05 * 0.5 for v in low[n:]]  # (the second second: the filter has settled, so it loops without a step)


def bake(effect):
    if effect == "Hum":
        return hum()
    if effect == "Ding":
        m = Mix(0.5 * (BEEPS - 1) + 0.75, 2934)
        for i in range(BEEPS):
            m.tone(i * 0.5, 0.7, 1760, gain=0.09)
        return [v * 0.8 for v in m.out]
    if effect == "Click":
        m = Mix(0.04, 2935)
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
    staging = project / "Saved" / "LundenMicroAudio"
    staging.mkdir(parents=True, exist_ok=True)
    built = {}
    for effect in EFFECTS:
        name = "SW_LundenMicro" + effect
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
            sound.set_editor_property("looping", effect == "Hum")
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        built[effect] = sound
    return built
