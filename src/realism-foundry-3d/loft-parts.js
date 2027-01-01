import * as T from 'three'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'

export const finish = (name, color, roughness, metalness = 0, options = {}) =>
  new T.MeshStandardMaterial({ name, color, roughness, metalness, ...options })

export function part(parent, name, geometry, material) {
  const mesh = new T.Mesh(geometry, material)
  mesh.name = name
  parent.add(mesh)
  return mesh
}

// Batch rigid pieces by finish inside each assembly. Keep the desktop,
// bedding and removable accessories separate for hosts and GLB viewers.
export function batch(parent, low) {
  const pieces = new Map()
  function add(material, geometry) {
    if (!pieces.has(material)) pieces.set(material, [])
    pieces.get(material).push(geometry)
    return geometry
  }
  function box(material, w, h, d, x, y, z, radius = 0) {
    let g = radius && !low ? new RoundedBoxGeometry(w, h, d, 1, radius) : new T.BoxGeometry(w, h, d)
    if (material.userData.tile) metric(g, material.userData.tile)
    if (radius && !low) g = mergeVertices(g)
    return add(material, g.translate(x, y, z))
  }
  function rod(material, r, a, b, sides = low ? 8 : 16) {
    const start = new T.Vector3(...a), end = new T.Vector3(...b)
    const axis = end.clone().sub(start), mid = start.lerp(end, .5)
    const turn = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), axis.clone().normalize())
    const g = new T.CylinderGeometry(r, r, axis.length(), sides), { uv } = g.attributes, { tile } = material.userData
    // Once round the tube is a whole number of repeats, so the paint has no seam.
    if (tile) for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * Math.max(1, Math.round(2 * Math.PI * r / tile)), uv.getY(i) * axis.length() / tile)
    return add(material, g.applyQuaternion(turn).translate(...mid))
  }
  function join() {
    for (const [material, list] of pieces) {
      part(parent, parent.name + '-' + material.name, mergeGeometries(list), material)
    }
  }
  return { add, box, rod, join }
}

/** Lay a texture that repeats every tile metres on each side of a part, seen straight on. */
export function metric(geometry, tile) {
  const { position: p, normal: n, uv } = geometry.attributes, flat = geometry.index ? 1 : 3
  for (let i = 0; i < p.count; i += flat) {
    // Keep all corners of a loose triangle on the same side.
    let [x, y, z] = [0, 0, 0]
    for (let k = i; k < i + flat; k++) { x += n.getX(k); y += n.getY(k); z += n.getZ(k) }
    const side = Math.abs(x) >= Math.max(Math.abs(y), Math.abs(z)) ? [p.getZ, p.getY] : Math.abs(y) >= Math.abs(z) ? [p.getX, p.getZ] : [p.getX, p.getY]
    for (let k = i; k < i + flat; k++) uv.setXY(k, side[0].call(p, k) / tile, side[1].call(p, k) / tile)
  }
  return geometry
}

/** A rounded rectangle, w along X and d along Z, carried through a profile of [inset, height].
 * Name the same point twice for a sharp edge. caps close the first and the last turn.
 * Its faces look out when the profile rises at the outside. */
export function sweep(w, d, radius, profile, { along = 1, corner = 5, caps = [true, true] } = {}) {
  const position = [], uv = [], index = [], turns = 2 * (2 * corner + along + 1), half = turns / 2
  let far = 0
  for (const [k, [inset, y]] of profile.entries()) {
    if (k) far += Math.hypot(inset - profile[k - 1][0], y - profile[k - 1][1])
    const r = Math.max(radius - inset, 1e-5), x = w / 2 - inset - r, z = d / 2 - inset - r, line = []
    for (let i = 0; i <= corner; i++) line.push([-x - r * Math.cos(i * Math.PI / 2 / corner), z + r * Math.sin(i * Math.PI / 2 / corner)])
    for (let i = 1; i < along; i++) line.push([x * (2 * i / along - 1), z + r])
    for (let i = corner; i >= 0; i--) line.push([x + r * Math.cos(i * Math.PI / 2 / corner), z + r * Math.sin(i * Math.PI / 2 / corner)])
    for (const [px, pz] of [...line, ...line.toReversed().map(([a, b]) => [a, -b])]) {
      position.push(px, y, pz)
      uv.push(px, far + pz)
    }
    if (!k || Math.hypot(inset - profile[k - 1][0], y - profile[k - 1][1]) < 1e-9) continue
    for (let i = 0; i < turns; i++) {
      const a = (k - 1) * turns + i, b = (k - 1) * turns + (i + 1) % turns
      index.push(a, b, a + turns, b, b + turns, a + turns)
    }
  }
  for (const [k, at] of [0, (profile.length - 1) * turns].entries()) for (let i = 0; caps[k] && i < half - 1; i++) {
    const a = at + i, b = a + 1, c = at + turns - 1 - i, e = c - 1
    index.push(...k ? [a, b, c, b, e, c] : [a, c, b, b, c, e])
  }
  const g = new T.BufferGeometry()
  g.setAttribute('position', new T.Float32BufferAttribute(position, 3))
  g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
  g.setIndex(index)
  g.computeVertexNormals()
  return g
}

export function pixels(w, h, sample) {
  const data = new Uint8Array(4 * w * h)
  for (let i = 0; i < w * h; i++) {
    const [r, g, b, a = 255] = sample((i % w + .5) / w, (Math.floor(i / w) + .5) / h)
    data.set([r, g, b, a], i * 4)
  }
  return colourMap(data, w, h)
}

export function colourMap(data, w, h) {
  const map = new T.DataTexture(data, w, h)
  map.colorSpace = T.SRGBColorSpace
  map.magFilter = T.LinearFilter
  map.minFilter = T.LinearMipmapLinearFilter
  map.generateMipmaps = map.needsUpdate = true
  return map
}
