"""#2490: linear Rec.709 luminance of the SKOGSGRANSEN glass in the locked stairs camera (web 2.15, 1.62, 7.38;
yaw 7 deg north of east, pitch 8 deg up, vertical FOV 72 deg, 16:9). Each pixel centre is projected onto the tint plane
x = 5.4805 m; U = z - 9.35, V = y - 1.58 (m). Fields as in ../README.md: inside r 0.220 and V > -0.065;
upper U > -0.02, V > 0.085; lower right U > 0.09, V < 0.055;
wall (context only): 0.30 < r < 0.42, U > 0.05, V > 0.05.
usage: python3 measure.py image... [--overlay out.png]"""
import json, math, sys
import numpy as np
from PIL import Image

EYE = np.array([2.15, 1.62, 7.38]); YAW, PITCH = math.radians(7), math.radians(8)
TV = math.tan(math.radians(36)); PLANE_X, CZ, CY = 5.4805, 9.35, 1.58


def fields(w, h):
    f = np.array([math.cos(PITCH) * math.cos(YAW), math.sin(PITCH), -math.cos(PITCH) * math.sin(YAW)])
    r = np.array([math.sin(YAW), 0.0, math.cos(YAW)]); u = np.cross(r, f)
    th = TV * w / h
    xs = ((np.arange(w) + 0.5) * 2 / w - 1) * th; ys = (1 - (np.arange(h) + 0.5) * 2 / h) * TV
    X, Y = np.meshgrid(xs, ys)
    d = f[None, None] + X[..., None] * r + Y[..., None] * u
    t = (PLANE_X - EYE[0]) / d[..., 0]
    p = EYE + t[..., None] * d
    U, V = p[..., 2] - CZ, p[..., 1] - CY
    inside = (U * U + V * V < 0.22 ** 2) & (V > -0.065)
    rr = U * U + V * V
    wall = (rr > 0.30 ** 2) & (rr < 0.42 ** 2) & (U > 0.05) & (V > 0.05)
    return {"upper": inside & (U > -0.02) & (V > 0.085), "lower": inside & (U > 0.09) & (V < 0.055), "glass": inside,
            "wall": wall}


def lum(path):
    a = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64) / 255
    lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return lin @ np.array([0.2126, 0.7152, 0.0722]), a


def measure(path):
    y, _ = lum(path)
    out = {}
    for k, m in fields(y.shape[1], y.shape[0]).items():
        v = y[m]
        out[k] = {"n": int(m.sum()), "mean": round(float(v.mean()), 4), "median": round(float(np.median(v)), 4),
                  "p90": round(float(np.percentile(v, 90)), 4), "max": round(float(v.max()), 4)}
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    ov = None
    if "--overlay" in args:
        i = args.index("--overlay"); ov = args[i + 1]; del args[i:i + 2]
    res = {p: measure(p) for p in args}
    print(json.dumps(res, indent=1))
    if ov:
        _, a = lum(args[0]); fs = fields(a.shape[1], a.shape[0])
        img = (a * 255).astype(np.uint8)
        img[fs["upper"]] = [0, 255, 0]; img[fs["lower"]] = [0, 0, 255]
        Image.fromarray(img).save(ov)
