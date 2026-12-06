"""#2719: compare the baked landing waves (python/landing_audio.py) with the web's own sfx.landing(k) / sfx.ouch().

    python3 tools/unreal-engine/tests/landing-audio-compare.py <dir with web_*.f32 from landing-audio-browser.cjs> [out.json]

Per sound: peak and RMS (dB against the web), the envelope (RMS in 10 ms windows, correlation and largest gap in dB
over the part above -40 dB) and the spectral centroid of the whole sound. The web draws fresh noise, so the waves can
only match in level, length, envelope and spectrum; the sines and the ouch's sawtooth are deterministic. The baked
level WAVE_SCALE is undone here, as the component's Volume does.
"""
import json
import math
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import landing_audio as audio  # noqa: E402

RATE, WIN = 48000, 480


def env(x):
    return [math.sqrt(sum(v * v for v in x[i:i + WIN]) / WIN) for i in range(0, len(x) - WIN, WIN)]


def centroid(x):
    n = 8192
    x = (x + [0.0] * n)[:n]
    num = den = 0.0
    # no numpy needed: a direct DFT on a 20 Hz grid of bins up to 6 kHz
    for hz in range(20, 6000, 20):
        w = math.tau * hz / RATE
        c = s = 0.0
        for i, v in enumerate(x):
            c += v * math.cos(w * i)
            s += v * math.sin(w * i)
        p = c * c + s * s
        num += hz * p
        den += p
    return num / den if den else 0.0


def db(a, b):
    return 20 * math.log10(a / b) if a > 0 and b > 0 else float("nan")


def compare(web, ours):
    n = max(len(web), len(ours))
    web, ours = web + [0.0] * (n - len(web)), ours + [0.0] * (n - len(ours))
    ew, eo = env(web), env(ours)
    top = max(ew)
    keep = [i for i, v in enumerate(ew) if v > top * 0.01]
    a, b = [ew[i] for i in keep], [eo[i] for i in keep]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    cov = sum((p - ma) * (q - mb) for p, q in zip(a, b))
    corr = cov / math.sqrt(sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b))
    gap = max(abs(db(q, p)) for p, q in zip(a, b) if p > top * 0.03 and q > 0) if a else None
    rms = lambda x: math.sqrt(sum(v * v for v in x) / len(x))  # noqa: E731
    end = lambda e: max(keep) * WIN / RATE  # noqa: E731
    return {"peakDb": round(db(max(map(abs, ours)), max(map(abs, web))), 2), "rmsDb": round(db(rms(ours), rms(web)), 2),
            "envelopeCorrelation": round(corr, 4), "envelopeMaxGapDb": round(gap, 2), "audibleEndS": round(end(ew), 3),
            "centroidWebHz": round(centroid(web[:RATE // 2])), "centroidOursHz": round(centroid(ours[:RATE // 2]))}


def main(argv):
    src = Path(argv[0])
    rows = {}
    for k in audio.K_STEPS:
        name = f"landing{round(k * 100):03d}"
        web = list(struct.unpack(f"<{(src / f'web_{name}.f32').stat().st_size // 4}f", (src / f"web_{name}.f32").read_bytes()))
        rows[name] = compare(web, [v / audio.WAVE_SCALE for v in audio.landing(k)])
    web = list(struct.unpack(f"<{(src / 'web_ouch.f32').stat().st_size // 4}f", (src / "web_ouch.f32").read_bytes()))
    rows["ouch"] = compare(web, [v / audio.WAVE_SCALE for v in audio.ouch()])
    text = json.dumps(rows, indent=1)
    print(text)
    if len(argv) > 1:
        Path(argv[1]).write_text(text + "\n", encoding="utf-8")


main(sys.argv[1:])
