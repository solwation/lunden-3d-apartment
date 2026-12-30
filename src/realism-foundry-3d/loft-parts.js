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
    const g = radius && !low ? mergeVertices(new RoundedBoxGeometry(w, h, d, 1, radius)) : new T.BoxGeometry(w, h, d)
    return add(material, g.translate(x, y, z))
  }
  function rod(material, r, a, b) {
    const start = new T.Vector3(...a), end = new T.Vector3(...b)
    const axis = end.clone().sub(start), mid = start.lerp(end, .5)
    const turn = new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), axis.clone().normalize())
    return add(material, new T.CylinderGeometry(r, r, axis.length(), low ? 8 : 16)
      .applyQuaternion(turn).translate(...mid))
  }
  function join() {
    for (const [material, list] of pieces) {
      part(parent, parent.name + '-' + material.name, mergeGeometries(list), material)
    }
  }
  return { add, box, rod, join }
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
