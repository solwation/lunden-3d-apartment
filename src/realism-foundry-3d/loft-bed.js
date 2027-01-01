import * as T from 'three'
import { timberAt, timberDefaults } from './timber.js'
import { batch, colourMap, finish, metric, part, pixels, sweep } from './loft-parts.js'
import { noise, textileTangents } from './finishes.ts'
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

// Powder coat: the slight orange peel of paint that was baked on. Its texture repeats every 5 cm.
function powder(name, color, roughness, metalness) {
  const size = 128, height = new Float32Array(size * size)
  // Whole waves in both directions, so that the sheet meets itself.
  const waves = Array.from({ length: 26 }, (_, i) => {
    const turn = i * 2.399, k = 9 + (i * 7) % 15
    return [Math.round(k * Math.cos(turn)), Math.round(k * Math.sin(turn)), i * i]
  })
  for (let i = 0; i < height.length; i++) for (const [a, b, shift] of waves) height[i] += Math.sin(2 * Math.PI * (a * (i % size) + b * Math.floor(i / size)) / size + shift)
  const at = (x, y) => height[(y + size) % size * size + (x + size) % size], n = new T.Vector3()
  const map = pixels(size, size, (u, v) => {
    const x = Math.floor(u * size), y = Math.floor(v * size)
    n.set(.007 * (at(x - 1, y) - at(x + 1, y)), .007 * (at(x, y - 1) - at(x, y + 1)), 1).normalize()
    return [127.5 + 127.5 * n.x, 127.5 + 127.5 * n.y, 127.5 + 127.5 * n.z]
  })
  map.colorSpace = T.NoColorSpace
  map.wrapS = map.wrapT = T.RepeatWrapping
  const material = finish(name, color, roughness, metalness, { normalMap: map })
  material.userData.tile = .05
  return material
}

// A flattened bead of weld round a tube of radius r. Its wide end lies on the other part.
function bead(r, from, to) {
  const a = new T.Vector3(...from), axis = new T.Vector3(...to).sub(a), long = axis.length(), points = []
  for (const [out, k] of [[.0034, 0], [.0027, .45], [0, 1]]) points.push(new T.Vector2(r + out, k * long))
  const g = new T.LatheGeometry(points, 12), { position: p } = g.attributes
  for (let i = 0; i < p.count; i++) {
    const turn = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + .045 * Math.sin(5 * turn + 900 * (a.x + a.y)) + .03 * Math.sin(3 * turn)
    if (i % 3 < 2) p.setXYZ(i, p.getX(i) * k, p.getY(i), p.getZ(i) * k)
  }
  g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), axis.normalize())).translate(...a)
  // Filed flush at the outside, so that the bed keeps its measurements.
  for (let i = 0; i < p.count; i++) p.setXYZ(i, Math.max(p.getX(i), -1.1374), p.getY(i), T.MathUtils.clamp(p.getZ(i), -.4749, .4749))
  g.computeVertexNormals()
  return metric(g, .05)
}

// A button-head screw with its hexagon socket, standing on Y = 0.
function screw() {
  const points = [[.0075, 0], [.0072, .0017], [.0054, .0034], [.0034, .004], [.0034, .004], [.0031, .0012], [.0031, .0012], [1e-5, .001]]
  return new T.LatheGeometry(points.map(([x, y]) => new T.Vector2(x, y)), 12)
}

// Grey felt pressed from light and dark fibres. It repeats every 16 cm.
function melange() {
  const size = 256, light = new Float32Array(size * size).fill(.8), random = noise(218)
  for (let n = 0; n < 15000; n++) {
    let x = random() * size, y = random() * size, turn = random() * 2 * Math.PI
    const tone = (random() - .5) * .2
    for (let k = 0; k < 12; k++) {
      const i = (Math.floor(y) & 255) * size + (Math.floor(x) & 255)
      light[i] += tone * (1 - Math.abs(k / 6 - 1))
      turn += (random() - .5) * .2
      x += Math.cos(turn); y += Math.sin(turn)
    }
  }
  const map = pixels(size, size, (u, v) => Array(3).fill(255 * Math.min(1, Math.max(.35, light[Math.floor(v * size) * size + Math.floor(u * size)]))))
  map.wrapS = map.wrapT = T.RepeatWrapping
  return map
}

function frame(root, low) {
  const steel = low ? finish('Powdercoat', 0x242429, .42, .52) : powder('Powdercoat', 0x242429, .46, .4)
  const bolt = finish('Fasteners', 0x46484a, .37, .82)
  const wood = laminate(low)
  const { add, box, rod, join } = batch(root, low)
  const [left, right, end] = [-1.1125, .8775, 1.1225]
  const cap = finish('Plastic', 0x17181b, .72)
  // A round bead where a tube meets the face of another part, seen only close up.
  const weld = (r, from, to) => low || add(steel, bead(r, from, to))
  const seam = (from, to) => low || rod(steel, .0026, from, to, 6)
  for (const side of [-1, 1]) {
    const z = .4625 * side
    for (const x of [left, right, end]) {
      const wide = x === end ? .03 : .05
      if (low) box(steel, wide, 1.8, .021, x, .9, side*.4605, .002)
      else {
        // The tube is closed by a plastic plug at the top and stands on another.
        box(steel, wide, 1.782, .021, x, .903, side*.4605, .002)
        box(cap, wide - .002, .0065, .019, x, 1.79675, side*.4605, .002)
        box(cap, wide, .0125, .024, x, .00625, side*.4605, .003)
        for (const y of [.123, .703, 1.432, 1.745]) add(bolt, screw().rotateX(side * Math.PI / 2).translate(x, y, side * .471))
      }
    }
    box(steel, 1.94, .058, .025, centre, deck - .029, z, .002)
    box(steel, .205, .02, .025, 1.005, 1.79, z)
    box(steel, .205, .02, .025, 1.005, 1.698, z)
    box(steel, .025, .016, .9, left, side < 0 ? .26 : .705, 0)
    rod(steel, .007, [centre + side*.095, .71, -.4625], [centre + side*.58, 1.412, -.4625])
    rod(steel, .007, [left, .705, side*.05], [left, 1.412, side*.34])
    for (const s of [-1, 1]) seam([centre + s*.971, deck - .058, side*.4715], [centre + s*.971, deck, side*.4715])
    for (const y of [1.79, 1.698]) for (const x of [.9015, 1.1085]) seam([x, y - .01, side*.4715], [x, y + .01, side*.4715])
    weld(.007, [centre + side*.5655, 1.3942, -.4625], [centre + side*.5606, 1.387, -.4625])
    weld(.007, [centre + side*.0975, .7136, -.4625], [centre + side*.1024, .7207, -.4625])
  }
  box(steel, .025, .016, .9, right, .705, 0)
  // One continuous rail curves into the ladder stile at the front opening.
  const stile = -.77, z = .461
  box(steel, .022, low ? 1.735 : 1.725, .022, stile, low ? .8675 : .8725, z, .002)
  if (!low) box(cap, .024, .0125, .024, stile, .00625, z, .003)
  for (let n = 0; n < 5; n++) {
    const y = .234 + n*.256
    box(steel, .3065, .017, .024, -.93425, y, z, .003)
    for (const x of [-1.0875, -.781]) for (const s of [-1, 1]) seam([x, y + s*.0085, z - .011], [x, y + s*.0085, z + .0115])
  }
  weld(.011, [stile, 1.735, z], [stile, 1.741, z])
  const bend = new T.TorusGeometry(.05, .011, low ? 5 : 10, low ? 6 : 12, Math.PI/2)
  add(steel, bend.rotateZ(Math.PI/2).translate(stile + .05, 1.735, z))
  rod(steel, .011, [stile + .05, 1.785, z], [low ? right : right - .02, 1.785, z])
  weld(.011, [right - .025, 1.785, z], [right - .031, 1.785, z])
  for (const x of [-.49, -.15, .31, .75]) rod(steel, x === -.15 || x === .75 ? .01 : .003, [x, deck, z], [x, 1.783, z])
  for (const x of [left, right, centre]) rod(steel, .009, [x, deck, -z], [x, 1.785, -z])
  for (const y of [1.53, 1.615, 1.7, 1.785]) {
    if (y < 1.785) rod(steel, .008, [stile, y, z], [right, y, z])
    rod(steel, .008, [left, y, -z], [right, y, -z])
    rod(steel, .008, [-1.1275, y, -z], [-1.1275, y, z])
    if (low) continue
    if (y < 1.785) for (const [x, s] of [[stile + .011, 1], [right - .025, -1]]) weld(.008, [x, y, z], [x + s*.005, y, z])
    for (const [x, s] of [[left + .025, 1], [right - .025, -1]]) weld(.008, [x, y, -z], [x + s*.005, y, -z])
    for (const s of [-1, 1]) weld(.008, [-1.1275, y, s*.45], [-1.1275, y, s*.445])
    // The uprights cross the rails. Each crossing is welded above and below.
    const under = y < 1.785 ? .0065 : .0095
    for (const [x, at, r] of [[-.49, z, .003], [-.15, z, .01], [.31, z, .003], [.75, z, .01], [centre, -z, .009]]) {
      for (const s of y < 1.785 ? [-1, 1] : [-1]) weld(r, [x, y + s*(r < .008 ? under : .004), at], [x, y + s*(under + .0055), at])
    }
    for (const s of y < 1.785 ? [-1, 1] : [-1]) weld(.004, [-1.1275, y + s*.0065, 0], [-1.1275, y + s*.0115, 0])
  }
  for (const [x, at, r] of [[-.49, z, .003], [-.15, z, .01], [.31, z, .003], [.75, z, .01], [centre, -z, .009], [-1.1275, 0, .004]]) weld(r, [x, deck, at], [x, deck + .006, at])
  rod(steel, .004, [-1.1275, deck, 0], [-1.1275, 1.785, 0])
  for (const x of [left, right]) box(steel, .04, .058, .9, x, deck - .029, 0)
  for (let i = 0; i <= 30; i++) box(steel, .027, .015, .9, centre + (i-15)*.063, deck - .0075, 0)
  box(steel, 1.94, .025, .029, centre, deck - .0275, 0)
  box(steel, 1.99, .024, .023, centre, .699, -.16)
  box(steel, 1.94, .024, .048, centre, .699, -.451)
  part(root, 'Desktop', woodPanel(1.94, .019, .3).translate(centre, .7205, -.295), wood)

  const thread = finish('Thread', 0x8d8c8a, .9)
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
  const fibre = low ? pixels(256, 96, (u, v) => {
    const n = Math.sin(911*u + 337*v) * 4521
    const light = 176 + (n - Math.floor(n))*79
    return [light, light, light]
  }) : melange()
  const felt = finish('Felt', 0x79787b, .94, 0, { map: fibre })
  // Runners meet the drawer bases and both long rails.
  for (const y of [.1175, .3025]) {
    box(steel, .018, .016, .9, .8775, y-.008, 0)
    for (const z of [-.42, 0, .42]) box(steel, .245, .014, .04, 1, y-.007, z)
  }
  for (const z of [-.224, .224]) for (const y of [.201, .386]) {
    if (low) {
      box(felt, .238, .167, .435, .977, y, z, .006)
      box(steel, .008, .015, .14, 1.128, y, z, .003)
      for (const s of [-1, 1]) box(steel, .028, .015, .012, 1.11, y, z+s*.064)
      continue
    }
    // Folded felt over card: a soft box with a bound rim and a stitched front.
    const front = sweep(.435, .167, .012, [[0, -.119], [.0006, .02], [0, .104], [.002, .112], [.008, .1168], [.02, .1186], [.06, .1195]])
    const place = g => g.rotateZ(-Math.PI / 2).rotateX(Math.PI / 2).translate(.977, y, z)
    add(felt, metric(place(front), .16))
    add(felt, metric(place(sweep(.438, .012, .004, [[0, -.119], [0, .117], [.003, .1205]], { corner: 2 })).translate(0, .0785, 0), .16))
    for (let i = 0; i < 30; i++) box(thread, .0012, .0011, .0085, 1.0965, y + .0665, z + (i - 14.5)*.0138)
    add(steel, metric(new T.CapsuleGeometry(.0055, .129, 4, 10).rotateX(Math.PI / 2).translate(1.1265, y, z), .05))
    for (const s of [-1, 1]) {
      rod(steel, .004, [1.094, y, z + s*.056], [1.1265, y, z + s*.056])
      add(steel, metric(new T.CylinderGeometry(.0085, .0095, .0024, 16).rotateZ(-Math.PI / 2).translate(1.0975, y, z + s*.056), .05))
    }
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
  if (!low) root.traverse(({ material, geometry }) => { if (material?.normalMap) textileTangents(geometry, 0) })
}

// Accumulate the mesh transforms up to the furniture, excluding the host's
// translation, rotation and floor offset. Project the whole device, even lids.
function bounds(root, object) {
  const box = new T.Box3()
  object.traverseVisible(mesh => {
    // A cable runs behind the worktop and takes no room on it.
    if (!mesh.isMesh || mesh.name === 'Cable') return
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
