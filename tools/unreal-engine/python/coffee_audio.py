"""#2643: the coffee's sounds from src/audio.js, baked into mono waves for BP_LundenCoffee (build_coffee.py).

One-shots, each with the web's out() gain: sfx.click (0.6: the switch, the tap's jug fill, the cupboard, the scoop hung
back, a cup the jug cannot fill and the brewer clicking off), sfx.pour(pos, 1.2) (0.7: the jug into the tank and the jug
into a cup) and sfx.scoop (0.6: into the filter 0.45 s, `fill` into the jar 0.25 s).

The brew: sfx.brew(pos, BrewSeconds) as one wave, the envelope included (0 -> 1 over 1.5 s, 1 until 1.5 s before the
end, linear to 0 at the end), the 2 s noise buffer looped through the 900 Hz low-pass at 0.08, the heater's bubbles
from 0.6 s and the drips into the jug from 2.5 s, all at out(pos, 0.8). The coffee actor plays it from the start when a
brew starts. After a power cut it starts it again at the brew's elapsed time with a 1.5 s linear fade-in: the web's
mains(true) starts a fresh sfx.brew(pos, BrewSeconds - t), whose own 1.5 s ramp it matches; its end is the wave's own
end. Switching off and a power cut fade the voice out over 0.3 s (stop()); a finished pot lets it play out (update()).

Not baked: the master gain, the room send and the panner, which the project's Effects class and the storage attenuation
(inverse within 1.2 m, as the web's out()) do in Unreal. The synthesis follows the Web Audio graph sample by sample with
lift_audio.py's primitives; the web draws fresh noise and fresh random bubbles, so only their statistics can match.
TRANSCRIBED holds the SHA-256 of the web bodies; tests/coffee-audio-compare.py fails when src/audio.js differs.
"""
import hashlib
import math
from pathlib import Path
import random

from lift_audio import Mix, SAMPLE_RATE, bake as lift_bake, biquad, write

FOLDER = "/Game/Lunden/Generated/Kitchen/CoffeeAudio"
SPEC_TAG = "Lunden.CoffeeAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
TRANSCRIBED = {
    "click": "40bf9442e158712891583b78ce89271bdfbec4c3b64a52d4213c0e1439e00261",
    "pour": "875f8ebf2f3837c79acb4dc46cc3909804cda1a0cdf63354366ccc8b8e3790d6",
    "scoop": "4cd87e75c507044881f1d099db71c353b8caab749f18aff932b6b930ecfa0428",
    "brew": "db84bddc0fe125377855bb5076c82107e79296e6816ace3cb67babe0c9d00f50",
}
POUR_SECONDS = 1.2      # sfx.pour's default and Moccamaster.pourWater's explicit 1.2 s
SCOOP_SECONDS = {False: 0.45, True: 0.25}
BREW_RAMP = 1.5         # s, sfx.brew's linear rise and fall
STOP_FADE = 0.3         # s, the brew's stop()
EFFECTS = ("Click", "Pour", "Scoop", "ScoopFill", "Brew")


def _gain(value):
    return max(value, 1e-6)  # (an exponential ramp needs a positive start; the web's 0.05 x random can be ~0)


def scoop(fill, seed=None):
    """One fixed draw of sfx.scoop: the seeds give a draw inside the spread of the web's own draws (level, centroid and
    envelope; tests/coffee-audio-compare.py), not an outlier the game would then repeat every time."""
    seed = (2649 if fill else 2643) if seed is None else seed
    length = SCOOP_SECONDS[fill]
    m = Mix(length + 0.05, seed)
    m.noise(0, length, "bandpass", 2400, 0.7, 0.07, 0.04)
    for _ in range(10):
        m.noise(m.rng.random() * length, 0.015, "highpass", 3000, 1.0, _gain(0.05 * m.rng.random()), 0.001)
    return [v * 0.6 for v in m.out]


def brew_envelope(t, seconds):
    if t < BREW_RAMP:
        return t / BREW_RAMP
    if t < seconds - BREW_RAMP:
        return 1.0
    return max(0.0, (seconds - t) / BREW_RAMP)


def brew(seconds, seed=2644):
    """sfx.brew(pos, seconds): the samples, out()'s 0.8 included."""
    rng = random.Random(seed)
    n = round((seconds + 0.1) * SAMPLE_RATE)
    loop = [rng.uniform(-1, 1) for _ in range(2 * SAMPLE_RATE)]
    start = rng.randrange(len(loop))
    src = [loop[(start + i) % len(loop)] for i in range(n)]
    hiss = biquad(src, "lowpass", 900, 1.0)
    m = Mix(seconds + 0.1, seed + 1)
    m.out = [v * 0.08 for v in hiss]
    k = 0.6
    while k < seconds - 0.4:  # bubbles in the heater
        m.tone(k, 0.035, 180 + m.rng.random() * 260, 90 + m.rng.random() * 80, 0.05 + m.rng.random() * 0.06)
        k += 0.05 + m.rng.random() * 0.22
    k = 2.5
    while k < seconds - 0.6:  # drips into the jug
        m.tone(k, 0.05, 1500 + m.rng.random() * 700, 700, 0.03)
        k += 0.35 + m.rng.random() * 0.5
    return [v * brew_envelope(i / SAMPLE_RATE, seconds) * 0.8 for i, v in enumerate(m.out)]


def bake(effect, brew_seconds=18.0):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect == "Click":
        return lift_bake("Click")
    if effect == "Pour":
        m = Mix(POUR_SECONDS + 0.05, 2645)
        m.noise(0, POUR_SECONDS, "bandpass", 1300, 1.5, 0.12, 0.08)
        m.tone(0, POUR_SECONDS, 420, 900, 0.03)
        return [v * 0.7 for v in m.out]
    if effect in ("Scoop", "ScoopFill"):
        return scoop(effect == "ScoopFill")
    if effect == "Brew":
        return brew(brew_seconds)
    raise ValueError(effect)


def resume_gain(t, offset, seconds):
    """What the voice plays `t` s after a resume at `offset`: the wave's own envelope x the 1.5 s fade-in."""
    return min(1.0, t / BREW_RAMP) * brew_envelope(offset + t, seconds)


_BUILT = {}


def build(project, brew_seconds):
    """The waves as SoundWave assets (Effects class, storage attenuation); returns {effect: SoundWave}."""
    import unreal as u
    from tap_audio import EFFECTS as EFFECTS_CLASS
    import storage_audio

    if brew_seconds in _BUILT:
        return _BUILT[brew_seconds]
    spec = hashlib.sha256((SPEC + repr(float(brew_seconds))).encode()).hexdigest()
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS_CLASS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS_CLASS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenCoffeeAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in EFFECTS:
        name = "SW_LundenCoffee" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(effect, brew_seconds))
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
    _BUILT[brew_seconds] = sounds
    return sounds
