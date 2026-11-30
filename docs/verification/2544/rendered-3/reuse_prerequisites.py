"""Read-only binding of actual successful rendered-2 water/UI; never refresh or copy their receipts."""
import hashlib
import json
from pathlib import Path


def verify(config):
    path = Path(config['reusedPrerequisites'])
    assert hashlib.sha256(path.read_bytes()).hexdigest() == config['reusedPrerequisitesSha256'], 'Historical binding drift'
    old = json.loads(path.read_text())
    assert old['source'] == config['source'] == config['sourceBase']
    inputs = old['inputs']
    for binding in inputs.values():
        file = Path(binding['path'])
        assert hashlib.sha256(file.read_bytes()).hexdigest() == binding['sha256'], 'Historical bytes drift: ' + str(file)
        assert file.stat().st_mtime_ns == binding['mtimeNs'], 'Historical timestamp drift: ' + str(file)
    document = lambda name: json.loads(Path(inputs[name]['path']).read_text(encoding='utf-8-sig'))
    report = document('automation-index.json')
    successes = {test['fullTestPath']: test for test in report['tests'] if test['state'] == 'Success'}
    expected = {'Editor.Python.Lunden.test_release_water', 'Editor.Python.Lunden.test_ui'}
    assert set(successes) == expected and {test['name'] for test in old['tests']} == expected
    # The old capture failure remains visible; do not pretend its total native status was green.
    assert report['failed'] == 1 and next(t for t in report['tests'] if t['fullTestPath'].endswith('.test_zz_release_capture'))['state'] == 'Fail'
    original_start = document('test-start-receipt.json')
    assert original_start['source'] == config['source'] and type(original_start['testStartNs']) is int
    for name in ('water-result.json', 'ui-result.json'):
        assert inputs[name]['mtimeNs'] >= original_start['testStartNs'], 'Original receipt predates original test start'
    water = document('water-result.json')
    assert water['passed'] is True and water['source'] == config['source'] and water['problems'] == []
    assert not water.get('exception') and not water.get('error')
    assert document('ui-result.json')
    ui = Path(old['actualUiPath'])
    assert hashlib.sha256(ui.read_bytes()).hexdigest() == old['actualUiSha256'] == inputs['ui-result.json']['sha256']
    assert ui.stat().st_mtime_ns == inputs['ui-result.json']['mtimeNs'], 'Actual original UI timestamp changed'
    previous_config = document('config.json')
    assert previous_config['source'] == config['source'] and previous_config['sourceRoot'] == config['sourceRoot']
    assert inputs['current-world-manifest.json']['sha256'] == config['worldManifestSHA']
    assert hashlib.sha256(Path(config['cacheManifest']).read_bytes()).hexdigest() == config['worldManifestSHA']
    post = document('independent-postflight.json')
    assert post['cleanupPassed'] and all(post['guards'][k] for k in ('authoredPassed', 'authoredExactModesPassed', 'authoredNlinkOne', 'materializedWorldPassed', 'preparedInputsPassed'))
    # Bind every original source/helper/preparation input as well, without modifying its file or mtime.
    prepared = document('prepared-files.json')
    assert prepared['source'] == config['source']
    for name, binding in prepared['files'].items():
        assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == binding['sha256'], 'Original tested input changed: ' + name
    return {'reusedPrerequisites': str(path), 'reusedPrerequisitesSha256': config['reusedPrerequisitesSha256'],
            'historicalUiResult': str(ui), 'originalTestStartNs': original_start['testStartNs'],
            'historicalSucceededTests': sorted(successes), 'originalCaptureFailed': True,
            'source': config['source'], 'worldManifestSHA': config['worldManifestSHA'],
            'scope': 'Historical rendered-2 water/UI results; no fresh execution or capture success claim'}
