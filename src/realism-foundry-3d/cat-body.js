import { cone, ball, loft, shell as shellOf, place, placed } from './implicit.js'
import { ease, torsoOf } from './four-legs-body.js'

// The anatomy of a cat, in centimetres, standing, front along +Z and ground at y = 0.
// Trunk rows are [z, top, bottom, half width]. Joints are [x, y, z] of the left side.
// Sizes are typical adults of each breed, with proportions described in RECIPES.md.
const shorthair = {
  withers: 25, coat: 'brown-tabby', build: .72, bone: .84, muscle: .76, foot: .8, claw: .5, upright: 1, keel: .78,
  trunk: [[-16.6, 21.8, 16.4, 3], [-13.8, 24.4, 14.2, 4.2], [-9, 25.5, 12.6, 4.8], [-4, 25.1, 11.6, 5.1], [1, 24.5, 11.8, 5], [5.5, 24.4, 11.5, 4.9], [9.5, 25, 11.6, 4.5], [12.4, 24.4, 13, 3.7], [14.4, 22.4, 15.4, 2.6]],
  neck: { base: [20, 12.6], joint: [27.6, 17.8], from: [3.9, 5], to: [3.4, 3.6] },
  fore: { scapula: [2.1, 24.3, 8.2], shoulder: [3, 16.8, 12.5], elbow: [3.6, 12.7, 8.4], wrist: [3.1, 4.2, 9.9], paw: [3.1, 1.6, 10.9] },
  hind: { hip: [3, 20.6, -11.4], stifle: [4.3, 13.6, -6.6], hock: [3.6, 6.6, -14.8], paw: [3.5, 1.6, -13.4] },
  head: { pitch: -.1, size: 1.16, width: 1.05, muzzle: .9, cheek: 1, eye: 1.03 },
  ear: { kind: 'pricked', length: .8, width: 1.06, apart: 1 },
  tail: { base: [22.6, -15.8], length: 28, r: [1.6, 1], up: [-.85, -1, -.95, -.55, -.1, .35], raised: [1.1, 1.45, 1.52, 1.5, 1.3, .8] }
}

/** The same animal with every length of one kind multiplied. `legs` lowers the body, `long` stretches the trunk. */
function shaped(b, { legs = 1, long = 1, wide = 1, deep = 1, ...more }) {
  // No shoulder blade shows through a long coat.
  const deepSet = more.hair > 1.5 ? 1.1*b.build/.72 : 0, knee = b.fore.elbow[1]*(1 - legs), down = (y, t = 1) => y - knee*t, z = v => v*long
  const limb = ([x, y, at], t) => [x*(.5 + .5*wide), down(y, t), at*long]
  const middle = (top, bottom) => top - (top - bottom)*.45
  return { ...b, withers: down(b.withers),
    trunk: b.trunk.map(([at, top, bottom, w]) => { const m = middle(top, bottom); return [z(at), down(m + (top - m)*(.6 + .4*deep)), down(m + (bottom - m)*deep), w*wide] }),
    neck: { ...b.neck, base: [down(b.neck.base[0]), z(b.neck.base[1])], joint: [down(b.neck.joint[0]), z(b.neck.base[1]) + b.neck.joint[1] - b.neck.base[1]], from: b.neck.from.map(v => v*(.4 + .6*wide)) },
    fore: { scapula: limb(b.fore.scapula.map((v, i) => v - (i === 1 ? deepSet : 0)), 1), shoulder: limb(b.fore.shoulder, 1), elbow: limb(b.fore.elbow, 1), wrist: limb(b.fore.wrist, .25), paw: limb(b.fore.paw, 0) },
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
  siamese: shaped(shorthair, { legs: 1.1, wide: .84, deep: .88, coat: 'sealpoint', bone: .72, muscle: .68, foot: .7,
    head: { size: 1.08, width: .88, muzzle: 1.2, cheek: .35, eye: .95, tilt: .34, open: [.58, .46], brow: .6, dome: -.25 }, ear: { length: 1.08, width: 1.34, apart: 1.14, out: .3 }, tail: { length: 33, r: [1.2, .6] } }),
  british: shaped(shorthair, { legs: .9, wide: 1.2, deep: 1.1, coat: 'blue', hair: 1.15, plush: .62, lie: .9, bone: 1.02, muscle: .88, foot: .94,
    head: { size: 1.25, width: 1.13, muzzle: .78, cheek: 1.75, eye: 1.02, open: [.74, .6], tilt: .1, dome: .35 }, ear: { length: .6, width: .92, apart: 1.16, out: .22 }, tail: { length: 24, r: [2, 1.5] } }),
  'maine-coon': shaped(grown(shorthair, 1.2), { long: 1.13, wide: 1.08, coat: 'brown-tabby-and-white', hair: 2.6, loose: 1.3, lie: .5, ruff: 1, bone: 1.12, foot: 1.14,
    head: { size: 1.38, width: .99, muzzle: 1.2, cheek: .75, pads: 1.13, eye: .96, tilt: .24 }, ear: { length: 1, width: 1.1, tuft: 1, apart: .97, out: .06 }, tail: { length: 40, r: [2, 1.9] } }),
  norwegian: shaped(grown(shorthair, 1.1), { wide: 1.05, coat: 'tuxedo', hair: 2.5, loose: 1.3, lie: .55, ruff: 1, bone: 1, foot: 1,
    head: { size: 1.28, width: .96, muzzle: 1.1, cheek: .55, eye: 1, tilt: .32, open: [.64, .48] }, ear: { length: .88, width: 1.16, tuft: .7, apart: 1.06, out: .24 }, tail: { length: 35, r: [1.9, 1.8] } }),
  persian: shaped(shorthair, { legs: .74, long: .92, wide: 1.22, deep: 1.1, coat: 'cream', hair: 2.9, loose: 1.3, lie: .6, ruff: 1, bone: .98, foot: .92,
    head: { size: 1.26, width: 1.12, muzzle: .34, cheek: 1.7, eye: 1.12, open: [.78, .64], tilt: .04, dome: .7, brow: .7 }, ear: { length: .46, width: .84, apart: 1.24, out: .34 }, tail: { length: 20, r: [1.9, 1.9] } }),
  sphynx: shaped(shorthair, { legs: 1.04, wide: .96, deep: 1, coat: 'bare', hair: 0, bone: .7, muscle: .76, foot: .74,
    head: { size: 1.08, width: .92, muzzle: .96, cheek: .8, eye: 1.06, tilt: .3, open: [.68, .54], brow: .8 }, ear: { length: 1.16, width: 1.5, apart: 1.1, out: .26 }, tail: { length: 29, r: [1, .42] } })
}

/** A kitten of about eight weeks: short legs, a round belly, a large head with large eyes and a short pointed tail. */
function kitten(b) {
  const small = grown(b, .5), legs = shaped(small, { legs: .74, wide: 1.16, deep: 1.1 }), h = b.head, hair = b.hair > 1 ? 1 + (b.hair - 1)*.5 : b.hair
  return { ...legs, ...hair !== undefined && { hair }, young: 1, bone: small.bone*1.12, foot: small.foot*1.14, head: { ...h, size: h.size*.72, width: 1 + (h.width - 1)*.6, muzzle: Math.min(.3 + h.muzzle*.4, h.muzzle), cheek: .6 + .25*h.cheek, eye: 1.16, dome: .8, brow: .35, low: .22, tilt: (h.tilt ?? .17)*.5, open: [.8, .64] },
    neck: { ...legs.neck, joint: [legs.neck.joint[0] + .6, legs.neck.joint[1] - .8], from: legs.neck.from.map(v => v*1.12), to: legs.neck.to.map(v => v*1.3) },
    ear: { ...b.ear, length: b.ear.length*.86, width: b.ear.width*.9, apart: b.ear.apart*1.1, out: (b.ear.out ?? .1) + .12 }, tail: { ...legs.tail, length: small.tail.length*.8, r: [small.tail.r[0]*1.15, Math.max(.26, small.tail.r[1]*.6)], up: [.25, .7, .95, 1.05, 1.1, 1] } }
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
  const { head: h, ear, neck } = b, { parts, add, claws, neck: collar } = torsoOf(b.young && thicker > 1 ? { ...b, tail: { ...b.tail, r: b.tail.r.map(v => Math.max(v, .9*b.bone)) } } : b), [jy, jz] = neck.joint, T = b.build
  // Head, in its own frame: origin at the skull joint, z toward the nose, in centimetres of an ordinary cat times `size`.
  const o = [0, jy, jz], pitch = h.pitch, H = h.size, W = h.width*H, M = h.muzzle, soft = H/T, puff = h.cheek, fine = thicker > 1 ? 1.15 : 1
  // The muzzle shortens from the eyes to the nose, and from the crown to the chin nothing moves.
  const front = 6.3, zc = z => (z <= front ? z : front + (z - front)*M)*H, y = v => v*H
  // What hangs at the front of the face keeps its shape and comes with the tip of the nose.
  const tip = z => zc(8.86) + (z - 8.86)*H, chin = z => (3 + (z - 3)*(tip(7.8)/H - 3)/5.05)*H
  // The shared face, teeth and markings count in the places of a dog's head: the stop at 9.8, the nose tip at 18.2.
  const zz = z => zc(z <= 9.8 ? z*front/9.8 : front + (z - 9.8)*.345)
  const on = (d, k, cell, more) => add(place(o, pitch, d), k*soft, cell*soft**.8/(b.loose ?? 1), { bone: 'Head', ...more })
  const rows = (list, at = zc) => list.map(([z, t, u, w]) => [at(z), y(t), y(u), w*W])
  // A domed skull that is widest low across the cheeks, with a flat face in front.
  const dome = h.dome ?? 0
  on(loft(rows([[-1.6, 1.5, -1.5, 2], [.4, 2.8, -2.2, 3.1], [2.5, 3.45 + .5*dome, -2.4, 3.55], [4.5, 3.4 + .6*dome, -2.3, 3.5], [5.9, 2.75 + .5*dome, -2.1, 3.1], [7, 1.5, -1.8, 2.1]]), { power: 2.2, egg: -.06, soft: 1.5*H }), 1, .26, { region: 'head' })
  on(ball([2.25*W, y(-.85), zc(3.7)], [1.5*W*(.55 + .45*puff), 1.6*H*(.8 + .2*puff), 2.1*H]), 1.5, .34, { region: 'head' })
  on(ball([2*W, y(-.45), zc(5.1)], [1.1*W, .9*H, 1.1*H]), 1.2, .32, { region: 'head' })
  // The bridge runs down between the eyes to the nose.
  on(cone([0, y(1.9), zc(5.7)], [0, y(.32), tip(8.05)], 1.05*W, .66*W), 1, .26, { region: 'head' })
  // Full whisker pads on both sides of the lip.
  const pad = (.9 + .1*puff)*(h.pads ?? 1)
  on(ball([.84*W, y(-.86), tip(7.72)], [1.06*W*pad, .86*H*pad, 1.12*H]), .42, .2, { region: 'muzzle' })
  on(ball([.8*W, y(-1.22), tip(7)], [.85*W, .62*H, 1.3*H]), .5, .24, { region: 'muzzle' })
  on(ball([0, y(-.6), tip(7)], [1.6*W, 1.15*H, 1.45*H]), .8, .26, { region: 'muzzle' })
  const R = .98*H*h.eye, eye = [1.84*W, y(.62 - (h.low ?? 0)), zc(5.72)], yaw = .3, open = h.open ?? [.68, .5], tilt = h.tilt ?? .17
  // The skin closes round the eye like a lid, in the shape of an almond with a tear corner towards the nose.
  const along = .93*R, slit = (x, v) => {
    const u = x*Math.cos(tilt) + v*Math.sin(tilt), s = u/along, w = v*Math.cos(tilt) - x*Math.sin(tilt) + .1*R*ease(-s, .55, 1.05), h = Math.sin(w > 0 ? open[0] : open[1])*R*(w > 0 ? 1 - .14*s : 1 + .08*s) + .04*R, t = Math.abs(w)/h, q = Math.cbrt(t)
    return (q*t + s*s - 1)/Math.hypot(1.333*q/h, 2*s/along, .3/R)
  }
  const look = (x, y, z) => { const c = Math.cos(yaw), n = Math.sin(yaw), u = x - eye[0], w = z - eye[2]; return [c*u - n*w, y - eye[1], n*u + c*w] }
  const socket = place(o, pitch, (x, y, z) => { const [u, v, w] = look(x, y, z); return w < 0 ? R : slit(u, v) })
  // A soft brow, and the lids over the ball of the eye.
  on(ball([eye[0]*.95, eye[1] + .98*R, eye[2] - .45*H], [1.2*H, .4*H*(h.brow ?? 1), .75*H]), .7, .26, { region: 'head' })
  on(ball(eye, [R + .17*H*thicker**1.5, R + .15*H*thicker**1.5, R + .12*H*thicker**1.5]), .5, .15*fine, { region: 'head' })
  on((x, y, z) => { const [u, v, w] = look(x, y, z); return Math.max(slit(u, v) - .02*R*thicker, .2*R - w) }, .08, .085*fine, { region: 'head', cut: true })
  // The opening of the mouth, and the lower jaw as it hangs open.
  on(loft(rows([[5.9, -1.5, -3.4, .4], [6.6, -1.4, -3.4, .78], [7.4, -1.36, -3.4, .84], [8.15, -1.45, -3.4, .7]], tip), { power: 3, soft: .25*H }), .2, .17, { region: 'gum', cut: true })
  const hinge = [0, y(-1), zc(3)], gape = -.34, hz = hinge[2], jawAt = placed(o, pitch, hinge), shy = .5*(1 - Math.min(1, M))*H
  add(place(jawAt, pitch + gape, loft(rows([[3.9, .3, -1.35, 1.6], [5.2, .15, -1.45, 1.35], [6.6, -.18, -1.56, 1.1], [7.6, -.3, -1.6, .95], [8.35, -.4, -1.3, .66]], chin).map(([z, t, u, w]) => [z - hz, t + shy, u + shy, w]), { power: 2.2, soft: .7*H })), .55*soft, .19*soft**.8, { region: 'jaw', bone: 'Jaw' })
  // Nose: a small shield, wide at the top, with the split of the lip below it.
  on(loft(rows([[8.05, .44, -.3, .56], [8.5, .42, -.34, .64], [8.9, .28, -.26, .5]], tip), { power: 2.2, egg: .3, soft: .3*H }), .16, .085, { region: 'nose', shield: true })
  on(cone([.3*W, y(-.0), tip(8.95)], [.6*W, y(-.1), tip(8.6)], .085*H, .03*H), .05, .07, { region: 'nose', cut: true, hole: true })
  on(cone([0, y(-.28), tip(9)], [0, y(-1.5), tip(8.78)], .05*H, .05*H), .16, .12, { region: 'nose', cut: true })
  // Ears: a cone that is open in front, wide at the root and with a soft point.
  const E = ear.length*H, F = ear.width*H, A = ear.apart*W, L = ear.out ?? .1, u = [-1, .1 + L, .8], root = 2.05, lean = .1 + L
  const row = (x, up, z, half, thick, cup) => ({ at: [x*A + up*E*lean, y(root) + up*E, zc(z)], across: u, half: half*F, thick, cup })
  const shell = shellOf([row(2.05, -.7, 3, 1.5, 2, .7), row(2.08, .9, 2.9, 1.62, 1.25, 1), row(2.05, 2.3, 2.75, 1.3, 1.05, 1.05), row(2, 3.6, 2.65, .78, 1, .9), row(1.94, 4.6, 2.6, .2, 1, .5)], .2*thicker*H, .62)
  on(shell, .5, thicker > 1 ? .095 : .085, { region: 'ear', bone: (x, py, z) => {
    const v = py - o[1], w = z - o[2], up = (Math.cos(pitch)*v - Math.sin(pitch)*w - y(root))/E, a = ease(up, .1, 1.1), e = ease(up, 1.6, 3.2)
    return [['Head', 1 - a], ['Ear', a*(1 - e)], ['EarTip', a*e]]
  } })
  // Loose skin hangs from the belly to the knee.
  const [kx, ky, kz] = b.hind.stifle, belly = b.trunk[3]
  add(cone([kx*.72, ky + 2.2*T, kz - .4*T], [belly[3]*.42, belly[2] + 1.5*T, belly[0] + 3.4*T], 1.5*T, 1.3*T), 4.2, .85, { region: 'trunk', bone: (x, py, z) => { const t = ease(z, kz - T, belly[0] + 2*T); return [['Hips', .6*(1 - t)], ['Thigh', .4*(1 - t)], ['Loin', t]] } })
  const earAt = up => placed(o, pitch, [2.05*A + up*E*lean, y(root) + up*E, zc(2.8)]), total = open[0] + open[1] + .14
  return { parts, frame: { o, pitch, eye, R, yaw, jaw: jawAt, open: gape, shut: gape*(b.young ? 1.8 : 1.3), eyeAt: placed(o, pitch, eye), ear: earAt(.3), earTip: earAt(2.3), lids: [.67*total, .33*total], claws, zz, jawLocal: hinge, whisker: tip(7.9), mouth: { upper: y(-1.32), lower: y(-1.6), zz: z => tip(z*.465) }, on: p => placed(o, pitch, p),
    eyes: { open, tilt }, socket, shell: place(o, pitch, (x, y, z) => shell.where(x, y, z)), size: { S: .62*H, W: .62*W, N: .5*W, D: .9*H, E }, neck: collar } }
}
