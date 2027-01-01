import * as T from 'three'
import { textile } from './finishes.ts'
import { batch, finish, part, pixels } from './loft-parts.js'

// Metres. The ceiling is Y=0 and the lamp hangs below it.
const cloths = { teal: 0x0d6f80, black: 0x1b1a1b, white: 0xe9e6df }
// Colour of the foil, how it reflects, and the light it throws back.
const linings = { copper: [0xc06a35, .36, .85, 0xff8a3c], brass: [0xc7962f, .36, .85, 0xffae48], white: [0xf3eee4, .7, 0, 0xffd9a0] }
const cords = { white: 0xeeece6, black: 0x161617 }
const { PI } = Math

// One motif in millimetres, seen from outside: an open bracket and three angles that echo it. The outer two curl
// at their ends. Each is the middle of a cut from its upper end to half height, with half its width there.
const cuts = [
  [[-8.3, 17.6, .35], [-15.2, 12.6, .8], [-16.5, 10, .95]],
  [[-2.4, 16.9, .35], [4.3, 11.9, .8], [5.5, 9.4, .95]],
  [[-1.2, 24.4, .3], [.2, 19.6, .9], [2.6, 17.2, 1.1], [9.4, 11.8, 1.2], [10.7, 9, 1.3]],
  [[3.9, 24.4, .3], [5.3, 19.6, .9], [7.7, 17.2, 1.1], [14.5, 11.8, 1.2], [15.8, 9, 1.3]],
]
const pitch = { around: .055, up: .0596 }, hem = .016, card = .0006

// The outline of each cut, clockwise.
function outlines(scale) {
  return cuts.map(half => {
    const line = [...half, ...half.map(([x, y, w]) => [x, -y, w]).reverse()], sides = [[], []]
    line.forEach(([x, y, w], i) => {
      const from = line[Math.max(0, i - 1)], to = line[Math.min(line.length - 1, i + 1)]
      const way = new T.Vector2(to[0] - from[0], to[1] - from[1]).setLength(w)
      for (const [k, side] of [1, -1].entries()) sides[k].push(new T.Vector2(x - side * way.y, y + side * way.x).multiplyScalar(scale))
    })
    const path = [...sides[0], ...sides[1].reverse()]
    return T.ShapeUtils.isClockWise(path) ? path : path.reverse()
  })
}

// The repeats that fit, and how the shade narrows upwards.
function layout(diameter, height, taper) {
  const foot = diameter / 2 - card, lean = foot * (1 - taper) / height, middle = foot - lean * height / 2
  // An even number, so that the full width is at ±X.
  const around = Math.max(12, 2 * Math.round(PI * middle / pitch.around)), rows = Math.max(3, Math.round((height - 2 * hem) / pitch.up))
  const w = 2 * PI * middle / around, h = (height - 2 * hem) / rows
  return { height, lean, around, rows, w, h, scale: Math.min(w / pitch.around, h / pitch.up) / 1000, radius: y => foot - lean * (y + height) }
}

// The cloth with its hems. `cut` leaves the holes open.
function wall({ height, lean, around, rows, w, h, scale, radius }, sides, cut) {
  const position = [], normal = [], uv = [], index = [], all = sides * around
  // Turn is a share of a whole turn from +Z towards +X.
  const put = (turn, y, lift = 0) => {
    const a = 2 * PI * turn, r = radius(y) + lift, l = Math.hypot(1, lean)
    position.push(r * Math.sin(a), y, r * Math.cos(a))
    normal.push(Math.sin(a) / l, lean / l, Math.cos(a) / l)
    uv.push(turn, 1 + y / height)
    return position.length / 3 - 1
  }
  const band = (...rings) => rings.slice(1).forEach((to, k) => {
    const [a, b] = [rings[k], to].map(([y, lift]) => Array.from({ length: all + 1 }, (_, i) => put(i / all, y, lift)))
    for (let i = 0; i < all; i++) index.push(a[i], a[i + 1], b[i], a[i + 1], b[i + 1], b[i])
  })
  // The hems stand a little proud of the cloth.
  band([-height, card], [hem - .001 - height, card], [hem - height, 0])
  if (cut) {
    const edge = Array.from({ length: sides + 1 }, (_, i) => (i / sides - .5) * w)
    const tile = [...edge.map(x => new T.Vector2(x, -h / 2)), ...edge.toReversed().map(x => new T.Vector2(x, h / 2))]
    const holes = outlines(scale), points = [tile, ...holes].flat(), faces = T.ShapeUtils.triangulateShape(tile, holes)
    for (let row = 0; row < rows; row++) for (let i = 0; i < around; i++) {
      const first = position.length / 3
      for (const { x, y } of points) put((i + .5 + x / w) / around, hem - height + (row + .5) * h + y)
      for (const face of faces) index.push(...face.map(k => first + k))
    }
  } else band([hem - height, 0], [-hem, 0])
  band([-hem, 0], [.001 - hem, card], [0, card])
  const g = new T.BufferGeometry().setIndex(index)
  for (const [name, list, size] of [['position', position, 3], ['normal', normal, 3], ['uv', uv, 2]]) g.setAttribute(name, new T.Float32BufferAttribute(list, size))
  return g
}

function inside(g, { radius }) {
  const lining = g.clone(), { position, normal } = lining.attributes, index = lining.index.array
  const along = new Float32Array(4 * position.count)
  for (let i = 0; i < position.count; i++) {
    const [x, y, z] = [position.getX(i), position.getY(i), position.getZ(i)], r = Math.hypot(x, z), to = (radius(y) - card) / r
    position.setXYZ(i, x * to, y, z * to)
    normal.setXYZ(i, -normal.getX(i), -normal.getY(i), -normal.getZ(i))
    along.set([z / r, 0, -x / r, -1], 4 * i)
  }
  lining.setAttribute('tangent', new T.BufferAttribute(along, 4))
  for (let i = 0; i < index.length; i += 3) [index[i], index[i + 1]] = [index[i + 1], index[i]]
  return lining
}

// Foil is never quite flat, so it gathers the light in streaks.
const waves = (u, v) => {
  const a = 2 * PI * u
  return .5 * Math.sin(5 * a + 2.2 * Math.sin(2 * a + 5 * v)) + .3 * Math.sin(11 * a - 7 * v + 1.6 * Math.sin(3 * a)) + .2 * Math.sin(23 * a + 3 * Math.sin(9 * v + 4 * a))
}
function bumps() {
  const map = pixels(256, 64, (u, v) => {
    const slope = (du, dv) => waves(u + du, v + dv) - waves(u - du, v - dv)
    return new T.Vector3(-.22 * slope(1 / 256, 0), -.11 * slope(0, 1 / 64), 1).normalize().toArray().map(n => Math.round(127.5 + 127.5 * n))
  })
  map.colorSpace = T.NoColorSpace
  map.wrapS = T.RepeatWrapping
  return map
}
// How much of the bulb's light reaches each height of the lining.
const reach = ({ height, radius }, middle) => v => (1 + (((v - 1) * height - middle) / radius(middle)) ** 2) ** -1.5
const grey = linear => Array(3).fill(255 * new T.Color().setRGB(linear, 0, 0).convertLinearToSRGB().r)
function glowMap(reached) {
  const map = pixels(256, 64, (u, v) => { const n = waves(u, v); return grey(reached(v) * Math.min(1, .62 + .5 * Math.max(0, n) ** 2 + .1 * n)) })
  map.name = 'Glow'
  map.wrapS = T.RepeatWrapping
  return map
}

// For low detail: the cuts as soft pictures, one repeat wide and the whole height tall.
function pictures({ height, around, rows, w, h, scale }, reached) {
  const size = 64, paths = outlines(scale), open = new Float32Array(size * size), end = hem / height
  const within = (path, x, y) => path.reduce((odd, b, j) => { const a = path.at(j - 1); return (a.y > y) !== (b.y > y) && x < a.x + (b.x - a.x) * (y - a.y) / (b.y - a.y) ? !odd : odd }, false)
  for (let i = 0; i < open.length; i++) for (let k = 0; k < 16; k++) {
    const x = ((i % size + (k % 4 + .5) / 4) / size - .5) * w, y = ((Math.floor(i / size) + ((k >> 2) + .5) / 4) / size - .5) * h
    if (paths.some(path => within(path, x, y))) open[i] += 1 / 16
  }
  const at = (u, v) => {
    const t = (v - end) / (1 - 2 * end)
    return t <= 0 || t >= 1 ? 0 : open[Math.floor(t * rows % 1 * size) * size + Math.floor(u * size)]
  }
  const draw = sample => {
    const map = pixels(size, Math.round(size * height / h), (u, v) => grey(sample(at(u, v), v)))
    map.wrapS = T.RepeatWrapping
    map.repeat.x = around
    return map
  }
  return { holes: draw(o => 1 - .88 * o), through: draw((o, v) => .8 * o * reached(v)), lit: draw((o, v) => (1 - .88 * o) * reached(v)) }
}

/** In metres, hanging from Y=0. The host places the light at `light.position`. */
export function lampshade({
  diameter = .44, height = .33, taper = .9, drop = .5, colour = 'teal', lining = 'copper', cord = 'white', glow = 1, detail = 'high'
} = {}) {
  if (![diameter, height, taper, drop, glow].every(Number.isFinite) || diameter < .25 || diameter > .8 || height < .2 || height > .6 ||
    taper < .6 || taper > 1 || drop < .1 || drop > 2 || glow < 0 || glow > 1) throw RangeError('Check lampshade size, taper, drop and glow')
  if (!Object.hasOwn(cloths, colour) || !Object.hasOwn(linings, lining) || !Object.hasOwn(cords, cord) || !['high', 'low'].includes(detail))
    throw RangeError('Check lampshade colours and detail')
  const low = detail === 'low', round = low ? 16 : 32, plan = layout(diameter, height, taper)
  // The bulb hangs at the middle of the shade.
  const middle = Math.min(-.1, -height / 2), reached = reach(plan, middle)
  const [foil, rough, metal, warm] = linings[lining]
  const cloth = finish('Cloth', cloths[colour], .82)
  const inner = finish('Lining', foil, rough, metal, { emissive: warm, emissiveIntensity: .9 * glow })
  const wire = finish('Wire', 0x171718, .45, .6), plastic = finish('Cord', cords[cord], .55)
  const bulb = finish('Bulb', 0xf4efe6, .35, 0, { emissive: 0xffc98a, emissiveIntensity: 3 * glow })
  const root = new T.Group(), shade = new T.Group()
  root.name = 'Lampshade'
  shade.name = 'Shade'
  shade.position.y = -drop
  const sides = low ? 2 : 4, outer = wall(plan, sides, !low)
  const cover = part(shade, 'Cloth', outer, cloth)
  const foilWall = part(shade, 'Lining', inside(outer, plan), inner)
  if (low) {
    const { holes, through, lit } = pictures(plan, reached)
    cloth.map = inner.map = holes
    Object.assign(cloth, { emissive: new T.Color(warm), emissiveIntensity: .9 * glow, emissiveMap: through })
    inner.emissiveMap = lit
    foilWall.geometry.deleteAttribute('tangent')
  } else {
    inner.emissiveMap = glowMap(reached)
    inner.normalMap = bumps()
    textile(cover, 'silk')
    // A card, with less shine than silk.
    Object.assign(cover.material, { sheen: .12, specularIntensity: .6 })
  }
  const frame = batch(shade, low), hub = -.03, hoop = (r, tube, y) =>
    frame.add(wire, new T.TorusGeometry(r, tube, low ? 3 : 5, sides * plan.around).rotateX(PI / 2).translate(0, y, 0))
  hoop(plan.radius(0) - card - .0015, .0015, -.0015)
  hoop(plan.radius(-height) - card - .0015, .0015, .0015 - height)
  hoop(.022, .0025, hub)
  for (let i = 0; i < 4; i++) {
    const a = PI / 4 + i * PI / 2, x = Math.sin(a), z = Math.cos(a)
    frame.rod(wire, .0012, [.022 * x, hub, .022 * z], [(plan.radius(0) - .002) * x, -.002, (plan.radius(0) - .002) * z])
  }
  // The holder grips the hub.
  const ball = .03
  frame.add(plastic, new T.CylinderGeometry(.014, .0195, .03, round).translate(0, hub + .017, 0))
  frame.add(plastic, new T.CylinderGeometry(.0195, .0195, .034, round).translate(0, hub - .015, 0))
  frame.join()
  const throat = hub - .032, glass = [[0, middle - ball], ...[.2, .4, .6, .8].map(t => [ball * Math.sin(PI * t), middle - ball * Math.cos(PI * t)]), [.013, throat]]
  part(shade, 'Bulb', new T.LatheGeometry(new T.SplineCurve(glass.map(p => new T.Vector2(...p))).getPoints(low ? 8 : 20), round), bulb)
  root.add(shade)
  const top = batch(root, low)
  top.rod(plastic, .0032, [0, -drop + hub + .03, 0], [0, -.02, 0])
  top.add(plastic, new T.CylinderGeometry(.046, .05, .022, round * 2).translate(0, -.011, 0))
  top.join()
  const light = { position: [0, middle - drop, 0], colour: warm, glow }
  root.userData.light = light
  return { root, shade, light }
}
