"""Private read-only post-exit gates; no Unreal, captures, state setters or old analyzer entrypoint."""
import argparse
import ast
import datetime
import hashlib
import json
import math
from pathlib import Path
import struct
import zlib
from PIL import Image

NAMES = ['patio-winter', 'patio-summer', 'patio-winter-return']
HISTORICAL_TESTS = ['Editor.Python.Lunden.' + name for name in ('test_release_water', 'test_ui')]
TESTS = ['Editor.Python.Lunden.test_zz_release_capture']
SOURCE = 'ea071ffcc6458f2d77b6500f7547918eb6075144'
WORLD = 'e513a39d182c741fbbeed6a1ad8ceff1935dba1eecf05561e9261e232511350c'
MAP = '/Game/Lunden/Maps/L_Lunden'
MARKERS = ['LUNDEN_CAPTURE_WORLD_DISCARDED ' + MAP + '.L_Lunden', 'LUNDEN_LIGHTING_CAPTURE_OK 3 views']


def require(value, message):
    if not value:
        raise ValueError(message)


def new_automation(data):
    entries = data['tests']
    require(len(entries) == 1 and [t['fullTestPath'] for t in entries] == TESTS, 'Exact one new ZZ Automation test missing/duplicated')
    require(entries[0]['state'] == 'Success', 'New ZZ is not Success')
    require(data['failed'] == data['notRun'] == data['inProcess'] == 0, 'New Failed/NotRun/InProcess Automation entry')
    require(data['succeeded'] + data['succeededWithWarnings'] == 1, 'New Automation total differs')
    return [{'name': entries[0]['fullTestPath'], 'state': entries[0]['state'], 'historical': False}]


def validate_history(contract, current, new_start_ns):
    """Only historical source-bound readers. Never retouch or relabel receipts fresh."""
    result = {'historical': True, 'newInvocationResults': False, 'inputs': []}

    def bound(binding, exact_mtime=True):
        path = Path(binding['path']).resolve()
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        require(digest == binding['sha256'], 'Historical SHA differs: ' + str(path))
        stamp = path.stat().st_mtime_ns
        require(not exact_mtime or stamp == binding['mtimeNs'], 'Historical original mtime differs: ' + str(path))
        result['inputs'].append({'path': str(path), 'sha256': digest, 'mtimeNs': stamp, 'historical': True})
        return json.loads(raw.decode('utf-8-sig'))

    binding = contract['reusedPrerequisites']
    require(Path(binding['path']).resolve() == Path(current['reusedPrerequisites']).resolve()
            and binding['sha256'] == current['reusedPrerequisitesSha256'], 'Reuse config binding differs')
    history = bound(binding, exact_mtime=False)
    require(current['source'] == current['sourceBase'] == history['source'] == SOURCE, 'Historical/new source differs')
    require(current['worldManifestSHA'] == WORLD, 'Historical/new world differs')
    names = {'automation-index.json', 'water-result.json', 'ui-result.json', 'test-start-receipt.json',
             'runner-editor.log', 'config.json', 'prepared-files.json', 'current-world-manifest.json', 'independent-postflight.json'}
    require(set(history['inputs']) == names, 'Historical input set differs')
    old = {name: bound(row) for name, row in history['inputs'].items() if name != 'runner-editor.log'}
    # The log is non-JSON, but still must match its exact SHA and original mtime.
    log_binding = history['inputs']['runner-editor.log']
    log = Path(log_binding['path'])
    require(hashlib.sha256(log.read_bytes()).hexdigest() == log_binding['sha256']
            and log.stat().st_mtime_ns == log_binding['mtimeNs'], 'Historical raw log SHA/mtime differs')
    result['inputs'].append(dict(log_binding, historical=True))
    origin = Path(history['originAttempt']).resolve()
    require(all(Path(row['path']).resolve() == origin / name for name, row in history['inputs'].items()), 'Historical paths leave origin attempt')
    old_start = old['test-start-receipt.json']
    old_ns = old_start['testStartNs']
    require(type(old_ns) is int and 0 < old_ns < new_start_ns and old_start['source'] == SOURCE, 'Historical actual start/source differs')
    for name in ('automation-index.json', 'water-result.json', 'ui-result.json', 'runner-editor.log'):
        require(old_ns <= history['inputs'][name]['mtimeNs'] < new_start_ns, 'Historical receipt not fresh for its own original start')
    old_config = old['config.json']
    stable = ('source', 'sourceBase', 'sourceRoot', 'captureRoot', 'expectedNames', 'screenshotLevelSha256',
              'captureParasolSha256', 'parasolControlSha256', 'observerSha256', 'acceptanceSha256')
    require(all(current[key] == old_config[key] for key in stable), 'Historical/new stable source/helper contract differs')
    require(history['inputs']['current-world-manifest.json']['sha256'] == WORLD, 'Historical world SHA differs')
    require(Path(old_config['cacheManifest']).resolve() == Path(history['inputs']['current-world-manifest.json']['path']).resolve(), 'Historical config world binding differs')
    prepared = old['prepared-files.json']
    require(prepared['source'] == SOURCE and prepared['canonicalCompletedAndPassed'] is True
            and prepared['currentWorldFiles'] == 5334 and prepared['authoredGuardCount'] == 259
            and len(prepared['files']) == 263, 'Historical prepared source/world/input inventory differs')
    for name, binding in prepared['files'].items():
        require(hashlib.sha256(Path(name).read_bytes()).hexdigest() == binding['sha256'], 'Historical tested source/helper input changed: ' + name)
    result['historicalTestedInputsChecked'] = len(prepared['files'])
    postflight = old['independent-postflight.json']
    require(postflight['cleanupPassed'] is True and all(postflight['guards'][key] is True for key in
            ('authoredPassed', 'authoredReadOnly', 'authoredExactModesPassed', 'authoredNlinkOne', 'materializedWorldPassed', 'preparedInputsPassed')), 'Historical guards/cleanup failed')
    water = old['water-result.json']
    require(water['passed'] is True and water['source'] == SOURCE and water['problems'] == []
            and not water.get('exception') and not water.get('error'), 'Historical water failed')
    require(isinstance(old['ui-result.json'], dict) and bool(old['ui-result.json']), 'Historical UI empty')
    ui_binding = history['inputs']['ui-result.json']
    require(history['actualUiSha256'] == ui_binding['sha256']
            and Path(contract['uiResult']).resolve() == Path(history['actualUiPath']).resolve(), 'Historical actual UI binding differs')
    actual_ui = dict(ui_binding, path=history['actualUiPath'])
    bound(actual_ui)  # Hash + ORIGINAL mtime, never freshness against new start.
    index = old['automation-index.json']
    entries = index['tests']
    require(len(entries) == 3 and sorted(t['fullTestPath'] for t in entries) == sorted(HISTORICAL_TESTS + TESTS), 'Historical Automation names differ')
    states = {t['fullTestPath']: t['state'] for t in entries}
    require(all(states[name] == 'Success' for name in HISTORICAL_TESTS) and states[TESTS[0]] == 'Fail', 'Historical Success/ZZ Fail differs')
    require(index['succeeded'] + index['succeededWithWarnings'] == 2 and index['failed'] == 1
            and index['notRun'] == index['inProcess'] == 0, 'Historical mixed outcome totals differ')
    require(len(history['tests']) == 2 and sorted(t['name'] for t in history['tests']) == sorted(HISTORICAL_TESTS)
            and all(t['state'] == 'Success' for t in history['tests']), 'Exact two historical named Success records missing')
    outcome = bound(contract['historicalExit'])
    require(outcome['source'] == SOURCE and outcome['nativeExitCode'] == 255 and outcome['passed'] is False
            and {t['name']:t['state'] for t in outcome['tests']} == states, 'Historical native 255/ZZ Fail must remain explicit')
    result.update(passed=True, source=SOURCE, worldSHA256=WORLD, originalTestStartNs=old_ns,
                  newTestStartNs=new_start_ns, tests=history['tests'], actualUi=actual_ui,
                  originalNativeExitCode=255, originalZZState='Fail', originalWholeAttemptPassed=False,
                  originalCaptureError=outcome['captureError'], originalWarnings=[{'name':t['name'],'warnings':t['warnings']} for t in history['tests']],
                  limits='Historical water/UI only; old native 255 and ZZ Fail are retained. New native/source/world/process guards remain separately mandatory.')
    return result


def validate(contract):
    report = {'offlineChecksPassed': False, 'gates': {}, 'inputs': [], 'wholeFrameReview': 'pending Root',
              'fullAcceptance': False, 'requiredExternalGates': ['new native/outer status', 'new source/authored/world guards', 'new process/slot/Zen/auth cleanup', 'Root whole-frame review'], 'limits': 'Native/raw outer statuses, cleanup, package/world guards and Root whole-frame review are separate mandatory gates'}

    def read(path, expected=None, fresh=False):
        path = Path(path).resolve()
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        require(expected is None or sha == expected, 'Hash mismatch: ' + str(path))
        stat = path.stat()
        require(not fresh or stat.st_mtime_ns >= start_ns, 'Stale receipt: ' + str(path))
        report['inputs'].append({'path': str(path), 'bytes': len(raw), 'sha256': sha, 'mtimeNs': stat.st_mtime_ns})
        return raw

    def document(path, **kwargs):
        return json.loads(read(path, **kwargs).decode('utf-8-sig'))

    def gate(name, operation):
        try:
            report['gates'][name] = {'passed': True, 'detail': operation()}
        except Exception as error:
            report['gates'][name] = {'passed': False, 'error': repr(error)}

    def functions(binding, names, constants=()):
        path = Path(binding['path']).resolve()
        tree = ast.parse(read(path, binding['sha256']), filename=str(path))
        selected = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
        require({n.name for n in selected} == set(names), 'Missing helper function')
        namespace = dict(Path=Path, hashlib=hashlib, json=json, struct=struct, zlib=zlib, Image=Image)
        for name in constants:
            values = [n.value for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1
                      and isinstance(n.targets[0], ast.Name) and n.targets[0].id == name]
            require(len(values) == 1, 'Missing helper constant: ' + name)
            namespace[name] = ast.literal_eval(values[0])
        tree.body = selected  # No imports, top-level code, old analyzer or native acceptance function executes.
        exec(compile(tree, str(path), 'exec'), namespace)
        return namespace

    try:
        require(__debug__, 'Python optimized mode disables the unchanged PNG reader assertions')
        c = document(contract['config']['path'], expected=contract['config']['sha256'])
        phase, run = Path(contract['phaseDirectory']).resolve(), Path(contract['runDirectory']).resolve()
        start = document(contract['testStartReceipt'])
        start_ns = start['testStartNs']
        require(type(start_ns) is int and start_ns > 0 and start['source'] == c['source'], 'Start/source receipt differs')
        require(c['expectedNames'] == NAMES and c['source'] == c['sourceBase'] == SOURCE, 'Config source/names differ')
        require(c['worldManifestSHA'] == WORLD, 'New world identity differs')
        read(c['cacheManifest'], WORLD)
        acceptance = functions(contract['acceptance'], {'require', 'bind_file', 'verify_after_exit'}, ('EXPECTED',))
        require(contract['acceptance']['sha256'] == c['acceptanceSha256'], 'Acceptance/config hash differs')
        inspect_png = functions(contract['pngReader'], {'inspect'})['inspect']
        read(c['observerModulePath'], c['observerSha256'])
        read(Path(c['captureRoot']) / 'tools/unreal-engine/python/screenshot_level.py', c['screenshotLevelSha256'])
        report['gates']['bindings'] = {'passed': True, 'detail': {'source': c['source'], 'testStartNs': start_ns}}
    except Exception as error:
        report['gates']['bindings'] = {'passed': False, 'error': repr(error)}
        return report

    def automation():
        data = document(run / 'automation/index.json', fresh=True)
        return new_automation(data)

    def history():
        result = validate_history(contract, c, start_ns)
        report['historicalPrerequisites'] = result
        return result

    def receipts():
        fixture = document(phase / 'capture-fixture-result.json', fresh=True)
        pilot = document(phase / 'pilot-guard-2542.json', fresh=True)
        require(fixture['completed'] is True and fixture['error'] is None and fixture['source'] == c['source'], 'Capture fixture incomplete')
        prerequisites = fixture['prerequisites']
        require(prerequisites['gameWorldAbsent'] is True
                and Path(prerequisites['reusedPrerequisites']).resolve() == Path(c['reusedPrerequisites']).resolve()
                and prerequisites['reusedPrerequisitesSha256'] == c['reusedPrerequisitesSha256']
                and Path(prerequisites['historicalUiResult']).resolve() == Path(contract['uiResult']).resolve(), 'Fixture historical prerequisites differ')
        require('freshUiResult' not in prerequisites and 'waterPassed' not in prerequisites, 'Historical prerequisites must not be relabelled fresh')
        require(pilot['pilotOnly'] is True and pilot['completed'] is True and pilot['checksCompleted'] is True
                and pilot['ownMapDiscarded'] is True and pilot['source'] == c['source'], 'Pilot incomplete/source differs')
        require(not any(pilot.get(k) for k in ('error', 'cleanupError', 'discardRefused')), 'Pilot error/discard refused')
        require(pilot['postDiscardPackage'] and pilot['postDiscardPackage'] != '/Game/Lunden/Maps/Pilot_L1007', 'Pilot remains current')
        require(pilot['helperSha256'] == c['pilotGuardSha256'] and fixture['pilot'] == pilot, 'Pilot helper/fixture differs')
        require(Path(pilot['sceneSource']).resolve() == Path(c['pilotScene']).resolve()
                and pilot['sceneSha256'] == c['pilotSceneSha256'] and pilot['generatorInputs'] == c['pilotSceneInputs'], 'Pilot scene/generator binding differs')
        pilot_scene = document(c['pilotScene'], expected=c['pilotSceneSha256'])
        for path, binding in c['pilotSceneInputs'].items():
            read(path, binding['sha256'])
        guard = Path(c['sourceRoot']) / 'tools/unreal-engine/tests/capture_light.py'
        require(Path(pilot['guardSource']).resolve() == guard.resolve(), 'Pilot guard outside source')
        read(guard, pilot['guardSha256'])
        require([s['preset'] for s in pilot['states']] == ['day', 'evening'], 'Pilot states differ')
        for state in pilot['states']:
            values = state['values']
            require(values == pilot_scene['lighting'][state['preset']], 'Pilot actual preset differs from generated scene')
            require(all(type(values[key]) in (int, float) and math.isfinite(values[key]) for key in ('sunPitch', 'sunYaw'))
                    and type(values['lampsOn']) is bool, 'Pilot angles must be finite numbers and lampsOn a strict bool')
            counts = state['counts']
            require([counts[k] for k in ('directional', 'surfaceDirectional', 'atmosphereDirectional', 'sky')] == [1, 1, 0, 1], 'Pilot light counts differ')
            rows = counts['componentReadbacks']
            require(sorted(r['role'] for r in rows) == ['SkyLight', 'Sun'], 'Pilot actual bindings absent')
            require(all(r['component'] and r['owner'] == r['actualOwner'] for r in rows), 'Pilot component ownership differs')
        return {'historicalUiAndWater': True, 'pilotCompletedAndDiscarded': True, 'fixtureCompleted': True}

    def capture_log():
        metadata_path = phase / 'capture-metadata-2543.json'
        metadata = document(metadata_path, fresh=True)
        expected = [str(Path(c['imageDir']).resolve() / (name + '.png')) for name in NAMES]
        require(metadata['metadataPassed'] is True and metadata['error'] is None and metadata['releaseSource'] == c['source'], 'Capture metadata failed/source differs')
        require([str(Path(p).resolve()) for p in metadata['expectedPNGs']] == expected
                and metadata['requiredRawMarkers'] == MARKERS, 'Capture marker/original contract differs')
        raw_log = run / 'editor.log'
        read(raw_log, fresh=True)
        result = acceptance['verify_after_exit'](metadata_path, raw_log)
        report['verifyAfterExit'] = result  # Preserve its complete negative return as well.
        require(result['logAndListPassed'] is True, 'verify_after_exit failed: ' + str(result))
        return result

    def observation():
        rows = [json.loads(line) for line in read(phase / 'render-observation.jsonl', fresh=True).decode().splitlines()]
        expected = ['observer-enter'] + ['render-begin', 'spawn-before', 'spawn-after', 'render-end'] * 3 + ['observer-restored']
        require([r['event'] for r in rows] == expected, 'Incomplete/extra/error observer events')
        enter, restored = rows[0], rows[-1]
        require(enter['expectedNames'] == NAMES and enter['moduleSha256'] == c['screenshotLevelSha256']
                and enter['observerSha256'] == c['observerSha256'], 'Observer input hash/names differ')
        require(Path(enter['moduleFile']).resolve() == Path(c['captureRoot']).resolve() / 'tools/unreal-engine/python/screenshot_level.py'
                and Path(enter['observerFile']).resolve() == Path(c['observerModulePath']).resolve(), 'Observer source path differs')
        for i, name in enumerate(NAMES):
            require(all(r['shot'] == name for r in rows[1 + i*4:5 + i*4]), 'Observer shot/order differs')
        require(restored['spawnRestored'] is True and restored['renderRestored'] is True and restored['completedNames'] == NAMES, 'Observer callables not positively restored')
        ticks = [r['monotonic'] for r in rows]
        require(all(isinstance(t, (int, float)) and math.isfinite(t) for t in ticks) and ticks == sorted(ticks), 'Observer time order invalid')
        require(all(datetime.datetime.fromisoformat(r['utc']).utcoffset() is not None for r in rows), 'Observer UTC missing')
        return {'positiveGroups': 3, 'callablesRestored': True}

    def images():
        directory = Path(c['imageDir']).resolve()
        expected = {name + '.png' for name in NAMES}
        require({p.name for p in directory.iterdir() if p.suffix.lower() == '.png'} == expected, 'Exact three original PNG names differ')
        result = []
        report['originalImages'] = result
        for name in NAMES:
            path = directory / (name + '.png')
            read(path, fresh=True)
            receipt, pixels = inspect_png(path)
            pixels.close()
            result.append(receipt)
        return result

    for name, operation in [('historicalPrerequisites', history), ('automation', automation), ('freshReceipts', receipts), ('captureLogAndDiscard', capture_log),
                            ('positiveObserver', observation), ('originalPNGIntegrity', images)]:
        gate(name, operation)
    report['offlineChecksPassed'] = all(g['passed'] for g in report['gates'].values())
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('contract', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    raw = args.contract.read_bytes()
    result = validate(json.loads(raw))
    result['contractReceipt'] = {'path': str(args.contract.resolve()), 'sha256': hashlib.sha256(raw).hexdigest()}
    with args.output.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(result, indent=2) + '\n')
    raise SystemExit(0 if result['offlineChecksPassed'] else 1)
