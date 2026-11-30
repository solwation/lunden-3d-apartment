"""Private #2478 observer; no Unreal import or native API replacement."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
import sys


@contextmanager
def observe_render_spawn(module, expected_file, expected_sha256, output_jsonl, expected_names):
    """Install before the owned capture script imports render_view; restore in finally.

    This records only outer render and native-spawn return boundaries. It does not
    split setup, loading, capture submission or export, and adds log/file I/O time.
    """
    source = Path(module.__file__).resolve()
    if source != Path(expected_file).resolve() or sha256(source.read_bytes()).hexdigest() != expected_sha256:
        raise RuntimeError('screenshot_level source path/hash mismatch')
    names = tuple(expected_names)
    if len(names) != 3 or len(set(names)) != 3:
        raise ValueError('Observer requires exactly three unique planned shot names')
    original_spawn, original_render = module.spawn, module.render_view
    if original_render.__globals__ is not module.__dict__ or original_render.__globals__.get('spawn') is not original_spawn:
        raise RuntimeError('render_view does not resolve the pinned module spawn')
    observer = Path(__file__).resolve()
    completed, active = [], None
    stream = Path(output_jsonl).open('x', encoding='utf-8')

    def emit(event, **fields):
        stream.write(json.dumps({'event': event, 'utc': datetime.now(timezone.utc).isoformat(),
                                 'monotonic': time.monotonic(), **fields}, sort_keys=True) + '\n')
        stream.flush()

    def preserve_error_event(event, **fields):
        # Diagnostic I/O must never replace a product/native exception.
        try:
            emit(event, **fields)
        except BaseException:
            pass

    def spawn(*args, **kwargs):
        if active is None or active['spawnCalls']:
            raise RuntimeError('Expected exactly one spawn inside the current planned render')
        active['spawnCalls'] += 1
        emit('spawn-before', shot=active['name'])
        try:
            value = original_spawn(*args, **kwargs)
        except BaseException as error:
            preserve_error_event('spawn-error', shot=active['name'], error=repr(error))
            raise
        emit('spawn-after', shot=active['name'])
        return value

    def render_view(*args, **kwargs):
        nonlocal active
        name = args[2] if len(args) > 2 else kwargs.get('name')
        if active is not None or len(completed) >= len(names) or name != names[len(completed)]:
            raise RuntimeError('Unexpected or nested capture render')
        active = {'name': name, 'spawnCalls': 0}
        emit('render-begin', shot=name)
        try:
            value = original_render(*args, **kwargs)
            if active['spawnCalls'] != 1:
                raise RuntimeError('Planned render did not call the pinned spawn once')
        except BaseException as error:
            preserve_error_event('render-error', shot=name, error=repr(error))
            raise
        else:
            emit('render-end', shot=name)
            completed.append(name)
            return value
        finally:
            active = None

    try:
        emit('observer-enter', moduleFile=str(source), moduleSha256=expected_sha256,
             observerFile=str(observer), observerSha256=sha256(observer.read_bytes()).hexdigest(),
             expectedNames=list(names), limitation='Python boundary/file I/O only; no native stack or internal render stage observation')
        module.spawn, module.render_view = spawn, render_view
        try:
            yield
            if tuple(completed) != names:
                raise RuntimeError('Not all three planned renders completed')
        finally:
            module.spawn, module.render_view = original_spawn, original_render
            writer = preserve_error_event if sys.exc_info()[0] is not None else emit
            writer('observer-restored', spawnRestored=module.spawn is original_spawn,
                   renderRestored=module.render_view is original_render, completedNames=completed)
    finally:
        # Also restores on an installation/header logging failure.
        module.spawn, module.render_view = original_spawn, original_render
        if sys.exc_info()[0] is None:
            stream.close()
        else:
            try:
                stream.close()
            except BaseException:
                pass
