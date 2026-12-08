"""#2659: a petted pony's happy whinny from src/audio.js sfx.whinny (#1320), baked into one mono wave per pony.

sfx.whinny(pos, pitch) at out(pos, 1.3): a rising sawtooth squeal 420 -> 900 Hz x pitch over 0.22 s with a 1800 Hz
band-pass breath, three falling neighs 0.17 s apart from 0.24 s (sawtooth (880 - 90 i) -> (560 - 70 i) Hz x pitch,
gain 0.09 - 0.015 i, each with a 1400 Hz band-pass breath) and a last falling sawtooth 520 -> 260 Hz x pitch from
0.75 s. The paddock calls it at pitch 1.08 for the first pony and 0.92 for the second (src/paddock.js petShow).
Built with lift_audio.py's tone/noise primitives (exponential glides and releases as the Web Audio graph); the web's
OscillatorNode sawtooth is band-limited, this one sums the first harmonics below Nyquist, so its timbre matches.
Not baked: the master gain, the room send and the panner (the Effects class and the storage attenuation, as the coffee).
TRANSCRIBED is the SHA-256 of the web body; build() refuses to bake when src/audio.js's whinny differs.
"""
import hashlib
import math
from pathlib import Path

from lift_audio import Mix, SAMPLE_RATE, write

FOLDER = "/Game/Lunden/Generated/PaddockPonies/Audio"  # #2660: outside the paddock zone folder (its import stamp)
SPEC_TAG = "Lunden.PonyAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
TRANSCRIBED = "fc95dee6b5bc4fc9a85e688fbb8a3b0ed9c25f56e8a5d637281875063d1c0837"  # src/audio.js whinny(), to its closing "},"


def web_body(repo):
    text = (repo / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("  whinny(pos, pitch = 1) {")
    return text[start:text.index("\n  },", start)]
OUT_GAIN = 1.3  # out(pos, 1.3)


def saw(m, start, duration, first, last, gain):
    """tone(..., { type: 'sawtooth' }): a band-limited sawtooth with the exponential glide and release of lift_audio tone()."""
    offset, phase = round(start * SAMPLE_RATE), 0.0
    for i in range(min(round(duration * SAMPLE_RATE), len(m.out) - offset)):
        t = i / SAMPLE_RATE
        hz = first * (last / first) ** (t / duration)
        top = max(1, int(SAMPLE_RATE / 2 / hz))
        value = sum(math.sin(phase * k) / k for k in range(1, min(top, 24) + 1)) * (2 / math.pi)
        m.out[offset + i] += value * gain * (0.0001 / gain) ** (t / duration)
        phase += math.tau * hz / SAMPLE_RATE


def bake(pitch):
    """The float samples (-1..1) of sfx.whinny at `pitch`, out()'s 1.3 included."""
    m = Mix(1.1, 2659 + round(pitch * 100))
    saw(m, 0, 0.22, 420 * pitch, 900 * pitch, 0.1)
    m.noise(0, 0.22, "bandpass", 1800, 1.2, 0.07)
    for i in range(3):
        s = 0.24 + i * 0.17
        saw(m, s, 0.16, (880 - i * 90) * pitch, (560 - i * 70) * pitch, 0.09 - i * 0.015)
        m.noise(s, 0.14, "bandpass", 1400, 1.2, 0.06)
    saw(m, 0.75, 0.3, 520 * pitch, 260 * pitch, 0.06)
    return [v * OUT_GAIN for v in m.out]


def build(project, pitches):
    """One SoundWave per pitch (Effects class, storage attenuation); returns [SoundWave] in the pitches' order."""
    import unreal as u
    from tap_audio import EFFECTS
    import storage_audio

    if hashlib.sha256(web_body(project.parents[1]).encode()).hexdigest() != TRANSCRIBED:
        raise RuntimeError("src/audio.js sfx.whinny changed: transcribe it again in pony_audio.py (#2659)")
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenPonyAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = []
    for pitch in pitches:
        name = f"SW_LundenPonyWhinny{round(pitch * 100)}"
        path = FOLDER + "/" + name
        spec = hashlib.sha256((SPEC + repr(float(pitch))).encode()).hexdigest()
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(pitch))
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
        sounds.append(sound)
    return sounds
