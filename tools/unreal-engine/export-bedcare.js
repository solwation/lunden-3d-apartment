// #2652: the web's bed care (src/bedcare.js) for the Unreal export. The web's own BedCare finds the six care units
// (the double bed, the daybed and the four bunk berths) and rumples each one with its own `preview(1)`; nothing here
// moves a vertex itself. Each unit's duvet is whole exported nodes (export-scene.js writes them made); per node the
// export writes the rumpled duvet in Unreal world centimetres. The native BedCare (build_bedcare.py) builds a static
// mesh from each and shows it in place of the node while the unit is rumpled.
import * as THREE from 'three';
import { BED_CARE } from '../../src/config.js';
import { BedCare } from '../../src/bedcare.js';
import { webToUnreal } from './coordinates.mjs';

const r = (v, k) => Math.round(v * k) / k;

/** The triangles `keep(tri)` picks from `mesh`, compacted, in Unreal world cm (positions), world normals and uv. */
function part(mesh, keep) {
  const g = mesh.geometry, pos = g.getAttribute('position'), nor = g.getAttribute('normal'), uv = g.getAttribute('uv');
  const index = g.index ? Array.from(g.index.array) : Array.from({ length: pos.count }, (_, i) => i);
  const normalMatrix = new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld), p = new THREE.Vector3(), n = new THREE.Vector3();
  // (the merged duvets are not indexed: equal corners are written once, as the importer welds them)
  const map = new Map(), out = { position: [], normal: [], uv: [], triangles: [] };
  for (let t = 0; t < index.length; t += 3) {
    const tri = [index[t], index[t + 1], index[t + 2]];
    if (!keep(tri)) continue;
    for (const i of tri) {
      p.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      n.fromBufferAttribute(nor, i).applyMatrix3(normalMatrix).normalize();
      const corner = [...webToUnreal(p.toArray()).map(v => r(v, 100)), ...[n.x, n.z, n.y].map(v => r(v, 1e4)),
        ...(uv ? [r(uv.getX(i), 1e5), r(uv.getY(i), 1e5)] : [0, 0])], key = corner.join(',');
      if (!map.has(key)) {
        map.set(key, map.size);
        out.position.push(...corner.slice(0, 3)); out.normal.push(...corner.slice(3, 6)); out.uv.push(...corner.slice(6));
      }
      out.triangles.push(map.get(key));
    }
  }
  return out;
}

/** measurements.json interaction.bedCare: null when no care unit is exported (a partial export without L1007). */
export function bedCareRows({ world, nodeIds, idOf }) {
  // The web's own BedCare on the export's world, with a Life that only listens (no actions, no saved part)
  const life = { keepPart() {}, actions: { define() {} }, options: () => [], emit() {}, run() {} };
  const care = new BedCare(life, world, {}, () => {});
  const units = [], nodes = new Map();
  for (const unit of care.units) {
    const item = idOf(unit.piece.object);
    if (!item) continue;
    const count = unit.piece.object.userData.bedCareCount;
    const meshes = [];
    for (const s of unit.sections) {
      let mesh = null;
      unit.piece.object.traverse(m => { if (m.isMesh && m.geometry === s.geo) mesh = m; });
      const node = mesh && nodeIds.get(mesh);
      if (!node) throw Error(`Missing exported duvet node for ${unit.id}`);
      if (Array.isArray(mesh.material)) throw Error(`A duvet node with more than one material: ${node}`);
      meshes.push({ mesh, node });
      if (nodes.has(node)) throw Error(`Two care units share the duvet node ${node}`);
      nodes.set(node, unit.id);
    }
    units.push({ unit, item, count, meshes });
  }
  if (!units.length) return null;
  const rows = [];
  for (const { unit, item, count, meshes } of units) {
    const mark = m => m.geometry.getAttribute('bedCare');
    const own = (m, tri) => tri.every(i => mark(m).getX(i) === unit.index + 1);
    unit.piece.object.updateWorldMatrix(true, true);
    for (const { mesh, node } of meshes) if (part(mesh, tri => !own(mesh, tri)).triangles.length) throw Error(`A duvet node that holds more than its duvet: ${node}`);
    unit.preview(1);
    const rumpled = meshes.map(({ mesh, node }) => ({ node, ...part(mesh, tri => own(mesh, tri)) }));
    unit.preview(0);
    rows.push({ id: unit.id, item, name: unit.target.name, berth: count > 1 ? unit.index : -1, rumpled });
  }
  return {
    source: 'src/bedcare.js BedCare (units, preview, makeBed, keepPart beds), src/config.js BED_CARE',
    seconds: BED_CARE.seconds,
    units: rows,
  };
}
