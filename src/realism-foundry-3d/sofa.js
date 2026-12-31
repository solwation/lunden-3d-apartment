import * as T from 'three'
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js'
import { finish, part } from './loft-parts.js'
import { textile } from './finishes.ts'

// Lunden's living room sofa and armchair. One seat without a chaise is the armchair.
const SEAT = .44, LEG = .15, ARM = .12, ARM_TOP = .64, BASE = SEAT - .14
const BACK = .28 // from the rear edge to the front of the back cushion
const WELT = .0032

export const sofaFabrics = {
  sage: 0xa7b39a, sand: 0xc9bca8, white: 0xf1efea, cream: 0xebe2cf, greige: 0xb3aa9c, taupe: 0x8a7d71,
  lightGrey: 0xc6c6c2, grey: 0x8d8d8a, blueGrey: 0x788c9a, olive: 0x66705a, wine: 0x5b1e2b, charcoal: 0x4a4b4e, black: 0x262626,
}
export const sofaLegs = { oak: 0xc9a67a, walnut: 0x5f3f2a, black: 0x1f1e1d }

// Clockwise from above. Every corner keeps its own points, however long the sides are.
function contour(w, d, radius, steps) {
  const r = Math.min(radius, w / 2 - .001, d / 2 - .001), x = w / 2 - r, z = d / 2 - r, points = []
  const corners = [[x, z], [x, -z], [-x, -z], [-x, z]]
  const at = ([cx, cz], a) => [cx + r * Math.cos(a), cz + r * Math.sin(a)]
  for (const [k, corner] of corners.entries()) {
    const start = (1 - k) * Math.PI / 2, end = at(corner, start - Math.PI / 2), next = at(corners[(k + 1) % 4], start - Math.PI / 2)
    for (let i = 0; i < steps; i++) points.push(at(corner, start - i / steps * Math.PI / 2))
    for (let i = 0; i < steps; i++) points.push(end.map((v, n) => v + (next[n] - v) * i / steps))
  }
  return points
}

const cord = (points, low) => new T.TubeGeometry(new T.CatmullRomCurve3(points, true), low ? 24 : 48, WELT, low ? 3 : 4, true)

// A closed crowned cushion about its middle, with a cord round both edges.
function cushion(w, h, d, { crown, radius, edge = .02, bulge = 0 }, low) {
  const rim = contour(w, d, radius, low ? 3 : 4), n = rim.length, sides = low ? 2 : 3
  const position = [], uv = [], index = []
  const point = (x, y, z) => { position.push(x, y, z); uv.push(x / w + .5, z / d + .5); return position.length / 3 - 1 }
  const top = h / 2 - edge, bottom = .005 - h / 2
  const loops = []
  const middle = point(0, h / 2 + crown, 0)
  // Fall away from the middle in both directions, and round off by the cord. A height that only follows
  // the distance to the edge folds the cushion along its diagonals.
  for (const f of low ? [.6, .93, 1] : [.38, .7, .9, .97, 1]) {
    const round = edge * Math.sqrt(1 - f ** 6)
    loops.push(rim.map(([x, z]) => point(x * f, top + round + crown * (1 - (2 * x * f / w) ** 2) * (1 - (2 * z * f / d) ** 2),
      z * f + (z > 0 ? bulge * Math.sin(f * Math.PI) * z * f * 2 / d : 0))))
  }
  for (let s = 1; s <= sides; s++) {
    const f = s / sides, arch = Math.sin(f * Math.PI), wide = 1 + .015 * arch
    loops.push(rim.map(([x, z]) => point(x * wide, top + (bottom - top) * f, z * wide + (z > 0 ? bulge * arch / 2 : 0))))
  }
  const under = point(0, -h / 2, 0), last = loops.at(-1)
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n
    index.push(middle, loops[0][i], loops[0][j], under, last[j], last[i])
    for (let k = 1; k < loops.length; k++) {
      const [a, b, c, e] = [loops[k - 1][i], loops[k - 1][j], loops[k][i], loops[k][j]]
      index.push(a, c, b, b, c, e)
    }
  }
  const shell = new T.BufferGeometry()
  shell.setAttribute('position', new T.Float32BufferAttribute(position, 3))
  shell.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
  shell.setIndex(index)
  shell.computeVertexNormals()
  return mergeGeometries([shell, ...[top, bottom].map(y => cord(rim.map(([x, z]) => new T.Vector3(x, y, z)), low))])
}

function block(x0, x1, y0, y1, z0, z1, radius, low) {
  const w = x1 - x0, h = y1 - y0, d = z1 - z0
  const box = new RoundedBoxGeometry(w, h, d, low ? 1 : 3, Math.min(radius, w / 2, h / 2, d / 2))
  return mergeVertices(box).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
}

// The cord follows the rounded front of the arm, not a flat loop in front of it.
function armFront(low) {
  const h = ARM_TOP - LEG, r = .055
  const bend = (v, half) => Math.max(0, Math.abs(v) - (half - r))
  return cord(contour(ARM - .012, h - .016, .035, 3).map(([x, y]) =>
    new T.Vector3(x, y, .001 - r + Math.sqrt(Math.max(0, r * r - bend(x, ARM / 2) ** 2 - bend(y, h / 2) ** 2)))), low)
}

// One upholstered section from x0 to x1. A short arm, on a chaise, leaves the seat its full width beyond it.
function section({ x0, x1, back, front, armFrontZ, seats, left, right }, low) {
  const cloth = [
    block(x0, x1, LEG, BASE, back, front, .02, low),
    block(x0, x1, BASE, BASE + .3, back, back + .14, .03, low),
  ]
  const short = armFrontZ < front, a = x0 + (right && !short ? ARM : 0), b = x1 - (left && !short ? ARM : 0)
  const width = (b - a) / seats, length = front - back - BACK + .08
  const seat = cushion(width - .01, .15, length, { crown: .014, radius: .045, bulge: .008 }, low)
  const rest = cushion(width - .02, .19, .42, { crown: .016, radius: .05 }, low).rotateX(Math.PI / 2 - .16)
  for (let i = 0; i < seats; i++) {
    const x = a + width * (i + .5)
    cloth.push(seat.clone().translate(x, BASE + .061, front - length / 2 + .01))
    cloth.push(rest.clone().translate(x, SEAT + .19, back + .235))
  }
  for (const x of [right && x0 + ARM / 2, left && x1 - ARM / 2]) if (x !== false) {
    cloth.push(block(x - ARM / 2, x + ARM / 2, LEG, ARM_TOP, back, armFrontZ, .055, low))
    cloth.push(armFront(low).translate(x, (ARM_TOP + LEG) / 2, armFrontZ))
  }
  const legs = []
  for (const x of [x0 + .06, x1 - .06]) for (const z of [back + .06, front - .06]) {
    legs.push(new T.CylinderGeometry(.022, .016, LEG, low ? 8 : 12).translate(x, LEG / 2, z))
  }
  // The back and the arms are walls. The seat can be stood on.
  const sitting = back + BACK, footprint = [{ x0, x1, z0: back, z1: sitting, solid: true }]
  if (right) footprint.push({ x0, x1: x0 + ARM, z0: sitting, z1: armFrontZ, solid: true })
  if (left) footprint.push({ x0: x1 - ARM, x1, z0: sitting, z1: armFrontZ, solid: true })
  footprint.push({ x0: x0 + (right ? ARM : 0), x1: x1 - (left ? ARM : 0), z0: sitting, z1: armFrontZ })
  if (short) footprint.push({ x0, x1, z0: armFrontZ, z1: front })
  return { cloth, legs, footprint }
}

const range = (value, min, max, name) => {
  if (!Number.isFinite(value) || value < min - 1e-9 || value > max + 1e-9) throw RangeError('Check ' + name)
}
const choose = (list, key, name) => {
  if (!Object.hasOwn(list, key)) throw RangeError('Check ' + name)
  return list[key]
}

// Seats that fit between the arms, about 0.9 m each, when none are asked for.
export function sofaSeats({ width = 2.82, chaise = 'right', chaiseWidth = .9, seats = 'auto' } = {}) {
  const inner = chaise === 'none' ? width - 2 * ARM : width - chaiseWidth - ARM
  return { inner, seats: seats === 'auto' ? Math.max(1, Math.min(4, Math.round(inner / .9))) : seats }
}

/** The sitter faces +Z and has the left arm at +X. `host` can bring its own cloth and wood. */
export function sofa({
  width = 2.82, depth = .89, seats = 'auto', chaise = 'right', chaiseWidth = .9, chaiseDepth = 1.58,
  fabric = 'sage', legs = 'oak', detail = 'high'
} = {}, host = {}) {
  range(width, .7, 3.6, 'width')
  range(depth, .75, 1.1, 'depth')
  range(chaiseWidth, .7, 1.1, 'chaiseWidth')
  range(chaiseDepth, 1.2, 1.9, 'chaiseDepth')
  if (!['left', 'right', 'none'].includes(chaise)) throw RangeError('Check chaise')
  if (!['high', 'low'].includes(detail)) throw RangeError('Check detail')
  if (!['auto', 1, 2, 3, 4].includes(seats)) throw RangeError('Check seats')
  const size = sofaSeats({ width, chaise, chaiseWidth, seats })
  if (!(size.inner / size.seats > .44)) throw RangeError('Check width per seat')
  const color = choose(sofaFabrics, fabric, 'fabric'), wood = choose(sofaLegs, legs, 'legs')

  const low = detail === 'low', back = -depth / 2, front = depth / 2
  const main = { x0: -width / 2, x1: width / 2, back, front, armFrontZ: front, seats: size.seats, left: true, right: true }
  const parts = [main]
  if (chaise !== 'none') {
    const right = chaise === 'right', edge = right ? main.x0 + chaiseWidth : main.x1 - chaiseWidth
    parts.push({ x0: right ? main.x0 : edge, x1: right ? edge : main.x1, back, front: back + chaiseDepth, armFrontZ: front, seats: 1, left: !right, right })
    main[right ? 'x0' : 'x1'] = edge
    main[chaise] = false
  }
  const built = parts.map(p => section(p, low))

  const root = new T.Group()
  root.name = 'Sofa'
  const cover = part(root, 'Upholstery', mergeGeometries(built.flatMap(b => b.cloth)), host.cloth ?? finish('Fabric', color, .95))
  if (!low && !host.cloth) textile(cover, 'plain')
  part(root, 'Legs', mergeGeometries(built.flatMap(b => b.legs)), host.wood ?? finish('Legs', wood, .55))

  // Where people sit, things can lie and nobody can walk. Metres in the sofa's own space.
  const places = parts.flatMap((p, i) => {
    const a = p.x0 + (p.right && !i ? ARM : 0), b = p.x1 - (p.left && !i ? ARM : 0), step = (b - a) / p.seats
    return Array.from({ length: p.seats }, (_, n) => {
      const x = i ? (p.x0 + p.x1) / 2 : a + step * (n + .5)
      return { seat: [x, SEAT, back + .365], ...(i ? { legsUp: true } : { feet: [[x - .1, 0, front + .12], [x + .1, 0, front + .12]] }) }
    })
  })
  const surfaces = parts.map(p => ({ x0: p.x0 + (p.right ? ARM : .06), x1: p.x1 - (p.left ? ARM : .06), z0: back + BACK, z1: p.front - .06, y: SEAT }))
  Object.assign(root.userData, { seats: places, surfaces, footprint: built.flatMap(b => b.footprint) })
  return { root, seats: places }
}
