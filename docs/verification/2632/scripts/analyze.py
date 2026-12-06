"""#2632: footstep levels from a process-loopback capture of the packaged client.
usage: analyze.py <caps dir> <name> [<name> ...] -> prints JSON per session
The capture was taken with the game's own Windows session at 1e-4 (-80 dB); scale back.
Step power per phase = mean power while the peer walks minus mean power while it stands (background:
wind, outdoor bed). Steps are also counted as onsets of the 1-8 kHz envelope.
"""
import json, re, sys
import numpy as np

VOL = 1e-4
RATE = 48000


def load(caps, name):
    raw = np.fromfile(f"{caps}/{name}.wav", dtype="<f4", offset=44).reshape(-1, 2) / VOL
    tap = open(f"{caps}/{name}-tap.log", encoding="utf-8", errors="replace").read()
    t0 = int(re.search(r"captureStartUnixMs (\d+)", tap).group(1))
    peer = json.load(open(f"{caps}/{name}-peer.json"))
    # Windows clock (capture) minus WSL clock (peer timestamps), measured around the run.
    offs = [int(l.split()[0]) for l in open(f"{caps}/{name}-clock.txt") if l.strip()]
    t0 -= int(sum(offs) / len(offs))
    return raw, t0, peer


def band(x, lo, hi):
    f = np.fft.rfft(x, axis=0)
    fr = np.fft.rfftfreq(len(x), 1 / RATE)
    f[(fr < lo) | (fr > hi)] = 0
    return np.fft.irfft(f, n=len(x), axis=0)


def onsets(sig):
    hp = band(sig, 300, 8000)
    hop = 480
    env = np.sqrt(np.convolve(hp ** 2, np.ones(hop) / hop, mode="same"))[::hop]
    floor = np.median(env)
    thr = floor * 4 + 1e-12
    idx = [i for i in range(1, len(env)) if env[i] > thr and env[i - 1] <= thr]
    keep = []
    for i in idx:
        if not keep or i - keep[-1] > 25:  # at most one onset per 250 ms
            keep.append(i)
    return keep, env, floor


def session(caps, name, side=False):
    raw, t0, peer = load(caps, name)
    out = {"name": name, "native": peer.get("native"), "phases": []}
    idle_p = []
    for ph in peer["phases"]:
        a = int((ph["start"] - t0) / 1000 * RATE) + RATE // 2  # skip transition half second
        b = int((ph["end"] - t0) / 1000 * RATE) - RATE // 4
        if b <= a or b > len(raw):
            continue
        seg = raw[a:b]
        p = (seg ** 2).mean(axis=0)
        row = {"what": ph["what"], "door": ph["door"], "seconds": round((b - a) / RATE, 2),
               "powerL": float(p[0]), "powerR": float(p[1])}
        if ph["what"] == "walk":
            # The background (wind, outdoor bed) is identical in both channels; a source exactly to the
            # listener's left is only in L, so L-R isolates it. Centred sources (door) use L+R.
            sig = seg[:, 0] - seg[:, 1] if side else seg.sum(axis=1)
            ons, env, floor = onsets(sig)
            row["onsets"] = len(ons)
            row["onsetsPerSecond"] = round(len(ons) / row["seconds"], 2)
            # per-step energy: 280 ms after each onset minus background
            e = []
            for i in ons:
                s = i * 480
                w = sig[s:s + int(0.28 * RATE)]
                if len(w) == int(0.28 * RATE):
                    e.append(float((w ** 2).mean()))
            row["stepWindowPower"] = float(np.median(e)) if e else None
        if ph["what"] == "idle":
            idle_p.append(p)
        out["phases"].append(row)
    bg = np.mean(idle_p, axis=0) if idle_p else np.zeros(2)
    out["background"] = [float(bg[0]), float(bg[1])]
    for row in out["phases"]:
        if row["what"] == "walk":
            net = row["powerL"] + row["powerR"] - bg.sum()
            row["stepPower"] = float(net)
            row["stepDb"] = float(10 * np.log10(net)) if net > 0 else None
            row["snrDb"] = float(10 * np.log10((row["powerL"] + row["powerR"]) / bg.sum())) if bg.sum() > 0 else None
            row["rightFraction"] = float((row["powerR"] - bg[1]) / net) if net > 0 else None
            if row.get("stepWindowPower"):
                # side: (L-R)^2 holds the step alone; mid: (L+R)^2 minus the background's (L+R)^2 (= 4 bg for identical channels)
                row["stepWindowDb"] = float(10 * np.log10(max(row["stepWindowPower"] - (0 if side else 4 * bg[0]), 1e-30)))
            row["sideDb"] = float(10 * np.log10(max(row["powerL"] - row["powerR"] - (bg[0] - bg[1]), 1e-30)))
    return out


if __name__ == "__main__":
    caps = sys.argv[1]
    print(json.dumps([session(caps, n.lstrip("+"), n.startswith("+")) for n in sys.argv[2:]], indent=1))
