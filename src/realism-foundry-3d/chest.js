import * as T from 'three'
import { batch, finish } from './loft-parts.js'

const FOIL = { white: 0xf4f4f1, blackBrown: 0x2b2320, grey: 0x8d9092 }
export const chestColours = Object.keys(FOIL)
// Metres. The board, the grip gap above each front, the plinth and the drawer box.
const SIDE = .015, TOP = .015, FRONT = .015, GAP = .032, PLINTH = .069, INSET = .004, WALL = .01, CHAMFER = .004

/** The height of each front from the top down, every one `step` times the one above. */
export function chestFronts({ height = .49, drawers = 2, step = 1.34 } = {}) {
  const free = height - TOP - PLINTH - drawers * GAP, parts = Array.from({ length: drawers }, (_, i) => step ** i)
  return parts.map(p => free * p / parts.reduce((a, b) => a + b))
}

// A front panel with its upper outer edge planed off, where the fingers go in.
function panel(w, h, y, z) {
  const c = CHAMFER, side = new T.Shape([[0, 0], [FRONT, 0], [FRONT, h - c], [FRONT - c, h], [0, h]].map(p => new T.Vector2(...p)))
  return new T.ExtrudeGeometry(side, { depth: w, bevelEnabled: false }).rotateY(-Math.PI/2).translate(w/2, y, z)
}

/** A chest of drawers without handles. Each front is lifted by the recessed gap above it. */
export function chest({ width = .35, depth = .4, height = .49, drawers = 2, step = 1.34, colour = 'white', open = 0, detail = 'high' } = {}) {
  const inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b
  if (!inside(width, .3, 1.2) || !inside(depth, .3, .6) || !inside(height, .35, 1.3) || !inside(step, 1, 1.6)) throw RangeError('Check size')
  if (!Number.isInteger(drawers) || !inside(drawers, 1, 7) || !inside(open, 0, 1)) throw RangeError('Check drawers')
  if (!(Object.hasOwn(FOIL, colour) || /^#[0-9a-f]{6}$/i.test(colour)) || !['low', 'high'].includes(detail)) throw RangeError('Check finish')
  const fronts = chestFronts({ height, drawers, step })
  if (fronts[0] < .08) throw RangeError('Fronts are too low. Choose fewer drawers or a taller chest')

  const low = detail === 'low', edge = .0012, hex = FOIL[colour] ?? colour
  const foil = finish('Foil', hex, .47), liner = finish('Drawer', colour === 'white' ? 0xeeeeea : 0xd9d6cf, .62)
  const root = new T.Group(); root.name = 'Chest'
  const body = new T.Group(); body.name = 'Carcass'; root.add(body)
  const z0 = -depth/2, z1 = depth/2 - FRONT, inner = width - 2*SIDE, face = z1 - INSET
  const fixed = batch(body, low)
  for (const s of [-1, 1]) fixed.box(foil, SIDE, height - TOP, z1 - z0, s*(width - SIDE)/2, (height - TOP)/2, (z0 + z1)/2, edge)
  fixed.box(foil, width, TOP, depth, 0, height - TOP/2, 0, edge)
  fixed.box(foil, inner, PLINTH, SIDE, 0, PLINTH/2, face - SIDE/2)
  fixed.box(foil, inner, .004, face - z0, 0, PLINTH - .002, (face + z0)/2)
  fixed.box(liner, inner, height - TOP - PLINTH, .003, 0, (height - TOP + PLINTH)/2, z0 + .0115)

  const list = []
  let y = height - TOP
  fronts.forEach((h, i) => {
    // The rail behind the gap closes the chest above the drawer.
    fixed.box(foil, inner, GAP + .004, SIDE, 0, y - GAP/2 - .002, face - SIDE/2)
    y -= GAP + h
    const node = new T.Group(); node.name = 'Drawer' + (i + 1); root.add(node)
    const parts = batch(node, low), out = inner, w = out - 2*WALL, length = Math.min(depth - .05, .5), back = z1 - length
    const base = y + .012, tall = Math.min(.18, h - .046)
    parts.add(foil, panel(width - .002, h, y, z1))
    for (const s of [-1, 1]) parts.box(liner, WALL - .001, tall, length, s*(out/2 - WALL/2 - .0005), base + tall/2, z1 - length/2)
    for (const z of [back + WALL/2, z1 - WALL/2]) parts.box(liner, w, tall, WALL, 0, base + tall/2, z)
    parts.box(liner, w, .003, length - 2*WALL, 0, base + .0085, z1 - length/2)
    parts.join()
    const travel = length * .72
    const space = { x: [-w/2, w/2], y: [base + .01, base + tall], z: [back + WALL, z1 - WALL] }
    node.userData = { travel, space }
    list.push({ node, travel, space, front: { y: [y, y + h], z: z1 + FRONT } })
  })
  fixed.join()
  /** Slide drawer `index` out, 0–1. */
  function slide(index, amount) {
    if (!list[index] || !inside(amount, 0, 1)) throw RangeError('Check drawer')
    list[index].node.position.z = amount * list[index].travel
  }
  slide(0, open)
  return { root, drawers: list, slide, top: { y: height, x: [-width/2, width/2], z: [z0, depth/2] },
    footprint: { x0: -width/2, x1: width/2, z0, z1: depth/2 } }
}
