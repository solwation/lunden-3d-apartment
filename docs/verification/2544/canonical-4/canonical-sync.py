"""#2544: one actual canonical Linux import, protecting every authored package."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
import types
import runpy
import unreal as u

STATE = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2544/canonical-4')
ROOT = Path('/home/devcontainers/wt/codex-2544-ea-linux')
PROJECT = ROOT / 'unreal/Lunden'
TOOLS = ROOT / 'tools/unreal-engine'
PY = TOOLS / 'python'
HEAD = 'ea071ffcc6458f2d77b6500f7547918eb6075144'
BASELINE = json.loads((STATE / 'authored-before.json').read_text())
DERIVED = ('build_l1007', 'build_exterior', 'build_site', 'build_lighting',
           'build_facade', 'build_vegetation', 'build_interaction',
           'build_curtains', 'build_cabinet_washes', 'build_rug_pool', 'build_patio_glass')
records = []
held = []
result = {'source': HEAD, 'project': str(PROJECT), 'completed': False, 'passed': False, 'steps': records}

def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def persist():
    pending = STATE / 'canonical-sync-result.json.tmp'
    pending.write_text(json.dumps(result, indent=2) + '\n')
    pending.replace(STATE / 'canonical-sync-result.json')

def guard():
    actual = {p.relative_to(ROOT).as_posix(): sha(p)
              for p in (PROJECT / 'Content').rglob('*')
              if p.suffix in ('.uasset', '.umap') and 'Generated' not in p.parts}
    if any((ROOT / rel).stat().st_mode & 0o222 for rel in actual):
        raise RuntimeError('Authored read locks changed')
    if actual != BASELINE:
        raise RuntimeError('Authored packages changed: ' + repr([p for p in set(actual) | set(BASELINE) if actual.get(p) != BASELINE.get(p)]))
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() != HEAD:
        raise RuntimeError('Source revision drift')
    if subprocess.check_output(['git', 'status', '--porcelain=v1', '--untracked-files=all'], cwd=ROOT):
        raise RuntimeError('Source checkout became dirty')

def node(args):
    proc = subprocess.run(['node', *map(str, args)], cwd=ROOT, capture_output=True, text=True)
    u.log(proc.stdout)
    if proc.returncode:
        raise RuntimeError('Node gate failed: ' + proc.stdout + proc.stderr)
    return proc.stdout

def load(name):
    if name in sys.modules:
        m = sys.modules[name]
        if Path(m.__file__).resolve() != (PY / (name + '.py')).resolve():
            raise RuntimeError('Builder from another source: ' + name)
        return m
    path = PY / (name + '.py')
    tree = ast.parse(path.read_text(), str(path))
    # Preserve every function body; defer only standalone startup calls to explicit canonical order.
    tree.body = [n for n in tree.body if not (
        isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
        and isinstance(n.value.func, ast.Name) and n.value.func.id in ('main', 'compose'))]
    m = types.ModuleType(name)
    m.__file__ = str(path)
    sys.modules[name] = m
    held.append(m)
    exec(compile(tree, str(path), 'exec'), m.__dict__)
    return m

def invoke(name, args=None):
    if name == 'build_patio_glass':
        # Execute its actual canonical __main__ entry; it has no main() function.
        runpy.run_path(str(PY / 'build_patio_glass.py'), run_name='__main__')
        return
    m = load(name)
    previous = sys.argv
    sys.argv = [m.__file__, *(args or [])]
    try:
        if name == 'compose_world':
            m.compose(check_only=True)
        elif name in ('build_curtains', 'build_cabinet_washes', 'build_rug_pool'):
            m.main()
        else:
            m.main(args or [])
    finally:
        sys.argv = previous

def step(name, fn):
    guard()
    row = {'step': name, 'passed': False}
    records.append(row)
    persist()
    start = time.monotonic()
    u.log('LUNDEN_2544_SYNC_START ' + name)
    try:
        row['result'] = fn()
        guard()
        row['passed'] = True
    except BaseException as e:
        row['error'] = str(e)
        raise
    finally:
        row['seconds'] = round(time.monotonic() - start, 3)
        persist()
    u.log('LUNDEN_2544_SYNC_DONE ' + name)

try:
    if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != PROJECT:
        raise RuntimeError('Wrong project')
    sys.path.insert(0, str(PY))
    guard()
    step('export', lambda: node([TOOLS / 'check-export.mjs']))
    step('seasons', lambda: invoke('build_seasons'))
    step('import', lambda: invoke('import_world'))
    for name in DERIVED:
        step(name, lambda name=name: invoke(name))
    step('lighting-check-after', lambda: invoke('build_lighting', ['--check']))
    step('compose-check', lambda: invoke('compose_world'))
    step('import-check', lambda: invoke('import_world', ['--check']))
    canonical = ['export', 'seasons', 'import', *DERIVED, 'compose-check', 'import-check']
    if [r['step'] for r in records if r['step'] != 'lighting-check-after'] != canonical or not all(r['passed'] for r in records):
        raise RuntimeError('Canonical steps incomplete; refusing completed sync stamp')
    step('sync-stamp', lambda: node([TOOLS / 'check-import.mjs', '--write-sync-stamp', '--steps', ','.join(canonical)]))
    step('release-gate', lambda: node([TOOLS / 'check-import.mjs']))
    result.update(completed=True, passed=True, protectedAuthoredCount=len(BASELINE))
    persist()
    u.log('LUNDEN_2544_CANONICAL_SYNC_OK')
except BaseException as e:
    result.update(error=str(e), traceback=traceback.format_exc())
    persist()
    raise
