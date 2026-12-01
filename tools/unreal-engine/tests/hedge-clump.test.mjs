// #2461: the clump field must remain continuous in global hedge UV, not become a mirrored atlas.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import test from 'node:test';
import { HEDGE_CLUMP, PATIO, SITE } from '../../../src/config.js';
import { CLUMP_MEAN, clumpShade } from '../../../src/hedgeclump.js';
import { hedgeProfile, hedgeTexture } from '../hedge-texture.js';

const profiles = ['patio-hedge', 'boxwood'].map(name => hedgeProfile({ name }));

test('export preserves the source atlas and sampling, without a baked clump tile', () => {
  const image = { width: 256, height: 256 };
  const source = { image, repeat: { x: 1, y: 1 }, wrapS: 1000, wrapT: 1000,
    clone() { return { ...this }; } };
  const exported = hedgeTexture({ name: 'patio-hedge', map: source });
  assert.notEqual(exported, source);
  assert.equal(exported.image, image);
  assert.deepEqual(exported.repeat, source.repeat);
  assert.equal(exported.wrapS, source.wrapS);
  assert.equal(exported.wrapT, source.wrapT);
});

test('both exported native profiles come from the actual source constants', () => {
  for (const [i, kind] of ['patio', 'boxwood'].entries()) {
    const period = i ? SITE.life.strip.hedge.texturePeriod : PATIO.hedge.texturePeriod;
    const p = profiles[i];
    assert.equal(p.uvScale, period / HEDGE_CLUMP.size[kind]);
    assert.equal(p.mean, +CLUMP_MEAN.toFixed(4));
    for (const field of ['jitter', 'edge', 'creviceDark', 'dome', 'fade', 'aa']) assert.deepEqual(p[field], HEDGE_CLUMP[field]);
  }
});

test('the actual source distinguishes positions the former bake mapped onto the same texel', () => {
  const period = PATIO.hedge.texturePeriod, fullRepeat = 4 * period;
  const mirror = v => 1 - Math.abs(((v % 2) + 2) % 2 - 1);
  const old = (x, y) => clumpShade(mirror(x / period / 2) * 2 * profiles[0].uvScale,
                                  mirror(y / period / 2) * 2 * profiles[0].uvScale).k;
  const actual = (x, y) => clumpShade(x / HEDGE_CLUMP.size.patio, y / HEDGE_CLUMP.size.patio).k;
  let oldMaximum = 0, actualSquare = 0, samples = 0;
  for (let y = .45; y < 1.05; y += .031) for (let x = 0; x < 5; x += .017) {
    oldMaximum = Math.max(oldMaximum, Math.abs(old(x, y) - old(x + fullRepeat, y)));
    actualSquare += (actual(x, y) - actual(x + fullRepeat, y)) ** 2;
    samples++;
  }
  assert.ok(oldMaximum < 1e-10, 'negative control reproduces the old exact repeat');
  assert.ok(Math.sqrt(actualSquare / samples) > .2, 'the source has no such1.92m repeat');
});

test('native generator consumes source profiles, rejects old exports, and fingerprints its source', () => {
  const code = `import json,sys
from pathlib import Path
sys.path.insert(0,str(Path('tools/unreal-engine/python').resolve()))
import hedge_material as h
profiles=json.load(sys.stdin)
for p in profiles:
 h.validate(p)
 text=h.shader(p)
 assert 'float2 q = UV * ' in text and 'floor(q)' in text
 assert 'frac(q)' not in text and 'frac(UV)' not in text
 assert 'p.x * (p.y + 33.33) + p.y * (p.z + 33.33) + p.z * (p.x + 33.33)' in text
 assert h.signature(p)!=h.signature(dict(p,uvScale=p['uvScale']*2))
try:
 h.entries({'std_78a64b_r95_m0_vc_tex':{}})
except ValueError: pass
else: raise AssertionError('old mirrored export was accepted')
print('HEDGE_CLUMP_NATIVE_GENERATOR_OK')`;
  const result = spawnSync('python3', ['-c', code], { input: JSON.stringify(profiles), encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /HEDGE_CLUMP_NATIVE_GENERATOR_OK/);
});

test('GLB coverage rejects zero matches, dropped texture suffixes and missing target zones', () => {
  const code = `import sys
from pathlib import Path
sys.path.insert(0,str(Path('tools/unreal-engine/python').resolve()))
import hedge_material as h
patio='std_78a64b_r95_m0_vc_tex'
box='std_48733c_r92_m0_vc_tex'
data={patio:{},box:{}}
def glb(key):
 return {'materials':[{'name':key},{'name':box}], 'nodes':[{'mesh':0}],
         'meshes':[{'primitives':[{'material':0}]}]}
expected=h.expected_keys(glb(patio),data)
assert expected=={patio}, 'unused GLB materials are not expected targets'
h.require_coverage('hus-l',expected,[patio,patio])
h.require_coverage('fixture',set(),set())
for zone,want,actual in [('hus-l',expected,[]),('l1007-uteplats',expected,[patio.removesuffix('_tex')]),
                         ('hus-l',expected,[patio+'_2']),('vegetation',{box},[]),('export',data,{patio})]:
 try: h.require_coverage(zone,want,actual)
 except RuntimeError as err:
  assert zone in str(err) and 'missing' in str(err)
 else: raise AssertionError('missing GLB/native target was accepted: '+zone)
try: h.expected_keys(glb(patio),{box:{}})
except RuntimeError: pass
else: raise AssertionError('GLB target without source profile was accepted')
print('HEDGE_CLUMP_COVERAGE_OK')`;
  const result = spawnSync('python3', ['-c', code], { encoding: 'utf8' });
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stdout, /HEDGE_CLUMP_COVERAGE_OK/);
});
