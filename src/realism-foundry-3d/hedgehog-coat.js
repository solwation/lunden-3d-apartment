import { Color } from 'three'
import { random } from './fur.js'
import { noise } from './noise.js'
import { mapped, never } from './steps.js'
import { placed, solid } from './implicit.js'
import { rim } from './hedgehog-body.js'

// The spines and the fur of a hedgehog, and the colours of its skin, in centimetres.
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const { sin, cos, PI, hypot } = Math
const linear = hex => new Color(hex).toArray(), mix = (a, b, t) => a.map((v, i) => v + (b[i] - v)*t)
const unit = v => { const l = hypot(...v) || 1; return v.map(x => x/l) }
const dot = (a, b) => a[0]*b[0] + a[1]*b[1] + a[2]*b[2], cross = (a, b) => [a[1]*b[2] - a[2]*b[1], a[2]*b[0] - a[0]*b[2], a[0]*b[1] - a[1]*b[0]]
const colours = Object.fromEntries(Object.entries({
  fur: 0x7d6750, pale: 0xa89070, dark: 0x4a392c, belly: 0x86735a, skirt: 0x6d5946, under: 0x3a2e25, ear: 0x54443a, foot: 0x42352d, toe: 0x382d28, claw: 0x9a8871,
  nose: 0x161214, lid: 0x1d1613, mouth: 0x1f1210, pink: 0xe2a291, flush: 0xd17f72, bare: 0x77604f, cream: 0xd8c59c, band: 0x2f2219, tip: 0xb89f77, white: 0xf7f1e6
}).map(([name, hex]) => [name, linear(hex)]))

/** In steps: a function that tells where a point lies on the mantle: `t` from 0 on the back to 1 at the edge of the spines, and the heading round it. */
export function* mantleOf(b, spent) {
  const f = solid(b.parts), list = b.parts.map((_, i) => i), c = [0, b.mid, -1], turns = 96
  const skinAt = d => { let near = 0, far = 16; for (let i = 0; i < 22; i++) { const r = (near + far)/2; if (f(c[0] + d[0]*r, c[1] + d[1]*r, c[2] + d[2]*r, list) < 0) near = r; else far = r } return near }
  const edge = []
  for (let i = 0; i < turns; i++) {
    if (spent()) yield
    const phi = i/turns*2*PI
    let low = .1, high = PI*.95
    for (let k = 0; k < 14; k++) { const a = (low + high)/2, d = [sin(a)*sin(phi), cos(a), sin(a)*cos(phi)], r = skinAt(d); if (c[1] + d[1]*r > rim(b, c[2] + d[2]*r)) low = a; else high = a }
    edge.push(low)
  }
  return (x, y, z) => {
    const d = [x - c[0], y - c[1], z - c[2]], phi = Math.atan2(d[0], d[2]), at = (phi/(2*PI) + 1) % 1*turns, i = Math.floor(at), k = at - i
    return { t: Math.acos(clamp(d[1]/(hypot(...d) || 1), -1, 1))/(edge[i % turns]*(1 - k) + edge[(i + 1) % turns]*k), phi }
  }
}

/** In steps: points spread over the triangles that `dense` picks, as [triangle, position, normal]. None lies closer to another than `gap` allows. */
export function* scatter({ position, normal, index }, next, count, dense, gap = .72, spent = never) {
  const sums = [], faces = []
  let total = 0
  for (let i = 0; i < index.length; i += 3) {
    if (spent()) yield
    const [a, b, c] = [0, 1, 2].map(k => index.slice(i, i + 3)[k]*3), u = [0, 1, 2].map(k => position[b + k] - position[a + k]), v = [0, 1, 2].map(k => position[c + k] - position[a + k])
    const much = dense(i)
    if (much > 0) { total += hypot(...cross(u, v))/2*much; sums.push(total); faces.push(i) }
  }
  const out = [], near = gap*Math.sqrt(total/count), cells = new Map(), key = (x, y, z) => (x*4001 + y)*4001 + z
  for (let tries = 0; tries < count*9 && out.length < count; tries++) {
    if (spent()) yield
    const goal = next()*total
    let low = 0, high = sums.length - 1
    while (low < high) { const m = low + high >> 1; if (sums[m] < goal) low = m + 1; else high = m }
    const i = faces[low], r = Math.sqrt(next()), q = next(), w = [1 - r, r*(1 - q), r*q], p = [0, 0, 0], n = [0, 0, 0]
    for (let k = 0; k < 3; k++) for (let a = 0; a < 3; a++) { p[a] += position[3*index[i + k] + a]*w[k]; n[a] += normal[3*index[i + k] + a]*w[k] }
    if (gap) {
      const [x, y, z] = p.map(v => Math.floor(v/near) + 2000)
      let clear = true
      for (let g = 0; clear && g < 27; g++) for (const o of cells.get(key(x + g % 3 - 1, y + Math.floor(g/3) % 3 - 1, z + Math.floor(g/9) - 1)) ?? []) if (hypot(o[0] - p[0], o[1] - p[1], o[2] - p[2]) < near) { clear = false; break }
      if (!clear) continue
      const id = key(x, y, z)
      cells.has(id) ? cells.get(id).push(p) : cells.set(id, [p])
    }
    out.push([i, p, unit(n)])
  }
  return out
}

/** The colour of the skin and of the fur on it. */
export function painter(b) {
  const { head } = b, [, oy, oz] = head.o, { eye, H } = head, young = 1 - b.old, c = colours
  // The line between the lips, from the nose to the corner of the mouth.
  const [back, front] = [head.world([0, -1.2, 3.5]), head.world([0, -1.24, 5.5])], seam = (x, y, z) => {
    const k = (z - back[2])/(front[2] - back[2])
    return .68*(1 - ease(Math.abs(y - back[1] - (front[1] - back[1])*k), .04*H, .12*H))*ease(k, 0, .15)*(1 - ease(k, 1, 1.15))
  }
  return (x, y, z, region, t) => {
    const grain = .5*noise(x*1.1, y*1.1, z*1.1) + .5*noise(x*4, y*4, z*4 + 7), ax = Math.abs(x), far = hypot(ax - eye[0], y - eye[1], z - eye[2])
    if (region === 'nose') return mix(c.nose, c.flush, b.old ? young*.3 : .8)
    const ahead = (z - oz)/H
    let hue = mix(c.belly, c.skirt, ease(y, b.mid - 3.4, b.mid - 1.6))
    hue = mix(hue, c.fur, ease(z, oz - 2, oz + .5))
    // Darker from the eye to the nose, paler over the brow and on the cheek.
    hue = mix(hue, c.pale, ease(ahead, .2, 1.6)*(1 - ease(ahead, 2.6, 3.8))*.75)
    hue = mix(hue, c.dark, (ease(ahead, 2.9, 5.4)*(.35 + .5*ease(y, oy - 1.5*H, oy - .3*H)) + .5*(1 - ease(far, .5*H, 1.15*H))*ease(ahead, 2.4, 3.2))*clamp(b.old))
    if (region === 'ear') hue = mix(c.ear, c.fur, .3*ease(ahead, 1.2, 1.5))
    if (region === 'leg') hue = mix(hue, c.foot, 1 - ease(y, 1, 3))
    if (region === 'foot') hue = c.foot
    if (region === 'toe') hue = mix(c.toe, c.flush, .03)
    hue = hue.map(v => v*(1 + .16*grain))
    // Between the spines lies their own shade, so that no bare patch shows.
    if (t < 1) hue = mix(hue, mix(c.under, c.fur, .35 + .6*noise(x*5, y*5, z*5 + 3)), ease(1 - t, 0, .06))
    if (b.old < 1) {
      const skin = mix(mix(c.pink, c.flush, .35 + .3*grain + (region === 'toe' || region === 'ear' ? .5 : 0)), c.bare, clamp(b.old*1.25))
      hue = mix(hue, skin, 1 - b.old**.6)
    }
    if (region === 'claw') return mix(c.claw, c.pink, young*.8)
    if (region === 'jaw' || region === 'muzzle' || region === 'head') hue = mix(hue, mix(c.mouth, c.flush, .6*young), seam(x, y, z))
    // The rim of the lid, or the seam of one that has not opened.
    if (b.open) hue = mix(hue, c.lid, 1 - ease(far, head.R*.98, head.R*1.45))
    else hue = mix(hue, c.flush.map(v => v*.5), (1 - ease(Math.abs(y - eye[1] + .1*(z - eye[2])), .05, .16))*(1 - ease(far, head.R*.9, head.R*1.3)))
    return hue
  }
}

/** In steps: every spine as { face, at, state } where state(name) gives its root, direction, upper side and length: lying or on the ball, where they stand as `steep` as that many radians. */
export function* spinesOf(b, skin, regions, where, next, count, ballAt, steep, spent) {
  const { head } = b, H = head.H, crown = head.world([0, 2, 2.15]), index = skin.index
  const part = (x, z) => Math.exp(-((x/(.34*H))**2))*ease(z, crown[2] - 2.6*H, crown[2] - 1.2*H)
  const spots = yield* scatter(skin, next, count, i => { const t = (where[index[i]].t + where[index[i + 1]].t + where[index[i + 2]].t)/3, x = (skin.position[3*index[i]] + skin.position[3*index[i + 1]])/2, z = skin.position[3*index[i] + 2]; return t < 1 && part(x, z) < .5 && [0, 1, 2].every(k => regions[index[i + k]] !== 'ear') ? 1 : 0 }, .72, spent)
  return yield* mapped(spots, ([face, p, n]) => {
    const w = where.of(...p), r = [next(), next(), next(), next(), next()], clump = noise(p[0]*.55, p[1]*.55, p[2]*.55 + 40), cross1 = noise(p[0]*1.3 + 9, p[1]*1.3, p[2]*1.3)
    const brow = ease(p[2], crown[2] - 3*H, crown[2]), edge = ease(w.t, .8, 1), side = Math.sign(p[0]) || 1
    // Along the skin: back over the body, down toward the edge and away from the parting.
    let flow = [p[0]*.07 + side*part(p[0]*.55, p[2])*2.2, -.25*edge - .1, -1]
    const slip = dot(flow, n)
    flow = unit(flow.map((v, i) => v - n[i]*slip))
    const across = cross(n, flow), lean = (turn, rise) => { const c = cos(turn)*cos(rise), s = sin(turn)*cos(rise), u = sin(rise); return [0, 1, 2].map(i => flow[i]*c + across[i]*s + n[i]*u) }
    const length = b.spine*(.8 + .32*r[0])*(1 - .3*brow - .22*edge), turn = (clump*.75 + cross1*.35 + (r[1] - .5)*.8)*(1 - .6*brow)
    const states = { lying: { at: p, n, d: lean(turn, .36 + .16*brow + .3*(r[2] - .5) + .2*Math.max(0, clump)) } }
    const q = ballAt(w, 0), m = unit(q.map((v, i) => v - ballAt.centre[i])), a = unit(cross(Math.abs(m[1]) > .95 ? [1, 0, 0] : [0, 1, 0], m)), e = cross(m, a), around = r[3]*2*PI + clump*3, rise = steep*(.5 + r[2])
    states.ball = { at: q, n: m, d: [0, 1, 2].map(i => (a[i]*cos(around) + e[i]*sin(around))*cos(rise) + m[i]*sin(rise)) }
    return { face, length, states, white: r[4] < b.white, dark: r[4] > .62, tone: .74 + .42*r[1], band: .66 + .14*(r[0] - .5) }
  }, spent)
}
/** The colours of a spine at the root, in the pale middle, in the dark band and at the tip. */
export function spineColours(s, young, coarse) {
  const c = colours
  if (s.white) return [c.pink, c.white, c.white, c.white].map((v, i) => i ? v.map(x => x*s.tone) : v)
  const pale = mix(c.cream, c.tip, .25).map(v => v*s.tone)
  // A coarse spine has no room for a band, so some are dark all over instead.
  if (coarse) return [pale.map(v => v*.4), s.dark ? mix(pale, c.band, .8) : mix(pale, c.band, .12), c.band, c.band]
  return [pale.map(v => v*.5), pale, c.band.map(v => v*s.tone), mix(c.band, c.tip, .45 + .3*young).map(v => v*s.tone)]
}

/** In steps: every hair as { face, at, n, d, length, wide, colour }. Short on the face, long and coarse where the flank meets the spines. */
export function* furOf(b, skin, regions, where, paint, next, count, spent) {
  if (!b.fur) return []
  const { head } = b, [, oy, oz] = head.o, H = head.H, index = skin.index, bare = { nose: 1, lid: 1, claw: 1, toe: 1 }
  const spots = yield* scatter(skin, next, count, i => {
    const k = index[i], region = regions[k], z = (skin.position[3*k + 2] - oz)/H, y = skin.position[3*k + 1]
    if (bare[region] || where[k].t < .965 || region === 'foot' && y > 3) return 0
    return region === 'ear' ? .7 : region === 'foot' ? .5 : z > .4 ? 2.1 + 1.2*ease(z, 2.5, 4.5) : where[k].t < 1.25 ? 1.5 : .8
  }, .35, spent)
  return yield* mapped(spots, ([face, p, n]) => {
    const region = regions[index[face]], w = where.of(...p), ahead = (p[2] - oz)/H, r = [next(), next(), next(), next()], front = ease(ahead, -.4, .8), side = Math.sign(p[0]) || 1
    const skirt = (1 - ease(w.t, 1, 1.3))*(1 - ease(ahead, .2, 2)), muzzle = ease(ahead, 2.4, 4.6)
    let length = (1.05 + 1.5*skirt)*(1 - front) + front*(.75*(1 - muzzle) + .17*muzzle + .5*(1 - ease(w.t, 1, 1.12)))
    if (region === 'foot') length = .2
    if (region === 'ear') length = .22
    if (region === 'leg') length *= .55
    // Back from the nose, then down and back along the flank.
    let flow = region === 'foot' ? [0, -.3, 1] : region === 'leg' ? [0, -1, -.1] : [side*(.3*front + .15), -.75*(1 - front) - .3*front*(1 - muzzle) - skirt*.6, -.5 - .5*front]
    const slip = dot(flow, n)
    flow = unit(flow.map((v, i) => v - n[i]*slip))
    const turn = noise(p[0]*1.7, p[1]*1.7, p[2]*1.7)*.5 + (r[0] - .5)*.5, rise = region === 'ear' ? .5 : .22 + .3*r[1]*(1 - muzzle) + .12*skirt, across = cross(n, flow)
    const d = [0, 1, 2].map(i => (flow[i]*cos(turn) + across[i]*sin(turn))*cos(rise) + n[i]*sin(rise))
    const colour = paint(...p, region, 2), least = b.walks ? 1.2 : .06
    length *= b.fur*(.7 + .6*r[2])
    // Under the belly it ends above the ground, also when the animal crouches.
    if (region !== 'foot' && region !== 'leg' && d[1] < 0) length = Math.min(length, Math.max(.05, (p[1] - least)/-d[1]))
    return { face, at: p, n, d, length, colour: mix(colour, colours.pale, .22*r[3] + .15*skirt), tone: .8 + .45*r[3] }
  }, spent)
}
/** Stiff hairs beside the nose: roots and directions in the skin's own units. */
export function whiskersOf(b, next, count) {
  const { head } = b, H = head.H, out = []
  for (const side of [1, -1]) for (let i = 0; i < count; i++) {
    const row = i % 3, along = Math.floor(i/3)/Math.ceil(count/3), at = placed(head.o, head.pitch, [side*(.55 + .1*along)*H, (-.62 - .17*row)*H, head.tip(5.15 - 1.1*along)])
    out.push({ at, d: unit([side*(.9 + .2*next()), .25 - .25*row + .2*next(), .25 - .9*along]), length: (1.3 + 1.1*along + .4*next())*H })
  }
  return out
}
export { colours }
