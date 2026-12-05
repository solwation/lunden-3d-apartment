"""#2634: mean relative luminance Y (sRGB decoded, Rec. 709 weights) of the #2606 crops in a set of 960 x 540 shots.

    python3 docs/verification/2634/measure.py <dir with <view>-<state>.png> [state ...]
Crops: docs/verification/2606/crops.json (the `unreal` rectangle for Unreal shots, `web` for the web's).
"""
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
CROPS = json.loads((HERE.parent / "2606/crops.json").read_text())


def luminance(path, box):
    rgb = np.asarray(Image.open(path).convert("RGB"), dtype=np.float64)[box[1]:box[3], box[0]:box[2]] / 255
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return float((lin @ [0.2126, 0.7152, 0.0722]).mean())


def measure(folder, states, engine="unreal"):
    out = {}
    for view, crops in CROPS.items():
        for state in states:
            path = Path(folder) / f"{view}-{state}.png"
            if path.is_file():
                out[f"{view}-{state}"] = {name: round(luminance(path, box[engine]), 6) for name, box in crops.items()}
    return out


if __name__ == "__main__":
    folder, *states = sys.argv[1:]
    print(json.dumps(measure(folder, states or ["evening", "evening-off", "day"]), indent=1))
