import { ease, jitter, noise } from './hair.js'
import { skinLibrary } from './skin-library.js'
import { drain, never } from './steps.js'
import { unpack } from './unpack.js'

// Skin maps for people.js. A map says how much lighter, darker or redder each place of a
// face is than the plain skin tone, so one map works on every tone and in any light. It
// is laid like a cylinder round the head of the base shape and follows the face from there.

/** middle: the cylinder's axis behind the eyes. round: radians to each side. from and to:
 * height from the eyes. Millimetres. gain: what a full texel means. 0.77 is plain skin. */
export const skinLayout = { middle: -76, round: 1.6, from: -135, to: 115, gain: 1.3 }

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), { exp, abs, sin, cos, PI, hypot } = Math
const srgb = x => 255*(x <= .0031308 ? 12.92*x : 1.055*x**(1/2.4) - .055)
/** The byte for a gain, where 1 is the plain skin. */
export const gainByte = gain => Math.round(srgb(clamp(gain/skinLayout.gain)))
const table = Uint8Array.from({ length: 4097 }, (_, i) => gainByte(i/4096*skinLayout.gain)), quick = gain => table[Math.min(4096, Math.max(0, gain/skinLayout.gain*4096 + .5 | 0))]
/** And back. */
const gains = Float32Array.from({ length: 256 }, (_, i) => { const v = i/255; return skinLayout.gain*(v <= .04045 ? v/12.92 : ((v + .055)/1.055)**2.4) })
export const byteGain = byte => gains[byte]

/** Where on the map a place of the base shape lies, 0 to 1 from its left and lower edge. */
export function skinPlace(x, y, z) {
  const { middle, round, from, to } = skinLayout, a = Math.atan2(x, z - middle)
  // Behind the ears and below the neck every place is folded into the plain rim.
  return [clamp(.5 + a/(2*round)), clamp((y - from)/(to - from))*(1 - ease(abs(a), round, round + .5))]
}

/** Numbers as [least, most, default]. */
export const skinRanges = { seed: [0, 65535, 1], age: [25, 90, 30], pores: [0, 1, .5], freckles: [0, 1, 0], moles: [0, 12, 2], blotches: [0, 1, .4], lines: [0, 1, null] }

// Folds as runs of points (mm from the eyes, +x their left), with depth, width and when they come.
const folds = [
  { at: [[14, -36], [21, -47], [27, -58], [31, -70]], deep: .30, wide: 1.5, from: .15 },             // nose to mouth
  { at: [[26, -74], [28, -84], [27, -93]], deep: .22, wide: 1.4, from: .5 },                         // mouth to chin
  { at: [[20, -8], [29, -13.5], [39, -12.5], [46, -8]], deep: .20, wide: 1.1, from: .05 },           // under the eye
  { at: [[21, -13], [30, -20], [41, -19]], deep: .16, wide: 1.6, from: .45 },                        // the bag's edge
  { at: [[47, 1], [54, 4], [61, 8]], deep: .22, wide: .8, from: .3 }, { at: [[47.5, -2], [55, -2], [62, -1]], deep: .24, wide: .8, from: .25 },
  { at: [[47, -5], [54, -9], [60, -14]], deep: .20, wide: .8, from: .35 }, { at: [[46, -8], [52, -15], [57, -22]], deep: .14, wide: .8, from: .6 },
  { at: [[5, 9], [6, 16], [5.5, 23]], deep: .16, wide: 1.2, from: .3 },                                // between the brows
  ...[29, 37, 45, 53].map((y, i) => ({ at: [[0, y - 1], [14, y], [28, y + 1.5], [40, y - 1]], deep: .20 - .02*i, wide: .9, from: .2 + .08*i })),
  { at: [[40, -38], [46, -50], [48, -64]], deep: .10, wide: 1.6, from: .6 }, { at: [[10, -52], [11, -58]], deep: .12, wide: .6, from: .55 }, { at: [[4, -51], [4.5, -57]], deep: .12, wide: .6, from: .55 }
]

/**
 * One random but repeatable skin. The same seed always gives the same face. age sets
 * the lines unless lines is given. Nothing here depends on the skin's colour.
 * Returns { data, width, height } in RGBA with the first row at the lower edge.
 */
export function skinMap(options) { return drain(skinMapSteps(options)) }

/** The same map in steps. It yields wherever `spent()` is true. */
export function* skinMapSteps(options = {}, spent = never, relief) {
  const o = Object.fromEntries(Object.entries(skinRanges).map(([key, [,, value]]) => [key, value])), size = options.size ?? 512
  for (const [key, value] of Object.entries(options)) {
    if (key === 'size') { if (![64, 128, 256, 512, 1024].includes(value)) throw RangeError('Expected size 64, 128, 256, 512 or 1024'); continue }
    if (!Object.hasOwn(o, key)) throw RangeError('Unknown option: ' + key)
    if (value === undefined || value === null) continue
    if (!Number.isFinite(value) || value < skinRanges[key][0] || value > skinRanges[key][1]) throw RangeError(`Expected ${key} from ${skinRanges[key][0]} to ${skinRanges[key][1]}`)
    o[key] = value
  }
  const { middle, round, from, to } = skinLayout, count = size*size, dark = new Float32Array(count), warm = new Float32Array(count), old = o.lines ?? ease(o.age, 28, 85)
  const draw = (i, salt) => jitter(i + 31.7*(o.seed % 997), salt + (o.seed >> 5)*.37), shift = [draw(1, 1)*90, draw(2, 1)*90, draw(3, 1)*90], R = 88
  const across = 2*round*R/size, up = (to - from)/size, xOf = i => ((i + .5)/size - .5)*2*round*R, yOf = j => from + (j + .5)*up
  // A soft mark, by arc length round the head and height, in millimetres.
  const spot = (x, y, r, amount, into, tint = 0, squash = 1) => {
    const ci = x/across + size/2, cj = (y - from)/up, reach = 2.2*r
    for (let j = Math.max(0, Math.floor(cj - reach/up)); j <= Math.min(size - 1, cj + reach/up); j++) for (let i = Math.max(0, Math.floor(ci - reach/across)); i <= Math.min(size - 1, ci + reach/across); i++) {
      const d = hypot((xOf(i) - x)*squash, yOf(j) - y)/r, w = exp(-(d**3))*amount
      into[j*size + i] += w; warm[j*size + i] += tint*w
    }
  }
  const eye = (x, y) => abs(abs(x) - 32) < 17 && abs(y) < 9, lips = (x, y) => abs(x) < 27 && y < -56 && y > -78
  // Freckles gather over the nose and cheeks.
  for (let i = 0, n = Math.round(1500*o.freckles); i < n; i++) {
    if (spent()) yield
    const x = (draw(i, 11) - .5)*190, y = 75 - 170*draw(i, 12), here = .16 + .84*exp(-(((abs(x) - 24)/34)**2) - ((y + 26)/24)**2)
    if (draw(i, 13) < here && !eye(x, y) && !lips(x, y)) spot(x, y, .45 + .85*draw(i, 14)**2, (.10 + .20*draw(i, 15))*(.5 + .5*o.freckles), dark, .9, .8 + .4*draw(i, 16))
  }
  for (let i = 0, n = 0; n < Math.round(o.moles) && i < 90; i++) {
    const x = (draw(i, 21) - .5)*150, y = 70 - 160*draw(i, 22)
    if (eye(x, y) || lips(x, y) || abs(x) < 9 && y > -50) continue
    spot(x, y, .8 + 1.1*draw(i, 23)**2, .42 + .3*draw(i, 24), dark, .5); n++
  }
  // Age spots, mostly at the temples and high on the cheeks.
  for (let i = 0, n = Math.round(26*ease(old, .45, 1)); i < n; i++) { const s = draw(i, 31) < .5 ? -1 : 1; spot(s*(44 + 40*draw(i, 32)), -34 + 88*draw(i, 33), 1.4 + 2.8*draw(i, 34)**2, .08 + .10*draw(i, 35), dark, .8, .7 + .6*draw(i, 36)) }
  // Pigment variations like freckles must not leave dents in the skin.
  const pigment = relief && dark.slice()
  // Lines, each a little uneven and never the same on both sides.
  for (const [f, { at, deep, wide, from: begins }] of folds.entries()) {
    const grown = ease(old, begins, begins + .55)
    if (!grown) continue
    for (const s of [-1, 1]) {
      if (spent()) yield
      const strength = deep*grown*(.7 + .6*draw(f, s + 42)), steps = 60
      for (let k = 0; k <= steps; k++) {
        const t = k/steps*(at.length - 1), i = Math.min(at.length - 2, Math.floor(t)), w = t - i, p = at[Math.max(0, i - 1)], a = at[i], b = at[i + 1], q = at[Math.min(at.length - 1, i + 2)]
        const [x, y] = [0, 1].map(n => .5*(2*a[n] + (b[n] - p[n])*w + (2*p[n] - 5*a[n] + 4*b[n] - q[n])*w*w + (3*a[n] - p[n] - 3*b[n] + q[n])*w**3))
        const wob = 1.2*noise(k*.13, f*7.3 + s, shift[0]), fade = sin(PI*clamp(.06 + .9*k/steps))**.6*(.75 + .5*noise(k*.21, f, shift[1] + s))
        spot(s*x, y + wob, wide*(1.0 + .4*grown), strength*fade*.24, dark, .08)
        spot(s*(x + wide*1.2), y + wob - wide*1.6, wide*1.2, -strength*fade*.05, dark)
      }
    }
  }
  const data = new Uint8Array(count*4), plain = gainByte(1)
  for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
    if (!(i & 63) && spent()) yield
    const a = ((i + .5)/size - .5)*2*round, y = yOf(j), p = [R*sin(a), y, R*cos(a) + middle], ax = abs(p[0]), k = j*size + i
    const rim = ease(round - abs(a), 0, .3)*ease(y, from, from + 22)*ease(to - y, 0, 24)
    if (!rim) { data.set([plain, plain, plain, 255], 4*k); continue }
    // Pores are largest on the nose and the cheeks beside it, and gone on the lips.
    const large = .45 + .55*exp(-((ax/34)**2) - ((y + 28)/26)**2), mouth = exp(-((ax/25)**4) - ((y + 72)/10)**4)
    const pore = noise(p[0]*1.25 + shift[0], p[1]*1.25, p[2]*1.25 + shift[1]), fine = noise(p[0]*.55 + shift[1], p[1]*.55, p[2]*.55), crease = noise(p[0]*.9 + 3*noise(p[0]*.2, y*.2, shift[2]), p[1]*.35, shift[2])
    let d = dark[k] + o.pores*large*(1 - mouth)*(.16*Math.max(0, pore - .12) + .03*fine) + .05*old*Math.max(0, crease)*(1 - mouth)
    // A depression map for the close view. Preserve pores between the lines.
    if (relief) relief[k] = rim*(d - pigment[k] + .18*o.pores*large*(1 - mouth)*pore + .05*old*crease)
    // The lips have fine upright furrows.
    d += mouth*.16*Math.max(0, noise(p[0]*.9 + shift[0], y*.10, 5))
    const patch = o.blotches*(.6*noise(p[0]*.055 + shift[0], y*.055, p[2]*.055 + shift[2]) + .4*noise(p[0]*.13, y*.13 + shift[1], p[2]*.13)), under = .10*exp(-(((ax - 30)/14)**2) - ((y + 13)/7)**2)*(.6 + .6*old)
    d = rim*(d + .05*patch + under)
    const red = rim*(warm[k] + .10*patch), blue = rim*(warm[k]*1.6 + .07*patch - .2*under)
    data[4*k] = quick(exp(-d + .25*red)); data[4*k + 1] = quick(exp(-d*1.12 - .55*red)); data[4*k + 2] = quick(exp(-d*1.10 - .55*blue)); data[4*k + 3] = 255
  }
  return { data, width: size, height: size }
}

export const skinNames = Object.keys(skinLibrary)
const unpacked = new Map()
/** One of the nine saved skins, in the same form as skinMap. over: a map to lay on top of it. */
export function savedSkin(name, over) { return drain(savedSkinSteps(name, over)) }

export function* savedSkinSteps(name, over, spent = never) {
  if (!Object.hasOwn(skinLibrary, name)) throw RangeError('Unknown skin map: ' + name)
  if (!unpacked.has(name)) unpacked.set(name, yield* unpack(skinLibrary[name], spent))
  const bytes = unpacked.get(name), size = 512, small = 128, data = new Uint8Array(size*size*4)
  if (over && over.width !== size) throw RangeError('Expected a map of 512 to lay over')
  const tint = (plane, x, y) => {
    const u = clamp(x/4 - .375, 0, small - 1), v = clamp(y/4 - .375, 0, small - 1), i = Math.floor(u), j = Math.floor(v), at = (a, b) => bytes[size*size + plane*small*small + Math.min(small - 1, b)*small + Math.min(small - 1, a)] - 128
    return .02*((at(i, j)*(1 - u + i) + at(i + 1, j)*(u - i))*(1 - v + j) + (at(i, j + 1)*(1 - u + i) + at(i + 1, j + 1)*(u - i))*(v - j))
  }
  for (let y = 0, k = 0; y < size; y++) for (let x = 0; x < size; x++, k++) {
    if (!(x & 63) && spent()) yield
    const light = .03*(bytes[k] - 128), red = Math.max(-.02, tint(0, x, y)), blue = tint(1, x, y), more = c => over ? byteGain(over.data[4*k + c]) : 1
    data[4*k] = quick(exp(light + red)*more(0)); data[4*k + 1] = quick(exp(light - red - blue)*more(1)); data[4*k + 2] = quick(exp(light + blue)*more(2)); data[4*k + 3] = 255
  }
  return { data, width: size, height: size }
}
