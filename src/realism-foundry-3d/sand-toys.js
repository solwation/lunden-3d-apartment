import { Color, Group, Mesh, MeshStandardMaterial, Quaternion, ShapeUtils, Vector2, Vector3 } from 'three'
import { beechDetail } from './finishes.ts'
import { mesher, rounded, turnedMetal } from './metalwork.js'
import { MM, choose, frames, mouldKit, tint } from './moulded.js'

// Toys for a sandpit: a spade and a rake of painted steel on beech shafts, a bucket, a sieve and moulds.
// Millimetres in here, metres out. Long tools lie along Z with the working end toward +Z.

const { PI, abs, cos, hypot, max, min, sin, sqrt } = Math, TAU = 2*PI
const smooth = t => { t = min(1, max(0, t)); return t*t*(3 - 2*t) }
const Z = [0, 0, 1], Y = [0, 1, 0]
const beech = 0xd3a672
// How far the handle of a bucket folds, in radians.
const DOWN = 1.41

/** A pressed sheet. `at(u, v)` is its middle for u from 0 to 1 along and v from -1 to 1 across, and `thick` its thickness. */
function sheet(kit, finish, colour, at, [rows, cols], thick, rim = finish) {
  const faces = mesher(), edge = mesher(), e = 1e-3, us = typeof rows === 'number' ? Array.from({ length: rows + 1 }, (_, i) => i/rows) : rows
  const normal = (u, v) => {
    const a = new Vector3(...at(min(1, u + e), v)).sub(new Vector3(...at(max(0, u - e), v))), b = new Vector3(...at(u, min(1, v + e))).sub(new Vector3(...at(u, max(-1, v - e))))
    return a.cross(b).normalize()
  }
  const grid = us.map(u => Array.from({ length: cols + 1 }, (_, j) => { const v = 2*j/cols - 1; return { p: new Vector3(...at(u, v)), n: normal(u, v) } }))
  const put = (m, { p, n }, s, out) => m.put(p.clone().addScaledVector(n, s*thick/2).multiplyScalar(MM).toArray(), (out ?? n.clone().multiplyScalar(s)).toArray())
  for (const s of [1, -1]) {
    const ids = grid.map(row => row.map(q => put(faces, q, s)))
    for (let i = 1; i < ids.length; i++) s > 0 ? faces.strip(ids[i], ids[i - 1]) : faces.strip(ids[i - 1], ids[i])
  }
  const loop = [...grid.map(r => r[0]), ...grid.at(-1).slice(1), ...grid.map(r => r[cols]).toReversed().slice(1), ...grid[0].toReversed().slice(1)], n = loop.length - 1
  const wall = loop.map((q, i) => { const d = loop[(i + 1) % n].p.clone().sub(loop[(i + n - 1) % n].p), out = q.n.clone().cross(d).negate(); return out.lengthSq() < 1e-9 ? q.n : out.normalize() })
  const low = loop.map((q, i) => put(edge, q, -1, wall[i])), high = loop.map((q, i) => put(edge, q, 1, wall[i]))
  // Which way round the edge runs follows from the sheet itself.
  const middle = grid[grid.length >> 1][cols >> 1].p, i = grid.length >> 1
  const outward = wall[i].dot(loop[i].p.clone().sub(middle)) > 0
  if (!outward) { const k = edge.index.length; edge.strip(high, low); for (let j = k; j < edge.index.length; j++); } else edge.strip(low, high)
  kit.add(finish, colour, faces.geometry())
  const g = edge.geometry()
  if (!outward) for (let j = 0; j < g.attributes.normal.array.length; j++) g.attributes.normal.array[j] *= -1
  kit.add(rim, rim === 'steel' ? 0xb4b7b9 : colour, g)
}

/** A beech shaft turned about Z from its knob at z = -long to 0. Near, it has its own grain. */
function shaft(kit, long) {
  const r = 9.2, line = kit.full
    ? [[0, 0], [7, 0, 4], [12.5, 5, 8], [13, 15, 9], [9.6, 25, 14], [r, 44, 30], [r + .9, long*.55, 300], [r - .6, long - 12, 60], [r - .9, long]]
    : [[0, 0], [9, .5], [13, 9], [12.4, 17], [9.4, 27], [r + .6, long*.55], [r - 1.6, long - 20], [r - 5, long - 4]]
  if (!kit.full) return kit.turned('grained', beech, line, [0, 0, -long], { axis: Z, sides: 8 })
  const g = turnedMetal(line, 28, { scale: MM }), { position: p, uv } = g.attributes, rows = p.count/29
  // The grain runs along the shaft and meets itself once round.
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getY(i)/.11 + .13, Math.floor(i/rows)/28)
  kit.wood = g.applyQuaternion(new Quaternion().setFromUnitVectors(new Vector3(0, 1, 0), new Vector3(0, 0, 1))).translate(0, 0, -long*MM)
}

const mouldShapes = {
  star: { outline: Array.from({ length: 10 }, (_, i) => { const a = PI/2 + i*PI/5, r = i % 2 ? 28 : 56; return [r*cos(a), r*sin(a), i % 2 ? 11 : 9] }) },
  fish: { outline: [[-50, -22, 7], [-25, -9, 12], [2, -29, 34], [34, -22, 30], [51, 1, 12], [32, 24, 30], [0, 29, 34], [-25, 9, 12], [-50, 22, 7], [-42, 0, 8]] },
  heart: { outline: [[0, -44, 9], [30, -20, 34], [47, 12, 20], [36, 38, 19], [10, 37, 17], [0, 25, 7], [-10, 37, 17], [-36, 38, 19], [-47, 12, 20], [-30, -20, 34]] }
}
/** A thin shell drawn over an outline of [across, up, fillet], open below. */
function mould(kit, colour, outline, high) {
  const miss = kit.full ? .08 : 2.2, raw = rounded(outline, { closed: true, miss, tiny: miss }), m = mesher(), wall = 1.5
  // A corner that the light level keeps sharp is given twice, so both go where its sides meet.
  const points = raw.map((p, i) => { const q = [raw[(i + 1) % raw.length], raw.at(i - 1)].find(q => q !== p && hypot(q[0] - p[0], q[1] - p[1]) < 1e-6), k = q ? 1/max(.4, 1 + p[2]*q[2] + p[3]*q[3]) : 1; return { p, out: q ? [(p[2] + q[2])*k, (p[3] + q[3])*k] : [p[2], p[3]] } })
  const put = ({ p, out }, over, y, slope, up) => m.put([(p[0] + out[0]*over)*MM, y*MM, -(p[1] + out[1]*over)*MM], [p[2]*slope, up, -p[3]*slope])
  const walk = rows => { let last; for (const [over, y, slope, up] of rows) { const row = [...points, points[0]].map(q => put(q, over, y, slope, up)); if (last) m.strip(last, row); last = row } }
  const face = (over, y, up) => {
    const ring = points.filter(({ p }, i) => { const q = points[(i + 1) % points.length].p; return hypot(q[0] - p[0], q[1] - p[1]) > 1e-6 }), ids = ring.map(q => m.put([(q.p[0] + q.out[0]*over)*MM, y*MM, -(q.p[1] + q.out[1]*over)*MM], [0, up, 0]))
    for (const [a, b, c] of ShapeUtils.triangulateShape(ring.map(q => new Vector2(q.p[0] + q.out[0]*over, q.p[1] + q.out[1]*over)), [])) m.index.push(...(up > 0 ? [a, b, c] : [a, c, b]).map(i => ids[i]))
  }
  const soft = kit.full ? [0, .25, .5, .75, 1] : [0, 1], r = 4
  // From the flange up the outside and over the edge, then the same way inside.
  walk([[4.5, 0, 1, -.2], [4.5, 1.2, 1, .3], [4, 1.7, 0, 1], [.6, 1.7, 0, 1], [0, 2.4, 1, .2], ...soft.map(t => [-3 - r*(1 - cos(t*PI/2)), high - r*(1 - sin(t*PI/2)), cos(t*PI/2), max(.1, sin(t*PI/2))])])
  face(-3 - r, high, 1)
  walk([...soft.map(t => [-3 - wall - (r - wall)*(1 - cos(t*PI/2)), high - wall - (r - wall)*(1 - sin(t*PI/2)), -cos(t*PI/2), -max(.1, sin(t*PI/2))]).toReversed(), [-wall, 0, -1, -.1], [-wall, 0, 0, -1], [4.5, 0, 0, -1]])
  face(-3 - r, high - wall, -1)
  kit.add('satin', colour, m.geometry())
}

const spec = {
  item: ['spade', ['spade', 'bucket', 'sieve', 'rake', 'mould']], colour: ['red', 'colour'], handle: ['yellow', 'colour'],
  shape: ['star', Object.keys(mouldShapes)], length: [.34, { min: .28, max: .7 }], lift: [0, { min: 0, max: 1 }], detail: ['full', ['full', 'light']]
}
const ring = (r, n) => Array.from({ length: n }, (_, i) => [r*cos(TAU*i/n), r*sin(TAU*i/n), r])

const makers = {
  // The blade is dished, with a rolled top edge to either side of the socket and a round point.
  spade(kit, c, o) {
    const long = o.length/MM, blade = 128, neck = 34, wood = long - blade - neck + 22, { full } = kit
    shaft(kit.on('Spade'), wood)
    const wide = u => 47*(.3 + .7*sqrt(1 - max(0, 1 - u/.11)**2))*(1 - .1*u)*(u > .6 ? sqrt(max(0, 1 - ((u - .6)/.4)**2.4)) : 1)
    const at = (u, v) => { const w = wide(u), x = v*w; return [x, 9.5*(x/47)**2 - 7 + 3*u*u + 2.4*(1 - smooth(u/.1)), neck - 22 + u*blade] }
    const us = full ? [0, .004, .012, .024, .04, .06, .085, .11, .16, .25, .36, .48, .6, .68, .75, .81, .86, .9, .935, .962, .982, .993, .998] : [0, .025, .11, .6, .8, .92, .985]
    sheet(kit, 'satin', c.colour, at, [us, full ? 18 : 4], full ? 1.5 : 1.2, 'steel')
    // The socket narrows into a rib down the blade.
    const rows = (full ? [0, .02, .1, .3, .42, .5, .58, .66, .76, .86, .95, 1] : [0, .3, .55, 1]).map(t => { const s = smooth((t - .25)/.75), r = 10.6*(1 - s) + 1.2*s; return { at: [0, -6.8*smooth((t - .2)/.5)*(1 - .1*t), -24 + t*96], u: [r, 0, 0], v: [0, r*(1 - .45*s), 0] } })
    kit.sweep('satin', c.colour, rows, ring(1, full ? 20 : 7))
    if (full) {
      kit.turned('steel', 0xb9babb, [[10, -26.2], [11.5, -26.2, .5], [11.5, -21.5, .5], [10.2, -21.5]], [0, 0, 0], { axis: Z, sides: 28 })
      kit.turned('steel', 0xb9babb, [[3, 0], [3, 1, .8], [0, 1.9]], [0, 10.2, -12], { axis: Y, sides: 12 })
    }
    return { grip: [0, 0, -wood*.55] }
  },

  rake(kit, c, o) {
    const long = o.length/MM, wood = long - 46, { full } = kit, tines = 7, half = 47
    shaft(kit.on('Rake'), wood)
    kit.sweep('satin', c.colour, (full ? [0, .05, .5, .8, 1] : [0, .4, 1]).map(t => { const r = 10.6 - 5.6*smooth(t); return { at: [0, 0, -24 + t*64], u: [r, 0, 0], v: [0, r, 0] } }), ring(1, full ? 20 : 7))
    const bar = full ? [[-half, 34, 5], [half, 34, 5], [half, 43, 4], [-half, 43, 4]] : [[-half, 34], [half, 34], [half, 43], [-half, 43]]
    kit.shell('satin', c.colour, bar, { frame: frames.top, half: 1.7, edge: full ? [.9, .9] : [0, 0], steps: full ? 2 : 1 })
    for (let i = 0; i < tines; i++) {
      const x = -half + 5 + i*(2*half - 10)/(tines - 1)
      kit.sweep('satin', c.colour, (full ? [0, .12, .3, .5, .75, .95, 1] : [0, .3, 1]).map(t => { const k = 1 - .45*t**3, b = PI/2*smooth(t/.35), z = 40 + 5*sin(b) - 3*t, y = -33*t; return { at: [x, y, z], u: [3.6*k, 0, 0], v: [0, 1.5*sin(b*.6), 1.5*max(.5, sin(b))] } }), full ? [[-1, -1, .5], [1, -1, .5], [1, 1, .5], [-1, 1, .5]] : [[-1, -1], [1, -1], [1, 1], [-1, 1]])
    }
    return { grip: [0, 0, -wood*.55] }
  },

  bucket(kit, c) {
    const { full } = kit, sides = full ? 72 : 18, h = 142
    kit.on('Bucket').turned('satin', c.colour, full
      ? [[0, 3], [46, 3, 2], [48, 0, 1.5], [52, 0, 2], [53.5, 4, 3], [56.5, 32, 1], [57.9, 33, 1], [58.7, 40, 1], [57.4, 41, 1], [68.6, 118, 2], [71, 120, 1.5], [72, 130, 1.5], [70.2, 131, 1], [71.2, h - 4, 1.5], [76.5, h - 5, 1.5], [77, h, 2], [70.5, h, 1.5], [51.8, 6, 5], [0, 5]]
      : [[0, 1], [51, 0], [53.5, 4], [71, h - 5], [76.5, h - 5], [76.5, h], [70.5, h], [52, 5], [0, 5]], [0, 0, 0], { axis: Y, sides })
    const pin = 126, out = 73.5
    for (const s of [1, -1]) {
      kit.shell('satin', c.colour, [[-9, pin - 12, 4], [9, pin - 12, 4], [9, h - 2, 2], [-9, h - 2, 2]], { at: s*(out - 1), half: 2, edge: [.8, .8], steps: full ? 2 : 1 })
      if (full) kit.turned('satin', c.colour, [[3.4, 0], [3.4, 6.5, .4], [4.6, 7, .6], [4.6, 8.6, .8], [0, 8.8]], [s*out, pin, 0], { axis: [s, 0, 0], sides: 18 })
    }
    // A bail that lies on the rim or stands up. It turns about the line through its two pins.
    kit.on('Handle')
    const r = out + 4.3, n = full ? 40 : 10, rise = r*1.06
    const rows = Array.from({ length: n + 1 }, (_, i) => { const a = PI*i/n, grip = smooth(1 - abs(a - PI/2)/.5), d = [-r*sin(a), rise*cos(a)], l = hypot(...d), k = [d[1]/l, -d[0]/l], w = 3 + 2*grip, t = 1.7 + 1.6*grip; return { at: [r*cos(a), pin + rise*sin(a), 0], u: [0, 0, w], v: [k[0]*t, k[1]*t, 0] } })
    kit.sweep('satin', c.handle, rows, full ? ring(1, 14) : [[-1, -1], [1, -1], [1, 1], [-1, 1]])
    if (full) for (const s of [1, -1]) kit.turned('satin', c.handle, [[3.8, -1.6], [7, -1.6, .8], [7, 1.6, .8], [3.8, 1.6]], [s*r, pin, 0], { axis: [1, 0, 0], sides: 22 })
    return { grip: [0, pin + rise, 0], pin: [0, pin, 0] }
  },

  sieve(kit, c) {
    const { full } = kit, sides = full ? 72 : 18, h = 44, r = 66
    kit.on('Sieve').turned('satin', c.colour, full
      ? [[r - 5, 0], [r + 1, 0, 1], [r + 4, 28, 2], [r + 6, 30, 1], [r + 7, h - 5, 1.5], [r + 13, h - 5, 1.5], [r + 13, h, 1.5], [r + 5.4, h, 1.2], [r - .8, 4, .6], [r - 5, 3.4, .5], [r - 5, 0]]
      : [[r - 4, 0], [r + 1, 0], [r + 7, h - 4], [r + 13, h - 4], [r + 13, h], [r + 5, h], [r - .8, 3.4], [r - 4, 3.4]], [0, 0, 0], { axis: Y, sides })
    // Bars across the bottom with open squares between them.
    const count = full ? 15 : 7, step = 2*(r - 3)/count
    for (const turned of [0, 1]) for (let i = 1; i < count; i++) {
      const a = -(r - 3) + i*step, b = sqrt((r - 3.4)**2 - a*a), w = full ? 1.5 : 2.4, box = [[-b, a - w], [b, a - w], [b, a + w], [-b, a + w]].map(([x, y]) => turned ? [y, -x] : [x, y])
      kit.shell('satin', c.colour, box, { frame: frames.top, at: -1.7 - turned*.02, half: 1.3 + turned*.1, edge: full ? [.5, .5] : [0, 0], steps: 1 })
    }
    // Two ears to hold on to.
    for (const s of [1, -1]) kit.shell('satin', c.colour, [[s*(r + 9), -19, 3], [s*(r + 27), -14, 10], [s*(r + 27), 14, 10], [s*(r + 9), 19, 3]], { frame: frames.top, at: 2.5 - h, half: 2, edge: [1, 1], steps: full ? 3 : 1, holes: full ? [[[s*(r + 14.5), -9, 3], [s*(r + 21), -7, 4], [s*(r + 21), 7, 4], [s*(r + 14.5), 9, 3]]] : [] })
    return { grip: [r + 18, h - 2, 0] }
  },

  mould(kit, c, { shape }) {
    const { full } = kit, high = 32, { outline } = mouldShapes[shape]
    mould(kit.on('Mould'), c.colour, outline, high)
    const relief = (line, half = 1.2) => kit.shell('satin', c.colour, line.map(([x, y, f]) => [x, -y, f]), { frame: frames.top, at: .4 - high - half, half, edge: [.8, .8], steps: full ? 3 : 1 })
    if (shape === 'star') relief(outline.map(([x, y, f]) => [x*.52, y*.52, f*.5]))
    if (shape === 'heart') relief(outline.map(([x, y, f]) => [x*.6, y*.6 + 2, f*.5]))
    if (shape === 'fish') {
      relief(ring(3.6, full ? 24 : 8).map(([x, y, f]) => [x + 30, y + 5, full ? f : 0]))
      for (const x of full ? [-12, 0, 12] : [0]) relief([[x - 1, -11, 1.2], [x + 3, -8, 3], [x + 6, 0, 8], [x + 3, 8, 3], [x - 1, 11, 1.2], [x + 2.4, 0, 9]], 1)
    }
    return { grip: [0, high/2, 0] }
  }
}

/**
 * A toy for the sandpit. Returns root, its nodes, places in metres and set({ lift }), which raises the handle of a bucket.
 */
export function sandToys(options = {}) {
  const o = choose(spec, options), c = { colour: tint(o.colour), handle: tint(o.handle) }, kit = mouldKit({ full: o.detail === 'full' })
  const { pin, ...spots } = makers[o.item](kit, c, o), tool = o.item === 'spade' || o.item === 'rake'
  if (tool) rest([...Object.values(kit.parts).flat(), ...(kit.wood ? [kit.wood] : [])], spots)
  // The lowest point of the shaft counts too.
  const { root, nodes, place } = kit.build('SandToy', { pivots: pin ? { Handle: pin } : {} })
  if (kit.wood) {
    const mesh = nodes.Shaft = new Mesh(kit.wood, new MeshStandardMaterial({ name: 'Beech', color: new Color(beech).lerp(new Color(0xffffff), .06), roughness: 1, metalness: 0, ...beechDetail() }))
    mesh.material.metalness = 0
    mesh.name = 'Shaft'
    mesh.position.fromArray(place([0, 0, 0]))
    root.add(mesh)
    kit.wood.computeBoundingBox()
    const low = min(0, kit.wood.boundingBox.min.y + mesh.position.y)
    for (const n of Object.values(nodes)) n.position.y -= low
    for (const k of Object.keys(spots)) spots[k] = [spots[k][0], spots[k][1] - low/MM, spots[k][2]]
  }
  const places = Object.fromEntries(Object.entries(spots).map(([k, v]) => [k, place(v)])), grip = new Group()
  grip.name = 'Grip'
  root.add(grip)
  const set = ({ lift = o.lift } = {}) => {
    if (!Number.isFinite(lift) || lift < 0 || lift > 1) throw RangeError('Invalid lift: ' + lift)
    o.lift = lift
    if (nodes.Handle) {
      nodes.Handle.userData.down = DOWN
      // Down, it rests on the rim.
      const a = (1 - lift)*DOWN
      nodes.Handle.rotation.x = a
      const r = spots.grip[1] - pin[1]
      places.grip = place([0, pin[1] + r*cos(a), r*sin(a)])
    }
    grip.position.set(...places.grip)
  }
  set()
  root.userData.places = places
  return { root, nodes, places, set }
}

/** Tips a tool so that it lies on its knob and its working end. */
function rest(pieces, spots) {
  const turn = new Quaternion(), all = new Quaternion(), v = new Vector3()
  for (let k = 0; k < 4; k++) {
    const low = [[Infinity], [Infinity]]
    let back = Infinity
    for (const g of pieces) for (let i = 0, p = g.attributes.position; i < p.count; i++) back = min(back, p.getZ(i))
    for (const g of pieces) for (let i = 0, p = g.attributes.position; i < p.count; i++) { const z = p.getZ(i), y = p.getY(i), s = low[z < back + .03 ? 0 : 1]; if (y < s[0]) s.splice(0, 2, y, z) }
    turn.setFromAxisAngle(new Vector3(1, 0, 0), Math.atan2(low[1][0] - low[0][0], low[1][1] - low[0][1]))
    for (const g of pieces) g.applyQuaternion(turn)
    all.premultiply(turn)
  }
  for (const k of Object.keys(spots)) spots[k] = v.set(...spots[k]).applyQuaternion(all).toArray()
}
