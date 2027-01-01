import { DoubleSide, MathUtils } from 'three'
import { Form } from './patches.js'

const { smoothstep } = MathUtils

// The bar's four lasts. Fit the shared mesh before posing. The leg starts at
// the ankle, so the same raised foot now works for sitting and standing.
/** The sole of the body's foot: its underside is read in `stretches` along it, and comes down whole below `ankle[0]` mm up. */
const FLAT = { stretches: 8, ankle: [55, 110] }
function readFeet(s) {
  const feet = [[], []]
  for (let i = 0; i < s.count; i++) feet[Number(s.position[3*i] < 0)].push(i)
  const middleOf = (of) => [0, 2].map(k => 1000 * of.reduce((sum, i) => sum + s.position[3 * i + k], 0) / of.length)
  const centres = feet.map(middleOf)
  const shapes = feet.map((foot, f) => {
    const floor = 1000 * Math.min(...foot.map(i => s.position[3 * i + 1])), middle = middleOf(foot)
    let xx = 0, xz = 0, zz = 0
    for (const i of foot) { const x = s.position[3 * i] * 1000 - middle[0], z = s.position[3 * i + 2] * 1000 - middle[1]; xx += x * x; xz += x * z; zz += z * z }
    const turn = 0.5 * Math.atan2(2 * xz, zz - xx)
    let along = [Math.sin(turn), Math.cos(turn)]
    const lengthOf = (i) => (s.position[3 * i] * 1000 - middle[0]) * along[0] + (s.position[3 * i + 2] * 1000 - middle[1]) * along[1]
    // The ankle stands over the heel: the highest tenth of the foot lies toward it.
    const top = [...foot].sort((a, b) => s.position[3 * b + 1] - s.position[3 * a + 1]).slice(0, Math.ceil(foot.length / 10))
    if (top.reduce((sum, i) => sum + lengthOf(i), 0) > 0) along = [-along[0], -along[1]]
    const across = [along[1], -along[0]]
    const lengths = foot.map(lengthOf), heel = Math.min(...lengths), toe = Math.max(...lengths)
    const points = foot.map((i, k) => [
      (lengths[k] - heel) / (toe - heel),
      (s.position[3 * i] * 1000 - middle[0]) * across[0] + (s.position[3 * i + 2] * 1000 - middle[1]) * across[1],
      s.position[3 * i + 1] * 1000 - floor,
    ])
    // A shoe's sole lies flat: the body's foot holds its arch and its toes off the floor. Each stretch of it comes
    // down by what its own underside stands off (less from `ankle[0]` up, nothing by `ankle[1]`: the ankle stays).
    const { stretches, ankle } = FLAT
    const under = new Array(stretches).fill(Infinity)
    for (const [at,, up] of points) { const k = Math.min(stretches - 1, Math.floor(at * stretches)); under[k] = Math.min(under[k], up) }
    const off = under.map((v, k) => (under[Math.max(0, k - 1)] + 2 * v + under[Math.min(stretches - 1, k + 1)]) / 4)
    foot.forEach((i, k) => {
      const point = points[k], f = Math.min(stretches - 1, Math.max(0, point[0] * stretches - 0.5)), n = Math.floor(f), w = f - n
      const held = 1 - smoothstep(point[2], ankle[0], ankle[1])
      const down = (off[n] * (1 - w) + off[Math.min(stretches - 1, n + 1)] * w) * held
      const y = Math.max(0, point[2] - down) + floor * (1 - held)
      point[2] = y
      s.position[3 * i + 1] = y / 1000
    })
    const other = centres.length > 1 ? centres[1 - f] : middle
    const inner = (other[0] - middle[0]) * across[0] + (other[1] - middle[1]) * across[1] >= 0 ? 1 : -1
    // Across the ball of the foot, but for a stray vertex at either edge.
    const ball = points.filter(([at]) => at > 0.6 && at < 0.85).map(p => p[1]).sort((a, b) => a - b)
    return { middle, along, across, heel, toe, wide: ball[ball.length - 1] - ball[0], inner, points, ids: foot }
  })
  return shapes
}

/** How much of the leg over a foot is fitted with it (mm over the floor): whole up to the first, none from the second. */
const FITTED = [62, 128]
function fitFeet(s, shapes, joints, { shoeEU, shoeSize }, lastScale) {
  for (const [f, shape] of shapes.entries()) {
    const ankle = joints[f]
    // Approximate the bare length in mm with two Paris points of toe room.
    // Measure both feet independently before bending the arch for heels.
    const measured = shape.toe - shape.heel
    const long = shoeEU ? (shoeEU - 2) * 20 / 3 / lastScale : measured * shoeSize
    const wide = shape.wide * (shoeEU ? long / measured : shoeSize)
    const dx = ankle[0] - shape.middle[0], dz = ankle[2] - shape.middle[1]
    const run = dx * shape.along[0] + dz * shape.along[1], side = dx * shape.across[0] + dz * shape.across[1]
    const lengths = shape.points.map(([at]) => shape.heel + at * (shape.toe - shape.heel)), byWide = wide / shape.wide
    const held = shape.points.map(([,, up]) => 1 - smoothstep(up, FITTED[0], FITTED[1]))
    const fitted = (by) => lengths.map((at, k) => run + (at - run) * (1 + (by - 1) * held[k]))
    // The back of the ankle, which stays, can reach behind the heel: until the whole is as long as it should be.
    let byLong = long / (shape.toe - shape.heel), to = fitted(byLong)
    for (let k = 0; k < 6; k++) to = fitted(byLong *= long / (Math.max(...to) - Math.min(...to)))
    shape.heel = Math.min(...to)
    shape.toe = Math.max(...to)
    shape.wide = wide
    shape.ids.forEach((i, k) => {
      const [, across, up] = shape.points[k], out = side + (across - side) * (1 + (byWide - 1) * held[k])
      shape.points[k] = [(to[k] - shape.heel) / (shape.toe - shape.heel), out, up]
      s.position[3 * i] = (shape.middle[0] + shape.along[0] * to[k] + shape.across[0] * out) / 1000
      s.position[3 * i + 2] = (shape.middle[1] + shape.along[1] * to[k] + shape.across[1] * out) / 1000
    })
  }
}
/** Where the ball of the foot is, along the foot; the toes bend there. */
const BALL = 0.7
/** Over how much of the foot (mm) either side of the ball a raised foot bends. */
const BEND = [-8, 34]

/**
 * Raises a pair of bare feet onto their heels, in place: each turns about its ball until its ankle (`joints`,
 * mm, in flat shoes) is `rise` higher, and goes back until it is over the same spot, toes flat on the floor.
 * Vertices of the leg above follow by how near the foot they are. Returns how the insole lies under it: the slope
 * behind the ball, and where along the foot (mm from the heel) that is.
 */
function raiseFeet(s, shapes, joints, rise) {
  for (const [f, shape] of shapes.entries()) {
    const run = (x, z) => (x - shape.middle[0]) * shape.along[0] + (z - shape.middle[1]) * shape.along[1]
    const ankle = joints[f]
    const length = shape.toe - shape.heel, ball = shape.heel + BALL * length
    const back = ball - run(ankle[0], ankle[2]), high = ankle[1]
    // Solve high*cos(slope) + back*sin(slope) = high + rise on the shallow branch.
    const slope = Math.asin((high + rise) / Math.hypot(back, high)) - Math.atan2(high, back)
    const c = Math.cos(slope), n = Math.sin(slope), moved = back - (back * c - high * n)
    shape.ids.forEach((i, k) => {
      const [at, side, up] = shape.points[k], d = (BALL - at) * length, bent = smoothstep(d, BEND[0], BEND[1])
      const back = d + (d * c - up * n - d) * bent + moved, y = up + (up * c + d * n - up) * bent
      const along = ball - back
      shape.points[k] = [(along - shape.heel) / length, side, y]
      s.position[3 * i] = (shape.middle[0] + shape.along[0] * along + shape.across[0] * side) / 1000
      s.position[3 * i + 1] = y / 1000
      s.position[3 * i + 2] = (shape.middle[1] + shape.along[1] * along + shape.across[1] * side) / 1000
    })
    const heel = Math.min(...shape.points.filter(p => p[0] < 0.4).map(p => p[0])), toe = Math.max(...shape.points.map(p => p[0]))
    shape.points = shape.points.map(([at, side, up]) => [(at - heel) / (toe - heel), side, up])
    const from = shape.heel
    shape.heel = from + heel * length
    shape.toe = from + toe * length
    shape.raised = { ball: ball - moved, slope: n / c }
  }
}
/** A curve through its points, smooth between them. */
function read(curve, x) {
  let k = 1
  while (k < curve.length - 1 && curve[k][0] < x) k++
  const [x1, y1] = curve[k - 1], [x2, y2] = curve[k]
  const before = curve[Math.max(0, k - 2)], after = curve[Math.min(curve.length - 1, k + 1)]
  const w = Math.min(1, Math.max(0, (x - x1) / (x2 - x1))), span = x2 - x1
  const m1 = (y2 - before[1]) / (x2 - before[0]) * span, m2 = (after[1] - y1) / (after[0] - x1) * span
  // Never past the two it runs between, as a spline would at a corner.
  const y = y1 + (y2 - y1) * w + w * (1 - w) * ((m1 - (y2 - y1)) * (1 - w) - (m2 - (y2 - y1)) * w)
  return Math.min(Math.max(y1, y2), Math.max(Math.min(y1, y2), y))
}

/** The classic shoe is lofted in the body's own data: 24 rings from heel to toe on each foot, 20 corners round
 * the upper and 8 round the sole, with its bones. This keeps every vertex and gives it a shoe's shape. */
const CLASSIC = {
  rings: 24, upper: 20, sole: 8, welt: .004,
  // Along the shoe, 0…1: the top of the sole's edge and its underside (m), with a heel and a sprung toe.
  top: [[0, .024], [.24, .023], [.3, .017], [.5, .0115], [.9, .0115], [1, .014]],
  under: [[0, 0], [.262, 0], [.275, .0085], [.44, .006], [.57, 0], [.86, 0], [1, .0055]],
  // The toe is round in plan and comes down to the welt: how high its ridge is (m).
  toe: .7, plan: 2.7, nose: [[.7, 1], [.84, .93], [.915, .86], [.945, .8], [.969, .7], [.987, .58], [1, .42]],
}
export function lastClassic(points, parts) {
  const upper = parts.find(p => p.name === 'shoes'), sole = parts.find(p => p.name === 'soles')
  const { rings, welt } = CLASSIC, floor = Math.min(...Array.from({ length: sole.count }, (_, i) => points[3*(sole.first + i) + 1]))
  for (const foot of [0, 1]) {
    const at = (part, round, r, a) => 3*(part.first + (foot*rings + r)*round + a)
    const frames = Array.from({ length: rings }, (_, r) => {
      const a = at(sole, CLASSIC.sole, r, 0), b = at(sole, CLASSIC.sole, r, 7)
      const dx = points[a] - points[b], dz = points[a+2] - points[b+2], wide = Math.hypot(dx, dz)
      return { x: (points[a] + points[b])/2, z: (points[a+2] + points[b+2])/2, ux: dx/wide, uz: dz/wide }
    })
    // The two end rings of the old sole were set 3 mm out.
    const first = frames[1], last = frames[rings - 2], long = Math.hypot(last.x - first.x, last.z - first.z)
    const ahead = [(last.x - first.x)/long, (last.z - first.z)/long]
    for (const [r, by] of [[0, .003], [rings - 1, -.003]]) { frames[r].x += by*ahead[0]; frames[r].z += by*ahead[1] }
    const heel = frames[0], run = f => (f.x - heel.x)*ahead[0] + (f.z - heel.z)*ahead[1], length = run(frames[rings - 1])
    const shapes = frames.map((f, r) => {
      const local = Array.from({ length: CLASSIC.upper }, (_, a) => {
        const i = at(upper, CLASSIC.upper, r, a)
        return [(points[i] - f.x)*f.ux + (points[i+2] - f.z)*f.uz, points[i+1] - floor]
      })
      return { local, s: run(f)/length, half: Math.max(...local.map(p => Math.abs(p[0]))), low: Math.min(...local.map(p => p[1])), high: Math.max(...local.map(p => p[1])) }
    })
    const ball = Math.max(...shapes.map(shape => shape.half))
    shapes.forEach((shape, r) => {
      const f = frames[r], { s, local } = shape, edge = read(CLASSIC.top, s), base = read(CLASSIC.under, s)
      // Round the toe: as wide as the ball for longer, then closed like a coin.
      const u = Math.max(0, (s - CLASSIC.toe)/(1 - CLASSIC.toe)), round = Math.max(.2, (1 - u**CLASSIC.plan)**(1/CLASSIC.plan))
      const half = u ? Math.max(shape.half, Math.min(ball, shape.half/Math.max(.2, Math.sqrt(1 - (.993*u)**2)))*round) : shape.half
      const wide = half/shape.half, crest = edge + (shape.high - edge)*read(CLASSIC.nose, s), wall = edge + .014
      local.forEach(([x, y], a) => {
        const i = at(upper, CLASSIC.upper, r, a)
        let across = x*wide, up = edge + (y - edge)*(crest - edge)/(shape.high - edge)
        if (y < wall) {
          // Straight down to the welt. What is under the foot goes inside the sole.
          const side = Math.abs(x) > .5*shape.half
          across = side ? Math.sign(x)*half : across
          up = side ? wall - (wall - y)*(wall - edge + .001)/(wall - shape.low) : edge - .003
        }
        points[i] = f.x + f.ux*across
        points[i+1] = floor + Math.max(up, edge - .003)
        points[i+2] = f.z + f.uz*across
      })
      // The sole: a welt that stands out from the upper, a square edge and the tread.
      const out = half + welt, end = r === 0 ? -welt : r === rings - 1 ? welt : 0
      const corners = [[out - .001, edge], [out, edge - .0025], [out, base + .002], [.93*out, base]]
      for (let a = 0; a < CLASSIC.sole; a++) {
        const [x, y] = corners[a < 4 ? a : 7 - a], across = a < 4 ? x : -x, i = at(sole, CLASSIC.sole, r, a)
        points[i] = f.x + f.ux*across + ahead[0]*end
        points[i+1] = floor + Math.min(edge, Math.max(y, base))
        points[i+2] = f.z + f.uz*across + ahead[1]*end
      }
    })
  }
}

const LEATHER = {
  longer: 17, wider: 4,
  outer: [[0, 0], [0.012, 0.13], [0.04, 0.24], [0.12, 0.325], [0.25, 0.33], [0.42, 0.37], [0.56, 0.45], [0.68, 0.485], [0.8, 0.43], [0.9, 0.31], [0.96, 0.19], [0.99, 0.09], [1, 0]],
  inner: [[0, 0], [0.012, 0.13], [0.04, 0.24], [0.12, 0.32], [0.25, 0.31], [0.42, 0.325], [0.56, 0.43], [0.68, 0.485], [0.8, 0.455], [0.9, 0.35], [0.96, 0.22], [0.99, 0.1], [1, 0]],
  topline: [[0, 66], [0.1, 62], [0.2, 55], [0.3, 60], [0.4, 74]],
  crest: [[0.4, 80], [0.5, 70], [0.6, 57], [0.7, 45], [0.8, 38], [0.9, 32], [0.96, 26], [1, 14]],
  open: 0.4,
  round: [[0.4, 1.75], [0.6, 2], [0.75, 2.35], [1, 2.6]],
  sole: { welt: 4.5, top: [[0, 25], [0.24, 24], [0.3, 18], [0.5, 10], [1, 9]], under: [[0, 0], [0.245, 0], [0.26, 13], [0.42, 8], [0.56, 0], [0.86, 0], [1, 5]] },
}
const PLAIN_SHOE = {
  ...LEATHER, longer: 14, wider: 7,
  outer: [[0, 0], [0.012, 0.14], [0.04, 0.25], [0.12, 0.33], [0.25, 0.34], [0.42, 0.38], [0.56, 0.45], [0.68, 0.485], [0.8, 0.455], [0.9, 0.36], [0.96, 0.245], [0.99, 0.13], [1, 0]],
  inner: [[0, 0], [0.012, 0.14], [0.04, 0.25], [0.12, 0.33], [0.25, 0.325], [0.42, 0.34], [0.56, 0.43], [0.68, 0.485], [0.8, 0.475], [0.9, 0.4], [0.96, 0.28], [0.99, 0.15], [1, 0]],
  sole: { welt: 3.5, top: [[0, 19], [0.3, 17], [0.55, 12], [1, 12]], under: [[0, 0], [0.24, 0], [0.26, 5], [0.42, 3], [0.55, 0], [0.86, 0], [1, 5]] },
}
const TRAINER = {
  longer: 16, wider: 11,
  outer: [[0, 0], [0.012, 0.16], [0.04, 0.27], [0.12, 0.34], [0.25, 0.35], [0.42, 0.39], [0.56, 0.455], [0.68, 0.485], [0.8, 0.47], [0.9, 0.39], [0.96, 0.28], [0.99, 0.16], [1, 0]],
  inner: [[0, 0], [0.012, 0.16], [0.04, 0.27], [0.12, 0.34], [0.25, 0.34], [0.42, 0.36], [0.56, 0.44], [0.68, 0.485], [0.8, 0.485], [0.9, 0.42], [0.96, 0.31], [0.99, 0.18], [1, 0]],
  topline: [[0, 80], [0.08, 74], [0.18, 66], [0.28, 70], [0.38, 86]],
  crest: [[0.38, 94], [0.48, 84], [0.58, 71], [0.68, 59], [0.78, 51], [0.88, 45], [0.95, 38], [1, 26]],
  open: 0.38,
  round: [[0.38, 1.8], [0.6, 2.1], [0.75, 2.6], [1, 2.9]],
  sole: { welt: 5, top: [[0, 33], [0.3, 30], [0.6, 25], [0.88, 25], [1, 30]], under: [[0, 5], [0.08, 0], [0.8, 0], [0.92, 4], [1, 11]] },
}
/** A pump: a low topline that leaves the instep bare to the roots of the toes, and an almond toe. */
const PUMP = {
  longer: 15, wider: 2,
  outer: [[0, 0], [0.012, 0.14], [0.04, 0.25], [0.12, 0.33], [0.25, 0.31], [0.42, 0.33], [0.56, 0.43], [0.68, 0.48], [0.8, 0.41], [0.9, 0.265], [0.96, 0.15], [0.99, 0.07], [1, 0]],
  inner: [[0, 0], [0.012, 0.14], [0.04, 0.25], [0.12, 0.32], [0.25, 0.285], [0.42, 0.28], [0.56, 0.4], [0.68, 0.485], [0.8, 0.445], [0.9, 0.305], [0.96, 0.17], [0.99, 0.08], [1, 0]],
  topline: [[0, 56], [0.06, 50], [0.2, 31], [0.4, 23], [0.58, 22], [0.7, 27]],
  crest: [[0.7, 42], [0.78, 40], [0.88, 31], [0.95, 23], [1, 12]],
  open: 0.7,
  round: [[0.7, 2.1], [1, 2.3]],
  sole: { welt: 1.2, top: [[0, 4], [1, 5]], under: [[0, 0], [1, 0]] },
}
// Lunden's 18 mm sandal sole on the same last, with room behind the exposed heel.
const SANDAL = { ...TRAINER, sole: { ...TRAINER.sole, top: [[0, 18], [1, 18]] } }
const LASTS = { leather: LEATHER, plain: PLAIN_SHOE, trainers: TRAINER, heels: PUMP, boots: TRAINER, sandals: SANDAL }

/** The rings along the shoe and the corners round one, by tier; a pump has two more where the foot comes out. */
const GRID = {
  desktop: { rows: [0, 0.03, 0.1, 0.22, 0.34, 0.45, 0.56, 0.67, 0.79, 0.89, 0.95, 0.985, 1], cols: 12 },
  phone: { rows: [0, 0.045, 0.21, 0.41, 0.62, 0.82, 0.945, 1], cols: 8 },
}
/** A pump's: closed from `open` on, where its rings are. */
const PUMP_ROWS = {
  desktop: [0, 0.03, 0.1, 0.22, 0.36, 0.5, 0.62, 0.7, 0.79, 0.88, 0.95, 0.985, 1],
  phone: [0, 0.045, 0.2, 0.45, 0.61, 0.7, 0.82, 0.945, 1],
}

/** Where a pump is narrowest (share of its length). */
const WAIST = 0.42

/** A shoe of `kind` on this foot: its surfaces as functions of how far along it is, and how to lay it. */
function shoeOn(shape, wear, simple) {
  const last = LASTS[wear.kind], raised = shape.raised, tier = simple ? 'phone' : 'desktop'
  const sandal = wear.kind === 'sandals'
  const back = shape.heel - (sandal ? 7 : raised ? 1 : -2), length = shape.toe - shape.heel + last.longer, wide = shape.wide + last.wider
  const rows = raised ? PUMP_ROWS[tier] : GRID[tier].rows, cols = GRID[tier].cols
  // Its middle line is the ball's; the foot's own middle is its vertices', which crowd the toes.
  const ball = shape.points.filter(([at]) => at > 0.6 && at < 0.85).map(p => p[1])
  const heels = shape.points.filter(([at,, up]) => at < 0.2 && up < 45).map(p => p[1])
  const mid = (of) => (Math.min(...of) + Math.max(...of)) / 2
  const front = mid(ball), rear = heels.length ? mid(heels) : front
  const middle = (s) => rear + (front - rear) * smoothstep(s, 0.12, 0.62)
  const runAt = (s) => back + s * length
  /** How high the insole lies: a slope up behind the ball in heels, level over the heel's seat. */
  const insole = (s) => {
    if (!raised) return 0
    const d = raised.ball - runAt(s), seat = raised.ball - runAt(0.12), over = Math.min(d, seat + (d - seat) * 0.35)
    return over <= -20 ? 0 : raised.slope * (over >= 20 ? over : (over + 20) ** 2 / 80)
  }
  const half = (s, side) => wide * read(side * shape.inner > 0 ? last.inner : last.outer, s)
  /** A point `side` mm across it (from the foot's middle) and `up` off the floor. */
  const at = (s, side, up) => {
    const run = runAt(s)
    return [shape.middle[0] + shape.along[0] * run + shape.across[0] * side, up, shape.middle[1] + shape.along[1] * run + shape.across[1] * side]
  }
  // A raised foot leans forward over its heel.
  const leaning = (s, up) => raised ? up * raised.slope * 0.9 * (1 - smoothstep(s, 0.3, 0.62)) / length : 0
  const shareOf = (at) => (shape.heel + at * (shape.toe - shape.heel) - back) / length
  const soleTop = (s) => insole(s) + read(last.sole.top, s), soleUnder = (s) => insole(s) + read(last.sole.under, s)
  const closed = (s) => s >= last.open - 1e-6
  /** Over the arch at `s`, `turn` 0…1 from one edge of the sole to the other. */
  const arch = (s, turn, lift = 0) => {
    const angle = Math.PI * turn, power = 2 / read(last.round, s), low = soleTop(s) - 2, high = insole(s) + read(last.crest, s)
    const c = Math.cos(angle), n = Math.sin(angle), side = Math.sign(c) || 1
    const out = side * Math.abs(c) ** power, up = Math.abs(n) ** power
    return at(s, middle(s) + out * (half(s, side) + lift), low + Math.max(0, high - low) * up + lift * up)
  }
  /** The walls of an open ring, from the sole's edge over the topline into the shoe: how far out (of the half width), how far up (of the topline), and its shade. */
  const walls = simple ? [[1, 0, 0.8], [1.02, 0.55, 0.92], [0.94, 1, 1.02], [0.76, 0.86, 0.34]]
    : [[1, 0, 0.78], [1.03, 0.36, 0.9], [1.01, 0.72, 0.96], [0.94, 1, 1.04], [0.8, 0.95, 0.4], [0.7, 0.62, 0.26]]

  function layUpper(form, gloss) {
    const deep = raised ? 0.05 : 0.45
    const point = (r, c) => {
      const s = rows[r], n = cols / 2
      if (closed(s)) {
        const turn = c / cols, rise = Math.sin(Math.PI * turn)
        // A polished vamp catches the lamps over the bar along its ridge and on its toe.
        const shine = gloss * (Math.exp(-(((turn - 0.5) / 0.11) ** 2)) * (0.35 + 0.65 * Math.exp(-(((s - 0.8) / 0.12) ** 2))))
        return [...arch(s, turn), 0.74 + 0.26 * rise + shine]
      }
      const side = c <= n ? 1 : -1, k = c <= n ? c : cols - c
      const base = insole(s), high = read(last.topline, s), low = soleTop(s) - 2 - base
      if (wear.kind === 'boots') return [...at(s, middle(s) + side*half(s, side), low + (high - low)*k/2), .78 + .1*k]
      // Up to the topline where the vamp begins: folded down there, its lining turned the vamp's first ring back, a white glint on polish.
      const lined = raised ? 0 : smoothstep(s, last.open - 0.12, last.open - 0.05)
      // (A pump's counter leans in over the heel, and the lining with it: upright it came out through its back, a dark slit.)
      if (k === n) return [...at(raised ? Math.max(0.015, s) + leaning(s, deep * high) : s, middle(s), base + (deep + (1.08 - deep) * lined) * high), 0.24]
      const [out, up, shade] = walls[k]
      const height = low + (high - low) * (k > 2 && up < 1 ? up + (1.04 - up) * lined : up)
      return [...at(s + leaning(s, height), middle(s) + side * out * half(s, side), base + height), shade]
    }
    const panel = (a, b, from, to) => form.patch(wear.upper, b-a, to-from, (u, v) =>
      point(from + Math.round(v*(to-from)), a + Math.round(u*(b-a))))
    if (wear.kind !== 'boots') return panel(0, cols, 0, rows.length - 1)

    // Leave the opening unlined. Each edge of the opening continues into the shaft.
    const throat = rows.findIndex(closed), rim = []
    panel(0, 2, 0, throat)
    panel(cols - 2, cols, 0, throat)
    panel(0, cols, throat, rows.length - 1)
    for (let r = 0; r < throat; r++) rim.push(point(r, cols - 2))
    for (let c = cols - 2; c > 2; c--) rim.push(point(throat, c))
    for (let r = throat; r > 0; r--) rim.push(point(r, 2))
    return rim
  }

  /** Round the outline, heel to toe on one side and back on the other: how far along, and which side. */
  const round = (u) => { const n = rows.length - 1, k = Math.round(u * 2 * n); return k <= n ? { s: rows[k], side: 1 } : { s: rows[2 * n - k], side: -1 } }
  /** The outline's own point `off` mm out from it. */
  const edge = (u, off, up) => {
    const { s, side } = round(u), d = 0.004
    const a = Math.max(0, s - d), b = Math.min(1, s + d)
    // Its way out: square to the outline there; straight on at the heel's back and the toe's tip.
    const across = s <= 0 || s >= 1 ? 0 : 1, slope = (side * half(b, side) - side * half(a, side)) / ((b - a) * length)
    const size = Math.hypot(1, slope), nx = across ? side / size : 0, nz = across ? -side * slope / size : s <= 0 ? -1 : 1
    return at(s + nz * off / length, middle(s) + side * half(s, side) + nx * off, up(s))
  }

  function laySole(form) {
    const n = 2 * (rows.length - 1), { welt } = last.sole, trainer = wear.kind === 'trainers'
    const bands = raised
      ? [[-1.5, soleTop, 0.9], [welt, soleTop, 1], [welt - 0.6, soleUnder, 0.8]]
      : [[-3, soleTop, trainer ? 0.8 : 1.15], [welt, soleTop, 1], [welt + (trainer ? 1.5 : -0.5), soleUnder, trainer ? 0.82 : 0.62]]
    form.patch(wear.sole, n, 2, (u, v) => {
      const [off, up, shade] = bands[Math.round(2 * v)]
      return [...edge(u, off, up), shade]
    })
    if (sandal) form.patch(wear.sole, 1, rows.length - 1, (u, v) =>
      [...edge(u ? 1 - v/2 : v/2, bands[0][0], soleTop), .85])
    // Continue the welt underneath the shoe, matching both edges even where the toe curls up.
    form.patch(wear.sole, 1, rows.length - 1, (u, v) =>
      [...edge(u ? v/2 : 1 - v/2, bands[2][0], soleUnder), 0.65])
  }

  /** A strip over the arch from `from` to `to` along the shoe, between two turns of it. */
  const strip = (form, tint, from, to, turns, lift, columns, shade = 1) =>
    form.patch(tint, columns, 1, (u, v) => {
      const turn = turns[0] + (turns[1] - turns[0]) * u
      return [...arch(from(turn) + (to(turn) - from(turn)) * v, turn, lift), shade]
    })
  const mm = (millimetres) => millimetres / length

  function layDetails(form) {
    const { kind, laces, trim } = wear, coarse = simple ? 4 : 8
    if (laces != null) {
      const trainer = kind === 'trainers' || kind === 'boots', [from, to] = trainer ? [0.42, 0.67] : [0.44, 0.61]
      const count = simple ? 3 : trainer ? 5 : 4, wide = trainer ? 7 : simple ? 6 : 4.5, reach = simple ? 0.125 : trainer ? 0.17 : 0.13
      // The tongue between the two facings, and the laces across it.
      if (!simple) strip(form, trainer ? wear.upper : wear.sole, () => from, () => to + mm(6), [0.5 - 0.075, 0.5 + 0.075], 0.9, 2, trainer ? 0.7 : 0.9)
      for (let k = 0; k < count; k++) {
        const s = from + (to - from) * (k + 0.4) / count
        // Lunden's crossed ribbons, with the second crossing above the first.
        for (const side of trainer && !simple ? [-1, 1] : [0]) {
          const run = t => s + side * (t - 0.5) * 0.025 / reach
          strip(form, laces, run, t => run(t) + mm(wide), [0.5 - reach, 0.5 + reach], simple ? 3 : 3.2 + side * 0.8, simple ? 2 : 4)
        }
      }
    }
    // A cap over the toes: its seam, a narrow welt of the leather's own dark.
    if (wear.cap && !simple) {
      // The seam curves 22 mm forward at the centre, as on Lunden's leather cap.
      const cap = t => 0.715 + mm(22) * Math.min(1, 2 * Math.sin(Math.PI * t))
      strip(form, wear.upper, cap, t => cap(t) + mm(3.2), [0.02, 0.98], 1.8, coarse, 0.42)
    }
    // A loafer's strap over the instep.
    if (wear.strap) strip(form, wear.upper, () => 0.535, () => 0.535 + mm(16), [0.04, 0.96], 2.6, coarse, 0.62)
    if (kind === 'trainers' && trim != null) {
      // A stripe on each side, slanting back up the quarter, and the toe's bumper.
      for (const turn of [0, 1]) {
        const way = (w) => turn ? 1 - w : w
        form.patch(trim, 2, 1, (u, v) => {
          const w = 0.09 + 0.27 * u, s = 0.6 - 0.13 * u + mm(15) * (turn ? 0.5 - v : v - 0.5)
          return [...arch(Math.max(last.open + 0.005, s), way(w), 1.6), 0.98]
        })
      }
    }
  }

  /** A pump's heel, from its seat down to the floor, and the sole's underside behind the ball, which it shows. */
  function layHeel(form) {
    const sides = simple ? 5 : 8, drop = simple ? 2 : 4
    form.patch(wear.upper, sides, drop, (u, v) => {
      const w = v, angle = -2 * Math.PI * u, seat = insole(0.09)
      // Curved in fast from the seat to a slim stem.
      const slim = (1 - w) ** 2.2, wideHalf = 7 + (0.3 * wide - 7) * slim, deep = 7.5 + (0.1 * length - 7.5) * slim, centre = 0.075 + 0.03 * slim
      const s = centre + deep * Math.cos(angle) / length
      const up = w === 0 ? Math.max(2, insole(Math.max(0, s))) : seat * (1 - w)
      return [...at(s, middle(0.08) + wideHalf * Math.sin(angle), up), 0.95 - 0.15 * w]
    })
    form.patch(wear.sole, sides, 1, (u, v) => {
      const a = -2 * Math.PI * u
      return [...at(0.075 + v * 7.5 * Math.cos(a) / length, middle(0.08) + v * 7 * Math.sin(a), 0), 0.65]
    })
  }

  /** Moves vertex `i` of the foot (its `k`th) in `position` (m) to `run` along it, `side` across and `up` off the floor. */
  function place(position, i, k, run, side, up) {
    shape.points[k] = [(run - shape.heel) / (shape.toe - shape.heel), side, up]
    position[3 * i] = (shape.middle[0] + shape.along[0] * run + shape.across[0] * side) / 1000
    position[3 * i + 1] = (up) / 1000
    position[3 * i + 2] = (shape.middle[1] + shape.along[1] * run + shape.across[1] * side) / 1000
  }

  /** The foot goes inside the upper: its sides and toes `clear` inside the shoe's (which hides them),
   * the more the lower they are. */
  function tuckFoot(position) {
    // Coarse panels need the full 6 mm of clearance even on short lasts.
    const clear = simple ? 6 / wear.lastScale : 3.5
    shape.ids.forEach((i, k) => {
      if (sandal) {
        const [share, side, up] = shape.points[k], s = shareOf(share)
        place(position, i, k, runAt(s), side, up + (soleTop(s) - 1)*(1 - smoothstep(up, 20, 85)))
        return
      }
      const [share, side, up] = shape.points[k], base = insole(shareOf(share)), over = up - base, s = Math.min(0.97, Math.max(0.03, shareOf(share) - leaning(shareOf(share), over)))
      const from = side - middle(s), way = Math.sign(from) || 1
      // (Low in the shoe no wider than its waist, or the side of the foot cuts across that.)
      const reach = Math.max(4, half(s > WAIST && over < read(last.topline, s) - 8 ? WAIST : s, way) - clear)
      // In the vamp under its arch; behind it, inside the walls, let go over the topline.
      const vamp = smoothstep(s, last.open - 0.12, last.open), held = Math.max(vamp, 1 - smoothstep(over, read(last.topline, s) + 5, read(last.topline, s) + 28))
      const inside = way * Math.min(Math.abs(from), reach), bow = Math.sqrt(Math.max(0, 1 - (inside / (reach + clear)) ** 2))
      const under = base + Math.max(3, read(last.crest, Math.max(last.open, s)) * bow - clear)
      const to = middle(s) + from + (inside - from) * held, high = up + Math.min(0, under - up) * vamp
      // Nor behind the counter, which is a corner where the heel is round.
      const ahead = Math.max(0, 0.04 - (shareOf(share) - leaning(shareOf(share), over))) * length * held
      const run = shape.heel + share * (shape.toe - shape.heel) + ahead
      place(position, i, k, run, to, Math.max(high, soleTop(s) - 1))
    })
  }
  /** Whether a vertex of the foot (as `points` has it) is inside the shoe, where nothing can see it. */
  const hides = ([share,, up]) => {
    const s = shareOf(share)
    return s > last.open + (raised ? 0.015 : 0.06) || up < (raised ? insole(s) + 0.4 * read(last.topline, Math.min(s, last.open)) : 0.7 * read(last.topline, Math.min(s, last.open)))
  }

  return { layUpper, layDetails, layHeel, laySole, tuckFoot, hides }
}

// Lunden's flared shaft on the shared trainer. Millimetres at 1.75 m stature.
// The rolled top turns down inside, darkening into the lining.
const shaft = [[40, 54, .88], [80, 59, .98], [140, 65, 1], [196, 70, .94],
  [199, 75, .72], [206, 77, .87], [211, 72, .98], [210, 65, .56], [195, 64, .32], [146, 55, .2]]
function boot(ankle, knee, shin) {
  const centre = (k, h) => ankle[k] + h*(knee[k] - ankle[k])/(knee[1] - ankle[1])
  function draw(form, tint, rim, simple) {
    const profile = simple ? [shaft[0], shaft[3], shaft[5], shaft[7], shaft[9]] : shaft
    form.patch(tint, rim.length, profile.length, (u, v) => {
      if (!v) return rim[Math.round(u*rim.length)%rim.length]
      const [h, r, shade] = profile[Math.round(v*profile.length) - 1], a = -2*Math.PI*u
      return [centre(0, h) + r*Math.sin(a), ankle[1] + h, centre(2, h) - 1.06*r*Math.cos(a), shade]
    })
  }
  // Bring the hem and its stitching up inside the boot. Let the cut out
  // again above the collar. At low detail one triangle can reach from
  // the hem to the knee, so gather the cloth just below the opening.
  function tuck({ position, skinIndex, skinWeight }, i, mm) {
    const y = position.getY(i)*mm - ankle[1]
    if (y > 360) return
    const h = Math.max(y, 180 + .15*y), x = centre(0, h), z = centre(2, h)
    const dx = position.getX(i)*mm - x, dz = position.getZ(i)*mm - z
    const r = Math.hypot(dx, dz/1.06), limit = 30 + .1*h
    const by = 1 - Math.max(0, 1 - limit/(r || 1))*(1 - smoothstep(h, 230, 360))
    position.setXYZ(i, (x + by*dx)/mm, (ankle[1] + h)/mm, (z + by*dz)/mm)
    if (skinIndex && h < 245) {
      skinIndex.setXYZW(i, shin, 0, 0, 0)
      skinWeight.array.set([255, 0, 0, 0], 4*i)
    }
  }
  return { draw, tuck, shin, ankle }
}

// Cut the actual fitted foot across the instep and ball, and around the ankle.
// Intersections of adjacent tangent lines give a snug polygon outside the skin,
// including at phone detail. Distances are mm on a 1.75 m body.
function straps(form, tint, simple, shape, points, first, index, scale, ankle) {
  const local = i => {
    const x = points[3*i]*scale - shape.middle[0], z = points[3*i+2]*scale - shape.middle[1]
    return [x*shape.across[0] + z*shape.across[1], points[3*i+1]*scale, x*shape.along[0] + z*shape.along[1]]
  }
  const foot = []
  for (const i of shape.ids) foot[i] = local(i + first)
  function section(axis, d) {
    const slice = []
    for (let i = 0; i < index.length; i += 3) for (let j = 0; j < 3; j++) {
      const a = foot[index[i+j] - first], b = foot[index[i+(j+1)%3] - first]
      if (!a || a[axis] > d || b[axis] <= d) continue
      const t = (d - a[axis])/(b[axis] - a[axis])
      slice.push([a[0] + t*(b[0] - a[0]), a[3-axis] + t*(b[3-axis] - a[3-axis])])
    }
    return slice
  }
  function band(around, centre) {
    const n = (simple ? 7 : 12)*(around ? 2 : 1), step = around ? 2*Math.PI/n : Math.PI/(n-1)
    const cut = [-8, 8].map(offset => {
      const d = centre + offset, slice = section(around ? 1 : 2, d)
      const lines = Array.from({ length: n }, (_, j) => {
        const a = (around ? -j : j)*step, x = Math.cos(a), y = Math.sin(a)
        return [x, y, Math.max(...slice.map(([u, v]) => x*u + y*v))]
      })
      return (i, lift) => {
        const [a, b, c] = lines[(i+n-1)%n], [e, f, g] = lines[i%n]
        const det = a*f - b*e, end = !around && (i === 0 || i === n)
        const side = end ? i ? -c-lift : g+lift : ((c+lift)*f - (g+lift)*b)/det
        const h = end ? 15 : ((g+lift)*a - (c+lift)*e)/det
        const run = around ? h : d
        return [shape.middle[0] + shape.along[0]*run + shape.across[0]*side, around ? d : h,
          shape.middle[1] + shape.along[1]*run + shape.across[1]*side]
      }
    })
    // Leave 2 mm for flexion under a 3.5 mm strap. Both open ends
    // penetrate the footbed by 3 mm.
    const profile = [[0, 2, .6], [0, 5.5, 1], [1, 5.5, 1], [1, 2, .6], [0, 2, .6]]
    form.patch(tint, n, 4, (u, v) => {
      const [edge, lift, shade] = profile[4*v]
      return [...cut[edge](Math.round(u*n), lift), shade]
    })
  }
  for (const share of [.575, .765]) band(false, shape.heel + share*(shape.toe - shape.heel))
  band(true, ankle[1] + 20)
}

const finishes = {
  boots: { sole: 0x2a2523, laces: 0x483633, gloss: .15, roughness: .47 },
  leather: { sole: 0x261d1b, laces: 0x20150f, cap: true, gloss: 0.6, roughness: 0.32 },
  plain: { sole: 0x342c28, strap: true, gloss: 0, roughness: 0.6 },
  trainers: { sole: 0xe9e5da, laces: 0xf6f3ea, trim: 0xd9d5ca, gloss: 0, roughness: 0.72 },
  heels: { sole: 0x20151a, gloss: 0.6, roughness: 0.24 },
  sandals: { sole: 0xa98d68, roughness: .48 }
}
export const shoeStyles = ['classic', ...Object.keys(finishes)]

/** Fit the uppers and soles to the bare foot. All joints are in metres, points in body space. */
export function* fitShoes(o, upper, points, parts, scale, joints, number, spent, lastScale = 1) {
  // Fit in the last's millimetres so the heel, vamp and ankle clearances
  // shrink with a child's foot. Convert back for the mesh and toe joints.
  const mm = 1000/lastScale
  scale /= lastScale
  const { first, count, index } = parts.find(p => p.name === 'feet')
  const s = { count, position: Float32Array.from(points.subarray(3*first, 3*(first + count)), v => v*scale) }
  const shapes = readFeet(s)
  const sides = ['left', 'right'], ankles = sides.map(side => joints[number(side + 'Foot')].map(v => v*mm))
  const wear = { kind: o.shoeStyle, upper, lastScale, ...finishes[o.shoeStyle] }, simple = o.shoeDetail === 'low'
  const sandals = wear.kind === 'sandals'
  const boots = wear.kind === 'boots' && sides.map((side, f) => {
    const shin = number(side + 'LowerLeg')
    return boot(ankles[f], joints[shin].map(v => v*mm), shin)
  })
  const rise = wear.kind === 'heels' ? o.heelRise : 0
  if (spent()) yield
  fitFeet(s, shapes, ankles, o, lastScale)
  if (spent()) yield
  if (rise) raiseFeet(s, shapes, ankles, rise * 1000)
  const shoes = new Form(), soles = new Form(), hidden = new Set()
  const lift = y => y + rise * (1 - smoothstep(y, .15*scale, .42*scale))
  if (rise) {
    const legs = parts.find(p => p.name === 'legs' || p.name === 'trousers')
    for (let i = legs.first; i < legs.first + legs.count; i++) points[3*i+1] = lift(points[3*i+1]*scale)/scale
  }
  for (const [f, shape] of shapes.entries()) {
    const shoe = shoeOn(shape, wear, simple)
    if (spent()) yield
    const rim = !sandals && shoe.layUpper(shoes, wear.gloss)
    if (boots) boots[f].draw(shoes, upper, rim, simple)
    if (spent()) yield
    shoe.layDetails(shoes)
    if (spent()) yield
    shoe.laySole(soles)
    if (spent()) yield
    if (rise) shoe.layHeel(soles)
    shoe.tuckFoot(s.position)
    // Keep the shared edge with the shin exact. Only the foot turns about its ball.
    shape.ids.forEach((i, k) => {
      if (!sandals && shoe.hides(shape.points[k])) hidden.add(i + first)
      const j = 3*(i + first), y = points[j+1]*scale
      const keep = smoothstep(y/scale, .065, .102)
      for (let a = 0; a < 3; a++) {
        const above = a === 1 ? lift(y) : points[j+a]*scale
        points[j+a] = ((1-keep)*s.position[3*i+a] + keep*above)/scale
      }
    })
    if (sandals) straps(shoes, upper, simple, shape, points, first, index, scale*1000, ankles[f])
    const side = sides[f], ankle = joints[number(side + 'Foot')], toes = joints[number(side + 'Toes')]
    ankle[1] += rise
    const ball = shape.raised?.ball ?? shape.heel + BALL*(shape.toe - shape.heel)
    const forward = ball - (ankles[f][0] - shape.middle[0])*shape.along[0] - (ankles[f][2] - shape.middle[1])*shape.along[1]
    toes[0] = ankle[0] + shape.along[0]*forward/mm
    toes[2] = ankle[2] + shape.along[1]*forward/mm
  }
  // Suppress triangles inside the last, without changing the source cut or its skin weights.
  const visible = []
  for (let i = 0; i < index.length; i += 3) {
    const tri = [index[i], index[i+1], index[i+2]]
    if (!tri.every(v => hidden.has(v))) visible.push(...tri)
  }
  // The exposed foot and the straps flex together with the sole.
  function weights(x, height, z) {
    const f = Number(x < 0), shape = shapes[f]
    const d = (x-shape.middle[0])*shape.along[0] + (z-shape.middle[1])*shape.along[1]
    const along = (d-shape.heel)/(shape.toe-shape.heel)
    if (sandals) {
      // The ankle band follows the shin. Let go before the instep strap
      // so its two ends stay planted in the sole during toe-off.
      const shin = MathUtils.clamp((height - 45)/85, 0, 1)
      const w = Math.round(210*shin*(1-smoothstep(along, .48, .55)))
      if (w) return [[number(sides[f] + 'LowerLeg'), number(sides[f] + 'Foot'), 0, 0], [w, 255-w, 0, 0]]
    }
    if (boots) {
      const { shin, ankle } = boots[f]
      const w = Math.round(255*smoothstep(height - ankle[1], 25, 82))
      if (w) return [[shin, w === 255 ? 0 : number(sides[f] + 'Foot'), 0, 0], [w, 255-w, 0, 0]]
    }
    const toe = Math.round(255*smoothstep(along, .62, .82))
    const foot = number(sides[f] + 'Foot'), toes = number(sides[f] + 'Toes')
    return [[toe === 255 ? 0 : foot, toe ? toes : 0, 0, 0], [255 - toe, toe, 0, 0]]
  }
  const bind = (position, i, by) => weights(position[3*i]*by, position[3*i+1]*by, position[3*i+2]*by)
  // Keep the original tied vertices where the foot joins the leg.
  const legs = sandals && parts.find(p => p.name === 'legs')
  let join = .113
  if (legs) for (let i = legs.first; i < legs.first + legs.count; i++) join = Math.min(join, points[3*i+1]*scale)
  function instep(i) {
    if (sandals && points[3*i+1]*scale < join) return bind(points, i, scale*1000)
  }
  function* draw(mesh) {
    for (const [name, form, material, roughness] of [['Shoes', shoes, wear.kind, wear.roughness], ['Soles', soles, 'rubber', .8]]) {
      yield* mesh(name, form, { name: material, roughness, side: DoubleSide }, i => bind(form.position, i, 1000), lastScale)
    }
  }
  const tuck = boots ? root => {
    for (const piece of root.children) if (['Trousers', 'Bindings', 'Seams', 'Legs'].includes(piece.name)) {
      const { attributes } = piece.geometry, { position } = attributes
      for (let i = 0; i < position.count; i++) boots[Number(position.getX(i) < 0)].tuck(attributes, i, mm)
      piece.geometry.computeVertexNormals()
    }
  } : undefined
  return { visible, draw, tuck, instep }
}
