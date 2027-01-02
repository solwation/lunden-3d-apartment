import { bump, clamp, ease, noise } from './fur.js'

// Colours of the cats' coats. Stripes and points are worked out at every vertex and hair, so no coat needs a picture.
const dark = { nose: 0x2a2120, eye: 0x9c9a3c, claw: 0xb9aa9c, rim: 0x1d1615, pinna: 0xb58a7e }
const pink = { nose: 0xa87c74, eye: 0xa9a648, claw: 0xd9cabf, rim: 0x8a5a52, pinna: 0xc99c8f }
const brick = { nose: 0x805449, eye: 0x9d9042, claw: 0xb9aa9c, rim: 0x2c201c, pinna: 0xbd9081 }
const brown = [['under', 0xb59b77, .8], ['stripes', 0x2a211b, .86], ['cheeks', 0xcdbb9c, .7], ['lips', 0xe6dccb, .9]]
const white = ['belly', 'chest', 'socks', 'muzzle', 'blaze'].map(name => [name, 0xf1ede5])
/** Each coat is a ground colour with layers on top. `eye` is the eye colour that usually goes with it. */
export const coats = {
  'brown-tabby': { ...brick, base: 0x7f6950, layers: brown },
  'brown-tabby-and-white': { ...brick, base: 0x7f6950, layers: [...brown, ...white] },
  'silver-tabby': { ...brick, eye: 0x7f9a52, base: 0xa3a19c, layers: [['under', 0xcfccc5, .8], ['stripes', 0x1f1e1f, .92], ['cheeks', 0xdedbd4, .7], ['lips', 0xeeebe4, .9]] },
  'red-tabby': { ...pink, eye: 0xb98a2c, base: 0xb98353, layers: [['under', 0xdcae78, .8], ['stripes', 0x8d5029, .8], ['cheeks', 0xe6c79c, .7], ['lips', 0xf1e2cb, .9]] },
  'red-tabby-and-white': { ...pink, eye: 0xb98a2c, base: 0xb98353, layers: [['under', 0xdcae78, .8], ['stripes', 0x8d5029, .8], ...white] },
  black: { ...dark, eye: 0xc0982a, base: 0x141213, layers: [['belly', 0x1c1818, .6]] },
  tuxedo: { ...pink, rim: 0x2a1f1d, eye: 0x94a33c, base: 0x151314, layers: white },
  grey: { ...dark, nose: 0x4b474b, eye: 0x9aa348, base: 0x70757b, layers: [['belly', 0x868a8e, .6], ['stripes', 0x5d6268, .25]] },
  'grey-and-white': { ...pink, eye: 0xa7a041, base: 0x70757b, layers: [['stripes', 0x5d6268, .3], ...white] },
  blue: { ...dark, nose: 0x4b4b55, eye: 0xc47722, base: 0x74777d, layers: [['belly', 0x83868b, .5]] },
  white: { ...pink, eye: 0x6f9fc6, base: 0xefebe3, layers: [] },
  cream: { ...pink, eye: 0xbf7c27, base: 0xe2cba4, layers: [['back', 0xd3b385, .6], ['belly', 0xf1e6cf], ['chest', 0xefe2c8, .8], ['lips', 0xf3ead8]] },
  calico: { ...pink, eye: 0xb0902f, base: 0x1a1615, layers: [['patches', 0x9f6740], ...white, ['saddle', 0xf1ede5]] },
  tortoiseshell: { ...dark, eye: 0xb0902f, base: 0x1b1614, layers: [['mottled', 0x96603a, .85]] },
  sealpoint: { ...dark, eye: 0x3f7fc2, base: 0xe3d3b8, layers: [['back', 0xc4ab88, .75], ['belly', 0xeee3cf], ['points', 0x3a2920]] },
  bluepoint: { ...dark, nose: 0x565560, eye: 0x4a86c4, base: 0xe4e0d8, layers: [['back', 0xc5c4c2, .7], ['points', 0x646972]] },
  bare: { ...pink, nose: 0xc07e77, eye: 0x6b9a9a, rim: 0xa8716a, pinna: 0xd39a90, base: 0xc7a596, layers: [['back', 0xa98b80, .7], ['ears', 0xc89a8e, .8], ['socks', 0xcfa194, .6], ['muzzle', 0xd2a89b, .6]] }
}
export const eyeColours = { usual: 1, green: 0x7f9a3e, yellow: 0xc0a32e, amber: 0xc47722, copper: 0x9c5420, blue: 0x3f7fc2, hazel: 0x94803a }

const edge = (v, soft) => ease(v, -soft, soft)
/** One dark band for every step of t, `share` of it wide. */
const band = (t, share, soft = .16) => edge(Math.cos(2*Math.PI*t) - Math.cos(Math.PI*share), soft*2)
const body = p => p.trunk + p.arm + p.thigh - p.arm*p.trunk - p.thigh*p.trunk
/** A mackerel tabby: a dark line along the back, ribs down the sides, rings on legs and tail, an M on the brow.
 * Long hair draws the lines out, so there they are broader and fewer. */
function stripes(p) {
  const [x, y, z] = p.at, wave = .2*noise(x/5, y/5, z/5) + .06*p.n, side = Math.abs(x), far = p.long > 1.5 ? 1.4 : 1, more = p.long > 1.5 ? .16 : 0
  const flank = clamp(body(p)), h = p.height
  const spine = Math.max(flank, p.neck)*ease(h, .88, .99)*(1 - ease(side + .25*p.n, .55, 1.1))
  const gaps = .5 + .5*ease(noise(x/3 + 7, y/3, z/2.2), -.4, -.15)
  const ribs = flank*band((z + .16*(y - 20))/2.7/far + wave/far, .44 + more - .14*ease(1 - h, .2, .9), .1)*ease(h + .05*p.n, .16, .4)*gaps
  const rings = p.leg*band(y/2.4/far + .6*wave, .4 + more, .1)*ease(p.knee, .12, .35)*(1 - .8*p.inside)*gaps
  const tail = p.tail*Math.max(band(p.tailAt*6.5/far + .3*wave, .45 + .5*more, .1), ease(p.tailAt, .86, .93), .75*ease(p.up, .2, .8))
  const collar = p.neck*(1 - p.trunk*.6)*band((p.hz + .4*p.hy)/2.5/far + wave/far, .38 + more, .1)*ease(p.hy, -4, -1)*ease(side + .4*p.n, 1.2, 2.2)
  const X = side/p.face, Y = p.hy/p.face, Z = p.hz/p.face, line = (d, r) => 1 - ease(Math.abs(d), .55*r, 1.25*r), n = .07*p.n
  // The M stands on the brow: a leg above each eye and a V down between them. From its tops, lines run back between the ears.
  const back = ease(6.2 - Z, .3, 1.6), legs = line(X - 1.5 + n, .25)*ease(Y, 1.5, 1.8), vee = line((Y - 1.8 - .78*X)*.8 + n, .24)*(1 - ease(X, 1.45, 1.6))
  const crown = back*Math.max(line(X - .5 + n, .24), line(X - 1.45 + n, .26), .8*line(X - 2.3 + n, .2))
  const brow = p.head*ease(Y, 1.3, 1.6)*Math.max(legs, vee, crown)*(1 - ease(X, 2.5, 3))*ease(Z, .2, 1.4)
  // Two lines from the corner of the eye across the cheek.
  const cheek = p.head*ease(X, 2.3, 2.75)*(1 - ease(Z, 5.2, 5.9))*Math.max(line(Y - .45 - .1*(5.4 - Z) + n, .2), line(Y + .85 - .05*(5.4 - Z) + n, .2), .8*line(Y + 1.9 + n, .2)*ease(4 - Z, 0, 1))
  return Math.max(spine, ribs, rings, tail, collar, brow, cheek, .55*p.ear)
}
const points = p => Math.max(p.ear, p.tail*ease(p.tailAt + .05*p.n, -.05, .18), p.leg*(1 - ease(p.knee + .08*p.n, .25, 1.05)), p.head*(1 - ease(Math.hypot(p.at[0]/p.face/2.5, (p.hy/p.face + .1)/2.5, (p.hz/p.face - 7.6)/3.3) + .06*p.n, .72, 1.08)))
/** How much of each layer lies at a place. `at` is in centimetres of an ordinary cat. */
export const masks = {
  stripes, points,
  under: p => Math.max(p.trunk*(1 - ease(p.height + .08*p.n, .1, .45)), p.inside*p.leg, p.throat, .6*p.inner),
  back: p => Math.max(p.trunk*ease(p.height + .08*p.n, .55, .95), .6*p.thigh, .8*p.tail),
  cheeks: p => p.head*ease(p.hz/p.face, 3.2, 5.6)*(1 - ease(p.hy/p.face + .1*p.n, .2, .9)),
  // Lips and chin, and a pale ring around the eyes.
  lips: p => Math.max(p.head*ease(p.hz/p.face, 6.6, 7.3)*(1 - ease(p.hy/p.face + .1*p.n, -.75, -.25)), .4*p.head*p.socket*(1 - ease(p.hz/p.face, 6.9, 7.4))),
  ears: p => p.ear,
  belly: p => p.trunk*(1 - ease(p.height + .1*p.n, .14, .3)) + p.inner*.9,
  chest: p => (p.trunk + p.neck + .6*p.arm)*ease(p.front + .09*p.n, .66, .86)*(1 - ease(Math.abs(p.at[0]) + .6*p.n, 2.6, 3.6)),
  socks: p => p.leg*(1 - ease(p.knee + .14*p.n, .3, .55)),
  muzzle: p => p.head*ease(p.hz/p.face + .25*p.n - .5*Math.max(0, p.hy/p.face), 5.1, 6)*(1 - ease(p.hy/p.face + .12*p.n, -.35, .35)),
  blaze: p => p.head*(1 - ease(Math.abs(p.at[0])/p.face + .15*p.n, .42 + .4*ease(-p.hy, -2.6*p.face, .4*p.face), .88 + .4*ease(-p.hy, -2.6*p.face, .4*p.face)))*ease(p.hz/p.face, 3.6, 5.2),
  patches: p => edge(noise(p.at[0]/6 + 3.3, p.at[1]/7 + 1.1, p.at[2]/7 + .4) + .25*p.n + .05, .1),
  mottled: p => edge(noise(p.at[0]/2.6 + 3, p.at[1]/2.6, p.at[2]/3.2) + .5*p.n - .05, .16),
  saddle: p => body(p)*edge(noise(p.at[0]/7 + 9, p.at[1]/7 + 4, p.at[2]/6) + .2*p.n - .12, .08)
}
