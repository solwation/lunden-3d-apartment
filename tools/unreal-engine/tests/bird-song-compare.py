"""#2345: compare the baked songbird phrases (bird_song.bake, the waves Unreal imports) with the web's own sfx.birdCall.

    python3 tools/unreal-engine/tests/bird-song-compare.py <web render dir (bird-song-browser.cjs)> [out.json] [--calls]

--calls: the gulls' and corvids' calls (audio-params.json birdCalls, each kind at its own level).

Pure Python (no numpy). The web render starts 0.02 s late (audio.js t0 = currentTime + 0.02): both are aligned on their
first sample above 1e-4. Per phrase: the RMS level (dB), the correlation of the 5 ms RMS envelopes and of the 10 ms
zero-crossing rates (the pitch track) over the part where the web phrase is within 30 dB of its peak. Fails when the level
differs by more than LEVEL_DB, the envelope correlation is below MIN_R, or the pitch track's is and the median relative
error of the autocorrelation f0 of the same frames is above MAX_F0 (#2345: sawtooth and square calls).
"""
import json
import math
from pathlib import Path
import struct
import sys
import types

sys.modules.setdefault("unreal", types.SimpleNamespace())  # bird_song.bake needs no editor
sys.modules.setdefault("player_parts", types.SimpleNamespace())
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import bird_song  # noqa: E402

RATE = 48000
LEVEL_DB, MIN_R = 0.5, 0.95
MAX_F0 = 0.02  # #2345: when the zero-crossing track does not correlate, the median relative error of the autocorrelation f0


def f0(chunk, lo=18, hi=160):
    """The fundamental (Hz) of a frame: the lag in lo..hi samples (2.7 kHz..300 Hz) with the largest autocorrelation."""
    n = len(chunk) - hi
    best, lag = -1.0, lo
    for k in range(lo, hi):
        r = sum(chunk[i] * chunk[i + k] for i in range(n))
        if r > best:
            best, lag = r, k
    return RATE / lag


def onset(x):
    return next(i for i, v in enumerate(x) if abs(v) > 1e-4)


def frames(x, n, f):
    return [f(x[i:i + n]) for i in range(0, len(x) - n, n)]


def rms(chunk):
    return math.sqrt(sum(v * v for v in chunk) / len(chunk))


def zcr(chunk):
    return sum(1 for a, b in zip(chunk, chunk[1:]) if (a < 0) != (b < 0)) / len(chunk) * RATE / 2


def corr(a, b):
    n = min(len(a), len(b))
    a, b = a[:n], b[:n]
    ma, mb = sum(a) / n, sum(b) / n
    sab = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    sa, sb = math.sqrt(sum((x - ma) ** 2 for x in a)), math.sqrt(sum((y - mb) ** 2 for y in b))
    return sab / (sa * sb) if sa and sb else 1.0


def main():
    args = [a for a in sys.argv[1:] if a != "--calls"]
    web_dir = Path(args[0])
    P = json.loads((Path(__file__).resolve().parents[1] / "audio-params.json").read_text(encoding="utf-8"))
    if "--calls" in sys.argv:
        C = P["birdCalls"]
        B = {"species": C["kinds"], "variants": C["variants"], "levels": C["levels"]}
    else:
        B = dict(P["birdSong"], levels=[P["birdSong"]["level"]] * len(P["birdSong"]["species"]))
    rows, bad = {}, []
    for s, species in enumerate(B["species"]):
        for k, call in enumerate(B["variants"][s]):
            name = f"{species}_{k}"
            raw = (web_dir / f"web_{name}.f32").read_bytes()
            web = list(struct.unpack(f"<{len(raw) // 4}f", raw))
            baked = bird_song.bake(call, B["levels"][s])
            web, baked = web[onset(web):], baked[onset(baked):]
            n = min(len(web), len(baked))
            web, baked = web[:n], baked[:n]
            ew, eb = frames(web, 240, rms), frames(baked, 240, rms)
            top = max(ew)
            keep = [i for i, v in enumerate(ew) if v > top * 10 ** (-30 / 20)]
            env_r = corr([ew[i] for i in keep], [eb[i] for i in keep])
            zw, zb = frames(web, 480, zcr), frames(baked, 480, zcr)
            loud = [i for i in range(min(len(zw), len(zb))) if rms(web[i * 480:(i + 1) * 480]) > top * 10 ** (-20 / 20)]
            pitch_r = corr([zw[i] for i in loud], [zb[i] for i in loud])
            level = 20 * math.log10(rms(baked) / rms(web))
            rows[name] = {"webRmsDb": round(20 * math.log10(rms(web)), 2), "levelDiffDb": round(level, 3),
                          "envelopeR": round(env_r, 4), "pitchR": round(pitch_r, 4), "seconds": round(n / RATE, 3)}
            pitch_ok = pitch_r >= MIN_R
            if not pitch_ok:  # a harmonic-rich call (sawtooth, square): its zero crossings follow the harmonics, not f0
                errs = sorted(abs(f0(baked[i * 480:(i + 1) * 480 + 160]) / f0(web[i * 480:(i + 1) * 480 + 160]) - 1) for i in loud
                              if (i + 1) * 480 + 160 <= n)
                rows[name]["f0MedianError"] = round(errs[len(errs) // 2], 4) if errs else None
                pitch_ok = bool(errs) and errs[len(errs) // 2] <= MAX_F0
            if abs(level) > LEVEL_DB or env_r < MIN_R or not pitch_ok:
                bad.append(name)
            print(name, rows[name])
    out = {"phrases": rows, "failures": bad, "limits": {"levelDb": LEVEL_DB, "minR": MIN_R, "maxF0Error": MAX_F0}}
    if len(args) > 1:
        Path(args[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    if bad:
        raise SystemExit(f"bird-song-compare: {len(bad)} phrases differ from the web: {bad}")
    print(f"bird-song-compare: {len(rows)} phrases match the web (level within {LEVEL_DB} dB, envelope and pitch r >= {MIN_R})")


main()
