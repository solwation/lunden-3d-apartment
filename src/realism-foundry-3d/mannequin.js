import { BoxGeometry, BufferAttribute, BufferGeometry, Group, Mesh, MeshStandardMaterial } from 'three'
import { bodyShape, checkGain, shapeBody } from './body-shape.js'
import { footDefaults, solveFeet } from './foot-contact.js'

// A neutral display mannequin without face, sex or identity. All proportions are
// artistic estimates written for this file. It is modelled at a stature of 1.75 m
// as smoothly joined volumes, then meshed, shaped and scaled.
const STATURE = 1.75, CELL = .009, STEP = .18, RAMP = Math.tan(12 * Math.PI/180)
const clamp = t => Math.min(1, Math.max(0, t))
const ease = (a, b, x) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }

export const mannequinFinishes = {
  ivory: { color: 0xd3c6ae, roughness: .45 },
  linen: { color: 0xb9a588, roughness: .85 },
  graphite: { color: 0x3a3d40, roughness: .5 }
}

// Half width, half depth and centre depth of each cross-section, by height or by
// share of the limb length.
const TORSO = [[.875,.1625,.110,-.015],[.91,.163,.110,-.015],[.95,.159,.108,-.013],[1.01,.145,.098,-.006],
  [1.085,.133,.091,.001],[1.16,.138,.096,.004],[1.25,.153,.107,.005],[1.32,.163,.107,.001],[1.38,.163,.090,-.008],
  [1.42,.128,.073,-.013],[1.46,.080,.061,-.012],[1.51,.056,.055,-.006],[1.58,.052,.055,.004]]
const THIGH = [[0,.084,.092,0],[.25,.083,.089,.002],[.6,.068,.073,.004],[.85,.0552,.0595,.0022],[1,.053,.057,0]]
const SHANK = [[0,.053,.057,0],[.12,.0515,.0555,-.0018],[.3,.054,.060,-.011],[.5,.047,.053,-.010],[.75,.035,.040,-.004],[1,.031,.037,0]]
const UPPER = [[0,.054,.057,0],[.3,.049,.053,0],[.65,.041,.045,.001],[1,.036,.038,0]]
const LOWER = [[0,.036,.038,0],[.25,.038,.041,0],[.65,.029,.033,0],[1,.021,.027,0]]
const HAND = [[0,.020,.027,0],[.22,.018,.036,.001],[.45,.0165,.041,.002],[.65,.0155,.038,.001],[.85,.0145,.031,-.002],[1,.0125,.021,-.004]]
const FOOT = [[0,.026,.038,0],[.12,.031,.046,0],[.3,.033,.047,0],[.5,.038,.040,0],[.7,.044,.032,0],[.86,.042,.027,0],[1,.029,.021,0]]

const sub = (a, b) => a.map((v, i) => v - b[i]), dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
const add = (a, b, s = 1) => a.map((v, i) => v + b[i]*s)
const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
const unit = a => { const l = Math.hypot(...a); return a.map(v => v/l) }
// Smooth minimum: joins two distances with a fillet of about radius k.
const join = (a, b, k) => { const h = Math.max(0, k - Math.abs(a - b)) / k; return Math.min(a, b) - h*h*k/4 }

// An elliptical tube with a smoothly varying section. side points along the width.
function tube(from, to, sections, side) {
  const axis = sub(to, from), length = Math.hypot(...axis), d = unit(axis)
  const u = unit(add(side, d, -dot(side, d)))
  let v = cross(d, u)
  if (v[2] < 0 || (Math.abs(v[2]) < 1e-9 && v[1] < 0)) v = v.map(n => -n)
  const n = 96, table = new Float64Array((n + 2) * 3)
  const at = i => sections[Math.min(sections.length - 1, Math.max(0, i))]
  for (let i = 0, s = 0; i < n + 2; i++) {
    const t = Math.min(1, i/n)
    while (s < sections.length - 2 && t > at(s+1)[0]) s++
    const [p, a, b, q] = [at(s-1), at(s), at(s+1), at(s+2)], h = b[0] - a[0], w = (t - a[0])/h
    for (let k = 1; k < 4; k++) {
      const m0 = s ? (b[k] - p[k])/(b[0] - p[0])*h : b[k] - a[k]
      const m1 = q !== b ? (q[k] - a[k])/(q[0] - a[0])*h : b[k] - a[k]
      table[i*3 + k - 1] = a[k] + w*(m0 + w*(3*(b[k]-a[k]) - 2*m0 - m1 + w*(m0 + m1 - 2*(b[k]-a[k]))))
    }
  }
  const [fx, fy, fz] = from, [dx, dy, dz] = d, [ux, uy, uz] = u, [vx, vy, vz] = v
  return (x, y, z) => {
    x -= fx; y -= fy; z -= fz
    const along = x*dx + y*dy + z*dz, t = Math.min(length, Math.max(0, along)), f = t/length*n
    const i = Math.floor(f)*3, w = f - Math.floor(f)
    const a = table[i] + (table[i+3] - table[i])*w, b = table[i+1] + (table[i+4] - table[i+1])*w
    const p = x*ux + y*uy + z*uz, q = x*vx + y*vy + z*vz - table[i+2] - (table[i+5] - table[i+2])*w
    // Round the ends by treating the overshoot as part of the section.
    return oval(p, along - t, q, a, Math.min(a, b), b)
  }
}
function oval(x, y, z, a, b, c) {
  x /= a; y /= b; z /= c
  const k0 = Math.sqrt(x*x + y*y + z*z)
  x /= a; y /= b; z /= c
  const k1 = Math.sqrt(x*x + y*y + z*z)
  return k1 < 1e-9 ? -Math.min(a, b, c) : k0*(k0 - 1)/k1
}

// Two-bone leg. The knee bends in the heading direction.
function kneeOf(hip, ankle, heading, thigh, shank) {
  const line = sub(ankle, hip), reach = Math.min(Math.hypot(...line), thigh + shank - 1e-6), d = unit(line)
  const along = (thigh*thigh - shank*shank + reach*reach)/(2*reach)
  const front = [Math.sin(heading), 0, Math.cos(heading)]
  return add(add(hip, d, along), unit(add(front, d, -dot(front, d))), Math.sqrt(Math.max(0, thigh*thigh - along*along)))
}

const TOE_OUT = .16
const stands = {
  flat: () => ({ root: 0, ground: () => 0, step: [0, 0] }),
  ramp: () => ({ root: .42*RAMP, ground: (x, z) => (z + .42)*RAMP, step: [.05, -.05] }),
  step: scale => ({ root: 0, ground: (x, z) => z > .06 ? STEP/scale : 0, step: [.20, -.04] })
}

// Joint positions, with both feet put on the chosen ground by the contact solver.
function pose(stand, scale) {
  const { root, ground, step } = stands[stand](scale), { ankle } = footDefaults
  const feet = [1, -1].map((side, i) => ({ ankle: [side*.102, ankle, step[i] - .035], heading: side*TOE_OUT, contact: 1 }))
  const { feet: planted, hip } = solveFeet({ feet, root, ground })
  const lift = root + hip
  return { stand, ground, lift, sides: [1, -1].map((side, i) => {
    const hipJoint = [side*.088, .905 + lift, -.012], heading = feet[i].heading, { pitch } = planted[i]
    const foot = add([feet[i].ankle[0], feet[i].ankle[1] + root, feet[i].ankle[2]], planted[i].offset)
    const shoulder = [side*.178, 1.358 + lift, -.012]
    const elbow = add(shoulder, unit([side*.29, -1, -.03]), .285)
    const wrist = add(elbow, unit([side*.17, -1, .16]), .245)
    return { side, heading, pitch, hip: hipJoint, foot, knee: kneeOf(hipJoint, foot, heading, .4175, .4105),
      shoulder, elbow, wrist, tip: add(wrist, unit([side*.06, -1, .17]), .18) }
  }) }
}

function volumes({ lift, sides }) {
  const torso = tube([0, TORSO[0][0] + lift, 0], [0, 1.58 + lift, 0], TORSO.map(([y, ...r]) => [(y - TORSO[0][0])/(1.58 - TORSO[0][0]), ...r]), [1, 0, 0])
  const trunk = (x, y, z) => {
    const h = y - lift
    let d = torso(x, y, z)
    if (h > 1.4) d = join(d, join(oval(x, h - 1.643, z - .006, .0745, .107, .094), oval(x, h - 1.588, z - .026, .054, .064, .066), .05), .035)
    return d
  }
  const limbs = sides.map(({ side, heading, pitch, hip, knee, foot, shoulder, elbow, wrist, tip }) => {
    const { sin, cos } = Math, across = [cos(heading), 0, -sin(heading)], X = [1, 0, 0]
    const front = [sin(heading)*cos(pitch), sin(pitch), cos(heading)*cos(pitch)]
    const up = [-sin(heading)*sin(pitch), cos(pitch), -cos(heading)*sin(pitch)]
    // Straight joints meet flush. A bent joint gets a fuller fillet.
    const bend = (a, b, c) => .0004 + .05*(1 - dot(unit(sub(b, a)), unit(sub(c, b))))
    const kneeBend = bend(hip, knee, foot), elbowBend = bend(shoulder, elbow, wrist)
    const thigh = tube(hip, knee, THIGH, across), shank = tube(knee, foot, SHANK, across)
    const sole = footDefaults.ankle
    const shoe = tube(add(add(foot, front, -.052), up, -.046), add(add(foot, front, .160), up, -.062), FOOT, across)
    const upper = tube(shoulder, elbow, UPPER, X), lower = tube(elbow, wrist, LOWER, X)
    const palm = tube(wrist, tip, HAND, X)
    const base = add(add(wrist, sub(tip, wrist), .2), [-side*.004, 0, .022])
    const thumb = tube(base, add(base, [-side*.008, -.062, .036]), [[0,.015,.017,0],[.6,.0135,.015,0],[1,.0125,.0135,0]], X)
    return {
      leg: (x, y, z) => join(thigh(x, y, z), shank(x, y, z), kneeBend),
      foot(x, y, z) {
        const d = join(shank(x, y, z), shoe(x, y, z), .045)
        const cut = -sole - ((x-foot[0])*up[0] + (y-foot[1])*up[1] + (z-foot[2])*up[2])
        return -join(-d, -cut, .012)
      },
      arm: (x, y, z) => join(upper(x, y, z), lower(x, y, z), elbowBend),
      hand: (x, y, z) => join(palm(x, y, z), thumb(x, y, z), .02)
    }
  })
  const body = (x, y, z) => {
    // Parts further away than any fillet cannot affect the surface, so skip them.
    const { leg, foot, arm, hand } = limbs[x < 0 ? 1 : 0], h = y - lift, side = Math.abs(x)
    let d = h > .55 ? trunk(x, y, z) : 1
    if (side > .08 && h > .55) d = join(d, join(arm(x, y, z), h < .98 ? hand(x, y, z) : 1, .004), .05)
    if (h < 1.12) {
      let legs = leg(x, y, z)
      if (side < .1 && h > .3) legs = join(legs, limbs[x < 0 ? 0 : 1].leg(x, y, z), .025)
      d = join(d, legs, .065)
    }
    return h < .4 ? Math.min(d, foot(x, y, z)) : d
  }
  return { field: body, trunk, limbs }
}

// Naive surface nets on a sparse grid, then a few Newton steps onto the surface.
function mesh(field, low, high) {
  const size = low.map((v, i) => Math.ceil((high[i] - v)/CELL) + 1), [nx, ny, nz] = size
  const values = new Float32Array(nx*ny*nz).fill(1), block = 4, B = block*CELL
  const at = (i, j, k) => i + nx*(j + ny*k)
  for (let k = 0; k < nz; k += block) for (let j = 0; j < ny; j += block) for (let i = 0; i < nx; i += block) {
    const centre = field(low[0] + i*CELL + B/2, low[1] + j*CELL + B/2, low[2] + k*CELL + B/2)
    if (Math.abs(centre) > B*1.5) { if (centre > 0) continue }
    for (let c = k; c < Math.min(nz, k + block); c++) for (let b = j; b < Math.min(ny, j + block); b++) for (let a = i; a < Math.min(nx, i + block); a++) {
      values[at(a, b, c)] = field(low[0] + a*CELL, low[1] + b*CELL, low[2] + c*CELL)
    }
  }
  const ids = new Int32Array(nx*ny*nz).fill(-1), points = [], index = []
  const corners = Array.from({ length: 8 }, (_, n) => [n&1, n>>1&1, n>>2])
  const edges = [], offsets = corners.map(([a, b, c]) => at(a, b, c))
  for (let a = 0; a < 8; a++) for (const bit of [1, 2, 4]) if (!(a & bit)) edges.push([a, a|bit])
  for (let k = 0; k < nz-1; k++) for (let j = 0; j < ny-1; j++) for (let i = 0; i < nx-1; i++) {
    let inside = 0
    const o = at(i, j, k)
    for (let c = 0; c < 8; c++) if (values[o + offsets[c]] < 0) inside++
    if (!inside || inside === 8) continue
    const v = offsets.map(c => values[o + c])
    const p = [0, 0, 0]
    let count = 0
    for (const [a, b] of edges) if (v[a] < 0 !== v[b] < 0) {
      const t = v[a]/(v[a] - v[b])
      for (let n = 0; n < 3; n++) p[n] += corners[a][n] + (corners[b][n] - corners[a][n])*t
      count++
    }
    ids[at(i, j, k)] = points.length/3
    points.push(...p.map((s, n) => low[n] + ([i, j, k][n] + s/count)*CELL))
  }
  const stride = [1, nx, nx*ny]
  for (let k = 1; k < nz-1; k++) for (let j = 1; j < ny-1; j++) for (let i = 1; i < nx-1; i++) {
    const o = at(i, j, k), solid = values[o] < 0
    for (let n = 0; n < 3; n++) {
      if (solid === values[o + stride[n]] < 0) continue
      const u = stride[(n+1)%3], v = stride[(n+2)%3]
      const [a, b, c, d] = [ids[o-u-v], ids[o-v], ids[o], ids[o-u]]
      index.push(...(solid ? [a, b, c, a, c, d] : [a, c, b, a, d, c]))
    }
  }
  // Even out the triangles. Projection below returns every vertex to the surface.
  for (let pass = 0; pass < 2; pass++) {
    const sum = new Float64Array(points.length), count = new Uint8Array(points.length/3)
    for (let i = 0; i < index.length; i += 3) for (let c = 0; c < 3; c++) {
      const a = index[i+c], b = index[i + (c+1)%3]
      for (let n = 0; n < 3; n++) sum[a*3+n] += points[b*3+n]
      count[a]++
    }
    for (let i = 0; i < points.length; i++) points[i] = .35*points[i] + .65*sum[i]/count[i/3|0]
  }
  const position = Float64Array.from(points), normal = new Float32Array(points.length), e = .0015
  const slope = (x, y, z, s = e) => [field(x+s, y, z) - field(x-s, y, z), field(x, y+s, z) - field(x, y-s, z), field(x, y, z+s) - field(x, y, z-s)]
  for (let i = 0; i < position.length; i += 3) {
    let [x, y, z] = position.subarray(i, i+3)
    for (let n = 0; n < 4; n++) {
      const g = slope(x, y, z), f = field(x, y, z)*2*e/Math.max(1e-12, dot(g, g))
      const move = Math.min(1, CELL*.5/Math.max(1e-12, Math.abs(f)*Math.hypot(...g)))
      x -= g[0]*f*move; y -= g[1]*f*move; z -= g[2]*f*move
    }
    position.set([x, y, z], i)
    // A wider sample softens the shading where straight limbs meet.
    normal.set(unit(slope(x, y, z, .007)), i)
  }
  return { position: new Float32Array(position), normal, index }
}

// Growth at gain 1. Nothing grows from the collarbones up.
function shapeFor({ lift, sides }) {
  const trunk = [[.78,.15,.20],[.90,.17,.24],[1.02,.28,.42],[1.10,.32,.46],[1.19,.20,.32],[1.29,.05,.15],[1.38,0,0]]
  return bodyShape({
    trunk: trunk.map(([y, width, depth]) => ({ y: y + lift, width, depth, z: -.006 })),
    limbs: sides.flatMap(({ hip, knee, foot, shoulder, elbow, wrist }) => [
      { from: hip, to: knee, girth: .15 }, { from: knee, to: foot, girth: .15 },
      { from: shoulder, to: elbow, girth: .22 }, { from: elbow, to: wrist, girth: .22 }])
  })
}

const share = (p, { from, to }) => {
  const d = sub(to, from), t = dot(sub(p, from), d)/dot(d, d)
  return { t, distance: Math.hypot(...sub(p, add(from, d, clamp(t)))) }
}
// Head, hands and feet get zero. Arms and legs fade in where they leave the trunk.
function weigh({ lift }, { trunk, limbs }, shape, position) {
  const weight = new Float32Array(position.length)
  for (let i = 0; i < position.length; i += 3) {
    const p = [...position.subarray(i, i+3)], s = p[0] < 0 ? 1 : 0, first = s*4
    const { leg, foot, arm, hand } = limbs[s], h = p[1] - lift
    const dTrunk = trunk(...p), dArm = arm(...p), dHand = hand(...p), dLeg = leg(...p)
    const isArm = ease(-.05, .05, Math.min(dTrunk, dLeg) - Math.min(dArm, dHand)), isLeg = (1 - isArm)*ease(.90, .70, h)
    weight[i] = (1 - isArm - isLeg) * ease(1.46, 1.38, h)
    const pair = isArm > isLeg ? first + 2 : first
    const near = [pair, pair + 1].map(n => ({ n, ...share(p, shape.limbs[n]) })).sort((a, b) => a.distance - b.distance)[0]
    const upper = near.n === pair
    // Zero before the wrist and ankle, so that the extremity stays untouched.
    const fade = upper ? 1 : ease(pair === first ? .93 : .97, .62, near.t)
    const start = pair === first ? 1 : upper ? ease(0, .35, near.t) : 1
    // Thighs do not grow into each other at the midline.
    const inner = pair === first ? ease(0, .035, Math.abs(p[0])) : 1
    weight[i+1] = Math.max(isArm, isLeg) * fade * start * inner
    if (Math.min(dHand, foot(...p)) < .0005 && near.t > .9 && !upper) weight[i+1] = 0
    weight[i+2] = near.n
  }
  return weight
}

const templates = new Map()
function template(stand, scale) {
  const key = stand + (stand === 'step' ? scale : '')
  if (templates.has(key)) return templates.get(key)
  const joints = pose(stand, scale), parts = volumes(joints), shape = shapeFor(joints), top = STATURE + joints.lift
  const { position, normal, index } = mesh(parts.field, [-54*CELL, -.03, -.34], [54*CELL, top + .03, .44])
  // Close the last fraction of a millimetre so that the crown meets the stated height.
  let crown = 0
  for (let i = 1; i < position.length; i += 3) crown = Math.max(crown, position[i])
  for (let i = 1; i < position.length; i += 3) position[i] += (top - crown)*ease(top - .2, top, position[i])
  const result = { ...joints, shape, position, normal, index, weight: weigh(joints, parts, shape, position) }
  if (templates.size > 5) templates.delete(templates.keys().next().value)
  templates.set(key, result)
  return result
}

function geometryOf({ position, normal, index, weight }, scale) {
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(Float32Array.from(position, v => v*scale), 3))
  geometry.setAttribute('normal', new BufferAttribute(new Float32Array(normal), 3))
  if (weight) geometry.setAttribute('shapeWeight', new BufferAttribute(new Float32Array(weight), 3))
  geometry.setIndex(index)
  return geometry
}

function groundProp(stand, scale) {
  const step = stand === 'step', depth = step ? .40 : .84, rise = step ? STEP/scale : depth*RAMP
  const geometry = new BoxGeometry(.62, rise, depth).translate(0, rise/2, step ? .06 + depth/2 : 0)
  if (!step) {
    // Shear the box into a wedge that starts at floor level.
    const p = geometry.attributes.position
    for (let i = 0; i < p.count; i++) if (p.getY(i) > 0) p.setY(i, (p.getZ(i) + depth/2)*RAMP + 1e-4)
    geometry.computeVertexNormals()
  }
  return geometry.scale(scale, scale, scale)
}

// Stands on Y=0 and faces +Z. build is the signed shape gain. height is the stature
// from sole to crown on flat ground. stand picks flat ground, a 12 degree ramp or
// an 18 cm step, with the feet placed by the contact solver.
export function mannequin({ height = 1.75, build = 0, stand = 'flat', finish = 'ivory' } = {}) {
  if (!Number.isFinite(height) || height < 1.2 || height > 2.1) throw RangeError('Expected height from 1.2 to 2.1')
  if (!Number.isFinite(build) || build < -.6 || build > 1.2) throw RangeError('Expected build from -0.6 to 1.2')
  if (!Object.hasOwn(stands, stand)) throw RangeError('Unknown stand')
  if (!Object.hasOwn(mannequinFinishes, finish)) throw RangeError('Unknown finish: ' + finish)
  const scale = height/STATURE, base = template(stand, scale)
  checkGain(base.shape, build)
  const root = new Group()
  root.name = 'Mannequin'
  const shaped = shapeBody(base.shape, build, base)
  const body = new Mesh(geometryOf({ ...shaped, index: base.index }, scale),
    new MeshStandardMaterial({ name: finish, metalness: 0, ...mannequinFinishes[finish] }))
  body.name = 'Body'
  root.add(body)
  if (stand !== 'flat') {
    const prop = new Mesh(groundProp(stand, scale), new MeshStandardMaterial({ name: 'ground', color: 0x8d8a83, roughness: .9 }))
    prop.name = 'Ground'
    root.add(prop)
  }
  // The unshaped mesh with its weights, for shaping on the GPU instead.
  const neutral = () => ({ geometry: geometryOf(base, scale), shape: bodyShape({
    trunk: base.shape.trunk.map(([y, width, depth, z]) => ({ y: y*scale, width, depth, z: z*scale })),
    limbs: base.shape.limbs.map(({ from, to, girth }) => ({ from: from.map(v => v*scale), to: to.map(v => v*scale), girth }))
  }) })
  return { root, neutral }
}
