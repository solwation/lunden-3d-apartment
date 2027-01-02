// #3530: the hair, hats and clothes of avatar-person-pieces.mjs on the body of avatar-person.mjs, posed and shaped as Unreal does it: the hair
// covers the scalp and is the web's, it stays inside the hats, no edge of the skin shows beside a garment, and no leg comes through a skirt.
//   node --test tools/unreal-engine/tests/avatar-person-pieces.test.mjs    (seven minutes)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

globalThis.self ??= globalThis;
const T = await import('three');
const { build } = await import('../avatar-person.mjs');
const { pieces } = await import('../avatar-person-pieces.mjs');
const { plain, weightsOf } = await import('../avatar-person-rules.mjs');
const { boneMoves, drawn, dress, freeHands, stand, stride } = await import('../avatar-person-bake.mjs');
const { jointOf } = await import('../avatar-glb.mjs');
const { NAMES, poseOlof, seatedPose } = await import('../../../src/olof.js');

const bodies = JSON.parse(fs.readFileSync(new URL('../avatar-person.json', import.meta.url))), data = JSON.parse(fs.readFileSync(new URL('../avatar-person-pieces.json', import.meta.url)));
const at = (p, i) => [p[3 * i], p[3 * i + 1], p[3 * i + 2]], sub = (a, b) => a.map((v, i) => v - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], unit = (a) => { const l = Math.hypot(...a) || 1; return a.map((v) => v / l); };
/** A mesh's points for morph weights. */
const shaped = (mesh, weights) => { const pos = Float64Array.from(mesh.pos); for (const m of mesh.morphs) { const w = weights[m.name]; if (w) for (let i = 0; i < pos.length; i++) pos[i] += w * m.pos[i]; } return pos; };
/** And as its bones stand. */
function posed(mesh, pos, moves) {
  const of = Object.fromEntries(NAMES.map((n, k) => [jointOf[n], moves[k]])), out = new Float64Array(pos.length), v = new T.Vector3(), sum = new T.Vector3();
  for (let i = 0; i < pos.length / 3; i++) { sum.set(0, 0, 0); for (let c = 0; c < 4; c++) { const w = mesh.we[4 * i + c]; if (w) sum.addScaledVector(v.fromArray(pos, 3 * i).applyMatrix4(of[mesh.jo[4 * i + c]]), w); } sum.toArray(out, 3 * i); }
  return out;
}
/** How far along `way` from `from` the surface lies: [nearest, farthest], within `reach` of the line's middle. */
function hits(pos, index, from, way, near = null) {
  let lo = Infinity, hi = -Infinity;
  for (let t = 0; t < index.length; t += 3) {
    const a = at(pos, index[t]); if (near && Math.abs(a[0] - from[0]) + Math.abs(a[1] - from[1]) + Math.abs(a[2] - from[2]) > near) continue;
    const u = sub(at(pos, index[t + 1]), a), v = sub(at(pos, index[t + 2]), a), p = cross(way, v), det = dot(u, p); if (Math.abs(det) < 1e-14) continue;
    const s = sub(from, a), x = dot(s, p) / det; if (x < 0 || x > 1) continue;
    const q = cross(s, u), y = dot(way, q) / det; if (y < 0 || x + y > 1) continue;
    const d = dot(v, q) / det; lo = Math.min(lo, d); hi = Math.max(hi, d);
  }
  return [lo, hi];
}
const every = (list, n) => list.filter((_, i) => i % n === 0), styles = ['short', 'buzz', 'curls', 'loose', 'high_tail', 'chignon'];
const ONLY = process.env.LUNDEN_PERSON?.split(','); // (a figure or two while working on one)
const WHO = { man: [{ height: 192, years: 66, headWidth: 8, headLength: 1, ears: 7 }, { height: 158, bodyBuild: 7, years: 48, neck: 7, jaw: 7 }], woman: [{ height: 184, years: 30, neck: 1, ears: 1 }, { height: 152, bodyBuild: 7, years: 76, headWidth: 1 }], child: [{ height: 176, years: 16, bodyBuild: 2 }, { height: 108, years: 5, headWidth: 7, headLength: 7 }] };

for (const [id, sets] of Object.entries(WHO)) if (!ONLY || ONLY.includes(id)) test(id, async (t) => {
  const { f, list } = pieces(id, (kind, name) => kind === 'hair' ? styles.includes(name) : ['top', 'bottom', 'hat'].includes(kind) || kind === 'shoes' || kind === 'socks' || name === 'brows' || name === 'full'), made = Object.fromEntries([...list].map((p) => [`${p.kind} ${p.name}`, p.mesh]));
  const base = bodies.figures[id].base, rules = { ...f.rules, sliders: [...f.rules.sliders, ...data.sliders] }, skin = f.body.mesh, [from, n] = f.body.spans.Skin, index = [...skin.index].filter((i, k, all) => { const a = all[k - k % 3]; return a >= from && a < from + n; }), head = jointOf.head;
  const onHead = []; for (let i = from; i < from + n; i++) { let w = 0; for (let c = 0; c < 4; c++) if (skin.jo[4 * i + c] === head) w += skin.we[4 * i + c]; if (w > .99) onHead.push(i); }
  const looks = [base, ...sets.map((s) => ({ ...base, ...s }))].map((fields) => ({ fields, weights: weightsOf(rules, fields) }));
  const centreOf = (pos) => { const top = Math.max(...onHead.map((i) => pos[3 * i + 1])), z = onHead.map((i) => pos[3 * i + 2]); return [0, top - .1, (Math.min(...z) + Math.max(...z)) / 2]; };

  await t.test('the files are these', () => { for (const [k, mesh] of Object.entries(made)) { const row = data.pieces.find((p) => p.figure === id && `${p.kind} ${p.name}` === k); assert.equal(row.vertices, mesh.n, k); assert.deepEqual(row.morphs, mesh.morphs.map((m) => m.name), k); } });
  await t.test('hair covers the scalp of every shape', () => {
    for (const name of styles) {
      const hair = made[`hair ${name}`]; let covered;
      for (const { fields, weights } of looks) {
        const pos = shaped(skin, weights), over = shaped(hair, weights), c = centreOf(pos), shown = [];
        covered ??= every(onHead, 3).filter((i) => { const p = at(pos, i), [, far] = hits(over, hair.index, c, unit(sub(p, c))); return far > Math.hypot(...sub(p, c)) + .001; });
        for (const i of covered) { const p = at(pos, i), [, far] = hits(over, hair.index, c, unit(sub(p, c))); if (far < Math.hypot(...sub(p, c)) - .0005) shown.push(i); }
        assert.ok(covered.length > 30 && shown.length <= .03 * covered.length, `${name} ${JSON.stringify(fields)}: ${shown.length} of ${covered.length} places of the scalp show`);
      }
    }
  });
  await t.test('hair stays inside the hats', () => {
    for (const hat of ['cap', 'cap_back', 'knit', 'felt']) for (const name of styles) {
      const hair = made[`hair ${name}`], lid = made[`hat ${hat}`];
      for (const { fields, weights } of looks) {
        const w = { ...weights, ['hair_' + hat]: 1 }, pos = shaped(skin, w), over = shaped(hair, w), on = shaped(lid, w), c = centreOf(pos); let under = 0, out = 0;
        for (let i = 0; i < hair.n; i += 7) { const p = at(over, i), far = Math.hypot(...sub(p, c)), [, most] = hits(on, lid.index, c, unit(sub(p, c))); if (most > 0 && p[1] > c[1]) { under++; if (far > most + .0015) out++; } }
        assert.ok(under > 40 && out <= .03 * under, `${name} under ${hat} ${JSON.stringify(fields)}: ${out} of ${under} outside`);
      }
    }
  });
  await t.test('shaped hair is where the web grows it', () => {
    for (const [{ fields, weights }, most] of id === 'child' ? [[looks.at(-1), .008], [looks[1], .012]] : [[looks[1], .008]]) { // (a teenager is half a metre taller than the child the hair is grown on)
    const look = { ...plain(fields), hairLength: 4 };
    for (const [style, haircut, name] of [[0, 0, 'short'], [1, 0, 'loose']]) {
      const web = build({ ...look, style, haircut }, ['Hair'], false, { options: { hair: name, hairDetail: 'low' } }).parts.Hair.pos, mine = shaped(made[`hair ${name}`], weights); let sum = 0;
      assert.equal(web.length, mine.length); for (let i = 0; i < web.length / 3; i++) sum += Math.hypot(...sub(at(web, i), at(mine, i))) / (web.length / 3);
      t.diagnostic(`${name}: ${(1000 * sum).toFixed(1)} mm from the web's on average`); assert.ok(sum < most, `${name} ${JSON.stringify(fields)} ${sum}`);
    }
    }
  });
  await t.test('no edge of skin or trousers shows beside the clothes, and no arm comes through a sleeve', () => {
    const rim = (pos, ids, wanted) => { // the points on open edges, by place, with the way out of the surface
      const key = (i) => at(pos, i).map((v) => Math.round(v * 2e4)).join(), count = new Map(), way = new Map();
      for (let q = 0; q < ids.length; q += 3) { const [a, b, c] = [0, 1, 2].map((k) => ids[q + k]), nor = cross(sub(at(pos, b), at(pos, a)), sub(at(pos, c), at(pos, a))); for (const [x, y] of [[a, b], [b, c], [c, a]]) { const k = [key(x), key(y)].sort().join('|'); count.set(k, [...count.get(k) ?? [], x, y]); } for (const i of [a, b, c]) { const k = key(i), s = way.get(k) ?? [0, 0, 0]; nor.forEach((v, j) => { s[j] += v; }); way.set(k, s); } }
      return [...new Set([...count.values()].filter((l) => l.length === 2).flat())].filter(wanted).map((i) => [i, unit(way.get(key(i)))]);
    };
    const problems = [], around = [-1, 0, 1].flatMap((x) => [-1, 0, 1].flatMap((y) => [-1, 0, 1].map((z) => [x, y, z]))).filter((d) => d.some(Boolean)).map(unit); // (a seated waist is folded in at the groin: only what is seen from some side counts)
    for (const [{ fields, weights }, room] of [[looks.at(-1), 1], ...id === 'child' ? [[looks[1], 3]] : []]) { // (a teenager is far from the child of 125 cm that the clothes are cut on: up to three times as much shows)
    const { avatar, person } = dress(plain(fields)), k = avatar.object.scale.y, hold = { at: [-.15, 1.15, .35], pole: [-.9, -.5, -.3] }, arms = new Set(['shoulder', 'elbow'].flatMap((j) => ['L', 'R'].map((s) => jointOf[j + s])));
    const covered = ['long', 'hoodie', 'jacket', 'coat'], poses = { stand: () => stand(avatar), hold: () => { for (let i = 0; i < 20; i++) avatar.update(.05, { motionFrame: [0, 0, 0], hands: { R: hold } }); }, sit: () => poseOlof(avatar, seatedPose(.45 / k)) };
    const main = (mesh, i) => { let best = 0; for (let c = 1; c < 4; c++) if (mesh.we[4 * i + c] > mesh.we[4 * i + best]) best = c; return mesh.jo[4 * i + best]; };
    for (const [pose, set] of Object.entries(poses)) {
      set(); freeHands(avatar); person.sync(); avatar.object.updateMatrixWorld(true); const moves = boneMoves(avatar), of = (mesh) => posed(mesh, shaped(mesh, weights), moves), bare = of(skin), drawn = posed(skin, shaped(skin, { ...weights, under_sleeves: 1 }), moves);
      for (const top of ['tee', 'long', 'tank', 'hoodie', 'jacket', 'coat']) {
        const body = covered.includes(top) ? drawn : bare, cloth = made[`top ${top}`], on = of(cloth), second = cloth.cuts[0] ?? cloth.index.length, shell = cloth.index.slice(0, second), both = Float64Array.from([...body, ...on]), ids = [...index, ...[...cloth.index.slice(second)].map((i) => i + skin.n)], of2 = (i) => i < skin.n ? main(skin, i) : main(cloth, i - skin.n);
        // The tank top: Foundry's own shoulder has a slit with 14 open edges (realism-foundry-3d#336). Back to .04 when that is closed.
        const edge = rim(both, ids, (i) => arms.has(of2(i)) || of2(i) === jointOf.torso), open = edge.filter(([i, way]) => { const p = at(both, i), [lo, hi] = hits(on, shell, p, way, .2); return !(hi > -.002 && lo < .06); });
        if (open.length > Math.max(.04 * room, top === 'tank' ? .18 : 0) * edge.length) problems.push(`${pose} ${top}: ${open.length} of ${edge.length} edge points of the skin are bare`);
        if (covered.includes(top)) { // (with the arm drawn in)
           const arm = []; for (let i = from; i < from + n; i++) if (arms.has(main(skin, i))) arm.push(i); let out = 0, inside = 0; for (const i of every(arm, 4)) { const way = unit([...skin.nor.slice(3 * i, 3 * i + 3)]), turn = of({ ...skin, n: 1, pos: Float64Array.from(at(skin.pos, i).map((v, j) => v + way[j] * .001)), jo: skin.jo.slice(4 * i, 4 * i + 4), we: skin.we.slice(4 * i, 4 * i + 4), morphs: [] }), still = of({ ...skin, n: 1, pos: Float64Array.from(at(skin.pos, i)), jo: skin.jo.slice(4 * i, 4 * i + 4), we: skin.we.slice(4 * i, 4 * i + 4), morphs: [] }), w = unit(sub([...turn], [...still])), [lo, hi] = hits(on, shell, at(body, i), w, .2); if (hi > -.03 && lo < .05) { inside++; if (hi < -.001) out++; } }
          if (inside < 20 || out > .03 * room * inside) problems.push(`${pose} ${top}: ${out} of ${inside} places of the arms come through`); }
        for (const legs of ['trousers', 'shorts']) { const b = made[`bottom ${legs}`], under = of(b), shown = rim(under, [...b.index.slice(0, b.cuts[0] ?? b.index.length)], (i) => main(b, i) === jointOf.hips || main(b, i) === jointOf.torso).filter(([i, way]) => { const [, hi] = hits(on, shell, at(under, i), way, .3); return hi > -.03 && hi < -.004; }).filter(([i, way]) => around.some((d) => { const p = at(under, i).map((v, j) => v + way[j] * .0005 + d[j] * .002); return ![[on, cloth.index], [under, b.index], [body, skin.index]].some(([pos, index]) => hits(pos, index, p, d)[1] >= 0); })); if (shown.length > 6 * room) problems.push(`${pose} ${top} over ${legs}: ${shown.length} points of the waist show`); }
      }
    }
    avatar.dispose();
    }
    assert.deepEqual(problems, []);
  });
  await t.test('in a long step the hem goes round both legs, as on the web', () => {
    const { avatar, person, root } = dress(plain({ ...base, legs: 3 })), mesh = made['bottom skirt'], weights = weightsOf(rules, base), skirt = root.getObjectByName('Skirt');
    for (const side of ['L', 'R']) {
      stride(avatar, side); person.sync(); avatar.object.updateMatrixWorld(true);
      const moves = boneMoves(avatar), web = drawn(skirt, avatar).pos, ids = []; for (let i = 0; i < mesh.n; i++) if (Math.round(mesh.uv[2 * i]) === 2) ids.push(i);
      const low = Math.min(...ids.map((i) => mesh.pos[3 * i + 1])), hem = every(ids.filter((i) => mesh.pos[3 * i + 1] < low + .04), 3);
      const off = (more) => { const pos = posed(mesh, shaped(mesh, { ...weights, ...more }), moves); return hem.map((i) => { let best = 1; for (let j = 0; j < web.length; j += 3) best = Math.min(best, Math.hypot(pos[3 * i] - web[j], pos[3 * i + 1] - web[j + 1], pos[3 * i + 2] - web[j + 2])); return best; }).sort((a, b) => a - b); };
      const without = off({}), now = off({ ['stride_' + side.toLowerCase()]: 1 }), top = (v) => v[Math.floor(.95 * v.length)];
      t.diagnostic(`${id} ${side}: the hem is ${(1000 * top(without)).toFixed()} mm off without, ${(1000 * top(now)).toFixed()} mm with`);
      assert.ok(hem.length > 20 && top(now) < .012 && top(now) < .5 * top(without), `${side}: ${top(without)} -> ${top(now)}`);
    }
    avatar.dispose();
  });
  await t.test('no leg comes through a skirt or its shirt out of it, and boots and socks cover the leg', () => {
    const problems = [], main = (mesh, i) => { let best = 0; for (let c = 1; c < 4; c++) if (mesh.we[4 * i + c] > mesh.we[4 * i + best]) best = c; return mesh.jo[4 * i + best]; }, region = (mesh, i) => Math.round(mesh.uv[2 * i]);
    for (const { fields, weights } of looks) {
      const { avatar, person } = dress(plain(fields)), k = avatar.object.scale.y, turn = (o) => () => { stand(avatar); for (const [b, x] of Object.entries(o)) avatar.bones[b].rotation.x = x; };
      const poses = { stand: () => stand(avatar), sit: () => poseOlof(avatar, seatedPose(.45 / k)), walk: turn({ thighL: -.4, thighR: .3, kneeL: .15, kneeR: .4 }), long: () => stride(avatar, 'R'), step: turn({ thighR: -.9, kneeR: .9 }) };
      for (const [pose, set] of Object.entries(poses)) {
        set(); person.sync(); avatar.object.updateMatrixWorld(true); const moves = boneMoves(avatar), of = (mesh, more) => posed(mesh, shaped(mesh, { ...weights, ...more }), moves);
        const beyond = (pos, ids, ways, on, index, slack) => { let out = 0, seen = 0; for (const i of ids) { const [lo, hi] = hits(on, index, at(pos, i), ways(i), .25); if (hi < -.06 || lo > .2 || hi === -Infinity) continue; seen++; if (hi < -slack) out++; } return [out, seen]; };
        for (const name of ['skirt', 'dress']) {
          const mesh = made[`bottom ${name}`], pos = of(mesh, { walk: { stride_l: .59 }, long: { stride_r: 1 } }[pose] ?? {}), dye = name === 'dress' ? 1 : 2, shell = []; for (let q = 0; q < mesh.index.length; q += 3) if (region(mesh, mesh.index[q]) === dye && (mesh.cuts[0] ?? Infinity) > q) shell.push(...mesh.index.slice(q, q + 3));
          const waist = Math.max(...shell.map((i) => mesh.pos[3 * i + 1])), hem = Math.min(...shell.map((i) => mesh.pos[3 * i + 1])), hips = at(pos, shell.find((i) => mesh.pos[3 * i + 1] > waist - .004));
          const legs = []; for (let i = 0; i < mesh.n; i++) if (region(mesh, i) !== dye && mesh.pos[3 * i + 1] > hem + .03 && mesh.pos[3 * i + 1] < waist - .03) legs.push(i);
          const thigh = { L: NAMES.indexOf('thighL'), R: NAMES.indexOf('thighR') }, outward = (i) => { const s = mesh.pos[3 * i] > 0 ? 'L' : 'R', c = mesh.pos.slice(3 * i, 3 * i + 3), way = new T.Vector3(.5 * c[0], 0, c[2]).normalize(); return way.transformDirection(moves[mesh.pos[3 * i + 1] > hem + .22 ? NAMES.indexOf('hips') : thigh[s]]).toArray(); };
          // (at most 6.9 % measured, deep in the folds: no leg shows in the sheet of capture-avatar-person.cjs)
          const [out, seen] = beyond(pos, every(legs, 3), outward, pos, shell, .004); if (seen < 40 || out > .07 * seen) problems.push(`${pose} ${name} ${JSON.stringify(fields)}: ${out} of ${seen} places of the legs come through`);
          if (pose === 'stand') for (const top of ['tee', 'hoodie', 'tank']) { const cloth = made[`top ${top}`], on = of(cloth, { tucked: 1 }), low = []; for (let i = 0; i < cloth.n; i++) if (main(cloth, i) === jointOf.hips && cloth.pos[3 * i + 1] < waist - .012) low.push(i);
            const [bare, all] = beyond(on, low, (i) => unit([on[3 * i], 0, on[3 * i + 2]]), pos, shell, .002); if (bare > .02 * all) problems.push(`${top} ${JSON.stringify(fields)}: ${bare} of ${all} places hang out of the ${name}`); }
        }
        if (pose === 'stand' || pose === 'sit') { // the calf inside the boot and the sock
          const mesh = made['bottom shorts'], foot = jointOf.footL, calf = jointOf.kneeL;
          for (const [kind, more] of [['shoes boots', { under_boots: 1 }], ['socks socks', { under_socks: 1 }]]) {
            const over = made[kind], on = of(over), pos = of(mesh, more), high = Math.max(...Array.from({ length: over.n }, (_, i) => over.pos[3 * i + 1])) - .02, legs = []; for (let i = 0; i < mesh.n; i++) if (region(mesh, i) === 0 && [foot, calf].includes(main(mesh, i)) && mesh.pos[3 * i + 1] < high) legs.push(i);
            const mid = (i) => { const c = legs.filter((j) => Math.abs(mesh.pos[3 * j + 1] - mesh.pos[3 * i + 1]) < .02), m = [0, 2].map((a) => c.reduce((s, j) => s + mesh.pos[3 * j + a] / c.length, 0)); return new T.Vector3(mesh.pos[3 * i] - m[0], 0, mesh.pos[3 * i + 2] - m[1]).normalize().transformDirection(moves[NAMES.indexOf('kneeL')]).toArray(); };
            const [out, seen] = beyond(pos, legs, mid, on, over.index, .001); if (seen < 20 || out > .05 * seen) problems.push(`${pose} ${kind} ${JSON.stringify(fields)}: ${out} of ${seen} places of the calf show`);
          }
        }
      }
      avatar.dispose();
    }
    assert.deepEqual(problems, []);
  });
});

test('light enough for several players', () => {
  const most = (figure, kind) => Math.max(0, ...data.pieces.filter((p) => p.figure === figure && p.kind === kind).map((p) => p.triangles));
  for (const figure of Object.keys(bodies.figures)) { const all = bodies.figures[figure].meshes.body.triangles + [...new Set(data.pieces.map((p) => p.kind))].filter((k) => k !== 'socks').reduce((s, k) => s + most(figure, k), 0); assert.ok(all < 62000, // (knitted feet replace the bare ones in sandals)
    `${figure}: ${all} triangles with the heaviest of everything`); }
  for (const p of data.pieces) assert.ok(p.morphs.length <= 36 && p.vertices < 13000, `${p.mesh} ${p.morphs.length} ${p.vertices}`);
});
