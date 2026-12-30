// Compare the two Foundry releases with Three r170. The browser test checks
// the label maps separately. Omit their random UUIDs and the canvas pixels.
import { createHash } from 'node:crypto';
import { buildWhiskyBottle, buildWineBottle } from '../../../src/bottles.js';

const context = new Proxy({}, { get: () => () => {} });
globalThis.document = { createElement: () => ({ getContext: () => context }) };
for (let i = 0; i < 14; i++) {
  const { model } = i < 6 ? buildWhiskyBottle(i) : buildWineBottle(i - 6);
  const hash = createHash('sha256');
  model.updateMatrixWorld(true);
  model.traverse(o => {
    hash.update(JSON.stringify([o.name, o.matrixWorld.elements]));
    if (!o.isMesh) return;
    for (const [k, v] of Object.entries(o.geometry.attributes)) hash.update(k).update(v.array);
    if (o.geometry.index) hash.update(o.geometry.index.array);
    if (o.material.map) {
      hash.update(o.material.map.colorSpace);
      o.material.map = null;
    }
    hash.update(JSON.stringify(o.material.toJSON(), (k, v) =>
      ['metadata', 'uuid', 'textures', 'images', 'map'].includes(k) ? undefined : v));
  });
  console.log(model.name, hash.digest('hex'));
}
