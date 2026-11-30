"""Bind the saved source patio compositor after deriving the L1007 level."""

import json
from pathlib import Path
import sys

import unreal as u


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import patio_glass_runtime

    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    measurements = json.loads((project / 'Import' / 'measurements.json').read_text(encoding='utf-8'))
    patio_glass_runtime.build(measurements)
