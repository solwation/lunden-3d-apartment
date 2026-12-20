"""L1007 air fryer sounds from src/audio.js fan() and fryerBeep()."""
import hashlib
import math
from pathlib import Path
import random

from lift_audio import SAMPLE_RATE, biquad, write

FOLDER = "/Game/Lunden/Generated/Kitchen/Audio"
SPEC_TAG = "Lunden.FryerAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
FAN_IN, FAN_OUT = 1.2, 0.8
BEEPS, BEEP_PERIOD, BEEP_LENGTH, BEEP_HZ = 3, 0.32, 0.18, 2350  # AIRFRYER.beeps in src/config.js


def fan():
    rng = random.Random(2341)
    noise = [rng.uniform(-1, 1) for _ in range(2 * SAMPLE_RATE)]
    filtered = biquad(noise + noise, "lowpass", 700, 1.0)  # Web Audio's default low-pass Q, in dB.
    return [v * 0.18 * 0.6 for v in filtered[len(noise):]]


def beeps():
    samples = [0.0] * round((BEEP_PERIOD * (BEEPS - 1) + BEEP_LENGTH + 0.05) * SAMPLE_RATE)
    harmonics = range(1, math.ceil(SAMPLE_RATE / (2 * BEEP_HZ)), 2)
    for i in range(BEEPS):
        start = round(i * BEEP_PERIOD * SAMPLE_RATE)
        for j in range(round(BEEP_LENGTH * SAMPLE_RATE)):
            at = j / SAMPLE_RATE
            phase = math.tau * BEEP_HZ * at
            square = 4 / math.pi * sum(math.sin(n * phase) / n for n in harmonics)
            gain = 0.07 * (0.0001 / 0.07) ** (at / BEEP_LENGTH)
            samples[start + j] = square * gain * 0.7
    return samples


def build(project):
    """Import appliance-local waves using the existing Effects class and kitchen attenuation."""
    import unreal as u
    import storage_audio
    from tap_audio import EFFECTS

    assets = u.EditorAssetLibrary
    effects = assets.load_asset(EFFECTS)
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    if not effects or not attenuation:
        raise RuntimeError("Build the Effects class and storage audio before the air fryer")
    stages = project / "Saved" / "LundenFryerAudio"
    stages.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for kind, render, looping in (("Fan", fan, True), ("Done", beeps, False)):
        name = "SW_LundenFryer" + kind
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = stages / (name + ".wav")
            write(wav, render())
            task = u.AssetImportTask()
            for prop, value in {"filename": str(wav), "destination_path": FOLDER, "destination_name": name,
                                "automated": True, "replace_existing": True}.items():
                task.set_editor_property(prop, value)
            u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", looping)
            if looping:
                # A running fryer stays audible on returning to the room, even after starting out of range.
                sound.set_editor_property("virtualization_mode", u.VirtualizationMode.PLAY_WHEN_SILENT)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", attenuation)
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds["Fryer" + kind + "Sound"] = sound
    return sounds
