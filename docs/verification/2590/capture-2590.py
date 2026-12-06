"""#2590 probe: capture_lighting.py with a per-shot scalability configuration (suffix after '_')."""
import runpy
import sys
from pathlib import Path

import unreal as u

REPO = Path(r"C:\Users\olw\AppData\Local\Temp\L2590-1205\repo")
HERE = Path(r"C:\Users\olw\AppData\Local\Temp\L2590-1205\cap")
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import screenshot_level  # noqa: E402

_orig = screenshot_level.render_view
# Console-priority values stick across later "Scalability N" calls, so every configuration sets both cvars itself:
# L2 = engine ShadowQuality@2 (5, 1); L0 = this repository's DefaultScalability.ini (1, 1; run 1 read them back from
# "Scalability 0" alone); L0stock = engine BaseScalability ShadowQuality@0 (0, 0).
def _cfg(level, sq, lf, vsm, cascades, res, dist):
    return [f"Scalability {level}", f"r.ShadowQuality {sq}", f"r.LightFunctionQuality {lf}", f"r.Shadow.Virtual.Enable {vsm}",
            f"r.Shadow.CSM.MaxCascades {cascades}", f"r.Shadow.MaxCSMResolution {res}", f"r.Shadow.DistanceScale {dist}"]


# v = virtual shadow maps (the game on SM6), c = cascaded shadow maps (capture default / no-VSM fallback).
# L2 = engine ShadowQuality@2; L0 = engine ShadowQuality@0 with this repository's DefaultScalability.ini (shadows 1,
# light functions 1); L0stock = engine ShadowQuality@0 alone; L0b = L0 with two 1024 cascades (trial).
CMDS = {"vL2": _cfg(2, 5, 1, 1, 4, 2048, 0.85), "vL0": _cfg(0, 1, 1, 1, 1, 512, 0.6), "vL0stock": _cfg(0, 0, 0, 1, 1, 512, 0.6),
        "cL2": _cfg(2, 5, 1, 0, 4, 2048, 0.85), "cL0": _cfg(0, 1, 1, 0, 1, 512, 0.6), "cL0b": _cfg(0, 1, 1, 0, 2, 1024, 0.6),
        # run 4: the project ini alone, no console overrides (all ini0 shots before all ini2 shots)
        "ini0": ["Scalability 0"], "ini2": ["Scalability 2"]}
CVARS = ("sg.ShadowQuality", "r.ShadowQuality", "r.LightFunctionQuality", "r.Shadow.Virtual.Enable", "r.Shadow.CSM.MaxCascades",
         "r.Shadow.MaxCSMResolution", "r.Shadow.DistanceScale", "sg.PostProcessQuality", "sg.GlobalIlluminationQuality")


def patched(world, out_dir, name, *args, **kwargs):
    for cmd in CMDS[name.rsplit("_", 1)[1]]:
        u.SystemLibrary.execute_console_command(world, cmd)
    vals = {v: u.SystemLibrary.get_console_variable_int_value(v) for v in CVARS}
    u.log(f"LUNDEN_2590_CVARS {name} {vals}")
    obs = _orig(world, out_dir, name, *args, **kwargs)
    obs["cvars2590"] = vals
    return obs


screenshot_level.render_view = patched
sys.argv = [str(REPO / "tools/unreal-engine/tests/capture_lighting.py"), str(HERE / "scene.json"), str(HERE / "out")]
runpy.run_path(sys.argv[0], run_name="__main__")
u.log("LUNDEN_2590_CAPTURE_DONE")
