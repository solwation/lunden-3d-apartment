// #3530: the meshes of avatar-person.mjs on the looks' skeleton, posed as Unreal poses them (linear skinning on the figure's 15 bones, its
// height scale and head scale), against the web's own person: feet on the floor, hands, head and height.
//   node --test tools/unreal-engine/tests/avatar-person.test.mjs    (about a minute)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

globalThis.self ??= globalThis;
const T = await import('three');
const { BODY, FIGURES, figure, shaped } = await import('../avatar-person.mjs');
const { plain, weightsOf } = await import('../avatar-person-rules.mjs');
const { boneMoves, dress, drawn, freeHands, stand } = await import('../avatar-person-bake.mjs');
const { ibm, jointOf } = await import('../avatar-glb.mjs');
const { NAMES, bindAt, poseOlof, seatedPose } = await import('../../../src/olof.js');

const data = JSON.parse(fs.readFileSync(new URL('../avatar-person.json', import.meta.url)));
const middle = (points) => { const out = [0, 0, 0]; for (let i = 0; i < points.length; i++) out[i % 3] += points[i] / (points.length / 3); return out; };
const gap = (a, b) => Math.hypot(...a.map((v, i) => v - b[i]));

/** The part's points for the figure's pose, in metres in the figure's own frame. */
function posed(f, rest, part, avatar) {
  const { mesh, spans } = BODY.includes(part) ? f.body : f.clothes, [from, n] = spans[part], pos = rest[part], out = new Float64Array(3 * n), moves = boneMoves(avatar), v = new T.Vector3(), sum = new T.Vector3();
  const of = NAMES.map((name) => jointOf[name]), k = avatar.object.scale.y;
  for (let i = 0; i < n; i++) {
    sum.set(0, 0, 0); let total = 0;
    for (let c = 0; c < 4; c++) { const w = mesh.we[4 * (from + i) + c]; if (w) { total += w; sum.addScaledVector(v.fromArray(pos, 3 * i).applyMatrix4(moves[of.indexOf(mesh.jo[4 * (from + i) + c])]), w); } }
    assert.ok(Math.abs(total - 1) < 1e-5); sum.multiplyScalar(k).toArray(out, 3 * i);
  }
  return out;
}

test('the GLB skeleton is the figure\'s own', () => {
  for (const name of NAMES) { const m = new Float32Array(ibm.buffer.slice(ibm.byteOffset + 64 * jointOf[name], ibm.byteOffset + 64 * (jointOf[name] + 1))), b = bindAt(name); assert.ok(Math.hypot(m[12] + b.x, m[13] + b.y, m[14] + b.z) < 1e-5, name); }
});

for (const [id, set] of [['man', { height: 188, bodyBuild: 6 }], ['child', { height: 118, years: 7 }]]) test(`${id}: feet, hands, head and height are the web's`, () => {
  const f = figure(id), fields = { ...FIGURES[id].base, ...set }, rest = shaped(f, weightsOf(f.rules, fields)), { avatar, person, root } = dress(plain(fields)), k = avatar.object.scale.y;
  const hold = { at: [-.15, 1.15, .35], pole: [-.9, -.5, -.3] };
  const poses = { stand: [() => stand(avatar), .01], idle: [() => { for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 0, 0] }); }, .01],
    hold: [() => { for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 0, 0], hands: { R: hold } }); }, .01], sit: [() => poseOlof(avatar, seatedPose(.45 / k)), .045] };
  for (const [name, [pose, limit]] of Object.entries(poses)) {
    pose(); freeHands(avatar);
    avatar.handFree = [0, 0]; // (the web also keeps an empty hand 3-5 cm clear of the body and the clothes, ec62ad146; the figure's own bones do not: #3097)
    person.sync(); avatar.object.updateMatrixWorld(true);
    const web = (part) => drawn(root.getObjectByName(part), avatar).pos.map((v) => v * k), skin = posed(f, rest, 'Skin', avatar), theirs = web('Skin');
    const { mesh, spans: { Skin: [from] } } = f.body;
    for (const s of ['L', 'R']) { // the whole hand, as the web holds it, and where the figure's own hand bone is
      const ids = []; for (let i = 0; i < skin.length / 3; i++) if (mesh.jo[4 * (from + i)] === jointOf['hand' + s] && mesh.we[4 * (from + i)] > .99) ids.push(i);
      const at = (p) => middle(ids.flatMap((i) => [...p.slice(3 * i, 3 * i + 3)])), bone = avatar.object.worldToLocal(avatar.bones['hand' + s].getWorldPosition(new T.Vector3())).multiplyScalar(k).toArray();
      assert.ok(ids.length > 200 && gap(at(skin), at(theirs)) < .02, `${name} hand${s} ${gap(at(skin), at(theirs))}`);
      assert.ok(gap(at(skin), bone) < .13 * k, `${name} hand${s} from its bone ${gap(at(skin), bone)}`);
    }
    const soles = posed(f, rest, 'Soles', avatar), low = (p) => p.reduce((m, v, i) => i % 3 === 1 ? Math.min(m, v) : m, 9), high = (p) => p.reduce((m, v, i) => i % 3 === 1 ? Math.max(m, v) : m, -9);
    assert.ok(Math.abs(low(soles) - low(web('Soles'))) < .005, `${name} soles ${low(soles)}`);
    if (name === 'stand') { assert.ok(Math.abs(low(soles)) < .005, 'floor ' + low(soles)); assert.ok(Math.abs(high(skin) - high(theirs)) < .01 && Math.abs(high(skin) - fields.height / 100) < .02, `height ${high(skin)} ${high(theirs)}`); }
    const head = gap(middle(posed(f, rest, 'Mouth', avatar)), middle(web('Mouth')));
    assert.ok(head < limit, `${name} head ${head}`);
  }
  for (const m of ['body', 'clothes']) assert.deepEqual(data.figures[id].meshes[m].morphs, f[m].mesh.morphs.map((x) => x.name));
  avatar.dispose();
});

test('a figure is light enough for several players, and every slider and expression moves something', () => {
  for (const f of Object.values(data.figures)) {
    assert.ok(f.meshes.body.triangles + f.meshes.clothes.triangles < 27000);
    for (const name of data.live) assert.ok(f.meshes.body.morphs.includes(name), name);
    for (const s of f.sliders) assert.ok(s.min && s.max, s.field);
  }
});
