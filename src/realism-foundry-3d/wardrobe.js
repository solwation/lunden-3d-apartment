import * as T from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { batch, finish, part } from './loft-parts.js'
import { onHanger } from './hangers.js'

const boards = { white: 0xf3f2ed, moss: 0x68776b, ink: 0x344351 }
const t = .018, lowShelf = .44
const sides = [-1, 1]
const cuts = ['jacket', 'dress', 'skirt', 'trousers', 'tee', 'shirt', 'coat', 'tee']
const colours = [0x30374a, 0x916573, 0xa45536, 0x947d63, 0xe9ddd2, 0x6096ae, 0x485644, 0xd5a343]
const unit = v => Number.isFinite(v) && v >= 0 && v <= 1

/** Open either leaf on a live wardrobe or on the root loaded from a GLB. */
export function openWardrobe(root, { left, right }) {
  if ([left, right].some(v => v !== undefined && !unit(v))) throw RangeError('Check door opening')
  if (left !== undefined) root.getObjectByName('LeftDoor').rotation.set(0, -left * Math.PI * .55, 0)
  if (right !== undefined) root.getObjectByName('RightDoor').rotation.set(0, right * Math.PI * .55, 0)
}

function baskets(body, wire, width, depth) {
  const w = width / 2 - .03, d = depth - .06
  for (const s of sides) for (const base of [.086, .257]) {
    const x = s * width / 4, z = -.016
    for (const side of sides) {
      body.box(wire, w, .008, .008, x, base + .146, z + side * (d / 2 - .004))
      body.box(wire, .008, .008, d, x + side * (w / 2 - .004), base + .146, z)
      // Each rim bears on a runner fixed to the side or to the central stile.
      const reach = side === s ? .015 : .006
      body.box(wire, reach + .006, .012, d, x + side * (w / 2 + (reach - .006) / 2), base + .136, z)
    }
    body.box(wire, w, .03, .006, x, base + .103, z + d / 2)
    // Each run continues up both sides, meeting the rim.
    for (let i = -w / 2 + .012; i < w / 2; i += .035) {
      body.box(wire, .0025, .0025, d, x + i, base, z)
      for (const e of sides) body.box(wire, .0025, .146, .0025, x + i, base + .073, z + e * (d / 2 - .002))
    }
    for (let i = -d / 2 + .012; i < d / 2; i += .035) {
      body.box(wire, w, .0025, .0025, x, base + .002, z + i)
      for (const e of sides) body.box(wire, .0025, .146, .0025, x + e * (w / 2 - .002), base + .073, z + i)
    }
  }
}

function foldedThings(body, width, shelf, low) {
  const dye = colours.map((c, i) => finish('Knit' + i, c, .89))
  const quarter = width / 4, rubber = finish('Rubber', 0x26272e, .82)
  // Freestanding pairs face the back, showing the opening at each heel.
  function shoes(x, y, colour) {
    for (const s of sides) {
      const centre = x + s * .054
      body.box(rubber, .092, .014, .25, centre, y + .007, .01, .006)
      body.box(colour, .087, .055, .15, centre, y + .036, .055, .019)
      body.add(colour, new T.SphereGeometry(1, low ? 8 : 16, 8, 0, Math.PI * 2, 0, Math.PI / 2)
        .scale(.043, .04, .084).translate(centre, y + .014, -.031))
      body.box(rubber, .061, .005, .077, centre, y + .063, .073, .002)
      if (!low) for (let i = 0; i < 3; i++)
        body.rod(dye[4], .002, [centre - .024, y + .064, i * .012], [centre + .024, y + .064, i * .012])
    }
  }
  for (const s of sides) {
    const x = s * quarter
    for (let i = 0; i < (s < 0 ? 3 : 2); i++) {
      const px = x + (s > 0 ? -.084 : 0) + .005 * Math.sin(i * 4)
      body.box(dye[(s + 1) * 2 + i], .202, .051, .28, px, shelf + .026 + .052 * i, .007, .024)
    }
    shoes(x, lowShelf, s < 0 ? dye[4] : dye[0])
    for (let i = 0; i < 3; i++) for (let j = 0; j < 4; j++)
      body.add(dye[(i + 2 * j) % 8], new T.CapsuleGeometry(.029, .042, 3, 8)
        .rotateX(Math.PI / 2).translate(x + .081 * (i - 1), .119, -.016 + (j - 1.5) * .112))
  }
  shoes(-quarter, .261, dye[5])
  body.box(dye[3], .27, .033, .31, quarter, .278, -.016, .012)
  for (const s of sides) body.box(dye[4], .02, .003, .31, quarter + .08 * s, .295, -.016)
  // A soft cap with a projecting peak sits beside the short stack.
  const x = width / 2 - .084
  body.add(dye[0], new T.SphereGeometry(.078, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2)
    .scale(1, .77, 1).translate(x, shelf, 0))
  body.add(dye[0], new T.CylinderGeometry(.07, .07, .006, 16).scale(1, 1, .76).translate(x, shelf + .003, .061))
}

/** Metres, centre of footprint, front towards +Z. Leaves hinge at their outer front corners. */
export function wardrobe({ width = .8, depth = .57, height = 1.81, board = 'white',
  left = 0, right = 0, contents = 'full', detail = 'high' } = {}) {
  for (const [v, min, max] of [[width, .8, 1.2], [depth, .56, .7], [height, 1.81, 2.3]])
    if (!Number.isFinite(v) || v < min || v > max) throw RangeError('Check wardrobe size')
  if (!Object.hasOwn(boards, board) || !unit(left) || !unit(right) ||
      !['full', 'empty'].includes(contents) || !['high', 'low'].includes(detail)) throw RangeError('Check wardrobe options')
  const root = new T.Group(), low = detail === 'low'
  root.name = 'Wardrobe'
  const body = batch(root, low), sheet = finish('Lacquer', boards[board], .48)
  const wire = finish('Enamel', 0xd7d8d6, .48, .24), steel = finish('Steel', 0xaaa9a5, .32, .76)
  const inside = width - 2 * t, d = depth - t - .006, z = -.006, shelf = height - .26, rail = shelf - .06
  body.box(sheet, width, height, .006, 0, height / 2, .003 - depth / 2)
  for (const s of sides) body.box(sheet, t, height, d, s * (width - t) / 2, height / 2, z, .002)
  for (const y of [height, .078, shelf, lowShelf])
    body.box(sheet, inside, t, d - .01, 0, y - t / 2, z - .005, .002)
  body.box(sheet, inside, .06, t, 0, .03, depth / 2 - t - .03, .002)
  body.rod(steel, .012, [-inside / 2, rail, z], [inside / 2, rail, z])
  for (const s of sides) {
    const door = new T.Group(), leaf = batch(door, low), w = width / 2 - .003
    door.name = s < 0 ? 'LeftDoor' : 'RightDoor'
    door.position.set(s * width / 2, 0, depth / 2)
    leaf.box(sheet, w, height - .006, t, -s * w / 2, height / 2, -t / 2, .004)
    leaf.rod(steel, .008, [-s * (w - .045), 1, 0], [-s * (w - .045), 1, .016])
    leaf.rod(sheet, .015, [-s * (w - .045), 1, .016], [-s * (w - .045), 1, .026])
    body.rod(steel, .021, [s * inside / 2, rail, z], [s * (inside / 2 - .012), rail, z])
    for (const y of [.23, height / 2, height - .23]) {
      leaf.box(steel, .04, .027, .005, -s * .038, y, -t - .0025, .002)
    }
    leaf.join()
    root.add(door)
  }
  body.box(sheet, t, lowShelf - t - .078, d - .045, 0, (lowShelf - t + .078) / 2, z - .012, .002)
  baskets(body, wire, inside, d)
  if (contents === 'full') {
    foldedThings(body, inside, shelf, low)
    const clothes = cuts.map((kind, i) => onHanger(kind, colours[i], .75, detail)
      .rotateY(((i * 37) % 5 - 2) * .012).translate((inside - .08) * ((i + .5) / cuts.length - .5), rail, z))
    part(root, 'Clothes', mergeGeometries(clothes), finish('Cloth', 0xffffff, .88, 0, { vertexColors: true, side: T.DoubleSide }))
  }
  body.join()
  root.userData.rail = { x0: -inside / 2, x1: inside / 2, y: rail, z, radius: .012 }
  openWardrobe(root, { left, right })
  return { root, open: values => openWardrobe(root, values) }
}
