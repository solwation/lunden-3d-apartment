"""One bounded, isolated native invocation for #2469; no product changes."""
from pathlib import Path
import datetime
import hashlib
import importlib.util
import json
import os
import shutil
import sys
import traceback

SOURCE = Path('/home/devcontainers/wt/codex-2469-linux')
STATE = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2469')
def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    spec.loader.exec_module(result)
    return result

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

runner = module('native_runner_2469', SOURCE/'tools/unreal-engine/run-linux.py')
fixture = SOURCE/'tools/unreal-engine/tests/test_viewport_resolution.py'
staged = SOURCE/'unreal/Lunden/Content/Python/test_viewport_resolution.py'
code, error, owned_hash = 1, None, None
cleanup_errors = []
with runner.cancellation_signals() as cancelled:
    try:
        provenance_file = STATE/'candidate-provenance.json'
        provenance = json.loads(provenance_file.read_text())
        for item in provenance['candidateFiles']:
            assert digest(SOURCE/item['path']) == item['sha256'], item['path']
        provenance_hash = digest(provenance_file)
        display = module('private_display_2469', Path('/home/devcontainers/.local/state/lunden-codex-20261130/2534/update-harness/virtual_display.py'))
        low = runner.low_ini
        # Only this invocation starts on an engine entry map. No world/export is used.
        runner.low_ini = lambda *args: low(*args) + '\n[/Script/EngineSettings.GameMapsSettings]\nEditorStartupMap=/Engine/Maps/Entry\nGameDefaultMap=/Engine/Maps/Entry\nGlobalDefaultGameMode=/Script/Engine.GameModeBase\n'
        mem = {k: int(v.split()[0]) for k, v in
               (line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())}
        assert mem['MemAvailable'] >= 12 * 2**20 and mem['SwapTotal'] == mem['SwapFree']
        assert not list((Path.home()/'.local/state/lunden-editor-slots').glob('slot-*'))
        native = []
        for executable in Path('/proc').glob('[0-9]*/exe'):
            try:
                name = str(executable.resolve(strict=True))
                if any(part in name for part in ('/UnrealEditor', '/ShaderCompileWorker', '/UnrealGame-Linux-Shipping')):
                    native.append(str(executable))
            except (OSError, RuntimeError):
                pass
        assert not native, native
        (STATE/'native-start-gate.json').write_text(json.dumps({
            'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'wslAvailableGiB': mem['MemAvailable']/2**20,
            'swapUsedKiB': mem['SwapTotal']-mem['SwapFree'],
            'linuxNativeProcesses': native, 'slots': []}, indent=2)+'\n')
        if cancelled:
            raise runner.RunCancelled()
        assert not staged.exists()
        staged.parent.mkdir(parents=True, exist_ok=True)
        owned_hash = digest(fixture)
        shutil.copy2(fixture, staged)
        os.environ['LUNDEN_VIEWPORT_FIXTURE_OUTPUT'] = str(STATE/'probe-images')
        with display.private_display(STATE) as private:
            (STATE/'native-private-display.json').write_text(json.dumps(private, indent=2)+'\n')
            if cancelled:
                raise runner.RunCancelled()
            code = runner.main(['--engine-root','/mnt/d/UnrealEngine/5.8.4',
                '--data-dir','/mnt/d/LundenLinux/release-2527-20261130',
                '--owner','olw-win10-codex-20261130 #2469 native resolution',
                '--render','--allow-cpu-device','--cpu-automation-wait','30',
                '--shader-reserved-threads','13','--timeout','600',
                '--screenshot-dir',str(STATE/'probe-images'),
                'tests','Editor.Python.Lunden.test_viewport_resolution'])
    except (Exception, SystemExit) as failure:
        error = repr(failure)
        code = failure.code if isinstance(failure, SystemExit) and isinstance(failure.code, int) else 1
        traceback.print_exc()
    finally:
        if owned_hash is not None:
            try:
                if staged.is_file() and digest(staged) == owned_hash:
                    staged.unlink()
                elif staged.exists():
                    raise RuntimeError('Staged fixture changed; preserved instead of deleting')
            except Exception as failure:
                cleanup_errors.append(repr(failure))
                code = 1
        if cancelled:
            code = 128 + cancelled[0]
        (STATE/'native-outer.json').write_text(json.dumps({'outerExitCode':code,
            'error':error, 'cleanupErrors':cleanup_errors, 'signal':cancelled[0] if cancelled else None,
            'sourceBase':'50771900f58d75a979199b2206edfba9b25a1d69',
            'candidateProvenanceSha256':locals().get('provenance_hash'),
            'fixtureSha256':owned_hash, 'at':datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+'\n')
sys.exit(code)
