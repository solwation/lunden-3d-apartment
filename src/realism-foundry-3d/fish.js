import { bends } from './swim.js'
import * as THREE from 'three'
// Species profiles and fin attachments from Lunden, in fractions of total length.
const F = {
  live: { rings: 14, around: 10, finSegments: 3, eyeSegments: 6 },
  caught: { rings: 48, around: 32, finSegments: 12, eyeSegments: 16 },
  fin: {
    rows: 3,
    camber: 0.0025,
    root: 0.9,
    sweep: 0.32,
    shade: 0.82,
    ray: 0.12,
    spineNotch: 0.72,
    colorRoot: 0.55,
  },
  tailSegments: 6,
  paired: { spread: 0.3, drop: 0.45, backStart: 0.2, backRange: 0.8, segments: 4 },
  pattern: { bars: 0.65, spotOffset: 0.35, spotPhase: 17.3 },
  eel: { peduncle: 0.1, tailSpread: 0.25 },
  eye: { lift: 0.0018, pupil: 0.52, angle: 0.4, scale: 0.72 },
  gill: { width: 0.035, shade: 0.78 },
  mouth: { from: 0.94, band: 0.15, shade: 0.48 },
  flex: { amplitude: 0.14, eel: 0.75, waves: 7, frequency: 5.5 },
  // Retained #1765 pigment/attachment values, now shared by both densities.
  skin: { backStart: 0.2, backEnd: 0.85, bellyStart: 0.2, bellyEnd: 0.75 },
  peduncleWidth: 0.75,
  pairedAngles: [-0.4, -1.35],
  spotLift: 0.0015,
  longFinRoot: 0.004,
  normalStep: [0.005, 0.02], // numerical surface-frame differences, not anatomy dimensions
  // u, relative half-width / height, centre-y as a share of body depth.
  // The small closed mouth cap keeps the +.5 nose plane; pike has a broad flat beak.
  heads: {
    mört: [
      [0.76, 0.9165, 0.9165, 0],
      [0.9, 0.62, 0.58, 0],
      [0.97, 0.3, 0.26, 0],
      [1, 0.12, 0.1, 0],
    ],
    abborre: [
      [0.76, 0.9165, 0.8487, 0],
      [0.9, 0.59, 0.51, 0],
      [0.97, 0.26, 0.22, 0],
      [1, 0.1, 0.08, 0],
    ],
    braxen: [
      [0.76, 0.8487, 0.8487, 0],
      [0.9, 0.48, 0.44, -0.015],
      [0.97, 0.23, 0.19, -0.02],
      [1, 0.09, 0.08, -0.02],
    ],
    gädda: [
      [0.72, 0.9756, 0.5738, 0],
      [0.86, 0.82, 0.3, -0.01],
      [0.96, 0.6, 0.17, -0.015],
      [1, 0.45, 0.12, -0.015],
    ],
    öring: [
      [0.76, 0.8844, 0.8285, 0],
      [0.9, 0.6, 0.53, 0],
      [0.97, 0.3, 0.25, 0],
      [1, 0.14, 0.11, 0],
    ],
    ål: [
      [0.87, 0.794, 0.7023, 0],
      [0.94, 0.75, 0.65, 0],
      [0.98, 0.55, 0.46, 0],
      [1, 0.38, 0.3, 0],
    ],
  },
}
const C = {
  rings: 16,
  around: 12,
  pupil: 0x0c0c0c,
  gill: 0.62,
  mouth: 0x2a2018, // the pupil; the gill line darkens the side by this factor; the mouth (nose tip)
  species: {
    mört: {
      depth: 0.27,
      width: 0.12,
      peak: 0.6,
      ped: 0.3,
      top: 0.55,
      head: 0.23,
      nose: [2, 2],
      tail: 0.17,
      fork: 0.55,
      spread: 0.11,
      dorsal: [0.5, 0.64, 0.13, 0.04],
      anal: [0.22, 0.34, 0.08, 0.03],
      pec: [0.74, 0.08],
      pelvic: [0.5, 0.07],
      eye: [0.9, 0.032],
      back: 0x34463f,
      side: 0xc4c9c3,
      belly: 0xf0efe8,
      fins: { dorsal: 0x7a5a4c, tail: 0x8c5a48, paired: 0xc8462a, lower: 0xc8462a },
      iris: 0xd0261a,
    },
    abborre: {
      depth: 0.28,
      width: 0.13,
      peak: 0.6,
      ped: 0.28,
      top: 0.6,
      head: 0.27,
      nose: [1.6, 2],
      tail: 0.16,
      fork: 0.3,
      spread: 0.1,
      dorsal: [0.6, 0.86, 0.12, 0.05],
      spiny: 6,
      dorsal2: [0.3, 0.52, 0.09, 0.04],
      anal: [0.22, 0.34, 0.08, 0.03],
      pec: [0.7, 0.08],
      pelvic: [0.68, 0.08],
      eye: [0.88, 0.036],
      back: 0x2e3a18,
      side: 0x98a03c,
      belly: 0xe6dfbc,
      fins: { dorsal: 0x4c4c34, tail: 0xb4602c, paired: 0xdc4c1c, lower: 0xdc4c1c },
      iris: 0xd8a01c,
      bars: [6, 0.14, 0.78, 0x1c220e],
    },
    braxen: {
      depth: 0.36,
      width: 0.09,
      peak: 0.6,
      ped: 0.22,
      top: 0.6,
      head: 0.2,
      nose: [1.6, 1.6],
      tail: 0.17,
      fork: 0.65,
      spread: 0.13,
      dorsal: [0.56, 0.66, 0.15, 0.03],
      anal: [0.08, 0.46, 0.09, 0.04],
      pec: [0.76, 0.08],
      pelvic: [0.56, 0.07],
      eye: [0.9, 0.03],
      back: 0x3a3524,
      side: 0xa48646,
      belly: 0xd8c69c,
      fins: { dorsal: 0x3e3a30, tail: 0x3e3a30, paired: 0x5a4c3a, lower: 0x4a4436 },
      iris: 0xc8b88c,
    },
    gädda: {
      depth: 0.14,
      width: 0.11,
      peak: 0.45,
      ped: 0.45,
      top: 0.5,
      head: 0.3,
      nose: [1.1, 3.5],
      tail: 0.14,
      fork: 0.35,
      spread: 0.08,
      dorsal: [0.06, 0.22, 0.08, 0.05],
      anal: [0.05, 0.2, 0.07, 0.04],
      pec: [0.68, 0.06],
      pelvic: [0.44, 0.05],
      eye: [0.84, 0.024],
      back: 0x27321a,
      side: 0x667438,
      belly: 0xe2dbbf,
      fins: { dorsal: 0x7c6236, tail: 0x7c6236, paired: 0x9a7038, lower: 0x8a6634 },
      iris: 0xd8b02c,
      spots: [[0xd6cf8c, 13, 0.06, 0.72, -0.55, 0.7, 0.014]],
    },
    öring: {
      depth: 0.22,
      width: 0.12,
      peak: 0.55,
      ped: 0.34,
      top: 0.52,
      head: 0.24,
      nose: [1.7, 2],
      tail: 0.15,
      fork: 0.15,
      spread: 0.1,
      dorsal: [0.46, 0.62, 0.11, 0.04],
      adipose: [0.12, 0.18, 0.035, 0.01],
      anal: [0.18, 0.3, 0.07, 0.03],
      pec: [0.72, 0.07],
      pelvic: [0.46, 0.06],
      eye: [0.88, 0.03],
      back: 0x44463a,
      side: 0xb4a98a,
      belly: 0xefe9da,
      fins: { dorsal: 0x6c6250, tail: 0x6c6250, paired: 0x9a8a6a, lower: 0x9a8a6a },
      iris: 0xccbc80,
      spots: [
        [0x1a1714, 12, 0.14, 0.92, 0.05, 0.95, 0.009],
        [0xc0381e, 5, 0.18, 0.75, -0.3, 0.15, 0.008],
      ],
    },
    ål: {
      depth: 0.065,
      width: 0.06,
      peak: 0.62,
      ped: 0.3,
      top: 0.5,
      head: 0.13,
      nose: [1.8, 2.2],
      tail: 0.04,
      fork: -0.6,
      spread: 0.035,
      long: [0.62, 0.42, 0.035],
      pec: [0.85, 0.03],
      eye: [0.955, 0.012],
      back: 0x2b2d1e,
      side: 0x5a5634,
      belly: 0xd6c682,
      fins: { dorsal: 0x5c5836, tail: 0x5c5836, paired: 0x6c6640, lower: 0x6a6440 },
      iris: 0xd0c49a,
    },
  },
}

function buildFishSurface(name, live) {
  const s = C.species[name],
    D = live ? F.live : F.caught,
    positions = [],
    colors = [],
    indices = []
  const color = new THREE.Color(),
    back = new THREE.Color(s.back),
    side = new THREE.Color(s.side),
    belly = new THREE.Color(s.belly)
  const tailZ = -0.5 + s.tail,
    bodyLength = 0.5 - tailZ
  const shape = (u, k, ped) =>
    u <= s.peak
      ? ped + (1 - ped) * Math.sin(((u / s.peak) * Math.PI) / 2)
      : Math.pow(Math.max(0, 1 - Math.pow((u - s.peak) / (1 - s.peak), k)), 1 / k)
  const radii = (u) => {
    const rows = F.heads[name]
    if (u >= rows[0][0]) {
      let i = 1
      while (i < rows.length - 1 && rows[i][0] < u) i++
      const a = rows[i - 1],
        b = rows[i],
        t = THREE.MathUtils.smoothstep(u, a[0], b[0]),
        w = THREE.MathUtils.lerp(a[1], b[1], t),
        h = THREE.MathUtils.lerp(a[2], b[2], t),
        cy = s.depth * THREE.MathUtils.lerp(a[3], b[3], t)
      return [(s.width / 2) * w, s.depth * s.top * h + cy, s.depth * (1 - s.top) * h - cy]
    }
    return [
      (s.width / 2) * shape(u, s.nose[1], (name === 'ål' ? F.eel.peduncle : s.ped) * F.peduncleWidth),
      s.depth * s.top * shape(u, s.nose[0], name === 'ål' ? F.eel.peduncle : s.ped),
      s.depth * (1 - s.top) * shape(u, s.nose[0], name === 'ål' ? F.eel.peduncle : s.ped),
    ]
  }
  const at = (u, a) => {
    const [w, top, bottom] = radii(THREE.MathUtils.clamp(u, 0, 1)),
      sn = Math.sin(a)
    return new THREE.Vector3(w * Math.cos(a), sn * (sn >= 0 ? top : bottom), tailZ + u * bodyLength)
  }
  const vertex = (p, c) => {
    const i = positions.length / 3
    positions.push(p.x, p.y, p.z)
    colors.push(c.r, c.g, c.b)
    return i
  }
  const triangle = (a, b, c) => indices.push(a, b, c)
  let luminance = 0
  // Indexed continuous skin, with smooth side/back/belly transitions. The nose
  // stays at +.5 and the tail at -.5, independent of render density or species.
  for (let k = 0; k < D.rings; k++)
    for (let j = 0; j < D.around; j++) {
      const u = k / (D.rings - 1),
        a = (j / D.around) * Math.PI * 2,
        sn = Math.sin(a)
      color
        .copy(side)
        .lerp(back, THREE.MathUtils.smoothstep(sn, F.skin.backStart, F.skin.backEnd))
        .lerp(belly, THREE.MathUtils.smoothstep(-sn, F.skin.bellyStart, F.skin.bellyEnd))
      if (s.bars) {
        const [n, lo, hi, dark] = s.bars
        if (u >= lo && u <= hi)
          color.lerp(
            new THREE.Color(dark),
            F.pattern.bars *
              Math.max(0, Math.sin(((u - lo) / (hi - lo)) * n * Math.PI * 2)) *
              THREE.MathUtils.smoothstep(sn, -0.5, 0.15),
          )
      }
      if (Math.abs(u - (1 - s.head)) < F.gill.width) color.multiplyScalar(F.gill.shade)
      if (u > F.mouth.from && Math.abs(sn) < F.mouth.band) color.multiplyScalar(F.mouth.shade)
      vertex(at(u, a), color)
      luminance += color.r * 0.2126 + color.g * 0.7152 + color.b * 0.0722
    }
  const rings = D.rings,
    nose = vertex(new THREE.Vector3(0, 0, 0.5), new THREE.Color(C.mouth)),
    tail = vertex(new THREE.Vector3(0, 0, tailZ), side)
  for (let k = 0; k < rings - 1; k++)
    for (let j = 0; j < D.around; j++) {
      const a = k * D.around + j,
        b = k * D.around + ((j + 1) % D.around)
      triangle(a, b, a + D.around)
      triangle(b, b + D.around, a + D.around)
    }
  for (let j = 0; j < D.around; j++) {
    triangle((rings - 1) * D.around + j, (rings - 1) * D.around + ((j + 1) % D.around), nose)
    triangle((j + 1) % D.around, j, tail)
  }

  // Cambered membranes and subtle rays, rather than a stack of opaque plates.

  const strip = (definition, up, hex, spiny = false) => {
    if (!definition) return
    const [u0, u1, h1, h0] = definition,
      base = positions.length / 3
    for (let i = 0; i <= D.finSegments; i++) {
      const t = i / D.finSegments,
        u = THREE.MathUtils.lerp(u1, u0, t),
        r = radii(u),
        height = THREE.MathUtils.lerp(h1, h0, t),
        root = up > 0 ? r[1] * F.fin.root : -r[2] * F.fin.root
      for (let j = 0; j < F.fin.rows; j++) {
        const v = j / (F.fin.rows - 1),
          h = height * v * (spiny && i % 2 ? F.fin.spineNotch : 1),
          p = new THREE.Vector3(
            F.fin.camber * Math.sin(Math.PI * v) * Math.sin(Math.PI * t),
            root + up * h,
            tailZ + u * bodyLength - h * F.fin.sweep,
          )
        color
          .copy(back)
          .lerp(new THREE.Color(hex), F.fin.colorRoot + (1 - F.fin.colorRoot) * v)
          .multiplyScalar(F.fin.shade + (i % 2) * F.fin.ray)
        vertex(p, color)
      }
      if (i)
        for (let j = 0; j < F.fin.rows - 1; j++) {
          const a = base + (i - 1) * F.fin.rows + j,
            b = base + i * F.fin.rows + j
          triangle(a, b, a + 1)
          triangle(b, b + 1, a + 1)
        }
    }
  }
  strip(s.dorsal, 1, s.fins.dorsal, !!s.spiny)
  strip(s.dorsal2, 1, s.fins.dorsal)
  strip(s.adipose, 1, s.fins.dorsal)
  strip(s.anal, -1, s.fins.lower)
  strip(s.long ? [0, s.long[0], F.longFinRoot, s.long[2]] : null, 1, s.fins.dorsal)
  strip(s.long ? [0, s.long[1], F.longFinRoot, s.long[2]] : null, -1, s.fins.lower)
  // Forked caudal fins or the rounded eel tail.
  const caudal = [],
    tc = new THREE.Color(s.fins.tail),
    [tw, tt, tb] = radii(0)
  caudal.push(vertex(new THREE.Vector3(0, tt * F.fin.root, tailZ), tc))
  for (let j = 0; j <= F.tailSegments; j++) {
    const t = j / F.tailSegments,
      a = Math.PI * t,
      y = s.spread * Math.cos(a) * (name === 'ål' ? F.eel.tailSpread : 1)
    const z = s.fork >= 0 ? -0.5 + s.tail * s.fork * (1 - Math.abs(Math.cos(a))) : tailZ - s.tail * Math.sin(a)
    caudal.push(vertex(new THREE.Vector3(0, y, z), tc))
  }
  caudal.push(vertex(new THREE.Vector3(0, -tb * F.fin.root, tailZ), tc))
  for (let j = 1; j < caudal.length - 1; j++) triangle(caudal[0], caudal[j], caudal[j + 1])

  // Paired fan fins remain attached to species-specific skin/gill locations.
  for (const [definition, a] of [
    [s.pec, F.pairedAngles[0]],
    [s.pelvic, F.pairedAngles[1]],
  ])
    for (const sx of [1, -1]) {
      if (!definition) continue
      const [u, size] = definition,
        angle = sx > 0 ? a : Math.PI - a,
        base = positions.length / 3,
        p = at(u, angle),
        finColor = new THREE.Color(s.fins.paired)
      vertex(p, finColor.clone().multiplyScalar(F.fin.shade))
      for (let j = 0; j <= F.paired.segments; j++) {
        const t = j / F.paired.segments,
          point = p
            .clone()
            .add(
              new THREE.Vector3(
                sx * size * F.paired.spread * Math.sin(Math.PI * t),
                -size * F.paired.drop * Math.sin(Math.PI * t),
                -size * (F.paired.backStart + F.paired.backRange * t),
              ),
            )
        vertex(point, finColor)
      }
      for (let j = 1; j <= F.paired.segments; j++) triangle(base, base + j, base + j + 1)
    }
  // Skin-bound discs use a local surface frame, retaining the small eye scale.
  const surface = (u, a, lift) => {
    const p = at(u, a),
      du = at(u + F.normalStep[0], a).sub(at(u - F.normalStep[0], a)),
      da = at(u, a + F.normalStep[1]).sub(at(u, a - F.normalStep[1])),
      n = new THREE.Vector3().crossVectors(da, du).normalize()
    if (n.dot(new THREE.Vector3(p.x, p.y, 0)) < 0) n.negate()
    return [p.addScaledVector(n, lift), n]
  }
  const disc = (u, a, r, hex, segments, iris = false) => {
    const [p, n] = surface(u, a, iris ? F.eye.lift : F.spotLift),
      e1 = new THREE.Vector3(0, 0, 1).addScaledVector(n, -n.z).normalize(),
      e2 = new THREE.Vector3().crossVectors(n, e1),
      base = positions.length / 3
    vertex(p, new THREE.Color(iris ? C.pupil : hex))
    for (const radius of iris ? [r * F.eye.pupil, r] : [r])
      for (let j = 0; j < segments; j++) {
        const t = (j / segments) * Math.PI * 2,
          point = p
            .clone()
            .addScaledVector(e1, Math.cos(t) * radius)
            .addScaledVector(e2, Math.sin(t) * radius)
        vertex(point, new THREE.Color(iris && radius < r ? C.pupil : hex))
      }
    for (let j = 0; j < segments; j++) {
      const a = base + 1 + j,
        b = base + 1 + ((j + 1) % segments)
      triangle(base, a, b)
      if (iris) {
        triangle(a, a + segments, b + segments)
        triangle(a, b + segments, b)
      }
    }
  }
  for (const sx of [1, -1])
    disc(
      s.eye[0],
      sx > 0 ? F.eye.angle : Math.PI - F.eye.angle,
      s.eye[1] * F.eye.scale,
      s.iris,
      D.eyeSegments,
      true,
    )
  for (const [hex, count, u0, u1, lo, hi, r] of s.spots ?? [])
    for (let i = 0; i < count; i++) {
      const u = THREE.MathUtils.lerp(u0, u1, (i + F.pattern.spotOffset) / count),
        a = Math.asin(THREE.MathUtils.lerp(lo, hi, (Math.sin(i * F.pattern.spotPhase) + 1) / 2))
      for (const sx of [1, -1]) disc(u, sx > 0 ? a : Math.PI - a, r, hex, 4)
    }
  // Stagger the short trailing edge of each scale over the adjacent row.
  // Use the surface pigment underneath, including the perch's dark bars.
  if (!live && name !== 'ål') {
    for (let j = 0; j < D.around; j++) {
      const a = (2 * Math.PI * j) / D.around
      for (let i = 3; i < D.rings * (1 - s.head) - 1; i++) {
        const u = (i + 0.5 * (j % 2)) / (D.rings - 1),
          base = positions.length / 3
        const c = new THREE.Color().fromArray(colors, (i * D.around + j) * 3)
        for (const [du, da, h] of [
          [0.009, 0, 0],
          [-0.006, -0.086, 0.0009],
          [-0.014, 0, 0.0014],
          [-0.006, 0.086, 0.0009],
        ]) {
          const p = at(u + du, a + da)
          p.x += h * Math.cos(a)
          p.y += h * Math.sin(a)
          vertex(p, c.clone().lerp(belly, h * 43))
        }
        triangle(base, base + 1, base + 2)
        triangle(base, base + 2, base + 3)
      }
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  g.setIndex(indices)
  g.computeVertexNormals()
  // Fin roots with coincident end points have no unique normal.
  const normals = g.attributes.normal
  for (let i = 0; i < normals.count; i++)
    if (Math.hypot(normals.getX(i), normals.getY(i), normals.getZ(i)) < 0.5) normals.setXYZ(i, 1, 0, 0)
  g.computeBoundingBox()
  g.computeBoundingSphere()
  g.userData = { species: name, lum: luminance / (rings * D.around) }
  return g
}

const speciesData = {
  roach: ['mört', 0.2],
  perch: ['abborre', 0.25],
  bream: ['braxen', 0.42],
  pike: ['gädda', 0.75],
  trout: ['öring', 0.45],
  eel: ['ål', 0.65],
}

export function fish({ species = 'perch', pose = 'swim', detail = 'full' } = {}) {
  if (
    !Object.hasOwn(speciesData, species) ||
    !['swim', 'flap', 'hang'].includes(pose) ||
    !['light', 'full'].includes(detail)
  )
    throw Error('Unknown fish option')
  const [name, length] = speciesData[species],
    g = buildFishSurface(name, detail === 'light')
  g.scale(length, length, length)
  const held = pose !== 'swim'
  bends(g, length, species === 'eel' ? 0.23 : F.flex.amplitude, F.flex.waves)
  const root = new THREE.Group()
  const mesh = new THREE.Mesh(
    g,
    new THREE.MeshStandardMaterial({
      roughness: 0.24,
      metalness: 0.06,
      vertexColors: true,
      side: THREE.DoubleSide,
    }),
  )
  mesh.name = 'RiverFish'
  root.add(mesh)
  if (held) mesh.rotation.set(-Math.PI / 2, 1.15, 0, 'YXZ')
  else mesh.rotation.y = Math.PI / 2
  root.updateMatrixWorld(true)
  root.position.y = -new THREE.Box3().setFromObject(root, true).min.y
  root.updateMatrixWorld(true)
  const grip = new THREE.Vector3(0, 0, length * 0.5).applyQuaternion(mesh.quaternion).add(root.position)
  root.userData.mouth = grip.toArray()
  const strength = pose === 'flap' ? 1.35 : 1
  function bend(phase, amount = 1) {
    if (!Number.isFinite(phase) || !(amount >= 0 && amount <= 1) || !Number.isFinite(amount))
      throw Error('Invalid phase or strength')
    mesh.morphTargetInfluences[0] = Math.cos(phase) * strength * amount
    mesh.morphTargetInfluences[1] = Math.sin(phase) * strength * amount
  }
  if (pose !== 'hang') {
    const duration = pose === 'swim' ? (Math.PI * 2) / F.flex.frequency : 0.46
    const times = Array.from({ length: 25 }, (_, i) => (duration * i) / 24)
    const weights = times.flatMap((t, i) => {
      bend((i * Math.PI) / 12)
      return [...mesh.morphTargetInfluences]
    })
    bend(0, 0)
    const track = new THREE.NumberKeyframeTrack('RiverFish.morphTargetInfluences', times, weights)
    root.animations = [new THREE.AnimationClip(held ? 'Flap' : 'Swim', duration, [track])]
  }
  return { root, mesh, grip, bend }
}
