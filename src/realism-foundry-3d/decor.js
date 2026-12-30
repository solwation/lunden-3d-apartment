import * as THREE from 'three'

export function surface(name, roughness, metalness = 0, options = {}) {
  return new THREE.MeshStandardMaterial({ name, vertexColors: true, roughness, metalness, ...options })
}

// Two texels keep the woody stems opaque in the same draw as the thin blades.
export function leafMaterial(name, roughness) {
  const transmissionMap = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255, 255, 255, 255, 255]), 2, 1)
  transmissionMap.needsUpdate = true
  return new THREE.MeshPhysicalMaterial({
    name, vertexColors: true, roughness, transmission: .12, transmissionMap,
  })
}

// An offset underside has its own pigment and the reverse winding. Both
// surfaces stay in the same material batch and work in exported glTF.
export function leafSkin(g, tones, thickness) {
  const { position, normal } = g.attributes
  if (thickness) {
    const n = position.count, front = g.index.array, xyz = [...position.array], normals = [...normal.array]
    const index = [...front]
    for (let i = 0; i < n * 3; i++) {
      xyz.push(position.array[i] - thickness * normal.array[i])
      normals.push(-normal.array[i])
    }
    for (let i = 0; i < front.length; i += 3) index.push(front[i] + n, front[i + 2] + n, front[i + 1] + n)
    g.setIndex(index)
    g.setAttribute('position', new THREE.Float32BufferAttribute(xyz, 3))
    g.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3))
    tones.push(...tones.map(k => k * 1.38))
    g.userData.leaf = true
  }
  g.userData.tones = tones
  return g
}

export class DecorBatch {
  root = new THREE.Group()
  parts = new Map()

  constructor(seed, compact) {
    this.seed = seed
    this.compact = compact
  }

  random() {
    this.seed = (Math.imul(this.seed, 1664525) + 1013904223) >>> 0
    return this.seed / 4294967296
  }

  // Keep the sphere and tube indices when batching by finish.
  batch(geometry, mat) {
    geometry.deleteAttribute('uv')
    const { position } = geometry.attributes
    if (mat.transmissionMap) {
      const uv = new THREE.Float32BufferAttribute(new Float32Array(position.count * 2), 2)
      for (let i = 0; i < position.count; i++) uv.setXY(i, geometry.userData.leaf ? .75 : .25, .5)
      geometry.setAttribute('uv', uv)
    }
    if (!geometry.attributes.normal) geometry.computeVertexNormals()
    if (this.frame) geometry.applyMatrix4(this.frame)
    if (!geometry.index) geometry.setIndex(Array.from({ length: position.count }, (_, i) => i))
    if (!this.parts.has(mat)) this.parts.set(mat, [])
    this.parts.get(mat).push(geometry)
  }

  place(geometry, mat, color, shade) {
    const { position } = geometry.attributes
    if (color == null && geometry.attributes.color) return this.batch(geometry, mat)
    const rgb = new Float32Array(position.count * 3)
    const tint = new THREE.Color(), at = new THREE.Vector3()
    for (let i = 0; i < position.count; i++) {
      tint.set(color)
      if (shade) {
        const value = shade(at.fromBufferAttribute(position, i))
        if (typeof value === 'number') tint.multiplyScalar(value)
        else tint.copy(value)
      }
      if (geometry.userData.tones) tint.multiplyScalar(geometry.userData.tones[i])
      tint.toArray(rgb, 3 * i)
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(rgb, 3))
    this.batch(geometry, mat)
  }

  /** Leave compact strips flat. Dress ribbons have a crown and rolled edges. */
  ribbon(points, color, width = .016, turns = 0, radius = 0, tail = false, rounded = false) {
    const g = !this.compact && rounded ? foldedRibbon(points, width, turns, radius) :
      flatRibbon(points, width, turns, radius, this.compact ? .024 : .009)
    this.place(g, this.cloth ?? this.velvet, color)
    if (tail) {
      const start = points[0].clone(), end = points.at(-1).clone()
      if (this.frame) {
        start.applyMatrix4(this.frame)
        end.applyMatrix4(this.frame)
      }
      g.userData.tail = { start, end }
    }
  }
}

function flatRibbon(points, width, turns, radius, step) {
  const positions = []
  let previous = null
  for (const edge of sections(points, width, turns, radius, step)) {
    if (previous) {
      const q = [previous[0], previous[1], edge[1], edge[0]]
      for (const i of [0, 1, 2, 0, 2, 3]) positions.push(q[i].x, q[i].y, q[i].z)
    }
    previous = edge
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  return g
}

// An eight-point section has a slight crown between the two selvedges.
// Keep one ring per path sample so the cloth solver moves both faces together.
function foldedRibbon(points, width, turns, radius) {
  const edges = sections(points, width, turns, radius, .0045)
  const position = [], index = [], half = Math.min(.00038, width * .018)
  const centres = edges.map(([a, b]) => a.clone().lerp(b, .5))
  const ring = [[1, 0], [.97, 1], [0, 1], [-.97, 1], [-1, 0], [-.97, -1], [0, -1], [.97, -1]]
  const stride = ring.length
  for (const [i, [a, b]] of edges.entries()) {
    const across = a.clone().sub(b).normalize()
    const out = centres[Math.min(i + 1, edges.length - 1)].clone().sub(centres[Math.max(0, i - 1)]).cross(across).normalize()
    for (const [j, [x, z]] of ring.entries()) {
      const lift = half * z + width * .045 * (1 - x * x)
      position.push(...centres[i].clone().addScaledVector(across, x * width / 2).addScaledVector(out, lift).toArray())
      if (!i) continue
      const k = (i - 1) * stride + j, next = (i - 1) * stride + (j + 1) % stride
      index.push(k, next, next + stride, k, next + stride, k + stride)
    }
  }
  const end = (edges.length - 1) * stride
  for (const [a, b, c] of [[0, 1, 7], [1, 2, 6], [1, 6, 7], [2, 3, 5], [2, 5, 6], [3, 4, 5]]) {
    index.push(a, c, b, end + a, end + b, end + c)
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(position, 3))
  g.setIndex(index)
  g.computeVertexNormals()
  g.userData.stride = stride
  return g
}

export function sections(points, width, turns, radius, step) {
  const curve = new THREE.CatmullRomCurve3(points)
  const steps = Math.max(8, Math.ceil(curve.getLength() / step))
  const tangent = new THREE.Vector3(), normal = new THREE.Vector3(), across = new THREE.Vector3()
  const up = new THREE.Vector3(0, 1, 0)
  const sections = []
  for (let s = 0; s <= steps; s++) {
    const t = s / steps
    const p = curve.getPointAt(t)
    curve.getTangentAt(t, tangent)
    if (s > 0) normal.addScaledVector(tangent, -normal.dot(tangent))
    if (s === 0 || normal.lengthSq() < 1e-10) normal.crossVectors(tangent, up)
    if (normal.lengthSq() < 1e-10) normal.set(1, 0, 0)
    normal.normalize()
    across.crossVectors(normal, tangent).normalize()
    const a = turns * 2 * Math.PI * t + (radius ? 0 : Math.PI / 2)
    const outward = across.clone().multiplyScalar(Math.cos(a)).addScaledVector(normal, Math.sin(a))
    const centre = p.clone().addScaledVector(outward, radius)
    const flat = outward.clone().cross(tangent).normalize().multiplyScalar(width / 2)
    sections.push([centre.clone().add(flat), centre.clone().sub(flat)])
  }
  return sections
}

export function pointAt(point) {
  const xyz = point?.isVector3 ? point.toArray() : point
  if (!Array.isArray(xyz) || xyz.length !== 3 || !Array.from(xyz).every(Number.isFinite)) throw RangeError('Check support coordinates')
  return new THREE.Vector3(...xyz)
}

export function supportsFor(points, bays) {
  if (points === undefined && bays !== undefined) return Array.from({ length: bays + 1 }, (_, i) => new THREE.Vector3(1.2 * (i - bays / 2), 0, 0))
  if (!Array.isArray(points) || points.length < 2 || points.length > 65) throw RangeError('Check supports')
  const supports = []
  let length = 0
  for (const point of points) {
    const p = pointAt(point)
    if (supports.length) {
      const d = p.distanceTo(supports.at(-1))
      if (d < .005) throw RangeError('Separate adjacent supports by at least 5 mm')
      length += d
    }
    supports.push(p)
  }
  if (length > 12) throw RangeError('Support path exceeds 12 m')
  return supports
}
