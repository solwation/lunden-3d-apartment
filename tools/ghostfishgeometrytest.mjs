import assert from 'node:assert/strict';
import { ghostItem, ghostItemTriangles } from '../src/ghostprops.js';
import { RIVER_FISH } from '../src/config.js';
const mesh=ghostItem('fish'),g=mesh.geometry,c=RIVER_FISH.ghost;
assert.equal(ghostItemTriangles('fish'),g.index.count/3);
assert.ok(ghostItemTriangles('fish')<=400);
const arrays=[g.index,...Object.values(g.attributes)].map(a=>a.array),bytes=[...new Set(arrays)].reduce((n,a)=>n+a.byteLength,0);
assert.ok(bytes<=24576);for(const a of arrays)assert.ok(a.every(Number.isFinite));
assert.deepEqual(g.boundingBox.min.toArray(),c.min);assert.deepEqual(g.boundingBox.max.toArray(),c.max);
{const p=g.attributes.position,down=Array.from({length:p.count},(_,i)=>i).filter(i=>p.getY(i)<c.min[1]+.005);assert.ok(down.every(i=>Math.abs(p.getX(i))<.02),'the narrow nose points down')}
assert.deepEqual(mesh.position.toArray(),[0,0,0]);assert.deepEqual(mesh.quaternion.toArray(),[0,0,0,1]);assert.deepEqual(mesh.scale.toArray(),[1,1,1]);
for(let i=0;i<100;i++){const other=ghostItem('fish');assert.equal(other.geometry,g);assert.equal(other.material,mesh.material)}
assert.equal(ghostItem('invalid-fish-category'),null);
console.log(`PASS indexed generic fish ${ghostItemTriangles('fish')} triangles/${bytes} B; finite attributes, exact legacy envelope, nose down, identity hand frame, bounded shared cache and unknown category`);
