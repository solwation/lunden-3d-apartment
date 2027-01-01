import { ClampToEdgeWrapping, Color, DataTexture, LinearFilter, LinearMipmapLinearFilter, SRGBColorSpace } from 'three'
import { ease, jitter, noise } from './hair.js'
import { gazeRange } from './human-face.js'

// Eyes and lips for people.js: the eyeball with its iris, where the lids meet it, the lashes,
// the tear line, which lip every vertex of the mouth belongs to and what is painted on the lips.
// An eye is described in its own millimetres: across from the nose (-) to the temple (+),
// up, and forward from the middle of the eyeball.

const { abs, cos, sin, sqrt, max, min, PI, hypot } = Math
const clamp = (x, a = 0, b = 1) => min(b, max(a, x)), mix = (a, b, t) => a + (b - a)*t
const bump = (x, r) => Math.exp(-(x*x)/(r*r))

/** The eyeball's radius, the edge of the iris, the pupil and the cornea's own radius. */
export const eyeShape = { radius: 15.4, iris: 5.95, pupil: 1.95, cornea: 7.8, turn: .037 }
const { radius: R, iris: IRIS, cornea: DOME } = eyeShape
const globe = (across, up) => sqrt(max(0, R*R - across*across - up*up))
// The cornea rises from the edge of the iris and runs out into the white of the eye.
const rise = out => mix(globe(IRIS, 0) + sqrt(max(0, DOME*DOME - out*out)) - sqrt(DOME*DOME - IRIS*IRIS), globe(out, 0) + .04, ease(out, 5.1, 7.3))

let irisMap
/**
 * The iris as it multiplies the eye's colour: fibres, the ruff round the pupil, the darker
 * rim and the pupil itself. White outside it, so the rest of the eye keeps its own colour.
 */
export function* irisTexture(spent) {
  if (irisMap) return irisMap
  const size = 128, data = new Uint8Array(size*size*4), span = 6.4, srgb = v => Math.round(255*clamp(v)**(1/2.2))
  for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
    if (!(i & 31) && spent()) yield
    const x = ((i + .5)/size - .5)*2*span, y = ((j + .5)/size - .5)*2*span, r = hypot(x, y), a = Math.atan2(y, x), k = 4*(j*size + i)
    let tone = [1, 1, 1]
    if (r < IRIS + .35) {
      // Fibres run outward. Round the ring, so the pattern closes on itself.
      const round = (n, salt) => noise(cos(a)*n + salt, sin(a)*n, salt*1.7 + r*.22), fine = round(15, 3) + .6*round(34, 7), coarse = round(5, 11)
      const collar = 3.05 + .35*round(4, 23), inner = 1 - ease(r, collar - .5, collar + .2)
      const crypt = max(0, round(8, 31) - .12)*ease(r, collar, collar + 1)*(1 - ease(r, 4.6, 5.4))
      let light = .70 + .30*fine*(1 - .4*inner) + .12*coarse - .5*crypt + .2*bump(r - collar, .3)
      light *= 1 - .28*bump(r - 2.15, .2)                        // the ruff round the pupil
      light *= 1 - .62*ease(r, 4.5, IRIS)                        // the dark rim
      light *= mix(1, .18, ease(r, IRIS - .1, IRIS + .3))        // and under the edge of the white
      const warm = .55*inner + .12*coarse
      tone = [light*(1 + .08*warm), light*(1 - .14*warm), light*(1 - .42*warm)]
      const pupil = 1 - ease(r, eyeShape.pupil - .12, eyeShape.pupil + .14)
      tone = tone.map(v => mix(clamp(v), .012, pupil))
    }
    data[k] = srgb(tone[0]); data[k + 1] = srgb(tone[1]); data[k + 2] = srgb(tone[2]); data[k + 3] = 255
  }
  irisMap ??= Object.assign(new DataTexture(data, size, size), { name: 'iris', colorSpace: SRGBColorSpace, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
  return irisMap
}

// Rings from the middle outward: [distance from the axis, forward, part]. A part change repeats the ring.
const builds = {
  // The iris lies back from the white of the eye, a little hollow, inside a dark wall.
  high: { steps: 32, rows: [[0, 13.2, 'iris'], [2.2, 13.26, 'iris'], [4.2, 13.38, 'iris'], [IRIS, 13.5, 'iris'], [IRIS, 13.5, 'wall'], [6.15, 0, 'rim'],
    ...[6.8, 7.8, 9.1, 10.7, 12.6, R].map(out => [out, 0, 'white'])] },
  // From a distance the iris is drawn on the cornea itself.
  low: { steps: 18, rows: [[0, rise(0), 'iris'], [3, rise(3), 'iris'], [IRIS, rise(IRIS), 'iris'], [IRIS, rise(IRIS), 'rim'], [7.3, 0, 'white'], [9.5, 0, 'white'], [12.4, 0, 'white'], [R, 0, 'white']] },
  // For a whole figure at low detail, a few metres away: the same eye with nine sides.
  room: { steps: 9, rows: [[0, rise(0), 'iris'], [2, rise(2), 'iris'], [4, rise(4), 'iris'], [IRIS, rise(IRIS), 'iris'], [IRIS, rise(IRIS), 'rim'], [7.3, 0, 'white'], [10, 0, 'white'], [12.8, 0, 'white'], [R, 0, 'white']] }
}
const balls = {}
/**
 * One eyeball looking along +Z: places, normals, where the iris map lies and what each vertex is.
 * round leaves out the low cornea's rise, which coarse lids cannot cover once the eye turns under them.
 */
export function eyeball(detail, round = false) {
  const key = detail + round
  if (balls[key]) return balls[key]
  const { steps, rows } = builds[detail], position = [], normal = [], uv = [], part = [], index = []
  for (const [row, [out, forward, name]] of rows.entries()) {
    const z = !round && forward || globe(out, 0), drawn = name === 'iris'
    for (let i = 0; i < steps; i++) {
      const t = i*PI*2/steps, x = out*cos(t), y = out*sin(t), a = row*steps + i, b = row*steps + (i + 1) % steps
      position.push(x, y, z)
      // The iris reflects as the clear cornea over it would, so the highlight lies where a real one does and is as bright.
      const n = name === 'white' || name === 'rim' && detail === 'high' ? [x/R, y/R, globe(out, 0)/R] : name === 'wall' ? [-.8*cos(t), -.8*sin(t), .6] : domeNormal(out, t)
      const length = hypot(...n)
      normal.push(...n.map(v => v/length))
      // Everything but the iris reads one white texel, at any distance.
      uv.push(...drawn ? [.5 + x/12.8, .5 + y/12.8] : [.02, .02])
      part.push(name)
      if (row && rows[row - 1][0] !== out) { index.push(a - steps, a, b); if (rows[row - 1][0]) index.push(b, b - steps, a - steps) }
    }
  }
  return balls[key] = { position, normal, uv, part, index }
}
function domeNormal(out, t) {
  const slope = (rise(out + .01) - rise(max(0, out - .01)))/(out ? .02 : .01)
  return [-slope*cos(t), -slope*sin(t), 1]
}

const N = 17
/**
 * Where the lids meet one eye, cut at every millimetre across it. triangles: the skin round
 * the eye as corners, each [across, up, forward]. Returns the edge of the upper and of the lower
 * lid, and the foremost edge of each, where the lashes grow.
 */
export function lidLines(triangles) {
  const cuts = Array.from({ length: 2*N + 1 }, () => []), lines = { upper: [], lower: [], upperFront: [], lowerFront: [] }
  for (const p of triangles) {
    const least = Math.ceil(max(-N, min(p[0][0], p[1][0], p[2][0]))), most = Math.floor(min(N, max(p[0][0], p[1][0], p[2][0])))
    for (let n = least; n <= most; n++) {
      const ends = []
      for (let k = 0; k < 3; k++) {
        const a = p[k], b = p[(k + 1) % 3]
        if (a[0] !== b[0] && (a[0] - n)*(b[0] - n) <= 0) { const t = (n - a[0])/(b[0] - a[0]); ends.push([a[1] + (b[1] - a[1])*t, a[2] + (b[2] - a[2])*t]) }
      }
      // Along the cut, the places that lie in front of the eyeball.
      if (ends.length > 1) for (let s = 0; s <= 12; s++) {
        const y = mix(ends[0][0], ends[1][0], s/12), z = mix(ends[0][1], ends[1][1], s/12)
        if (z > 1 && z > globe(n, y) - .6) cuts[n + N].push([y, z])
      }
    }
  }
  for (let n = -N; n <= N; n++) {
    // The opening lies lower toward the nose.
    const middle = -2 - 1.6*ease(-n, 6, 12), seen = cuts[n + N]
    let upper = 9, lower = -11
    for (const [y] of seen) if (y > middle) upper = min(upper, y); else lower = max(lower, y)
    if (upper === 9 || lower === -11 || upper - lower < .25) upper = lower = upper === 9 ? lower === -11 ? middle : lower : lower === -11 ? upper : (upper + lower)/2
    let upperFront = [upper, globe(n, upper)], lowerFront = [lower, globe(n, lower)]
    for (const [y, z] of seen) {
      if (y > middle && y < upper + .7 && z > upperFront[1]) upperFront = [y, z]
      if (y <= middle && y > lower - .6 && z > lowerFront[1]) lowerFront = [y, z]
    }
    lines.upper.push(upper); lines.lower.push(lower); lines.upperFront.push(upperFront); lines.lowerFront.push(lowerFront)
  }
  // The corners: the first and the last cut that is open.
  const open = lines.upper.map((y, i) => y - lines.lower[i] > .3)
  lines.inner = open.indexOf(true) - N - .5; lines.outer = open.lastIndexOf(true) - N + .5
  if (!open.includes(true)) lines.inner = lines.outer = 0
  return lines
}
/** A lid line at any place across the eye. */
export function lidAt(line, across) {
  const t = clamp(across + N, 0, 2*N), i = min(2*N - 1, Math.floor(t)), a = line[i], b = line[i + 1], w = t - i
  return Array.isArray(a) ? [mix(a[0], b[0], w), mix(a[1], b[1], w)] : mix(a, b, w)
}

/**
 * Opens an eye wider, up to 1, or narrows it, down to -1. The lids slide over the round of the eye, by up to 28 % of
 * their opening. A narrow eye still shows most of the pupil, straight ahead and at the ends of the live gaze. Where the
 * upper lid already hangs low the lower one does the rest. In a coarse face straight edges cut across the round of the
 * lower lid, so it stays lower. Takes and returns a place like shut.
 */
export function openLids(lines, [across, up, forward], amount, coarse) {
  if (abs(across) > N || forward < -8) return [across, up, forward]
  const top = lidAt(lines.upper, 0), base = lidAt(lines.lower, 0), most = .28*(top - base), least = eyeShape.pupil - .5, lowest = -13.2*sin(gazeRange.down) - (coarse ? 1.2 : .7)
  const rise = amount < 0 ? min(.8*most, max(0, top - least)) : .8*most, drop = amount < 0 ? min(most - rise, max(0, lowest - base)) : .2*most
  const upper = lidAt(lines.upper, across), lower = lidAt(lines.lower, across), by = amount*(upper - lower)/(top - base)*ease(forward, -8, 2)
  const to = up + by*(up >= (upper + lower)/2 ? rise*(1 - ease(up - upper, 0, 13)) : -drop*(1 - ease(lower - up, 0, 10)))
  return [across, to, forward > 0 ? sqrt(max(0, forward*forward + up*up - to*to)) : forward]
}
/**
 * Closes the lids by `blink`. The upper lid comes down over the eye to meet the lower one, which
 * rises a little, and the skin above and below follows. Returns the place moved, in the eye's millimetres.
 */
export function shut(lines, [across, up, forward], blink) {
  if (!blink || abs(across) > N || forward < -8) return [across, up, forward]
  const upper = lidAt(lines.upper, across), lower = lidAt(lines.lower, across), open = upper - lower, meet = lower + .2*open, front = ease(forward, -8, 2)*blink, press = pressed(lines, across)
  if (up >= (upper + lower)/2) {
    const above = max(0, up - upper), back = lidAt(lines.lowerFront, across)[1] - lidAt(lines.upperFront, across)[1] + .5
    return [across, up - front*(upper - meet + overlap[0]*press)*(1 - ease(above, 0, 13)), forward + front*ease(open, 0, 2)*back*(1 - ease(above, 0, 5))]
  }
  return [across, up + front*(meet - lower + overlap[1]*press)*(1 - ease(max(0, lower - up), 0, 7)), forward]
}
// Closed lids press together, to a little past each corner: the upper edge ends this far below where they meet, the lower above it.
const overlap = [.35, .15], pressed = (lines, across) => ease(across - lines.inner, -1.8, 0)*ease(lines.outer - across, -1.8, 0)
/** The same lines once the lids have closed by `blink`. */
export function shutLines(lines, blink) {
  if (!blink) return lines
  const move = (name, press) => lines[name].map((y, i) => { const open = lines.upper[i] - lines.lower[i]; return y + blink*(lines.lower[i] + .2*open + press*pressed(lines, i - N) - y) })
  const front = name => lines[name].map(([y, z], i) => { const [, up, forward] = shut(lines, [i - N, y, z], blink); return [up, forward] })
  return { ...lines, upper: move('upper', -overlap[0]), lower: move('lower', overlap[1]), upperFront: front('upperFront'), lowerFront: front('lowerFront') }
}

// How far the upper lid has to rise at `across` to clear the pupil at the edge of the live gaze.
const rising = (lines, across) => {
  const top = eyeShape.pupil + .5 + 13.2*sin(gazeRange.up)*(1 - ease(abs(across), 2, 9))
  return max(0, top - lidAt(lines.upper, across))*ease(across - lines.inner, 0, 4)*ease(lines.outer - across, 0, 4)
}
/**
 * Raises the upper lid, and the skin above it, for eyes that look as far as they go. Takes and returns a
 * place like shut. In a coarse face one triangle can span the whole lid, so all the skin above the edge
 * has to clear the pupil, and higher, since straight edges cut across the round of it.
 */
export function lift(lines, [across, up, forward], coarse) {
  const upper = lidAt(lines.upper, across)
  if (abs(across) > N || forward < -8 || up < (upper + lidAt(lines.lower, across))/2) return [across, up, forward]
  const rise = coarse ? max(0, 8.5 - up)*max(ease(up - upper, .5, 2), ease(across - lines.inner, -6, 1)*ease(lines.outer - across, 0, 4))
    : rising(lines, across)*(1 - ease(up - upper, 0, 9))
  return [across, up + rise*ease(forward, -8, 2), forward]
}
/** The same lines with the upper lid raised. */
export const liftLines = lines => ({ ...lines, upper: lines.upper.map((y, i) => y + rising(lines, i - N)),
  upperFront: lines.upperFront.map(([y, z], i) => lift(lines, [i - N, y, z]).slice(1)) })

/** Raises the lower lid, and the skin below it, by a sixth of the opening, as the cheeks do in a smile. Takes and returns a place like shut. */
export function squint(lines, [across, up, forward]) {
  const upper = lidAt(lines.upper, across), lower = lidAt(lines.lower, across)
  if (abs(across) > N || forward < -8 || up >= (upper + lower)/2) return [across, up, forward]
  const to = up + .16*(upper - lower)*(1 - ease(lower - up, 0, 11))*ease(forward, -8, 2)
  return [across, to, forward > 0 ? sqrt(max(0, forward*forward + up*up - to*to)) : forward]
}
/** The same lines in a full smile. */
export const squintLines = lines => ({ ...lines, lower: lines.lower.map((y, i) => y + .16*(lines.upper[i] - y)),
  lowerFront: lines.lowerFront.map(([y, z], i) => squint(lines, [i - N, y, z]).slice(1)) })

/** How the lids shade a place on the eyeball: [light left, how red]. The lashes and the brow keep light off the top. */
export function lidShade(lines, across, up) {
  const upper = lidAt(lines.upper, across), lower = lidAt(lines.lower, across), corner = min(across - lines.inner, lines.outer - across)
  const shade = (1 - .72*(1 - ease(upper - up, -.4, 4.8)))*(1 - .2*(1 - ease(up - lower, -.3, 1.8)))*(1 - .42*(1 - ease(corner, 0, 7)))
  return [shade, .5*(1 - ease(across - lines.inner, 0, 5.5)) + .12*(1 - ease(lines.outer - across, 0, 4)) + .1*(1 - ease(up - lower, 0, 2))]
}

/**
 * Lashes along both lids of one eye, each a tapered strand that curls away from the eye. Returns
 * places in the eye's millimetres, a tone for each vertex and triangles. salt keeps the two eyes apart.
 * mascara, from 0 to 1, makes them longer and thicker.
 */
export function lashes(lines, blink, salt, mascara = 0) {
  const out = { position: [], normal: [], tones: [], index: [] }, wide = lines.outer - lines.inner
  if (wide < 12) return out
  const grow = (count, front, from, to, shape) => {
    for (let i = 0; i < count; i++) {
      // Lashes stand in loose groups, never evenly.
      const t = clamp((i + .5 + 1.5*(jitter(i, salt) - .5))/count), across = mix(from, to, t), [up, forward] = lidAt(front, across), { fan, rise, reach, droop, ...size } = shape(t, i), long = size.long*(1 + .22*mascara), thick = size.thick*(1 + .6*mascara)
      const way = unit([fan, 1]), first = out.tones.length, tone = .7 + .6*jitter(i, salt + 5)
      // Alternate strands turn their flat side to the front and upward, so a row is never seen edge on.
      const flat = i % 2 ? [way[1]*.8, -way[0]*.8, .6] : [way[1], -way[0], 0]
      for (const [s, thin] of [[0, 1], [.5, .7], [1, 0]]) for (const side of thin ? [-1, 1] : [0]) {
        const along = long*(rise*s*s - droop*s*(1 - s)), ahead = long*reach*s*(1 - .3*s) - .2
        out.position.push(across + way[0]*along + flat[0]*side*thick*thin, up + way[1]*along + flat[1]*side*thick*thin, forward + ahead + flat[2]*side*thick*thin)
        out.normal.push(...unit([flat[0]*side*.3, .5, 1])); out.tones.push(tone*(1 - .2*s))
      }
      out.index.push(first, first + 1, first + 2, first + 1, first + 3, first + 2, first + 2, first + 3, first + 4)
    }
  }
  // The longest lashes grow past the middle, toward the temple. None in the corner by the nose.
  grow(50, lines.upperFront, lines.inner + .16*wide, lines.outer - .3, (t, i) => ({ fan: 1.9*(t - .42) + .5*(jitter(i, salt + 1) - .5), long: (3.9 + 2.9*sin(PI*t**.8))*(.65 + .6*jitter(i, salt + 2)**1.5),
    rise: mix(.5, -.55, blink), droop: mix(.3, .1, blink), reach: mix(.85, .7, blink), thick: .12 }))
  grow(20, lines.lowerFront, lines.inner + .3*wide, lines.outer - .7, (t, i) => ({ fan: -1.6*(t - .4) + .5*(jitter(i, salt + 6) - .5), long: (1.4 + 1.3*sin(PI*t**.8))*(.7 + .6*jitter(i, salt + 7)),
    rise: -.75, droop: -.1, reach: .55, thick: .09 }))
  return out
}
const unit = v => { const length = hypot(...v) || 1; return v.map(x => x/length) }

/** The line of tears where the lower lid meets the eye. It lies on the eyeball and takes its gloss. */
export function tears(lines) {
  const out = { position: [], normal: [], index: [] }
  if (lines.outer - lines.inner < 12) return out
  let n = 0
  for (let across = lines.inner + 1; across <= lines.outer - .8; across += 1, n++) {
    const lower = lidAt(lines.lower, across), open = lidAt(lines.upper, across) - lower, show = ease(open, .5, 2.2)*ease(lines.outer - across, .8, 3), at = up => [across, up, globe(across, up)], lean = .25*(jitter(n, 9) - .5)
    out.position.push(...at(lower + .28*show), across, lower + .06, globe(across, lower) + .22*show - .5*(1 - show), across, lower - .12, globe(across, lower) + .55*show - .5*(1 - show))
    out.normal.push(...unit(at(lower + .3)), ...unit([across/R*.5 + lean, .55 + lean, .8]), ...unit([lean, 1, .3]))
    if (n) { const a = 3*n; out.index.push(a - 3, a - 2, a, a, a - 2, a + 1, a - 2, a - 1, a + 1, a + 1, a - 1, a + 2) }
  }
  return out
}

/** Vertices on the middle of the lips of the base shape: above and below where they part. */
export const lipMarks = { upper: [513, 521], lower: [684, 689], upperEdge: 521, lowerRidge: 678 }

/**
 * Which lip each vertex round the mouth belongs to, by the shortest way over the surface from
 * the middle of each lip: 0 the upper, 1 the lower, -1 too far away to say. The lips only join
 * at the corners, so no height or depth decides it. at: the base shape in millimetres.
 */
export function* lipSides(at, index, spent) {
  const near = at.map(p => abs(p[0]) < 46 && p[1] < -44 && p[1] > -112 && p[2] > -22), next = at.map(() => [])
  for (let t = 0; t < index.length; t += 3) for (let k = 0; k < 3; k++) {
    const a = index[t + k], b = index[t + (k + 1) % 3]
    if (near[a] && near[b]) { const d = hypot(at[a][0] - at[b][0], at[a][1] - at[b][1], at[a][2] - at[b][2]); next[a].push([b, d]); next[b].push([a, d]) }
  }
  const reach = seeds => {
    const far = new Float32Array(at.length).fill(Infinity), open = new Set(seeds)
    for (const i of seeds) far[i] = 0
    while (open.size) {
      let best = -1
      for (const i of open) if (best < 0 || far[i] < far[best]) best = i
      open.delete(best)
      for (const [j, d] of next[best]) if (far[best] + d < far[j] && far[best] + d < 48) { far[j] = far[best] + d; open.add(j) }
    }
    return far
  }
  if (spent()) yield
  const up = reach(lipMarks.upper)
  if (spent()) yield
  const low = reach(lipMarks.lower)
  return Float32Array.from(at, (_, i) => up[i] < Infinity || low[i] < Infinity ? ease(up[i] - low[i], -4, 4) : -1)
}

// The red of the lips on the base shape, from the middle to a corner: [across, height from the eyes].
const lipTop = [[0, -63.5], [2.4, -63.1], [5, -62.5], [8.1, -62.8], [11.2, -63.5], [14.2, -64.7], [17, -66.4], [19.6, -68.6], [21.8, -71.2], [23.3, -73.5]]
const lipPart = [[0, -72], [5.4, -72.2], [10.5, -72.1], [15.4, -72.3], [19.4, -72.7], [21.5, -73.1], [23.3, -73.6]]
const lipBase = [[0, -82.2], [6, -81.9], [12.5, -80.6], [17.5, -78.6], [20.6, -76.4], [22.4, -74.9], [23.3, -73.7]]
const run = (knots, x) => {
  if (x <= knots[0][0]) return knots[0][1]
  for (let i = 1; i < knots.length; i++) if (x <= knots[i][0]) { const t = (x - knots[i - 1][0])/(knots[i][0] - knots[i - 1][0]); return mix(knots[i - 1][1], knots[i][1], t*t*(3 - 2*t)*.5 + t*.5) }
  return knots.at(-1)[1]
}
/** Where the lips of the base shape part, as a height from the eyes. */
export const lipLine = across => run(lipPart, abs(across))
/**
 * What a place on the base shape is as part of the mouth: how much it is the red of the lips,
 * how dark the line between them is there, and whether it is the lower lip.
 */
export function lipAt([x, y, z]) {
  const across = abs(x)
  if (across > 27 || y > -58 || y < -88 || z < 8) return null
  const top = run(lipTop, across), part = run(lipPart, across), base = run(lipBase, across), end = 1 - ease(across, 18, 24.2)
  const red = ease(top - y, -1.6, 3.9)*ease(y - base, -2, 5)*end
  // The line is drawn where the lower lip comes up under the upper one.
  const line = bump(y - part + .7, 1.25)*(1 - ease(across, 22.5, 25.5))*(.75 + .25*ease(across, 12, 22))
  return { red, line, lower: y < part - .6, edge: ease(min(top - y, y - base), 0, 2.2) }
}
