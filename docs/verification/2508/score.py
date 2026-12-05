"""#2508: per-object tone (linear RGB mean per channel) and detail (luma gradient) Unreal / web in the fruit-bowl view.
usage: score.py <web png> <out.json> name=<unreal png> ...  (640 x 360 crops, x0 y0 x1 y1, upper bound excluded)"""
import json, sys
import numpy as np
from PIL import Image
CROPS = {"curtain-left": (85, 5, 155, 75), "curtain-centre": (385, 10, 440, 120), "curtain-right": (530, 20, 590, 130),
         "cushion-plaid": (100, 105, 130, 125), "cushion-pink": (225, 95, 265, 135), "cushion-flower": (345, 95, 375, 135),
         "sofa-chaise": (20, 195, 70, 230), "sofa-seat": (190, 160, 260, 175), "throw": (50, 160, 120, 185),
         "table-top": (175, 205, 245, 232), "book": (258, 200, 295, 220), "fruit-bowl": (300, 182, 335, 210),
         "pot-near": (545, 130, 575, 150), "pot-far": (600, 150, 630, 180), "leaves": (530, 70, 600, 110),
         "rug": (200, 300, 450, 360), "floor": (470, 260, 620, 340)}
def load(p):
    im = Image.open(p).convert("RGB")
    if im.size != (640, 360): im = im.resize((640, 360), Image.LANCZOS)
    a = np.asarray(im, dtype=np.float64) / 255
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def detail(a):
    y = a @ [.2126, .7152, .0722]; y = y ** (1 / 2.2)
    gy, gx = np.gradient(y); return np.hypot(gx, gy)
web = load(sys.argv[1]); wd = detail(web)
res = {"crops": CROPS, "runs": {}}
for arg in sys.argv[3:]:
    name, path = arg.split("=", 1)
    u = load(path); ud = detail(u); row = {}
    for k, (x0, y0, x1, y1) in CROPS.items():
        w_ = web[y0:y1, x0:x1].reshape(-1, 3).mean(0); u_ = u[y0:y1, x0:x1].reshape(-1, 3).mean(0)
        r = u_ / w_
        row[k] = {"rgbOverWeb": [round(float(v), 3) for v in r], "pass": bool(all(.9 <= v <= 1.1 for v in r)),
                  "detailOverWeb": round(float(ud[y0:y1, x0:x1].mean() / wd[y0:y1, x0:x1].mean()), 3)}
    res["runs"][name] = row
    print(name)
    for k, v in row.items(): print(f"  {k:15s} {v['rgbOverWeb']} {'ok ' if v['pass'] else 'OUT'} detail {v['detailOverWeb']}")
open(sys.argv[2], "w").write(json.dumps(res, indent=1) + "\n")
