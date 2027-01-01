import { BufferAttribute, Euler } from 'three'

// Live expressions for people.js: the morph targets that a figure built with
// expressions: 'live' carries, and the control that hosts drive them with. Every
// target is the difference to the same figure built with that expression at 1.

/** The live expressions and how far each goes, [least, most]. */
export const expressionRanges = { smile: [0, 1], speech: [0, 1], blink: [0, 1], pucker: [0, 1], browLift: [-.4, 1] }
export const expressions = Object.keys(expressionRanges)
// The upper lid follows the eyes on a target of its own, fitted to clear the pupil of each face.
export const targetNames = [...expressions, 'lids']

/**
 * How far the eyes turn from straight ahead, in radians: to either side, up and down. Aside and
 * up or down together the reach is an ellipse, as in a real eye.
 */
export const gazeRange = { side: .3, up: .2, down: .3 }
// How far out in that ellipse a gaze lies: 0 straight ahead, 1 at the edge.
const share = (side, up) => Math.hypot(side/gazeRange.side, up/(up > 0 ? gazeRange.up : gazeRange.down))
// How far the lids follow: 1 raises them all the way for eyes that look up, a little less for those that look aside. Below 0 they come down with the eyes.
const lidsFor = (side, up) => Math.max(-.4, Math.min(1, up > 0 ? share(.75*side, up) : .75*Math.abs(side)/gazeRange.side + .4*up/gazeRange.down))

/** Adds what differs between a surface and its expressions as morph targets. Expressions that leave it alone are left out. Normals are optional. */
export function addTargets(geometry, source, moved, unit) {
  const targets = {}
  for (const name of targetNames) if (moved[name]) {
    const { position, normal } = moved[name], size = source.position.length
    if (position.length !== size) throw Error('An expression has to keep every vertex: ' + name)
    const by = Float32Array.from({ length: size }, (_, i) => (position[i] - source.position[i])*unit)
    if (by.every(v => Math.abs(v) < 1e-7)) continue
    const turned = normal && Float32Array.from({ length: size }, (_, i) => normal[i] - source.normal[i])
    for (const [key, data] of Object.entries({ position: by, ...turned && { normal: turned } })) {
      const target = new BufferAttribute(data, 3)
      target.name = name
      targets[key] = [...targets[key] ?? [], target]
    }
  }
  if (!targets.position) return
  geometry.morphTargetsRelative = true
  Object.assign(geometry.morphAttributes, targets)
}

/**
 * The face of a live figure, from the generator or loaded from its GLB. Without live
 * expressions the answer is null. Expressions, gaze and body actions never touch each other.
 */
export function humanFace(root) {
  const parts = [], eyes = []
  root.traverse(node => {
    if (node.isBone && (node.name === 'leftEye' || node.name === 'rightEye')) eyes.push(node)
    if (node.isSkinnedMesh && expressions.some(name => name in (node.morphTargetDictionary ?? {}))) parts.push(node)
  })
  if (eyes.length !== 2 || !parts.length) return null
  const check = (name, value, least, most) => {
    if (!Number.isFinite(value) || value < least || value > most) throw RangeError(`Expected ${name} from ${least} to ${most}`)
  }
  // Everything is read back from the eyes and the weights, so a loaded or merged figure needs nothing else.
  const give = values => {
    for (const { morphTargetDictionary: at, morphTargetInfluences: weights } of parts)
      for (const [name, value] of Object.entries(values)) if (name in at) weights[at[name]] = value
  }
  // A file from before an expression existed does without it.
  const get = () => Object.fromEntries(expressions.flatMap(name => {
    const part = parts.find(({ morphTargetDictionary: at }) => name in at)
    return part ? [[name, part.morphTargetInfluences[part.morphTargetDictionary[name]]]] : []
  }))
  // Closing lids leave the eyes, so a blink shuts them whatever they look at.
  const follow = () => {
    const { x, y } = new Euler().setFromQuaternion(eyes[0].quaternion, 'YXZ')
    give({ lids: lidsFor(y, -x)*(1 - get().blink) })
  }
  return {
    /** The expressions as they are now. */
    get,
    /** Sets any of smile, speech, blink and pucker, each 0–1, and browLift, -0.4–1. The others stay. */
    set(values) {
      for (const [name, value] of Object.entries(values)) {
        if (!expressions.includes(name)) throw RangeError('Unknown expression: ' + name)
        check(name, value, ...expressionRanges[name])
      }
      give(values)
      follow()
    },
    /** Turns both eyes in the head, in radians: side toward the figure's own left, up toward the brow. The upper lids follow. */
    look(side, up = 0) {
      check('side', side, -gazeRange.side, gazeRange.side)
      check('up', up, -gazeRange.down, gazeRange.up)
      if (share(side, up) > 1 + 1e-9) throw RangeError('The eyes cannot look that far aside and up or down at once')
      for (const eye of eyes) eye.quaternion.setFromEuler(new Euler(-up, side, 0, 'YXZ'))
      follow()
    }
  }
}
