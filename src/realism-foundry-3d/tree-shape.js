// The shape of a broadleaf tree, as plain numbers in metres: a skeleton that grows towards points
// in the crown that its species has, and the places on its twigs where leaves sit.
import { noise, random } from './noise.js'

const { abs, atan2, cos, hypot, max, min, PI, pow, sin, sqrt } = Math

/**
 * Proportions of a tree in the open, per metre of height. `clear` is where the crown begins, `wide` its radius and
 * `girth` the trunk's diameter at breast height. The crown is widest at `at` of its own height, `full` rounds its outline
 * and `lump` breaks it up. `leader` is how far up the trunk stays one stem. Branches rise by `rise`, bend by `crook` and
 * their last twigs hang by `droop`. `gaps` opens the crown.
 */
export const kinds = {
  maple: { height: 10, clear: .2, wide: .36, girth: .032, at: .42, full: .46, lump: .26, leader: .55, rise: .5, crook: .22, droop: .1, gaps: .1, limbs: 11, spray: .5 },
  linden: { height: 12, clear: .17, wide: .29, girth: .034, at: .36, full: .5, lump: .2, leader: .78, rise: .55, crook: .2, droop: .12, gaps: .12, limbs: 15, spray: .44 },
  oak: { height: 11, clear: .2, wide: .47, girth: .05, at: .42, full: .44, lump: .36, leader: .4, rise: .28, crook: .55, droop: 0, gaps: .25, limbs: 9, spray: .42 },
  birch: { height: 12, clear: .2, wide: .22, girth: .02, at: .36, full: .6, lump: .3, leader: .95, rise: .75, crook: .2, droop: 1, gaps: .34, limbs: 22, spray: .5 },
  cherry: { height: 7, clear: .2, wide: .42, girth: .036, at: .46, full: .46, lump: .3, leader: .42, rise: .6, crook: .3, droop: .1, gaps: .12, limbs: 9, spray: .42 },
  youngMaple: { height: 5.5, clear: .32, wide: .22, girth: .017, at: .4, full: .5, lump: .16, leader: .88, rise: .8, crook: .14, droop: 0, gaps: .1, limbs: 13, spray: .46 }
}

export const clamp = x => min(1, max(0, x)), lerp = (a, b, t) => a + (b - a)*t
export const smooth = (a, b, x) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const add = (a, b, k = 1) => [a[0] + b[0]*k, a[1] + b[1]*k, a[2] + b[2]*k]
const sub = (a, b) => add(a, b, -1)
const unit = a => { const l = hypot(...a) || 1; return [a[0]/l, a[1]/l, a[2]/l] }
const far = (a, b) => (a[0] - b[0])**2 + (a[1] - b[1])**2 + (a[2] - b[2])**2

/** One tree's measures in metres, and how far out its crown reaches in any direction. */
export function crownOf({ species, seed, height, spread, girth, pruned = 0 }) {
  const s = kinds[species], low = lerp(s.clear, max(s.clear, .5), pruned)*height, tall = height - low, wide = s.wide*spread*height, swing = s.full*(1 - s.at)/s.at
  // 1 at the widest, 0 at the bottom and the top.
  const outline = t => t <= 0 || t >= 1 ? 0 : pow(t/s.at, s.full)*pow((1 - t)/(1 - s.at), swing)
  const reach = (t, angle) => wide*outline(t)*(1 + s.lump*(1.5*noise(cos(angle)*1.7 + seed*7.3, t*3.6, sin(angle)*1.7 + 9) + .7*noise(cos(angle)*4 - seed*3.1, t*9, sin(angle)*4)))
  return { s, low, tall, wide, height, trunk: s.girth*girth*height/2, outline, reach }
}

/** The branches as nodes { p, parent, r, out, tip }: place, node before it, radius, and how many nodes remain to the tip. */
export function* growSteps(crown, seed, spent) {
  const { s, low, tall, wide, height, trunk, reach } = crown, next = random(seed*7919 + 11), step = (tall + 2*wide)/54
  const nodes = [], open = [], grown = []
  const node = (p, parent, stem = false) => { nodes.push({ p, parent, stem, kids: 0 }); open.push(true); return nodes.length - 1 }

  // The trunk: one stem that leans and winds a little, as far up as the species keeps a leader.
  const lean = .035*(.4 + next())*s.crook/.3, turn = 2*PI*next(), top = low + tall*s.leader, rows = Math.ceil(top/step)
  const stemAt = y => {
    const t = y/height, w = s.crook*.05*height*t*min(1, 2*t)
    return [lean*y*cos(turn) + w*noise(t*4, seed, 3), y, lean*y*sin(turn) + w*noise(t*4, seed, 31)]
  }
  for (let i = 0; i <= rows; i++) { node(stemAt(top*i/rows), i - 1, true); open[i] = false }
  // Limbs start at a few places, spread round the trunk. Elsewhere it stays bare.
  const first = Math.round(rows*min(.95, low*.92/top))
  for (let i = 0; i < s.limbs; i++) open[Math.round(lerp(first, rows, pow((i + .5*next())/s.limbs, .9)))] = true
  open[rows] = true

  // What the branches grow towards, thicker near the outline, where the light is.
  const aims = [], middle = stemAt(low + tall*.45), count = 3600
  for (let tries = 0; aims.length < count && tries < count*30; tries++) {
    const t = next(), a = 2*PI*next(), d = sqrt(next()), r = reach(t, a)
    if (r <= 0 || next() > r/(wide*1.3) || next() > .16 + .84*d**4) continue
    const p = [middle[0]*t*1.4 + cos(a)*d*r, low + t*tall, middle[2]*t*1.4 + sin(a)*d*r]
    if (noise(p[0]/wide*2.6 + seed, p[1]/wide*2.6, p[2]/wide*2.6) < s.gaps*2 - 1 + .3) continue
    aims.push({ p, near: -1, d: Infinity })
  }
  const nearest = aim => { aim.near = -1; aim.d = Infinity; for (let i = 0; i < nodes.length; i++) if (open[i]) { const d = far(aim.p, nodes[i].p); if (d < aim.d) { aim.d = d; aim.near = i } } }
  for (const aim of aims) { if (spent()) yield; nearest(aim) }

  const kill = (1.15*step)**2, pulls = new Map()
  for (let round = 0; round < 70 && aims.length; round++) {
    pulls.clear()
    for (const { p, near } of aims) {
      const way = unit(sub(p, nodes[near].p)), pull = pulls.get(near)
      if (pull) for (let k = 0; k < 3; k++) pull[k] += way[k]
      else pulls.set(near, way)
    }
    const fresh = nodes.length, closed = []
    for (const [i, pull] of pulls) {
      if (spent()) yield
      const from = nodes[i], before = from.stem ? null : from.line, side = from.kids > 0, out = hypot(from.p[0], from.p[2])/wide
      let way = unit(pull)
      // A new limb leaves the trunk at its species' angle. Later it follows its own line, and turns a little.
      const outward = unit([from.p[0], .2*wide*s.rise, from.p[2]])
      way = unit(before ? add(add(add(way, before, side ? .55 : 1.3), outward, .42), [0, 1, 0], s.rise*.3*(1 - out)) : add(way, [0, 1, 0], s.rise))
      const q = from.p.map(v => v/step/1.9)
      way = unit(way.map((v, k) => v + (.16 + .75*s.crook)*noise(q[0] + 13*k, q[1] + seed, q[2] - 7*k)))
      const p = add(from.p, way, step)
      // A branch keeps the line it began with, and a side branch begins its own.
      nodes[node(p, i)].line = before && !side ? unit(add(way, before, 5)) : way
      if (++from.kids >= (from.stem ? 1 + (i === rows) * 2 : 3)) closed.push(i)
    }
    if (nodes.length === fresh) break
    for (const i of closed) open[i] = false
    for (let k = aims.length - 1; k >= 0; k--) {
      const aim = aims[k]
      if (!(k & 63) && spent()) yield
      if (!open[aim.near]) nearest(aim)
      for (let i = fresh; i < nodes.length; i++) { const d = far(aim.p, nodes[i].p); if (d < aim.d) { aim.d = d; aim.near = i } }
      if (aim.near < 0 || aim.d < kill) { aims[k] = aims[aims.length - 1]; aims.pop() }
    }
  }

  // Every branch is as thick as what it carries: the pipe rule, scaled to the trunk at breast height.
  const load = new Float64Array(nodes.length)
  for (let i = nodes.length - 1; i >= 0; i--) {
    const n = nodes[i]
    n.tip ??= 0
    if (!n.tip) load[i] = 1
    if (n.parent >= 0) { load[n.parent] += load[i]; nodes[n.parent].tip = max(nodes[n.parent].tip ?? 0, n.tip + 1) }
  }
  const power = Math.log(.0045/trunk)/Math.log(1/load[0])
  for (const [i, n] of nodes.entries()) n.r = trunk*pow(load[i]/load[0], power)
  // A trunk narrows evenly, also where no limb leaves it.
  for (let i = 0; i <= rows; i++) nodes[i].r = min(nodes[i].r, trunk*lerp(1.04, .5, nodes[i].p[1]/height))
  // The last twigs hang, most on a birch.
  const drop = nodes.map(() => 0)
  for (const [i, n] of nodes.entries()) if (n.parent >= 0 && !n.stem) {
    const thin = smooth(.02, .004, n.r)
    drop[i] = drop[n.parent] + thin*s.droop*step*.62
    n.p[1] = max(n.p[1] - drop[i], low*.45)
  }
  // The crown ends just under the height asked for, where its last twig begins.
  const rise = .985*(height - low)/(nodes.reduce((y, n) => max(y, n.p[1]), low) - low)
  for (const n of nodes) if (n.p[1] > low) n.p[1] = low + (n.p[1] - low)*rise
  return nodes
}

/** The places where twigs with leaves sit, { at, along, face, size, deep }. Any first part of the list covers the whole crown. */
export function spraysOf(crown, nodes, seed, count, size, open) {
  const { s, low, tall, reach } = crown, next = random(seed*104729 + 5), twigs = nodes.filter(n => n.parent >= 0 && !n.stem && n.tip <= 5 && n.r < .045), out = []
  // Shuffled once, so that a lighter tree keeps an even share of the same twigs.
  for (let i = twigs.length - 1; i > 0; i--) { const j = Math.floor(next()*(i + 1)); [twigs[i], twigs[j]] = [twigs[j], twigs[i]] }
  for (let i = 0; i < count && twigs.length; i++) {
    const n = twigs[i % twigs.length], from = nodes[n.parent].p, line = unit(sub(n.p, from)), side = (i/twigs.length | 0) + next()
    const a = 2*PI*(side*.618 + next()*.25), at = add(from, sub(n.p, from), next())
    for (let k = 0; k < 3; k++) at[k] += .7*size*(next() - .5)
    const t = clamp((at[1] - low)/tall), angle = atan2(at[2], at[0]), deep = 1 - clamp(hypot(at[0], at[2])/max(.05, reach(t, angle)))
    // A large card starts further in, so that every level has the same outline.
    at[0] *= 1 - min(.5, .4*size/crown.wide); at[2] *= 1 - min(.5, .4*size/crown.wide); at[1] -= .35*size*smooth(.6, 1, t)
    let along = unit(add(add(line, [cos(a), .15, sin(a)], .95), [cos(angle), 0, sin(angle)], .45))
    along = unit(add(along, [0, -1, 0], (s.droop*1.2 + .12)*smooth(low, low + size*2, at[1])))
    // Leaves turn up to the light, each twig in its own way.
    let face = unit([1.1*(next() - .5) + open*cos(angle)*(1 - .5*t), .75 + .5*(next() - .5), 1.1*(next() - .5) + open*sin(angle)*(1 - .5*t)])
    const dot = face[0]*along[0] + face[1]*along[1] + face[2]*along[2]
    face = unit(add(face, along, -dot))
    out.push({ at, along, face, size: .8 + .45*next(), deep: deep*(1 - .6*smooth(.75, 1, t)), high: t, cell: Math.floor(3*next()), hue: next() })
  }
  return out
}

/** Runs of nodes, each from where it leaves its parent to its tip: what one tube covers. */
export function branchesOf(nodes) {
  const kids = nodes.map(() => []), runs = []
  for (const [i, n] of nodes.entries()) if (n.parent >= 0) kids[n.parent].push(i)
  const start = [[0, -1]]
  while (start.length) {
    const [from, parent] = start.pop(), run = parent < 0 ? [] : [parent]
    let i = from
    while (i !== undefined) {
      run.push(i)
      const on = kids[i].sort((a, b) => nodes[b].stem - nodes[a].stem || nodes[b].r - nodes[a].r)
      for (const k of on.slice(1)) start.push([k, i])
      i = on[0]
    }
    runs.push({ run, own: parent < 0 ? 0 : 1 })
  }
  return runs
}
