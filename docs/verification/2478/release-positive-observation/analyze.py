"""Read existing receipts only; no Unreal import, capture, or image decoding."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

STATE = Path('/home/devcontainers/.local/state/lunden-codex-20261130')
OUT = Path(__file__).resolve().parent
R = STATE / '2544/rendered-3'
A = STATE / '2478/attempt-2'
S = Path('/home/devcontainers/wt/codex-2544-ea-linux')


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def digest(path):
    data = path.read_bytes()
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


events = [json.loads(row) for row in (R / 'render-observation.jsonl').read_text().splitlines()]
config, fixture, summary = [load(R / n) for n in ('config.json', 'capture-fixture-result.json', 'exit-summary.json')]
assert len(events) == 14 and events[0]['event'] == 'observer-enter'
assert events[-1]['event'] == 'observer-restored'
assert events[-1]['renderRestored'] is events[-1]['spawnRestored'] is True
assert digest(S / 'tools/unreal-engine/python/screenshot_level.py')['sha256'] == config['screenshotLevelSha256'] == events[0]['moduleSha256']
assert digest(R / 'preparation/observe_spawn.py')['sha256'] == config['observerSha256'] == events[0]['observerSha256']
assert all(a['monotonic'] < b['monotonic'] for a, b in zip(events, events[1:]))
shots = []
for i, name in enumerate(config['expectedNames']):
    group = events[1 + 4*i:5 + 4*i]
    assert [e['event'] for e in group] == ['render-begin', 'spawn-before', 'spawn-after', 'render-end']
    assert all(e['shot'] == name for e in group)
    begin, before, after, end = [e['monotonic'] for e in group]
    shots.append({'shot': name, 'renderSeconds': end-begin, 'beforeSpawnSeconds': before-begin,
                  'spawnSeconds': after-before, 'afterSpawnSeconds': end-after})

lines = (R / 'runner-editor.log').read_text().splitlines()
waits = [{'line': i, 'text': row} for i, row in enumerate(lines, 1) if 'Waiting for static meshes to be ready' in row]
markers = [{'line': i, 'text': row} for i, row in enumerate(lines, 1)
           if any(text in row for text in ('LUNDEN_SCREENSHOT patio-', "add actor of class 'SceneCapture2D'",
                                          'LUNDEN_CAPTURE_WORLD_DISCARDED', 'LUNDEN_LIGHTING_CAPTURE_OK',
                                          'Test Completed. Result={Success} Name={test_zz_release_capture}'))]


def stamp(row):
    token = re.match(r'\[([^]]+)\]', row).group(1)
    return datetime.strptime(token, '%Y.%m.%d-%H.%M.%S:%f')


first_render = datetime.fromisoformat(events[1]['utc']).replace(tzinfo=None)
assert all(stamp(row['text']) < first_render for row in waits)
report = load(R / 'automation-index.json')
assert report['succeeded'] == 1 and report['failed'] == report['notRun'] == 0
assert fixture['completed'] and summary['nativeExitCode'] == 0
old = load(A / 'exit-summary.json')
result = {
    'source': config['source'], 'worldManifestSha256': config['worldManifestSHA'],
    'observerEvents': len(events), 'shots': shots,
    'observerEnterToFirstRenderSeconds': events[1]['monotonic'] - events[0]['monotonic'],
    'observerTotalSeconds': events[-1]['monotonic'] - events[0]['monotonic'],
    'afterLastRenderToObserverRestoreSeconds': events[-1]['monotonic'] - events[-2]['monotonic'],
    'ordinaryCapturePhaseSeconds': fixture['phases'][1]['finishedMonotonic'] - fixture['phases'][1]['startedMonotonic'],
    'nativeSeconds': summary['nativeSeconds'], 'automationSeconds': report['totalDuration'],
    'nativeExitCode': 0, 'automationSuccesses': 1,
    'preparationCounts': {'authored': 259, 'world': 5334},
    'actualNaniteOffInMemory': load(R / 'images/capture.json')['naniteOffInMemory'],
    'staticMeshWaitRows': len(waits), 'firstWait': waits[0] if waits else None,
    'lastWait': waits[-1] if waits else None,
    'firstToLastWaitRowSpanSeconds': (stamp(waits[-1]['text']) - stamp(waits[0]['text'])).total_seconds() if waits else None,
    'allWaitRowsPrecedeFirstRenderBegin': True, 'markers': markers,
    'attempt2': {'canonicalReportedExitCode': old['canonicalResult']['exitCode'],
                 'unrealRawKernelWaitStatus': None,
                 'cancelReason': old['supervisor']['cancelReason'],
                 'cleanupConfirmed': old['supervisor']['cleanupConfirmed'],
                 'completedOriginalPNGs': 0, 'authored': 258, 'world': 5315},
    'limits': ['No internal render stage, C++ stack, GPU time, task queue or per-mesh duration measured.',
               'Observer-enter interval includes map load, asset enumeration/loading/rebuild, setup and first shot preparation.',
               'Different source/world/camera/preparation and lumen=True/24 versus False/4 calls; no controlled A/B.',
               'Original offline PNG integrity result remains red; later serializer fix is separate.',
               'No optimization, native retry, or #2478 acceptance claimed.']}
(OUT / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
paths = [R/n for n in ('render-observation.jsonl', 'config.json', 'prepared-files.json',
         'test_zz_release_capture.py', 'runner-editor.log', 'native-console.log', 'automation-index.json',
         'runner-result.json', 'exit-summary.json', 'capture-fixture-result.json', 'capture-metadata-2543.json',
         'root-independent-aftercheck.json', 'images/capture.json', 'preparation/observe_spawn.py',
         'preparation/patio-scene.json')]
paths += [S/'tools/unreal-engine'/n for n in ('python/screenshot_level.py', 'tests/capture_lighting.py')]
paths += [A/n for n in ('compare_nanite.py', 'exit-summary.json', 'images/progress.json',
                       'capture-contract.json', 'prepared-files.json')]
paths += [Path(config[k]) for k in ('authoredManifest', 'cacheManifest')]
paths += [STATE/'2478/diagnosis'/n for n in ('README.md', 'log-comparison.json', 'analysis-manifest.json')]
before = [digest(p) for p in paths]
prepared = load(R / 'prepared-files.json')['files']
checked = []
for entry in before:
    if entry['path'] in prepared:
        assert all(entry[k] == prepared[entry['path']][k] for k in ('bytes', 'sha256'))
        checked.append(entry['path'])
assert digest(Path(config['cacheManifest']))['sha256'] == config['worldManifestSHA']
(OUT / 'input-manifest.json').write_text(json.dumps({'readOnlyInputs': before,
    'entriesMatchingOriginal363InputPreparation': checked}, indent=2) + '\n')
print(json.dumps({k: result[k] for k in ('shots', 'observerEnterToFirstRenderSeconds', 'staticMeshWaitRows',
                                      'firstToLastWaitRowSpanSeconds', 'actualNaniteOffInMemory')}, indent=2))
