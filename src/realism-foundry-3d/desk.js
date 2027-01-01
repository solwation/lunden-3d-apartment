import * as T from 'three'
import { batch, finish } from './loft-parts.js'
import { grainUv, veneer } from './veneer.js'

const TOP = { white: 0xf5f5f3, blackBrown: 0x3a2f2b, oak: 0xd7ae7d }, LEG = { white: 0xf0f0ed, black: 0x1b1c1e, grey: 0x9a9da0 }
export const deskColours = Object.keys(TOP), deskLegs = Object.keys(LEG)
const inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b

/** A plain desk: a board on four round steel legs with adjustable feet. Nothing stands on it. */
export function desk(options = {}) {
  const { width = 1.2, depth = .6, height = .74, thickness = .034, colour = 'white', legs = 'white', detail = 'high' } = options
  if (!inside(width, .6, 2) || !inside(depth, .4, 1) || !inside(height, .5, 1.1) || !inside(thickness, .018, .06)) throw RangeError('Check size')
  if (!Object.hasOwn(TOP, colour) || !Object.hasOwn(LEG, legs) || !['low', 'high'].includes(detail)) throw RangeError('Check finish')
  const low = detail === 'low', root = new T.Group(); root.name = 'Desk'
  const board = colour === 'white' ? finish('Board', TOP.white, .42) : veneer({ name: 'Board', low, color: TOP[colour], sheen: .42 })
  const steel = finish('Legs', LEG[legs], .38, .1), rubber = finish('Feet', 0x17181a, .7), parts = batch(root, low), under = height - thickness
  const top = parts.box(board, width, thickness, depth, 0, height - thickness/2, 0, .0015)
  if (colour !== 'white') grainUv(top, 'x', 3)
  const r = .02, sides = low ? 12 : 32, turned = points => new T.LatheGeometry(points.map(p => new T.Vector2(...p)), sides)
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    const x = sx*(width/2 - .07), z = sz*(depth/2 - .07)
    // The plate that is screwed to the board, and the tube under it.
    parts.add(steel, turned([[.039, under], [.039, under - .0025], [r + .003, under - .004], [r, under - .008], [r, .028], [r - .0015, .026], [0, .026]].reverse()).translate(x, 0, z))
    parts.add(rubber, turned([[0, 0], [.0185, 0], [.0205, .002], [.0205, .02], [.019, .0225], [.012, .0225], [.012, .027]]).translate(x, 0, z))
  }
  parts.join()
  const footprint = { x0: -width/2, x1: width/2, z0: -depth/2, z1: depth/2 }, surface = { y: height, x: [-width/2, width/2], z: [-depth/2, depth/2] }
  root.userData = { top: surface, footprint }
  return { root, top: surface, footprint }
}
