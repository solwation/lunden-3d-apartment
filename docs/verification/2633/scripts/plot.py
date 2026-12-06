"""#2633: draw peer-occlusion-compare.py's result (PIL, no matplotlib).
usage: plot.py <comparison.json> <levels.png> <tails.png>
The tails' "före" series is the old_<zone> takes: the pre-#2633 room settings recorded in the same run."""
import json
import math
import sys

from PIL import Image, ImageDraw, ImageFont

WEB, WIN, OLD = (40, 110, 200), (220, 110, 30), (160, 160, 160)
try:
    FONT = ImageFont.truetype("DejaVuSans.ttf", 15)
    SMALL = ImageFont.truetype("DejaVuSans.ttf", 12)
except OSError:
    FONT = SMALL = ImageFont.load_default()
c = json.load(open(sys.argv[1]))
cases = c["cases"]
LABEL = {"wall": "vägg", "slab": "bjälklag", "facade": "fasad", "door_closed": "dörr stängd", "door_open": "dörr öppen",
         "door_open_dry": "dörr öppen, torr"}

# levels: dB per case, web vs Windows (and Windows before, when given)
names = [n for n in LABEL if n in cases and cases[n]["web"] and cases[n]["windows"]]
W, H, L, T, B = 1100, 470, 80, 60, 70
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
lo, hi = -90, -50
y = lambda v: T + (hi - v) / (hi - lo) * (H - T - B)
for v in range(lo, hi + 1, 5):
    d.line((L, y(v), W - 20, y(v)), fill=(225, 225, 225))
    d.text((L - 45, y(v) - 8), f"{v}", fill="black", font=SMALL)
d.text((L, 15), "Stegets nivå (RMS 0,75 s, dB) vid samma lyssnare och källa: webb mot Windows PIE", fill="black", font=FONT)
slot = (W - L - 20) / len(names)
series = [("webb", WEB, "web", cases), ("Windows", WIN, "windows", cases)]
bw = slot / (len(series) + 1)
for i, n in enumerate(names):
    for k, (label, col, key, src) in enumerate(series):
        m = src.get(n, {}).get(key)
        if not m:
            continue
        v = 20 * math.log10(m["rms"])
        x0 = L + i * slot + bw * (k + 0.5)
        d.rectangle((x0, y(v), x0 + bw - 4, y(lo)), fill=col)
        d.text((x0, y(v) - 15), f"{v:.1f}", fill="black", font=SMALL)
    parts = cases[n]["params"].get("parts") or "-"
    d.text((L + i * slot + 5, H - B + 8), LABEL[n], fill="black", font=FONT)
    d.text((L + i * slot + 5, H - B + 28), f"{parts}", fill=(90, 90, 90), font=SMALL)
for k, (label, col, _, _) in enumerate(series):
    d.rectangle((W - 420 + k * 140, 42, W - 408 + k * 140, 54), fill=col)
    d.text((W - 402 + k * 140, 40), label, fill="black", font=SMALL)
img.save(sys.argv[2])

# tails: energy share per window (log), web vs Windows, per room profile
zones = [z for z in ("soft", "bright", "concrete", "courtyard") if f"zone_{z}" in cases]
win = c["windows"]
W, H = 1100, 260 * len(zones) + 40
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
d.text((L, 10), "Rumssvans: stegets energi per 0,1 s efter starten, relativt de första 0,75 s (dB), webb mot Windows", fill="black", font=FONT)
for r, z in enumerate(zones):
    top = 40 + r * 260
    lo, hi = -90, 0
    yy = lambda v: top + 20 + (hi - v) / (hi - lo) * 200
    xx = lambda t: L + t / 2.2 * (W - L - 40)
    for v in range(lo, hi + 1, 15):
        d.line((L, yy(v), W - 40, yy(v)), fill=(230, 230, 230))
        d.text((L - 40, yy(v) - 7), f"{v}", fill="black", font=SMALL)
    for t in (0.1, 0.3, 0.65, 1.0, 1.5, 2.2):
        d.text((xx(t) - 10, top + 224), f"{t:g} s", fill="black", font=SMALL)
    d.text((L + 10, top + 22), z, fill="black", font=FONT)
    tails = [("webb", WEB, "web", f"zone_{z}"), ("Windows före", OLD, "windows", f"old_{z}"),
             ("Windows efter", WIN, "windows", f"zone_{z}")]
    for k, (label, col, key, name) in enumerate(tails):
        m = cases.get(name, {}).get(key)
        if not m:
            continue
        pts = [(xx((a + b) / 2), yy(10 * math.log10(max(v / (b - a) * 0.1, 1e-9)))) for (a, b), v in zip(win, m["windows"]) if v is not None]
        d.line(pts, fill=col, width=3)
        for p in pts:
            d.ellipse((p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3), fill=col)
        d.text((W - 330, top + 22 + 16 * k),
               f"{label}: svans 0,30–0,65 s {100 * m['tailFraction']:.4f} %", fill=col, font=SMALL)
img.save(sys.argv[3])
