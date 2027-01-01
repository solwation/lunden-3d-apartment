import { Color, DataTexture, DoubleSide, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, SRGBColorSpace, Vector3 } from 'three'
import { motifs, bindTo, frontAt, neckOf, vertices } from './clothes.js'
import { hit, hull } from './hats.js'
import { clear, reach } from './jackets.js'
import { Form } from './patches.js'
import { mapped } from './steps.js'

// Ties and scarves for people.js, laid on the drawn shirt before the figure takes its
// pose. Everything here is in millimetres of a 1.75 m person, in the figure's own frame.

const { abs, atan2, cos, exp, hypot, max, min, round, sign, sin, sqrt, PI } = Math
const tau = 2*PI, clamp = (x, a = 0, b = 1) => min(b, max(a, x)), mix = (a, b, t) => a + (b - a)*t
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const V = (x, y, z) => new Vector3(x, y, z)

export const tieShapes = ['none', 'long', 'bow'], tiePatterns = ['plain', 'stripes', 'dots', ...Object.keys(motifs)]
export const scarfShapes = ['none', 'loop'], scarfPatterns = ['plain', 'stripes', 'checks', ...Object.keys(motifs)]

/** Patches with a map in millimetres and the place on the shirt that carries each vertex. */
class Cloth extends Form {
  uv = []
  anchors = []
  /** at(u, v) gives [x, y, z, shade], [u, v] on the cloth in mm, and the anchor. */
  lay(cols, rows, at) {
    this.patch(0xffffff, cols, rows, (u, v) => {
      const [point, uv, anchor] = at(u, v)
      this.uv.push(...uv)
      this.anchors.push(anchor)
      return point
    })
  }
}

/** A woven tile that repeats every `period` mm. shade(u, v) gives the share of the second yarn and the light. Without `accent` that yarn is a paler or darker one to suit `dye`. */
function woven(name, dye, period, shade, accent) {
  const light = .3*dye.r + .55*dye.g + .15*dye.b, size = 64, data = new Uint8Array(4*size*size), c = new Color()
  const alt = accent ?? (light > .2 ? dye.clone().multiplyScalar(.35) : dye.clone().lerp(new Color(.8, .78, .7), .62))
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const [share, tone] = shade((x + .5)/size, (y + .5)/size)
    c.copy(dye).lerp(alt, share).multiplyScalar(tone).convertLinearToSRGB()
    data.set([c.r, c.g, c.b, 1].map(v => min(255, round(255*v))), 4*(y*size + x))
  }
  return { period, map: Object.assign(new DataTexture(data, size, size), { name, colorSpace: SRGBColorSpace, wrapS: RepeatWrapping, wrapT: RepeatWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true }) }
}
const silk = {
  plain: () => 0,
  stripes: (u, v) => { const t = (u + v) % 1; return t < .3 ? 1 : 0 },
  dots: (u, v) => max(...[[.25, .25], [.75, .75]].map(([a, b]) => clamp(5.5 - 64*hypot(u - a, v - b))))
}
const wool = {
  plain: () => 0,
  stripes: (u, v) => v < .34 ? 1 : 0,
  checks: (u, v) => (u < .4 ? .42 : 0) + (v < .4 ? .42 : 0)
}

/** How cloth from `start` lies on what is under it: taut over what stands out, and plumb below that. Points are [down, out]. */
function fall(start, under) {
  const deepest = max(start[1], ...under.map(p => p[1])), end = under.at(-1)[0]
  const line = hull([start, ...under, [end, deepest], [start[0], -1e4], [end, -1e4]]).filter(p => p[1] > -9e3).sort((a, b) => a[0] - b[0] || a[1] - b[1])
  return d => {
    const i = clamp(line.findIndex(p => p[0] >= d), 1, line.length - 1), [a, b] = [line[i-1], line[i]]
    return b[0] > a[0] ? mix(a[1], b[1], clamp((d - a[0])/(b[0] - a[0]))) : b[1]
  }
}

/** How far straight rows at `steps` cut the corners of a line: what they need to be lifted by. */
const cut = (line, steps) => max(0, ...steps.slice(1).flatMap((b, i) => { const a = steps[i]; return [.2, .4, .6, .8].map(t => line(mix(a, b, t)) - mix(line(a), line(b), t)) }))

/** The knot fills the gap of the collar and the blade hangs from it to the waist. */
function* longTie({ throat, front, low, stopAt, tucked }, cloth, spent) {
  const { y: top, z: at } = throat, knot = low ? 3 : 8, round = low ? 8 : 20
  const seat = max(front(0, top - 14), front(6, top - 14), front(-6, top - 14))
  // From the top: half the width, half the depth and how far the knot has come down.
  const rows = [[10, 1, 0], [18, 6, 1], [20, 8.5, 7], [19, 10, 16], [16, 9.5, 27], [12.5, 8, 37], [11.5, 6, 39], [8, 3, 39.5]].filter((_, i) => !low || [1, 2, 4, 6].includes(i))
  cloth.lay(round, rows.length - 1, (u, v) => {
    const [wide, deep, down] = rows[Math.round(v*(rows.length - 1))], a = -tau*u, y = top + 21 - down
    const z = mix(at + 10, seat + 9, clamp((down - 4)/30)), c = sin(a), s = cos(a)
    // One turn of the silk crosses the front of the knot.
    const fold = s > 0 && !low ? 1.1*exp(-(((down - 12 + .5*wide*c)/2.2)**2)) : 0
    return [[wide*c, y, z + deep*sign(s)*abs(s)**.8 - fold, .84 + .16*max(0, s) - .16*fold], [wide*c + 9, down], V(0, min(y, top - 4), at)]
  })
  if (spent()) yield
  const start = top - 12, long = stopAt !== undefined ? clamp(start - stopAt, 48, 432) : 432, point = min(36, long*.3), half = d => mix(10.5, 37, clamp((d - 4)/(432 - 60))**.85)
  const under = yield* mapped(Array.from({ length: 44 }, (_, i) => 6 + i*(long - 6)/43), d => {
    const w = half(d), z = max(...[-.8, -.4, 0, .4, .8].map(k => front(k*w, start - d)))
    return [d, Number.isFinite(z) ? z : -9e3]
  }, spent)
  const line = fall([0, seat + 5], under.filter(p => p[1] > -8e3)), least = 1.6
  const cols = low ? 2 : 8, steps = (tucked && low ? Array.from({ length: 7 }, (_, i) => i*(long - point)/7) : low ? [0, 40, 90, 150, 215, 290, 350] : Array.from({ length: 27 }, (_, i) => i*(long - point)/26)).concat(low ? [long - point, long] : [long - point + .5, long - 24, long - 12, long]), lift = least + cut(line, steps)
  const blade = (length, less, back, face) => cloth.lay(cols, steps.length - 1, (u, v) => {
    const d = steps[Math.round(v*(steps.length - 1))]*length/long, x = 2*u - 1
    const w = (half(d) - less)*clamp((length - d)/point), dimple = 2.6*exp(-((x*w/4.5)**2))*exp(-d/30)
    const y = start - d, bulge = 1.5*sqrt(max(0, 1 - x*x))
    return [[face*x*w, y, line(d) + lift + back + (face > 0 ? bulge + .6 - dimple : 0), .9 + .1*bulge/1.5 - .05*dimple], [face*x*w, d], V(0, y, front(0, y, line(d)))]
  })
  blade(long, 0, low ? 0 : 1.2, 1)
  if (low) return
  if (spent()) yield
  blade(long, 0, 1.2, -1)
  if (spent()) yield
  // The narrow end behind it is a little shorter.
  blade(long - 40, 9, 0, 1)
}

/** Two pleated wings over two ends, gathered by the knot, which goes in a cloth of its own where there is one. */
function* bowTie({ throat, front, low, knot }, cloth, spent) {
  const { y: top, z: at } = throat, y0 = top + 5, wings = low ? 5 : 14, ring = low ? 8 : 18
  // It clears the collar where it lies.
  const out = x => max(at, ...[-16, -8, 0, 8].flatMap(h => [x - 6, x, x + 6].map(k => front(k, y0 + h))).filter(Number.isFinite))
  const seats = yield* mapped(Array.from({ length: 15 }, (_, i) => 9*i - 63), out, spent), rest = x => { const i = clamp((x + 63)/9, 0, 13.999), k = Math.floor(i); return mix(seats[k], seats[k+1], i - k) }
  const bows = max(rest(0), .5*(rest(24) + rest(-24)))
  for (const [reach, tall, back, drop, turn] of [[54, 21, 0, 3, .03], [58, 23, 5, 0, -.03]]) for (const side of [1, -1]) {
    if (spent()) yield
    cloth.lay(ring, wings, (u, v) => {
      const a = -side*tau*u, t = v, x = 4 + (reach - 4)*t, c = cos(a), s = sin(a)
      const h = mix(8, tall, ease(t, 0, .8))*(1 - .06*ease(t, .8, 1)), deep = mix(4.5, 3.4, t)*(t > .97 ? .55 : 1)
      // Pleats run out from the knot and fade.
      const pleat = 1.7*cos(3*PI*c)*exp(-3.2*t)
      const z = max(bows*(1 - ease(t, .1, .8)) + rest(side*x)*ease(t, .1, .8), rest(side*x)) + 5 - back + 5*sin(PI*min(1, t*1.1))
      const y = y0 - drop*t + h*c + side*turn*x
      return [[side*x, y, z + deep*s*(s > 0 ? 1 : .6) + (s > 0 ? pleat : 0), .82 + .18*max(0, s) + .05*pleat*(s > 0 ? 1 : 0)], [x, h*c], V(0, top - 4, at)]
    })
  }
  if (spent()) yield
  (knot ?? cloth).lay(ring, low ? 3 : 6, (u, v) => {
    const a = -tau*u, q = PI*(v - .5), w = 8*abs(cos(q))**.35, y = 10.5*sin(q)
    return [[w*sin(a), y0 - y, bows + 6 + 8.5*abs(cos(q))**.4*cos(a), .86 + .14*max(0, cos(a))], [w*sin(a) + 5, y], V(0, top - 4, at)]
  })
}

/** Once round the neck, resting on the collar and the shoulders, with both ends down the front. */
function* loopedScarf({ neck, front, over, wall, low }, cloth, spent) {
  const axis = V(0, 0, neck.reduce((sum, p) => sum + p.z, 0)/neck.length), many = low ? 18 : 48, deep = 17, tall = 31
  const ringAt = a => neck.reduce((best, p) => { const d = abs(sin((atan2(p.x, p.z - axis.z) - a)/2)); return d < best[0] ? [d, p] : best }, [9])[1]
  const down = V(0, -1, 0)
  let path = yield* mapped(Array.from({ length: many }, (_, i) => tau*i/many), a => {
    const way = V(sin(a), 0, cos(a)), inward = way.clone().negate(), base = ringAt(a)
    let y = base.y + 24, r = 0
    for (let pass = 0; pass < 3; pass++) {
      const near = [0, .35].map(k => 170 - min(170, hit(wall, axis.clone().addScaledVector(way, 170).setY(y + k*tall), inward)))
      // The shoulder below must not push it out from the neck.
      r = max(...near) + deep*.8
      const floor = max(...[-.4, .5].map(k => y + 60 - min(200, hit(wall, axis.clone().addScaledVector(way, r + k*deep).setY(y + 60), down))))
      y = mix(y, clamp(floor + tall*(.45 - .15*max(0, cos(a))), base.y - 26, base.y + 40), .8)
    }
    return [r, y]
  }, spent)
  for (let pass = 0; pass < (low ? 1 : 5); pass++) path = path.map((p, i) => p.map((v, k) => (path[(i + many - 1) % many][k] + 2*v + path[(i + 1) % many][k])/4))
  const at = a => { const t = ((a/tau % 1) + 1)%1*many, i = Math.floor(t) % many, j = (i + 1) % many; return [0, 1].map(k => mix(path[i][k], path[j][k], t - Math.floor(t))) }
  const ring = low ? 10 : 30
  const section = (a, q) => {
    const [r, y] = at(a), wave = 1.7*abs(sin(1.5*q + a + .4))**.7 - 1.05 + .3*sin(3*q - 2*a), grow = 1 + (low ? .1 : .15)*wave
    const c = cos(q), s = sin(q), d = r + deep*sign(c)*abs(c)**.8*grow - 7*s, h = y + tall*s*(s < 0 ? 1 + .4*(grow - 1) : grow)
    return [[d*sin(a), h, axis.z + d*cos(a), .86 + .13*wave*max(.3, c)], null, V(sin(a)*(r + 4), y - tall, axis.z + cos(a)*(r + 4))]
  }
  cloth.lay(ring, many, (u, v) => {
    const out = section(-tau*(round(v*many) % many)/many, tau*(round(u*ring) % ring)/ring)
    return [out[0], [u*216, -v*576], out[2]]
  })
  if (spent()) yield
  // The ends come out from under the loop and lie on the chest.
  const [r0, y0] = at(0), cols = low ? 4 : 14, rows = low ? 7 : 26, ends = []
  for (const [side, long] of [[1, 330], [-1, 268]]) {
    const middle = d => side*mix(27, 60, ease(d, 0, long*.8)), half = d => mix(27, 56, ease(d, 0, long*.7))
    const lines = [], across = low ? 6 : 12, along = low ? 15 : 30
    for (let i = 0; i <= across; i++) {
      const x = 2*i/across - 1, under = yield* mapped(Array.from({ length: along + 1 }, (_, k) => 8 + k*(long + 18)/along), d => [d, front(middle(d) + x*half(d), y0 - d)], spent)
      lines.push(fall([0, axis.z + r0 - 23], under.filter(p => Number.isFinite(p[1]))))
    }
    const lie = (x, d) => { const t = clamp((x + 1)*across/2, 0, across - .001), i = Math.floor(t); return mix(lines[i](d), lines[i+1](d), t - i) }
    const spare = max(...lines.map(line => cut(line, Array.from({ length: rows + 1 }, (_, i) => long*i/rows).slice(1))))
    const thick = low ? 5 : 6, sheet = (face, rows) => (u, v) => {
      const d = long*v, x = face*(2*u - 1), w = half(d), fold = 4.4*(1 - .55*v)*sin(4.2*PI*x*.5 + side*1.2 + 1.1*v) + 1.2*sin(9*v + 2*x)
      const px = middle(d) + x*w, edge = sqrt(max(0, 1 - x*x))**.5
      return [[px, y0 - d, lie(x, d) + spare*min(1, 4*v) + (face > 0 ? 4.2 + thick*edge + max(-3, fold)*edge : 2.6), (face > 0 ? .9 + .022*fold : .6)*(v < .12 ? mix(.6, 1, v/.12) : 1)], [x*62, d], V(px, y0 - d, front(px, y0 - d, lie(x, d)))]
    }
    // Both faces: the outer one in front of all it lies on, the inner one behind that.
    const lay = face => {
      const start = cloth.position.length, from = cloth.index.length, rowsOf = []
      cloth.lay(cols, rows, sheet(face))
      for (let j = 0; j <= rows; j++) rowsOf.push(Array.from({ length: cols + 1 }, (_, i) => V().fromArray(cloth.position, start + 3*(j*(cols + 1) + i))))
      return { lines: rowsOf, index: cloth.index.slice(from), keep: () => rowsOf.flat().forEach((p, i) => { cloth.position[start + 3*i + 2] = p.z }), start }
    }
    const outer = lay(1)
    yield* clear(outer.lines.slice(1), over, .0015, .008, spent)
    outer.keep()
    if (spent()) yield
    const inner = lay(-1), seen = reach(outer.index.map(i => i - outer.start/3), outer.lines.flat(), ['x', 'y', 'z'])
    for (const [j, line] of inner.lines.entries()) for (const [i, p] of line.entries()) p.z = -(i % cols ? p.z : outer.lines[j][cols - i].z - .0016)
    yield* clear(inner.lines, (x, y) => { const z = seen(x, y); return z > -Infinity ? -z : z }, .001, .008, spent)
    for (const p of inner.lines.flat()) p.z *= -1
    inner.keep()
    ends.push({ side, long, middle, half, lie, thick, y0 })
  }
  // A twisted fringe.
  for (const { long, middle, half, lie } of low ? [] : ends) for (let k = 0; k < 15; k++) {
    if (spent()) yield
    const x = (k + .5)/7.5 - 1, px = middle(long) + x*half(long), lean = 2.4*sin(k*2.7), length = 24 + 3*sin(k*4.1)
    const z = max(lie(x, long) + 5, ...[0, .25, .5, .75, 1].flatMap(t => [-3, 0, 3].map(d => 1000*over((px + lean*t + d)/1000, (y0 - long - length*t)/1000) + 4)))
    cloth.lay(5, 3, (u, v) => {
      const a = -tau*u, w = [1.6, 2.7, 2.3, .5][round(v*3)]
      return [[px + lean*v + w*sin(a), y0 - long + 2 - length*v, z + w*cos(a), .8 + .15*cos(a)], [x*62 + w*sin(a), long + length*v], V(px, y0 - long, front(px, y0 - long, z))]
    })
  }
  return { axis, at, deep, tall }
}

/** Long hair lies over the scarf instead of through it. */
function* overScarf(hair, mm, { axis, at, deep, tall }, spent, tail) {
  const { position } = hair.geometry.attributes
  // Loose strands slide radially. For a tied strand return the required
  // backward travel instead, so that its whole cross-section can move.
  const fit = (i, tied) => {
    const x = position.getX(i)/mm, y = position.getY(i)/mm, z = position.getZ(i)/mm - axis.z, r = hypot(x, z), [c, h] = at(atan2(x, z)), up = y - h
    if (up > 110 || up < -170 || (!tied && r < c - deep - 14)) return 0
    const inside = abs(up) < tall*1.1 ? sqrt(max(0, 1 - (up/tall/1.1)**2)) : 0, bulge = max(inside, 1 - (up > 0 ? ease(up, 10, 110) : ease(-up, 10, 170)))
    const least = c + (deep + 5)*(2*bulge - 1)
    if (r >= least) return 0
    if (tied) return z + sqrt(least*least - x*x)
    position.setXYZ(i, x*least/r*mm, y*mm, (axis.z + z*least/r)*mm)
  }
  const first = tail?.[0][0], last = tail?.at(-1).at(-1)
  for (let i = 0; i < position.count; i++) {
    if (!(i & 63) && spent()) yield
    if (!tail || i < first || i > last) fit(i, false)
  }
  // The tail hangs down the back. Translate each ring by the distance
  // its innermost point needs to travel, keeping the ring round.
  let shift = 0, lastY = 0, length = 0
  if (tail) for (const ring of tail) {
    if (spent()) yield
    const y = position.getY(ring[0])
    // Keep the root in the hair band and bend away over the first 50 mm.
    if (lastY) length += abs(y - lastY)
    const bend = ease(length, 0, 50*mm)
    // Below the loop the tail falls past the collar before returning to the back.
    shift = max(shift - .15*abs(y - lastY), ...ring.map(i => fit(i, true)*mm*bend))
    lastY = y
    if (shift) for (const i of ring) position.setZ(i, position.getZ(i) - shift)
  }
  position.needsUpdate = true
}

// The front of the clothes at a place, or `otherwise` where there are none.
const lying = front => (x, y, otherwise = -Infinity) => { const z = front(x, y); return Number.isFinite(z) ? z : otherwise }

/** Puts a tie and a scarf on a dressed person from people.js before it takes its pose. dyes holds their colours, `accent` for a pattern on the tie and `knot` for the middle of a bow. */
export function* dressNeck(root, mesh, o, dyes, follow, spent, tail, button) {
  const mm = o.height/1750, low = o.detail === 'low', shirt = root.getObjectByName('Shirt'), collar = root.getObjectByName('Tailoring')
  const scaled = piece => vertices(piece).map(p => p.divideScalar(mm)), points = scaled(shirt), index = [...shirt.geometry.index.array]
  const neck = neckOf(index, points), throat = neck.filter(p => p.z > 0).reduce((a, b) => abs(b.x) < abs(a.x) ? b : a)
  if (spent()) yield
  const worn = points.slice(), drawn = index.slice()
  if (collar) { for (const i of collar.geometry.index.array) drawn.push(i + worn.length); worn.push(...scaled(collar)) }
  const ties = bindTo(shirt, points)
  const put = function* (name, cloth, tile, material) {
    const held = new Map(), key = p => p.toArray().map(round).join()
    if (shirt.geometry.attributes.skinIndex) for (const p of cloth.anchors) if (!held.has(key(p))) { if (spent()) yield; held.set(key(p), ties(p)) }
    cloth.uv = cloth.uv.map(v => v/tile.period)
    const piece = yield* mesh(name, cloth, { map: tile.map, side: DoubleSide, ...material }, i => held.get(key(cloth.anchors[i])), 1000*mm)
    // The end of a long tie sways with the hem below it.
    if (name === 'Tie') follow?.(piece, cloth.anchors.map(p => p.clone().multiplyScalar(mm)))
  }
  if (o.tie !== 'none') {
    const cloth = new Cloth(), knot = o.tie === 'bow' && dyes.knot ? new Cloth() : undefined, front = lying(frontAt(drawn, worn, o.tie === 'bow' ? 70 : 40)), twill = (u, v) => .95 + .05*sin(tau*16*(u - v))
    // Under a closed zip jacket the blade ends just inside the zip opening so it cannot poke through the chest.
    const lowY = min(...points.map(p => p.y))
    const tucked = !!root.getObjectByName('Waistcoat')
    const stopAt = o.jacket === 'zip' ? mix(throat.y, lowY, .16) - 10 : tucked ? mix(throat.y, lowY, .39) - 16 : undefined
    const seat = button ? button.clone().divideScalar(mm) : throat
    if (button) seat.y -= 21
    yield* (o.tie === 'bow' ? bowTie : longTie)({ throat: seat, front, low, stopAt, tucked, knot }, cloth, spent)
    if (spent()) yield
    yield* put('Tie', cloth, woven('silk ' + o.tiePattern, dyes.tie, 24, (u, v) => [(silk[o.tiePattern] ?? motifs[o.tiePattern])(u, v), twill(u, v)], dyes.accent), { name: 'silk', roughness: .5 })
    if (knot) yield* put('Knot', knot, woven('silk knot', dyes.knot, 24, (u, v) => [0, twill(u, v)]), { name: 'silk', roughness: .5 })
    // A scarf lies over the tie.
    for (const piece of knot ? [cloth, knot] : [cloth]) {
      for (const i of piece.index) drawn.push(i + worn.length)
      for (let i = 0; i < piece.position.length; i += 3) worn.push(new Vector3().fromArray(piece.position, i).multiplyScalar(1000))
    }
  }
  if (o.scarf !== 'none') {
    // It lies over a jacket too.
    for (const piece of ['Jacket', 'Lapels', 'Fastenings'].map(name => root.getObjectByName(name))) if (piece) { for (const i of piece.geometry.index.array) drawn.push(i + worn.length); worn.push(...scaled(piece)) }
    const cloth = new Cloth(), skin = root.getObjectByName('Skin'), body = scaled(skin), wall = [], near = p => abs(p.x) < 175 && p.y > throat.y - 160 && p.y < throat.y + 120
    for (const [list, faces] of [[worn, drawn], [body, skin.geometry.index.array]]) for (let i = 0; i < faces.length; i += 3) {
      if (!(i % 768) && spent()) yield
      const t = [0, 1, 2].map(k => list[faces[i+k]])
      if (t.some(near)) for (const p of t) wall.push(p.x, p.y, p.z)
    }
    const loop = yield* loopedScarf({ neck, front: lying(frontAt(drawn, worn, 125)), over: reach(drawn, worn.map(p => p.clone().divideScalar(1000)), ['x', 'y', 'z'], 0), wall, low }, cloth, spent), hair = root.getObjectByName('Hair')
    yield* put('Scarf', cloth, woven('wool ' + o.scarfPattern, dyes.scarf, 72, (u, v) => [(wool[o.scarfPattern] ?? motifs[o.scarfPattern])(u, v), .84 + .16*abs(sin(PI*12*u)) - .05*cos(tau*18*v)], dyes.scarfAccent), { name: 'wool', roughness: .95 })
    if (hair) yield* overScarf(hair, mm, loop, spent, tail)
  }
}
