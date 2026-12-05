"""#2502: sun-shadow contrast and edge sharpness, Unreal vs web, in the locked Hus C facade view.
usage: score.py <web out dir> <unreal native dir> <out.json>"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
web, nat, out = map(Path, sys.argv[1:4])
def lin(p):
    a = np.asarray(Image.open(p).convert("RGB").resize((640, 360), Image.LANCZOS) if Image.open(p).size != (640, 360)
                   else Image.open(p).convert("RGB"), dtype=np.float64) / 255
    a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
    return a
def Y(a): return a @ np.array([.2126, .7152, .0722])
w_on, w_off = lin(web / "facade-c-day-on.png"), lin(web / "facade-c-day-sunOff.png")
wl = Y(w_off) - Y(w_on)
# Brick receiver: red brick in the web's unshadowed picture (excludes windows, frames, trunk, sky, white slabs)
brick = (w_off[..., 0] > 1.6 * w_off[..., 1]) & (w_off[..., 0] > 0.15)
mask_web = brick & (wl >= .005) & (wl >= .05 * Y(w_off))
# Crops (x0, y0, x1, y1) on 640 x 360 over the main C brick wall, right of the near trunk
CROPS = {"upper-branch-streaks": (390, 80, 640, 230), "lower-dapple": (280, 230, 640, 360)}
def grad(a):
    gy, gx = np.gradient(a); return np.hypot(gx, gy)
states = [s for s in ("vsm-on", "vsm-restore", "vsm-angle0.5357", "csm-on", "vsm-hard", "vsm-lodbias") if (nat / f"facadec-{s}.png").exists()]
offs = {"vsm-on": "vsm-off", "vsm-restore": "vsm-off", "vsm-angle0.5357": "vsm-angle0.5357off", "csm-on": "csm-off", "vsm-hard": "vsm-off", "vsm-lodbias": "vsm-off"}
res = {"crops": CROPS, "states": {}}
wg = grad(wl)
for s in states:
    u_on, u_off = lin(nat / f"facadec-{s}.png"), lin(nat / f"facadec-{offs[s]}.png")
    ul = Y(u_off) - Y(u_on); ug = grad(ul)
    row = {}
    for name, (x0, y0, x1, y1) in CROPS.items():
        m = np.zeros_like(mask_web); m[y0:y1, x0:x1] = True
        mw = m & mask_web
        brick_c = m & brick
        # edge sharpness: mean gradient of the loss map over the brick crop, normalised by mean loss there
        sharp_w = wg[brick_c].mean() / max(wl[brick_c].mean(), 1e-9)
        sharp_u = ug[brick_c].mean() / max(ul[brick_c].mean(), 1e-9)
        row[name] = dict(maskPixels=int(mw.sum()), webLoss=float(wl[mw].mean()), unrealLoss=float(ul[mw].mean()),
                         contrastOverWeb=float(ul[mw].mean() / wl[mw].mean()),
                         relContrastOverWeb=float((ul[mw] / Y(u_off)[mw]).mean() / (wl[mw] / Y(w_off)[mw]).mean()),
                         brickLossOverWeb=float(ul[brick_c].mean() / wl[brick_c].mean()),
                         unrealShadowPixels=int((m & brick & (ul >= .005) & (ul >= .05 * Y(u_off))).sum()),
                         edgeSharpnessOverWeb=float(sharp_u / sharp_w),
                         sunlitBrickYOverWeb=float(Y(u_on)[brick_c & ~mw & (ul < .002)].mean() / Y(w_on)[brick_c & ~mw & (wl < .002)].mean()))
    res["states"][s] = row
    print(s, json.dumps({k: {kk: round(vv, 3) if isinstance(vv, float) else vv for kk, vv in v.items()} for k, v in row.items()}))
out.write_text(json.dumps(res, indent=2) + "\n")
