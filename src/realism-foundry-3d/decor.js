import * as THREE from 'three'

export function surface(name, roughness, metalness = 0, options = {}) {
  return new THREE.MeshStandardMaterial({ name, vertexColors: true, roughness, metalness, ...options })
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
    if (!geometry.attributes.normal) geometry.computeVertexNormals()
    if (this.frame) geometry.applyMatrix4(this.frame)
    if (!geometry.index) geometry.setIndex(Array.from({ length: position.count }, (_, i) => i))
    if (!this.parts.has(mat)) this.parts.set(mat, [])
    this.parts.get(mat).push(geometry)
  }

  place(geometry, mat, color, shade) {
    const { position } = geometry.attributes
    const rgb = new Float32Array(position.count * 3)
    const tint = new THREE.Color(), at = new THREE.Vector3()
    for (let i = 0; i < position.count; i++) {
      tint.set(color)
      if (shade) {
        const value = shade(at.fromBufferAttribute(position, i))
        if (typeof value === 'number') tint.multiplyScalar(value)
        else tint.copy(value)
      }
      tint.toArray(rgb, 3 * i)
    }
    geometry.setAttribute('color', new THREE.BufferAttribute(rgb, 3))
    this.batch(geometry, mat)
  }

  /** a flat ribbon wound round a curve, twisting as it goes. */
  ribbon(points, color, width = .016, turns = 0, radius = 0, tail = false) {
    const positions = []
    let previous = null
    for (const edge of sections(points, width, turns, radius, this.compact ? .024 : .009)) {
      if (previous) {
        const q = [previous[0], previous[1], edge[1], edge[0]]
        for (const i of [0, 1, 2, 0, 2, 3]) positions.push(q[i].x, q[i].y, q[i].z)
      }
      previous = edge
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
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
