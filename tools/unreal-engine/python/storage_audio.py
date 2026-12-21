"""Bake the Openable slide/cupboard effects from src/audio.js into mono one-shots.

#2848: also the fridge's own door (sfx.fridge: the seal letting go when it opens, a soft thud 0.55 s into closing) and the
door alarm's two short square beeps (sfx.fridgeBeep), with the web's numbers.

#2872: the oven's drop-down door (sfx.ovenDoor: a sawtooth hinge creak while it swings, then the thud as it lands) and
the microwave's latch (sfx.microDoor: a click as it opens, a clack 0.42 s into closing).

#3229: the key cabinet's door (src/keycabinet.js toggle plays sfx.lid: a soft clack 0.4 s in, fainter as it opens)."""
import hashlib
import math
from pathlib import Path
import random
import struct
import wave

from tap_audio import EFFECTS, SAMPLE_RATE

FOLDER = "/Game/Lunden/Generated/Interaction/StorageAudio"
SPEC_TAG = "Lunden.StorageAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def bake(effect):
    """The source uses attack/exp decay and filtered white noise over short sweeps."""
    samples = [0.0] * round(SAMPLE_RATE * 0.8)
    rng = random.Random(2530)

    def envelope(t, duration, gain, attack=0):
        if t < attack:
            return gain * t / attack
        return gain * (0.0001 / gain) ** ((t - attack) / (duration - attack))

    def noise(start, duration, frequency, gain, *, attack=0.005, kind="bandpass", quality=1, end_hz=None):
        x1 = x2 = y1 = y2 = 0.0
        offset = round(SAMPLE_RATE * start)
        for index in range(round(SAMPLE_RATE * duration)):
            t = index / SAMPLE_RATE
            hz = frequency if end_hz is None else frequency + (end_hz - frequency) * t / duration
            angle = math.tau * hz / SAMPLE_RATE
            cosine = math.cos(angle)
            alpha = math.sin(angle) / (2 * quality)
            if kind == "lowpass":
                b0 = b2 = (1 - cosine) / 2
                b1 = 2 * b0
            elif kind == "highpass":
                b0 = b2 = (1 + cosine) / 2
                b1 = -2 * b0
            else:
                b0, b1, b2 = alpha, 0, -alpha
            source = rng.uniform(-1, 1)
            filtered = (b0 * source + b1 * x1 + b2 * x2 + 2 * cosine * y1 - (1 - alpha) * y2) / (1 + alpha)
            x2, x1, y2, y1 = x1, source, y1, filtered
            samples[offset + index] += filtered * envelope(t, duration, gain)

    def tone(start, duration, from_hz, to_hz, gain, square=False, sawtooth=False):
        phase = 0.0
        offset = round(SAMPLE_RATE * start)
        for index in range(round(SAMPLE_RATE * duration)):
            t = index / SAMPLE_RATE
            wave_ = math.sin(phase)
            if square:
                wave_ = 1.0 if wave_ >= 0 else -1.0
            elif sawtooth:  # the Web Audio sawtooth is band-limited: its harmonics below Nyquist (as pony_audio.py)
                hz = from_hz * (to_hz / from_hz) ** (t / duration)
                wave_ = 2 / math.pi * sum((-1) ** (k + 1) * math.sin(k * phase) / k
                                          for k in range(1, int(SAMPLE_RATE / 2 / hz) + 1))
            samples[offset + index] += wave_ * envelope(t, duration, gain)
            phase += math.tau * from_hz * (to_hz / from_hz) ** (t / duration) / SAMPLE_RATE

    if effect == "Drawer":
        noise(0, 0.22, 900, 0.25, attack=0.08, quality=0.9, end_hz=650)
        noise(0.19, 0.06, 1800, 0.25, kind="highpass")
        tone(0.19, 0.08, 160, 90, 0.25)
        duration, gain = 0.32, 1
    elif effect in ("FridgeOpen", "FridgeClose"):
        opening = effect == "FridgeOpen"
        start = 0 if opening else 0.55  # src/audio.js fridge: the thud lands as the door meets the cabinet
        noise(start, 0.12 if opening else 0.08, 900 if opening else 500, 0.35, kind="lowpass")
        tone(start, 0.1, 140 if opening else 90, 60, 0.2)
        duration, gain = start + 0.13, 0.9  # out(pos, 0.9)
    elif effect == "FridgeBeep":
        for k in range(2):  # src/audio.js fridgeBeep: two 0.12 s square beeps 0.18 s apart at 1650 Hz
            tone(k * 0.18, 0.12, 1650, 1650, 0.05, square=True)
        duration, gain = 0.31, 0.6  # out(pos, 0.6)
    elif effect in ("OvenOpen", "OvenClose"):
        opening = effect == "OvenOpen"  # src/audio.js ovenDoor at out(pos, 0.9): the creak glides the other way when shutting
        tone(0, 0.32, 340 if opening else 260, 220 if opening else 380, 0.025, sawtooth=True)
        noise(0.38, 0.06, 700, 0.3, kind="lowpass")
        tone(0.38, 0.08, 120, 70, 0.18)
        duration, gain = 0.46, 0.9
    elif effect in ("MicroOpen", "MicroClose"):
        opening = effect == "MicroOpen"
        start = 0 if opening else 0.42  # src/audio.js microDoor at out(pos, 0.8): the clack as the door meets the frame
        noise(start, 0.025, 2200, 0.35, kind="highpass")
        tone(start, 0.04, 1400 if opening else 900, 600, 0.05, square=True)
        duration, gain = start + 0.04, 0.8
    elif effect in ("LidOpen", "LidClose"):
        opening = effect == "LidOpen"  # src/audio.js lid at out(pos, 0.8)
        noise(0.4, 0.04, 1800, 0.2 if opening else 0.35, kind="highpass")
        tone(0.4, 0.06, 900, 600, 0.08 if opening else 0.14)
        duration, gain = 0.46, 0.8
    else:
        opening = effect == "CupboardOpen"
        noise(0, 0.12, 1400 if opening else 900, 0.06, attack=0.03, quality=0.8)
        if not opening:
            noise(0.32, 0.05, 600, 0.25, kind="lowpass")
            tone(0.32, 0.06, 160, 90, 0.12)
        duration, gain = (0.17 if opening else 0.43), 0.8
    return [round(sample * gain * 32767) for sample in samples[:round(SAMPLE_RATE * duration)]]


def build(project):
    import unreal as u

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    attenuation_path = FOLDER + "/ATT_LundenStorage"
    attenuation = assets.load_asset(attenuation_path) if assets.does_asset_exist(attenuation_path) else None
    if not attenuation:
        attenuation = tools.create_asset("ATT_LundenStorage", FOLDER, u.SoundAttenuation, u.SoundAttenuationFactory())
    if not attenuation:
        raise RuntimeError(f"Could not create {attenuation_path}")
    if assets.get_metadata_tag(attenuation, SPEC_TAG) != SPEC:
        settings = attenuation.get_editor_property("attenuation")
        settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
        settings.set_editor_property("attenuation_shape_extents", u.Vector(120, 0, 0))
        settings.set_editor_property("falloff_distance", 5000.0)
        # #2839: the whole effect goes to the room after its distance loss (src/audio.js out() -> reverb.input), as the
        # remote steps' (#2633); walls and doors are room_audio.py's
        settings.set_editor_property("enable_reverb_send", True)
        settings.set_editor_property("reverb_send_method", u.ReverbSendMethod.MANUAL)
        settings.set_editor_property("manual_reverb_send_level", 1.0)
        attenuation.set_editor_property("attenuation", settings)
        save(assets, attenuation)

    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS}")
    staging = project / "Saved" / "LundenStorageAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for effect in ("Drawer", "CupboardOpen", "CupboardClose", "FridgeOpen", "FridgeClose", "FridgeBeep",
                   "OvenOpen", "OvenClose", "MicroOpen", "MicroClose", "LidOpen", "LidClose"):
        name = "SW_Lunden" + effect
        asset_path = FOLDER + "/" + name
        asset = assets.load_asset(asset_path) if assets.does_asset_exist(asset_path) else None
        if not asset or assets.get_metadata_tag(asset, SPEC_TAG) != SPEC:
            path = staging / (name + ".wav")
            samples = bake(effect)
            with wave.open(str(path), "wb") as output:
                output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
                output.writeframes(struct.pack(f"<{len(samples)}h", *samples))
            task = u.AssetImportTask()
            for key, value in {"filename": str(path), "destination_path": FOLDER, "destination_name": name,
                               "automated": True, "replace_existing": True}.items():
                task.set_editor_property(key, value)
            tools.import_asset_tasks([task])
            asset = assets.load_asset(asset_path)
            if not isinstance(asset, u.SoundWave):
                raise RuntimeError(f"Could not import {path}")
            asset.set_editor_property("looping", False)
            asset.set_editor_property("sound_class_object", effects)
            asset.set_editor_property("attenuation_settings", attenuation)
            save(assets, asset)
        sounds[effect] = asset
    return sounds


def save(assets, asset):
    assets.set_metadata_tag(asset, SPEC_TAG, SPEC)
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()}")
