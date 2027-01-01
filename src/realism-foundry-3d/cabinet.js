import * as T from 'three'
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
import { batch, finish } from './loft-parts.js'
import { grainUv, VENEER, veneer } from './veneer.js'

const WOOD = { oak: 0xc69c6b, darkOak: 0x675139, white: 0xf4f4f1 }
export const cabinetColours = Object.keys(WOOD)
// Oak is cut for narrow, straight lines: closer across than the walnut the picture was drawn for.
const GRAIN = [.7/VENEER[0], 2.7/VENEER[1]]
// The upright edges round each opening, the boards, a door and its frame, how far two doors overlap, and the glides under the plinth.
const SIDE = .0285, TOP = .019, SHELF = .018, BACK = .004, DOOR = .018, FRAME = .054, OVERLAP = .045, GLIDE = .004
const inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b

const block = (w, h) => new T.Shape([[-w/2, -h/2], [w/2, -h/2], [w/2, h/2], [-w/2, h/2]].map(p => new T.Vector2(...p)))
/** An upright oval where the fingers go, as a hole in the front layer of a door. */
function grip(shape, x, low) {
  const r = .009, half = .05 - r, hole = new T.Path()
  hole.absarc(x, half, r, 0, Math.PI)
  hole.absarc(x, -half, r, Math.PI, 2*Math.PI)
  shape.holes.push(hole)
  return depth => mergeVertices(new T.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: low ? 3 : 8 }))
}

/** Open one part of a live cabinet or a reloaded GLB by its name, such as Door2 or Drawer1. */
export function openPart(root, name, amount) {
  const node = root.getObjectByName(name), { closed, travel, swing, out } = node?.userData ?? {}
  if (!(travel || swing || out) || !inside(amount, 0, 1)) throw RangeError('Check part')
  if (swing) node.rotation.set(0, amount*swing, 0)
  else if (out) node.position.z = amount*out
  else node.position.x = closed + amount*travel
}
/** Open one door, by sliding or on its hinges. The index starts at zero, from the left. */
export function slideDoor(root, index, amount) { openPart(root, 'Door' + (index + 1), amount) }

// Hinged doors. Flush ones lie in the body and open with a push. Cover ones hide its edges and have a cut for the hand.
// Shadow ones have a raised edge, and lie between a top and a bottom with a dark gap to each.
const BOARD = .018, GAP = .0025, LEG = .019, SWING = 1.7, REVEAL = .006, RIM = .011, CUT = { deep: .016, high: .16, round: .012 }

/** A door with a cut in the middle of one upright edge. */
function notched(w, h, side, low) {
  const { deep, high, round } = CUT, x = side*w/2, shape = new T.Shape(), q = low ? 1 : 4
  shape.moveTo(-x, -h/2); shape.lineTo(x, -h/2); shape.lineTo(x, -high/2)
  shape.lineTo(x - side*(deep - round), -high/2)
  shape.quadraticCurveTo(x - side*deep, -high/2, x - side*deep, -high/2 + round)
  shape.lineTo(x - side*deep, high/2 - round)
  shape.quadraticCurveTo(x - side*deep, high/2, x - side*(deep - round), high/2)
  shape.lineTo(x, high/2); shape.lineTo(x, h/2); shape.lineTo(-x, h/2); shape.closePath()
  return mergeVertices(new T.ExtrudeGeometry(shape, { depth: DOOR, bevelEnabled: false, curveSegments: q }))
}

/** A low cabinet in sections side by side, each behind a pair of sliding doors or one hinged door. Returns the root, the doors, the drawers and the shelves. */
export function cabinet(options = {}) {
  const { width = 2.451, depth = .37, height = 1.2, doors = 'wood,glass,wood', shelves = 2, plinth = .095, opening = 'slide', base = 'plinth', look = 'flush', hinges = '', shares = '', bare = 0, colour = 'oak', detail = 'high' } = options
  if (!inside(width, .6, 3.6) || !inside(depth, .28, .6) || !inside(height, .6, 2.2) || !inside(plinth, .04, .3)) throw RangeError('Check size')
  if (base !== 'plinth' && opening === 'slide') throw RangeError('Legs need opening: hinge')
  if (!['slide', 'hinge'].includes(opening) || !['plinth', 'legs', 'squareLegs'].includes(base)) throw RangeError('Check opening and base')
  if (!['flush', 'cover', 'shadow'].includes(look) || (look !== 'flush' && opening === 'slide')) throw RangeError('cover and shadow need opening: hinge')
  if (typeof doors !== 'string' || !/^(wood|glass|open|drawers)(,(wood|glass|open|drawers)){0,3}$/.test(doors)) throw RangeError('Use one of wood, glass, open or drawers per section, e.g. wood,glass,wood')
  if (opening === 'slide' && /open|drawers/.test(doors)) throw RangeError('open and drawers need opening: hinge')
  if (!Number.isInteger(shelves) || !inside(shelves, 0, 5)) throw RangeError('Check shelves')
  if (!Object.hasOwn(WOOD, colour) || !['low', 'high'].includes(detail)) throw RangeError('Check finish')
  const kinds = doors.split(','), section = width/kinds.length, open = section - 2*SIDE, hinge = opening === 'hinge'
  if (typeof hinges !== 'string' || (hinges && (!/^[lr]+$/.test(hinges) || hinges.length !== kinds.length))) throw RangeError('Use l or r per section, e.g. lrr')
  if (!Number.isInteger(bare) || !inside(bare, 0, kinds.length)) throw RangeError('bare is the number of a section without shelves, or 0')
  if (typeof shares !== 'string' || (shares && (!hinge || !/^\d+(,\d+){0,3}$/.test(shares) || shares.split(',').length !== kinds.length))) throw RangeError('Use one whole number per section, e.g. 2,3, with opening: hinge')
  const split = shares ? shares.split(',').map(Number) : kinds.map(() => 1), whole = split.reduce((a, b) => a + b)
  if (hinge ? !split.every(part => inside(width*part/whole, .3, .9)) : !inside(section, .6, 1.2)) throw RangeError(hinge ? 'Each section needs 30 to 90 cm' : 'Each section needs 60 to 120 cm')
  const low = detail === 'low', edge = .0009, root = new T.Group(); root.name = 'Cabinet'
  const wood = colour === 'white' ? finish('Wood', WOOD.white, .47) : veneer({ name: 'Wood', low, color: WOOD[colour], sheen: .5 })
  if (wood.map) { const { data } = wood.map.image; for (let i = 0; i < data.length; i++) data[i] += (255 - data[i])*.5 }
  const glass = new T.MeshPhysicalMaterial({ name: 'Glass', color: 0xeef4f1, roughness: .04, transparent: true, opacity: .16, depthWrite: false, side: T.DoubleSide })
  const plastic = finish('Glides', 0x3a3a38, .6), dark = finish('Shadow gap', 0x2a211a, .9), parts = batch(root, low)
  let sheet = 0
  const grain = (g, along) => colour === 'white' ? g : grainUv(g, along, ++sheet, GRAIN)
  const board = (to, w, h, d, x, y, z, along, radius = edge) => grain(to.box(wood, w, h, d, x, y, z, radius), along)

  const places = [], hung = [], drawers = []
  // A door in its own frame. Its middle is at x, and its back at z = 0. side is where the grip is.
  function leaf(node, kind, wide, high, side, x = 0, z = 0) {
    const on = batch(node, low), at = side*(wide/2 - .03), thin = .01
    const add = (g, along) => on.add(wood, grain(g, along).translate(x, 0, z)), flat = (w, h, d, px, py, pz, along, radius) => board(on, w, h, d, px, py, pz, along, radius).translate(x, 0, z)
    if (look === 'shadow' && kind === 'wood') framed(flat, wide, high)
    else if (look === 'cover' && kind === 'wood') add(notched(wide, high, side, low), wide > high ? 'x' : 'y')
    else if (hinge && kind === 'wood') flat(wide, high, DOOR, 0, 0, DOOR/2, 'y', edge)
    else if (kind === 'wood') {
      add(grip(block(wide, high), at, low)(thin).translate(0, 0, DOOR - thin), 'y')
      flat(wide, high, DOOR - thin, 0, 0, (DOOR - thin)/2, 'y', 0)
    } else {
      const stile = side*(wide - FRAME)/2, clear = wide - 2*FRAME
      if (hinge) flat(FRAME, high, DOOR, stile, 0, DOOR/2, 'y', edge)
      else {
        add(grip(block(FRAME, high), at - stile, low)(thin).translate(stile, 0, DOOR - thin), 'y')
        flat(FRAME, high, DOOR - thin, stile, 0, (DOOR - thin)/2, 'y', 0)
      }
      flat(FRAME, high, DOOR, -stile, 0, DOOR/2, 'y', edge)
      for (const e of [-1, 1]) flat(clear, FRAME, DOOR - .0006, 0, e*(high - FRAME)/2, DOOR/2, 'x', 0)
      // A tall one has a bar across the middle.
      if (look === 'cover' && high > 1) flat(clear, .04, DOOR - .0006, 0, 0, DOOR/2, 'x', 0)
      on.add(glass, new T.PlaneGeometry(clear + .004, high - 2*FRAME + .004).translate(x, 0, z + DOOR/2))
    }
    on.join()
    root.add(node); hung.push(node)
  }
  // A thin panel inside a raised edge.
  function framed(flat, wide, high) {
    flat(wide - .002, high - .002, DOOR - .005, 0, 0, (DOOR - .005)/2, 'y', 0)
    for (const e of [-1, 1]) {
      flat(RIM, high, DOOR, e*(wide - RIM)/2, 0, DOOR/2, 'y', .002)
      flat(wide - 2*RIM, RIM, DOOR, 0, e*(high - RIM)/2, DOOR/2, 'x', .002)
    }
  }
  function stand() {
    if (base === 'plinth') return board(parts, width, plinth - GLIDE, depth, 0, GLIDE + (plinth - GLIDE)/2, 0, 'x')
    // Four legs, and rails between them under the body.
    const { x, z, half } = legs, rail = look === 'flush' ? .025 : .035
    for (const t of [-1, 1]) {
      for (const s of [-1, 1]) {
        if (base === 'legs') grain(parts.rod(wood, half, [s*x, GLIDE, t*z], [s*x, plinth, t*z], low ? 10 : 24), 'y')
        else board(parts, 2*half, plinth - GLIDE, 2*half, s*x, (plinth + GLIDE)/2, t*z, 'y')
        // A block in the corner where the rail meets the leg.
        if (look === 'cover') board(parts, .07, rail + .012, .0176, s*(x - half - .03), plinth - (rail + .012)/2, t*z, 'x', .003)
      }
      board(parts, 2*x, rail, .018, 0, plinth - rail/2, t*z, 'x')
      if (look !== 'flush') board(parts, .018, rail, 2*z, t*x, plinth - rail/2, 0, 'z')
    }
  }
  const legs = { x: width/2 - (base === 'squareLegs' ? .11 : Math.min(.18, width*.15)), z: depth/2 - .045, half: look === 'flush' ? LEG : .0225 }
  function hinged() {
    const cover = look === 'cover', shadow = look === 'shadow', n = kinds.length
    const floor = plinth + BOARD + (shadow ? REVEAL : 0), ceiling = height - BOARD - (shadow ? REVEAL : 0), tall = ceiling - floor, face = depth/2, back = -depth/2 + .008
    const widths = split.map(part => (width - (n + 1)*BOARD)*part/whole), deep = face - DOOR - .004, edgeOf = look === 'flush' ? face : face - DOOR - .001
    const boardTo = (w, h, front, x, y, along, radius) => board(parts, w, h, front + depth/2, x, y, (front - depth/2)/2, along, radius)
    const leftOf = i => -width/2 + BOARD + widths.slice(0, i).reduce((a, w) => a + w + BOARD, 0), hang = i => hinges ? hinges[i] === 'r' ? 1 : -1 : i && i === n - 1 ? 1 : -1
    for (const y of [height - BOARD/2, plinth + BOARD/2]) boardTo(width, BOARD, cover ? edgeOf : face, 0, y, 'x')
    if (shadow) for (const y of [ceiling + REVEAL/2, floor - REVEAL/2 - .0015]) parts.box(dark, width - .024, y > ceiling ? REVEAL : REVEAL - .003, depth - .024, 0, y, 0)
    stand()
    for (const s of [-1, 1]) {
      const beside = kinds[s < 0 ? 0 : n - 1]
      if (shadow) {
        // The side is framed as the doors are.
        const x = s*(width/2 - .0045), long = edgeOf + depth/2, z = (edgeOf - depth/2)/2
        boardTo(BOARD - .006, tall, edgeOf, s*((width - BOARD)/2 - .001), floor + tall/2, 'y', 0)
        for (const e of [-1, 1]) {
          board(parts, .009, tall, RIM, x, floor + tall/2, z + e*(long - RIM)/2, 'y', .002)
          board(parts, .009, RIM, long - 2*RIM, x, floor + tall/2 + e*(tall - RIM)/2, z, 'z', .002)
        }
      } else boardTo(BOARD, tall, cover && beside === 'open' ? face : edgeOf, s*(width - BOARD)/2, floor + tall/2, 'y')
      for (const t of [-1, 1]) {
        const x = base === 'plinth' ? width/2 - .05 : legs.x, h = base === 'squareLegs' ? new T.BoxGeometry(2*legs.half - .003, GLIDE, 2*legs.half - .003) : new T.CylinderGeometry(legs.half - .001, legs.half - .001, GLIDE, low ? 10 : 24)
        parts.add(plastic, h.translate(s*x, GLIDE/2, t*legs.z))
      }
    }
    // In the shadow look two doors that close against each other share one room.
    const pair = i => shadow && i < n - 1 && hinges && hang(i) < 0 && hang(i + 1) > 0 && [i, i + 1].every(k => ['wood', 'glass'].includes(kinds[k]))
    for (let i = 0; i < n; i++) {
      const left = leftOf(i), twin = pair(i), room = twin ? widths[i] + widths[i + 1] + BOARD : widths[i], x = left + room/2, kind = kinds[i], bay = kind === 'open', front = cover && bay ? face : deep
      const count = kind === 'drawers' || i + 1 === bare ? 0 : shelves, step = (tall - count*SHELF)/(count + 1)
      if (count && step < .15) throw RangeError('Allow at least 15 cm per shelf. Choose fewer shelves or a taller cabinet')
      if (i) boardTo(BOARD, tall, deep, left - BOARD/2, floor + tall/2, 'y', 0)
      board(parts, room, tall, BACK, x, floor + tall/2, back, 'y', 0)
      if (shadow) board(parts, room, .003, deep + depth/2 - .012, x, floor - .0015, (deep - depth/2 + .012)/2, 'x', 0)
      // Where no door covers the body, its boards come forward to the face.
      if (cover && bay) for (const y of [height - BOARD/2, plinth + BOARD/2]) board(parts, room + (i === n - 1 ? BOARD : 0) + (i ? 0 : BOARD), BOARD, face - edgeOf, x + ((i === n - 1) - !i)*BOARD/2, y, (face + edgeOf)/2, 'x', 0)
      // One shelf in an open bay stands high, over the taller things.
      const heights = bay && count === 1 ? [.64, .36].map(k => k*(tall - SHELF)) : Array(count + 1).fill(step)
      let y = floor
      heights.forEach((h, k) => {
        if (k) board(parts, room, SHELF, front - .004*bay - back, x, y - SHELF/2, (front - .004*bay + back)/2, 'x')
        if (kind !== 'drawers') places.push({ section: i, y, x: [left, left + room], z: [back + BACK/2, front - .004*bay], room: h })
        y += h + SHELF
      })
      if (!bay) hangFront(i)
      if (twin) hangFront(++i)
    }
    // Each front covers half of a partition, and all of it beside an open bay in the cover look.
    function hangFront(i) {
      const left = leftOf(i), wide = widths[i], kind = kinds[i], outer = look === 'flush' ? GAP : cover ? .0004 : .001, next = k => cover && kinds[k] === 'open' ? 0 : BOARD/2 + GAP/2
      const from = i ? left - BOARD + next(i - 1) : look === 'flush' ? left + outer : -width/2 + outer
      const to = i < n - 1 ? left + wide + BOARD - next(i + 1) : look === 'flush' ? left + wide - outer : width/2 - outer
      const bottom = cover ? plinth + .0004 : floor + (look === 'flush' ? GAP : .0005), high = (cover ? height - .0004 : ceiling - (look === 'flush' ? GAP : .0005)) - bottom
      if (kind === 'drawers') return chest(i, left + wide/2, wide, from, to, bottom, high)
      const s = hang(i), node = new T.Group(); node.name = 'Door' + (hung.length + 1)
      leaf(node, kind, to - from, high, -s, -s*(to - from)/2, -DOOR)
      node.position.set(s < 0 ? from : to, bottom + high/2, face)
      // Beside drawers a door stops square, so that they can pass.
      node.userData = { swing: s*(kinds[i + s] === 'drawers' ? Math.PI/2 : SWING), kind, section: i }
    }
    // Two drawers over each other. Their fronts are made as the doors.
    function chest(i, x, wide, from, to, bottom, high) {
      const w = to - from, h = (high - GAP)/2, side = .012, deepest = back + .03, outer = wide - .026
      for (const k of [0, 1]) {
        const y = bottom + (1 - k)*(h + GAP), node = new T.Group(), box = batch(node, low); node.name = 'Drawer' + (drawers.length + 1)
        const flat = (a, b, c, px, py, pz, along, radius) => board(box, a, b, c, px, py, pz, along, radius).translate((from + to)/2, y + h/2, face - DOOR)
        if (shadow) framed(flat, w, h); else flat(w, h, DOOR, 0, 0, DOOR/2, cover ? 'x' : 'y', edge)
        const long = face - DOOR - deepest, mid = (face - DOOR + deepest)/2, base0 = y + .03, tallness = h - .06
        for (const s of [-1, 1]) board(box, side, tallness, long, x + s*(outer - side)/2, base0 + tallness/2, mid, 'z', 0)
        board(box, outer - 2*side, tallness, side, x, base0 + tallness/2, deepest + side/2, 'x', 0)
        board(box, outer - 2*side, .008, long - side, x, base0 + .004, mid + side/2, 'x', 0)
        box.join()
        const out = .75*long
        node.userData = { out, section: i }
        root.add(node)
        drawers.push({ node, travel: out, space: { x: [x - outer/2 + side, x + outer/2 - side], y: [base0 + .008, y + h - .006], z: [deepest + side, face - DOOR] } })
      }
    }
  }
  function sliding() {
    // The floor of the cabinet lies just above the top of the plinth. Two tracks carry the doors.
    const floor = plinth + .016, ceiling = height - TOP, tall = ceiling - floor, step = (tall - shelves*SHELF)/(shelves + 1)
    if (shelves && step < .15) throw RangeError('Allow at least 15 cm per shelf. Choose fewer shelves or a taller cabinet')
    const face = depth/2, front = face - .005 - DOOR, rear = front - .003 - DOOR, wide = (open + OVERLAP)/2, high = tall - .006
    const back = -depth/2 + .008, deep = rear - .006
    kinds.forEach((kind, i) => {
      const x = (i - (kinds.length - 1)/2)*section, w = section
      board(parts, w, TOP, depth, x, height - TOP/2, 0, 'x')
      board(parts, w, plinth - GLIDE, depth, x, GLIDE + (plinth - GLIDE)/2, 0, 'x')
      for (const s of [-1, 1]) {
        board(parts, SIDE, ceiling - plinth, depth, x + s*(section - SIDE)/2, (ceiling + plinth)/2, 0, 'y')
        for (const z of [-1, 1]) parts.add(plastic, new T.CylinderGeometry(.011, .011, GLIDE, low ? 6 : 12).translate(x + s*(section/2 - .05), GLIDE/2, z*(depth/2 - .05)))
      }
      board(parts, open, floor - plinth, depth - .004, x, (floor + plinth)/2, 0, 'x', 0)
      board(parts, open, tall, BACK, x, floor + tall/2, back, 'y', 0)
      for (let k = 0; k <= shelves; k++) {
        const y = floor + k*(step + SHELF)
        if (k) board(parts, open, SHELF, deep - back, x, y - SHELF/2, (deep + back)/2, 'x')
        places.push({ section: i, y, x: [x - open/2, x + open/2], z: [back + BACK/2, deep], room: step })
      }
      // The right door runs in front. Both are shut when their outer edges meet the sides.
      for (const s of [-1, 1]) {
        const node = new T.Group(), closed = x + s*(open - wide)/2; node.name = 'Door' + (hung.length + 1)
        leaf(node, kind, wide, high, s)
        node.position.set(closed, floor + .003 + high/2, s > 0 ? front : rear)
        node.userData = { closed, travel: -s*(open - wide), kind, section: i }
      }
    })
  }
  if (hinge) hinged(); else sliding()
  parts.join()
  const footprint = { x0: -width/2, x1: width/2, z0: -depth/2, z1: depth/2 }
  root.userData = { footprint, shelves: places }
  return { root, doors: hung, drawers, shelves: places, footprint }
}
