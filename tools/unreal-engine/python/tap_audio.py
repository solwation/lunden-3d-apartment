"""Looping tap and shower sounds based on the filters in src/audio.js."""
import hashlib
import math
from pathlib import Path
import random
import struct
import wave


FOLDER = "/Game/Lunden/Generated/TapAudio"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
SAMPLE_RATE = 48000
FADE_SECONDS = 0.25
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def filter_loop(samples, frequency, quality, high_pass=False):
    """Filter two repetitions to settle the filter before keeping a complete loop."""
    angle = math.tau * frequency / SAMPLE_RATE
    cosine = math.cos(angle)
    alpha = math.sin(angle) / (2 * quality)
    if high_pass:
        b0, b1, b2 = (1 + cosine) / 2, -(1 + cosine), (1 + cosine) / 2
    else:
        b0, b1, b2 = alpha, 0, -alpha
    x1 = x2 = y1 = y2 = 0.0
    output = []
    for sample in samples + samples:
        y = (b0 * sample + b1 * x1 + b2 * x2 + 2 * cosine * y1 - (1 - alpha) * y2) / (1 + alpha)
        x2, x1, y2, y1 = x1, sample, y1, y
        output.append(y)
    return output[len(samples):]


def write_loop(path, shower):
    rng = random.Random(2332)
    white = [rng.uniform(-1, 1) for _ in range(2 * SAMPLE_RATE)]
    hiss = filter_loop(white, 1600 if shower else 2600, 0.35 if shower else 0.7)
    samples = filter_loop(hiss, 350, 1.0, high_pass=True)
    seam = min(range(len(samples)), key=lambda index: max(abs(samples[index - 1]), abs(samples[index])))
    samples = samples[seam:] + samples[:seam]
    pcm = struct.pack(f"<{len(samples)}h", *(round(32767 * max(-1, min(1, sample))) for sample in samples))
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(pcm)


def sound(project, shower):
    import unreal as u

    name = "SW_LundenShower" if shower else "SW_LundenTap"
    asset_path = FOLDER + "/" + name
    assets = u.EditorAssetLibrary
    existing = assets.load_asset(asset_path) if assets.does_asset_exist(asset_path) else None
    if existing and assets.get_metadata_tag(existing, "Lunden.TapAudioSpec") == SPEC:
        return existing
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS}")
    staging = project / "Saved" / "LundenTapAudio"
    staging.mkdir(parents=True, exist_ok=True)
    path = staging / (name + ".wav")
    write_loop(path, shower)
    task = u.AssetImportTask()
    for field, value in {"filename": str(path), "destination_path": FOLDER, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
        task.set_editor_property(field, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = assets.load_asset(asset_path)
    if not isinstance(asset, u.SoundWave):
        raise RuntimeError(f"Could not import {path}")
    asset.set_editor_property("looping", True)
    asset.set_editor_property("virtualization_mode", u.VirtualizationMode.PLAY_WHEN_SILENT)
    asset.set_editor_property("sound_class_object", effects)
    assets.set_metadata_tag(asset, "Lunden.TapAudioSpec", SPEC)
    if not assets.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset_path}")
    return asset


def voice(actors, outlet, asset, shower, ident):
    import unreal as u

    source = actors.spawn_actor_from_class(u.AmbientSound, outlet)
    source.set_actor_label(ident + " water sound")
    source.tags = [u.Name("water-audio:" + ident)]
    audio = source.get_component_by_class(u.AudioComponent)
    audio.set_editor_property("auto_activate", False)
    audio.set_sound(asset)
    audio.set_volume_multiplier(0.5 if shower else 0.32 * 0.7)
    # The web's positional effects are full inside 1.2 m, then fall with distance.
    settings = audio.get_editor_property("attenuation_overrides")
    settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
    settings.set_editor_property("attenuation_shape_extents", u.Vector(20, 0, 0))
    settings.set_editor_property("falloff_distance", 5000.0)
    audio.set_editor_property("attenuation_overrides", settings)
    audio.set_editor_property("override_attenuation", True)
    return audio
