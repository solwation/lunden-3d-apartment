"""#2633: compare test_peer_occlusion.py's Windows takes with peer-occlusion-browser.cjs's Web Audio renders.

usage: peer-occlusion-compare.py <Saved/peer-occlusion dir> <web dir> <out.json>
Per case: the level (RMS over 0.75 s from the onset, as #2335), the direct sound's share above 1 kHz (first 0.25 s: what
the low-pass leaves), the tail (0.30-0.65 s share, as #2335) and the energy in later windows. Windows = median of takes.
"""
import json
from pathlib import Path
import statistics
import struct
import sys

import numpy as np

WINDOWS = ((0.10, 0.20), (0.20, 0.30), (0.30, 0.45), (0.45, 0.65), (0.65, 1.00), (1.00, 1.50), (1.50, 2.20))
LEFT = {2: (0,), 8: (0, 4, 6)}
RIGHT = {2: (1,), 8: (1, 5, 7)}


def read(path):
    raw = Path(path).read_bytes()
    pos, fmt, data = 12, None, None
    while pos < len(raw):
        tag, size = raw[pos:pos + 4], struct.unpack("<I", raw[pos + 4:pos + 8])[0]
        body = raw[pos + 8:pos + 8 + size]
        if tag == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif tag == b"data":
            data = body
        pos += 8 + size + (size & 1)
    code, channels, rate, _, _, bits = fmt
    if code == 3:
        x = np.frombuffer(data, dtype="<f4").astype(np.float64)
    elif bits == 16:
        x = np.frombuffer(data, dtype="<i2") / 32768.0
    else:
        raise ValueError(f"{path}: unsupported format {fmt}")
    return x.reshape(-1, channels), rate


def measure(path):
    x, rate = read(path)
    ch = x.shape[1]
    left = x[:, list(LEFT[ch])].sum(axis=1) if ch == 8 else x[:, 0]
    right = x[:, list(RIGHT[ch])].sum(axis=1) if ch == 8 else x[:, 1]
    power = (x ** 2).sum(axis=1)
    peak = np.abs(x).max()
    if not peak:
        raise ValueError(f"{path}: silent")
    first = int(np.argmax(np.abs(x).max(axis=1) >= peak * 0.01))
    p = power[first:]
    n75 = int(0.75 * rate)
    total75 = p[:n75].sum()
    direct = int(0.25 * rate)
    mono = (left + right)[first:first + direct]
    spec = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
    freqs = np.fft.rfftfreq(len(mono), 1 / rate)
    bands = {f"{lo}-{hi}": float(spec[(freqs >= lo) & (freqs < hi)].sum() / spec.sum())
             for lo, hi in ((0, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000), (8000, 24000))}
    out = {"rms": float(np.sqrt(total75 / (2 * n75))),
           "above1kHz": float(spec[freqs >= 1000].sum() / spec.sum()),
           "centroidHz": float((spec * freqs).sum() / spec.sum()),
           "bands": bands,
           "rightFraction": float((right[first:first + n75] ** 2).sum() /
                                  ((left[first:first + n75] ** 2).sum() + (right[first:first + n75] ** 2).sum())),
           "tailFraction": float(p[int(0.30 * rate):int(0.65 * rate)].sum() / total75)}
    out["windows"] = [float(p[int(a * rate):int(b * rate)].sum() / total75) if len(p) >= int(b * rate) else None
                      for a, b in WINDOWS]
    return out


def median(rows):
    keys = [k for k in rows[0] if k not in ("bands", "windows")]
    out = {k: statistics.median(r[k] for r in rows) for k in keys}
    out["bands"] = {b: statistics.median(r["bands"][b] for r in rows) for b in rows[0]["bands"]}
    out["windows"] = [statistics.median(r["windows"][i] for r in rows) if all(r["windows"][i] is not None for r in rows)
                      else None for i in range(len(WINDOWS))]
    return out


def db(a, b):
    return 20 * np.log10(a / b)


def main(native_dir, web_dir, output):
    params = json.loads((native_dir / "render-params.json").read_text())
    web_occ = json.loads((web_dir / "web-occlusion.json").read_text())
    result = {"windows": WINDOWS, "cases": {}}
    for case, row in params.items():
        takes = sorted(native_dir.glob(f"{case}_[0-9].wav"))
        native = median([measure(t) for t in takes]) if takes else None
        boosted = bool(row.get("boost"))  # a room-tail take at raised step volume: only its ratios (tail, windows) count;
        # Unreal caps the voice's volume below the requested boost (the takes peak about 9 dB under it, unclipped)
        web_file = web_dir / f"{case}_web.wav"
        if case.startswith(("old_", "scale")):  # the pre-#2633 Unreal room; its web counterpart is zone_<zone>
            web_file = web_dir / f"zone_{case.split('_', 1)[1]}_web.wav"
        web = measure(web_file) if web_file.exists() else None
        entry = {"params": row, "windows": native, "web": web, "takes": len(takes)}
        if case in web_occ:
            entry["webOcclusion"] = web_occ[case]["occlusion"]
        if native and web and not boosted:
            entry["levelDiffDb"] = float(db(native["rms"], web["rms"]))
        if native and web:
            entry["tailDiffDb"] = (float(10 * np.log10(native["tailFraction"] / web["tailFraction"]))
                                   if web["tailFraction"] and native["tailFraction"] else None)
        result["cases"][case] = entry
    c = result["cases"]
    if c.get("door_closed", {}).get("windows") and c.get("door_open", {}).get("windows"):
        result["closedVsOpenDb"] = {k: float(db(c["door_closed"][k]["rms"], c["door_open"][k]["rms"])) for k in ("windows", "web")}
    if c.get("door_open", {}).get("windows") and c.get("door_open_dry", {}).get("windows"):
        result["openVsDryDb"] = {"windows": float(db(c["door_open"]["windows"]["rms"], c["door_open_dry"]["windows"]["rms"]))}
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(f"{'case':16} {'win dB':>8} {'web dB':>8} {'diff':>6} {'>1k win':>8} {'>1k web':>8} {'tail win %':>11} {'tail web %':>11}  parts")
    for case, e in c.items():
        w, v = e["windows"], e["web"]
        lv = lambda m: f"{20 * np.log10(m['rms']):8.1f}" if m and (m is v or "levelDiffDb" in e) else f"{'-':>8}"
        hf = lambda m: f"{100 * m['above1kHz']:8.2f}" if m else f"{'-':>8}"
        tl = lambda m: f"{100 * m['tailFraction']:11.4f}" if m else f"{'-':>11}"
        diff = f"{e['levelDiffDb']:6.1f}" if "levelDiffDb" in e else f"{'-':>6}"
        print(f"{case:16} {lv(w)} {lv(v)} {diff} {hf(w)} {hf(v)} {tl(w)} {tl(v)}  {e['params'].get('parts')} / "
              f"{(e.get('webOcclusion') or {}).get('parts')}")
    if "closedVsOpenDb" in result:
        print("closed vs open:", result["closedVsOpenDb"])


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*(Path(a) for a in sys.argv[1:]))
