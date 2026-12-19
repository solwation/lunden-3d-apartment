"""#3035: a diver's sounds from src/audio.js, baked into mono waves for BP_LundenRiverSwim (river_dive.py), and the mix that
muffles everything under the water.

All of them are 2D on the web (out(null, gain): no panner), so they are 2D here, in the Effects class:
  * sfx.bubbles(n, k): a soft low gurgle and n short upward blips (out 0.9 x k). Baked for n = 2 … 6 at k = 1; the dive's
    entry plays n = 6 at full level, the bubbles every SWIM.air.look.bubbles s play n = 2 … 5 at VolumeMultiplier 0.7;
  * sfx.heartbeat(k): lub-dub, louder and tighter towards the end (out 0.55 + 0.45 k, gap 0.2 - 0.07 k). Baked at
    k = 0, 0.25 … 1; the nearest is played;
  * sfx.gasp(): a breathy inhale sweeping up (with a little triangle voice), then a shorter breath out;
  * sfx.drown(): the last breath in a rush of bubbles with a choked falling sawtooth groan;
  * sfx.swimStroke(under): the stroke's swish (#1951), at the surface (with a little spray) and under it (out
    SWIM.kick.sound.gain, x .under under the surface).
setMuffled (everything through a 900 Hz low-pass under the water) is SM_LundenUnderwater: a SoundMix whose adjuster puts a
SWIM.air.look.muffle Hz low-pass on SC_LundenMaster and its children, pushed while under and popped at the surface.

The synthesis is lift_audio.py's (noise = white noise through the Web Audio biquad with a linear attack and an exponential
release; tone = an exponential glide with the same release), plus the triangle and sawtooth oscillators and the
exponential filter sweeps these sounds use. The web draws fresh noise and random blips; Unreal plays fixed draws (seeded).
"""
import hashlib
import math
from pathlib import Path
import random

from lift_audio import SAMPLE_RATE, biquad, release, write

FOLDER = "/Game/Lunden/Generated/DiveAudio"
MIX = FOLDER + "/SM_LundenUnderwater"
MASTER = "/Game/Lunden/Audio/SC_LundenMaster"
SPEC_TAG = "Lunden.DiveAudioSpec"
BUBBLE_COUNTS = (2, 3, 4, 5, 6)
HEART_K = (0.0, 0.25, 0.5, 0.75, 1.0)


def _spec(muffle, kick):
    text = Path(__file__).read_bytes().replace(b"\r\n", b"\n") + repr((muffle, kick)).encode()
    return hashlib.sha256(text).hexdigest()


class Voice:
    def __init__(self, seconds, seed):
        self.out = [0.0] * round(seconds * SAMPLE_RATE)
        self.rng = random.Random(seed)

    def _add(self, start, samples):
        offset = round(start * SAMPLE_RATE)
        for i, v in enumerate(samples[:max(0, len(self.out) - offset)]):
            self.out[offset + i] += v

    def noise(self, start, duration, kind="bandpass", hz=1000, q=1.0, gain=1.0, attack=0.005, to_hz=None, gain_out=1.0):
        """audio.js noise(); `to_hz`: exponentialRampToValueAtTime of the filter's frequency over the sound (k-rate)."""
        n = round(duration * SAMPLE_RATE)
        white = [self.rng.uniform(-1, 1) for _ in range(n)]
        filtered = biquad(white, kind, hz, q) if to_hz is None else _sweep(white, kind, hz, to_hz, q, duration)
        self._add(start, [v * release(i / SAMPLE_RATE, attack, duration, gain) * gain_out for i, v in enumerate(filtered)])

    def tone(self, start, duration, first, last=None, gain=0.5, kind="sine", gain_out=1.0):
        """audio.js tone(): an oscillator gliding exponentially from `first` to `last`, its gain released to 0.0001."""
        last = first if last is None else last
        phase, samples = 0.0, []
        for i in range(round(duration * SAMPLE_RATE)):
            t = i / SAMPLE_RATE
            p = phase % 1.0
            if kind == "sine":
                wave = math.sin(math.tau * p)
            elif kind == "triangle":  # (the Web Audio waves start at 0 and rise)
                wave = 4 * p if p < 0.25 else (2 - 4 * p if p < 0.75 else 4 * p - 4)
            else:
                wave = 2 * ((p + 0.5) % 1.0) - 1
            samples.append(wave * gain * (0.0001 / gain) ** (t / duration) * gain_out)
            phase += first * (last / first) ** (t / duration) / SAMPLE_RATE
        self._add(start, samples)


def _sweep(x, kind, first, last, q, duration):
    """A biquad whose frequency glides exponentially from `first` to `last` over `duration` (recomputed every 128 samples)."""
    y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for start in range(0, len(x), 128):
        t = start / SAMPLE_RATE
        hz = first * (last / first) ** min(1.0, t / duration)
        w0 = math.tau * hz / SAMPLE_RATE
        c, s = math.cos(w0), math.sin(w0)
        if kind == "bandpass":
            alpha = s / (2 * q)
            b0, b1, b2 = alpha, 0.0, -alpha
        else:
            alpha = s / (2 * 10 ** (q / 20))
            b0 = b2 = (1 - c) / 2 if kind == "lowpass" else (1 + c) / 2
            b1 = 2 * b0 if kind == "lowpass" else -2 * b0
        a0, a1, a2 = 1 + alpha, -2 * c, 1 - alpha
        for v in x[start:start + 128]:
            o = (b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
    return y


def bake(effect, kick=None):
    """The float samples (-1..1) of one effect, the web's out() gain included."""
    if effect.startswith("Bubbles"):  # sfx.bubbles(n): out 0.9
        n = int(effect[7:])
        m = Voice(0.62 + n * 0.085, 1949 + n)
        m.noise(0, 0.5, "lowpass", 320, 0.8, 0.22, 0.08, gain_out=0.9)
        for i in range(n):
            m.tone(i * 0.085 + m.rng.random() * 0.05, 0.07 + m.rng.random() * 0.04, 260 + m.rng.random() * 220,
                   620 + m.rng.random() * 420, 0.16, gain_out=0.9)
        return m.out
    if effect.startswith("Heart"):  # sfx.heartbeat(k): out 0.55 + 0.45 k
        k = int(effect[5:]) / 100
        d, gap = 0.55 + 0.45 * k, 0.2 - 0.07 * k
        m = Voice(gap + 0.2, 1950)
        m.tone(0, 0.14, 78, 42, 0.9, gain_out=d)
        m.noise(0, 0.06, "lowpass", 260, gain=0.35, gain_out=d)
        m.tone(gap, 0.12, 92, 50, 0.65, gain_out=d)
        m.noise(gap, 0.05, "lowpass", 320, gain=0.25, gain_out=d)
        return m.out
    if effect == "Gasp":  # sfx.gasp(): starts 0.05 s on, out 0.9
        m = Voice(1.45, 1951)
        t = 0.05
        m.noise(t, 0.75, "bandpass", 700, 1.4, 0.5, 0.4, to_hz=2600, gain_out=0.9)
        m.noise(t + 0.85, 0.5, "bandpass", 1700, 1.4, 0.22, 0.08, to_hz=800, gain_out=0.9)
        m.tone(t, 0.6, 210, 330, 0.07, "triangle", gain_out=0.9)
        return m.out
    if effect == "Drown":  # sfx.drown(): out 1
        m = Voice(1.4, 1952)
        m.noise(0, 1.3, "lowpass", 420, 0.9, 0.5, 0.05)
        m.tone(0, 1.1, 150, 62, 0.16, "sawtooth")
        for i in range(14):
            m.tone(0.05 + i * 0.075 + m.rng.random() * 0.04, 0.09, 520 - i * 22 + m.rng.random() * 120,
                   880 - i * 30 + m.rng.random() * 200, 0.17 * (1 - i / 18))
        return m.out
    if effect.startswith("Stroke"):  # sfx.swimStroke(under): out SWIM.kick.sound.gain (x .under under the water)
        under = effect == "StrokeUnder"
        d = kick["sound"]["gain"] * (kick["sound"]["under"] if under else 1)
        f0, f1 = (520, 190) if under else (1500, 480)
        m = Voice(0.5, 1953 + under)
        # (the band-pass glides to f1 over 0.4 s and stays there for the rest of the 0.42 s sound)
        m.noise(0, 0.42, "bandpass", f0, 0.8, 0.5, 0.07, to_hz=f1, gain_out=d)
        m.noise(0, 0.3, "lowpass", 260 if under else 420, 0.7, 0.3, 0.05, gain_out=d)
        if not under:
            for i in range(2):
                m.noise(0.05 + i * 0.07 + m.rng.random() * 0.03, 0.05, "highpass", 3200, gain=0.06, gain_out=d)
        return m.out
    raise ValueError(effect)


def names():
    return ([f"Bubbles{n}" for n in BUBBLE_COUNTS] + [f"Heart{round(k * 100):03d}" for k in HEART_K]
            + ["Gasp", "Drown", "Stroke", "StrokeUnder"])


def build(project, muffle_hz, kick):
    """The waves (Effects class, 2D) and the muffling mix. Returns {effect: SoundWave, "Mix": SoundMix}."""
    import unreal as u
    from tap_audio import EFFECTS

    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    spec = _spec(muffle_hz, kick)
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    staging = project / "Saved" / "LundenDiveAudio"
    staging.mkdir(parents=True, exist_ok=True)
    out = {}
    for effect in names():
        name = "SW_LundenDive" + effect
        path = FOLDER + "/" + name
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(effect, kick))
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
            assets.set_metadata_tag(sound, SPEC_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        out[effect] = sound
    master = assets.load_asset(MASTER)
    if not master:
        raise RuntimeError(f"Missing sound class {MASTER} (build_audio.py)")
    mix = assets.load_asset(MIX) if assets.does_asset_exist(MIX) else None
    if not mix:
        mix = tools.create_asset(MIX.rsplit("/", 1)[1], FOLDER, u.SoundMix, u.SoundMixFactory())
    adjuster = u.SoundClassAdjuster()
    adjuster.set_editor_property("sound_class_object", master)
    adjuster.set_editor_property("volume_adjuster", 1.0)
    adjuster.set_editor_property("pitch_adjuster", 1.0)
    adjuster.set_editor_property("low_pass_filter_frequency", float(muffle_hz))
    adjuster.set_editor_property("apply_to_children", True)
    mix.set_editor_property("sound_class_effects", [adjuster])
    mix.set_editor_property("fade_in_time", 0.0)   # (the web switches its filter in at once)
    mix.set_editor_property("fade_out_time", 0.0)
    assets.set_metadata_tag(mix, SPEC_TAG, spec)
    if not assets.save_loaded_asset(mix, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + MIX)
    out["Mix"] = mix
    return out
