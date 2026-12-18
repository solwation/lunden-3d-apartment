"""#2938: the indoor cat's meow from src/audio.js sfx.meow, baked into one mono wave per voice.

sfx.meow(pos, pitch, voice) at out(pos, gain): a sawtooth (a triangle for 'trill') from f0 0.9 up to f0 1.3 (1.15 'rasp') at
0.3 of its length and down to f0 0.75 (a 'trill' starts at 0.7, 0.85 at 0.45, rises to 1.45), with a vibrato (6 Hz, f0
0.02; 'rasp' 9 Hz, 0.05), f0 = 480 Hz x pitch (x 1.75 for a kitten); an envelope up to 0.35 in 0.05 s, held to 0.6 of
the length, then an exponential fall; three band-pass formants i -> a -> o (350/900/550 Hz q 6, 2300/1400/900 q 8 gain
0.6, 3200/2800/2500 q 10 gain 0.25; x 1.6 for a kitten) summed; 'trill' adds a 28 Hz flutter over the first half and
'rasp' a 2600 Hz band-pass noise. The web draws the length per meow (0.55 - 0.9 s, 'rasp' 0.95 - 1.3, a kitten 0.28 -
0.42): baked at the middle of that range; the game varies the pitch per meow with PitchMultiplier (pitch x 0.92 - 1.08,
src/cat.js behave), which also scales the length a little. Gains: out 0.9, 'rasp' 1.15, 'trill' 0.75, a kitten 0.6.
Not baked: the master gain, the room send and the panner (the Effects class and the storage attenuation, as the pony).
TRANSCRIBED is the SHA-256 of the web body; build() refuses to bake when src/audio.js's meow differs.
"""
import hashlib
import math
from pathlib import Path

from lift_audio import Mix, SAMPLE_RATE, write

FOLDER = "/Game/Lunden/Generated/IndoorCats/Audio"
SPEC_TAG = "Lunden.CatAudioSpec"
SPEC = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
TRANSCRIBED = "a33e5a412c9845e6fa8b49a71485c3ffc743187ec9d0f8e7051d210c2eecde49"  # src/audio.js meow(), to its closing "},"
VOICES = ("ordinary", "rasp", "trill", "kitten")  # export-indoor-cats.js VOICES
FORMANTS = ((350, 900, 550, 6, 1.0), (2300, 1400, 900, 8, 0.6), (3200, 2800, 2500, 10, 0.25))


def web_body(repo):
    text = (repo / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("  meow(pos, pitch = 1, voice = null) {")
    return text[start:text.index("\n  },", start)]


def ramp(points, t):
    """A piecewise linear AudioParam: [(time, value), ...]."""
    if t <= points[0][0]:
        return points[0][1]
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / max(t1 - t0, 1e-9)
    return points[-1][1]


def bandpass_swept(x, points, q):
    """A band-pass whose centre follows `points` (k-rate, per 128 samples), the Web Audio biquad's coefficients."""
    y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for start in range(0, len(x), 128):
        hz = ramp(points, start / SAMPLE_RATE)
        w0 = math.tau * hz / SAMPLE_RATE
        c, alpha = math.cos(w0), math.sin(w0) / (2 * q)
        a0 = 1 + alpha
        for v in x[start:start + 128]:
            o = (alpha * v - alpha * x2 + 2 * c * y1 - (1 - alpha) * y2) / a0
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
    return y


def bake(voice):
    """The float samples (-1..1) of sfx.meow at pitch 1 in `voice`, out()'s gain included."""
    kit, rasp, trill = voice == "kitten", voice == "rasp", voice == "trill"
    gain = 1.15 if rasp else 0.75 if trill else 0.6 if kit else 0.9
    dur = 0.95 + 0.35 / 2 if rasp else 0.28 + 0.14 / 2 if kit else 0.55 + 0.35 / 2
    f0 = 480 * (1.75 if kit else 1)
    if trill:
        freq = [(0, f0 * 0.7), (dur * 0.45, f0 * 0.85), (dur, f0 * 1.45)]
    else:
        freq = [(0, f0 * 0.9), (dur * 0.3, f0 * (1.15 if rasp else 1.3)), (dur, f0 * 0.75)]
    vib_hz, vib = (9, f0 * 0.05) if rasp else (6, f0 * 0.02)
    n = round((dur + 0.05) * SAMPLE_RATE)
    m = Mix(dur + 0.06, 2938 + VOICES.index(voice))
    source, phase = [], 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        hz = ramp(freq, t) + vib * math.sin(math.tau * vib_hz * t)
        if trill:  # triangle
            v = 2 / math.pi * math.asin(math.sin(phase))
            v *= 0.6 + (ramp([(0, 0.45), (dur * 0.5, 0.0)], t)) * math.sin(math.tau * 28 * t)  # the rolled r
        else:  # band-limited sawtooth
            top = max(1, min(int(SAMPLE_RATE / 2 / max(hz, 1)), 24))
            v = sum(math.sin(phase * k) / k for k in range(1, top + 1)) * (2 / math.pi)
        if t < 0.05:
            env = 0.35 * t / 0.05
        elif t < dur * 0.6:
            env = 0.35
        else:
            env = 0.35 * (0.0001 / 0.35) ** min(1.0, (t - dur * 0.6) / (dur * 0.4))
        source.append(v * env)
        phase += math.tau * hz / SAMPLE_RATE
    fk = 1.6 if kit else 1.0
    for a, b, c, q, g in FORMANTS:
        shaped = bandpass_swept(source, [(0, a * fk), (dur * 0.35, b * fk), (dur, c * fk)], q)
        for i, v in enumerate(shaped[:len(m.out)]):
            m.out[i] += v * g
    if rasp:  # hoarse
        m.noise(0, dur, "bandpass", 2600, 1.5, 0.12, attack=0.05)
    return [v * gain for v in m.out]


def build(project):
    """{voice: SoundWave} (Effects class, storage attenuation)."""
    import unreal as u
    from tap_audio import EFFECTS
    import storage_audio

    body = hashlib.sha256(web_body(project.parents[1]).encode()).hexdigest()
    if body != TRANSCRIBED:
        raise RuntimeError("src/audio.js sfx.meow changed: transcribe it again in cat_audio.py (#2938)")
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    storage_audio.build(project)
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    attenuation = assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage")
    staging = project / "Saved" / "LundenCatAudio"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = {}
    for voice in VOICES:
        name = "SW_LundenCatMeow" + voice.capitalize()
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = staging / (name + ".wav")
            write(wav, bake(voice))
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
            assets.set_metadata_tag(sound, SPEC_TAG, SPEC)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds[voice] = sound
    return sounds
