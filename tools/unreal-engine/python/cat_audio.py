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

#2938 purr(pos, dur, pitch, voice) at out(pos, 1.1; 'rasp' 1.4, a kitten 0.7): looping white noise through a low-pass (260 Hz
x pitch, 'rasp' 420; Q 1) and an amplitude LFO (0.5 + 0.5 x a 26 Hz sawtooth, 'rasp' a 21 Hz square; x pitch, a kitten's
pitch x 1.45), an envelope of 1.6 s breaths (0.5 at 0.15 s, 0.25 at 0.75, 0.9 at 0.95, 0.35 at 1.55) ramped to 0 at `dur`;
'trill' adds a triangle chirp (560 -> 880 Hz x pitch, 0.14 s, gain 0.07) at 0.6 s and every 1.1 - 1.6 s (seeded here) until
dur - 0.3. Baked at pitch 1 for each voice and each length the game asks for (PURR_SECONDS: petted, after a fish finger,
one renewal in the arms); the game plays it at the cat's coat x breed pitch, which also stretches it a little.
hiss(pos, pitch) at out(pos, 1): a 0.9 s high-pass noise (2800 Hz, gain 0.35, attack 0.04), a 0.7 s band-pass noise (5200 Hz,
Q 2, gain 0.2, attack 0.03) and from 0.55 s a 0.45 s sawtooth growl 210 -> 160 Hz (gain 0.08). Baked once at pitch 1 (the
pitch moves only the growl on the web; the game plays it at pitch 1). PURR_TRANSCRIBED / HISS_TRANSCRIBED guard those bodies.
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
PURR_TRANSCRIBED = "b7b8bd8b1b522dc6ef6ac8dc2b0401b185aa171c67fad1d349849cd93ed358a6"  # src/audio.js purr()
HISS_TRANSCRIBED = "ca6ca6865027d6a7a1c81575d1c07ea28e2645dd23dfa036bbd1fc5c3019bf09"  # src/audio.js hiss()
PURR_SECONDS = {"Pet": 4.5, "Fish": 3.0, "Carry": 3.2}  # src/cat.js PET_TIME, updateFish's 3, MIELE.carryPurr (the export's `purr`)
FORMANTS = ((350, 900, 550, 6, 1.0), (2300, 1400, 900, 8, 0.6), (3200, 2800, 2500, 10, 0.25))


def web_body(repo, signature="  meow(pos, pitch = 1, voice = null) {"):
    text = (repo / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index(signature)
    return text[start:text.index("\n  },", start)]


def bake_purr(voice, dur):
    """The float samples of sfx.purr(pos, dur, 1, voice), out()'s gain included (#2938)."""
    from lift_audio import biquad
    kit, rasp, trill = voice == "kitten", voice == "rasp", voice == "trill"
    pitch = 1.45 if kit else 1.0
    gain = 1.4 if rasp else 0.7 if kit else 1.1
    m = Mix(dur + 0.1, 29380 + VOICES.index(voice) * 10 + round(dur * 10))
    n = len(m.out)
    white = [m.rng.uniform(-1, 1) for _ in range(n)]
    low = biquad(white, "lowpass", (420 if rasp else 260) * pitch, 1.0)
    lfo_hz = (21 if rasp else 26) * pitch
    env = [(0.0, 0.0)]
    b = 0
    while b * 1.6 < dur:
        t0 = b * 1.6
        env += [(t0 + 0.15, 0.5), (t0 + 0.75, 0.25), (t0 + 0.95, 0.9), (t0 + 1.55, 0.35)]
        b += 1
    env.append((dur, 0.0))
    env.sort(key=lambda p: p[0])  # (the AudioParam's events in time order)
    for i in range(n):
        t = i / SAMPLE_RATE
        ph = (t * lfo_hz) % 1.0
        lfo = (1.0 if ph < 0.5 else -1.0) if rasp else (2 * ((ph + 0.5) % 1.0) - 1)
        m.out[i] = low[i] * (0.5 + 0.5 * lfo) * ramp(env, t)
    if trill:  # little mrrp chirps
        c = 0.6
        while c < dur - 0.3:
            triangle(m, c, 0.14, 560 * pitch, 880 * pitch, 0.07)
            c += 1.1 + m.rng.random() * 0.5
    return [v * gain for v in m.out]


def triangle(m, start, duration, first, last, gain, wave="triangle"):
    """tone(): an oscillator (triangle or sawtooth) gliding exponentially, its gain falling exponentially to 0.0001."""
    offset, phase = round(start * SAMPLE_RATE), 0.0
    for i in range(min(round(duration * SAMPLE_RATE), len(m.out) - offset)):
        t = i / SAMPLE_RATE
        f = (phase / math.tau) % 1.0
        v = 4 * abs(f - 0.5) - 1 if wave == "triangle" else 2 * ((f + 0.5) % 1.0) - 1
        m.out[offset + i] += v * gain * (0.0001 / gain) ** (t / duration)
        phase += math.tau * first * (last / first) ** (t / duration) / SAMPLE_RATE


def bake_hiss():
    """The float samples of sfx.hiss(pos, 1) (#2938)."""
    m = Mix(1.05, 2939)
    m.noise(0, 0.9, "highpass", 2800, 1.0, 0.35, attack=0.04)
    m.noise(0, 0.7, "bandpass", 5200, 2.0, 0.2, attack=0.03)
    triangle(m, 0.55, 0.45, 210, 160, 0.08, wave="sawtooth")
    return m.out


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
    """{voice: SoundWave} (Effects class, storage attenuation); #2938: also {"purr": {(length, voice): SoundWave}, "hiss": SoundWave}
    under the keys "purr" and "hiss"."""
    import unreal as u
    from tap_audio import EFFECTS
    import storage_audio

    repo = project.parents[1]
    for signature, want, what in (("  meow(pos, pitch = 1, voice = null) {", TRANSCRIBED, "meow"),
                                  ("  purr(pos, dur = 4, pitch = 1, voice = null) {", PURR_TRANSCRIBED, "purr"),
                                  ("  hiss(pos, pitch = 1) {", HISS_TRANSCRIBED, "hiss")):
        if hashlib.sha256(web_body(repo, signature).encode()).hexdigest() != want:
            raise RuntimeError(f"src/audio.js sfx.{what} changed: transcribe it again in cat_audio.py (#2938)")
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

    def wave(name, samples):
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != SPEC:
            wav = staging / (name + ".wav")
            write(wav, samples())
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
        return sound

    for voice in VOICES:
        sounds[voice] = wave("SW_LundenCatMeow" + voice.capitalize(), lambda v=voice: bake(v))
    sounds["purr"] = {(kind, voice): wave(f"SW_LundenCatPurr{kind}{voice.capitalize()}", lambda v=voice, d=dur: bake_purr(v, d))
                      for kind, dur in PURR_SECONDS.items() for voice in VOICES}
    sounds["hiss"] = wave("SW_LundenCatHiss", bake_hiss)
    return sounds
