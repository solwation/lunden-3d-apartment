import { BufferAttribute, BufferGeometry, Color, Vector3 } from 'three'
import { bindTo, openings, rims, tied, vertices } from './clothes.js'
import { armholes, cut, largest, refine } from './cropped.js'
import { breastWelt, Cut, frontOf, jacketMaterial, lapelFlower, lapelFlowerColours, lapels, pocketSquare, reach, turnIn } from './jackets.js'

// A waistcoat worn on its own, over shirtsleeves. It is the shirt's surface moved out and cut to shape, as a jacket is,
// so it fits every body and goes with the same bones. Under a jacket only its fronts are made: see jackets.js.
// Lengths are in metres, and `mm` is one on a 1.75 m person.

const { abs, cos, hypot, max, min, sin, PI } = Math
const tau = 2*PI, mix = (a, b, t) => a + (b - a)*t
const ease = (x, a, b) => { const t = min(1, max(0, (x - a)/(b - a))); return t*t*(3 - 2*t) }
const horn = [[6.5, .4, 0x1d1713], [6.8, 2.6, 0x3d3027], [5.6, 3.5, 0x4a3a2e], [4.2, 2.8, 0x2a211b], [.5, 2.8, 0x2a211b]]

/** The cut: how far in from its edges each place on the shirt is. Below 0 is outside. */
function pattern({ index, points, mm, skirted }) {
  const cuts = openings(index, points), front = frontOf('zip', cuts, mm), { centre, throat, low } = front
  // It closes where the waistcoat under a jacket does, which is where a tie ends.
  const close = mix(throat, low, .39), side = max(...cuts.neck.map(p => p.x))
  const width = y => y > throat ? side : max(0, side*.97*(y - close)/(throat - close))
  // Two points in front, the last button above the gap between them, and level round the back.
  const hem = p => {
    const x = abs(p.x)/mm, ahead = ease(p.z, centre.z, centre.z + 50*mm)
    return low + (skirted ? 24 : 0)*mm + mix(24, x < 46 ? 40 - 34*ease(x, 0, 46) : 6 + 18*ease(x, 46, 130), ahead)*mm
  }
  const span = new Vector3(), off = new Vector3(), neck = p => {
    let least = Infinity
    for (const [i, q] of cuts.neck.entries()) {
      span.subVectors(cuts.neck[(i + 1)%cuts.neck.length], q)
      least = min(least, off.subVectors(p, q).addScaledVector(span, -min(1, max(0, off.dot(span)/span.lengthSq()))).length())
    }
    return least - 5*mm
  }
  // Straight down the V, and round behind the neck.
  const vee = p => p.z > centre.z && p.y > close - 40*mm ? p.y > close ? (abs(p.x) - width(p.y))*.9 : max(close - p.y, abs(p.x)) : 1
  return { front: { ...front, close, width }, hem, opening: p => min(neck(p), vee(p)), bottom: p => p.y - hem(p) }
}

/** The fronts lap left over right, with a row of horn buttons, and a welt pocket lies low on each side. */
function* details(panel, metal, { shell, points, front, hem, low, mm }, spent) {
  const z = reach(shell, points, ['x', 'y', 'z'], front.centre.z), top = front.close - 4*mm, end = hem(new Vector3(0, 0, 1)) + 2*mm
  const put = (to, x, y, lift, tone) => { const at = z(x, y); return to.add(new Vector3(x, y, at + lift*mm), tone, new Vector3(x, y, at - 6*mm)) }
  const rows = low ? 8 : 28, strip = low ? [[-14, .3, .5], [-13, 2.4, .96], [9, .4, 1]] : [[-14.5, .2, .42], [-14, 2, .8], [-13, 2.6, 1], [-5, 2.4, 1], [9, .3, 1]]
  let last
  for (let j = 0; j <= rows; j++) {
    if (spent()) yield
    const h = mix(top, end, j/rows), full = ease(top - h, 0, 26*mm)
    const row = strip.map(([x, lift, tone]) => put(panel, x*full*mm, h, mix(.2, lift, full), tone))
    if (last) panel.join(last, row, false)
    last = row
  }
  const sides = low ? 6 : 14, count = 5
  for (let j = 0; j < count; j++) {
    if (spent()) yield
    const h = mix(top - 14*mm, end + 12*mm, j/(count - 1))
    last = undefined
    for (const [radius, lift, tint] of low ? [horn[0], horn[2], horn[4]] : horn) {
      const row = Array.from({ length: sides }, (_, i) => put(metal, radius*mm*sin(i*tau/sides), h + radius*mm*cos(i*tau/sides), lift + 2.4, new Color(tint)))
      if (last) metal.join(row, last)
      last = row
    }
  }
  if (low) return
  const h = mix(top, end, .68)
  for (const s of [1, -1]) {
    last = undefined
    for (const [up, lift, tone] of [[6.5, .1, .5], [5.5, 2, .98], [-5.5, 2, .94], [-6.5, .1, .42]]) {
      const row = Array.from({ length: 9 }, (_, i) => { const u = i/8, x = s*mix(46, 112, u)*mm; return put(panel, x, h + (up + 9*u)*mm, lift, tone) })
      if (last) s > 0 ? panel.join(last, row, false) : panel.join(row, last, false)
      last = row
    }
  }
}

/** A dent in the shirt that dips past a cut leaves a hole beside it. Closes all but the neck, the armholes and the hem. */
function mend({ geometry }) {
  const index = geometry.index.array, at = vertices({ geometry }), long = ring => ring.reduce((sum, i, k) => sum + at[i].distanceTo(at[ring[(k + 1)%ring.length]]), 0)
  const holes = rims(index).map(ring => [long(ring), ring]).sort((a, b) => b[0] - a[0]).slice(4)
  const edges = new Set()
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) edges.add(index[i + k] + ',' + index[i + (k + 1)%3])
  const patch = []
  for (const [, ring] of holes) for (let k = 2; k < ring.length; k++) patch.push(...edges.has(ring[0] + ',' + ring[1]) ? [ring[0], ring[k], ring[k - 1]] : [ring[0], ring[k - 1], ring[k]])
  if (patch.length) geometry.setIndex([...index, ...patch])
}

/** Merges the points of a rim that lie closer than `least` or where it doubles back, and then draws it `smooth` times toward an even line. */
function straighten(panel, ring, least, smooth) {
  const { points } = panel, left = [...ring], before = new Vector3(), after = new Vector3(), faces = new Map()
  for (let i = 0; i < panel.index.length; i += 3) {
    const t = panel.index.slice(i, i + 3)
    for (const k of t) { if (!faces.has(k)) faces.set(k, new Set()); faces.get(k).add(t) }
  }
  const beside = i => new Set([...faces.get(i)].flat())
  // Two points on a rim become one where only the triangle between them is lost, so that no hole opens.
  const merge = (i, to) => {
    const near = beside(to)
    if ([...beside(i)].filter(k => k !== i && k !== to && near.has(k)).length !== 1) return false
    for (const t of faces.get(i)) {
      if (t.includes(to)) for (const k of t) { if (k !== i) faces.get(k).delete(t) }
      else { t[t.indexOf(i)] = to; faces.get(to).add(t) }
    }
    faces.delete(i)
    return true
  }
  for (let k = 0, still = 0; still < left.length && left.length > 12; k = (k + 1)%left.length, still++) {
    const last = left.at(k - 1), i = left[k], next = left[(k + 1)%left.length]
    before.subVectors(points[i], points[last])
    after.subVectors(points[next], points[i])
    const back = before.length(), on = after.length()
    if (min(back, on) > least && before.dot(after) > .2*back*on) continue
    if (!(back < on ? [last, next] : [next, last]).some(to => merge(i, to))) continue
    left.splice(k, 1)
    k = max(-1, k - 3)
    still = -1
  }
  panel.index = [...new Set([...faces.values()].flatMap(set => [...set]))].flat()
  for (let pass = 0; pass < smooth; pass++) {
    const moved = left.map((i, k) => points[i].clone().multiplyScalar(2).add(points[left.at(k - 1)]).add(points[left[(k + 1)%left.length]]).divideScalar(4))
    for (const [k, i] of left.entries()) points[i].copy(moved[k]).toArray(panel.position, 3*i)
  }
}

/** Leaves out triangles without area and the points that evening out the edges left over. Neither has a normal. */
function tidy(cut) {
  const { points, anchors, colours, index } = cut, clean = new Cut(), at = new Map(), side = new Vector3(), other = new Vector3()
  for (let i = 0; i < index.length; i += 3) {
    const t = index.slice(i, i + 3), [a, b, c] = t.map(k => points[k])
    if (side.subVectors(b, a).cross(other.subVectors(c, a)).length() < 1e-12) continue
    for (const k of t) {
      if (!at.has(k)) at.set(k, clean.add(points[k], new Color().fromArray(colours, 3*k), anchors[k]))
      clean.index.push(at.get(k))
    }
  }
  return Object.assign(cut, clean)
}

/** The turned cloth in front of the side and shoulder seams, and behind them. Both keep the light of the whole at the seam. */
function halves(whole, middle) {
  const geometry = new BufferGeometry().setAttribute('position', new BufferAttribute(Float32Array.from(whole.position), 3)).setIndex(whole.index)
  geometry.computeVertexNormals()
  const { array } = geometry.attributes.normal
  return [1, -1].map(way => {
    const part = Object.assign(new Cut(), { normal: [] }), at = new Map()
    for (let i = 0; i < whole.index.length; i += 3) {
      const t = whole.index.slice(i, i + 3), behind = t.every(k => whole.anchors[k].z < middle + 1e-6)
      if (behind !== way < 0) continue
      for (const k of t) {
        if (!at.has(k)) { at.set(k, part.add(whole.points[k], new Color().fromArray(whole.colours, 3*k), whole.anchors[k])); part.normal.push(...array.subarray(3*k, 3*k + 3)) }
        part.index.push(at.get(k))
      }
    }
    return part
  })
}

// Match the first cut of the waistcoat after the shirt has been reduced for room distance.
// Otherwise a long shirt edge joins the moving sleeve straight to the neck and spans the
// bend in the panel. Keep the extra vertices local to the shoulders and in the same draw.
const armStrap = 62, armStep = 26
export function matchArmholes(shirt, mm) {
  const points = vertices(shirt), top = max(...points.map(p => p.y))
  const field = armholes(shirt.geometry.index.array, points, mm, armStrap*mm)
  for (const [i, p] of points.entries()) if (p.z < 35*mm || p.y <= top - 160*mm || abs(p.x) >= 190*mm) field[i] = Infinity
  refine(shirt, field, armStep*mm)
}

/**
 * Puts a waistcoat on a dressed person from people.js before it takes its pose. dye: its cloth, `back` another for its back and
 * `facing` for its lapels. `coarse` is the shirt's triangles for room distance.
 */
export function* wearWaistcoat(root, mesh, { height, detail, bottom, waistcoatLapels, pocketSquare: square, lapelFlower: flower }, { dye, back, facing, squareDye, coarse }, spent) {
  const shirt = root.getObjectByName('Shirt'), mm = height/1750, low = detail === 'low', source = shirt.geometry, whole = vertices(shirt), ties = bindTo(shirt, whole)
  const skirted = bottom === 'skirt' || bottom === 'dress', lapel = waistcoatLapels === 'yes', strap = armStrap*mm
  const { front, hem, opening } = pattern({ index: source.index.array, points: whole, mm, skirted }), middle = front.centre.z, end = p => p.y - hem(p)
  // What lies well under it is never seen.
  const arm = armholes(source.index.array, whole, mm, strap), deep = (low ? 34 : 24)*mm
  const hidden = whole.map((p, i) => min(arm[i], opening(p), end(p)) < deep ? 0 : p.z < middle ? 3 : p.x < 0 ? 1 : 2)
  if (spent()) yield
  const piece = { geometry: new BufferGeometry() }
  for (const name of ['position', 'normal', 'skinIndex', 'skinWeight']) if (source.attributes[name]) piece.geometry.setAttribute(name, source.attributes[name].clone())
  piece.geometry.setIndex(Array.from(coarse ?? source.index.array))
  const fields = [() => armholes(piece.geometry.index.array, vertices(piece), mm, strap), () => vertices(piece).map(opening), () => vertices(piece).map(end)]
  for (const field of fields) {
    if (!low || field !== fields[2]) refine(piece, field(), (low ? armStep : field === fields[0] ? 9 : 14)*mm)
    if (spent()) yield
    cut(piece, field())
    if (spent()) yield
  }
  largest(piece.geometry)
  mend(piece)
  if (back) cut(piece, vertices(piece).map(p => p.z - middle), true)
  // Drawn out over the shirt, its buttons and the waistband. Over a skirt it also widens toward the hips.
  const turned = whole.map(p => new Vector3(p.x, p.y, -p.z)), back0 = reach(source.index.array, turned, ['x', 'y', 'z'], -middle), behind = (x, y) => -back0(x, y)
  const panel = new Cut(), { normal, skinIndex, skinWeight } = piece.geometry.attributes, at = vertices(piece)
  for (const i of new Set(piece.geometry.index.array)) {
    if (!(i & 63) && spent()) yield
    const p = at[i], closed = p.z > middle ? 1 - ease(p.y, front.close - 20*mm, front.close + 50*mm) : 0
    // A little extra ease where the armhole turns over the shoulder.
    const shoulder = 2.5*ease(p.z, 0, 60*mm)*ease(abs(p.x), 60*mm, 110*mm)*ease(p.y, front.throat - 180*mm, front.throat - 100*mm)
    const q = p.clone().addScaledVector(new Vector3().fromBufferAttribute(normal, i).normalize(), ((low ? 8 : 6) + shoulder + 4.5*closed*(1 - ease(abs(p.x), 14*mm, 48*mm)))*mm)
    // The hem stays level. Cloth spans the hollow between the seat's two halves.
    q.y = mix(p.y, q.y, ease(p.y, front.low + 50*mm, front.low + 130*mm))
    if (p.z < middle && abs(p.x) < 50*mm && p.y < front.low + 150*mm) q.set(p.x, p.y, min(q.z, max(behind(50*mm, p.y), behind(-50*mm, p.y)) - 6*mm))
    if (skirted) { const scale = 1 + 11*mm*(1 - ease(p.y, front.low + 60*mm, front.low + 190*mm))/(hypot(q.x, q.z) || 1); q.x *= scale; q.z *= scale }
    // In an armpit the nearest cloth can be the sleeve's, so each place keeps the bones it was cut with.
    if (skinIndex) p.tie = [skinIndex, skinWeight].map(({ array }) => [...array.subarray(4*i, 4*i + 4)])
    at[i] = panel.add(q, 1, p)
  }
  for (let i = 0, { array } = piece.geometry.index; i < array.length; i += 3) {
    const t = [at[array[i]], at[array[i + 1]], at[array[i + 2]]]
    if (new Set(t).size === 3) panel.index.push(...t)
  }
  // The hem and the armholes cross the shirt's own folds. Even out their lines.
  for (const ring of rims(panel.index)) {
    const [x, y] = ['x', 'y'].map(k => ring.reduce((sum, i) => sum + panel.points[i][k], 0)/ring.length), armhole = abs(x) > 60*mm
    if (armhole || y < front.low + 60*mm) straighten(panel, ring, (low ? 7 : 5)*mm, armhole ? low ? 1 : 4 : 0)
  }
  const shell = panel.index.slice(), edges = new Map(), flat = panel.points.map(() => new Vector3()), along = panel.points.map(() => new Vector3()), side = new Vector3()
  for (let i = 0; i < shell.length; i += 3) {
    const t = [shell[i], shell[i + 1], shell[i + 2]], [a, b, c] = t.map(k => panel.points[k])
    side.crossVectors(b.clone().sub(a), c.clone().sub(a))
    for (let k = 0; k < 3; k++) {
      flat[t[k]].add(side)
      if (!edges.delete(t[(k + 1)%3] + ',' + t[k])) edges.set(t[k] + ',' + t[(k + 1)%3], [t[k], t[(k + 1)%3]])
    }
  }
  const rim = [...edges.values()]
  for (const [a, b] of rim) { const way = panel.points[b].clone().sub(panel.points[a]); along[a].add(way); along[b].add(way) }
  yield* turnIn(panel, rim, flat, along, { low, mm, deep: 7 }, spent)
  const on = { shell, points: panel.points.slice(), front, low, mm }, buttons = new Cut()
  yield* details(panel, buttons, { ...on, hem }, spent)
  const satin = facing ? new Cut() : panel, breadth = 50
  const pocket = { ...on, wide: 54, off: lapel ? 46 : 30, least: lapel ? 30 : 6 }
  if (square !== 'none') breastWelt(panel, pocket)
  if (lapel) yield* lapels(panel, { ...on, neck: [], facing: satin, breadth, collar: false }, spent)
  tidy(panel)
  const sew = (name, part, material) => mesh(name, part, { side: jacketMaterial.side, ...material }, i => tie(part.anchors[i]), 1), tie = tied(ties), cloth = { name: 'suiting', color: dye, ...jacketMaterial }
  if (back) {
    const [ahead, behind] = halves(panel, middle)
    yield* sew('Waistcoat', ahead, cloth)
    yield* sew('WaistcoatBack', behind, { name: 'satin', color: back, roughness: .42 })
  } else yield* sew('Waistcoat', panel, cloth)
  yield* sew('WaistcoatButtons', buttons, { name: 'horn', roughness: .5 })
  if (lapel && facing) yield* sew('Lapels', satin, { name: 'satin', color: facing, roughness: .42 })
  if (square !== 'none') {
    const part = new Cut()
    yield* pocketSquare(part, { ...pocket, style: square, dye: squareDye }, spent)
    if (part.points.length) yield* sew('PocketSquare', part, { name: 'silk', roughness: .5 })
  }
  if (flower !== 'none') {
    const part = new Cut()
    yield* lapelFlower(part, { ...on, colour: lapelFlowerColours[flower], breadth }, spent)
    if (part.points.length) yield* sew('LapelFlower', part, { name: 'flower', roughness: .65 })
  }
  const mark = (piece, covered) => piece.geometry.setAttribute('hidden', new BufferAttribute(Uint8Array.from(covered), 1))
  mark(shirt, hidden)
  // The placket, its buttons and a hoodie's pocket go on under it from where it closes.
  const sewn = root.getObjectByName('Tailoring')
  if (sewn) mark(sewn, vertices(sewn).map(p => p.z > middle && abs(p.x) < 150*mm && p.y < front.close - 14*mm && end(p) > 12*mm ? 3 : 0))
}
