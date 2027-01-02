// Centimetres in the sculpt, metres in Three.js. Facing +Z as in Lunden.
// One connected hide for the head, neck, trunk and all four legs.
import * as T from 'three'
import { ball, cone, loft, skinSteps } from './implicit.js'
import { edgesOf } from './four-legs-skin.js'
import { bump, clamp, ease, hairMaps, random } from './fur.js'
import { drain } from './steps.js'

const coats = { bay: [0x824528, 0x241914], grey: [0xd4d0c8, 0x676567], chestnut: [0xa4522d, 0xc98b54] }
const heights = { small: 1.12, medium: 1.32, large: 1.46 }
const builds = {
  gotland: { height: 1.32, width: 1, leg: 1, length: 1, reach: 1, face: 1 },
  shetland: { height: 1.02, width: 1.16, leg: 0.86, length: 1.08, reach: 0.89, face: 1.04 },
  riding: { height: 1.44, width: 0.89, leg: 1.08, length: 0.99, reach: 1.1, face: 0.97 },
  foal: { height: 0.96, width: 0.78, leg: 1.26, length: 0.86, reach: 0.94, face: 1.08 },
}
const V = (x, y, z) => new T.Vector3(x, y, z)
const tau = 2 * Math.PI
const labels = ['Front_L', 'Back_R', 'Front_R', 'Back_L']
const side = (label) => (label.endsWith('L') ? 1 : -1)
const front = (label) => label.startsWith('Front')
const legs = (label) =>
  front(label)
    ? [
        [13, 87, 43],
        [14, 44, 49],
        [14, 7, 48],
      ]
    : [
        [15, 95, -46],
        [15, 48, -63],
        [15, 7, -59],
      ]

// A common transform for the landmarks, hide, hair and bone pivots.
// Vary the length of the cannon and depth of the barrel independently.
function proportions(b) {
  return (x, y, z) => {
    const neck = ease(z, 41, 88) * ease(y, 95, 140),
      head = ease(z, 76, 96)
    const rise = (b.leg - 1) * Math.min(y, 60) * ease(y, 132, 60)
    const along = Math.min(z, 42) * b.length + Math.max(0, z - 42)
    return V(
      x * (b.width + (b.face - b.width) * head),
      y + rise + neck * (b.reach - 1) * 32 + head * (b.face - 1) * (y - 164),
      along + neck * (b.reach - 1) * 54 + head * (b.face - 1) * (z - 96),
    )
  }
}

function hide(light, winter) {
  const parts = []
  const add = (d, k, cell = 4) => parts.push({ d, k, cell: light ? cell * 2 : cell })
  const muscle = (a, b, r, s, k, cell, flat = 1) => add(cone(a, b, r, s, { flat: [[1, 0, 0], flat] }), k, cell)
  // From the dock to the breastbone, [z, spine, underline, half width].
  add(
    loft(
      [
        [-73, 113, 99, 8],
        [-68, 122, 85, 17],
        [-55, 129, 80, 23],
        [-39, 130, 77, 23],
        [-24, 127, 72, 22],
        [-7, 125, 68, 24],
        [11, 126, 67, 25],
        [30, 130, 68, 23],
        [40, 132, 70, 21],
        [52, 126, 76, 19],
        [63, 107, 86, 13],
        [66, 101, 94, 6],
      ],
      { soft: 3, egg: -0.09 },
    ),
    4,
  )
  // Shoulder blade, triceps, rounded quarters, stifle and gaskin.
  muscle([12, 119, 30], [14, 97, 54], 8, 11, 8, 4, 0.87)
  muscle([15, 101, 44], [13, 78, 39], 11, 8, 6, 4, 0.85)
  add(ball([13, 100, -53], [14, 25, 20]), 6)
  muscle([14, 94, -53], [14, 75, -37], 16, 10, 7, 4, 0.74)
  muscle([15, 87, -57], [15, 72, -47], 12, 10, 6, 4, 0.82)
  muscle([15, 75, -43], [15, 48, -63], 10, 4.9, 4, 2, 0.75)
  muscle([13, 83, 44], [14, 44, 49], 8.5, 3.8, 5, 2, 0.8)
  for (const fore of [true, false]) {
    const x = fore ? 14 : 15,
      z = fore ? 49 : -63,
      y = fore ? 44 : 48
    const ankle = [x, 16, fore ? 44 : -63]
    add(ball([x, y, z], [4.1, 6.1, 5.1]), 2, 2)
    muscle([x, y, z], ankle, 3.5, 3.1, 2, 2, 0.88)
    muscle([x, y, z - 3], [x, 17, ankle[2] - 2.7], 1.9, 1.65, 1.4, 2)
    add(ball(ankle, [4.1, 4.7, 4.5]), 1.7, 2)
    muscle(ankle, [x, 7, ankle[2] + 5], 3.5, 4.1, 2, 2)
  }
  // Crest, throat and cheek. The bridge narrows before widening at the lips.
  muscle([0, 107, 48], [0, 155, 90], 23, 12, 9, 4, 0.69)
  muscle([0, 125, 47], [0, 161, 88], 11, 7, 6, 4, 0.72)
  add(ball([0, 156, 97], [10, 13, 12]), 4, 2)
  add(ball([4, 150, 99], [6.9, 11.2, 9.3]), 3, 2)
  muscle([0, 158, 103], [0, 130, 124], 8.8, 6.1, 3, 2, 0.89)
  muscle([0, 146, 101], [0, 122, 119], 7, 4.8, 3, 2, 0.78)
  add(ball([0, 126, 124], [7.6, 7.9, 8]), 2.6, 2)
  add(ball([8.1, 157, 104], [2.4, 3.8, 4.6]), 2, 2)
  const skin = drain(skinSteps(parts, { centre: [0, 90, 25], size: 320, levels: 7, relax: 3 }))
  if (winter)
    for (let i = 0; i < skin.position.length; i++) {
      const j = i - (i % 3)
      skin.position[i] +=
        skin.normal[i] * 1.3 * ease(skin.position[j + 1], 29, 72) * ease(skin.position[j + 2], 102, 80)
    }
  return skin
}

function rig(point) {
  const bones = [],
    ids = {}
  function joint(name, parent, p) {
    const bone = new T.Bone()
    bone.name = 'Joint_' + name
    bone.userData.rest = point(...p).multiplyScalar(0.01)
    bone.position.copy(bone.userData.rest)
    if (parent) {
      bone.position.sub(parent.userData.rest)
      parent.add(bone)
    }
    ids[name] = bones.length
    bones.push(bone)
    return bone
  }
  const root = joint('Root', null, [0, 0, 0]),
    body = joint('Body', root, [0, 105, -5])
  const neck = joint('Neck', body, [0, 109, 42]),
    head = joint('Head', neck, [0, 164, 96])
  joint('Snout', head, [0, 126, 124])
  for (const sign of [1, -1]) joint(sign > 0 ? 'Ear_L' : 'Ear_R', head, [sign * 5, 165, 94])
  const tail = joint('Tail_Base', body, [0, 119, -69])
  joint('Tail_Tip', joint('Tail_Mid', tail, [0, 82, -84]), [0, 48, -86])
  for (const label of ['Front_L', 'Front_R', 'Back_L', 'Back_R']) {
    let parent = body
    for (const [k, p] of legs(label).entries()) {
      p[0] *= side(label)
      parent = joint(['Leg_', 'Knee_', 'Hoof_'][k] + label, parent, p)
    }
  }
  return { bones, ids, root, body }
}

function surface() {
  const xyz = [],
    rgb = [],
    index = [],
    joints = [],
    weights = [],
    uv = []
  function add(p, colour, mix, u = 0, v = 0) {
    const i = xyz.length / 3
    xyz.push(0.01 * p.x, 0.01 * p.y, 0.01 * p.z)
    rgb.push(clamp(colour.r), clamp(colour.g), clamp(colour.b))
    uv.push(u, v)
    for (let k = 0; k < 4; k++) {
      joints.push(mix[k]?.[1] ? mix[k][0] : 0)
      weights.push(mix[k]?.[1] ?? 0)
    }
    return i
  }
  function geometry() {
    const g = new T.BufferGeometry()
    for (const [name, data, size] of [
      ['position', xyz, 3],
      ['color', rgb, 3],
      ['uv', uv, 2],
      ['skinWeight', weights, 4],
    ])
      g.setAttribute(name, new T.Float32BufferAttribute(data, size))
    g.setAttribute('skinIndex', new T.Uint16BufferAttribute(joints, 4))
    g.setIndex(index)
    g.computeVertexNormals()
    return g
  }
  return { add, index, geometry }
}

function blend(ids, a, b, t) {
  return t > 0.5
    ? [
        [ids[b], t],
        [ids[a], 1 - t],
      ]
    : [
        [ids[a], 1 - t],
        [ids[b], t],
      ]
}
function bind(ids, x, y, z) {
  if (z > 78 && y > 114) return blend(ids, 'Neck', 'Head', ease(z - 0.23 * (y - 150), 78, 96))
  if (y > 103 && z > 22) return blend(ids, 'Body', 'Neck', ease(y + 0.64 * (z - 42), 110, 141))
  const fore = z > 0,
    label = (fore ? 'Front_' : 'Back_') + (x > 0 ? 'L' : 'R')
  const hip = 'Leg_' + label,
    knee = 'Knee_' + label
  if (y > 60) {
    const leg = ease(Math.abs(z), 23, 42) * ease(y, fore ? 98 : 108, fore ? 68 : 64) * ease(Math.abs(x), 2, 11)
    return blend(ids, 'Body', hip, leg)
  }
  if (y > 26) return blend(ids, knee, hip, ease(y, fore ? 36 : 39, fore ? 53 : 57))
  return blend(ids, 'Hoof_' + label, knee, ease(y, 10, 23))
}

function coatGeometry(point, ids, coat, light, winter) {
  const { position, index } = hide(light, winter),
    out = surface()
  const [base, dark] = coats[coat].map((c) => new T.Color(c)),
    pale = new T.Color(0xf3ece2)
  // Smooth the joint influences over the same neighbours on either side of the hide.
  const rows = [],
    stride = Object.keys(ids).length
  for (let i = 0; i < position.length; i += 3) {
    const row = new Float32Array(stride)
    for (const [joint, w] of bind(ids, ...position.slice(i, i + 3))) row[joint] = w
    rows.push(row)
  }
  const edges = edgesOf(index)
  for (let pass = 0; pass < 2; pass++) {
    const next = rows.map((r) => r.map((v) => v * 6))
    for (let i = 0; i < edges.length; i += 2) {
      const row = next[edges[i]],
        neighbour = rows[edges[i + 1]]
      for (let k = 0; k < stride; k++) row[k] += neighbour[k]
    }
    next.forEach((r, i) => {
      const sum = r.reduce((a, b) => a + b)
      rows[i] = r.map((v) => v / sum)
    })
  }
  for (const [i, row] of rows.entries()) {
    const [x, y, z] = position.slice(3 * i, 3 * i + 3)
    const mix = Array.from(row, (w, j) => [j, w])
      .sort((a, b) => b[1] - a[1])
      .slice(0, 4)
    const sum = mix.reduce((t, [, w]) => t + w, 0)
    for (const entry of mix) entry[1] /= sum
    const dye = base.clone()
    const shade = 0.72 + 0.35 * ease(y, 60, 125) + 0.065 * Math.sin(0.28 * z + 0.09 * y)
    dye.lerp(dark, ease(y, 64 + 4 * Math.sin(x), 26) * (coat === 'chestnut' ? 0.22 : 0.91))
    dye.lerp(new T.Color(0x302525), ease(z - y * 0.5, 46, 66) * 0.9)
    dye.lerp(pale, bump(x, 3.8) * bump(y - 155, 5.6) * ease(z, 106, 112))
    if (coat === 'grey')
      dye.multiplyScalar(0.87 + 0.18 * Math.cos(y * 0.68 + Math.sin(z * 0.45)) * Math.cos(z * 0.75 + 0.4 * x))
    dye.multiplyScalar(shade)
    // The pastern narrows inside the coronet, under the first dark ring.
    const inset = ease(y, 14, 6),
      centre = z > 0 ? 47 : -60
    const p = point(
      x + (Math.sign(x) * (z > 0 ? 14 : 15) - x) * inset * 0.46,
      y + 2 * inset,
      z + (centre - z) * inset * 0.75,
    )
    const lean = ease(y, 52, 96) * ease(z, 84, 41)
    out.add(p, dye, mix, (p.z + 0.55 * p.x - 0.62 * lean * p.y) / 8, (p.y + 0.31 * p.x + lean * p.z) / 8)
  }
  out.index.push(...index)
  return out.geometry()
}

// Small surfaces share one indexed draw. Each ring has the same number
// of samples as the next. The caps close the walls above and below.
function details(point, ids, coat, light, build) {
  const out = surface(),
    next = random(183)
  const colour = (c) => new T.Color(c)
  const hair = colour(coats[coat][1]),
    skin = colour(coats[coat][0])
  const head = [[ids.Head, 1]],
    black = colour(0x171314)
  function rings(count, rows, at, close = false) {
    let prev
    for (let j = 0; j < rows; j++) {
      const row = Array.from({ length: count }, (_, i) => at(j, (tau * i) / count))
      if (prev)
        for (let i = 0; i < count; i++) {
          const k = (i + 1) % count
          out.index.push(prev[i], row[i], prev[k], row[i], row[k], prev[k])
        }
      if (close && (!j || j === rows - 1))
        for (let i = 1; i < count - 1; i++) out.index.push(row[0], row[j ? i + 1 : i], row[j ? i : i + 1])
      prev = row
    }
  }
  function oval(p, radii, dye, mix = head, n = light ? 6 : 12, tilt = 0) {
    const [x, y, z] = p,
      [rx, ry, rz] = radii,
      rows = light ? 4 : 7
    rings(
      n,
      rows,
      (j, a) => {
        const t = (j / (rows - 1) - 0.5) * 3.05,
          dz = Math.cos(t) * rz * Math.sin(a)
        return out.add(point(x + Math.cos(t) * rx * Math.cos(a), y + ry * Math.sin(t) + tilt * dz, z + dz), dye, mix)
      },
      true,
    )
  }
  function cord(points, radius, dye, mix = head, n = light ? 3 : 5) {
    const path = points.map((p) => point(...p))
    let across
    rings(
      n,
      path.length,
      (j, a) => {
        const tangent = path[Math.min(j + 1, path.length - 1)]
          .clone()
          .sub(path[Math.max(j - 1, 0)])
          .normalize()
        across ??= Math.abs(tangent.x) < 0.85 ? V(1, 0, 0) : V(0, 0, 1)
        const normal = tangent.clone().cross(across).normalize()
        across = normal.clone().cross(tangent).normalize()
        const r = Array.isArray(radius) ? radius[j] : radius
        const p = path[j]
          .clone()
          .addScaledVector(across, r * Math.cos(a))
          .addScaledVector(normal, -r * Math.sin(a))
        return out.add(p, dye, typeof mix === 'function' ? mix(j) : mix)
      },
      true,
    )
  }
  for (const label of labels) {
    const [x, , z] = legs(label)[2],
      sign = side(label),
      mix = [[ids['Hoof_' + label], 1]]
    const hoof = [
      [0, 5.6, 6.6, 2.4, 0x231e1a],
      [1, 5.7, 6.7, 2.3, 0x514539],
      [7, 4.7, 5.1, -0.2, 0x76604c],
      [8.2, 4.9, 5.1, -0.6, 0x312821],
      [10.5, 4.2, 4.2, -1.2, 0x27201b],
    ]
    rings(
      light ? 9 : 20,
      hoof.length,
      (j, a) => {
        const [y, rx, rz, dz, c] = hoof[j]
        return out.add(
          point(sign * x + rx * Math.cos(a), y, z + dz + rz * Math.sin(a)),
          colour(c).multiplyScalar(0.92 + 0.08 * Math.sin(7 * a)),
          mix,
        )
      },
      true,
    )
  }
  for (const sign of [-1, 1]) {
    const ear = [[ids[sign > 0 ? 'Ear_L' : 'Ear_R'], 1]]
    const earRows = [
      [164, 5, 94, 3.1, 2.5],
      [169, 6, 94, 3.4, 2.4],
      [174, 7, 95, 2.7, 1.8],
      [178, 7.8, 96, 0.4, 0.4],
    ]
    rings(
      light ? 8 : 16,
      earRows.length,
      (j, a) => {
        const [y, x, z, w, d] = earRows[j],
          facing = Math.sin(a)
        const cup = Math.max(0, facing) ** 3
        return out.add(
          point(sign * x + w * Math.cos(a), y, z + d * facing - 2.1 * cup),
          skin.clone().lerp(black, 0.87 * cup + 0.12),
          ear,
        )
      },
      true,
    )
    const at = (x, y, z) => [sign * x, y, z]
    oval(at(10.1, 155.3, 105.5), [1.53, 1.94, 2.48], colour(0x301c13))
    oval(at(11.4, 155.4, 105.7), [0.37, 0.78, 1.53], colour(0x080a0b))
    oval(at(11.72, 155.98, 106.24), [0.16, 0.22, 0.33], colour(0xe4e9ef), head, 6)
    for (const up of [-1, 1]) {
      const lid = Array.from({ length: 7 }, (_, i) => {
        const a = (i * Math.PI) / 6
        return at(
          9.5 + 1.67 * Math.sin(a),
          155.3 + up * 1.6 * Math.sin(a) + 0.32 * Math.cos(a),
          105.4 - 2.7 * Math.cos(a),
        )
      })
      cord(lid, up > 0 ? 0.49 : 0.32, black)
      if (!light && up > 0)
        for (const [x, y, z] of lid.slice(1, -1))
          cord(
            [
              [x, y, z],
              [x + sign * 0.94, y + 0.24, z + 0.32],
            ],
            [0.095, 0.02],
            black,
            head,
            3,
          )
    }
    // The soft wing of each nostril rides the snout joint.
    const nose = [[ids.Snout, 1]]
    oval(at(5.65, 128, 128.1), [1.4, 2.6, 1.9], colour(0x44332f), nose, light ? 7 : 12, 0.52)
    oval(at(6.48, 128.2, 128.85), [1.14, 1.96, 1.32], black, nose, light ? 7 : 12, 0.52)
    cord(
      [at(5, 124, 117), at(6.8, 122.4, 122), at(6.6, 122.1, 126), at(4.4, 122, 129.5), at(0, 122.2, 131.4)],
      [0.08, 0.32, 0.4, 0.39, 0.33],
      black,
    )
    if (!light)
      for (let i = 0; i < 10; i++) {
        const z = 120 + next() * 9,
          y = 121 + next() * 3
        cord([at(5, y, z), at(8 + next() * 2, y - 2, z + 1)], [0.065, 0.017], hair, head, 3)
      }
  }
  // Overlapping tapered locks. A foal's short crest stands upright.
  const young = build === 'foal',
    shaggy = build === 'shetland'
  const locks = light ? 19 : 65
  for (let i = 0; i < locks; i++) {
    const t = i / (locks - 1),
      z = 37 + 53 * t,
      y = 130 + 38 * t + 2 * Math.sin(Math.PI * t)
    const sign = i % 5 ? 1 : -1,
      w = light ? 2.7 : 1.65
    const l = (shaggy ? 35 : 25) * (next() * 0.48 + 0.66)
    const path = young
      ? [
          [0, y - 4, z],
          [0, y + 1, z],
          [sign * 2, y + 5 + next() * 3, z - 3],
        ]
      : [
          [0, y - 10, z],
          [sign * 3, y + 1, z - 1],
          [sign * 9, y - 4, z - 3],
          [sign * 14, y - l * 0.66, z - 6],
          [sign * 17, y - l, z - 8 - next() * 5],
        ]
    const radii = young ? [w, w, 0.07] : [w, w, w, w * 0.69, 0.09]
    const mix = bind(ids, 0, y - 3, z)
    cord(path, radii, hair.clone().multiplyScalar(0.69 + next() * 0.73), mix, light ? 3 : 5)
  }
  for (let i = 0; i < (light ? 6 : 24); i++) {
    const x = (next() - 0.5) * 10,
      l = (shaggy ? 19 : 11) * next()
    cord(
      [
        [x, 164, 94],
        [x, 170, 98],
        [x + 1, 167, 105],
        [x + 3, 163 - l, 111 + l * 0.54],
      ],
      [1.4, 1.6, 1.4, 0.09],
      hair.clone().multiplyScalar(0.74 + 0.64 * next()),
      head,
      light ? 3 : 4,
    )
  }
  for (let i = 0; i < (light ? 10 : 42); i++) {
    const a = next() * tau,
      x = Math.cos(a),
      z = Math.sin(a),
      w = light ? 3.4 : 2
    const path = [
      [0, 118, -66],
      [3 * x, 114, -78 + z * 2],
      [5 * x, 94, -84 + z * 4],
      [6 * x, 69, -85 + z * 6],
      [7 * x, 44, -85 + z * 7],
      [10 * x, 14 + next() * 20, -86 + z * 9],
    ]
    if (young) for (const p of path) p[1] = 119 - (119 - p[1]) * 0.57
    cord(
      path,
      [w, w, w, w, w * 0.78, 0.14],
      hair.clone().multiplyScalar(0.68 + next() * 0.7),
      (j) =>
        j < 3 ? blend(ids, 'Tail_Base', 'Tail_Mid', ease(j, 0, 3)) : blend(ids, 'Tail_Mid', 'Tail_Tip', ease(j, 3, 5)),
      light ? 3 : 5,
    )
  }
  return out.geometry()
}

// The planted part of a stride travels backwards at constant speed. The
// host advances the group by stride metres per loop. Solve the two links
// to the hoof pivot and cancel their pitch at the flat sole.
function motion(pose, bones, ids, body, scale) {
  const trot = pose === 'trot',
    moving = trot || pose === 'walk'
  const duration = trot ? 0.76 : moving ? 1.2 : 2.5
  const stride = trot ? 1.18 : moving ? 0.84 : 0
  const times = Array.from({ length: 49 }, (_, i) => (duration * i) / 48)
  const tracks = [],
    joint = (name) => bones[ids[name]]
  function track(name, key, sample) {
    const b = joint(name),
      type = key === 'quaternion' ? T.QuaternionKeyframeTrack : T.VectorKeyframeTrack
    const values = times.flatMap((_, i) => sample((i % 48) / 48).toArray())
    b[key].fromArray(values)
    tracks.push(new type(b.name + '.' + key, times, values))
  }
  function swing(name, axis, angle) {
    const unit = V(0, 0, 0)
    unit[axis] = 1
    track(name, 'quaternion', (u) => new T.Quaternion().setFromAxisAngle(unit, angle(tau * u)))
  }
  for (const [i, name] of ['Tail_Base', 'Tail_Mid', 'Tail_Tip'].entries())
    swing(name, 'z', (t) => (0.11 + 0.04 * i) * Math.sin(t - i * 0.62))
  swing('Ear_L', 'x', (t) => 0.29 * Math.sin(t) ** 8)
  swing('Ear_R', 'z', (t) => 0.21 * Math.cos(t + 0.3) ** 6)
  track('Snout', 'scale', (u) => V(1 + 0.045 * Math.sin(tau * u), 1, 1))
  if (pose === 'graze') {
    // Solve at the muzzle of this particular mesh, with the nose angled down.
    const { position, skinIndex } = body.geometry.attributes
    const anchor = joint('Neck').userData.rest,
      poll = joint('Head').userData.rest
    const pitch = 0.52
    let low = Infinity
    for (let i = 0; i < position.count; i++)
      if (skinIndex.getX(i) === ids.Head)
        low = Math.min(
          low,
          (position.getY(i) - poll.y) * Math.cos(pitch) - (position.getZ(i) - poll.z) * Math.sin(pitch),
        )
    const dy = poll.y - anchor.y,
      dz = poll.z - anchor.z
    const angle = Math.atan2(dy, dz) + Math.asin(clamp((anchor.y + low - 0.01) / Math.hypot(dy, dz), -1, 1))
    swing('Neck', 'x', (t) => angle + 0.009 * Math.sin(t))
    swing('Head', 'x', (t) => pitch - angle - 0.009 * Math.sin(t))
  } else if (pose === 'look') {
    swing('Neck', 'x', () => -0.035)
    swing('Head', 'y', (t) => 0.23 * Math.sin(t))
  } else {
    swing('Neck', 'x', (t) => (moving ? 0.055 * Math.sin(2 * t) : 0.22 + 0.02 * Math.sin(t)))
    swing('Head', 'x', (t) => (moving ? -0.03 * Math.sin(2 * t - 0.2) : -0.14))
  }
  for (const [i, label] of labels.entries()) {
    if (!moving && !(pose === 'rest' && label === 'Back_R')) continue
    const upper = 'Leg_' + label,
      knee = 'Knee_' + label,
      foot = 'Hoof_' + label
    const start = joint(upper).position.clone(),
      a = joint(knee).position,
      b = joint(foot).position
    const length = (v) => Math.hypot(v.y, v.z),
      axis = (v) => Math.atan2(-v.z, -v.y)
    const l = length(a),
      m = length(b),
      height = -a.y - b.y,
      sign = front(label) ? -1 : 1
    const stance = trot ? 0.5 : 0.625,
      shift = trot ? 0.75 + Math.floor(i / 2) / 2 : 0.8125 + i / 4
    const frames = times.map((_, k) => {
      const t = (k / 48 + shift) % 1,
        s = Math.max(0, (t - stance) / (1 - stance))
      const travel = moving ? stride * (stance / 2 - t + s * s * (3 - 2 * s)) : 0.105
      const lift = moving ? (trot ? 0.135 : 0.089) * Math.sin(Math.PI * s) ** 2 : 0.048
      const z = a.z + b.z + travel
      const drop = Math.max(0, height - lift - Math.sqrt((l + m - 0.002) ** 2 - z * z))
      const h = height - lift - drop,
        d = Math.hypot(z, h)
      const flex = Math.acos(clamp((d * d - l * l - m * m) / (2 * l * m), -1, 1)) * -sign
      const leg = Math.atan2(-z, h) - Math.atan2(m * Math.sin(flex), l + m * Math.cos(flex)) - axis(a)
      const bend = flex + axis(a) - axis(b)
      return { leg, bend, drop }
    })
    track(upper, 'position', (u) => start.clone().sub(V(0, frames[Math.round(u * 48)].drop, 0)))
    for (const name of [upper, knee, foot])
      swing(name, 'x', (t) => {
        const { leg, bend } = frames[Math.round((t / tau) * 48)]
        return name === upper ? leg : name === knee ? bend : -leg - bend
      })
  }
  return { clip: new T.AnimationClip(pose, duration, tracks), stride: stride * scale }
}

// Lay a double cloth over the fitted sections of the back. A bound end
// closes each cut and a pair of crossed surcingles follows each side.
function rugGeometry(point, light, winter) {
  const out = surface(),
    ink = new T.Color(0.11, 0.12, 0.14),
    cotton = new T.Color(0.91, 0.91, 0.91)
  const sections = light ? 12 : 26,
    half = light ? 7 : 13
  const trim = (a, b, c, d) => out.index.push(a, b, c, a, c, d)
  const rows = []
  const shape = (s, t, inside = 0) => {
    const z = -69 + 115 * s,
      a = Math.abs(t),
      side = Math.sign(t)
    const top = 129 + 4 * bump(z + 48, 21) - 4 * bump(z + 71, 9) + 10 * bump(z - 41, 19)
    const angle = (Math.min(1, a / 0.65) * Math.PI) / 2
    const width = 26.5 + 6 * bump(z + 54, 20) + 2.4 * bump(z - 40, 13) + (winter ? 1.5 : 0)
    const folds = a * (1.1 * Math.sin(32 * s + 3 * a) + 0.52 * Math.cos(55 * s - 2 * a))
    const y =
      top +
      (winter ? 1.6 : 0) -
      26 * (1 - Math.cos(angle)) -
      39 * ease(a, 0.6, 1) +
      a * a * (5 * Math.cos(tau * s) + 2 * Math.sin(12 * s)) -
      inside * Math.cos(angle)
    return point(side * (width + folds - inside) * Math.sin(angle), y, z + 18 * a * a * s ** 5)
  }
  for (let j = 0; j <= sections; j++) {
    const row = []
    for (let i = -half; i <= half; i++) {
      const t = i / half,
        s = j / sections,
        edge = Math.abs(i) === half || !j || j === sections
      row.push([0, 0.85].map((inset) => out.add(shape(s, t, inset), edge ? ink : cotton, [])))
      const k = i + half
      if (j && k) {
        const [a, b] = [rows[j - 1][k - 1], rows[j - 1][k]],
          [c, d] = [row[k], row[k - 1]]
        trim(a[0], b[0], c[0], d[0])
        trim(a[1], d[1], c[1], b[1])
      }
      if ((!j || j === sections) && k) trim(...row[k - 1], row[k][1], row[k][0])
      if (j && Math.abs(i) === half) trim(...rows[j - 1][k], row[k][1], row[k][0])
    }
    rows.push(row)
  }
  for (const sign of [-1, 1])
    for (const dir of [-1, 1]) {
      let last
      for (let i = 0; i <= 12; i++) {
        const u = i / 12,
          row = [-1, 1].map((side) => {
            const p = shape(0.52 + dir * (u - 0.5) * 0.51 + side * 0.019, sign * (0.54 + 0.46 * u))
            p.x += sign * (dir > 0 ? 1.18 : 0.82)
            return out.add(p, i === 4 ? cotton : ink, [])
          })
        if (last) trim(...last, row[1], row[0])
        last = row
      }
    }
  for (const t of [0.72, 0.85]) {
    let last
    for (let j = 0; j <= 16; j++) {
      const a = (Math.PI * j) / 16
      const row = [-1, 1].map((side) => {
        const p = shape(1, t + side * 0.016)
        p.z += Math.sin(a) * 14
        p.x *= Math.cos(a) * 1.01
        return out.add(p, j === 7 || j === 9 ? cotton : ink, [])
      })
      if (last) trim(...last, row[1], row[0])
      last = row
    }
  }
  const g = out.geometry()
  for (const name of ['skinWeight', 'skinIndex', 'uv']) g.deleteAttribute(name)
  return g
}

export function pony({
  coat = 'bay',
  size = 'medium',
  pose = 'look',
  blanket = 'none',
  detail = 'full',
  build = 'gotland',
  season = 'summer',
} = {}) {
  if (
    !Object.hasOwn(coats, coat) ||
    !Object.hasOwn(heights, size) ||
    !Object.hasOwn(builds, build) ||
    !['none', 'blue', 'wine'].includes(blanket) ||
    !['summer', 'winter'].includes(season) ||
    !['full', 'light'].includes(detail) ||
    !['look', 'graze', 'walk', 'trot', 'rest'].includes(pose)
  )
    throw RangeError('Unknown pony option')
  const b = builds[build],
    point = proportions(b),
    light = detail === 'light',
    winter = season === 'winter'
  const { bones, ids, root: base, body: trunk } = rig(point)
  const root = new T.Group()
  const material = new T.MeshStandardMaterial({
    vertexColors: true,
    roughness: winter ? 0.84 : 0.64,
    ...(light ? {} : { ...hairMaps(), normalScale: new T.Vector2(0.29, 0.29) }),
  })
  const body = new T.SkinnedMesh(coatGeometry(point, ids, coat, light, winter), material)
  body.name = 'PonyMesh'
  if (!light) body.geometry.computeTangents()
  const trim = new T.SkinnedMesh(
    details(point, ids, coat, light, build),
    new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.43 }),
  )
  trim.name = 'PonyDetails'
  root.add(body, trim, base)
  root.updateMatrixWorld(true)
  const skeleton = new T.Skeleton(bones)
  for (const mesh of [body, trim]) mesh.bind(skeleton)
  if (blanket !== 'none') {
    const rug = new T.Mesh(
      rugGeometry(point, light, winter),
      new T.MeshStandardMaterial({
        color: blanket === 'blue' ? 0x315b75 : 0x843e50,
        vertexColors: true,
        roughness: 0.94,
        side: T.DoubleSide,
      }),
    )
    rug.name = 'WinterBlanket'
    rug.position.copy(trunk.position).negate()
    trunk.add(rug)
  }
  root.scale.setScalar((heights[size] / 1.32) * (b.height / 1.32))
  const { clip, stride } = motion(pose, bones, ids, body, root.scale.x)
  root.animations = [clip]
  root.userData.stride = stride
  root.updateMatrixWorld(true)
  return { root, body, skeleton, stride }
}
