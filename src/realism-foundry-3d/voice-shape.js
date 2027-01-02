import { drain, never } from './steps.js'

// Changes a recorded voice: how high, how large the speaker, how fast, how warm and how strong, each without the others.
// Plain numbers in and out, with no Web Audio, so that the browser, the tests and an export to a file give the same result.
// The voice is cut at each pulse of the vocal folds into pieces two pulses long, which are laid out again closer or wider
// (pitch), more or fewer times (pace), and each squeezed or stretched in itself (size). That is TD-PSOLA.

/** What can be set on a recorded take. At the defaults it is the recording itself, sample for sample. */
export const voiceSettings = {
  /** How much higher or lower the voice is. */
  pitch: { min: -8, max: 8, default: 0, unit: 'semitones' },
  /** How large the speaker sounds: the length of the throat and mouth. Over 1 is larger and darker. */
  size: { min: .8, max: 1.25, default: 1, unit: 'ratio' },
  /** How fast. At 2 a line takes half the time. */
  pace: { min: .6, max: 1.6, default: 1, unit: 'ratio' },
  /** More of the chest and less of the hiss, or the other way below 0. */
  warmth: { min: -1, max: 1, default: 0, unit: 'ratio' },
  /** From a low voice to a raised one: loudness and the brightness that comes with it. */
  strength: { min: -1, max: 1, default: 0, unit: 'ratio' },
  /** From no room at all to a large hall. Added as the take is played. */
  room: { min: 0, max: 1, default: 0, unit: 'ratio' }
}

/** The settings with the defaults filled in. Throws for an unknown name or a number out of bounds. */
export function voiceRecipe(settings = {}) {
  for (const name of Object.keys(settings)) if (!Object.hasOwn(voiceSettings, name)) throw Error('Unknown voice setting: ' + name)
  return Object.fromEntries(Object.entries(voiceSettings).map(([name, { min, max, default: usual }]) => {
    const value = settings[name] ?? usual
    if (typeof value !== 'number' || !(value >= min && value <= max)) throw Error(`${name} must be from ${min} to ${max}`)
    return [name, value]
  }))
}
/** Whether the samples themselves change. A room alone does not. */
export const reshapes = ({ pitch, size, pace, warmth, strength }) => !!(pitch || size !== 1 || pace !== 1 || warmth || strength)

const TAU = Math.PI * 2
// The lowest and highest voice looked for, in hertz: a deep man and a child's squeal.
const low = 65, high = 600
// How often the pitch is measured, how long a piece is compared, and how alike two pulses are in a voice, in seconds and as a correlation.
const hop = .01, span = .022, alike = .62
// Quieter than this share of the loudest is no voice. What has no pitch is cut this often, in seconds.
const quiet = .012, breath = .006
// Every so many samples or pieces the work may pause.
const chunk = 4096

/** A filter of two poles, as in the Audio EQ Cookbook: `kind` is a low or a high shelf. */
function shelf(samples, rate, kind, hz, db) {
  if (!db) return
  const A = 10 ** (db / 40), w = TAU * Math.min(hz, rate * .45) / rate, c = Math.cos(w), s = Math.sin(w) * Math.SQRT1_2 * 2 * Math.sqrt(A)
  const k = kind === 'low' ? 1 : -1, a = A + 1, b = (A - 1) * k
  const a0 = a + b * c + s, n = [A * (a - b * c + s) / a0, 2 * k * A * (A - 1 - (A + 1) * c * k) / a0, A * (a - b * c - s) / a0]
  const d = [-2 * k * (A - 1 + (A + 1) * c * k) / a0, (a + b * c - s) / a0]
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0
  for (let i = 0; i < samples.length; i++) {
    const x = samples[i], y = n[0] * x + n[1] * x1 + n[2] * x2 - d[0] * y1 - d[1] * y2
    x2 = x1; x1 = x; y2 = y1; y1 = y
    samples[i] = y
  }
}

/** Under `ceiling` everywhere: turned down around a peak, a few milliseconds before and after it, never cut off. */
function limit(samples, rate, ceiling = .95) {
  const block = Math.max(1, Math.round(rate * .001)), count = Math.ceil(samples.length / block), need = new Float32Array(count + 1).fill(1)
  let over = false
  for (let i = 0; i < samples.length; i++) {
    const most = Math.abs(samples[i])
    if (most > ceiling) { over = true; const at = Math.floor(i / block); need[at] = Math.min(need[at], ceiling / most) }
  }
  if (!over) return
  const held = need.map((_, i) => Math.min(...need.subarray(Math.max(0, i - 5), i + 6)))
  const gain = held.map((_, i) => { let sum = 0; for (let k = -4; k <= 4; k++) sum += held[Math.min(count, Math.max(0, i + k))]; return sum / 9 })
  for (let i = 0; i < samples.length; i++) {
    const at = Math.floor(i / block), t = i / block - at
    samples[i] *= gain[at] * (1 - t) + gain[at + 1] * t
  }
}

/** Every `hop` seconds: how long a pulse of the voice is, in seconds, or 0 where there is none. */
function* pulses(samples, rate, spent) {
  // The pitch is heard well enough at some 8 kHz, and there it costs a fraction.
  const thin = Math.max(1, Math.round(rate / 8000)), slow = rate / thin, x = new Float32Array(Math.floor(samples.length / thin))
  for (let i = 0; i < x.length; i++) { let sum = 0; for (let k = 0; k < thin; k++) sum += samples[i * thin + k]; x[i] = sum / thin }
  const step = Math.round(hop * slow), width = Math.round(span * slow), from = Math.floor(slow / high), to = Math.ceil(slow / low)
  const count = Math.ceil(samples.length / rate / hop), found = new Float32Array(count), score = new Float32Array(to + 2)
  let loudest = 0
  for (const v of x) loudest = Math.max(loudest, Math.abs(v))
  for (let f = 0; f < count; f++) {
    if (spent()) yield
    // Centred on the moment, as far as the recording reaches.
    const at = Math.max(0, Math.min(x.length - width - to - 2, f * step - (width + to >> 1)))
    if (at + width + to + 2 > x.length) continue
    let here = 0
    for (let i = at; i < at + width; i++) here += x[i] * x[i]
    if (Math.sqrt(here / width) < loudest * quiet) continue
    let best = 0, there = 0
    for (let i = at + from - 1; i < at + from - 1 + width; i++) there += x[i] * x[i]
    for (let lag = from - 1; lag <= to + 1; lag++) {
      let both = 0
      for (let i = at; i < at + width; i++) both += x[i] * x[i + lag]
      score[lag] = both / Math.sqrt(here * there + 1e-12)
      best = Math.max(best, lag >= from && lag <= to ? score[lag] : 0)
      there += x[at + lag + width] ** 2 - x[at + lag] ** 2
    }
    if (best < alike) continue
    // Two pulses are as alike as one: the first that is nearly the best is the one.
    for (let lag = from; lag <= to; lag++) if (score[lag] > best * .88 && score[lag] >= score[lag - 1] && score[lag] >= score[lag + 1]) {
      const bend = score[lag - 1] - 2 * score[lag] + score[lag + 1]
      found[f] = (lag + (bend ? (score[lag - 1] - score[lag + 1]) / 2 / bend : 0)) / slow
      break
    }
  }
  // One moment alone of a voice, of none or of another octave is a mistake.
  return found.map((_, i) => [found[Math.max(0, i - 2)], found[Math.max(0, i - 1)], found[i], found[Math.min(count - 1, i + 1)], found[Math.min(count - 1, i + 2)]].sort((a, b) => a - b)[2])
}

/** Where the pieces are cut: at each pulse of a voice, and evenly where there is none. Samples. */
function* cuts(samples, rate, spent) {
  const length = yield* pulses(samples, rate, spent), pulse = at => length[Math.min(length.length - 1, Math.round(at / rate / hop))] * rate
  // The pulses stand out in the lowest part of the voice. Which way they point is the microphone's doing.
  const soft = samples.slice(), ease = 1 - Math.exp(-TAU * 900 / rate)
  let y = 0, z = 0, up = 0, down = 0
  for (let i = 0; i < soft.length; i++) { y += (soft[i] - y) * ease; z += (y - z) * ease; soft[i] = z; up = Math.max(up, z); down = Math.min(down, z) }
  const way = up >= -down ? 1 : -1
  const top = (from, to, near) => {
    let best = -Infinity, at = Math.round(near)
    for (let i = Math.max(0, Math.ceil(from)); i <= Math.min(soft.length - 1, to); i++) {
      const v = way * soft[i] - Math.abs(i - near) / (to - from) * .02 * Math.max(up, -down)
      if (v > best) { best = v; at = i }
    }
    return at
  }
  // The first cut is where the recording begins and the last where it ends.
  const at = [0], voiced = [false]
  for (let i = pulse(0) ? 1 : Math.ceil(breath * rate), before = false; i < samples.length;) {
    if (spent()) yield
    const P = pulse(i), voice = P > 0
    // Always on from the last cut, also where the voice leaps an octave.
    at.push(!voice ? i : before ? top(Math.max(i - P * .2, at.at(-1) + 1), i + P * .2, i) : top(i, i + P, i + P / 2))
    voiced.push(voice)
    i = Math.ceil(at.at(-1) + (voice ? P : breath * rate))
    before = voice
  }
  if (at.at(-1) >= samples.length) at.pop(), voiced.pop()
  at.push(samples.length)
  voiced.push(false)
  return { at, voiced }
}

/** The samples with another pitch, size and pace. */
function* relay(samples, rate, { pitch, size, pace }, spent) {
  const { at, voiced } = yield* cuts(samples, rate, spent), rise = 2 ** (pitch / 12), squeeze = 1 / size
  const out = new Float32Array(Math.round(samples.length / pace)), last = at.length - 1
  let k = 0
  // A piece fades in from the cut before it and out to the one after. So with nothing changed they add up to the recording.
  for (let to = 0; to < out.length;) {
    if (spent()) yield
    const from = to * pace
    while (k < last && at[k + 1] - from < from - at[k]) k++
    const before = at[k] - (at[k - 1] ?? at[k] - breath * rate), after = (at[k + 1] ?? at[k] + breath * rate) - at[k]
    // A breath is read on evenly. The same piece twice over would hum.
    const voice = voiced[k], middle = voice ? at[k] : from, gain = Math.sqrt(voice ? squeeze / rise : squeeze)
    for (let i = Math.max(0, Math.ceil(to - before / squeeze)); i <= Math.min(out.length - 1, to + after / squeeze); i++) {
      const off = (i - to) * squeeze, where = middle + off, j = Math.floor(where), t = where - j
      if (j < 0 || j >= samples.length) continue
      const b = samples[j], a = samples[j - 1] ?? b, c = samples[j + 1] ?? b, d = samples[j + 2] ?? c
      out[i] += gain * (.5 + .5 * Math.cos(Math.PI * off / (off < 0 ? before : after))) * (b + .5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a))))
    }
    to += voice ? after / rise : after
  }
  return out
}

const power = samples => { let sum = 0; for (const x of samples) sum += x * x; return sum / samples.length }

/**
 * The samples of a take with the settings of `voiceSettings` but the room, as new samples. It pauses wherever `spent()`
 * says that the time is up. At the defaults the same samples come back, untouched.
 */
export function* shapeVoiceSteps(samples, rate, settings = {}, spent = never) {
  const recipe = voiceRecipe(settings), { pitch, size, pace, warmth, strength } = recipe
  if (!reshapes(recipe) || !samples.length) return samples
  let out = samples.slice()
  if (pitch || size !== 1 || pace !== 1) {
    out = yield* relay(samples, rate, recipe, spent)
    // As loud as it was.
    const gain = Math.sqrt(power(samples) / (power(out) || 1))
    for (let i = 0; i < out.length; i++) out[i] *= gain
  }
  if (spent()) yield
  shelf(out, rate, 'low', 260, 5 * warmth)
  shelf(out, rate, 'high', 3200, -7 * warmth)
  if (spent()) yield
  // Who speaks up opens the mouth and presses the voice: the high part rises more than the rest.
  shelf(out, rate, 'high', 1600, 5 * strength)
  const gain = 10 ** (6 * strength / 20)
  if (gain !== 1) for (let i = 0; i < out.length; i++) out[i] *= gain
  if (spent()) yield
  limit(out, rate)
  return out
}
/** All of it at once. */
export const shapeVoice = (samples, rate, settings) => drain(shapeVoiceSteps(samples, rate, settings))

/**
 * What a clap in the room sounds like, left and right, for a convolver that does not normalise, and how much of it the
 * voice gets. `null` without a room. The same room is the same every time.
 */
export function voiceRoom(rate, room) {
  if (!room) return null
  const seconds = .25 + 1.5 * room, length = Math.round(rate * seconds), lag = Math.round(rate * (.006 + .014 * room))
  let seed = 7
  const random = () => { seed = seed * 48271 % 2147483647; return seed / 1073741823.5 - 1 }
  const sides = [0, 1].map(() => {
    const out = new Float32Array(length)
    // The first few walls, then all of them at once. The high part dies away first.
    for (let i = 0; i < 6; i++) out[Math.min(length - 1, Math.round(lag * (1 + i * .8 + random() * .3)))] += random() * .5 * .8 ** i
    let y = 0, sum = 0
    for (let i = lag; i < length; i++) {
      const t = (i - lag) / (length - lag)
      y += (random() - y) * (.55 - .42 * t)
      out[i] += y * .25 * 10 ** (-3 * t) * Math.min(1, (i - lag) / (lag * 2))
    }
    for (const x of out) sum += x * x
    return out.map(x => x / Math.sqrt(sum))
  })
  return { sides, seconds, level: .2 + .4 * room }
}
