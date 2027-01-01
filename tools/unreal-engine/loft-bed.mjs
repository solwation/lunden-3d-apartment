// #3452. node tools/unreal-engine/loft-bed.mjs [--check]
// One mesh per named part, shared across every desk choice. Local Unreal cm
// relative to the existing bunk actor, including the web frame's 10 cm offset.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { DoubleSide, Matrix3, Vector3 } from 'three';
import { create, footprint, rest } from '../../src/loftmodel.js';
import { REST } from '../../src/config.js';
import { restAnchor, restTarget } from '../../src/rest.js';
import { BUNK_LINEN_SURFACES, validMaterialChoice } from '../../src/materialcatalog.js';
import { webToUnrealRounded as point, webYawToUnrealYaw, roundCm } from './coordinates.mjs';
import { png, unpng } from './rgba-png.mjs';

const file = new URL('./loft-bed.json', import.meta.url);
const textures = {}, parts = [], choices = [{ key: 'original', label: 'Våningssäng', parts: [], surfaces: [] }];
const round = x => Math.round(x * 1e5) / 1e5 + 0;
const degrees = r => r * 180 / Math.PI;

function bedSpot() {
  const target = restTarget({ userData: { rest }, rotation: { y: 0 } }, { x: 0, z: 0 }, 0);
  const sp = target.spots[0], eye = { web: sp.pos.toArray().map(round), unreal: point(sp.pos.toArray()) };
  const origin = restAnchor(sp, true, 0), full = restAnchor(sp, true, 1);
  const yaw = webYawToUnrealYaw(degrees(sp.yaw));
  return { name: target.name, verb: target.verbText, index: 0, kind: 'lie', eye, aim: eye, yaw, startYaw: yaw,
    startPitch: degrees(REST.lie.startPitch),
    networkRoot: { baseCm: point(origin), perBodyScaleCm: point(full.map((n,i) => n - origin[i])) } };
}

function texture(name, map) {
  if (!map) return null;
  assert.ok(!map.flipY && map.colorSpace === 'srgb');
  const { width, height, data } = map.image;
  assert.equal(data.length, width * height * 4);
  const encoded = png(width, height, data).toString('base64');
  if (textures[name]) assert.equal(encoded, textures[name], name);
  textures[name] = encoded;
  return name;
}

// Unreal keeps one asset per name. Both computers have a part named Cable, and a screen picture of their own (Foundry #218).
const OWN = { Display: 'LaptopDisplay', Cable: 'LaptopCable' };
const named = (name, key) => key === 'laptop' && OWN[name] || name;

function material(m, key) {
  const name = named(m.name, key);
  return { name, color: m.color.toArray().map(round), roughness: m.roughness, metalness: m.metalness,
    doubleSided: m.side === DoubleSide, alphaTest: m.alphaTest, opacity: m.opacity,
    emissive: m.emissive.toArray().map(n => round(n * m.emissiveIntensity)),
    texture: texture(name, m.map), emissiveTexture: texture(name, m.emissiveMap) };
}

function geometry(mesh, rumpled) {
  const g = mesh.geometry, { position, normal, uv } = g.attributes;
  const out = { position: [], normal: [], uv: [], triangles: g.index ? Array.from(g.index.array) : Array.from({length:position.count}, (_,i) => i) };
  const n = new Vector3(), v = new Vector3(), matrix = new Matrix3().getNormalMatrix(mesh.matrixWorld);
  for (let i = 0; i < position.count; i++) {
    // getVertexPosition applies the same single duvet morph as on the web.
    mesh.getVertexPosition(i, v).applyMatrix4(mesh.matrixWorld);
    out.position.push(round(v.x*100), round(v.z*100), round(v.y*100));
    n.fromBufferAttribute(normal, i);
    if (rumpled) {
      assert.ok(g.morphTargetsRelative);
      n.add(v.fromBufferAttribute(g.morphAttributes.normal[0], i));
    }
    n.applyNormalMatrix(matrix);
    out.normal.push(round(n.x), round(n.z), round(n.y));
    out.uv.push(round(uv.getX(i)), round(uv.getY(i)));
  }
  return out;
}

const groups = { Tower:'desktop', Monitor:'desktop', Keyboard:'desktop', Mouse:'desktop',
  Laptop:'laptop', Lamp:'lamp', Books:'books', Headphones:'headphones' };
function addPart(mesh, key, rumpled = false) {
  parts.push({ key, name: rumpled ? 'DuvetUnmade' : named(mesh.name, key),
    material: material(mesh.material, key), geometry: geometry(mesh, rumpled) });
}

function desktop(root, r) {
  const p = (x,z) => point(new Vector3(x,r.y,z).applyMatrix4(root.matrixWorld).toArray());
  const [a,b,z] = p(r.x0,r.z0), [c,d] = p(r.x1,r.z1);
  return { x0: Math.min(a,c), x1: Math.max(a,c), y0: Math.min(b,d), y1: Math.max(b,d), z };
}

const computers = { none:'Utan dator', desktop:'Stationär dator', laptop:'Bärbar dator' };
const options = [['lamp','lampa'], ['books','böcker'], ['headphones','hörlurar']];
for (const [computer, title] of Object.entries(computers)) {
  for (let mask = 0; mask < 8; mask++) {
    const key = 'loft-' + computer + '-' + mask;
    for (const id of Object.keys(BUNK_LINEN_SURFACES)) assert.ok(validMaterialChoice(id, 'variant', key));
    const root = create(key, 'high');
    root.updateMatrixWorld(true);
    const enabled = options.filter((_, i) => mask & (1 << i));
    const label = [title, ...enabled.map(x => x[1])].join(', ');
    const active = ['frame', 'duvet', ...(computer === 'none' ? [] : [computer]), ...enabled.map(x => x[0])];
    const surfaces = root.userData.surfaces.map(r => desktop(root, r));
    choices.push({ key, label, parts: active, surfaces });
    // The full desktop supplies all shared geometry, the laptop only its own.
    if (mask === 7 && computer !== 'none') {
      root.traverse(m => {
        if (!m.isMesh) return;
        const group = m.parent.name;
        const id = m.name === 'Duvet' ? 'duvet' : groups[group] ?? 'frame';
        if (computer === 'laptop' && id !== 'laptop') return;
        addPart(m, id);
        if (id === 'duvet') {
          assert.ok(m.geometry.attributes.bedCare.array.every(x => x === 1));
          assert.equal(m.morphTargetInfluences.length, 1);
          m.morphTargetInfluences[0] = 1;
          addPart(m, 'loft-rumpled', true);
        }
      });
    }
  }
}

const [r] = footprint;
const output = { footprint: { x0: roundCm(100*r.x0), x1: roundCm(100*r.x1), y0: roundCm(100*r.z0), y1: roundCm(100*r.z1) },
  spot: bedSpot(), choices, parts, textures };
const json = JSON.stringify(output) + '\n';
if (process.argv.includes('--check')) {
  const saved = JSON.parse(fs.readFileSync(file, 'utf8'));
  // Compare decoded pixels since different zlib builds can compress differently.
  for (const key of Object.keys(textures)) {
    assert.ok(isDeepStrictEqual(unpng(Buffer.from(saved.textures[key], 'base64')), unpng(Buffer.from(textures[key], 'base64'))), `loft-bed.json is stale: texture ${key}`);
    saved.textures[key] = textures[key];
  }
  // Not deepEqual: its report on two differing meshes takes over 13 GB and kills the runner.
  const now = JSON.parse(json), stale = Object.keys(now).filter(k => !isDeepStrictEqual(saved[k], now[k]));
  assert.ok(!stale.length, `loft-bed.json is stale (${stale.join(', ')}): review the Unreal port, then run node tools/unreal-engine/loft-bed.mjs`);
} else fs.writeFileSync(file, json);
console.log(choices.length, 'choices,', parts.length, 'parts,', Object.keys(textures).length, 'textures,', json.length, 'bytes');
