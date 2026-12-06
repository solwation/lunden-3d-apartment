"""#2632: draw the captured level over time with the peer's phases (PIL, no matplotlib).
usage: plot.py <caps dir> <out.png> <name> [<name> ...]"""
import json, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

VOL, RATE = 1e-4, 48000
caps, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
W, H, PAD = 1400, 260, 60
img = Image.new("RGB", (W, H * len(names)), "white")
d = ImageDraw.Draw(img)
try:
    font = ImageFont.truetype("DejaVuSans.ttf", 15)
except OSError:
    font = ImageFont.load_default()
LABEL = {"closed": "stängd dörr", "open": "öppen dörr", None: "går"}
for row, name in enumerate(names):
    side = name.startswith("+"); name = name.lstrip("+")
    raw = np.fromfile(f"{caps}/{name}.wav", dtype="<f4", offset=44).reshape(-1, 2) / VOL
    t0 = int(re.search(r"captureStartUnixMs (\d+)", open(f"{caps}/{name}-tap.log", errors="replace").read()).group(1))
    peer = json.load(open(f"{caps}/{name}-peer.json"))
    first = (peer["phases"][0]["start"] - t0) / 1000 - 2
    last = (peer["phases"][-1]["end"] - t0) / 1000 + 1
    hop = 480
    x = raw[:, 0] - raw[:, 1] if side else raw.sum(axis=1)
    env = 10 * np.log10(np.add.reduceat(x ** 2, np.arange(0, len(x), hop)) / hop + 1e-20)
    y0 = row * H
    lo, hi = (-90, -35) if side else (-75, -35)
    X = lambda t: PAD + (t - first) / (last - first) * (W - 2 * PAD)
    Y = lambda db: y0 + 30 + (hi - min(max(db, lo), hi)) / (hi - lo) * (H - 70)
    for ph in peer["phases"]:
        a, b = (ph["start"] - t0) / 1000, (ph["end"] - t0) / 1000
        if ph["what"] == "walk":
            col = (255, 220, 220) if ph["door"] == "closed" else (215, 240, 215) if ph["door"] == "open" else (220, 230, 250)
            d.rectangle([X(a), y0 + 30, X(b), y0 + H - 40], fill=col)
            d.text((X(a) + 4, y0 + 32), LABEL[ph["door"]], fill="black", font=font)
    pts = [(X(i * hop / RATE), Y(v)) for i, v in enumerate(env) if first <= i * hop / RATE <= last]
    d.line(pts, fill=(30, 60, 160), width=1)
    for db in range(lo + (5 if side else 5), hi + 1, 10):
        d.line([PAD - 5, Y(db), PAD, Y(db)], fill="black")
        d.text((5, Y(db) - 8), f"{db} dB", fill="black", font=font)
    d.text((PAD, y0 + 8), name + ("  (vänster minus höger kanal: bara stegen, bakgrunden tar ut sig)" if side else "  (vänster plus höger kanal)"), fill="black", font=font)
    d.text((W - PAD - 60, y0 + H - 30), f"{last - first:.0f} s", fill="black", font=font)
img.save(out)
