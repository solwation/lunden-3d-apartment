import { MathUtils, Quaternion, Vector3 } from 'three'
import { armLayer, facingOf, flatFingers, hinger } from './arm.js'
import { figurePart } from './merged-figure.js'
import { ownBody } from './own-body.js'
import { handFrame, neutral } from './skeleton.js'

// Puts a person in the pose of a host's own figure, standing, crouched, driving, lying or falling. The host says where the
// hips, wrists and ankles are and how hips, trunk, head, hands and feet are turned. Every joint between is worked out here,
// with the person's own lengths. All in the figure's own frame: metres and radians, +Z ahead, +X to their left, the floor
// at 0. livePose does more for somebody upright, such as sitting down, walking hands round clothes and grips.

const sides = ['left', 'right'], fingers = ['Index', 'Middle', 'Ring', 'Little']
const { clamp, lerp, smoothstep } = MathUtils
const v = (x = 0, y = 0, z = 0) => new Vector3(x, y, z), q = () => new Quaternion()
const X = v(1, 0, 0), Y = v(0, 1, 0), down = v(0, -1, 0)
// The shares of the trunk's turn from the hips, and of the head's from the trunk.
const trunkShares = { spine: .5, chest: .3, upperChest: .2 }, neckShare = .4
// The pelvis takes so much of a small tilt of the trunk, and all of it from `whole` on: nobody lies with upright hips.
const pelvis = { share: .6, whole: 1.3 }
// A host's legs are as good as straight from `to` of its standing height on, and folded under `from`.
const rising = { from: .6, to: .93 }
// How far the hips may sink, in heights of a person, for feet further off than the legs are long.
const sinks = .07
// A hand as made is half closed already: what each joint has of that, and how much of a curl the thumb and the tips take.
const made = .3, thumb = .5, tips = .6
// How far an empty hand may go from where the host has it, to be out of the clothes.
const astray = .05
// An empty hand over its own raised thigh lies on it, along it and a little inward: all of it nearer the bone than `near`, none
// further off than `far`, and only on a thigh that is up by `low` to `high` radians. Its wrist is `thick` over the cloth
// and at most `aside` of the bone.
const lap = { near: .17, far: .3, low: .6, high: 1.1, inward: .3, thick: .024, aside: .035 }

const foot = () => ({ at: v(), turn: q(), knee: v(0, 0, 1), free: 0 })
const hand = () => ({ at: v(), turn: q(), elbow: v(0, 0, -1), curls: null, free: 1 })
/** What followPose takes. Keep one for each person and change it every frame. RECIPES.md says what each part is. */
export const newTargets = () => ({ hips: { at: v(), turn: q(), follow: 0 }, trunk: q(), head: q(), feet: { left: foot(), right: foot() }, hands: { left: hand(), right: hand() } })

/**
 * Poses a person made standing with `skeleton: 'humanoid'`.
 *
 * stands: how high the hip joints and the ankles of the host's own figure are when it stands on its soles. Without it they
 * are taken for the person's own.
 */
export function followPose(root, { stands } = {}) {
  const skin = figurePart(root, 'Skin'), bones = skin?.skeleton?.bones
  if (!skin?.isSkinnedMesh || bones?.[0]?.name !== 'hips') throw TypeError('followPose needs a person made with skeleton: "humanoid" and stand: "flat"')
  const moved = bones.filter(({ name }) => !/^Skirt|Eye$/.test(name)), p = neutral(moved), hips = p.bones.get('hips'), layArm = armLayer(p, { turns: false }), hinge = hinger(p)
  const between = p.rest.get('leftUpperLeg').clone().add(p.rest.get('rightUpperLeg')).multiplyScalar(.5), own = { hips: between.y, ankles: p.rest.get('leftFoot').y }
  stands ??= own
  if (!(stands.hips > stands.ankles) || !(stands.ankles >= 0) || !Number.isFinite(stands.hips)) throw RangeError('Expected the heights of standing hips above those of the ankles')
  const size = p.rest.get('head').y/1.6, started = { hips: bones[0].position.clone(), turns: moved.map(bone => bone.quaternion.clone()) }
  between.sub(p.rest.get('hips'))
  const taller = own.hips - stands.hips, thicker = own.ankles - stands.ankles
  const legs = sides.map(side => {
    const names = ['UpperLeg', 'LowerLeg', 'Foot'].map(name => side + name), [hip, knee, ankle] = names.map(name => p.rest.get(name))
    return { side, names, long: hip.distanceTo(knee) + knee.distanceTo(ankle), joint: hip.clone().sub(p.rest.get('hips')), goal: v() }
  })
  const arms = sides.map(side => {
    const { along, across, palm } = handFrame(p, side), flat = flatFingers(p, side, palm), names = ['UpperArm', 'LowerArm', 'Hand'].map(name => side + name), [shoulder, elbow, wrist] = names.map(name => p.rest.get(name))
    return { side, names, across, out: side === 'left' ? 1 : -1, long: shoulder.distanceTo(elbow) + elbow.distanceTo(wrist), hangs: q().setFromUnitVectors(along, down), flat, turned: facingOf(along, palm, q()).invert() }
  })
  const body = ownBody(p, root.getObjectByName('Figure') ?? skin, size, sides), sitting = q().setFromAxisAngle(X, -Math.PI/2)
  // How the trousers and a coat lie when the thighs are up.
  for (const { names: [upper, lower] } of legs) { p.bones.get(upper).quaternion.copy(sitting); p.bones.get(lower).quaternion.copy(sitting).invert() }
  hips.updateMatrixWorld(true)
  body.seated()

  const facingHips = q(), on = q(), ahead = v(), aside = v(), axis = v(), palms = v(), from = v(), to = v(), wrist = v(), pole = v(), shift = v(), share = q(), none = q(), turn = q()

  function poseTrunk({ hips: { at, turn: wanted, follow }, trunk, head, feet }) {
    for (const bone of p.bones.values()) bone.quaternion.identity()
    const facing = facingHips.copy(wanted)
    if (follow) {
      share.copy(facing).invert()
      const tilt = Math.acos(clamp(from.copy(Y).applyQuaternion(trunk).applyQuaternion(share).y, -1, 1))
      facing.multiply(share.copy(none).slerp(turn.setFromUnitVectors(Y, from), follow*lerp(pelvis.share, 1, smoothstep(tilt, 0, pelvis.whole))))
    }
    const high = smoothstep(at.y/stands.hips, rising.from, rising.to)
    hips.quaternion.copy(facing)
    hips.position.copy(at).sub(from.copy(between).applyQuaternion(facing))
    hips.position.y += taller*high
    let sink = 0
    for (const { side, joint, long, goal } of legs) {
      goal.copy(feet[side].at).add(from.set(0, thicker, 0).applyQuaternion(feet[side].turn))
      from.copy(joint).applyQuaternion(facing).add(hips.position)
      // A foot that stands on nothing keeps the bend of the host's knee instead of its place.
      if (feet[side].free) goal.sub(from).multiplyScalar(lerp(1, long/(stands.hips - stands.ankles), feet[side].free)).add(from)
      if (!high) continue
      const reach = .999*long, flat = Math.hypot(from.x - goal.x, from.z - goal.z)
      sink = Math.max(sink, from.y - goal.y - Math.sqrt(Math.max(0, reach*reach - flat*flat)))
    }
    hips.position.y -= Math.min(sink, sinks*size*1.75)*high
    hips.updateMatrixWorld(true)
    share.copy(facing).invert().multiply(trunk)
    for (const [name, by] of Object.entries(trunkShares)) p.bones.get(name).quaternion.slerp(share, by)
    share.copy(trunk).invert().multiply(head)
    p.bones.get('neck').quaternion.slerp(share, neckShare)
    p.bones.get('head').quaternion.slerp(share, 1 - neckShare)
    hips.updateMatrixWorld(true)
  }

  function curl({ side, across, out }, curls) {
    const bend = (name, by) => p.bones.get(side + name)?.quaternion.setFromAxisAngle(across, -out*by)
    fingers.forEach((name, i) => {
      const [near, far] = curls[i]
      bend(name + 'Proximal', near - made); bend(name + 'Intermediate', far - made); bend(name + 'Distal', tips*(far - made))
    })
    // The thumb closes across the palm.
    bend('ThumbMetacarpal', thumb*curls[4][0]); bend('ThumbProximal', thumb*curls[4][1])
  }

  /** How much a wrist is over its own raised thigh. Then also how a hand lies there, in `on`, and where its wrist is, in `to`. */
  function overLap(a, at, raised) {
    const up = smoothstep(raised, lap.low, lap.high)
    if (!up) return 0
    p.place(a.side + 'UpperLeg', from)
    p.place(a.side + 'LowerLeg', axis).sub(from)
    const long = axis.length(); axis.divideScalar(long)
    const along = shift.subVectors(at, from).dot(axis)
    shift.addScaledVector(axis, -along)
    const share = along/long, over = up*(1 - smoothstep(shift.length(), lap.near*size, lap.far*size))*smoothstep(share, .1, .35)*(1 - smoothstep(share, .8, .95))
    if (!over) return 0
    const top = ahead.copy(Y).applyQuaternion(facingHips)
    top.addScaledVector(axis, -top.dot(axis)).normalize()
    const side = aside.crossVectors(top, axis), off = clamp(shift.dot(side), -lap.aside*size, lap.aside*size)
    // The palm at the knuckles on the cloth, a hand's half on from the wrist.
    const high = body.thighAt(a.side, clamp(share + .08*size/long, 0, 1), top) + lap.thick*size
    facingOf(shift.copy(axis).addScaledVector(side, -a.out*lap.inward).normalize(), palms.copy(top).negate(), on).multiply(a.turned)
    to.copy(from).addScaledVector(axis, along).addScaledVector(top, high).addScaledVector(side, off)
    return over
  }

  function poseArm(a, { at, turn: facing, elbow, curls, free }, folded, raised) {
    if (curls) curl(a, curls)
    turn.copy(facing).multiply(a.hangs)
    wrist.copy(at); pole.copy(elbow)
    const lies = free ? free*overLap(a, at, raised) : 0
    if (lies) {
      turn.slerp(on, lies)
      wrist.lerp(to, lies)
      for (const [name, flat] of a.flat) p.bones.get(name).quaternion.slerp(flat, lies)
    }
    layArm(a, wrist, turn, pole)
    if (!free) return
    // The hand goes the way out of whatever it is in, then the elbow to its own side for the forearm.
    if (body.wayOut(a.side, shift, folded)) layArm(a, wrist.add(shift.clampLength(0, astray*size).multiplyScalar(free*(1 - lies))), turn, pole)
    if (body.wayOut(a.side, shift, folded, true)) layArm(a, wrist, turn, pole.addScaledVector(to.set(a.out, 0, 0).applyQuaternion(facingHips), Math.min(shift.length(), astray*size)*free))
  }

  return {
    root, poser: p,
    /** How far the person's ankles are above its soles, over the host's. */
    thicker,
    pose(targets) {
      poseTrunk(targets)
      const raised = {}
      for (const { side, names, goal } of legs) {
        const { turn: facing, knee } = targets.feet[side], [upper, lower, end] = names
        p.reach(upper, lower, end, goal, knee)
        hinge(upper, lower, end, X)
        p.face(end, facing)
        p.place(lower, from).sub(p.place(upper, to)).normalize()
        raised[side] = Math.acos(clamp(from.dot(to.copy(down).applyQuaternion(facingHips)), -1, 1))
      }
      for (const a of arms) poseArm(a, targets.hands[a.side], clamp((raised.left + raised.right)/Math.PI, 0, 1), raised[a.side])
      for (const bone of moved) bone.quaternion.copy(p.bones.get(bone.name).quaternion)
      bones[0].position.copy(hips.position)
    },
    /** As they were made. */
    reset() {
      moved.forEach((bone, i) => bone.quaternion.copy(started.turns[i]))
      bones[0].position.copy(started.hips)
    }
  }
}
