import { birds, jointNames, parentOf, restOf } from './duck-body.js'

// How a duck holds itself, in plain numbers: a pose gives every bone its turn, place and size. Nothing here needs Three.js.
const clamp = (x, a = 0, b = 1) => x < a ? a : x > b ? b : x
const ease = (x, a = 0, b = 1) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const mix = (a, b, t) => a + (b - a)*t, { sin, cos, PI, hypot } = Math
const ID = [0, 0, 0, 1]
const times = ([a, b, c, d], [x, y, z, w]) => [d*x + a*w + b*z - c*y, d*y - a*z + b*w + c*x, d*z + a*y - b*x + c*w, d*w - a*x - b*y - c*z]
const back = ([x, y, z, w]) => [-x, -y, -z, w]
const turn = (axis, a) => { const q = [0, 0, 0, cos(a/2)]; q[axis] = sin(a/2); return q }
/** First about X, then Z, then Y. */
const turns = (x, y = 0, z = 0) => times(turn(1, y), times(turn(2, z), turn(0, x)))
const apply = ([x, y, z, w], [a, b, c]) => { const t = [2*(y*c - z*b), 2*(z*a - x*c), 2*(x*b - y*a)]; return [a + w*t[0] + y*t[2] - z*t[1], b + w*t[1] + z*t[0] - x*t[2], c + w*t[2] + x*t[1] - y*t[0]] }
const plus = (a, b) => a.map((v, i) => v + b[i]), minus = (a, b) => a.map((v, i) => v - b[i]), scaled = (a, k) => a.map(v => v*k), long = v => hypot(...v), dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
const cross = (a, b) => [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]]
const unit = v => scaled(v, 1/(long(v) || 1))
/** The turn that carries a bone with direction u and bend v to a new direction and bend. */
function aim(u, v, u2, v2) {
  const frame = (a, b) => { const x = unit(a), z = unit(cross(x, b)); return [x, cross(z, x), z] }, A = frame(u, v), B = frame(u2, v2), m = [0, 1, 2].map(i => [0, 1, 2].map(j => A[0][j]*B[0][i] + A[1][j]*B[1][i] + A[2][j]*B[2][i])), t = m[0][0] + m[1][1] + m[2][2]
  if (t > 0) { const s = 2*Math.sqrt(t + 1); return [(m[2][1] - m[1][2])/s, (m[0][2] - m[2][0])/s, (m[1][0] - m[0][1])/s, s/4] }
  const i = m[1][1] > m[0][0] ? m[2][2] > m[1][1] ? 2 : 1 : m[2][2] > m[0][0] ? 2 : 0, j = (i + 1) % 3, k = (i + 2) % 3, s = 2*Math.sqrt(1 + m[i][i] - m[j][j] - m[k][k]), q = [0, 0, 0, (m[k][j] - m[j][k])/s]
  q[i] = s/4; q[j] = (m[j][i] + m[i][j])/s; q[k] = (m[k][i] + m[i][k])/s
  return q
}

/** What a pose can hold, at rest. Angles in radians, lengths in metres, the rest from 0 to 1 unless RECIPES.md says otherwise. */
export const resting = { afloat: 0, sit: 0, travel: 0, stepping: 1, paddle: 0, kick: 0, lift: 0, pitch: 0, roll: 0, upend: 0, forward: 0, reach: 0, dip: 0, tuck: 0, preen: 0, side: 1, look: 0, nod: 0, tilt: 0, wings: 0, flap: 0, tip: 0, sweep: 0, legs: 0, fan: 0, wag: 0, eyes: 1, bill: 0, breath: 0 }

/** Turns [about X, about Y, about Z] of Neck1, Neck2, Neck3 and Head in each way to hold the neck. */
export const necks = {
  forward: [[.78, 0, 0], [.52, 0, 0], [-.28, 0, 0], [-.88, 0, 0]],
  reach: [[-.32, 0, 0], [.14, 0, 0], [.1, 0, 0], [.02, 0, 0]],
  dip: [[1.12, 0, 0], [.72, 0, 0], [.42, 0, 0], [-.45, 0, 0]],
  tuck: [[-.57, .53, .57], [1.56, 1.2, .09], [.67, .61, -.11], [-.86, .47, -.58]],
  preen: [[-.44, .84, -.02], [1.39, .79, .01], [.69, .46, -.03], [-.79, .46, -.36]]
}
const TURN = [.16, .24, .28, .32]
/** How far a duck walks with two steps, and how deep it floats, for a bird 20 cm high. In centimetres. */
export const stride = 19, draught = 10.3

/** { bone: { turn: [x, y, z, w], at: [x, y, z], size } } for a pose, in centimetres under the parent bone, and `down`, the lowest the body lies. */
export function duckBones(bird, pose = {}) {
  const p = { ...resting, ...pose }, rest = restOf(bird), b = birds[bird], k = b.withers/20, cm = 100, out = {}, turned = { }, placed = {}
  const set = (name, q = ID, moved = [0, 0, 0], size = 1) => {
    const parent = parentOf[name], at = plus(parent ? minus(rest[name], rest[parent]) : rest[name], moved)
    out[name] = { turn: q, at, size }
    turned[name] = parent ? times(turned[parent], q) : q
    placed[name] = parent ? plus(placed[parent], apply(turned[parent], at)) : at
  }
  const walk = p.travel*cm/(stride*k), step = walk*2*PI, going = p.travel ? (1 - p.afloat)*p.stepping : 0, s = p.side < 0 ? -1 : 1
  const low = p.sit*(b.wings ? 7*k : 3.1), up = ease(p.upend)
  const waddle = .085*going*sin(step), body = turns(p.pitch + 1.42*up - .05*p.sit + .03*going*cos(2*step), .07*going*cos(step), p.roll + waddle)
  set('Hips', body, [-.7*k*going*sin(step), p.lift*cm - low - p.afloat*draught*k - up*1.5*k + .35*k*going*cos(2*step) + .15*k*p.breath, 0])
  set('Tail', turns(-.12*p.sit - .2*p.fan + .1*p.breath, p.wag), [0, 0, 0], 1 + .25*p.fan)
  const neck = ['Neck1', 'Neck2', 'Neck3', 'Head'], bob = going*.16*sin(2*step)
  neck.forEach((name, i) => {
    let x = 0, y = TURN[i]*p.look, z = 0
    for (const way in necks) { const w = p[way], [a, c, d] = necks[way][i]; x += w*a; y += w*c*(way === 'tuck' || way === 'preen' ? s : 1); z += w*d*(way === 'tuck' || way === 'preen' ? s : 1) }
    // The neck drops while it sleeps or preens, and keeps the head level when the body tips.
    x += [bob, -.3*bob, 0, -.7*bob + p.nod][i] - (i < 2 ? 0 : 0)
    if (i === 3) z += p.tilt
    set(name, turns(x, y, z), i ? undefined : [0, -(2.2*p.tuck + 1.2*p.sit*(1 - p.tuck))*k, -1.8*k*p.tuck])
  })
  set('Jaw', turn(0, .42*p.bill))
  for (const [n, side] of ['Left', 'Right'].entries()) {
    const m = n ? -1 : 1, q = (x, y, z) => turns(x, m*y, m*z), w = clamp(p.wings), open = ease(w, .04, .5), stretch = 1 - ease(w, .05, 1)
    set('Lid' + side, q(0, 0, 2.15*clamp(p.eyes)), undefined, 1)
    // The folded wing sinks into the side while the open one grows out of it.
    const lifts = p.preen && m === s ? .22*p.preen : 0
    set('Wing' + side, q(0, -lifts*.5, lifts), [-m*5*k*open + m*.06*k*p.breath, -1.5*k*open, 0], 1 - .6*open)
    set('Arm' + side, q(-.1*p.sweep, 1.25*stretch + .35*p.sweep, p.flap), undefined, b.wings ? Math.max(.001, open) : 1)
    set('Forearm' + side, q(0, -2.35*stretch - .5*p.sweep, .25*p.flap + .35*p.tip))
    set('Hand' + side, q(0, 2.45*stretch + .65*p.sweep, .8*p.tip))
    // The leg: where the foot is, then the knee and heel between.
    const phase = walk + (n ? .5 : 0), c = ((phase % 1) + 1) % 1, duty = .62, L = stride*k*duty, toe = rest['Foot' + side], hip = rest['Thigh' + side], heel = rest['Shin' + side]
    const swing = c < duty ? 0 : (c - duty)/(1 - duty), z = c < duty ? L*(.5 - c/duty) : L*(-.5 + ease(swing)), up2 = 2.6*k*sin(PI*swing)
    let foot = plus(toe, [-m*.9*k*going, up2*going, z*going].map((v, a) => v + [-m*1.3, .3, -3.4][a]*k*p.sit*(1 - going))), flat = turns(going*(c < duty ? .25*ease(c/duty, .75, 1) : .55*sin(PI*Math.min(1, swing*1.15))*(1 - swing)), m*.16)
    // In the water the feet hang below the body and push in turn. In the air they trail under the tail.
    const stroke = p.paddle + (n ? PI : 0), push = cos(stroke), water = p.afloat*(1 - p.legs)
    const inWater = plus(placed['Hips'], apply(body, [m*3.4*k, -9.6*k + 1.3*k*sin(stroke)*p.kick, -2.2*k + 3.4*k*push*p.kick])), inAir = plus(placed['Hips'], apply(body, [m*2.6*k, -4.4*k, -12.5*k]))
    foot = foot.map((v, a) => mix(mix(v, inWater[a], water), inAir[a], p.legs))
    const from = plus(placed['Hips'], apply(body, minus(hip, rest.Hips))), A = long(minus(heel, hip)), B = long(minus(toe, heel)), gap = minus(foot, from), D = clamp(long(gap), Math.abs(A - B) + .02, A + B - .01), dir = unit(gap), behind = apply(body, [m*.12, .25, -1])
    const along = (A*A - B*B + D*D)/(2*D), off = Math.sqrt(Math.max(0, A*A - along*along)), side2 = unit(minus(behind, scaled(dir, dot(behind, dir)))), knee = plus(scaled(dir, along), scaled(side2, off)), end = scaled(dir, D)
    const thigh = aim(minus(heel, hip), [0, .25, -1], knee, side2), shin = aim(minus(toe, heel), [0, .25, -1], minus(end, knee), side2), local = (parent, q2) => times(back(turned[parent]), q2)
    set('Thigh' + side, local('Hips', thigh)); set('Shin' + side, local('Thigh' + side, shin))
    const swims = times(body, turns(.5 + .65*sin(stroke)*p.kick, m*.1)), flies = times(body, turns(1.5, 0)), blend = (a, d, t) => { const sign = a.reduce((v, x, i) => v + x*d[i], 0) < 0 ? -1 : 1; return unit(a.map((x, i) => mix(x, sign*d[i], t))) }
    set('Foot' + side, local('Shin' + side, blend(blend(flat, swims, water), flies, p.legs)))
  }
  return out
}
export { jointNames, parentOf }

/** Open eyes with a quick blink now and then. */
const blink = t => { const c = ((t % 4.3) + 4.3) % 4.3, d = ((t % 11.7) + 11.7) % 11.7; return Math.min(1, Math.abs(c - .09)/.09, Math.abs(d - 7)/.09) }
const wave = (t, every) => sin(2*PI*t/every), pulse = (t, a, b, soft) => ease(t, a, a + soft)*(1 - ease(t, b - soft, b))
/** One wing beat: down fast with the wing flat, up with the tip folded. */
const beat = (t, rate, big = 1) => { const a = 2*PI*rate*t; return { flap: big*(.12 + .62*sin(a)), tip: big*.55*sin(a - 1.1), sweep: .35*big*Math.max(0, cos(a)) } }
const flight = t => ({ wings: 1, legs: 1, forward: 1, pitch: -.04, fan: .35, ...beat(t, 5.2), lift: .012*sin(2*PI*5.2*t + PI) })
/** What a duck does, as poses over time. `long` is in seconds, and the moves without it go on for ever. A host decides where the bird is. */
export const moves = {
  stand: { at: t => ({ eyes: blink(t), look: .5*ease(sin(t*.7), .2, .8) - .4*ease(-sin(t*.7), .3, .9), nod: .05*sin(t*1.9), breath: sin(t*1.7), wag: .18*sin(t*16)*ease(sin(t*.55), .93, 1) }) },
  walk: { at: (t, { speed = .32 } = {}) => ({ eyes: blink(t), travel: speed*t + 1e-6 }) },
  swim: { at: (t, { speed = .5 } = {}) => ({ eyes: blink(t), afloat: 1, kick: clamp(speed*1.6, .25), paddle: t*(3.4 + 5*speed), forward: .08, pitch: .012*sin(t*(6.8 + 10*speed)), roll: .018*sin(t*(3.4 + 5*speed)), nod: .03*sin(t*(6.8 + 10*speed)), lift: .004*sin(t*2.1) }) },
  dabble: { long: 5, at: t => { const d = pulse(t, .2, 4.6, .6); return { afloat: 1, dip: d, pitch: .2*d, kick: .35, paddle: t*4, bill: d*(.5 + .5*sin(t*26))*.55, look: .12*d*wave(t, 1.3), nod: .07*d*sin(t*13), eyes: 1, wag: .25*d*wave(t, .6) } } },
  upend: { long: 6, at: t => { const d = pulse(t, .2, 5.7, .9); return { afloat: 1, upend: d, dip: .45*d, forward: .45*d, kick: .5, paddle: t*9, bill: d*(.5 + .5*sin(t*20))*.4, look: .2*d*wave(t, 1.7), roll: .05*d*wave(t, 1.1), wag: .3*d*wave(t, .5) } } },
  preen: { long: 7, at: (t, { afloat = 0 } = {}) => { const d = pulse(t, .1, 6.7, .8); return { afloat, preen: d, side: 1, nod: .16*d*sin(t*15)*(.5 + .5*sin(t*2.2)), look: .25*d*wave(t, 3.1), bill: d*(.5 + .5*sin(t*30))*.3, eyes: 1 - .45*d, breath: sin(t*1.7), wag: .2*pulse(t, 6, 7, .2)*sin(t*40) } } },
  roost: { at: (t, { afloat = 0 } = {}) => ({ afloat, sit: 1 - afloat, tuck: 1, eyes: .12*ease(sin(t*.45), .9, 1), breath: sin(t*1.1), lift: afloat*.004*sin(t*1.6) }) },
  takeOff: { long: 1.8, at: (t, { afloat = 0, high = 1 } = {}) => { const go = ease(t, .25, 1.8), crouch = pulse(t, 0, .42, .2), b = beat(t, 5.6, 1.15); return { ...b, flap: b.flap*ease(t, .15, .35), wings: ease(t, .05, .3), sit: .35*crouch*(1 - afloat), afloat: afloat*(1 - ease(t, .35, .8)), legs: ease(t, .7, 1.4), forward: ease(t, .3, 1.1), reach: crouch, pitch: -.62*pulse(t, .2, 1.8, .45) - .04*go, fan: .9 - .55*go, lift: high*go*go } } },
  fly: { at: t => flight(t) },
  glide: { at: t => ({ wings: 1, legs: 1, forward: 1, flap: .1 + .02*sin(t*3), tip: .06, sweep: .1, fan: .3, roll: .04*sin(t*.9) }) },
  land: { long: 1.9, at: (t, { afloat = 0, high = 1 } = {}) => { const g = ease(t, 0, 1.45), b = beat(t, 5.4, 1.1), brake = pulse(t, .1, 1.7, .5); return { ...b, flap: b.flap*(1 - ease(t, 1.35, 1.65)) + .25*ease(t, 1.35, 1.65), wings: 1 - ease(t, 1.5, 1.9), afloat: afloat*ease(t, .9, 1.4), legs: 1 - ease(t, .1, .8), kick: 0, forward: 1 - ease(t, .5, 1.6), pitch: -.5*brake, fan: .35 + .65*brake, sit: .25*pulse(t, 1.35, 1.85, .2)*(1 - afloat), lift: high*(1 - g)**2, wag: .3*ease(t, 1.6, 1.7)*(1 - ease(t, 1.8, 1.9))*sin(t*40) } } },
  flapWings: { long: 2.4, at: (t, { afloat = 0 } = {}) => { const d = pulse(t, 0, 2.3, .4), b = beat(t, 6, 1); return { ...b, flap: d*b.flap, tip: d*b.tip, wings: d, afloat, pitch: -.75*d, reach: d, fan: .7*d, kick: .6, paddle: t*12 } } },
  quack: { long: 1.5, at: (t, { afloat = 0 } = {}) => { const d = pulse(t, 0, 1.5, .15); return { afloat, reach: .6*d, nod: -.12*d, bill: d*Math.max(0, sin(t*2*PI*2.7))*.9 } } },
  eat: { long: 2.2, at: (t, { afloat = 0 } = {}) => { const d = pulse(t, 0, 2.1, .3); return { afloat, dip: .82*d, pitch: .25*d, nod: .15*d*sin(t*17), bill: d*(.5 + .5*sin(t*24))*.6 } } }
}
