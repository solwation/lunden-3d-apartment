import * as THREE from 'three';

// A movable piece drawn outside its place (#3481): as a small picture for Förrådet's view and as plain geometry for the heap in
// the basement. Both read the piece's own meshes, so nothing here needs to know about the pieces.
const V = THREE.Vector3, M = THREE.Matrix4;

/** The piece's solid meshes with their matrix in the piece's own space: [{ mesh, matrix, material }]. Its own `visible` is ignored. */
export function solidMeshes(root) {
  root.updateWorldMatrix(true, true);
  const inverse = root.matrixWorld.clone().invert(), out = [];
  const visit = (o) => {
    if (o !== root && !o.visible) return;
    if (o.isMesh && o.geometry?.attributes.position && o.userData.surface === undefined && !o.userData.noGhost) {
      const material = Array.isArray(o.material) ? o.material[0] : o.material;
      if (material && material.visible !== false && material.blending !== THREE.AdditiveBlending && material.blending !== THREE.CustomBlending && !(material.transparent && material.opacity < 0.15))
        out.push({ mesh: o, matrix: inverse.clone().multiply(o.matrixWorld), material });
    }
    for (const c of o.children) visit(c);
  };
  visit(root);
  return out;
}
export function boundsOf(meshes) {
  const b = new THREE.Box3(), one = new THREE.Box3();
  for (const { mesh, matrix } of meshes) {
    if (mesh.isInstancedMesh) { mesh.computeBoundingBox(); one.copy(mesh.boundingBox); } else { if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox(); one.copy(mesh.geometry.boundingBox); }
    if (!one.isEmpty()) b.union(one.applyMatrix4(matrix));
  }
  return b;
}

/** Run `draw(target)` into a square render target and return its pixels; the renderer is left as it was. */
function pixels(renderer, size, samples, draw) {
  const target = new THREE.WebGLRenderTarget(size, size, { samples }), data = new Uint8Array(size * size * 4);
  const before = renderer.getRenderTarget(), auto = renderer.autoClear, shadows = renderer.shadowMap.autoUpdate, clear = renderer.getClearColor(new THREE.Color()), alpha = renderer.getClearAlpha(), tone = renderer.toneMapping;
  const reset = renderer.info.autoReset;
  try {
    renderer.info.autoReset = false; renderer.autoClear = true; renderer.shadowMap.autoUpdate = false; renderer.toneMapping = THREE.NoToneMapping;
    renderer.setClearColor(0x000000, 0); renderer.setRenderTarget(target); draw();
    renderer.readRenderTargetPixels(target, 0, 0, size, size, data);
  } finally {
    renderer.setRenderTarget(before); renderer.autoClear = auto; renderer.shadowMap.autoUpdate = shadows; renderer.setClearColor(clear, alpha); renderer.toneMapping = tone; renderer.info.autoReset = reset;
    target.dispose();
  }
  return data;
}

/** Copies of `meshes` in `group` for a picture with its own light: make(material, common) gives each its plain material. Returns those materials. */
export function studioCopies(meshes, group, make) {
  return meshes.map(({ mesh, matrix, material }) => {
    const like = make(material, { map: material.map ?? null, vertexColors: !!material.vertexColors && !!mesh.geometry.attributes.color, side: THREE.DoubleSide, transparent: !!material.transparent, opacity: material.opacity ?? 1, alphaTest: material.alphaTest ?? 0, fog: false });
    if (material.color) like.color.copy(material.color);
    if (material.emissive && material.isMeshStandardMaterial) like.emissive.copy(material.emissive).multiplyScalar(Math.min(0.6, material.emissiveIntensity ?? 1));
    let m;
    if (mesh.isInstancedMesh) { m = new THREE.InstancedMesh(mesh.geometry, like, mesh.count); m.instanceMatrix = mesh.instanceMatrix; m.instanceColor = mesh.instanceColor; }
    else m = new THREE.Mesh(mesh.geometry, like);
    m.frustumCulled = false; // (all of it is in the picture, and the game's culling knows only its own scene)
    m.matrixAutoUpdate = false; m.matrix.copy(matrix); group.add(m);
    return like;
  });
}

const averages = new WeakMap();
let quad = null;
/** A texture's average colour (linear). Read from the GPU: on phones the picture itself is gone after the upload. */
export function averageColour(renderer, map) {
  if (averages.has(map)) return averages.get(map);
  const colour = new THREE.Color(0.7, 0.7, 0.7);
  try {
    quad ??= { scene: new THREE.Scene(), camera: new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), mesh: new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({ map, fog: false })) };
    if (!quad.mesh.parent) quad.scene.add(quad.mesh);
    quad.mesh.material.map = map;
    const p = pixels(renderer, 8, 0, () => renderer.render(quad.scene, quad.camera));
    let r = 0, g = 0, b = 0, n = 0;
    for (let i = 0; i < p.length; i += 4) if (p[i + 3] > 40) { r += p[i]; g += p[i + 1]; b += p[i + 2]; n++; }
    if (n) colour.setRGB(r / n / 255, g / n / 255, b / n / 255, THREE.LinearSRGBColorSpace);
  } catch { /* a lost context: grey */ }
  averages.set(map, colour);
  return colour;
}

const SRGB = Uint8ClampedArray.from({ length: 256 }, (_, i) => { const v = i / 255; return Math.round(255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - 0.055)); });
let studio = null;
/** A picture of the piece as a canvas of size × size, on a clear background. */
export function pictureOf(renderer, piece, size = 256) {
  if (!studio) {
    studio = { scene: new THREE.Scene(), camera: new THREE.PerspectiveCamera(24, 1, 0.01, 60), group: new THREE.Group() };
    const sun = new THREE.DirectionalLight(0xfff4e4, 2.1); sun.position.set(-2, 4, 5);
    studio.scene.add(new THREE.HemisphereLight(0xffffff, 0xb8ada0, 2.1), sun, studio.group);
  }
  const merged = piece.holdable?.pot && !piece.object.children.some((c) => c.visible) ? piece.object.children : []; // (a pot in its window is drawn with the others there, #3545)
  for (const c of merged) c.visible = true;
  const { scene, camera, group } = studio, meshes = solidMeshes(piece.object), own = [], b = boundsOf(meshes);
  const canvas = document.createElement('canvas'); canvas.width = canvas.height = size;
  if (b.isEmpty()) return canvas;
  for (const c of merged) c.visible = false;
  own.push(...studioCopies(meshes, group, (_, common) => new THREE.MeshLambertMaterial(common)));
  const centre = b.getCenter(new V()), flat = piece.picture || piece.item.type === 'mirror', rug = piece.item.type === 'rug';
  const from = (rug ? new V(0.25, 1.6, 1) : flat ? new V(0.12, 0.06, 1) : new V(0.55, 0.42, 1)).normalize();
  camera.up.set(0, 1, 0); camera.position.copy(centre).add(from); camera.lookAt(centre); camera.updateMatrixWorld();
  // as near as shows every corner of its box
  const right = new V(), up = new V(), back = new V(), t = Math.tan(THREE.MathUtils.degToRad(12)) * 0.92; camera.matrixWorld.extractBasis(right, up, back);
  let away = 0.1;
  for (let i = 0; i < 8; i++) { const c = new V(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).sub(centre); away = Math.max(away, c.dot(back) + Math.max(Math.abs(c.dot(right)), Math.abs(c.dot(up))) / t); }
  camera.position.copy(centre).addScaledVector(from, away); camera.near = Math.max(0.01, away * 0.05); camera.far = away * 3; camera.updateProjectionMatrix();
  try {
    const p = pixels(renderer, size, 4, () => renderer.render(scene, camera)), g = canvas.getContext('2d'), image = g.createImageData(size, size);
    for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4, j = ((size - 1 - y) * size + x) * 4, a = p[j + 3];
      if (a) { for (let k = 0; k < 3; k++) image.data[i + k] = SRGB[Math.min(255, Math.round(p[j + k] * 255 / a))]; image.data[i + 3] = a; } // (edges come out premultiplied)
    }
    g.putImageData(image, 0, 0);
  } catch { /* no picture: the name is there */ }
  for (const m of [...group.children]) { group.remove(m); if (m.isInstancedMesh) m.dispose(); }
  for (const m of own) m.dispose();
  return canvas;
}

/** Triangles merged on a coarser and coarser grid (from 1 cm) until at most `most` are left. */
function simpler(lists, most) {
  for (let cell = 0.01; lists[0].length / 9 > most && cell < 0.2; cell *= 1.5) {
    const [p, n, c] = lists, first = new Map(), at = new Int32Array(p.length / 3), out = [[], [], []];
    for (let i = 0; i < at.length; i++) {
      const k = `${Math.round(p[i * 3] / cell)},${Math.round(p[i * 3 + 1] / cell)},${Math.round(p[i * 3 + 2] / cell)}`;
      if (!first.has(k)) first.set(k, i); at[i] = first.get(k);
    }
    for (let i = 0; i < at.length; i += 3) {
      if (at[i] === at[i + 1] || at[i] === at[i + 2] || at[i + 1] === at[i + 2]) continue;
      for (let j = i; j < i + 3; j++) for (let a = 0; a < 3; a++) { out[0].push(p[at[j] * 3 + a]); out[1].push(n[j * 3 + a]); out[2].push(c[j * 3 + a]); }
    }
    lists = out;
  }
  return lists;
}

/** The piece as one plain geometry round its middle: position, normal and flat colours; at most about `most` triangles (its biggest
 * parts first). { geometry, size, prints: [{ geometry, map }] } — prints: a picture's own image, drawn with its texture. */
export function plainGeometry(renderer, piece, most) {
  const meshes = solidMeshes(piece.object), b = boundsOf(meshes);
  if (b.isEmpty()) return null;
  const centre = b.getCenter(new V()), size = b.getSize(new V()), move = new M().makeTranslation(-centre.x, -centre.y, -centre.z);
  if (piece.item.type === 'rug') { // rolled up
    const map = meshes.find((m) => m.material.map)?.material, colour = map ? averageColour(renderer, map.map).clone().multiply(map.color ?? new THREE.Color(1, 1, 1)) : (meshes[0].material.color ?? new THREE.Color(0.6, 0.6, 0.6));
    const long = Math.min(size.x, size.z), r = 0.06 + 0.035 * Math.max(size.x, size.z), geo = new THREE.CylinderGeometry(r, r, long, 16).rotateZ(Math.PI / 2).toNonIndexed(), n = geo.attributes.position.count;
    geo.deleteAttribute('uv'); geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(n * 3).map((_, i) => colour.toArray()[i % 3] * (Math.floor(i / 9) % 2 ? 0.93 : 1)), 3));
    return { geometry: geo, size: new V(long, r * 2, r * 2), prints: [] };
  }
  const parts = [];
  for (const { mesh, matrix, material } of meshes) {
    const g = mesh.geometry, tris = (g.index ? g.index.count : g.attributes.position.count) / 3;
    if (!g.boundingSphere) g.computeBoundingSphere();
    parts.push({ mesh, material, matrix: move.clone().multiply(matrix), tris: tris * (mesh.isInstancedMesh ? mesh.count : 1), r: g.boundingSphere.radius * matrix.getMaxScaleOnAxis() * (mesh.isInstancedMesh ? Math.cbrt(mesh.count) : 1) });
  }
  parts.sort((p, q) => q.r - p.r);
  let position = [], normal = [], colour = []; const prints = [], v = new V(), n = new V(), c = new THREE.Color(), one = new M(), m = new M(), nm = new THREE.Matrix3();
  let left = most * 6; // (gathered finer than it is drawn: `simpler` below)
  for (const { mesh, material, matrix, tris } of parts) {
    if (tris > left && position.length) continue;
    left -= tris;
    const g = mesh.geometry, at = g.attributes, index = g.index, count = index ? index.count : at.position.count;
    if (piece.picture && material.map && !mesh.isInstancedMesh) { prints.push({ geometry: g.clone().applyMatrix4(matrix), map: material.map, colour: material.color?.clone() ?? new THREE.Color(1, 1, 1) }); continue; }
    c.copy(material.color ?? new THREE.Color(1, 1, 1)); if (material.map) c.multiply(averageColour(renderer, material.map));
    for (let k = 0; k < (mesh.isInstancedMesh ? mesh.count : 1); k++) {
      m.copy(matrix); if (mesh.isInstancedMesh) { mesh.getMatrixAt(k, one); m.multiply(one); }
      nm.getNormalMatrix(m);
      for (let i = 0; i < count; i++) {
        const j = index ? index.getX(i) : i, own = material.vertexColors && at.color;
        v.fromBufferAttribute(at.position, j).applyMatrix4(m); position.push(v.x, v.y, v.z);
        if (at.normal) n.fromBufferAttribute(at.normal, j).applyMatrix3(nm).normalize(); else n.set(0, 1, 0);
        normal.push(n.x, n.y, n.z);
        colour.push(c.r * (own ? at.color.getX(j) : 1), c.g * (own ? at.color.getY(j) : 1), c.b * (own ? at.color.getZ(j) : 1));
      }
    }
  }
  [position, normal, colour] = simpler([position, normal, colour], most);
  const geometry = new THREE.BufferGeometry();
  for (const [k, list] of [['position', position], ['normal', normal], ['color', colour]]) geometry.setAttribute(k, new THREE.Float32BufferAttribute(list, 3));
  return { geometry, size, prints };
}
