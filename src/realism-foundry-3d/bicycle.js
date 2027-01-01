import { bar, mesher } from './metalwork.js'
import { along, curve, cycleGeometries, cycleLayers, cycleMaterials, cycleModel, cycleOptions, cyclePieces, lathe, onGround, shift, wheel } from './cycle-parts.js'

// A city bicycle. Metres, forward +X, up +Y and the rider's right, with the chain, on +Z.
// The origin is on the ground halfway between the wheels.
//
// It starts from Lunden's bicycle: the finishes that share a draw, the parts that turn
// in the shader, and its light levels. The sizes are those of common 28-inch city bicycles.

const { PI, abs, atan2, cos, hypot, max, sin } = Math, deg = PI/180
export const bicycleColours = { black: 0x141517, white: 0xe8e7e1, cream: 0xe0d3b2, red: 0x8f1b18, wine: 0x4d1520, green: 0x1f4433, mint: 0x8fb8a4, navy: 0x1b2a47, blue: 0x3e6f95, yellow: 0xd9a51c, grey: 0x6b7074 }
export const bicycleFrames = ['diamond', 'step-through', 'mixte']
const choices = { frame: bicycleFrames, bars: ['swept', 'flat'], fittings: ['silver', 'black'], leather: ['black', 'brown'], mudguards: ['painted', 'black', 'metal', 'none'], rack: ['rack', 'none'], basket: ['none', 'basket'], chainguard: ['guard', 'none'], lights: ['off', 'on', 'none'], stand: ['folded', 'down', 'none', 'wheel-rack'], detail: ['high', 'low', 'far'] }
const limits = { size: [.46, .6], post: [.07, .22], steer: [-1, 1], crank: [0, 1] }

const R = .35, TYRE = .04, HEAD = 70*deg, SEAT = 71*deg, RAKE = .055, CRANK = .17, CHAIN = .0455, LEAN = 8*deg, GUARD = .374
/** How far the handlebar turns at steer 1, in radians. */
export const fullLock = 40*deg

// The frame's points for one size. u goes up the steering axis and n forward from it, w up the seat tube.
function layout({ frame, size, post, bars, rack, basket, stand }) {
  const u = [-cos(HEAD), sin(HEAD), 0], n = [sin(HEAD), cos(HEAD), 0], w = [-cos(SEAT), sin(SEAT), 0]
  const ahead = .62 + .55*(size - .53), stay = .451, base = stay + ahead
  const rear = [-base/2, R, 0], front = [base/2, R, 0], crank = [-base/2 + stay, .29, 0]
  const foot = shift(front, n.map(v => -RAKE*v)), on = s => shift(foot, u.map(v => v*s)), up = s => shift(crank, w.map(v => v*s))
  const head = [.405, .405 + .15 + .8*(size - .53)], clamp = shift(on(head[1] + (bars === 'flat' ? .055 : .085)), [bars === 'flat' ? .075 : .055, .006, 0])
  const saddle = shift(up(size + post), [-.01, .035, 0])
  // Half a handlebar: out from the clamp to the end of the grip.
  const half = bars === 'flat' ? [[0, 0, 0], [0, 0, .06], [-.004, .004, .17], [-.03, .008, .3]] : [[0, 0, 0], [.004, 0, .045], [.024, .018, .115], [-.005, .045, .2], [-.075, .05, .262], [-.165, .038, .288]]
  const bar = s => half.map(([x, y, z]) => shift(clamp, [x, y, s*z]))
  const swing = a => [crank[0] + CRANK*cos(a), crank[1] + CRANK*sin(a), 0]
  const hand = s => { const l = curve(bar(s), 40); return along(l[40], l[bars === 'flat' ? 32 : 30], .5) }
  return { frame, size, u, n, w, base, rear, front, crank, on, up, head, clamp, saddle, bar, swing, hand, basket, rack, stand }
}

const defaults = { frame: 'diamond', size: .53, post: .13, bars: 'swept', colour: 'green', fittings: 'silver', leather: 'black', mudguards: 'painted', rack: 'rack', basket: 'none', chainguard: 'guard', lights: 'off', stand: 'folded', steer: 0, crank: 0, detail: 'high' }
const rules = { defaults, choices, limits, colours: bicycleColours }

function pieces(o, l) {
  const kit = cyclePieces(), high = o.detail === 'high', low = o.detail === 'low', far = o.detail === 'far', pick = (a, b, c) => high ? a : low ? b : c
  const metal = o.fittings === 'black' ? 'dark' : 'alloy', bright = o.fittings === 'black' ? 'dark' : 'chrome', soft = o.leather === 'brown' ? 'tan' : 'leather', hold = o.leather === 'brown' ? 'tan' : 'grip'
  const T = pick(16, 6, 4), t = pick(8, 4, 3), { rear, front, crank, on, up, u, n, w, head, clamp } = l, side = (p, z) => [p[0], p[1], z]
  const both = f => { f(1); f(-1) }

  // Frame
  kit.on('Frame')
  const tube = (points, r, { sides = T, ...rest } = {}) => kit.tube('paint', points, r, sides, rest)
  const top = on(head[1] - .032), bottom = on(head[0] + .034), seatTop = up(o.size)
  tube([on(head[0]), on(head[1])], .0185, { caps: !high })
  tube([shift(crank, w.map(v => -v*.01)), seatTop], .0145, { caps: true })
  if (o.frame === 'diamond') {
    tube([top, up(o.size - .032)], .0143)
    tube([bottom, crank], .0165)
  } else if (o.frame === 'step-through') {
    // Two bows that run side by side down to the crank, low enough to step over.
    const bow = (from, to, sag) => curve([from, shift(along(from, to, .3), [-.02, -sag, 0]), shift(along(from, to, .68), [.01, -sag*.75, 0]), to], pick(20, 6, 3))
    tube(bow(top, up(.15), .085), .0143)
    tube(bow(bottom, crank, .07), .0165)
  } else {
    tube([bottom, crank], .0165)
    both(s => tube(curve([side(top, s*.014), side(along(top, up(.33), .5), s*.019), side(up(.33), s*.0215), side(along(up(.33), rear, .5), s*.038), side(shift(rear, [.02, .012, 0]), s*.06)], pick(16, 5, 2)), .0085, { sides: t }))
  }
  both(s => {
    tube(pick(curve, curve, p => [p[0], p.at(-1)])([side(shift(crank, [-.012, 0, 0]), s*.03), side(along(crank, rear, .24), s*.033), side(along(crank, rear, .55), s*.05), side(shift(rear, [.022, -.003, 0]), s*.061)], pick(12, 3, 1)), pick(Array.from({ length: 13 }, (_, i) => .0105 - .003*i/12), .009, .009), { sides: pick(12, 5, 3) })
    tube([side(up(o.size - .045), s*.0165), side(along(up(o.size - .045), rear, .55), s*.036), side(shift(rear, [.012, .024, 0]), s*.061)], pick([.0085, .0085, .0065], .0075, .0075), { sides: pick(12, 4, 3) })
    if (!far) kit.plate('paint', [[-.012, -.012], [.03, -.014], [.034, .004], [.022, .03], [.002, .034], [-.013, .012]].map(([x, y]) => [rear[0] + x, rear[1] + y]), s*.061 - .0025, .005)
  })
  if (high) {
    // Raised rings where the head tube ends and a bridge that holds the mudguard.
    for (const s of [head[0] + .004, head[1] - .004]) kit.spin('paint', [[.0185, -.006, .002], [.0205, -.004, .002], [.0205, .004, .002], [.0185, .006, .002]], 24, on(s), u)
    const k = along(up(o.size - .045), rear, .42)
    tube([side(k, -.03), side(k, .03)], .0055, { sides: 10 })
  }
  if (!far) {
    kit.spin('paint', high ? [[0, -.036], [.0215, -.036, .002], [.0215, .036, .002], [0, .036]] : [[.0215, -.036], [.0215, .036]], pick(24, 6, 4), crank)
    for (const [s, k] of [[head[0] - .006, 1], [head[1] + .005, -1]]) kit.spin(bright, high ? [[.012, -.009], [.0195, -.006, .003], [.0195, .006, .003], [.012, .009]] : [[.02, -.007], [.02, .007]], pick(24, 6, 4), on(s), u.map(v => v*k))
    kit.spin(metal, high ? [[.0145, -.012], [.018, -.012, .002], [.018, .012, .002], [.0145, .012]] : [[.018, -.012], [.0175, .012], [.012, .013]], pick(20, 5, 4), up(o.size - .009), w)
  }
  kit.tube(metal, [up(o.size - .01), up(o.size + o.post - .008)], .0125, pick(14, 5, 3))

  saddle(kit, l.saddle, soft, { high, low, far }, bright)

  // The rear wheel's axle stands still with the frame, as the brake arm and the chain's tensioner do.
  const nuts = (at, z) => both(s => kit.spin('steel', [[0, .0], [.0085, 0], [.0085, .007, .002], [.005, .009], [.005, .014], [0, .014]], pick(6, 5, 4), side(at, s*z), [0, 0, s]))
  if (high) nuts(rear, .064)
  else if (low) kit.spin('steel', [[.007, -.075], [.007, .075]], 4, rear)
  kit.on('RearWheel')
  const rims = o.fittings === 'black' ? 'dark' : 'alloy'
  wheel(kit, rear, { radius: R, tyre: TYRE, rim: rims, hub: [.034, .027], level: o.detail })
  hub(kit, rear, .03, .027, .058, metal, pick(28, 7, 4), high)
  if (!far) kit.add('steel', teeth(pick(18, 9, 0), .0365, .0045, high).translate(rear[0], rear[1], CHAIN))

  drive(kit, o, l, { high, low, far, metal, bright, pick })

  // What turns with the handlebar: fork, front mudguard, stem, bar, grips, brake and bell.
  kit.on('Steering')
  const crown = on(.392)
  both(s => tube(pick(curve, curve, p => p)([side(on(.4), s*.011), side(on(.375), s*.036), side(on(.3), s*.0455), side(on(.13), s*.05), side(shift(on(.045), n.map(v => v*.021)), s*.051), side(front, s*.051)], pick(20, 6, 1)).filter((_, i) => !far || [0, 2, 5].includes(i)), pick(Array.from({ length: 21 }, (_, i) => .0135 - .0065*max(0, i/20 - .2)/.8), .011, .011), { sides: pick(14, 5, 3) }))
  if (high) kit.spin('paint', [[0, -.012], [.0175, -.012, .003], [.0175, .012, .003], [0, .012]], 20, crown, u)
  if (high) nuts(front, .055)
  else if (low) kit.spin('steel', [[.007, -.066], [.007, .066]], 4, front)
  kit.tube(bright, [on(head[1]), on(head[1] + (o.bars === 'flat' ? .05 : .08))], .0112, pick(14, 5, 3))
  kit.tube(bright, [shift(on(head[1] + (o.bars === 'flat' ? .05 : .08)), [-.012, 0, 0]), clamp], pick([.0165, .0135], .014, .014), pick(14, 5, 3), { caps: true })
  if (high) kit.spin(bright, [[0, -.02], [.0185, -.02, .003], [.0185, .02, .003], [0, .02]], 20, clamp)
  // The bar ends just inside the grips.
  const from = o.bars === 'flat' ? 36 : 31, held = pick(20, 5, 3), line = s => curve(l.bar(s), 60), bared = s => Array.from({ length: held + 1 }, (_, i) => line(s)[Math.round((from + 2)*i/held)])
  const bars = [...bared(-1).reverse(), ...bared(1).slice(1)], grip = (s, n = pick(10, 2, 1)) => Array.from({ length: n + 1 }, (_, i) => line(s)[Math.round(from + (60 - from)*i/n)])
  kit.tube(bright, bars, .0112, pick(14, 5, 3))
  both(s => {
    const g = grip(s)
    kit.tube(hold, g, high ? g.map((_, i) => i === 0 || i === 10 ? .0172 : .0158 + .0012*(i % 2)) : .0165, pick(16, 5, 3), { caps: true })
  })
  const places = { bell: shift(curve(l.bar(1), 60)[o.bars === 'flat' ? 22 : 17], [0, .034, 0]) }
  if (!far) controls(kit, o, l, { high, pick, metal, bright, grip, places })
  if (o.mudguards !== 'none') guards(kit, o, l, { high, low, far, pick })
  if (o.rack === 'rack') rack(kit, l, { high, far, pick, metal })
  if (o.basket === 'basket') basket(kit, l, { pick, far })
  if (o.lights !== 'none') lamps(kit, o, l, { high, far, pick, bright })
  hub(kit.on('FrontWheel'), front, .016, .029, .05, metal, pick(28, 7, 4), high)
  wheel(kit, front, { radius: R, tyre: TYRE, rim: rims, hub: [.022, .029], level: o.detail })
  if (!far) for (const at of [rear, front]) {
    kit.on(at === rear ? 'RearWheel' : 'FrontWheel')
    for (const a of [.7, .7 + PI]) kit.box('amber', [.05, .014, .02], [at[0] + .2*cos(a), at[1] + .2*sin(a), 0], a + PI/2)
  }
  if (o.stand !== 'none' && !(far && o.stand !== 'down')) {
    kit.on('Frame')
    const hinge = [crank[0] - .065, .272, -.047], tip = [crank[0] - .03, .205*Math.tan(LEAN) + pick(.0029, .0033, .0018), -.205]
    if (!far) kit.box('dark', [.05, .03, .016], [hinge[0], hinge[1] + .004, -.04])
    kit.stand(hinge, tip, [crank[0] - .345, .225, -.078], o.stand === 'wheel-rack' ? 0 : LEAN, o.stand === 'down')
    kit.tube('zinc', [hinge, along(hinge, tip, .5), tip], pick([.0085, .0075, .0065], .0075, .0075), pick(10, 4, 3))
    if (!far) kit.tube('rubber', [along(hinge, tip, .93), shift(tip, [0, .004, 0])], .0105, pick(10, 4, 3), { caps: true })
  }
  if (o.stand === 'wheel-rack') kit.on('Frame') && wheelRack(kit, front[0], o.detail)
  return { parts: kit.parts, places, stand: kit.hinge }
}

function saddle(kit, [x, y], finish, { high, far }, bright) {
  const L = .27, back = x - .135, rise = a => max(0, a)*max(0, a)*(3 - 2*max(0, a)), m = mesher()
  // Wide behind, a slim nose, dipped along the top, with a shallow channel down the middle.
  const wide = k => .016 + .066*(1 - rise(Math.min(1, (k - .1)/.55))), round = k => Math.sqrt(1 - Math.min(1, abs(2*k - 1))**(k < .5 ? 5 : 11))
  bar(m, high ? 26 : far ? 3 : 6, high ? 24 : far ? 4 : 7, k => [back + L*k, y - .021 - .009*sin(PI*k) + .004*k, wide(k)*round(k), (.021 - .005*k)*round(k)], { power: high ? 2.5 : 2, dish: (k, side) => high ? .005*sin(PI*k)**2*max(0, 1 - (side/.34)**2)**2 : 0 })
  kit.add(finish, m.geometry())
  if (far) return
  const low = y - .046, post = [x - .012, y - .05]
  for (const s of [-1, 1]) {
    kit.tube(bright, curve([[back + .03, low + .006, s*.052], [back + .05, low - .018, s*.03], [x, low - .012, s*.022], [back + L - .06, low + .006, s*.012], [back + L - .035, low + .018, s*.006]], high ? 16 : 3), .0035, high ? 8 : 3)
    if (high) kit.tube('steel', Array.from({ length: 49 }, (_, i) => { const a = 2*PI*i/12; return [back + .045 + .0135*cos(a), low + .022 - .05*i/48, s*.05 + .0135*sin(a)] }), .0024, 5)
  }
  if (high) kit.spin(bright, [[0, -.03], [.013, -.03, .002], [.013, .03, .002], [0, .03]], 16, [...post, 0])
}

function hub(kit, at, r, flange, end, metal, segs, high) {
  kit.spin(metal, high ? [[0, -end], [.01, -end, .001], [.012, -flange - .012, .003], [r*.8, -flange - .004, .002], [r + .008, -flange - .002, .001], [r + .008, -flange + .002, .001], [r, -flange + .007, .004], [r, flange - .007, .004], [r + .008, flange - .002, .001], [r + .008, flange + .002, .001], [r*.8, flange + .004, .002], [.012, flange + .012, .003], [.01, end, .001], [0, end]] : [[.009, -end], [r, -flange], [r, flange], [.009, end]], segs, at)
}

// A toothed ring. The light one is plain.
function teeth(count, r, thick, high, hole = .012) {
  const profile = [[hole, thick/2], [r - .003, thick/2], [r + .0015, 0], [r - .003, -thick/2], [hole, -thick/2]].reverse()
  if (!high) return lathe([[hole, -thick/2], [r, 0], [hole, thick/2]], count)
  const g = lathe(profile, count*4), p = g.attributes.position, n = profile.length
  for (let i = 0; i < p.count; i++) { const k = i % n; if (k !== 2) continue; const q = Math.floor(i/n) % 4, s = (r + [.0055, .0025, -.003, .0025][q])/(r + .0015); p.setX(i, p.getX(i)*s); p.setY(i, p.getY(i)*s) }
  return g
}

function drive(kit, o, l, { high, low, far, metal, bright, pick }) {
  const { crank, rear, swing } = l, ring = .0815, cog = .0365
  kit.on('Crank')
  kit.add(far ? metal : 'steel', teeth(pick(40, 14, 8), ring, .004, high, pick(.058, .05, .02)).translate(crank[0], crank[1], CHAIN))
  if (high) for (let i = 0; i < 5; i++) { const a = PI/2 + i*PI*.4; kit.tube(metal, [[crank[0] + .012*cos(a), crank[1] + .012*sin(a), CHAIN + .006], [crank[0] + .064*cos(a), crank[1] + .064*sin(a), CHAIN + .001]], [.0095, .0055], 8, { caps: true, up: [0, 0, 1], flat: .55 }) }
  if (!far) kit.spin(metal, high ? [[0, -.072], [.011, -.072, .001], [.011, .072, .001], [0, .072]] : [[.011, -.072], [.011, .072]], pick(18, 5, 4), crank)
  for (const [s, a] of [[1, -PI/2], [-1, PI/2]]) {
    const end = swing(a), z = s*.083
    kit.on('Crank').tube(metal, [[crank[0], crank[1], s*.066], [...along(crank, end, .12).slice(0, 2), s*.068], [...along(crank, end, .85).slice(0, 2), z - s*.001], [end[0], end[1] + .012*Math.sign(end[1] - crank[1]), z]].slice(far ? 1 : 0), pick([.015, .0145, .0115, .012], .0125, .012), pick(12, 5, 4), { caps: true, up: [0, 0, 1], flat: .62 })
    kit.on(s > 0 ? 'PedalRight' : 'PedalLeft')
    const c = z + s*.06
    if (far) kit.box('plastic', [.09, .022, .09], [end[0], end[1], c])
    else if (!high) {
      kit.tube('steel', [[end[0], end[1], z], [end[0], end[1], c]], .0065, 3)
      for (const x of [-1, 1]) kit.box('grip', [.028, .024, .09], [end[0] + x*.029, end[1], c])
      kit.box('amber', [.089, .011, .05], [end[0], end[1], c])
    } else {
      kit.tube('steel', [[end[0], end[1], z], [end[0], end[1], c + s*.045]], .0065, pick(10, 4, 3))
      // Two rubber treads in a cage, with a reflector at each end.
      for (const x of [-1, 1]) {
        kit.box('grip', [.026, .024, .086], [end[0] + x*.029, end[1], c])
        kit.box('amber', [.003, .013, .05], [end[0] + x*.0435, end[1], c])
        for (let i = 0; i < 7; i++) kit.box('grip', [.02, .028, .005], [end[0] + x*.029, end[1], c - .036 + i*.012])
      }
      for (const z of [-.045, .045]) kit.box(bright, [.085, .018, .003], [end[0], end[1], c + z])
    }
  }
  // The chain follows both rings and the two tangents between them.
  const d = hypot(crank[0] - rear[0], crank[1] - rear[1]), way = atan2(crank[1] - rear[1], crank[0] - rear[0]), open = Math.asin((ring - cog)/d)
  const at = ([x, y], r, a) => [x + r*cos(a), y + r*sin(a), CHAIN], a0 = way + PI/2 + open, a1 = way - PI/2 - open
  const loop = (out, arcs) => [...Array.from({ length: arcs + 1 }, (_, i) => at(crank, ring + out, a1 + (a0 - a1)*i/arcs)), ...Array.from({ length: arcs + 1 }, (_, i) => at(rear, cog + out, a0 + (2*PI - (a0 - a1))*i/arcs))]
  kit.on('Frame')
  if (high) {
    const ends = loop(0, 20), line = [...ends, ends[0]], runs = line.slice(1).map((p, i) => hypot(p[0] - line[i][0], p[1] - line[i][1])), long = runs.reduce((a, b) => a + b, 0), count = 2*Math.round(long/.0254)
    const point = s => { let i = 0; while (i < runs.length - 1 && s > runs[i]) s -= runs[i++]; return along(line[i], line[i + 1], s/runs[i]) }
    for (let i = 0; i < count; i++) {
      const a = point(long*i/count), b = point(long*(i + 1)/count), m = along(a, b, .5), turn = atan2(b[1] - a[1], b[0] - a[0])
      // Every other link lies outside its neighbours.
      for (const s of i % 2 ? [-1, 1] : [0]) kit.box(i % 2 ? 'chain' : 'pins', i % 2 ? [.0165, .0085, .0012] : [.0125, .0075, .0052], [m[0], m[1], CHAIN + s*.0038], turn)
    }
  } else if (low || o.chainguard === 'none') {
    const runs = [[a0, 1], [a1, -1]]
    for (const [a] of runs) { const p = at(crank, ring, a), q = at(rear, cog, a); kit.box('pins', [d*.985, .0075, .006], along(p, q, .5), atan2(p[1] - q[1], p[0] - q[0])) }
  }
  if (o.chainguard === 'guard') {
    // It covers the upper run and comes round in front of the ring.
    const n = pick(18, 5, 2), stop = -.5, front = Array.from({ length: n + 1 }, (_, i) => { const a = a0 + (stop - a0)*i/n; return [...at(crank, ring, a).slice(0, 2), cos(a), sin(a)] }), [x, y] = at(rear, cog, a0), q = [crank[0] + ring*cos(a0), crank[1] + ring*sin(a0)]
    const line = [...[.16, .5].slice(far ? 1 : 0).map(k => [x + (q[0] - x)*k, y + (q[1] - y)*k, cos(a0), sin(a0)]), ...front], finish = o.mudguards === 'metal' ? 'chrome' : o.mudguards === 'black' ? 'black' : 'paint'
    kit.sheet(finish, line, high ? [[-.026, .0575], [.0125, .0575, .005], [.0125, .033]] : [[-.026, .0575], [.0125, .0575]])
    if (high) for (const k of [line[1], line[9]]) kit.spin('steel', [[0, 0], [.005, 0, .001], [.005, .002, .001], [0, .0025]], 8, [k[0] - k[2]*.012, k[1] - k[3]*.012, .0575])
  }
}

function controls(kit, o, l, { high, pick, metal, bright, grip, places }) {
  const { on, n, head, crank, rear, front } = l, bell = places.bell, t = pick(6, 3, 3), g = grip(-1, 4), out = s => { const a = grip(s, 4), d = [a[4][0] - a[0][0], 0, a[4][2] - a[0][2]], k = hypot(...d), f = [abs(d[2])/k, 0, -d[0]*Math.sign(d[2])/k]; return { a, f } }
  kit.spin(bright, (high ? [[0, .021], [.013, .019, .006], [.0255, .004, .008], [.0265, -.004, .001], [.024, -.004], [0, -.004]] : [[0, .021], [.018, .015], [.0265, -.004]]).reverse(), pick(28, 7, 5), [bell[0], bell[1] - .006, bell[2]], [0, 1, 0])
  if (high) kit.tube('steel', [[bell[0], bell[1] - .024, bell[2]], [bell[0], bell[1] - .008, bell[2]]], .006, 8)
  // The brake's lever is on the left and the gears turn with the right grip.
  const { a, f } = out(-1), push = (p, k, y = 0) => [p[0] + f[0]*k, p[1] + y, p[2] + f[2]*k], start = along(a[0], a[1], -.22)
  kit.tube(metal, high ? curve([push(start, .012, -.002), push(a[0], .034, -.006), push(a[2], .046, -.012), push(a[3], .048, -.014), push(a[4], .04, -.016)], 14) : [push(start, .012), push(a[1], .042, -.01), push(a[4], .042, -.016)], pick(.0062, .005, .005), pick(8, 4, 3), { caps: true, up: [0, 1, 0], flat: .7 })
  kit.spin(metal, high ? [[.011, -.011], [.0165, -.011, .002], [.0165, .011, .002], [.011, .011]] : [[.0165, -.011], [.0165, .011]], pick(16, 5, 4), start, along(a[1].map((v, i) => v - a[0][i]), [0, 0, 0], 0))
  const right = out(1).a, turn = along(right[0], right[1], -.3)
  kit.spin('grip', high ? [[.012, -.016], [.0185, -.016, .002], [.0185, .016, .002], [.012, .016]] : [[.0185, -.016], [.0185, .016]], pick(20, 5, 4), turn, right[1].map((v, i) => v - right[0][i]))
  // Brake cable and its arms beside the front mudguard.
  const pivot = [on(.385)[0] + n[0]*.03, on(.385)[1] + n[1]*.03, 0], rim = [front[0] - .303*sin(.36), front[1] + .303*cos(.36)], cable = (points, steps) => kit.tube('cable', curve(points, pick(steps, 4, 3)), .0025, t)
  cable([push(start, .012), [start[0] + .1, start[1] + .01, -.14], [l.clamp[0] + .085, l.clamp[1] - .03, -.05], [pivot[0] + .028, pivot[1] + .12, -.012], [pivot[0] + .008, pivot[1] + .01, -.018]], 22)
  for (const s of [-1, 1]) {
    kit.tube(metal, high ? curve([[pivot[0] + .004, pivot[1], 0], [pivot[0] + .004, pivot[1] + .012, s*.022], [pivot[0] + .006, pivot[1] - .02, s*.045], [rim[0] + .014, rim[1] + .006, s*.033]], 12) : [[pivot[0], pivot[1] + .01, 0], [pivot[0], pivot[1], s*.042], [rim[0] + .012, rim[1], s*.033]], pick(.0062, .006, .006), pick(8, 3, 3))
    if (high) kit.box('rubber', [.045, .01, .012], [rim[0] + .004, rim[1], s*.0205], .36)
  }
  cable([turn, [turn[0] + .08, turn[1] - .005, .15], [l.clamp[0] + .07, l.clamp[1] - .05, .06], [on(head[1])[0] + .05, on(head[1])[1] - .035, .028], [on(head[1] - .07)[0] + .006, on(head[1] - .07)[1], .0235]], 22)
  kit.on('Frame')
  const down = shift(along(on(head[0] + .034), crank, .9), [0, 0, .022])
  cable([[on(head[1] - .045)[0] + .005, on(head[1] - .045)[1], .0225], shift(along(on(head[0] + .034), crank, .1), [.004, .004, .022]), along(shift(on(head[0] + .034), [0, 0, .022]), down, .5), down, [crank[0] - .06, crank[1] - .012, .046], [rear[0] + .1, rear[1] - .016, .064], [rear[0] + .012, rear[1] - .004, .078]], 30)
  kit.on('Steering')
}

const arc = ([x, y], r, from, to, n) => Array.from({ length: n + 1 }, (_, i) => { const a = (from + (to - from)*i/n)*deg; return [x + r*cos(a), y + r*sin(a), cos(a), sin(a)] })

function guards(kit, o, l, { high, far, pick }) {
  const finish = { painted: 'paint', black: 'black', metal: 'chrome' }[o.mudguards], { front, rear, crank } = l
  const section = high ? [[-.016, -.0305], [-.004, -.0275, .008], [.0045, -.011, .02], [.0045, .011, .02], [-.004, .0275, .008], [-.016, .0305]] : far ? [[-.01, -.029], [.004, 0], [-.01, .029]] : [[-.014, -.0305], [.003, -.014], [.003, .014], [-.014, .0305]]
  const back = 207, first = 2
  kit.on('Frame').sheet(finish, arc(rear, GUARD, first, back, pick(46, 11, 6)), section)
  kit.on('Steering').sheet(finish, arc(front, GUARD, 62, 212, pick(36, 8, 4)), section)
  if (far) return
  for (const [part, at, angles, z] of [['Frame', rear, [150, 190], .066], ['Steering', front, [196], .057]]) for (const a of angles) for (const s of [-1, 1]) {
    const end = [at[0] + (GUARD - .012)*cos(a*deg), at[1] + (GUARD - .012)*sin(a*deg), s*.031]
    kit.on(part).tube('steel', [[at[0] + .01*cos(a*deg), at[1] + .01*sin(a*deg), s*z], end], .0021, pick(6, 3, 3))
  }
  // A rubber flap keeps the spray off the feet.
  if (high) kit.on('Steering').sheet('rubber', arc(front, GUARD, 209, 219, 4), [[-.014, -.031], [.006, -.011, .02], [.006, .011, .02], [-.014, .031]])
  kit.on('Steering')
}

function rack(kit, l, { far, pick, metal }) {
  const { rear } = l, y = R + GUARD + .024, x0 = rear[0] + .165, x1 = rear[0] - .235, z = .062, t = pick(8, 3, 3), r = far ? .006 : .005
  kit.on('Frame')
  kit.tube(metal, pick(p => curve(p, 40), p => p, p => p)([[x0 + .02, y, -.02], [x0 - .03, y, -z], [(x0 + x1)/2, y, -z], [x1 + .03, y, -z], [x1, y, -.03], [x1, y, .03], [x1 + .03, y, z], [(x0 + x1)/2, y, z], [x0 - .03, y, z], [x0 + .02, y, .02]]), r, t)
  for (const s of [-.021, .021]) kit.tube(metal, [[x0 + .02, y, s], [x1, y, s]], r*.8, t)
  if (!far) for (const k of pick([.12, .5, .88], [.5], [])) { const x = x0 + (x1 - x0)*k; kit.tube(metal, [[x, y, -z], [x, y, z]], r*.8, t) }
  for (const s of [-1, 1]) {
    kit.tube(metal, [[rear[0] - .006, rear[1] + .02, s*.071], [rear[0] - .03, y - .03, s*.067], [rear[0] - .035, y, s*z]], r, t)
    if (!far) kit.tube(metal, [[rear[0] + .004, rear[1] + .02, s*.071], [x1 + .07, y, s*z]], r*.8, t)
    const seat = along(l.up(l.size - .045), rear, .2)
    if (pick(1, 0, 0)) kit.tube(metal, [[x0 - .01, y, s*.045], [seat[0], seat[1], s*.026]], r*.7, t)
  }
  // The clip that holds a bag down.
  if (!far) kit.tube('steel', pick(p => curve(p, 26), p => p, p => p)([[x0 - .04, y + .008, -.045], [x0 - .12, y + .014, -.042], [x1 + .1, y + .013, -.03], [x1 + .06, y + .018, 0], [x1 + .1, y + .013, .03], [x0 - .12, y + .014, .042], [x0 - .04, y + .008, .045]]), .003, pick(6, 3, 3))
  const side = pick(1, 0, 0)
  if (side) kit.tube('steel', Array.from({ length: 73 }, (_, i) => { const a = 2*PI*i/9; return [x0 - .04 + .007*cos(a), y + .008 + .007*sin(a), -.045 + .09*i/72] }), .0014, 4)
}

/** Where the wire basket stands, for what a host puts in it. */
const basketBox = ({ clamp }) => ({ x: [clamp[0] + .045, clamp[0] + .315], y: [clamp[1] - .15, clamp[1] + .09], z: .175 })
function basket(kit, l, { pick, far }) {
  const { x: [x0, x1], y: [y0, y1], z } = basketBox(l), { front } = l, finish = 'black', r = pick(.0016, .0016, .0026), t = pick(4, 3, 3)
  // It narrows towards the bottom, with rounded corners.
  const ring = (k, n) => { const a = .78 + .22*k, cx = (x0 + x1)/2, y = y0 + (y1 - y0)*k; return Array.from({ length: n + 1 }, (_, i) => { const q = 2*PI*(i % n)/n, c = cos(q), s = sin(q), p = 2/5; return [cx + a*(x1 - x0)/2*Math.sign(c)*abs(c)**p, y, a*z*Math.sign(s)*abs(s)**p] }) }
  const n = pick(48, 20, 8), rows = pick([0, .14, .28, .42, .56, .7, .84], [0, .33, .66], [0, .5])
  kit.on('Steering')
  const low = ring(0, n), top = ring(1, n)
  for (const k of rows) kit.tube(finish, ring(k, n), r, t)
  kit.tube(finish, top, pick(.0042, .004, .005), pick(8, 4, 3))
  for (let i = 0; i < n; i++) kit.tube(finish, [low[i], top[i]], r, t)
  for (let i = 1; i < n/2; i += pick(1, 2, 2)) kit.tube(finish, [low[i], low[n - i]], r, t)
  if (far) return
  for (const s of [-1, 1]) kit.tube('steel', [[front[0], front[1] + .012, s*.06], [x1 - .06, y0 + .004, s*.1]], .0032, pick(6, 3, 3))
  kit.box('dark', [.05, .018, .06], [l.clamp[0] + .03, l.clamp[1] - .012, 0])
}

function lamps(kit, o, l, { high, far, pick, bright }) {
  const { on, rear } = l, lit = o.lights === 'on', crown = on(.4), at = [crown[0] + .1, crown[1] + (o.basket === 'basket' ? .066 : .085), 0], n = pick(24, 7, 5)
  kit.on('Steering')
  kit.spin(bright, [[0, -.05], [.014, -.046, .01], [.029, -.012, .02], [.031, .006, .001], [.028, .006]], n, at, [1, 0, 0])
  kit.spin(lit ? 'lit' : 'clear', [[.0285, .004], [.02, .009, .01], [0, .011]], n, at, [1, 0, 0])
  if (!far) kit.tube('steel', [[crown[0] + .012, crown[1] + .004, 0], [at[0] - .025, at[1] - .03, 0], [at[0] - .018, at[1] - .02, 0]], .004, pick(8, 3, 3))
  kit.on('Frame')
  const held = o.rack === 'rack', back = held ? [rear[0] - .243, R + GUARD + .002] : o.mudguards !== 'none' ? [rear[0] - (GUARD + .012)*cos(28*deg), R + (GUARD + .012)*sin(28*deg)] : [l.up(o.size - .09)[0] - .035, l.up(o.size - .09)[1]], turn = held ? 0 : o.mudguards !== 'none' ? -28*deg : 0
  kit.box('plastic', [.016, .04, held ? .09 : .045], [back[0] + .006, back[1], 0], turn)
  kit.box(lit ? 'litRed' : 'red', [.012, .034, held ? .084 : .04], [back[0] - .006, back[1], 0], turn)
  if (high && held) kit.box('steel', [.01, .03, .03], [back[0] + .014, back[1] + .014, 0])
}

// A holder for the front wheel: two bent hoops on a rail across the ground.
function wheelRack(kit, x, detail) {
  const n = { high: 30, low: 9, far: 5 }[detail], t = { high: 10, low: 5, far: 3 }[detail], r = .008, z = .036
  for (const s of [-1, 1]) {
    const hoop = Array.from({ length: n + 1 }, (_, i) => { const a = (-62 + 160*i/n)*deg; return [x + .005 + .315*cos(a), R + .01 + .315*sin(a), s*z] }).filter(p => p[1] > .05 || p[0] > x)
    kit.tube('zinc', [[hoop[0][0] - .02, .012, s*z], ...hoop, ...(detail === 'far' ? [] : [shift(hoop.at(-1), [-.006, -.03, 0])])], r, t, { caps: true })
  }
  kit.tube('zinc', [[x + .13, .018, -.3], [x + .13, .018, .3]], .018, t + 2, { caps: true })
  if (detail === 'high') for (const s of [-1, 1]) kit.box('zinc', [.1, .006, .05], [x + .13, .003, s*.25])
}

/** The wheel holder alone, for a host's own row of bicycles. Its origin is the point where the front wheel meets the ground. */
export function bicycleRack({ detail = 'high' } = {}) {
  cycleOptions({ detail }, rules)
  const kit = cyclePieces().on('Frame')
  wheelRack(kit, 0, detail)
  const pivots = { rear: [0, 0], front: [0, 0], steer: { at: [0, 0], axis: [0, 1] } }
  return { root: cycleModel('BicycleRack', kit.parts, pivots, cycleMaterials(0)).root, geometry: cycleGeometries(kit.parts).trim }
}

function plan(options) {
  const o = cycleOptions(options, rules), l = layout(o), made = pieces(o, l), xy = p => [p[0], p[1]], lean = o.stand === 'down' ? LEAN : 0
  const pivots = { stand: made.stand, rear: xy(l.rear), front: xy(l.front), crank: xy(l.crank), left: xy(l.swing(PI/2)), right: xy(l.swing(-PI/2)), steer: { at: xy(l.on(0)), axis: xy(l.u) } }
  const places = {
    saddle: l.saddle, hands: { left: l.hand(-1), right: l.hand(1) }, feet: { left: [...pivots.left, -.143], right: [...pivots.right, .143] }, crank: { at: [...pivots.crank, 0], arm: CRANK },
    wheelbase: l.base, wheelRadius: R, wheels: { rear: l.rear, front: l.front }, steering: pivots.steer, bell: made.places.bell, basket: o.basket === 'basket' ? basketBox(l) : null, lean,
    footprint: { x0: -l.base/2 - .39, x1: l.base/2 + R, z0: l.hand(-1)[2] - .06, z1: l.hand(1)[2] + .04 }
  }
  return { o, parts: made.parts, pivots, places }
}
const materialsOf = o => cycleMaterials(bicycleColours[o.colour] ?? o.colour, { high: o.detail === 'high', wheel: { flange: .024, rim: .3066, reach: .3266 } })

/**
 * A city bicycle with its wheels, crank, pedals and steering as nodes. turn({ wheel, crank, steer }) poses it in radians: rolling
 * forward is a negative wheel and crank, and a positive steer turns left. With the stand down it leans on it.
 */
export function bicycle(options = {}) {
  const { o, parts, pivots, places } = plan(options), { root, nodes, turn } = cycleModel('Bicycle', parts, pivots, materialsOf(o))
  turn({ crank: -2*PI*o.crank, steer: o.steer*fullLock })
  root.rotation.x = -places.lean
  onGround(root)
  root.userData = { places, pivots }
  return { root, nodes, turn, places, pivots }
}

/**
 * The same bicycle for hosts that draw many: one geometry and material for each of paint, trim and spokes. Instance
 * all with the same matrices, tint the paint, and use turnCycle and cycleTurns to let each one roll, pedal and steer.
 */
export function bicycleFleet(options = {}) {
  const { o, parts, pivots, places } = plan({ detail: 'low', ...options }), material = materialsOf(o)
  return { layers: cycleLayers(parts, material, pivots.stand), pivots, places }
}
export { cyclePoint, cycleTurns, poseCycle, turnCycle } from './cycle-parts.js'
