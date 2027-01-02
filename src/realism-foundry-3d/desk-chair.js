import * as T from 'three'
import { batch, finish } from './loft-parts.js'
import { lattice, noise } from './finishes.ts'

const SHELL = { white: 0xf1f1ed, black: 0x1c1d1f, grey: 0x8b8e91 }, PAD = { lightGrey: 0xb9b7b6, darkGrey: 0x4b4d51, orange: 0xc9622f, lilac: 0xa898bd }
export const deskChairColours = Object.keys(SHELL), deskChairPads = ['none', ...Object.keys(PAD)]
const { PI, abs, cos, sin, sign, exp } = Math, mix = (a, b, t) => a + (b - a)*t, clamp = x => Math.min(1, Math.max(0, x))
const inside = (v, a, b) => Number.isFinite(v) && v >= a && v <= b

// The shell is one sheet, bent along its middle from the front of the seat up to the top of the back, in metres
// forward and up from the middle of the seat.
const spine = new T.CatmullRomCurve3([[.24, .003], [.21, .002], [.14, -.004], [.03, -.012], [-.08, -.004], [-.165, .03], [-.213, .1], [-.243, .2], [-.272, .32], [-.293, .41], [-.305, .45]].map(([z, y]) => new T.Vector3(0, y, z)), false, 'centripetal')
const WIDE = .255, THICK = .0055, LIP = .017, HOLE = { a: .135, along: .115, across: .135 }

/** The sheet at a, -1 at the front and 1 at the top, and x to the side. Out comes its place, and `up` into the seat. */
function sheet(a, x, out, up) {
  const t = clamp((a + 1)/2), p = spine.getPointAt(t), lean = mix(1.62, .42, t*t*(3 - 2*t))
  // The sides rise round the one who sits, most of all where the seat turns into the back.
  const lift = (.012 + .128*exp(-(((a - .02)/.62)**2)))*(x/WIDE)**2
  // They rise in a way that turns slower than the sheet bends, or it would fold there.
  up.set(0, sin(lean), cos(lean))
  return out.copy(p).setX(x*(1 - .07*(x/WIDE)**2)).addScaledVector(up, lift)
}
const power = (v, n) => sign(v)*abs(v)**(2/n)
const rimAt = (turn, out) => { const a = power(cos(turn), 2.25); return out.set(a, WIDE*power(sin(turn), 2.25)*(1 - .1*a - .05*a*a), 0) }
const holeAt = (turn, out) => out.set(HOLE.a + HOLE.along*power(cos(turn), 2.5), HOLE.across*power(sin(turn), 2.5), 0)

/** Closed rows of points, joined to each other in a ring when `around` is set, else closed by their own middles. */
function rings(rows, sides, around) {
  const position = rows.flat().flatMap(p => p.toArray()), index = [], n = rows.length
  for (let k = 0; k < (around ? n : n - 1); k++) for (let i = 0; i < sides; i++) {
    const a = k*sides + i, b = k*sides + (i + 1) % sides, c = (k + 1) % n*sides + i, d = (k + 1) % n*sides + (i + 1) % sides
    index.push(a, c, b, b, c, d)
  }
  const g = new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(position, 3)).setIndex(index)
  g.computeVertexNormals()
  return g
}

function shell(low) {
  const sides = low ? 28 : 96, across = low ? 7 : 22, lip = low ? 3 : 8, turns = Array.from({ length: sides }, (_, i) => -2*PI*i/sides)
  const inner = new T.Vector3(), rim = new T.Vector3(), up = new T.Vector3(), next = new T.Vector3(), other = new T.Vector3(), rows = []
  const spot = (turn, k, off) => {
    holeAt(turn, inner); rimAt(turn, rim)
    const p = sheet(mix(inner.x, rim.x, k), mix(inner.y, rim.y, k), new T.Vector3(), up)
    // The true normal of the bent sheet, from two small steps on it.
    const a = mix(inner.x, rim.x, k), x = mix(inner.y, rim.y, k), e = .004
    const [u, v] = [a > 0 ? [-e, 0] : [e, 0], x > 0 ? [0, -e] : [0, e]].map(([da, dx]) => sheet(a + da, x + dx, new T.Vector3(), other).sub(p))
    next.crossVectors(u, v).normalize()
    if (next.dot(up) < 0) next.negate()
    return { p: p.clone().addScaledVector(next, off), n: next.clone() }
  }
  const ease = k => 1 - (1 - k)**1.25
  for (let j = 0; j <= across; j++) rows.push(turns.map(turn => spot(turn, ease(j/across), 0).p))
  const ends = turns.map(turn => { const { p, n } = spot(turn, 1, 0), o = p.clone().sub(spot(turn, .96, 0).p); return { p, n, o: o.addScaledVector(n, -o.dot(n)).normalize() } })
  // The rim rolls out and down.
  for (let j = 1; j <= lip; j++) { const f = j/lip*2.5; rows.push(ends.map(({ p, n, o }) => p.clone().addScaledVector(o, LIP*sin(f)).addScaledVector(n, LIP*1.15*(cos(f) - 1)))) }
  for (let j = across; j >= 0; j--) rows.push(turns.map(turn => spot(turn, ease(j/across)*(j === across ? .985 : 1), -THICK).p))
  // A round edge in the hole.
  if (!low) rows.push(turns.map(turn => { const { p, n } = spot(turn, 0, 0); return p.clone().addScaledVector(p.clone().sub(spot(turn, .04, 0).p).normalize(), .002).addScaledVector(n, -THICK/2) }))
  return rings(rows, sides, true)
}

/** The seams of the pad, each [x at the back, x at the front, how far back it starts, how far forward it ends]. */
const SEAMS = [-1, 1].flatMap(s => [[s*.03, s*.055, .1, .74], [s*.085, s*.13, .22, .86]])
function felt(low) {
  const n = low ? 128 : 384, random = noise(3170), fine = lattice(64, noise(71)), data = new Uint8Array(4*n*n).fill(255)
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const v = y/n, u = x/n - .5
    let seam = 0
    for (const [back, front, from, to] of SEAMS) {
      const t = (v - from)/(to - from), at = mix(back, front, t**1.4)/.44
      if (t > 0 && t < 1) seam = Math.max(seam, exp(-(((u - at)*n/(low ? 1 : 2.1))**2))*Math.min(1, 8*t, 8*(1 - t)))
    }
    const wool = fine(x/n*5.1, y/n*5.1) - .5, i = y*n + x
    data.fill(Math.round(255*(.9 + .09*wool - .24*seam + .07*(random() - .5))), 4*i, 4*i + 3)
  }
  // Short dark hairs lie in the felt, every way.
  for (let k = 0; k < 1500; k++) {
    let x = random()*n, y = random()*n
    const way = random()*2*PI, dark = (low ? .35 : 1)*(.35 + .45*random())
    for (let s = 0, long = (.4 + random())*n/110; s < long; s++) {
      const i = 4*((Math.floor(y) + n) % n*n + (Math.floor(x) + n) % n)
      for (let c = 0; c < 3; c++) data[i + c] *= 1 - dark*.8
      x += cos(way); y += sin(way)
    }
  }
  return Object.assign(new T.DataTexture(data, n, n), { magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true, colorSpace: T.SRGBColorSpace })
}

/** A thin felt pad in the shape of the seat, lying on the shell. */
function pad(low) {
  const sides = low ? 24 : 72, up = new T.Vector3(), rows = [], uv = [], place = (turn, k) => {
    const c = cos(turn), s = sin(turn), a = -.475 + .455*power(c, 2.3)*k
    // Broad in front and narrower towards the back.
    return [a, (.205 - .042*(1 + (a + .475)/.455)/1)*power(s, 2.3)*k*1.02]
  }
  const thick = .018, steps = low ? [[0, 1], [.5, 1], [.9, .96], [1, .6], [1, 0]] : [[0, 1], [.2, 1], [.4, 1], [.6, 1], [.78, .995], [.9, .97], [.96, .88], [.99, .72], [1, .5], [.995, .2], [.98, 0]]
  for (const [k, h] of steps) {
    const row = []
    for (let i = sides - 1; i >= 0; i--) {
      const [a, x] = place(2*PI*i/sides, k)
      row.push(sheet(a, x, new T.Vector3(), up).addScaledVector(up, .0015 + thick*h))
      uv.push(.5 + x/.44, clamp(.5 - (a + .475)/.94))
    }
    rows.push(row)
  }
  const g = rings(rows, sides, false)
  return g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2))
}

/** A swivel chair: one bent shell with a hole low in the back, on a five-armed base with castors. Faces +Z. */
export function deskChair(options = {}) {
  const { seatHeight = .45, colour = 'white', base = 'match', cushion = 'lightGrey', detail = 'high' } = options
  if (!inside(seatHeight, .45, .56)) throw RangeError('Check seat height')
  if (!Object.hasOwn(SHELL, colour) || !(base === 'match' || Object.hasOwn(SHELL, base)) || !(cushion === 'none' || Object.hasOwn(PAD, cushion)) || !['low', 'high'].includes(detail)) throw RangeError('Check finish')
  const low = detail === 'low', root = new T.Group(); root.name = 'DeskChair'
  const foot = new T.Group(), seat = new T.Group(); foot.name = 'Base'; seat.name = 'Seat'; root.add(foot, seat)
  const plastic = finish('Shell', SHELL[colour], .5), metal = finish('Frame', SHELL[base === 'match' ? colour : base], .4), dark = finish('Piston', 0x17181a, .35, .4)
  const turned = (points, sides) => new T.LatheGeometry(points.map(p => new T.Vector2(...p)), sides ?? (low ? 12 : 32))
  const fixed = batch(foot, low), moving = batch(seat, low)
  fixed.add(metal, turned([[0, .068], [.034, .068], [.04, .074], [.041, .112], [.037, .126], [.028, .134], [.0255, .138], [.0255, .318], [.0235, .32], [.015, .32]]))
  fixed.add(dark, turned([[.0135, .31], [.0135, seatHeight - .035]]))
  for (let i = 0; i < 5; i++) {
    const way = PI/2 + i*2*PI/5, aim = g => g.rotateY(way), reach = .3
    // An arm is a little lower and narrower at its end.
    const arm = fixed.box(metal, .03, .036, reach - .025, 0, 0, 0, .005), p = arm.attributes.position
    for (let k = 0; k < p.count; k++) { const t = (p.getZ(k) + (reach - .025)/2)/(reach - .025); p.setXYZ(k, p.getX(k)*mix(1, .84, t), p.getY(k)*mix(1, .84, t) + mix(.1, .083, t), p.getZ(k) + (reach + .025)/2) }
    arm.computeVertexNormals(); aim(arm)
    // A castor: two wheels under one hood, turned a little differently each.
    const spin = [.5, -.9, 2.1, .2, -2.3][i], castor = g => aim(g.rotateY(spin).translate(0, 0, reach - .012))
    fixed.add(metal, aim(new T.CylinderGeometry(.006, .006, .03, 8).translate(0, .058, reach - .012)))
    for (const s of [-1, 1]) {
      const wheel = turned([[0, -.0095], [.021, -.0095], [.0245, -.006], [.0245, .006], [.021, .0095], [0, .0095]], low ? 12 : 28).rotateZ(PI/2)
      fixed.add(metal, castor(wheel.translate(s*.0125, .0245, -.012)))
    }
    const hood = new T.CylinderGeometry(.0275, .0275, .046, low ? 8 : 20, 1, false, -.35*PI, 1.05*PI).rotateZ(PI/2)
    fixed.add(metal, castor(hood.translate(0, .0255, -.012)))
  }
  moving.add(plastic, shell(low))
  moving.add(metal, turned([[0, -.045], [.022, -.045], [.03, -.04], [.085, -.03], [.09, -.024], [.09, -.0165], [0, -.0165]]))
  // The lever that sets the height.
  moving.rod(metal, .0035, [-.05, -.035, .0], [-.15, -.043, -.02]); moving.rod(metal, .0065, [-.148, -.043, -.0196], [-.215, -.05, -.033])
  if (cushion !== 'none') moving.add(finish('Felt', PAD[cushion], .96, 0, { map: felt(low) }), pad(low))
  // Batched parts with the same finish need the same attributes.
  moving.join(); fixed.join()
  seat.position.y = seatHeight
  const sits = seatHeight - .0115 + (cushion === 'none' ? 0 : .0195), seats = [{ seat: [0, sits, .01] }], footprint = { x0: -.335, x1: .335, z0: -.335, z1: .335 }
  root.userData = { seats, footprint }
  return { root, seat, seats, footprint }
}
