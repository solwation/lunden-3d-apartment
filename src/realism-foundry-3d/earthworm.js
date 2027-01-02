import { AnimationClip, Bone, BufferAttribute, BufferGeometry, Color, Group, Matrix4, MeshStandardMaterial, Quaternion, QuaternionKeyframeTrack, Skeleton, SkinnedMesh, Vector3, VectorKeyframeTrack } from 'three'
import { noise } from './noise.js'

// A common earthworm of 8 to 12 cm with its pale saddle. Its bones lie side by side under one root, so that each part of it
// can stretch and swell on its own, as a worm does when it moves. Metres, the head toward +Z.

const { PI, cos, exp, hypot, max, min, sin, sqrt } = Math, TAU = 2*PI
const smooth = t => { t = min(1, max(0, t)); return t*t*(3 - 2*t) }
const levels = { full: { rings: 150, sides: 14, bones: 13 }, light: { rings: 20, sides: 6, bones: 9 } }
// Shares of the length, from the tail. The saddle is a third of the way back from the head.
const SADDLE = [.655, .735]
const poses = ['lying', 'straight', 'hanging']

/** The radius at a share of the length from the tail, for a worm 1 m long. */
function girth(t) {
  const head = sqrt(max(0, 1 - max(0, (t - .93)/.07)**2)), tail = sqrt(max(0, 1 - max(0, (.05 - t)/.05)**2))
  const saddle = smooth((t - SADDLE[0])/.012)*smooth((SADDLE[1] - t)/.012)
  return .0262*(.72 + .28*smooth(t/.3))*(1 - .16*smooth((t - .78)/.2))*max(.02, min(head, tail))*(1 + .13*saddle)
}

/** Where the worm lies: a line by metres from the tail, at a time from 0 to 1. */
function path(pose, long, motion, time) {
  const r = .0262*long, w = TAU*time
  if (pose === 'hanging') {
    // Over a finger: the middle on top and both ends down.
    const R = .009, swing = motion ? 1 : 0
    return s => {
      const d = s - long*.52, a = min(PI/2, Math.abs(d)/R), side = Math.sign(d) || 1, down = max(0, Math.abs(d) - R*PI/2), q = down/long
      const sway = swing*(sin(w + side)*q*.6 + sin(2*w + 9*q + side*2)*q*.35)*long*.5
      return [.0025*sin(q*9 + side) + sway*.8, -r - R*(1 - cos(a)) - down + .12*sway*side, side*(R*sin(a) - .002*q) + sway*.5]
    }
  }
  const bend = pose === 'straight' ? .15 : 1
  const wave = s => {
    const t = s/long
    const a = motion === 'Wriggle' ? .95 + .5*sin(w) : 1, p = motion === 'Wriggle' ? .8*sin(w + .6) : 0
    return [bend*long*(.1*a*sin(5.2*t + .4 + p) + .035*sin(11*t + 2*p)) - bend*long*.05, 0, s - long/2 - (1 - a)*long*.05]
  }
  // A bent worm is no longer than a straight one.
  let real = 0
  for (let i = 0, last = wave(0); i < 48; i++) { const next = wave(long*(i + 1)/48); real += hypot(...next.map((v, k) => v - last[k])); last = next }
  const ground = s => wave(s).map(v => v*long/real)
  if (motion !== 'Burrow') return ground
  // Head first down a hole just ahead of it. The rest follows the same way.
  const R = .011, hole = long*1.04, gone = smooth(time*1.04 - .02)*(long*1.12 + R*PI/2)
  return s0 => {
    const s = s0 + gone + .0016*sin(3*w - 8*s0/long), a = min(PI/2, max(0, s - hole)/R), down = max(0, s - hole - R*PI/2), [x, , z] = ground(min(s, hole))
    return [x + .0012*sin(a + down*200)*(a > 0 ? 1 : 0), -R*(1 - cos(a)) - down, z + R*sin(a)]
  }
}

/** Frames along the line, and how stretched the worm is at each. */
function frames(line, long, count, motion, time) {
  const at = s => new Vector3(...line(s)), list = [], z = new Vector3(), last = new Vector3(), up = new Vector3(0, 1, 0), turn = new Quaternion(), e = long*.004
  for (let i = 0; i < count; i++) {
    const t = i/(count - 1)
    // A wave of short, thick parts runs back along it.
    const wave = motion === 'Crawl' || motion === 'Burrow' ? sin(TAU*(2*t + (motion === 'Burrow' ? 4 : 1)*time)) : 0
    const s = long*(t + .016*wave), squeeze = 1 + .1*(motion === 'Burrow' ? cos(TAU*(2*t + 4*time)) : motion ? cos(TAU*(2*t + time)) : 0)
    z.copy(at(s + e)).sub(at(s - e)).normalize()
    if (i) up.applyQuaternion(turn.setFromUnitVectors(last, z))
    up.addScaledVector(z, -up.dot(z)).normalize()
    last.copy(z)
    list.push({ p: at(s), q: new Quaternion().setFromRotationMatrix(new Matrix4().makeBasis(up.clone().cross(z), up, z)), k: squeeze })
  }
  return list
}

function geometry(long, { rings, sides, bones }, colour, seed) {
  const n = (rings + 1)*(sides + 1), position = new Float32Array(3*n), normal = position.slice(), rgb = position.slice(), index = [], skinIndex = new Uint16Array(4*n), skinWeight = new Float32Array(4*n), fine = rings > 60
  const base = new Color(colour), back = base.clone().multiply(new Color(.42, .3, .36)), belly = base.clone().lerp(new Color(0xd9a48c), .4), saddle = base.clone().lerp(new Color(0xd98f72), .6), c = new Color()
  for (let i = 0; i <= rings; i++) {
    // More rows where the ends round off.
    const u = i/rings, t = fine ? u : u - .05*sin(TAU*u)*.9, e = 1e-3, slope = (girth(min(1, t + e)) - girth(max(0, t - e)))/(min(1, t + e) - max(0, t - e))
    const on = smooth((t - SADDLE[0])/.012)*smooth((SADDLE[1] - t)/.012), ringed = fine ? (i % 2 ? 1 : -1)*(1 - .75*on) : 0
    const r = girth(t)*long*(1 + .017*ringed), flat = 1 - .16*(1 - smooth(t/.3)) - .05
    for (let j = 0; j <= sides; j++) {
      const k = i*(sides + 1) + j, a = TAU*(j % sides)/sides + PI/2, x = cos(a), y = sin(a)
      position.set([r*x, r*y*flat, (t - .5)*long], 3*k)
      const nx = x, ny = y/flat, l = sqrt(nx*nx + ny*ny + slope*slope)
      normal.set(i === 0 ? [0, 0, -1] : i === rings ? [0, 0, 1] : [nx/l, ny/l, -slope/l], 3*k)
      // Dark and purplish along the back toward the head, with the vessel showing through.
      const top = smooth(.5 + .75*y), head = smooth((t - .45)/.5)
      c.copy(belly).lerp(base, smooth(.45 + .8*y)).lerp(back, top*(.3 + .6*head)).lerp(saddle, .85*on*(.55 + .45*(1 - top*.4)))
      const round = TAU*(j % sides)/sides, off = min(round, TAU - round)/.16
      c.multiplyScalar((1 - .3*exp(-off*off)*(1 - on)*(1 - .5*head))*(1 + .09*noise(t*26, x*2 + seed, y*2))*(fine ? 1 + .05*ringed : 1))
      rgb.set(c.toArray(), 3*k)
      const b = min(bones - 1.0001, t*(bones - 1)), f = Math.floor(b)
      skinIndex.set([f + 1, b - f < 1e-6 ? 0 : f + 2, 0, 0], 4*k)
      skinWeight.set(b - f < 1e-6 ? [1, 0, 0, 0] : [1 - (b - f), b - f, 0, 0], 4*k)
      if (i < rings && j < sides) { const d = k + sides + 1; if (i) index.push(k, k + 1, d); if (i < rings - 1) index.push(k + 1, d + 1, d) }
    }
  }
  // The ends close at one point each.
  const g = new BufferGeometry()
  for (const j of Array(sides + 1).keys()) for (const i of [0, rings]) { const k = 3*(i*(sides + 1) + j); position[k] = 0; position[k + 1] = 0 }
  for (let j = 0; j < sides; j++) { index.push(j, sides + 1 + j + 1, sides + 1 + j); const d = rings*(sides + 1) + j, k = d - sides - 1; index.push(k, k + 1, d) }
  for (const [name, list, size] of [['position', position, 3], ['normal', normal, 3], ['color', rgb, 3], ['skinIndex', skinIndex, 4], ['skinWeight', skinWeight, 4]]) g.setAttribute(name, new BufferAttribute(list, size))
  return g.setIndex(tidy(index, position))
}
function tidy(index, p) {
  const out = [], same = (a, b) => p[3*a] === p[3*b] && p[3*a + 1] === p[3*b + 1] && p[3*a + 2] === p[3*b + 2]
  for (let i = 0; i < index.length; i += 3) { const [a, b, c] = index.slice(i, i + 3); if (!same(a, b) && !same(b, c) && !same(c, a)) out.push(a, b, c) }
  return out
}

/**
 * An earthworm on a few bones. Returns root, mesh, bones and clips: Wriggle and Crawl loop on the spot and Burrow takes it
 * head first under Y=0. One that hangs over a finger has Wriggle alone, and places.finger is where it lies on it.
 */
export function earthworm({ length = .1, pose = 'lying', colour = '#a5624f', seed = 1, detail = 'full', ...unknown } = {}) {
  const extra = Object.keys(unknown)[0]
  if (extra) throw RangeError('Unknown option: ' + extra)
  if (!Number.isFinite(length) || length < .08 || length > .12) throw RangeError('Invalid length: ' + length)
  if (!poses.includes(pose)) throw RangeError('Invalid pose: ' + pose)
  if (!/^#[\da-f]{6}$/i.test(colour)) throw RangeError('Invalid colour: ' + colour)
  if (!Number.isInteger(seed) || seed < 0 || seed > 65535) throw RangeError('Invalid seed: ' + seed)
  if (!Object.hasOwn(levels, detail)) throw RangeError('Invalid detail: ' + detail)
  const level = levels[detail], root = new Group(), g = geometry(length, level, colour, seed)
  root.name = 'Earthworm'
  // A file needs one joint that carries the others.
  const carrier = new Bone()
  carrier.name = 'Carrier'
  root.add(carrier)
  const bones = Array.from({ length: level.bones }, (_, i) => { const b = new Bone(); b.name = 'Worm' + i; b.position.z = (i/(level.bones - 1) - .5)*length; carrier.add(b); return b })
  const mesh = new SkinnedMesh(g, new MeshStandardMaterial({ name: 'Worm', vertexColors: true, roughness: .3 }))
  mesh.name = 'Worm'
  root.add(mesh)
  root.updateMatrixWorld(true)
  mesh.bind(new Skeleton([carrier, ...bones]))
  // It rests on its belly, whatever its thickness there.
  const under = Array.from({ length: level.bones }, (_, i) => max(.35, girth(min(.97, max(.02, i/(level.bones - 1))))/.0262)*.0262*.9*length)
  if (pose === 'hanging') under.fill(0)
  const sample = (motion, time) => frames(path(pose, length, motion, time), length, level.bones, motion, time).map((f, i) => { f.p.y += under[i]*(pose === 'hanging' ? 1 : f.k); return f })
  const clip = (name, duration, steps) => {
    const times = Array.from({ length: steps + 1 }, (_, i) => duration*i/steps), rows = times.map((_, i) => sample(name, i/steps))
    return new AnimationClip(name, duration, bones.flatMap((b, i) => [
      new VectorKeyframeTrack(b.name + '.position', times, rows.flatMap(r => r[i].p.toArray())),
      new QuaternionKeyframeTrack(b.name + '.quaternion', times, rows.flatMap((r, k) => { const q = r[i].q; if (k && q.dot(rows[k - 1][i].q) < 0) q.set(-q.x, -q.y, -q.z, -q.w); return q.toArray() })),
      new VectorKeyframeTrack(b.name + '.scale', times, rows.flatMap(r => [r[i].k, r[i].k, 1]))
    ]))
  }
  const lie = () => {
    for (const [i, { p, q }] of sample(null, 0).entries()) { bones[i].position.copy(p); bones[i].quaternion.copy(q) }
    root.updateMatrixWorld(true)
  }
  lie()
  let low = Infinity
  for (let i = 0; i < g.attributes.position.count; i++) low = min(low, mesh.getVertexPosition(i, new Vector3()).y)
  for (const i of under.keys()) under[i] = (pose === 'hanging' ? 0 : under[i]) - low
  lie()
  const clips = pose === 'hanging' ? [clip('Wriggle', 2.4, 16)] : [clip('Wriggle', 3.2, 16), clip('Crawl', 1.8, 12), clip('Burrow', 6, 48)]
  root.animations = clips
  mesh.computeBoundingSphere()
  // Room for every motion, so that it is not left out of view too early.
  mesh.boundingSphere.radius = length*1.3
  // Where a finger goes, under the bend of a hanging one.
  const places = pose === 'hanging' ? { finger: [0, under[0] - .0524*length, 0] } : {}
  root.userData.places = places
  return { root, mesh, bones, clips, places }
}
