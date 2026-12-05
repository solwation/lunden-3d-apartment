"""#2437: crown saturation (crown-contract.json, leaf-stats method) and grass RGB ratios of Unreal courtyard/entrance
images against the frozen web references. Usage: measure.py <courtyard.png> [<entrance-a.png>]"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("measure_crowns", HERE.parent / "measure-crowns.py")
lib = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lib)
stats = lib.stats

ROOT = HERE.parents[3]
crowns = json.loads((HERE.parent / "crown-contract.json").read_text())
web_court = ROOT / "docs/verification/2325/web-courtyard.jpg"
web_entr = ROOT / "docs/verification/2392/web-entrance-a.jpg"
GRASS = [0.62, 0.90, 0.70, 0.98]  # issue body: crop-stats.cjs lawn rectangle
out = {"crowns": {}}
for name, roi in crowns["regions"].items():
    w, n = stats(web_court, roi["rect"]), stats(sys.argv[1], roi["rect"])
    out["crowns"][name] = {"ratio": round(n["sat"] / w["sat"], 4), "webSat": round(w["sat"], 4), "unrealSat": round(n["sat"], 4),
                           "webLight": round(w["light"], 4), "unrealLight": round(n["light"], 4)}
if len(sys.argv) > 2:
    w, n = stats(web_entr, GRASS), stats(sys.argv[2], GRASS)
    out["grass"] = {"ratioRGB": [round(a / b, 4) for a, b in zip(n["srgb"], w["srgb"])],
                    "web": [round(v, 2) for v in w["srgb"]], "unreal": [round(v, 2) for v in n["srgb"]]}
print(json.dumps(out))
