// The butterflies (#3559): Realism Foundry 3D's (realism-foundry-3d/butterfly.js, updated only with Foundry's sync.js), a brimstone and a small
// tortoiseshell for the cats to chase, and the wand's in the spell's colours. Foundry's own two wing shapes fold them; the body stays still.
import * as THREE from 'three';
import { butterfly } from './realism-foundry-3d/butterfly.js';
import { BUTTERFLY as B } from './config.js';

const made = {};
function figure(species, detail) {
  return made[species + detail] ??= (() => {
    const f = butterfly({ species, detail }), g = f.mesh.geometry;
    g.boundingBox = new THREE.Box3().setFromBufferAttribute(g.attributes.position); // open: three.js would count every fold of the wings, and the collection frames by this
    return Object.assign(f, { scale: B.width / (2 * g.boundingBox.max.x) });
  })();
}

/** How folded the wings are `t` s into its flight: 0 flat, 1 shut. */
export const butterflyFold = (t) => B.fold.max - (B.fold.max - B.fold.min) * Math.abs(Math.sin(t * B.fold.hz));
/** Fold the wings of `mesh` (one from here). */
export function foldButterfly(mesh, amount) { const f = mesh.userData.figure; f.fold(amount); mesh.morphTargetInfluences.splice(0, 2, ...f.mesh.morphTargetInfluences); return mesh; }

/** One of the cats' butterflies: `kind` of BUTTERFLY.species, its head along +z. They share the geometry. */
export function butterflyMesh(kind) {
  const f = figure(B.species[kind], 'full'), mesh = new THREE.Mesh(f.mesh.geometry, f.mesh.material);
  mesh.scale.setScalar(f.scale); mesh.userData.figure = f;
  return foldButterfly(mesh, B.fold.rest);
}

/** The wand's: Foundry's lighter tortoiseshell in greys, which the spell's colour tints, `n` of them in one draw; `material` is theirs. */
export function magicButterflies(material, n) {
  const f = figure('tortoiseshell', 'light'), g = f.mesh.geometry.clone(), c = g.attributes.color;
  for (let i = 0; i < c.count; i++) { const v = Math.min(1, B.magic.dark + Math.max(c.getX(i), c.getY(i), c.getZ(i)) * B.magic.light); c.setXYZ(i, v, v, v); }
  delete g.morphAttributes.normal; // (unlit)
  material.vertexColors = true;
  const mesh = n ? new THREE.InstancedMesh(g, material, n) : new THREE.Mesh(g, material);
  mesh.userData.figure = f;
  return mesh;
}
/** The wand's butterfly is this many times Foundry's. */
export const magicScale = (width) => width * figure('tortoiseshell', 'light').scale / B.width;

/** The painted butterfly mark the wand leaves on a wall, white so that the mark's colour tints it. */
export function paintButterfly(g, n) {
  const P = B.mark, point = (p, side) => [(.5 + side * p[0] * P.extent) * n, (.5 - p[1] * P.extent) * n];
  g.lineWidth = n * P.line; g.lineJoin = 'round';
  for (const side of [-1, 1]) for (const shape of [P.fore, P.hind]) {
    g.beginPath(); shape.contour.forEach((p, i) => { const [x, y] = point(p, side); if (i) g.lineTo(x, y); else g.moveTo(x, y); }); g.closePath(); g.fillStyle = '#fff'; g.fill(); g.strokeStyle = P.edge; g.stroke();
    g.beginPath(); g.moveTo(...point(shape.vein[0], side)); g.lineTo(...point(shape.vein[1], side)); g.strokeStyle = P.vein; g.stroke();
    const [x, z, r] = shape.mark, [mx, my] = point([x, z], side); g.beginPath(); g.arc(mx, my, r * P.extent * n, 0, Math.PI * 2); g.fillStyle = P.spot; g.fill();
  }
  g.fillStyle = P.body; for (const [x, y, rx, ry] of [P.abdomen, P.thorax]) { g.beginPath(); g.ellipse(x * n, y * n, rx * n, ry * n, 0, 0, Math.PI * 2); g.fill(); }
  g.beginPath(); g.arc(P.head[0] * n, P.head[1] * n, P.head[2] * n, 0, Math.PI * 2); g.fill(); g.strokeStyle = P.body;
  for (const [x, y, xx, yy] of P.antenna) { g.beginPath(); g.moveTo(x * n, y * n); g.lineTo(xx * n, yy * n); g.stroke(); }
}
