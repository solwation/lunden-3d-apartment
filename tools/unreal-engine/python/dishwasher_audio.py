"""#2892: the dishwasher's sounds from src/audio.js, baked into mono waves for BP_LundenDishwasher (build_dishwasher.py).

- SW_LundenDishwasherHum    sfx.dishwasher while the programme runs with power (src/dishwasher.js sounds): a 96 Hz
                            sawtooth low-passed at 260 Hz at 0.05 and band-passed noise (900 Hz, Q 0.6) at 0.07 that
                            swells and ebbs with the spray arm's 0.35 Hz wave (depth 0.05), through out(pos, 0.6). Looping:
                            one wave of the arm long (20/7 s), the saw's pitch rounded to whole cycles in it (95.9 Hz) and
                            the tail blended into the head so the loop point carries no step. The web fades it in over
                            1.2 s and out over 0.5 s; the Blueprint fades the same.
- SW_LundenDishwasherPling  sfx.pling(pos, 0.8) when it is done (DishProgramme.finish): four sine tones at
                            880 x 0.8 x (1, 1.26, 1.5, 2) Hz, 50 ms apart, each 0.35 s from 0.06, through out(pos, 0.8).
- SW_LundenDishwasherClick  sfx.click when it starts (DishProgramme.start), at out 0.6 (as hob_audio.py's).

All three carry the storage attenuation (inverse within 1.2 m, as the web's out() panner). Not baked: the master gain and the
room send, which the project's Effects class does in Unreal.
"""
import hashlib
import math
from pathlib import Path
import random

from lift_audio import SAMPLE_RATE, Mix, biquad, write

FOLDER = "/Game/Lunden/Generated/Dishwasher/Audio"
SPEC_TAG = "Lunden.DishwasherAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
EFFECTS = ("Hum", "Pling", "Click")
ARM_HZ = 0.35  # src/audio.js dishwasher: lfo.frequency.value
HUM_FADE_IN, HUM_FADE_OUT = 1.2, 0.5  # s: its gain ramps


def hum():
    n = round(SAMPLE_RATE / ARM_HZ)  # one wave of the spray arm
    seconds = n / SAMPLE_RATE
    hz = round(96 * seconds) / seconds  # whole saw cycles in the loop
    fade = SAMPLE_RATE // 5
    total = n + fade
    saw = [2 * ((hz * i / SAMPLE_RATE) % 1.0) - 1 for i in range(total)]
    low = biquad(saw, "lowpass", 260, 0.7071)
    rng = random.Random(2892)
    band = biquad([rng.uniform(-1, 1) for _ in range(total)], "bandpass", 900, 0.6)
    raw = [(low[i] * 0.05 + band[i] * (0.07 + 0.05 * math.sin(math.tau * ARM_HZ * i / SAMPLE_RATE))) * 0.6
           for i in range(total)]
    out = raw[:n]
    for i in range(fade):  # the tail past n blends into the head
        k = i / fade
        out[i] = raw[i] * k + raw[n + i] * (1 - k)
    return out


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Hum":
        return hum()
    if effect == "Pling":
        m = Mix(0.55, 2893)
        for i, k in enumerate((1, 1.26, 1.5, 2)):
            m.tone(i * 0.05, 0.35, 880 * 0.8 * k, gain=0.06)
        return [v * 0.8 for v in m.out]
    if effect == "Click":
        m = Mix(0.04, 2894)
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
    staging = project / "Saved" / "LundenDishwasherAudio"
    staging.mkdir(parents=True, exist_ok=True)
    built = {}
    for effect in EFFECTS:
        name = "SW_LundenDishwasher" + effect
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
