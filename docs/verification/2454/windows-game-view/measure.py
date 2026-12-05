"""#2454: mean linear Rec.709 luminance of the #2431 hall-crops.json crops, Unreal over web (sRGB decode, same method as
windows-nanite-behind-glass). Usage: measure.py <unreal shot dir>"""
import json, sys
from pathlib import Path
from PIL import Image
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
CROPS = json.loads((ROOT / "docs/verification/2431/hall-crops.json").read_text())
WEB = {"portik-l-day": HERE.parent / "windows-nanite-behind-glass/web-day.png",
       "portik-l-dusk": HERE.parent / "windows-nanite-behind-glass/web-dusk.png",
       "facade-a-day": ROOT / "docs/verification/2431/web-facade-a-day.jpg",
       "facade-a-dusk": ROOT / "docs/verification/2431/web-facade-a-dusk.jpg",
       "entrance-c-dusk": ROOT / "docs/verification/2431/web-entrance-c-dusk.jpg"}

def lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def lum(path, rect):
    im = Image.open(path).convert("RGB"); W, H = im.size
    box = (round(rect[0] * W), round(rect[1] * H), round(rect[2] * W), round(rect[3] * H))
    px = list(im.crop(box).getdata())
    y = sum(0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b) for r, g, b in px) / len(px)
    rgb = [sum(p[k] for p in px) / len(px) for k in range(3)]
    return y, rgb, box

out = {}
d = Path(sys.argv[1])
for shot, web in WEB.items():
    native = d / (shot + ".png")
    if not native.exists():
        continue
    for crop, rect in CROPS[shot].items():
        wy, wrgb, box = lum(web, rect); ny, nrgb, _ = lum(native, rect)
        out[f"{shot}/{crop}"] = {"ratioY": round(ny / wy, 4), "webY": round(wy, 4), "unrealY": round(ny, 4),
                                 "webRGB": [round(v, 1) for v in wrgb], "unrealRGB": [round(v, 1) for v in nrgb], "box1440": box}
hid = d / "portik-l-dusk-hidden.png"
if hid.exists():
    y, rgb, _ = lum(hid, CROPS["portik-l-dusk"]["door-glass"])
    out["portik-l-dusk-hidden/door-glass"] = {"unrealY": round(y, 4), "unrealRGB": [round(v, 1) for v in rgb]}
print(json.dumps(out, indent=1))
