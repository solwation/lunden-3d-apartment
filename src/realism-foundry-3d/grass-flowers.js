import { clamp, linear, ownGrass, smooth } from './grass-parts.js'
import { random } from './noise.js'

// Flowers of lawns and meadows, in plain numbers. Each has its own leaves, and a stem that the shader bends and cuts
// like a blade. Metres.

const { PI, cos, hypot, max, min, sin } = Math, TAU = 2*PI
const mix = (a, b, t) => a.map((v, i) => v + (b[i] - v)*t)

/**
 * `height` is from a low lawn to a tall meadow. `months` are when it flowers in southern Sweden, `size` is the head's
 * radius and `dot` its colour from afar. `share` is how common it is where `mixed` flowers are asked for.
 */
export const flowers = {
  dandelion: { height: [.05, .24], months: [4, 5, 6], size: .019, dot: 0xf2c40c, share: { lawn: 3, meadow: 2 } },
  daisy: { height: [.035, .09], months: [4, 5, 6, 7, 8, 9], size: .0105, dot: 0xf1eee4, share: { lawn: 6, meadow: .5 } },
  whiteClover: { height: [.05, .2], months: [6, 7, 8, 9], size: .0105, dot: 0xe9e2d4, share: { lawn: 5, meadow: 2 } },
  buttercup: { height: [.14, .58], months: [5, 6, 7, 8], size: .0115, dot: 0xf4cf10, share: { lawn: .6, meadow: 5 } },
  redClover: { height: [.1, .34], months: [6, 7, 8, 9], size: .0135, dot: 0xb0527f, share: { lawn: .4, meadow: 4 } },
  cowParsley: { height: [.3, .98], months: [5, 6], size: .052, dot: 0xefeee2, share: { lawn: 0, meadow: 1.6 } }
}
/** Flowers per square metre of each kind, from a name, `mixed` with a total, or `{ daisy: 12, buttercup: 4 }`. */
export function flowerMix({ type, season, flowers: wanted = ownGrass(type).flowers, bloom = 12, month = ownGrass(type, season).month }) {
  if (!Number.isFinite(bloom) || bloom < 0 || bloom > 80) throw RangeError('Invalid bloom: ' + bloom)
  if (!Number.isInteger(month) || month < 1 || month > 12) throw RangeError('Invalid month: ' + month)
  if (typeof wanted === 'object' && wanted) {
    let sum = 0
    for (const [name, n] of Object.entries(wanted)) { if (!Object.hasOwn(flowers, name) || !(n >= 0)) throw RangeError(`Invalid flowers: ${name} ${n}`); sum += n }
    if (sum > 80) throw RangeError('Invalid flowers: ' + sum + ' per square metre')
    return Object.fromEntries(Object.entries(wanted).filter(([, n]) => n > 0))
  }
  if (wanted === 'none' || !bloom) return {}
  if (Object.hasOwn(flowers, wanted)) return { [wanted]: bloom }
  if (wanted !== 'mixed') throw RangeError('Invalid flowers: ' + wanted)
  const where = ['long', 'meadow'].includes(type) ? 'meadow' : 'lawn', here = Object.entries(flowers).filter(([, f]) => f.months.includes(month) && f.share[where]), all = here.reduce((s, [, f]) => s + f.share[where], 0)
  return Object.fromEntries(here.map(([name, f]) => [name, bloom*f.share[where]/all]))
}

/**
 * One plant as triangles. A vertex sits `offset` metres from a point that is the share `on` of the way up the stem, so
 * the stem can have any height. `head` is 1 for what goes when the stem is cut.
 */
export function flowerShape(name, full) {
  const offset = [], normal = [], colour = [], on = [], head = [], index = [], r = random([...name].reduce((s, c) => s*31 + c.charCodeAt() | 0, 7))
  const put = (p, n, c, at, top) => { const l = hypot(...n) || 1; offset.push(...p); normal.push(...n.map(v => v/l)); colour.push(...c); on.push(at); head.push(top); return on.length - 1 }
  const tri = (a, b, c) => index.push(a, b, c), green = linear(0x5b8a35), deep = linear(0x3f6a2a), rod = linear(0x86a258)
  /** A three-sided stem between two shares of the height, leaning out by `to`. */
  const stem = (from, until, thick, c, [ax, az] = [0, 0], [bx, bz] = [0, 0], steps = full ? 3 : 1, top = 0) => {
    let last
    for (let i = 0; i <= steps; i++) {
      const t = i/steps, ring = [0, 1, 2].map(k => { const a = TAU*k/3; return put([ax + (bx - ax)*t + thick*cos(a), 0, az + (bz - az)*t + thick*sin(a)], [cos(a), .5, sin(a)], c.map(v => v*(.55 + .45*t)), from + (until - from)*t, top) })
      if (last) for (let k = 0; k < 3; k++) { const q = (k + 1) % 3; tri(last[k], ring[k], last[q]); tri(last[q], ring[k], ring[q]) }
      last = ring
    }
  }
  /** Petals round a middle: each is a kite from r0 to r1 that rises by `lift`. */
  const petals = (count, r0, r1, wide, lift, c, tip, { at = 1, y = 0, x = 0, z = 0, turn = 0, top = 1, blunt = false } = {}) => {
    for (let i = 0; i < count; i++) {
      const a = turn + TAU*(i + .3*r())/count, q = r1*(.92 + .16*r()), p = (d, s, h) => [x + d*cos(a) - s*sin(a), y + h, z + d*sin(a) + s*cos(a)], n = [-.35*cos(a), 1, -.35*sin(a)], tone = .9 + .2*r(), dye = (v, k) => v.map(w => min(1, w*tone*k))
      const foot = put(p(r0, 0, 0), n, dye(c, .8), at, top), left = put(p(r0 + (q - r0)*.66, wide, lift*.6), n, dye(mix(c, tip, .6), 1), at, top), right = put(p(r0 + (q - r0)*.66, -wide, lift*.6), n, dye(mix(c, tip, .6), 1), at, top)
      if (blunt) { const a1 = put(p(q, wide*.55, lift), n, dye(tip, 1), at, top), b1 = put(p(q, -wide*.55, lift), n, dye(tip, 1), at, top); tri(foot, left, right); tri(left, a1, right); tri(right, a1, b1) } else { const end = put(p(q, 0, lift), n, dye(tip, 1), at, top); tri(foot, left, right); tri(left, end, right) }
    }
  }
  const dome = (radius, high, sides, c, tip, { at = 1, y = 0, x = 0, z = 0, top = 1, under } = {}) => {
    const mid = put([x, y + high, z], [0, 1, 0], tip, at, top), ring = Array.from({ length: sides }, (_, i) => { const a = TAU*i/sides; return put([x + radius*cos(a), y, z + radius*sin(a)], [cos(a), .6, sin(a)], c, at, top) })
    for (let i = 0; i < sides; i++) tri(mid, ring[(i + 1) % sides], ring[i])
    if (under) { const low = put([x, y - under, z], [0, -.4, 0], green, at, top); for (let i = 0; i < sides; i++) tri(low, ring[i], ring[(i + 1) % sides]) }
  }
  /** A leaf that bows out from the stem's share `at`: half widths along its length, and how high it rises. */
  const leaf = (a, long, halves, rise, { at = 0, from = 0, c = green, tip = deep, top = 0, mark } = {}) => {
    let last
    for (const [i, half] of halves.entries()) {
      const t = i/(halves.length - 1), d = from + long*t, y = rise*sin(PI*min(1, t*.75)) + .002, e = mix(c, tip, t), lit = mark && i === mark ? 1.5 : 1
      const row = [1, 0, -1].map(s => put([d*cos(a) - s*half*sin(a), y + (s ? half*.35 : 0), d*sin(a) + s*half*cos(a)], [-.25*cos(a) - .3*s*sin(a), 1, -.25*sin(a) + .3*s*cos(a)], e.map(v => v*(s ? 1 : 1.18)*lit*(.72 + .28*t)), at, top))
      if (last) for (const [p, q] of [[0, 1], [1, 2]]) { tri(last[p], row[p], row[q]); tri(last[p], row[q], last[q]) }
      last = row
    }
  }
  const trefoil = (at, x, z, size, a0) => {
    for (let i = 0; i < 3; i++) {
      const a = a0 + TAU*i/3, wide = size*.42, p = (d, s, h) => [x + d*cos(a) - s*sin(a), h, z + d*sin(a) + s*cos(a)], n = [-.2*cos(a), 1, -.2*sin(a)]
      const foot = put(p(.001, 0, 0), n, deep, at, 0), l = put(p(size*.55, wide, size*.12), n, green, at, 0), m = put(p(size*.55, 0, 0), n, green.map(v => v*1.5), at, 0), q = put(p(size*.55, -wide, size*.12), n, green, at, 0), end = put(p(size, 0, size*.05), n, deep.map(v => v*1.15), at, 0)
      const wideAt = (s, d, k) => put(p(size*d, s*wide*k, size*.1), n, green, at, 0), l2 = wideAt(1, .85, .72), q2 = wideAt(-1, .85, .72), l0 = wideAt(1, .25, .66), q0 = wideAt(-1, .25, .66)
      for (const [u, v] of [[foot, l0], [l0, l], [l, l2], [l2, end], [end, q2], [q2, q], [q, q0], [q0, foot]]) tri(u, v, m)
    }
  }
  const kind = flowers[name]
  if (!full) {
    // From some metres away: a stem, a bright ragged disc and nothing more. The instance gives the colour.
    const [a, b, c, d] = [[0, -1], [0, 1], [1, -1], [1, 1]].map(([t, s]) => put([.001*s, 0, .0006*s], [0, .5, 1], rod.map(v => v*(.55 + .45*t)), t, 0))
    tri(a, b, c); tri(b, d, c)
    petals(6, .1, 1, .42, .12, [.8, .8, .8], [1, 1, 1])
  } else if (name === 'dandelion') {
    const gold = linear(0xf0b500), lemon = linear(0xfbd92a)
    stem(0, 1, .0016, linear(0xa8a86a))
    dome(.0075, .002, 8, green, gold, { y: -.001, under: .009 })
    petals(21, .002, kind.size, .0019, .0012, gold, lemon, { blunt: true })
    petals(16, .001, kind.size*.74, .0017, .0045, gold, lemon, { y: .0012, turn: .2, blunt: true })
    petals(10, 0, kind.size*.42, .0015, .0055, linear(0xe09a00), gold, { y: .003, turn: .4 })
    for (let i = 0; i < 7; i++) leaf(TAU*(i + .5*r())/7, .07 + .04*r(), [.0015, .006, .0025, .009, .0035, .012, .0055, .012, .007, 0], .012 + .02*r())
  } else if (name === 'daisy') {
    const white = linear(0xf4f1ea), blush = linear(0xf3dfe2), yolk = linear(0xe9b514)
    stem(0, 1, .0007, rod)
    petals(19, .002, kind.size, .00085, .0009, white, r() > .5 ? white : blush, { blunt: true })
    petals(15, .002, kind.size*.9, .0008, .0018, white, white, { turn: .2, y: .0004, blunt: true })
    dome(.0034, .0019, 8, linear(0xd39a10), yolk, { y: .0008, under: .002 })
    for (let i = 0; i < 6; i++) leaf(TAU*(i + .5*r())/6, .024 + .012*r(), [.0015, .002, .0055, .006, 0], .004)
  } else if (name === 'buttercup') {
    const wax = linear(0xf6d012), pale = linear(0xffe44a)
    stem(0, 1, .0009, rod)
    // Two side stems with a flower and a bud.
    const arms = [[.62, .93, .05, .9], [.5, .8, -.045, 2.3]]
    for (const [from, until, out, a] of arms) stem(from, until, .0007, rod, [0, 0], [out*cos(a), out*sin(a)], 1, 1)
    const cup = (at, x, z, size) => { petals(5, .0008, size, size*.52, size*.5, wax, pale, { at, x, z, turn: at*5, blunt: true }); dome(size*.3, size*.28, 6, linear(0xc99c0c), linear(0xe6c52c), { at, x, z, y: .0008, under: .002 }) }
    cup(1, 0, 0, kind.size)
    cup(.93, .05*cos(.9), .05*sin(.9), kind.size*.85)
    dome(.003, .004, 5, green, wax, { at: .8, x: -.045*cos(2.3), z: -.045*sin(2.3), under: .003 })
    for (let i = 0; i < 4; i++) { const a = TAU*(i + .4*r())/4; for (let k = -2; k < 3; k++) leaf(a + k*.4, .05 + .02*r() - .006*Math.abs(k), [.0007, .001, .0042, .0052, .003, 0], .028) }
    for (let k = 0; k < 3; k++) leaf(1.2 + k*.45, .045, [.0008, .003, .002, 0], .008, { at: .55 })
  } else if (name === 'whiteClover' || name === 'redClover') {
    const red = name === 'redClover', light = linear(red ? 0xd07aa4 : 0xf3eee4), dark = linear(red ? 0x9a3b6e : 0xcdb99a), R = kind.size
    stem(0, 1, red ? .0011 : .0009, rod)
    dome(R*.62, R*1.35, 7, dark.map(v => v*.5), light.map(v => v*.7), { y: R*.12, under: R*.3 })
    // A round head of many small florets, pale above and browner below where they are older.
    for (const [ring, count] of [[-.45, 11], [.02, 14], [.45, 12], [.85, 7]]) for (let i = 0; i < count; i++) {
      const a = TAU*(i + .5*ring + .3*r())/count, c0 = cos(ring*1.35), s0 = sin(ring*1.35), p = (q, s, up) => { const d = R*c0*q; return [d*cos(a) - s*sin(a), R*(.75 + .95*s0*q) + up, d*sin(a) + s*cos(a)] }, n = [c0*cos(a), s0 + .35, c0*sin(a)], tone = smooth(-.7, .5, ring), c = mix(dark, light, tone).map(v => v*(.85 + .3*r()))
      const b1 = put(p(.5, R*.16, 0), n, c.map(v => v*.6), 1, 1), b2 = put(p(.5, -R*.16, 0), n, c.map(v => v*.6), 1, 1), e1 = put(p(1, R*.1, R*.16), n, c, 1, 1), e2 = put(p(1, -R*.1, R*.16), n, c, 1, 1)
      tri(b1, e1, b2); tri(b2, e1, e2)
    }
    if (red) trefoil(.94, 0, 0, .03, .5)
    for (let i = 0; i < 6; i++) { const a = TAU*(i + .5*r())/6, d = red ? .018 + .02*r() : .025 + .035*r(), at = (red ? .35 : .5) + .3*r(); stem(0, at, .0005, rod, [0, 0], [d*cos(a), d*sin(a)], 2); trefoil(at, d*cos(a), d*sin(a), (red ? .027 : .017)*(.85 + .3*r()), a) }
  } else {
    // Cow parsley: umbels of small umbels on a few side stems, and leaves like a fern's.
    const white = linear(0xf3f2e8), cream = linear(0xdcdcc4)
    stem(0, 1, .0022, linear(0x7f9a58))
    const umbel = (at, x, z, R) => {
      for (let i = 0; i < 11; i++) {
        const a = TAU*i/11*(i < 8 ? 11/8 : 11/3) + .2*r(), d = R*(i < 8 ? .8 : .33)*(.9 + .2*r()), cx = x + d*cos(a), cz = z + d*sin(a), y = R*(.24 - .12*(d/R)**2)
        const low = [-1, 1].map(s => put([x - s*.0005*sin(a), -R*.5, z + s*.0005*cos(a)], [0, 1, 0], rod, at, 1)), end = put([cx, y, cz], [0, 1, 0], rod, at, 1)
        tri(low[0], low[1], end)
        petals(6, 0, R*.25, R*.085, R*.03, cream, white, { at, x: cx, z: cz, y: y + .001, turn: i, blunt: true })
      }
    }
    for (const [from, until, out, a, R] of [[.66, .96, .075, .6, .8], [.56, .86, -.085, 1.7, .72], [.5, .78, .08, 2.9, .5]]) { stem(from, until, .0012, rod, [0, 0], [out*cos(a), out*sin(a)], 1, 1); umbel(until, out*cos(a), out*sin(a), kind.size*R) }
    umbel(1, 0, 0, kind.size)
    for (const [at, a, long, rise] of [[.02, .3, .2, .1], [.02, 2.5, .22, .12], [.02, 4.4, .2, .09], [.3, 1.3, .15, .03], [.45, 3.7, .11, .02]]) {
      leaf(a, long, [.001, .001, .001, .0006], rise, { at, c: rod })
      for (let i = 1; i < 7; i++) for (const s of [-1, 1]) {
        const t = .25 + .75*i/6.5, d = long*t, size = long*.42*(1.15 - t), y = rise*sin(PI*min(1, t*.75)), x = d*cos(a), z = d*sin(a), b = a + s*.95
        // A side leaf with teeth: three points on each of its edges.
        const p = (u, w) => [x + u*cos(b) - w*sin(b), y + .002 + .1*u, z + u*sin(b) + w*cos(b)], mid = [0, .35, .7, 1].map(u => put(p(size*u, 0), [0, 1, 0], mix(green, deep, .3*u), at, 0))
        for (let k = 0; k < 3; k++) for (const w of [-1, 1]) { const tip = put(p(size*([.45, .78, 1][k]), w*size*[.34, .25, .12][k]), [0, 1, 0], green, at, 0); tri(mid[k], tip, mid[k + 1]) }
      }
    }
  }
  return { offset: new Float32Array(offset), normal: new Float32Array(normal), colour: new Float32Array(colour), on: new Float32Array(on), head: new Uint8Array(head), index: new Uint16Array(index) }
}

/** The flowers of one square metre, in clouds from place to place. `cell` is [i, j], the metre's corner. */
export function* flowersIn(mixture, [i, j], seed, wave) {
  const r = random(Math.imul(i, 73856093) ^ Math.imul(j, 19349663) ^ seed*83492791)
  for (const [name, n] of Object.entries(mixture)) {
    const kind = flowers[name], [low, high] = kind.height, phase = name.length*2.3, cloud = clamp(1 + 1.1*wave(i*.9 + phase, j*.9 - phase), .1, 2.1), many = n*cloud, count = Math.floor(many) + (r() < many % 1 ? 1 : 0)
    for (let k = 0; k < count; k++) yield { name, x: i + r(), z: j + r(), turn: TAU*r(), tall: low + (high - low)*r(), lean: .05 + .22*r(), rank: r(), size: .85 + .3*r() }
  }
}
/** How tall a flower stands in grass of this height: low in a lawn, and up to the light in a meadow. */
export const standing = (name, tall, grass) => { const [low, high] = flowers[name].height; return clamp(max(tall*.25 + grass*(name === 'cowParsley' ? 1.5 : 1.12)*(.75 + .5*(tall - low)/(high - low)), low), low, high) }
