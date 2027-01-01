import { Matrix4, DataTexture, LinearFilter, SRGBColorSpace, Vector3 } from 'three'
import { along, curve, cycleGeometries, cycleLayers, cycleMaterials, cycleModel, cycleOptions, cyclePieces, lathe, onGround, rubber, shift } from './cycle-parts.js'

// A rental e-scooter of no particular make. Metres, forward +X, up +Y and the rider's right on +Z.
// The origin is on the ground halfway between the wheels, as for the bicycle.
//
// It starts from Lunden's scooter: the service hatch on the front of the stem and one draw for
// a street full of them. Sizes are those of common rental scooters with ten-inch wheels.

const { PI, cos, hypot, max, sin } = Math, deg = PI/180
export const escooterColours = { teal: 0x16a88f, green: 0x3f9a3b, lime: 0xa9cf38, yellow: 0xe2b322, orange: 0xd9631e, red: 0xa8231c, pink: 0xd9698f, purple: 0x5b3f8c, blue: 0x2767ad, white: 0xe4e5e2, grey: 0x777d82, black: 0x1a1b1d }
const choices = { stem: ['painted', 'black', 'silver'], lights: ['off', 'on', 'none'], display: ['on', 'off'], stand: ['folded', 'down', 'none'], detail: ['high', 'low', 'far'] }
const limits = { grips: [.95, 1.2], hatch: [0, 1], steer: [-1, 1] }
const defaults = { grips: 1.1, colour: 'teal', stem: 'painted', lights: 'off', display: 'on', stand: 'folded', hatch: 0, steer: 0, detail: 'high' }
const rules = { defaults, choices, limits, colours: escooterColours }

const R = .122, TYRE = .056, HEAD = 80*deg, RAKE = .03, BASE = .9, LEAN = 9*deg, GUARD = .139, DECK = .152, OPEN = 115*deg
/** How far the handlebar turns at steer 1, in radians. */
export const scooterLock = 50*deg
const u = [-cos(HEAD), sin(HEAD), 0], n = [sin(HEAD), cos(HEAD), 0]
const rear = [-BASE/2, R, 0], front = [BASE/2, R, 0], foot = shift(front, n.map(v => -RAKE*v))
/** A point `s` up the steering axis, `a` in front of it and `z` to the right. */
const on = (s, a = 0, z = 0) => foot.map((v, i) => v + u[i]*s + n[i]*a + (i === 2 ? z : 0))
const frame = (x, y, z, at) => new Matrix4().makeBasis(new Vector3(...x), new Vector3(...y), new Vector3(...z)).setPosition(...at)
const RIGHT = [0, 0, 1], LEFT = [0, 0, -1], UP = [0, 1, 0], AHEAD = [1, 0, 0]

function layout({ grips }) {
  const top = (grips - .012 - foot[1])/u[1], clamp = on(top), look = 32*deg
  // Half a handlebar, a little swept back.
  const half = [[.004, .012, 0], [.004, .012, .06], [-.002, .014, .15], [-.03, .012, .25]], bar = s => half.map(([x, y, z]) => shift(clamp, [x, y, s*z]))
  const eye = frame(RIGHT, [cos(look), sin(look), 0], [-sin(look), cos(look), 0], shift(clamp, [.012, .04, 0]))
  return { top, clamp, bar, eye, hatch: (.79*grips - foot[1])/u[1] }
}
const HATCH = [.056, .15], FACE = .05, hinge = l => on(l.hatch, FACE, -HATCH[0]/2)

function pieces(o, l) {
  const high = o.detail === 'high', low = o.detail === 'low', far = o.detail === 'far', pick = (a, b, c) => high ? a : low ? b : c
  const colour = escooterColours[o.colour] ?? o.colour, kit = cyclePieces(high ? {} : { body: colour }), both = f => { f(1); f(-1) }
  const stem = { painted: 'paint', black: 'black', silver: 'alloy' }[o.stem], side = (p, z) => [p[0], p[1], z], { top, clamp } = l

  // The deck holds the battery. Its top is rubber, with ribs along it.
  kit.on('Frame')
  const flat = y => frame(AHEAD, LEFT, UP, [-.035, y, 0])
  kit.block('paint', [.51, .168, .03], high ? [[.016, -.07], [.004, -.064, 1], [0, -.054, 1], [0, -.008, 1], [.0025, -.0022, 1], [.008, 0]] : [[.006, -.07], [0, 0]], flat(DECK), pick(7, 1, 1), [high, true])
  kit.block('tape', [.47, .15, .022], high ? [[0, -.001], [0, .003], [.002, .0045]] : [[0, .003]], flat(DECK), pick(6, 1, 1), [false, true])
  if (high) {
    for (let i = 0; i < 11; i++) kit.block('rubber', [i % 10 ? .45 : .43, .0055, .0027], [[0, .0035], [0, .0055, 1], [.0012, .0065]], frame(AHEAD, LEFT, UP, [-.035, DECK, (i - 5)*.0128]), 3, [false, true])
    both(s => { kit.block('amber', [.07, .017, .006], [[0, 0], [0, .002, 1], [.0015, .003]], frame([s, 0, 0], UP, [0, 0, s], [-.16, DECK - .03, s*.0835]), 4, [false, true])
      for (const x of [-.24, -.07, .1, .17]) kit.spin('steel', [[0, .0], [.004, 0, .001], [.004, .002, .001], [0, .0025]], 8, [x, DECK - .03, s*.0838], [0, 0, s]) })
  }
  // Two arms hold the rear wheel, with the mudguard between them.
  both(s => high ? kit.plate('paint', [[-.25, .09], [-.25, .146], [-.3, .148], [-.43, .146], [-.47, .134], [-.474, .112], [-.455, .1], [-.34, .088]], s*.0485 - .005, .01) : kit.box('paint', [.2, .036, .01], [-.365, .121, s*.046]))
  const arc = ([x, y], from, to, k) => Array.from({ length: k + 1 }, (_, i) => { const a = (from + (to - from)*i/k)*deg; return [x + GUARD*cos(a), y + GUARD*sin(a), cos(a), sin(a)] })
  const guard = high ? [[-.018, -.033], [-.004, -.031, .006], [.004, -.018, .012], [.004, .018, .012], [-.004, .031, .006], [-.018, .033]] : [[-.012, -.033], [.004, -.02], [.004, .02], [-.012, .033]].slice(...pick([0], [0], [1, 3]))
  kit.sheet('black', arc(rear, 14, 158, pick(30, 5, 3)), guard)
  if (high) {
    kit.sheet('rubber', arc(rear, 157, 182, 6), [[-.01, -.032], [.002, -.012, .02], [.002, .012, .02], [-.01, .032]])
    both(s => kit.tube('dark', curve([[-.3, .146, s*.044], [-.32, .2, s*.037], [-.37, .235, s*.033]], 8), .004, 8))
    nuts(kit, rear, .0535)
  }
  // The neck rises from the deck to the tube that holds the stem.
  const neck = [[.13, .116, 0], [.2, .128, 0], [.29, .225, 0], on(.262)]
  kit.tube(stem, high ? curve(neck, 18) : far ? [neck[1], neck[3]] : neck.slice(1), high ? Array.from({ length: 19 }, (_, i) => .036 - .009*i/18) : pick(0, .031, .031), pick(22, 5, 3), { up: [-.75, .66, 0], flat: .8 })
  kit.tube(stem, [on(.2), on(.315)], .0285, pick(26, 6, 4))
  if (high) {
    for (const s of [.2, .315]) kit.spin('dark', [[.02, -.006], [.03, -.006, .002], [.03, .006, .002], [.02, .006]], 28, on(s), u)
    kit.tube('cable', curve([on(.43, -.024, .012), on(.4, -.055, .016), on(.33, -.062, .014), [.33, .3, .006], [.25, .205, .004]], 20), .0036, 8)
    kit.spin('plastic', [[0, 0], [.009, 0, .002], [.0065, .012, .002], [0, .012]], 14, [.262, .222, .003], [-.6, .75, 0])
  }

  // Wheels: rubber on a cast rim, with the motor in the front hub.
  const wheel = (at, hub) => {
    const segs = pick(56, 14, 9), half = TYRE/2, middle = R - half, seat = R - TYRE + .006
    if (!high) {
      const wide = half*.96
      kit.add('rubber', lathe(low ? [[seat, -wide*.8], [R - .008, -wide*.8], [R, 0], [R - .008, wide*.8], [seat, wide*.8]] : [[seat, -wide*.8], [R, 0], [seat, wide*.8]], segs).rotateZ(-PI/2).translate(...at))
      // The covers have fewer sides than the tyre, so they reach into it: their flat sides would leave slits.
      const sides = low ? 8 : 6, into = (seat + .002)/cos(PI/sides)
      both(s => { const g = lathe([[into, s*wide*.55], [0, s*.03]].slice(0, 2)[s > 0 ? 'slice' : 'toReversed'](), sides); kit.add('dark', half2(g).translate(...at)) })
      return
    }
    rubber(kit, at, { radius: R, tyre: TYRE, segs, stripe: false })
    kit.spin('dark', [[seat + .004, -.021], [seat - .004, -.021, .002], [seat - .012, -.012, .003], [seat - .012, .012, .003], [seat - .004, .021, .002], [seat + .004, .021]], segs, at)
    if (hub) {
      // The motor's two covers, with their screws.
      kit.spin('dark', [[0, -.036], [.016, -.036, .003], [.022, -.029, .004], [.05, -.026, .006], [seat - .01, -.016, .003], [seat - .01, .016, .003], [.05, .026, .006], [.022, .029, .004], [.016, .036, .003], [0, .036]], segs, at)
      both(s => { for (let i = 0; i < 8; i++) { const a = i*PI/4; kit.spin('steel', [[0, 0], [.0032, 0, .0008], [.0032, .002, .0008], [0, .0024]], 8, [at[0] + .043*cos(a), at[1] + .043*sin(a), s*.0265], [0, 0, s]) } })
    } else {
      for (let i = 0; i < 5; i++) { const a = PI/2 + i*PI*.4; kit.tube('dark', [[at[0] + .016*cos(a), at[1] + .016*sin(a), 0], [at[0] + .045*cos(a), at[1] + .045*sin(a), 0], [at[0] + (seat - .008)*cos(a), at[1] + (seat - .008)*sin(a), 0]], [.017, .012, .015], 16, { up: [0, 0, 1], flat: .8 }) }
      kit.spin('dark', [[0, -.034], [.014, -.034, .003], [.03, -.021, .005], [.03, .021, .005], [.014, .034, .003], [0, .034]], 40, at)
      // The drum of the brake and its arm.
      kit.on('Frame')
      kit.spin('alloy', [[0, -.041], [.03, -.041, .003], [.034, -.03, .003], [.034, -.024]].map(([r, z, f]) => f ? [r, z, f] : [r, z]), 32, at)
      kit.tube('steel', [[at[0], at[1], -.043], [at[0] + .05, at[1] - .03, -.043]], .0035, 8, { caps: true })
      kit.tube('cable', curve([[at[0] + .05, at[1] - .03, -.043], [at[0] + .1, at[1] - .035, -.05], [-.28, .084, -.05], [-.2, .078, -.03]], 12), .0025, 6)
    }
  }
  kit.on('RearWheel'); wheel(rear, false)
  kit.on('FrontWheel'); wheel(front, true)

  kit.on('Steering')
  // Fork and front mudguard.
  both(s => high ? kit.tube(stem, curve([on(.178, 0, s*.012), on(.176, .002, s*.036), on(.15, .006, s*.051), on(.08, .018, s*.052), side(front, s*.052)], 16), Array.from({ length: 17 }, (_, i) => .014 + .003*(i/16)**2), 16, { caps: true, up: RIGHT, flat: .55 }) : kit.tube(stem, [on(.205, 0, s*.018), side(front, s*.046)], .013, pick(0, 4, 3)))
  if (high) { nuts(kit, front, .061); both(s => kit.spin(stem, [[0, .045], [.02, .045, .002], [.02, .0612, .002], [0, .0612]], 28, front, [0, 0, s])); kit.spin(stem, [[0, -.014], [.027, -.014, .004], [.027, .014, .004], [0, .014]], 28, on(.184), u) }
  kit.sheet('black', arc(front, 48, 168, pick(26, 4, 3)), guard)
  // The stem stands in a joint that folds, with its lever behind.
  const tall = on(top)
  kit.tube(stem, [on(.315), tall], pick(.0235, .0245, .0245), pick(26, 6, 4))
  if (high) {
    kit.spin('dark', [[.02, -.034], [.0315, -.034, .003], [.0315, .034, .003], [.02, .034]], 30, on(.362), u)
    kit.spin('steel', [[0, -.036], [.007, -.036, .001], [.007, .036, .001], [0, .036]], 16, on(.335, -.026))
    kit.tube('dark', curve([on(.335, -.03), on(.35, -.043), on(.39, -.045), on(.42, -.037)], 12), [.006, .007, .0075, .008, .0085, .009, .009, .009, .009, .0085, .008, .007, .005], 14, { caps: true, up: RIGHT, flat: 1.3 })
  } else if (low) kit.tube('dark', [on(.328), on(.396)], .0315, 6)

  // The box on the stem with its service hatch.
  const face = frame(LEFT, u, n, on(l.hatch)), [w, h] = HATCH
  if (high) {
    kit.block('plastic', [w + .012, h + .016, .014], [[.004, .004], [0, .01, 1], [0, FACE - .004, 1], [.0015, FACE - .0005, 1], [.0035, FACE], [.008, FACE], [.008, .026]], face, 6)
    // Behind it: a board with its parts, and the wires to it.
    const at = (x, y, z) => new Vector3(x, y, z).applyMatrix4(face).toArray()
    kit.block('board', [.038, .11, .002], [[0, .027], [0, .0295]], face, 1)
    for (const [x, y, a, b, c, finish] of [[0, .03, .016, .016, .003, 'black'], [-.008, -.005, .01, .014, .002, 'black'], [.01, -.008, .008, .02, .006, 'clear'], [0, -.038, .026, .008, .008, 'plastic'], [-.012, .05, .006, .006, .009, 'alloy'], [.012, .05, .005, .007, .004, 'amber']]) kit.block(finish, [a, b, .001], [[0, .0294], [0, .0295 + c]], new Matrix4().copy(face).multiply(new Matrix4().makeTranslation(x, y, 0)), 1)
    for (const [i, finish] of ['red', 'cable', 'amber'].entries()) kit.tube(finish, curve([at(-.008 + .008*i, -.038, .037), at(-.01 + .011*i, -.052, .045), at(-.004 + .006*i, -.064, .032)], 8), .0013, 6)
    kit.on('Hatch')
    kit.block('dark', [w - .006, h - .006, .009], [[0, FACE - .003], [0, FACE + .001, 1], [.0012, FACE + .0022]], face, 6)
    for (const x of [-1, 1]) for (const y of [-1, 1]) kit.spin('steel', [[0, 0], [.0038, 0, .0008], [.0038, .0012, .0008], [.0018, .0012], [0, .0004]], 12, at(x*(w/2 - .01), y*(h/2 - .01), FACE + .002), n)
    kit.on('Steering')
  } else if (low) {
    kit.block('plastic', [w + .008, h + .012, .012], [[0, .0], [0, FACE]], face, 1, [false, true])
    kit.on('Hatch').block('dark', [w - .006, h - .006, .009], [[0, FACE + .002]], face, 1, [false, true])
    kit.on('Steering')
  } else kit.box('plastic', [.05, h, w], on(l.hatch, .025), PI/2 - HEAD)

  // Handlebar, grips, levers, throttle and bell.
  const line = s => curve(l.bar(s), 50), bare = pick(14, 2, 1), held = s => Array.from({ length: bare + 1 }, (_, i) => line(s)[Math.round(29*i/bare)])
  kit.tube('dark', [...held(-1).reverse(), ...held(1).slice(1)], .0125, pick(16, 4, 3))
  both(s => {
    const c = line(s), m = pick(12, 1, 1), g = Array.from({ length: m + 1 }, (_, i) => c[Math.round(27 + 23*i/m)])
    kit.tube('grip', g, high ? g.map((_, i) => i === 0 || i === m ? .0185 : .0155 + .0014*(i % 2)) : .0165, pick(20, 5, 3), { caps: !far })
    if (far) return
    const p = c[21], push = (q, a, y) => [q[0] + a, q[1] + y, q[2]]
    kit.tube('dark', high ? curve([push(p, .01, -.002), push(c[25], .034, -.006), push(c[36], .044, -.012), push(c[46], .038, -.018)], 14) : [push(p, .012, 0), push(c[44], .044, -.016)], pick(.0058, .0065, 0), pick(10, 3, 3), { caps: high, up: UP, flat: .7 })
    if (!high) return
    kit.spin('dark', [[.0115, -.011], [.0175, -.011, .002], [.0175, .011, .002], [.0115, .011]], 20, p, c[23].map((v, i) => v - c[19][i]))
    kit.tube('cable', curve([push(p, .012, -.002), [p[0] + .05, p[1] - .012, s*.07], [clamp[0] + .055, clamp[1] - .05, s*.03], on(top - .1, .022, s*.006)], 16), .0026, 6)
  })
  if (high) {
    const c = line(1), t = c[25], b = line(-1)[15]
    // The throttle lies under the right thumb. The bell is on the left.
    kit.spin('plastic', [[.0115, -.008], [.021, -.008, .003], [.021, .008, .003], [.0115, .008]], 24, t, c[27].map((v, i) => v - c[23][i]))
    kit.tube('plastic', curve([shift(t, [-.012, -.012, 0]), shift(t, [-.03, -.02, .002]), shift(t, [-.042, -.018, .005])], 8), [.006, .007, .008, .009, .0095, .01, .0095, .008, .005], 14, { caps: true, up: UP, flat: .5 })
    kit.spin('chrome', [[0, .019], [.012, .017, .005], [.022, .004, .007], [.023, -.003, .001], [.021, -.003], [0, -.003]].toReversed(), 28, shift(b, [0, .022, 0]), UP)
    kit.tube('steel', [shift(b, [0, .006, 0]), shift(b, [0, .022, 0])], .006, 10)
    kit.spin('dark', [[.018, -.03], [.029, -.03, .004], [.029, .02, .004], [.016, .02]], 28, on(top - .004), u)
  }

  // The display looks up at the rider.
  const screen = [.06, .084]
  if (!far) {
    kit.block('plastic', [screen[0] + .018, screen[1] + .026, .014], high ? [[.01, -.022], [.002, -.014, 1], [0, -.004, 1], [.0012, -.0005, 1], [.0035, 0]] : [[.006, -.016], [0, 0]], l.eye, pick(8, 1, 1), [high, true])
    if (high || o.display === 'off') kit.block('screen', [screen[0] + .006, screen[1] + .006, .005], [[0, .0006]], l.eye, pick(5, 1, 1), [false, true])
    if (o.display === 'on') {
      const g = kit.block('display', [...screen, 0], [[0, .0012]], l.eye, 1, [false, true]), back = new Matrix4().copy(l.eye).invert(), p = new Vector3(), uv = g.attributes.uv
      for (let i = 0; i < uv.count; i++) { p.fromBufferAttribute(g.attributes.position, i).applyMatrix4(back); uv.setXY(i, p.x/screen[0] + .5, p.y/screen[1] + .5) }
    }
  } else kit.box('plastic', [.1, .02, .08], shift(clamp, [.01, .03, 0]), 32*deg)

  if (o.lights !== 'none') {
    const lit = o.lights === 'on', s = top - .075, away = frame(LEFT, u, n, on(s))
    kit.block('plastic', [.046, .05, pick(.02, .01, .01)], high ? [[.006, .01], [0, .016, 1], [0, .036, 1], [.002, .039]] : [[0, .036]], away, pick(7, 1, 1), [false, true])
    kit.block(lit ? 'lit' : 'clear', [.036, .038, pick(.016, .008, .008)], high ? [[0, .0385], [.001, .0405, 1], [.005, .042]] : [[0, .038]], away, pick(7, 1, 1), [false, true])
    kit.on('Frame')
    const a = 150*deg, back = frame(RIGHT, [sin(a), -cos(a), 0], [cos(a), sin(a), 0], rear)
    if (high) kit.block('plastic', [.05, .034, .01], [[0, GUARD], [0, GUARD + .008]], back, 5)
    kit.block(lit ? 'litRed' : 'red', [.042, .026, .008], high ? [[0, GUARD + .007], [0, GUARD + .012, 1], [.002, GUARD + .0145]] : [[0, GUARD + .002], [0, GUARD + .013]].slice(far ? 1 : 0), back, pick(5, 1, 1), [false, true])
  }
  if (o.stand !== 'none' && !(far && o.stand === 'folded')) {
    const at = [-.02, .088, -.062], tip = [.02, .2*Math.tan(LEAN) + pick(.0081, .0037, .0037), -.2]
    // Sweep back below the deck, leaving room for the rubber foot.
    const axis = kit.stand(at, tip, [-.215, .042, -.12], LEAN, o.stand === 'down')
    kit.tube('zinc', [at, along(at, tip, .5), tip], pick([.0085, .0075, .007], .0075, .0075), pick(12, 3, 3))
    if (high) kit.tube('rubber', [along(at, tip, .92), shift(tip, [0, .002, 0])], .0105, 12, { caps: true })
    if (high) {
      kit.on('Frame')
      kit.block('dark', [.06, .03, .006], [[0, 0], [0, .012]], frame(AHEAD, LEFT, UP, [-.02, .074, -.058]), 4)
      kit.spin('steel', [[0, -.02], [.006, -.02, .001], [.006, .02, .001], [0, .02]], 14, at, axis)
    }
  }
  return { parts: kit.parts, stand: kit.hinge }
}
const nuts = (kit, at, z) => { for (const s of [-1, 1]) kit.spin('steel', [[0, 0], [.0115, 0], [.0115, .006, .002], [.007, .008], [.007, .012, .001], [0, .012]], 6, [at[0], at[1], s*z], [0, 0, s]) }
// A lathe whose last ring is a point has an empty triangle in each step.
const half2 = g => { const p = g.attributes.position, i = g.index.array, keep = []; for (let k = 0; k < i.length; k += 3) { const t = [i[k], i[k + 1], i[k + 2]]; if (new Set(t.map(v => [p.getX(v), p.getY(v)].map(x => x.toFixed(6)).join())).size === 3) keep.push(...t) } g.setIndex(keep); return g }

// Seven strokes of a digit: top, upper right, lower right, bottom, lower left, upper left, middle.
const DIGITS = ['1111110', '0110000', '1101101', '1111001', '0110011', '1011011', '1011111', '1110000', '1111111', '1111011']
/** The picture on the display, for a speed in km/h and a charge from 0 to 1. A host can put its own texture there instead. */
export function scooterScreen({ speed = 0, charge = .8 } = {}) {
  const w = 120, h = 168, data = new Uint8Array(4*w*h), fill = (x0, y0, x1, y1, c) => { for (let y = Math.round(y0); y < y1; y++) for (let x = Math.round(x0); x < x1; x++) data.set(c, 4*((h - 1 - y)*w + x)) }
  for (let i = 3; i < data.length; i += 4) data[i] = 255
  const light = [214, 244, 236, 255], dim = [26, 40, 38, 255], text = String(Math.min(99, Math.max(0, Math.round(speed))))
  const W = 38, H = 74, t = 9, x0 = (w - text.length*W - (text.length - 1)*12)/2, y0 = 34
  ;[...text].forEach((d, i) => {
    const x = x0 + i*(W + 12), m = y0 + (H - t)/2
    for (const [k, box] of [[x + 2, y0, x + W - 2, y0 + t], [x + W - t, y0 + 2, x + W, m + t/2], [x + W - t, m + t/2, x + W, y0 + H - 2], [x + 2, y0 + H - t, x + W - 2, y0 + H], [x, m + t/2, x + t, y0 + H - 2], [x, y0 + 2, x + t, m + t/2], [x + 4, m, x + W - 4, m + t]].entries()) if (DIGITS[d][k] === '1') fill(...box, light)
  })
  // Battery in ten steps, and a light that says it is on.
  for (let i = 0; i < 10; i++) fill(14 + i*9.3, 132, 14 + i*9.3 + 7, 146, i < Math.round(charge*10) ? charge > .2 ? [84, 214, 120, 255] : [236, 92, 60, 255] : dim)
  fill(108, 136, 111, 142, dim); fill(54, 14, 66, 17, [90, 200, 180, 255])
  const texture = new DataTexture(data, w, h)
  Object.assign(texture, { colorSpace: SRGBColorSpace, magFilter: LinearFilter, minFilter: LinearFilter, needsUpdate: true })
  return texture
}

function plan(options) {
  const o = cycleOptions(options, rules), l = layout(o), { parts, stand } = pieces(o, l), xy = p => [p[0], p[1]], grip = s => along(curve(l.bar(s), 50)[27], curve(l.bar(s), 50)[50], .5)
  const pivots = { stand, rear: xy(rear), front: xy(front), steer: { at: xy(foot), axis: xy(u) }, hatch: hinge(l) }
  const places = {
    deck: { x: [-.27, .2], y: DECK + .0055, z: .075 }, hands: { left: grip(-1), right: grip(1) }, display: new Vector3().setFromMatrixPosition(l.eye).toArray(), hatch: on(l.hatch, FACE), bell: shift(curve(l.bar(-1), 50)[15], [0, .03, 0]),
    wheelbase: BASE, wheelRadius: R, wheels: { rear, front }, steering: pivots.steer, lean: o.stand === 'down' ? LEAN : 0,
    footprint: { x0: -BASE/2 - .16, x1: BASE/2 + R, z0: -.27, z1: .27 }
  }
  return { o, parts, pivots, places }
}
const materialsOf = o => cycleMaterials(escooterColours[o.colour] ?? o.colour, { high: o.detail === 'high', display: scooterScreen })

/**
 * An e-scooter with its wheels, its steering and the hatch on its stem as nodes. turn({ wheel, steer }) poses it in radians, as for
 * the bicycle, and hatch(0–1) opens the lid. With the stand down it leans on it.
 */
export function escooter(options = {}) {
  const { o, parts, pivots, places } = plan(options), { root, nodes, turn } = cycleModel('Escooter', parts, pivots, materialsOf(o)), hatch = open => openHatch(root, open)
  turn({ steer: o.steer*scooterLock })
  hatch(o.hatch)
  root.rotation.x = -places.lean
  onGround(root)
  root.userData = { places, pivots }
  return { root, nodes, turn, hatch, places, pivots }
}
/** Opens the lid of a built or reloaded scooter, from 0 to 1. */
export function openHatch(root, open) {
  if (!(open >= 0 && open <= 1)) throw RangeError('Check hatch')
  const node = root.getObjectByName('Hatch')
  if (node) node.rotation.set(0, open*OPEN, 0)
}

/** The same scooter for hosts that draw many, as bicycleFleet. One draw, and one more for a display that is on. The hatch stays closed. */
export function escooterFleet(options = {}) {
  const { o, parts, pivots, places } = plan({ detail: 'low', display: 'off', ...options })
  if (o.hatch) throw RangeError('A fleet keeps its hatches closed')
  return { layers: cycleLayers(parts, materialsOf(o), pivots.stand), pivots, places }
}
export { cyclePoint, cycleTurns, poseCycle, turnCycle } from './cycle-parts.js'
