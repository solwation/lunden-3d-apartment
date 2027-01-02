// #2305: the release gate's per-zone and sync-stamp checks against synthetic import stamps (no Unreal).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { createHash } from 'node:crypto';
import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { zoneProblems, syncProblems, importerFacts, emissiveInputs, hedgeImportSignature, instancedUsageSignature, builderInputs, SYNC_STAMP } from '../check-import.mjs';
import { hedgeProfile } from '../hedge-texture.js';
import { ROOT } from '../sources.mjs';

const sha = (b) => createHash('sha256').update(b).digest('hex');
const facts = { importerVersion: 6, materialMap: 'm'.repeat(64), hedgeImport: 'h'.repeat(64), engine: '5.8.4' };
const manifest = { sourceCommit: 'b'.repeat(40) };
const entry = (zone, glbSha) => ({ zone, path: `${zone}.glb`, kind: 'glb', sha256: glbSha });

function importZone(generated, zone, glbSha, over = {}) {
  const dir = path.join(generated, zone);
  fs.mkdirSync(path.join(dir, 'StaticMeshes'), { recursive: true });
  const files = {};
  for (const [rel, text] of [[`Level_${zone}.umap`, `level ${zone}`], [`StaticMeshes/${zone}_wall.uasset`, `mesh ${zone}`]]) {
    fs.writeFileSync(path.join(dir, rel), text);
    files[rel] = sha(text);
  }
  const stamp = { importerVersion: 6, materialMap: facts.materialMap, hedgeImport: facts.hedgeImport, engine: '5.8.4-58902052+++UE5+Release-5.8',
    export: { path: `${zone}.glb`, sha256: glbSha, sourceCommit: 'a'.repeat(40) }, files, ...over };
  fs.writeFileSync(path.join(dir, 'import-stamp.json'), JSON.stringify(stamp));
  return dir;
}

test('a zone is current only for the same GLB, importer, material map, engine and untouched package files', (t) => {
  const g = fs.mkdtempSync(path.join(os.tmpdir(), 'gate-'));
  t.after(() => fs.rmSync(g, { recursive: true, force: true }));
  importZone(g, 'fixture', 'f1');
  assert.deepEqual(zoneProblems(entry('fixture', 'f1'), manifest, g, facts), []);
  // the export moved on (a src/config.js measurement): the zone's import is older than the export
  assert.match(zoneProblems(entry('fixture', 'f2'), manifest, g, facts)[0], /^fixture: imported from an older export \(f1 of aaaaaaaa; the export has f2 of bbbbbbbb\)/);
  assert.match(zoneProblems(entry('gard', 'g1'), manifest, g, facts)[0], /^gard: never imported/);
  assert.match(zoneProblems(entry('fixture', 'f1'), manifest, g, { ...facts, importerVersion: 7 })[0], /importer v6, the checkout has v7/);
  assert.match(zoneProblems(entry('fixture', 'f1'), manifest, g, { ...facts, engine: '5.9.0' })[0], /locked to 5\.9\.0/);
  // a hand edit, a lost file and a stray file all count
  fs.appendFileSync(path.join(g, 'fixture/Level_fixture.umap'), 'edit');
  assert.match(zoneProblems(entry('fixture', 'f1'), manifest, g, facts)[0], /1 package file\(s\) differ .* Level_fixture\.umap changed/);
  importZone(g, 'fixture', 'f1');
  fs.writeFileSync(path.join(g, 'fixture/StaticMeshes/extra.uasset'), 'x');
  assert.match(zoneProblems(entry('fixture', 'f1'), manifest, g, facts)[0], /extra\.uasset not written by the import/);
  fs.rmSync(path.join(g, 'fixture/StaticMeshes'), { recursive: true });
  assert.match(zoneProblems(entry('fixture', 'f1'), manifest, g, facts)[0], /1 package file\(s\) differ .*fixture_wall\.uasset missing/);
});

test('the sync stamp must cover this export manifest, completely, with the current builder scripts', (t) => {
  const g = fs.mkdtempSync(path.join(os.tmpdir(), 'gate-'));
  t.after(() => fs.rmSync(g, { recursive: true, force: true }));
  assert.match(syncProblems('M1', g, 'B1')[0], /no completed sync-import\.ps1 run/);
  const write = (s) => fs.writeFileSync(path.join(g, SYNC_STAMP), JSON.stringify(s));
  write({ exportManifestSha256: 'M1', complete: true, builderInputs: 'B1', sourceCommit: 'a'.repeat(40) });
  const dependencies = Object.values(JSON.parse(fs.readFileSync(new URL('../generated-dependencies.json', import.meta.url), 'utf8'))).flat();
  assert.equal(syncProblems('M1', g, 'B1').length, 205);
  for (const name of dependencies) {
    const file = path.join(g, name + '.uasset');
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, name);
  }
  assert.deepEqual(syncProblems('M1', g, 'B1'), []);
  const lost = 'Tasks/Audio/SW_LundenTaskPling';
  fs.unlinkSync(path.join(g, lost + '.uasset'));
  assert.deepEqual(syncProblems('M1', g, 'B1'), ['missing generated Blueprint dependency /Game/Lunden/Generated/' + lost]);
  assert.match(syncProblems('M2', g, 'B1')[0], /ran for another export \(aaaaaaaa\)/);
  assert.match(syncProblems('M1', g, 'B2')[0], /builder scripts.*changed/);
  write({ exportManifestSha256: 'M1', complete: false, steps: ['import'], builderInputs: 'B1' });
  assert.match(syncProblems('M1', g, 'B1')[0], /was partial \(import\)/);
});

test('the full sync restores versioned Blueprint dependencies before the survey and checks them in both modes', () => {
  const script = fs.readFileSync(new URL('../sync-import.ps1', import.meta.url), 'utf8');
  const step = script.indexOf("if (-not $ChecksOnly) { Invoke-UnrealStep 'hand-classes' 'build_hand_classes.py' }");
  assert.ok(step > 0 && step < script.indexOf('Invoke-Builders @('));
  assert.match(script, /\$checks = @\(\s*@\('generated-dependencies-check', 'generated_dependencies.py'\)/);
  execFileSync('python3', ['tools/unreal-engine/tests/generated-dependencies.test.py'], { cwd: ROOT, stdio: 'pipe' });
});

test('the checkout facts and builder-input hash are read from the repository', () => {
  const f = importerFacts();
  assert.ok(Number.isInteger(f.importerVersion) && f.importerVersion >= 6);
  assert.match(f.engine, /^\d+\.\d+\.\d+$/);
  assert.match(f.materialMap, /^[0-9a-f]{64}$/);
  assert.match(f.emissiveImport, /^[0-9a-f]{64}$/);
  assert.match(f.hedgeImport, /^[0-9a-f]{64}$/);
  assert.match(builderInputs(), /^[0-9a-f]{64}$/);
});

function runPowerShell(t, script, ...args) {
  const run = spawnSync(process.platform === 'win32' ? 'powershell.exe' : 'pwsh',
    ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script, ...args], { cwd: ROOT, encoding: 'utf8' });
  if (run.error?.code === 'ENOENT' && !process.env.GITHUB_ACTIONS) { t.skip('PowerShell unavailable'); return; }
  assert.ifError(run.error);
  assert.equal(run.status, 0, run.stderr || run.stdout);
  return run;
}

test('rebuilding Interaction invalidates subsequent builders on either survey pass', (t) => {
  execFileSync('python3', ['tools/unreal-engine/tests/interaction-sources.test.py'], { cwd: ROOT, stdio: 'pipe' });
  runPowerShell(t, 'tools/unreal-engine/tests/survey-test.ps1');
});

// #3149: a developer's existing generated maps can hide a missing step until a clean release build.
test('a full sync builds the generated world levels before compose-check', (t) => {
  const script = 'tools/unreal-engine/sync-import.ps1';
  const run = runPowerShell(t, script, '-DryRun');
  if (!run) return;
  const compose = run.stdout.indexOf('DRY-RUN [compose-check]');
  assert.ok(compose > 0, 'full sync must check the composed world');
  const steps = run.stdout.slice(0, compose).match(/(?<=python\/)(?:build_\w+|import_world)\.py/g) ?? [];
  // #3188: build_hand_classes.py runs the builders it imports (build_river_fishing.py, the turbo's class) in its step
  const hand = fs.readFileSync(new URL('../python/build_hand_classes.py', import.meta.url), 'utf8');
  const inner = (hand.match(/^import (build_\w+)/gm) ?? []).map((line) => `${line.slice(7)}.py`);
  const scripts = steps.flatMap((name) => (name === 'build_hand_classes.py' ? [name, ...inner] : [name]));
  const { levels } = JSON.parse(fs.readFileSync(new URL('../world-levels.json', import.meta.url), 'utf8'));
  for (const { package: map, builder } of levels) {
    if (!map.startsWith('/Game/Lunden/Generated/')) continue;
    for (const name of builder.match(/(?:build_\w+|import_world)\.py/g) ?? []) {
      assert.ok(scripts.includes(name), `${map} needs ${name} before compose-check`);
    }
  }
  assert.ok(scripts.indexOf('build_mess.py') < scripts.indexOf('build_sandwich.py'), 'sandwich needs mess');
});

test('the furniture listener compiles after the classes it calls (#3409)', () => {
  const sync = fs.readFileSync(new URL('../sync-import.ps1', import.meta.url), 'utf8');
  const loop = sync.match(/Invoke-Builders @\(([^)]*)\)/)[1];
  const order = [...loop.matchAll(/'build_(\w+)'/g)].map((m) => m[1]);
  const before = order.slice(0, order.indexOf('new_year'));
  assert.ok(order.includes('new_year'));
  for (const dep of ['billiards', 'clubhouse_blocks', 'home_computers', 'lounge_tv', 'nest', 'sonos',
    'car', 'spider_suit', 'jetpack', 'balloon']) assert.ok(before.includes(dep), dep);
  assert.match(sync, /Invoke-UnrealStep 'hand-classes' 'build_hand_classes.py'[\s\S]*Invoke-Builders @\(/);
  const hand = fs.readFileSync(new URL('../python/build_hand_classes.py', import.meta.url), 'utf8');
  assert.match(hand, /build_river_fishing\.main\(\[\]\)/);
});

// #3339: a clone may never have built the later step, so a generated sound must be baked in or before the step that names it.
// Read from the sources, so it also runs without PowerShell.
test('no sync step reads a generated sound that only a later step bakes', () => {
  const dir = new URL('../python/', import.meta.url);
  const code = (name) => fs.readFileSync(new URL(name, dir), 'utf8');
  const sync = fs.readFileSync(new URL('../sync-import.ps1', import.meta.url), 'utf8');
  const loop = sync.match(/Invoke-Builders @\(([^)]*)\)/)[1]; // (#3388)
  const steps = ['build_hand_classes.py', ...[...loop.matchAll(/'(build_\w+)'/g)].map((m) => `${m[1]}.py`)];
  assert.ok(steps.indexOf('build_indoor_cats.py') > 0 && steps.includes('build_dishwasher.py'));
  const bakers = fs.readdirSync(dir).filter((f) => /_audio\.py$/.test(f)).flatMap((file) => {
    const folder = code(file).match(/^FOLDER = "(\/Game\/Lunden\/Generated\/[^"]+)"/m)?.[1];
    return folder ? [{ folder, call: `${file.slice(0, -3)}.build(` }] : [];
  });
  assert.ok(bakers.some((b) => b.folder.endsWith('/Dishwasher/Audio')), 'the dishwasher sounds must be covered');
  // a step bakes through the modules it imports (build_site.py -> river_dive.py -> dive_audio.build), but importing another
  // builder does not run it
  const files = new Set(fs.readdirSync(dir));
  const calls = (step) => {
    const seen = new Set([step]);
    for (const file of seen) {
      for (const [, name] of code(file).matchAll(/^\s*(?:import|from) (\w+)/gm)) {
        if (!name.startsWith('build_') && files.has(`${name}.py`)) seen.add(`${name}.py`);
      }
    }
    return [...seen].map(code).join('\n');
  };
  const made = steps.map(calls);
  const missing = [];
  steps.forEach((step, i) => {
    for (const { folder, call } of bakers) {
      if (code(step).includes(`"${folder}/`) && !made.slice(0, i + 1).some((s) => s.includes(call))) {
        missing.push(`${step} reads ${folder} before anything calls ${call}…)`);
      }
    }
  });
  assert.deepEqual(missing, []);
});

test('a Python hedge stamp passes JS and rejects missing, old, changed-helper and changed-profile signatures', (t) => {
  const g = fs.mkdtempSync(path.join(os.tmpdir(), 'hedge-gate-'));
  t.after(() => fs.rmSync(g, { recursive: true, force: true }));
  const materials = Object.fromEntries(['patio-hedge', 'boxwood'].map((name, i) =>
    [i ? 'std_48733c_r92_m0_vc_tex' : 'std_78a64b_r95_m0_vc_tex', {hedgeClump: hedgeProfile({name})}]));
  const current = importerFacts(ROOT, materials);
  const code = `import ast,hashlib,json,re,sys,types
from pathlib import Path
sys.path.insert(0,'tools/unreal-engine/python')
import hedge_material as h
import emissive_import as em
data=json.load(sys.stdin)
normal=lambda p:Path(p).read_bytes().replace(b'\\r\\n',b'\\n')
stamp={'importerVersion':int(re.search(r'^IMPORTER_VERSION\\s*=\\s*(\\d+)',Path('tools/unreal-engine/python/import_world.py').read_text(),re.M)[1]),
       'materialMap':hashlib.sha256(normal('tools/unreal-engine/material-map.json')).hexdigest(),
       'hedgeImport':h.import_signature(h.entries(data['materials'])),'emissiveImport':em.signature(),
       'engine':Path('unreal/Lunden/ENGINE_VERSION').read_text().strip(),
       'export':{'sha256':'H1'},'files':{}}
# Execute the real production stamp predicate without importing Unreal.
tree=ast.parse(Path('tools/unreal-engine/python/import_world.py').read_text())
fn=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='stamp_current')
env={'IMPORTER_VERSION':stamp['importerVersion'],'read_stamp':lambda zone:stamp,'package_files':lambda zone:{},
     'instanced_signature':lambda zone:None,'emissive_import':em,
     'start_night':types.SimpleNamespace(signature=lambda zone:None),  # #2844: no START asphalt copy in this fixture zone
     'unreal':types.SimpleNamespace(SystemLibrary=types.SimpleNamespace(get_engine_version=lambda:stamp['engine']))}
exec(compile(ast.Module(body=[fn],type_ignores=[]),'stamp_current','exec'),env)
assert env['stamp_current']('fixture',{'sha256':'H1'},stamp['materialMap'],stamp['hedgeImport'])[0]
assert not env['stamp_current']('fixture',{'sha256':'H1'},stamp['materialMap'],'changed-helper-or-profile')[0]
target=Path(data['generated'])/'fixture';target.mkdir()
(target/'import-stamp.json').write_text(json.dumps(stamp))
print(json.dumps(stamp))`;
  const result = spawnSync('python3', ['-c', code], {cwd: ROOT, encoding: 'utf8', input: JSON.stringify({materials, generated:g})});
  assert.equal(result.status, 0, result.stderr);
  const stamp = JSON.parse(result.stdout), row = entry('fixture', 'H1');
  assert.equal(stamp.materialMap, current.materialMap, 'materialMap retains its raw normalised file hash');
  assert.equal(stamp.hedgeImport, current.hedgeImport, 'Python and JS hash identical float64 source coefficients');
  assert.deepEqual(zoneProblems(row, manifest, g, current), []);
  const stampPath = path.join(g, 'fixture/import-stamp.json');
  for (const old of [undefined, 'old-folded-material-map-signature']) {
    fs.writeFileSync(stampPath, JSON.stringify({...stamp, hedgeImport:old}));
    assert.match(zoneProblems(row, manifest, g, current).join('\n'), /hedgeImport/);
  }
  fs.writeFileSync(stampPath, JSON.stringify(stamp));
  const helper = fs.readFileSync(path.join(ROOT, 'tools/unreal-engine/python/hedge_material.py'));
  assert.equal(hedgeImportSignature(materials, Buffer.from(helper.toString().replace(/\n/g, '\r\n'))), current.hedgeImport);
  const changedHelper = hedgeImportSignature(materials, Buffer.concat([helper, Buffer.from('\n# changed generator\n')]));
  assert.match(zoneProblems(row, manifest, g, {...current, hedgeImport:changedHelper}).join('\n'), /hedgeImport/);
  const changedMaterials = structuredClone(materials);
  changedMaterials.std_78a64b_r95_m0_vc_tex.hedgeClump.mean += Number.EPSILON;
  const changedProfile = importerFacts(ROOT, changedMaterials);
  assert.notEqual(changedProfile.hedgeImport, current.hedgeImport);
  assert.match(zoneProblems(row, manifest, g, changedProfile).join('\n'), /hedgeImport/);
});

test('#2550: the foliage zone needs the Python instanced-usage signature; other zones ignore it', (t) => {
  const g = fs.mkdtempSync(path.join(os.tmpdir(), 'instanced-gate-'));
  t.after(() => fs.rmSync(g, { recursive: true, force: true }));
  const current = importerFacts();
  const py = spawnSync('python3', ['-c', "import sys;sys.path.insert(0,'tools/unreal-engine/python');import instanced_materials as m;print(m.signature())"],
    { cwd: ROOT, encoding: 'utf8' });
  assert.equal(py.status, 0, py.stderr);
  assert.equal(py.stdout.trim(), current.instancedUsage, 'Python and JS hash the same normalised helper');
  const helper = fs.readFileSync(path.join(ROOT, 'tools/unreal-engine/python/instanced_materials.py'));
  assert.equal(instancedUsageSignature(Buffer.from(helper.toString().replace(/\n/g, '\r\n'))), current.instancedUsage);
  const facts2 = { ...facts, instancedUsage: current.instancedUsage };
  importZone(g, 'vegetation', 'v1');
  assert.match(zoneProblems(entry('vegetation', 'v1'), manifest, g, facts2).join('\n'), /instancedUsage, #2550/);
  importZone(g, 'vegetation', 'v1', { instancedUsage: current.instancedUsage });
  assert.deepEqual(zoneProblems(entry('vegetation', 'v1'), manifest, g, facts2), []);
  importZone(g, 'fixture', 'f1');
  assert.deepEqual(zoneProblems(entry('fixture', 'f1'), manifest, g, facts2), []);
});

test('emissive conversion stamps agree with Python, normalize CRLF, and invalidate on helper or exposure changes', (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'emissive-gate-'));
  t.after(() => fs.rmSync(root, {recursive: true, force: true}));
  const py = path.join(root, 'tools/unreal-engine/python');
  fs.mkdirSync(py, {recursive: true});
  const actual = fileURLToPath(new URL('../python/', import.meta.url));
  for (const name of ['emissive_import.py', 'river_material.py', 'build_lighting.py']) fs.copyFileSync(path.join(actual, name), path.join(py, name));
  const python = () => execFileSync('python3', ['-B', '-c', 'import emissive_import; print(emissive_import.signature())'],
    {env: {...process.env, PYTHONPATH: py}, encoding: 'utf8'}).trim();
  const first = emissiveInputs(root);
  assert.equal(first, python());
  for (const name of ['emissive_import.py', 'river_material.py', 'build_lighting.py']) {
    const file = path.join(py, name); fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replace(/\r?\n/g, '\r\n'));
  }
  assert.equal(emissiveInputs(root), first); assert.equal(python(), first);
  const lighting = path.join(py, 'build_lighting.py');
  fs.writeFileSync(lighting, fs.readFileSync(lighting, 'utf8').replace(/^EXPOSURE_BIAS\s*=.*$/m, 'EXPOSURE_BIAS = -3'));
  const changedBias = emissiveInputs(root); assert.notEqual(changedBias, first); assert.equal(changedBias, python());
  fs.appendFileSync(path.join(py, 'emissive_import.py'), '\n# changed conversion implementation\n');
  assert.notEqual(emissiveInputs(root), changedBias); assert.equal(emissiveInputs(root), python());
  const g = path.join(root, 'generated');
  importZone(g, 'fixture', 'f1', {emissiveImport: first});
  assert.deepEqual(zoneProblems(entry('fixture', 'f1'), manifest, g, {...facts, emissiveImport: first}), []);
  assert.match(zoneProblems(entry('fixture', 'f1'), manifest, g, {...facts, emissiveImport: changedBias})[0], /another emissive conversion or locked exposure/);
});

test('#2568: a change to any facade shader alone needs a new sync', (t) => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'builder-inputs-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  const dir = (p) => { fs.mkdirSync(path.join(root, p), { recursive: true }); return path.join(root, p); };
  const facade = dir('tools/unreal-engine/facade');
  dir('tools/unreal-engine/backdrop-textures');
  fs.writeFileSync(path.join(dir('tools/unreal-engine/python'), 'build_facade.py'), 'print(1)\n');
  const shaders = ['room', 'window', 'lens', 'wash', 'band', 'display_wash', 'pergola', 'site_glass', 'additive_display'];
  for (const name of shaders) fs.writeFileSync(path.join(facade, `${name}.hlsl`), `// ${name}\n`);
  const base = builderInputs(root);
  for (const name of shaders) {
    const file = path.join(facade, `${name}.hlsl`), before = fs.readFileSync(file);
    fs.writeFileSync(file, `${before}float changed;\n`);
    assert.notEqual(builderInputs(root), base, `${name}.hlsl changed but the builder inputs did not`);
    fs.writeFileSync(file, before);
  }
  assert.equal(builderInputs(root), base);
  fs.writeFileSync(path.join(facade, 'future.hlsl'), '// new\n');
  assert.notEqual(builderInputs(root), base, 'a new facade shader must count too');
});

test('only L1007 needs the current rack glass calibration (#2574)', (t) => {
  const g = fs.mkdtempSync(path.join(os.tmpdir(), 'rack-'));
  t.after(() => fs.rmSync(g, { recursive: true, force: true }));
  const rackGlass = importerFacts().rackGlass;
  assert.match(rackGlass, /^[0-9a-f]{64}$/);
  const fromPython = execFileSync('python3', ['-c', `
import sys
sys.modules['unreal'] = object()
sys.path.insert(0, 'tools/unreal-engine/python')
import rack_glass
print(rack_glass.signature())
`], { cwd: ROOT, encoding: 'utf8' });
  assert.equal(fromPython.trim(), rackGlass);
  const check = zone => zoneProblems(entry(zone, 'f1'), manifest, g, { ...facts, rackGlass });
  for (const zone of ['fixture', 'l1007']) importZone(g, zone, 'f1');
  assert.deepEqual(check('fixture'), []);
  assert.match(check('l1007')[0], /rack glass/);
  importZone(g, 'l1007', 'f1', { rackGlass });
  assert.deepEqual(check('l1007'), []);
});
