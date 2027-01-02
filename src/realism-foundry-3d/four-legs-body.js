import { cone, ball, loft, place, placed, skinSteps } from './implicit.js'
import { never } from './steps.js'

// The body that the animals on four legs share, from numbers in centimetres. Each kind has
// its own numbers and its own head: dog-body.js and cat-body.js.
export const ease = (x, a, b) => { const t = Math.min(1, Math.max(0, (x - a)/(b - a))); return t*t*(3 - 2*t) }
const along = (a, b, x, y, z) => {
  const d = b.map((v, i) => v - a[i])
  return ease(((x - a[0])*d[0] + (y - a[1])*d[1] + (z - a[2])*d[2])/d.reduce((s, v) => s + v*v, 0), 0, 1)
}

/** Pivots of the spine as [y, z]. */
export function spineOf(b) {
  const { hip } = b.hind, front = b.fore.elbow[2] + 2, at = t => hip[2] + (front - hip[2])*t, top = z => b.trunk.reduce((best, r) => Math.abs(r[0] - z) < Math.abs(best[0] - z) ? r : best)[1]
  return { loin: [top(at(.35)) - 5*b.build, at(.35)], chest: [top(at(.72)) - 6*b.build, at(.72)] }
}
/** The tail before it is bent, straight back and a little up. */
export function tailOf({ tail }) {
  return Array.from({ length: 7 }, (_, i) => [0, tail.base[0] + tail.length*i/6*.34, tail.base[1] - tail.length*i/6*.94])
}

/** Everything below the head that the skin is made of. Each part knows its joint and its region. */
export function torsoOf(b) {
  const parts = [], m = b.muscle, g = b.bone, foot = b.foot
  const T = b.build, add = (d, k, cell, more) => parts.push({ d, k: k*T, cell: cell*T**.8*(b.loose ?? 1), ...more })
  const run = (a, b, from, to) => (x, y, z) => [[from, 1 - along(a, b, x, y, z)], [to, along(a, b, x, y, z)]]
  const { fore, hind, neck, head, tail } = b
  const mix = (p, q, t) => p.map((v, i) => v + (q[i] - v)*t), off = (p, x, y, z) => [p[0] + x, p[1] + y, p[2] + z]
  const claws = [], side = [1, 0, 0], { loin: [, loinZ], chest: [, chestZ] } = spineOf(b)

  add(loft(b.trunk, { power: 2, egg: .12, soft: 4 }), 2, .9, { region: 'trunk', bone: (x, y, z) => { const l = ease(z, loinZ - 5*T, loinZ + 5*T), c = ease(z, chestZ - 5*T, chestZ + 5*T); return [['Hips', 1 - l], ['Loin', l*(1 - c)], ['Chest', c]] } })
  // The breastbone curves up from the keel between the shoulders.
  const keel = b.trunk.at(-3), chest = b.trunk.at(-1)
  add(cone([0, keel[2] + 3*T, keel[0]], [0, chest[2] + 4.7*T, chest[0] - .4*T], 3*T*(b.keel ?? 1), 2.7*T*(b.keel ?? 1), { mid: .55*T }), 2.9, .85, { region: 'trunk', bone: 'Chest' })
  // Neck, from between the shoulders to the skull.
  const [by, bz] = neck.base, [jy, jz] = neck.joint
  const lean = Math.atan2(jz - bz, jy - by), length = Math.hypot(jz - bz, jy - by), up = Math.PI/2 - lean
  add(place([0, by, bz], up, loft([[-3, neck.from[1], -neck.from[1]*1.2, neck.from[0]], [length*.45, neck.to[1]*1.08, -neck.to[1]*1.1, neck.to[0]*1.1], [length - .5, neck.to[1]*.55, -neck.to[1], neck.to[0]]], { soft: 3.4 })), 4.5, .8, { region: 'neck', bone: (x, y, z) => { const t = ((y - by)*(jy - by) + (z - bz)*(jz - bz))/length**2, a = ease(t, -.25, .3), c = ease(t, .3, .75), e = ease(t, .8, 1.1); return [['Chest', 1 - a], ['Neck', a*(1 - c)], ['Nape', c*(1 - e)], ['Head', e]] } })

  // The nape runs from the back of the skull into the neck.
  add(cone(placed([0, jy, jz], head.pitch, [0, 1.3*head.skull, .6*head.skull]), placed([0, by, bz], up, [0, neck.from[1]*.42, length*.35]), 3*head.skull, neck.from[1]*.5), 3, .7, { region: 'neck', bone: parts.at(-1).bone })

  // The blade lies against the ribs. The triceps tapers to the point of the elbow
  // behind the upper arm, with a much narrower forearm below the joint.
  const blade = off(fore.scapula, 1.95*T, -1.5*T, -.6*T), point = off(fore.shoulder, 1.1*T, 0, 0)
  const triceps = mix(blade, fore.elbow, .48)
  add(cone(blade, point, 2.3*m, 2.1*m, { flat: [side, .74], mid: .85*m }), 1.8, .85, { region: 'fore', bone: [['Chest', .45], ['Shoulder', .55]] })
  add(cone(point, fore.elbow, 2.3*m, 1.75*g, { flat: [side, .86], mid: .4*m }), b.upperArm ?? 2.25, .75, { region: 'fore', bone: 'UpperArm' })
  add(cone(off(triceps, .55*T, 0, -.8*T), off(fore.elbow, 0, .45*g, -1.2*g), 3.5*m, 1.32*g, { flat: [side, .65], mid: .35*m }), 1.9, .75, { region: 'fore', bone: run(triceps, fore.elbow, 'Shoulder', 'UpperArm') })
  add(cone(fore.elbow, fore.wrist, 2.05*g, 1.13*g, { flat: [side, .94], mid: .06*g }), 1, .53, { region: 'fore', bone: 'Forearm' })
  add(ball(off(fore.elbow, 0, .4*g, -1.65*g), [.87*g, 1.3*g, .95*g]), .8, .55, { region: 'fore', bone: [['UpperArm', .4], ['Forearm', .6]] })
  add(ball(off(fore.wrist, 0, 0, .1), [1.15*g, 1.4*g, 1.15*g]), 1, .4, { region: 'fore', bone: [['Forearm', .5], ['Wrist', .5]] })
  add(ball(off(fore.wrist, .2, -.8*g, -.86*g), [.36*g, .42*g, .36*g]), .4, .3, { region: 'pad', bone: 'Wrist' })
  add(cone(fore.wrist, off(fore.paw, 0, .5, -.4), 1.05*g, 1.3*foot), .6, .4, { region: 'fore', bone: 'Wrist' })
  paw(fore.paw, 1, 'FrontPaw', 'Wrist')

  // Keep the gluteal mass below the spine. The quadriceps projects forward
  // above the kneecap and the hamstrings sweep back towards the pelvis.
  const ischium = [hind.hip[0]*.72, hind.hip[1] - 1.8*m, hind.hip[2] - 4.9*m]
  add(ball(off(hind.hip, -.55*m, -.6*m, .6*m), [3*m, 4.2*m, 5.5*m]), 2.4, .9, { region: 'hind', bone: [['Hips', .6], ['Thigh', .4]] })
  add(cone(mix(hind.hip, hind.stifle, .16), hind.stifle, 4.85*m, 2.45*m, { flat: [side, .59], mid: 1.2*m }), 2.4, .78, { region: 'hind', bone: 'Thigh' })
  add(cone(ischium, mix(hind.stifle, hind.hock, .3), 3.65*m, 1.6*m, { flat: [side, .76], mid: .85*m }), 2.7, .8, { region: 'hind', bone: (x, y, z) => { const t = along(ischium, mix(hind.stifle, hind.hock, .3), x, y, z), e = ease(t, .55, 1); return [['Hips', .55*(1 - t)], ['Shin', e], ['Thigh', 1 - .55*(1 - t) - e]] } })
  add(ball(off(hind.stifle, 0, -.2*g, .8*g), [1.45*g, 1.75*g, 1.45*g]), 1, .65, { region: 'hind', bone: [['Thigh', .5], ['Shin', .5]] })
  add(cone(hind.stifle, hind.hock, 1.9*g, .85*g, { mid: -.08*g }), 1.1, .56, { region: 'hind', bone: 'Shin' })
  add(cone(off(mix(hind.stifle, hind.hock, .12), 0, -.2, -1.2), off(mix(hind.stifle, hind.hock, .6), 0, .4, -1), 2.15*m, .78*g, { mid: .4*m }), 1, .55, { region: 'hind', bone: 'Shin' })
  const heel = off(hind.hock, 0, 1.15*g, -1.55*g)
  add(cone(off(mix(hind.stifle, hind.hock, .55), 0, .3, -1), heel, .7*g, .55*g), .5, .4, { region: 'hind', bone: run(mix(hind.stifle, hind.hock, .8), heel, 'Shin', 'Hock') })
  add(ball(off(hind.hock, 0, 0, 0), [1.12*g, 1.3*g, 1.25*g]), .6, .4, { region: 'hind', bone: [['Shin', .5], ['Hock', .5]] })
  add(cone(heel, off(hind.hock, 0, -1.6*g, -.1), .62*g, .8*g), .6, .4, { region: 'hind', bone: 'Hock' })
  add(cone(hind.hock, off(hind.paw, 0, .5, -.4), 1.02*g, 1.2*foot), .6, .4, { region: 'hind', bone: 'Hock' })
  paw(hind.paw, .94, 'HindPaw', 'Hock')

  function paw([x, y, z], scale, bone, above) {
    const s = foot*scale, r = .74*s, at = (i, up, on) => [x + i*s, up*s, z + on*s]
    add(ball(at(0, 1.55, .1), [1.55*s, 1.25*s, 1.5*s]), .5, .3, { region: 'paw', bone: (px, py, pz) => { const e = ease(pz + (y - py)*.8, z - .9*s, z + .9*s); return [[above, 1 - e], [bone, e]] } })
    ;[-1.5, -.5, .5, 1.5].forEach((i, n) => {
      const reach = [2.75, 3.65, 3.6, 2.6][n], spread = i*.86
      add(cone(at(spread*.75, 1.75, .4), at(spread, 1.62, reach*.56), .62*s, r), .22, .22, { region: 'toe', bone })
      add(cone(at(spread, 1.6, reach*.56), at(spread*1.04, .74, reach - .35), r, r*.88), .16, .22, { region: 'toe', bone })
      claws.push({ at: at(spread*1.05, 1, reach + .1), r: .24*s, length: .85*s*(b.claw ?? 1), bone })
      add(ball(at(spread, .36, reach*.72), [.5*s, .36*s, .72*s]), .12, .22, { region: 'pad', bone })
    })
    add(ball(at(0, .5, .55), [1.25*s, .5*s, .95*s]), .15, .25, { region: 'pad', bone })
  }

  // Tail, straight here. A pose bends it into the way the breed carries it.
  const spine = tailOf(b), joints = spine.length - 1
  for (let i = 0; i < 3*joints; i++) {
    const q = i/3, at = t => { const n = Math.min(joints - 1, Math.floor(t)); return mix(spine[n], spine[n + 1], t - n) }
    const r = t => tail.r[0] + (tail.r[1] - tail.r[0])*(t/joints)**.8, near = Math.floor(q)
    const bone = (x, y, z) => {
      const back = (spine[0][2] - z)/(spine[0][2] - spine[joints][2])*joints, n = Math.max(0, Math.min(joints - 1, Math.round(back))), w = ease(back - n, -.5, .5)
      return n ? [['Tail' + n, 1 - w], ['Tail' + (n + 1), w]] : [['Hips', 1 - w], ['Tail1', w]]
    }
    add(cone(at(q), at(q + 1/3), r(q), r(q + 1/3)), i > 1 ? .3 : 1.6, .5, { region: 'tail', bone, near })
  }

  return { parts, add, claws, neck: { o: [0, by, bz], up, length, from: neck.from, to: neck.to } }
}

/** The closed skin of a body made by `kind.partsOf`. `coarse` makes the triangles larger. */
export function* bodySteps(kind, b, coarse = 1, spent = never) {
  const { parts, frame } = kind.partsOf(b, coarse > 2 ? 1.6 : 1)
  const front = frame.on([0, 0, frame.zz(20)])[2], back = b.tail.base[1] - b.tail.length, half = 1.06*Math.max((front - back)/2, b.withers*.75), unit = .16*b.build**.8, levels = Math.ceil(Math.log2(2*half/unit))
  // Thin legs and tails stay whole however large the other triangles are.
  const thin = b.build**.8, cell = c => c < .6*thin ? Math.min(c*coarse, Math.max(1.7*(b.bone ?? 1), 2.8*c)) : c*coarse
  return { ...yield* skinSteps(parts.map(p => ({ ...p, cell: cell(p.cell) })), { centre: [0, unit*2**(levels - 1) - .28*half, (front + back)/2], size: unit*2**levels, levels }, spent), parts, frame }
}
