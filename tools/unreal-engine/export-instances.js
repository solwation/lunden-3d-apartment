// An InstancedMesh as one plain mesh (#3444): the export otherwise writes a node per instance, which suits lamps and slats
// but not the Christmas tree's thousands of fir sprigs. src/ marks such meshes with userData.exportMerged.
import * as THREE from 'three';

/** `mesh`'s instances in one non-indexed or indexed geometry in the mesh's own frame; instance colours become vertex
 * colours, multiplied by the mesh's own where its material uses them; UVs are kept for its maps. */
export function mergedInstances(mesh) {
  const { geometry: src, count } = mesh, n = src.attributes.position.count, tinted = !!mesh.instanceColor;
  const own = mesh.material.vertexColors ? src.attributes.color : null, coloured = tinted || own, uv = src.attributes.uv ? new Float32Array(n * count * 2) : null, t = new THREE.Color();
  const position = new Float32Array(n * count * 3), normal = new Float32Array(n * count * 3), color = coloured ? new Float32Array(n * count * 3) : null;
  const m = new THREE.Matrix4(), nm = new THREE.Matrix3(), v = new THREE.Vector3(), c = new THREE.Color(), index = [];
  for (let k = 0, o = 0; k < count; k++) {
    mesh.getMatrixAt(k, m); nm.getNormalMatrix(m);
    if (tinted) mesh.getColorAt(k, c);
    if (src.index) for (const i of src.index.array) index.push(i + k * n);
    for (let j = 0; j < n; j++, o += 3) {
      v.fromBufferAttribute(src.attributes.position, j).applyMatrix4(m).toArray(position, o);
      v.fromBufferAttribute(src.attributes.normal, j).applyMatrix3(nm).normalize().toArray(normal, o);
      if (coloured) { t.copy(c); if (own) t.multiply(new THREE.Color().fromBufferAttribute(own, j)); t.toArray(color, o); }
      if (uv) { uv[o / 3 * 2] = src.attributes.uv.getX(j); uv[o / 3 * 2 + 1] = src.attributes.uv.getY(j); }
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(position, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
  if (uv) g.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  if (coloured) g.setAttribute('color', new THREE.BufferAttribute(color, 3));
  if (src.index) g.setIndex(index);
  const material = tinted ? Object.assign(mesh.material.clone(), { vertexColors: true }) : mesh.material;
  const one = new THREE.Mesh(g, material);
  one.name = mesh.name; one.castShadow = mesh.castShadow; one.receiveShadow = mesh.receiveShadow; one.userData = { ...mesh.userData };
  one.matrix.copy(mesh.matrix); one.matrix.decompose(one.position, one.quaternion, one.scale);
  return one;
}
