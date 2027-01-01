"""#3095: the spotlight bar's light function, compiled as C++ and asked what light it lets through. No engine needed.

    python3 tools/unreal-engine/tests/spot_beams_test.py [measurements.json]   (an export: also checks its own bar)
"""
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import stair_lamp

SHIM = """#include <cmath>
#include <cstdio>
struct float3 { float x, y, z; float3(float a, float b, float c) : x(a), y(b), z(c) {} };
float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); }
float3 operator*(float3 a, double k) { return float3(a.x * k, a.y * k, a.z * k); }
float dot(float3 a, float3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
float3 normalize(float3 a) { return a * (1 / std::sqrt(dot(a, a))); }
float saturate(float v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
float smoothstep(float a, float b, float v) { float t = saturate((v - a) / (b - a)); return t * t * (3 - 2 * t); }
float lerp(float a, float b, float t) { return a + (b - a) * t; }
"""


def shine(row, points):
    """What the row's light function returns at the points (metres, Unreal's axes)."""
    compiler = shutil.which("g++") or shutil.which("clang++")
    if not compiler:
        raise SystemExit("spot_beams_test needs g++ or clang++")
    calls = "".join(f'std::printf("%.5f\\n", fn(float3({x * 100}, {y * 100}, {z * 100}), float3(0, 0, 0)));' for x, y, z in points)
    with tempfile.TemporaryDirectory() as folder:
        source, program = Path(folder) / "mask.cpp", Path(folder) / "mask"
        source.write_text(f"{SHIM}float fn(float3 WorldCm, float3 EyeCm) {{\n{stair_lamp.row_shader(row, [])}\n}}\nint main() {{ {calls} }}\n")
        subprocess.run([compiler, "-o", program, source], check=True)
        return [float(n) for n in subprocess.run([program], check=True, capture_output=True, text=True).stdout.split()]


def check(beams):
    row = {"id": "bar", "beams": beams}  # (without the plan visibility, which stair-lamp-shaders.py renders)
    def along(spot, off=0.0, reach=1.2):
        """A point `reach` m out, `off` radians beside the spot's axis."""
        a = spot["axis"]
        side = (-a[1], a[0], 0.0) if abs(a[2]) < 0.9 else (1.0, 0.0, 0.0)
        n = math.hypot(*side)
        d = [math.cos(off) * p + math.sin(off) * q / n for p, q in zip(a, side)]
        return [o + reach * v for o, v in zip(spot["origin"], d)]
    spots = beams["spots"]
    centre = shine(row, [along(s) for s in spots])
    assert min(centre) > 0.999, centre
    edge = math.acos(beams["outer"])
    lone = {**row, "beams": {**beams, "spots": spots[:1]}}
    inside, half, outside = shine(lone, [along(spots[0], k * edge) for k in (0.2, 0.75, 1.1)])
    assert inside > 0.999 > half > outside and abs(outside - stair_lamp.BEAM_REST) < 1e-4, (inside, half, outside)
    above = shine(row, [[s["origin"][0], s["origin"][1], s["origin"][2] + 0.1] for s in spots])
    assert max(above) < stair_lamp.BEAM_REST + 1e-4, above  # nothing burns into the ceiling
    return len(spots)


if __name__ == "__main__":
    tilt = math.radians(50)
    bar = {"inner": 0.97, "outer": 0.77, "spots": [{"origin": [1.2, 9.5 + 0.2 * i, 5.5], "axis": [s * math.sin(tilt), 0.0, -math.cos(tilt)]} for i, s in enumerate((-1, 1))]}
    check(bar)
    assert stair_lamp.candela_scale({"beams": bar}) == stair_lamp.BEAM_PEAK and stair_lamp.candela_scale({}) == 1
    assert stair_lamp.mask_of({"id": "lamp"}, []) is None and "beams" not in stair_lamp.shader([], [{"weight": 1}])
    for wrong in ({**bar, "spots": []}, {**bar, "inner": 0.7}, {**bar, "spots": [{"origin": [0, 0, 0], "axis": [0, 0, -2]}]}):
        try:
            stair_lamp.beam_code(wrong)
        except ValueError:
            continue
        raise AssertionError(f"accepted {wrong}")
    found = ""
    if len(sys.argv) > 1:
        bars = [row for row in json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["lights"] if row.get("beams")]
        assert bars, "the export has no spotlight bar"
        found = f", {sum(check(row['beams']) for row in bars)} exported spots"
    print("SPOT_BEAMS_OK" + found)
