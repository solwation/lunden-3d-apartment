"""#2752: python/curtain_wind.py's mirror of the draught against the web, without the engine.

    python3 tools/unreal-engine/tests/curtain_wind_check.py

1. tools/unreal-engine/curtain-wind-params.json is current (export-curtain-wind.mjs --check, when node is on the path);
2. `sway` and `strength` give the web's curtainSway / curtainWindStrength answers in `cases` within 1e-9 m;
3. the material code (`hlsl`) carries every constant the web shader has and a closed window returns no offset;
4. every L1007 curtain is fed by at least one opening (the web's windowsFor) and has a drop and a room direction.
Logs LUNDEN_CURTAIN_WIND_CHECK_OK.
"""
import math
from pathlib import Path
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import curtain_wind  # noqa: E402

P = curtain_wind.params()
C, W = P["wind"], P["power"]
if shutil.which("node"):
    subprocess.run(["node", str(REPO / "tools/unreal-engine/export-curtain-wind.mjs"), "--check"], check=True)
worst = 0.0
for t, s, h, x, length, z, dx in P["cases"]:
    mz, mx = curtain_wind.sway(C, t, s, h, x, length)
    worst = max(worst, abs(mz - z), abs(mx - dx))
assert worst < 1e-9, f"sway off by {worst} m"
for o in (0, 0.004, 0.3, 1):
    for speed in (0, 2, 6.5, 13, 30):
        s = curtain_wind.strength(C, W, o, speed)
        assert (s == 0) == (o <= 0.005) and 0 <= s <= o + 1e-12, (o, speed, s)
assert abs(curtain_wind.strength(C, W, 1, 0) - C["calm"]) < 1e-12
code = curtain_wind.hlsl(P)
for key in ("calm", "suck", "ripple", "freq", "gustFreq", "fullDrop", "amp"):
    assert curtain_wind.num(C[key]) in code, key
assert "Open <= 0.005" in code
assert {c["id"] for c in P["curtains"]} == {"f-curtain-bedroom1", "f-curtain-bedroom2", "f-curtain-bedroom3",
                                            "f-curtain-bedroom4", "f-curtain-kitchen", "f-curtain-living-room"}
for c in P["curtains"]:
    assert c["openings"] and c["drop"] > 0 and c["room"] in (-1, 1), c
print(f"LUNDEN_CURTAIN_WIND_CHECK_OK {len(P['cases'])} cases (worst {worst:.2e} m), {len(P['curtains'])} curtains,"
      f" reach {curtain_wind.reach(P):.1f} cm")
