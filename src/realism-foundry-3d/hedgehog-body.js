import { ball, cone, leaf, loft, place, placed } from './implicit.js'

// The anatomy of a European hedgehog in centimetres: feet at y = 0, nose toward +Z, left side at +X.
// RECIPES.md tells which numbers are measured and which are estimates.
const adult = { size: 1, fat: 1, head: 1, snout: 1, eye: 1, ear: 1, drop: 0, limb: 1, open: 1, fur: 1, spine: 2.2, spines: 1, white: .04, old: 1, walks: true }
export const ages = {
  // Born blind, with pale spines in pink skin. It lies on its belly and can only paddle.
  newborn: { ...adult, size: .285, fat: .84, head: 1.2, snout: .62, eye: .9, ear: .42, drop: 1.75, limb: .82, open: 0, fur: 0, spine: 2.5, spines: .09, white: 1, old: 0, walks: false },
  nestling: { ...adult, size: .46, fat: .92, head: 1.2, snout: .76, eye: 1, ear: .7, drop: 1.1, limb: .92, open: .55, fur: .4, spine: 2.5, spines: .42, white: .3, old: .45, walks: false },
  juvenile: { ...adult, size: .63, fat: .95, head: 1.15, snout: .88, eye: 1.16, ear: 1.1, drop: .2, fur: .85, spine: 2.5, spines: .72, white: .09, old: .9 },
  autumn: { ...adult, size: .81, fat: .97, head: 1.06, snout: .96, eye: 1.05, ear: 1.05, spine: 2.35, spines: .88 },
  adult
}
export const conditions = { slim: .87, normal: 1, round: 1.13 }

const ease = (x, a, b) => { const t = Math.min(1, Math.max(0, (x - a)/(b - a))); return t*t*(3 - 2*t) }
const mix = (a, b, t) => a + (b - a)*t

/** Every part of the skin with its bone and region, and the places that the coat and the skeleton need.
 * `coarse` thickens what a coarse skin would miss. */
export function bodyOf(age, condition, light) {
  const a = ages[age], F = a.fat*(age === 'adult' ? conditions[condition] : 1), H = a.head, D = a.drop, S = a.snout, thick = light ? 1.5 : 1
  const parts = [], add = (d, k, cell, more) => parts.push({ d, k, cell: light ? Math.max(cell*2, more.fine || cell < .2 ? .3 : .36) : cell, ...more })
  const mid = 6.3 - D, trunk = [[-12, 6.5, 3.5, 2.1], [-9.6, 9.6, 2.1, 4.6], [-5.2, 11.2, 1.6, 6.1], [0, 10.9, 1.7, 6], [4.2, 9.3, 2.2, 4.8], [7.2, 7.5, 3.2, 3.1]]
    .map(([z, top, bottom, w]) => [z, mid + (top - 6.3)*mix(1, F, .8), Math.max(.3, mid + (bottom - 6.3)*mix(1, F, .6)), w*F])
  add(loft(trunk, { power: 2.1, soft: 1.6 }), .5, .5, { bone: 'Body', region: 'trunk' })
  // The head in its own frame: the joint of the skull at the origin, z toward the nose.
  const o = [0, 5.5 - D*.85, 7], pitch = -.1, tip = z => (z < 2.4 ? z : 2.4 + (z - 2.4)*S)*H, at = ([x, y, z]) => [x*H, y*H, tip(z)]
  const on = (d, k, cell, more) => add(place(o, pitch, d), k*H, cell*H, { bone: 'Head', region: 'head', ...more })
  on(ball([0, .15*H, .9*H], [2.55*H, 2.35*H, 2.7*H]), 1.6, .36)
  on(cone(at([0, 0, 1.8]), at([0, -.72, 5.75]), 1.72*H, .5*H), .9, .24)
  on(ball(at([1.3, -.62, 2.1]), [1.25*H, 1.2*H, 1.5*H]), .9, .3)
  // The upper lip swells on both sides behind the nose.
  on(ball(at([.3, -.95, 5.2]), [.38*H, .36*H, .75*H]), .3, .15, { region: 'muzzle' })
  const R = .43*H*a.eye, eye = [1.36*H, .22*H, tip(3.35)], yaw = .82, out = [Math.sin(yaw), .12, Math.cos(yaw)]
  const off = (k, p = eye) => p.map((v, i) => v + out[i]*k)
  on(ball([eye[0]*.98, eye[1] + .8*R, eye[2] - .1*H], [.5*H, .3*H, .55*H]), .5, .2)
  on(ball(off(-.08*R), [R*1.2, R*1.2, R*1.2]), .3, .13, { region: 'lid' })
  if (a.open) on(ball(off(.95*R), [R*.82, R*.74*a.open, R*.82]), .07, .085, { cut: true, region: 'lid' })
  // Lower jaw, a little shorter than the upper one.
  const hinge = at([0, -1.05, 2.1])
  on(cone(at([0, -1.5, 2.5]), at([0, -1.46, 4.9]), .74*H, .26*H), .28, .17, { bone: 'Jaw', region: 'jaw' })
  const nose = { at: at([0, -.66, 6.02]), r: .5*H }
  if (light) on(ball(nose.at, [.5*H, .42*H, .42*H]), .1, .2, { region: 'nose' })
  // Ears: low and round, in the fringe between the face and the spines.
  const E = a.ear*H, ear = (x, up, z, half, cup = 1) => ({ at: [(1.95 + x*a.ear)*H, 1.35*H + up*E, z*H], across: [-.55, .1, .83], half: half*E, thick: 1, cup })
  on(leaf([ear(0, -.35, 1.35, .6, .4), ear(.16, .3, 1.3, .78), ear(.3, .85, 1.2, .66), ear(.38, 1.24, 1.12, .24)], .1*thick*H, -.4), .16, .13, { region: 'ear' })

  // Legs. Most of them hides in the fur of the flank.
  const spread = D*.5, limbs = {}
  for (const [name, front, top, bend, ankle, toes] of [['Fore', true, [2.9, 5, 4.3], [3.35, 3.2, 3.1], [3.1, 1.15, 4.3], [3.05, .42, 5.3]], ['Hind', false, [3.1, 5, -6.6], [4, 3.3, -5.2], [3.5, 1, -7.3], [3.5, .42, -5.1]]]) {
    const wide = mix(1, F, .7), put = ([x, y, z], k) => [x*wide + spread*k, Math.max(y > 1 ? .55 : .35, y - D*k), z]
    const p = { top: put(top, .9), bend: put(bend, .8), ankle: put(ankle, .3), toes: put(toes, 0) }, L = a.limb, foot = name + 'Foot'
    limbs[name] = { ...p, front }
    add(cone(p.top, p.bend, 1.5*L, 1.02*L), .7, .4, { bone: name, region: 'leg' })
    add(cone(p.bend, p.ankle, .98*L, .56*L), .4, .3, { bone: name, region: 'leg' })
    const heel = front ? [p.toes[0], .48*L, p.toes[2] - .75] : [p.ankle[0], .46*L, p.ankle[2] - .1]
    add(cone(p.ankle, heel, .56*L, .44*L), .3, .24, { bone: foot, region: 'foot', fine: true })
    add(cone(heel, [p.toes[0], .36*L, p.toes[2]], .44*L, .56*L, { flat: [[0, 1, 0], .62] }), .25, .22, { bone: foot, region: 'foot', fine: true })
    // Five toes with claws, the outer ones shorter and turned outward.
    for (let i = -2; i <= 2; i++) {
      const turn = i*.24 + .08, far = (front ? .92 : .98) - .12*i*i*(i < 0 ? 1.1 : .8), root = [p.toes[0] + i*.25*L, .3*L, p.toes[2] + .12 - .05*i*i], end = [root[0] + Math.sin(turn)*far*L, .2*L, root[2] + Math.cos(turn)*far*L]
      add(cone(root, end, .2*L*(light ? 1.3 : 1), .16*L*(light ? 1.2 : 1)), .1, .13, { bone: foot, region: 'toe' })
      if (!light) add(cone(end, [end[0] + Math.sin(turn)*.55*L, .05, end[2] + Math.cos(turn)*.55*L], .085*L, .022), .03, .07, { bone: foot, region: 'claw' })
    }
  }
  return { ...a, age, fat: F, parts, mid, trunk, limbs, head: { o, pitch, H, eye: placed(o, pitch, off(-.02*R)), R, nose, hinge: placed(o, pitch, hinge), mouth: placed(o, pitch, at([0, -1.16, 6.1])), tip, world: p => placed(o, pitch, at(p)) } }
}

/** How high the lower edge of the spines lies at z: along the flank, then up behind the ear and over the brow. */
export function rim(b, z) {
  const low = b.mid - 2.1, [, oy, oz] = b.head.o, H = b.head.H, top = oy + 1.9*H
  return z > oz + 2.15*H ? Infinity : low + (top - low)*ease(z, oz - 1.2*H, oz + 2.15*H)
}
