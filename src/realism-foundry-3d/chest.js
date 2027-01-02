import * as T from 'three'
import { batch, finish } from './loft-parts.js'
import { grainUv, veneer } from './veneer.js'

const FOIL = { white: 0xf4f4f1, blackBrown: 0x2b2320, grey: 0x8d9092, charcoal: 0x3c3e42 }
export const chestColours = Object.keys(FOIL)
const SIDE = .015, WALL = .01
const inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b

// The old bedside fronts fit below the top. Push fronts cover the
// edge of the top and the bottom board, with half a reveal at each end.
function layout({ height = .49, drawers = 2, step = 1.34, rows = '', heights = '', base = 'plinth', grip = 'gap' }) {
  if (!inside(height, .35, 1.3) || !inside(step, 1, 1.6) || !Number.isInteger(drawers) || !inside(drawers, 1, 7)) throw RangeError('Check drawers')
  if (!['plinth', 'legs'].includes(base) || !['gap', 'slot', 'none'].includes(grip)) throw RangeError('Check base and grip')
  if (typeof rows !== 'string' || (rows && !/^[1-4](,[1-4]){0,6}$/.test(rows))) throw RangeError('Use one count per row, e.g. 2,2,1')
  const counts = rows ? rows.split(',').map(Number) : Array(drawers).fill(1)
  const legs = base === 'legs', overlay = grip === 'none', slot = grip === 'slot'
  const top = slot ? .02 : legs ? .016 : .015, plinth = legs ? .1 : slot ? .09 : .069
  const gap = slot ? .008 : overlay ? .004 : .032
  const free = height - (overlay ? 0 : top) - plinth - counts.length * gap
  if (typeof heights !== 'string' || heights.length > 55 || (heights && heights.split(',').some(h => !/^(?:\d+\.?\d*|\.\d+)$/.test(h)))) throw RangeError('Use comma-separated front heights in metres')
  const parts = counts.map((_, i) => step ** i)
  const sum = a => a.reduce((total, h) => total + h, 0)
  const fronts = heights ? heights.split(',').map(Number) : parts.map(p => free * p / sum(parts))
  if (fronts.length !== counts.length || Math.abs(sum(fronts) - free) > 1e-8) throw RangeError('Front heights must add up to ' + Number(free.toFixed(6)) + ' m')
  if (fronts.some(h => h < .08 - 1e-9)) throw RangeError('Fronts are too low. Choose fewer drawers or a taller chest')
  return { counts, fronts, legs, overlay, slot, top, plinth, gap }
}

/** Visible front heights from the top down, one per row, in metres. */
export function chestFronts(options = {}) { return layout(options).fronts }

// Plane off the upper outer edge where the fingers go in.
function panel(w, h, depth, x, y, z) {
  const c = .004, side = new T.Shape([[0, 0], [depth, 0], [depth, h - c], [depth - c, h], [0, h]].map(p => new T.Vector2(...p)))
  return new T.ExtrudeGeometry(side, { depth: w, bevelEnabled: false }).rotateY(-Math.PI/2).translate(x + w/2, y, z)
}

// A through cut with a dark back. The finger recess stays inside the depth.
function pocket(parts, face, dark, w, h, depth, x, y, z, low) {
  // Three expands each outline by bevelSize, so start that far inside.
  const edge = low ? 0 : .0012, half = w/2 - edge
  const outline = new T.Shape([[-half, edge], [half, edge], [half, h-edge], [-half, h-edge]].map(p => new T.Vector2(...p)))
  const slot = new T.Path(), r = .008, end = Math.min(.08, w/4) - r, centre = h - .024
  slot.absarc(end, centre, r, -Math.PI/2, Math.PI/2)
  slot.absarc(-end, centre, r, Math.PI/2, Math.PI*1.5)
  outline.holes.push(slot)
  const cut = new T.ExtrudeGeometry(outline, { depth: depth - 2*edge, curveSegments: low ? 2 : 5,
    bevelEnabled: !low, bevelSize: edge, bevelThickness: edge, bevelSegments: 2 })
  parts.box(dark, 2*(end + .01), .02, .002, x, y + centre, z + .001)
  return parts.add(face, cut.translate(x, y, z + edge))
}

/** Slide one drawer on a live chest or a reloaded GLB. The index starts at zero. */
export function slideDrawer(root, index, amount) {
  const node = root.getObjectByName('Drawer' + (index + 1))
  if (!Number.isInteger(index) || index < 0 || !node?.userData.travel || !inside(amount, 0, 1)) throw RangeError('Check drawer')
  node.position.z = amount * node.userData.travel
}

// Two piles rest on the drawer floor. Keep the lid, label and folded hem
// inside the measured space even in a narrow split drawer.
function load(drawer, kind, low) {
  const { x, y, z } = drawer.space
  const group = new T.Group()
  group.name = drawer.node.name + (kind === 'games' ? '-Games' : '-Throws')
  drawer.node.add(group)
  const parts = batch(group, low)
  const mat = finish(kind === 'games' ? 'Card' : 'Wool', 0xffffff, kind === 'games' ? .55 : .95, 0, { vertexColors: true })
  function layer(w, h, d, cx, cy, cz, colour, radius) {
    const g = parts.box(mat, w, h, d, cx, cy, cz, radius)
    const rgb = new T.Color(colour), data = new Float32Array(g.attributes.position.count * 3)
    for (let i = 0; i < data.length; i += 3) rgb.toArray(data, i)
    g.setAttribute('color', new T.BufferAttribute(data, 3))
  }
  const span = (x[1] - x[0])/2, room = y[1] - y[0], cz = (z[0] + z[1])/2
  for (let i = 0; i < 2; i++) {
    const centre = x[0] + (i + .5)*span
    if (kind === 'games') {
      const w = Math.min(.25, span*.93), d = Math.min(.27, (z[1] - z[0])*.92)
      const boxes = i ? [[.07, 0x7a4c9a, 0xf7dc6f], [.05, 0xe0b23a, 0x2d2d2d]]
        : [[.065, 0x1e5631, 0xf4f1e8], [.05, 0xb8342f, 0xf7dc6f], [.045, 0x2f5d8a, 0xf4f1e8]]
      let bottom = y[0]
      for (const [j, [height, colour, label]] of boxes.entries()) {
        const h = height*Math.min(1, (room-.0015)/.16), cx = centre + (j-1)*.018*w
        layer(w*.98, h*.35, d*.98, cx, bottom + h*.175, cz, colour, .001)
        layer(w, h*.65, d, cx, bottom + h*.675, cz, colour, .0015)
        layer(w*.58, .0005, d*.36, cx, bottom + h + .00025, cz, label, .0002)
        bottom += h + .0005
      }
    } else {
      const w = Math.min(.25, span*.91), d = Math.min(.3, (z[1] - z[0])*.85), h = Math.min(.055, room*.49)
      for (let j = 0; j < 2; j++) {
        const colour = [0x8a8f94, 0xd8cfbf, 0x4b5a50, 0xefe9dd][2*j+i]
        const base = y[0] + j*h, cx = centre + (j ? .02 : -.01)*w
        layer(w, h*.5, d, cx, base + h*.25, cz, colour, h*.21)
        layer(w, h*.5, d*.94, cx, base + h*.75, cz - .03*d, colour, h*.21)
        layer(w*.97, h*.1, d*.025, cx, base + h*.75, cz + .4525*d, 0xd4c9b8, .001)
      }
    }
  }
  parts.join()
}

export function chest(options = {}) {
  const { width = .35, depth = .4, height = .49, colour = 'white', front = 'match', contents = 'none', open = 0, detail = 'high' } = options
  if (!inside(width, .3, 1.8) || !inside(depth, .3, .6) || !inside(open, 0, 1)) throw RangeError('Check size and opening')
  const paint = c => typeof c === 'string' && (Object.hasOwn(FOIL, c) || /^#[0-9a-f]{6}$/i.test(c))
  if (!paint(colour) || !(paint(front) || ['match', 'oak'].includes(front)) || !['low', 'high'].includes(detail)) throw RangeError('Check finish')
  const { counts, fronts, legs, overlay, slot, top, plinth, gap } = layout(options)
  if (counts.some(n => width/n < .15)) throw RangeError('Allow at least 15 cm per drawer')
  if (!['none', 'games', 'throws', 'both'].includes(contents) || (contents === 'both' && counts.length === 1 && counts[0] === 1)) throw RangeError('Check contents and number of drawers')
  const low = detail === 'low', edge = .0012
  const foil = finish('Foil', FOIL[colour] ?? colour, .47)
  const liner = slot ? foil.clone() : finish('Drawer', colour === 'white' ? 0xeeeeea : 0xd9d6cf, .62)
  liner.name = 'Drawer'
  const dark = finish('Recess', 0x17181a, .78)
  const oak = front === 'oak' || legs ? veneer({ name: 'Oak', low, color: 0xd7ae7d, sheen: .48 }) : null
  if (oak) {
    // Pale oak has less contrast than the default walnut. Each veneer owns its map.
    const { data } = oak.map.image
    for (let i = 0; i < data.length; i++) data[i] += (255 - data[i])*.27
  }
  const finishFront = front === 'match' || front === colour ? foil : front === 'oak' ? oak : finish('Front', FOIL[front] ?? front, .47)
  const root = new T.Group(); root.name = 'Chest'
  const body = new T.Group(); body.name = 'Carcass'; root.add(body)
  const thickness = overlay ? .018 : .015
  const z0 = -depth/2, z1 = depth/2 - thickness, inner = width - 2*SIDE, face = z1 - .004
  const fixed = batch(body, low), floor = legs || slot ? plinth : 0
  for (const s of [-1, 1]) fixed.box(foil, SIDE, height - top - floor, z1 - z0, s*(width - SIDE)/2, (height - top + floor)/2, (z0 + z1)/2, edge)
  fixed.box(foil, width, top, overlay ? depth - thickness : depth, 0, height - top/2, overlay ? -thickness/2 : 0, edge)
  if (legs) {
    const post = (x, z, radius, material) => {
      const leg = new T.CylinderGeometry(radius, radius*.7, plinth, low ? 8 : 20)
      fixed.add(material, grainUv(leg, 'y', x > 0 ? 2 : 1).translate(x, plinth/2, z))
    }
    for (const s of [-1, 1]) for (const t of [-1, 1]) post(s*(width/2 - .045), t*(depth/2 - .045), .02, oak)
    for (let i = 1; i < counts.at(-1); i++) post(width*(i/counts.at(-1) - .5), 0, .014, foil)
  } else if (slot) fixed.box(dark, width - .04, plinth, depth - .06, 0, plinth/2, -.02, edge)
  else fixed.box(foil, inner, plinth, SIDE, 0, plinth/2, face - SIDE/2)
  if (floor) fixed.box(foil, inner, SIDE, z1 - z0, 0, plinth + SIDE/2, (z0 + z1)/2)
  else fixed.box(foil, inner, .004, face - z0, 0, plinth - .002, (face + z0)/2)
  fixed.box(liner, inner, height - top - plinth - (floor ? SIDE : 0), .003, 0, (height - top + plinth + (floor ? SIDE : 0))/2, z0 + .0115)

  const list = []
  let y = height - (overlay ? 0 : top)
  fronts.forEach((h, row) => {
    const n = counts[row], span = width/n
    if (!overlay && !slot) fixed.box(foil, inner, gap + .004, SIDE, 0, y - gap/2 - .002, face - SIDE/2)
    const cap = overlay || slot ? Math.min(y, height - top) : y - gap - .004
    y -= gap + h
    const foot = Math.max(y, plinth + (floor ? SIDE : 0))
    for (let i = 1; i < n; i++) fixed.box(foil, 2*SIDE, cap - foot, z1 - z0 - .013, i*span - width/2, (foot+cap)/2, (z1+z0+.013)/2)
    for (let col = 0; col < n; col++) {
      const x = (col + .5)*span - width/2, bottom = y + (overlay || slot ? gap/2 : 0)
      const node = new T.Group(); node.name = 'Drawer' + (list.length + 1); root.add(node)
      const parts = batch(node, low), out = span - 2*SIDE, w = out - 2*WALL
      const length = Math.min(depth - (slot ? .1 : overlay ? .07 : .05), .5), back = z1 - length
      const base = bottom + (floor ? .02 : .012), tall = Math.min(overlay ? .26 : .18, h - .046)
      const fw = span - (overlay || slot ? gap : .002)
      const g = slot ? pocket(parts, finishFront, dark, fw, h, thickness, x, bottom, z1, low)
        : overlay ? parts.box(finishFront, fw, h, thickness, x, bottom + h/2, z1 + thickness/2, .003)
        : parts.add(finishFront, panel(fw, h, thickness, x, bottom, z1))
      if (finishFront === oak) grainUv(g, 'x', list.length + 1)
      for (const s of [-1, 1]) parts.box(liner, WALL - .001, tall, length, x + s*(out/2 - WALL/2 - .0005), base + tall/2, z1 - length/2)
      for (const z of [back + WALL/2, z1 - WALL/2]) parts.box(liner, w, tall, WALL, x, base + tall/2, z)
      parts.box(liner, w, .003, length - 2*WALL, x, base + .0085, z1 - length/2)
      parts.join()
      const travel = length * (slot ? .3/.37 : overlay ? .75 : .72)
      const space = { x: [x-w/2, x+w/2], y: [base + .01, base + tall], z: [back + WALL, z1 - WALL] }
      node.userData = { travel, space }
      list.push({ node, travel, space, front: { x: [x-fw/2, x+fw/2], y: [bottom, bottom+h], z: depth/2 } })
    }
  })
  fixed.join()
  if (contents === 'games' || contents === 'both') load(list.at(-counts.at(-1)), 'games', low)
  if (contents === 'throws' || contents === 'both') load(list.at(contents === 'both' && counts.at(-1) === 1 ? -2 : -1), 'throws', low)
  const slide = (index, amount) => slideDrawer(root, index, amount)
  slide(0, open)
  const surface = { y: height, x: [-width/2, width/2], z: [z0, overlay ? z1 : depth/2] }
  const footprint = { x0: -width/2, x1: width/2, z0, z1: depth/2 }
  root.userData = { top: surface, footprint }
  return { root, drawers: list, slide, top: surface, footprint }
}
