import { Color, DoubleSide, Vector3 } from 'three'

// Long sleeves, the roll-neck's collar and the jackets for people.js, cut on the drawn shirt
// before the figure takes its pose. Lengths are in metres, and `mm` is one on a 1.75 m person.
//
// A jacket is the shirt's own surface moved out, so it follows every body and goes with the same
// bones. What it covers of the shirt and the arms is not drawn, so no layer can come through.

const { abs, atan2, cos, hypot, max, min, round, sign, sin, PI } = Math
const tau = 2*PI, mix = (a, b, t) => a + (b - a)*t
const ease = (x, a, b) => { const t = min(1, max(0, (x - a)/(b - a))); return t*t*(3 - 2*t) }
const mean = points => points.reduce((sum, p) => sum.add(p), new Vector3()).divideScalar(points.length)
const stops = list => y => {
  const i = list.findIndex(([at]) => y >= at)
  if (i < 1) return list[i < 0 ? list.length - 1 : 0][1]
  const [[a, v], [b, w]] = [list[i - 1], list[i]]
  return mix(v, w, (a - y)/(a - b))
}

export const jacketCuts = ['none', 'blazer', 'zip', 'coat']
export const pocketSquareStyles = ['none', 'folded', 'peaked']
export const lapelFlowerColours = { red: 0xb52424, white: 0xf2eee4, ochre: 0xd99b26, purple: 0x6b3a8c }

/** Vertices with a shade, and what carries each: a point on the shirt or its own bones. */
export class Cut {
  position = []
  colours = []
  index = []
  anchors = []
  points = []
  add(p, tone, anchor = p) {
    this.points.push(p)
    this.anchors.push(anchor)
    this.position.push(p.x, p.y, p.z)
    this.colours.push(...tone.isColor ? tone.toArray() : [tone, tone, tone])
    return this.points.length - 1
  }
  /** Joins two rows of vertices, seen from outside with the first above and both running left to right. */
  join(above, below, closed = true) {
    for (let i = 0, n = above.length; i < (closed ? n : n - 1); i++) {
      const j = (i + 1)%n
      this.index.push(above[i], below[i], below[j], below[j], above[j], above[i])
    }
  }
}

/**
 * The way down an arm, from the cut of a short sleeve to the wrist. row(s, room) is one row square to the arm, `s` metres
 * from the cut and `room` outside the skin. A sharp bend is shared out over the cloth on both sides of the elbow.
 */
export function armOf(ring, skin, { elbow, wrist, bones: [upper, lower] }, mm) {
  const top = mean(ring), first = elbow.clone().sub(top).normalize(), second = wrist.clone().sub(elbow).normalize()
  const bend = top.distanceTo(elbow), length = bend + elbow.distanceTo(wrist), side = sign(top.x)
  const near = skin.filter(p => sign(p.x) === side && p.y < top.y + 60*mm && p.distanceTo(top) < length + 80*mm)
  const frame = s => {
    const at = s < bend ? top.clone().addScaledVector(first, s) : elbow.clone().addScaledVector(second, s - bend)
    const down = first.clone().lerp(second, ease(s, bend - 60*mm, bend + 60*mm)).normalize()
    const across = new Vector3(down.y, -down.x, 0).multiplyScalar(-1).normalize()
    return { at, down, across, ahead: new Vector3().crossVectors(across, down).normalize() }
  }
  const { at, across, ahead } = frame(0)
  const angles = ring.map(p => { const q = p.clone().sub(at); return atan2(q.dot(across), q.dot(ahead)) })
  // Where each place on the rim lies round the arm. A long sleeve first runs straight on from there.
  const rim = ring.map(p => { const f = frame(max(0, p.clone().sub(top).dot(first))), q = p.clone().sub(f.at); return [q.dot(f.across), q.dot(f.ahead)] })
  // The rim is cut at a slant. The first straight row lies below all of it.
  const from = max(...ring.map(p => p.clone().sub(top).dot(first)))
  const row = (s, room, straight = 0, extra = 0, crease = false, flex = 42) => {
    const f = frame(s), slab = []
    for (const p of near) {
      const q = p.clone().sub(f.at)
      if (abs(q.dot(f.down)) < 16*mm && q.length() < 90*mm) slab.push([q.dot(f.across), q.dot(f.ahead)])
    }
    const [x, z] = [0, 1].map(k => { const v = slab.map(p => p[k]), a = min(...v), b = max(...v); return [(a + b)/2, (b - a)/2] })
    const share = round(255*ease(s, bend - flex*mm, bend + flex*mm)), tie = share === 255 ? [[lower, 0, 0, 0], [255, 0, 0, 0]] : share ? [[lower, upper, 0, 0], [share, 255 - share, 0, 0]] : [[upper, 0, 0, 0], [255, 0, 0, 0]]
    return angles.map((a, i) => {
      // Two oblique rolls across the inside of the elbow. Both run
      // through the rows bound to both bones, so they close on a bend.
      const d = (s - bend)/mm + 18*sin(a)*side
      const ridge = offset => Math.exp(-(((d - offset)/17)**2))
      const roll = crease ? mm*(.55 - .45*cos(a))*(4*ridge(-28) + 3*ridge(26) - 3*ridge(0)) : 0
      const [p, q] = rim[i], far = 1 + (extra + roll)/hypot(p, q)
      return [f.at.clone().addScaledVector(f.across, mix(x[0] + (x[1] + room + roll)*sin(a), p*far, straight)).addScaledVector(f.ahead, mix(z[0] + (z[1] + room + roll)*cos(a), q*far, straight)), tie]
    })
  }
  return { bend, length, from, row }
}

/** A long sleeve from the row `rim` of vertices already in the cut. Ends in a cuff `short` of the wrist. */
export function* sleeve(cut, rim, arm, { room, extra = 0, tapered, short, cuff, tone, low, mm }, spent) {
  const end = arm.length - short*mm, start = arm.from + 14*mm, band = end - cuff.deep*mm
  // A coat needs room across a bent elbow even at low detail.
  const count = low ? 2 : 4, fold = tapered && low ? [-42, -20, 0, 20, 42, 68] : low ? [-38, 0, 38] : [-54, -36, -18, 0, 18, 36, 54]
  const spaced = (a, b) => Array.from({ length: count }, (_, i) => a + (b - a)*i/count), folds = fold.map(d => arm.bend + d*mm).filter(s => s > start + 9*mm)
  // The elbow can lie just below the cut, so there may be no room for rows above its folds.
  const rows = [...folds[0] - start > 40*mm ? spaced(start, folds[0]) : [start], ...folds, ...spaced(folds.at(-1), band).slice(1)]
    .map(s => [s, room, tone, 1 - (tapered ? ease(s, start - 14*mm, arm.bend + 8*mm) : ease(s, start, arm.bend + 36*mm))])
  // The cuff stands proud or draws the cloth in, turns at its edge and goes on inside.
  rows.push([band, room, tone*.8], [band + 1.5*mm, room + cuff.proud, tone*cuff.tone], [end - 1.5*mm, room + cuff.proud, tone*cuff.tone],
    [end, room + cuff.proud - 1.2, tone*cuff.tone*.8], [end - 1*mm, room + cuff.proud - 3, tone*.5], [end - 22*mm, room + cuff.proud - 3.5, tone*.4])
  let last = rim
  for (const [s, out, shade, straight] of low ? rows.filter((_, i) => i !== rows.length - 5 && i !== rows.length - 3) : rows) {
    if (spent()) yield
    const next = arm.row(s, max(1, out)*mm, straight, extra*mm, s < band, tapered ? 72 : 42).map(([p, tie]) => cut.add(p, cut.dye ? cut.dye.clone().multiplyScalar(shade) : shade, tie))
    cut.join(last, next)
    last = next
  }
}

/** Only the end of a shirt's sleeve, which shows below that of a jacket. */
export function* shirtCuff(cut, arm, { short, mm }, spent) {
  let last
  for (const [up, out, tone] of [[34, 2.6, .8], [1, 2.6, .98], [0, 1.6, .8], [2, .8, .5], [24, .6, .4]]) {
    if (spent()) yield
    const next = arm.row(arm.length - (short + up)*mm, out*mm).map(([p, tie]) => cut.add(p, cut.dye.clone().multiplyScalar(tone), tie))
    if (last) cut.join(last, next)
    last = next
  }
}

/** The turned-down tube of a roll-neck. It stands on the rim of the shirt's neck and clears the neck itself. */
export function* rollCollar(cut, ring, skin, { low, mm }, spent) {
  const centre = mean(ring), near = skin.filter(p => hypot(p.x - centre.x, p.z - centre.z) < 110*mm && p.y > centre.y - 60*mm && p.y < centre.y + 110*mm)
  const round = ring.map(p => atan2(p.x - centre.x, p.z - centre.z)), nape = a => .5 - .5*cos(a)
  const wall = (a, y) => {
    let out = 0
    for (const p of near) if (abs(p.y - y) < 14*mm) {
      const x = p.x - centre.x, z = p.z - centre.z, off = abs(atan2(sin(atan2(x, z) - a), cos(atan2(x, z) - a)))
      if (off < .3) out = max(out, hypot(x, z)*cos(off))
    }
    return out
  }
  const height = 47, top = ring.map((p, i) => mix(max(...ring.filter(q => q.z > centre.z && abs(q.x) < 25*mm).map(q => q.y)), centre.y + 8*mm, nape(round[i])) + (height + 6*nape(round[i]))*mm)
  let last = ring.map(p => cut.add(p, cut.dye.clone().multiplyScalar(.7), p))
  // How far up between the rim and the top edge, and how far outside the neck.
  const rows = [[.2, 3, .6], [.55, 4, .7], [.97, 3.5, .8], [1, 6, 1], [.97, 8.5, 1], [.6, 10, .97], [.25, 12, .97], [-.05, 15, .95], [-.1, 14, .7], [0, 7, .45]]
  for (const [up, out, tone] of low ? [rows[1], rows[3], rows[5], rows[7]] : rows) {
    if (spent()) yield
    const next = ring.map((p, i) => {
      const a = round[i], y = mix(p.y, top[i], up), rim = hypot(p.x - centre.x, p.z - centre.z)
      const r = max(wall(a, y) + min(out, 4)*mm, mix(rim + (out > 8 ? out - 5 : 0)*mm, wall(a, y) + out*mm, ease(up, 0, .75)))
      return cut.add(new Vector3(centre.x + r*sin(a), y, centre.z + r*cos(a)), cut.dye.clone().multiplyScalar(tone))
    })
    cut.join(next, last)
    last = next
  }
}

/** The surface seen straight along one axis: the farthest point of the cloth over (a, b). `at`, if given, gets the `corners` it lies between and its `share` of each. */
export function reach(index, points, [u, v, w], from = -Infinity) {
  const cell = .02, cells = new Map()
  for (let i = 0; i < index.length; i += 3) {
    const t = [0, 1, 2].map(k => points[index[i + k]])
    if (t.every(p => p[w] < from)) continue
    const [a0, a1, b0, b1] = [u, v].flatMap(k => [min(...t.map(p => p[k])), max(...t.map(p => p[k]))]).map(x => Math.floor(x/cell))
    for (let a = a0; a <= a1; a++) for (let b = b0; b <= b1; b++) { const key = a + ',' + b; if (!cells.has(key)) cells.set(key, []); cells.get(key).push([...t, i]) }
  }
  return (x, y, at) => {
    let best = -Infinity
    for (const [a, b, c, i] of cells.get(Math.floor(x/cell) + ',' + Math.floor(y/cell)) ?? []) {
      const d = (b[u] - a[u])*(c[v] - a[v]) - (b[v] - a[v])*(c[u] - a[u])
      if (!d) continue
      const s = ((x - a[u])*(c[v] - a[v]) - (y - a[v])*(c[u] - a[u]))/d, t = ((b[u] - a[u])*(y - a[v]) - (b[v] - a[v])*(x - a[u]))/d
      if (!(s >= -1e-6 && t >= -1e-6 && s + t <= 1.000001)) continue
      const far = a[w] + s*(b[w] - a[w]) + t*(c[w] - a[w])
      if (far <= best) continue
      best = far
      if (at) { at.corners = index.slice(i, i + 3); at.share = [1 - s - t, s, t].map(v => max(0, v)) }
    }
    return best
  }
}

/**
 * Raises a coarse sheet till all of it, and not only its corners, lies `gap` in front of `ground(x, y)`. `rows` are its
 * vertices, each row above the last or under it; every quad is cut from a corner of its first row to the far one of its second.
 */
export function* clear(rows, ground, gap, step, spent) {
  const tight = []
  for (let j = 1; j < rows.length; j++) for (let i = 1; i < rows[j].length; i++) {
    if (spent()) yield
    const [a, b, c, d] = [rows[j - 1][i - 1], rows[j - 1][i], rows[j][i - 1], rows[j][i]], n = Math.ceil(max(a.distanceTo(b), a.distanceTo(c), a.distanceTo(d)/1.4)/step)
    for (let k = 0; k <= n; k++) for (let l = 0; l <= n; l++) {
      const s = k/n, t = l/n, [p, w] = s > t ? [b, s - t] : [c, t - s], u = 1 - max(s, t), v = min(s, t), floor = ground(u*a.x + w*p.x + v*d.x, u*a.y + w*p.y + v*d.y) + gap
      if (floor > min(a.z, p.z, d.z)) tight.push([[a, p, d], [u, w, v], floor])
    }
  }
  for (let pass = 0, still = true; still && pass < 8; pass++) {
    if (spent()) yield
    still = false
    for (const [at, share, floor] of tight) {
      const short = floor - at.reduce((z, p, i) => z + share[i]*p.z, 0)
      if (short <= 1e-5) continue
      still = true
      const all = share.reduce((sum, w) => sum + w*w, 0)
      at.forEach((p, i) => { p.z += share[i]*short/all })
    }
  }
}

/** How far to each side of the middle a jacket leaves the shirt open at a height, and where it closes. */
export function frontOf(kind, { neck, hem }, mm) {
  const centre = mean(neck), front = neck.filter(p => p.z > centre.z), throat = min(...front.filter(p => abs(p.x) < 25*mm).map(p => p.y))
  const side = max(...neck.map(p => p.x)), low = mean(hem).y, close = mix(throat, low, kind !== 'zip' ? .56 : .16)
  const width = kind === 'coat' ? stops([[centre.y + 40*mm, side], [throat, side*.97], [close, 24*mm], [low - 30*mm, 42*mm]])
    : kind !== 'zip' ? stops([[centre.y + 40*mm, side], [throat, side*.97], [close, 46*mm], [low - 30*mm, 74*mm]])
    : stops([[centre.y + 40*mm, 40*mm], [throat, 30*mm], [close, 0], [low - 30*mm, 0]])
  return { centre, throat, close, low, width, open: p => p.z > centre.z ? abs(p.x) - width(p.y) : 1 }
}

/** Two pointed fronts under the blazer. Their outside edges tuck inside the
 * jacket. The raised centre seam clears the placket and shirt buttons. */
export function* waistcoat(cut, { index, points, front, dye, low, mm }, spent) {
  const z = reach(index, points, ['x', 'y', 'z'], front.centre.z)
  const tip = mix(front.throat, front.low, .39), bottom = front.low + 72*mm
  const top = front.throat - 50*mm, rows = low ? 18 : 28, cols = low ? 4 : 8
  const stitch = (x, y, lift, tone) => {
    const p = new Vector3(x, y, z(x, y))
    return cut.add(p.clone().add(new Vector3(0, 0, lift*mm)), tone, p)
  }
  for (const side of [-1, 1]) {
    let last
    for (let j = 0; j <= rows; j++) {
      if (spent()) yield
      const y = j <= rows/2 ? mix(top, tip, 2*j/rows) : mix(tip, bottom, 2*j/rows - 1)
      const inner = max(0, (y - tip)/(top - tip))*(front.width(top) + 4*mm)
      const row = Array.from({ length: cols + 1 }, (_, i) => {
        const u = i/cols, x = side*mix(inner, front.width(y) + 15*mm, u)
        const h = y - 25*mm*(1 - abs(2*u - 1))*ease(bottom - y, -60*mm, 0)
        return stitch(x, h, 4 + 6*(1 - ease(abs(x), 12*mm, 40*mm)), dye.clone().multiplyScalar(i ? 1 - .25*u**4 : .62))
      })
      if (last) side > 0 ? cut.join(last, row, false) : cut.join(row, last, false)
      last = row
    }
  }
  const length = low ? 6 : 12
  for (let j = 0; j < 4; j++) {
    if (spent()) yield
    const h = mix(tip, bottom, (j + .5)/4)
    let last
    for (const [radius, lift, tint] of [[6, 8, 0x33231a], [6, 12, 0x835837], [.5, 12, 0x231913]]) {
      const row = Array.from({ length }, (_, i) => stitch(radius*mm*sin(i*tau/length), h + radius*mm*cos(i*tau/length), lift, new Color(tint)))
      if (last) cut.join(row, last)
      last = row
    }
  }
}

/** Turns the free edges of a shell in, with the thickness of its cloth and `deep` mm under it. `flat` and `along` are the way out and along the rim at each vertex. */
export function* turnIn(cut, rim, flat, along, { low, mm, deep = low ? 14 : 16 }, spent) {
  const turned = new Map()
  for (const i of new Set(rim.flat())) {
    if (spent()) yield
    const n = flat[i].normalize(), inward = new Vector3().crossVectors(n, along[i]).normalize(), p = cut.points[i], anchor = cut.anchors[i]
    turned.set(i, (low ? [[-1.4, -1.6, .8], [deep, -3.4, .5]] : [[-1.4, .2, .9], [-1.9, -1.4, .8], [-1.2, -3, .7], [deep, -3.6, .5]])
      .map(([into, up, tone]) => cut.add(p.clone().addScaledVector(inward, into*mm).addScaledVector(n, up*mm), tone, anchor)))
  }
  for (const [a, b] of rim) {
    const [s, t] = [[a, ...turned.get(a)], [b, ...turned.get(b)]]
    for (let k = 1; k < s.length; k++) cut.index.push(s[k - 1], s[k], t[k], t[k], t[k - 1], s[k - 1])
  }
  return turned
}

/** The jacket itself: the surface of the shirt moved out, cut open in front, with its edges turned in. */
export function* jacketShell(cut, { index: whole, points: drawn, normals: facing, front, sleeves, out, overSkirt, low, mm }, spent) {
  // A coarse triangle can reach across the opening or its end. Cut the front there first.
  let index = whole
  const points = drawn.slice(), normals = facing.slice()
  const cuts = [[p => p.x, false], [p => p.y - front.close, true]]
  if (front.seam) cuts.push([p => p.y - front.seam, true])
  for (const [part, all] of cuts) {
    const next = [], cuts = new Map(), across = (a, b) => {
      const key = min(a, b) + ',' + max(a, b)
      if (!cuts.has(key)) {
        const t = part(points[a])/(part(points[a]) - part(points[b]))
        cuts.set(key, points.push(points[a].clone().lerp(points[b], t)) - 1)
        normals.push(normals[a].clone().lerp(normals[b], t).normalize())
      }
      return cuts.get(key)
    }
    for (let i = 0; i < index.length; i += 3) {
      const t = [index[i], index[i + 1], index[i + 2]], s = t.map(k => { const v = part(points[k]); return abs(v) < 1e-7 ? 0 : sign(v) })
      if (!(s.includes(1) && s.includes(-1)) || !(all || t.some(k => points[k].z > front.centre.z))) { next.push(...t); continue }
      for (const way of [1, -1]) {
        const kept = []
        for (let k = 0; k < 3; k++) {
          const a = t[k], b = t[(k + 1)%3]
          if (s[k]*way >= 0) kept.push(a)
          if (s[k]*s[(k + 1)%3] < 0) kept.push(across(a, b))
        }
        for (let k = 2; k < kept.length; k++) next.push(kept[0], kept[k - 1], kept[k])
      }
    }
    index = next
  }
  // The skirt spans the hips while the shirt follows the body into the seat.
  // Widen each ring horizontally to keep the hem level. Taper to the waist and open fronts.
  // Coarse panels need more room where their straight edges cut across the curve.
  const made = new Map(), lift = points.map((p, i) => {
    const q = p.clone().addScaledVector(normals[i], out*mm)
    if (overSkirt && p.y < front.low + 180*mm) {
      const room = (low ? 17 : 6)*mm*ease(p.y - front.low, 180*mm, 75*mm)*ease(p.z, 95*mm, 0)
      const scale = 1 + room/(hypot(q.x, q.z) || 1)
      q.x *= scale
      q.z *= scale
    }
    return q
  })
  if (front.seam) {
    for (const [i, p] of points.entries()) if (abs(p.y - front.seam) < 1e-7) lift[i].y = front.seam
    const above = []
    for (let i = 0; i < index.length; i += 3) if ([0, 1, 2].every(k => points[index[i+k]].y >= front.seam - 1e-7)) above.push(index[i], index[i+1], index[i+2])
    index = above
  }
  const field = points.map(front.open)
  const own = i => { if (!made.has(i)) made.set(i, cut.add(lift[i], 1, points[i])); return made.get(i) }
  const between = (a, b) => {
    const key = min(a, b) + ',' + max(a, b)
    if (!made.has(key)) {
      const t = field[a]/(field[a] - field[b])
      made.set(key, cut.add(lift[a].clone().lerp(lift[b], t), 1, points[a].clone().lerp(points[b], t)))
    }
    return made.get(key)
  }
  for (let i = 0; i < index.length; i += 3) {
    if (!(i % 384) && spent()) yield
    const t = [index[i], index[i + 1], index[i + 2]], kept = []
    for (let k = 0; k < 3; k++) {
      const a = t[k], b = t[(k + 1)%3]
      if (field[a] >= 0) kept.push(own(a))
      if ((field[a] >= 0) !== (field[b] >= 0)) kept.push(between(a, b))
    }
    for (let k = 2; k < kept.length; k++) if (kept[0] !== kept[k - 1] && kept[k - 1] !== kept[k] && kept[0] !== kept[k]) cut.index.push(kept[0], kept[k - 1], kept[k])
  }
  const arms = sleeves.map(ring => ring.map(own)), held = new Set(arms.flat()), shell = cut.index.slice(), count = cut.points.length
  // Free edges: the neck, both fronts and the hem.
  const edges = new Map()
  for (let i = 0; i < shell.length; i += 3) for (let k = 0; k < 3; k++) {
    const a = shell[i + k], b = shell[i + (k + 1)%3]
    if (!edges.delete(b + ',' + a)) edges.set(a + ',' + b, [a, b])
  }
  const flat = Array.from({ length: count }, () => new Vector3()), side = new Vector3()
  for (let i = 0; i < shell.length; i += 3) {
    const [a, b, c] = [0, 1, 2].map(k => cut.points[shell[i + k]])
    side.crossVectors(b.clone().sub(a), c.clone().sub(a))
    for (let k = 0; k < 3; k++) flat[shell[i + k]].add(side)
  }
  const along = Array.from({ length: count }, () => new Vector3()), rim = [...edges.values()].filter(([a, b]) => !(held.has(a) && held.has(b)))
  if (front.seam) {
    // At the hip the coat continues into moving panels. Follow the open boundary from
    // one front to the other, leaving the two placket turns on the upper piece.
    const bottom = rim.filter(([a, b]) => cut.points[a].y === front.seam && cut.points[b].y === front.seam)
    const chain = new Map(bottom), ends = new Set(chain.values())
    front.edge = []
    for (let i = bottom.find(([a]) => !ends.has(a))[0]; i !== undefined; i = chain.get(i)) front.edge.push(i)
    if (cut.points[front.edge[0]].x > 0) front.edge.reverse()
    for (let i = rim.length - 1; i >= 0; i--) if (chain.has(rim[i][0])) rim.splice(i, 1)
  }
  for (const [a, b] of rim) { const way = cut.points[b].clone().sub(cut.points[a]); along[a].add(way); along[b].add(way) }
  const turned = yield* turnIn(cut, rim, flat, along, { low, mm }, spent)
  // Nothing turned in at the fronts comes out through the coarse cloth above it.
  const over = reach(shell, cut.points, ['x', 'y', 'z'], front.centre.z), behind = (x, y) => { const z = over(x, y); return z > -Infinity ? -z : z }
  const fronts = rim.filter(ends => ends.every(i => cut.points[i].z > front.centre.z && abs(flat[i].z) > .5))
  const inner = new Map([...new Set(fronts.flat())].flatMap(i => turned.get(i).slice(-2)).map(i => [i, cut.points[i].clone().setZ(-cut.points[i].z)]))
  for (let pass = 0; pass < 2; pass++) for (const ends of fronts) yield* clear([2, 1].map(k => ends.map(i => inner.get(turned.get(i).at(-k)))), behind, .8*mm, 5*mm, spent)
  for (const [i, { z }] of inner) cut.position[3*i + 2] = cut.points[i].z = -z
  const bottom = [...new Set(rim.flat())].filter(i => cut.points[i].y < front.low + 45*mm)
  return { shell, arms, bottom }
}

/** Lapels, a turned-down collar and pocket flaps, laid on the jacket. `breadth` in mm is that of a lapel. Without `collar` there are only the lapels. `leans(p)` is how far the neck goes in above a point of the rim. */
export function* lapels(cut, { shell, front, neck, leans, low, mm, facing = cut, breadth = 74, collar = true }, spent) {
  const points = cut.points.slice(), z = reach(shell, points, ['x', 'y', 'z'], front.centre.z), y = reach(shell, points, ['x', 'z', 'y'])
  // Just off the edge of the cloth, take the nearest place on it.
  const ground = (x, h, at) => {
    for (let k = 0; k < 14; k++) for (const [dx, dy] of k ? [[sign(x), 0], [-sign(x), 0], [0, -1], [sign(x), -1]] : [[0, 0]]) {
      const ahead = z(x + dx*k*2*mm, h + dy*k*2*mm, at)
      if (ahead > -Infinity) return ahead
    }
    return front.centre.z
  }
  const on = (x, h, lift, carry) => {
    const ahead = ground(x, h)
    return cut.add(new Vector3(x, h, ahead + lift*mm), carry, new Vector3(x, h, ahead - 6*mm))
  }
  // From the button up to the gorge the front folds back on itself.
  const gorge = front.throat - 12*mm, cols = low ? facing === cut ? 2 : 4 : 5, rows = low ? facing === cut ? 6 : 12 : 14, first = facing.index.length
  for (const s of [1, -1]) {
    const folds = Array.from({ length: rows + 1 }, (_, j) => {
      const v = j/rows, h = mix(front.close + 6*mm, gorge, v), wide = (v < .82 ? breadth*ease(v, -.12, .86)*min(1, v*4) : breadth)*mm
      return Array.from({ length: cols + 1 }, (_, i) => {
        const u = i/cols, x = s*(front.width(h) - 1.5*mm + u*wide), y = h + u*mix(4, 12, v)*mm
        return new Vector3(x, y, ground(x, y) + (2 + 3.2*sin(PI*min(1, u*.8 + .1)) + 1.5*u)*mm)
      })
    })
    if (spent()) yield
    const laid = folds.map(row => row.map(p => p.z))
    yield* clear(s > 0 ? folds.slice().reverse() : folds, z, 2*mm, 6*mm, spent)
    let last
    for (const [j, fold] of folds.entries()) {
      if (spent()) yield
      // It bends with the very cloth it lies on.
      const anchors = fold.map(p => { const at = {}; ground(p.x, p.y, at); return { mix: at.corners.map((k, i) => [cut.anchors[k], at.share[i]]) } })
      const row = fold.map((p, i) => facing.add(p, 1 - .1*(1 - i/cols), anchors[i]))
      // The outer edge has the thickness of the cloth, and reaches it where the lapel had to rise.
      row.push(facing.add(new Vector3(fold[cols].x, fold[cols].y, laid[j][cols] - 5*mm), .55, anchors[cols]))
      if (last) s > 0 ? facing.join(row, last, false) : facing.join(last, row, false)
      last = row
    }
    // Close the notch's upper edge.
    const over = last.slice(0, -1), under = over.map((k, i) => facing.add(new Vector3(facing.points[k].x, facing.points[k].y + 1*mm, laid[rows][i] - 5*mm), .55, facing.anchors[k]))
    s > 0 ? facing.join(under, over, false) : facing.join(over, under, false)
  }
  if (!collar) return
  const folded = reach(facing.index.slice(first), facing.points, ['x', 'y', 'z'])
  // The collar goes round the nape and down both edges to the gorge, where the lapels begin.
  const centre = mean(neck), ring = neck.filter(p => front.open(p) > -2*mm || p.z < centre.z).map(p => { const a = atan2(p.x - centre.x, p.z - centre.z); return { p, a: a < 0 ? a + tau : a, t: 0 } }).sort((a, b) => a.a - b.a)
  const steps = low ? 2 : 5, edge = (end, s) => Array.from({ length: steps }, (_, i) => {
    const t = (i + 1)/steps, h = mix(end.p.y, gorge + 5*mm, t), x = s*max(front.width(h), mix(abs(end.p.x), front.width(h), t))
    return { p: new Vector3(x, h, ground(x, h) - 6*mm), a: end.a, t }
  })
  const span = [...edge(ring[0], 1).reverse(), ...ring, ...edge(ring.at(-1), -1)]
  const profile = [[-1, 11, .5], [14, 13, .6], [27, 15, .8], [30, 18, 1], [26, 23, 1], [null, 31, 1], [null, 40, 1], [null, 48, .97], [null, 47, .55]]
  const inward = span.map(({ p, t }) => t ? 0 : leans(p))
  let last
  for (const [up, wide, tone] of low ? profile.filter((_, i) => ![1, 4, 6].includes(i)) : profile) {
    if (spent()) yield
    const row = span.map(({ p, a, t }, i) => {
      // Over the shoulders it falls shorter than down the back.
      const off = t || up !== null ? wide : 23 + (wide - 23)*mix(.45, 1, .5 - .5*cos(a))
      const lean = (up === null ? 0 : inward[i]*ease(up, -1, 27))
      const nape = .5 - .5*cos(a), out = new Vector3(p.x - centre.x, 0, p.z - centre.z).normalize(), flat = ease(t, 0, .5), under = tone < .6 ? .5 : 4.5
      const q = p.clone().addScaledVector(t ? new Vector3(sign(p.x), .12*t, 0).lerp(out, 1 - flat) : out, mix(off, (off - 11)*.95, flat)*mm - lean)
      if (up !== null) q.y += up*mm*mix(.55, 1, nape)*(1 - flat)
      else if (!t) {
        const floor = y(q.x, q.z), hang = p.y - mix(20, 34, nape)*mm*ease(off, 20, 60) - (tone < .6 ? 3 : 0)*mm
        q.y = floor === -Infinity ? hang : max(floor + under*mm, hang)
      }
      if (t) q.z = max(mix(q.z, 0, flat ? 1 : 0), ground(q.x, q.y) + (up === null || up > 20 ? under : 1)*mm, folded(q.x, q.y) + 1.5*mm)
      return cut.add(q, tone, p)
    })
    if (last) cut.join(last, row, false)
    last = row
  }
  if (low) return
  // Pocket flaps, as far out as the front still faces forward.
  const h = front.seam ? front.seam + 53*mm : front.low + 96*mm
  let wide = 90*mm
  while (wide < 200*mm && z(wide + 4*mm, h) > front.centre.z + 25*mm) wide += 4*mm
  for (const s of [1, -1]) {
    let last
    for (const [down, lift, tone] of [[0, .6, .5], [1, 2.8, 1], [44, 3.2, 1], [46, .4, .5]]) {
      const row = Array.from({ length: 9 }, (_, i) => on(s*(wide - 96*mm*(1 - i/8)), h + (22 - down + 5*i/8)*mm, lift, tone))
      if (last) s > 0 ? cut.join(last, row, false) : cut.join(row, last, false)
      last = row
    }
  }
}

/** The knitted stand and the ribbed hem of a zip jacket. */
export function* ribs(cut, { front, neck, collared, low, mm }, spent) {
  const centre = mean(neck), span = neck.map(p => ({ p, a: atan2(p.x - centre.x, p.z - centre.z) })).filter(({ p }) => front.open(p) > -1*mm || p.z < centre.z)
    .map(({ p, a }) => ({ p, a: a < 0 ? a + tau : a })).sort((a, b) => a.a - b.a)
  let last
  for (const [up, off, tone] of low ? [[-2, 13, .8], [34, 10, .9], [30, 6, .6], [0, 7, .5]] : [[-3, 14, .7], [4, 13, .92], [20, 11, .92], [36, 9, .92], [38, 7.5, .85], [36, 6, .7], [18, 7, .6], [0, 8, .5]]) {
    if (spent()) yield
    const row = span.map(({ p, a }) => {
      const nape = .5 - .5*cos(a), q = p.clone().addScaledVector(new Vector3(p.x - centre.x, 0, p.z - centre.z).normalize(), (off + (collared ? 9 : 0))*mm)
      q.y += up*mm*mix(.85, 1.1, nape)
      return cut.add(q, tone, p)
    })
    if (last) cut.join(row, last, false)
    last = row
  }
}

/** Horn buttons on a blazer and the teeth of a zip. */
export function* fastenings(cut, { kind, shell, points, front, low, mm }, spent) {
  const z = reach(shell, points, ['x', 'y', 'z'], front.centre.z), dark = new Color(0x2a211b), rim = new Color(0x3d3027)
  if (kind === 'zip') {
    const top = front.close + 2*mm, rows = low ? 20 : round((top - front.low)/(3*mm))
    let last
    for (let j = 0; j <= rows; j++) {
      if (!(j % 16) && spent()) yield
      const h = mix(top, front.low + 3*mm, j/rows), metal = new Color(low ? 0x77756f : j % 2 ? 0xa5a29a : 0x4a4844), tape = new Color(0x2b2b2d)
      const row = [[-6, .4, tape], [-2.4, 2.2, tape], [-2, 3.4, metal], [2, 3.4, metal], [2.4, 2.2, tape], [6, .4, tape]].filter((_, i) => !low || i === 0 || i === 2 || i === 3 || i === 5)
        .map(([x, lift, tone]) => { const ahead = max(z(0, h), z(x*mm, h)); return cut.add(new Vector3(x*mm, h, ahead + (low ? lift + 1.6 : lift)*mm), tone, new Vector3(0, h, ahead - 6*mm)) })
      if (last) cut.join(last, row, false)
      last = row
    }
    return
  }
  // On the wearer's left front, as on a man's or a plain jacket.
  const pitch = kind === 'coat' ? (front.close - front.seam - 19*mm)/(2*mm) : 92
  for (const drop of kind === 'coat' ? [0, pitch, 2*pitch] : [0, 92]) {
    if (spent()) yield
    const h = front.close - drop*mm, x = -(front.width(h) + (kind === 'coat' ? 23 : 16)*mm), length = low ? 6 : 14
    if (h < (front.seam ? front.seam + 12*mm : front.low + 30*mm)) continue
    const disc = (radius, lift, tone) => Array.from({ length }, (_, i) => {
      const a = i*tau/length, px = x + radius*mm*sin(a), py = h + radius*mm*cos(a)
      return cut.add(new Vector3(px, py, z(px, py) + lift*mm), tone, new Vector3(x, h, z(x, h) - 6*mm))
    })
    const rings = low ? [[9, .5, dark], [9, 4, rim], [.6, 4.4, dark]] : [[9.5, .5, dark], [9.8, 3.4, rim], [8.4, 4.6, rim], [6.6, 3.8, dark], [.6, 3.8, dark]]
    let last
    for (const ring of rings.map(r => disc(...r))) { if (last) cut.join(ring, last); last = ring }
  }
}

export const jacketMaterial = { side: DoubleSide, roughness: .88 }

/** Where a breast pocket is on the wearer's left chest. In mm: its width, and how far off the opening it starts at most and at least. */
function breastPocket({ shell, points, front, mm, wide: welted = 78, off = 50, least = 14 }) {
  const z = reach(shell, points, ['x', 'y', 'z'], front.centre.z)
  const gorge = front.throat - 12*mm, h = mix(front.close, gorge, .46)
  // Place on wearer's left chest (+X), outboard of the lapel, staying on the forward-facing chest.
  let outer = front.width(h) + (off + welted)*mm
  while (outer > front.width(h) + (least + welted)*mm && z(outer, h) < front.centre.z + 20*mm) outer -= 3*mm
  const wide = welted*mm, cx = outer - wide/2, slant = .12
  const ground = (x, y) => {
    for (let k = 0; k < 10; k++) for (const [dx, dy] of k ? [[-1, 0], [1, 0], [0, -1], [0, 1]] : [[0, 0]]) {
      const ahead = z(x + dx*k*2*mm, y + dy*k*2*mm)
      if (ahead > -Infinity) return ahead
    }
    return front.centre.z + 40*mm
  }
  /** A point `lift` mm off the cloth, in millimetres over the slit. */
  const put = (cut, x, up, lift, colour) => {
    const y = h + (x - cx)*slant + up*mm, ahead = ground(x, y)
    return cut.add(new Vector3(x, y, ahead + lift*mm), colour, new Vector3(x, y, ahead - 6*mm))
  }
  return { cx, wide, put }
}

/** A folded or two-peak silk pocket square that comes out of a breast pocket. */
export function* pocketSquare(cut, { style, dye, low, ...on }, spent) {
  const { cx, wide, put } = breastPocket(on), { mm } = on
  // Pocket square emerging from the welt slit.
  const cols = low ? 6 : 16, sqWide = wide - 10*mm
  const peak = u => style === 'peaked'
    ? max(14*max(0, 1 - abs(u - .34)/.32), 24*max(0, 1 - abs(u - .68)/.34)) + 4
    : 15 + 2.5*sin(PI*u) + (u > .45 ? 3.5 : 0)
  let last
  const layers = low ? [[0, 1.8, .76], [.6, 3.8, .96], [1, 3.4, 1.04]] : [[0, 1.6, .68], [.25, 3.4, .92], [.65, 4.4, 1], [1, 3.8, 1.06], [.96, 2.2, .72]]
  for (const [v, lift, shade] of layers) {
    if (spent()) yield
    const row = Array.from({ length: cols + 1 }, (_, i) => {
      const u = i/cols, x = cx + (u - .5)*sqWide
      const fold = style === 'peaked' ? 1.4*sin(PI*4*u)*v : .8*sin(PI*2*u)*v
      return put(cut, x, v*peak(u), lift + fold, dye.clone().multiplyScalar(shade))
    })
    if (last) cut.join(row, last, false)
    last = row
  }
}

/** The crisp welt of that pocket, in the jacket's own cloth, just over the base of the square. */
export function breastWelt(cut, { low, ...on }) {
  const { cx, wide, put } = breastPocket(on), cols = low ? 4 : 8
  let last
  for (const [up, lift, tone] of [[4, .6, .6], [2, 4.8, 1.04], [-10, 4.8, 1], [-12, .6, .55]]) {
    const row = Array.from({ length: cols + 1 }, (_, i) => put(cut, cx + (i/cols - .5)*wide, up, lift, tone))
    if (last) cut.join(last, row, false)
    last = row
  }
}

/** A layered flower (boutonniere) with green stem and sepals pinned into the wearer's left lapel. */
export function* lapelFlower(cut, { colour, shell, points, front, low, mm, breadth = 74 }, spent) {
  const z = reach(shell, points, ['x', 'y', 'z'], front.centre.z)
  const gorge = front.throat - 12*mm, v = .7, h = mix(front.close + 6*mm, gorge, v)
  const wide = breadth*ease(v, -.12, .86)*mm, u = .48
  const fx = front.width(h) - 1.5*mm + u*wide, fy = h + u*mix(4, 12, v)*mm
  const fz = z(fx, fy)
  if (fz === -Infinity) return
  const d = 6*mm
  const zx = (z(fx + d, fy) > -Infinity ? z(fx + d, fy) : fz) - (z(fx - d, fy) > -Infinity ? z(fx - d, fy) : fz)
  const zy = (z(fx, fy + d) > -Infinity ? z(fx, fy + d) : fz) - (z(fx, fy - d) > -Infinity ? z(fx, fy - d) : fz)
  const out = new Vector3(-zx/(2*d), -zy/(2*d), 1).normalize()
  const right = new Vector3(1, 0, 0).addScaledVector(out, -out.x).normalize()
  const up = new Vector3().crossVectors(out, right).normalize()
  const centre = new Vector3(fx, fy, fz).addScaledVector(out, 6.2*mm)
  const anchor = new Vector3(fx, fy, fz - 6*mm)

  const petal = new Color(colour), stem = new Color(0x284e26), heart = petal.clone().multiplyScalar(.45)
  const place = (rx, ry, rz) => centre.clone().addScaledVector(right, rx*mm).addScaledVector(up, ry*mm).addScaledVector(out, rz*mm)

  // Short green stem tucked down-inward into the lapel buttonhole.
  const stemSegs = low ? 4 : 6
  let last
  for (const [t, r, shade] of [[0, 1.8, .9], [.5, 1.4, 1], [1, 1.1, .7]]) {
    const row = Array.from({ length: stemSegs }, (_, i) => {
      const a = i*tau/stemSegs
      return cut.add(place(-4*t + r*cos(a), -16*t + r*sin(a)*.4, 1 - 1.2*t + r*sin(a)*.4), stem.clone().multiplyScalar(shade), anchor)
    })
    if (last) cut.join(last, row)
    last = row
  }

  // Two small green leaves framing the bloom.
  for (const side of [-1, 1]) {
    const base = cut.add(place(0, -1, .8), stem.clone().multiplyScalar(.7), anchor)
    const tip = cut.add(place(side*12, -8, 2), stem.clone().multiplyScalar(1.05), anchor)
    const a = cut.add(place(side*6, -2, 2.2), stem, anchor)
    const b = cut.add(place(side*5, -8, 1.8), stem.clone().multiplyScalar(.85), anchor)
    cut.index.push(base, a, tip, base, tip, b)
  }

  // Layered concentric rings of cupped, ruffled petals.
  const rings = low ? [[5, 5, 11.5, 4.5, .95], [4, .8, 5.5, 6.5, 1.05]] : [[8, 6, 13.5, 4.2, .9], [7, 3, 9.5, 6.8, 1], [5, .8, 5.2, 8.6, 1.08]]
  for (const [count, inner, outerR, lift, shade] of rings) {
    if (spent()) yield
    for (let k = 0; k < count; k++) {
      const a0 = k*tau/count + outerR*.17, spread = tau/count*.62
      const b0 = cut.add(place(inner*cos(a0 - spread*.35), inner*sin(a0 - spread*.35), 1.5), heart, anchor)
      const b1 = cut.add(place(inner*cos(a0 + spread*.35), inner*sin(a0 + spread*.35), 1.5), heart, anchor)
      const midR = mix(inner, outerR, .62)
      const m0 = cut.add(place(midR*cos(a0 - spread*.55), midR*sin(a0 - spread*.55), lift*.78), petal.clone().multiplyScalar(shade*.92), anchor)
      const m1 = cut.add(place(midR*cos(a0 + spread*.55), midR*sin(a0 + spread*.55), lift*.78), petal.clone().multiplyScalar(shade*.92), anchor)
      const tip = cut.add(place(outerR*cos(a0), outerR*sin(a0), lift), petal.clone().multiplyScalar(shade*1.08), anchor)
      cut.index.push(b0, m0, m1, b0, m1, b1, m0, tip, m1)
    }
  }
}
