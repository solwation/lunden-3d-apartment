import { BufferGeometry, Color, CylinderGeometry, Float32BufferAttribute, Group, Matrix4, Mesh, MeshStandardMaterial, Vector3 } from 'three'
import { MM, choose, frames, mouldKit, tint, toyColours } from './moulded.js'

// Toys to take down and play with: foam-dart blasters, their gear and the hilt of a light sabre.
// The fox is an invented maker's mark. Millimetres in here, metres out. Muzzles point toward +Z and up is +Y.

const { PI, abs, cos, hypot, max, min, sin } = Math
export { toyColours }
const part = { min: 0, max: 1 }, detail = ['full', ['full', 'light']], meshes = ['parts', ['parts', 'merged']]

const DARK = 0x2b2e32, FOAM = { full: 72, r: 6.35 }, both = f => { f(1); f(-1) }
const ring = (r, n, at = [0, 0]) => Array.from({ length: n }, (_, i) => [at[0] + r*cos(2*PI*i/n), at[1] + r*sin(2*PI*i/n)])
/** A slot with round ends from a to b. */
const slot = (a, b, r) => {
  const l = hypot(b[0] - a[0], b[1] - a[1]), d = [(b[0] - a[0])/l*r, (b[1] - a[1])/l*r], n = [-d[1], d[0]]
  return [[a[0] - d[0] - n[0], a[1] - d[1] - n[1], r], [b[0] + d[0] - n[0], b[1] + d[1] - n[1], r], [b[0] + d[0] + n[0], b[1] + d[1] + n[1], r], [a[0] - d[0] + n[0], a[1] - d[1] + n[1], r]]
}

/** A dart along +Z with its tip in front, its middle at `at`. */
function foamDart(kit, at, { foam, tip }, { sides, axis = [0, 0, 1], head = true, tail = true } = {}) {
  const { full, r } = FOAM, half = full/2, n = sides ?? (kit.full ? 20 : 8)
  const near = kit.full
  kit.turned('foam', foam, [...(tail ? near ? [[0, -half + 22], [2.4, -half + 22], [2.4, -half, .4]] : [[0, -half]] : []), [r, -half, near ? .8 : 0], [r, half - 11]], at, { axis, sides: n })
  if (head) kit.turned('soft', tip, near ? [[r - .9, half - 11.4], [r + .15, half - 11.4, .5], [r + .15, half - 2.5, 2.6], [r - 2.4, half, .8], [1.6, half, .5], [1.4, half - 3], [0, half - 3]] : [[r, half - 11], [r + .1, half - 11], [r*.95, half - 2], [r*.55, half], [0, half]], at, { axis, sides: n })
}

/** A screw at the bottom of its hole. */
const screwHole = (z, y) => ({ outline: ring(3.3, 14, [z, y]).map(p => [...p, 1.4]), depth: 4.5, side: 1, fine: true })
function screws(kit, half, places) {
  if (!kit.full) return
  for (const [z, y] of places) kit.shell('steel', 0x9a9c9e, ring(2.7, 12, [z, y]).map(p => [...p, 1]), { at: half - 3.6, half: .8, edge: [.4, .3], steps: 1, pits: [{ outline: slot([z - 1, y], [z + 1, y], .45), depth: .9, side: 1 }, { outline: slot([z, y - 1], [z, y + 1], .45), depth: .9, side: 1 }].slice(0, 1), rim: .1 })
}

/** The maker's mark: a fox's head on a round badge. */
function fox(kit, colour, back, x, z, y, size = 9) {
  const k = size/9, f = points => points.map(([a, b, r]) => [z + a*k, y + b*k, r*k])
  both(s => {
    kit.shell('gloss', back, ring(8.6*k, kit.full ? 32 : 10, [z, y]).map(p => [...p, kit.full ? 8*k : 0]), { at: s*x, half: .8, edge: [.5, .5], steps: kit.full ? 2 : 1 })
    kit.shell('gloss', colour, f([[0, -6.4, .8], [2.6, -2.9, .8], [6, -.6, .5], [5, 5.9, .6], [1.9, 3, .8], [-1.9, 3, .8], [-5, 5.9, .6], [-6, -.6, .5], [-2.6, -2.9, .8]]), { at: s*(x + .9), half: .7, edge: [.35, .35], steps: 1 })
    if (kit.full) for (const e of [-1, 1]) kit.shell('gloss', back, f([[e*1.2, -.5, .1], [e*3.7, 1.3, .1], [e*3.3, -.2, .1]]), { at: s*(x + 1.5), half: .3, edge: [0, 0], steps: 1 })
  })
}

/** A toothed rail from z = a to b, standing on y. */
function rail(kit, colour, a, b, y, { down = false, wide = 10 } = {}) {
  const s = down ? -1 : 1, outline = [[a, y], [b, y], [b, y + s*4]]
  if (kit.full) for (let z = b - 5; z > a + 9; z -= 10) outline.push([z, y + s*4, .3], [z, y + s*7, .8], [z - 5.2, y + s*7, .8], [z - 5.2, y + s*4, .3])
  else outline.push([b, y + s*7], [a, y + s*7])
  outline.push([a, y + s*4])
  kit.shell('satin', colour, outline, { half: wide, edge: [.8, 1.4], steps: 2 })
}

/** The raked handle: its soft core is the body's, with a grained cheek on both sides. `z`, `y` is where it leaves the body. */
const handleLine = (z, y) => ({
  front: [[z + 4, y - 88, 9], [z + 22, y - 30, 30]], back: [[z - 41, y - 80, 9], [z - 25, y - 38, 40]],
  middle: [z - 9, y - 50]
})
function cheeks(kit, colour, z, y0, half) {
  const o = [[-39, -74, 7], [-3, -81, 8], [13, -42, 24], [15, -12, 9], [-12, -9, 10], [-22, -38, 30]].map(([a, b, r]) => [z + a, y0 + b, r]), lines = []
  // Ribs across, clear of the rounded edge.
  const at = (line, y) => { const i = y > line[1][1] ? 0 : 1, [a, b] = [line[i], line[i + 1]]; return a[0] + (b[0] - a[0])*(y - a[1])/(b[1] - a[1]) }
  for (let y = -23; y > -70; y -= 6.4) lines.push(slot([z + at([[-12, -9], [-22, -38], [-39, -74]], y) + 8.5, y0 + y + .8], [z + at([[15, -12], [13, -42], [-3, -81]], y) - 8, y0 + y - .8], 1.1))
  both(s => kit.shell('grained', colour, o, { at: s*(half - 1), half: 4, edge: [5.5, 3.6], pits: lines.map(outline => ({ outline, depth: 1.6, side: s, tone: .45, fine: true })), rim: .4 }))
}

/** A finger on the trigger pulls it back along z. */
function trigger(kit, colour, z, y) {
  kit.on('Trigger').shell('satin', colour, [[z - 4, y + 2], [z + 9, y + 2], [z + 7, y - 9, 12], [z + 9.5, y - 25, 2.4], [z + 5.5, y - 27, 2], [z + 1, y - 16, 12]], { half: 4.6, edge: [2, 2] })
}

/** An orange end with a deep bore. `reach` is how far back it goes round the barrel. */
function muzzle(kit, colour, z, y, r, { length = 18, bore = 8.2 } = {}) {
  kit.turned('satin', colour, [[bore, -4], [r - 3, -4, 1], [r - 1.4, 1, 1], [r, 4, 1.5], [r, length, 2.2], [r - 3, length + 1.5, 1], [bore + 1, length + 1.5, 1.4], [bore, length - 3, 1]].concat(kit.full ? [[bore, 0]] : []), [0, y, z])
  kit.turned('hole', 0x0c0d0e, kit.full ? [[bore, length - 2], [bore - .2, -22], [0, -22]].slice(0) : [[bore + .6, length - 2], [0, length - 2]], [0, y, z])
}

const makes = {
  pistol(kit, c, o) {
    const bore = 8, half = 17.5, H = handleLine(-62, -30), body = kit.on('Body')
    const guard = [[-46, -38, 6], [2, -38, 9], [-4, -58, 11], [-38, -62, 8]]
    const holes = [[-88, -19], [30, -20], [98, -19], [-82, -92]]
    body.shell('gloss', c.body, [...H.back.slice(0, 1), H.front[0], [-42, -72, 9], [-6, -69, 16], [12, -36, 14], [104, -33, 7], [118, -24, 7], [118, -8, 2], [-100, -8, 2], [-112, -12, 5], [-100, -30, 20], H.back[1]],
      { half, edge: [5, 4], seam: true, holes: [guard], pits: holes.map(([z, y]) => screwHole(z, y)) })
    screws(kit, half, holes)
    cheeks(kit, c.trim, -62, -30, half)
    // The foot of the handle and a block under the barrel.
    kit.shell('satin', c.trim, [[-106, -112, 4], [-57, -121, 4], [-55, -114, 3], [-103, -105, 3]], { half: 19, edge: [3, 3] })
    rail(kit, c.trim, 42, 104, -32.5, { down: true })
    both(s => kit.shell('satin', c.panel, [[14, -28, 3], [34, -28, 3], [40, -13, 3], [20, -13, 3]].map(([z, y, r]) => [z + 34, y, r]), { at: s*(half - .4), half: 1.4, edge: [1, .8], steps: 2 }))
    // The barrel stays when the slide goes back.
    kit.turned('satin', c.trim, [[12.5, 0], [12.5, 78]], [0, bore, 42])
    muzzle(kit, c.tip, 122, bore, 16.5)
    kit.shell('satin', c.trim, [[-60, -9], [60, -9], [60, 20], [-60, 20]], { half: 10, edge: [1, 1] })
    fox(kit, c.panel, c.trim, half + .5, 9, -20.5, 7.5)

    kit.on('Slide')
    const serrations = [0, 1, 2, 3, 4, 5].map(i => slot([-91 + i*7, 3], [-87.5 + i*7, 15], 1.5)), port = [[-6, 3, 3], [44, 3, 3], [40, 16, 3], [-10, 16, 3]]
    const side = (outline, depth, tone) => [1, -1].map(side => ({ outline, depth, side, tone }))
    kit.shell('gloss', c.panel, [[-106, -7, 2], [118, -7, 2], [119, 14, 9], [108, 25, 5], [-90, 27, 8], [-108, 14, 9]], { half: 20, edge: [7, 5], seam: true, pits: [...serrations.flatMap(s => side(s, 2, .5)), ...side(port, 9, .25)] })
    if (kit.full) both(s => foamDart(kit, [s*12.5, 9.5, 17], c, { sides: 14 }))
    else both(s => kit.shell('foam', c.foam, [[-4, 5], [42, 5], [39, 14], [-7, 14]], { at: s*20, half: .7, edge: [0, 0] }))
    both(s => kit.shell('satin', c.body, [[54, 0, 3], [110, 0, 3], [108, 13, 6], [100, 17, 4], [60, 17, 4]], { at: s*19.6, half: 1.3, edge: [1, .9], steps: 2, pits: [0, 1, 2].map(i => ({ outline: slot([68 + i*11, 5], [71 + i*11, 12], 1.8), depth: .7, side: s, tone: .4 })) }))
    // Sights in front and behind.
    kit.shell('satin', c.tip, [[92, 23], [106, 23], [103, 32, 2], [96, 32, 2]], { half: 2.2, edge: [.8, .8], steps: 2 })
    both(s => kit.shell('satin', c.trim, [[-92, 24], [-76, 24], [-80, 32, 2], [-90, 33, 2]], { at: s*6.5, half: 3.2, edge: [.9, .9], steps: 2 }))
    trigger(kit, c.tip, -33, -36)
    return { grip: H.middle, muzzle: [bore, 141], slide: -38, pivots: {}, support: [-40, -86] }
  },

  drum(kit, c, o) {
    const bore = 4, half = 19, H = handleLine(-76, -38), middle = -22, body = kit.on('Body')
    const guard = [[-58, -45, 6], [-12, -45, 8], [-16, -66, 11], [-50, -70, 8]], holes = [[-130, 2], [-22, -26], [106, -18], [104, 27], [-97, -98]]
    body.shell('gloss', c.body, [H.back[0], H.front[0], [-56, -80, 9], [-16, -77, 16], [-4, -48, 10], [-4, 21, 5], [78, 21, 5], [78, -40, 6], [90, -50, 8], [120, -46, 10], [134, -20, 20], [134, 14, 8], [112, 36, 16], [64, 43, 20], [-108, 43, 18], [-146, 30, 14], [-150, -14, 14], [-122, -34, 22], H.back[1]],
      { half, edge: [6, 4.5], seam: true, holes: [guard], pits: holes.map(([z, y]) => screwHole(z, y)) })
    screws(kit, half, holes)
    cheeks(kit, c.trim, -76, -38, half)
    kit.shell('satin', c.trim, [[-120, -120, 4], [-71, -129, 4], [-69, -122, 3], [-117, -113, 3]], { half: 20.5, edge: [3, 3] })
    both(s => {
      kit.shell('gloss', c.panel, [[-140, -8, 8], [-118, -25, 10], [-34, -30, 5], [-14, -20, 5], [-14, 12, 5], [-28, 24, 6], [-62, 24, 5], [-76, 10, 8], [-128, 10, 8]], { at: s*(half - .4), half: 2.2, edge: [1.6, 1.4], steps: 3,
        pits: [0, 1, 2].map(i => ({ outline: slot([-106 + i*9, -18 - i*.8], [-102 + i*9, -3], 2), depth: 1.5, side: s, tone: .4 })) })
      kit.shell('gloss', c.panel, [[90, -34, 6], [112, -34, 8], [124, -14, 8], [122, 8, 6], [90, 14, 6]], { at: s*(half - .4), half: 2, edge: [1.5, 1.3], steps: 3 })
      // A cover strap over the drum.
      kit.shell('satin', c.trim, [[-2, 26, 3], [76, 26, 3], [70, 37, 4], [4, 37, 4]], { at: s*(half - .3), half: 1.4, edge: [1, .9], steps: 2 })
    })
    fox(kit, c.trim, c.body, half + 2, -44, 1, 10)
    fox(kit, c.tip, c.trim, half + 1.8, 106, -12, 7)
    kit.turned('gloss', c.body, [[15, 0], [19, 0, 2], [19, 42, 4], [15, 46, 1]], [0, bore, 128])
    for (let i = 0; kit.full && i < 3; i++) kit.turned('satin', c.trim, [[18.6, 0], [20, .6, .6], [20, 5.4, .6], [18.6, 6]], [0, bore, 136 + i*11])
    kit.turned('satin', c.trim, [[13, 0], [13, 34]], [0, bore, 168])
    muzzle(kit, c.tip, 196, bore, 18)
    // A stubby handle in front.
    kit.shell('grained', c.trim, [[84, -43, 3], [84, -84, 8], [100, -88, 8], [114, -80, 8], [124, -40, 3]], { half: 15, edge: [9, 7], pits: [1, -1].flatMap(side => [0, 1, 2, 3].map(i => ({ outline: slot([97 + i*.4, -74 + i*6], [103.5 + i*.8, -74 + i*6], 1.1), depth: 1.6, side, tone: .45 }))) })
    rail(kit, c.trim, -48, 62, 42.5)
    kit.turned('steel', 0xa8abad, [[3.4, -4], [3.4, 82]], [0, middle, 0], { sides: kit.full ? 16 : 6 })

    // The drum: flutes between six chambers, each with a dart.
    const R = 43, chambers = [0, 1, 2, 3, 4, 5].map(i => [26*sin(i*PI/3), 26*cos(i*PI/3)])
    kit.on('Drum')
    const flute = [0, 1, 2, 3, 4, 5].flatMap(i => [[-25, R*1.03, 5], [-9, R, 2.5], [-5.5, R - 6, 4], [5.5, R - 6, 4], [9, R, 2.5]].map(([a, r, f]) => { const t = (i*60 + a + 30)*PI/180; return [r*sin(t), r*cos(t) + middle, f] }))
    const hole = kit.full ? 16 : 0
    kit.shell('gloss', c.tip, flute, { at: 37, half: 33.5, edge: [3.5, 3.5], frame: frames.front, rim: .9, holes: hole ? [...chambers.map(([x, y]) => ring(7.4, hole, [x, y + middle]).map(p => [...p, 4])), ring(4, 12, [0, middle]).map(p => [...p, 2])] : [] })
    kit.turned('satin', c.trim, [[3.6, 0], [13, 0, 1], [13, 2.5, 1.5], [9, 4.4, 1], [3.6, 4.4]], [0, middle, 70])
    kit.turned('satin', c.trim, [[16, 0], [13, 0]].toReversed().concat([[3.6, 0]]).slice(0, 2), [0, middle, 3.4], { axis: [0, 0, -1] })
    for (const [x, y] of chambers) foamDart(kit, [x, y + middle, 36.5], c, { sides: kit.full ? 14 : 6, tail: kit.full })

    kit.on('Slide')
    // The priming handle at the back, with a loop on both sides.
    kit.shell('satin', c.trim, [[-164, 14, 6], [-120, 14, 3], [-120, 47, 4], [-160, 49, 8], [-170, 34, 10]], { half: 15, edge: [4, 4] })
    both(s => kit.shell('grained', c.trim, [[-164, 20, 6], [-112, 20, 6], [-108, 40, 7], [-166, 42, 8]], { at: s*23, half: 5, edge: [3, 3], pits: [0, 1, 2, 3, 4].map(i => ({ outline: slot([-154 + i*8.5, 27], [-153 + i*8.5, 34], 1.6), depth: 2, side: s, tone: .45 })) }))
    trigger(kit, c.tip, -45, -43)
    return { grip: H.middle, muzzle: [bore, 215], slide: -44, pivots: { Drum: [0, middle, 0] }, support: [104, -66] }
  },

  long(kit, c, o) {
    const bore = 2, half = 20, H = handleLine(-76, -32), body = kit.on('Body')
    const guard = [[-58, -39, 6], [-14, -39, 8], [-17, -60, 11], [-50, -64, 8]], stock = [[-226, -58, 10], [-152, -18, 12], [-150, 12, 12], [-226, 14, 12]]
    const holes = [[-122, -14], [44, -33], [104, -18], [150, -16], [-97, -92], [-240, 5], [-236, -66]]
    body.shell('gloss', c.body, [H.back[0], H.front[0], [-56, -74, 9], [-16, -71, 14], [-8, -50, 4], [88, -50, 5], [94, -34, 8], [158, -30, 8], [164, -18, 6], [164, 20, 10], [146, 33, 8], [-122, 33, 16], [-150, 27, 24], [-252, 27, 9], [-256, 20, 3], [-256, -88, 3], [-244, -90, 10], [-146, -34, 26], [-118, -31, 16], H.back[1]],
      { half, edge: [6, 4.5], seam: true, holes: [guard, stock], rim: 2, pits: holes.map(([z, y]) => screwHole(z, y)) })
    screws(kit, half, holes)
    cheeks(kit, c.trim, -76, -32, half)
    kit.shell('satin', c.trim, [[-120, -114, 4], [-71, -123, 4], [-69, -116, 3], [-117, -107, 3]], { half: 21.5, edge: [3, 3] })
    // The pad of the stock, ribbed across.
    const pad = [[-253, 24, 3], [-262, 22, 4]]
    for (let y = 14; kit.full && y > -84; y -= 9) pad.push([-264, y + 3, 1.4], [-261.6, y, 1], [-264, y - 3, 1.4])
    kit.shell('rubber', c.trim, [...pad, [-262, -88, 4], [-253, -90, 3]], { half: 21, edge: [1, 3] })
    both(s => {
      kit.shell('gloss', c.panel, [[-128, 4, 8], [-104, -16, 8], [-62, -24, 6], [-6, -24, 5], [4, -12, 6], [100, -12, 6], [112, 2, 6], [106, 22, 7], [-112, 22, 9]], { at: s*(half - .4), half: 2.2, edge: [1.6, 1.4], steps: 3,
        pits: [{ outline: [[28, 0, 4], [90, 0, 4], [86, 14, 5], [32, 14, 5]], depth: 1.5, side: s, tone: .35 }, ...[0, 1, 2, 3].map(i => ({ outline: slot([-104 + i*9, 1], [-99 + i*9, 13], 1.9), depth: 1.5, side: s, tone: .4 }))] })
      if (kit.full) foamDart(kit, [s*14.8, 7, 59], c, { sides: 14 })
      kit.shell('satin', c.trim, [[118, -24, 4], [154, -24, 4], [157, 18, 7], [144, 26, 6], [122, 24, 6]], { at: s*(half - .4), half: 1.8, edge: [1.3, 1.2], steps: 3, pits: [0, 1, 2].map(i => ({ outline: slot([128, -12 + i*12], [148, -12 + i*12], 2), depth: 1.1, side: s, tone: .4 })) })
    })
    fox(kit, c.trim, c.body, half + 2, -28, 0, 11)
    // The barrel in its sleeve, over the tube that the pump runs on.
    kit.turned('satin', c.trim, [[13.5, 0], [13.5, 122]], [0, bore, 158])
    kit.turned('gloss', c.body, [[13, 0], [19, 0, 2], [19, 30, 3], [13, 34, 1]], [0, bore, 162])
    kit.turned('gloss', c.body, [[13, 0], [18.5, 2, 3], [18.5, 26, 3], [13, 28, 1]], [0, bore, 244])
    kit.turned('satin', c.trim, [[8, 0], [8, 100, 2], [0, 100]], [0, -19, 162], { sides: kit.full ? 24 : 8 })
    kit.shell('gloss', c.body, [[246, -29, 6], [266, -29, 6], [270, -6, 4], [244, -6, 4]], { half: 10, edge: [3, 3] })
    muzzle(kit, c.tip, 272, bore, 18)
    rail(kit, c.trim, -104, 140, 32.5)
    // A ring sight on the rail and its bead in front.
    kit.shell('satin', c.trim, [[-58, 36, 2], [-26, 36, 2], [-28, 46, 3], [-56, 46, 3]], { half: 12.5, edge: [2, 2] })
    kit.turned('satin', c.trim, kit.full ? [[9.6, 0], [13, 0, 1.2], [13, 26, 1.2], [9.6, 26, .6], [9.6, 0]] : [[10, 26], [10, 0], [13, 0], [13, 26], [10, 26]], [0, 58, -55])
    kit.turned('satin', c.tip, kit.full ? [[9.5, 0], [13.4, 0, 1], [13.4, 4, 1], [9.5, 4], [9.5, 0]] : [[13.4, 0], [13.4, 4]], [0, 58, -30])
    kit.shell('satin', c.trim, [[112, 37, 1], [130, 37, 1], [126, 47, 2], [117, 47, 2]], { half: 6, edge: [1.4, 1.4], steps: 2 })
    kit.shell('satin', c.tip, [[117, 45], [124, 45], [122.5, 59, 2], [118.5, 59, 2]], { half: 1.8, edge: [.8, .8], steps: 2 })

    // The clip, with a window to the darts.
    kit.on('Clip')
    const clip = [[0, -38, 2], [80, -38, 2], [84, -96, 90], [95, -146, 6], [92, -153, 5], [16, -159, 6], [13, -150, 5], [3, -96, 90]], dart = [0, 1, 2, 3, 4, 5].map(i => [41 + i*i*.42, -62 - i*14.4])
    const window = [[30, -62, 6], [54, -62, 6], [56, -98, 90], [64, -138, 6], [41, -141, 6], [32, -98, 90]]
    kit.shell('satin', c.trim, clip, { half: 14, edge: [3, 3], seam: true, pits: [1, -1].map(side => ({ outline: window, depth: 11, side, tone: .2 })) })
    if (kit.full) for (const s of [1, -1]) for (const [z, y] of dart) if (y > -134) kit.turned('foam', c.foam, [[FOAM.r, -14], [FOAM.r, 14]], [s*6.6, y, z + 2], { sides: 14, axis: [0, .11, 1] })
    if (!kit.full) both(s => kit.shell('foam', c.foam, window.map(([z, y]) => [z, y]), { at: s*13.6, half: .8, edge: [0, 0] }))
    kit.shell('satin', c.tip, [[10, -153, 4], [95, -146, 4], [97, -158, 4], [12, -166, 4]], { half: 16, edge: [3, 3] })

    kit.on('Slide')
    kit.shell('grained', c.trim, [[164, -36, 10], [234, -36, 10], [234, -9, 10], [164, -9, 10]], { half: 21, edge: [8, 7], pits: [1, -1].flatMap(side => [0, 1, 2, 3, 4].map(i => ({ outline: slot([179 + i*10, -24.5], [179 + i*10, -20.5], 1.8), depth: 2, side, tone: .45 }))) })
    for (let z = 176; kit.full && z < 230; z += 10) kit.shell('grained', c.trim, [[z - 2, -38, 1], [z + 2, -38, 1], [z + 2, -33], [z - 2, -33]], { half: 14, edge: [.9, 2] })
    trigger(kit, c.tip, -45, -37)
    return { grip: H.middle, muzzle: [bore, 291], slide: -52, pivots: {}, support: [199, -24] }
  }
}

/** The outline seen from the side: closed lines of [z, y] in metres, the outer ones first counter-clockwise, then holes. */
export function sideOutline(root, step = .0015) {
  root.updateMatrixWorld(true)
  const faces = [], p = new Vector3()
  let [z0, y0, z1, y1] = [1e9, 1e9, -1e9, -1e9]
  root.traverse(node => {
    if (!node.isMesh) return
    const { position } = node.geometry.attributes, { index } = node.geometry, seen = []
    for (let i = 0; i < position.count; i++) { p.fromBufferAttribute(position, i).applyMatrix4(node.matrixWorld); seen.push([p.z, p.y]); z0 = min(z0, p.z); z1 = max(z1, p.z); y0 = min(y0, p.y); y1 = max(y1, p.y) }
    for (let i = 0; i < index.count; i += 3) faces.push([0, 1, 2].map(k => seen[index.getX(i + k)]))
  })
  const w = Math.ceil((z1 - z0)/step) + 4, h = Math.ceil((y1 - y0)/step) + 4, full = new Uint8Array(w*h), at = (i, j) => full[j*w + i]
  z0 -= 2*step; y0 -= 2*step
  for (const f of faces) {
    const [a, b, c] = f.map(([z, y]) => [(z - z0)/step, (y - y0)/step]), area = (b[0] - a[0])*(c[1] - a[1]) - (b[1] - a[1])*(c[0] - a[0])
    if (Math.abs(area) < 1e-9) continue
    for (let j = Math.floor(min(a[1], b[1], c[1])); j <= max(a[1], b[1], c[1]); j++) for (let i = Math.floor(min(a[0], b[0], c[0])); i <= max(a[0], b[0], c[0]); i++) {
      const u = ((b[0] - i)*(c[1] - j) - (b[1] - j)*(c[0] - i))/area, v = ((c[0] - i)*(a[1] - j) - (c[1] - j)*(a[0] - i))/area
      if (u > -.02 && v > -.02 && u + v < 1.02) full[j*w + i] = 1
    }
  }
  // Walk the borders between full and empty cells, with the full ones to the left.
  const next = new Map(), key = (i, j) => j*(w + 1) + i
  const edge = (a, b) => next.set(a, [...(next.get(a) ?? []), b])
  for (let j = 1; j < h - 1; j++) for (let i = 1; i < w - 1; i++) if (at(i, j)) {
    if (!at(i, j - 1)) edge(key(i, j), key(i + 1, j))
    if (!at(i + 1, j)) edge(key(i + 1, j), key(i + 1, j + 1))
    if (!at(i, j + 1)) edge(key(i + 1, j + 1), key(i, j + 1))
    if (!at(i - 1, j)) edge(key(i, j + 1), key(i, j))
  }
  const loops = []
  while (next.size) {
    const start = next.keys().next().value, loop = []
    let now = start
    do { loop.push([now % (w + 1), Math.floor(now/(w + 1))]); const to = next.get(now), one = to.pop(); if (!to.length) next.delete(now); now = one } while (now !== start && next.has(now))
    if (loop.length > 24) loops.push(loop)
  }
  const far = (q, a, b) => { const d = [b[0] - a[0], b[1] - a[1]], l = hypot(...d); return l ? Math.abs((q[0] - a[0])*d[1] - (q[1] - a[1])*d[0])/l : hypot(q[0] - a[0], q[1] - a[1]) }
  const thin = (points, a, b) => {
    let top = .8, best = -1
    for (let i = a + 1; i < b; i++) { const d = far(points[i], points[a], points[b]); if (d > top) { top = d; best = i } }
    return best < 0 ? [points[a]] : [...thin(points, a, best), ...thin(points, best, b)]
  }
  const size = l => l.reduce((s, q, i) => { const r = l[(i + 1) % l.length]; return s + q[0]*r[1] - r[0]*q[1] }, 0)/2
  // Cells are whole steps about their middle, so the border lies half a step out.
  return loops.map(l => {
    const smooth = l.map((q, i) => { const a = l[(i + l.length - 1) % l.length], b = l[(i + 1) % l.length]; return [(a[0] + 2*q[0] + b[0])/4, (a[1] + 2*q[1] + b[1])/4] }), half = smooth.length >> 1
    return [...thin(smooth, 0, half), ...thin([...smooth, smooth[0]], half, smooth.length)]
  }).sort((a, b) => size(b) - size(a)).map(l => l.map(([i, j]) => [z0 + (i - .5)*step, y0 + (j - .5)*step].map(v => Math.round(v*1e4)/1e4)))
}

const blasterSpec = { style: ['pistol', ['pistol', 'drum', 'long']], body: ['orange', 'colour'], panel: ['white', 'colour'], trim: ['black', 'colour'], tip: ['orange', 'colour'], foam: ['blue', 'colour'], trigger: [0, part], slide: [0, part], turn: [0, { min: 0, max: 360 }], meshes, detail }

/**
 * A foam-dart blaster. Returns root, its moving nodes, places in metres and set({ trigger, slide, turn }).
 * Its lowest point is on Y=0 and the middle of its grip at X=0, Z=0.
 */
export function blaster(options = {}) {
  const o = choose(blasterSpec, options), c = Object.fromEntries(['body', 'panel', 'trim', 'tip', 'foam'].map(k => [k, tint(o[k])]))
  const kit = mouldKit({ full: o.detail === 'full' }), made = makes[o.style](kit, c, o)
  const travel = { trigger: -5.5*MM, slide: made.slide*MM }, rest = {}
  let moving = {}
  const set = ({ trigger = o.trigger, slide = o.slide, turn = o.turn } = {}) => {
    Object.assign(o, { trigger, slide, turn })
    if (moving.Trigger) moving.Trigger.position.z = rest.Trigger + trigger*travel.trigger
    if (moving.Slide) moving.Slide.position.z = rest.Slide + slide*travel.slide
    if (moving.Drum) moving.Drum.rotation.z = turn*PI/180
  }
  const { root, nodes, place } = kit.build('Blaster', { pivots: made.pivots, shift: [0, 0, -made.grip[0]], merged: o.meshes === 'merged', pose(nodes) {
    moving = nodes
    for (const [k, n] of Object.entries(nodes)) rest[k] = n.position.z
    nodes.Trigger.userData.travel = travel.trigger
    nodes.Slide.userData.travel = travel.slide
    if (nodes.Clip) nodes.Clip.userData.travel = -.13
    set()
  } })
  moving = nodes
  return placed(root, nodes, { grip: place([0, made.grip[1], made.grip[0]]), support: place([0, made.support[1], made.support[0]]), muzzle: place([0, ...made.muzzle]) }, { set, travel })
}

const gearSpec = { item: ['dart', ['dart', 'bandolier', 'goggles']], colour: ['yellow', 'colour'], foam: ['blue', 'colour'], tip: ['orange', 'colour'], darts: [14, { min: 0, max: 24, whole: true }], drop: [.5, { min: .3, max: .8 }], strap: ['flat', ['flat', 'worn', 'none']], lens: ['smoke', ['clear', 'smoke', 'yellow']], detail }
const lenses = { clear: [0xdfeaf0, .2], smoke: [0x27333c, .66], yellow: [0xf0b820, .5] }
const box = (wide, thick, f = 0) => [[-wide, -thick, f], [wide, -thick, f], [wide, thick, f], [-wide, thick, f]]

const gear = {
  // Lying with its tip toward +Z.
  dart(kit, c) {
    foamDart(kit.on('Dart'), [0, 0, 0], c, { sides: kit.full ? 32 : 10 })
    return { grip: [0, 0, -4], tip: [0, 0, 36] }
  },

  // A belt that hangs double over a hook and faces +Z, with two loops for each dart. The darts lie along X.
  bandolier(kit, c, o) {
    const bend = 11, low = bend + 1.6, top = o.drop/MM - low, wide = 23, n = kit.full ? 10 : 4, face = bend + 1.1, path = [], X = [1, 0, 0]
    for (let i = 0; i <= n; i++) path.push([top + bend*sin(PI*i/n), bend*cos(PI*i/n)])
    for (let i = 0; i <= n; i++) path.push([low - bend*sin(PI*i/n), -bend*cos(PI*i/n)])
    const rows = path.map(([y, z]) => { const up = y > top ? y - top : y < low ? y - low : 0, l = hypot(up, z); return { at: [0, y, z], u: X, v: [0, up/l, z/l] } })
    kit.on('Belt').sweep('web', DARK, rows, box(wide, 1.1), { closed: true })
    // The edges are bound in the chosen colour.
    if (kit.full) for (const s of [-1, 1]) kit.sweep('web', c.colour, rows.map(row => ({ ...row, at: [s*(wide - 2), ...row.at.slice(1)] })), box(2.4, 1.6, .6), { closed: true })
    const room = top - low - 64, step = min(30, room/max(1, o.darts - 1)), R = FOAM.r + .9, turns = kit.full ? 12 : 4
    if (o.darts > 1 && step < 15) throw RangeError(`A drop of ${o.drop} m has room for ${1 + Math.floor(room/15)} darts`)
    for (let i = 0; i < o.darts; i++) {
      const y = top - 12 - i*step, z = face + .8 + FOAM.r, foot = min(11, step/2)
      const line = [[y - foot, face + .4, -.3, 1], ...Array.from({ length: turns + 1 }, (_, k) => { const a = -.3 + (PI + .6)*k/turns; return [y - R*cos(a), max(face + .4, z + R*sin(a)), -cos(a), sin(a)] }), [y + foot, face + .4, .3, 1]]
      for (const x of [-12, 9]) kit.sweep('web', c.colour, line.map(([b, d, v, w]) => ({ at: [x, b, d], u: X, v: [0, v, w] })), box(5, .6))
      foamDart(kit, [i % 2 ? 1.5 : -1, y, z], c, { axis: X, sides: kit.full ? 14 : 6, tail: kit.full })
    }
    const y = 34, plate = (w, h, f) => [[-w, y - h, f], [w, y - h, f], [w, y + h, f], [-w, y + h, f]]
    kit.shell('satin', DARK, plate(29, 17, 6), { at: bend + 4, half: 3.6, edge: [2.5, 2.5], frame: frames.front })
    kit.shell('gloss', c.tip, plate(17, 9, 4), { at: bend + 8, half: 1.4, edge: [1.2, 1.2], steps: 2, frame: frames.front })
    return { hook: [0, top + bend - 1.1, 0], grip: [0, top - 4, bend] }
  },

  // They face +Z. The frame follows the brow and the strap closes behind it.
  goggles(kit, c, o) {
    const R = 88, turned = x => [sin(x/R), cos(x/R)], on = ([x, y], out) => { const [a, b] = turned(x); return [(R + out)*a, y, (R + out)*b - R] }
    const half = [[30, 29], [58, 26], [73, 15], [76, 0], [69, -17], [50, -26], [30, -24], [14, -11]], loop = [[0, 28], ...half, [0, -6], ...half.toReversed().map(([x, y]) => [-x, y])], n = loop.length, steps = kit.full ? 5 : 2
    const at = t => { const i = Math.floor(t), f = t - i, [a, b, d, e] = [-1, 0, 1, 2].map(k => loop[(i + k + n) % n]); return [0, 1].map(k => .5*(2*b[k] + (d[k] - a[k])*f + (2*a[k] - 5*b[k] + 4*d[k] - e[k])*f*f + (3*b[k] - a[k] - 3*d[k] + e[k])*f**3)) }
    const rim = Array.from({ length: n*steps }, (_, i) => { const p = at(i/steps), q = at(i/steps + .01), l = hypot(q[0] - p[0], q[1] - p[1]); return { p, out: [(p[1] - q[1])/l, (q[0] - p[0])/l] } })
    // Clockwise seen from the front, so outward is to the left of the way round.
    const rows = rim.map(({ p, out }) => { const [a, b] = turned(p[0]), u = [out[0]*b, out[1], -out[0]*a]; return { at: on(p, 0), u, v: [a, 0, b] } })
    const ring = section => kit.sweep('satin', c.colour, rows, section, { closed: true })
    kit.on('Frame')
    ring(kit.full ? [[-3.5, -6, .8], [1.5, -20, 1.5], [6, -20, 1.5], [5.5, 3, 2.5], [1, 5, 2], [-3.5, 3, 1.5]] : [[-3.5, -6], [3, -20], [6, 1], [-3, 4]])
    // Soft foam toward the face.
    kit.sweep('rubber', DARK, rows, kit.full ? [[1, -26, 2], [6.4, -26, 2], [6.4, -19, 1], [1, -19, 1]] : [[1, -26], [6.4, -26], [6.4, -19], [1, -19]], { closed: true })
    // Vents along the brow.
    if (kit.full) for (const x of [-46, -34, -22, 22, 34, 46]) {
      const { at, u } = rows[rim.reduce((best, { p }, i) => p[1] > 0 && abs(p[0] - x) < abs(rim[best].p[0] - x) ? i : best, 0)], [a, b] = turned(x), up = new Vector3(...u), back = new Vector3(-a, 0, -b)
      kit.shell('hole', 0x101214, slot([-3, 8], [3, 8], 1.9), { frame: new Matrix4().makeBasis(back.clone().cross(up), back, up).setPosition(...at.map((v, k) => (v + 5.6*u[k])*MM)), half: .6, edge: [.3, .3], steps: 1 })
    }
    const ends = on([77, 0], -9)
    for (const s of [1, -1]) kit.shell('satin', DARK, [[ends[2] - 9, -13, 4], [ends[2] + 8, -13, 4], [ends[2] + 8, 13, 4], [ends[2] - 9, 13, 4]], { at: s*(ends[0] + 2.5), half: 3.2, edge: [1.6, 1.6] })
    if (o.strap !== 'none') {
      const deep = o.strap === 'worn' ? 172 : 26, a = ends[0] + 2, k = kit.full ? 36 : 12, e = o.strap === 'worn' ? .5 : .32
      const spot = t => { const x = cos(t), z = sin(t); return [a*Math.sign(x)*abs(x)**(2*e) , 0, ends[2] - 4 - deep*z**(2*e)] }
      const line = Array.from({ length: k + 1 }, (_, i) => spot(PI*i/k))
      kit.sweep('web', c.colour, line.map((p, i) => { const q = line[min(k, i + 1)], b = line[max(0, i - 1)], d = [q[0] - b[0], q[2] - b[2]], l = hypot(...d); return { at: p, u: [0, 1, 0], v: [-d[1]/l, 0, d[0]/l] } }), box(10, .8))
      for (const s of [1, -1]) { const i = Math.round(k*(s > 0 ? .1 : .9)), p = line[i], q = line[i + 1], b = line[i - 1], d = new Vector3(q[0] - b[0], 0, q[2] - b[2]).normalize(); kit.shell('satin', DARK, box(5, 12.5, 2), { frame: new Matrix4().makeBasis(d, new Vector3(0, 1, 0), new Vector3(0, 1, 0).cross(d).negate()).setPosition(p[0]*MM, 0, p[2]*MM), half: 2.2, edge: [1, 1], steps: 2 }) }
    }
    return { grip: on([66, 0], -4), lens: on([0, 10], 2), rim, on }
  }
}
// One sheet that follows the frame, in columns from the left end to the right one.
function goggleLens({ rim, on }, name, full) {
  const points = rim.map(({ p }) => p), n = points.length, count = full ? 40 : 12, position = [], normal = [], index = [], [colour, opacity] = lenses[name]
  const left = min(...points.map(p => p[0])), right = max(...points.map(p => p[0]))
  for (let i = 0; i <= count; i++) {
    const x = left + (right - left)*(.004 + .992*(1 - cos(PI*i/count))/2), ys = []
    points.forEach((p, k) => { const q = points[(k + 1) % n]; if ((p[0] - x)*(q[0] - x) <= 0 && p[0] !== q[0]) ys.push(p[1] + (q[1] - p[1])*(x - p[0])/(q[0] - p[0])) })
    for (const y of [min(...ys), max(...ys)]) { position.push(...on([x, y], 1.2).map(v => v*MM)); normal.push(...on([x, y], 1).map((v, k) => v - on([x, y], 0)[k])) }
    if (i < count) { const a = 2*i; index.push(a, a + 2, a + 3, a, a + 3, a + 1) }
  }
  const g = new BufferGeometry().setAttribute('position', new Float32BufferAttribute(position, 3)).setAttribute('normal', new Float32BufferAttribute(normal, 3)).setIndex(index)
  const mesh = new Mesh(g, new MeshStandardMaterial({ name: 'Lens', color: colour, roughness: .05, transparent: true, opacity, depthWrite: false, side: 2 }))
  mesh.name = 'Lens'
  return mesh
}

/** What goes with the blasters: a dart, a bandolier to hang on a hook or a pair of goggles. Returns root and places in metres. */
export function blasterGear(options = {}) {
  const o = choose(gearSpec, options), c = Object.fromEntries(['colour', 'foam', 'tip'].map(k => [k, tint(o[k])]))
  const kit = mouldKit({ full: o.detail === 'full' }), { rim, on, ...spots } = gear[o.item](kit, c, o), { root, nodes, place } = kit.build('BlasterGear')
  if (rim) { const lens = goggleLens({ rim, on }, o.lens, kit.full); lens.position.set(...place([0, 0, 0])); root.add(lens) }
  return placed(root, nodes, Object.fromEntries(Object.entries(spots).map(([k, v]) => [k, place(v)])))
}

const sabreSpec = { grip: ['black', 'colour'], button: ['red', 'colour'], glow: ['blue', 'colour'], blade: [1, part], reach: [.75, { min: .3, max: .9 }], detail }

/**
 * A light sabre, upright on Y=0 with its button toward +Z. `blade` is how much of it is out, 0 for the hilt alone. Returns root,
 * its nodes, places in metres and set({ blade }).
 */
export function lightSabre(options = {}) {
  const o = choose(sabreSpec, options), grip = tint(o.grip), kit = mouldKit({ full: o.detail === 'full' }), { full } = kit, Y = [0, 1, 0], metal = 0xc3c7cb
  const around = (a, r) => new Matrix4().makeRotationY(a).multiply(new Matrix4().makeTranslation(0, 0, r*MM)), sides = full ? 48 : 12
  kit.on('Hilt')
  kit.turned('steel', metal, full
    ? [[0, 0], [11, 0, 2], [14.5, 3, 2], [14.5, 9, .6], [13, 10.5, .5], [13, 13, .5], [16.5, 14.5, .8], [16.5, 29, .8], [14.6, 31, .5], [14.6, 158, .5], [17, 160, .8], [17, 167, .8], [15, 169, .5], [15, 171.5, .5], [17.5, 173, .8], [17.5, 217, 1.2], [12, 224, 4], [12, 238, 4], [18, 247, 2], [18, 254, .6], [16.8, 255, .4], [16.8, 258, .4], [18.6, 259, .6], [18.6, 291, .6], [19.4, 292, .4], [19.4, 298, 1], [17.5, 300, .8], [14, 300, .8], [13, 284]]
    : [[0, 0], [14.5, 2], [14.5, 10], [16.5, 14], [16.5, 30], [14.6, 31], [14.6, 158], [17.2, 162], [17.5, 217], [12, 224], [12, 238], [18, 247], [19.2, 298], [14, 300], [13, 288]], [0, 0, 0], { axis: Y, sides })
  kit.turned('hole', 0x16181b, [[13.6, 290], [11, 288], [0, 287]], [0, 0, 0], { axis: Y, sides })
  // Ribs of rubber along the handle, black inlays round the head and screws round the foot.
  const ribs = full ? 9 : 6
  for (let i = 0; i < ribs; i++) kit.shell('rubber', grip, [[-3.1, 35, 2], [3.1, 35, 2], [3.1, 154, 2], [-3.1, 154, 2]], { frame: around(2*PI*(i + .5)/ribs, 15.6), half: 2.4, edge: [1.3, 1.3], steps: full ? 3 : 1, pits: [0, 1, 2, 3, 4, 5, 6, 7, 8].map(k => ({ outline: slot([-.4, 44 + k*12.6], [.4, 44 + k*12.6], .7), depth: .7, side: 1, tone: .5 })) })
  if (full) {
    for (let i = 0; i < 6; i++) kit.shell('satin', 0x1b1d20, slot([0, 265], [0, 285], 2), { frame: around(2*PI*i/6, 17.7), half: 1.2, edge: [.4, .4], steps: 1 })
    for (let i = 0; i < 24; i++) kit.shell('steel', metal, [[-1.2, 16, .5], [1.2, 16, .5], [1.2, 27.5, .5], [-1.2, 27.5, .5]], { frame: around(2*PI*i/24, 16.5), half: .8, edge: [.5, .5], steps: 1 })
  } else kit.turned('satin', 0x1b1d20, [[18.8, 266], [19.3, 284]], [0, 0, 0], { axis: Y, sides })
  // The box with the switch.
  const front = around(0, 17.5), plate = (x, y0, y1, f) => [[-x, y0, f], [x, y0, f], [x, y1, f], [-x, y1, f]]
  kit.shell('satin', 0x1b1d20, plate(9, 176, 214, 2.5), { frame: front, half: 4, edge: [1.6, 1.6] })
  kit.shell('steel', metal, plate(6.5, 179, 196, 1.5), { frame: front, at: 4.4, half: .7, edge: [.5, .5], steps: 2, pits: [0, 1, 2, 3].map(i => ({ outline: slot([-3.5, 182.5 + i*3.4], [3.5, 182.5 + i*3.4], .7), depth: .6, side: 1, tone: .3 })) })
  for (const s of [1, -1]) kit.shell('steel', metal, plate(4, 180, 210, 2), { frame: around(s*PI/2, 17.3), half: 1.6, edge: [1, 1], steps: 2 })
  // A ring to hang it by.
  if (full) { const k = 26; kit.sweep('steel', metal, Array.from({ length: k }, (_, i) => { const a = 2*PI*i/k; return { at: [0, 9 - 7*cos(a), -14.6 - 1 + 7*sin(a)], u: [1, 0, 0], v: [0, -cos(a), sin(a)] } }), ring(1.1, 8).map(p => [...p, 1]), { closed: true }) }
  kit.on('Button').turned('satin', tint(o.button), full ? [[5, 20], [5, 24.4, 1], [3.4, 25, 1], [0, 24.6]] : [[5, 20], [5, 24.6], [0, 25]], [0, 205, 0], { sides: full ? 24 : 8 })
  const { root, nodes, place } = kit.build('LightSabre'), blade = nodes.Blade = new Group(), lit = new Color(tint(o.glow)), long = o.reach
  blade.name = 'Blade'
  blade.position.set(...place([0, 290, 0]))
  const tube = (r, name, options) => { const g = new CylinderGeometry(r*.93, r, long - r, full ? 24 : 8, 1, true).translate(0, (long - r)/2, 0), tip = new CylinderGeometry(r*.35, r*.93, r, full ? 24 : 8).translate(0, long - r/2, 0), mesh = new Group(); for (const [i, x] of [g, tip].entries()) { const m = new Mesh(x, options); m.name = name + (i ? 'Tip' : ''); mesh.add(m) } return mesh.children.slice() }
  blade.add(...tube(.0085, 'Core', new MeshStandardMaterial({ name: 'BladeCore', color: 0x000000, emissive: lit.clone().lerp(new Color(0xffffff), .55), emissiveIntensity: 1.6, roughness: .5 })))
  blade.add(...tube(.0128, 'Glow', new MeshStandardMaterial({ name: 'BladeGlow', color: 0x000000, emissive: lit, emissiveIntensity: 1.15, roughness: .4, transparent: true, opacity: .62, depthWrite: false })))
  root.add(blade)
  const set = ({ blade: out = o.blade } = {}) => { o.blade = out; blade.scale.y = max(1e-4, out); blade.visible = out > 0 }
  set({ blade: 0 })
  const made = placed(root, nodes, { grip: place([0, 95, 0]), mouth: place([0, 300, 0]) }, { set })
  set({ blade: options.blade ?? 1 })
  return made
}

// Places are empty nodes as well, so that a file carries them. The outline goes along as data.
function placed(root, nodes, places, more = {}) {
  for (const [name, at] of Object.entries(places)) {
    const spot = new Group()
    spot.name = name[0].toUpperCase() + name.slice(1)
    spot.position.set(...at)
    root.add(spot)
  }
  const outline = sideOutline(root)
  Object.assign(root.userData, { places, outline })
  return { root, nodes, places, outline, ...more }
}
