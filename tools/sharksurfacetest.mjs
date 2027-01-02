// node tools/sharksurfacetest.mjs : the shark's forms in the game's frame (#3557, src/sharkfigure.js) and the remote players' held fin.
import assert from 'node:assert/strict';
import { ghostItem, ghostItemTriangles } from '../src/ghostprops.js';
import { SHARK as S } from '../src/config.js';
import { carcassGeometry, finGeometry, skeletonGeometry, swimmerGeometry } from '../src/sharkfigure.js';

const near = (a, b, by = 1e-5) => assert.ok(Math.abs(a - b) < by, `${a} is not ${b}`);
const tris = (g) => (g.index ?? g.attributes.position).count / 3, forms = { swimmer: swimmerGeometry(), shadow: swimmerGeometry(true), carcass: carcassGeometry(), bones: skeletonGeometry() };
for (const [name, g] of Object.entries(forms)) {
  for (const a of Object.values(g.attributes)) assert.ok(a.array.every(Number.isFinite), name);
  near(g.boundingBox.max.z - g.boundingBox.min.z, S.len);
  assert.ok(!Object.keys(g.morphAttributes).length);
}
assert.equal(swimmerGeometry(), forms.swimmer, 'made once');
for (const k of ['carcass', 'bones']) near(forms[k].boundingBox.min.y, 0);
assert.ok(tris(forms.carcass) < 10000 && tris(forms.bones) < 5000 && tris(forms.shadow) < 1600);
/** The mean place of the vertices `pick` takes. */
const mean = (g, axis, pick) => { const p = g.attributes.position, c = g.attributes.color; let sum = 0, n = 0; for (let i = 0; i < p.count; i++) if (pick(c.getX(i), c.getY(i), c.getZ(i), p.getZ(i))) { sum += p.getComponent(i, axis); n++; } assert.ok(n); return sum / n; };
const teeth = (r, g, b) => r > 0.9 && g > 0.8 && b > 0.65;
assert.ok(mean(forms.carcass, 2, teeth) > 0.8 && mean(forms.swimmer, 2, teeth) > 0.8, 'the nose towards +z');
assert.ok(mean(forms.carcass, 0, (r, g, b, z) => r > 0.1 && r > 4 * g && z < 0.5) < -0.2, 'the cut, so the back, towards -x');
for (const h of [S.fin, S.fin * 1.15]) for (const cut of [false, true]) {
  const g = finGeometry(h, cut), p = g.attributes.position; near(g.boundingBox.max.y, h); near(g.boundingBox.min.y, 0);
  let tip = 0; for (let i = 0; i < p.count; i++) if (p.getY(i) > p.getY(tip)) tip = i;
  assert.ok(p.getZ(tip) < 0, 'the tip swept back, so the leading edge towards +z');
}
const proxy = ghostItem('sharkfin'), pg = proxy.geometry, c = pg.attributes.color;
assert.ok(ghostItemTriangles('sharkfin') <= 80);
for (const k of ['min', 'max']) pg.boundingBox[k].toArray().forEach((v, i) => near(v, S.ghost[k][i], 1e-6));
for (const a of Object.values(pg.attributes)) assert.ok(a.array.every(Number.isFinite));
assert.equal(pg, ghostItem('sharkfin').geometry); assert.equal(proxy.material, ghostItem('sharkfin').material);
assert.ok(Array.from({ length: c.count }, (_, i) => c.getX(i) > 0.1 && c.getX(i) > 4 * c.getY(i)).some(Boolean), 'the red cut');
console.log(`PASS shark forms (${Object.entries(forms).map(([k, g]) => `${k} ${tris(g)}`).join(', ')} tri, fin ${tris(finGeometry())}), their frame, the cut and the remote fin ${ghostItemTriangles('sharkfin')} tri in its old box`);
