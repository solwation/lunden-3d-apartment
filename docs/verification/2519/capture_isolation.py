"""Scratch (#2519, untracked): capture_lighting's game-exposure capture with light-term isolation variants."""
import os, sys
from pathlib import Path
import unreal as u
SRC = Path(__file__).resolve().parent / "capture_lighting.py"
code = SRC.read_text(encoding="utf-8")
code = code[:code.index("# --exposure=game (default")]
old = "            obs = render_view(world, out_dir, name, *where, bias, shot_excluded, lumen=None)\n        elif"
assert old in code
code = code.replace(old, "            obs = _variants(world, out_dir, name, where, bias, shot_excluded, sky, sun, weather_collection)\n        elif", 1)
VARIANTS = os.environ.get("L2519_VARIANTS", "base,nofill,nosun,nowindow,none").split(",")
def _variants(world, out_dir, name, where, bias, excluded, sky, sun, wc):
    from screenshot_level import render_view
    fills = [c for c in sky.get_components_by_class(u.DirectionalLightComponent) if c.get_name() == "Fill"]
    keys = ("WindowAmbientFill", "WindowSkyStrength", "WindowSunStrength")
    saved = {k: u.MaterialLibrary.get_scalar_parameter_value(world, wc, k) for k in keys}
    si = sun.intensity; fi = [f.intensity for f in fills]
    u.log(f"L2519 {name} sun={si} fill={fi} mpc={saved}")
    obs = None
    for v in VARIANTS:
        if v in ("nofill", "none"):
            for f in fills: f.set_intensity(0.0)
        if v in ("nosun", "none"):
            sun.set_intensity(0.0)
        if v in ("nowindow", "none"):
            for k in keys: u.MaterialLibrary.set_scalar_parameter_value(world, wc, k, 0.0)
        o = render_view(world, out_dir, name if v == "base" else f"{name}-{v}", *where, bias, excluded, lumen=None)
        obs = obs or o
        sun.set_intensity(si)
        for f, x in zip(fills, fi): f.set_intensity(x)
        for k in keys: u.MaterialLibrary.set_scalar_parameter_value(world, wc, k, saved[k])
    return obs
ns = {"__file__": str(SRC), "__name__": "capture_2519", "_variants": _variants}
exec(compile(code, str(SRC), "exec"), ns)
args = [a for a in sys.argv[1:] if a]
ns["run"](*args)
