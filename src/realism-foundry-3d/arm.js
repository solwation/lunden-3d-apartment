import { MathUtils, Matrix4, Quaternion, Vector3 } from 'three'

const { clamp } = MathUtils, smooth = x => { const k = clamp(x, 0, 1); return k*k*(3 - 2*k) }
// The upper bone turns about itself so that the joint bends the way an elbow or a knee does: so much of the way, or the
// sleeve is torn open there, and so far at the most, or the shoulder is.
const hingeTurn = { share: .8, most: 1.2 }

/** The part of `turn` that is about `axis`, a unit vector, as an angle. */
export function twistOf({ x, y, z, w }, axis) {
  const angle = 2*Math.atan2(x*axis.x + y*axis.y + z*axis.z, w)
  return Math.atan2(Math.sin(angle), Math.cos(angle))
}

const elbowBends = new Vector3(-1, 0, 0)
/** Turns the upper bone of a bent limb about itself, so that its middle joint bends about `axis` as it does at rest. */
export function hinger(p) {
  const start = new Vector3(), next = new Vector3(), last = new Vector3(), way = new Vector3(), arm = new Vector3(), place = new Vector3(), jointTurn = new Quaternion()
  return (upper, lower, end, axis) => {
    const down = p.place(lower, next).sub(p.place(upper, start)).normalize(), bends = p.place(end, last).sub(p.place(lower, start)).normalize(), bent = smooth(4*way.copy(down).cross(bends).length())
    if (!bent) return
    const own = arm.copy(axis).applyQuaternion(p.facing(upper, jointTurn)), reached = p.place(end, last)
    p.turn(upper, jointTurn.setFromAxisAngle(down, bent*clamp(hingeTurn.share*Math.atan2(place.copy(own).cross(way).dot(down), own.dot(way)), -hingeTurn.most, hingeTurn.most)))
    p.aim(lower, p.place(end, start), reached)
  }
}

/** Lays the arms of a poser. Keep one for each person: it works in the same few vectors every time. turns: false leaves the upper arm as it swings, for
 * arms in places where turning it about itself would tear a short sleeve open. */
export function armLayer(p, { turns = true } = {}) {
  const start = new Vector3(), next = new Vector3(), last = new Vector3(), way = new Vector3()
  const jointTurn = new Quaternion(), turned = new Quaternion(), rests = new Quaternion()
  const hinge = hinger(p)
  /** The hand facing `hand` with its wrist at `at`, the elbow toward `toward`. The forearm takes half of the hand's twist. */
  return function layArm({ names: [upper, lower, end], long }, at, hand, toward) {
    if (!hand) {
      // A wrist dragged right up to its shoulder still leaves room for the elbow.
      const from = p.place(upper, start), least = .36 * long
      way.subVectors(at, from)
      if (way.lengthSq() < least * least) {
        if (way.lengthSq() < 1e-10) way.set(0, 0, 1)
        at.copy(from).addScaledVector(way.normalize(), least)
      }
    }
    p.reach(upper, lower, end, at, toward)
    // At rest an elbow bends forward, about −X.
    if (turns) hinge(upper, lower, end, elbowBends)
    // No palm direction requested. Leave the wrist in its rest pose relative to the forearm.
    if (!hand) return
    way.copy(p.place(end, last)).sub(p.place(lower, next)).normalize()
    // Its own rest is along the arm hanging down, whichever way that points now.
    rests.copy(p.facing(lower, jointTurn))
    turned.copy(hand).multiply(rests.invert())
    p.turn(lower, jointTurn.setFromAxisAngle(way, .5*twistOf(turned, way)))
    p.face(end, hand)
  }
}

const axes = new Matrix4(), ahead = new Vector3(), faces = new Vector3(), beside = new Vector3()
/** The turn of a hand whose palm faces `palm` and that points along `along` as near as that allows, both unit vectors. */
export function facingOf(along, palm, into) {
  faces.copy(palm).normalize()
  ahead.copy(along).addScaledVector(faces, -along.dot(faces)).normalize()
  return into.setFromRotationMatrix(axes.makeBasis(ahead, faces, beside.crossVectors(ahead, faces)))
}

// So much of their own curl the fingers keep in a hand laid flat, and the thumb: nobody presses them down.
const curlLeft = { finger: .2, thumb: .28 }
/** The turns of the fingers' joints of a hand laid flat, each finger and the thumb along the palm. */
export function flatFingers({ rest }, side, palm) {
  const turns = new Map(), way = new Vector3(), long = [['Proximal', 'Intermediate'], ['Intermediate', 'Distal'], ['Distal', '']], thumb = [['Metacarpal', 'Proximal'], ['Proximal', 'Distal'], ['Distal', '']]
  for (const digit of ['Index', 'Middle', 'Ring', 'Little', 'Thumb']) {
    let before = new Quaternion(), finger
    const keeps = digit === 'Thumb' ? curlLeft.thumb : curlLeft.finger
    for (const [name, next] of digit === 'Thumb' ? thumb : long) {
      const from = rest.get(side + digit + name), to = rest.get(side + digit + next)
      if (!from) continue
      // The last joint has nothing beyond it to aim: it goes on as the one before.
      const turn = before.clone()
      if (to) {
        const into = way.subVectors(to, from).normalize().dot(palm)
        ahead.copy(way)
        if (digit === 'Thumb') ahead.addScaledVector(palm, (keeps - 1)*into).normalize()
        else {
          // The outer joints of a curled finger point nearly straight into the palm, so the first one says which way it goes.
          finger ??= ahead.addScaledVector(palm, -into).normalize().clone()
          const down = keeps*Math.asin(Math.min(1, into))
          ahead.copy(finger).multiplyScalar(Math.cos(down)).addScaledVector(palm, Math.sin(down))
        }
        turn.setFromUnitVectors(way, ahead)
      }
      turns.set(side + digit + name, before.clone().invert().multiply(turn))
      before = turn
    }
  }
  return turns
}
