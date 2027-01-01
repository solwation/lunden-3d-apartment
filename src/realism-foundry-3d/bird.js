import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

// Lunden gullmodel.js. Keep the span units of gulls and sparrows and the
// size units of corvids. Each bird is built in metres before skinning.
const CORVID_LOOK = {
  jackdaw: {
    wing: 1.0,
    tail: 0.3,
    bill: 0.12,
    body: 0x2c2e33,
    head: 0x1d1f23,
    nape: 0x8c9096,
    wingC: 0x25272b,
    tip: 0x15161a,
    tailC: 0x1d1e22,
    billC: 0x15161a,
    belly: 0x34363b,
  },
  crow: {
    wing: 1.05,
    tail: 0.32,
    bill: 0.15,
    body: 0x9d9fa1,
    head: 0x18191c,
    nape: 0x18191c,
    wingC: 0x1b1c20,
    tip: 0x111215,
    tailC: 0x17181b,
    billC: 0x111215,
    belly: 0xa9aaab,
    hood: true,
  },
  magpie: {
    wing: 0.68,
    tail: 0.62,
    bill: 0.1,
    body: 0x15171b,
    head: 0x14161a,
    nape: 0x14161a,
    wingC: 0x1a2c44,
    tip: 0x12202f,
    tailC: 0x1c3a3c,
    billC: 0x0e0f12,
    belly: 0xf1f1ee,
    patch: 0xf4f4f1,
    white: true,
  },
}
const sparrow = {
  wing: 0.5,
  tail: 0,
  bill: 0.08,
  body: 0x7b5b3c,
  belly: 0xb9ad98,
  wingC: 0x6e4b2d,
  tip: 0x3a2b1e,
  head: 0x6f6458,
  cheek: 0xc9c0b0,
  billC: 0x2b2622,
  tailC: 0x5a4330,
}
const profiles = {
  ...CORVID_LOOK,
  gull: {
    wing: 0.5,
    tail: -0.21,
    bill: 0.075,
    body: 0xe9e9df,
    belly: 0xf7f6ed,
    head: 0xf7f7f1,
    wingC: 0xb9c1c7,
    tip: 0x303941,
    billC: 0xd5ac45,
    tailC: 0xf5f4ed,
  },
  sparrow,
  blueTit: {
    ...sparrow,
    body: 0x728a47,
    belly: 0xf7d953,
    head: 0x4373ae,
    cheek: 0xf9f8ed,
    wingC: 0x456fa0,
    tip: 0x243b51,
    tailC: 0x31577b,
    bill: 0.064,
  },
}
const sizes = { gull: 1.6, sparrow: 0.24, blueTit: 0.2, jackdaw: 0.36, crow: 0.47, magpie: 0.46 }
const poses = {
  perch: { pitch: -0.22, fold: true },
  hop: { pitch: -0.32, fold: true, step: -0.6 },
  walk: { pitch: -0.09, fold: true, step: 0.48 },
  flap: { roll: 0.78, wrist: -0.45, tuck: 1.4 },
  glide: { roll: 0.09, wrist: -0.08, tuck: 1.46 },
  land: { pitch: -0.32, roll: 0.48, wrist: 0.36, step: -0.42, fan: 1.32 },
}

export function bird({ species = 'gull', pose = 'glide', detail = 'full' } = {}) {
  if (!Object.hasOwn(profiles, species) || !Object.hasOwn(poses, pose) || !['full', 'light'].includes(detail))
    throw Error('Unknown bird option')
  const K = profiles[species],
    size = sizes[species],
    action = poses[pose],
    light = detail === 'light'
  const gull = species === 'gull',
    small = !!K.cheek
  const [width, height, length, headY, headZ, radius, ground] = gull
    ? [0.053, 0.053, 0.18, 0.039, 0.153, 0.044, 0.138]
    : small
      ? [0.13, 0.12, 0.27, 0.08, 0.22, 0.1, 0.235]
      : [0.15, 0.14, 0.32, 0.11, 0.3, 0.105, 0.34]
  const parts = [],
    bones = [],
    root = new T.Group()
  root.name = species
  function joint(parent, name, x, y, z) {
    const bone = new T.Bone()
    bone.name = name
    bone.position.set(x * size, y * size, z * size)
    parent.add(bone)
    bones.push(bone)
    return bone
  }
  const body = joint(root, 'Body', 0, 0, 0)
  const head = joint(body, 'Head', 0, headY, headZ)
  const tail = joint(body, 'Tail', 0, 0, -length * 0.8)
  function add(g, bone, paint) {
    const p = g.attributes.position
    const colors = [],
      ids = [],
      weights = []
    for (let i = 0; i < p.count; i++) {
      const hex = typeof paint === 'function' ? paint(p.getX(i), p.getY(i), p.getZ(i)) : paint
      colors.push(...new T.Color(hex).toArray())
      ids.push(bones.indexOf(bone), 0, 0, 0)
      weights.push(1, 0, 0, 0)
    }
    g.deleteAttribute('uv')
    g.scale(size, size, size)
    g.setAttribute('color', new T.Float32BufferAttribute(colors, 3))
    g.setAttribute('skinIndex', new T.Uint16BufferAttribute(ids, 4))
    g.setAttribute('skinWeight', new T.Float32BufferAttribute(weights, 4))
    parts.push(g)
  }
  function oval(bone, paint, at, scale, fine = false) {
    const [s, r] = fine ? (light ? [4, 3] : [8, 5]) : light ? [7, 5] : [20, 14]
    add(new T.SphereGeometry(1, s, r).scale(...scale).translate(...at), bone, paint)
  }
  function shaft(bone, paint, start, end, base, tip) {
    const a = new T.Vector3(...start),
      b = new T.Vector3(...end),
      middle = a.clone().lerp(b, 0.5)
    const g = new T.CylinderGeometry(tip, base, a.distanceTo(b), light ? 3 : 7, 1, true)
    g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), b.sub(a).normalize()))
    add(g.translate(...middle.toArray()), bone, paint)
  }
  // Upper and lower faces share a cambered outline. Mirroring reverses winding.
  function panel(bone, paint, points) {
    const ring = points.map(([x, y, z]) => new T.Vector2(x, z))
    const g = new T.BufferGeometry(),
      indices = []
    for (const [a, b, c] of T.ShapeUtils.triangulateShape(ring, [])) indices.push(a, c, b)
    g.setAttribute('position', new T.Float32BufferAttribute(points.flat(), 3))
    g.setIndex(indices)
    g.computeVertexNormals()
    add(g, bone, paint)
  }
  oval(
    body,
    (x, y, z) => (K.hood && z > 0.14 ? K.head : y < -0.01 && !(K.white && z > 0.2) ? K.belly : K.body),
    [0, 0, gull ? -0.02 : small ? -0.03 : -0.04],
    [width, height, length],
  )
  oval(
    head,
    (x, y, z) => {
      if (small && Math.abs(x) > 0.06 && y < 0.113)
        return species === 'blueTit' && Math.abs(y - 0.096) < 0.014 ? 0x152536 : K.cheek
      return K.nape && z < 0.29 ? K.nape : K.head
    },
    [0, headY, headZ],
    [radius * 0.96, radius, radius * (gull ? 1.16 : small ? 1.1 : 1.24)],
  )
  const billY = headY - radius * 0.22,
    billZ = headZ + radius * 0.82
  shaft(
    head,
    K.billC,
    [0, billY, billZ],
    [0, billY - radius * 0.11, billZ + K.bill + radius * 0.25],
    radius * 0.39,
    radius * 0.035,
  )
  if (!light)
    shaft(
      head,
      gull ? 0xae591f : 0x101115,
      [0, billY - radius * 0.18, billZ],
      [0, billY - radius * 0.15, billZ + K.bill],
      radius * 0.23,
      radius * 0.04,
    )
  const tailEnd = -0.5 - K.tail,
    base = -length * 0.8,
    spread = gull ? 0.07 : small ? 0.075 : 0.1 + K.tail * 0.1
  const count = light ? 3 : 9
  for (let i = 0; i < count; i++) {
    const t = (2 * i) / (count - 1) - 1,
      x = t * spread,
      w = (spread / count) * 1.25,
      z = tailEnd + (gull ? -0.01 : 0.045) * Math.abs(t)
    panel(tail, K.tailC, [
      [x * 0.4 - w, 0.01, base],
      [x * 0.4 + w, 0.01, base],
      [x + w, 0.024, z + 0.018],
      [x, 0.026, z],
      [x - w, 0.024, z + 0.018],
    ])
  }
  const limbs = []
  for (const side of [-1, 1]) {
    const suffix = side === 1 ? 'L' : 'R'
    const eye = [side * radius * 0.87, headY + radius * 0.17, headZ + radius * 0.43]
    const eyeR = radius * (small ? 0.16 : 0.13)
    if (!light)
      oval(
        head,
        species === 'jackdaw' ? 0xbdd8e1 : gull ? 0xedbd56 : 0x514539,
        eye,
        [eyeR * 1.08, eyeR * 1.33, eyeR * 1.33],
        true,
      )
    oval(head, 0x0b0c0e, [eye[0] + side * eyeR * 0.42, eye[1], eye[2]], [eyeR, eyeR, eyeR], true)
    if (!light)
      oval(
        head,
        0xffffff,
        [eye[0] + side * eyeR * 1.26, eye[1] + eyeR * 0.37, eye[2] + eyeR * 0.27],
        [eyeR * 0.19, eyeR * 0.19, eyeR * 0.19],
        true,
      )
    const x = width * 0.81,
      y = height * 0.48,
      span = K.wing
    const wing = joint(body, 'Wing_' + suffix, side * x, y, 0)
    const wrist = joint(wing, 'Wrist_' + suffix, side * (span * 0.61 - x), height * 0.23 * 0.39, 0)
    const leg = joint(body, 'Leg_' + suffix, side * width * 0.42, -height * 0.68, 0)
    const foot = joint(leg, 'Foot_' + suffix, 0, -ground + height * 0.68, 0)
    limbs.push({ side, wing, wrist, leg, foot })
    const footColor = gull ? 0xd28049 : small ? 0x74503a : 0x202126
    const origin = [side * width * 0.42, -ground, 0]
    shaft(leg, footColor, [origin[0], -height * 0.68, 0], origin, width * 0.084, width * 0.052)
    for (const toe of [-1, 0, 1]) {
      const end = [origin[0] + toe * width * 0.28, -ground, width * (0.77 - 0.18 * Math.abs(toe))]
      shaft(foot, footColor, origin, end, width * 0.056, width * 0.017)
    }
    if (gull)
      panel(foot, footColor, [
        origin,
        [origin[0] + width * 0.28, -ground, width * 0.59],
        [origin[0], -ground, width * 0.77],
        [origin[0] - width * 0.28, -ground, width * 0.59],
      ])
    else shaft(foot, footColor, origin, [origin[0], -ground, -width * 0.4], width * 0.05, width * 0.01)
    const outline = gull
      ? [
          [0.025, 0.095],
          [0.2, 0.075],
          [0.35, 0.015],
          [0.5, -0.09],
          [0.43, -0.115],
          [0.33, -0.075],
          [0.17, -0.045],
          [0.025, -0.085],
        ]
      : small
        ? [
            [0.05, 0.12],
            [0.24, 0.08],
            [0.5, -0.04],
            [0.43, -0.13],
            [0.22, -0.12],
            [0.05, -0.14],
          ]
        : [
            [0.06, 0.14],
            [0.26 * span, 0.1],
            [0.62 * span, -0.02],
            [0.98 * span, -0.1],
            [0.8 * span, -0.2],
            [0.5 * span, -0.2],
            [0.24 * span, -0.2],
            [0.06, -0.2],
          ]
    const paint = (x) =>
      Math.abs(x) > 0.7 * span ? K.tip : K.patch && Math.abs(x) < 0.41 * span ? K.patch : K.wingC
    const surface = (a, z) => [side * a, y + height * 0.23 * (1 - a / span), z]
    // Split on the wrist line, including the intersection on each edge.
    for (const outer of [false, true]) {
      const section = []
      for (let i = 0; i < outline.length; i++) {
        const [a, z] = outline[i],
          [b, q] = outline[(i + 1) % outline.length],
          cut = span * 0.61
        if (a >= cut === outer) section.push(surface(a, z))
        if (a >= cut !== b >= cut) section.push(surface(cut, z + ((q - z) * (cut - a)) / (b - a)))
      }
      panel(outer ? wrist : wing, paint, section)
    }
    if (!light) {
      oval(
        body,
        K.patch ?? K.wingC,
        [side * width * 0.83, height * 0.17, -length * 0.24],
        [width * 0.31, height * 0.57, length * 0.78],
      )
      for (let i = 0; i < 10; i++) {
        const t = i / 9,
          a = span * (0.98 - 0.33 * t),
          z = gull ? -0.095 - 0.015 * Math.sin(t * Math.PI) : small ? -0.065 - 0.095 * t : -0.115 - 0.13 * t
        const base = span * (0.75 - 0.1 * t),
          w = span * 0.035
        panel(wrist, i % 3 ? K.tip : K.wingC, [
          [side * (base - w), y, 0],
          [side * (base + w), y, 0],
          [side * (a + w * 0.63), y - 0.003, z + 0.013],
          [side * a, y - 0.006, z],
          [side * (a - w), y - 0.004, z + 0.008],
        ])
      }
    }
  }
  const mesh = new T.SkinnedMesh(
    mergeGeometries(parts),
    new T.MeshStandardMaterial({ vertexColors: true, side: T.DoubleSide, roughness: 0.83 }),
  )
  mesh.name = 'Plumage'
  root.add(mesh)
  root.updateMatrixWorld(true)
  mesh.bind(new T.Skeleton(bones))
  body.rotation.x = action.pitch ?? 0
  head.rotation.x = -body.rotation.x * 0.8
  tail.scale.x = action.fan ?? 1
  for (const { side, wing, wrist, leg, foot } of limbs) {
    if (action.fold) {
      wing.rotation.set(0, side * 1.48, side * 1.58, 'ZYX')
      wing.position.y = height * 0.1 * size
      wing.scale.set(0.73, 1, 0.42)
    } else {
      wing.rotation.z = side * action.roll
      wrist.rotation.z = side * action.wrist
    }
    leg.rotation.x = (action.tuck ?? action.step ?? 0) * (pose === 'walk' ? side : 1) - body.rotation.x
    foot.rotation.x = action.tuck ? 1.59 : -leg.rotation.x - body.rotation.x
  }
  root.updateMatrixWorld(true)
  mesh.computeBoundingSphere()
  mesh.computeBoundingBox()
  root.position.y = -new T.Box3().setFromObject(root, true).min.y
  root.updateMatrixWorld(true)
  return { root, mesh, bones }
}
