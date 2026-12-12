"""#2714: the Nerf sounds of src/audio.js, baked into mono waves for BP_LundenNerf (build_nerf.py).

sfx.nerf(pos): low-passed noise (900 Hz, Q 1 dB) over 0.05 s at 0.35, a triangle tone 260 -> 120 Hz over 0.07 s at 0.12 and a
band-passed puff (1600 Hz, Q 1) from 30 ms over 0.2 s at 0.08 (attack 20 ms); out(pos, 0.8).
sfx.pling(pos, pitch): four sines at 880 x pitch x (1, 1.26, 1.5, 2), 50 ms apart, 0.35 s each at 0.06; out(pos, 0.8). The
target plays it at pitch 2 for a bullseye and 1.2 for other rings (src/target.js hit).
sfx.splat(pos): low-passed noise (1400 Hz) over 0.12 s at 0.35 (attack 2 ms) and a sine 320 -> 90 Hz over 0.08 s at 0.15;
out(pos, 0.8).
The click (take, put, reset) is lift_audio.bake("Click"). Not baked: the master gain and the panner (BP_LundenNerf plays them at
the place with the web's inverse distance model). The web bodies' hashes are in nerf-params.json (export-nerf.mjs); build_nerf.py
refuses to build when they differ from TRANSCRIBED.
"""
import math

from lift_audio import Mix, SAMPLE_RATE, write  # noqa: F401 (write is re-exported for the builder)

TRANSCRIBED = {"playerHit": "37d7e3c1e593e5b3a7f54026dbf5c91a5018924bbc63f050cab81c25387b8dc0", "nerf": "d188bb8f875737667784c5302350d4bc16ae1cde5dc02a3ec33cafba43da7699",
               "pling": "3d26c06147294d0b5f439ff8165ce145f0e3d1f9f67e46a2691bf67af9951922",
               "splat": "66adb88e6210f013cf7712f729c6f4053d4fff80c454359de79d906f43a91b0a"}


def triangle(m, start, duration, first, last, gain):
    """OscillatorNode type 'triangle' with an exponential frequency ramp and an exponential gain ramp to 0.0001."""
    offset, phase = round(start * SAMPLE_RATE), 0.0
    for i in range(min(round(duration * SAMPLE_RATE), len(m.out) - offset)):
        t = i / SAMPLE_RATE
        tri = 4 * abs(phase - math.floor(phase + 0.5)) - 1  # -1 … 1, peak at the phase's whole numbers
        m.out[offset + i] += -tri * gain * (0.0001 / gain) ** (t / duration)
        phase += first * (last / first) ** (t / duration) / SAMPLE_RATE


def nerf():
    m = Mix(0.3, 2714)
    m.noise(0, 0.05, "lowpass", 900, 1.0, 0.35)
    triangle(m, 0, 0.07, 260, 120, 0.12)
    m.noise(0.03, 0.2, "bandpass", 1600, 1.0, 0.08, attack=0.02)
    return [v * 0.8 for v in m.out]


def pling(pitch):
    m = Mix(0.55, 2715)
    for i, k in enumerate((1, 1.26, 1.5, 2)):
        m.tone(i * 0.05, 0.35, 880 * pitch * k, None, 0.06)
    return [v * 0.8 for v in m.out]


def splat():
    m = Mix(0.17, 2716)
    m.noise(0, 0.12, "lowpass", 1400, 1.0, 0.35, attack=0.002)
    m.tone(0, 0.08, 320, 90, 0.15)
    return [v * 0.8 for v in m.out]


def player_hit():
    """sfx.playerHit (#2715, our dart hit another player): sine 880 -> 1320 Hz over 0.06 s at 0.16, then 1320 -> 1760 Hz from
    55 ms over 0.07 s at 0.12; out() at the master (no panner)."""
    m = Mix(0.15, 2717)
    m.tone(0, 0.06, 880, 1320, 0.16)
    m.tone(0.055, 0.07, 1320, 1760, 0.12)
    return m.out
