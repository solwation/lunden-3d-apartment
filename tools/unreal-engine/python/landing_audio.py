"""#2719: the landing thud and the "Aj!" of src/audio.js, baked into mono waves for BPC_LundenLanding (build_landing.py).

sfx.landing(k): a sine body gliding from 90 + 30 (1 - k) Hz to 35 Hz over 0.12 + 0.2 k s at 0.5 + 0.5 k, low-passed noise
(500 + 400 k Hz, Q 1 dB) over 0.08 + 0.15 k s at 0.3 + 0.5 k, above k 0.5 a band-passed rustle (1800 Hz, Q 0.6) at
0.12 k from 20 ms; out(null, 0.4 + 0.6 k). src/fall.js plays it at k = min(1, (drop - soft) / (hurt - soft)) x 0.5 for an
ordinary soft landing and at 1 for a hurt; the waves are baked at K_STEPS (the component picks the nearest).
sfx.ouch(): 120 ms after the hit a band-limited sawtooth 260 -> 330 Hz (linear, 70 ms) -> 190 Hz (exponential, at 0.55 s),
its gain 0 -> 0.45 (30 ms), 0.4 from 0.3025 s and exponentially to 0.0001 at 0.55 s, through three band-passes gliding from
the formants of [a] to [j] (800 -> 300 Hz Q 5, 1300 -> 2300 Hz Q 8 at 0.8, 2600 -> 3000 Hz Q 10 at 0.35; held to 0.22 s,
linear to 0.4125 s); out(null, 0.9). Not baked: the master gain (the component's MasterGain, as the footsteps) and the
room send. The synthesis follows the Web Audio graph sample by sample at 48 kHz with lift_audio.py's primitives (the
spec's biquad coefficients, k-rate parameter changes per 128 samples); the web draws fresh noise, so only the noise's
statistics can match.

Both functions are transcribed by hand; landing-params.json carries the SHA-256 of the web bodies and build_landing.py
refuses to build when they differ from TRANSCRIBED (re-transcribe, then update the hashes).
"""
import math

from lift_audio import Mix, SAMPLE_RATE, saw_table, write  # noqa: F401 (write is re-exported for the builder)

K_STEPS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 1.0)
TRANSCRIBED = {"landing": "91114d42e23312fe9bf38a98386e021254bb70875e1de5780c8296e27328a935",
               "ouch": "7a9ca9db3de43f61fdd758aafd72377fd13b7922302f2f8dede82ce64ff33529"}
OUCH_DELAY, OUCH_DUR = 0.12, 0.55
WAVE_SCALE = 0.5  # the waves are stored at half level (sfx.landing(1) peaks just over 1); the component plays them x 2
SAW330 = None


def landing(k):
    body, rumble = 0.12 + 0.2 * k, 0.08 + 0.15 * k
    m = Mix(max(body, rumble, 0.27 if k > 0.5 else 0) + 0.05, 2719 + round(k * 10))
    m.tone(0, body, 90 + 30 * (1 - k), 35, 0.5 + 0.5 * k)
    m.noise(0, rumble, "lowpass", 500 + 400 * k, 1.0, 0.3 + 0.5 * k)
    if k > 0.5:
        m.noise(0.02, 0.25, "bandpass", 1800, 0.6, 0.12 * k)
    return [v * (0.4 + 0.6 * k) * WAVE_SCALE for v in m.out]


def _hz(t):
    if t < 0.07:
        return 260 + 70 * t / 0.07
    return 330 * (190 / 330) ** ((t - 0.07) / (OUCH_DUR - 0.07))


def _gain(t):
    if t < 0.03:
        return 0.45 * t / 0.03
    hold = OUCH_DUR * 0.55
    if t < hold:
        return 0.45
    return 0.4 * (0.0001 / 0.4) ** ((min(t, OUCH_DUR) - hold) / (OUCH_DUR - hold))


def _formant(x, f0, f1, q):
    """Band-pass (linear Q) whose centre is f0 until 0.4 dur, then linear to f1 at 0.75 dur (k-rate, 128 samples)."""
    a, b = OUCH_DUR * 0.4, OUCH_DUR * 0.75
    y, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
    for start in range(0, len(x), 128):
        t = start / SAMPLE_RATE
        hz = f0 if t <= a else f1 if t >= b else f0 + (f1 - f0) * (t - a) / (b - a)
        w0 = math.tau * hz / SAMPLE_RATE
        c, alpha = math.cos(w0), math.sin(w0) / (2 * q)
        a0 = 1 + alpha
        for v in x[start:start + 128]:
            o = (alpha * v - alpha * x2 + 2 * c * y1 - (1 - alpha) * y2) / a0
            x2, x1, y2, y1 = x1, v, y1, o
            y.append(o)
    return y


def ouch():
    global SAW330
    if SAW330 is None:
        SAW330 = saw_table(4096, 330.0)  # harmonics up to Nyquist at the highest pitch
    n = round((OUCH_DUR + 0.05) * SAMPLE_RATE)
    phase, src = 0.0, []
    for i in range(n):
        t = i / SAMPLE_RATE
        src.append(SAW330[int(phase * len(SAW330)) % len(SAW330)] * _gain(t))
        phase = (phase + _hz(t) / SAMPLE_RATE) % 1.0
    mixed = [0.0] * n
    for f0, f1, q, g in ((800, 300, 5, 1.0), (1300, 2300, 8, 0.8), (2600, 3000, 10, 0.35)):
        for i, v in enumerate(_formant(src, f0, f1, q)):
            mixed[i] += v * g
    return [0.0] * round(OUCH_DELAY * SAMPLE_RATE) + [v * 0.9 * WAVE_SCALE for v in mixed]


def name(k):
    return f"SW_LundenLanding{round(k * 100):03d}"
