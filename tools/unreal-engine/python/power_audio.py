"""Short positional effects for the EL/C cabinet, following src/audio.js."""
import hashlib
import math
from pathlib import Path
import random
import struct
import wave

import storage_audio
from tap_audio import EFFECTS, SAMPLE_RATE, filter_loop

FOLDER = "/Game/Lunden/Generated/Interaction/PowerAudio"
SPEC_TAG = "Lunden.PowerAudioSpec"


def bake(effect, buzz, bang):
    duration = {"Buzz": buzz, "Bang": 0.95, "Restore": 0.12, "Tinker": 0.03}[effect]
    result = [0.0] * round(duration * SAMPLE_RATE)
    rng = random.Random(2531)

    def add(start, samples, gain, attack):
        offset = round(start * SAMPLE_RATE)
        for index, sample in enumerate(samples[:len(result) - offset]):
            fraction = index / len(samples)
            envelope = min(1, index / (attack * SAMPLE_RATE))
            envelope *= math.exp(-7 * max(0, fraction - attack * SAMPLE_RATE / len(samples)))
            result[offset + index] += gain * envelope * sample

    def noise(start, seconds, frequency, gain, attack, *, high_pass=True, quality=1):
        white = [rng.uniform(-1, 1) for _ in range(round(seconds * SAMPLE_RATE))]
        add(start, filter_loop(white, frequency, quality, high_pass), gain, attack)

    def tone(start, seconds, first, last, gain):
        phase, samples = 0.0, []
        for index in range(round(seconds * SAMPLE_RATE)):
            samples.append(math.sin(phase))
            phase += math.tau * first * (last / first) ** (index / (seconds * SAMPLE_RATE)) / SAMPLE_RATE
        add(start, samples, gain, 0.001)

    if effect == "Buzz":
        for index in range(len(result)):
            t = index / SAMPLE_RATE
            phase = math.tau * 100 * t
            saw = sum((-1) ** (harmonic + 1) * math.sin(harmonic * phase) / harmonic
                      for harmonic in range(1, 10))
            swell = 0.05 * min(1, t / 0.3) + 0.08 * max(0, (t - 0.3) / (buzz - 0.3))
            result[index] = 2 / math.pi * saw * (swell + 0.03 * math.sin(math.tau * 7 * t))
        start = 0.15
        while start < buzz:
            noise(start, rng.uniform(0.005, 0.025), rng.uniform(2000, 6000),
                  rng.uniform(0.2, 0.2 + 0.4 * (0.4 + start / buzz)), 0.001)
            start += 0.03 + rng.random() * 0.22 * (1 - start / buzz)
        for index in range(round(0.015 * SAMPLE_RATE)):
            result[-1 - index] *= index / (0.015 * SAMPLE_RATE)
    elif effect == "Bang":
        noise(0, 0.05, 1500, 0.9, 0.001)
        noise(0, 0.30, 300, 0.8, 0.002, high_pass=False, quality=0.55)
        tone(0, 0.35, 120, 32, 0.6)
        noise(0.05, 0.9, 3200, 0.12, 0.02, high_pass=False, quality=0.8)
        for _ in range(6):
            noise(rng.uniform(0.08, 0.68), 0.008, 3000, 0.3, 0.001)
    elif effect == "Restore":
        tone(0, 0.09, 170, 80, 0.45)
        noise(0.01, 0.025, 1450, 0.38, 0.002)
        noise(0.024, 0.04, 900, 0.23, 0.002, high_pass=False)
    else:
        noise(0, 0.02, 3000, 0.4, 0.005)
        tone(0, 0.03, 2400, 1800, 0.08)
    volume = 0.55 * bang if effect == "Bang" else 1
    return [round(32767 * max(-1, min(1, sample * volume))) for sample in result]


def build(project, spec):
    import unreal as u

    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                               + repr((spec["buzz"], spec["bang"])).encode()).hexdigest()
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    effects = assets.load_asset(EFFECTS)
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    if not effects or not attenuation:
        raise RuntimeError("Build storage audio before the fuse box")
    staging = project / "Saved" / "LundenPowerAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in ("Buzz", "Bang", "Restore", "Tinker"):
        name = "SW_LundenPower" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != signature:
            wav = staging / (name + ".wav")
            samples = bake(effect, spec["buzz"], spec["bang"])
            with wave.open(str(wav), "wb") as output:
                output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                output.writeframes(struct.pack(f"<{len(samples)}h", *samples))
            task = u.AssetImportTask()
            for key, value in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                               "automated": True, "replace_existing": True}.items():
                task.set_editor_property(key, value)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, signature)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds[effect] = sound
    return sounds
