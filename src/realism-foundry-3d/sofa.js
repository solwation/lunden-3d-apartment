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

// Lay a thread repeat along the seam. The rest of the upholstery samples the
// white margin. The shared textile finish carries its weave on the second UV set.
function stitches() {
  const pixels = new Uint8Array(16 * 16 * 4).fill(255)
  for (let y = 2; y < 14; y++) for (let x = 0; x < 16; x++) {
    const shade = y === 7 || y === 8 ? (x < 3 ? 82 : 255) : y === 6 || y === 9 ? 159 : 211
    pixels.set([shade, shade, shade, 255], 4 * (16 * y + x))
  }
  return Object.assign(new T.DataTexture(pixels, 16, 16), {
    wrapS: T.RepeatWrapping, magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter,
    generateMipmaps: true, needsUpdate: true,
  })
}

// Sample the actual cut, including every corner. Equal steps along the total
// length miss the corners on a long chaise and run the piping through the foam.
function seamLoop(points, { low, piped, thread }) {
  const n = points.length, sides = low ? 3 : 4
  const position = [], normal = [], uv = [], index = [], run = [0]
  for (let i = 0; i < n; i++) run.push(run[i] + points[i].distanceTo(points[(i + 1) % n]))
  const count = Math.round(run[n] / .004)
  const radius = piped ? WELT : .001
  for (let i = 0; i <= n; i++) {
    const p = points[i % n]
    const along = p.clone().sub(points[(i + n - 1) % n]).normalize()
    along.add(points[(i + 1) % n].clone().sub(p).normalize()).normalize()
    const out = new T.Vector3(-along.z, 0, along.x)
    const up = new T.Vector3().crossVectors(out, along).normalize()
    for (let j = 0; j <= sides; j++) {
      const angle = (j / sides - .5) * 2 * Math.PI
      const dir = out.clone().multiplyScalar(Math.cos(angle)).addScaledVector(up, Math.sin(angle))
      position.push(...p.clone().addScaledVector(dir, radius))
      normal.push(...dir)
      uv.push(run[i] * (thread ? count : 1) / run[n], j / sides)
      const a = i * (sides + 1) + j
      if (i && j) index.push(a - sides - 2, a - 1, a, a - sides - 2, a, a - sides - 1)
    }
  }
  const geo = new T.BufferGeometry()
  geo.setAttribute('position', new T.Float32BufferAttribute(position, 3))
  geo.setAttribute('normal', new T.Float32BufferAttribute(normal, 3))
  geo.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
  geo.setIndex(index)
  return geo
}

// A soft centre surrounded by firmer filling, pinched at the four sewn corners.
function cushion(w, h, d, { crown, radius, bulge = 0 }, style) {
  const { low, thread } = style
  const rim = contour(w, d, radius, low ? 3 : 4), n = rim.length
  const position = [], uv = [], index = [], loops = []
  const point = (x, y, z) => { position.push(x, y, z); uv.push(x / w + .5, z / d + .5); return position.length / 3 - 1 }
  const top = h / 2 - .02, bottom = .005 - h / 2
  const dent = bulge ? .011 : .017
  const middle = point(0, h / 2 + crown - dent, 0)
  const cut = rim.map(([x, z], i) => {
    const u = 2 * x / w, v = 2 * z / d
    const pinch = low ? 0 : [0, .35, 1, .2, 0, 0, 0, 0][i % 8]
    const pull = .005 * pinch + .006 * (1 - u * u) * v * v
    return { x, z, u, v, pinch, pull }
  })
  for (const f of low ? [.55, .93, 1] : [.28, .55, .78, .9, .965, .99, 1]) {
    const round = .02 * Math.sqrt(1 - f ** 8)
    loops.push(cut.map(({ x, z, u, v, pinch, pull }) => {
      const dome = crown * (1 - (u * f) ** 2) * (1 - (v * f) ** 2)
      const crease = .004 * pinch * Math.exp(-(((f - .92) / .055) ** 2))
      const give = dent * Math.exp(-5 * f * f * (u * u + v * v))
      return point(x * f, top + round + dome - give - pull * f ** 9 - crease, z * f)
    }))
  }
  const upper = loops.at(-1)
  // Limit side expansion in metres so even a bench-width cushion meets its
  // neighbour without crossing it. Turn under before closing the bottom fan.
  for (const f of low ? [.5, 1] : [.16, .5, .82, 1]) {
    const arch = Math.sin(f * Math.PI)
    loops.push(cut.map(({ x, z, u, v, pull, pinch }) => point(
      x + u * arch * (.005 - .004 * pinch),
      (top - pull) * (1 - f) + bottom * f,
      z + v * arch * ((z > 0 ? bulge || .006 : .004) - .004 * pinch))))
  }
  const lower = loops.at(-1)
  loops.push(cut.map(({ x, z, u, v }) => point(x - .012 * u, -h / 2, z - .012 * v)))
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
  if (thread) shell.attributes.uv.array.fill(0)
  shell.setIndex(index)
  shell.computeVertexNormals()
  const edges = low ? [upper] : [upper, lower]
  return mergeGeometries([shell, ...edges.map(loop =>
    seamLoop(loop.map(i => new T.Vector3().fromBufferAttribute(shell.attributes.position, i)), style))])
}

function block(x0, x1, y0, y1, z0, z1, radius, { low, thread }) {
  const w = x1 - x0, h = y1 - y0, d = z1 - z0
  const box = new RoundedBoxGeometry(w, h, d, low ? 1 : 3, Math.min(radius, w / 2, h / 2, d / 2))
  if (thread) box.attributes.uv.array.fill(0)
  return mergeVertices(box).translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
}

// The cord follows the rounded front of the arm, not a flat loop in front of it.
function armFront(style) {
  const h = ARM_TOP - LEG, r = .055
  const bend = (v, half) => Math.max(0, Math.abs(v) - (half - r))
  const points = contour(ARM - .012, h - .016, .035, style.low ? 3 : 6).map(([x, y]) =>
    new T.Vector3(x, r - .001 - Math.sqrt(Math.max(0, r * r - bend(x, ARM / 2) ** 2 - bend(y, h / 2) ** 2)), y))
  return seamLoop(points, style).rotateX(-Math.PI / 2)
}

// One upholstered section from x0 to x1. A short arm, on a chaise, leaves the seat its full width beyond it.
function section({ x0, x1, back, front, armFrontZ, seats, left, right }, style) {
  const { low } = style
  const cloth = [
    block(x0, x1, LEG, BASE, back, front, .02, style),
    block(x0, x1, BASE, BASE + .3, back, back + .14, .03, style),
  ]
  const short = armFrontZ < front, a = x0 + (right && !short ? ARM : 0), b = x1 - (left && !short ? ARM : 0)
  const width = (b - a) / seats, length = front - back - BACK + .08
  const seat = cushion(width - .01, .15, length, { crown: .014, radius: .045, bulge: short ? .012 : .008 }, style)
  const rest = cushion(width - .01, .19, .42, { crown: .016, radius: .05 }, style).rotateX(Math.PI / 2 - .16)
  for (let i = 0; i < seats; i++) {
    const x = a + width * (i + .5)
    cloth.push(seat.clone().translate(x, BASE + .061, front - length / 2 + .01))
    cloth.push(rest.clone().translate(x, SEAT + .19, back + .235))
  }
  for (const x of [right && x0 + ARM / 2, left && x1 - ARM / 2]) if (x !== false) {
    cloth.push(block(x - ARM / 2, x + ARM / 2, LEG, ARM_TOP, back, armFrontZ, .055, style))
    cloth.push(armFront(style).translate(x, (ARM_TOP + LEG) / 2, armFrontZ))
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
  fabric = 'sage', legs = 'oak', seam = 'piped', detail = 'high'
} = {}, host = {}) {
  range(width, .7, 3.6, 'width')
  range(depth, .75, 1.1, 'depth')
  range(chaiseWidth, .7, 1.1, 'chaiseWidth')
  range(chaiseDepth, 1.2, 1.9, 'chaiseDepth')
  if (!['left', 'right', 'none'].includes(chaise)) throw RangeError('Check chaise')
  if (!['high', 'low'].includes(detail)) throw RangeError('Check detail')
  if (!['auto', 1, 2, 3, 4].includes(seats)) throw RangeError('Check seats')
  if (!['piped', 'stitched'].includes(seam)) throw RangeError('Check seam')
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
  const style = { low, piped: seam === 'piped', thread: !low && !host.cloth }
  const built = parts.map(p => section(p, style))

  const root = new T.Group()
  root.name = 'Sofa'
  const cover = part(root, 'Upholstery', mergeGeometries(built.flatMap(b => b.cloth)), host.cloth ?? finish('Fabric', color, .95))
  if (style.thread) {
    cover.material.map = stitches()
    textile(cover, 'plain', .38)
  }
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
