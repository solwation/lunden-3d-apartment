"""#2874: the hob's sounds from src/audio.js, baked into mono waves for BP_LundenHob (build_hob.py).

One-shots, each with the web's out() gain: sfx.click (0.6: the hob switched on or off, src/hob.js set; an egg cracked
into the pan, src/eggs.js crackEgg commit), sfx.sizzle (0.9: every 0.8 s while the egg in the pan cooks, src/eggs.js
update) and sfx.chew at k = 1 (out 0.8; the bite plays it with VolumeMultiplier 0.7, src/cooking.js eat's
sfx.chew(pos, 0.7)). The hum, sfx.hobHum (out 0.4), is a seamless 2 s loop: the 1180 Hz sine plus the noise through the
3000 Hz band-pass (Q 2) at 0.6, both at 0.025. The hob fades it in over 0.8 s and out over 0.3 s, as the web's linear ramps.

Not baked: the master gain, the room send and the panner, which the project's Effects class and the storage attenuation
(inverse within 1.2 m, as the web's out()) do in Unreal. The web draws fresh noise and fresh random crackles for each
sizzle and chew; Unreal plays one fixed draw (seeded), so only their statistics can match.
"""
import hashlib
import math
from pathlib import Path

from lift_audio import Mix, SAMPLE_RATE, biquad, write

FOLDER = "/Game/Lunden/Generated/Kitchen/HobAudio"
SPEC_TAG = "Lunden.HobAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
HUM_SECONDS = 2.0       # the loop's length: 1180 Hz x 2 s is a whole number of periods, so the sine loops seamlessly
HUM_FADE_IN = 0.8       # s, hobHum's linear ramp to 0.025
HUM_FADE_OUT = 0.3      # s, its stop()
SIZZLE_EVERY = 0.8      # s, src/eggs.js update: this.sizzle = .8
CHEW_K = 0.7            # src/cooking.js eat: sfx.chew(where, 0.7)
EFFECTS = ("Click", "Sizzle", "Chew", "Hum")


def _gain(value):
    return max(value, 1e-6)  # (an exponential ramp needs a positive start; the web's 0.25 x random can be ~0)


def hum():
    """sfx.hobHum at full level (after its ramp), out()'s 0.4 included; the last 50 ms cross-faded into the start."""
    fade = round(0.05 * SAMPLE_RATE)
    n = round(HUM_SECONDS * SAMPLE_RATE)
    import random
    rng = random.Random(2874)
    white = [rng.uniform(-1, 1) for _ in range(n + fade)]
    band = biquad(white, "bandpass", 3000, 2.0)
    raw = [(math.sin(math.tau * 1180 * i / SAMPLE_RATE) + 0.6 * band[i]) * 0.025 * 0.4 for i in range(n + fade)]
    out = raw[:n]
    for i in range(fade):  # the tail past n blends into the head, so the loop point carries no step
        k = i / fade
        out[i] = raw[i] * k + raw[n + i] * (1 - k)
    return out


def bake(effect):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Click":  # sfx.click at out 0.6 (as lift_audio.py's)
        m = Mix(0.04, 2874)
        m.noise(0, 0.02, "highpass", 3000, gain=0.4)
        m.tone(0, 0.03, 2400, 1800, 0.08)
        return [v * 0.6 for v in m.out]
    if effect == "Sizzle":  # sfx.sizzle at out 0.9
        m = Mix(0.46, 2875)
        m.noise(0, 0.45, "highpass", 3200, gain=0.22, attack=0.01)
        m.noise(0, 0.2, "bandpass", 900, 0.8, 0.18)
        for _ in range(6):
            m.noise(m.rng.random() * 0.35, 0.02, "highpass", 2000, gain=0.3 + m.rng.random() * 0.2, attack=0.001)
        return [v * 0.9 for v in m.out]
    if effect == "Chew":  # sfx.chew(pos, 1) at out 0.8: the crunch, the crumbs, three soft chews
        m = Mix(0.78, 2876)
        m.noise(0, 0.06, "bandpass", 2600, 0.7, 0.3, 0.002)
        for i in range(6):
            m.noise(0.03 + i * 0.012, 0.012, "highpass", 2200, gain=_gain(0.25 * m.rng.random()), attack=0.001)
        for i in range(3):
            m.noise(0.25 + i * 0.22, 0.09, "lowpass", 500, gain=0.18, attack=0.02)
        return [v * 0.8 for v in m.out]
    if effect == "Hum":
        return hum()
    raise ValueError(effect)


_BUILT = {}


def build(project):
    """The waves as SoundWave assets (Effects class, storage attenuation); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    if _BUILT:
        return _BUILT
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenHobAudio"
    staging.mkdir(parents=True, exist_ok=True)
    for effect in EFFECTS:
        name = "SW_LundenHob" + effect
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
        _BUILT[effect] = sound
    return _BUILT
