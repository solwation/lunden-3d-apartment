import * as T from 'three'
import { batch, finish } from './loft-parts.js'
import { grainUv, veneer } from './veneer.js'

const WOOD = { blackBrown: 0x382e29, white: 0xf4f4f1, oak: 0xd7ae7d }
export const bookcaseColours = Object.keys(WOOD)
// The boards of the frames, how deep a post is, the shelves, the thin backs, and the rails at the top and below the lowest shelf.
const SIDE = .018, POST = .057, SHELF = .016, BACK = .004, RAIL = .057, TOP = .13, LOW = .125
const inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b

/** An open bookcase between two ladder frames. Returns the root and the place above every shelf, from the floor up. */
export function bookcase(options = {}) {
  const { width = .62, depth = .24, height = 1.65, shelves = 5, backs = 'ends', colour = 'blackBrown', detail = 'high' } = options
  if (!inside(width, .35, 1.2) || !inside(depth, .18, .45) || !inside(height, .9, 2.4)) throw RangeError('Check size')
  if (!Number.isInteger(shelves) || !inside(shelves, 2, 8)) throw RangeError('Check shelves')
  if (!['ends', 'all', 'none'].includes(backs) || !Object.hasOwn(WOOD, colour) || !['low', 'high'].includes(detail)) throw RangeError('Check finish')
  const step = (height - TOP - LOW)/(shelves - 1)
  if (step < .15) throw RangeError('Allow at least 15 cm per shelf. Choose fewer shelves or a taller bookcase')
  const low = detail === 'low', edge = .0012, root = new T.Group(); root.name = 'Bookcase'
  const wood = colour === 'white' ? finish('Wood', WOOD.white, .47) : veneer({ name: 'Wood', low, color: WOOD[colour], sheen: .42 })
  // Foil has fainter grain than veneer. Each wood owns its map.
  if (wood.map) { const { data } = wood.map.image; for (let i = 0; i < data.length; i++) data[i] += (255 - data[i])*(colour === 'oak' ? .27 : .6) }
  const metal = finish('Screws', 0xb9bbbc, .35, .9), parts = batch(root, low), inner = width - 2*SIDE
  let sheet = 0
  const board = (w, h, d, x, y, z, along, radius = edge) => {
    const g = parts.box(wood, w, h, d, x, y, z, radius)
    return colour === 'white' ? g : grainUv(g, along, ++sheet)
  }
  const tops = Array.from({ length: shelves }, (_, i) => LOW + i*step)
  for (const s of [-1, 1]) {
    const x = s*(width - SIDE)/2
    for (const t of [-1, 1]) board(SIDE, height, POST, x, height/2, t*(depth - POST)/2, 'y')
    // The rails lie a hair inside the faces of the posts, so that the joints show.
    for (const y of [height - RAIL/2, LOW - SHELF - RAIL/2 + .012]) board(SIDE - .0016, RAIL, depth - 2*POST + .002, x, y, 0, 'z', 0)
    // Two screws hold each end of a shelf, one in each post.
    for (const y of tops) for (const t of [-1, 1]) {
      const g = new T.CylinderGeometry(.0042, .0042, .0016, low ? 6 : 16)
      parts.add(metal, g.rotateZ(Math.PI/2).translate(s*width/2, y - SHELF/2, t*(depth/2 - POST/2)))
    }
  }
  for (const y of tops) board(inner, SHELF, depth - .006, 0, y - SHELF/2, 0, 'x')
  const z = -depth/2 + .012
  for (let i = 0; i < shelves - 1; i++) {
    if (backs === 'none' || (backs === 'ends' && i && i < shelves - 2)) continue
    const from = tops[i], room = step - SHELF
    // The upper back is two boards, with the joint a little above the middle.
    const split = backs === 'ends' && shelves > 2 && i === shelves - 2 ? .56 : 1
    board(inner, room*split, BACK, 0, from + room*split/2, z, 'x', 0)
    // The upper one lies half a millimetre further back.
    if (split < 1) board(inner, room*(1 - split), BACK, 0, from + room*(1 + split)/2, z - .0005, 'x', 0)
  }
  parts.join()
  const footprint = { x0: -width/2, x1: width/2, z0: -depth/2, z1: depth/2 }
  const places = tops.map((y, i) => ({ y, x: [-inner/2, inner/2], z: [z + BACK/2, depth/2 - .003], room: i < shelves - 1 ? step - SHELF : Infinity }))
  root.userData = { footprint, shelves: places.map(({ room, ...place }) => ({ ...place, room: Number.isFinite(room) ? room : null })) }
  return { root, shelves: places, footprint }
}
