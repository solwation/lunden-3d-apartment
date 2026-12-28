"""#2951: compare the baked pony sounds (python/pony_voice_audio.py) with the web's own src/audio.js ponySound / sfx.nicker.

    python3 tools/unreal-engine/tests/pony-voice-compare.py <dir with web_<kind>.f32 from pony-voice-browser.cjs> [out.json]

Peak and RMS (dB against the web), the envelope (RMS in 10 ms windows, correlation and largest gap in dB over the part
above -40 dB) and the spectral centroid, as landing-audio-compare.py (#2719) measures. The web draws fresh noise, so the
waves can only match in level, length, envelope and spectrum. Limits: level within 1.5 dB, envelope r >= 0.9, centroid
within 15 %.
"""
import json
import math
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import pony_voice_audio  # noqa: E402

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
    gains = {"snort": 1, "nicker": 0.9, "whinny": 1, "step": 0.8, "shuffle": 0.6, "tear": 0.5}  # PONY_VOICE.gain
    rows, problems = {}, []
    for kind in pony_voice_audio.BAKED:
        raw = (src / f"web_{kind}.f32").read_bytes()
        row = rows[kind] = compare(list(struct.unpack(f"<{len(raw) // 4}f", raw)), pony_voice_audio.bake(kind, 1.08, gains))
        problems += [f"{kind}.{k}" for k, bad in (("rmsDb", abs(row["rmsDb"]) > 1.5), ("envelopeCorrelation", row["envelopeCorrelation"] < 0.9),
                                                  ("centroid", abs(row["centroidOursHz"] / row["centroidWebHz"] - 1) > 0.15)) if bad]
    text = json.dumps({**rows, "problems": problems}, indent=1)
    print(text)
    if len(argv) > 1:
        Path(argv[1]).write_text(text + "\n", encoding="utf-8")
    return 1 if problems else 0


sys.exit(main(sys.argv[1:]))
