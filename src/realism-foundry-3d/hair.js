import { Color, DataTexture, Float32BufferAttribute, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, SRGBColorSpace } from 'three'
import { jitter, normalSteps, surfaceSteps } from './patches.js'
import { drain, mapped, never } from './steps.js'

export { jitter }
export { hairColours } from './human-colours.js'

// Hair and beards for people.js. Millimetres around the middle of the eyes, y up, z
// ahead. On the head a place is [a, arc]: a radians round from the front (+ is their
// left) and arc radians down from the crown. The cut of each style is a row of data.

const { sin, cos, abs, exp, PI, min, max, hypot, atan2 } = Math, TAU = 2*PI
const clamp = (x, a = 0, b = 1) => min(b, max(a, x)), mix = (a, b, t) => a + (b - a)*t
export const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const bump = (x, r) => exp(-(x*x)/(r*r))
const add = (a, b, s = 1) => a.map((v, i) => v + b[i]*s), sub = (a, b) => add(a, b, -1)
const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
const unit = a => { const l = hypot(...a) || 1; return a.map(v => v/l) }
const lerp = (a, b, t) => a.map((v, i) => mix(v, b[i], t))
const hash = (x, y, z) => { let h = Math.imul(x, 0x27d4eb2d) ^ Math.imul(y, 0x165667b1) ^ Math.imul(z, 0x1b873593); h = Math.imul(h ^ h >>> 15, 0x85ebca6b); h = Math.imul(h ^ h >>> 13, 0xc2b2ae35); return ((h ^ h >>> 16) >>> 0)/2147483648 - 1 }
/** Smooth noise from -1 to 1, one feature per unit. */
export function noise(x, y, z) {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), p = x - i, q = y - j, r = z - k
  const u = p*p*p*(p*(p*6 - 15) + 10), v = q*q*q*(q*(q*6 - 15) + 10), w = r*r*r*(r*(r*6 - 15) + 10)
  const a = hash(i, j, k), b = hash(i, j+1, k), c = hash(i, j, k+1), d = hash(i, j+1, k+1)
  const e = a + (hash(i+1, j, k) - a)*u, f = b + (hash(i+1, j+1, k) - b)*u, g = c + (hash(i+1, j, k+1) - c)*u, h = d + (hash(i+1, j+1, k+1) - d)*u
  const m = e + (f - e)*v
  return m + (g + (h - g)*v - m)*w
}

// line: natural (with sideburns), tied (drawn back) or long. top, front and sides: how
// far the hair stands off the skull. part: where it is parted. fall: what hangs down.
export const hairStyles = {
  none: null,
  buzz: { line: 'natural', top: 3.4, front: 3.4, sides: 2, clipped: true },
  cropped: { line: 'natural', top: 7, front: 7, sides: 4 },
  short: { line: 'natural', top: 19, front: 20, sides: 8 },
  tousled: { line: 'natural', top: 21, front: 24, sides: 5, fringe: 'wispy' },
  'side-parting': { line: 'natural', top: 17, front: 23, sides: 5, part: .58 },
  'combed-back': { line: 'natural', top: 14, front: 24, sides: 5, back: true },
  curly: { line: 'natural', top: 15, front: 15, sides: 4, curls: { size: 13, deep: 11 } },
  'over-ears': { line: 'long', top: 17, front: 17, sides: 10, part: .42, rise: 9, fall: { kind: 'sheet', length: 84, from: .9, front: .62, wave: [5, 1.3] } },
  balding: { line: 'natural', top: 5, front: 5, sides: 5, bare: { down: 1.02, from: 1.08 } },
  pixie: { line: 'natural', top: 19, front: 19, sides: 8, fringe: 'swept' },
  curls: { line: 'natural', top: 14, front: 14, sides: 15, curls: { size: 19, deep: 15 } },
  bob: { line: 'long', top: 15, front: 15, sides: 13, part: 0, fringe: 'straight', fall: { kind: 'sheet', length: 138, from: .86, front: 1 } },
  'side-bob': { line: 'long', top: 15, front: 17, sides: 13, part: .3, rise: 9, fall: { kind: 'sheet', length: 168, from: .86, front: 1.06 } },
  loose: { line: 'long', top: 12, front: 12, sides: 12, part: .36, rise: 9, fall: { kind: 'sheet', length: 390, from: .88, front: .92, wave: [9, 2.2] } },
  waves: { line: 'long', top: 15, front: 15, sides: 13, part: -.16, rise: 12, fall: { kind: 'sheet', length: 235, from: .86, front: .92, wave: [7, 2.3] } },
  'half-up': { line: 'long', top: 10, front: 11, sides: 11, fall: { kind: 'sheet', length: 290, from: 1.06, front: .7 }, knot: { arc: .85, size: [29, 26, 24] }, wisps: 1 },
  'high-tail': { line: 'tied', top: 7, front: 7, sides: 6, fall: { kind: 'tail', length: 330, a: PI, arc: .95, leaves: [0, .55, -1], size: [34, 24], wave: [5, 1.2] }, wisps: 1 },
  'low-tail': { line: 'tied', top: 8, front: 8, sides: 6, part: .45, fall: { kind: 'tail', length: 270, a: PI, arc: 1.85, leaves: [0, -.6, -.8], size: [31, 18], wave: [3, 1] } },
  plait: { line: 'tied', top: 8, front: 8, sides: 6, part: 0, fall: { kind: 'tail', length: 330, a: PI, arc: 1.85, leaves: [0, -.7, -.7], size: [23, 16], plait: true } },
  'top-knot': { line: 'tied', top: 7, front: 7, sides: 6, knot: { arc: .28, size: [45, 38, 40], messy: 1 }, wisps: 1 },
  chignon: { line: 'tied', top: 8, front: 8, sides: 6, part: .5, knot: { arc: .83, size: [54, 44, 41], messy: 1 }, wisps: 3 }
}

let strands
/** Streaks from root (v 0) to tip (v 1), where each strand ends at its own length. */
export function strandTexture() {
  if (strands) return strands
  const size = 256, data = new Uint8Array(size*size*4)
  const set = (x, y, tone, alpha) => { const at = 4*(y*size + x); data[at] = data[at+1] = data[at+2] = Math.round(255*tone); data[at+3] = Math.round(255*clamp(alpha)) }
  for (let x = 0, i = 0; x < size; i++) {
    const wide = min(size - x, 2 + Math.floor(3.4*jitter(i, 1))), tone = .74 + .26*jitter(i, 2), end = .98 - .13*jitter(i, 3)**2
    for (let k = 0; k < wide; k++, x++) for (let y = 0; y < size; y++) {
      const v = (y + .5)/size, across = (k + .5)/wide*2 - 1, left = 1 - ease(v, end - .24, end)
      set(x, y, tone*(1 - .14*across*across)*(.95 + .05*sin(v*9 + x*.31)), v > end ? 0 : 1.5*(left*1.15 - abs(across)) + .5)
    }
  }
  strands = Object.assign(new DataTexture(data, size, size), { name: 'strands', colorSpace: SRGBColorSpace, wrapS: RepeatWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
  return strands
}

let gloss
// The roots end below this in both textures. The layer inside hanging hair uses the rows above, which reflect no light of their own.
const DEEP = .045
/** How rough the same strands are (green, as glTF has it), so that a highlight breaks up between them and along them. Blue is 1 only in the deep rows. */
export function strandFinish() {
  if (gloss) return gloss
  const size = 256, data = new Uint8Array(size*size*4)
  for (let x = 0, i = 0; x < size; i++) {
    // As wide as in strandTexture. Neighbouring strands share some of their lift.
    const wide = min(size - x, 2 + Math.floor(3.4*jitter(i, 1))), own = jitter(i, 21), phase = 9*jitter(i, 22)
    for (let k = 0; k < wide; k++, x++) for (let y = 0; y < size; y++) {
      const v = (y + .5)/size, patchy = noise(v*9 + phase, i*.35, 2.5) + .5*noise(v*31, i*.9, 7.5)
      const at = 4*(y*size + x)
      data[at] = data[at+3] = 255
      data[at+1] = Math.round(255*(v < DEEP ? .95 : clamp(.6 + .32*(own - .5) + .36*patchy, .3, .95)))
      data[at+2] = v < DEEP ? 255 : 0
    }
  }
  gloss = Object.assign(new DataTexture(data, size, size), { name: 'strand finish', wrapS: RepeatWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
  return gloss
}

/** How far the surface lies from a centre in every direction: the nearest or the farthest hit. */
function* radii(triangles, centre, far, spent, cols = 128, rows = 64) {
  const grid = new Float32Array(cols*rows).fill(far ? 0 : Infinity)
  const way = (i, j) => { const a = (i + .5)/cols*TAU - PI, p = (j + .5)/rows*PI; return [sin(a)*sin(p), cos(p), cos(a)*sin(p)] }
  for (const corners of triangles) {
    if (spent()) yield
    const [a, b, c] = corners.map(p => sub(p, centre)), middle = unit(a.map((v, k) => v + b[k] + c[k]))
    const spread = max(...[a, b, c].map(p => Math.acos(clamp(dot(unit(p), middle), -1, 1)))) + .001
    const polar = Math.acos(clamp(middle[1], -1, 1)), wide = sin(polar) > spread*1.2 ? min(PI, spread/max(.02, sin(polar) - spread*.6)) : PI, turn = atan2(middle[0], middle[2])
    const u = sub(b, a), v = sub(c, a), n = cross(u, v), top = dot(n, a)
    for (let j = max(0, Math.floor((polar - spread)/PI*rows)); j < min(rows, Math.ceil((polar + spread)/PI*rows)); j++) {
      for (let i = Math.floor((turn - wide + PI)/TAU*cols); i <= Math.ceil((turn + wide + PI)/TAU*cols); i++) {
        const k = (i % cols + cols) % cols, d = way(k, j), under = dot(n, d), r = top/under
        if (!(r > 0) || (far ? r <= grid[j*cols + k] : r >= grid[j*cols + k])) continue
        const p = sub(d.map(q => q*r), a), uu = dot(u, u), uv = dot(u, v), vv = dot(v, v), pu = dot(p, u), pv = dot(p, v), det = uu*vv - uv*uv
        const s = (vv*pu - uv*pv)/det, t = (uu*pv - uv*pu)/det
        if (s >= -.001 && t >= -.001 && s + t <= 1.001) grid[j*cols + k] = r
      }
    }
  }
  // Directions that miss take the mean of their neighbours.
  const at = (i, j) => grid[clamp(j, 0, rows - 1)*cols + (i % cols + cols) % cols]
  if (!far) for (let pass = 0; pass < 24; pass++) {
    if (spent()) yield
    const holes = []
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) if (at(i, j) === Infinity) {
      const near = [at(i-1, j), at(i+1, j), at(i, j-1), at(i, j+1)].filter(Number.isFinite)
      if (near.length) holes.push([j*cols + i, near.reduce((s, r) => s + r)/near.length])
    }
    if (!holes.length) break
    for (const [k, r] of holes) grid[k] = r
  }
  return d => {
    const x = (atan2(d[0], d[2]) + PI)/TAU*cols - .5, y = Math.acos(clamp(d[1]/hypot(...d), -1, 1))/PI*rows - .5, i = Math.floor(x), j = Math.floor(y)
    return mix(mix(at(i, j), at(i+1, j), x - i), mix(at(i, j+1), at(i+1, j+1), x - i), y - j)
  }
}

// How far inside the hairline a point of the scalp lies.
function insideLine([x, y, z], line, { age, figure, seed }) {
  const ax = abs(x), old = (age - 25)/65*figure, a = atan2(ax, z + 85), own = k => seed ? 2*jitter(seed, k) - 1 : 0
  // Everyone has their own height, point in the middle and bays over the temples.
  const front = 55 + 3*own(31) + 9*old + (4 + 3*figure + 3*own(32))*ease(a, .2, .62)*(1 + old) - (3 + 2.5*own(33))*bump(a, .15) + 1.6*noise(x*.09, 3.5, seed*.37)
  // The line runs down and back to a point level with the tail of the brow, then to the sideburn.
  const natural = line === 'natural', temple = 1 - ease(a, natural ? .42 : .46, natural ? .94 : .96), sideburn = ease(a, .88, 1.0)*(1 - ease(a, 1.10, 1.22))*(natural ? 1 : .35), back = ease(a, 1.5, 1.95)
  let edge = front*temple + (1 - temple)*(21 - 33*sideburn - 75*back)
  // Over the ear and round behind it.
  edge = max(edge, 27*bump(a - 1.42, .20) - 200*(a > 1.62))
  return y - edge + 1.2*sin(a*23 + y*.13)*sin(a*11)
}

/** A growing mesh: grids of points with a tone and texture coordinates. */
class Sheet {
  #spent
  constructor(spent) { this.#spent = spent }
  position = []; uv = []; tones = []; index = []; scalp = []
  /** Proximity to the locks, including the fringe and hanging hair at the neck.
   * Group samples in cells one shadow radius wide. Never darken distant skin. */
  light() {
    const radius = 26, cells = new Map(), cell = x => Math.floor(x/radius)
    const key = (x, y, z) => x + 64*(y + 64*z)
    for (let i = 0; i < this.position.length; i += 3) {
      const x = this.position[i], y = this.position[i+1], z = this.position[i+2]
      const k = key(cell(x), cell(y), cell(z))
      if (!cells.has(k)) cells.set(k, [])
      cells.get(k).push(x, y, z)
    }
    return (x, y, z) => {
      if (y < -180) return 1
      const centre = key(cell(x), cell(y), cell(z))
      let nearest = radius**2
      for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let c = -1; c <= 1; c++) {
        const points = cells.get(centre + key(a, b, c))
        if (points) for (let i = 0; i < points.length; i += 3) {
          nearest = min(nearest, (points[i]-x)**2 + (points[i+1]-y)**2 + (points[i+2]-z)**2)
        }
      }
      return 1 - .38*(1 - nearest/radius**2)**2*ease(y, -180, -145)
    }
  }
  /** In steps. at(u, v) gives [x, y, z, tone, scalp mix]; map(u, v) the texture place. */
  * patch(cols, rows, at, map) {
    const first = this.tones.length
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
      if (!(i & 7) && this.#spent()) yield
      const u = i/cols, v = j/rows, [x, y, z, tone = 1, scalp = 0] = at(u, v)
      const [s, t] = map(u, v)
      this.position.push(x, y, z); this.uv.push(s, t); this.tones.push(tone); this.scalp.push(scalp)
    }
    for (let j = 0; j < rows; j++) for (let i = 0; i < cols; i++) {
      const a = first + j*(cols + 1) + i, b = a + cols + 1
      this.index.push(a, b, a + 1, a + 1, b, b + 1)
    }
    return { first, cols, rows }
  }
}

// The way over the skull from one place to another, drawn toward a third.
const onSkull = ([a, arc]) => [sin(a)*sin(arc), cos(arc), cos(a)*sin(arc)]
const arched = (from, over, to, lowest) => {
  const [p, q, r] = [from, over, to].map(onSkull)
  return v => {
    const d = unit(p.map((x, k) => x*(1-v)**2 + q[k]*2*v*(1-v) + r[k]*v*v)), a = atan2(d[0], d[2])
    return [a, min(Math.acos(clamp(d[1], -1, 1)), lowest(a, v))]
  }
}
/** How lock i of count is combed, from its root to where it is gathered or lets go. */
function combed({ part, fall, knot, line, back, bare, fringe }, i, count, edge) {
  const rooted = path => Object.assign(path, { rooted: true })
  const spread = (i + .5 + .5*(jitter(i) - .5))/count
  if (bare) { const a = bare.from + .06 + spread*(TAU - 2*bare.from - .12), top = bareTo(bare, a, edge(a)); return v => [a, mix(top, edge(a) + .02, v)] }
  // Hair gathered in a knot is drawn back from the hairline, also when the rest hangs.
  const tied = line === 'tied' || knot, a = tied || back ? TAU*(spread - .5) : part === undefined ? TAU*(spread - .5) : 5.2*(spread - .5), end = edge(a)
  if (back) {
    const side = abs(a), to = max(side, PI - .9*side), where = Math.sign(a || 1)*to
    return rooted(arched([a, end + (side < .7 ? .01 : -.06)], [a*1.15, mix(.25, end*.8, ease(side, 0, 1.4))], [where, edge(where)], (at, v) => min(...[-1, -.5, 0, .5, 1].map(k => edge(at + k*mix(.1, .22, ease(v, 0, .2))))) + mix(.02, -.03, ease(v, 0, .2))))
  }
  // Beside a parting the front grows out of the hairline, rises and is laid aside.
  if (!tied && part !== undefined && !fall && i % 4 === 1) {
    const at = 1.9*((i + .5)/count - .5) + .05*(jitter(i, 21) - .5), way = Math.sign(at - part) || 1, rise = .16 + .16*jitter(i, 22), to = at + way*(.62 + .3*jitter(i, 23))
    return rooted(arched([at, edge(at)], [at + way*.14, edge(at) - 2*rise], [to, min(edge(to) - .04, edge(at) + .10*jitter(i, 24))], a => edge(a) + .01))
  }
  if (part === undefined && !tied) {
    // Falling from the crown, all a little the same way.
    const swirl = .5*(1 - .5*jitter(i, 5)), long = end*(.77 + .26*jitter(i, 2)) + (fringe ? 0 : .16*ease(cos(a), .5, .85)*jitter(i, 2))
    return v => [a + (1 - v)*swirl, mix(.10 + .35*jitter(i, 4), long, v)]
  }
  const gather = knot ? [PI, knot.arc] : fall?.kind === 'tail' ? [fall.a, fall.arc] : null
  const from = tied && (part === undefined || i % 2) ? [a, end - .01] : [part, .12 + (edge(part) - .16)*max(0, cos(a - part))*(.75 + .25*jitter(i, 1))]
  // From a parting the front is swept aside along the hairline.
  const aside = tied || part === undefined ? a : a + Math.sign(a - part)*.75*ease(cos(a), .3, .95)
  const path = arched(from, [a, end*(tied ? .72 : .6)], tied ? gather : [aside, edge(aside) + .02 + .04*jitter(i, 2)], (at, v) => tied && abs(atan2(sin(at - PI), cos(at - PI))) < .5 ? 9 : edge(at) + (tied ? .02 : .05))
  return tied && from[0] === a ? rooted(path) : path
}
/** Where hair starts at a round a head that is bald on top. */
function bareTo({ down, from }, a, end) {
  const side = abs(atan2(sin(a), cos(a)))
  return mix(end - .02, down, sin(PI/2*clamp((side - from)/.55)))
}
/** A fringe over the brow, u across and v down: [a, arc, lift]. */
function fringeAt(cut, u, v, line) {
  const x = 2*u - 1
  if (cut === 'straight') return [.98*x*(.80 + .20*v), mix(.5, line + .345 - .05*x*x, v), 2 + 5*sin(PI*min(1, .75*v + .1))]
  if (cut === 'wispy') return [.74*x - .2*v, mix(.45, line + .31 - .07*x*x - .06*x, v), 1.5 + 5*sin(PI*min(1, .8*v + .1))]
  return [mix(.62 - .35*u, .5 - 1.5*u, v), mix(.42, line + .16 + .27*u, v), 2 + 5*sin(PI*min(1, .75*v + .1))]
}

/**
 * The outside of a jacket worn over a shirt, with its collar behind the neck: the knitted stand of a zip jacket, or one that is turned down.
 * `cover` is triangles like those of the shirt. `lean(p)` moves a place on a hanging lock straight out to where it clears the collar.
 */
function overJacket(shirt, kind, chest, gathered) {
  const all = shirt.flat(), top = max(...all.map(p => p[1])), ring = all.filter(p => p[1] > top - 34), middle = (min(...ring.map(p => p[2])) + max(...ring.map(p => p[2])))/2
  // How far above the rim of the shirt's neck and how far outside it, as in jackets.js.
  const profile = kind === 'zip' ? [[-46, 30], [-6, 17], [20, 14], [41, 12]] : [[-60, 50], [-32, 53], [-6, 47], [20, 34], [34, 23]], STEPS = 24
  const round = a => {
    const near = ring.filter(([x, , z]) => cos(atan2(x, z - middle) - a) > .94 && hypot(x, z - middle) < 95)
    if (!near.length) return
    const y = max(...near.map(p => p[1]))
    return [y, max(...near.filter(p => p[1] > y - 8).map(([x, , z]) => hypot(x, z - middle)))]
  }
  const rims = Array.from({ length: STEPS + 1 }, (_, i) => round(mix(.36, 1.64, i/STEPS)*PI))
  const rows = rims.map((rim, i) => { const a = mix(.36, 1.64, i/STEPS)*PI; return rim && profile.map(([up, out]) => [(rim[1] + out)*sin(a), rim[0] + up, middle + (rim[1] + out)*cos(a)]) })
  const collar = rows.slice(1).flatMap((row, i) => row && rows[i] ? row.slice(1).flatMap((p, k) => [[rows[i][k], row[k], p], [rows[i][k], p, rows[i][k + 1]]]) : [])
  const lean = p => {
    const z = p[2] - middle, a = ((atan2(p[0], z) % TAU) + TAU) % TAU, f = (a/PI - .36)/1.28*STEPS, i = Math.floor(f), [one, two] = [rims[i], rims[i + 1]]
    if (!one || !two) return p
    const [rim, r] = lerp(one, two, f - i), up = p[1] - rim, k = profile.findIndex(([at]) => at > up), [high, last] = profile.at(-1)
    const out = k < 0 ? last : k ? mix(profile[k-1][1], profile[k][1], (up - profile[k-1][0])/(profile[k][0] - profile[k-1][0])) : profile[0][1]
    const far = hypot(p[0], z), push = max(0, r + out + 5 - far)*(1 - ease(up, high, high + 75))*ease(up, profile[0][0] - 110, profile[0][0])*ease(f, 0, 3)*(1 - ease(f, STEPS - 3, STEPS))
    // A band round the neck keeps it from spreading over the shoulders.
    return gathered ? [p[0]*(1 + .35*push/far), p[1], p[2] - push*max(.5, -z/far)] : [p[0]*(1 + push/far), p[1], p[2] + z*push/far]
  }
  return { cover: [...shirt.map(t => t.map(p => add(p, unit(sub(p, chest)), 12))), ...collar], lean }
}

/** Triangles of a shirt, in millimetres with the eyes at 0, moved out to where a tail lies on the hood. `top` is the highest place of the shirt. */
function overHood(shirt, top) {
  const all = shirt.flat(), ring = all.filter(p => p[1] > top - 30), middle = (min(...ring.map(p => p[2])) + max(...ring.map(p => p[2])))/2
  const rim = max(...ring.map(p => abs(p[0])))
  return shirt.map(t => t.map(([x, y, z]) => {
    const a = abs(Math.atan2(x, z - middle)), roll = ease(a, .4, 1.5)*(1 - ease(hypot(x, z - middle) - rim, 25, 55)), bag = ease(a, 1.5, 2.1)*(1 - ease(top - y, 125, 175))*(1 - ease(abs(x), 75, 110))
    return [x, y + 50*roll, z - 64*bag]
  }))
}

/**
 * The hair of one head. skin and shirt are lists of triangles in local millimetres.
 * length scales how far it hangs and stands off the head, from about .5 to 1.3.
 * jacket is the cut of one worn over the shirt: long hair lies outside it and its collar. gathered is for
 * headphones round the neck, which hold that hair together.
 * seed gives the hairline its own height, point and bays. 0 is the even one.
 * grid is the length that decides how many rows hanging hair gets. Keep it the same and every length has the same mesh, to morph between.
 * Returns position, uv, tones and index, or null for a shaved head.
 */
export function growHair(name, head) { return drain(growHairSteps(name, head)) }

/** The same hair in steps. It yields wherever `spent()` is true. */
export function* growHairSteps(name, { skin, shirt, hood, jacket = 'none', gathered = false, age, figure, seed = 0, detail = 'high', length = 1, grid = length, hat }, spent = never) {
  const cut = hairStyles[name]
  if (!cut) return null
  const style = length === 1 ? cut : { ...cut, top: cut.top*length, front: cut.front*length, sides: cut.sides*length, fall: cut.fall && { ...cut.fall, length: cut.fall.length*length } }
  const { fall, knot, curls, bare, clipped } = style, sheet = new Sheet(spent), fine = detail === 'high', room = detail === 'room'
  // Full hair, low hair on a full figure, and low detail for the entire figure.
  const samples = (high, low, distant) => fine ? high : room ? distant : low
  const all = skin.flat(), back = min(...all.filter(p => p[1] > 20).map(p => p[2])), front = max(...all.filter(p => p[1] > 40).map(p => p[2]))
  const centre = [0, 13, (back + front)/2], skull = yield* radii(skin.filter(t => t.some(p => p[1] > -110)), centre, false, spent)
  const way = (a, arc) => unit([78*sin(a)*sin(arc), 108*cos(arc), 98*cos(a)*sin(arc)])
  const onSkin = (a, arc) => { const d = way(a, arc); return add(centre, d, skull(d)) }
  // Where the hairline is, all the way round.
  const STEPS = 180, found = []
  for (let i = 0; i < STEPS; i++) {
    if (spent()) yield
    const a = i/STEPS*TAU
    let low = .45, high = 2.5
    for (let arc = low; arc < high; arc += .05) if (insideLine(onSkin(a, arc), style.line, { age, figure, seed }) < 0) { high = arc; low = arc - .05 }
    for (let n = 0; n < 6; n++) { const m = (low + high)/2; if (insideLine(onSkin(a, m), style.line, { age, figure, seed }) < 0) high = m; else low = m }
    found.push(high)
  }
  // A soft line, but for the notch over the ear.
  const edges = found.map((_, i) => [1, 2, 3, 4, 3, 2, 1].reduce((sum, w, k) => sum + w*found[(i + k - 3 + STEPS) % STEPS], 0)/16)
  const edge = a => { const f = ((a/TAU) % 1 + 1) % 1*STEPS, i = Math.floor(f); return mix(edges[i % STEPS], edges[(i + 1) % STEPS], f - i) }
  const thick = (a, arc) => {
    const ahead = max(0, cos(a)), full = mix(style.top, style.sides, ease(arc, .55, 1.2)) + (style.front - style.top)*ahead*ahead*exp(-(((arc - .62)/.3)**2))
    const inside = max(0, edge(a) - arc)*95, p = way(a, arc)
    const curl = curls ? curls.deep*min(1, 1.7*abs(noise(...p.map(v => v*100/curls.size))) + .3*abs(noise(...p.map(v => v*200/curls.size + 7)))) : 0
    const wave = clipped || curls || bare ? 0 : (1.3*cos(7*a + 1.3 + arc*3) + 1.0*cos(17*a + .4 + arc*5))*(style.line === 'tied' ? .35 : .9)
    return (full + curl + wave*min(1, full/12))*clamp(inside/(clipped ? 7 : 6 + full))**.6
  }
  const lock = (a, arc, lift = 0) => { const d = way(a, arc); return add(centre, d, skull(d) + thick(a, arc) + lift) }
  // Hair with a parting falls from it, over the body of the hair, which then lies lower.
  const hangs = fall?.kind === 'sheet', draped = hangs && style.part !== undefined && !knot

  // The body of the hair, down to a frayed edge on the skin.
  const begin = bare ? bare.from : 0, cols = samples(curls ? 108 : 88, 48, 28), rows = samples(curls ? 32 : 21, 13, 8)
  // Cut close, the few wide faces of low detail would pass through the skull between their corners.
  const clear = room ? 1.1*max(0, 5.2 - style.sides) : 0
  yield* sheet.patch(cols, rows, (u, v) => {
    const a = begin + u*(TAU - 2*begin), end = edge(a) + .014*sin(31*a), start = bare ? bareTo(bare, a, end) : .0001, arc = mix(start, end, v)
    const lift = bare ? mix(-4, .4, ease(v, 0, .25)) : v > .97 ? -.1 : .3 + clear - (draped ? .5*thick(a, arc) : 0)
    const deep = curls ? .5 + .6*clamp((thick(a, arc) - mix(style.top, style.sides, ease(arc, .55, 1.2)))/curls.deep) : .84 + .05*cos(9*a + 4*arc)
    return [...lock(a, arc, lift), deep, max((draped ? .2 : .59)*ease(v, .86, 1), bare ? .6*(1 - ease(v, 0, .22)) : 0)]
  }, (u, v) => [u*9 + .04*sin(v*4), .08 + .58*v + .32*ease(v, .91, 1)])

  // Thin, curved hairs begin under the last row of dense hair. Unequal tips
  // leave the scalp visible between them, all the way round to the nape.
  const fringe = samples(280, 86, 26)
  for (let i = 0; i < fringe; i++) {
    const a = begin + (i + jitter(i, 12))/fringe*(TAU - 2*begin)
    const length = (.018 + .065*jitter(i, 13))*(clipped ? .6 : 1)
    const drift = (.05 + .09*jitter(i, 14))*(style.line === 'tied' ? -sin(a + .3) : -.6)
    const width = (.005 + .015*jitter(i, 15))*(fine ? 1 : 1.8), shift = jitter(i, 16)
    yield* sheet.patch(1, fine ? 4 : 2, (u, v) => {
      const t = a + drift*(v*v - .5)*(clipped ? .25 : 1) + (u - .5)*width*(1 - .95*v)
      const down = mix(edge(t), edge(a), v) + length*(v - .48) - .065*(1 - v)
      return [...lock(t, down, .26 + 1.2*sin(PI*v)), .74 + .4*shift, (draped ? .5 : 1)*(.54 + .32*shift)*ease(v, 0, .9)]
    }, (u, v) => [shift + .03*u, .25 + .65*v])
  }

  // Corkscrews stand clear of the undercoat. Keep the final curl above the eyes.
  if (curls) {
    const turns = samples(214, 60, 18)
    for (let i = 0; i < turns; i++) {
      const a = i*2.39996, arc = edge(a)*Math.sqrt((i + .5)/turns)
      const r = curls.size*(.28 + .36*jitter(i, 9))/100, start = TAU*jitter(i, 8)
      yield* sheet.patch(fine ? 2 : 1, fine ? 12 : 6, (u, v) => {
        const angle = start + TAU*(.56 + .4*jitter(i, 2))*v, bend = r*(1 + .83*(u - .5)*(1 - .94*v*v))
        const t = a + bend*cos(angle)/max(.2, sin(arc)), down = min(edge(t) - .006, arc + bend*sin(angle) + r*v*.7)
        const lift = -1.6 + (4 + 4*jitter(i, 5))*sin(PI*v) + 1.6*sin(PI*u)
        return [...lock(t, down, lift), .59 + .51*sin(PI*u) + .18*cos(angle)]
      }, (u, v) => [.1*u + i*.27, .12 + .88*v])
    }
  }

  // A few fine strands bow out beyond the combed silhouette and tuck back in.
  if (fine && !clipped && !bare) {
    for (let i = 0; i < 128; i++) {
      const shift = jitter(i, 10), path = curls ? v => [i*2.39996 + .3*v, edge(i*2.39996)*(.3 + .6*v)] : combed(style, i, 128, edge), from = .1 + .35*jitter(i, 2), drift = .10*(jitter(i, 3) - .5)
      yield* sheet.patch(1, 7, (u, v) => {
        const [a, down] = path(from + (.35 + .2*shift)*v), arc = min(edge(a) - .01, down)
        return [...lock(a + drift*v*v + .0042*(u - .5)*(1 - .6*v)/max(.3, sin(arc)), arc, (1.5 + 4.5*jitter(i, 4)**2)*sin(PI*v) + 1.5), .88 + .25*shift]
      }, (u, v) => [shift + .02*u, .05 + .84*v])
    }
  }

  // Locks laid over it as the hair is combed.
  const count = clipped || curls || draped ? 0 : bare ? samples(32, 12, 5) : samples(96, 38, 14)
  for (let i = 0; i < count; i++) {
    const path = combed(style, i, count, edge), rise = (2 + 6*jitter(i, 1))*(bare || style.line === 'tied' ? .5 : min(1, style.top/14)), shift = jitter(i, 6), tone = .86 + .22*jitter(i, 7)
    const wide = .10 + .14*jitter(i, 8), loose = !bare && !style.back && style.line !== 'tied' && style.part === undefined && !style.fringe && !knot
    yield* sheet.patch(samples(3, 2, 1), samples(11, 6, 4), (u, v) => {
      const [a, down] = path(v), at = a + (u - .5)*wide*(1 - .94*v**2)/max(.3, sin(down))
      // Its roots follow the hairline over the whole width of the lock.
      const line = bare ? bareTo(bare, at, edge(at)) - bareTo(bare, a, edge(a)) : path.rooted ? clamp(edge(at) - edge(a), -.25, .25) : 0
      // Roots keep to the hairline, and in front the tips of hair that falls forward pass it.
      const reach = path.rooted ? mix(-.004 - .03*jitter(i, 17), -.05, ease(v, .05, .4)) : loose ? mix(-.05 + .03*jitter(i, 17), .04 + .15*jitter(i, 18), ease(cos(at), .45, .8)) : -.08 + .055*jitter(i, 17), arc = min(down + line*(1 - v)**2, edge(at) + reach)
      return [...lock(at, arc, (sin(PI*min(1, v + .08))*rise + .6)*sin(PI*(.12 + .76*u)) + (loose ? 3.5*ease(cos(at), .5, .85)*ease(v, .45, .8) : 0) - (bare ? 5*(1 - ease(v, 0, .3)) + 3*(1 - ease(abs(atan2(sin(at), cos(at))) - bare.from, 0, .12)) : .5*(1 - v))), tone*(.66 + .54*sin(PI*u))]
    }, (u, v) => [shift + .16*u, style.line === 'tied' || path.rooted ? mix(.97, .1, min(1, v*2.2)) : mix(.12, 1, v)])
  }
  if (style.fringe) {
    const line = edge(0)
    const over = (a, arc, lift) => { const d = way(a, arc), inside = min(arc, edge(a) - .12); return add(centre, d, skull(d) + thick(a, inside)*mix(1, .25, ease(arc, inside, line + .25)) + lift + (draped ? 6*ease(arc, .48, .68) - 1 : 0)) }
    const blunt = style.fringe === 'straight'
    // A thin undercoat, and over it locks that end each at its own length. Neighbours lean together.
    yield* sheet.patch(samples(24, 10, 8), samples(8, 4, 3), (u, v) => {
      const [a, arc, lift] = fringeAt(style.fringe, .03 + .94*u, v*(blunt ? .93 : .74 + .1*sin(17*u)), line)
      return [...over(a, arc, lift*.6), .74 + .1*abs(sin(9*PI*u))]
    }, (u, v) => [2.5*u + .07*sin(v*5), .08 + .5*v + .42*ease(v, .5, 1)])
    const tufts = samples(30, 10, 6)
    for (let i = 0; i < tufts; i++) {
      const at = (i + .5 + .7*(jitter(i, 41) - .5))/tufts, half = (.5 + .8*jitter(i, 42)**2)/tufts, long = blunt ? .93 + .055*jitter(i, 43) : .74 + .22*jitter(i, 43) + .16*abs(noise(at*5, 2.5, seed*.7))
      const lean = (blunt ? .03 : .22)*noise(at*6, 7.5, seed*.7) + (jitter(i, 44) - .5)*(blunt ? .025 : .09), curve = (blunt ? .004 : .018)*(jitter(i, 48) - .5), rise = .6 + 2.2*jitter(i, 45), shift = jitter(i, 46), tone = .84 + .22*jitter(i, 47)
      yield* sheet.patch(samples(3, 2, 1), samples(9, 5, 4), (u, v) => {
        const [a, arc, lift] = fringeAt(style.fringe, clamp(at + lean*v*v + curve*sin(TAU*v) + (u - .5)*2*half*(1 - (blunt ? .35 : .9)*v**2)), v*long, line)
        return [...over(a, arc, lift + .5 + rise*sin(PI*u)*(1 - .5*v)), tone*(.68 + .5*sin(PI*u))]
      }, (u, v) => [shift + .16*u, .08 + .5*v + .42*ease(v, .6, 1)])
    }
  }

  Object.assign(sheet, { centre, round: [[0, curls ? 0 : sheet.tones.length]] })
  if (knot) {
    const middle = lock(PI, knot.arc, knot.size[2]*.45), out = way(PI, knot.arc), [rx, ry, rz] = knot.size, up = unit(cross(out, [1, 0, 0]))
    // Wind the locks around a darker core. Their ends tuck under the next turn.
    const wrap = (a, p, lift) => {
      const coil = sin(3*a + 7*p), r = (.94 + .06*coil)*cos(p)
      const x = (rx + lift)*r*sin(a), y = (ry + lift)*r*cos(a), z = (rz + lift)*(.95 + .05*coil)*sin(p)
      return middle.map((m, k) => m + (k ? 0 : x) + up[k]*y + out[k]*z)
    }
    yield* sheet.patch(samples(36, 20, 14), samples(22, 12, 7), (u, v) =>
      [...wrap(TAU*u, PI*(v - .5), 0), .76], (u, v) => [2*v + 3*u, .1 + .4*u])
    const loops = samples(38, 10, 4), messy = knot.messy && !room
    for (let i = 0; i < loops; i++) {
      const shift = jitter(i, 1), loose = fine && i%4 === 1
      yield* sheet.patch(loose ? 1 : room ? 2 : 3, samples(20, 10, 6), (u, v) => {
        const a = TAU*(i/loops - v*(.73 + .33*shift)), p = PI*(v - .5)*(messy ? .55 + .45*jitter(i, 2) : 1) + (messy ? .7*(jitter(i, 3) - .5)*sin(PI*v) : 0) + (u - .5)*(loose ? .021 : messy ? .36 : .28)*sin(PI*v)
        const lift = sin(PI*v)*((loose ? 8 : 2 + 3*sin(PI*u)) + 3*shift + (messy ? 13*jitter(i, 4)**2 : 0)) - 1
        return [...wrap(a, p, lift), .72 + .37*sin(PI*u) + .25*shift]
      }, (u, v) => [shift + (loose ? .02 : .12)*u, .1 + .9*v])
    }
  }
  if (style.wisps) {
    // Strands that have slipped out of hair that is put up: a few curl down beside the face, and short ones at the nape.
    const sets = [...[-1, 1].flatMap(side => Array.from({ length: style.wisps }, (_, i) => [side*(.98 + .13*i + .05*jitter(i, side + 51)), (64 + 62*jitter(i, side + 53))*(i || style.wisps === 1 ? .8 : 1.25)*length])),
      ...Array.from({ length: room ? 0 : 2 + style.wisps }, (_, i) => [PI + 1.1*((i + .5)/(2 + style.wisps) - .5), (15 + 17*jitter(i, 55))*length])]
    for (const [i, [a, long]] of sets.entries()) for (let k = 0; k < samples(5, 1, 1); k++) {
      const face = i < 2*style.wisps, own = a + .07*(jitter(9*i + k, 56) - .5), root = edge(own) - .09, turn = TAU*jitter(i, 57), reach = long*(.75 + .35*jitter(9*i + k, 58)), wide = (room ? 5 : fine ? 2.6 : 4)*(face ? .8 + .7*jitter(9*i + k, 59) : .5), shift = jitter(9*i + k, 60)
      yield* sheet.patch(1, samples(14, 8, 4), (u, v) => {
        // Over the skin to where it lets go, and from there straight down in an open curl.
        const gone = reach*v, over = max(0, (face ? 1.22 : root + .12) - root)*100, arc = root + min(gone, over)/100, down = max(0, gone - over), bow = ease(v, 0, .35)
        const d = way(own, arc), p = add(centre, d, skull(d) + 2 + (face ? 7 : 3)*sin(PI*min(1, v*1.4)) + 4*bow)
        const curl = 6*ease(v, .25, .8)*(face ? 1 : .6), phase = turn + 3.4*v + .35*k
        const x = p[0] + sin(own)*curl*sin(phase) + cos(own)*curl*cos(phase) + cos(own)*(u - .5)*wide*(1 - .8*v*v), y = p[1] - down, z = p[2] + cos(own)*curl*sin(phase) - sin(own)*curl*cos(phase) - sin(own)*(u - .5)*wide*(1 - .8*v*v)
        // Never through the cheek or the neck.
        const q = sub([x, y, z], centre), least = y > -105 ? skull(q) + 1.5 : 0, far = hypot(...q)
        return [...(far < least ? add(centre, q, least/far) : [x, y, z]), .9 + .25*shift]
      }, (u, v) => [shift + .05*u, .08 + .86*v])
    }
  }
  if (fall) {
    // What hangs is walked down strand by strand. Each step keeps its length and never enters the clothes.
    const low = shirt.flat(), chest = [0, max(...low.filter(p => abs(p[0]) > 90).map(p => p[1])) - 130, low.reduce((s, p) => s + p[2], 0)/low.length]
    const { cover: outer, lean } = jacket === 'none' ? { cover: shirt } : overJacket(shirt, jacket, chest, gathered), cover = hood && !hangs ? overHood(outer, hood) : outer
    const under = [...cover, ...skin.filter(t => t.every(p => p[1] < -128 && p[1] > -260 && abs(p[0]) < 90))].filter(t => t.every(p => abs(p[0]) < 205 && p[1] > -620))
    const reach = yield* radii(under, chest, true, spent)
    const outside = (p, gap) => { const d = sub(p, chest), r = hypot(...d), least = reach(d); return least && r < least + gap ? add(chest, d, (least + gap)/r) : p }
    // Hair in front of the ears comes to rest on the chest, straight ahead of where it hangs.
    const before = (p, gap) => {
      let q = p
      for (let k = 0; k < 5; k++) { const d = sub(q, chest), least = reach(d), short = least && least + gap - hypot(...d); if (!(short > .1)) break; q = [q[0], q[1], q[2] + 1.2*short] }
      return q
    }
    // Hair that meets the shoulder slides back off it.
    const settle = (line, gap, slide = 0, clear = outside) => {
      const hung = [...line]
      let touched = false
      for (let j = 1; j < line.length; j++) {
        const long = hypot(...sub(hung[j], hung[j-1])), step = add(sub(hung[j], hung[j-1]), touched && line[j-1][2] > chest[2] - 70 ? [0, 0, slide] : [0, 0, 0], long)
        let next = add(line[j-1], unit(step), long)
        if (next[1] < -80) for (let k = 0; k < 3; k++) next = add(line[j-1], unit(sub(clear(next, gap(j)), line[j-1])), long)
        touched = hypot(...sub(next, hung[j])) > 2
        line[j] = next[1] < -80 ? clear(next, gap(j)) : next
      }
      return line
    }
    if (hangs) {
      const ROOT = .5, FREE = 1.3, from = fall.from, long = u => {
        const side = min(u, 1 - u)*2
        const own = fall.length*mix(fall.front ?? 1, 1, ease(side, .1, .6))
        // Loose hair goes down inside a hood that lies on the back.
        return hood ? min(own, lock(from + u*(TAU - 2*from), FREE, 0)[1] - hood + 42) : own
      }
      const hang = (u, v, far, share, whole) => {
        const a = from + u*(TAU - 2*from), over = 108*(FREE - ROOT), gone = (long(u)*share + over)*v, down = gone - over
        const off = mix(-2, 4.5, ease(min(FREE, ROOT + gone/108), .7, 1.2)) + far
        if (draped) return drape(a, v, far, share, whole)
        if (down <= 0) return lock(a, ROOT + gone/108, off)
        // Each part of the hair waves in its own time, in and out and from side to side, so that the two halves never mirror each other.
        // Headphones round the neck keep it from swaying sideways.
        const [swing, waves] = fall.wave ?? [1.5, 1], turn = TAU*waves*v*share + 1.3*sin(5*a + 1) + 2.4*noise(a*1.7, 4.5, seed*.7), free = swing*ease(v, .15, .55)
        const wave = free*sin(turn), sway = (gathered ? 0 : fall.wave ? .9 : .4)*free*sin(turn + 1.9)
        // Off the skull and in under the jaw and the nape. Long hair is swept behind the shoulders.
        const swept = ease(fall.length, 130, 240)*ease(down, 25, 150), to = PI + (a - PI)*(1 - .46*swept), top = lock(to, FREE, off)
        const belly = .035*sin(PI*clamp(down/120)), x = 1 + belly - .17*ease(down, 50, 230), z = 1 + belly*.6 - .24*ease(down, 40, 170)
        return [centre[0] + (top[0] - centre[0])*x + wave*sin(to) + sway*cos(to), top[1] - down, centre[2] + (top[2] - centre[2])*z + wave*cos(to) - sway*sin(to) - .05*down]
      }
      // Hair with a parting grows out of it, the front from the hairline and the back from the crown. It rises at the root,
      // sweeps over the temple and falls beside the face. In front of the ears it may lie before the shoulder.
      const ways = new Map(), body = style.sides*.8 + 2
      const wayOf = a => {
        const known = ways.get(a)
        if (known) return known
        const s = a > PI ? a - TAU : a, side = Math.sign(s - style.part) || 1, back = ease(abs(s), from, 2.2)
        const root = [style.part + side*.02, mix(edge(style.part) - .015, .1, back)], bend = [mix(style.part, s, mix(.6, .9, back)), mix(edge(style.part) + .07, .55, back)]
        const [p, q, t] = [root, bend, [s, FREE]].map(onSkull), at = v => unit(p.map((x, k) => x*(1-v)**2 + q[k]*2*v*(1-v) + t[k]*v*v))
        let over = 0
        for (let i = 1, last = at(0); i <= 8; i++) { const d = at(i/8); over += 108*Math.acos(clamp(dot(last, d), -1, 1)); last = d }
        const found = { s, back, over, at }
        ways.set(a, found)
        return found
      }
      const drape = (a, v, far, share, whole) => {
        // A lock goes before or behind the shoulder as a whole. The layer inside ends above it, where the two part.
        const { s, back, over, at } = wayOf(a), u = (a - from)/(TAU - 2*from), own = long(u), aside = abs(whole === undefined ? s : whole > PI ? whole - TAU : whole)
        const gone = (min(own, whole === undefined && !gathered ? mix(own, 130, bump(aside - 1.53, .3)) : own)*share + over)*v, down = gone - over
        const d = at(clamp(gone/over)), turn = atan2(d[0], d[2]), arc = Math.acos(clamp(d[1], -1, 1)), on = clamp(gone/over)
        const inside = min(arc, edge(turn) - .14), puff = (style.rise ?? 5)*sin(PI*min(1, on*1.25))*(1 - .6*back)
        // The foremost hair lies close to the forehead and the temple, and the rest builds up behind it.
        const close = mix(.15, 1, ease(abs(s), from, from + .5)), stand = (max(thick(turn, inside), body*ease(on, 0, .18)) + puff)*close + mix(.8, 1.8 + 2.7*close, ease(on, .1, .6)) + far*close
        const w = way(turn, arc), top = add(centre, w, skull(w) + stand)
        if (down <= 0) return top
        const [swing, waves] = fall.wave ?? [1.5, 1], phase = TAU*waves*v*share + 1.3*sin(5*a + 1) + 2.4*noise(a*1.7, 4.5, seed*.7), free = swing*(gathered ? .5 : 1)*ease(v, .2, .6)
        const wave = free*sin(phase), sway = (gathered ? 0 : fall.wave ? .9 : .4)*free*sin(phase + 1.9)
        const near = gathered ? 0 : bump(aside - 1.53, .5), swept = ease(fall.length, 190, 260)*(gathered ? ease(down, 10, 110) : ease(down, mix(25, 125, near), mix(150, 240, near))), ahead = gathered ? 0 : whole === undefined ? 1 - ease(aside, 1.48, 1.58) : +(aside < 1.53)
        // Long hair parts over the shoulder: some goes before it and the rest behind.
        const to = PI + (a - PI)*(1 - (gathered ? .68 : mix(.46, .52, near))*swept*(1 - ahead)) - Math.sign(s)*.3*swept*ahead*ease(aside, .95, 1.5), w2 = way(to, FREE), base = add(centre, w2, skull(w2) + stand)
        const belly = .035*sin(PI*clamp(down/120)), x = 1 + belly - (gathered ? .24 : mix(.17, .06, ahead))*ease(down, 50, 230), z = 1 + belly*.6 - .24*ease(down, 40, 170)*(1 - ahead)
        return [centre[0] + (base[0] - centre[0])*x + wave*sin(to) + sway*cos(to), base[1] - down, centre[2] + (base[2] - centre[2])*z + wave*cos(to) - sway*sin(to) - .05*down*(1 - ahead)]
      }
      // End the underlayer sooner than the outer locks. Each lock narrows
      // along its own wave and settles on the garment, including fine strays.
      const rows = max(room ? 5 : 8, Math.round((cut.fall.length*grid + 90)/samples(13, 25, 40)))
      const lay = function* (across, middle, half, far, share, tone, shift) {
        const base = across > 3, loose = !base && half < .01
        const lines = []
        for (let i = 0; i <= across; i++) {
          if (spent()) yield
          // A stray is one path with two edges, so that it cannot open where it meets the shoulder.
          if (loose && i) { lines.push(lines[0].map(([x, y, z], j) => [x + .5*(1 - j/rows), y, z + .3*(1 - j/rows)])); continue }
          const s = i/across, crest = base || loose ? 1 : across === 1 ? .6 : sin(PI*s)
          const line = Array.from({ length: rows + 1 }, (_, j) => {
            const v = j/rows, weight = ease(v, .1, .6)
            const drift = (.004 + .011*shift)*weight*sin(v*10 + shift*TAU)
            const at = base ? s : middle + drift + (s - .5)*half*2*(1 - (draped ? .7 : .95)*ease(v, draped ? .6 : .48, 1))
            const lift = base ? (fine ? -6 : -2)*ease(v, .25, .55) : far*(loose && gathered ? .3 : 1)*(.45 + .55*crest)*sin(PI*v) - (loose ? 2 : 0)
            const p = hang(draped ? clamp(at) : at, v, lift, share, base ? undefined : from + middle*(TAU - 2*from))
            return lean ? lean(p) : p
          })
          // Fair the kinks where a lock leaves the scalp or turns to
          // meet a shoulder. Settle again outside any contact surface.
          const smooth = line.map((p, j) => j === 0 || j === rows ? p :
            lerp(p, lerp(line[j-1], line[j+1], .5), .55))
          const a = from + (base ? s : middle)*(TAU - 2*from), front = draped && !gathered && cos(a) > cos(1.53)
          lines.push(settle(smooth, j => 3 + far*crest*sin(PI*j/rows), front ? 0 : -1.1, front ? before : outside))
        }
        const pointAt = (s, v) => lines[Math.round(s*across)][Math.round(v*rows)]
        yield* sheet.patch(across, rows, (s, v) => {
          const point = pointAt(s, v)
          // Every lock catches the light in its own places, and the worn ends are paler.
          const gleam = base ? 1 : (.93 + .16*v)*(1 + .09*noise(v*6 + shift*40, shift*90, 1.5))
          // The layer inside gets little light where it hangs free above the shoulders. At low detail it also fills the gaps between the locks.
          return [...point, tone*gleam*(base ? mix(1, fine ? .6 : .9, ease(v, .2, .5)*(1 - .8*ease(-point[1], 105, 150))) : loose ? 1 : across === 1 ? .9 : .56 + .6*sin(PI*s))]
        }, (s, v) => [shift + (base ? 4 : loose ? .03 : .22)*s, base && fine && v > .2 && v < .78 && pointAt(s, v)[1] > -125 ? .5*DEEP : .08 + .51*v + .41*ease(v, .72, 1)])
      }
      const hung = sheet.tones.length
      yield* lay(samples(54, 26, 14), 0, 0, 0, .79, .69, 0)
      const locks = samples(draped ? 56 : 40, draped ? 26 : 22, draped ? 11 : 9)
      for (let i = 0; i < locks; i++) {
        const middle = (i + .5 + .55*(jitter(i, 12) - .5))/locks
        const half = (draped ? 1.15 + .6*jitter(i, 13) : .72 + .5*jitter(i, 13))/locks
        yield* lay(samples(3, 2, 1), middle, half, (4 + 11*jitter(i, 14))*(draped && gathered ? .4 : 1), .78 + .3*jitter(i, 15), .84 + .38*jitter(i, 16), jitter(i, 17))
        if (fine) yield* lay(1, middle, .0013, 10 + 9*jitter(i, 4), .79 + .29*jitter(i, 8), 1.08, jitter(i, 7))
      }
      sheet.round.push([hung, sheet.tones.length])
    } else {
      const rows = fall.plait ? samples(60, 42, 20) : samples(36, 18, 10), step = fall.length/rows, root = lock(fall.a, fall.arc, 2), line = [root]
      let heading = unit(fall.leaves)
      for (let j = 1; j <= rows; j++) { heading = unit(lerp(heading, [0, -1, 0], clamp(step/42)*.8)); line.push(add(line[j-1], heading, step)) }
      const ring = (v, a) => {
        const [w, t] = fall.size, end = 1 - ease(v, fall.plait ? .9 : .55, 1)*(fall.plait ? .75 : .88)
        if (!fall.plait) { const swell = .42 + .58*ease(v, 0, .2); return [w*swell*end, t*swell*end, .80 + .24*abs(sin(4*a + 5*v))] }
        // Three strands over each other: a bulge to one side, then to the other.
        const k = 15*v, bulge = abs(sin(PI*k/2)), tie = 1 - .55*bump(v - .88, .022)
        return [w*(.76 + .3*bulge)*end*tie, t*(.8 + .25*bulge)*end*tie, .62 + .46*abs(sin(PI*k/2 + .9*sin(a)))]
      }
      const sway = v => fall.plait ? 3.5*sin(PI*15*v/2) : (fall.wave?.[0] ?? 0)*ease(v, .1, .5)*sin(TAU*(fall.wave?.[1] ?? 0)*v + 1)
      settle(line, j => 3 + ring(j/rows, 0)[1])
      // Keep the decorative strands and their core together when dressing the neck.
      sheet.tail = Array.from({ length: rows + 1 }, () => [])
      const tail = (u, v, size, tone) => {
        const j = Math.round(v*rows), along = unit(sub(line[min(rows, j + 1)], line[max(0, j - 1)])), off = unit(sub(line[j], [chest[0], mix(line[j][1], chest[1], .35), chest[2]]))
        sheet.tail[j].push(sheet.tones.length)
        const side = unit(cross(along, off)), out = cross(side, along), a = TAU*u, [w, t, shade] = ring(v, a)
        const p = line[j].map((q, k) => q + side[k]*(w*size*sin(a) + sway(v)) + out[k]*t*size*cos(a))
        return [...(p[1] < -80 ? outside(p, 1.5) : p), shade*tone]
      }
      const cols = room ? 8 : fall.plait ? (fine ? 20 : 10) : (fine ? 28 : 14)
      yield* sheet.patch(cols, rows, (u, v) => tail(u, v, 1, 1), (u, v) => [2*u, fall.plait ? .1 + .5*(v*8 % 1) : mix(.05, .84, v)])
      if (fine) for (let i = 0; i < 24; i++) {
        const shift = jitter(i, 4), loose = fall.plait || i%3 === 1
        yield* sheet.patch(loose ? 1 : 2, rows, (u, v) => {
          const across = i/24 + (u - .5)*(loose ? .006 : .042)*(1 - v*v) + .03*sin(5*v + i)
          const size = .94 + sin(PI*v)*(.12 + .14*shift + (loose ? .1 : .12*sin(PI*u)))
          return tail(across, v, size, .87 + .31*shift)
        }, (u, v) => [shift + (loose ? .02 : .12)*u, .12 + .88*v])
      }
      // The band it is gathered in.
      const d = unit(fall.leaves), e = unit(cross(d, [1, 0, 0])), [w, t] = fall.size
      const from = sheet.tones.length
      yield* sheet.patch(fine ? 18 : 12, fine ? 6 : 4, (u, v) => { const r = .25*(w + t) + 3.5 + 3*cos(TAU*v), h = 6 + 5*sin(TAU*v), a = TAU*u; return [...root.map((q, k) => q + d[k]*h + r*((k ? 0 : cos(a)) + e[k]*sin(a))), 1] }, () => [.5, .1])
      sheet.band = [from, sheet.tones.length]
    }
  }
  // A host may already have an oval hat. Thin the locks against this
  // skull, then keep the band inside the hat. Free the ends below the rim.
  if (hat) {
    const { width, depth, top, rim, z = centre[2] } = hat
    if (![width, depth, top, rim, z].every(Number.isFinite) || width <= 0 || depth <= 0 || top <= rim) throw RangeError('Check hat dimensions')
    for (let i = 0; i < sheet.position.length; i += 3) {
      if (!(i % 192) && spent()) yield
      const p = sheet.position.slice(i, i + 3), d = sub(p, centre)
      const r = hypot(...d), layer = r && skull(d) + 3
      const f = ease(p[1], min(rim - 42, -54), rim)
      if (!f) continue
      const q = Number.isFinite(layer) && layer < r ? add(centre, d, layer/r) : p
      const scale = 1/max(1, hypot(2*q[0]/width, 2*(q[2] - z)/depth))
      const limited = [q[0]*scale, min(top, q[1]), z + (q[2] - z)*scale]
      for (let j = 0; j < 3; j++) sheet.position[i + j] = mix(p[j], limited[j], f)
    }
  }
  return sheet
}

/** At low detail a lock is one flat strip, and light would fall on each as on a board. This turns its normals toward the round of the whole hair. */
export function* roundSteps({ position, centre, round }, normals, spent = never) {
  for (const [from, to] of round) for (let i = 3*from; i < 3*to; i += 3) {
    if (!(i % 768) && spent()) yield
    const n = normals.subarray(i, i + 3), [x, y, z] = sub(position.slice(i, i + 3), centre), out = unit([x, max(0, y), z]), side = dot([...n], out) < 0 ? -1 : 1
    n.set(unit([...n].map((v, k) => mix(v, side*out[k], .7))))
  }
  return normals
}

const fullBeard = { cheeks: 1, chin: 1, lip: 1, length: 13, paint: .95, stands: 1 }

/** Beards by how much of each part of the face they cover, and how long the hair is in millimetres. */
export const beardStyles = {
  none: null,
  stubble: { cheeks: 1, chin: 1, lip: 1, length: 0, paint: .42 },
  moustache: { cheeks: 0, chin: 0, lip: 1, length: 7, paint: .8 },
  'trimmed-moustache': { lip: 1, length: 6, paint: .76, comb: { end: .52, height: .122, turn: .064 } },
  pencil: { lip: 1, length: 4, paint: .68, comb: { end: .405, height: .049, turn: .014 } },
  handlebar: { lip: 1, length: 9, paint: .82, comb: { end: .61, height: .14, turn: .205 } },
  goatee: { cheeks: 0, chin: 1, lip: 1, length: 9, paint: .8 },
  short: { cheeks: 1, chin: 1, lip: 1, length: 6, paint: .82 },
  full: fullBeard,
  'full-no-moustache': { ...fullBeard, lip: 0, pattern: fullBeard }
}
export const along = (knots, x) => {
  if (x <= knots[0][0]) return knots[0][1]
  for (let i = 1; i < knots.length; i++) if (x <= knots[i][0]) return mix(knots[i-1][1], knots[i][1], (x - knots[i-1][0])/(knots[i][0] - knots[i-1][0]))
  return knots.at(-1)[1]
}
// Distances between the pupils: d out from the middle and up from the eyes. z in millimetres
// from the eyes. The mouth's corner and seam come from the head itself.
const beardTop = [[0, -.22], [.2, -.20], [.34, -.12], [.43, -.03], [.52, .07], [.62, .10], [.76, .06], [.88, .16], [.97, .36], [1.04, .68], [1.1, 1.04], [1.16, 1.34]]
const beardSoft = [[0, .03], [.4, .04], [.62, .09], [.9, .17], [1.1, .2]]
export const lipTop = [[0, .36], [.12, .355], [.3, .325], [.45, .25], [.6, .14]], lipLow = [[0, .10], [.2, .105], [.32, .07], [.42, 0], [.5, -.14]]
// A combed moustache clears the two peaks of the upper lip, narrows at
// the corners and turns up. The roots and their shade share this outline.
export function combBand({ end, height, turn }, d) {
  const lower = .18 + .011*bump(d - .09, .058) - .1*ease(d, .108, .39) + turn*clamp((d - .36)/(end - .36))**2
  const span = height*(.44 + .56*ease(d, 0, .125))*(1 - .94*ease(d, .255, end))
  return [lower, span]
}

/** How much of the skin at a place is beard and how much moustache, from 0 to 1. up is measured from the seam of the lips. */
export function beardAt(style, d, up, z) {
  if (style.comb) {
    if (d >= style.comb.end || up < .05 || up > .36) return [0, 0]
    const [low, span] = combBand(style.comb, d)
    return [0, ease(up - low, -.009, .021)*ease(low + span - up, -.01, .022)*ease(d, 0, .035)*(1 - ease(d, .32, style.comb.end))*ease(z, -18, 2)]
  }
  const lip = style.lip*ease(along(lipTop, d) - up, -.03, .06)*ease(up - along(lipLow, d), -.015, .03)*(1 - ease(d, .5, .64))*ease(z, -40, -20)
  const soft = along(beardSoft, d), grown = ease(along(beardTop, d) - up, -soft, soft), burn = mix(.5, 1, ease(-up, -.75, -.2))
  const side = burn*ease(z, -80, -62)*mix(.75, 1, ease(z, -66, -40)), down = 1 - ease(-up, .50, .80)*(1 - ease(z, -62, -36))
  const chin = (1 - ease(d, .34, .46))*ease(-up, .05, .12), cover = max(style.cheeks, style.chin*chin)
  return [grown*side*down*(1 - ease(-up, .98, 1.2))*cover, lip]
}

// A woman's brows are finer by two fifths, whatever the slider says. browAt widens by .45 a step.
const browsOf = o => ((1 + .45*o.brows)*(.6 + .4*o.figure) - 1)/.45

// How much of the skin at a place of the base shape is brow, from 0 to 1.
function browAt([x, y, z], eyeX, full, rise = 0) {
  const t = (Math.abs(x) - eyeX + 16)/40
  if (t < -.1 || t > 1.05 || z < -40) return 0
  const centre = 14.5 + 5*Math.sin(clamp(t)*Math.PI) - 4*t + rise
  const half = 3.5*(1 + .45*full)*(1 - .72*clamp(t)**2)
  return ease(half + .8 - Math.abs(y - centre), 0, 1.8)*ease(t, -.06, .14)*(1 - .5*ease(t, .7, 1))
}


// A portrait and a host's vertex colours use the same pigment and neck fade.
export function shadeUnder(o, skin, facialHair, eyeX, seam) {
  const beard = beardStyles[o.beard], brows = browsOf(o), silver = new Color(0xb5afa6)
  const ratios = Object.fromEntries(Object.entries(facialHair).map(([region, colour]) => {
    const tone = colour.clone().lerp(silver, .8*o.grey)
    return [region, ['r', 'g', 'b'].map(k => Math.min(1.25, tone[k]/(skin[k] || 1e-8)))]
  }))
  return (p, seed) => {
    let cover = .6*browAt(p, eyeX, brows, 4*o.browHeight), ratio = ratios.eyebrow
    if (beard) {
      const [cheek, lip] = beardAt(beard, Math.abs(p[0])/(2*eyeX), (p[1] - seam)/(2*eyeX), p[2]), grown = Math.max(cheek, lip)*ease(p[1], -127, -114) // The neck uses the lower rim, so the paint ends above it.
      // Cut hairs are dark points, each about half a millimetre.
      // A skin vertex can span several millimetres. Use the mean there
      // so adjacent faces do not interpolate dots into large blotches.
      const point = seed === undefined ? .34 + .66*.35 : jitter(seed, 3) < .34 ? 1 : .35
      const growth = o.detail === 'low' && !o.host ? .86 + .47*point : .8 + .2*point
      const shade = grown*beard.paint*(beard.length ? growth : point*1.25)
      if (shade > cover) {
        cover = shade
        ratio = lip > cheek ? ratios.moustache : ratios.beard
      }
    }
    // Vertex interpolation spreads short hairs across the whole triangle. The few
    // bundles of a light moustache need that to read as one.
    if (o.host && ratio !== ratios.beard && !(o.detail === 'low' && ratio === ratios.moustache)) cover *= .65
    return { cover, ratio }
  }
}

/** Head weight for a two-bone rig. The rest stays on the shoulders.
 * Heights are in mm from the eyes, with Lunden's transition as default. */
export const hairHold = (y, shoulder = -190, head = -70) => ease(y, shoulder, head)

/** Linear RGB for grown hair. The strand texture darkens the locks, so lift their
 * colour to match. Below strand width the scalp shows through. */
export function hairDye(hair, { colour, skin, band = colour, grey = 0 }) {
  if (colour == null || skin == null || !Number.isFinite(grey) || grey < 0 || grey > 1) throw RangeError('Check hair colours')
  return drain(dyeSteps(hair, { base: new Color(colour), band: new Color(band), skin: new Color(skin), grey }))
}

export function* dyeSteps(hair, { base, band, skin, grey, facialHair }, spent = never) {
  const silver = new Color(0xc4beb4), tie = hair.band
  return (yield* mapped(hair.tones, (tone, i) => {
    if (tie && i >= tie[0] && i < tie[1]) return [band.r, band.g, band.b]
    const strand = hair.regions && Math.floor(i/hair.strandSize)
    const colour = hair.regions ? facialHair[hair.regions[strand]] : base
    const c = colour.clone().lerp(silver, hair.regions ? jitter(hair.dyeOrder?.[strand] ?? strand, 91) < grey ? .9 : .25*grey : grey**1.4)
    c.multiplyScalar(tone*(hair.regions ? 1.15 : 1.35))
    if (hair.scalp?.[i]) c.lerp(skin, hair.scalp[i])
    return [c.r, c.g, c.b]
  }, spent)).flat()
}

// A narrow brow can pass between all three corners of a room-detail triangle.
// Keep the original roots and find the frontmost skin under each shifted point.
// These weights then follow the same triangle through every live expression.
function raisedRoot(patches, x, y) {
  let nearest = -Infinity, hit
  for (const [ids, a, b, c] of patches) {
    const det = (b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])
    if (det <= 1e-9) continue
    const v = ((x-a[0])*(c[1]-a[1]) - (y-a[1])*(c[0]-a[0]))/det
    const w = ((b[0]-a[0])*(y-a[1]) - (b[1]-a[1])*(x-a[0]))/det
    if (v < 0 || w < 0 || v + w > 1) continue
    const z = a[2]*(1-v-w) + b[2]*v + c[2]*w
    if (z > nearest) { nearest = z; hit = [ids, [1-v-w, v, w]] }
  }
  return hit
}

// Beard, moustache and brows, hair by hair. Each is rooted in the skin, lies the way it grows and ends in a point.
// The first of the faces decides where they grow. The others, a live face with each expression, only carry them along.
export function* bristleSteps(faces, index, { at, eyeX, seam, gridNormals }, o, spent = never, offset = 0, ratio = 1) {
  const beard = beardStyles[o.beard], out = { strandSize: o.detail === 'low' ? 3 : 5, position: [], normal: [], tones: [], index: [], roots: [], regions: [], moved: faces.slice(1).map(() => ({ position: [] })) }, cells = { beard: [], brow: [] }
  // Sample the original cut before shaving. Omitting its lip triangles
  // earlier would move the remaining roots and reassign their grey hairs.
  const pattern = beard?.pattern ?? beard
  if (beard?.pattern) out.dyeOrder = []
  let skipped = 0
  // On a grid every thickness has the hairs of the widest brow, so that one can turn into another. Those outside shrink to nothing.
  const full = browsOf(o), widest = gridNormals ? 1 : full
  const patches = [], lipPatches = [], rise = 4*o.browHeight
  const [{ points }] = faces, placeOn = points => i => [points[3*i], points[3*i+1], points[3*i+2]].map(v => v*1000/ratio), place = placeOn(points)
  for (let t = 0; t < index.length; t += 3) {
    if (!(t % 192) && spent()) yield
    const ids = [index[t], index[t+1], index[t+2]], home = [0, 1, 2].map(k => ids.reduce((s, i) => s + at[i - offset][k], 0)/3)
    if (rise && home[1] > 0 && home[1] < 42 && home[2] > -50) patches.push([ids, ...ids.map(i => at[i - offset])])
    if (home[1] < -135 || home[1] > 32 || home[2] < -92) continue
    const [a, b, c] = ids.map(gridNormals ? i => at[i] : place), n = cross(sub(b, a), sub(c, a)), area = Math.hypot(...n)/2
    const brow = Math.max(...ids.map(i => browAt(at[i - offset], eyeX, widest)))
    // A coarse host triangle can span the whole brow between its corners.
    const spansBrow = o.host && ids.some(i => at[i][1] > 6) && ids.some(i => at[i][1] < 26) && ids.some(i => at[i][2] > -40)
    if (brow > .02 || spansBrow) cells.brow.push([ids, area])
    if (beard?.comb) {
      if (home[1] > -90 && home[1] < -32 && home[2] > -35) lipPatches.push([ids, ...ids.map(i => at[i - offset])])
    } else if (beard?.length) {
      const cover = Math.max(...ids.map(i => { const p = at[i - offset]; return Math.max(...beardAt(pattern, Math.abs(p[0])/(2*eyeX), (p[1] - seam)/(2*eyeX), p[2])) }))
      if (cover > .04) cells.beard.push([ids, area])
    }
  }
  const grow = function* (list, every, salt, shape) {
    // At room distance the base colour still carries the growth pattern.
    const room = o.detail === 'low'
    // Vertex shading alone loses the fine points on the cheeks.
    // Group eight there as in Lunden, with finer bundles for the brows.
    const group = list === cells.brow ? (room ? 3 : 1) : o.together ?? (room ? (o.host ? 8 : beard.stands ? 16 : 12) : 1)
    every *= group
    let left = 0, n = 0
    for (const [cell, area] of list) for (left += area/every; left > 0; left--, n++) {
      if (!(n & 15) && spent()) yield
      let u = jitter(n, salt), v = jitter(n, salt + 1)
      if (u + v > 1) { u = 1 - u; v = 1 - v }
      let ids = cell, w = [1 - u - v, u, v]
      const blend = of => ids.reduce((s, i, k) => add(s, of(i), w[k]), [0, 0, 0]), home = blend(i => at[i - offset])
      const hair = shape(home, n)
      if (!hair) continue
      if (hair.region === 'moustache' && !beard.lip) { skipped++; continue }
      out.dyeOrder?.push(out.roots.length + skipped)
      if (rise && list === cells.brow) {
        const moved = raisedRoot(patches, home[0], home[1] + rise)
        if (moved) [ids, w] = moved
      }
      const { flow, long, wide, lift, curl, tone } = hair, first = out.tones.length
      // Keep the rest tangent under the chin. Projecting the original
      // downward flow independently on each head can reverse a strand.
      let direction = flow
      if (gridNormals) {
        const rest = unit(blend(i => gridNormals.subarray(3*i, 3*i+3)))
        direction = unit(add(flow, rest, -dot(flow, rest)))
      }
      // Bowed out from the root and in again toward the tip.
      const blade = room ? [[0, 0, 1], [1, .32, 0]] : [[0, 0, 1], [.5, .62, .8], [1, 1 - curl, 0]]
      for (const [f, { points, normals }] of faces.entries()) {
        const normal = unit(blend(i => [...normals.subarray(3*i, 3*i+3)])), root = blend(placeOn(points)), to = f ? out.moved[f - 1] : out
        const lie = unit(add(direction, normal, -dot(direction, normal))), side = cross(lie, normal)
        for (const [t, stand, thin] of blade) for (const s of thin ? [-1, 1] : [0]) {
          const p = add(add(add(root, lie, long*t), normal, .1 + lift*stand), side, s*wide*Math.sqrt(group)*thin/2)
          to.position.push(...p.map(q => q/1000))
          // A hair barely turns with the face. Leaving that out halves what a beard adds.
          if (!f) { out.normal.push(...unit(add(normal, side, s*.5))); out.tones.push(tone*(.84 + .3*t)) }
        }
      }
      out.roots.push(ids[0]); out.regions.push(hair.region)
      out.index.push(first, first + 1, first + 2)
      if (!room) out.index.push(first + 1, first + 3, first + 2, first + 2, first + 3, first + 4)
    }
  }
  const across = p => Math.sign(p[0]) || 1
  if (beard?.comb) {
    // Follow the skin under the whole strand. A straight tangent from the
    // middle would leave the ends in the air as the cheeks draw in.
    const room = o.detail === 'low', { end, height } = beard.comb, scale = 2*eyeX
    // A wider hair for several, and as much more skin to each.
    const wider = Math.sqrt((o.together ?? 1)/(room && o.together ? 8 : 1))
    const rows = Math.ceil(height*scale/(room ? 1.28 : .54)/wider), steps = Math.ceil(end*scale/(room ? 2.8 : 1.7)/wider)
    const path = room ? [0, 1] : [0, .5, 1]
    let n = 0
    for (const sign of [-1, 1]) for (let j = 0; j < steps; j++) for (let i = 0; i < rows; i++, n++) {
      if (!(n & 7) && spent()) yield
      const start = .002 + (end - .043)*(j + jitter(n, 76))/steps
      const length = beard.length*(.8 + .4*jitter(n, 77))/scale
      const stop = Math.min(end - .024*jitter(n, 78), start + length)
      const layer = (i + jitter(n, 79))/rows, tone = .65 + .55*jitter(n, 80)
      const samples = path.map((t, k) => {
        const d = mix(start, stop, t), [low, span] = combBand(beard.comb, d)
        const incline = (.22 + .28*jitter(n, 85))*(1 - ease(d, .12, .43))
        const up = low + span*(layer + (.5 - t)*incline + .14*(jitter(n, 86 + k) - .5))
        return raisedRoot(lipPatches, sign*d*scale, seam + up*scale)
      })
      if (samples.some(p => !p)) continue
      const first = out.tones.length
      for (const [f, { points, normals }] of faces.entries()) {
        const to = f ? out.moved[f - 1] : out, point = placeOn(points)
        const curve = samples.map(([ids, w]) => ids.reduce((a, id, k) => add(a, point(id), w[k]), [0, 0, 0]))
        for (const [k, t] of path.entries()) {
          const [ids, w] = samples[k]
          const normal = unit(ids.reduce((a, id, l) => add(a, normals.subarray(3*id, 3*id + 3), w[l]), [0, 0, 0]))
          const tangent = sub(curve[Math.min(k + 1, path.length - 1)], curve[Math.max(k - 1, 0)])
          const side = unit(cross(tangent, normal))
          const lift = (room ? .27 : .1) + (.7 + jitter(n, 81))*(t === .5 ? 1.55 : t)
          for (const edge of t === 1 ? [0] : [-1, 1]) {
            const p = add(add(curve[k], normal, lift), side, edge*(room ? .8 : .225)*wider*(1 - .4*t))
            to.position.push(...p.map(v => v/1000))
            if (!f) { out.normal.push(...unit(add(normal, side, edge*.45))); out.tones.push(tone*(.84 + .3*t)) }
          }
        }
      }
      out.roots.push(samples[0][0][0]); out.regions.push('moustache')
      out.index.push(first, first + 1, first + 2)
      if (!room) out.index.push(first + 1, first + 3, first + 2, first + 2, first + 3, first + 4)
    }
  } else if (beard?.length) yield* grow(cells.beard, beard.stands ? 4.4 : 4, 50, (p, n) => {
    const d = Math.abs(p[0])/(2*eyeX), [cheek, lip] = beardAt(pattern, d, (p[1] - seam)/(2*eyeX), p[2]), cover = Math.max(cheek, lip)
    if (cover < .12 + .75*jitter(n, 61)) return null
    const side = ease(d, .5, 1.05), moustache = lip > cheek, uneven = .7 + .6*jitter(n, 62), lean = .5*(jitter(n, 63) - .5), tone = .72 + .5*jitter(n, 64)
    if (moustache) return { region: 'moustache', flow: [across(p)*(.25 + 1.7*d) + lean, -1, .1], long: Math.min(Math.min(beard.length, 8)*uneven*mix(.75, 1.15, ease(d, .1, .4)), Math.max(1.5, ((p[1] - seam)/(2*eyeX) - along(lipLow, d))*2*eyeX + 1)), wide: .56, lift: .9, curl: .5, tone }
    const long = beard.length*mix(1, .5, side)*uneven*mix(.6, 1, cheek)
    return { region: 'beard', flow: [across(p)*(.12 + .3*d) + lean, -1, -.7*side], long, wide: .56, lift: (beard.stands ? .42 : .2)*long, curl: .55, tone }
  })
  yield* grow(cells.brow, 1.6, 70, (p, n) => {
    const needed = .25 + .5*jitter(n, 81), size = gridNormals ? ease(browAt(p, eyeX, full), needed - .06, needed + .06) : 1
    if (browAt(p, eyeX, widest) < needed) return null
    const t = clamp((Math.abs(p[0]) - eyeX + 16)/40), angle = 1.15*(1 - t)**2 - .42*t + .3*(jitter(n, 82) - .5)
    return { region: 'eyebrow', flow: [across(p)*Math.cos(angle), Math.sin(angle), 0], long: size*(5.5 - 1.5*t)*(.7 + .5*jitter(n, 83)), wide: size*.42, lift: size*.5, curl: .4, tone: .7 + .4*jitter(n, 84) }
  })
  return out
}

/** Grow a beard and both brows on indexed or unindexed Three.js skin.
 * Geometry is in metres relative to the eyes. eyeX and seam locate the
 * right eye and mouth on the rest shape in mm. Keep rest and grid:true
 * across shapes for the same roots, directions and vertex order. Then the
 * brows have the same hairs at every thickness too. `together` is how many
 * hairs of the beard one stands for, by default 1 at high detail and 8 at low. */
export const growBristles = (beard, options) => drain(growBristlesSteps(beard, options))

/** The same in steps. It pauses wherever `spent()` says that the time is up. */
export function* growBristlesSteps(beard, {
  skin, rest = skin, eyeX, seam, grid = false, brows = 0, browHeight = 0,
  figure = 1, detail = 'high', together, grey = 0, skinColour, colour,
  beardColour = colour, eyebrowColour = colour, moustacheColour = colour
}, spent = never) {
  const count = skin?.attributes?.position?.count
  const between = (x, a, b) => Number.isFinite(x) && x >= a && x <= b
  if (!count || !Object.hasOwn(beardStyles, beard) || !['high', 'low'].includes(detail) ||
      !between(grey, 0, 1) || !between(figure, 0, 1) || !between(brows, -1, 1) || !between(browHeight, -1, 1) ||
      !Number.isFinite(eyeX) || eyeX <= 0 || !Number.isFinite(seam) || colour == null || skinColour == null ||
      (together !== undefined && !(Number.isInteger(together) && between(together, 1, 16))) ||
      typeof grid !== 'boolean') throw RangeError('Check bristle options')
  const index = skin.index?.array ?? Array.from({ length: count }, (_, i) => i)
  if (index.length % 3 || index.length !== (rest.index?.count ?? count) ||
      index.some((v, i) => !Number.isInteger(v) || v < 0 || v >= count || v !== (rest.index?.getX(i) ?? i))) throw RangeError('Check skin and rest triangles')
  const read = a => {
    if (a?.count !== count || a.itemSize !== 3) throw RangeError('Mismatched skin attributes')
    const data = Float32Array.from({ length: 3*count }, (_, i) => a.getComponent(Math.floor(i/3), i%3))
    if (!data.every(Number.isFinite)) throw RangeError('Non-finite skin attribute')
    return data
  }
  const points = read(skin.attributes.position), reference = rest === skin ? points : read(rest.attributes.position)
  const at = Array.from({ length: count }, (_, i) => [0, 1, 2].map(k => reference[3*i+k]*1000))
  const gridNormals = grid && (yield* normalSteps(reference, index, true, spent))
  const normals = skin.attributes.normal ? read(skin.attributes.normal) : yield* normalSteps(points, index, true, spent)
  const relative = skin.morphTargetsRelative, targets = skin.morphAttributes.position ?? []
  const absolute = (target, base) => relative ? read(target).map((v, i) => base[i] + v) : read(target)
  const faces = []
  for (const [i, target] of targets.entries()) {
    if (spent()) yield
    const moved = absolute(target, points), n = skin.morphAttributes.normal?.[i]
    faces.push({ points: moved, normals: n ? absolute(n, normals) : yield* normalSteps(moved, index, true, spent) })
  }
  const o = { beard, brows, browHeight, figure, detail, together, grey, host: true }
  const hair = yield* bristleSteps([{ points, normals }, ...faces], index, { at, eyeX, seam, gridNormals }, o, spent)
  const facialHair = { beard: new Color(beardColour), moustache: new Color(moustacheColour), eyebrow: new Color(eyebrowColour) }
  const colours = yield* dyeSteps(hair, { facialHair, grey }, spent)
  if (spent()) yield
  const geometry = yield* surfaceSteps({ ...hair, colours }, 1, spent)
  geometry.morphTargetsRelative = relative
  if (targets.length) geometry.morphAttributes.position = yield* mapped(hair.moved, ({ position }, i) => {
    const data = relative ? position.map((v, k) => v - hair.position[k]) : position
    return Object.assign(new Float32BufferAttribute(data, 3), { name: targets[i].name })
  }, spent)
  const paint = shadeUnder(o, new Color(skinColour), facialHair, eyeX, seam)
  const shade = new Float32Array(3*count)
  for (const [i, p] of at.entries()) {
    if (!(i % 256) && spent()) yield
    const { cover, ratio } = paint(p)
    for (let k = 0; k < 3; k++) shade[3*i+k] = 1 + (ratio[k] - 1)*min(1, cover)
  }
  return { geometry, shade, roots: hair.roots, regions: hair.regions }
}
