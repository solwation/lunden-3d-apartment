"""#2632: summary of the packaged-client captures against the web's Web Audio renders.
usage: summary.py <caps dir> <web.json> <out.json>
Per step: the 280 ms window after each detected onset. Near/far use L-R (the background is
identical in both channels and the source is exactly to the left); the door case uses L+R minus
the standing background. Each walk phase gives the median step level; repeated phases are listed."""
import json, math, sys
sys.path.insert(0, __import__("os").path.dirname(__file__))
import numpy as np
import analyze as A

caps, webfile, out = sys.argv[1:4]
web = json.load(open(webfile))
db = lambda x: 20 * math.log10(x)


def steps(name, side):
    raw, t0, peer = A.load(caps, name)
    s = A.session(caps, name, side)
    bg = np.array(s["background"])
    phases = []
    for ph in peer["phases"]:
        if ph["what"] != "walk":
            continue
        a = int((ph["start"] - t0) / 1000 * A.RATE) + A.RATE // 2
        b = int((ph["end"] - t0) / 1000 * A.RATE) - A.RATE // 4
        seg = raw[a:b]
        sig = seg[:, 0] - seg[:, 1] if side else seg.sum(axis=1)
        ons, _, _ = A.onsets(sig)
        n = int(0.28 * A.RATE)
        lv, rrise = [], []
        for i in ons:
            w = slice(i * 480, i * 480 + n)
            if seg[w].shape[0] < n:
                continue
            p = float((sig[w] ** 2).mean()) - (0 if side else 4 * bg[0])
            if p > 0:
                lv.append(10 * math.log10(p))
            rrise.append(float((seg[w, 1] ** 2).mean()) - bg[1])
        phases.append({"door": ph["door"], "steps": len(lv), "medianDb": round(float(np.median(lv)), 2),
                       "iqrDb": [round(float(np.percentile(lv, 25)), 2), round(float(np.percentile(lv, 75)), 2)],
                       "rightRiseOverBackground": float(np.median(rrise)) if rrise else None})
    return {"session": name, "listenerFromRoom": s["native"]["p"], "backgroundDbPerChannel": [round(10 * math.log10(x), 1) for x in bg],
            "phases": phases}


near, far, door = steps("near-c", True), steps("near-c".replace("near", "far"), True), steps("door-c", False)
med = lambda s, d=None: float(np.mean([p["medianDb"] for p in s["phases"] if d is None or p["door"] == d]))
win = {"farVsNearDb": round(med(far) - med(near), 2), "closedVsOpenDb": round(med(door, "closed") - med(door, "open"), 2)}
# Right-channel check for the source exactly at the left: step power in R relative to L-R.
for s in (near, far):
    for p in s["phases"]:
        p["rightRiseDbRelStep"] = None if p["rightRiseOverBackground"] is None else (
            round(10 * math.log10(max(p["rightRiseOverBackground"], 1e-30)) - p["medianDb"], 1))
w = lambda k: web[k]["rms"]
webv = {"farVsNearDb": round(db(np.mean([w(f"far_{t}") for t in ("xm", "x0", "xp")])) - db(np.mean([w(f"near_{t}") for t in ("xm", "x0", "xp")])), 2),
        "closedVsOpenDb": round(db(w("door_closed")) - db(w("door_open")), 2)}
pie = json.load(open(caps + "/../pie-2335.json"))
json.dump({"windowsPackaged": win, "web": webv, "windowsPie2335": pie, "sessions": [near, far, door],
           "webRenders": {k: {"rmsDb": round(db(v["rms"]), 2), "occlusion": v.get("occlusion")} for k, v in web.items()}},
          open(out, "w"), indent=1, ensure_ascii=False)
print(json.dumps({"windowsPackaged": win, "web": webv, "windowsPie2335": pie}, indent=1))
for s in (near, far, door):
    print(s["session"], [(p["door"], p["steps"], p["medianDb"], p.get("rightRiseDbRelStep")) for p in s["phases"]])
