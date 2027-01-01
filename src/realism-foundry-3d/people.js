import { textile, textileTangents } from './finishes.ts'
import { BoxGeometry, BufferAttribute, ClampToEdgeWrapping, Color, DataTexture, DoubleSide, Group, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh, MeshStandardMaterial, Skeleton, SkinnedMesh, SRGBColorSpace, Vector3 } from 'three'
import { dressApron, checkApronMap } from './apron.js'
import { cropTop, cropTrousers, fitSocks } from './cropped.js'
import { matchArmholes, wearWaistcoat } from './waistcoat.js'
import { bindEdges, bindTo, coverNeck, dressHuman, lineHems, neckOf, sewSkirt, shortenWrists, tuckShirt, tuckWaist, dropHidden } from './clothes.js'
import { jacketCuts, lapelFlowerColours, pocketSquareStyles } from './jackets.js'
import { bracesColours, bracesStyles, trouserTuck, tuckShirtIntoTrousers } from './outfits.js'
import { clearArms, cutSkirt, skirtBones, skirtCuts, skirtHanger } from './skirt.js'
import { poseCloth } from './cloth.js'
import { fitShoes, lastClassic, shoeStyles } from './footwear.js'
import { contacts, restPlan, seatProp, surfaceProp } from './body-contact.js'
import { walk } from './walk.js'
import { holdMug } from './mug-grip.js'
import { holdVesselSteps, vessel } from './grip.js'
import { dressHead, hatShapes } from './hats.js'
import { dressNeck, scarfPatterns, scarfShapes, tiePatterns, tieShapes } from './neckwear.js'
import { dressEars, dressNeckPhones, frameColours, glassesShapes, headphoneColours, headphoneShapes } from './headgear.js'
import { braceletStyles, dressJewellery, nailBeds, paintNails, earringShapes, metalColours, necklaceShapes, ringPlaces, watchStyles } from './jewellery.js'
import { cross, normalsOf, normalSteps, surfaceSteps, unit } from './patches.js'
import { clothColours, eyeColours, hairColours, skinTones } from './human-colours.js'
import { drain, mapped, never } from './steps.js'
import { shadeTights } from './tights.js'
import { unpack } from './unpack.js'
import { roomTriangles } from './people-detail.js'
import { mergeSteps } from './merged-figure.js'
import { earlier, guess, planeAt } from './body-pack.js'
import { humanData } from './human-data.js'
import { addTargets, expressionRanges, expressions, targetNames } from './human-face.js'
import { footDefaults, solveFeet } from './foot-contact.js'
import { along, beardAt, beardStyles, combBand, growHairSteps, hairStyles, jitter, lipLow, noise, strandFinish, strandTexture } from './hair.js'
import { buildBones, crossings, gripRange, headingOf, holdUpSteps, placeFoot, poser, restRanges, seatRange } from './skeleton.js'
import { byteGain, gainByte, savedSkin, savedSkinSteps, skinLayout, skinMap, skinMapSteps, skinNames, skinPlace, skinRanges } from './skin-map.js'
import { blushAt, blushes, eyeMakeups, liftMap, linerAt, lipstickColours, lipstickOn, lipVertices } from './make-up.js'
import { eyeball, eyeShape, irisTexture, lashes, lidAt, lidLines, lidShade, lift, liftLines, lipAt, lipLine, lipMarks, lipSides, openLids, shut, shutLines, squint, squintLines, tears } from './face-detail.js'

// One generator for whole adults. Head, hands, clothes and shoes share a surface
// built by tools/human-data.js, so a face always fits its body. Invented people only.

const hexColour = /^#[0-9a-f]{6}$/i
const clothHex = value => typeof value !== 'string' ? null : Object.hasOwn(clothColours, value) ? clothColours[value] : hexColour.test(value) ? Number.parseInt(value.slice(1), 16) : null

/** The colour an option names, or null where it has its own word, `off`, for none chosen. */
function chosenHex(o, key, off) {
  const hex = o[key] === off ? null : clothHex(o[key])
  if (hex === null && o[key] !== off) throw RangeError('Unknown ' + key + ': ' + o[key])
  return hex
}
const chosenDye = (o, key, off) => { const hex = chosenHex(o, key, off); return hex === null ? null : new Color(hex) }
export { clothColours, eyeColours, hairColours, skinTones }
export { humanActions } from './human-actions.js'
export { armGrowth, humanArms } from './human-arms.js'
export { expressionRanges, gazeRange, humanFace } from './human-face.js'
export { skinPicture, skinPictureRanges } from './skin-picture.js'
export { rainOn } from './rain.js'
export { headFit, headShare, wearHead, wearHeadSteps } from './host-head.js'
export { shadeTights } from './tights.js'
export { beardStyles, hairStyles, savedSkin, skinLayout, skinMap, skinNames }

/** Numbers as [least, most, default]. Shape and face values are 0 at the middle. */
export const humanRanges = {
  height: [1.45, 2.1, 1.75],
  figure: [0, 1, 1],      // 0 woman, 1 man
  age: [25, 90, 30],     // whole years
  weight: [-1, 1, 0], muscle: [-1, 1, 0],
  neck: [-1, 1, 0], headWidth: [-1, 1, 0], headLength: [-1, 1, 0], jaw: [-1, 1, 0], eyeSize: [-1, 1, 0],
  eyeOpening: [-1, 1, 0], noseSize: [-1, 1, 0], noseWidth: [-1, 1, 0], noseBridge: [-1, 1, 0], noseTip: [-1, 1, 0],
  ears: [-1, 1, 0], brows: [-1, 1, 0], browHeight: [-1, 1, 0], hairLength: [-1, 1, 0],
  grey: [0, 1, 0], tightsSheerness: [0, 1, .45],
  seed: [0, 65535, 1], pores: [0, 1, .5], freckles: [0, 1, 0], moles: [0, 12, 2], blotches: [0, 1, .4],
  shoeSize: [.92, 1.08, 1], heelRise: [.018, .042, .036], hatSize: [.85, 1.15, 1],
  seat: seatRange, grip: gripRange, ...restRanges, // metres
  smile: [0, 1, 0], speech: [0, 1, 0], blink: [0, 1, 0], pucker: [0, 1, 0], browLift: [...expressionRanges.browLift, 0]
}

/** Shirt → None keeps the sports bra until the last tenth of the Figure slider. */
export const bareChestFrom = .9

/** Child seat height range (m), floor to sitting surface: [least, most, default]. */
export const childSeatRange = [.26, .6, .36]
// Median stature (m) and stature in head heights for ages 4–14 (Snyder et al. 1977, UM-HSRI-77-17, both sexes).
const childHeights = [1.01, 1.08, 1.15, 1.21, 1.27, 1.33, 1.38, 1.44, 1.49, 1.55, 1.6]
const childHeadsTall = [5.66, 5.95, 6.23, 6.49, 6.75, 6.91, 7.06, 7.25, 7.44, 7.6, 7.77]

/** Default stature (m) for a child of `age` (4–14 whole years), from Snyder 1977 medians. */
export function childHeight(age = 9) {
  if (!Number.isInteger(age) || age < 4 || age > 14) throw RangeError('Expected age from 4 to 14 in whole years')
  return childHeights[age - 4]
}

export const childHairStyles = Object.fromEntries(Object.entries(hairStyles).filter(([name]) => name !== 'balding'))

/** Numbers as [least, most, default] for a child (4–14 years). height defaults to childHeight(age) and ends at a tall 14-year-old, +2 SD in WHO 2007. */
export const childRanges = {
  height: [1, 1.85, null],
  age: [4, 14, 9],       // whole years
  weight: [-1, 1, 0],
  neck: [-1, 1, 0], headWidth: [-1, 1, 0], headLength: [-1, 1, 0], jaw: [-1, 1, 0], eyeSize: [-1, 1, 0],
  eyeOpening: [-1, 1, 0], noseSize: [-1, 1, 0], noseWidth: [-1, 1, 0], noseBridge: [-1, 1, 0], noseTip: [-1, 1, 0],
  ears: [-1, 1, 0], brows: [-1, 1, 0], browHeight: [-1, 1, 0], hairLength: [-1, 1, 0],
  seed: [0, 65535, 1], pores: [0, 1, .2], freckles: [0, 1, 0], moles: [0, 12, 1], blotches: [0, 1, .2],
  shoeSize: [.92, 1.08, 1], hatSize: [.85, 1.15, 1],
  seat: childSeatRange, grip: gripRange, // metres
  smile: [0, 1, 0], speech: [0, 1, 0], blink: [0, 1, 0], pucker: [0, 1, 0], browLift: [...expressionRanges.browLift, 0]
}

const holds = { none: [], left: ['left'], right: ['right'], both: ['left', 'right'], 'left-mug': ['left'], 'right-mug': ['right'] }, rigs = { none: false, humanoid: true }

const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const bump = (x, r) => Math.exp(-(x*x)/(r*r))
const add = (a, b, s = 1) => a.map((v, i) => v + b[i]*s), sub = (a, b) => add(a, b, -1)
const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2]

let library
/** The shared surface: parts, triangles, bones and every body type. */
const load = () => library ?? drain(readBody(never))
function* readBody(spent) {
  if (library) return library
  const bytes = yield* unpack(humanData, spent)
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== 'HUM3') throw Error('Unknown human data')
  const size = new DataView(bytes.buffer, bytes.byteOffset).getUint32(4, true)
  const { marks, vertices, like, bones, parts } = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + size)))
  const triangles = parts.reduce((n, p) => n + p.triangles, 0), count = marks + vertices
  let at = 8 + size
  const list = (length, by) => {
    const out = new Uint16Array(length)
    for (let i = 0; i < length; i++) out[i] = planeAt(bytes, at, length, i) + (i < by ? 0 : out[i - by])
    at += 2*length
    return out
  }
  const index = list(3*triangles, 3), carried = new Uint8Array(8*vertices)
  for (let k = 0; k < 8; k++) for (let i = 0; i < vertices; i++) carried[8*i + k] = bytes[at++]
  const twins = list(count, 1)
  if (bytes.length !== at + 6*count*like.length) throw Error('Incomplete human data')
  if (spent()) yield
  const near = earlier(count, index.map(i => i + marks)), whole = []
  for (const from of like) {
    const shape = new Int16Array(3*count)
    for (let k = 0; k < 3; k++) for (let i = 0; i < count; i++) {
      if (!(i % 4096) && spent()) yield
      shape[3*i + k] = planeAt(bytes, at, 3*count, k*count + i) + guess(shape, whole[from], i, k, twins, near)
    }
    at += 6*count
    whole.push(shape)
  }
  const shapes = yield* mapped(whole, shape => {
    const out = new Float32Array(shape.length)
    for (let i = 0; i < out.length; i++) out[i] = shape[i]/10000
    return out
  }, spent)
  let start = 0
  for (const part of parts) { part.index = index.subarray(start, start += part.triangles*3) }
  return library ??= { marks, vertices, parts, bones, carried, shapes }
}

// The lower edge of a shirt lies on the trousers, so it goes with the bones that carry them there and rides up on
// a lifted thigh: all the way up to 6 cm above its lowest point, less and less up to 14 cm. Shared out once on the
// stored shape, so every body has the same ties.
let hemmed
function* hemTies(spent) {
  if (hemmed) return hemmed
  const { shapes: [stored], marks, parts, carried } = load(), out = new Map()
  const [shirt, trousers] = ['shirt', 'trousers'].map(name => parts.find(p => p.name === name))
  const at = i => new Vector3().fromArray(stored, 3*(marks + i)), own = i => [carried.subarray(8*i, 8*i + 4), carried.subarray(8*i + 4, 8*i + 8)]
  const legs = Array.from({ length: trousers.count }, (_, i) => trousers.first + i), array = k => ({ array: Uint8Array.from(legs.flatMap(i => [...own(i)[k]])) })
  const below = bindTo({ geometry: { attributes: { skinIndex: array(0), skinWeight: array(1) } } }, legs.map(at))
  let low = Infinity
  for (let i = shirt.first; i < shirt.first + shirt.count; i++) low = Math.min(low, stored[3*(marks + i) + 1])
  for (let i = shirt.first; i < shirt.first + shirt.count; i++) {
    // Between the buttocks it spans the hollow, as before.
    const p = at(i), t = (1 - ease(p.y - low, .06, .14))*(p.z < 0 ? ease(Math.abs(p.x), 0, .06) : 1)
    if (!t) continue
    if (spent()) yield
    out.set(i, blendTies(own(i), below(p), t))
  }
  return hemmed = out
}

// The ties of one place, `t` of the way to those of another, as four weights.
function blendTies(from, to, t) {
  const share = new Map()
  for (const [[bones, weights], part] of [[from, 1 - t], [to, t]]) bones.forEach((b, k) => { if (weights[k]) share.set(b, (share.get(b) ?? 0) + weights[k]*part) })
  const most = [...share].sort((a, b) => b[1] - a[1]).slice(0, 4), total = most.reduce((sum, [, w]) => sum + w, 0)
  while (most.length < 4) most.push([0, 0])
  const weights = most.map(([, w]) => Math.round(w/total*255))
  weights[0] += 255 - weights.reduce((sum, w) => sum + w, 0)
  return [most.map(([b], k) => weights[k] ? b : 0), weights]
}

// The skin at the rim of the neck of a shirt moves with the cloth, so that a raised shoulder does not lift it out
// over the rim, nor an arm that also turns about itself out through the shoulder. Measured once, on the stored shape.
// How far from the rim the skin goes wholly with the cloth, and from where it has its own ties, in millimetres: bare, and under the cloth of the shoulder.
const collar = { bare: [12, 32], covered: [90, 130] }
let collared
function* neckTies(spent) {
  if (collared) return collared
  const { parts, carried } = load(), { at, ring } = shirtNeck(), { first, count } = parts.find(p => p.name === 'shirt'), skin = parts[0], rest = faceSurface().at, out = new Map()
  const own = i => [carried.subarray(8*i, 8*i + 4), carried.subarray(8*i + 4, 8*i + 8)], array = k => ({ array: Uint8Array.from(at.flatMap((_, i) => [...own(first + i)[k]])) })
  const cloth = bindTo({ geometry: { attributes: { skinIndex: array(0), skinWeight: array(1) } } }, at)
  for (let i = 0; i < skin.count; i++) {
    if (!(i % 16) && spent()) yield
    const p = new Vector3(...rest[i])
    if (Math.abs(p.y - ring[0].y) > 150) continue
    const rim = ring.reduce((a, b) => a.distanceToSquared(p) <= b.distanceToSquared(p) ? a : b), far = rim.distanceTo(p)
    const under = ease((rim.y - p.y)/(far || 1), 0, .6), [full, none] = collar.bare.map((d, i) => d + (collar.covered[i] - d)*under)
    const t = 1 - ease(far, full, none)
    if (t) out.set(skin.first + i, blendTies(own(skin.first + i), cloth(p), t))
  }
  return collared = out
}

// Two sexes by two ages by three weights, then the muscle of each sex.
// For children (4–14 years): neutral mix of stored 4-year (16..18), 9-year (19..21) and young adult shapes.
function* mixBody({ figure, age, weight, muscle }, spent, isChild = false) {
  const { shapes, marks } = load(), out = Float32Array.from(shapes[0])
  const take = (shape, w) => { if (w) for (let i = 0; i < out.length; i++) out[i] += shape[i]*w }
  const weights = [[0, 1 - Math.abs(weight)], [weight < 0 ? 1 : 2, Math.abs(weight)]]
  if (isChild) {
    if (age <= 9) {
      const t = (age - 4)/5
      for (const [n, c] of weights) {
        if (spent()) yield
        take(shapes[16 + n], (1 - t)*c)
        take(shapes[19 + n], t*c)
      }
    } else {
      // Matches childAgeOf(age) in human.ts: linear from 9 yr (100% child) to 14 yr (68.75% child, 31.25% young).
      const t = (age - 9)/16
      for (const [n, c] of weights) {
        if (spent()) yield
        take(shapes[19 + n], (1 - t)*c)
        if (n) take(shapes[n], t*c/2)
        take(shapes[6 + n], t*c/2)
      }
    }
  } else {
    const old = (age - 25)/65
    for (const [sex, a] of [[0, figure], [1, 1 - figure]]) {
      if (spent()) yield
      for (const [o, b] of [[0, 1 - old], [1, old]]) for (const [n, c] of weights) {
        const shape = sex*6 + o*3 + n
        if (!shape) continue
        if (spent()) yield
        take(shapes[shape], a*b*c)
      }
      // Muscle is stored against the young shape of the same sex.
      const w = a*Math.abs(muscle), base = sex*6
      take(shapes[12 + sex*2 + (muscle > 0 ? 1 : 0)], w)
      if (base) take(shapes[base], -w)
    }
    // The stored woman differs from the man mostly in size and in the length of the face.
    if (spent()) yield
    const woman = 1 - figure
    if (woman) for (let far = womanFace(), n = 0; n < far.length; n += 5) {
      const i = 3*far[n], side = Math.sign(shapes[0][i])
      out[i] = out[i]*(1 - woman*far[n+1]) + side*woman*far[n+2]/1000
      out[i+1] += woman*far[n+3]/1000
      out[i+2] += woman*far[n+4]/1000
    }
  }
  const points = out.subarray(marks*3), mark = i => [...out.subarray(3*i, 3*i + 3)]
  const joints = load().bones.map((_, i) => mark(12 + i))
  if (spent()) yield
  yield* straighten(points, joints, spent)
  return { points, eyes: [mark(0), mark(1)], nose: mark(2), mouth: mark(3), joints }
}

// The stored bodies stand with their knees 4 to 5 cm in front of the line from hip to ankle, bent 12 to 17 degrees.
// Draw the knees back to this many degrees before anything is cut or sewn, so that cloth, shoes and bones follow.
// Each level moves straight back: heights, feet and hips stay, and so do the hands beside the thighs.
const standing = 5
let legged
function* straighten(points, joints, spent) {
  const { bones, carried } = load()
  if (!legged) {
    // How much of each vertex goes with anything but an arm.
    const arm = bones.map(([name]) => /Shoulder|Arm|Hand|Thumb|Index|Middle|Ring|Little/.test(name)), share = new Float32Array(points.length/3)
    for (let i = 0; i < share.length; i++) {
      if (!(i & 4095) && spent()) yield
      for (let k = 0; k < 4; k++) if (!arm[carried[8*i + k]]) share[i] += carried[8*i + 4 + k]/255
    }
    legged = share
  }
  const at = name => bones.findIndex(b => b[0] === name), legs = ['left', 'right'].map(side => {
    const [hip, knee, ankle] = ['UpperLeg', 'LowerLeg', 'Foot'].map(name => joints[at(side + name)])
    // Nothing at hip and ankle, most at the knee, and round in between.
    const soft = .16, ends = .07, back = y => {
      const a = (hip[1] - y)/(hip[1] - knee[1]), b = (y - ankle[1])/(knee[1] - ankle[1]), least = Math.min(a, b) - Math.max(0, soft - Math.abs(a - b))**2/(4*soft)
      return least <= 0 ? 0 : least < ends ? least*least/(2*ends) : least - ends/2
    }
    const long = Math.atan2(knee[2] - hip[2], hip[1] - knee[1]), low = Math.atan2(ankle[2] - knee[2], knee[1] - ankle[1]), bend = (long - low)*180/Math.PI
    const ahead = knee[2] - hip[2] - (ankle[2] - hip[2])*(hip[1] - knee[1])/(hip[1] - ankle[1])
    return { back, far: ahead*(1 - standing/bend)/back(knee[1]), from: ankle[1], to: hip[1] }
  })
  for (let i = 0; i < points.length; i += 3) {
    if (!(i % 12288) && spent()) yield
    const { back, far, from, to } = legs[Number(points[i] < 0)], y = points[i+1]
    if (y > from && y < to) points[i+2] -= far*back(y)*legged[i/3]
  }
  for (const [i, side] of ['left', 'right'].entries()) { const knee = joints[at(side + 'LowerLeg')]; knee[2] -= legs[i].far*legs[i].back(knee[1]) }
}

// What tells a woman's face from a man's beyond that: a higher, arched brow under a rounder
// forehead, a jaw that tapers to a smaller chin, fuller cheeks and lips, a finer nose and a
// slimmer neck. Every vertex takes its share by its place on the base shape, in millimetres
// round the eyes, so each mix moves the same vertices and what lies together stays together.
// For each one: its number, how much narrower, then millimetres outwards, up and forwards.
let womanly
function womanFace() {
  if (womanly) return womanly
  const { shapes: [rest], marks, vertices } = load(), eyeX = rest[0]*1000, list = []
  const noseY = (rest[7] - rest[1])*1000, noseZ = (rest[8] - rest[2])*1000, seam = (rest[10] - rest[1])*1000, mouthZ = (rest[11] - rest[2])*1000
  // The marks on the nose and the mouth follow their vertices. Eyes and joints stay.
  for (let i = 2; i < marks + vertices; i += i === 3 ? marks - 3 : 1) {
    const ax = Math.abs(rest[3*i])*1000, y = (rest[3*i+1] - rest[1])*1000, z = (rest[3*i+2] - rest[2])*1000
    if (ax > 110 || y > 90 || y < -200) continue
    // Lids and eyeballs keep their fit.
    const open = 1 - (1 - ease(Math.abs(ax - eyeX), 15, 27))*(1 - ease(Math.abs(y), 8, 17)), front = ease(z, -38, -12)
    const brow = ease(y, 8, 17)*(1 - ease(y, 24, 62))*front*(1 - ease(ax, 54, 72))
    const ridge = bump(y - 15, 10)*(1 - ease(ax, 34, 54))*front*open
    const forehead = bump(y - 54, 22)*(1 - ease(ax, 28, 62))*front
    // The corners of the mouth stay on the dark behind the lips.
    const lower = ease(-y, 38, 96)*ease(z, -84, -30)*ease(y, -152, -118)*ease(ax, 24, 46)
    const chin = bump(y + 108, 17)*ease(z, -8, 14)*(1 - ease(ax, 26, 44))
    const cheek = bump(ax - 46, 15)*bump(y + 27, 15)*ease(z, -32, -6)*open
    const tip = bump(ax, 15)*bump(y - noseY, 13)*ease(z, noseZ - 24, noseZ - 8)
    const bridge = bump(ax, 9)*bump(y + 14, 12)*ease(z, 12, 24), wings = bump(ax - 15, 9)*bump(y - noseY + 4, 10)*ease(z, noseZ - 32, noseZ - 16)
    // The lips meet a little under the mark. They swell away from that line, which stays closed
    // in front of the dark behind it.
    const part = y - seam + .7, lips = bump(ax, 19)*bump(part, 13)*ease(z - mouthZ + .016*ax*ax, -2, .5)*ease(Math.abs(part), 1.5, 6)
    const neck = ease(-y, 118, 140)*(1 - ease(-y, 152, 182))*(1 - ease(ax, 70, 100))
    const narrow = .17*lower + .1*chin + .12*tip + .1*wings + .03*neck
    const outwards = 1.8*cheek
    const up = (.6 + 4*bump(ax - 43, 11) - 1.2*bump(ax - 8, 12))*brow + .8*tip + 3*lips*Math.sign(part)
    const forwards = -1.5*ridge + 1.5*forehead + 2*cheek - 1.5*tip - .8*bridge + 2.4*lips - .03*neck*(z + 98)
    if (Math.abs(narrow) > 1e-4 || Math.hypot(outwards, up, forwards) > .005) list.push(i, narrow, outwards, up, forwards)
  }
  return womanly = Float32Array.from(list)
}
// A woman's brows are finer by two fifths, whatever the slider says. browAt widens by .45 a step.
const browsOf = o => ((1 + .45*o.brows)*(.6 + .4*o.figure) - 1)/.45

// Local relief on the same hm08 vertices, in the unscaled rest pose. The
// underlying muscle targets also change fat distribution and hip width.
function legDetail(points, parts, joints, number, { muscle, weight }) {
  const legs = ['left', 'right'].map(side => ['UpperLeg', 'LowerLeg', 'Foot'].map(name => joints[number(side + name)]))
  const tone = (.35 + .65*muscle)*(1 - .5*Math.max(0, weight))
  for (const { name, first, count } of parts) if (name === 'legs' || name === 'briefs') {
    for (let i = 3*first; i < 3*(first+count); i += 3) {
      const x = points[i], y = points[i+1], z = points[i+2], side = Math.sign(x)
      const [hip, knee, ankle] = legs[Number(x < 0)]
      const thigh = y >= knee[1], a = thigh ? hip : knee, b = thigh ? knee : ankle
      const t = (a[1] - y)/(a[1] - b[1])
      // Leave both ends at the original size, including the ankle seam.
      const fade = thigh ? ease(t, .35, .55) : ease(t, .78, .55)
      if (!fade) continue
      const dx = x - a[0] - t*(b[0] - a[0]), dz = z - a[2] - t*(b[2] - a[2])
      const r = Math.hypot(dx, dz) || 1, out = side*dx/r, front = dz/r
      // Centre and direction of a muscle belly around the limb.
      const swell = (at, length, lateral, forward) => bump(t-at, length)*Math.max(0, lateral*out + forward*front)**4
      // The medial quadriceps head ends lower than the lateral head.
      // Both calf heads taper to the Achilles, with a ridge beside the shin.
      const mm = thigh
        ? 12*swell(.61, .22, .96, .28) + 10*swell(.79, .13, -.81, .58) +
          14*swell(.57, .25, 0, 1) + 12*swell(.57, .20, 0, -1)
        : 14*swell(.36, .20, -.60, -.80) + 13*swell(.29, .20, .66, -.75) +
          7*swell(.31, .26, .72, .69) + 4*swell(.28, .18, -.95, -.31)
      const patella = 3*bump(y-knee[1], .026)*Math.max(0, front)**5
      const lift = fade*(tone*mm + patella)/1000
      points[i] += lift*dx/r
      points[i+2] += lift*dz/r
    }
  }
}

// The palette as light skin really reflects: the fairest tones are never white.
function skinColour(name) {
  const c = new Color(skinTones[name]), bright = c.r*.21 + c.g*.72 + c.b*.07
  // Keep more blue in mid and dark tones under the warm key light.
  const cool = 1 - ease(bright, .06, .48)
  return c.multiply(new Color(1 - .20*bright - .08*cool, .95 - .24*bright, .93 - .26*bright + .15*cool))
}

// The central quads and surrounding rings are part of the skin, with their
// original bone weights. A little relief and a warm tint follow each shape.
function chestDetail(points, { first, count, nipples }) {
  const colours = new Float32Array(3*count).fill(1)
  const at = i => [...points.subarray(3*(first+i), 3*(first+i+1))]
  for (const quad of nipples) {
    const [a, b, c, d] = quad.map(at), centre = add([0, 0, 0], add(add(a, b), add(c, d)), .25)
    const normal = unit(cross(sub(c, a), sub(d, b)))
    for (let i = 0; i < count; i++) {
      const p = at(i), r = 1000*Math.hypot(...sub(p, centre))
      if (r >= 15) continue
      const rim = 1 - ease(r, 8, 15), tip = 1 - ease(r, 1, 5)
      const pigment = .75*rim + .25*tip
      colours.set([1 - .41*pigment, 1 - .68*pigment, 1 - .56*pigment], 3*i)
      points.set(add(p, normal, .0005*rim + .002*tip), 3*(first+i))
    }
  }
  return colours
}

// How far a full pucker brings the lips forward, in millimetres, and how much closer together, by the distance from the middle.
const pursed = across => [6*(1-ease(across, 8, 36)), .34*(1-ease(across, 20, 46))]

// How far a full smile takes a place on the face, in millimetres, from its distance to the middle and its height and depth from the
// mouth: aside, up and forward. The corners go out, up and back along the cheek muscles and the lips follow in a curve. The cheeks
// rise and fill out above a fold from the nose to outside the mouth.
function smiled(ax, up, deep) {
  const held = ease(deep, -40, -20), lips = held*(1 - ease(up, 5, 32))*(1 - ease(-up, 4, 27)), out = 1 - ease(ax, 26, 50), t = Math.min(1, ax/24)
  const fold = ease(ax - 31 + .42*up, -7, 9), cheek = ease(deep, -66, -30)*fold*bump(ax - 41, 19)*bump(up - 27, 22)*(1 - ease(up, 14, 46))
  return [5.5*t*out*lips + .8*cheek, 7.8*t**1.7*out*lips + 4.4*cheek, -(1 + 2.4*t*t)*out*lips + 5*cheek]
}
// How far fully raised brows take a place of the base shape up, in millimetres from between the eyes. The edge of the upper lid stays,
// so a blink still closes, and the skin between unfolds. The forehead gives way up to where hats and hair begin.
function raised(x, y, z, eyeX) {
  const t = (Math.abs(x) - eyeX + 16)/40, along = clamp(t), middle = 14.5 + 5*Math.sin(along*Math.PI) - 4*t
  const arch = 4.2 + 1.8*Math.sin(along*Math.PI) - 1.4*ease(-t, 0, .4)
  return arch*ease(y, 6.5, Math.max(12, middle - 1))*(1 - ease(y, middle + 6, 56))*(1 - ease(Math.abs(x), 54, 72))*ease(z, -45, -18)
}
// At rest the corners of the base shape hang. This share of the lift of a smile brings them level.
const LEVEL = .3

// The face sliders, colours and expressions, in millimetres around the eyes.
function* face(body, o, skinPart, spent) {
  const { points, eyes, nose, mouth } = body, rest = load().shapes[0], marks = load().marks
  const eyeY = eyes[0][1], eyeZ = eyes[0][2], eyeX = eyes[0][0]*1000
  const noseY = (nose[1] - eyeY)*1000, noseZ = (nose[2] - eyeZ)*1000, mouthY = (mouth[1] - eyeY)*1000, mouthZ = (mouth[2] - eyeZ)*1000
  const width = 1 + .07*o.headWidth, length = 1 + .06*o.headLength, jaw = .11*o.jaw, eyeSize = 1 + .1*o.eyeSize
  const skin = skinColour(o.skin), colours = new Float32Array(skinPart.count*3)
  // The lips of the first shape find the seam, whatever the profile.
  const restEye = [0, 1, 2].map(k => rest[k]*1000), restMark = (i, k) => rest[3*i + k]*1000, tone = skin.r*.21 + skin.g*.72 + skin.b*.07
  const bend = place => {
    // Moves one point near the head. Returns what the colours need.
    let [x, y, z] = place
    const ax = Math.abs(x), side = Math.sign(x), head = ease(y, -150, -105)*(1 - ease(ax, 100, 120))
    const socket = (1-ease(Math.abs(ax-eyeX), 11, 23))*(1-ease(Math.abs(y), 7, 19))*ease(z, -7, 7)
    const ear = ease(ax, 61, 72)*bump(y+11, 40)*bump(z+71, 32)
    const lower = ease(-y, 27, 84)*ease(z, -78, 0)
    const tip = bump(ax, 16)*bump(y-noseY, 14)*ease(z, noseZ-24, noseZ-8), bridge = bump(ax, 10)*bump(y-noseY*.58, 16)*ease(z, 10, 26)
    x += socket*(x-side*eyeX)*(eyeSize-1) + ear*(x-side*63)*.16*o.ears
    y += socket*(y*(eyeSize-1)) + ear*(y+10)*.16*o.ears + tip*5*o.noseTip
    z += ear*(z+71)*.16*o.ears + tip*21*.22*o.noseSize + bridge*(o.noseBridge > 0 ? 4 : 2.5)*o.noseBridge
    x *= (1+jaw*lower*head)*(1+tip*.2*o.noseWidth)*(1+(width-1)*head)
    y *= 1+(length-1)*head
    // Expressions, on the finished proportions. The jaw takes what lies below the lips with it.
    const below = ease(-(y/length-mouthY), .15, 1.15), drop = ease(z, mouthZ-32, mouthZ+4)*(1-ease(ax, 8, 31))*head
    const smile = smiled(ax, y/length - mouthY, z - mouthZ).map(v => v*head)
    // A pucker moves the space round the mouth as one, so lips that meet stay together.
    const purse = (1-ease(Math.abs(y/length-mouthY), 9, 25))*ease(z, mouthZ-32, mouthZ-8)*head
    y += LEVEL*smile[1]*(1 - ease(y/length - mouthY, 6, 22))
    return { at: [x, y, z], ax, socket, ear, below, drop, smile, purse, side }
  }
  const { lips: lipOf, lids, rest: home } = mouthAndLids(), first = skinPart.first, bent = new Array(skinPart.count)
  // For live expressions: the vertices that each one moves, and where it takes them.
  const still = Object.fromEntries(expressions.map(name => [name, 0]))
  const moved = o.expressions === 'live' ? targetNames.map(name => ({ name, ids: [], at: [], face: { ...still, [name]: 1 } })) : []
  for (let i = first; i < first + skinPart.count; i++) {
    if (!(i & 63) && spent()) yield
    const p = [points[3*i]*1000, (points[3*i+1]-eyeY)*1000, (points[3*i+2]-eyeZ)*1000]
    if (p[1] > -160 && Math.abs(p[0]) < 120) bent[i - first] = { p, ...bend(p) }
  }
  // Each eye in its own millimetres, from the nose to the temple, as the sliders have left it.
  const eye = { across: eyeSize*width, up: eyeSize*length, middle: eyeX*width }
  const inEye = (side, [x, y, z]) => [(side*x - eye.middle)/eye.across, y/eye.up, z]
  const linesOf = side => lidLines(lids[side].map(ids => ids.map(i => inEye(side, bent[i - first].at))))
  const linesNow = function* () { const right = linesOf(1); if (spent()) yield; return { 1: right, [-1]: linesOf(-1) } }
  if (spent()) yield
  let lines = yield* linesNow()
  // Relax the resting lid while keeping both ends of the slider.
  const opening = o.eyeOpening - .27*(1 - Math.abs(o.eyeOpening))
  if (opening) {
    // The eye stays as it is and the lids slide over it. Lashes, tears and a blink start from where they end.
    for (const found of bent) if (found) {
      const side = found.side || 1, [across, up, forward] = openLids(lines[side], inEye(side, found.at), opening, o.detail === 'low')
      found.at = [side*(eye.middle + across*eye.across), up*eye.up, forward]
    }
    lines = yield* linesNow()
  }
  // How far the lips of this face stand apart, and a little more to press them together.
  const apart = Math.max(0, bent[lipMarks.upperEdge - first].at[1] - bent[lipMarks.lowerRidge - first].at[1]) + .5
  for (let i = first; i < first + skinPart.count; i++) {
    if (!(i & 63) && spent()) yield
    const c = 3*(i - first), found = bent[i - first]
    let shade = 1, flush = 0
    if (found) {
      const { at, ax, socket, ear, below, drop, smile, purse, side, p: [, y, z] } = found, [rx, ry, rz] = home[i - first], lip = lipOf[i - first], wide = Math.abs(rx)
      const mx = Math.abs(restMark(marks + i, 0)), my = restMark(marks + i, 1) - restMark(3, 1), mz = restMark(marks + i, 2) - restMark(3, 2)
      const inner = (1-ease(mx, 17, 27))*(1-ease(Math.abs(my), 6, 17))*(1-ease(mz+.016*mx*mx, -2, 1))*ease(mz, -32, -18)
      const seam = bump(ry - lipLine(rx) + .4, 1.5)*(1 - ease(wide, 21.5, 25))*ease(rz, 9, 15)
      // Round the eye: the root of the lashes, the wet edge of the lower lid and the corner by the nose.
      const [across, up, forward] = inEye(side || 1, at), line = lines[side || 1], near = Math.abs(across) < 18 && Math.abs(up) < 12 && forward > 4
      let lash = 0
      if (near) {
        const upper = lidAt(line.upper, across), lowest = lidAt(line.lower, across), within = ease(across - line.inner, 1, 5)*ease(line.outer - across, -1, 1)
        lash = bump(up - upper - .5, 1.1)*within*ease(forward, 9, 14)
        const corner = bump(across - line.inner + 1.4, 2.8)*bump(up - lidAt(line.lower, line.inner) - .3, 2)*ease(forward, 6, 11)
        flush += .42*corner + .3*bump(up - lowest + .1, .7)*within*ease(forward, 8, 12)
      }
      shade = (1-.16*socket-.3*seam-.13*ear)*(1-.91*inner)*(1-.52*lash)
      flush += .23*bump(ax-43, 22)*bump(y+33, 22)*ease(z, -30, 5) + .26*bump(ax, 14)*bump(y-noseY, 12)*ease(z, noseZ-20, noseZ) + .28*ear + .05*bump(ax, 22)*bump(y-mouthY+30, 16)
      // At rest the lips meet: the lower one comes up under the upper one, from corner to corner.
      if (lip >= 0) {
        const along = (1 - .2*ease(wide, 8, 20))*(1 - ease(wide, 21.5, 23.2)), top = 1 - ease(-72.5 - ry, .3, 6), edge = 1 - ease(ry + 71.6, 0, 5)
        at[1] += (lip*top*(.6*apart + .3) - (1 - lip)*edge*.4*apart)*along
      }
      const open = (lip >= 0 ? lip : below)*drop, [x0, y0, z0] = at, [ahead, together] = pursed(ax)
      const by = raised(restMark(marks + i, 0), restMark(marks + i, 1) - restEye[1], restMark(marks + i, 2) - restEye[2], restEye[0])
      const show = e => {
        const to = [x0, y0, z0]
        to[1] += e.browLift*by
        to[1] += e.speech*-7*open + e.smile*smile[1]
        to[2] += e.speech*-2*open + e.smile*smile[2] + e.pucker*purse*ahead
        to[0] += e.smile*side*smile[0] - e.pucker*purse*together*x0
        // Each lid follows its own expression, from where it rests.
        const lid = near && inEye(side || 1, [x0, y0, z0]), slide = ([, up, forward], by = 1) => { to[1] += by*(up - lid[1])*eye.up; to[2] += by*(forward - lid[2]) }
        if (e.blink && near) slide(shut(line, lid, e.blink))
        if (e.smile && near) slide(squint(line, lid), e.smile)
        if (e.lids && near) slide(lift(line, lid, o.detail === 'low'))
        return [to[0]/1000, to[1]/1000 + eyeY, to[2]/1000 + eyeZ]
      }
      points.set(show(o), 3*i)
      for (const one of moved) {
        const to = show(one.face)
        if (to.some((v, k) => Math.fround(v) !== points[3*i + k])) { one.ids.push(i); one.at.push(...to) }
      }
    }
    const fade = 1 - .45*tone
    colours.set([skin.r*shade*(1+.05*flush), skin.g*shade*(1-1.3*flush*fade), skin.b*shade*(1-.64*flush*fade)], c)
  }
  for (const one of moved) one.at = Float32Array.from(one.at)
  return { colours, eyeX, eyeY, eyeZ, width, length, eyeSize, mouthY, mouthZ, eye, lines, moved }
}

// One triangle list per cut, shared by every shape and pose.
let room
function trianglesFor(name, count) {
  room ??= JSON.parse(new TextDecoder().decode(drain(unpack(roomTriangles, never))))
  return room[name + count]
}

// Compact every attribute identically, including normalized bone and cloth
// weights. The grip solver still measures the full hand before this step.
function reduceDetail({ name, geometry }, cut = name, adjust = index => index) {
  let index = trianglesFor(cut, geometry.index.count)
  if (!index) return
  index = adjust(index)
  const remap = new Uint16Array(geometry.attributes.position.count), keep = []
  for (const i of index) remap[i] = 1
  for (let i = 0; i < remap.length; i++) if (remap[i]) {
    remap[i] = keep.length
    keep.push(i)
  }
  for (const [key, { array, itemSize, normalized }] of Object.entries(geometry.attributes)) {
    const data = new array.constructor(keep.length*itemSize)
    for (let i = 0; i < keep.length; i++) for (let k = 0; k < itemSize; k++)
      data[i*itemSize+k] = array[keep[i]*itemSize+k]
    geometry.setAttribute(key, new BufferAttribute(data, itemSize, normalized))
  }
  for (const list of Object.values(geometry.morphAttributes)) for (const [n, { name, array }] of list.entries())
    list[n] = Object.assign(new BufferAttribute(Float32Array.from(keep.flatMap(i => [...array.subarray(3*i, 3*i+3)])), 3), { name })
  geometry.setIndex(index.map(i => remap[i]))
}

let parted
// Which lip every vertex belongs to and the skin round each eye, found once on the base shape.
const mouthAndLids = () => parted ?? drain(partFace(never))
function* partFace(spent) {
  if (parted) return parted
  const { at, eyeX } = faceSurface(), [{ index, count }] = load().parts, rest = at.slice(0, count)
  const round = side => {
    const list = []
    for (let t = 0; t < index.length; t += 3) {
      const ids = [index[t], index[t+1], index[t+2]]
      if (ids.every(i => Math.abs(rest[i][0] - side*eyeX) < 21 && Math.abs(rest[i][1]) < 16 && rest[i][2] > 0)) list.push(ids)
    }
    return list
  }
  // The lids of the base shape, for what is painted along them.
  const lids = { 1: round(1), [-1]: round(-1) }
  if (spent()) yield
  const lines = lidLines(lids[1].map(ids => ids.map(i => [rest[i][0] - eyeX, rest[i][1], rest[i][2]])))
  if (spent()) yield
  const lips = yield* lipSides(rest, index, spent)
  return parted ??= { rest, lips, lids, lines }
}

// The grounds a figure is shown on.
const STEP = .18, RAMP = Math.tan(12 * Math.PI/180)

const stands = {
  flat: () => ({ root: 0, ground: () => 0, step: [0, 0] }),
  ramp: () => ({ root: .42*RAMP, ground: (x, z) => (z + .42)*RAMP, step: [.05, -.05] }),
  step: scale => ({ root: 0, ground: (x, z) => z > .06 ? STEP/scale : 0, step: [.20, -.04] }),
  seat: null
}

function groundProp(stand, scale) {
  const step = stand === 'step', depth = step ? .40 : .84, rise = step ? STEP/scale : depth*RAMP
  const geometry = new BoxGeometry(.62, rise, depth).translate(0, rise/2, step ? .06 + depth/2 : 0)
  if (!step) {
    // Shear the box into a wedge that starts at floor level.
    const p = geometry.attributes.position
    for (let i = 0; i < p.count; i++) if (p.getY(i) > 0) p.setY(i, (p.getZ(i) + depth/2)*RAMP + 1e-4)
    geometry.computeVertexNormals()
  }
  return geometry.scale(scale, scale, scale)
}

/** Puts both feet on the ground and bends the legs to suit. */
function standOn(p, name, scale, fitted) {
  const { root, ground, step } = stands[name](scale), sides = ['left', 'right'], at = sides.map(side => p.rest.get(side + 'Foot').toArray().map(v => v/scale))
  // A wide rigid sole banks with the whole plane, even if the toes point outwards.
  const feet = sides.map((side, i) => ({ ankle: add(at[i], [0, 0, step[i]]), heading: fitted && name === 'ramp' ? 0 : headingOf(p, side), contact: 1 }))
  const { feet: planted, hip } = solveFeet({ feet, root, ground, options: { ankle: (at[0][1] + at[1][1])/2, heel: footDefaults.heel, toe: footDefaults.toe } })
  const ankles = feet.map((foot, i) => new Vector3(...add(add(foot.ankle, planted[i].offset), [0, root, 0])).multiplyScalar(scale))
  p.move(0, (root + hip)*scale, 0)
  // Low enough for both legs to reach, since bones do not stretch.
  p.move(0, Math.min(0, ...sides.map((side, i) => {
    const [thigh, knee, foot] = ['UpperLeg', 'LowerLeg', 'Foot'].map(name => p.rest.get(side + name)), at = p.place(side + 'UpperLeg'), long = .998*(thigh.distanceTo(knee) + knee.distanceTo(foot))
    return ankles[i].y + Math.sqrt(long**2 - (at.x - ankles[i].x)**2 - (at.z - ankles[i].z)**2) - at.y
  })), 0)
  sides.forEach((side, i) => placeFoot(p, side, ankles[i], { heading: feet[i].heading, pitch: planted[i].pitch }))
}

// The two neutral adult shapes stand about 1.61 and 1.75 m tall. Give the
// head one fifth of the relative change in stature. Work down from the crown
// so it stays at exactly the requested height, including after a head edit.
// For children, follow Snyder 1977 head-to-stature ratios across 4–14 years
// (including the 5–8% smaller head at 12 and 14) with the same 20% height rule.
// A longer neck stretches from the collar, which lies lower in front, to the chin. The trunk and legs give way to it, so the
// height stays. NECK is how much either way for an average adult, in metres. By eye.
const NECK = .025
function stature({ points, joints }, look, { height, figure, age, neck: longer }, low, crown, number, isChild = false) {
  const neck = joints[number('neck')][1], axis = joints[number('head')][2]
  // Vertex 1126 is the midline chin on the shared hm08 skin surface (matching people.test.js).
  const chin = look.eyeY - .12, tip = points[3*1126 + 1]
  let ratio
  if (isChild) {
    const currentHeadShare = (crown - tip)/(crown - low)
    const targetHeadShare = 1/childHeadsTall[age - 4]
    ratio = (targetHeadShare/currentHeadShare)*(.2 + .8*childHeight(age)/height)
  } else {
    ratio = .2 + .8*mixed(1.61, 1.75, figure)/height
  }
  const lift = (crown - chin)*(1 - ratio), stretch = longer*NECK*(crown - low)/1.68, neckZ = joints[number('neck')][2]
  const legA = isChild ? low + .12*(neck - low) : .14, legB = isChild ? low + .55*(neck - low) : .67
  const trunkA = isChild ? low + .72*(neck - low) : 1, trunkB = isChild ? neck - .05 : neck - .07
  function adjust(p, i) {
    const y = p[i+1]
    // Spread the difference through legs and trunk. Keep the feet still
    // and translate the whole hand together so its grip doesn't stretch.
    const up = .65*ease(y, legA, legB) + .35*ease(y, trunkA, trunkB), body = lift*up
    const drop = stretch*up*(1 - ease(y + .25*(p[i+2] - neckZ), neck - .015, tip + .02))
    const head = ease(y, neck - .04, chin)
    p[i] *= 1 + head*(ratio - 1)
    p[i+1] += mixed(body, (crown - y)*(1 - ratio), head) - drop - low
    p[i+2] += head*(p[i+2] - axis)*(ratio - 1)
  }
  for (let i = 0; i < points.length; i += 3) adjust(points, i)
  for (const { at } of look.moved) for (let i = 0; i < at.length; i += 3) adjust(at, i)
  for (const joint of joints) adjust(joint, 0)
  // Eyes, hair and hats use the original head units, including for points
  // on the shoulders where long locks come to rest.
  return { ratio, eyeY: (crown - low)/ratio + (look.eyeY - crown), eyeZ: axis/ratio + (look.eyeZ - axis) }
}

/**
 * A whole invented adult, dressed, facing +Z with the soles on Y=0. height is the
 * stature from floor to crown without hair. One body for every figure, age, weight
 * and muscle. Skin colour never changes a shape. Nobody younger than 25 is modelled.
 */
export function human(options) { return drain(humanSteps(options)) }

/**
 * A whole invented child (4–14 years), always fully dressed, facing +Z with the
 * soles on Y=0. height defaults to the Snyder 1977 median stature for age.
 */
export function child(options) { return drain(childSteps(options)) }

const jewelleryDefaults = {
  earrings: 'none', necklace: 'none', ring: 'none', bracelet: 'none', watch: 'none', watchStrap: 'style', watchDial: 'style', metal: 'gold'
}

/** Child generator in steps for a host that spreads the work over several frames. */
export function* childSteps({ skinMap: photo, held, ...options } = {}, spent = never) {
  const o = { detail: 'high', skin: 'light', hair: 'short', hairDetail: 'high', hairColour: 'brown',
    eyebrowColour: 'followHair', eyes: 'brown', top: 't-shirt', pattern: 'plain', shirt: 'teal',
    sleeves: 'rolled', jacket: 'none', jacketColour: 'navy', jacketPattern: 'plain', lapelColour: 'jacket', waistcoat: 'none', waistcoatBack: 'waistcoat', waistcoatLapels: 'no',
    trousers: 'denim', shoes: 'charcoal', bottom: 'trousers', skirt: 'navy', skirtPattern: 'plain', socks: 'none',
    shoeStyle: 'trainers', shoeDetail: 'high', trouserDetail: 'high', hat: 'none', hatColour: 'green', hatDetail: 'high',
    partyPattern: 'dots', eyeDetail: 'high', glasses: 'none', glassesColour: 'black', lenses: 'clear',
    ...jewelleryDefaults,
    headphones: 'none', headphonesColour: 'black', stand: 'flat', hold: 'none', skeleton: 'none', animation: 'none', expressions: 'none', meshes: 'parts',
    ...Object.fromEntries(Object.entries(childRanges).map(([key, [,, value]]) => [key, value])) }
  for (const key of Object.keys(options)) if (!Object.hasOwn(o, key)) throw RangeError('Unknown option: ' + key)
  for (const [key, value] of Object.entries(options)) if (value !== undefined) o[key] = value
  if (!Number.isInteger(o.age) || o.age < childRanges.age[0] || o.age > childRanges.age[1]) {
    throw RangeError(`Expected age from ${childRanges.age[0]} to ${childRanges.age[1]} in whole years`)
  }
  if (o.height === null) o.height = childHeight(o.age)
  for (const [key, [least, most]] of Object.entries(childRanges)) {
    if (!Number.isFinite(o[key]) || o[key] < least || o[key] > most) throw RangeError(`Expected ${key} from ${least} to ${most}`)
  }
  for (const [key, table] of Object.entries({ skin: skinTones, hairColour: hairColours, eyes: eyeColours, hair: childHairStyles, stand: stands, hold: holds, skeleton: rigs })) {
    if (typeof o[key] !== 'string' || !Object.hasOwn(table, o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  for (const key of ['shirt', 'trousers', 'shoes', 'skirt', 'hatColour', 'jacketColour']) {
    if (clothHex(o[key]) === null) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  for (const [key, choices] of Object.entries({ detail: ['high', 'medium', 'low'], meshes: ['parts', 'merged'], animation: ['none', 'walk'], expressions: ['none', 'live'], shoeStyle: ['trainers', 'leather', 'boots', 'sandals'], shoeDetail: ['high', 'low'], trouserDetail: ['high', 'low'], eyeDetail: ['high', 'low'], hat: hatShapes,
    partyPattern: ['dots', 'spiral', 'stars', 'gores', 'confetti', 'zigzag'], hatDetail: ['high', 'low'], hairDetail: ['high', 'low'], top: ['t-shirt', 'tank-top', 'long-sleeve', 'button-up', 'hoodie'], sleeves: ['rolled', 'elbow', 'long'], jacket: jacketCuts, waistcoatLapels: ['no', 'yes'], jacketPattern: ['plain', 'stripes', 'checks', 'marl'], pattern: ['plain', 'stripes', 'checks', 'marl', 'two-tone'],
    bottom: skirtCuts, skirtPattern: ['plain', 'stripes', 'checks', 'marl'], glasses: glassesShapes, glassesColour: Object.keys(frameColours), lenses: ['clear', 'dark'],
    headphones: headphoneShapes, headphonesColour: Object.keys(headphoneColours) })) {
    if (!choices.includes(o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  if (o.eyebrowColour !== 'followHair' && (typeof o.eyebrowColour !== 'string' || !Object.hasOwn(hairColours, o.eyebrowColour))) {
    throw RangeError(`Unknown eyebrowColour: ${o.eyebrowColour}`)
  }
  if (photo && (!(photo.width > 0 && photo.height > 0) || photo.data?.length !== photo.width*photo.height*4)) throw RangeError('Expected a skin map as { data, width, height } in RGBA')
  if (!Number.isInteger(o.seed) || !Number.isInteger(o.moles)) throw RangeError('Expected seed and moles as whole numbers')
  if (held && !['left', 'right', 'both'].includes(o.hold)) throw RangeError('Choose the hand that holds it: left, right or both')
  return yield* buildPerson({
    ...o, figure: .25, muscle: 0, beard: 'none', beardColour: 'followHair', moustacheColour: 'followHair', grey: 0,
    complexion: 'random', shoeEU: 0, heelRise: .036,
    pocketSquare: 'none', pocketSquareColour: 'white', lapelFlower: 'none',
    tucked: 'no', braces: 'none', bracesColour: 'brown', tie: 'none', tieColour: 'navy', tiePattern: 'plain', tieAccent: 'auto', tieKnot: 'tie',
    scarf: 'none', scarfColour: 'red', scarfPattern: 'plain',
    rest: 'none', legs: 'apart', feet: 'floor',
    ...Object.fromEntries(Object.entries(restRanges).map(([key, [,, value]]) => [key, value]))
  }, { photo, held, isChild: true }, spent)
}

/** The same person for a host that spreads the work over several frames. It yields wherever `spent()` is true. */
export function* humanSteps({ skinMap: photo, apronMap, held, ...options } = {}, spent = never) {
  const o = { detail: 'high', skin: 'light', complexion: 'random', hair: 'short', hairDetail: 'high', beard: 'none', hairColour: 'brown',
    eyebrowColour: 'followHair', beardColour: 'followHair', moustacheColour: 'followHair',
    eyes: 'brown', top: 't-shirt', pattern: 'plain', shirt: 'teal', trousers: 'denim', shoes: 'charcoal',
    bottom: 'trousers', skirt: 'navy', skirtPattern: 'plain', socks: 'none',
    tights: 'none', nails: 'none', nailLength: 'short', lipstick: 'none', eyeMakeup: 'none', blush: 'none',
    apron: 'none', apronLength: 'full', apronStraps: 'leather', apronBack: 'crossed',
    shoeStyle: 'classic', shoeEU: 0, shoeDetail: 'high', trouserDetail: 'high', hat: 'none', hatColour: 'green', hatDetail: 'high', partyPattern: 'dots', eyeDetail: 'high',
    glasses: 'none', glassesColour: 'black', lenses: 'clear', headphones: 'none', headphonesColour: 'black',
    sleeves: 'rolled', jacket: 'none', jacketColour: 'navy', jacketPattern: 'plain', lapelColour: 'jacket', waistcoat: 'none', waistcoatBack: 'waistcoat', waistcoatLapels: 'no', pocketSquare: 'none', pocketSquareColour: 'white', lapelFlower: 'none',
    collar: 'standard', shirtButtons: 'buttons',
    tucked: 'no', braces: 'none', bracesColour: 'brown', tie: 'none', tieColour: 'navy', tiePattern: 'plain', tieAccent: 'auto', tieKnot: 'tie', scarf: 'none', scarfColour: 'red', scarfPattern: 'plain',
    ...jewelleryDefaults,
    stand: 'flat', hold: 'none', rest: 'none', legs: 'apart', feet: 'floor', skeleton: 'none', animation: 'none', expressions: 'none', meshes: 'parts',
    ...Object.fromEntries(Object.entries(humanRanges).map(([key, [,, value]]) => [key, value])) }
  for (const key of Object.keys(options)) if (!Object.hasOwn(o, key)) throw RangeError('Unknown option: ' + key)
  for (const [key, value] of Object.entries(options)) if (value !== undefined) o[key] = value
  for (const [key, [least, most]] of Object.entries(humanRanges)) {
    if (!Number.isFinite(o[key]) || o[key] < least || o[key] > most) throw RangeError(`Expected ${key} from ${least} to ${most}`)
  }
  if (o.shoeEU !== 0) {
    if (!Number.isInteger(o.shoeEU) || o.shoeEU < 36 || o.shoeEU > 46)
      throw RangeError('Expected shoeEU 36–46 or 0 for relative sizing')
    if (o.shoes === 'none' || o.shoeStyle === 'classic')
      throw RangeError('shoeEU requires a fitted shoe style')
  }
  for (const [key, table] of Object.entries({ skin: skinTones, hairColour: hairColours, eyes: eyeColours, hair: hairStyles, beard: beardStyles, stand: stands, hold: holds, skeleton: rigs })) {
    if (typeof o[key] !== 'string' || !Object.hasOwn(table, o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  for (const key of ['shirt', 'trousers', 'shoes', 'tights', 'nails', 'apron']) {
    if (o[key] !== 'none' && clothHex(o[key]) === null) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  for (const key of ['skirt', 'hatColour', 'jacketColour', 'pocketSquareColour', 'tieColour', 'scarfColour']) {
    if (clothHex(o[key]) === null) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  for (const [key, choices] of Object.entries({ detail: ['high', 'medium', 'low'], meshes: ['parts', 'merged'], animation: ['none', 'walk'], expressions: ['none', 'live'], rest: ['none', 'left', 'right', 'both'], legs: Object.keys(crossings), feet: ['floor', 'ring'], shoeStyle: shoeStyles, shoeDetail: ['high', 'low'], trouserDetail: ['high', 'low'], eyeDetail: ['high', 'low'], hat: hatShapes,
    partyPattern: ['dots', 'spiral', 'stars', 'gores', 'confetti', 'zigzag'], hatDetail: ['high', 'low'], hairDetail: ['high', 'low'], top: ['t-shirt', 'tank-top', 'long-sleeve', 'polo', 'button-up', 'roll-neck', 'hoodie', 'christmas-jumper'], sleeves: ['rolled', 'elbow', 'long'], jacket: jacketCuts, waistcoatLapels: ['no', 'yes'], jacketPattern: ['plain', 'stripes', 'checks', 'marl'], pocketSquare: pocketSquareStyles, lapelFlower: ['none', ...Object.keys(lapelFlowerColours)], tucked: ['no', 'yes'], braces: bracesStyles, bracesColour: Object.keys(bracesColours), pattern: ['plain', 'stripes', 'checks', 'marl', 'two-tone'],
    bottom: skirtCuts, skirtPattern: ['plain', 'stripes', 'checks', 'marl'], nailLength: ['short', 'long'] })) {
    if (!choices.includes(o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  for (const [key, choices] of Object.entries({ glasses: glassesShapes, glassesColour: Object.keys(frameColours), lenses: ['clear', 'dark'], headphones: headphoneShapes, headphonesColour: Object.keys(headphoneColours),
    apronLength: ['full', 'short'], apronStraps: ['leather', 'cloth'], apronBack: ['crossed', 'neck'],
    collar: ['standard', 'wing'], shirtButtons: ['buttons', 'studs'], tie: tieShapes, tiePattern: tiePatterns, scarf: scarfShapes, scarfPattern: scarfPatterns })) {
    if (!choices.includes(o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  if (o.shirt === 'none' || o.jacket !== 'none') o.apron = 'none'
  if (apronMap !== undefined) checkApronMap(apronMap, o.apron)
  // A tie needs a collar and a scarf a shirt under it. Without them they are left out, as the studio shows.
  if (o.shirt === 'none' || o.top === 't-shirt' || o.top === 'tank-top' || o.top === 'long-sleeve' || o.top === 'roll-neck' || o.top === 'hoodie' || o.top === 'christmas-jumper') o.tie = 'none'
  if (o.shirt === 'none') o.jacket = 'none'
  if (o.shirt === 'none' || !['trousers', 'wide', 'shorts'].includes(o.bottom) || o.trousers === 'none') { o.tucked = 'no'; o.braces = 'none' }
  if (o.top === 'tank-top') o.braces = 'none'
  if (o.braces !== 'none') o.tucked = 'yes'
  if (o.shirt === 'none') o.scarf = 'none'
  if (photo && (!(photo.width > 0 && photo.height > 0) || photo.data?.length !== photo.width*photo.height*4)) throw RangeError('Expected a skin map as { data, width, height } in RGBA')
  for (const [key, choices] of Object.entries({ lipstick: ['none', ...Object.keys(lipstickColours)], eyeMakeup: Object.keys(eyeMakeups), blush: Object.keys(blushes) })) {
    if (!choices.includes(o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  if (o.complexion !== 'random' && !skinNames.includes(o.complexion)) throw RangeError('Unknown complexion: ' + o.complexion)
  if (!Number.isInteger(o.seed) || !Number.isInteger(o.moles)) throw RangeError('Expected seed and moles as whole numbers')
  if (!Number.isInteger(o.age)) throw RangeError('Expected age in whole years')
  if (!Number.isInteger(o.surfaceTurn)) throw RangeError('Expected surfaceTurn in whole degrees')
  if (held && !['left', 'right', 'both'].includes(o.hold)) throw RangeError('Choose the hand that holds it: left, right or both')
  if (o.bottom === 'dress' && o.shirt === 'none') throw RangeError('A dress takes its colour from the shirt. Choose a shirt colour')
  return yield* buildPerson(o, { photo, apronMap, held, isChild: false }, spent)
}

const sockColours = { white: 0xf2f0ec, dark: 0x25262b, grey: 0x8b8e95 }

function* buildPerson(o, { photo, apronMap, held, isChild }, spent) {
  if (o.headphones === 'over-ear' && o.hat !== 'none') throw RangeError('The band of the headphones needs the crown of the head. Choose headphones or a hat')
  for (const [key, choices] of Object.entries({
    socks: ['none', ...Object.keys(sockColours)], earrings: earringShapes, necklace: necklaceShapes, ring: ringPlaces,
    bracelet: braceletStyles, watch: watchStyles, metal: Object.keys(metalColours)
  })) {
    if (!choices.includes(o[key])) throw RangeError(`Unknown ${key}: ${o[key]}`)
  }
  // An over-ear cushion encloses the lobe and leaves no room for a hanging earring.
  if (isChild && o.headphones === 'over-ear') o.earrings = 'none'
  // A long sleeve covers the wrist, and what is worn there.
  if (o.jacket !== 'none' || o.shirt !== 'none' && (o.top === 'long-sleeve' || o.top === 'roll-neck' || o.top === 'hoodie' || o.top === 'christmas-jumper' || o.top === 'button-up' && o.sleeves === 'long')) o.watch = o.bracelet = 'none'
  // A live face is built at rest. The chosen expressions are where its targets start.
  const live = o.expressions === 'live' && rigs[o.skeleton], start = expressions.map(name => o[name])
  if (live) for (const name of expressions) o[name] = 0
  else o.expressions = 'none'
  const blazer = { facing: chosenDye(o, 'lapelColour', 'jacket'), vest: chosenDye(o, 'waistcoat', 'none') }
  const waistcoatBack = chosenDye(o, 'waistcoatBack', 'waistcoat')
  // On its own a waistcoat is a whole garment over the shirt, with the small things a blazer has.
  const ownWaistcoat = o.shirt !== 'none' && o.jacket === 'none' && blazer.vest
  if (o.jacket !== 'blazer' && o.jacket !== 'coat' && !ownWaistcoat) o.pocketSquare = o.lapelFlower = 'none'
  if (ownWaistcoat) o.braces = 'none'
  const tieAccent = chosenDye(o, 'tieAccent', 'auto'), tieKnot = chosenDye(o, 'tieKnot', 'tie'), watchHex = { strap: chosenHex(o, 'watchStrap', 'style'), dial: chosenHex(o, 'watchDial', 'style') }
  const lowDetail = o.detail === 'low'
  // At conversational distance keep the full facial surface and use the room cut of the clothes.
  const lightClothes = o.detail !== 'high'
  if (lightClothes) o.hatDetail = o.shoeDetail = o.trouserDetail = 'low'
  if (lowDetail) o.eyeDetail = 'low'
  if (o.detail === 'medium') {
    o.eyeDetail = 'high'
    o.hairDetail = 'low'
  }
  const outfit = lightClothes ? { ...o, detail: 'low' } : o
  const facialHair = {}
  for (const region of ['eyebrow', 'beard', 'moustache']) {
    const key = region + 'Colour', value = o[key]
    if (value !== 'followHair' && (typeof value !== 'string' || !Object.hasOwn(hairColours, value))) throw RangeError(`Unknown ${key}: ${value}`)
    facialHair[region] = new Color(hairColours[value === 'followHair' ? o.hairColour : value])
  }
  const glass = held && vessel(held)
  const plan = o.stand === 'seat' ? restPlan(o, holds[o.hold], glass ? glass.at - glass.from : undefined) : undefined

  const dress = o.bottom === 'dress', skirted = o.bottom === 'skirt' || o.bottom === 'dress'
  const shirt = o.shirt !== 'none', trousers = isChild ? true : !skirted && o.trousers !== 'none', shoes = o.shoes !== 'none'
  const classic = shoes && o.shoeStyle === 'classic'
  // Under a jacket a tank top is a T-shirt. Nothing else of it shows.
  const shorts = trousers && o.bottom === 'shorts', tank = shirt && o.top === 'tank-top' && o.jacket === 'none', sewn = { ...outfit, top: o.top === 'tank-top' ? 't-shirt' : o.top, tank, shorts, loose: o.bottom === 'wide' }
  const chest = !shirt && o.figure >= bareChestFrom
  const worn = isChild
    ? { skin: true, shirt: true, trousers: true, feet: true, shoulders: tank, arms: tank, legs: shorts }
    : { skin: true, shirt, trousers, shoes: classic, soles: classic, chest,
      sportsTop: !shirt && !chest, shoulders: tank || !shirt && !chest, arms: tank || !shirt, midriff: !shirt, tuck: !shirt && trousers,
      briefs: !trousers, legs: !trousers || shorts, ankles: (!trousers || shorts) && classic, feet: !classic }
  const { parts: cuts, bones: list, carried } = yield* readBody(spent), parts = cuts.filter(p => worn[p.name])
  yield* layFace(spent)
  if (spent()) yield
  yield* partFace(spent)
  if (spent()) yield
  const body = yield* mixBody(o, spent, isChild), { points } = body, skin = parts[0], look = yield* face(body, o, skin, spent)
  const number = name => list.findIndex(b => b[0] === name)
  if (spent()) yield
  if (!trousers || shorts) legDetail(points, parts, body.joints, number, o)
  let low = Infinity, crown = -Infinity
  for (const { first, count } of parts) for (let i = 3*first+1; i < 3*(first+count); i += 3) {
    low = Math.min(low, points[i]); crown = Math.max(crown, points[i])
  }
  if (spent()) yield
  const { ratio, eyeY, eyeZ } = stature(body, look, o, low, crown, number, isChild)
  const { eyeX, width, length, eyeSize } = look, scale = o.height/(crown - low), headScale = scale*ratio

  const local = i => [points[i]*1000/ratio, (points[i+1]/ratio - eyeY)*1000, (points[i+2]/ratio - eyeZ)*1000]
  const near = part => Array.from({ length: part.index.length/3 }, (_, t) => [0, 1, 2].map(k => local(3*part.index[3*t + k])))
  const torso = parts.find(p => p.name === (shirt ? 'shirt' : chest ? 'chest' : 'sportsTop'))
  const tint = chest && chestDetail(points, torso)
  if (spent()) yield
  const hair = yield* growHairSteps(o.hair, { skin: near(skin).filter(t => t.some(p => p[1] > -270 && Math.abs(p[0]) < 120)), shirt: near(torso), hood: shirt && o.top === 'hoodie' ? Math.max(...near(torso).flat().map(p => p[1])) : undefined, age: isChild ? 25 : o.age, figure: isChild ? .5 : o.figure, jacket: o.jacket, gathered: o.headphones === 'neck', seed: o.seed, detail: lowDetail ? 'room' : o.hairDetail, length: 1 + o.hairLength*(o.hairLength < 0 ? .5 : .3) }, spent)
  if (spent()) yield
  if (hair) {
    // Bake before splitting the UV seam. The same soft contact survives a GLB round trip.
    const light = hair.light()
    for (let i = 0; i < skin.count; i++) {
      if (!(i & 31) && spent()) yield
      const gain = light(...local(3*(skin.first + i)))
      for (let k = 0; k < 3; k++) look.colours[3*i+k] *= gain
    }
  }
  if (spent()) yield
  // The long coat and any skirt underneath share one clearance pass and one set of cloth joints.
  const apron = !isChild && o.apron !== 'none'
  const coat = o.jacket === 'coat', hanging = (skirted || coat || apron) && (yield* fitSkirt(body, cuts, { list, carried, scale, height: o.height, dress, shirt, coat }, spent))
  const skirt = skirted && hanging
  const joints = body.joints.map(([x, y, z]) => [x*scale, y*scale, z*scale])
  if (spent()) yield
  const lastScale = o.shoeStyle === 'boots' || o.shoeStyle === 'sandals' || isChild && o.shoeStyle === 'leather' ? o.height/1.75 : 1
  const footwear = shoes && !classic && (yield* fitShoes(o, clothHex(o.shoes), points, parts, scale, joints, number, spent, lastScale))
  if (spent()) yield
  if (classic) lastClassic(points, parts)
  const triangles = parts.flatMap(part => [...part.index])
  const smoothed = function* (points) {
    const normals = yield* normalSteps(points, triangles, false, spent)
    if (spent()) yield
    // Smooth adjoining skin patches, including where three meet at a shoulder.
    function* join(...names) {
      const vertices = new Map()
      for (const { name, first, count } of parts) if (names.includes(name)) {
        if (spent()) yield
        for (let i = 3*first; i < 3*(first+count); i += 3) {
          const key = [points[i], points[i+1], points[i+2]].join()
          if (!vertices.has(key)) vertices.set(key, [])
          vertices.get(key).push(i)
        }
      }
      for (const positions of vertices.values()) if (positions.length > 1) {
        const n = unit([0, 1, 2].map(k => positions.reduce((sum, i) => sum + normals[i+k], 0)))
        for (const i of positions) normals.set(n, i)
      }
    }
    if (!shirt || tank) yield* join('skin', 'arms', 'chest', 'shoulders', 'midriff', 'tuck')
    if (!trousers || shorts) yield* join('legs', classic ? 'ankles' : 'feet')
    return normals
  }
  if (spent()) yield
  const normals = yield* smoothed(points)
  // The whole body once more with each live expression at 1.
  const faces = []
  for (const { name, ids, at } of look.moved) {
    if (spent()) yield
    const p = points.slice()
    ids.forEach((id, n) => p.set(at.subarray(3*n, 3*n + 3), 3*id))
    faces.push({ name, points: p, normals: yield* smoothed(p) })
  }
  // Bones are only needed when the figure leaves its rest pose or keeps them.
  // A live eye turns inside a socket that carries its width and height, so it stays round under the lids.
  const n = list.length, sockets = live ? [['leftEyeSocket', number('head')], ['leftEye', n], ['rightEyeSocket', number('head')], ['rightEye', n + 2]] : []
  for (const [name] of sockets) joints.push([(name.startsWith('left') ? 1 : -1)*look.eye.middle/1000, eyeY, eyeZ].map(v => v*headScale))
  if (spent()) yield
  const bones = (rigs[o.skeleton] || o.stand !== 'flat' || o.hold !== 'none') && buildBones([...list, ...sockets], joints)
  if (live) for (const side of ['left', 'right']) {
    bones.get(side + 'EyeSocket').scale.set(look.eye.across, look.eye.up, 1)
    bones.get(side + 'EyeSocket').updateMatrixWorld(true)
  }
  if (hanging && bones) skirtBones(bones, hanging)
  if (spent()) yield
  const hem = shirt && trousers ? yield* hemTies(spent) : undefined
  const neck = shirt && bones ? yield* neckTies(spent) : undefined
  const ties = i => hem?.get(i) ?? neck?.get(i) ?? [[...carried.subarray(8*i, 8*i + 4)], [...carried.subarray(8*i + 4, 8*i + 8)]]

  const root = new Group()
  root.name = isChild ? 'Child' : 'Human'
  const mesh = function* (name, source, material, ties, unit = scale) {
    if (spent()) yield
    const { position, colours } = source
    const geometry = yield* surfaceSteps(source, unit, spent)
    if (source.moved) { if (spent()) yield; addTargets(geometry, source, source.moved, unit) }
    if (bones) {
      // Which bones carry each vertex. What sits on the head goes with it.
      const index = [], weight = []
      for (let i = 0; i < position.length/3; i++) { if (!(i & 15) && spent()) yield; const [b, w] = ties?.(i) ?? [[number('head'), 0, 0, 0], [255, 0, 0, 0]]; index.push(...b); weight.push(...w) }
      geometry.setAttribute('skinIndex', new BufferAttribute(Uint8Array.from(index), 4))
      geometry.setAttribute('skinWeight', new BufferAttribute(Uint8Array.from(weight), 4, true))
    }
    const part = new (bones ? SkinnedMesh : Mesh)(geometry, new MeshStandardMaterial({ metalness: 0, vertexColors: Boolean(colours), ...material }))
    part.name = name
    for (const [key, i] of Object.entries(part.morphTargetDictionary ?? {})) part.morphTargetInfluences[i] = start[expressions.indexOf(key)] ?? 0
    root.add(part)
    return part
  }
  const outer = clothHex(o.shirt) ?? clothColours.navy
  const bare = { name: 'skin', color: skinColour(o.skin), roughness: .58 }
  if (spent()) yield
  const complexion = photo ? { data: photo.data, width: photo.width, height: photo.height } : yield* complexionOf(isChild ? { ...o, age: 25, lines: 0 } : o, spent)
  const cloth = { skin: { name: 'skin', roughness: .58, ...yield* skinTexture(o, complexion, facialHair, spent) },
    sportsTop: { name: 'stretch knit', color: outer, roughness: .8, side: DoubleSide },
    briefs: { name: 'stretch knit', color: clothColours.charcoal, roughness: .8, side: DoubleSide },
    shirt: { name: 'jersey', color: clothHex(o.shirt), roughness: .86, side: DoubleSide },
    trousers: { name: isChild && skirted ? 'knit' : 'twill', color: isChild && skirted ? clothColours.charcoal : clothHex(o.trousers), roughness: .82, side: DoubleSide },
    shoes: { name: 'leather', color: clothHex(o.shoes), roughness: .5 }, soles: { name: 'rubber', color: 0x4a3a2e, roughness: .8 } }
  const tights = !isChild && skirted && o.tights !== 'none' && new Color(clothHex(o.tights))
  if (tights) {
    // Opaque at the waist. The leg runs on into the exposed foot, including the opening in a heel.
    cloth.briefs.color = tights
    cloth.legs = cloth.ankles = cloth.feet = { name: 'tights', color: tights.clone().lerp(bare.color, o.tightsSheerness), roughness: .62 }
  }
  // The boot shaft covers the entire sock. Otherwise the knit continues through each shoe opening.
  const socks = (skirted || shorts) && o.socks !== 'none' && !(shoes && o.shoeStyle === 'boots')
  if (socks) {
    cloth.ankles = cloth.feet = { name: 'socks', color: sockColours[o.socks], roughness: .82 }
    if (isChild && skirted) sewn.fittedSocks = true
  }
  // A lipstick brighter than the skin needs brighter skin under it. The map takes the same away round the lips.
  const lipstick = lipstickOn(o.lipstick ?? 'none', bare.color)
  const painted = colours => {
    if (lipstick) lipVertices(drawnFace(o)).forEach((on, i) => { if (on) for (let c = 0; c < 3; c++) colours[3*i + c] *= lipstick.lift[c] })
    return colours
  }
  for (const { name, first, count, index } of parts) {
    if (spent()) yield
    const split = name === 'skin' && faceSurface(), pick = values => split ? Float32Array.from({ length: 3*split.of.length }, (_, n) => values[3*split.of[n/3 | 0] + n%3]) : values
    const instep = footwear && name === 'feet'
    if (instep && o.shoeStyle === 'boots') continue
    const surface = (points, normals) => ({ position: pick(points.subarray(3*first, 3*(first + count))), normal: pick(normals.subarray(3*first, 3*(first + count))) })
    const moved = live && name === 'skin' && Object.fromEntries(yield* mapped(faces, face => [face.name, surface(face.points, face.normals)], spent))
    yield* mesh(instep ? 'Instep' : name[0].toUpperCase() + name.slice(1), { ...surface(points, normals), moved,
      colours: name === 'chest' ? tint : undefined,
      index: split ? split.index : Array.from(instep ? footwear.visible : index, i => i - first), ...split && { colours: painted(pick(Float32Array.from(look.colours, v => v*skinLayout.gain))), uv: split.uv } }, cloth[name] ?? bare, i => (instep ? footwear.instep(first + i) : undefined) ?? ties(first + (split ? split.of[i] : i)))
  }
  if (footwear) yield* footwear.draw(mesh)
  // Where each trouser vertex lies on the stored shape, in millimetres, so every build ties its hems to the bones alike.
  if (spent()) yield
  const legs = parts.find(p => p.name === 'trousers'), { shapes: [stored], marks } = load()
  const hang = legs && Float32Array.from({ length: legs.count }, (_, i) => stored[3*(marks + legs.first + i) + 1]*1000)
  const tuckedTrousers = !isChild && shirt && trousers && o.tucked === 'yes'
  const follow = yield* bindEdges(root, mesh, sewn, hang, skirted, spent, tuckedTrousers)
  if (spent()) yield
  footwear?.tuck?.(root)
  const tuck = skirt || (tuckedTrousers ? trouserTuck(root.getObjectByName('Trousers'), o.height/1.75) : undefined)
  const skinIndex = lowDetail ? trianglesFor('Skin', root.getObjectByName('Skin').geometry.index.count) : undefined
  let throat
  if (shirt) {
    const place = name => new Vector3(...joints[number(name)]), arms = ['right', 'left'].map(side => ({ elbow: place(side + 'LowerArm'), wrist: place(side + 'Hand'), bones: [number(side + 'UpperArm'), number(side + 'LowerArm')] }))
    const coarse = lightClothes && trianglesFor('Shirt', root.getObjectByName('Shirt').geometry.index.count)
    throat = yield* dressHuman(root, { ...sewn, tails: coat && hanging }, mesh, { rest: faceSurface().at, follow, tuck, arms, skinIndex, coarse: coarse || undefined, ...blazer, jacketDye: new Color(clothHex(o.jacketColour)), pocketSquareDye: new Color(clothHex(o.pocketSquareColour)) }, spent)
    if (ownWaistcoat) yield* wearWaistcoat(root, mesh, outfit, { dye: ownWaistcoat, back: waistcoatBack, facing: blazer.facing, squareDye: new Color(clothHex(o.pocketSquareColour)), coarse: coarse || undefined }, spent)
  }
  if (spent()) yield
  if (hanging) {
    // Above its own joints the cloth goes with the bodice or as fitted trousers would.
    const { first, count } = cuts.find(p => p.name === 'trousers'), tied = Array.from({ length: count }, (_, i) => ties(first + i))
    const seat = bones && bindTo({ geometry: { attributes: Object.fromEntries(['skinIndex', 'skinWeight'].map((key, k) => [key, { array: Uint8Array.from(tied.flatMap(t => t[k])) }])) } },
      Array.from({ length: count }, (_, i) => new Vector3().fromArray(points, 3*(first + i)).multiplyScalar(scale)))
    const bodice = bones && root.getObjectByName('Shirt'), at = bodice && bodice.geometry.attributes.position
    const cut = { low: lightClothes, seat, follow: bodice ? bindTo(bodice, Array.from({ length: at.count }, (_, i) => new Vector3().fromBufferAttribute(at, i))) : seat }
    const kept = skirt && (yield* sewSkirt(mesh, skirt, { ...cut, ...dress ? { name: cloth.shirt.name, dye: outer, pattern: o.pattern === 'two-tone' ? 'plain' : o.pattern } : { name: 'twill', dye: clothHex(o.skirt), pattern: o.skirtPattern } }, spent))
    const panels = coat && (yield* sewSkirt(mesh, hanging, { ...cut, seat: skirt ? undefined : seat, coat, name: 'suiting', dye: clothHex(o.jacketColour), pattern: o.jacketPattern }, spent))
    const front = apron && (yield* dressApron(root, mesh, hanging, { ...outfit, ...cut, seat: skirt ? undefined : seat, dye: clothHex(o.apron),
      neck: joints[number('neck')], picture: apronMap }, spent))
    if (kept || panels || front) root.userData.skirt = kept || panels || front
  }
  if (spent()) yield
  // The eyes look a little toward each other, as at somebody a pace away. The lids shade them.
  const fine = o.eyeDetail === 'high', iris = new Color(eyeColours[o.eyes]).multiplyScalar(1.5), white = new Color(0xbfbab4), turn = [Math.cos(eyeShape.turn), Math.sin(eyeShape.turn)]
  const eyes = { position: [], normal: [], colours: [], uv: [], index: [] }, fringe = { position: [], normal: [], colours: [], index: [] }
  // The same with closed lids, and the bone that carries each vertex: a live eye turns in its socket.
  const shutEyes = { position: [], normal: [], index: [] }, shutFringe = { position: [], normal: [], index: [] }, liftFringe = { position: [], normal: [], index: [] }, smileEyes = { position: [], normal: [], index: [] }, smileFringe = { position: [], normal: [], index: [] }, carriers = []
  const tones = { iris, wall: iris.clone().multiplyScalar(.2), rim: white.clone().lerp(iris, .25).multiplyScalar(fine ? .62 : .7), white }
  const mascara = eyeMakeups[o.eyeMakeup ?? 'none'].mascara, thicker = mascara ? 1 : 0
  const lash = mascara ? new Color(0x050404) : facialHair.eyebrow.clone().lerp(new Color(0x050404), .75).lerp(new Color(0x8a8580), .35*o.grey), wet = new Color(0xc4978a)
  for (const side of [1, -1]) {
    if (spent()) yield
    const lines = shutLines(look.lines[side], o.blink), { across, up, middle } = look.eye
    // From an eye's own millimetres to the figure. A mirrored eye keeps its faces outward.
    const put = (to, from, turned, extra) => {
      const start = to.position.length/3
      for (let i = 0; i < from.position.length; i += 3) {
        let [x, y, z] = from.position.slice(i, i + 3), [a, b, c] = from.normal.slice(i, i + 3)
        if (turned) { [x, z] = [x*turn[0] - z*turn[1], x*turn[1] + z*turn[0]]; [a, c] = [a*turn[0] - c*turn[1], a*turn[1] + c*turn[0]] }
        to.position.push(side*(middle + x*across)/1000, eyeY + y*up/1000, eyeZ + z/1000)
        to.normal.push(side*a, b, c)
        extra(i/3, x, y)
      }
      for (let i = 0; i < from.index.length; i += 3) to.index.push(start + from.index[i], start + from.index[i + (side > 0 ? 1 : 2)], start + from.index[i + (side > 0 ? 2 : 1)])
    }
    // Coarse lids close a few millimetres in front of the eye and leave a slit. It sinks back and rolls up a little, or it would show.
    const sunk = (eye, blink) => fine || !blink ? eye : { ...eye, position: eye.position.map((v, i) => v + [0, 2, -5][i%3]*blink) }
    const ball = eyeball(lowDetail ? 'room' : o.eyeDetail, live && !fine), shaded = (tone, x, y, red = 0) => {
      // Behind closed lids the eye is in the dark, so no light corner shows where they meet.
      const [open, pink] = lidShade(lines, x, y), light = open*(1 - .8*ease(o.blink, .6, 1))
      eyes.colours.push(tone.r*light, tone.g*light*(1 - .3*pink*(1 - red)), tone.b*light*(1 - .27*pink*(1 - red)))
    }
    put(eyes, sunk(ball, o.blink), true, (i, x, y) => { shaded(tones[ball.part[i]], x, y); eyes.uv.push(ball.uv[2*i], ball.uv[2*i + 1]); carriers.push(n + (side > 0 ? 1 : 3)) })
    if (live) { put(shutEyes, sunk(ball, 1), true, () => {}); put(smileEyes, ball, true, () => {}) }
    if (!fine) continue
    // A smile adds to a blink, as it does in a live face.
    const salt = side > 0 ? 40 : 60, rest = look.lines[side], smiling = squintLines(rest)
    const pushed = (grow, part) => {
      if (!o.smile) return part
      const start = grow(rest), end = grow(smiling)
      const blend = key => part[key].map((v, i) => v + o.smile*(end[key][i] - start[key][i]))
      // Adding the smile to a blinking lid changes the length of its normals.
      const normal = blend('normal'), direction = new Vector3()
      for (let i = 0; i < normal.length; i += 3) direction.fromArray(normal, i).normalize().toArray(normal, i)
      return { ...part, position: blend('position'), normal }
    }
    const moist = pushed(tears, tears(lines)), hairs = pushed(lines => lashes(lines, 0, salt, thicker), lashes(lines, o.blink, salt, thicker))
    put(eyes, moist, false, (i, x, y) => { shaded(wet, x, y, 1); eyes.uv.push(.02, .02); carriers.push(number('head')) })
    put(fringe, hairs, false, i => fringe.colours.push(...[lash.r, lash.g, lash.b].map(v => v*hairs.tones[i])))
    if (!live) continue
    const closed = shutLines(rest, 1)
    for (const [to, part] of [[shutEyes, tears(closed)], [smileEyes, tears(smiling)], [shutFringe, lashes(closed, 1, salt, thicker)], [liftFringe, lashes(liftLines(rest), 0, salt, thicker)], [smileFringe, lashes(smiling, 0, salt, thicker)]]) put(to, part, false, () => {})
  }
  if (spent()) yield
  yield* mesh('Eyes', { ...eyes, moved: live && { smile: smileEyes, blink: shutEyes } }, { name: 'eyes', roughness: .24, map: yield* irisTexture(spent) }, live ? i => [[carriers[i], 0, 0, 0], [255, 0, 0, 0]] : undefined, headScale)
  if (spent()) yield
  if (fine) yield* mesh('Lashes', { ...fringe, moved: live && { smile: smileFringe, blink: shutFringe, lids: liftFringe } }, { name: 'lashes', roughness: 1, side: DoubleSide }, undefined, headScale)
  // The dark behind the lips, so an open mouth never shows the inside of the head.
  const mouthOf = ({ smile, speech, pucker }, skinPoints) => {
    const mouth = { position: [], index: [] }
    for (let i = -11; i <= 11; i++) {
      const a = (i + 11)*2
      if (isChild) {
        // Trace the upper lip from the centre to its corner on this very
        // shape, including each live target. Extend the curve a little
        // into the cheek and recess it behind the lower lip even in speech.
        const centre = 3*lipMarks.upperEdge, corner = 3*4810, t = i/10
        const along = k => mixed(skinPoints[centre+k], skinPoints[corner+k], t*t)/ratio
        const x = t*skinPoints[corner]/ratio, y = along(1), z = along(2) - .006
        mouth.position.push(x, y - .007*(1 + speech), z, x, y + .005, z)
      } else {
        // It follows the lips forward and together, a little higher so no light falls in above it.
        const x = 2.5*i, [ahead, together] = pursed(Math.abs(x)), [aside, lift, back] = smiled(Math.abs(x), 0, 0), z = look.mouthZ - 1.5 - .018*x*x + ahead*pucker + back*smile
        for (const y of [-6 - 7*speech, 4 + 3*pucker]) mouth.position.push((x*(1 - together*pucker) + Math.sign(x)*aside*smile)*width/1000, eyeY + ((look.mouthY + y)*length + (LEVEL + smile)*lift)/1000, eyeZ + z/1000)
      }
      if (i > -11) mouth.index.push(a-2, a, a+1, a+1, a-1, a-2)
    }
    return { ...mouth, normal: normalsOf(mouth.position, mouth.index) }
  }
  if (spent()) yield
  yield* mesh('Mouth', { ...mouthOf(o, points), moved: live && Object.fromEntries(look.moved.map(({ name, face }, i) => [name, mouthOf(face, faces[i].points)])) }, { name: 'mouth', color: 0x2c1512, roughness: .7 }, undefined, headScale)
  if (spent()) yield
  // The beard and brows follow the actual, coarser cheeks for this cut.
  const split = faceSurface()
  const roots = lowDetail ? trianglesFor('Skin', root.getObjectByName('Skin').geometry.index.count).map(i => skin.first + split.of[i]) : skin.index
  const strands = yield* bristles([{ points, normals }, ...faces], roots, skin.first, o, ratio, spent)
  if (spent()) yield
  const strandSize = lowDetail ? 3 : 5
  const gloss = !lowDetail && strandFinish(), growth = { roughness: .56, ...gloss && { roughness: 1, roughnessMap: gloss, metalness: 1, metalnessMap: gloss }, map: strandTexture(), alphaTest: .4, side: DoubleSide }, base = new Color(hairColours[o.hairColour]), silver = new Color(0xc4beb4), band = new Color(outer)
  // The texture's streaks darken the hair, so its colour is lifted to match. Bristles turn grey one by one.
  const dyed = function* (tones, only) { return (yield* mapped(tones, (tone, i) => {
    if (only && i >= only[0] && i < only[1]) return [band.r, band.g, band.b]
    const strand = Math.floor(i/strandSize), colour = only === null ? facialHair[strands.regions[strand]] : base
    const c = colour.clone().lerp(silver, only === null ? jitter(strands.dyeOrder?.[strand] ?? strand, 91) < o.grey ? .9 : .25*o.grey : o.grey**1.4)
    c.multiplyScalar(tone*(only === null ? 1.15 : 1.35))
    // Below strand width the scalp shows through, even on an opaque alpha-tested mesh.
    if (only !== null && hair.scalp[i]) c.lerp(bare.color, hair.scalp[i])
    return [c.r, c.g, c.b]
  }, spent)).flat() }
  // The raised lids end below the brows, so no hair needs a copy for them.
  if (spent()) yield
  if (strands.index.length) yield* mesh('Bristles', { ...strands, moved: live && Object.fromEntries(faces.map(({ name }, i) => [name, name !== 'lids' && strands.moved[i]])), colours: yield* dyed(strands.tones, null) }, { name: 'bristles', roughness: .56, side: DoubleSide }, i => ties(strands.roots[Math.floor(i/strandSize)]), headScale)
  if (spent()) yield
  if (hair) {
    const position = hair.position.map((v, i) => v/1000 + [0, eyeY, eyeZ][i % 3])
    yield* mesh('Hair', { position, uv: hair.uv, index: hair.index, colours: yield* dyed(hair.tones, hair.band), normal: yield* normalSteps(position, hair.index, true, spent) }, { name: 'hair', ...growth }, i => {
      // Long hair follows the head down to the neck and lies still on the shoulders.
      const y = position[3*i + 1], [head, neck] = ['head', 'neck'].map(name => body.joints[number(name)][1]/ratio), a = Math.round(255*ease(y, neck, head)), b = Math.round(255*ease(y, neck - .12, neck))
      return a === 255 ? [[number('head'), 0, 0, 0], [255, 0, 0, 0]] : a ? [[number('head'), number('neck'), 0, 0], [a, 255 - a, 0, 0]] : b === 255 ? [[number('neck'), 0, 0, 0], [255, 0, 0, 0]]
        : [[...b ? [number('neck')] : [0], number('upperChest'), 0, 0], [b, 255 - b, 0, 0]]
    }, headScale)
  }
  if (spent()) yield
  if (o.hat !== 'none') yield* dressHead(root, mesh, o, clothHex(o.hatColour), eyeY, eyeZ, headScale, spent)
  if (spent()) yield
  if (o.glasses !== 'none' || o.headphones === 'over-ear') yield* dressEars(root, mesh, o, { ...look, eyeY, eyeZ, scale: headScale, ears: earRims(), index: skinIndex }, spent)
  if (shirt && (o.tie !== 'none' || o.scarf !== 'none')) yield* dressNeck(root, mesh, outfit, { tie: new Color(clothHex(o.tieColour)), accent: tieAccent, knot: tieKnot, scarf: new Color(clothHex(o.scarfColour)) }, follow, spent, hair?.tail, throat)
  if (lightClothes) for (const piece of root.children) if (piece.name !== 'Skin') {
    if (spent()) yield
    const covered = shirt && !tuckedTrousers && piece.name === 'Trousers'
    reduceDetail(piece, covered ? 'CoveredTrousers' : piece.name)
    if (covered) tuckWaist(piece, .017*o.height/1.75)
  }
  if (tank) yield* cropTop(root, mesh, { ...outfit, dye: new Color(outer) }, spent)
  if (shorts) yield* cropTrousers(root, mesh, { ...outfit, knee: joints[number('leftLowerLeg')][1] }, spent)
  if (socks) {
    if (spent()) yield
    const calf = .13*o.height/1.75
    fitSocks(root, worn.legs ? 'Legs' : 'Trousers', joints[number('leftFoot')][1] + calf, cloth.feet, calf)
  }
  // Keep the adult part order. On children the cups fit over the finished necklace.
  const phones = o.headphones === 'neck' && dressNeckPhones(root, mesh, o, { joints, number, headScale, skinIndex, isChild }, spent)
  if (phones && !isChild) yield* phones
  yield* dressJewellery(root, mesh, o, { joints, number, headScale, isChild, ears: earRims, skinIndex, skinTies: i => ties(skin.first + split.of[i]), watchHex }, spent)
  if (phones && isChild) yield* phones
  if (spent()) yield
  if (skirt && shirt) tuckShirt(root.getObjectByName('Shirt'), skirt, o.pattern === 'two-tone' ? 'plain' : o.pattern)
  else if (tuckedTrousers && shirt) tuckShirtIntoTrousers(root.getObjectByName('Shirt'), tuck, o.top === 'christmas-jumper' || o.pattern === 'two-tone' ? 'plain' : o.pattern)
  if (shirt) {
    if (ownWaistcoat && lightClothes) matchArmholes(root.getObjectByName('Shirt'), o.height/1750)
    if (rigs[o.skeleton] && !tank) coverNeck(root.getObjectByName('Skin'), faceSurface().at, shirtNeck().ring, o.top)
    for (const name of ['Shirt', 'Bindings', 'Tailoring']) if (root.getObjectByName(name)) dropHidden(root.getObjectByName(name), true)
  }
  if (!trousers) lineHems(root.getObjectByName('Briefs'))
  if (worn.sportsTop) lineHems(root.getObjectByName('SportsTop'))
  if (spent()) yield
  const fabrics = {
    Apron: 'twill', ApronSkirt: 'twill', ApronTies: 'plain',
    Shirt: o.top === 'button-up' ? 'plain' : 'knit', Trousers: isChild && skirted ? 'knit' : 'twill', Briefs: 'knit', SportsTop: 'knit',
    Sleeves: ['long-sleeve', 'roll-neck', 'hoodie', 'christmas-jumper'].includes(o.top) ? 'knit' : 'plain', Tailoring: ['polo', 'roll-neck', 'hoodie', 'christmas-jumper'].includes(o.top) ? 'knit' : 'plain', Waistcoat: 'twill', Coattails: 'twill', Jacket: coat || o.jacket === 'blazer' ? 'twill' : 'plain', Skirt: !dress ? 'twill' : o.top === 'button-up' ? 'plain' : 'knit',
  }
  if (socks) Object.assign(fabrics, { Socks: 'knit', Feet: 'knit', Instep: 'knit', Ankles: 'knit' })
  if (o.hatDetail === 'high' && ['felt', 'felt-plain', 'tuft', 'santa'].includes(o.hat)) fabrics.Hat = 'pile'
  if (o.hatDetail === 'high' && o.hat === 'knit') fabrics.Hat = 'knit'
  if (o.hatDetail === 'high' && o.hat.startsWith('cap')) fabrics.Hat = 'twill'
  if (o.shoeDetail === 'high' && o.shoeStyle === 'trainers') fabrics.Shoes = 'plain'
  for (const piece of root.children) if (fabrics[piece.name]) {
    if (spent()) yield
    textile(piece, fabrics[piece.name], piece.name === 'Hat' && o.hat === 'knit' ? .5 : 1)
  }
  if (spent()) yield
  const nails = !isChild && o.nails !== 'none'
  if (nails) yield* nailBeds(root.getObjectByName('Skin'), split.at, number, i => ties(skin.first + split.of[i]), o.nailLength, spent)
  if (bones) yield* takePose(root, bones, o, scale, glass, plan, spent)
  if (spent()) yield
  const flesh = root.getObjectByName('Skin')
  if (lowDetail) reduceDetail(flesh, 'Skin', index => shirt ? shortenWrists(flesh, index, faceSurface().at) : index)
  dropHidden(flesh)
  if (nails) yield* paintNails(flesh, new Color(clothHex(o.nails)), bare.color, spent)
  if (flesh.material.normalMap) textileTangents(flesh.geometry, 0)
  if (spent()) yield
  if (lightClothes && o.meshes === 'merged') yield* mergeSteps(root, root.children.filter(({ isMesh, name }) => isMesh && !['Seat', 'Ground', 'Surface'].includes(name)), spent)
  if (tights && o.tightsSheerness) markTights(root, tights, socks)
  return { root }
}

// More threads cross the line of sight towards the silhouette. Use the actual posed
// normal and keep the facing colour as a portable fallback in a standard glTF viewer.
function markTights(root, dye, socks) {
  const exposed = socks ? ['Legs'] : ['Legs', 'Ankles', 'Feet', 'Instep']
  for (const mesh of root.children) {
    if (!mesh.isMesh) continue
    const { geometry, userData } = mesh
    const spans = exposed.map(name =>
      mesh.name === name ? [0, geometry.attributes.position.count] : userData.parts?.[name]).filter(Boolean)
    if (!spans.length) continue
    const mask = new Float32Array(geometry.attributes.position.count)
    for (const [first, count] of spans) mask.fill(1, first, first + count)
    geometry.setAttribute('tights', new BufferAttribute(mask, 1))
    userData.tightsDye = dye.getHex()
  }
  shadeTights(root)
}

// The skirt takes the place of the fitted trousers, and the hands make room for it.
function* fitSkirt({ points, joints }, cuts, { list, carried, scale, height, dress, shirt, coat }, spent) {
  const pick = name => {
    const { first, count, index } = cuts.find(p => p.name === name)
    return { points: points.subarray(3*first, 3*(first + count)).map(v => v*scale), index: index.map(i => i - first) }
  }
  const places = Object.fromEntries(['leftUpperLeg', 'leftLowerLeg'].map(name => [name, joints[list.findIndex(b => b[0] === name)].map(v => v*scale)]))
  const skirt = yield* cutSkirt({ cloth: pick('trousers'), body: ['briefs', 'legs'].map(pick), shirt: shirt && pick('shirt'), joints: places, size: height/1.75, dress }, spent)
  // Turn the arms in the units of the skirt, then back.
  for (let i = 0; i < points.length; i++) points[i] *= scale
  for (const joint of joints) joint.forEach((v, k) => { joint[k] = v*scale })
  yield* clearArms(skirt, points, joints, { list, carried, count: points.length/3, gap: (coat ? .071 : .03)*height/1.75 }, spent)
  for (let i = 0; i < points.length; i++) points[i] /= scale
  for (const joint of joints) joint.forEach((v, k) => { joint[k] = v/scale })
  return skirt
}

/** Poses the bones, and keeps them in the figure or leaves it a statue. */
function* takePose(root, bones, o, scale, glass, plan, spent) {
  const p = poser(bones), all = [...bones.values()], size = o.height/1.75, meshes = root.children.filter(m => m.isSkinnedMesh)
  const skeleton = new Skeleton(all)
  root.add(all[0])
  for (const mesh of meshes) mesh.bind(skeleton, new Matrix4())
  const { posed, hand, settleSteps } = contacts(root, skeleton)
  if (o.stand === 'seat') yield* settleSteps(p, o.seat, size, holds[o.hold], plan, spent)
  else if (o.stand !== 'flat') {
    standOn(p, o.stand, scale, o.shoes !== 'none' && o.shoeStyle !== 'classic')
    skirtHanger(root, skeleton)?.hang()
  }
  for (const side of holds[o.hold]) {
    if (spent()) yield
    const grip = o.hold.endsWith('-mug') ? yield* holdMug(p, side, size, hand(side), spent) : glass ? yield* holdVesselSteps(p, side, glass, size, hand(side), o.hold === 'both' ? glass.reach : 0, spent) : yield* holdUpSteps(p, side, o.grip, size, hand(side), o.hold === 'both', spent)
    root.add(grip)
    root.updateMatrixWorld(true)
    if (rigs[o.skeleton]) bones.get(side + 'Hand').attach(grip)
  }
  if (o.animation === 'walk' && rigs[o.skeleton] && o.stand === 'flat') yield* walk(root, p, size, holds[o.hold], spent)
  if (!rigs[o.skeleton]) {
    for (const mesh of meshes) {
      if (spent()) yield
      const { position, normal } = posed(mesh), { geometry } = mesh, still = new Mesh(geometry, mesh.material)
      geometry.attributes.position.array.set(position); geometry.attributes.normal.array.set(normal)
      if (mesh.material.normalMap) textileTangents(geometry, mesh.material.normalMap.channel)
      geometry.deleteAttribute('skinIndex'); geometry.deleteAttribute('skinWeight')
      still.name = mesh.name
      root.children[root.children.indexOf(mesh)] = still
      still.parent = root; mesh.parent = null
    }
    poseCloth(root, p)
    root.remove(all[0])
    delete root.userData.skirt
  }
  if (o.stand === 'flat') return
  if (o.stand === 'seat') root.add(seatProp(o.seat, plan?.ring), ...plan?.board ? [surfaceProp(plan.board)] : [])
  else {
    const prop = new Mesh(groundProp(o.stand, scale), new MeshStandardMaterial({ name: 'ground', color: 0x8d8a83, roughness: .9 }))
    prop.name = 'Ground'
    root.add(prop)
  }
}

// Where every vertex of the skin lies on the base shape, in millimetres round the eyes, and on the map.
let laid
export const faceSurface = () => laid ?? drain(layFace(never))
function* layFace(spent) {
  if (laid) return laid
  const { shapes, marks, parts } = load(), rest = shapes[0], { first, count, index } = parts[0], eyes = [rest[1], rest[2]]
  const at = Array.from({ length: count }, (_, i) => [0, 1, 2].map(k => (rest[3*(marks + first + i) + k] - (k ? eyes[k - 1] : 0))*1000)), uv = []
  for (const [i, p] of at.entries()) { if (!(i & 255) && spent()) yield; uv.push(...skinPlace(...p)) }
  // The place on the base shape under each cell of the map, nearest first.
  const N = 256, under = new Float32Array(N*N*3), depth = new Float32Array(N*N)
  for (let t = 0; t < index.length; t += 3) {
    if (!(t % 96) && spent()) yield
    const ids = [0, 1, 2].map(k => index[t + k] - first), [a, b, c] = ids.map(i => [uv[2*i]*N - .5, uv[2*i + 1]*N - .5]), det = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
    if (det < 1e-9 || Math.min(a[1], b[1], c[1]) < 0) continue
    for (let y = Math.max(0, Math.ceil(Math.min(a[1], b[1], c[1]))); y <= Math.min(N - 1, Math.max(a[1], b[1], c[1])); y++) for (let x = Math.max(0, Math.ceil(Math.min(a[0], b[0], c[0]))); x <= Math.min(N - 1, Math.max(a[0], b[0], c[0])); x++) {
      const v = ((x-a[0])*(c[1]-a[1]) - (y-a[1])*(c[0]-a[0]))/det, w = ((b[0]-a[0])*(y-a[1]) - (b[1]-a[1])*(x-a[0]))/det
      if (v < -.001 || w < -.001 || v + w > 1.001) continue
      const p = [0, 1, 2].map(k => at[ids[0]][k]*(1-v-w) + at[ids[1]][k]*v + at[ids[2]][k]*w), out = Math.hypot(p[0], p[2] - skinLayout.middle)
      if (out > depth[y*N + x]) { depth[y*N + x] = out; under.set(p, 3*(y*N + x)) }
    }
  }
  // Triangles that would stretch over the map, at the nape, the crown and in the throat, get
  // corners of their own on the plain rim. of names the vertex that each corner comes from.
  if (spent()) yield
  const of = at.map((_, i) => i), drawn = Uint16Array.from(index, i => i - first), copies = new Map()
  for (let t = 0; t < drawn.length; t += 3) {
    if (!(t % 768) && spent()) yield
    const ids = [...drawn.subarray(t, t + 3)], wide = k => Math.max(...ids.map(i => uv[2*i + k])) - Math.min(...ids.map(i => uv[2*i + k]))
    if (Math.max(wide(0), wide(1)) > .25) ids.forEach((i, k) => {
      if (!copies.has(i)) { copies.set(i, of.length); of.push(i); at.push(at[i]); uv.push(.5, 0) }
      drawn[t + k] = copies.get(i)
    })
  }
  return laid ??= { at, uv: Float32Array.from(uv), index: drawn, of, under, N, eyeX: rest[0]*1000, seam: (rest[10] - eyes[0])*1000 }
}

// The shirt on the base shape and the rim of its neck, in millimetres round the eyes like the skin in faceSurface.
let rimmed
function shirtNeck() {
  if (rimmed) return rimmed
  const { shapes: [rest], marks, parts } = load(), { first, count, index } = parts.find(p => p.name === 'shirt'), eyes = new Vector3(0, rest[1], rest[2])
  const at = Array.from({ length: count }, (_, i) => new Vector3().fromArray(rest, 3*(marks + first + i)).sub(eyes).multiplyScalar(1000))
  return rimmed = { at, ring: neckOf(Array.from(index, i => i - first), at) }
}

// The vertices of both ears that stand out from the head.
const earRims = () => faceSurface().at.flatMap(([x, y, z], i) => Math.abs(x) > 76 && y > -50 && y < 10 && z > -100 && z < -60 ? [i] : [])

// A saved skin brings its own pores and lines. Freckles, moles and blotches are laid over it.
let worn = {}
function* complexionOf({ detail, complexion, seed, age, pores, freckles, moles, blotches, lines }, spent) {
  const key = [detail, complexion, seed, age, pores, freckles, moles, blotches, lines].join()
  // The last one is kept, so other changes to the same person are quick.
  if (worn.key === key) return worn.map
  const size = 512, relief = detail === 'high' && complexion === 'random' ? new Float32Array(size*size) : undefined
  const map = complexion === 'random' ? yield* skinMapSteps({ size, seed, age, pores, freckles, moles, blotches, lines }, spent, relief)
    : yield* savedSkinSteps(complexion, yield* skinMapSteps({ seed, pores: 0, lines: 0, freckles, moles, blotches }, spent), spent)
  if (relief) map.relief = relief
  worn = { key, map }
  return map
}

// How much of the skin at a place of the base shape is brow, from 0 to 1.
function browAt([x, y, z], eyeX, full, rise = 0) {
  const t = (Math.abs(x) - eyeX + 16)/40
  if (t < -.1 || t > 1.05 || z < -40) return 0
  const centre = 14.5 + 5*Math.sin(clamp(t)*Math.PI) - 4*t + rise
  const half = 3.5*(1 + .45*full)*(1 - .72*clamp(t)**2)
  return ease(half + .8 - Math.abs(y - centre), 0, 1.8)*ease(t, -.06, .14)*(1 - .5*ease(t, .7, 1))
}

// The face as it is drawn: at low detail with the triangles that are kept.
const drawnFace = ({ detail }) => detail === 'low' ? { ...faceSurface(), index: trianglesFor('Skin', faceSurface().index.length) } : faceSurface()

// The skin's own map with what grows on it: the shade of a beard and the brows.
function* skinTexture(o, map, facialHair, spent) {
  const { under, N, eyeX, seam } = faceSurface(), { width, height, data } = map, out = new Uint8Array(data), beard = beardStyles[o.beard], lids = mouthAndLids().lines
  const finish = o.detail === 'high' && new Uint8Array(data.length).fill(255)
  const relief = finish && map.relief?.slice()
  const skin = skinColour(o.skin), silver = new Color(0xb5afa6), fade = 1 - .45*(skin.r*.21 + skin.g*.72 + skin.b*.07)
  // Lips lose colour with the years. Without lashes of their own the lids get a darker line.
  const pale = .92 - .3*ease(o.age, 40, 85)
  const lined = (o.eyeDetail === 'high' ? .48 : .65)*(eyeMakeups[o.eyeMakeup ?? 'none'].mascara ? 1.35 : 1)
  const ratios = Object.fromEntries(Object.entries(facialHair).map(([region, colour]) => {
    const tone = colour.clone().lerp(silver, .8*o.grey)
    return [region, ['r', 'g', 'b'].map(k => Math.min(1.25, tone[k]/skin[k]))]
  }))
  const p = [0, 0, 0], brows = browsOf(o)
  const lipstick = lipstickOn(o.lipstick ?? 'none', skin), lift = lipstick && liftMap(drawnFace(o), width), eyeMakeup = eyeMakeups[o.eyeMakeup ?? 'none'], blush = blushes[o.blush ?? 'none']
  const onFace = i => under[i+1] || under[i+2]
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    if (!(x & 63) && spent()) yield
    const i = Math.min(N - 1, Math.floor((x + .5)/width*N)), j = Math.min(N - 1, Math.floor((y + .5)/height*N)), at = 3*(j*N + i), k = 4*(y*width + x)
    // Between the cells, so no edge is a stair.
    const i2 = Math.min(N - 1, i + 1), j2 = Math.min(N - 1, j + 1), u = clamp((x + .5)/width*N - .5 - i), v = clamp((y + .5)/height*N - .5 - j)
    if (!under[at + 2] && !under[at + 1] || !beard && !lift?.[y*width + x] && under[at + 1] < -90 || under[at + 1] > (finish ? 76 : 40)) continue
    const right = 3*(j*N + i2), above = 3*(j2*N + i), corner = 3*(j2*N + i2)
    const near = onFace(right) && onFace(above) && onFace(corner)
    for (let n = 0; n < 3; n++) p[n] = !near ? under[at+n]
      : (under[at+n]*(1-u) + under[right+n]*u)*(1-v) + (under[above+n]*(1-u) + under[corner+n]*u)*v
    let cover = .6*browAt(p, eyeX, brows, 4*o.browHeight), ratio = ratios.eyebrow
    if (beard) {
      const [cheek, lip] = beardAt(beard, Math.abs(p[0])/(2*eyeX), (p[1] - seam)/(2*eyeX), p[2]), grown = Math.max(cheek, lip)*ease(p[1], -127, -114) // The neck uses the lower rim, so the paint ends above it.
      // Cut hairs are dark points, each about half a millimetre.
      const point = jitter(x + 1.7*y, 3) < .34 ? 1 : .35
      const growth = o.detail === 'low' ? .86 + .47*point : .8 + .2*point
      const shade = grown*beard.paint*(beard.length ? growth : point*1.25)
      if (shade > cover) {
        cover = shade
        ratio = lip > cheek ? ratios.moustache : ratios.beard
      }
    }
    if (blush) { const glow = blushAt(p, blush); if (glow[1] < .995) for (let c = 0; c < 3; c++) out[k + c] = gainByte(byteGain(out[k + c])*glow[c]) }
    // The lips: their red, finer furrows and the line where they part.
    const lips = lipAt(p), across = Math.abs(p[0]) - eyeX
    if (finish && p[2] > -30) {
      // The oil film on the forehead and bridge catches a narrower highlight.
      const nose = bump(p[0], 14)*bump(p[1] + 20, 28)
      const brow = bump(p[0], 34)*bump(p[1] - 33, 23)
      const oil = Math.max(.34*nose, .25*brow, .29*(lips?.red ?? 0)*(lipstick ? 1.6 : 1))
      finish[k+1] -= 4*Math.round(64*oil*ease(p[2], -30, -10))
    }
    if (lips && lips.red + lips.line > .01) {
      const groove = Math.max(0, noise(p[0]*.91 + .018*p[0]*(p[1]+72), p[1]*.13, 5))
      if (relief) relief[k/4] += .20*lips.red*groove
      const red = lips.red*(lips.lower ? .9 : 1)*(.74 + .26*lips.edge)*pale
      const dark = (1 - .59*lips.line)*(1 - lips.red*(.24*groove + (lips.lower ? 0 : .09)))
      const paint = [dark*(1 + .05*red), dark*(1 - .46*red*fade), dark*(1 - .25*red*fade)]
      // A lipstick covers the lip's own colour and keeps its furrows. Its edge is drawn.
      const worn = lipstick && .9*ease(lips.red, .22, .6)
      for (let c = 0; c < 3; c++) {
        const value = gainByte((lipstick ? byteGain(out[k + c])*paint[c]*(1 - worn) + dark*lipstick.ratio[c]*worn : byteGain(out[k + c])*paint[c])/(lift ? 1 + (lipstick.lift[c] - 1)*lift[y*width + x] : 1))
        out[k + c] = finish ? value : value & 254
      }
    } else if (lift?.[y*width + x]) for (let c = 0; c < 3; c++) out[k + c] = gainByte(byteGain(out[k + c])/(1 + (lipstick.lift[c] - 1)*lift[y*width + x]))
    // The roots of the lashes along both lids.
    if (Math.abs(across) < 17 && Math.abs(p[1]) < 10 && p[2] > 2) {
      const within = ease(across - lids.inner, 1.5, 6)*ease(lids.outer + 1 - across, 0, 1.5)
      const line = within*(lined*bump(p[1] - lidAt(lids.upper, across) - .9, .85) + .35*lined*bump(p[1] - lidAt(lids.lower, across) + .8, .6))
      if (line > .01) for (let c = 0; c < 3; c++) out[k + c] = gainByte(byteGain(out[k + c])*(1 - line*(c ? 1 : .9)))
    }
    if (eyeMakeup.liner) {
      const line = p[2] > -25 && .93*linerAt(across, p[1], lids)
      if (line > .01) for (let c = 0; c < 3; c++) out[k + c] = gainByte(byteGain(out[k + c])*(1 - line))
    }
    if (cover > .01) for (let c = 0; c < 3; c++) out[k + c] = gainByte(byteGain(out[k + c])*(1 + (ratio[c] - 1)*Math.min(1, cover)))
  }
  const texture = (bytes, name) => Object.assign(new DataTexture(bytes, width, height), { name, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true })
  const maps = { map: Object.assign(texture(out, 'skin'), { colorSpace: SRGBColorSpace }) }
  if (finish) maps.roughnessMap = maps.metalnessMap = texture(finish, 'skin finish')
  if (relief) {
    // Centred differences of depth along the map's two tangent directions.
    const normal = new Uint8Array(data.length)
    for (let i = 0; i < relief.length; i++) {
      if (!(i & 255) && spent()) yield
      const x = Math.round(26*((relief[i+1] || 0) - (relief[i-1] || 0)))/32
      const y = Math.round(26*((relief[i+width] || 0) - (relief[i-width] || 0)))/32
      const scale = 127/Math.sqrt(1 + x*x + y*y)
      normal.set([128 + Math.round(x*scale), 128 + Math.round(y*scale), 128 + Math.round(scale), 255], i*4)
    }
    maps.normalMap = texture(normal, 'skin relief')
  }
  return maps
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
function* bristles(faces, index, offset, o, ratio, spent) {
  const { at, eyeX, seam } = faceSurface(), beard = beardStyles[o.beard], out = { position: [], normal: [], tones: [], index: [], roots: [], regions: [], moved: faces.slice(1).map(() => ({ position: [] })) }, cells = { beard: [], brow: [] }
  // Sample the original cut before shaving. Omitting its lip triangles
  // earlier would move the remaining roots and reassign their grey hairs.
  const pattern = beard?.pattern ?? beard
  if (beard?.pattern) out.dyeOrder = []
  let skipped = 0
  const patches = [], lipPatches = [], rise = 4*o.browHeight
  const [{ points }] = faces, placeOn = points => i => [points[3*i], points[3*i+1], points[3*i+2]].map(v => v*1000/ratio), place = placeOn(points)
  for (let t = 0; t < index.length; t += 3) {
    if (!(t % 192) && spent()) yield
    const ids = [index[t], index[t+1], index[t+2]], home = [0, 1, 2].map(k => ids.reduce((s, i) => s + at[i - offset][k], 0)/3)
    if (rise && home[1] > 0 && home[1] < 42 && home[2] > -50) patches.push([ids, ...ids.map(i => at[i - offset])])
    if (home[1] < -135 || home[1] > 32 || home[2] < -92) continue
    const [a, b, c] = ids.map(place), n = cross(sub(b, a), sub(c, a)), area = Math.hypot(...n)/2
    const brow = Math.max(...ids.map(i => browAt(at[i - offset], eyeX, browsOf(o))))
    if (brow > .02) cells.brow.push([ids, area])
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
    const group = room ? (list === cells.brow ? 3 : beard.stands ? 16 : 12) : 1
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
      // Bowed out from the root and in again toward the tip.
      const blade = room ? [[0, 0, 1], [1, .32, 0]] : [[0, 0, 1], [.5, .62, .8], [1, 1 - curl, 0]]
      for (const [f, { points, normals }] of faces.entries()) {
        const normal = unit(blend(i => [...normals.subarray(3*i, 3*i+3)])), root = blend(placeOn(points)), to = f ? out.moved[f - 1] : out
        const lie = unit(add(flow, normal, -dot(flow, normal))), side = cross(lie, normal)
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
    const rows = Math.ceil(height*scale/(room ? 1.28 : .54)), steps = Math.ceil(end*scale/(room ? 2.8 : 1.7))
    const path = room ? [0, 1] : [0, .5, 1]
    let n = 0
    for (const sign of [-1, 1]) for (let j = 0; j < steps; j++) for (let i = 0; i < rows; i++, n++) {
      if (!(n & 7) && spent()) yield
      const start = .002 + (end - .043)*(j + jitter(n, 76))/steps
      const length = beard.length*(.8 + .4*jitter(n, 77))/scale
      const stop = Math.min(end - .024*jitter(n, 78), start + length)
      const layer = (i + jitter(n, 79))/rows, tone = .65 + .55*jitter(n, 80)
      const samples = path.map((t, k) => {
        const d = mixed(start, stop, t), [low, span] = combBand(beard.comb, d)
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
            const p = add(add(curve[k], normal, lift), side, edge*(room ? .8 : .225)*(1 - .4*t))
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
    if (moustache) return { region: 'moustache', flow: [across(p)*(.25 + 1.7*d) + lean, -1, .1], long: Math.min(Math.min(beard.length, 8)*uneven*mixed(.75, 1.15, ease(d, .1, .4)), Math.max(1.5, ((p[1] - seam)/(2*eyeX) - along(lipLow, d))*2*eyeX + 1)), wide: .56, lift: .9, curl: .5, tone }
    const long = beard.length*mixed(1, .5, side)*uneven*mixed(.6, 1, cheek)
    return { region: 'beard', flow: [across(p)*(.12 + .3*d) + lean, -1, -.7*side], long, wide: .56, lift: (beard.stands ? .42 : .2)*long, curl: .55, tone }
  })
  yield* grow(cells.brow, 1.6, 70, (p, n) => {
    if (browAt(p, eyeX, browsOf(o)) < .25 + .5*jitter(n, 81)) return null
    const t = clamp((Math.abs(p[0]) - eyeX + 16)/40), angle = 1.15*(1 - t)**2 - .42*t + .3*(jitter(n, 82) - .5)
    return { region: 'eyebrow', flow: [across(p)*Math.cos(angle), Math.sin(angle), 0], long: (5.5 - 1.5*t)*(.7 + .5*jitter(n, 83)), wide: .42, lift: .5, curl: .4, tone: .7 + .4*jitter(n, 84) }
  })
  return out
}
const mixed = (a, b, t) => a + (b - a)*t
