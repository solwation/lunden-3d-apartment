import { BufferAttribute, BufferGeometry, Color, DataTexture, DoubleSide, LinearFilter, LinearMipmapLinearFilter, MathUtils, Mesh, MeshStandardMaterial, SRGBColorSpace, Vector3 } from 'three'
import { textile } from './finishes.ts'
import { Form, jitter, surfaceGeometry, surfaceSteps } from './patches.js'
import { drain, never } from './steps.js'

const { sin, cos, PI } = Math
const tau = 2 * PI
const { clamp, lerp, smoothstep } = MathUtils

// The bar's fittings use millimetres about the middle of the skull at eye level.
export function hit(triangles, o, d, contact) {
  let near = Infinity
  for (let t = 0; t < triangles.length; t += 9) {
    const ax = triangles[t], ay = triangles[t + 1], az = triangles[t + 2]
    const ux = triangles[t + 3] - ax, uy = triangles[t + 4] - ay, uz = triangles[t + 5] - az
    const vx = triangles[t + 6] - ax, vy = triangles[t + 7] - ay, vz = triangles[t + 8] - az
    const px = d.y * vz - d.z * vy, py = d.z * vx - d.x * vz, pz = d.x * vy - d.y * vx
    const det = ux * px + uy * py + uz * pz
    if (Math.abs(det) < 1e-9) continue
    const sx = o.x - ax, sy = o.y - ay, sz = o.z - az
    const a = (sx * px + sy * py + sz * pz) / det
    if (a < -1e-6 || a > 1 + 1e-6) continue
    const qx = sy * uz - sz * uy, qy = sz * ux - sx * uz, qz = sx * uy - sy * ux
    const b = (d.x * qx + d.y * qy + d.z * qz) / det
    if (b < -1e-6 || a + b > 1 + 1e-6) continue
    const far = (vx * qx + vy * qy + vz * qz) / det
    if (far > 0 && far < near) {
      near = far
      if (contact) Object.assign(contact, { face: t/9, weights: [1-a-b, a, b] })
    }
  }
  return near
}

/** The points round `points` (2D), from the lowest along x, anticlockwise. */
export function hull(points) {
  const sorted = [...points].sort((p, q) => p[0] - q[0] || p[1] - q[1])
  const half = (list) => {
    const out = []
    for (const p of list) {
      while (out.length > 1) {
        const [a, b] = [out[out.length - 2], out[out.length - 1]]
        if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0) break
        out.pop()
      }
      out.push(p)
    }
    return out.slice(0, -1)
  }
  return [...half(sorted), ...half(sorted.reverse())]
}

const FELT_HAT = {
  /** How far the band keeps over the ears' tops (and the glasses' arms) and over the brows (and their rims). */
  over: { ears: 15, brows: 21 },
  /** The hair pressed under its band and at the top of the head, and how far below the band it takes to stand free again. */
  hair: 8, top: 1.5, ease: 42,
  /** How much further in the loose locks are pressed higher up, out of sight: a long one from under the brim would else
   * cut through the foot of the crown. */
  deep: 22,
  /** How far above its band the hair of a low-detail person still lies on the scalp: the height of one of its faces. */
  reach: 26,
  /** The felt between the band and what it lies on, the brim's thickness, and the least height of the crown. */
  felt: 2, thick: 3, height: 106,
  /** How far the crown narrows upward, how much lower it is behind, how deep its crease and its pinches go. */
  taper: 0.25, fall: 0.1, crease: 20, pinch: 15,
  /** The brim: how wide, and how far its edge turns up (down, in front), at the front, the sides and the back. */
  brim: { front: 41, side: 35, back: 33 }, curl: { front: -4, side: 19, back: 23 },
  cord: 6,
  /** How dark the brim's shade lies on the head just under it, and how far down it reaches. */
  shade: [0.38, 46],
}
/** A knitted cap: how far its edge keeps over the ears and the brows, and how much lower it sits at the back. */
const KNIT_CAP = {
  over: { ears: 7, brows: 17 }, lean: -.13, shade: [.3, 13],
  /** The cuff's height, how many ribs go round and how far they stand out, the room over the scalp and the slack on top, and how far the back bulges. */
  cuff: 44, ribs: 40, rib: 1.5, loose: [7, 13], slouch: 8,
}
/** A cotton cap of six panels: how far its edge keeps over the ears and the brows, and how it leans when worn either way. */
const PEAKED_CAP = {
  over: { ears: 9, brows: 25 }, lean: -.05, shade: [.3, 24],
  /** The room over the scalp and the slack on top, the opening above the strap (rad, mm) and the strap's height. */
  loose: [5, 6], gap: [.5, 40], strap: 17,
  /** Half the peak's seam (rad), how far it goes out, and how far it falls and bends down at its sides. */
  seam: 1, peak: 72, fall: .2, bend: 27, thick: 3,
}
/** Everything that can be worn on the head, `none` first. */
export const hatShapes = ['none', 'felt', 'felt-plain', 'tuft', 'party', 'foil', 'santa', 'knit', 'cap', 'cap-back']
const peaked = kind => kind === 'cap' || kind === 'cap-back'
const closeCap = kind => kind === 'knit' ? KNIT_CAP : peaked(kind) ? PEAKED_CAP : undefined
/** A periodic list read between its entries, at `a` round the head (rad). */
function round(list, a) {
  const x = ((a / tau) % 1 + 1) % 1 * list.length, i = Math.floor(x)
  return lerp(list[i % list.length], list[(i + 1) % list.length], x - i)
}
/** What is `front`, `side` or `back`, eased between at `a` round the hat. */
const about = ({ front, side, back }, a) => side + (cos(a) > 0 ? front - side : back - side) * cos(a) ** 2
/** The crown's share of the band's radius at `h` (0…1) of its height: straight sides, a rounded shoulder. */
const shoulder = (h) => (1 - h ** 4) ** 0.25 * (1 - FELT_HAT.taper * h)

/** Reads where the hat rests off the head: its skin, `hair` and brows. */
function* fitFelt(skin, hair, keepOff, hat, columns, spent) {
  const { over } = closeCap(hat.hat) ?? FELT_HAT
  const up = new Vector3(sin(hat.tilt), 1, sin(hat.lean + (closeCap(hat.hat)?.lean ?? 0))).normalize()
  const side = new Vector3(1, 0, 0).addScaledVector(up, -up.x).normalize()
  const ahead = side.clone().cross(up)
  // As low as it goes.
  let rest = -Infinity
  for (const [points, clear] of [[keepOff.ears, over.ears], [keepOff.brows, over.brows]]) {
    for (const p of points) rest = Math.max(rest, p.dot(up) + clear)
  }
  const at = up.clone().multiplyScalar(rest)
  at.addScaledVector(side, -at.x / side.x)
  const way = new Vector3(), from = new Vector3()
  /** How far out of the hat's middle, `h` over the band, `triangles` reach at `a` round it. */
  const reach = (triangles, a, h) => {
    way.set(0, 0, 0).addScaledVector(side, sin(a)).addScaledVector(ahead, cos(a))
    from.copy(at).addScaledVector(up, h).addScaledVector(way, 300)
    return 300 - Math.min(hit(triangles, from, way.negate()), 300)
  }
  // Midway between brow and nape, so the band is much of an oval round it.
  at.addScaledVector(ahead, (reach(skin, 0, 0) - reach(skin, PI, 0)) / 2)
  const points = []
  for (let k = 0; k < columns; k++) {
    if (spent()) yield
    const a = tau * k / columns
    let out = 0
    for (const h of [0, 9, 18]) {
      const scalp = reach(skin, a, h)
      out = Math.max(out, scalp + clamp(reach(hair, a, h) - scalp, 0, FELT_HAT.hair))
    }
    points.push([out * sin(a), out * cos(a)])
  }
  // The felt lies taut over the hollows: the hull, eased of its corners and let out again to hold all of it.
  const taut = hull(points)
  if (taut.length < 3) throw RangeError('No support for the hat band at this height')
  const hulled = points.map((_, k) => {
    const x = sin(tau * k / columns), y = cos(tau * k / columns)
    return Math.min(...taut.map((p, i) => {
      const q = taut[(i + 1) % taut.length], ex = q[0] - p[0], ey = q[1] - p[1], far = (p[0] * ey - p[1] * ex) / (x * ey - y * ex)
      return far > 0 ? far : Infinity
    }))
  })
  let band = hulled
  for (let pass = 0; pass < 3; pass++) band = band.map((r, k) => (band[(k + columns - 1) % columns] + 2 * r + band[(k + 1) % columns]) / 4)
  const slack = Math.max(...hulled.map((r, k) => r - band[k])) + FELT_HAT.felt
  band = band.map(r => r + slack)
  let top = 0
  for (let i = 0; i < skin.length; i += 3) top = Math.max(top, from.set(skin[i], skin[i + 1], skin[i + 2]).sub(at).dot(up))
  // The crease at its deepest, where the crown falls away behind, still clears the scalp.
  return { at, up, side, ahead, band, height: Math.max(FELT_HAT.height, (top + FELT_HAT.top + FELT_HAT.crease + 3 * FELT_HAT.felt) / (1 - FELT_HAT.fall)) }
}

/** How far out of the hat's middle the crown stands at `a`, `h` (0…1) up it, before its pinches. */
const crownOut = (fit, a, h) => round(fit.band, a) * shoulder(clamp(h, 0, 1))

// A wool cap on the same fitted band as the felt hats. The sections turn
// through half a turn as the crown collapses to one side. Dimensions in mm.
function* santaHat(fit, { size, side: hand, seed }, simple, spent) {
  const { at, up, side, ahead, band, height } = fit
  const form = new Form(), fur = 0xfff0d7, cols = simple ? 24 : 56
  const place = (x, y, z, tone) => [...at.clone().addScaledVector(side, x).addScaledVector(up, y).addScaledVector(ahead, z).toArray(), tone]
  const count = () => form.position.length / 3
  const bend = height - 12, reach = Math.max(...band) + 35*size
  // Centre offset, elevation, radius as a share of the band, angle from upright.
  const path = [[0, 20, 1.03, 0], [0, 43, 1, 0], [0, bend*.65, .93, 0],
    [6, bend*.87, .85, .13], [22, bend, .72, .46], [46, bend + 13, .57, .93],
    [reach*.59, bend + 21, .45, 1.47], [reach*.8, bend + 16, .33, 2],
    [reach*.96, bend - 4, .21, 2.64], [reach, bend - 35*size, .07, PI]]
  form.patch(0xb81326, cols, path.length - 1, (u, v) => {
    const [x, h, r, turn] = path[Math.round(v*(path.length - 1))], a = tau*u
    const fold = sin(6*a + 3*v + seed) + .5*sin(9*a - 5*v)
    const out = (round(band, a) + 4*fold)*r
    return place(hand*x + cos(turn)*out*sin(a), h - hand*sin(turn)*out*sin(a), out*cos(a), .92 + .08*fold - .2*cos(3*PI*v))
  })
  const parts = { crown: [0, count()] }
  if (spent()) yield
  // The fur rolls under the band at both edges. Break up its silhouette
  // with a short uneven pile, keeping the seam at u = 0 and 1 coincident.
  const rim = [[-8, 8], [0, 0], [10, 2], [15, 11], [16, 29], [12, 39], [4, 43], [-7, 37]]
  const pile = (u, v) => jitter(Math.round((u%1)*cols) + 101*Math.round(v*100), seed)
  form.patch(fur, cols, rim.length - 1, (u, v) => {
    const [d, h] = rim[Math.round(v*(rim.length - 1))], a = tau*u, tuft = pile(u, v)
    const out = round(band, a) + d + 4*tuft
    return place(out*sin(a), h + 2*sin(5*a) + 4*tuft, out*cos(a), .74 + .24*tuft - .24*cos(tau*v))
  })
  parts.brim = [parts.crown[1], count()]
  if (spent()) yield
  form.patch(fur, simple ? 10 : 24, simple ? 7 : 16, (u, v) => {
    const a = u*tau, b = PI*(v - .5), tuft = pile(u, v), r = (25 + 5*tuft)*size
    return place(hand*reach + r*sin(a)*cos(b), bend - 48*size + r*sin(b), r*cos(a)*cos(b), .76 + .2*tuft + .1*sin(b))
  })
  parts.pompom = [parts.brim[1], count()]
  return { form, parts, fit }
}

/** How high a dome on the band has to be to hold the scalp with `loose` mm to spare in every direction. */
function* domeOver({ band, up, side, ahead }, skin, base, { loose, out, squarer, turns }, spent) {
  const way = new Vector3(), from = new Vector3()
  let summit = 0
  for (let j = 1; j <= 6; j++) for (let k = 0; k < turns; k++) {
    if (spent()) yield
    const a = tau * k / turns, t = PI / 2 * j / 6
    way.set(0, 0, 0).addScaledVector(side, sin(a) * cos(t)).addScaledVector(ahead, cos(a) * cos(t)).addScaledVector(up, sin(t))
    const far = hit(skin, from.copy(base).addScaledVector(way, 300), way.negate())
    if (far > 300) throw RangeError('No support for the cap on this crown')
    const lies = 300 - far + loose, wide = Math.min(.9, lies * cos(t) / (round(band, a) + out))
    summit = Math.max(summit, lies * sin(t) / (1 - wide ** squarer) ** (1 / squarer))
  }
  return summit
}

// A ribbed cap that follows the head, with its edge turned up once. The ribs run together at the top.
function* knitCap(fit, skin, { size, seed, colour }, simple, spent) {
  const { at, up, side, ahead, band } = fit, { ribs, rib, loose, slouch } = KNIT_CAP, cuff = KNIT_CAP.cuff * size
  const form = new Form(), cols = simple ? 26 : 4 * ribs, rows = simple ? 5 : 11, start = cuff - 9
  const way = new Vector3(), from = new Vector3(), base = at.clone().addScaledVector(up, start)
  const lay = (a, out, h, tone) => [...way.copy(at).addScaledVector(side, out * sin(a)).addScaledVector(ahead, out * cos(a)).addScaledVector(up, h).toArray(), tone]
  const turns = 24, squarer = 2.15, summit = (yield* domeOver(fit, skin, base, { loose: loose[0], out: 3, squarer, turns }, spent)) + loose[1] * size
  const wale = a => simple ? 0 : cos(ribs * a)
  const count = () => form.position.length / 3
  form.patch(colour, cols, rows, (u, v) => {
    const a = tau * u, t = PI / 2 * v, back = Math.max(0, -cos(a)), x = v === 1 ? 0 : cos(t) ** (2 / squarer)
    const soft = (1.8 * sin(3 * a + seed + 4 * v) + slouch * size * back) * sin(PI * v) + rib * wale(a) * (1 - .5 * v)
    // Drawn together at the top, where it dimples.
    const gather = smoothstep(v, .86, 1)
    return lay(a, (round(band, a) + 3 + soft) * x, start + summit * sin(t) ** (2 / squarer) - 3 * gather,
      (.93 + .13 * wale(a)) * (.62 + .38 * smoothstep(v, 0, .14)) * (1 - .2 * gather))
  })
  const parts = { crown: [0, count()] }
  if (spent()) yield
  // From the scalp out under the edge, round the lower fold, up outside and over the upper edge.
  const inner = Array.from({ length: turns }, (_, k) => {
    way.set(0, 0, 0).addScaledVector(side, sin(tau * k / turns)).addScaledVector(ahead, cos(tau * k / turns))
    return 297 - Math.min(290, hit(skin, from.copy(at).addScaledVector(up, 3).addScaledVector(way, 300), way.negate()))
  })
  const turn = simple ? [[0, 3, .3], [1, -4, .7], [8, 2, .9], [9, .86, 1, 1], [1, .96, .8, 1]]
    : [[0, 3, .3], [-1, 0, .4], [3, -4.5, .74], [7.5, -2, .9], [9.5, 6, 1], [10, .5, 1, 1], [9, .86, 1, 1], [6, .99, .95, 1], [1, .95, .6, 1]]
  form.patch(colour, cols, turn.length - 1, (u, v) => {
    const a = tau * u, [d, h, tone, share] = turn[Math.round(v * (turn.length - 1))], outer = smoothstep(d, 2, 8)
    if (!v) return lay(a, round(inner, a), h, tone)
    return lay(a, round(band, a) + d + (rib * wale(a) + .7 * sin(2 * a + seed)) * outer, (share ? h * cuff : h) + 1.2 * sin(3 * a + 2 * seed) * (share ? 1 : .4), tone * (1 + .14 * wale(a) * outer))
  })
  parts.cuff = [parts.crown[1], count()]
  return { form, parts, fit }
}

// A cap of six sewn panels with a button, a stiff peak and, opposite it, an opening over a strap. Worn backwards
// it is the same cap turned half round.
function* peakedCap(fit, skin, { hat, size, colour }, simple, spent) {
  const { at, up, side, ahead, band } = fit, { loose, gap: [wide, tall], strap, seam, peak, fall, bend, thick } = PEAKED_CAP
  const form = new Form(), squarer = 2.15, turned = hat === 'cap-back' ? PI : 0, way = new Vector3(), from = new Vector3()
  const summit = (yield* domeOver(fit, skin, at, { loose: loose[0], out: 1, squarer, turns: 24 }, spent)) + loose[1] * size
  const lay = (a, out, h, tone) => [...way.copy(at).addScaledVector(side, out * sin(a)).addScaledVector(ahead, out * cos(a)).addScaledVector(up, h).toArray(), tone]
  const count = () => form.position.length / 3
  // Columns close to each of the six seams, counted from the middle of the opening.
  const share = simple ? [0, .1, .3, .5, .7, .9] : [0, .035, .09, .18, .28, .38, .48, .6, .72, .82, .91, .965], cols = 6 * share.length, rows = simple ? 5 : 11
  const angle = u => { const k = Math.round(u * cols), panel = Math.floor(k / share.length); return tau / 6 * (panel + (share[k - panel * share.length] ?? 0)) }
  const dome = (a, t, lift, tone) => {
    const x = t >= PI / 2 ? 0 : cos(t) ** (2 / squarer)
    return lay(a + turned + PI, (round(band, a + turned + PI) + 1) * x + lift * cos(t), summit * sin(t) ** (2 / squarer) + lift * sin(t), tone)
  }
  const open = (a, w = wide) => { const x = Math.abs(Math.atan2(sin(a), cos(a))) / w; return x < 1 ? Math.sqrt(1 - x * x) : 0 }
  form.patch(colour, cols, rows, (u, v) => {
    const a = angle(u), sewn = Math.exp(-((Math.min(a % (tau / 6), tau / 6 - a % (tau / 6)) / .035) ** 2)), foot = Math.asin((tall * size * open(a) / summit) ** (squarer / 2))
    // The panels puff out a little between their seams. The edge of the opening and the foot are hemmed.
    const t = lerp(foot, PI / 2, v), hem = 1 - smoothstep(v, 0, .09)
    return dome(a, t, (.9 - 1.9 * sewn) * sin(PI * Math.min(1, .12 + v)), (.97 - .22 * sewn) * (1 - .16 * hem) * (.9 + .1 * sin(t)))
  })
  const parts = { crown: [0, count()] }
  if (spent()) yield
  // The sweatband, from the scalp out under the edge.
  const inner = Array.from({ length: 24 }, (_, k) => {
    way.set(0, 0, 0).addScaledVector(side, sin(tau * k / 24)).addScaledVector(ahead, cos(tau * k / 24))
    return 297 - Math.min(290, hit(skin, from.copy(at).addScaledVector(up, 2).addScaledVector(way, 300), way.negate()))
  })
  const edge = [[2, .3], [-1, .5], [-1.2, .74], [1, .8]]
  form.patch(colour, cols, 3, (u, v) => {
    const k = Math.round(3 * v), a = angle(u) + turned + PI
    return lay(a, k ? round(band, a) + [0, -1, 1, 1.6][k] : round(inner, a), ...edge[k])
  })
  // The strap under the opening, in two layers where it is fastened.
  for (const [half, off, tone] of [[wide + .07, 1.6, .84], [.17, 3, .93]]) form.patch(colour, simple ? 6 : 14, 3, (u, v) => {
    const a = turned + PI + (2 * u - 1) * half, k = Math.round(3 * v)
    return lay(a, round(band, a) + (k === 0 || k === 3 ? -.5 : off), [0, .5, strap - .5, strap][k] * size - .6, tone * (k === 0 || k === 3 ? .6 : 1))
  })
  parts.band = [parts.crown[1], count()]
  if (spent()) yield
  // The peak: out from its seam along the band, round its edge and back above.
  const q = simple ? [0, .5, 1, 1, .5, 0] : [0, .3, .62, .9, 1, 1, .9, .62, .3, 0], half = q.length / 2
  form.patch(colour, simple ? 12 : 28, q.length - 1, (u, v) => {
    const k = Math.round(v * (q.length - 1)), s = 2 * u - 1, a = turned + seam * s, above = k >= half, far = peak * size * (1 - Math.abs(s) ** 2.5) ** .62 * q[k]
    const r = round(band, a) + .6, x = r * sin(a) + far * .1 * sin(a), z = r * cos(a) + far * cos(turned) * (1 - .06 * Math.abs(s))
    const h = 2 - fall * far - bend * s * s * (far / peak) ** .8 + (above ? thick / 2 : -thick / 2) * (q[k] === 1 ? .55 : 1)
    way.copy(at).addScaledVector(side, x).addScaledVector(ahead, z).addScaledVector(up, h)
    return [way.x, way.y, way.z, above ? .98 - .1 * (q[k] === 1) : .6]
  })
  parts.peak = [parts.band[1], count()]
  form.patch(colour, simple ? 6 : 12, 3, (u, v) => {
    const a = tau * u, t = PI / 2 * v
    return lay(a, 7.5 * cos(t), summit - .5 + 4.5 * sin(t), .8 + .2 * v)
  })
  parts.button = [parts.peak[1], count()]
  return { form, parts, fit }
}

function* feltHat(skin, hair, keepOff, hat, simple, press, coarse, spent) {
  const p = new Vector3(), columns = simple ? 28 : 40
  const fit = yield* fitFelt(skin, hair, keepOff, hat, columns, spent)
  const { at, up, side, ahead, height } = fit
  /** A point of the hat (`a` round it, `out` of its middle, `h` over its band) in the head's own frame, as a `Form` takes it. */
  const lay = (a, out, h, shade = 1) => {
    p.copy(at).addScaledVector(side, out * sin(a)).addScaledVector(ahead, out * cos(a)).addScaledVector(up, h)
    return [p.x, p.y, p.z, shade]
  }
  // The hair gives way under it, and the brim shades what is left in view.
  const middle = at.clone().addScaledVector(up, -20), from = new Vector3(), way = new Vector3(), back = new Vector3()
  const inside = (q) => {
    const x = way.copy(q).sub(at).dot(side), z = way.dot(ahead), h = way.dot(up)
    return { a: Math.atan2(x, z), out: Math.hypot(x, z), h }
  }

  const lit = ({ out, a, h }) => {
    const [dark, down] = (closeCap(hat.hat) ?? FELT_HAT).shade
    return 1 - dark * smoothstep(h, -down, 0) * (1 - smoothstep(out, round(fit.band, a) + 10, round(fit.band, a) + 50))
  }
  // Wide faces reach down into view from a good way up under the felt: those corners stay off the scalp too.
  const sinks = coarse ? FELT_HAT.reach : 0
  yield* press((p, loose) => {
    let { a, out, h } = inside(p)
    if (h > -FELT_HAT.ease) {
      const far = p.distanceTo(middle)
      way.copy(p).sub(middle).divideScalar(far)
      const scalp = 300 - hit(skin, from.copy(middle).addScaledVector(way, 300), back.copy(way).negate())
      if (!Number.isFinite(scalp)) return
      // In a cap's opening the hair stays in view.
      const bare = peaked(hat.hat) ? smoothstep(hat.hat === 'cap' ? -cos(a) : cos(a), cos(PEAKED_CAP.gap[0] + .35), cos(PEAKED_CAP.gap[0])) * (1 - smoothstep(h, PEAKED_CAP.gap[1] * hat.size + 12, PEAKED_CAP.gap[1] * hat.size + 34)) : 0
      const lies = Math.min(far, scalp + lerp(FELT_HAT.hair, lerp(FELT_HAT.top, 5, bare), smoothstep(h, 8, 45))) - (loose ? clamp(h - sinks, 0, FELT_HAT.deep) * (1 - bare) : 0)
      p.addScaledVector(way, (lies - far) * smoothstep(h, -FELT_HAT.ease, 0))
      ;({ a, out, h } = inside(p))
      // And never past the felt's own inside.
      const most = crownOut(fit, a, h / height) - FELT_HAT.felt
      if (h > 0 && out > most && !closeCap(hat.hat)) p.addScaledVector(side, (most - out) * sin(a)).addScaledVector(ahead, (most - out) * cos(a))
    }
    return lit({ a, out, h })
  })
  if (hat.hat === 'santa' || closeCap(hat.hat)) {
    const cap = hat.hat === 'santa' ? yield* santaHat(fit, hat, simple, spent) : hat.hat === 'knit' ? yield* knitCap(fit, skin, hat, simple, spent) : yield* peakedCap(fit, skin, hat, simple, spent)
    return { ...cap, shade: (x, y, z) => lit(inside(p.set(x, y, z).multiplyScalar(1000))) }
  }
  const form = new Form(), felt = hat.colour, cord = hat.cord
  // One piece from the scalp out under the brim, round its edge, in over it and up the crown to its middle.
  const wide = (a) => about(FELT_HAT.brim, a) * hat.size
  const brim = (a, q, under) => {
    const turned = about(FELT_HAT.curl, a)
    return lay(a, round(fit.band, a) + q * wide(a) - 0.12 * Math.max(0, turned) * q ** 3, turned * q * q - (under ? FELT_HAT.thick : 0) * (q > 0.99 ? 0.8 : 1),
      under ? 0.62 + 0.2 * q : 0.78 + 0.3 * q)
  }
  const wall = simple ? [0, 0.3, 0.58, 0.78] : [0, 0.22, 0.42, 0.6, 0.74, 0.86]
  const across = simple ? [0.72, 0.4, 0] : [0.78, 0.6, 0.42, 0.22, 0]
  const crown = (a, h, out) => {
    // `out`: 0…1 of the way from the middle, at the top; a wall's row is all the way out.
    const r = round(fit.band, a) * out, x = r * sin(a) / 92, z = r * cos(a) / 92
    const top = smoothstep(h, 0.62, 1)
    const crease = FELT_HAT.crease * top * Math.exp(-((x / 0.21) ** 2)) * smoothstep(z, -0.8, -0.15) * (1 - 0.35 * smoothstep(z, 0.35, 0.8))
    const front = Math.abs(Math.atan2(sin(a), cos(a)))
    const pinch = FELT_HAT.pinch * Math.exp(-(((front - 0.72) / 0.27) ** 2) - ((h - 0.8) / 0.2) ** 2)
    // Worn soft: never quite even.
    const soft = 1 + 0.014 * sin(2 * a + hat.seed) * smoothstep(h, 0.1, 0.5)
    return lay(a, Math.max(0, r * soft - pinch), height * h * (1 + FELT_HAT.fall * (z - 0.5)) - crease,
      (0.8 + 0.24 * smoothstep(h, 0, 0.35)) * (1 - 0.3 * crease / FELT_HAT.crease) * (1 - 0.2 * pinch / FELT_HAT.pinch))
  }
  const rows = [
    // Lunden's inner lining and annular seam at the lower edge.
    a => lay(a, round(fit.band, a) - FELT_HAT.felt, 18, .35),
    a => lay(a, round(fit.band, a) - FELT_HAT.felt, 0, .35),
    a => {
      way.set(0, 0, 0).addScaledVector(side, sin(a)).addScaledVector(ahead, cos(a))
      return lay(a, 297 - Math.min(290, hit(skin, from.copy(at).addScaledVector(up, 2).addScaledVector(way, 300), way.negate())), 2, 0.4)
    },
    ...(simple ? [0, 0.6, 1] : [0, 0.45, 0.8, 1]).map(q => (a) => brim(a, q, true)),
    ...(simple ? [1, 0.6] : [1, 0.8, 0.45]).map(q => (a) => brim(a, q, false)),
    ...wall.map(h => (a) => crown(a, h, shoulder(h))),
    ...across.map(r => (a) => {
      const h = (1 - r ** 4) ** 0.25
      return crown(a, h, r * (1 - FELT_HAT.taper * h))
    }),
  ]
  form.patch(felt, columns, rows.length - 1, (u, v) => rows[Math.round(v * (rows.length - 1))](tau * u))
  const count = () => form.position.length / 3, parts = { felt: [0, count()] }
  // The felt from its band up to its middle, without the lining and the brim.
  parts.crown = [count() - (wall.length + across.length) * (columns + 1), count()]
  if (spent()) yield

  // The cord: two strands twisted, each its own colour, lying round the foot of the crown.
  const [turns, steps, sides] = simple ? [9, 4, 3] : [17, 4, 4]
  for (const strand of [0, 1]) {
    form.patch(cord[strand], turns * steps, sides, (u, v) => {
      const a = tau * u, twist = tau * (turns * u + strand / 2)
      const r = FELT_HAT.cord, t = tau * v
      const x = r * (1 + 0.4 * cos(twist)) + 0.66 * r * cos(t), y = r * (1.4 + 0.4 * sin(twist)) + 0.66 * r * sin(t)
      return lay(a, crownOut(fit, a, y / height) + x - 1, y, 0.7 + 0.3 * sin(t) + 0.1 * cos(t))
    })
  }
  parts.cord = [parts.felt[1], count()]
  if (spent()) yield

  if (hat.hat === 'felt-plain') return { form, parts: { ...parts, trim: [count(), count()] }, fit, shade: (x, y, z) => lit(inside(p.set(x, y, z).multiplyScalar(1000))) }
  // Tucked behind the cord at one side: a feather lying back along the crown, or the tuft standing up.
  const root = hat.side * (hat.feather ? 1.05 : 1.75)
  const lie = (a, h, off) => crownOut(fit, a, h / height) + off
  if (hat.feather) {
    const long = 128 + 14 * jitter(hat.seed, 1), n = simple ? 12 : 24
    const spine = (s) => ({ a: root + hat.side * (0.25 * s + 0.75 * s * s), h: 4 + long * (s - 0.28 * s * s), off: 5 + 9 * s * s })
    form.patch(0xb08c5e, 2, n, (u, v) => {
      const { a, h, off } = spine(v), next = spine(v + 0.02), r = lie(a, h, off)
      // Across the feather, along the crown: to the way it grows.
      const da = (next.a - a) * r, dh = next.h - h, m = Math.hypot(da, dh)
      const half = v < 0.12 ? 1.6 : (2 + 7 * sin(PI * Math.min(1, 0.16 + 0.84 * v)) ** 0.7) * (0.9 + 0.2 * jitter(Math.round(v * n), hat.seed + 2 + u))
      const w = (2 * u - 1) * (v > 0.99 ? 0.5 : half)
      // Barred across, its shaft pale.
      const shade = (Math.round(v * n) % 3 === 0 ? 0.14 : 1) * (u === 0.5 ? 1.4 : 1)
      return lay(a - w * dh / m / r, r + (u === 0.5 ? 1.5 : 0), h + w * da / m, shade)
    })
  } else {
    const strands = simple ? 26 : 76
    for (let k = 0; k < strands; k++) {
      const spread = Math.sqrt((k + 0.5) / strands), t = 2.39996 * k, long = 66 + 14 * jitter(k, hat.seed) - 12 * spread
      const wide = simple ? 2.6 : 1.5
      form.patch(0x4a4038, 1, 2, (u, v) => {
        const h = 10 + long * v, bend = spread * (3 + 25 * v * v), r = lie(root, 0, 7 + 4 * v) + bend * cos(t)
        return lay(root + (bend * sin(t) + (2 * u - 1) * wide * (1 - 0.8 * v)) / r, r, h, v > 0.9 ? 8 : 0.35)
      })
    }
  }
  // What holds it: a knot of the cord, or the tuft's old silver sleeve.
  form.patch(hat.feather ? cord[0] : 0xb3aea2, 8, 4, (u, v) => {
    const t = tau * u, q = PI * (v - 0.5), [x, y, z] = hat.feather ? [8, 8, 6] : [6, 11, 6]
    return lay(root + x * sin(t) * cos(q) / lie(root, 0, 0), lie(root, 0, 7) + z * cos(t) * cos(q), 13 + y * sin(q), 0.7 + 0.4 * v)
  })
  parts.trim = [parts.cord[1], count()]

  return { form, parts, fit, shade: (x, y, z) => lit(inside(p.set(x, y, z).multiplyScalar(1000))) }
}

const PARTY_HAT = {
  /** The cone: its radius where it rests, its height over that. */
  radius: 51, height: 141,
  /** How far (mm along the cone) the rim is pressed into the hair. */
  sink: 2,
  /** The point the hat's place on the head is measured round. */
  centre: [0, 10, 20],
  topper: 15,
  elastic: 0.85,
  /** How far outside the rim (mm) the hat presses locks and loose strands flat, and where they stand free again. */
  press: [14, 38],
  /** How far off the scalp it leaves the hair of a low-detail person, whose few wide faces cut across the skull between their corners. */
  clear: 6,
}
/** The way down the cone from the tip on the side `u` (0 and 1 the back, 0.5 the front). */
function hatSide({ up, side, ahead, height, radius }, u) {
  const a = tau * u - PI / 2
  return new Vector3().addScaledVector(side, radius * cos(a)).addScaledVector(ahead, radius * sin(a))
    .addScaledVector(up, -height).normalize()
}

/** Lowers the hat onto `solid` (the head's triangles near the crown, mm). */
function* fitHat(solid, hat, columns, centre, spent) {
  const place = new Vector3(sin(hat.tilt), 1, sin(hat.lean)).normalize()
  // Where that way out of the head leaves it, seen from outside.
  const outside = centre.clone().addScaledVector(place, 400)
  const crown = outside.clone().addScaledVector(place, -Math.min(hit(solid, outside, place.clone().negate()), 400))
  // It leans a little further than the head under it.
  const up = new Vector3(sin(1.25 * hat.tilt), 1, sin(1.25 * hat.lean)).normalize()
  const side = new Vector3(1, 0, 0).addScaledVector(up, -up.x).normalize()
  const ahead = side.clone().cross(up)
  const height = PARTY_HAT.height * hat.size
  // Measure the head across above the ears. A small skull needs a narrower
  // rim, otherwise the cone can miss one side and hang down the back.
  const right = new Vector3(1, 0, 0), outsideRight = new Vector3(160, 36, centre.z)
  const width = 160 - hit(solid, outsideRight, right.negate())
  const radius = width > 0 ? Math.min(PARTY_HAT.radius, .65 * width) : PARTY_HAT.radius
  const down = up.clone().negate()
  // Resting on the head round its rim, on average.
  let sum = 0, met = 0
  for (let k = 0; k < 16; k++) {
    if (spent()) yield
    const a = tau * k / 16
    const from = crown.clone().addScaledVector(side, radius * cos(a)).addScaledVector(ahead, radius * sin(a)).addScaledVector(up, 100)
    const far = hit(solid, from, down)
    if (far < 200) { sum += 100 - far; met++ }
  }
  if (!met) throw RangeError('No support for the cone on this crown')
  const tip = crown.clone().addScaledVector(up, sum / met + height)
  const fit = { tip, up, side, ahead, height, radius, rim: [] }
  const slant = Math.hypot(radius, height)
  const reach = []
  for (let k = 0; k < 4 * columns; k++) {
    if (!(k & 7) && spent()) yield
    reach.push(Math.min(hit(solid, tip, hatSide(fit, k / 4 / columns)), 1.35 * slant))
  }
  // The rim's corners where they meet the hair, each edge let down until it lies in the hair all along: no gap between them.
  for (let i = 0; i < columns; i++) fit.rim.push(reach[4 * i])
  for (let i = 0; i < columns; i++) {
    const next = (i + 1) % columns
    for (let k = 1; k < 4; k++) {
      const left = reach[4 * i + k] - MathUtils.lerp(fit.rim[i], fit.rim[next], k / 4)
      if (left > 0) { fit.rim[i] += left; fit.rim[next] += left }
    }
  }
  fit.rim = fit.rim.map(far => far + PARTY_HAT.sink)
  fit.rim.push(fit.rim[0])
  return fit
}

/** The elastic's way from one side of the rim to the other, taut under the chin (mm). `head`: the triangles it lies on. */
function elastic(head, from, to, chin) {
  const across = to.clone().sub(from).normalize()
  const down = chin.clone().sub(from)
  down.addScaledVector(across, -down.dot(across)).normalize()
  const out = across.clone().cross(down)
  const flat = (p) => { const d = p.clone().sub(from); return [d.dot(across), d.dot(down)] }
  const points = [[0, 0], flat(to)]
  const width = points[1][0]
  const p = [new Vector3(), new Vector3(), new Vector3()], cut = new Vector3()
  for (let t = 0; t < head.length; t += 9) {
    p.forEach((v, k) => v.set(head[t + 3 * k], head[t + 3 * k + 1], head[t + 3 * k + 2]))
    for (let k = 0; k < 3; k++) {
      const a = p[k], b = p[(k + 1) % 3]
      const da = cut.copy(a).sub(from).dot(out), db = cut.copy(b).sub(from).dot(out)
      if (da * db >= 0) continue
      const q = flat(cut.copy(a).lerp(b, da / (da - db)))
      if (q[1] > 0) points.push(q)
    }
  }
  // Anticlockwise from the first side down round the chin (down is +y here) and up: all of the hull but the line under the hat.
  const round = hull(points)
  const start = round.findIndex(([x, y]) => x === 0 && y === 0)
  let path = [...round.slice(start), ...round.slice(0, start)]
  if (path[1]?.[0] === width) path = [path[0], ...path.slice(1).reverse()]
  const kept = path.filter((q, i) => !i || i === path.length - 1 || Math.hypot(q[0] - path[i - 1][0], q[1] - path[i - 1][1]) > 3)
  const middle = width / 2, deep = Math.max(...kept.map(q => q[1])) / 2
  return kept.map(([x, y], i) => {
    // Clear of the skin by its own thickness, but not where it runs in under the rim.
    const clear = i && i < kept.length - 1 ? PARTY_HAT.elastic * 1.1 : 0
    const n = Math.hypot(x - middle, y - deep) || 1
    return from.clone().addScaledVector(across, x + clear * (x - middle) / n).addScaledVector(down, y + clear * (y - deep) / n)
  })
}

function* partyHat(skin, crown, chin, hat, simple, press, coarse, spent) {
  const centre = new Vector3(...PARTY_HAT.centre)
  centre.z -= 1000 * hat.setBack
  const b = new Vector3(), c = new Vector3()
  const columns = simple ? 24 : 40
  const fit = yield* fitHat(crown, hat, columns, centre, spent)
  const down = fit.up.clone().negate(), from = new Vector3()
  yield* press((a, loose) => {
    if (!loose) return
    const over = b.copy(a).sub(fit.tip).dot(down), off = c.copy(b).addScaledVector(down, -over).length()
    const amount = 1 - smoothstep(off, fit.radius + PARTY_HAT.press[0], fit.radius + PARTY_HAT.press[1])
    if (!amount || a.y < centre.y) return
    if (coarse) {
      // Toward the middle of the skull, so that as much is left on its sides as on its top.
      b.subVectors(a, coarse)
      const stands = b.length(), far = hit(crown, from.copy(coarse).addScaledVector(b.divideScalar(stands), 200), c.copy(b).negate())
      if (far < 200) a.addScaledVector(b, (200 - far + PARTY_HAT.clear - stands) * amount)
      return
    }
    const drop = hit(crown, from.copy(a).addScaledVector(fit.up, 60), down) - 62
    if (drop > 0 && drop < 145) a.addScaledVector(down, drop * amount)
  })
  const positions = [], normals = [], uvs = [], colours = [], indices = []
  const vertex = (p, n, uv, tint, shade = 1) => {

    positions.push(p.x / 1000, p.y / 1000, p.z / 1000)
    normals.push(n.x, n.y, n.z)
    uvs.push(...uv)
    colours.push(tint.r * shade, tint.g * shade, tint.b * shade)
    return positions.length / 3 - 1
  }
  const grid = (cols, rows, lay) => {
    const first = positions.length / 3
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
      lay(i, j)
      if (!i || !j) continue
      const n = first + j * (cols + 1) + i
      indices.push(n - cols - 2, n - cols - 1, n, n - cols - 2, n, n - 1)
    }
  }

  const white = new Color(1, 1, 1), swatch = hat.tuft ? [1, 0] : [0, 0]
  // The cone: its first rows close to the rim, where the hair shades it.
  const rows = [0, 0.1, 0.35, 1], whole = Math.max(...fit.rim)
  grid(columns, rows.length - 1, (i, j) => {
    const way = hatSide(fit, i / columns), far = fit.rim[i] * (1 - rows[j]) + 3 * rows[j]
    const out = way.clone().addScaledVector(fit.up, -way.dot(fit.up)).normalize().multiplyScalar(fit.height).addScaledVector(fit.up, fit.radius).normalize()
    return vertex(fit.tip.clone().addScaledVector(way, far), out, place(i / columns, rows[j]), white)
  })
  const count = () => positions.length / 3, parts = { cone: [0, count()] }
  if (spent()) yield
  // Its topper, on the tip: a yarn pompom, or a tuft of foil strips.
  const top = fit.tip.clone().addScaledVector(fit.up, hat.tuft ? -3 : 6)
  const tints = (hat.topper ?? (hat.tuft ? [0xe3b34e, 0xfff0c4] : [0xfff4e2, 0xe3b34e])).map(t => new Color(t))
  const seed = hat.seed
  if (!hat.tuft) {
    const R = PARTY_HAT.topper, cols = simple ? 8 : 12, rings = simple ? 5 : 7
    grid(cols, rings, (i, j) => {
      const p = PI * (j / rings - 0.5), t = tau * (i % cols) / cols
      const n = new Vector3(cos(p) * cos(t), sin(p), cos(p) * sin(t))
      const r = R * (0.8 + 0.16 * jitter(1 + (i % cols) + 13 * j, seed))
      return vertex(top.clone().addScaledVector(n, r), n, swatch, tints[(i + j) % tints.length], 0.72 + 0.2 * n.y)
    })
    // The yarn's ends, standing out all round.
    const ends = simple ? 34 : 90
    for (let k = 0; k < ends; k++) {
      const y = 1 - 2 * (k + 0.5) / ends, r = Math.sqrt(1 - y * y), t = k * 2.39996
      const n = new Vector3(r * cos(t), y, r * sin(t))
      const w = new Vector3(-sin(t), 0.6 * (jitter(k, seed) - 0.5), cos(t)).multiplyScalar(simple ? 2.6 : 1.7)
      const root = top.clone().addScaledVector(n, R * 0.8), tip = top.clone().addScaledVector(n, R * (1 + 0.22 * jitter(k, seed + 1)))
      const tint = tints[k % tints.length]
      indices.push(vertex(root.clone().add(w), n, swatch, tint, 0.8), vertex(root.sub(w), n, swatch, tint, 0.8), vertex(tip, n, swatch, tint, 1.08))
    }
  } else {
    const strips = simple ? 14 : 26
    for (let k = 0; k < strips; k++) {
      const t = tau * (k + 0.6 * jitter(k, seed)) / strips, lean = 0.25 + 0.75 * jitter(k, seed + 1), long = 24 + 12 * jitter(k, seed + 2)
      const out = new Vector3().addScaledVector(fit.side, cos(t)).addScaledVector(fit.ahead, sin(t))
      const w = new Vector3().crossVectors(fit.up, out).multiplyScalar(simple ? 2 : 1.5)
      const n = out.clone().multiplyScalar(0.8).addScaledVector(fit.up, 0.6).normalize()
      const tint = tints[k % tints.length]
      // Up out of the tip, then over and down by its own weight.
      grid(1, 3, (i, j) => {
        const s = j / 3
        const p = top.clone().addScaledVector(out, long * lean * s * (0.4 + 0.6 * s)).addScaledVector(fit.up, long * (s - 0.55 * lean * s * s))
        return vertex(p.addScaledVector(w, (2 * i - 1) * (1 - 0.35 * s)), n, swatch, tint, 0.7 + 0.35 * s)
      })
    }
  }
  parts.topper = [parts.cone[1], count()]
  if (spent()) yield
  // The elastic, from just inside the rim on either side to under the chin.
  const rimAt = (u) => {
    const way = hatSide(fit, u)
    const far = Math.min(hit(crown, fit.tip, way), whole)
    return fit.tip.clone().addScaledVector(way, far - PARTY_HAT.elastic)
  }
  // From further round behind on a cone that sits further back, to pass in front of the ears.
  const strap = .71 + 2.2 * hat.setBack
  const path = elastic(skin, rimAt(strap), rimAt(1 - strap), chin)
  // The number of hull corners changes with the face. Keep the same rows on every head.
  const length = [0]
  for (let i = 1; i < path.length; i++) length.push(length[i-1] + path[i-1].distanceTo(path[i]))
  const links = simple ? 32 : 64
  const cord = Array.from({ length: links + 1 }, (_, i) => {
    const d = length.at(-1) * (i / links), k = Math.max(1, length.findIndex(x => x >= d))
    return path[k-1].clone().lerp(path[k], (d-length[k-1]) / (length[k]-length[k-1]))
  })
  const sides = simple ? 3 : 5, thread = new Color(0xddd6c8)
  grid(sides, cord.length - 1, (i, j) => {
    const along = cord[Math.min(j + 1, cord.length - 1)].clone().sub(cord[Math.max(0, j - 1)]).normalize()
    const n1 = cord[j].clone().sub(centre)
    n1.addScaledVector(along, -n1.dot(along)).normalize()
    const n2 = along.clone().cross(n1)
    const n = n1.multiplyScalar(cos(tau * i / sides)).addScaledVector(n2, sin(tau * i / sides))
    return vertex(cord[j].clone().addScaledVector(n, PARTY_HAT.elastic), n, [0, 0], thread)
  })

  parts.elastic = [parts.topper[1], count()]

  return { form: { position: positions, normal: normals, uv: uvs, colours, index: indices }, parts, fit: { ...fit, cord }, shade: null }
}

// Unroll the cone before painting. The GLB and studio use the same print without
// a canvas. The unused corner supplies plain white for the elastic and topper.
const fan = tau / 3
const place = (u, v) => [.5 + .5 * (1-v) * sin((u-.5)*fan), .04 + .92 * (1-v) * cos((u-.5)*fan)]
function paper(ground, figure, simple) {
  const size = simple ? 128 : 256, width = size*2, bytes = new Uint8Array(4*width*size)
  const ink = ground === 0xe8e8e0 || ground === 0xb7a684 ? 0x5a2d86 : 0xfff4e2
  const set = (x, y, colour) => {
    const i = 4*(x+y*width)
    bytes[i] = colour >> 16
    bytes[i+1] = colour >> 8
    bytes[i+2] = colour
    bytes[i+3] = 255
  }
  for (let y = 0; y < size; y++) for (let x = 0; x < width; x++) {
    const dx = (x+.5)/size-1, dy = ((y+.5)/size-.04)/.92
    const u = .5 + Math.atan2(dx, dy)/fan, v = 1 - Math.hypot(dx, dy)
    const printed = figure === 'gores' && Math.abs(8*u - Math.round(8*u)) > .25 ||
      figure === 'spiral' && (5*v - 2*u + 10) % 1 < .475 ||
      figure === 'zigzag' && (4*v + 3.5 - .42*Math.abs((8*u+8)%2-1)) % 1 < .28
    set(x, y, (x < 8 || x >= width - 8) && y < 8 ? 0xffffff : v < .075 ? 0xd9a93f : printed ? ink : ground)
  }
  const shape = (u, v, radius, colour, star) => {
    for (const round of [u-1, u, u+1]) {
      if (round < -.1 || round > 1.1) continue
      const [x, y] = place(round, v), r = radius*size
      for (let j = Math.max(0, Math.floor(y*size-r)); j < Math.min(size, y*size+r); j++) {
        for (let i = Math.max(0, Math.floor(x*width-r)); i < Math.min(width, x*width+r); i++) {
          const dx = (i+.5-x*width)/r, dy = (j+.5-y*size)/(.92*r)
          const a = Math.abs((Math.atan2(dx, -dy) + 2.2*PI) % (.4*PI) - .2*PI)
          if (star ? Math.hypot(dx, dy)*(cos(a) + 2.67*sin(a)) < 1 : dx*dx+dy*dy < 1) set(i, j, colour)
        }
      }
    }
  }
  if (figure === 'dots' || figure === 'stars') {
    for (let row = 0; row < 7; row++) {
      const v = .17 + row*.12, count = Math.max(2, Math.round(9*(1-v)))
      for (let k = 0; k < count; k++) shape((k + (row%2)/2)/count, v, (figure === 'stars' ? .055 : .042)*(1-.35*v), ink, figure === 'stars')
    }
  } else if (figure === 'confetti') {
    const colours = [0xc9303e, 0x2474b8, 0xe5a92e, 0x2f8f5b, 0x8a3f9a]
    for (let k = 0; k < 80; k++) {
      const v = 1 - Math.sqrt(1 - .92*jitter(k, 31))
      if (v > .1) shape(jitter(k, 30), v, .021 + .015*jitter(k, 32), colours[k%5])
    }
  }
  const texture = data => {
    const map = new DataTexture(data, width, size)
    map.generateMipmaps = true
    map.magFilter = LinearFilter
    map.minFilter = LinearMipmapLinearFilter
    map.needsUpdate = true
    return map
  }
  const map = texture(bytes)
  map.colorSpace = SRGBColorSpace
  // The gold band and the foil swatch share the bar's glTF channels.
  const finish = new Uint8Array(bytes.length)
  for (let i = 0; i < bytes.length; i += 4) {
    const foil = bytes[i] === 217 && bytes[i+1] === 169 && bytes[i+2] === 63 ||
      i/4 % width >= width - 8 && i/4 < width * 8
    finish[i+1] = foil ? 82 : 155
    finish[i+2] = foil ? 215 : 0
    finish[i+3] = 255
  }
  const sheen = texture(finish)
  return { map, roughnessMap: sheen, metalnessMap: sheen, roughness: 1, metalness: 1 }
}

const orientation = { tilt: .045, lean: -.03, side: 1, cord: [0xb39a55, 0x5e4426], topper: null, setBack: 0 }
/** Hats on a band round the head, rather than cones on the crown. */
const banded = kind => kind === 'felt' || kind === 'felt-plain' || kind === 'tuft' || kind === 'santa' || Boolean(closeCap(kind))

// Work in the same frame whether the head has its own origin or belongs to a whole body.
function* triangles(geometry, above, mm, spent) {
  const { index, attributes: { position } } = geometry
  const out = [], points = [new Vector3(), new Vector3(), new Vector3()]
  const count = index?.count ?? position.count
  if (position.itemSize !== 3 || !count || count % 3) throw RangeError('Expected a triangulated surface')
  for (let i = 0; i < count; i += 3) {
    if (!(i % 1536) && spent()) yield
    for (let k = 0; k < 3; k++) {
      const p = mm(position, index ? index.getX(i+k) : i+k, points[k])
      if (!Number.isFinite(p.lengthSq())) throw RangeError('Invalid head vertex')
    }
    if (Math.max(points[0].y, points[1].y, points[2].y) > above) for (const v of points) out.push(v.x, v.y, v.z)
  }
  return out
}

function* fit(head, o, origin, scale, landmarks, spent) {
  const mm = (p, i, q) => q.fromBufferAttribute(p, i).divideScalar(scale).sub(origin).multiplyScalar(1000)
  const press = function* (adjust) {
    for (const [surface, loose] of [[head.shell, false], [head.hair, true]]) {
      if (!surface) continue
      const { position, color } = surface.attributes, p = new Vector3()
      if (position.itemSize !== 3 || color && (color.itemSize < 3 || color.count !== position.count)) throw RangeError('Invalid hair surface')
      for (let i = 0; i < position.count; i++) {
        if (!(i & 7) && spent()) yield
        const lit = adjust(mm(position, i, p), loose) ?? 1
        if (!Number.isFinite(p.lengthSq())) throw RangeError('Invalid hair vertex')
        p.multiplyScalar(.001).add(origin).multiplyScalar(scale)
        position.setXYZ(i, p.x, p.y, p.z)
        if (color) color.setXYZ(i, color.getX(i)*lit, color.getY(i)*lit, color.getZ(i)*lit)
      }
    }
  }
  const simple = o.hatDetail === 'low', felt = banded(o.hat)
  const hat = { ...orientation, ...o, size: o.hatSize, feather: o.hat === 'felt', tuft: o.hat === 'foil' }
  const skin = yield* triangles(head.skin, closeCap(o.hat) ? -70 : felt ? -10 : -135, mm, spent)
  if (!skin.length) throw RangeError('Expected a head in metres at eye level')
  const marks = landmarks ? landmarks(skin, mm) : head
  let made
  if (felt) {
    // The band is drawn round the closed cap of hair and any strands that come as a surface.
    const round = []
    for (const g of head.shell ? [head.shell, head.hair?.index && head.hair] : [head.hair]) {
      if ((g?.index ?? g?.attributes.position)?.count) for (const v of yield* triangles(g, 0, mm, spent)) round.push(v)
    }
    made = yield* feltHat(skin, round, marks, hat, simple, press, head.coarse, spent)
  } else {
    made = yield* partyHat(skin, yield* triangles(head.crown ?? head.skin, 15, mm, spent), marks.chin, hat, simple, press, head.coarse && new Vector3(0, 10, 0), spent)
  }
  const offset = origin.toArray(), { position } = made.form
  for (let i = 0; i < position.length; i++) position[i] += offset[i%3]
  return made
}
const finishOf = o => ({ side: DoubleSide, ...banded(o.hat) ? { name: o.hat === 'knit' ? 'wool' : peaked(o.hat) ? 'twill' : 'felt', roughness: o.hat === 'knit' ? .96 : peaked(o.hat) ? .86 : .92 }
  : { name: 'printed paper', ...paper(o.colour, o.partyPattern, o.hatDetail === 'low') } })

/**
 * Fit to a host's neutral head in metres, centred inside the skull at eye level,
 * +Y up, +Z forward. Supply BufferGeometry surfaces and [x,y,z] landmarks.
 * Returns a Mesh and an optional fitted clone of the hair. No inputs are edited.
 */
export function fitHeadHat(head, options = {}) {
  const { form, hair, shell, options: o } = drain(hatSteps(head, options))
  for (const pressed of [hair, shell]) pressed?.computeVertexNormals()
  const hat = hatMesh(surfaceGeometry(form), o)
  return { hat, hair, ...shell && { shell } }
}

function hatMesh(geometry, o, material) {
  const hat = new Mesh(geometry, material ?? new MeshStandardMaterial({ vertexColors: true, ...finishOf(o) }))
  hat.name = 'Hat'
  if (!material && banded(o.hat) && o.hatDetail === 'high') textile(hat, o.hat === 'knit' ? 'knit' : peaked(o.hat) ? 'twill' : 'pile', o.hat === 'knit' ? .5 : 1)
  return hat
}

// Extract fitting surfaces from one indexed head. Work in the stretched head's
// frame and let the parent mirror the entire result, including the trim.
const contains = (range, i) => range && i >= range[0] && i < range[1]

export function* hatOnHeadSteps(geometry, { surface, scale, hat }, spent = never) {
  if (!hat || typeof hat !== 'object') throw RangeError('Expected a hat')
  const { position: source, color } = geometry.attributes, { index } = geometry
  const { options, shell, locks, beard, trim, strands = [], ears, protect, material } = hat
  if (!options?.hat || material != null && !material.isMaterial || !Array.isArray(strands)) throw RangeError('Expected hat options, a material or strand ranges')
  const runs = [surface, shell, locks].filter(r => r != null).concat(strands)
  for (const range of [...runs, ...[beard, trim].filter(r => r != null)]) {
    if (!Array.isArray(range) || range.length !== 2 || !range.every(Number.isInteger) || range[0] < 0 || range[0] > range[1] || range[1] > source.count) throw RangeError('Invalid head part')
  }
  let end = 0
  for (const [from,to] of runs.sort((a,b) => a[0] - b[0])) {
    if (from === to) continue
    if (from < end) throw RangeError('Overlapping head parts')
    end = to
  }
  // An ear may share the same skin triangles as the cheek. The host can
  // describe both ears with a single box in absolute X, Y, Z in metres.
  for (const box of [ears, protect]) if (box != null && (!Array.isArray(box) || box.length !== 5 || !box.every(Number.isFinite) || box[0] < 0 || box[1] >= box[2] || box[3] >= box[4])) throw RangeError('Invalid ear box')
  const inside = (p, box) => box && Math.abs(p.x) > box[0] && p.y > box[1] && p.y < box[2] && p.z > box[3] && p.z < box[4]
  const stretch = new Vector3(Math.abs(scale[0]), scale[1], scale[2]), p = new Vector3()
  const at = (i, attr = source) => p.fromBufferAttribute(attr, i).multiply(stretch)
  const band = banded(options.hat), ear = [], brow = [], chin = new Vector3(0, Infinity, 0)
  const cap = [], loose = [], flap = new Set()
  for (let i = 0; i < source.count; i++) {
    if (!(i & 127) && spent()) yield
    at(i)
    if (contains(surface, i)) {
      if (inside(p, ears)) { ear.push(p.toArray()); flap.add(i) }
      if (Math.abs(p.x) < .012 && p.z > .042 && p.y < chin.y) chin.copy(p)
    } else if (contains(shell, i)) cap.push(i)
    else if (contains(locks, i)) loose.push(i)
    else if (contains(trim, i) && p.y > 0) (p.z > .07 ? brow : ear).push(p.toArray())
  }
  if (band) for (const [from, to] of strands) for (let i = from; i < to; i++) {
    if (!(i & 255) && spent()) yield
    loose.push(i)
  }
  const skin = [], crown = [], cover = [], tips = []
  for (let t = 0; t < index.count; t += 3) {
    if (!(t % 768) && spent()) yield
    const a = index.getX(t), b = index.getX(t+1), c = index.getX(t+2)
    if (band) {
      if (contains(surface, a) && !(flap.has(a) && flap.has(b) && flap.has(c))) skin.push(a,b,c)
      if (contains(shell, a)) cover.push(a,b,c)
      if (contains(locks, a)) tips.push(a,b,c)
    } else {
      if (contains(surface, a) || contains(shell, a) || contains(beard, a)) skin.push(a,b,c)
      if (!contains(locks, a) && Math.max(at(a).y, at(b).y, at(c).y) > .06) crown.push(a,b,c)
    }
  }
  function* lift(list, triangles, range) {
    const xyz = new Float32Array(list.length * 3)
    for (let k = 0; k < list.length; k++) {
      if (!(k & 255) && spent()) yield
      at(list[k]).toArray(xyz, k*3)
    }
    const g = new BufferGeometry().setAttribute('position', new BufferAttribute(xyz, 3))
    if (triangles?.length) g.setIndex(triangles.map(i => {
      if (!contains(range,i)) throw RangeError('Triangle outside its hair range')
      return i - range[0]
    }))
    return g
  }
  const head = { skin: yield* lift(skin) }
  if (band) {
    head.ears = ear.length ? ear : [[0, .019, 0]]
    head.brows = brow.length ? brow : [[0, .015, .09]]
    if (cap.length) head.shell = yield* lift(cap, cover, shell)
  } else {
    head.crown = yield* lift(crown)
    head.chin = hat.chin ?? [0, chin.y, chin.z - .006]
  }
  if (loose.length) head.hair = yield* lift(loose, tips, locks)
  const fitted = yield* hatSteps(head, options, spent)
  const { form, fit, parts, shade } = fitted, position = source.clone(), shaded = shade && color?.clone()
  for (const [indices, pressed] of [[cap, fitted.shell], [loose, fitted.hair]]) {
    if (!pressed) continue
    for (let k = 0; k < indices.length; k++) {
      if (!(k & 127) && spent()) yield
      p.fromBufferAttribute(pressed.attributes.position, k).divide(stretch)
      position.setXYZ(indices[k], p.x, p.y, p.z)
    }
  }
  if (shaded) for (let i = 0; i < position.count; i++) {
    if (!(i & 127) && spent()) yield
    at(i, position)
    const light = shade(p.x, p.y, p.z)
    shaded.setXYZ(i, color.getX(i)*light, color.getY(i)*light, color.getZ(i)*light)
  }
  if (band && cover.length) {
    // At a fold the shell's facets may have cut across the scalp. Cast from
    // inside it to the first face in each skin vertex's direction.
    const centre = fit.at.clone().addScaledVector(fit.up, -20), way = new Vector3(), triangles = []
    for (let k = 0; k < cover.length; k++) {
      if (!(k % 768) && spent()) yield
      at(cover[k], position).multiplyScalar(1000).toArray(triangles, 3*k)
    }
    for (let i = surface[0]; i < surface[1]; i++) {
      if (!(i & 15) && spent()) yield
      if (flap.has(i) || inside(at(i), protect)) continue
      way.copy(at(i)).multiplyScalar(1000).sub(centre)
      const r = way.length()
      if (!r) continue
      const under = hit(triangles, centre, way.divideScalar(r)) - .8
      if (under < r) {
        p.copy(centre).addScaledVector(way, Math.max(0, under)).multiplyScalar(.001).divide(stretch)
        position.setXYZ(i, p.x, p.y, p.z)
      }
    }
  }
  const cloth = yield* surfaceSteps(form, 1, spent)
  cloth.scale(1/stretch.x, 1/stretch.y, 1/stretch.z)
  const mesh = hatMesh(cloth, fitted.options, material)
  cloth.userData = { ...parts, fit }
  return { position, color: shaded || color, hat: mesh, remove() {
    mesh.removeFromParent()
    cloth.dispose()
    if (!material) {
      for (const map of new Set(Object.values(mesh.material).filter(t => t?.isTexture))) map.dispose()
      mesh.material.dispose()
    }
  } }
}

/**
 * The fit of `fitHeadHat`, for a host that spreads it over frames or draws it in
 * its own material. It yields wherever `spent()` is true. Its result is `form`
 * for `surfaceGeometry` (paper with uv on the unrolled print, felt without),
 * `parts` with the first and last vertex of each part, the pressed `hair` and
 * `shell` without new normals, and for felt `shade(x, y, z)`: the light left
 * under the brim there, 0 to 1.
 */
export function* hatSteps(head, options = {}, spent = never) {
  if (!options || typeof options !== 'object' || Array.isArray(options)) throw RangeError('Expected hat options')
  const o = { ...orientation, hat: 'felt', hatDetail: 'high', hatSize: 1, colour: 0x3c7a4e, seed: 1, partyPattern: 'dots' }
  for (const [key, value] of Object.entries(options)) {
    if (!Object.hasOwn(o, key)) throw RangeError('Unknown hat option: ' + key)
    if (value !== undefined) o[key] = value
  }
  for (const [key, choices] of Object.entries({ hat: hatShapes.slice(1), hatDetail: ['high', 'low'],
    side: [-1, 1], partyPattern: ['dots', 'spiral', 'stars', 'gores', 'confetti', 'zigzag'] })) {
    if (!choices.includes(o[key])) throw RangeError('Invalid ' + key)
  }
  for (const [key, min, max] of [['tilt', -.18, .18], ['lean', -.18, .18], ['hatSize', .85, 1.15], ['setBack', 0, .04], ['seed', 0, 65535], ['colour', 0, 0xffffff]]) {
    if (!Number.isFinite(o[key]) || o[key] < min || o[key] > max) throw RangeError(`Expected ${key} from ${min} to ${max}`)
  }
  if (!Number.isInteger(o.seed) || !Number.isInteger(o.colour)) throw RangeError('Expected seed and colour as whole numbers')
  const colours = (list, min, max) => Array.isArray(list) && list.length >= min && list.length <= max && list.every(c => Number.isInteger(c) && c >= 0 && c <= 0xffffff)
  if (!colours(o.cord, 2, 2)) throw RangeError('Expected two colours for the cord')
  if (o.topper !== null && !colours(o.topper, 1, 4)) throw RangeError('Expected one to four colours for the topper')
  for (const key of ['skin', 'hair', 'shell', 'crown']) {
    const g = head?.[key]
    if ((g != null || key === 'skin') && (!g?.isBufferGeometry || !g.attributes.position)) throw RangeError('Expected a surface for ' + key)
  }
  const point = xyz => {
    if (!Array.isArray(xyz) || xyz.length !== 3 || ![...xyz].every(Number.isFinite)) throw RangeError('Expected a landmark in metres')
    return new Vector3(...xyz).multiplyScalar(1000)
  }
  const group = key => {
    if (!Array.isArray(head[key]) || !head[key].length) throw RangeError('Missing ' + key)
    return head[key].map(point)
  }
  const marks = banded(o.hat) ? { ears: group('ears'), brows: group('brows') } : { chin: point(head.chin) }
  if (marks.chin && marks.chin.y >= 0) throw RangeError('Expected chin below eye level')
  const hair = head.hair?.clone(), shell = head.shell?.clone()
  const made = yield* fit({ skin: head.skin, crown: head.crown, hair, shell, ...marks }, o, new Vector3(), 1, null, spent)
  if (!made.form.position.every(Number.isFinite)) throw RangeError('Hat does not fit the supplied head')
  for (const pressed of [hair, shell]) if (pressed) pressed.boundingBox = pressed.boundingSphere = null
  return { ...made, hair, shell, options: o }
}

/** Fit directly against the shared scalp and hair cards before the head takes its pose. */
export function* dressHead(root, mesh, o, colour, eyeY, eyeZ, scale, spent) {
  const origin = new Vector3(0, eyeY, eyeZ - .09)
  const geometry = name => root.getObjectByName(name)?.geometry
  const landmarks = (skin, mm) => {
    if (banded(o.hat)) {
      const ears = [], brows = [new Vector3(0, 15, 90)], p = new Vector3()
      const hairs = geometry('Bristles')?.attributes.position
      for (let i = 0; i < hairs?.count; i++) if (mm(hairs, i, p).y > 0) brows.push(p.clone())
      for (let i = 0; i < skin.length; i += 3) {
        p.fromArray(skin, i)
        if (Math.abs(p.x) > 60 && p.y < 24 && p.z < 20 && p.z > -45) ears.push(p.clone())
      }
      return { ears, brows }
    }
    const chin = new Vector3(0, Infinity, 0)
    for (let i = 0; i < skin.length; i += 3) {
      if (Math.abs(skin[i]) < 12 && skin[i+2] > 85 && skin[i+1] < chin.y) chin.fromArray(skin, i)
    }
    chin.x = 0
    chin.z -= 6
    return { chin }
  }
  const head = { skin: geometry('Skin'), hair: geometry('Hair'), coarse: o.detail === 'low' }
  const { form } = yield* fit(head, { ...o, colour }, origin, scale, landmarks, spent)
  if (spent()) yield
  yield* mesh('Hat', form, finishOf({ ...o, colour }), undefined, scale)
}
