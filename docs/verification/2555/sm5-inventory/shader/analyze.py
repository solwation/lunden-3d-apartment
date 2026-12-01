"""Read source/data and count generated constant arrays; never starts Unreal."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--source-root', required=True, type=Path)
parser.add_argument('--measurements', required=True, type=Path)
parser.add_argument('--output', required=True, type=Path)
args = parser.parse_args()
root = args.source_root.resolve()
sys.dont_write_bytecode = True
sys.path.insert(0, str(root / 'tools/unreal-engine/python'))
import patio_glass_geometry as geometry

paths = ['tools/unreal-engine/python/' + name for name in (
    'neutral_tonemap.py', 'patio_glass_material.py', 'patio_glass_geometry.py',
    'patio_glass_lighting.py', 'patio_glass.hlsl')]
inputs = [{'path': name, 'sha256': hashlib.sha256((root/name).read_bytes()).hexdigest(),
           'bytes': (root/name).stat().st_size} for name in paths]
raw = args.measurements.read_bytes()
measurements = json.loads(raw)
code = geometry.shader(measurements['site'], geometry.movable_ids(measurements))
arrays = []
for m in re.finditer(r'static const float(\d) (\w+)\[(\d+)\] = \{(.*?)\};', code, re.S):
    width, name, count, _ = m.groups()
    arrays.append({'name': name, 'vectors': int(count), 'width': int(width),
                   'scalarComponents': int(count)*int(width)})
result = {
    'scope': 'Read-only source generation/count, not a shader compilation or Windows proof',
    'sourceCommit': subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip(),
    'measurementsSourceCommit': 'ea071ffcc6458f2d77b6500f7547918eb6075144',
    'measurementsSha256': hashlib.sha256(raw).hexdigest(),
    'measurementsBytes': len(raw),
    'differentInputBoundary': 'Existing frozen Linux release export; not the original Windows2554 cook export',
    'inputs': inputs,
    'generatedHlslSha256': hashlib.sha256(code.encode()).hexdigest(),
    'generatedHlslBytes': len(code.encode()),
    'arrays': arrays,
    'arrayCount': len(arrays),
    'totalVectorRows': sum(row['vectors'] for row in arrays),
    'totalScalarComponents': sum(row['scalarComponents'] for row in arrays),
    'fxcLiteralCount': None,
    'fxcLiteralCountReason': 'No FXC/preprocessed compiler artifact read; vector/scalar counts do not equal compiler literal registers',
    'nativeRuns': 0, 'cooks': 0, 'productChanges': 0,
}
args.output.write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({key:result[key] for key in ('sourceCommit','generatedHlslSha256','arrayCount','totalVectorRows','totalScalarComponents','nativeRuns','cooks')}))
