import { Color } from 'three'
import { ages, bodyOf, breeds, partsOf } from './cat-body.js'
import { coats, eyeColours, masks } from './cat-coat.js'
import { animalSteps } from './four-legs.js'
import { lithe, resting } from './four-legs-rig.js'
import { drain } from './steps.js'

export { collarColours } from './four-legs.js'

export const poses = {
  standing: {}, sitting: { hips: 0 }, lying: { hips: 0, chest: 0 }, sleeping: { hips: 0, chest: 0, curl: 1, eyes: 0 },
  grooming: { hips: 0, groom: 1, eyes: .5 }, stalking: { crouch: 1, tail: -.2 }, climbing: { climb: 1 }, carried: { hips: 0, held: 1 }
}
/** Every movement of a standing cat. setPose({ ...standing, ...state }) leaves the pose that the cat was made in. */
export const standing = { ...resting, ...lithe }
const wave = t => (1 - Math.cos(2*Math.PI*t))/2, settle = t => { const k = Math.min(1, t/.8); return k*k*(3 - 2*k) }
/** What a cat does: [seconds, state at t from 0 to 1, loops]. The Studio plays them, and `motions: 'all'` keeps them in the GLB for any other engine.
 * A looping motion ends as it starts. It stays in place: move the cat `stride(run)` metres for each stride. */
export const motions = {
  Walk: [.52, t => ({ strides: 1 + t }), true],
  Run: [.34, t => ({ run: 1, strides: 1 + t }), true],
  Stalk: [1.1, t => ({ crouch: 1, tail: -.2, strides: 1 + t }), true],
  Climb: [.8, t => ({ climb: 1, strides: 1 + t }), true],
  'Tail up': [2.4, t => ({ tail: 1, wag: .12*Math.sin(2*Math.PI*t) }), true],
  'Look around': [5, t => ({ turn: .7*Math.sin(2*Math.PI*t), tilt: .2*Math.sin(4*Math.PI*t), earLeft: .5*wave(2*t), earRight: .5*wave(2*t + .5) }), true],
  Blink: [3, t => ({ eyes: Math.min(1, 14*Math.abs(t - .5)) }), true],
  Stretch: [3, t => ({ chest: 1 - .85*wave(t), tail: .7*wave(t) }), true],
  Sit: [.9, t => ({ hips: 1 - settle(t), wrap: settle(t) })],
  Groom: [1.5, t => ({ hips: 0, groom: 1, lick: wave(t), eyes: .5, jaw: .25*(1 - wave(t)) }), true],
  // The mouth stays at the ground while the head nods over the food.
  Eat: [.8, t => ({ eat: 1 - .1*wave(t), jaw: .5*wave(t), eyes: .6 }), true],
  Swat: [.7, t => ({ hips: 0, swat: Math.sin(Math.PI*t)**2, nod: .2*Math.sin(Math.PI*t)**2, tilt: .3*Math.sin(Math.PI*t)**2 })],
  Pounce: [.6, t => ({ crouch: Math.max(0, 1 - 4*t), pounce: Math.sin(Math.PI*Math.max(0, t - .1)/.9)**2, earLeft: -.1, earRight: -.1 })],
  'Curl up': [2.6, t => { const k = settle(t); return { hips: 1 - Math.min(1, 2*k), chest: 1 - Math.min(1, 2*k), curl: Math.max(0, 2*k - 1), eyes: 1 - Math.max(0, 2*k - 1) } }],
  Sleep: [3.6, t => ({ hips: 0, chest: 0, curl: 1, eyes: 0, breath: .003*wave(t) }), true],
  Carried: [3, t => ({ hips: 0, held: 1, turn: .2*Math.sin(2*Math.PI*t), wag: .15*Math.sin(2*Math.PI*t) }), true]
}
/** How wide the pupils are: thin slits in the sun, almost round in the dark or at play. */
export const pupils = { usual: { slit: .34, tall: 1.35 }, slits: { slit: .13, tall: 1.4 }, round: { slit: 1.4, tall: 1.4 } }
const kind = {
  name: 'Cat', lithe: true, whiskers: true, breeds, partsOf, coats, masks, poses, bodyOf,
  defaults: { breed: 'shorthair', age: 'adult', eyes: 'usual', pupils: 'usual', motions: 'none', meshes: 'merged' }, choices: { age: ages, eyes: eyeColours, pupils, motions: { none: 1, all: 1 } }, motions,
  skinOf: ({ breed, age }) => breed + ' ' + age,
  // The eyes of a kitten are still on their way from blue.
  coloursOf: (coat, { eyes, age }) => ({ ...coat, eye: eyes !== 'usual' ? eyeColours[eyes] : age === 'kitten' ? new Color(coat.eye).lerp(new Color(0x50798f), .85).getHex() : coat.eye }),
  eyeOf: o => pupils[o.pupils],
  eye: { thin: .7, aside: .07, liner: [1, 1, .9, .5, .2, .06, 0] }
}

/** One cat, facing +Z with the paws on Y=0. Returns { root, joints, setPose, withers, nose, box, stride }.
 * joints holds the named bones. setPose moves the whole cat and keeps its feet on the ground.
 * nose() is where the tip of its nose is in the world. stride(run) is how far it comes in one stride, in metres. */
export function cat(options) { return drain(catSteps(options)) }

/** The same cat for a host that spreads the work over several frames. It yields wherever `spent()` is true.
 * `made` is what `catSkinSteps` in cat-skin.js made of the same breed, age and detail, perhaps in a worker. */
export const catSteps = (options, spent, made) => animalSteps(kind, options, spent, made)
