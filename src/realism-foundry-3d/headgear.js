import { DoubleSide, Vector3 } from 'three'
import { lashes, shutLines } from './face-detail.js'
import { hit, hull } from './hats.js'
import { Form, jitter } from './patches.js'
import { mapped } from './steps.js'

// Glasses and headphones for people.js, fitted to the drawn head. Everything here is in
// the head's own millimetres round the middle of the eyes: across, up and forward.

const { abs, atan2, cos, hypot, max, min, sign, sin, sqrt, PI } = Math
const tau = 2*PI, clamp = (x, a = 0, b = 1) => min(b, max(a, x)), mix = (a, b, t) => a + (b - a)*t
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const V = (x, y, z) => new Vector3(x, y, z)

/** The look of each frame colour: its colour and whether it is bare metal. */
export const frameColours = {
  black: [0x191a1d], tortoise: [0x5a2f16], navy: [0x22304f], burgundy: [0x571c28], crystal: [0xc9cdc9], gold: [0xd9ae62, true], silver: [0xb9bec2, true]
}
export const headphoneColours = { black: 0x222428, white: 0xdedcd5, silver: 0x9ea3a8, navy: 0x26324c, red: 0x9c2f2a }
/**
 * rx, hy: half the lens across and up. out: how far the lens lies outside the pupil. tube: half the rim
 * seen from the front and from the side. arm: half the arm's thickness and height. attach: where the arm
 * and the bridge leave the rim, in radians from the temple.
 */
const frames = {
  round: { rx: 21.5, hy: 20.5, power: 2, out: 3.6, tube: [1.05, 1.2], arm: [.75, .85], sleeve: true, attach: [.42, 2.72], lift: 2.5 },
  square: { rx: 24, hy: 17, power: 3.4, out: 5, tube: [1.9, 1.7], arm: [1.25, 2.3], attach: [.5, 2.72], lift: 1 },
  aviator: { rx: 25, hy: 20, power: 2, out: 5.4, tube: [.75, .85], arm: [.7, .8], sleeve: true, attach: [.5, 2.85], lift: 1, drop: .3, tilt: .18, bar: 2.2 }
}
export const glassesShapes = ['none', ...Object.keys(frames)], headphoneShapes = ['none', 'over-ear', 'neck']

/**
 * A rounded bar along `path`. section(t) gives half its size along out and across it. out defaults to
 * the level direction square to the path. A closed path ends where it starts, an open one gets its ends.
 */
export function sweep(form, tint, path, sides, section, { closed, out, power = 2 } = {}) {
  const n = path.length, rows = closed ? n : n + 1
  const frame = path.map((p, i) => {
    const before = path[closed ? (i + n - 1) % n : max(0, i - 1)], after = path[closed ? (i + 1) % n : min(n - 1, i + 1)]
    const along = after.clone().sub(before).normalize(), a = out ? out(i).clone() : V(-along.z, 0, along.x)
    a.addScaledVector(along, -a.dot(along))
    if (a.lengthSq() < 1e-8) a.set(0, 1, 0).addScaledVector(along, -along.y)
    a.normalize()
    return [a, along.clone().cross(a)]
  })
  const bend = v => sign(v)*abs(v)**(2/power)
  form.patch(typeof tint === 'function' ? 0xffffff : tint, sides, rows, (u, v) => {
    const row = Math.round(v*rows), i = closed ? row % n : clamp(row - 1, 0, n - 1), end = !closed && (row === 0 || row === rows)
    const [a, b] = frame[i], [thick, wide] = end ? [0, 0] : section(closed ? i/n : i/(n - 1)), t = tau*u, p = path[i]
    const x = thick*bend(cos(t)), y = wide*bend(sin(t))
    return [p.x + a.x*x + b.x*y, p.y + a.y*x + b.y*y, p.z + a.z*x + b.z*y]
  })
}

/** The drawn surface under `index` as triangles in the head's millimetres. */
export function surface(geometry, mm, index = geometry.index.array) {
  const p = geometry.attributes.position, at = new Float32Array(3*p.count), out = new Float32Array(3*index.length), q = V()
  for (let i = 0; i < p.count; i++) mm(p, i, q).toArray(at, 3*i)
  for (let i = 0; i < index.length; i++) for (let k = 0; k < 3; k++) out[3*i + k] = at[3*index[i] + k]
  return out
}
/** The triangles that touch a box, for quicker rays. */
export function within(triangles, low, high) {
  const kept = []
  for (let t = 0; t < triangles.length; t += 9) {
    if ([0, 1, 2].every(k => max(triangles[t+k], triangles[t+3+k], triangles[t+6+k]) >= low[k] && min(triangles[t+k], triangles[t+3+k], triangles[t+6+k]) <= high[k])) for (let k = 0; k < 9; k++) kept.push(triangles[t+k])
  }
  return kept
}

/** The skin and clothes that a necklace or a band can touch. */
export const torsoParts = ['Skin', 'Shirt', 'Tailoring', 'Chest', 'SportsTop', 'Shoulders', 'Tie']
/** The triangles of these parts that touch a box, in the figure's millimetres. */
export function* partsWithin(root, names, skinIndex, low, high, spent) {
  const kept = []
  for (const name of names) {
    if (spent()) yield
    const g = root.getObjectByName(name)?.geometry
    if (!g) continue
    const all = surface(g, (p, i, q) => q.fromBufferAttribute(p, i).multiplyScalar(1000), name === 'Skin' && skinIndex || undefined)
    if (spent()) yield
    for (const v of within(all, low, high)) kept.push(v)
  }
  return new Float32Array(kept)
}

// The outline of a lens at `a` round it, from the temple upward: outward from its middle and up.
function outline({ rx, hy, power, drop = 0, tilt = 0 }, a, less = 0) {
  const c = cos(a), s = sin(a), low = max(0, -s), bend = v => sign(v)*abs(v)**(2/power)
  // The teardrop of Lunden's aviator hangs toward the temple.
  return [(bend(c) + tilt*low*low)*(rx - less), bend(s)*(hy - less)*(1 - tilt*max(0, s) + drop*low) - c*hy*tilt*.5]
}

/**
 * Glasses that rest on the sides of this nose and on the tops of these ears. The front stands clear of the
 * brows, the cheeks and the lashes, with the eyes open or shut, so a blink never moves them.
 */
function* glasses({ skin, brows, strap, eye, lines, ears }, o, low, spent) {
  const shape = frames[o.glasses], size = clamp(eye.middle/28.8, .9, 1.1), kind = { ...shape, rx: shape.rx*size, hy: shape.hy*size }, { tube, arm } = kind
  const centre = eye.middle + kind.out*size, drop = -2.5*size, form = new Form(), glass = new Form()
  const [tint] = frameColours[o.glassesColour], paint = tint
  // The front leans in at the cheeks and wraps a little round the face.
  let front = 0
  const place = (side, x, y, z = 0) => V(side*x, y, front + z + .13*(y - drop) - x*x/620)
  const rim = (side, a, less = 0, z = 0) => { const [u, v] = outline(kind, a, less); return place(side, centre + u, drop + v, z) }

  const face = within(skin, [-70, -42, -5], [70, 34, 80]), ahead = V(0, 0, -1)
  const skinAt = (x, y) => 200 - hit(face, V(x, y, 200), ahead)
  const [foot, ridge] = kind.attach, count = low ? 16 : 36, outer = centre + outline(kind, foot)[0]
  for (let i = 0; i < count; i++) for (const less of [-tube[0], tube[0]]) {
    if (spent()) yield
    const p = rim(1, tau*i/count, less, -tube[1])
    front = max(front, front + skinAt(p.x, p.y) + .8 - p.z)
  }
  // The bridge clears the root of the nose, and the lenses the lashes at every stage of a blink.
  const crest = rim(1, ridge).y + kind.lift
  for (const y of [crest - tube[0] - 1, crest, crest + tube[0] + 1]) front = max(front, front + skinAt(0, y) + .8 - (place(1, 0, y).z - tube[1]))
  for (const p of brows) if (abs(abs(p.x) - centre) < kind.rx + 2 && p.y < drop + kind.hy + 1) front = max(front, front + p.z + .2 - (place(1, abs(p.x), p.y).z - tube[1]))
  for (const side of [1, -1]) for (const blink of [0, .5, 1]) {
    const { position } = lashes(shutLines(lines[side], blink), blink, side > 0 ? 40 : 60)
    for (let i = 0; i < position.length; i += 3) front = max(front, front + position[i+2] + 1.2 - (place(1, eye.middle + position[i]*eye.across, position[i+1]*eye.up).z - .4))
  }

  if (spent()) yield
  const steps = low ? 16 : o.glasses === 'square' ? 56 : 44, sides = low ? 4 : 8, ends = o.glasses === 'square' ? 3 : 2
  const inwards = side => { const middle = place(side, centre, drop); return path => i => path[i].clone().sub(middle).setZ(0) }
  for (const side of [1, -1]) {
    const path = Array.from({ length: steps }, (_, i) => rim(side, tau*i/steps))
    sweep(form, paint, path, sides, () => tube, { closed: true, out: inwards(side)(path), power: ends })
    const rings = low ? [1, 0] : [1, .7, .35, 0]
    glass.patch(0xffffff, low ? 16 : 32, rings.length - 1, (u, v) => {
      const r = rings[Math.round(v*(rings.length - 1))], a = side*tau*u, [x, y] = outline(kind, a, .3)
      return place(side, centre + x*r, drop + y*r, 1.6*(1 - r*r) - .2).toArray()
    })
  }
  const arch = (a, lift, bow) => {
    const from = rim(1, a), n = low ? 4 : 10
    return Array.from({ length: n + 1 }, (_, i) => { const t = 2*i/n - 1, p = place(1, abs(t)*from.x, from.y + lift*(1 - t*t), bow*(1 - t*t)); return V(-t*from.x, p.y, p.z) })
  }
  const level = () => V(0, 0, 1)
  sweep(form, paint, arch(ridge, kind.lift, .6), sides, () => [tube[1], tube[0]*(o.glasses === 'square' ? 1.25 : 1)], { out: level, power: ends })
  if (kind.bar) sweep(form, paint, arch(2.1, kind.bar, .4), sides, () => [tube[1], tube[0]], { out: level })

  for (const side of [1, -1]) {
    if (spent()) yield
    // A pad lies flat on the nose, a little behind the front.
    // Only the nose counts here, since the corner of the eye beside it moves in a blink.
    const flank = within(skin, side > 0 ? [0, -30, -5] : [-15, -30, -5], side > 0 ? [15, 14, 80] : [0, 14, 80]), across = V(-side, 0, 0), y = -8*size
    let at, z = place(side, 12, y).z - 6.5
    for (let deep = 0; deep < 14 && !at; deep++, z--) { const far = hit(flank, V(side*24, y, z), across); if (far > 5 && far < 21) at = V(side*(24 - far), y, z) }
    const near = [[0, 2.5], [0, -2.5], [2.5, 0]].map(([up, back]) => { const far = hit(flank, V(side*24, y + up, at.z + back), across); return V(side*(24 - (Number.isFinite(far) ? far : 24 - abs(at.x))), y + up, at.z + back) })
    const normal = near[0].clone().sub(near[1]).cross(near[2].clone().sub(at)).normalize()
    if (normal.x*side < 0) normal.negate()
    const long = V(0, 1, 0).addScaledVector(normal, -normal.y).normalize(), wide = normal.clone().cross(long), half = [1.1, 3.1*size, 5.2*size]
    const inwardsAt = normal.clone().negate(), point = (a, b, c) => at.clone().addScaledVector(normal, a).addScaledVector(wide, b).addScaledVector(long, c)
    // Out until all of it touches the skin from outside.
    let lift = -Infinity
    for (let i = 0; i < 24; i++) for (const r of [0, .5, .9]) {
      const b = r*half[1]*cos(tau*i/24), c = r*half[2]*sin(tau*i/24), away = 12 - hit(flank, point(12, b, c), inwardsAt)
      lift = max(lift, away + half[0]*sqrt(1 - r*r))
    }
    at.addScaledVector(normal, lift + .13)
    form.patch(frameColours[o.glassesColour][1] ? 0xd8d6cf : paint, low ? 6 : 14, low ? 3 : 6, (u, v) => {
      const t = tau*u, q = PI*(v - .5), around = low ? .999 : 1
      return point(half[0]*cos(q)*cos(t)*around, half[1]*cos(q)*sin(t)*-1, half[2]*sin(q)).toArray()
    })
    const from = rim(side, 3.35, 0, -tube[1]*.6), to = point(half[0]*(o.glasses === 'square' ? 1.5 : .6), 0, 0), bent = from.clone().lerp(to, .5).add(V(side*.8, .6, -.8))
    sweep(form, paint, [from, bent, to], low ? 3 : 6, () => o.glasses === 'square' ? [1.2, 1.5] : [.45, .45])

    yield* armOf(side)
  }
  return { form, glass, metal: Boolean(frameColours[o.glassesColour][1]) }

  // The arm runs beside the temple to the top of the ear, rests on it and bends down behind it.
  function* armOf(side) {
    if (spent()) yield
    const box = side > 0 ? [[36, -60, -160], [110, 50, 40]] : [[-110, -60, -160], [-36, 50, 40]], beside = within(skin, ...box), over = strap ? within(strap, ...box) : []
    const inward = V(-side, 0, 0), outward = V(side, 0, 0), down = V(0, -1, 0)
    const reach = (y, z) => max(...[beside, over].map(t => 140 - min(140, hit(t, V(side*140, y, z), inward))))
    const tip = kind.sleeve ? [1.4, 2] : [1.3, 2.7], air = .5
    const ear = ears.filter(p => p.x*side > 0), high = max(...ear.map(p => p.y)), fore = max(...ear.map(p => p.z)) + 8, aft = min(...ear.map(p => p.z))
    let skull = 0
    for (let z = fore; z >= aft; z -= 3) for (let y = high + 4; y <= high + 16; y += 3) skull = max(skull, reach(y, z))
    const x = skull + tip[0] + air
    // How high the ear stands under the arm.
    const top = z => max(...[-1, 0, 1].map(k => high + 9 - min(90, hit(beside, V(side*(x + k*tip[0]), high + 9, z), down))))
    if (spent()) yield
    let rest = -Infinity, crest = fore
    for (let z = fore; z >= aft; z--) { const y = top(z); if (y > rest) { rest = y; crest = z } }
    let back = aft - 6
    while (back < crest && top(back) < rest - 5) back++
    back--
    const y = rest + tip[1] + .03
    const start = rim(side, foot, 0, 0), corner = V(0, start.y + .5, 0)
    const heightAt = z => mix(corner.y, y, clamp((start.z - z)/(start.z - crest)))
    // Taut round whatever it passes: the temple, and the elastic of a paper hat.
    const need = [], tall = max(arm[1], .8)
    for (let z = start.z - 9; z > crest + 12; z -= .8) { if (spent()) yield; need.push([z, max(...[-tall, 0, tall].map(k => reach(heightAt(z) + k, z))) + arm[0] + air]) }
    corner.x = max(outer + 2.6, need[0][1])
    corner.z = place(side, corner.x, corner.y).z - .4
    const ends = [[corner.z - 4, corner.x], [crest + 6, x]], taut = hull([...ends, ...need.filter(([z]) => z < corner.z - 4.5)].flatMap(([z, r]) => [[z, r], [z, 0]])).filter(p => p[1] > 1).sort((p, q) => q[0] - p[0])
    const xAt = z => { const i = clamp(taut.findIndex(p => p[0] <= z + 1e-6), 1, taut.length - 1), [a, b] = [taut[i-1], taut[i]]; return mix(a[1], b[1], clamp((a[0] - z)/(a[0] - b[0]))) }
    const path = []
    // Out from the rim, round the hinge and back.
    const bends = low ? [0, .5, 1] : [0, .15, .35, .5, .65, .85, 1], turnTo = V(side*xAt(corner.z - 6), corner.y, corner.z - 6), mid = V(side*corner.x, corner.y, corner.z)
    path.push(start)
    const from = start.clone().lerp(mid, .35)
    for (const t of bends) path.push(from.clone().multiplyScalar((1-t)**2).addScaledVector(mid, 2*t*(1-t)).addScaledVector(turnTo, t*t))
    const level = low ? 4 : 12
    for (let i = 1; i <= level; i++) { const z = mix(turnTo.z, crest + 6, i/level); path.push(V(side*xAt(z), heightAt(z), z)) }
    path.push(V(side*x, y, crest), V(side*x, y, (crest + back)/2))
    // Behind the ear it follows the skull, never the ear.
    const n = low ? 4 : 9, long = 40*size
    for (let i = 0; i <= n; i++) {
      if (spent()) yield
      const t = i/n, turn = 48*PI/180, s = long*t, bend = ease(t, 0, .35), z = back - s*mix(.9, cos(turn), bend), h = y - s*sin(turn)*mix(.35, 1, bend)
      const from = 40, bone = max(...[-tip[1], 0, tip[1]].map(k => from + min(45, hit(beside, V(side*from, h + k, z), outward))))
      path.push(V(side*mix(x, bone + tip[0] + air, ease(t, 0, .4)), h, z))
    }
    const last = path.length - 1, sleeve = last - n - 3
    sweep(form, paint, path, low ? 4 : 8, t => {
      const i = Math.round(t*last)
      if (kind.sleeve) return i > sleeve ? tip.map(v => v*(i === last ? .7 : 1)) : i === sleeve ? [1, 1.3] : arm
      return i <= 1 ? [tube[1], arm[1]] : [mix(arm[0], tip[0], ease(i, sleeve - 4, sleeve)), i === last ? 1.8 : mix(arm[1], tip[1], ease(i, sleeve - 4, sleeve))]
    }, { power: kind.sleeve ? 2 : 3 })
  }
}

/**
 * Headphones over the ears: soft rings that follow the head round each ear, and a band that
 * lies taut over the hair. Presses the hair under them flat, as the real thing does.
 */
function* headphones({ skin, hair, press, ears }, o, low, spent) {
  const form = new Form(), colour = headphoneColours[o.headphonesColour], soft = o.headphonesColour === 'white' ? 0xb9b6ad : 0x2b2b2d, metal = 0x8d9296
  const cups = yield* mapped([1, -1], side => {
    const mine = ears.filter(p => p.x*side > 0), least = [1, 2].map(k => min(...mine.map(p => p.getComponent(k)))), most = [1, 2].map(k => max(...mine.map(p => p.getComponent(k))))
    const beside = within(skin, side > 0 ? [35, -100, -165] : [-150, -100, -165], side > 0 ? [150, 70, 5] : [-35, 70, 5])
    const y = (least[0] + most[0])/2, z = (least[1] + most[1])/2, hole = [max(20, (most[1] - least[1])/2 + 2), max(27, (most[0] - least[0])/2 + 2)], ring = hole.map(v => v + 16)
    const inward = V(-side, 0, 0), reach = (y, z) => 140 - min(140, hit(beside, V(side*140, y, z), inward))
    // The cup leans with the side of the head.
    let up = 0, on = 0, sum = 0, uu = 0, vv = 0
    const around = Array.from({ length: 16 }, (_, i) => { const u = (ring[0] - 8)*cos(tau*i/16), v = (ring[1] - 8)*sin(tau*i/16); return [u, v, reach(y + v, z + u)] })
    for (const [u, v, r] of around) { up += v*r; on += u*r; sum += r/16; uu += u*u; vv += v*v }
    const lean = clamp(up/vv, -.28, .28), yaw = clamp(on/uu, -.2, .2), out = V(side, -lean, -yaw).normalize()
    const high = V(0, 1, 0).addScaledVector(out, -out.y).normalize(), fore = high.clone().cross(out).multiplyScalar(-side)
    const middle = V(side*sum, y, z), at = (u, v, d) => middle.clone().addScaledVector(fore, u).addScaledVector(high, v).addScaledVector(out, d)
    const back = out.clone().negate(), depth = (u, v) => 80 - min(130, hit(beside, at(u, v, 80), back))
    // Foam at least 11 mm thick, and the ear clear of the cup.
    let face = -Infinity
    for (let i = 0; i < 24; i++) face = max(face, depth((ring[0] - 8)*cos(tau*i/24), (ring[1] - 8)*sin(tau*i/24)) + 11)
    for (const p of mine) face = max(face, p.clone().sub(middle).dot(out) + 2.5)
    middle.addScaledVector(out, face)
    return { side, hole, ring, middle, out, high, fore, at, depth }
  }, spent)

  // The hair under a ring lies flat, and rises again round it.
  const rel = V()
  for (const { hole, ring, middle, out, high, fore, depth } of cups) {
    const span = 1.75, cells = 28, grid = new Map(), floor = (u, v) => {
      const a = (u/ring[0]/span + 1)/2*cells, b = (v/ring[1]/span + 1)/2*cells, i = Math.floor(a), j = Math.floor(b)
      const cell = (i, j) => { const key = i*100 + j; if (!grid.has(key)) grid.set(key, depth((2*i/cells - 1)*span*ring[0], (2*j/cells - 1)*span*ring[1])); return grid.get(key) }
      return mix(mix(cell(i, j), cell(i+1, j), a-i), mix(cell(i, j+1), cell(i+1, j+1), a-i), b-j)
    }
    yield* press(p => {
      rel.copy(p).sub(middle)
      const u = rel.dot(fore), v = rel.dot(high), d = rel.dot(out), q = hypot(u/ring[0], v/ring[1])
      if (q >= span || d < -60) return
      const skin = floor(u, v), flat = hypot(u/hole[0], v/hole[1]) < .95 ? max(skin + .6, min(-3, d)) : skin + .7
      if (d > flat) p.addScaledVector(out, (flat - d)*(1 - ease(q, 1.06, span)))
    })
  }

  const round = low ? 14 : 36
  for (const { side, hole, ring, at, depth } of cups) {
    if (spent()) yield
    const lay = (u, across, d) => { const a = -side*tau*u; return at(across[0]*cos(a), across[1]*sin(a), d).toArray() }
    // The foam stops where the head falls away too far, behind the jaw.
    const ends = Array.from({ length: round + 1 }, (_, i) => [2.5, 8, 13.5].map(w => { const a = -side*tau*(i % round)/round; return max(-34, depth((hole[0] + w)*cos(a), (hole[1] + w)*sin(a)) - .5) }))
    const rows = [
      [16, u => mix(ends[u][2], 0, .22)], [16.6, u => mix(ends[u][2], 0, .6)], [15, () => -.8], [13, () => 0], [3, () => 0], [.6, () => -1.5], [0, u => mix(ends[u][0], 0, .5)],
      [.5, u => mix(ends[u][0], 0, .18)], [2.5, u => ends[u][0]], [8, u => ends[u][1]], [13.5, u => ends[u][2]], [16, u => mix(ends[u][2], 0, .22)]
    ]
    form.patch(soft, round, rows.length - 1, (u, v) => { const [w, d] = rows[Math.round(v*(rows.length - 1))]; return lay(u, hole.map(r => r + w), d(Math.round(u*round))) })
    // The cloth over the speaker, then the shell with a seam round it.
    const cloth = low ? [0, 1] : [0, .5, 1]
    form.patch(0x17181a, round, cloth.length - 1, (u, v) => lay(u, hole.map(r => (r + 1.5)*cloth[Math.round(v*(cloth.length - 1))]), -.6))
    const shell = [[.90, -.2, 1], [.97, 1.2, 1], [.98, 4.6, 1], [.955, 5.1, .45], [.955, 5.7, .45], [.975, 6.2, 1], [.95, 10.5, 1], [.87, 13.6, 1], [.72, 15.2, 1.02], [.66, 15.1, .8], [.4, 15.5, .95], [0, 15.8, .95]].filter((_, i) => !low || [0, 2, 6, 8, 11].includes(i))
    form.patch(colour, round, shell.length - 1, (u, v) => { const [r, d, shade] = shell[Math.round(v*(shell.length - 1))]; return [...lay(u, ring.map(w => w*r), d), shade] })
  }

  if (spent()) yield
  // The band stands on the cups. It tilts to the place where the hair is lowest, in front of a bun or a tail.
  const base = cups[0].middle.clone().add(cups[1].middle).multiplyScalar(.5), roof = within(skin, [-110, 0, -190], [110, 200, 60]), locks = hair ? within(hair, [-140, 20, -220], [140, 260, 80]) : []
  const cut = function* (lean) {
    const up = V(0, cos(lean), sin(lean)), way = V(), wide = V(0, -sin(lean), cos(lean)), found = []
    let above = 0
    for (let k = 0; k <= 20; k++) {
      if (spent()) yield
      const a = mix(35, 145, k/20)*PI/180
      way.set(cos(a), up.y*sin(a), up.z*sin(a))
      let scalp = 0, thick = 0
      for (const s of [-11, 0, 11]) {
        const from = base.clone().addScaledVector(wide, s).addScaledVector(way, 330), back = way.clone().negate(), bone = 330 - min(330, hit(roof, from, back))
        scalp = max(scalp, bone)
        if (locks.length) thick = max(thick, 330 - min(330, hit(locks, from, back)) - bone)
      }
      above += max(0, thick - 12)/21
      found.push([cos(a)*(scalp + clamp(thick, 0, 9) + .6), sin(a)*(scalp + clamp(thick, 0, 9) + .6)])
    }
    return { lean, up, wide, found, cost: above + 24*lean*lean }
  }
  const cuts = []
  for (const lean of hair ? [0, .14, .28, .42, .56, -.14, -.28] : [0]) cuts.push(yield* cut(lean))
  const { up, wide, found } = cuts.reduce((a, b) => b.cost < a.cost ? b : a)
  // Where the band enters each cup.
  const feet = cups.map(({ ring, middle, out }) => { const p = middle.clone().addScaledVector(out, 5.5).addScaledVector(up, ring[1]*.93).sub(base); return [p.x, p.dot(up)] })
  const ringed = hull([...feet, ...found]), first = ringed.findIndex(p => p === feet[0]), taut = [...ringed.slice(first), ...ringed.slice(0, first)]
  const path2 = taut.slice(0, taut.findIndex(p => p === feet[1]) + 1), far = [0]
  for (let i = 1; i < path2.length; i++) far.push(far[i-1] + hypot(path2[i][0] - path2[i-1][0], path2[i][1] - path2[i-1][1]))
  const links = low ? 16 : 48
  let line = Array.from({ length: links + 1 }, (_, i) => { const d = far.at(-1)*i/links, k = clamp(far.findIndex(x => x >= d - 1e-9), 1, far.length - 1), t = (d - far[k-1])/(far[k] - far[k-1]); return [mix(path2[k-1][0], path2[k][0], t), mix(path2[k-1][1], path2[k][1], t)] })
  const original = line
  for (let pass = 0; pass < (low ? 2 : 8); pass++) line = line.map((p, i) => i && i < links ? [0, 1].map(k => (line[i-1][k] + 2*p[k] + line[i+1][k])/4) : p)
  const normals = line.map((_, i) => { const a = line[max(0, i-1)], b = line[min(links, i+1)], n = hypot(b[0]-a[0], b[1]-a[1]); return [(b[1]-a[1])/n, -(b[0]-a[0])/n] })
  // Smoothing cuts the corners, so let it out again to clear the head everywhere.
  const slack = max(...line.map((p, i) => (original[i][0] - p[0])*normals[i][0] + (original[i][1] - p[1])*normals[i][1]))
  const thickPad = 3.2, lift = i => slack*ease(min(i, links - i)/links, 0, .12), padded = i => ease(min(i, links - i)/links, .24, .32)
  const lay = (i, d) => { const [x, h] = [0, 1].map(k => line[i][k] + normals[i][k]*(lift(i) + d)); return base.clone().add(V(x, 0, 0)).addScaledVector(up, h) }
  const out = i => V(normals[i][0], 0, 0).addScaledVector(up, normals[i][1])
  const inside = line.map((_, i) => { const p = lay(i, 0).sub(base); return [atan2(p.dot(up), p.x), hypot(p.x, p.dot(up))] })
  yield* press(p => {
    rel.copy(p).sub(base)
    const h = rel.dot(up), s = abs(rel.dot(wide)), r = hypot(rel.x, h), a = atan2(h, rel.x)
    if (h < 25 || s > 46) return
    const i = clamp(inside.findIndex(q => q[0] >= a), 1, links), t = clamp((a - inside[i-1][0])/(inside[i][0] - inside[i-1][0])), most = mix(inside[i-1][1], inside[i][1], t) - .4
    if (r > most) { const k = (most/r - 1)*(1 - ease(s, 14, 46)); p.x += rel.x*k; p.addScaledVector(up, h*k) }
  })
  if (spent()) yield
  // The pad over the crown, the covered band and the bare steel that slides into each cup.
  const some = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i), tops = some(Math.round(.24*links), links - Math.round(.24*links)), sides = low ? 6 : 10
  sweep(form, soft, tops.map(i => lay(i, thickPad*.5 + .1)), sides, t => { const k = ease(min(t, 1-t), 0, .1); return [mix(.6, thickPad*.5 + .1, k), mix(8, 12, k)] }, { out: i => out(tops[i]), power: 3 })
  const covered = some(Math.round(.13*links), links - Math.round(.13*links))
  sweep(form, colour, covered.map(i => lay(i, mix(1.5, thickPad + 1.4, padded(i)))), sides, t => { const k = ease(min(t, 1-t), 0, .3); return [1.5, mix(7.5, 13, k)] }, { out: i => out(covered[i]), power: 4 })
  for (const run of [some(0, covered[2]), some(covered.at(-3), links)]) sweep(form, metal, run.map(i => lay(i, 1.5)), low ? 4 : 8, () => [.8, 5], { out: i => out(run[i]), power: 4 })
  return form
}

/**
 * Puts glasses and headphones on a head from people.js before it takes its pose. eye and lines
 * describe the eyes, ears lists the vertices of both ears, and index picks the triangles of
 * the skin that will be drawn. Headphones press the Hair mesh where it lies under them.
 */
export function* dressEars(root, mesh, o, { eye, lines, eyeY, eyeZ, scale, ears, index }, spent) {
  const low = o.detail === 'low', origin = V(0, eyeY, eyeZ), geometry = name => root.getObjectByName(name)?.geometry
  const mm = (p, i, q) => q.fromBufferAttribute(p, i).divideScalar(scale).sub(origin).multiplyScalar(1000)
  const skin = surface(geometry('Skin'), mm, index)
  if (spent()) yield
  const put = function* (name, form, material) {
    const at = origin.toArray()
    for (let i = 0; i < form.position.length; i++) form.position[i] += at[i % 3]
    yield* mesh(name, form, material, undefined, scale)
  }
  const skinned = geometry('Skin').attributes.position, rims = ears.map(i => mm(skinned, i, V()))
  if (o.glasses !== 'none') {
    const hairs = geometry('Bristles')?.attributes.position, brows = []
    for (let i = 0; i < hairs?.count; i++) { const p = mm(hairs, i, V()); if (p.y > 5) brows.push(p) }
    const hat = geometry('Hat'), { form, glass, metal } = yield* glasses({ skin, brows, ears: rims, strap: hat && surface(hat, mm), eye, lines }, o, low, spent)
    if (o.glassesColour === 'tortoise') for (let i = 0; i < form.colours.length; i += 3) {
      // Amber and dark patches a few millimetres wide.
      const [x, y, z] = [0, 1, 2].map(k => Math.round(form.position[i+k]*1000/(k === 2 ? 5 : 3.2))), t = .35 + 1.5*jitter(x*7 + y*13 + z*29, 3)**1.6
      for (let k = 0; k < 3; k++) form.colours[i+k] *= t*(k ? 1 : 1.12)
    }
    yield* put('Glasses', form, metal ? { name: 'frame', metalness: 1, roughness: .28 } : { name: 'frame', roughness: .3 })
    const dark = o.lenses === 'dark'
    yield* put('Lenses', glass, { name: 'lenses', color: dark ? 0x14161a : 0xe4ecec, roughness: .06, transparent: true, opacity: dark ? .9 : .13, depthWrite: false, side: DoubleSide, vertexColors: false })
  }
  if (o.headphones === 'over-ear') {
    const locks = geometry('Hair'), p = V()
    const press = function* (move) {
      if (!locks) return
      const { position } = locks.attributes
      for (let i = 0; i < position.count; i++) {
        if (!(i & 63) && spent()) yield
        move(mm(position, i, p))
        p.multiplyScalar(.001).add(origin).multiplyScalar(scale)
        position.setXYZ(i, p.x, p.y, p.z)
      }
    }
    yield* put('Headphones', yield* headphones({ skin, hair: locks && surface(locks, mm), press, ears: rims }, o, low, spent), { name: 'headphones', roughness: .52 })
  }
}

/**
 * Headphones round the neck: a padded band behind the neck and over the collarbones,
 * with both cups resting flat on the upper chest, clear of collar, chin and hair.
 * Follows the upperChest bone.
 */
export function* dressNeckPhones(root, mesh, o, { joints, number, headScale, skinIndex, isChild }, spent) {
  if (spent()) yield
  const low = o.detail === 'low', s = o.height/1.75, hs = headScale, form = new Form()
  const colour = headphoneColours[o.headphonesColour], soft = o.headphonesColour === 'white' ? 0xb9b6ad : 0x2b2b2d, metal = 0x8d9296
  const neck = V(...joints[number('neck')]).multiplyScalar(1000), head = V(...joints[number('head')]).multiplyScalar(1000)
  const shW = (joints[number('leftUpperArm')][0] - joints[number('rightUpperArm')][0])*500
  const boxLow = [-260*s, neck.y - 260*s, neck.z - 220*s], boxHigh = [260*s, head.y + 40*s, neck.z + 240*s]
  const layers = [...torsoParts, 'Scarf']
  const necklace = isChild && o.necklace !== 'none'
  if (necklace) layers.push('Jewellery', 'Pearls')
  const skinTris = yield* partsWithin(root, ['Skin'], skinIndex, boxLow, boxHigh, spent), torso = yield* partsWithin(root, layers, skinIndex, boxLow, boxHigh, spent)

  // Lowest point of the chin and centre of the neck base.
  const sp = root.getObjectByName('Skin').geometry.attributes.position
  let chinY = neck.y + 12*s
  for (let i = 0; i < sp.count; i++) {
    if (!(i & 255) && spent()) yield
    const x = sp.getX(i)*1000, y = sp.getY(i)*1000, z = sp.getZ(i)*1000
    if (abs(x) < 60*s && y > neck.y - 12*s && y < head.y - 22*s && z > neck.z + 22*s) chinY = min(chinY, y)
  }
  const ahead = V(0, 0, -1), back = V(0, 0, 1)
  const fHit = hit(skinTris, V(0, neck.y - 10*s, neck.z + 220), ahead), bHit = hit(skinTris, V(0, neck.y - 10*s, neck.z - 220), back)
  const neckZ = Number.isFinite(fHit) && Number.isFinite(bHit) ? (neck.z + 220 - fHit + neck.z - 220 + bHit)/2 : neck.z

  // Both cups rest against the upper chest, well below the chin and clear of the collar.
  const hole = [17*hs, 22*hs], ring = [hole[0] + 12*hs, hole[1] + 12*hs]
  const cupX = clamp(.41*shW, 64*hs, 84*hs), cupY = min(neck.y - 90*s, chinY - 100*s)
  const cups = yield* mapped([-1, 1], side => {
    const near = within(torso, [side*cupX - ring[0] - 25, cupY - ring[1] - 25, neckZ - 60], [side*cupX + ring[0] + 25, cupY + ring[1] + 25, neckZ + 240])
    const zAt = (x, y) => neckZ + 240 - min(340, hit(near, V(x, y, neckZ + 240), ahead))
    let sum = 0, uu = 0, vv = 0, uz = 0, vz = 0, n = 0
    for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) {
      const u = i*ring[0]*.42, v = j*ring[1]*.42, z = zAt(side*cupX + u, cupY + v)
      if (z < neckZ - 80) continue
      sum += z; uu += u*u; vv += v*v; uz += u*z; vz += v*z; n++
    }
    const meanZ = n ? sum/n : neckZ + 80*s
    const gx = uu > 1 ? uz/uu : 0, gy = vv > 1 ? vz/vv : 0
    // Outward normal follows the chest slope, angled slightly outward so the cups sit naturally.
    const out = V(side*clamp(-side*gx, .16, .42), clamp(-gy, .04, .34), 1).normalize()
    const high = V(0, 1, 0).addScaledVector(out, -out.y).normalize()
    const right = high.clone().cross(out).normalize()
    const middle = V(side*cupX, cupY, meanZ)
    const at = (u, v, d) => middle.clone().addScaledVector(right, u).addScaledVector(high, v).addScaledVector(out, d)
    const into = out.clone().negate()
    // The cushion spans several rays. Allow for a narrow chain between samples.
    const depth = (u, v) => 120 + (necklace ? 2.5*hs : 0) - min(220, hit(near, at(u, v, 120), into))
    let face = -Infinity
    for (let i = 0; i < 24; i++) for (const f of [0, .5, .82, 1]) {
      face = max(face, depth(f*ring[0]*cos(tau*i/24), f*ring[1]*sin(tau*i/24)) + 11.5*hs)
    }
    middle.addScaledVector(out, face)
    return { side, hole, ring, middle, out, high, right, at, depth }
  }, spent)

  const round = low ? 14 : 36
  for (const { hole, ring, at, depth } of cups) {
    if (spent()) yield
    // right × high = -out, so a = +tau*u gives outward normals on foam and shell and inward on speaker cloth.
    const lay = (u, across, d) => { const a = tau*u; return at(across[0]*cos(a), across[1]*sin(a), d).toArray() }
    const ends = Array.from({ length: round + 1 }, (_, i) => [2*hs, 6.5*hs, 11*hs].map(w => {
      const a = tau*(i % round)/round
      return max(-11.5*hs, depth((hole[0] + w)*cos(a), (hole[1] + w)*sin(a)) + .8*hs)
    }))
    const rows = [
      [12*hs, u => mix(ends[u][2], 0, .25)], [12.5*hs, u => mix(ends[u][2], 0, .62)], [11.2*hs, () => -.6*hs],
      [9.5*hs, () => 0], [2.4*hs, () => 0], [.5*hs, () => -1.2*hs], [0, u => mix(ends[u][0], 0, .5)],
      [.4*hs, u => mix(ends[u][0], 0, .2)], [2*hs, u => ends[u][0]], [6.5*hs, u => ends[u][1]],
      [11*hs, u => ends[u][2]], [12*hs, u => mix(ends[u][2], 0, .25)]
    ]
    form.patch(soft, round, rows.length - 1, (u, v) => { const [w, d] = rows[Math.round(v*(rows.length - 1))]; return lay(u, hole.map(r => r + w), d(Math.round(u*round))) })
    const cloth = low ? [0, 1] : [0, .5, 1]
    form.patch(0x17181a, round, cloth.length - 1, (u, v) => lay(u, hole.map(r => (r + 1.2*hs)*cloth[Math.round(v*(cloth.length - 1))]), -.5*hs))
    const shell = [[.90, -.2, 1], [.97, 1.1, 1], [.98, 4.0, 1], [.955, 4.4, .45], [.955, 5.0, .45], [.975, 5.5, 1], [.95, 9.2, 1], [.87, 11.8, 1], [.72, 13.2, 1.02], [.66, 13.1, .8], [.4, 13.5, .95], [0, 13.8, .95]].filter((_, i) => !low || [0, 2, 6, 8, 11].includes(i))
    form.patch(colour, round, shell.length - 1, (u, v) => { const [r, d, shade] = shell[Math.round(v*(shell.length - 1))]; return [...lay(u, ring.map(w => w*r), d*hs), shade] })
  }

  // Band from right cup (-1) round the back of the neck (phi = 0) to left cup (+1).
  // Use star-shaped outward rays from `core` inside the upper chest so the band forms one
  // smooth springy arch around the neck and collar without flaring out onto the shoulders.
  const feet = cups.map(({ ring, middle, out, high }) => middle.clone().addScaledVector(out, 4.5*hs).addScaledVector(high, ring[1]*.92))
  const core = V(0, neck.y - 98*s, neckZ - 8*s)
  const phiOf = p => atan2(p.x, -(p.z - neckZ)), phiMax = max(abs(phiOf(feet[0])), abs(phiOf(feet[1])))
  const links = low ? 20 : 48, bandHalf = 10*hs, yBack = neck.y - 10*s
  const neckBand = within(torso, [-200*s, neck.y - 160*s, neckZ - 170*s], [200*s, head.y - 6*s, neckZ + 180*s])
  const reachHoriz = (phi, y) => {
    const dir = V(sin(phi), 0, -cos(phi)), o = V(0, y, neckZ).addScaledVector(dir, 220)
    return 220 - min(220, hit(neckBand, o, dir.clone().negate()))
  }
  let rSide = 60*hs, rBack = 54*hs
  for (const dy of [6*s, 14*s, 22*s]) {
    if (spent()) yield
    rSide = max(rSide, reachHoriz(PI/2, neck.y + dy), reachHoriz(-PI/2, neck.y + dy))
    rBack = max(rBack, reachHoriz(0, neck.y + dy))
  }
  rSide = clamp(rSide + 8*hs, 66*hs, 94*hs)
  rBack = clamp(rBack + 8*hs, 60*hs, 90*hs)

  const coreHit = (dir, span) => {
    const backDir = dir.clone().negate()
    const t1 = V(0, 1, 0).addScaledVector(dir, -dir.y)
    if (t1.lengthSq() < 1e-6) t1.set(1, 0, 0)
    t1.normalize()
    const t2 = dir.clone().cross(t1).normalize()
    let dMax = 0
    for (const [o1, o2] of [[0, 0], [span, 0], [-span, 0], [0, span*.6], [0, -span*.6], [span*.7, span*.4], [-span*.7, -span*.4]]) {
      const from = core.clone().addScaledVector(dir, 300).addScaledVector(t1, o1).addScaledVector(t2, o2)
      const h = hit(neckBand, from, backDir)
      if (h < 300) dMax = max(dMax, 300 - h)
    }
    return dMax
  }

  const dirs = [], rawD = [], endWeights = []
  const footD = [feet[0].distanceTo(core), feet[1].distanceTo(core)]
  for (let i = 0; i <= links; i++) {
    if (spent()) yield
    const t = i/links, phi = mix(-phiMax, phiMax, t), endBlend = ease(min(t, 1 - t), 0, .25)
    endWeights.push(endBlend)
    let guide
    if (i === 0) guide = feet[0].clone()
    else if (i === links) guide = feet[1].clone()
    else {
      const cp = cos(phi), sp2 = sin(phi), backW = ease(1 - abs(2*t - 1), 0, .78)
      const x = mix(feet[1].x*sign(sp2 || 1), sp2*rSide, endBlend)
      const z = mix(feet[1].z, neckZ - cp*(cp > 0 ? rBack : rSide*.95), endBlend)
      const y = mix(feet[1].y, yBack, backW)
      guide = V(x, y, z)
    }
    const dir = guide.clone().sub(core), gDist = dir.length()
    dir.divideScalar(gDist)
    dirs.push(dir)
    const surfD = i && i < links ? coreHit(dir, bandHalf*.85) + 4.5*hs : 0
    rawD.push(i === 0 ? footD[0] : i === links ? footD[1] : mix(footD[t < .5 ? 0 : 1], max(gDist, surfD), endBlend))
  }
  // Smooth the radial distances for a clean, springy headband arc while keeping the back snug to the neck/collar.
  let ds = [...rawD]
  for (let pass = 0; pass < (low ? 4 : 12); pass++) {
    ds = ds.map((d, i) => i && i < links ? max(rawD[i], (ds[i - 1] + 2*d + ds[i + 1])/4) : d)
  }
  const line = dirs.map((dir, i) => i === 0 ? feet[0].clone() : i === links ? feet[1].clone() : core.clone().addScaledVector(dir, ds[i]))

  const out = i => line[i].clone().sub(core).normalize()
  const thickPad = 2.8*hs, padded = i => ease(min(i, links - i)/links, .24, .34)
  const lay = (i, d) => line[i].clone().addScaledVector(out(i), d)
  const some = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i)
  const sides = low ? 6 : 10
  const tops = some(Math.round(.24*links), links - Math.round(.24*links))
  sweep(form, soft, tops.map(i => lay(i, thickPad*.5 + .1)), sides, t => { const k = ease(min(t, 1 - t), 0, .12); return [mix(.6, thickPad*.5 + .1, k), mix(7*hs, 10.5*hs, k)] }, { out: i => out(tops[i]), power: 3 })
  const covered = some(Math.round(.12*links), links - Math.round(.12*links))
  sweep(form, colour, covered.map(i => lay(i, mix(1.4*hs, thickPad + 1.3*hs, padded(i)))), sides, t => { const k = ease(min(t, 1 - t), 0, .3); return [1.4*hs, mix(6.5*hs, 11.5*hs, k)] }, { out: i => out(covered[i]), power: 4 })
  for (const run of [some(0, covered[2]), some(covered.at(-3), links)]) {
    sweep(form, metal, run.map(i => lay(i, 1.4*hs)), low ? 4 : 8, () => [.8*hs, 4.5*hs], { out: i => out(run[i]), power: 4 })
  }

  // Drape any hanging hair smoothly behind/outside the neckband and cups so no strand passes through them.
  const locks = root.getObjectByName('Hair')?.geometry
  if (locks) {
    const pos = locks.attributes.position, p = V(), d = V()
    // Measure the band's actual outermost horizontal radius vs azimuth phi directly from its vertices.
    const buckets = 36, maxR = new Float32Array(buckets), sumY = new Float32Array(buckets), cntY = new Float32Array(buckets)
    const binOf = phi => clamp(Math.floor((phi + phiMax)/(2*phiMax)*buckets), 0, buckets - 1)
    for (let i = 0; i < line.length; i++) {
      const k = binOf(phiOf(line[i]))
      sumY[k] += line[i].y; cntY[k]++
    }
    const cupCut = cupY + ring[1]*.5
    for (let i = 0; i < form.position.length; i += 3) {
      const vx = form.position[i]*1000, vy = form.position[i + 1]*1000, vz = form.position[i + 2]*1000
      if (vy < cupCut) continue
      const phi = atan2(vx, -(vz - neckZ))
      if (abs(phi) > phiMax + .05) continue
      const k = binOf(phi), r = hypot(vx, vz - neckZ)
      if (r > maxR[k]) maxR[k] = r
    }
    const bandAt = phi => {
      const k = binOf(phi)
      const r = max(maxR[k], maxR[max(0, k - 1)], maxR[min(buckets - 1, k + 1)])
      const y = cntY[k] ? sumY[k]/cntY[k] : yBack
      return { r: r || rBack + 12*hs, y }
    }
    // Check if hair is a compact tail/plait (narrow |x| behind neck) vs wide loose locks so a braid lifts intact.
    let tailCount = 0, wideCount = 0, tailNeed = 0
    for (let i = 0; i < pos.count; i++) {
      if (!(i & 63) && spent()) yield
      p.fromBufferAttribute(pos, i).multiplyScalar(1000)
      if (p.y < yBack + 24*hs && p.y > yBack - 40*hs && p.z < neckZ) {
        if (abs(p.x) < 46*s) {
          tailCount++
          const b = bandAt(phiOf(p)), r = hypot(p.x, p.z - neckZ)
          if (r < b.r + 3*hs) tailNeed = max(tailNeed, b.r + 3*hs - r)
        } else wideCount++
      }
    }
    const isTail = tailCount > 20 && wideCount < 10
    // On a child's shorter neck the band flares over the shoulders just below
    // the ears. Guide loose ends back over its rear edge instead of pushing
    // them sideways as far as the shoulder. Interpolate between band samples.
    const rear = x => {
      const step = x < 0 ? -1 : 1
      for (let i = links/2; i > 0 && i < links; i += step) {
        const a = line[i], b = line[i + step]
        if (b.x*step >= abs(x)) return mix(a.z, b.z, clamp((x - a.x)/(b.x - a.x)))
      }
      return neckZ
    }
    for (let i = 0; i < pos.count; i++) {
      if (!(i & 63) && spent()) yield
      p.fromBufferAttribute(pos, i).multiplyScalar(1000)
      if (p.y > neck.y + 105*s) continue
      const phi = phiOf(p)
      if (abs(phi) < phiMax + .22 && p.z < neckZ + 25*s) {
        const b = bandAt(phi), r = hypot(p.x, p.z - neckZ)
        // Gradual drape from the back of the head over the band and gently down the back (no horizontal ledge).
        const above = ease(b.y + 98*hs - p.y, 0, 76*hs)
        const below = 1 - .3*ease(b.y - 26*hs - p.y, 0, 150*hs)
        const env = above*below*(1 - ease(abs(phi), phiMax - .08, phiMax + .22))
        const radial = r > 1 ? V(p.x/r, 0, (p.z - neckZ)/r) : V(0, 0, -1)
        const push = isTail ? tailNeed*env : max(0, b.r + 5.5*hs - r)*env
        if (isChild && !isTail) {
          const drape = env*(1 - ease(p.z - neckZ, 0, 25*s))
          p.z -= max(0, p.z - rear(p.x) + 17*hs)*drape
          pos.setXYZ(i, p.x/1000, p.y/1000, p.z/1000)
        } else if (push > 0) {
          p.addScaledVector(radial, push)
          pos.setXYZ(i, p.x/1000, p.y/1000, p.z/1000)
        }
      }
      // Also keep hair clear of both chest cups.
      for (const { middle, out: cOut, high: cHigh, right: cRight, ring: cRing } of cups) {
        d.subVectors(p, middle)
        const u = d.dot(cRight)/cRing[0], v = d.dot(cHigh)/cRing[1], w = d.dot(cOut), q2 = hypot(u, v)
        if (q2 < 1.35 && w > -16*hs && w < 22*hs) {
          const push = (22*hs - w)*(1 - ease(q2, 1.0, 1.35))
          if (push > 0) {
            p.addScaledVector(cOut, push)
            pos.setXYZ(i, p.x/1000, p.y/1000, p.z/1000)
          }
        }
      }
    }
    locks.computeVertexNormals()
  }

  const uc = number('upperChest')
  yield* mesh('Headphones', form, { name: 'headphones', roughness: .52 }, () => [[uc, 0, 0, 0], [255, 0, 0, 0]], 1)
}
