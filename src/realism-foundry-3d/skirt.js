import { Bone, Matrix4, Quaternion, Vector3 } from 'three'
import { figurePart } from './merged-figure.js'
import { mapped } from './steps.js'

// A skirt on the shared body, for a skirt of its own or the lower half of a dress.
//
// The cloth is one closed tube. At rest every ring is the outline of the hips and
// legs at that height, pulled taut round both, and hangs from what stands out above.
// A grid of extra joints under the hips carries it. Whatever the legs do, `skirtHanger`
// lays the rings round them again in their new place, keeps the girth of the cloth and
// moves the joints. A clip or a statue then needs no code of its own.
//
// Metres in the figure's own frame, +X to its left, +Y up and +Z forward.

export const skirtCuts = ['trousers', 'wide', 'shorts', 'skirt', 'dress']
const ways = 48, columns = 12, tau = Math.PI*2
/** Shares of the way from the hip to the knee where the joints lie. The first go with the hips as fitted cloth does. */
const shares = [-.05, .08, .24, .45, .66, .86], rows = shares.length, fitted = 3
const across = Array.from({ length: ways }, (_, i) => Math.sin(tau*i/ways)), ahead = Array.from({ length: ways }, (_, i) => Math.cos(tau*i/ways))
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x))
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const mix = (a, b, t) => a + (b - a)*t
const v = (x = 0, y = 0, z = 0) => new Vector3(x, y, z)
const jointName = (row, column) => `Skirt${row}_${column}`

/** How far the points of an outline [x, z, …] reach in every direction. */
function reach(outline, out = new Float64Array(ways).fill(-Infinity)) {
  for (let i = 0; i < outline.length; i += 2) for (let w = 0; w < ways; w++) out[w] = Math.max(out[w], outline[i]*across[w] + outline[i+1]*ahead[w])
  return out
}

/** The taut ring with that reach, as corners [x, z] from the back round the figure's left, and its length. */
function ringOf(reached) {
  let ring = [[-9, -9], [9, -9], [9, 9], [-9, 9]]
  for (let w = 0; w < ways; w++) {
    const next = [], out = p => p[0]*across[w] + p[1]*ahead[w] - reached[w]
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i], b = ring[(i+1)%ring.length], da = out(a), db = out(b)
      if (da <= 0) next.push(a)
      if (da*db < 0) next.push([mix(a[0], b[0], da/(da-db)), mix(a[1], b[1], da/(da-db))])
    }
    ring = next
  }
  // Start where it crosses the middle line behind the figure.
  const start = ring.findIndex((a, i) => a[0] <= 0 && ring[(i+1)%ring.length][0] > 0), a = ring[start], b = ring[(start+1)%ring.length]
  ring = [[0, mix(a[1], b[1], -a[0]/(b[0]-a[0]))], ...ring.slice(start+1), ...ring.slice(0, start+1)]
  const run = [0]
  ring.forEach((p, i) => { const q = ring[(i+1)%ring.length]; run.push(run[i] + Math.hypot(q[0]-p[0], q[1]-p[1])) })
  return { ring, run, length: run.at(-1) }
}

/** The point a share of the way round a ring. */
function round({ ring, run, length }, share) {
  const at = (share - Math.floor(share))*length
  let i = 0
  while (i < ring.length-1 && run[i+1] < at) i++
  const a = ring[i], b = ring[(i+1)%ring.length], t = (at - run[i])/(run[i+1] - run[i] || 1)
  return [mix(a[0], b[0], t), mix(a[1], b[1], t)]
}

/** The middle of an outline's bounds. */
const mean = outline => { const low = [Infinity, Infinity], high = [-Infinity, -Infinity]; outline.forEach((v, i) => { low[i%2] = Math.min(low[i%2], v); high[i%2] = Math.max(high[i%2], v) }); return [0, 1].map(k => (low[k] + high[k])/2) }

/** Where a surface crosses a height, as [x, z, …]. */
function section(points, index, y) {
  const out = []
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) {
    const a = 3*index[i+k], b = 3*index[i+(k+1)%3], da = points[a+1] - y, db = points[b+1] - y
    if (da*db > 0 || da === db) continue
    const t = da/(da-db)
    out.push(mix(points[a], points[b], t), mix(points[a+2], points[b+2], t))
  }
  return out
}

/**
 * Cuts a skirt at rest. `cloth` and `shirt` are { points, index } of the fitted trousers it replaces and of
 * the shirt, `body` those of what it covers, `joints` maps the hips and legs to their places. Returns the
 * shape for the arms, the bones and the mesh.
 */
export function* cutSkirt({ cloth, body, shirt, joints, size, dress }, spent) {
  const hip = joints.leftUpperLeg, knee = joints.leftLowerLeg, height = share => mix(hip[1], knee[1], share), mm = size/1000
  const extent = ({ points, index }) => { let y = -Infinity; for (const i of index) y = Math.max(y, points[3*i+1]); return y }
  const top = extent(cloth), waist = top + (shirt ? 45 : -4)*mm, hem = height(shares.at(-1))
  const free = waist - 60*mm
  const flare = (dress ? 62 : 42)*mm, step = 8*mm, count = Math.ceil((waist - hem)/step), levels = []
  for (let i = 0; i <= count; i++) {
    if (spent()) yield
    const y = mix(waist, hem, i/count), now = new Float64Array(ways).fill(-Infinity)
    // The fitted waistband dips in front, so take the closed outline a little below it.
    reach(section(cloth.points, cloth.index, Math.min(y, top - 45*mm)), now)
    for (const { points, index } of body) reach(section(points, index, y), now)
    const loose = 1.5*mm + flare*ease(free - y, 0, free - hem)
    for (let w = 0; w < ways; w++) now[w] += loose*(1 - .35*across[w]**2*ease(free - y, 0, 60*mm))
    // A shirt is tucked in, or is the bodice of the dress.
    if (shirt && !i) reach(section(shirt.points, shirt.index, y), now).forEach((r, w) => { now[w] = r + 2*mm })
    // Cloth hangs from the seat, the hips and the belly. It draws in slowly.
    const last = levels.at(-1), fall = (shirt ? .28*(1 - ease(waist - y, 40*mm, 150*mm)) : 0) + .06
    if (last) for (let w = 0; w < ways; w++) now[w] = Math.max(now[w], last.reached[w] - fall*(last.y - y))
    levels.push({ y, reached: now })
  }
  const at = y => {
    const f = clamp((waist - y)/(waist - hem))*count, i = Math.min(count - 1, Math.floor(f)), t = f - i
    return levels[i].reached.map((r, w) => mix(r, levels[i+1].reached[w], t))
  }
  // The band follows the hollow of the back, where a taut ring would stand off.
  const edge = shirt ? section(shirt.points, shirt.index, waist) : section(cloth.points, cloth.index, top - 45*mm), middle = mean(edge)
  const radius = (dx, dz) => {
    let to = 0
    for (let i = 0; i < edge.length; i += 4) {
      const ax = edge[i] - middle[0], az = edge[i+1] - middle[1], bx = edge[i+2] - middle[0], bz = edge[i+3] - middle[1], d = dx*(bz-az) - dz*(bx-ax)
      if (!d) continue
      const t = (ax*(bz-az) - az*(bx-ax))/d, u = (ax*dz - az*dx)/d
      if (t > 0 && u >= 0 && u <= 1) to = Math.max(to, t)
    }
    return to
  }
  const snug = ([x, z], y) => {
    const held = 1 - ease(waist - y, 26*mm, 100*mm), dx = x - middle[0], dz = z - middle[1]
    if (!held) return [x, z]
    const scale = mix(1, Math.min(1, (radius(dx, dz) || 1) + 2*mm/Math.hypot(dx, dz)), held)
    return [middle[0] + dx*scale, middle[1] + dz*scale]
  }
  /** Where a point just below the waist goes when the shirt is tucked in. */
  const inside = (x, z) => {
    const dx = x - middle[0], dz = z - middle[1], scale = Math.min(1, (radius(dx, dz) || 1) - 2*mm/Math.hypot(dx, dz))
    return [middle[0] + dx*scale, middle[1] + dz*scale]
  }
  return { waist, hem, free, size, dress, at, inside, snug, heights: shares.map(height) }
}

/** The angle that keeps both hands off a skirt, and turns the arms by it: the rest pose itself gets wider. */
export function* clearArms(skirt, points, joints, { list, carried, first = 0, count, gap }, spent) {
  if (spent()) yield
  const names = list.map(([name]) => name), arm = side => new Set(names.flatMap((name, i) => name.startsWith(side) && /UpperArm|LowerArm|Hand|Thumb|Index|Middle|Ring|Little/.test(name) ? [i] : []))
  const sides = [['left', 1], ['right', -1]].map(([side, sign]) => ({ sign, own: arm(side), at: joints[names.indexOf(side + 'UpperArm')], ids: [] }))
  const near = []
  for (const side of sides) for (let i = first; i < first + count; i++) {
    if (!(i & 1023) && spent()) yield
    let w = 0
    for (let k = 0; k < 4; k++) if (side.own.has(carried[8*i+k])) w += carried[8*i+4+k]/255
    if (w) { side.ids.push([i, w]); if (w > .999 && side.sign > 0) near.push([points[3*i], points[3*i+1], points[3*i+2]]) }
  }
  const [cx, cy] = sides[0].at, rings = new Map(), step = .01*skirt.size
  const ringAt = y => { const key = Math.round(y/step); if (!rings.has(key)) rings.set(key, ringOf(skirt.at(key*step))); return rings.get(key) }
  // How deep a point lies inside the ring, along x.
  const room = angle => {
    const c = Math.cos(angle), s = Math.sin(angle)
    let least = Infinity
    for (const [px, py, z] of near) {
      const x = cx + (px-cx)*c - (py-cy)*s, y = cy + (px-cx)*s + (py-cy)*c
      if (y > skirt.waist || y < skirt.hem) continue
      const { ring } = ringAt(y)
      let edge = -Infinity
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i+1)%ring.length]
        if (Math.min(a[1], b[1]) > z || Math.max(a[1], b[1]) < z || a[1] === b[1]) continue
        edge = Math.max(edge, mix(a[0], b[0], (z-a[1])/(b[1]-a[1])))
      }
      least = Math.min(least, x - edge)
    }
    return least
  }
  let low = 0, high = .5
  if (spent()) yield
  if (room(0) >= gap) return 0
  if (spent()) yield
  for (let i = 0; i < 12; i++) { if (spent()) yield; const middle = (low + high)/2; if (room(middle) < gap) low = middle; else high = middle }
  for (const { sign, own, at, ids } of sides) {
    const swing = (p, i, w) => {
      const a = sign*high*w, c = Math.cos(a), s = Math.sin(a), x = p[i] - at[0], y = p[i+1] - at[1]
      p[i] = at[0] + x*c - y*s; p[i+1] = at[1] + x*s + y*c
    }
    for (const [i, w] of ids) swing(points, 3*i, w)
    joints.forEach((joint, i) => { if (own.has(i) && joint !== at) swing(joint, 0, 1) })
  }
  return high
}

/** The extra joints, straight under the hips with the figure's own axes. */
export function skirtBones(bones, skirt) {
  const hips = bones.get('hips'), at = hips.getWorldPosition(v())
  skirt.first = bones.size
  skirt.heights.forEach((y, row) => {
    const ring = ringOf(skirt.at(y))
    for (let c = 0; c < columns; c++) {
      const bone = new Bone(), [x, z] = round(ring, c/columns)
      bone.name = jointName(row, c)
      bone.position.set(x, y, z).sub(at)
      hips.add(bone)
      bones.set(bone.name, bone)
    }
  })
  hips.updateMatrixWorld(true)
}

/**
 * The cloth itself: rows from the waist down, a turned hem, and shares of its joints. `follow(point)` gives the bones
 * under a point above the first joints, `seat(point)` those of fitted trousers. Without a rig neither is needed.
 * Tones are factors on the dye.
 */
export function* skirtSurface(skirt, { low, follow, seat, period, coat, apron, vest }, spent) {
  const { waist, free, size, dress, heights, first } = skirt, mm = size/1000
  const hem = apron === 'short' ? heights[3] : skirt.hem - (apron ? 37*mm : 0)
  const sides = apron ? low ? 14 : 40 : coat ? low ? 36 : 60 : low ? 24 : 96, part = { position: [], index: [], tones: [], uv: [], ties: [] }
  // Down the cloth: height, how far it stands off the ring and how bright it is.
  const band = (dress ? 24 : 32)*mm, line = []
  const drop = waist - hem
  if (apron) line.push([waist, 0, .92], [waist - band, 0, .98])
  else if (coat) line.push([heights[0], 0, 1])
  else if (low) line.push([waist, 0, .8], [waist - band, 0, .9])
  else {
    line.push([waist, -3*mm, .5], [waist, 1.2*mm, .85], [waist - 2*mm, 2*mm, .96], [waist - band + 2*mm, 2*mm, .96], [waist - band, 1*mm, .8], [waist - band - 1*mm, 0, .62], [waist - band - 5*mm, 0, .95])
  }
  // A coarse cloth has its corners where the joints lie, so it covers what they cover.
  if (coat) {
    for (let r = 1; r < rows; r++) {
      const n = low ? 2 : 4
      for (let i = 1; i <= n; i++) line.push([mix(heights[r-1], heights[r], i/n), 0, 1])
    }
    line.pop()
    line.push([hem + 20*mm, 0, .98])
  } else if (low) heights.filter(y => y >= hem).forEach((y, r) => { if (r > 1) line.push([(y + heights[r-1])/2, 0, 1]); line.push([y, 0, 1]) })
  else for (let from = line.at(-1)[0], i = 1; i <= 26; i++) line.push([mix(from, hem + 27*mm, i/26), 0, 1])
  // The stitch line, the edge and the cloth turned up inside.
  if (coat) line.push([hem, 0, .92], [hem, -4*mm, .52], [hem + 30*mm, -5*mm, .36])
  else if (low && apron) line.push([hem, -2*mm, .6])
  else if (low) line.push([hem, -2*mm, .6], [hem + 30*mm, -3*mm, .45])
  else line.push([hem + 25*mm, 0, .97], [hem + 23.5*mm, -.6*mm, .72], [hem + 22*mm, 0, .97], [hem + 11*mm, .3*mm, 1], [hem + 1*mm, .3*mm, .98], [hem, -.5*mm, .8], [hem + 1*mm, -1.6*mm, .55], [hem + 24*mm, -2.2*mm, .45])
  if (skirt.edge && !coat) {
    // At a bend, the cloth of the skirt follows the coat across the crease.
    const bottom = line.findIndex(([y]) => y <= heights[0])
    line.splice(0, bottom, [waist, 0, .88])
  }
  const girth = ringOf(skirt.at(mix(waist, hem, .5))).length, tiles = Math.max(1, Math.round(girth/period))
  const deep = (coat ? 8 : dress ? 20 : 11)*mm, folds = 8
  for (const [row, [y, off, tone]] of line.entries()) {
    if (spent()) yield
    const ring = ringOf(skirt.at(y)), t = ease(free - y, 40*mm, free - hem + 60*mm)
    // The coat clears the folds underneath. A dress flares a little less over the upper thigh.
    const extra = apron ? mix(vest ? 18 : 8, 19, ease(waist - y, 0, 30*mm)) + (dress ? 18 : 6)*t : coat ? 19 + (dress ? 22 : 12)*t : skirt.edge && dress ? -6*ease(free - y, 40*mm, 120*mm)*(1-t) : 0
    const point = share => {
      const [[x, z], [a, b], [c, d]] = [0, -.5/sides, .5/sides].map(by => skirt.snug(round(ring, share + by), y)), l = Math.hypot(c-a, d-b) || 1
      // Uneven, soft folds, only outwards. The ring keeps the least room.
      const turn = tau*share, wave = .5 + .5*Math.cos(folds*turn + .9*Math.sin(2*turn + .6) + .5), out = off + deep*t*wave + extra*mm
      // Bridge the last button and the two points of a waistcoat, tapering into the lap.
      const relief = apron && vest ? 17*mm*(1 - ease(waist-y, 85*mm, 175*mm)) : 0
      return [x + out*(d-b)/l, y, z - out*(c-a)/l + relief*(1 - ease(Math.abs(share-.5), .19, .29))]
    }
    // An apron wraps the hips but leaves the back open. The waistband
    // and its knot are cut on this same ring.
    if (apron && !row) part.belt = point
    // Which joints it hangs from.
    let r = 0
    while (r < rows-2 && y < heights[r+1]) r++
    const down = clamp((heights[r] - y)/(heights[r] - heights[r+1]))
    for (let s = 0; s <= sides; s++) {
      // The fronts part below the buttons, with a returned facing inside each edge.
      const span = coat && .5 - (52 + 42*t)*mm/ring.length
      const share = apron ? .5 + (2*s/sides - 1)*mix(.191, .148, ease(waist - y, 0, .18*size)) : coat ? (1 + (2*s/sides - 1)*span)%1 : s/sides%1, p = point(share), i = part.position.length/3
      part.position.push(...p)
      part.tones.push(tone)
      part.uv.push(s/sides*tiles, y/period)
      if (y > heights[0]) part.ties.push(p)
      else {
        const f = share*columns, c = Math.floor(f), t = f - c
        const parts = [[r, c, (1-down)*(1-t)], [r, c+1, (1-down)*t], [r+1, c, down*(1-t)], [r+1, c+1, down*t]]
        const weights = parts.map(([,, w]) => Math.round(255*w)), most = weights.indexOf(Math.max(...weights))
        weights[most] += 255 - weights.reduce((a, b) => a + b)
        part.ties.push([parts.map(([r, c], k) => weights[k] ? first + r*columns + c%columns : 0), weights])
      }
      if (row && s < sides) { const a = i - sides - 1; part.index.push(a, a+1, i, a+1, i+1, i) }
    }
  }
  if (coat) finishCoat(part, skirt.edge, sides, line.length, mm)
  part.sides = sides
  part.tie = i => Array.isArray(part.ties[i][0]) ? part.ties[i] : follow(v(...part.ties[i]))
  // What the hanger must know, also in a saved file: reach per joint row in tenths of a millimetre, and the bones the upper rows go with.
  if (seat) part.keep = { reach: heights.map(y => Array.from(skirt.at(y), r => Math.round(r*1e4))),
    carry: (yield* mapped(heights.slice(0, fitted), y => { const ring = ringOf(skirt.at(y)); return Array.from({ length: columns }, (_, c) => { const [x, z] = round(ring, c/columns); return seat(v(x, y, z)).map(a => [...a]) }) }, spent)).flat() }
  return part
}

// Join unlike subdivisions along the hip by advancing whichever edge makes the shorter
// diagonal. The shared vertices use exactly the jacket's weights, including in a GLB.
function finishCoat(part, edge, sides, rows, mm) {
  const { position, tones, ties, index } = part, at = i => v().fromArray(position, 3*i)
  const add = (p, tie, tone) => {
    position.push(...p.toArray())
    ties.push(tie)
    return tones.push(tone) - 1
  }
  part.seam = tones.length
  const upper = edge.map(([p, tie]) => add(p, tie, 1))
  let a = 0, b = 0
  while (a + 1 < upper.length || b < sides) {
    const next = b === sides || a + 1 < upper.length && at(upper[a+1]).distanceToSquared(at(b)) < at(upper[a]).distanceToSquared(at(b+1))
    if (next) { index.push(upper[a], upper[a+1], b); a++ }
    else { index.push(upper[a], b+1, b); b++ }
  }
  for (const side of [-1, 1]) {
    let last
    for (let r = 0; r < rows - 2; r++) {
      const i = r*(sides+1) + (side < 0 ? 0 : sides), p = at(i), into = at(i-side).sub(p).normalize()
      const turn = add(p.clone().addScaledVector(into, -mm).setZ(p.z - 4*mm), ties[i], .62)
      const under = add(p.clone().addScaledVector(into, 14*mm).setZ(p.z - 4.5*mm), ties[i], .38)
      const row = [i, turn, under]
      if (last) for (let j = 0; j < 2; j++) index.push(last[j], last[j+1], row[j], row[j], last[j+1], row[j+1])
      last = row
    }
  }
}

/** Smooth across the closing seam of the tube. */
export function closeSeam(normal, sides) {
  for (let i = 0; i < normal.length/3; i += sides + 1) {
    const j = i + sides, n = [0, 1, 2].map(k => normal[3*i+k] + normal[3*j+k]), l = Math.hypot(...n) || 1
    for (let k = 0; k < 3; k++) normal[3*i+k] = normal[3*j+k] = n[k]/l
  }
}

const frame = (side, down) => {
  const x = side.clone().normalize(), z = x.clone().cross(down).normalize().negate()
  return new Matrix4().makeBasis(x, z.clone().cross(x), z)
}

/** The figure in a loaded scene: what its hips hang under. */
const figureOf = root => root.getObjectByName('hips')?.parent

/**
 * Lays the skirt of a figure round its legs as they are now. Returns null for a figure without one.
 * `skeleton` is the figure's own, or one of copied bones in the same order, bound at rest.
 */
export function skirtHanger(root, skeleton) {
  const mesh = figurePart(root, 'Skirt') ?? figurePart(root, 'Coattails') ?? figurePart(root, 'ApronSkirt'), kept = (figureOf(root) ?? root).userData.skirt
  if (!kept || !mesh?.isSkinnedMesh) return null
  const { bones, boneInverses } = skeleton, find = name => bones.findIndex(b => b.name === name)
  const joints = Array.from({ length: rows }, (_, r) => Array.from({ length: columns }, (_, c) => find(jointName(r, c))))
  const hips = bones[find('hips')], rest = boneInverses.map(m => v().setFromMatrixPosition(m.clone().invert()))
  const legs = ['left', 'right'].map(side => ({ thigh: find(side + 'UpperLeg'), shin: find(side + 'LowerLeg'), hip: rest[find(side + 'UpperLeg')], knee: rest[find(side + 'LowerLeg')] }))
  const start = joints.map(row => row.map(i => rest[i].clone().sub(rest[find('hips')]))), size = legs[0].hip.distanceTo(legs[0].knee)/.415
  // The bearing points of the legs and seat, in what covers them: the outermost ones in each direction at each height.
  // Shorts leave the legs bare below, and the skin may be cut away underneath.
  const samples = []
  for (const name of ['Briefs', 'Legs', 'Trousers']) {
    const g = figurePart(root, name)?.geometry
    if (!g) continue
    const { position, normal, skinIndex, skinWeight } = g.attributes, most = new Map()
    for (let i = 0; i < position.count; i++) {
      const p = v().fromBufferAttribute(position, i), side = Number(p.x < 0), { hip, knee } = legs[side]
      const share = (hip.y - p.y)/(hip.y - knee.y)
      if (share < -.15 || share > 1.95) continue
      const x = p.x - mix(hip.x, knee.x, clamp(share)), z = p.z - mix(hip.z, knee.z, clamp(share))
      const key = [side, Math.floor(share/.05), Math.floor((Math.atan2(x, z)/tau + .5)*20)].join(), far = Math.hypot(x, z)
      if (far > (most.get(key)?.far ?? -1)) most.set(key, { far, p, n: v().fromBufferAttribute(normal, i), side, share, bones: [0, 1, 2, 3].map(k => [skinIndex.getComponent(i, k), skinWeight.getComponent(i, k)]).filter(([, w]) => w) })
    }
    samples.push(...most.values())
  }
  const moves = boneInverses.map(() => new Matrix4()), base = new Matrix4(), blend = new Matrix4(), inverse = new Matrix4()
  const carry = ([index, weight], p, out) => {
    const e = blend.elements.fill(0)
    index.forEach((b, k) => { const m = moves[b].elements; for (let i = 0; i < 16; i++) e[i] += weight[k]/255*m[i] })
    return out.copy(p).applyMatrix4(blend)
  }
  const placed = samples.map(() => v()), outward = samples.map(() => v())
  // A coarse cloth cuts across the legs between its corners, so it keeps further off.
  const apron = figurePart(root, 'ApronSkirt'), outer = figurePart(root, 'Coattails') ?? apron
  // Low-detail trousers have long faces and widely spaced rings.
  const band = (outer && outer.geometry.attributes.position.count < 800 ? .22 : .1)*legs[0].hip.distanceTo(legs[0].knee)
  const clear = (outer ? .016 : mesh.geometry.index.count < 3000 ? .011 : .007)*size
  function update() {
    base.identity()
    if (hips.parent) base.copy(hips.parent.matrixWorld).invert()
    bones.forEach((bone, i) => { if (i < joints[0][0] || joints[0][0] < 0) moves[i].multiplyMatrices(base, bone.matrixWorld).multiply(boneInverses[i]) })
    samples.forEach((s, i) => {
      const at = placed[i].set(0, 0, 0), out = outward[i].set(0, 0, 0), p = v()
      let sum = 0
      for (const [b, w] of s.bones) {
        at.addScaledVector(p.copy(s.p).applyMatrix4(moves[b]), w)
        out.addScaledVector(p.copy(s.n).transformDirection(moves[b]), w)
        sum += w
      }
      at.divideScalar(sum)
    })
  }
  // A sharply folded knee brings the calf up behind the thigh, and the hem rides up with it.
  function lifted(leg) {
    const { hip, knee, thigh } = legs[leg], long = hip.y - knee.y, p = v(), hem = shares.at(-1)
    inverse.copy(moves[thigh]).invert()
    let top = -Infinity
    samples.forEach((s, i) => {
      if (s.side !== leg || s.share <= 1.02) return
      p.copy(placed[i]).applyMatrix4(inverse)
      const back = Math.max(0, Math.hypot(p.x - knee.x, p.z - knee.z) - .125*size)
      top = Math.max(top, p.y - knee.y - 1.5*back)
    })
    return clamp((long - top - .012*size)/(hem*long), .45, 1)
  }
  // How far one thigh lies over the other, from 0 to 1. Both are bent then.
  function over() {
    const lean = legs.map(({ thigh }) => -moves[thigh].elements[5])
    return ease(Math.abs(lean[0] - lean[1]), .1, .25)*Math.min(...lean.map(y => ease(1 + y, .08, .5)))
  }
  // Legs that do not mirror each other turn the creases at the hips unevenly, and linear skinning would tear the cloth
  // open there. So the turns even out between neighbours.
  function turned(now) {
    const [a, b] = legs.map(({ thigh }) => v(0, -1, 0).transformDirection(moves[thigh]))
    const by = ease(Math.hypot(a.x + b.x, a.y - b.y, a.z - b.z), .05, .2)*Math.min(...[a, b].map(d => ease(1 + d.y, .08, .5)))
    if (!by && !outer) return
    const turns = now.map((row, r) => row.map((m, c) => new Quaternion().setFromRotationMatrix(turn.multiplyMatrices(m, own[r][c]))))
    const sum = new Quaternion(), above = new Quaternion().setFromRotationMatrix(moves[bones.indexOf(hips)])
    for (let pass = 0; pass < 4; pass++) for (const r of [0, 1, 2, 3]) for (let c = 0; c < columns; c++) {
      const mine = turns[r][c], around = [r ? turns[r-1][c] : above, turns[r+1][c], turns[r][(c+1)%columns], turns[r][(c+columns-1)%columns]]
      sum.set(0, 0, 0, 0)
      for (const q of around) { const s = Math.sign(q.dot(mine)) || 1; sum.set(sum.x + s*q.x, sum.y + s*q.y, sum.z + s*q.z, sum.w + s*q.w) }
      mine.slerp(sum.normalize(), outer ? .44 : .5*by)
    }
    return turns
  }
  /** Rings in the figure's frame: per row the points of the joints. */
  function lay(first) {
    update()
    const raised = legs.map((_, i) => 1 - lifted(i)), out = [], crossed = over()
    const downs = legs.map(({ thigh }) => v(0, -1, 0).transformDirection(moves[thigh])), fronts = legs.map(({ thigh }) => v(0, 0, 1).transformDirection(moves[thigh])), bent = downs.map(d => ease(1 + d.y, .08, .5))
    for (let r = 0; r < rows; r++) {
      const fit = c => carry(kept.carry[r*columns + c], rest[joints[r][c]], v())
      if (r < 2) { out.push(joints[r].map((_, c) => fit(c))); continue }
      const centres = legs.map(({ hip, knee, thigh }, i) => {
        const share = shares[r]*(1 - .5*raised[i]*ease(shares[r], .2, .86))
        return v().lerpVectors(hip, knee, share).applyMatrix4(moves[thigh])
      })
      const middle = centres[0].clone().add(centres[1]).multiplyScalar(.5), between = centres[0].clone().sub(centres[1]).normalize()
      const up = downs[0].clone().add(downs[1]).negate()
      up.addScaledVector(between, -up.dot(between)).normalize()
      const front = fronts[0].clone().add(fronts[1])
      front.addScaledVector(up, -front.dot(up)).normalize()
      const left = up.clone().cross(front), outline = [], q = v()
      for (const [i, p] of placed.entries()) {
        if (samples[i].share > 1.02) continue
        q.copy(p).sub(middle)
        if (Math.abs(q.dot(up)) < band) outline.push(q.dot(left), q.dot(front))
      }
      const body = reach(outline)
      if (first) {
        // What the cut leaves free at rest, by direction. Its middle is that of the thighs.
        const free = kept.reach[r].map((v, w) => v/1e4 - middle.x*across[w] - middle.z*ahead[w] - body[w])
        first[r] = { free, girth: ringOf(kept.reach[r].map(v => v/1e4)).length, seen: ringOf(body.map((b, w) => b + free[w])) }
      }
      const { free, girth, seen } = first ? first[r] : rested[r]
      // On a lap the cloth lies on the thighs and under them. Elsewhere it keeps its girth.
      const lap = ease(1 - Math.abs(up.y)*(up.y < 0 ? 1 - crossed : 1), .25, .8), upright = [left.y, front.y], long = Math.hypot(...upright) || 1
      const least = free.map(f => Math.min(clear, f)), extra = free.map((f, w) => { const rise = (across[w]*upright[0] + ahead[w]*upright[1])/long; return (f - least[w])*(1 - lap*(rise < 0 ? 1 - .1*(1 + rise) : .9*rise)) })
      const slack = extra.reduce((sum, e) => sum + e, 0)*tau/ways, taut = body.reduce((sum, b, w) => sum + b + least[w], 0)*tau/ways
      const loose = first ? 1 : slack > 1e-6 ? clamp((girth - taut)/slack, .1, 1) : 0
      const ring = ringOf(body.map((b, w) => b + least[w] + extra[w]*loose))
      // Even steps round the cloth, turned to lie as near their places at rest as they can.
      const marks = 48, points = Array.from({ length: marks }, (_, i) => round(ring, i/marks)), aim = Array.from({ length: columns }, (_, c) => round(seen, c/columns))
      const match = turn => aim.reduce((sum, [x, z], c) => { const [a, b] = points[(c*marks/columns + turn + marks)%marks]; return sum + a*x + b*z }, 0)
      let best = 0
      for (let turn = -10; turn <= 10; turn++) if (match(turn) > match(best) + 1e-9) best = turn
      const [a, b, c] = [match(best-1), match(best), match(best+1)], phase = (best + clamp(.5*(a - c)/((a - 2*b + c) || 1), -.5, .5))/marks
      out.push(Array.from({ length: columns }, (_, c) => {
        const [x, z] = round(ring, c/columns + phase), p = middle.clone().addScaledVector(left, x).addScaledVector(front, z)
        // Behind a raised thigh the crease follows the seat, as fitted cloth does.
        const turn = tau*c/columns, side = .5 + .5*Math.sin(turn)
        // The calf lifts the hem behind the knee. In front it stays further down.
        p.addScaledVector(up, .5*Math.cos(turn)*mix(raised[1], raised[0], side)*ease(shares[r], .2, .86)*shares[r]*legs[0].hip.distanceTo(legs[0].knee))
        const seat = r < fitted ? mix(bent[1], bent[0], side)*ease(Math.cos(turn), -.1, .6) : 0
        return seat ? p.lerp(fit(c).addScaledVector(front, -.018*size*seat*(r - 1)), seat) : p
      }))
    }
    return out
  }
  const rested = []
  hips.updateWorldMatrix(true, true)
  // Learn the free room at rest from the bind pose, whatever pose the bones have now.
  const world = bones.map(b => b.matrixWorld.clone()), parent = hips.parent?.matrixWorld.clone()
  bones.forEach((b, i) => { b.matrixWorld.copy(boneInverses[i]).invert(); if (parent) b.matrixWorld.premultiply(parent) })
  const still = lay(rested)
  bones.forEach((b, i) => b.matrixWorld.copy(world[i]))
  const frames = grid => grid.map((row, r) => row.map((_, c) => frame(row[(c+1)%columns].clone().sub(row[(c+columns-1)%columns]), grid[Math.min(rows-1, r+1)][c].clone().sub(grid[Math.max(0, r-1)][c]))))
  const own = frames(still).map(row => row.map(m => m.transpose()))
  // Where a rest point lies on the cloth, as shares of its joints. A body part keeps under its own cloth
  // where the rings cannot see it, such as the seat behind a raised thigh.
  const bearing = samples.flatMap((s, i) => {
    if (s.share > .6) return []
    let r = 0
    while (r < rows-2 && s.share > shares[r+1]) r++
    const down = clamp((s.share - shares[r])/(shares[r+1] - shares[r])), row = still[r].map((p, c) => p.clone().lerp(still[r+1][c], down))
    let near, best = Infinity
    for (let c = 0; c < columns; c++) {
      const a = row[c], b = row[(c+1)%columns], x = b.x - a.x, z = b.z - a.z, t = clamp(((s.p.x-a.x)*x + (s.p.z-a.z)*z)/(x*x + z*z)), far = Math.hypot(a.x + t*x - s.p.x, a.z + t*z - s.p.z)
      if (far < best) { best = far; near = [c, t] }
    }
    const [c, t] = near
    if (best > .12*size) return []
    const cell = [[r, c], [r, (c+1)%columns], [r+1, c], [r+1, (c+1)%columns]], weights = [(1-down)*(1-t), (1-down)*t, down*(1-t), down*t]
    return [{ i, cell, weights, off: v(), on: cell.reduce((on, [r, c], k) => on.addScaledVector(still[r][c], weights[k]), v()) }]
  })
  function push(grid) {
    const on = v(), out = v(), side = v(), fall = v()
    // Taut from the hips to a raised thigh, the cloth spans the groin and does not go down into it.
    for (let c = 0; c < columns; c++) {
      const turn = tau*c/columns, front = ease(-Math.cos(turn), 0, .5)
      if (!front) continue
      out.set(Math.sin(turn), 0, -Math.cos(turn)).transformDirection(moves[bones.indexOf(hips)])
      for (const r of [1, 2]) {
        const a = grid[r-1][c], b = grid[r+1][c], p = grid[r][c]
        fall.subVectors(b, a)
        side.subVectors(p, a)
        on.copy(a).addScaledVector(fall, clamp(side.dot(fall)/fall.lengthSq())).sub(p)
        if (on.dot(out) > 0) p.addScaledVector(on, .65*front)
      }
    }
    // With one thigh over the other the hip turns further than the crease can follow, so the cloth evens out there.
    const apart = over()
    if (apart) for (let pass = 0; pass < 3; pass++) for (const r of [2, 1, 3]) for (let c = 0; c < columns; c++) grid[r][c].lerp(on.addVectors(grid[r-1][c], grid[r+1][c]).multiplyScalar(.5), .5*apart)
    for (let pass = 0; pass < 9; pass++) {
      // Between two joints that turn differently the cloth does not follow the straight line.
      if (!(pass%3)) {
        const now = frames(grid).map((row, r) => row.map((m, c) => m.multiply(own[r][c])))
        for (const { cell, weights, on, off } of bearing) {
          off.set(0, 0, 0)
          cell.forEach(([r, c], k) => off.addScaledVector(side.subVectors(on, still[r][c]).applyMatrix4(now[r][c]), weights[k]))
        }
      }
      for (const { i, cell, weights, off } of bearing) {
        const [a, b, c, d] = cell.map(([r, c]) => grid[r][c])
        on.copy(off)
        ;[a, b, c, d].forEach((p, k) => on.addScaledVector(p, weights[k]))
        out.crossVectors(side.subVectors(b, a).add(d).sub(c), fall.subVectors(c, a).add(d).sub(b)).normalize()
        // Folded cloth faces any way. Only move it the way the body faces too.
        if (out.dot(outward[i]) < .3) continue
        const deep = on.sub(placed[i]).negate().dot(out) + clear
        if (deep <= 0 || deep > .12*size) continue
        const sum = weights.reduce((s, w) => s + w*w, 0)
        ;[a, b, c, d].forEach((p, k) => p.addScaledVector(out, .7*deep*weights[k]/sum))
      }
    }
    if (outer) {
      const pelvis = moves[bones.indexOf(hips)], down = i => v(0, -1, 0).transformDirection(moves[i])
      const bend = legs.map(({ thigh, shin }) => ease(1 - down(thigh).dot(down(shin)), .05, .6))
      const rise = legs.map(({ thigh }) => ease(1 - moves[thigh].elements[5], .04, .52))
      for (let c = 0; c < columns; c++) {
        const turn = tau*c/columns, left = .5 + .5*Math.sin(turn)
        // Draw the back of the hem up as the calf folds under it.
        const lift = ease(Math.cos(turn), .1, .7)*mix(bend[1], bend[0], left)
        for (let r = rows-1; r > 2; r--) grid[r][c].lerp(grid[r-1][c], lift*.22*(r-2))
        // Stiff cloth spans the crease from waist to lap above a raised thigh.
        const weight = mix(rise[1], rise[0], left)*ease(-Math.cos(turn), .1, .6)
        if (!weight) continue
        const fixed = on.copy(still[0][c]).add(v(0, .08*size, 0)).applyMatrix4(pelvis)
        for (let r = 0; r < 3; r++) {
          const p = grid[r][c], t = (r + 1)/4
          side.copy(fixed).lerp(grid[3][c], t)
          p.lerp(side, weight)
        }
      }
    }
    // The free edges of an open apron have no back panel pulling them flat.
    // Spread a local lift over adjacent rings instead of leaving a sharp corner.
    if (apron) for (let pass = 0; pass < 2; pass++) for (let r = 1; r < rows-1; r++) {
      const t = (shares[r] - shares[r-1])/(shares[r+1] - shares[r-1])
      for (let c = 0; c < columns; c++) grid[r][c].lerp(on.copy(grid[r-1][c]).lerp(grid[r+1][c],t), .64)
    }
    return grid
  }
  const local = new Matrix4(), turn = new Matrix4(), quaternion = new Quaternion(), unused = v(), one = v()
  return {
    bones: joints.flat().map(i => bones[i]),
    /** Call it after the legs have moved, with their matrices up to date. */
    hang() {
      const grid = push(lay()), now = frames(grid)
      inverse.copy(hips.matrixWorld).invert()
      if (hips.parent) inverse.multiply(hips.parent.matrixWorld)
      const uneven = turned(now)
      grid.forEach((row, r) => row.forEach((p, c) => {
        const bone = bones[joints[r][c]]
        turn.multiplyMatrices(now[r][c], own[r][c])
        if (uneven) turn.makeRotationFromQuaternion(uneven[r][c])
        // The rounding of the rest ring stays with the cloth.
        p.add(one.copy(rest[joints[r][c]]).sub(still[r][c]).applyMatrix4(turn))
        local.multiplyMatrices(inverse, turn.setPosition(p))
        local.decompose(bone.position, quaternion, unused)
        bone.quaternion.copy(quaternion)
        bone.updateMatrixWorld(true)
      }))
    },
    /** Back to the cut's own place. */
    reset() {
      start.forEach((row, r) => row.forEach((p, c) => { const bone = bones[joints[r][c]]; bone.position.copy(p); bone.quaternion.identity() }))
      hips.updateMatrixWorld(true)
    }
  }
}
