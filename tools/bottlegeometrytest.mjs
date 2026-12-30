// #3438. Test the actual room recipes in metres. Only drawing the canvas
// label is stubbed here, the offline browser check renders every label.
import assert from 'node:assert/strict';
import test from 'node:test';
import * as THREE from 'three';
import { WHISKIES, WINES, buildWhiskyBottle, buildWineBottle } from '../src/bottles.js';

const context = new Proxy({}, { get: () => () => {} });
globalThis.document = { createElement: () => ({ getContext: () => context }) };
const heights = [.261, .28, .2975, .2875, .281, .266, .327, .3125, .327, .323, .327, .315, .327, .323];
const widths = [.076, .085, .084, .08856, .079, .083, .076, .092, .076, .082, .076, .086, .076, .082];
const bounds = part => new THREE.Box3().setFromObject(part, true);
const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-6, a + ' vs ' + b);

for (const [i, spec] of [...WHISKIES, ...WINES].entries()) {
  test(spec.id + ' keeps its footprint, glass, liquid, closure and label', () => {
    const { model, kind } = i < WHISKIES.length ? buildWhiskyBottle(i) : buildWineBottle(i - WHISKIES.length);
    assert.equal(model.name, spec.id);
    assert.equal(kind, spec.kind ?? 'whisky');
    model.updateMatrixWorld(true);
    const glass = model.getObjectByName('Glass'), liquid = model.getObjectByName('Liquid');
    const label = model.getObjectByName('Label'), cap = model.getObjectByName(spec.kind ? 'Foil' : 'Cap');
    near(bounds(glass).min.y, 0);
    near(bounds(glass).max.x - bounds(glass).min.x, widths[i]);
    near(bounds(cap).max.y, heights[i]);
    assert.ok(bounds(glass).containsBox(bounds(liquid)));
    assert.ok(bounds(liquid).max.y < bounds(model.getObjectByName('Cork')).min.y);
    assert.equal(glass.material.color.getHex(), spec.glassColor);
    assert.equal(liquid.material.color.getHex(), spec.liquidColor);
    assert.equal(cap.material.color.getHex(), spec.capColor);
    assert.equal(label.material.map.colorSpace, THREE.SRGBColorSpace);
    // Look up at the punt, not through the foot. The liquid stays above the bottom.
    const bottom = new THREE.Raycaster(new THREE.Vector3(0, -.1, 0), new THREE.Vector3(0, 1, 0));
    const [base] = bottom.intersectObject(model);
    assert.equal(base.object, glass);
    assert.ok(base.point.y > .004);
    if (kind === 'whisky') return;
    // Both ring planes in the wine rack. The shoulder must narrow to a
    // supported neck. The outer foil, not the cork or the contents, touches.
    const contact = y => new THREE.Raycaster(new THREE.Vector3(-1, y, 0), new THREE.Vector3(1, 0, 0)).intersectObject(model)[0];
    const body = contact(.06), neck = contact(.27);
    assert.equal(body.object.name, 'Glass');
    assert.equal(neck.object.name, 'Sleeve');
    near(-body.point.x, widths[i] / 2);
    assert.ok(-neck.point.x > .013 && -neck.point.x < .021);
  });
}
