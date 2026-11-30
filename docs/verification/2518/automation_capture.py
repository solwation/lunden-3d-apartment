"""Stage as Content/Python/test_shader_reservation_capture.py for #2518.

Run only Editor.Python.Lunden.test_shader_reservation_capture with the Linux
runner's render, CPU wait and shader reservation options. This captures the
existing small material fixture, not the generated apartment or a game viewport.
Set LUNDEN_SHADER_CAPTURE_OUTPUT to a fresh absolute evidence directory.
"""
import os
from pathlib import Path
import runpy
import sys

import unreal

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
script = project.parents[1] / "tools/unreal-engine/python/smoke_render_linux.py"
output = Path(os.environ["LUNDEN_SHADER_CAPTURE_OUTPUT"])
if not output.is_absolute() or (output / "linux-fixture.png").exists():
    raise RuntimeError("A fresh absolute output directory is required")
previous = sys.argv[:]
try:
    sys.argv = [str(script), str(output)]
    runpy.run_path(str(script), run_name="__main__")
finally:
    sys.argv = previous
