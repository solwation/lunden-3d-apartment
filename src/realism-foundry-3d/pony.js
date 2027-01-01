// Selected Lunden geometry and weights, see PROVENANCE.md. Metres, facing +Z.
import * as THREE from 'three'
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
const V = (...xyz) => new THREE.Vector3(...xyz)
const baseProfile = {
  radialSegments: 12,
  longitudinalSteps: 2,
  legSteps: 1,
  splineTension: 0.5,
  // t along the retained neck/head axes, crest offset, half-width, half-depth.
  neck: [
    [-0.14, 0.01, 0.15, 0.2],
    [0.08, -0.015, 0.18, 0.27],
    [0.26, -0.005, 0.145, 0.21],
    [0.46, 0.02, 0.115, 0.16],
    [0.62, 0.02, 0.1, 0.13],
    [0.74, 0, 0.09, 0.115],
  ],
  head: [
    [-0.04, 0, 0.082, 0.1],
    [0.08, -0.008, 0.097, 0.118],
    [0.18, -0.02, 0.087, 0.105],
    [0.34, -0.012, 0.061, 0.074],
    [0.46, -0.006, 0.066, 0.07],
    [0.54, 0, 0.072, 0.064],
    [0.58, 0, 0.045, 0.035],
  ],
  star: [
    [0.2, 0.082, 0.012, 0.006],
    [0.245, 0.075, 0.024, 0.007],
    [0.285, 0.067, 0.01, 0.006],
  ],
  eyes: { at: [0.14, 0.035, 0.092], scale: [0.006, 0.02, 0.029] },
  nostrils: { at: [0.505, 0.005, 0.067], scale: [0.005, 0.017, 0.023] },
  faceSegments: [6, 4],
  hair: {
    radial: 6,
    steps: 1,
    offsets: [-0.024, 0, 0.024],
    width: 0.012,
    depth: 0.04,
    mane: [
      [0, 0.22],
      [0.25, 0.22],
      [0.5, 0.21],
      [0.78, 0.16],
    ],
    forelock: [
      [-0.025, 0.125],
      [0.05, 0.145],
      [0.17, 0.11],
    ],
    tail: [
      [1.2, -0.72, 0.025, 0.035],
      [1.1, -0.85, 0.028, 0.035],
      [0.75, -0.92, 0.025, 0.025],
      [0.2, -0.9, 0.006, 0.006],
    ],
  },
  ears: [
    [0, 0.024, 0.015],
    [0.055, 0.035, 0.018],
    [0.115, 0.02, 0.009],
    [0.155, 0.002, 0.002],
  ],
}
class Soup {
  constructor() {
    this.pos = []
    this.nor = []
    this.col = []
    this.part = []
    this.pivot = []
    this.partId = 0
    this.pv = [0, 0, 0]
  }
  tri(a, b, c, color) {
    const n = new THREE.Vector3().subVectors(b, a).cross(new THREE.Vector3().subVectors(c, a)).normalize()
    for (const q of [a, b, c]) {
      const p = q
      this.pos.push(p.x, p.y, p.z)
      const nn = n
      this.nor.push(nn.x, nn.y, nn.z)
      this.col.push(color[0], color[1], color[2])
      this.part.push(this.partId)
      this.pivot.push(...this.pv)
    }
  }
  quad(a, b, c, d, center, color) {
    // wound so its normal points away from `center`
    const n = new THREE.Vector3().subVectors(b, a).cross(new THREE.Vector3().subVectors(d, a)),
      mid = a.clone().add(c).multiplyScalar(0.5).sub(center)
    if (n.dot(mid) >= 0) {
      this.tri(a, b, c, color)
      this.tri(a, c, d, color)
    } else {
      this.tri(a, c, b, color)
      this.tri(a, d, c, color)
    }
  }
  geometry(extra = false) {
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3))
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3))
    g.setAttribute('color', new THREE.Float32BufferAttribute(this.col, 3))
    if (extra) {
      g.setAttribute('aPart', new THREE.Float32BufferAttribute(this.part, 1))
      g.setAttribute('aPivot', new THREE.Float32BufferAttribute(this.pivot, 3))
    }
    return g
  }
}
Soup.prototype.tube = function (
  secs,
  cols,
  radial = this.profile.radialSegments,
  steps = this.partId >= 3 && this.partId <= 6 ? this.profile.legSteps : this.profile.longitudinalSteps,
) {
  const RING = Array.from({ length: radial }, (_, i) => [
      Math.sin((i * Math.PI * 2) / radial),
      Math.cos((i * Math.PI * 2) / radial),
    ]),
    X = V(1, 0, 0)
  // Interpolate in the original section frame; clamp dimensions to their neighbours
  // so the standing body/rug envelope and ground-level hoof endpoints remain bounded.
  const original = secs,
    tones = []
  const sample = (values, i, t) => {
    const p0 = values[Math.max(0, i - 1)],
      p1 = values[i],
      p2 = values[i + 1],
      p3 = values[Math.min(values.length - 1, i + 2)]
    const m1 = (p2 - p0) * baseProfile.splineTension,
      m2 = (p3 - p1) * baseProfile.splineTension
    const v =
      (2 * t * t * t - 3 * t * t + 1) * p1 +
      (t * t * t - 2 * t * t + t) * m1 +
      (-2 * t * t * t + 3 * t * t) * p2 +
      (t * t * t - t * t) * m2
    return THREE.MathUtils.clamp(v, Math.min(p1, p2), Math.max(p1, p2))
  }
  const channels = [0, 1, 2].map((k) => original.map((s) => s.p[k])),
    widths = original.map((s) => s.w),
    depths = original.map((s) => s.d)
  secs = []
  for (let i = 0; i < original.length - 1; i++)
    for (let j = 0; j < steps; j++) {
      const t = j / steps
      secs.push({ p: channels.map((a) => sample(a, i, t)), w: sample(widths, i, t), d: sample(depths, i, t) })
      tones.push(cols[i] ?? cols[0])
    }
  secs.push(original.at(-1))
  const pts = (s, i) => {
    const a = V(...secs[Math.max(0, i - 1)].p),
      b = V(...secs[Math.min(secs.length - 1, i + 1)].p),
      t = b.sub(a).normalize(),
      v = (
        this.partId >= 3 && this.partId <= 6 && i === secs.length - 1 ? V(0, 0, -1) : X.clone().cross(t).normalize()
      ).multiplyScalar(s.d),
      c = V(...s.p)
    return RING.map(([k, l]) =>
      c
        .clone()
        .addScaledVector(X, k * s.w)
        .addScaledVector(v, l),
    )
  }
  const rings = secs.map(pts)
  for (let i = 0; i + 1 < secs.length; i++) {
    const mid = V(...secs[i].p)
        .add(V(...secs[i + 1].p))
        .multiplyScalar(0.5),
      col = tones[i]
    for (let k = 0; k < radial; k++)
      this.quad(rings[i][k], rings[i][(k + 1) % radial], rings[i + 1][(k + 1) % radial], rings[i + 1][k], mid, col)
  }
  for (const [ri, s, out] of [
    [0, secs[0], V(...secs[0].p).sub(V(...secs[1].p))],
    [secs.length - 1, secs[secs.length - 1], V(...secs[secs.length - 1].p).sub(V(...secs[secs.length - 2].p))],
  ]) {
    const c = V(...s.p)
    for (let k = 0; k < radial; k++) {
      const a = rings[ri][k],
        b = rings[ri][(k + 1) % radial],
        n = b.clone().sub(a).cross(c.clone().sub(a))
      if (n.dot(out) >= 0) this.tri(a, b, c, cols[0])
      else this.tri(b, a, c, cols[0])
    }
  }
}

function ponyGeometry(light) {
  const PS = light
    ? baseProfile
    : {
        ...baseProfile,
        radialSegments: 20,
        longitudinalSteps: 3,
        legSteps: 2,
        faceSegments: [12, 8],
        hair: { ...baseProfile.hair, radial: 8, steps: 3 },
      }
  const s = new Soup(),
    COAT = [1, 0, 0],
    ACC = [0, 0, 0],
    BLACK = [2, 0, 0],
    MUZ = [0.45, 0, 0],
    STAR = [3, 0, 0],
    neck = [0, 1.12, 0.55],
    base = V(...neck)
  const lean = 0.66,
    dir = V(0, Math.cos(lean), Math.sin(lean)),
    back = V(0, Math.sin(lean), -Math.cos(lean)),
    at = (t, o = 0) => base.clone().addScaledVector(dir, t).addScaledVector(back, o)
  s.profile = PS
  s.partId = 0 // the barrel: croup, loin, belly, withers, shoulder, chest (z, belly y, back y, half-width)
  s.tube(
    [
      [-0.78, 0.78, 1.18, 0.14],
      [-0.64, 0.68, 1.3, 0.22],
      [-0.3, 0.62, 1.27, 0.26],
      [0.05, 0.6, 1.29, 0.26],
      [0.35, 0.66, 1.34, 0.24],
      [0.58, 0.76, 1.26, 0.2],
      [0.72, 0.9, 1.15, 0.12],
    ].map(([z, y0, y1, w]) => ({ p: [0, (y0 + y1) / 2, z], w, d: (y1 - y0) / 2 })),
    [COAT],
  )
  s.partId = 1
  s.pv = neck // the neck: thick at the shoulder, slim under the ears (about its base)
  s.tube(
    PS.neck.map(([t, o, w, d]) => ({ p: at(t, o).toArray(), w, d })),
    [COAT],
  )
  for (const x of PS.hair.offsets)
    s.tube(
      PS.hair.mane.map(([t, o], i) => ({
        p: at(t, o)
          .add(V(x, 0, 0))
          .toArray(),
        w: i === PS.hair.mane.length - 1 ? PS.hair.width / 2 : PS.hair.width,
        d: PS.hair.depth,
      })),
      [ACC],
      PS.hair.radial,
      PS.hair.steps,
    )
  // Overlapping tapered locks fall from the crest onto the sides of the neck.
  for (const sign of [-1, 1])
    for (let i = 0; i < (light ? 8 : 16); i++) {
      const t = 0.14 + (0.54 * i) / (light ? 8 : 16),
        fall = 0.12 + 0.03 * Math.sin(5 * i + sign)
      const lock = (x, h, r, w) => ({
        p: at(t + h, r)
          .add(V(sign * x, 0, 0))
          .toArray(),
        w,
        d: w * 0.75,
      })
      s.tube(
        [
          lock(0.018, 0, 0.24 - 0.1 * t, 0.028),
          lock(0.084, -0.045, 0.18 - 0.08 * t, 0.032),
          lock(0.142, -fall, 0.06, 0.003),
        ],
        [ACC],
        light ? 5 : 7,
        light ? 1 : 2,
      )
    }
  const tip = at(0.72),
    pitch = 0.91,
    hd = V(0, -Math.sin(pitch), Math.cos(pitch)),
    hu = V(0, Math.cos(pitch), Math.sin(pitch))
  const hp = (k, o = 0, x = 0) =>
    tip
      .clone()
      .addScaledVector(hd, k)
      .addScaledVector(hu, o)
      .add(V(x, 0, 0))
      .toArray()
  s.partId = 2
  s.pv = tip.toArray() // the head, hanging about 50° below level (about the neck's top)
  s.tube(
    PS.head.map(([t, o, w, d]) => ({ p: hp(t, o), w, d })),
    [COAT, COAT, COAT, COAT, MUZ, MUZ],
  )
  s.tube(
    PS.star.map(([t, o, w, d]) => ({ p: hp(t, o), w, d })),
    [STAR],
  )
  for (const x of PS.hair.offsets)
    s.tube(
      PS.hair.forelock.map(([t, o], i) => ({
        p: hp(t, o, x),
        w: i === PS.hair.forelock.length - 1 ? PS.hair.width / 2 : PS.hair.width,
        d: PS.hair.depth / 2,
      })),
      [ACC],
      PS.hair.radial,
      PS.hair.steps,
    )
  // Shallow lenses sit on the side of the head; eyes/nostrils share the same draw.
  const lens = (spec, side) => {
    const c = V(...hp(spec.at[0], spec.at[1], side * spec.at[2])),
      g = new THREE.SphereGeometry(1, ...PS.faceSegments),
      p = g.attributes.position,
      index = g.index
    const point = (i) =>
      c
        .clone()
        .add(V(side * p.getX(i) * spec.scale[0], 0, 0))
        .addScaledVector(hu, p.getY(i) * spec.scale[1])
        .addScaledVector(hd, p.getZ(i) * spec.scale[2])
    for (let i = 0; i < index.count; i += 3) {
      const a = point(index.getX(i)),
        b = point(index.getX(i + 1)),
        d = point(index.getX(i + 2))
      if (side > 0) s.tri(a, b, d, BLACK)
      else s.tri(a, d, b, BLACK)
    }
    g.dispose()
  }
  for (const side of [-1, 1]) {
    lens(PS.eyes, side)
    lens(PS.nostrils, side)
  }
  s.partId = 8 // the ears (about their roots)
  for (const k of [-1, 1]) {
    const r = hp(-0.01, 0.1, k * 0.055),
      up = V(k * 0.12, 0.98, 0.1).normalize()
    s.pv = r
    s.tube(
      PS.ears.map(([t, w, d]) => ({
        p: V(...r)
          .addScaledVector(up, t)
          .toArray(),
        w,
        d,
      })),
      [COAT],
    )
  }
  // legs, swinging about the hip (pivot y 0.68): y, z range, half-width; the lower leg takes the accent, the hoof black
  const leg = (id, x, rows) => {
    s.partId = id
    s.pv = [x, 0.68, (rows[0][1] + rows[0][2]) / 2]
    s.tube(
      rows.map(([y, z0, z1, w]) => ({ p: [x, y, (z0 + z1) / 2], w, d: (z1 - z0) / 2 })),
      [COAT, COAT, COAT, ACC, ACC, ACC, BLACK, BLACK],
    )
  }
  const fore = [
    [0.92, 0.37, 0.63, 0.055],
    [0.62, 0.42, 0.62, 0.075],
    [0.47, 0.43, 0.6, 0.07],
    [0.4, 0.46, 0.58, 0.05],
    [0.13, 0.47, 0.57, 0.045],
    [0.07, 0.45, 0.59, 0.058],
    [0.06, 0.45, 0.59, 0.065],
    [0, 0.42, 0.64, 0.08],
  ]
  const hind = [
    [1.0, -0.75, -0.38, 0.048],
    [0.72, -0.74, -0.42, 0.095],
    [0.5, -0.8, -0.58, 0.07],
    [0.42, -0.74, -0.6, 0.05],
    [0.13, -0.68, -0.56, 0.045],
    [0.07, -0.7, -0.54, 0.058],
    [0.06, -0.7, -0.54, 0.065],
    [0, -0.72, -0.52, 0.08],
  ]
  leg(3, -0.15, fore)
  leg(4, 0.15, fore)
  leg(5, -0.16, hind)
  leg(6, 0.16, hind)
  s.partId = 7
  s.pv = [0, 1.2, -0.72] // the tail, a dock and a hanging switch, swishing about its root
  for (const x of PS.hair.offsets)
    s.tube(
      PS.hair.tail.map(([y, z, w, d], i) => ({
        p: [x * (1 + i / PS.hair.tail.length), y + (i === 3 ? Math.abs(x) * 2 : 0), z + 0.014 * Math.sin(i + 80 * x)],
        w,
        d,
      })),
      [ACC],
      PS.hair.radial,
      PS.hair.steps,
    )
  const geometry = s.geometry(true),
    position = geometry.attributes.position,
    normal = geometry.attributes.normal,
    part = geometry.attributes.aPart
  // Average coincident surface normals within each moving part, preserving colour
  // boundaries without a hard lighting seam or extra material/draw.
  const sums = new Map(),
    keys = []
  for (let i = 0; i < position.count; i++) {
    const key = `${part.getX(i)}:${Math.round(position.getX(i) * 1e5)},${Math.round(position.getY(i) * 1e5)},${Math.round(position.getZ(i) * 1e5)}`
    keys.push(key)
    let n = sums.get(key)
    if (!n) {
      n = new THREE.Vector3()
      sums.set(key, n)
    }
    n.add(new THREE.Vector3().fromBufferAttribute(normal, i))
  }
  for (let i = 0; i < normal.count; i++) {
    const n = sums.get(keys[i]).normalize()
    normal.setXYZ(i, n.x, n.y, n.z)
  }
  return geometry
}
const P = {
  blanket: {
    colors: [0x315b75, 0x843e50],
    clearance: 0.025,
    hem: 0.7,
    trim: 0.035,
    trimTone: 0.42,
    sections: [
      [-0.79, 0.73, 1.26, 0.27],
      [-0.64, 0.68, 1.3, 0.27],
      [-0.3, 0.62, 1.27, 0.26],
      [0.05, 0.6, 1.29, 0.26],
      [0.35, 0.66, 1.34, 0.24],
      [0.57, 0.72, 1.29, 0.25],
    ],
  },
}
function blanketGeometry() {
  const B = P.blanket,
    pos = [],
    colors = [],
    v = (x, y, z) => [x, y, z]
  const tri = (a, b, c, tone) => {
    pos.push(...a, ...b, ...c)
    for (let i = 0; i < 3; i++) colors.push(tone, tone, tone)
  }
  const quad = (a, b, c, d, tone) => {
    tri(a, b, c, tone)
    tri(a, c, d, tone)
  }
  // Open underside and open neck: cover the back/flanks, leaving the animated head, neck and legs free.
  const rings = B.sections.map(([z, belly, back, w]) => {
    const top = back + B.clearance,
      side = (belly + back) / 2 + (back - belly) * 0.3
    return [
      v(-w - B.clearance, B.hem + .10*z*z, z - .12*z*z*z),
      v(-w - B.clearance, side, z),
      v(-w * 0.6, top, z),
      v(w * 0.6, top, z),
      v(w + B.clearance, side, z),
      v(w + B.clearance, B.hem + .10*z*z, z - .12*z*z*z),
    ]
  })
  for (let i = 0; i + 1 < rings.length; i++)
    for (let k = 0; k < 5; k++)
      quad(rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k], i % 2 ? 0.92 : 1)
  // Dark piping at both lower edges, in the same geometry/material.
  for (let i = 0; i + 1 < rings.length; i++)
    for (const k of [0, 5]) {
      const a = rings[i][k],
        b = rings[i + 1][k],
        out = k ? 0.002 : -0.002
      quad(
        v(a[0] + out, a[1], a[2]),
        v(a[0] + out, a[1] + B.trim, a[2]),
        v(b[0] + out, b[1] + B.trim, b[2]),
        v(b[0] + out, b[1], b[2]),
        B.trimTone,
      )
    }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  g.computeVertexNormals()
  return g
}

const coats = { bay: [0x7a4426, 0x1b1410], grey: [0xdddbd5, 0x93918c], chestnut: [0x994922, 0xd7a264] }
const heights = { small: 1.12, medium: 1.32, large: 1.46 }
export function pony({ coat = 'bay', size = 'medium', pose = 'look', blanket = 'none', detail = 'full' } = {}) {
  if (
    !Object.hasOwn(coats, coat) ||
    !Object.hasOwn(heights, size) ||
    !['none', 'blue', 'wine'].includes(blanket) ||
    !['full', 'light'].includes(detail) ||
    !['look', 'graze', 'walk', 'trot', 'rest'].includes(pose)
  )
    throw Error('Unknown pony option')
  const [base, points] = coats[coat]
  const palette = [
    base,
    points,
    0x151413,
    coat === 'grey' ? base : 0xf3eee5,
    new THREE.Color(base).lerp(new THREE.Color(0x292421), 0.65),
  ].map((c) => new THREE.Color(c))
  const bones = [],
    boneMap = new Map()
  function bone(name, parent, world) {
    const b = new THREE.Bone()
    b.name = name
    b.position.fromArray(world)
    if (parent) {
      b.position.sub(parent.userData.rest)
      parent.add(b)
    }
    b.userData.rest = new THREE.Vector3(...world)
    boneMap.set(name, bones.length)
    bones.push(b)
    return b
  }
  const root = bone('Joint_Root', null, [0, 0, 0])
  const body = bone('Joint_Body', root, [0, 1.05, -0.05])
  const neck = bone('Joint_Neck', body, [0, 1.12, 0.55])
  const head = bone('Joint_Head', neck, [0, 1.689, 0.992])
  bone('Joint_Snout', head, [0, 1.3, 1.3])
  bone('Joint_Ear_L', head, [0.055, 1.75, 1.05])
  bone('Joint_Ear_R', head, [-0.055, 1.75, 1.05])
  const tailBase = bone('Joint_Tail_Base', body, [0, 1.2, -0.72])
  const tailMid = bone('Joint_Tail_Mid', tailBase, [0, 0.88, -0.9])
  bone('Joint_Tail_Tip', tailMid, [0, 0.48, -0.9])
  for (const [label, x, z, hipY, kneeY] of [
    ['Front_L', 0.15, 0.52, 0.88, 0.43],
    ['Front_R', -0.15, 0.52, 0.88, 0.43],
    ['Back_L', 0.16, -0.62, 0.96, 0.43],
    ['Back_R', -0.16, -0.62, 0.96, 0.43],
  ]) {
    const upper = bone('Joint_Leg_' + label, body, [x, hipY, z])
    const lower = bone('Joint_Knee_' + label, upper, [x, kneeY, z])
    bone('Joint_Hoof_' + label, lower, [x, 0.06, z])
  }
  const geometry = ponyGeometry(detail === 'light')
  const position = geometry.attributes.position,
    part = geometry.attributes.aPart,
    code = geometry.attributes.color
  const skinIndices = new Uint16Array(position.count * 4),
    skinWeights = new Float32Array(position.count * 4),
    colors = new Float32Array(position.count * 3)
  const clamp = (v) => Math.min(1, Math.max(0, v))
  function weights(i, entries) {
    let slot = 0
    for (const [name, w] of entries) {
      if (w > 0) {
        skinIndices[i * 4 + slot] = boneMap.get(name)
        skinWeights[i * 4 + slot] = w
        slot++
      }
    }
  }
  for (let i = 0; i < position.count; i++) {
    const id = part.getX(i),
      x = position.getX(i),
      y = position.getY(i),
      z = position.getZ(i),
      tone = code.getX(i)
    const region = tone === 0 ? 1 : tone === 2 ? 2 : tone === 3 ? 3 : tone < 0.7 ? 4 : 0
    const shade = palette[region].clone()
    if (region === 0) shade.multiplyScalar(0.78 + 0.18 * y + 0.055 * Math.cos(x * 16 + z * 4))
    if (region === 1) shade.multiplyScalar(1 + 0.2 * Math.sin(135 * x + 4 * y))
    shade.toArray(colors, 3 * i)
    if (id === 0) weights(i, [['Joint_Body', 1]])
    else if (id === 1) {
      const w = clamp((y - 1.13) / 0.22)
      weights(i, [
        ['Joint_Neck', w],
        ['Joint_Body', 1 - w],
      ])
    } else if (id === 2) weights(i, [['Joint_Head', 1]])
    else if (id === 8) weights(i, [[x > 0 ? 'Joint_Ear_L' : 'Joint_Ear_R', 1]])
    else if (id === 7) {
      const t = clamp((1.12 - y) / 0.65) * 2
      const names = ['Joint_Tail_Base', 'Joint_Tail_Mid', 'Joint_Tail_Tip']
      const a = Math.min(1, Math.floor(t))
      weights(i, [
        [names[a], 1 - (t - a)],
        [names[a + 1], t - a],
      ])
    } else {
      const label = (id <= 4 ? 'Front_' : 'Back_') + (x > 0 ? 'L' : 'R')
      if (y > 0.72) {
        const blend = clamp((y - 0.72) / 0.18)
        weights(i, [
          ['Joint_Body', blend],
          ['Joint_Leg_' + label, 1 - blend],
        ])
      } else if (y > 0.4) {
        const w = clamp((y - 0.4) / 0.22)
        weights(i, [
          ['Joint_Leg_' + label, w],
          ['Joint_Knee_' + label, 1 - w],
        ])
      } else {
        const w = clamp((y - 0.06) / 0.1)
        weights(i, [
          ['Joint_Knee_' + label, w],
          ['Joint_Hoof_' + label, 1 - w],
        ])
      }
    }
  }
  for (const key of ['aPart', 'aPivot']) geometry.deleteAttribute(key)
  geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3))
  geometry.setAttribute('skinIndex', new THREE.BufferAttribute(skinIndices, 4))
  geometry.setAttribute('skinWeight', new THREE.BufferAttribute(skinWeights, 4))
  const welded = mergeVertices(geometry)
  welded.computeBoundingBox()
  welded.computeBoundingSphere()
  const material = new THREE.MeshStandardMaterial({
    color: 0xffffff,
    vertexColors: true,
    roughness: 0.92,
    metalness: 0,
  })
  const skinnedMesh = new THREE.SkinnedMesh(welded, material)
  skinnedMesh.name = 'PonyMesh'
  // The complete bone hierarchy must have world matrices BEFORE inverse bind matrices.
  const group = new THREE.Group()
  group.add(skinnedMesh, root)
  group.updateMatrixWorld(true)
  const skeleton = new THREE.Skeleton(bones)
  skinnedMesh.bind(skeleton)
  skeleton.update()
  if (blanket !== 'none') {
    const rug = new THREE.Mesh(
      blanketGeometry(),
      new THREE.MeshStandardMaterial({
        color: P.blanket.colors[blanket === 'blue' ? 0 : 1],
        vertexColors: true,
        roughness: 0.95,
        side: THREE.DoubleSide,
      }),
    )
    rug.position.copy(body.position).negate()
    rug.name = 'WinterBlanket'
    body.add(rug)
  }
  group.scale.setScalar(heights[size] / 1.32)
  const trot = pose === 'trot'
  const duration = trot ? 0.76 : pose === 'walk' ? 1.2 : 2.5
  const times = Array.from({ length: 25 }, (_, i) => (duration * i) / 24)
  const tracks = []
  function turn(name, axis, angle) {
    const joint = bones[boneMap.get('Joint_' + name)]
    const unit = new THREE.Vector3()
    unit[axis] = 1
    const values = times.flatMap((_, i) =>
      new THREE.Quaternion().setFromAxisAngle(unit, angle((i * Math.PI) / 12)).toArray(),
    )
    joint.quaternion.fromArray(values)
    tracks.push(new THREE.QuaternionKeyframeTrack(joint.name + '.quaternion', times, values))
  }
  turn('Tail_Base', 'z', (t) => 0.12 * Math.sin(t))
  turn('Ear_L', 'x', (t) => 0.15 * Math.sin(t) ** 8)
  if (pose === 'graze') {
    turn('Neck', 'x', (t) => 1.74 + 0.012 * Math.sin(t))
    turn('Head', 'x', (t) => -0.98 - 0.02 * Math.sin(t))
  } else if (pose === 'look') {
    turn('Neck', 'x', () => -0.12)
    turn('Head', 'y', (t) => 0.14 * Math.sin(t))
  } else if (pose === 'rest') {
    turn('Leg_Back_R', 'x', () => 0.33)
    turn('Knee_Back_R', 'x', () => -0.77)
    turn('Hoof_Back_R', 'x', () => 0.26)
    turn('Neck', 'x', (t) => 0.16 + 0.02 * Math.sin(t))
  } else {
    // Four successive hoof beats at a walk. Diagonal pairs advance together at a trot.
    const labels = ['Front_L', 'Back_R', 'Front_R', 'Back_L']
    for (const [i, label] of labels.entries()) {
      const phase = (t) => t + (trot ? Math.floor(i / 2) : i / 2) * Math.PI
      const lift = (t) => Math.max(0, Math.cos(phase(t))) ** 2
      const knee = (t) => (i % 2 ? -1 : 1) * (trot ? 0.85 : 0.46) * lift(t)
      const leg = (t) => -(trot ? 0.28 : 0.18) * Math.sin(phase(t)) - 0.52 * knee(t)
      turn('Leg_' + label, 'x', leg)
      turn('Knee_' + label, 'x', knee)
      turn('Hoof_' + label, 'x', (t) => -leg(t) - knee(t))
    }
    turn('Neck', 'x', (t) => 0.04 * Math.sin(2 * t))
  }
  group.animations = [new THREE.AnimationClip(pose, duration, tracks)]
  group.updateMatrixWorld(true)
  return { root: group, body: skinnedMesh, skeleton }
}
