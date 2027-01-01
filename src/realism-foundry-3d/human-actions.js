import { AnimationMixer, Box3, MathUtils, Quaternion, Skeleton, Vector3 } from 'three'
import { contacts, seatProp } from './body-contact.js'
import { figurePart } from './merged-figure.js'
import { placeFoot, poser, seatRange } from './skeleton.js'
import { skirtHanger } from './skirt.js'
import { gait, running, walking } from './walk.js'

const sides = ['left', 'right']
const { smoothstep } = MathUtils

// Work in the figure's own frame, even when the host rotates or scales it.
// Only the bones are copied. Soles, lap and hands use the original surfaces.
function neutral(bones) {
  const copy = new Map()
  for (const bone of bones) {
    const joint = bone.clone(false)
    joint.quaternion.identity()
    copy.set(joint.name, joint)
    if (bone.parent.isBone) copy.get(bone.parent.name).add(joint)
  }
  return poser(copy)
}

function breathing(bones, size) {
  const chest = bones.get('chest'), neck = bones.get('neck')
  const rest = chest.position.clone(), head = neck.position.clone()
  return {
    sample(t) {
      // A quiet inhalation, longer release, then a short pause. Keep the
      // legs planted and let the shoulders follow the rise of the rib cage.
      const wave = t < .4 ? smoothstep(t, 0, .4) : 1 - smoothstep(t, .4, .9)
      chest.position.copy(rest)
      chest.position.y += .003*size*wave
      chest.position.z += .005*size*wave
      neck.position.copy(head)
      neck.position.z -= .004*size*wave
    },
    reset() { chest.position.copy(rest); neck.position.copy(head) }
  }
}

function sitting(root, bones, size, held, seat) {
  const p = neutral(bones)
  const hips = p.bones.get('hips'), start = hips.position.clone()
  // Solve the existing seated pose once, including actual trouser compression
  // and free fingers resting on the thighs. Move the seat behind the ankles.
  contacts(root, new Skeleton([...p.bones.values()])).settle(p, seat, size, held)
  const back = p.place('leftFoot').z - p.rest.get('leftFoot').z
  const end = hips.position.clone()
  end.z -= back
  const [feet, knees] = ['Foot', 'LowerLeg'].map(name => sides.map(side => {
    const at = p.place(side + name)
    at.z -= back
    return at
  }))
  // Its own joints hang from the legs in each frame instead of turning towards the seat.
  const skirt = skirtHanger(root, figurePart(root, 'Skin').skeleton), folds = new Set(skirt?.bones)
  const turns = bones.flatMap(bone => {
    // The gaze of a live face stays with the host.
    if (folds.has(bone) || bone.name.endsWith('Eye') || held.some(side => bone.name.startsWith(side) && !/Leg|Foot|Shoulder/.test(bone.name))) return []
    const joint = p.bones.get(bone.name)
    return [{ bone, joint, rest: bone.quaternion.clone(), target: joint.quaternion.clone() }]
  })
  const above = new Quaternion(), across = new Vector3(1, 0, 0)
  const pelvis = bones[0], perch = end.y > start.y - .14*size
  let prop
  return {
    sample(t) {
      if (!prop) {
        prop = seatProp(seat)
        prop.position.z = -back
        root.add(prop)
      }
      const lower = perch ? smoothstep(t, .52, .78) : smoothstep(t, .18, .90)
      const lean = (perch ? .32 : .48)*smoothstep(t, 0, .5)*(1 - smoothstep(t, .64, 1))
      hips.position.lerpVectors(start, end, lower)
      if (perch) {
        // For a high stool, load both knees, push off together, clear the
        // front edge and land on the seat before the feet hang freely.
        const push = smoothstep(t, .42, .62)
        const rise = Math.max(0, end.y - start.y)
        hips.position.y += rise*(smoothstep(t, .50, .64) - lower)
        hips.position.y += size*(-.085*smoothstep(t, .25, .42)*(1-push)
          + .053*push*(1 - smoothstep(t, .66, .84)))
      }
      for (const { bone, joint, rest, target } of turns) {
        const arm = /Arm|Hand|Thumb|Index|Middle|Ring|Little/.test(bone.name)
        joint.quaternion.slerpQuaternions(rest, target, arm ? smoothstep(t, .1, 1) : lower)
      }
      // Hinge over the feet before lowering the pelvis, then return upright.
      // Swing the hands clear of the knees. Occupied hands retain their grip.
      p.bones.get('spine').rotateX(lean)
      p.bones.get('neck').rotateX(-lean)
      for (const side of held) p.bones.get(side + 'Shoulder').rotateX(-lean)
      // Cloth between the knees lies higher than bare thighs, so the hands come down on it from above.
      if (skirt) for (const side of sides) if (!held.includes(side)) p.bones.get(side + 'UpperArm').quaternion.premultiply(above.setFromAxisAngle(across, -.12*smoothstep(t, .5, .85)*(1 - smoothstep(t, .88, 1))))
      if (t > 0 && t < 1) sides.forEach((side, i) => {
        const sign = i ? -1 : 1, step = smoothstep(t, .16*i, .16*(i+1))
        const foot = p.rest.get(side + 'Foot'), ankle = foot.clone().lerp(feet[i], step)
        // Unweight one foot at a time to widen the stance.
        const hang = perch ? smoothstep(t, .50, .71) : smoothstep(t, .72, .9)
        ankle.y = foot.y + .018*size*Math.sin(Math.PI*step) + (feet[i].y - foot.y)*hang
        const knee = new Vector3(sign*.10, lower, 1)
        // In a skirt the knees come together on the way down.
        if (skirt) knee.normalize().lerp(knees[i].clone().sub(p.place(side + 'UpperLeg')).normalize(), lower)
        placeFoot(p, side, ankle, { heading: sign*(skirt ? .05 : .12)*step, knee })
        if (!held.includes(side)) {
          const arm = p.bones.get(side + 'UpperArm')
          arm.rotateZ(sign*.27*lean)
          arm.rotateX(-1.5*lean)
        }
      })
      pelvis.position.copy(hips.position)
      for (const { bone, joint } of turns) bone.quaternion.copy(joint.quaternion)
      if (skirt) {
        pelvis.updateWorldMatrix(true, true)
        skirt.hang()
      }
    },
    reset() {
      pelvis.position.copy(start)
      for (const { bone, rest } of turns) bone.quaternion.copy(rest)
      skirt?.reset()
      prop.removeFromParent()
      prop.geometry.dispose()
      prop.material.dispose()
      prop = null
    }
  }
}

/** Idle, Walk, Run and Sit for a flat Foundry Human. Time is absolute in seconds.
 * Switching entries or calling reset restores the original rig. No clip is added. */
export function humanActions(root, { seat = seatRange[2], height, clips = root.animations } = {}) {
  const skin = figurePart(root, 'Skin'), bones = skin?.skeleton?.bones
  if (!skin?.isSkinnedMesh || bones?.[0]?.name !== 'hips') return []
  const figure = bones[0].parent
  if (!figure || figure.getObjectByName('Ground') || figure.getObjectByName('Seat')) return []
  const minSeat = figure.name === 'Child' ? .26 : seatRange[0]
  if (!Number.isFinite(seat) || seat < minSeat || seat > seatRange[1]) throw RangeError('Invalid seat height')
  const joints = new Map(bones.map(b => [b.name, b]))
  const part = name => figurePart(figure, name)
  if (['head', 'neck', 'spine', 'chest', 'upperChest'].some(name => !joints.has(name)) ||
      sides.some(side => ['UpperLeg', 'LowerLeg', 'Foot', 'UpperArm', 'LowerArm', 'Hand'].some(name => !joints.has(side + name))) ||
      !(part('Soles') || part('Feet')) || !(part('Trousers') || part('Briefs') && part('Legs'))) return []
  const held = sides.filter(side => figure.getObjectByName(side + 'Grip'))
  // A loaded GLB without a recipe still has its exact bind-pose crown.
  // The box of the geometry would add the reach of a live face's targets.
  if (height === undefined) {
    height = new Box3().setFromBufferAttribute(skin.geometry.attributes.position).max.y
  }
  if (!(height > 0) || !Number.isFinite(height)) throw RangeError('Invalid figure height')
  const size = height/1.75
  let active
  function action(name, duration, create) {
    let motion
    const loop = name !== 'Sit'
    const entry = {
      name, duration, loop,
      sample(seconds) {
        if (active && active !== entry) active.reset()
        motion ??= create()
        active = entry
        const elapsed = Math.max(0, seconds)
        motion.sample(loop ? elapsed%duration/duration : Math.min(1, elapsed/duration))
      },
      reset() {
        if (active !== entry) return
        motion.reset()
        active = null
      }
    }
    return entry
  }
  function locomotion(pattern) {
    const { name, stride } = pattern, existing = clips.find(clip => clip.name === name)
    const duration = existing?.duration ?? pattern.duration
    const entry = action(name, duration, () => {
      const clip = existing ?? gait(figure, neutral(bones), size, held, pattern).clip
      const mixer = new AnimationMixer(root)
      return {
        sample(t) { mixer.clipAction(clip).play(); mixer.setTime(t*duration) },
        reset() { mixer.stopAllAction(); mixer.uncacheRoot(root) }
      }
    })
    entry.stride = stride*size
    return entry
  }
  return [
    action('Idle', 4, () => breathing(joints, size)),
    locomotion(walking), locomotion(running),
    action('Sit', 1.65, () => sitting(figure, bones, size, held, seat))
  ]
}
