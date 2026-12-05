// #2489: the web's fixed wall/floor/ceiling contact AO (src/ao.js buildWallAO/buildAO), copied from the actual built
// overlays of L1007 and the visitable flats (L1004, L1201), for a native depth-tested multiply in Unreal.
import * as THREE from 'three';
import { AO, UNIT_TOP } from '../../src/config.js';

const r5 = (v) => Math.round(v * 1e5) / 1e5;

function base64Png(canvas) {
  const url = canvas?.toDataURL?.('image/png');
  if (!url?.startsWith('data:image/png;base64,')) throw Error('Surface AO: unreadable source floor/ceiling canvas');
  return url.slice('data:image/png;base64,'.length);
}

function checkBlend(mesh) {
  const m = mesh.material;
  if (m.side !== THREE.FrontSide || m.blending !== THREE.CustomBlending || m.blendEquation !== THREE.AddEquation
      || m.blendSrc !== THREE.DstColorFactor || m.blendDst !== THREE.ZeroFactor || !m.depthTest || m.depthWrite
      || m.toneMapped || m.fog || !m.polygonOffset || m.polygonOffsetFactor !== -2 || m.polygonOffsetUnits !== -2
      || mesh.renderOrder !== 1)
    throw Error('Surface AO: changed source display/depth contract');
}

const key = (positions) => positions.map(p => p.map(v => v.toFixed(5)).join(',')).sort().join(';');

/**
 * `ported`: triangle lists ({positions}) already reproduced by another path (#2372 east wall, #2484 west wall);
 * they are left out here so no surface is multiplied twice.
 */
export function surfaceAO(world, ported = []) {
  const skip = new Set(ported.flatMap(list => list.map(t => key(t.positions))));
  const owners = [{ id: 'l1007', root: world.object }, ...(world.units ?? []).map(u => ({ id: u.id, root: u.object }))];
  const seen = new Set(), units = [];
  let skipped = 0, coefficients = null;
  const v = new THREE.Vector3();
  for (const { id, root } of owners) {
    root.updateMatrixWorld(true);
    const walls = [], planes = [];
    root.traverse(mesh => {
      if (!mesh.isMesh || seen.has(mesh)) return;
      const m = mesh.material;
      if (owners.some(o => o.root !== root && o.root !== world.object && isInside(mesh, o.root))) return;
      if (mesh.name === 'wall-ao') {
        seen.add(mesh); checkBlend(mesh);
        const p = mesh.geometry.getAttribute('position'), d = mesh.geometry.getAttribute('aDist');
        if (mesh.geometry.index || !d || d.itemSize !== 4 || p.count !== d.count || p.count % 3)
          throw Error('Surface AO: changed wall-ao source attributes');
        const coeff = Object.fromEntries(['Floor', 'Ceil', 'Corner'].map(n => {
          const u = m.uniforms?.['u' + n]?.value;
          if (!u || !(u.x >= 0 && u.x <= 1 && u.y > 0)) throw Error('Surface AO: changed wall-ao coefficients');
          return [n.toLowerCase(), [u.x, u.y]];
        }));
        if (coefficients && JSON.stringify(coefficients) !== JSON.stringify(coeff)) throw Error('Surface AO: mixed wall-ao coefficients');
        coefficients = coeff;
        const positions = [], dist = [];
        for (let i = 0; i < p.count; i += 3) {
          const tri = [0, 1, 2].map(k => v.fromBufferAttribute(p, i + k).applyMatrix4(mesh.matrixWorld).toArray());
          if (skip.has(key(tri))) { skipped++; continue; }
          for (let k = 0; k < 3; k++) {
            positions.push(...tri[k].map(r5));
            dist.push(d.getX(i + k), d.getY(i + k), d.getZ(i + k), d.getW(i + k));
          }
        }
        if (!dist.every(x => Number.isFinite(x) && x >= 0)) throw Error('Surface AO: invalid wall-ao distances');
        const ys = positions.filter((_, i) => i % 3 === 1);
        walls.push({ triangles: positions.length / 9, yMin: r5(Math.min(...ys)), yMax: r5(Math.max(...ys)),
          positions, aDist: dist.map(r5) });
        return;
      }
      // buildAO's two planes sit in a group beside the same level's wall-ao mesh (src/world.js levelParts)
      if (m?.isMeshBasicMaterial && m.blendSrc === THREE.DstColorFactor && m.map?.image?.toDataURL
          && mesh.parent?.parent?.children.some(c => c.name === 'wall-ao')) {
        seen.add(mesh); checkBlend(mesh);
        const tex = m.map;
        if (tex.flipY || tex.colorSpace !== THREE.SRGBColorSpace) throw Error('Surface AO: changed floor/ceiling map');
        const p = mesh.geometry.getAttribute('position'), uv = mesh.geometry.getAttribute('uv');
        const index = mesh.geometry.index ? Array.from(mesh.geometry.index.array) : [...Array(p.count).keys()];
        const vertices = [];
        for (let i = 0; i < p.count; i++) {
          v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
          vertices.push([r5(v.x), r5(v.y), r5(v.z), uv.getX(i), uv.getY(i)]);
        }
        const y = vertices[0][1];
        if (!vertices.every(r => Math.abs(r[1] - y) < 1e-4)) throw Error('Surface AO: floor/ceiling overlay is not level');
        // the face's normal: up = a floor overlay, down = a ceiling overlay
        const [a, b, c] = index.slice(0, 3).map(i => new THREE.Vector3(...vertices[i].slice(0, 3)));
        const ny = b.sub(a).cross(c.sub(a)).y;
        const img = tex.image;
        planes.push({ kind: ny > 0 ? 'floor' : 'ceiling', y, width: img.width, height: img.height,
          vertices, indices: index, png: base64Png(img) });
      }
    });
    if (walls.length || planes.length) units.push({ id, walls, planes });
  }
  if (!units.length || !coefficients) throw Error('Surface AO: no source overlays in the built world');
  for (const u of units) if (u.walls.length !== u.planes.length / 2)
    throw Error(`Surface AO: ${u.id} has ${u.walls.length} wall overlays for ${u.planes.length} floor/ceiling overlays`);
  return { version: 1, coordinates: { units: 'metres', axes: 'x east, y up, z south' },
    coefficients, cutoff: AO.wall.cutoff, planes: { floor: AO.floor, ceiling: AO.ceiling },
    blendSpace: 'display-srgb-multiply',
    // Unreal draws these as unlit depth-tested Modulate translucency before its tone mapper: it multiplies the scene by the
    // web's decoded (linear) value c = sRGB^-1(v), the same c the web shader writes before its sRGB encode (src/ao.js).
    native: 'modulate-srgb-decoded', unitTop: UNIT_TOP,
    ported: { triangles: skipped, by: ['site.livingWallCeilingAO', 'site.livingWestWallCeilingAO'] },
    source: 'src/ao.js#buildWallAO/buildAO; actual built world positions, aDist, canvases and uniforms',
    units };
}

function isInside(mesh, root) {
  for (let o = mesh; o; o = o.parent) if (o === root) return true;
  return false;
}
