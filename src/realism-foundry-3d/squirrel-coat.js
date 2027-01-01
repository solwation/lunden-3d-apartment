import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
const QT = new THREE.Quaternion(),
  UP = new THREE.Vector3(0, 1, 0)
const SS = {
  bellyBlend: [-0.45, 0.25],
  radial: { near: 16, far: 12 },

  body: [
    [-0.12, 0.07, 0.015, 0.028],
    [-0.085, 0.075, 0.044, 0.049],
    [-0.04, 0.085, 0.043, 0.048],
    [0.025, 0.094, 0.036, 0.043],
    [0.065, 0.105, 0.028, 0.035],
    [0.085, 0.12, 0.019, 0.023],
  ],
  head: [
    [0.058, 0.122, 0.012, 0.02],
    [0.082, 0.128, 0.032, 0.031],
    [0.105, 0.125, 0.032, 0.029],
    [0.126, 0.12, 0.021, 0.017],
    [0.142, 0.118, 0.011, 0.009],
    [0.148, 0.12, 0.006, 0.005],
  ],
  eyes: {
    scale: [0.0058, 0.0063, 0.0049],
    at: [0.024, 0.134, 0.116],
    glint: [0.001, 0.001, 0.0008],
    glintAt: [0.0275, 0.1365, 0.119],
  },
  tail: {
    rows: { near: 38, far: 18 },
    radial: { near: 24, far: 12 },
    profile: [
      [0, 0.013, 0.012],
      [0.15, 0.027, 0.024],
      [0.35, 0.048, 0.038],
      [0.58, 0.058, 0.041],
      [0.78, 0.056, 0.039],
      [0.94, 0.03, 0.026],
      [1, 0.002, 0.002],
    ],
    flow: [
      [9, 4, 0.65],
      [5, 62, 0.35],
    ],
    ridge: 0.065,
    frost: 0.06,
    tipStart: 0.72,
    tipEnd: 0.9,
    fringe: 0.16,
    locks: 41,
  },
}
const blob = (rx, ry, rz, x, y, z, hex, belly = null, seg = [9, 7], fur = 0, rnd = Math.random) => {
  const g = new THREE.SphereGeometry(1, seg[0], seg[1])
  g.deleteAttribute('uv')
  const nrm = g.attributes.normal,
    a = new THREE.Color(hex),
    b = belly === null ? a : new THREE.Color(belly),
    col = new Float32Array(nrm.count * 3),
    m = new THREE.Color()
  for (let i = 0; i < nrm.count; i++) {
    m.copy(b).lerp(a, THREE.MathUtils.smoothstep(nrm.getY(i), -0.45, 0.25))
    if (fur) m.multiplyScalar(1 + (rnd() - 0.5) * 2 * fur)
    m.toArray(col, i * 3)
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3))
  g.scale(rx, ry, rz)
  g.translate(x, y, z)
  return g
}
const seeded = (seed) => () => (seed = (seed * 16807) % 2147483647) / 2147483647
const shade = (hex, k) => new THREE.Color(hex).multiplyScalar(k).getHex()
function tuft(at, dir, len, r, root, tip, segs) {
  const g = new THREE.ConeGeometry(r, len, segs, 1, true)
  g.deleteAttribute('uv')
  const pos = g.attributes.position,
    col = new Float32Array(pos.count * 3),
    c0 = new THREE.Color(root),
    c1 = new THREE.Color(tip),
    m = new THREE.Color()
  for (let i = 0; i < pos.count; i++)
    m.copy(c0)
      .lerp(c1, pos.getY(i) / len + 0.5)
      .toArray(col, i * 3)
  g.setAttribute('color', new THREE.BufferAttribute(col, 3))
  g.translate(0, len / 2, 0)
  g.applyQuaternion(QT.setFromUnitVectors(UP, dir.clone().normalize()))
  g.translate(at.x, at.y, at.z)
  return g
}

export const TAIL = {
  rest: [
    [0.075, -0.1],
    [0.14, -0.15],
    [0.2, -0.18],
    [0.26, -0.175],
    [0.31, -0.135],
    [0.34, -0.075],
    [0.35, -0.015],
  ],
}

function surfaceLoft(rows, radial, spec, rnd, fur) {
  const positions = [],
    colors = [],
    indices = [],
    coat = new THREE.Color(spec.color),
    belly = new THREE.Color(spec.belly),
    color = new THREE.Color()
  for (const [z, y, w, h] of rows)
    for (let j = 0; j < radial; j++) {
      const a = (j * Math.PI * 2) / radial,
        ny = Math.cos(a)
      positions.push(Math.sin(a) * w * spec.width, y + ny * h, z)
      color.copy(belly).lerp(coat, THREE.MathUtils.smoothstep(ny, ...SS.bellyBlend))
      if (fur) color.multiplyScalar(1 + (rnd() - 0.5) * 2 * fur)
      color.toArray(colors, colors.length)
    }
  for (let i = 0; i < rows.length - 1; i++)
    for (let j = 0; j < radial; j++) {
      const a = i * radial + j,
        b = i * radial + ((j + 1) % radial),
        c = a + radial,
        d = b + radial
      indices.push(a, c, b, b, c, d)
    }
  for (const [i, end] of [
    [0, false],
    [rows.length - 1, true],
  ]) {
    const [z, y] = rows[i],
      centre = positions.length / 3
    positions.push(0, y, z)
    coat.toArray(colors, colors.length)
    for (let j = 0; j < radial; j++) {
      const a = i * radial + j,
        b = i * radial + ((j + 1) % radial)
      indices.push(...(end ? [centre, b, a] : [centre, a, b]))
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  g.setIndex(indices)
  g.computeVertexNormals()
  return g
}

const fringeHash = (i, j) => {
  let h = Math.imul((i * 73856093) ^ (j * 19349663), 0x85ebca6b)
  h ^= h >>> 13
  h = Math.imul(h, 0xc2b2ae35)
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296
}
function tailSurface(curve, s, far) {
  const S = SS.tail,
    rows = far ? S.rows.far : S.rows.near,
    radial = far ? S.radial.far : S.radial.near,
    positions = [],
    colors = [],
    indices = [],
    side = new THREE.Vector3(1, 0, 0),
    color = new THREE.Color(),
    coat = new THREE.Color(s.tail),
    tip = s.tip ? new THREE.Color(s.tip) : null
  const radius = (u, column) => {
    let i = 1
    while (i < S.profile.length - 1 && S.profile[i][0] < u) i++
    const a = S.profile[i - 1],
      b = S.profile[i]
    return THREE.MathUtils.lerp(a[column], b[column], THREE.MathUtils.smoothstep(u, a[0], b[0]))
  }
  for (let i = 0; i <= rows; i++) {
    const u = i / rows,
      c = curve.getPointAt(u),
      t = curve.getTangentAt(u),
      normal = new THREE.Vector3().crossVectors(t, side).normalize()
    for (let j = 0; j < radial; j++) {
      const a = (j * Math.PI * 2) / radial,
        flow = S.flow.reduce((v, [around, along, gain]) => v + gain * Math.sin(a * around + u * along), 0),
        lock = S.fringe
          ? S.fringe *
            Math.sin(Math.PI * Math.min(1, u * 1.25)) *
            (fringeHash(i, j) ** 2 * 0.75 + 0.25 * (0.5 + 0.5 * Math.sin(u * S.locks + a * 3)))
          : 0,
        ridge = (1 + S.ridge * flow) * (1 + lock),
        p = c
          .clone()
          .addScaledVector(side, Math.cos(a) * radius(u, 1) * s.width * ridge)
          .addScaledVector(normal, Math.sin(a) * radius(u, 2) * ridge)
      positions.push(...p.toArray())
      color.copy(coat)
      if (tip) color.lerp(tip, THREE.MathUtils.smoothstep(u, S.tipStart, S.tipEnd))
      color.multiplyScalar(1 + S.frost * flow)
      color.toArray(colors, colors.length)
    }
  }
  for (let i = 0; i < rows; i++)
    for (let j = 0; j < radial; j++) {
      const a = i * radial + j,
        b = i * radial + ((j + 1) % radial),
        c = a + radial,
        d = b + radial
      indices.push(a, b, c, b, d, c)
    }
  for (const [i, end] of [
    [0, false],
    [rows, true],
  ]) {
    const c = curve.getPointAt(i / rows),
      centre = positions.length / 3
    positions.push(...c.toArray())
    color.toArray(colors, colors.length)
    for (let j = 0; j < radial; j++) {
      const a = i * radial + j,
        b = i * radial + ((j + 1) % radial)
      indices.push(...(end ? [centre, a, b] : [centre, b, a]))
    }
  }

  // Sweep guard hairs along the plume from its existing rings.
  const rnd = seeded(322)
  for (let i = 1; i < rows - 1; i++)
    for (let j = 0; j < radial; j++) {
      const u = i / rows,
        offset = (i * radial + j) * 3
      const p = new THREE.Vector3().fromArray(positions, offset)
      const out = p.clone().sub(curve.getPointAt(u)).normalize()
      const along = curve.getTangentAt(u),
        across = out.clone().cross(along)
      for (let k = 0; k < (far ? 1 : 3); k++) {
        const start = p
          .clone()
          .addScaledVector(out, -0.003)
          .addScaledVector(across, (rnd() - 0.5) * 0.012)
        const end = start
          .clone()
          .addScaledVector(along, 0.012 + rnd() * 0.021)
          .addScaledVector(out, 0.007 + rnd() * (s.winter ? 0.016 : 0.011))
        const index = positions.length / 3
        const width = far ? 0.005 : 0.0025
        const shade = color.fromArray(colors, offset).multiplyScalar(0.65 + rnd() * 0.55)
        for (const point of [
          start.clone().addScaledVector(across, -width),
          start.addScaledVector(across, width),
          end,
        ]) {
          positions.push(...point.toArray())
          if (point === end) shade.multiplyScalar(1.38)
          colors.push(...shade.toArray())
        }
        indices.push(index, index + 2, index + 1)
      }
    }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  g.setIndex(indices)
  g.computeVertexNormals()
  return g
}

function squirrelParts(s, far) {
  const rnd = seeded(1716 + (far ? 7 : 0)),
    w = s.width,
    small = far ? [6, 4] : [7, 5],
    fur = far ? 0 : 0.07,
    head = [],
    body = []
  const B = (rx, ry, rz, x, y, z, hex, belly = null, seg = small, list = body) =>
    list.push(blob(rx, ry, rz, x, y, z, hex, belly, seg, fur, rnd))
  const paw = shade(s.color, 0.72),
    dark = shade(s.color, 0.55)
  body.push(surfaceLoft(SS.body, far ? SS.radial.far : SS.radial.near, s, rnd, fur))
  const torsoCount = body.length
  head.push(surfaceLoft(SS.head, far ? SS.radial.far : SS.radial.near, s, rnd, fur))
  // Short, swept tufts follow the loft. Blend their normals into the coat.
  if (!far)
    for (const g of [body[0], head[0]]) {
      const { position, normal, color } = g.attributes
      const points = [],
        normals = [],
        colors = [],
        indices = []
      for (let i = 0; i < position.count - 2 - SS.radial.near; i++) {
        const n = new THREE.Vector3().fromBufferAttribute(normal, i)
        for (let j = 0; j < 7; j++) {
          const side = i % SS.radial.near === SS.radial.near - 1 ? i + 1 - SS.radial.near : i + 1
          const u = rnd(),
            v = rnd()
          const sample = (attr, idx) =>
            new THREE.Vector3()
              .fromBufferAttribute(attr, idx)
              .lerp(new THREE.Vector3().fromBufferAttribute(attr, idx + SS.radial.near), u)
          const mix = (attr) => sample(attr, i).lerp(sample(attr, side), v)
          const base = mix(position).addScaledVector(n, -0.0008)
          const across = new THREE.Vector3(n.y, -n.x, 0).multiplyScalar(0.0016)
          const tip = base.clone().addScaledVector(n, 0.002 + rnd() * 0.002)
          tip.z -= 0.003 + rnd() * 0.005
          const shade = mix(color).multiplyScalar(0.72 + rnd() * 0.5),
            k = points.length / 3
          for (const point of [base.clone().sub(across), base.add(across), tip]) {
            points.push(...point.toArray())
            normals.push(...n.toArray())
            colors.push(...shade.toArray())
          }
          indices.push(k, k + 1, k + 2)
        }
      }
      const locks = new THREE.BufferGeometry()
      for (const [key, data] of Object.entries({ position: points, normal: normals, color: colors }))
        locks.setAttribute(key, new THREE.Float32BufferAttribute(data, 3))
      locks.setIndex(indices)
      const parts = g === body[0] ? body : head
      parts[0] = mergeGeometries([g, locks])
    }
  B(0.006, 0.005, 0.005, 0, 0.122, 0.149, 0x2a1d18, null, small, head)
  for (const k of [1, -1]) {
    B(...SS.eyes.scale, k * SS.eyes.at[0] * w, SS.eyes.at[1], SS.eyes.at[2], 0x120e0c, null, small, head)
    B(
      ...SS.eyes.glint,
      k * SS.eyes.glintAt[0] * w,
      SS.eyes.glintAt[1],
      SS.eyes.glintAt[2],
      0xffffff,
      null,
      [5, 3],
      head,
    )
    const ear = new THREE.Vector3(k * 0.019 * w, 0.149, 0.084),
      up = new THREE.Vector3(k * 0.28, 1, -0.22).normalize()
    head.push(blob(0.01, 0.016, 0.006, ear.x, 0.158, 0.084, s.color, null, small, fur, rnd))
    head.push(blob(0.006, 0.011, 0.003, ear.x, 0.161, 0.088, 0xb97864, null, small, fur, rnd))
    if (!far)
      for (let i = 0; i < 4; i++) {
        const start = new THREE.Vector3(k * 0.009, 0.118 - i * 0.001, 0.141)
        head.push(
          tuft(
            start,
            new THREE.Vector3(k, 0.32 - 0.18 * i, 0.2 - i * 0.19),
            0.032 + i * 0.002,
            0.00035,
            0x624638,
            0xd7bda0,
            3,
          ),
        )
      }
    head.push(tuft(ear, up, 0.03, 0.011, s.color, s.color, far ? 5 : 7))
    const top = ear.clone().addScaledVector(up, 0.026)
    for (let i = 0; i < (far ? 1 : 4); i++)
      head.push(
        tuft(
          top,
          up.clone().add(new THREE.Vector3((rnd() - 0.5) * 0.7, 0.2, (rnd() - 0.5) * 0.7)),
          (s.winter ? 0.026 : 0.014) + rnd() * 0.008,
          far ? 0.004 : 0.0024,
          dark,
          shade(s.color, 0.42),
          3,
        ),
      )
  }

  for (const k of [1, -1]) {
    B(0.014, 0.029, 0.016, k * 0.026 * w, 0.062, 0.07, s.color, s.belly)
    B(0.011, 0.025, 0.012, k * 0.024 * w, 0.031, 0.083, s.color)
    const forearm = body.at(-1)
    forearm.translate(0, -0.031, -0.083).rotateX(-0.32).translate(0, 0.031, 0.083)
    B(0.009, 0.006, 0.013, k * 0.023 * w, 0.006, 0.092, paw)
    B(0.025 * w, 0.05, 0.04, k * 0.04 * w, 0.06, -0.06, s.color, s.belly)
    B(0.014, 0.011, 0.046, k * 0.036 * w, 0.011, -0.045, paw)
  }

  const curve = new THREE.CatmullRomCurve3(TAIL.rest.map(([y, z]) => new THREE.Vector3(0, y, z))),
    tail = [tailSurface(curve, s, far)]

  body.forEach((g, i) => {
    g.userData.joint =
      i < torsoCount
        ? 'Joint_Haunch'
        : 'Joint_' +
          ['Arm', 'Forearm', 'Paw', 'Thigh', 'Foot'][(i - torsoCount) % 5] +
          '_' +
          (i < torsoCount + 5 ? 'L' : 'R')
  })
  if (!far)
    for (const sign of [-1, 1])
      for (const hind of [false, true])
        for (const offset of [-1, 0, 1]) {
          const toe = blob(
            0.0027,
            0.003,
            0.008,
            sign * (hind ? 0.036 : 0.023) * w + offset * 0.005,
            0.004,
            (hind ? -0.002 : 0.103) - Math.abs(offset) * 0.002,
            dark,
            null,
            [5, 3],
            fur,
            rnd,
          )
          toe.userData.joint = 'Joint_' + (hind ? 'Foot' : 'Paw') + (sign === 1 ? '_L' : '_R')
          body.push(toe)
        }
  head.forEach((g) => {
    g.userData.joint = 'Joint_Head'
  })
  tail.forEach((g) => {
    g.userData.tail = true
  })
  return [...body, ...head, ...tail]
}
export const SQUIRREL_JOINTS = [
  'Root',
  'Haunch',
  'Spine',
  'Chest',
  'Head',
  'Snout',
  'Ear_L',
  'Ear_R',
  'Arm_L',
  'Forearm_L',
  'Paw_L',
  'Arm_R',
  'Forearm_R',
  'Paw_R',
  'Thigh_L',
  'Foot_L',
  'Thigh_R',
  'Foot_R',
  'Tail_0',
  'Tail_1',
  'Tail_2',
  'Tail_3',
  'Tail_4',
  'Tail_5',
  'Tail_Tip',
].map((n) => 'Joint_' + n)

export function squirrelRigGeometry(spec, far = false) {
  const parts = squirrelParts(spec, far)
  for (const g of parts) {
    const p = g.attributes.position,
      ids = new Uint16Array(p.count * 4),
      weights = new Float32Array(p.count * 4)
    for (let i = 0; i < p.count; i++) {
      if (g.userData.tail) {
        let best = Infinity,
          segment = 0,
          blend = 0
        for (let j = 0; j < TAIL.rest.length - 1; j++) {
          const a = TAIL.rest[j],
            b = TAIL.rest[j + 1],
            dy = b[0] - a[0],
            dz = b[1] - a[1]
          const t = THREE.MathUtils.clamp(
            ((p.getY(i) - a[0]) * dy + (p.getZ(i) - a[1]) * dz) / (dy * dy + dz * dz),
            0,
            1,
          )
          const d = (p.getY(i) - a[0] - t * dy) ** 2 + (p.getZ(i) - a[1] - t * dz) ** 2
          if (d < best) {
            best = d
            segment = j
            blend = t
          }
        }
        ids[i * 4] = 18 + segment
        ids[i * 4 + 1] = 19 + segment
        weights[i * 4] = 1 - blend
        weights[i * 4 + 1] = blend
      } else {
        ids[i * 4] = SQUIRREL_JOINTS.indexOf(g.userData.joint)
        weights[i * 4] = 1
      }
    }
    for (let i = 0; i < ids.length; i++) if (weights[i] === 0) ids[i] = 0
    g.setAttribute('skinIndex', new THREE.BufferAttribute(ids, 4))
    g.setAttribute('skinWeight', new THREE.BufferAttribute(weights, 4))
  }
  const geometry = mergeGeometries(parts, false)
  parts.forEach((g) => g.dispose())
  for (const [i, value] of geometry.attributes.color.array.entries())
    geometry.attributes.color.array[i] = Math.min(value, 1)
  geometry.computeBoundingBox()
  geometry.computeBoundingSphere()
  return geometry
}
