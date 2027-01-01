import { cone, ball, loft, leaf, place, placed, turned } from './implicit.js'
import { ease, torsoOf } from './four-legs-body.js'

// The anatomy of a cat, in centimetres, standing, front along +Z and ground at y = 0.
// Trunk rows are [z, top, bottom, half width]. Joints are [x, y, z] of the left side.
// Sizes are typical adults of each breed, with proportions described in RECIPES.md.
const shorthair = {
  withers: 25, coat: 'brown-tabby', build: .72, bone: .76, muscle: .72, foot: .74, claw: .5, upright: 1, keel: .78,
  trunk: [[-16.4, 22.6, 16.8, 3], [-13.6, 24.6, 14.6, 4.1], [-8, 25.1, 13.3, 4.6], [-2, 24.7, 12.6, 4.9], [4, 24.5, 12, 4.9], [9, 24.9, 12, 4.4], [12.2, 24.3, 13.3, 3.5], [14.4, 22.4, 15.6, 2.5]],
  neck: { base: [20, 12.6], joint: [27.2, 19], from: [3.5, 4.7], to: [3, 3.2] },
  fore: { scapula: [1.9, 23.8, 8.4], shoulder: [3, 16.8, 12.5], elbow: [3.6, 12.9, 8.6], wrist: [3.1, 4.2, 9.7], paw: [3.1, 1.52, 10.7] },
  hind: { hip: [3, 20.6, -11.4], stifle: [4.3, 13.8, -7], hock: [3.6, 6.8, -15.1], paw: [3.5, 1.52, -14.1] },
  head: { pitch: -.1, size: 1.12, width: 1, muzzle: 1, cheek: 1, eye: 1.05 },
  ear: { kind: 'pricked', length: .8, width: 1.08, apart: 1 },
  tail: { base: [23.2, -15.6], length: 28, r: [1.5, .95], up: [-.85, -1, -.95, -.55, -.1, .35], raised: [1.1, 1.45, 1.52, 1.5, 1.3, .8] }
}

/** The same animal with every length of one kind multiplied. `legs` lowers the body, `long` stretches the trunk. */
function shaped(b, { legs = 1, long = 1, wide = 1, deep = 1, ...more }) {
  const knee = b.fore.elbow[1]*(1 - legs), down = (y, t = 1) => y - knee*t, z = v => v*long
  const limb = ([x, y, at], t) => [x*(.5 + .5*wide), down(y, t), at*long]
  const middle = (top, bottom) => top - (top - bottom)*.45
  return { ...b, withers: down(b.withers),
    trunk: b.trunk.map(([at, top, bottom, w]) => { const m = middle(top, bottom); return [z(at), down(m + (top - m)*(.6 + .4*deep)), down(m + (bottom - m)*deep), w*wide] }),
    neck: { ...b.neck, base: [down(b.neck.base[0]), z(b.neck.base[1])], joint: [down(b.neck.joint[0]), z(b.neck.base[1]) + b.neck.joint[1] - b.neck.base[1]], from: b.neck.from.map(v => v*(.4 + .6*wide)) },
    fore: { scapula: limb(b.fore.scapula, 1), shoulder: limb(b.fore.shoulder, 1), elbow: limb(b.fore.elbow, 1), wrist: limb(b.fore.wrist, .25), paw: limb(b.fore.paw, 0) },
    hind: { hip: limb(b.hind.hip, 1), stifle: limb(b.hind.stifle, 1), hock: limb(b.hind.hock, .45), paw: limb(b.hind.paw, 0) },
    tail: { ...b.tail, base: [down(b.tail.base[0]), z(b.tail.base[1])] }, ...more,
    ...Object.fromEntries(['head', 'ear'].filter(k => more[k]).map(k => [k, { ...b[k], ...more[k] }])),
    ...more.tail && { tail: { ...b.tail, base: [down(b.tail.base[0]), z(b.tail.base[1])], ...more.tail } } }
}
/** The whole animal larger or smaller. */
function grown(b, k) {
  const n = v => v*k, all = v => v.map(n), each = o => Object.fromEntries(Object.entries(o).map(([name, v]) => [name, all(v)]))
  return { ...b, ...Object.fromEntries(['withers', 'build', 'bone', 'muscle', 'foot'].map(name => [name, b[name]*k])), trunk: b.trunk.map(all), neck: each(b.neck), fore: each(b.fore), hind: each(b.hind),
    head: { ...b.head, size: b.head.size*k }, tail: { ...b.tail, base: all(b.tail.base), length: b.tail.length*k, r: all(b.tail.r) } }
}

export const breeds = {
  shorthair,
  siamese: shaped(shorthair, { legs: 1.09, wide: .86, deep: .9, coat: 'sealpoint', bone: .68, muscle: .66, foot: .68,
    head: { size: 1.06, width: .9, muzzle: 1.14, cheek: .6, eye: .94, slant: .22 }, ear: { length: 1.08, width: 1.34, apart: 1.1, out: .16 }, tail: { length: 32, r: [1.2, .6] } }),
  british: shaped(shorthair, { legs: .92, wide: 1.16, deep: 1.1, coat: 'blue', bone: .9, muscle: .82, foot: .84,
    head: { size: 1.2, width: 1.09, muzzle: .86, cheek: 1.5, eye: 1.06 }, ear: { length: .62, width: .96, apart: 1.14 }, tail: { length: 25, r: [1.9, 1.3] } }),
  'maine-coon': shaped(grown(shorthair, 1.2), { long: 1.1, wide: 1.06, coat: 'brown-tabby-and-white', hair: 2.3, lie: .5, ruff: 1, bone: 1.02, foot: 1.02,
    head: { size: 1.3, width: .97, muzzle: 1.16, cheek: .9 }, ear: { length: 1, width: 1.16, tuft: 1 }, tail: { length: 38, r: [2, 1.9] } }),
  norwegian: shaped(grown(shorthair, 1.1), { wide: 1.05, coat: 'tuxedo', hair: 2.4, lie: .55, ruff: 1, bone: .94, foot: .92,
    head: { size: 1.22, width: .96, muzzle: 1.06, cheek: .9, slant: .16 }, ear: { length: .9, width: 1.12, tuft: .7 }, tail: { length: 33, r: [1.9, 1.8] } }),
  persian: shaped(shorthair, { legs: .78, long: .94, wide: 1.2, deep: 1.08, coat: 'cream', hair: 2.9, lie: .75, ruff: 1, bone: .9, foot: .84,
    head: { size: 1.2, width: 1.1, muzzle: .5, cheek: 1.5, eye: 1.12 }, ear: { length: .48, width: .86, apart: 1.2 }, tail: { length: 21, r: [1.9, 1.9] } }),
  sphynx: shaped(shorthair, { legs: 1.04, wide: .94, deep: 1, coat: 'bare', hair: 0, bone: .66, muscle: .72, foot: .7,
    head: { size: 1.08, width: .92, muzzle: .95, cheek: 1.15, eye: 1.04, slant: .18 }, ear: { length: 1.18, width: 1.5, apart: 1.1, out: .12 }, tail: { length: 29, r: [1, .42] } })
}

/** A kitten of about eight weeks: short legs, a round belly, a large head with large eyes and a short pointed tail. */
function kitten(b) {
  const small = grown(b, .5), legs = shaped(small, { legs: .74, wide: 1.16, deep: 1.1 }), h = b.head, hair = b.hair > 1 ? 1 + (b.hair - 1)*.5 : b.hair
  return { ...legs, ...hair !== undefined && { hair }, young: 1, bone: small.bone*1.12, foot: small.foot*1.14, head: { ...h, size: h.size*.69, width: h.width*1.04, muzzle: h.muzzle*.7, cheek: h.cheek*.8, eye: h.eye*1.12 },
    neck: { ...legs.neck, joint: [legs.neck.joint[0] + .6, legs.neck.joint[1] - .8], from: legs.neck.from.map(v => v*1.12), to: legs.neck.to.map(v => v*1.3) },
    ear: { ...b.ear, length: b.ear.length*.9, width: b.ear.width*.92, apart: b.ear.apart*1.12 }, tail: { ...legs.tail, length: small.tail.length*.8, r: [small.tail.r[0]*1.15, Math.max(.26, small.tail.r[1]*.6)], up: [.25, .7, .95, 1.05, 1.1, 1] } }
}
export const ages = { adult: 1, kitten: 1 }
const young = new Map()
/** The numbers of a breed at an age. */
export function bodyOf({ breed, age = 'adult' }) {
  if (age === 'adult') return breeds[breed]
  if (!young.has(breed)) young.set(breed, kitten(breeds[breed]))
  return young.get(breed)
}

/** Everything the skin is made of. Each part knows its joint, its hair direction and its region. */
export function partsOf(b, thicker = 1) {
  const { head: h, ear, neck } = b, { parts, add, claws, neck: collar } = torsoOf(b), [jy, jz] = neck.joint, T = b.build
  // Head, in its own frame: origin at the skull joint, z toward the nose, in centimetres of an ordinary cat times `size`.
  const o = [0, jy, jz], pitch = h.pitch, H = h.size, W = h.width*H, M = h.muzzle, soft = H/T
  // The muzzle shortens from the eyes to the nose, and from the crown to the chin nothing moves.
  const front = 6.3, zc = z => (z <= front ? z : front + (z - front)*M)*H, y = v => v*H
  // What hangs at the front of the face keeps its shape and comes with the tip of the nose.
  const tip = z => zc(8.86) + (z - 8.86)*H, chin = z => (3 + (z - 3)*(tip(7.8)/H - 3)/5.05)*H
  // The shared face, teeth and markings count in the places of a dog's head: the stop at 9.8, the nose tip at 18.2.
  const zz = z => zc(z <= 9.8 ? z*front/9.8 : front + (z - 9.8)*.345)
  const on = (d, k, cell, more) => add(place(o, pitch, d), k*soft, cell*soft**.8, { bone: 'Head', ...more })
  const rows = (list, at = zc) => list.map(([z, t, u, w]) => [at(z), y(t), y(u), w*W])
  on(loft(rows([[-1.5, 1.5, -1.3, 1.9], [.4, 2.75, -2, 3], [2.5, 3.4, -2.3, 3.5], [4.5, 3.25, -2.25, 3.45], [6, 2.4, -2.05, 2.9], [7, 1.35, -1.8, 2]]), { power: 2.1, soft: 1.3*H }), 1, .32, { region: 'head' })
  // Cheekbones, and the bridge that runs down between the eyes.
  on(ball([2.35*W, y(-.55), zc(4.2)], [1.25*W*(.7 + .3*h.cheek), 1.55*H, 1.9*H]), 1.2, .32, { region: 'head' })
  on(cone([0, y(1.5), zc(6)], [0, y(.42), tip(8.12)], 1*W, .62*W), .9, .26, { region: 'head' })
  // Whisker pads on both sides of the lip, and the chin below them.
  on(ball([.78*W, y(-.97), tip(7.75)], [1.04*W, .88*H, 1.14*H]), .55, .22, { region: 'muzzle' })
  on(ball([0, y(-.75), tip(7)], [1.55*W, 1.15*H, 1.4*H]), .8, .26, { region: 'muzzle' })
  on(ball([.72*W, y(-1.32), tip(6.9)], [.85*W, .66*H, 1.3*H]), .5, .24, { region: 'muzzle' })
  const R = .98*H*h.eye, eye = [1.78*W, y(.72), zc(5.7)], yaw = .3
  on(ball([eye[0]*.97, eye[1] + .95*R, eye[2] - .35*H], [1.15*H, .42*H, .75*H]), .6, .26, { region: 'head' })
  on(ball(eye, [R + .2*H, R + .14*H, R + .1*H]), .5, .18, { region: 'head' })
  // The opening of the mouth, and the lower jaw as it hangs open.
  on(loft(rows([[5.9, -1.5, -3.4, .4], [6.6, -1.4, -3.4, .78], [7.4, -1.36, -3.4, .84], [8.15, -1.45, -3.4, .7]], tip), { power: 3, soft: .25*H }), .2, .17, { region: 'gum', cut: true })
  const hinge = [0, y(-1), zc(3)], open = -.34, hz = hinge[2], jawAt = placed(o, pitch, hinge)
  add(place(jawAt, pitch + open, loft(rows([[3.9, .3, -1.3, 1.5], [5.2, .15, -1.38, 1.2], [6.6, -.18, -1.4, .9], [7.5, -.3, -1.33, .74], [8.05, -.42, -1.1, .52]], chin).map(([z, t, u, w]) => [z - hz, t + .5*(1 - Math.min(1, M))*H, u + .5*(1 - Math.min(1, M))*H, w]), { power: 2.3, soft: .5*H })), .55*soft, .19*soft**.8, { region: 'jaw', bone: 'Jaw' })
  // Eye sockets, open to the front.
  on(turned(eye, yaw, ball([0, 0, R*.8], [R*.95, R*.86, R])), .14, .1, { region: 'head', cut: true })
  // Nose: a small shield with the split of the lip below it.
  on(loft(rows([[8.1, .42, -.3, .5], [8.5, .4, -.34, .58], [8.86, .26, -.26, .44]], tip), { power: 2.2, soft: .28*H }), .16, .085, { region: 'nose', shield: true })
  on(cone([.27*W, y(-.02), tip(8.92)], [.52*W, y(-.08), tip(8.6)], .085*H, .03*H), .05, .07, { region: 'nose', cut: true, hole: true })
  on(cone([0, y(-.28), tip(8.95)], [0, y(-1.5), tip(8.75)], .05*H, .04*H), .1, .12, { region: 'nose', cut: true })
  // Ears: wide open at the root, with a point.
  const E = ear.length*H, F = ear.width*H, A = ear.apart*W, L = ear.out ?? 0, u = [-1, .1 + L, .62]
  const row = (x, up, z, half, thick, cup) => ({ at: [x*A + up*E*(.16 + L), y(2.35) + up*E, zc(z)], across: u, half: half*F, thick, cup })
  on(leaf([row(1.95, -.5, 3.1, 1.55, 1.9, .5), row(1.95, .9, 3, 1.62, 1.15, .9), row(1.95, 2.3, 2.85, 1.26, 1, 1), row(1.95, 3.5, 2.75, .76, .95, .9), row(1.95, 4.5, 2.7, .16, .9, .5)], .19*thicker*H, .5), .5, thicker > 1 ? .095 : .105, { region: 'ear', bone: (x, py, z) => {
    const v = py - o[1], w = z - o[2], up = (Math.cos(pitch)*v - Math.sin(pitch)*w - y(2.35))/E, a = ease(up, .1, 1.1), e = ease(up, 1.6, 3.2)
    return [['Head', 1 - a], ['Ear', a*(1 - e)], ['EarTip', a*e]]
  } })
  const earAt = up => placed(o, pitch, [1.95*A + up*E*(.16 + L), y(2.35) + up*E, zc(2.9)])
  return { parts, frame: { o, pitch, eye, R, yaw, jaw: jawAt, open, eyeAt: placed(o, pitch, eye), ear: earAt(.3), earTip: earAt(2.3), lids: [.77, .39], claws, zz, jawLocal: hinge, whisker: tip(7.9), mouth: { upper: y(-1.32), lower: y(-1.6), zz: z => tip(z*.465) }, on: p => placed(o, pitch, p),
    size: { S: .62*H, W: .62*W, N: .5*W, D: .9*H, E }, neck: collar } }
}
