import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { batch, finish, part } from './loft-parts.js'
import { turnedMetal } from './metalwork.js'

// Metres. The ceiling is Y=0 and everything hangs below it, with the bar along X.
const canopy = { radius: .0625, height: .045 }, bar = .012, inset = .04
// From the ceiling to the joint, and the housing round that joint: behind it, in front of it, and across.
const joint = .108, head = { back: .026, front: .062, radius: .0275, wall: .0022, slot: .0056 }
const metals = { black: [0x1d1d1e, .58, .1], white: [0xeeeeea, .5, 0], nickel: [0xb9b5ad, .34, .95] }
const colours = { warm: 0xffb467, ivory: 0xffebce, neutral: 0xfff4e6 }
// Turn and tilt in degrees, repeated along the bar.
const poses = {
  down: [[0, 0]],
  mixed: [[-50, 72], [35, 38], [200, 14], [60, 66]],
  walls: [[-35, 62], [155, 58], [-25, 58], [145, 62]],
}
const { PI } = Math, rad = PI / 180

/** Turn spot `index` about its stem, 0 to +Z and 90 to +X, and tilt it from straight down (0) to level (90). */
export function aimSpot(root, index, { turn, tilt }) {
  const swivel = root.getObjectByName('Spot' + (index + 1))
  if (!swivel) throw RangeError('No such spot')
  if (turn !== undefined && !Number.isFinite(turn) || tilt !== undefined && !(tilt >= 0 && tilt <= 90)) throw RangeError('Check spot turn and tilt')
  if (turn !== undefined) swivel.rotation.set(0, turn * rad, 0)
  if (tilt !== undefined) swivel.getObjectByName('Head' + (index + 1)).rotation.set(-tilt * rad, 0, 0)
}

/** Lens centre and unit direction of every spot, in the coordinates of `root`. */
export function spotBeams(root) {
  const beams = []
  for (let i = 1, swivel; (swivel = root.getObjectByName('Spot' + i)); i++) {
    const tilt = -swivel.getObjectByName('Head' + i).rotation.x, turn = swivel.rotation.y
    const way = new T.Vector3(Math.sin(turn) * Math.sin(tilt), -Math.cos(tilt), Math.cos(turn) * Math.sin(tilt))
    beams.push({ position: way.clone().multiplyScalar(head.front - .006).add(swivel.position).toArray(), direction: way.toArray() })
  }
  return beams
}

// The rear of the housing has a slot from the middle of the cap to the +Z side.
// The stem passes through it at every tilt.
function rear(low) {
  const { radius: r, wall, slot, back } = head, n = low ? 18 : 44
  const gap = q => Math.asin(slot / q), arc = (q, from, to) => Array.from({ length: n + 1 }, (_, i) => {
    const a = from + (to - from) * i / n
    return new T.Vector2(q * Math.cos(a), q * Math.sin(a))
  })
  // Drawn with +Y towards the slot, then laid along the housing.
  const up = PI / 2, ring = new T.Shape([...arc(r, up + gap(r), up + 2 * PI - gap(r)), ...arc(r - wall, up + 2 * PI - gap(r - wall), up + gap(r - wall))])
  const mouth = Array.from({ length: 7 }, (_, i) => new T.Vector2(slot * Math.cos(i * PI / 6), -slot * Math.sin(i * PI / 6)))
  const cap = new T.Shape([...arc(r - wall * .4, up + gap(r), up + 2 * PI - gap(r)), ...mouth])
  const solid = (shape, from, to) => new T.ExtrudeGeometry(shape, { depth: to - from, bevelEnabled: false, curveSegments: 1 })
    .rotateX(PI / 2).translate(0, to, 0)
  // Round off the facets of the tube. Its cut edges and ends stay sharp.
  const smooth = g => {
    const { position: p, normal: n } = g.attributes, out = new T.Vector3(), now = new T.Vector3()
    for (let i = 0; i < p.count; i++) {
      out.set(p.getX(i), 0, p.getZ(i)).normalize()
      const facing = now.fromBufferAttribute(n, i).dot(out)
      if (Math.abs(facing) > .97) n.setXYZ(i, ...out.multiplyScalar(Math.sign(facing)))
    }
    return g
  }
  return [solid(ring, -slot, back - .0012), solid(cap, back - wall - .0012, back)].map(smooth)
}

/** In metres. The host places the light, from `beams()`. */
export function spotlights({ length = .8, spots = 4, metal = 'black', pose = 'mixed', colour = 'warm', glow = 1, detail = 'high' } = {}) {
  if (!Number.isFinite(length) || length < .5 || length > 2 || !Number.isInteger(spots) || spots < 2 || spots > 8 ||
    (length - 2 * inset) / (spots - 1) < .14 - 1e-9) throw RangeError('Check spotlight length and number')
  if (!Object.hasOwn(metals, metal) || !Object.hasOwn(poses, pose) || !Object.hasOwn(colours, colour) ||
    !['high', 'low'].includes(detail) || !Number.isFinite(glow) || glow < 0 || glow > 1) throw RangeError('Check spotlight options')
  const low = detail === 'low', round = low ? 18 : 56
  const coat = finish('Coat', ...metals[metal]), dark = finish('Socket', 0x111112, .8)
  const chrome = finish('Reflector', 0xd5d8da, .2, .9)
  // Clear glass over a bright cup. A lamp that is off still catches the room.
  const lens = finish('Lens', 0xffffff, .12, 0, { vertexColors: true, emissive: colours[colour], emissiveIntensity: 2.4 * glow })
  // With little detail each step of the profile keeps its own normals, so edges stay crisp.
  const spun = corners => low ? mergeGeometries(corners.slice(1).map((c, i) =>
    new T.LatheGeometry([corners[i], c].map(([r, y]) => new T.Vector2(r, y)), round))) : turnedMetal(corners, round)
  const root = new T.Group()
  root.name = 'Spotlights'
  const mount = batch(root, low), { radius: R, height: H } = canopy
  mount.add(coat, spun([[0, -H], [R, -H, .004], [R, -.0015, .0008], [0, -.0015]]))
  // A shadow gap against the ceiling.
  mount.add(dark, new T.CylinderGeometry(R - .003, R - .003, .0015, round, 1, true).translate(0, -.00075, 0))
  mount.box(coat, length, bar, bar, 0, -H - bar / 2, 0, .0012)

  const shell = [...rear(low), spun([
    [0, -head.slot], [head.radius, -head.slot], [head.radius, -.0295, .0004], [head.radius - .0007, -.0299], [head.radius - .0007, -.0306], [head.radius, -.031, .0004],
    [head.radius, -head.front, .0006], [head.radius - head.wall, -head.front, .0006], [head.radius - head.wall, -head.front + .012],
  ].reverse())]
  const face = -head.front + .006, rim = head.radius - head.wall
  // Ripples in the pressed glass round a flat middle.
  const glass = []
  for (let i = 0; i <= (low ? 4 : 24); i++) {
    const t = i / (low ? 4 : 24)
    glass.push(new T.Vector2(.0212 * t, face - .0016 * (1 - t ** 2) - (low || t < .3 ? 0 : .0004 * Math.cos(t * 36))))
  }
  const pane = new T.LatheGeometry(glass, round), tint = new Float32Array(pane.attributes.position.count * 3)
  for (let i = 0; i < tint.length / 3; i++) {
    const t = Math.hypot(pane.attributes.position.getX(i), pane.attributes.position.getZ(i)) / .0212
    tint.fill(t < .3 ? .55 : .16 + .2 * Math.abs(Math.sin(t * 9)), i * 3, i * 3 + 3)
  }
  pane.setAttribute('color', new T.BufferAttribute(tint, 3))
  const ring = [[.0212, face], [.0225, face - .0008], [.0236, face + .0005], [rim, face + .002]].map(([r, y]) => new T.Vector2(r, y))
  for (let i = 0; i < spots; i++) {
    const swivel = new T.Group(), housing = new T.Group(), stem = batch(swivel, low), spot = batch(housing, low)
    swivel.name = 'Spot' + (i + 1)
    housing.name = 'Head' + (i + 1)
    swivel.position.set(-length / 2 + inset + i * (length - 2 * inset) / (spots - 1), -joint, 0)
    stem.rod(coat, .0042, [0, 0, 0], [0, joint - H - bar, 0])
    stem.add(coat, new T.CylinderGeometry(.0058, .0058, .003, low ? 12 : 24).translate(0, joint - H - bar - .0015, 0))
    stem.join()
    // The knuckle the housing tilts on.
    spot.rod(dark, .0052, [-head.radius + .004, 0, 0], [head.radius - .004, 0, 0])
    for (const g of shell) {
      const copy = g.index ? g.toNonIndexed() : g.clone()
      copy.deleteAttribute('uv')
      spot.add(coat, copy)
    }
    spot.join()
    part(housing, 'Rim' + (i + 1), new T.LatheGeometry(ring, round), chrome)
    part(housing, 'Lens' + (i + 1), pane, lens)
    swivel.add(housing)
    root.add(swivel)
    const [turn, tilt] = poses[pose][i % poses[pose].length]
    aimSpot(root, i, { turn, tilt })
  }
  mount.join()
  // Three.js 0.170 leaves the last normals of a turned shape as short as its last step.
  root.traverse(({ geometry }) => geometry?.normalizeNormals())
  root.userData.light = { colour: colours[colour], glow, angle: 36 }
  return { root, aim: (index, way) => aimSpot(root, index, way), beams: () => spotBeams(root), light: root.userData.light }
}
