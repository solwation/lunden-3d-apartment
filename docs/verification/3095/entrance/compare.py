"""Measure the #2564 and #2565 views. Add tools/unreal-engine/tests to PYTHONPATH."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'evening'))
import measure

measure.BOXES.clear()
measure.BOXES.update(a=[(414, 425, 462, 475)], c=[
    (462, 482, 527, 522), (1011, 481, 1056, 525),
    (93, 713, 175, 744), (350, 780, 388, 804),
])
print(json.dumps({'boxes': measure.BOXES,
                  'rgbY': {p.name: list(measure.measure(p)) for p in sorted(map(Path, sys.argv[1:]))}}, indent=2))
