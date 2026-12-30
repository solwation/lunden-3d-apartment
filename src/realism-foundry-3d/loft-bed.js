import * as T from 'three'
import { timberAt, timberDefaults } from './timber.js'
import { batch, colourMap, finish, part, pixels } from './loft-parts.js'
import { bedding, setBedding } from './bedding.js'
import { furnish } from './loft-desk.js'

const centre = -.1175, deck = 1.465

// Two metres of printed MDF, with a 30 mm strip for the sawn edge at
// either end. All the shelves and the desktop are cut from the same print.
const prints = new Map()
function laminate(low) {
  if (!prints.has(low)) {
    const settings = { ...timberDefaults, fade: 0, wear: 0 }
    const map = pixels(low ? 384 : 1280, low ? 160 : 512, (u, v) => {
      const x = 2 * u - 1, y = .34 * (v - .5), end = Math.abs(x) > .97
      const drift = .003 * Math.sin(17 * x + 24 * y) + .001 * Math.sin(38 * x - 60 * y)
      const { color } = timberAt([Math.max(-.97, Math.min(.97, x)), y + drift, end ? .9895 - Math.abs(x) : .0095],
        [1.94, .3, .019, 19], settings, { end })
      const stain = .48 + .14 * Math.sin(26*u + 3*Math.sin(5*v)) * Math.cos(9*v + 5*u)
      return new T.Color(...color).multiplyScalar(stain).convertLinearToSRGB().multiplyScalar(255).toArray()
    })
    prints.set(low, map.image)
  }
  const { data, width, height } = prints.get(low)
  const map = colourMap(data.slice(), width, height)
  return finish('MDF', 0xd5b098, .54, 0, { map })
}

function woodPanel(length, thickness, width, offset = 0) {
  const box = new T.BoxGeometry(length, thickness, width)
  const { position: p, normal: n, uv } = box.attributes
  for (let i = 0; i < p.count; i++) {
    const down = thickness / 2 - p.getY(i)
    const x = n.getX(i) ? n.getX(i) * (.98 + down) : p.getX(i) + offset
    uv.setXY(i, .5 + x / 2, .5 + (p.getZ(i) + n.getZ(i) * down) / .34)
  }
  return box
}

function frame(root, low) {
  const steel = finish('Powdercoat', 0x242429, .42, .52)
  const bolt = finish('Fasteners', 0x46484a, .37, .82)
  const wood = laminate(low)
  const { add, box, rod, join } = batch(root, low)
  const [left, right, end] = [-1.1125, .8775, 1.1225]
  for (const side of [-1, 1]) {
    const z = .4625 * side
    for (const x of [left, right, end]) {
      box(steel, x === end ? .03 : .05, 1.8, .021, x, .9, side*.4605, .002)
      if (!low) for (const y of [.123, .703, 1.432, 1.745]) {
        rod(bolt, .005, [x, y, z], [x, y, side * .475])
      }
    }
    box(steel, 1.94, .058, .025, centre, deck - .029, z, .002)
    box(steel, .205, .02, .025, 1.005, 1.79, z)
    box(steel, .205, .02, .025, 1.005, 1.698, z)
    box(steel, .025, .016, .9, left, side < 0 ? .26 : .705, 0)
    rod(steel, .007, [centre + side*.095, .71, -.4625], [centre + side*.58, 1.412, -.4625])
    rod(steel, .007, [left, .705, side*.05], [left, 1.412, side*.34])
  }
  box(steel, .025, .016, .9, right, .705, 0)
  // One continuous rail curves into the ladder stile at the front opening.
  const stile = -.77, z = .461
  box(steel, .022, 1.735, .022, stile, .8675, z, .002)
  for (let n = 0; n < 5; n++) box(steel, .3065, .017, .024, -.93425, .234 + n*.256, z, .003)
  const bend = new T.TorusGeometry(.05, .011, low ? 5 : 10, low ? 6 : 12, Math.PI/2)
  add(steel, bend.rotateZ(Math.PI/2).translate(stile + .05, 1.735, z))
  rod(steel, .011, [stile + .05, 1.785, z], [right, 1.785, z])
  for (const x of [-.49, -.15, .31, .75]) rod(steel, x === -.15 || x === .75 ? .01 : .003, [x, deck, z], [x, 1.783, z])
  for (const x of [left, right, centre]) rod(steel, .009, [x, deck, -z], [x, 1.785, -z])
  for (const y of [1.53, 1.615, 1.7, 1.785]) {
    if (y < 1.785) rod(steel, .008, [stile, y, z], [right, y, z])
    rod(steel, .008, [left, y, -z], [right, y, -z])
    rod(steel, .008, [-1.1275, y, -z], [-1.1275, y, z])
  }
  rod(steel, .004, [-1.1275, deck, 0], [-1.1275, 1.785, 0])
  for (const x of [left, right]) box(steel, .04, .058, .9, x, deck - .029, 0)
  for (let i = 0; i <= 30; i++) box(steel, .027, .015, .9, centre + (i-15)*.063, deck - .0075, 0)
  box(steel, 1.94, .025, .029, centre, deck - .0275, 0)
  box(steel, 1.99, .024, .023, centre, .699, -.16)
  box(steel, 1.94, .024, .048, centre, .699, -.451)
  part(root, 'Desktop', woodPanel(1.94, .019, .3).translate(centre, .7205, -.295), wood)

  // End shelves face +X. The four fabric drawers slide out on that side.
  for (const y of [.105, .29, .478, 1.617]) {
    for (const s of [-1, 1]) box(steel, .205, .021, .024, 1.005, y, s*.4625)
    box(steel, .02, .021, .9, 1.1225, y, 0)
  }
  for (const y of [.497, 1.636]) {
    const shelf = woodPanel(.9, .017, .28, y < 1 ? -.5 : .5).rotateY(Math.PI/2).translate(.9975, y, 0)
    add(wood, shelf)
  }
  add(wood, woodPanel(.9, .014, .154).rotateX(Math.PI/2).rotateY(Math.PI/2).translate(.893, 1.722, 0))
  rod(steel, .006, [end, 1.08, -.45], [end, 1.08, .45])
  for (const s of [-1, 1]) rod(steel, .008, [.995, 1.548, s*.423], [.995, 1.628, s*.423])
  rod(bolt, .011, [.995, 1.548, -.423], [.995, 1.548, .423])
  const fibre = pixels(256, 96, (u, v) => {
    const n = Math.sin(911*u + 337*v) * 4521
    const light = 176 + (n - Math.floor(n))*79
    return [light, light, light]
  })
  const felt = finish('Felt', 0x79787b, .94, 0, { map: fibre })
  // Runners meet the drawer bases and both long rails.
  for (const y of [.1175, .3025]) {
    box(steel, .018, .016, .9, .8775, y-.008, 0)
    for (const z of [-.42, 0, .42]) box(steel, .245, .014, .04, 1, y-.007, z)
  }
  for (const z of [-.224, .224]) for (const y of [.201, .386]) {
    box(felt, .238, .167, .435, .977, y, z, .006)
    box(steel, .008, .015, .14, 1.128, y, z, .003)
    for (const s of [-1, 1]) box(steel, .028, .015, .012, 1.11, y, z+s*.064)
  }
  // A cutout texture keeps the small holes open through the sheet at both LODs.
  const holes = pixels(32, 32, (u, v) => [255, 255, 255, Math.hypot(u-.5, v-.5)<.205 ? 0 : 255])
  holes.wrapS = holes.wrapT = T.RepeatWrapping
  const panel = new T.PlaneGeometry(.205, 1.118).translate(1.005, 1.048, .462)
  const uv = panel.attributes.uv
  for (let i=0; i<uv.count; i++) uv.setXY(i, uv.getX(i)*10, uv.getY(i)*55)
  const peg = finish('Perforated', 0x292a30, .44, .54, { map: holes, alphaTest: .5, side: T.DoubleSide })
  part(root, 'Pegboard', panel, peg)
  const led = finish('LED', 0xd4efff, .32, 0, { emissive: 0x80ccff, emissiveIntensity: 1.25 })
  box(led, 1.91, .008, .015, centre, 1.403, .466)
  box(led, .011, .005, .88, 1.12, 1.604, 0)
  // Recessed strip, two round power outlets plus rectangular USB-A and oval USB-C.
  const socket = new T.Group()
  socket.name = 'Power'
  root.add(socket)
  const power = batch(socket, low)
  power.box(steel, .175, .007, .071, .47, .7335, -.396, .003)
  for (const x of [.42, .475]) {
    power.rod(bolt, .022, [x, .737, -.396], [x, .74, -.396])
    for (const s of [-1, 1]) power.rod(steel, .003, [x+s*.0095, .74, -.396], [x+s*.0095, .741, -.396])
  }
  for (const [z, w, d] of [[-.407, .015, .007], [-.387, .01, .004]]) {
    power.box(bolt, w+.003, .002, d+.003, .53, .738, z, .0015)
    power.box(steel, w, .001, d, .53, .7395, z, .0015)
  }
  power.join()
  join()
}

// Accumulate the mesh transforms up to the furniture, excluding the host's
// translation, rotation and floor offset. Project the whole device, even lids.
function bounds(root, object) {
  const box = new T.Box3()
  object.traverseVisible(mesh => {
    if (!mesh.isMesh) return
    const toBed = new T.Matrix4()
    for (let part = mesh; part !== root; part = part.parent) {
      part.updateMatrix()
      toBed.premultiply(part.matrix)
    }
    mesh.geometry.computeBoundingBox()
    box.union(mesh.geometry.boundingBox.clone().applyMatrix4(toBed))
  })
  if (box.isEmpty()) return null
  const { min, max } = box
  return { x0: min.x, x1: max.x, z0: min.z, z1: max.z, y: max.y }
}

// Split a free rectangle into disjoint strips around an occupied footprint.
function without(r, occupied) {
  const x0 = Math.max(r.x0, occupied.x0), x1 = Math.min(r.x1, occupied.x1)
  const z0 = Math.max(r.z0, occupied.z0), z1 = Math.min(r.z1, occupied.z1)
  if (x1 <= x0 || z1 <= z0) return [r]
  return [
    { ...r, x1: x0 }, { ...r, x0: x1 },
    { ...r, x0, x1, z1: z0 }, { ...r, x0, x1, z0: z1 },
  ].filter(a => a.x1 > a.x0 && a.z1 > a.z0)
}

/** Refresh after hiding or removing an accessory, including on a loaded GLB. */
export function loftDesk(root) {
  const bed = root.getObjectByName('LoftBed')
  const desktop = bounds(bed, bed.getObjectByName('Desktop'))
  const items = bed.getObjectByName('DeskItems')
  const occupied = [bed.getObjectByName('Power'), ...(items?.visible ? items.children : [])]
    .map(item => bounds(bed, item)).filter(Boolean)
  const surfaces = occupied.reduce((free, footprint) => free.flatMap(r => without(r, footprint)), [desktop])
  Object.assign(bed.userData, { desktop, surfaces })
  return { desktop, occupied, surfaces }
}

export { setBedding }

export function loftBed({
  mattress = .12, bedding: state = 'made', duvetCover, pillowcase, computer = 'none', lamp = 'none',
  books = 'none', headphones = 'none', detail = 'high'
} = {}) {
  if (!Number.isFinite(mattress) || mattress < .1 || mattress > .15) throw RangeError('Check mattress')
  if (!['low', 'high'].includes(detail) || !['none', 'laptop', 'desktop'].includes(computer) ||
      !['none', 'table'].includes(lamp) || !['none', 'stack'].includes(books) ||
      !['none', 'stand'].includes(headphones)) throw RangeError('Check desk and detail')
  const root = new T.Group()
  root.name = 'LoftBed'
  frame(root, detail === 'low')
  bedding(root, centre, deck, mattress, detail === 'low', { duvetCover, pillowcase, bedding: state })
  const items = furnish(root, { computer, lamp, books, headphones, detail }, bounds(root, root.getObjectByName('Desktop')))
  const { desktop } = loftDesk(root)
  return { root, items, desktop, setBedding: value => setBedding(root, value) }
}
