import { BufferAttribute, ClampToEdgeWrapping, Color, DataTexture, DoubleSide, LinearFilter, LinearMipmapLinearFilter, RepeatWrapping, SRGBColorSpace, Vector3 } from 'three'
import { Cut, reach } from './jackets.js'

// Tucked shirts, leather braces and the knitted Christmas jumper for people.js.
// Everything is built in metres in the figure's rest pose before bones are posed.

const { abs, atan2, cos, hypot, max, min, round, sign, sin, PI } = Math
const tau = 2*PI
const clamp = (x, a = 0, b = 1) => min(b, max(a, x))
const mix = (a, b, t) => a + (b - a)*t
const ease = (x, a, b) => { const t = clamp((x - a)/(b - a)); return t*t*(3 - 2*t) }
const byte = value => min(255, max(0, round(255*value)))
const mean = points => points.reduce((sum, p) => sum.add(p), new Vector3()).divideScalar(points.length)

export const bracesStyles = ['none', 'leather']
export const bracesColours = {
  brown: 0x4b2e1b,
  tan: 0x8b5a2b,
  black: 0x1e1d1c,
  oxblood: 0x521d1a
}

function rimsOf(index) {
  const edges = new Map(), rings = []
  for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) {
    const a = index[i+k], b = index[i+(k+1)%3]
    if (!edges.delete(b + ',' + a)) edges.set(a + ',' + b, [a, b])
  }
  const next = new Map(edges.values())
  while (next.size) {
    const ring = []
    let i = next.keys().next().value
    while (next.has(i)) {
      ring.push(i)
      const j = next.get(i)
      next.delete(i)
      i = j
    }
    rings.push(ring)
  }
  return rings
}

function pointsOf(mesh) {
  const p = mesh.geometry.attributes.position
  return Array.from({ length: p.count }, (_, i) => new Vector3().fromBufferAttribute(p, i))
}

/** Measures the top rim of the trousers so a shirt and placket can tuck cleanly inside it. */
export function trouserTuck(legs, size) {
  const points = pointsOf(legs), mm = size/1000
  const waistRing = rimsOf(legs.geometry.index.array).map(r => r.map(i => points[i])).sort((a, b) => mean(b).y - mean(a).y)[0]
  const centre = mean(waistRing)
  const samples = waistRing.map(p => {
    const dx = p.x - centre.x, dz = p.z - centre.z
    return { a: atan2(dx, dz), y: p.y, r: hypot(dx, dz) }
  }).sort((a, b) => a.a - b.a)
  const atAngle = a => {
    const n = samples.length
    let i = samples.findIndex(s => s.a >= a)
    if (i < 0) i = 0
    const prev = samples[(i + n - 1)%n], next = samples[i]
    let span = next.a - prev.a
    if (span <= 0) span += tau
    let off = a - prev.a
    if (off < 0) off += tau
    if (off > span) off = 0
    const t = span > 1e-6 ? clamp(off/span) : 0
    return { y: mix(prev.y, next.y, t), r: mix(prev.r, next.r, t) }
  }
  const front = atAngle(0)
  const inside = (x, z) => {
    const dx = x - centre.x, dz = z - centre.z, r = hypot(dx, dz)
    if (r < 1e-6) return [x, z]
    const target = min(r, max(20*mm, atAngle(atan2(dx, dz)).r - 5*mm))
    return [centre.x + dx*target/r, centre.z + dz*target/r]
  }
  return { waist: front.y, size, centre, waistRing, atAngle, inside }
}

/** Tucks the lower edge of the shirt cleanly inside the trouser waistband. */
export function tuckShirtIntoTrousers(shirt, tuck, pattern) {
  const { geometry } = shirt, { position, uv } = geometry.attributes, index = geometry.index.array
  const mm = tuck.size/1000, cx = tuck.centre.x, cz = tuck.centre.z
  const period = pattern === 'marl' ? .08 : pattern === 'stripes' ? .038 : .06
  const edgeOf = new Float32Array(position.count), waistOf = new Float32Array(position.count), radOf = new Float32Array(position.count)
  for (let i = 0; i < position.count; i++) {
    const dx = position.getX(i) - cx, dz = position.getZ(i) - cz
    const { y, r } = tuck.atAngle(atan2(dx, dz))
    waistOf[i] = y
    radOf[i] = r
    edgeOf[i] = y - 10*mm
  }
  const keep = []
  for (let i = 0; i < index.length; i += 3) {
    if ([0, 1, 2].some(k => position.getY(index[i+k]) > edgeOf[index[i+k]])) keep.push(...index.subarray(i, i+3))
  }
  const used = [...new Set(keep)].sort((a, b) => a - b)
  for (const i of used) {
    const x = position.getX(i), y = position.getY(i), z = position.getZ(i)
    const wy = waistOf[i], wr = radOf[i], edge = edgeOf[i]
    const t = 1 - ease(y, wy - 4*mm, wy + 34*mm)
    if (t <= 0 && y >= edge) continue
    const dx = x - cx, dz = z - cz, r = hypot(dx, dz) || 1e-6
    const target = min(r, max(20*mm, wr - (y < wy ? 6 : 2.5)*mm))
    const nr = mix(r, target, t), nx = cx + dx*nr/r, nz = cz + dz*nr/r, ny = max(y, edge)
    if (pattern !== 'plain' && uv) uv.setXY(i, uv.getX(i) + (nx - x)/period, uv.getY(i) + (ny - y)/period)
    position.setXYZ(i, nx, ny, nz)
  }
  const at = new Map(used.map((i, k) => [i, k]))
  for (const [name, { array, itemSize, normalized }] of Object.entries(geometry.attributes)) {
    const data = new array.constructor(used.length*itemSize)
    for (const [k, i] of used.entries()) for (let n = 0; n < itemSize; n++) data[k*itemSize + n] = array[i*itemSize + n]
    geometry.setAttribute(name, new BufferAttribute(data, itemSize, normalized))
  }
  geometry.setIndex(keep.map(i => at.get(i)))
  geometry.computeVertexNormals()
}

/** Leather braces (suspenders) with a traditional Bavarian chest bar, brass buckles and waistband clips. */
export function* leatherBraces(root, mesh, { bracesColour, detail }, { shirt, legs, shirtTies, mm }, spent) {
  const low = detail === 'low'
  const dye = new Color(bracesColours[bracesColour] ?? bracesColours.brown)
  const ink = factor => dye.clone().multiplyScalar(factor)
  const shirtPts = pointsOf(shirt), shirtIdx = shirt.geometry.index.array
  const rings = rimsOf(shirtIdx).map(r => r.map(i => shirtPts[i])).sort((a, b) => mean(b).y - mean(a).y)
  const neck = rings[0], neckCentre = mean(neck), midZ = neckCentre.z
  const legPts = pointsOf(legs)
  const waistRing = rimsOf(legs.geometry.index.array).map(r => r.map(i => legPts[i])).sort((a, b) => mean(b).y - mean(a).y)[0]
  const waistCentre = mean(waistRing)

  const frontZ = reach(shirtIdx, shirtPts, ['x', 'y', 'z'], midZ - 10*mm)
  const negPts = shirtPts.map(p => new Vector3(p.x, p.y, -p.z))
  const backReach = reach(shirtIdx, negPts, ['x', 'y', 'z'], -(midZ + 10*mm))
  const backZ = (x, y) => { const v = backReach(x, y); return v > -Infinity ? -v : Infinity }
  const topY = reach(shirtIdx, shirtPts, ['x', 'z', 'y'])

  const neckHalfW = max(...neck.map(p => abs(p.x)))
  const waistHalfW = max(...waistRing.map(p => abs(p.x)))
  const shoulderX = neckHalfW + 30*mm
  const frontX = clamp(waistHalfW*.45, 58*mm, 96*mm)
  const backX = clamp(waistHalfW*.35, 44*mm, 78*mm)

  const waistNear = (x, isFront) => {
    const side = waistRing.filter(p => isFront ? p.z >= waistCentre.z : p.z < waistCentre.z)
    let best = side[0], bestD = Infinity
    for (const p of side) { const d = abs(p.x - x); if (d < bestD) { bestD = d; best = p } }
    return best
  }

  const sampleFront = (x, y) => {
    let best = -Infinity
    for (const dx of [-10, -5, 0, 5, 10]) { const z = frontZ(x + dx*mm, y); if (z > best) best = z }
    return best
  }
  const sampleBack = (x, y) => {
    let best = Infinity
    for (const dx of [-10, -5, 0, 5, 10]) { const z = backZ(x + dx*mm, y); if (z < best) best = z }
    return best
  }
  const sampleTop = (x, z) => {
    let best = -Infinity
    for (const dx of [-10, -5, 0, 5, 10]) { const y = topY(x + dx*mm, z); if (y > best) best = y }
    return best
  }

  const leather = new Cut(), hardware = new Cut()
  const profile = low
    ? [[-12, .5, .7], [-9, 3.3, 1.02], [9, 3.3, 1.02], [12, .5, .7]]
    : [[-12.5, .4, .62], [-11.5, 2.7, .9], [-8.5, 3.5, 1.08], [0, 3.7, 1], [8.5, 3.5, 1.08], [11.5, 2.7, .9], [12.5, .4, .62]]

  const frontAnchors = {}, backAnchors = {}
  let yBar = 0, yBackBar = 0, barHalfX = 0, backBarHalfX = 0

  for (const s of [1, -1]) {
    const fw = waistNear(s*frontX, true), bw = waistNear(s*backX, false)
    // Find the shoulder crest along Z at s*shoulderX.
    let apexY = -Infinity, apexZ = midZ
    for (let k = -8; k <= 8; k++) {
      const z = midZ + k*6*mm, y = sampleTop(s*shoulderX, z)
      if (y > apexY) { apexY = y; apexZ = z }
    }
    if (apexY === -Infinity) apexY = mean(neck).y + 10*mm

    // Build front, shoulder arch, and back centerline samples.
    const fSteps = low ? 10 : 24, archSteps = low ? 6 : 12, bSteps = low ? 10 : 24
    const fStartY = fw.y - 6*mm, fEndY = apexY - 24*mm
    const bEndY = bw.y - 6*mm, bStartY = apexY - 24*mm
    const pts = []

    for (let i = 0; i <= fSteps; i++) {
      const t = i/fSteps, y = mix(fStartY, fEndY, t), x = s*mix(frontX, shoulderX, ease(t, .05, .95))
      let z = sampleFront(x, y)
      if (z === -Infinity) z = fw.z
      if (i === 0) z = max(z, fw.z + 2*mm)
      pts.push({ p: new Vector3(x, y, z), n: new Vector3(0, 0, 1), kind: 'front' })
    }
    const fTopZ = pts.at(-1).p.z
    let bTopZ = sampleBack(s*shoulderX, bStartY)
    if (bTopZ === Infinity) bTopZ = bw.z

    for (let i = 1; i < archSteps; i++) {
      const t = i/archSteps, z = mix(fTopZ, bTopZ, t), x = s*shoulderX
      const y = sampleTop(x, z)
      const ny = y > -Infinity ? y : apexY
      const a = mix(0, PI, t)
      pts.push({ p: new Vector3(x, ny, z), n: new Vector3(0, sin(a), cos(a)).normalize(), kind: 'arch' })
    }

    for (let i = 0; i <= bSteps; i++) {
      const t = i/bSteps, y = mix(bStartY, bEndY, t), x = s*mix(shoulderX, backX, ease(t, .05, .95))
      let z = sampleBack(x, y)
      if (z === Infinity) z = bw.z
      if (i === bSteps) z = min(z, bw.z - 2*mm)
      pts.push({ p: new Vector3(x, y, z), n: new Vector3(0, 0, -1), kind: 'back' })
    }

    // Lightly smooth centerline without ever sinking below the sampled cloth surface.
    for (let pass = 0; pass < 2; pass++) {
      const copy = pts.map(item => item.p.clone())
      for (let i = 1; i < pts.length - 1; i++) {
        const avg = copy[i-1].clone().addScaledVector(copy[i], 2).add(copy[i+1]).divideScalar(4)
        if (pts[i].kind === 'front') avg.z = max(avg.z, pts[i].p.z)
        else if (pts[i].kind === 'back') avg.z = min(avg.z, pts[i].p.z)
        else avg.y = max(avg.y, pts[i].p.y)
        pts[i].p.copy(avg)
      }
    }

    // Compute smooth tangents and outward normals along the strap.
    let lastRow
    for (let i = 0; i < pts.length; i++) {
      if (!(i % 8) && spent()) yield
      const prev = pts[max(0, i - 1)].p, next = pts[min(pts.length - 1, i + 1)].p
      const tangent = next.clone().sub(prev).normalize()
      const rawOut = pts[i].n
      const across = new Vector3().crossVectors(tangent, rawOut).normalize()
      // Keep across pointing consistently to +X.
      if (across.x < 0) across.negate()
      const out = new Vector3().crossVectors(across, tangent).normalize()
      const row = profile.map(([u, lift, shade]) => {
        const q = pts[i].p.clone().addScaledVector(across, u*mm).addScaledVector(out, lift*mm)
        return leather.add(q, ink(shade), pts[i].p)
      })
      if (lastRow) leather.join(row, lastRow, false)
      lastRow = row
    }

    frontAnchors[s] = pts[0]
    backAnchors[s] = pts.at(-1)
    yBar = mix(fStartY, apexY, .56)
    yBackBar = mix(bEndY, apexY, .54)
    barHalfX = mix(frontX, shoulderX, ease(.56, .05, .95))
    backBarHalfX = mix(shoulderX, backX, ease(1 - .54, .05, .95))
  }

  // Traditional Bavarian chest bar (Bruststeg) across the front straps.
  const barCols = low ? 6 : 16
  const barProf = low
    ? [[-14, .8, .7], [-10, 4.3, 1.05], [10, 4.3, 1.05], [14, .8, .7]]
    : [[-15, .6, .62], [-13.5, 3.6, .92], [-10, 4.5, 1.18], [-6, 4.6, 1.02], [0, 4.7, 1.14], [6, 4.6, 1.02], [10, 4.5, 1.18], [13.5, 3.6, .92], [15, .6, .62]]
  let lastBar
  for (let i = 0; i <= barCols; i++) {
    if (spent()) yield
    const x = mix(-(barHalfX + 6*mm), barHalfX + 6*mm, i/barCols)
    const row = barProf.map(([dy, lift, shade]) => {
      const y = yBar + dy*mm, z = sampleFront(x, y)
      const safeZ = z > -Infinity ? z : frontZ(0, y)
      const anchor = new Vector3(x, y, safeZ)
      return leather.add(new Vector3(x, y, safeZ + lift*mm), ink(shade), anchor)
    })
    if (lastBar) leather.join(row, lastBar, false)
    lastBar = row
  }

  // Back cross-piece (H-back stabilizer) between the two back straps.
  const backCols = low ? 5 : 12
  const backProf = [[-11, .6, .68], [-8, 4.1, 1], [8, 4.1, 1], [11, .6, .68]]
  let lastBack
  for (let i = 0; i <= backCols; i++) {
    if (spent()) yield
    const x = mix(-(backBarHalfX + 5*mm), backBarHalfX + 5*mm, i/backCols)
    const row = backProf.map(([dy, lift, shade]) => {
      const y = yBackBar + dy*mm, z = sampleBack(x, y)
      const safeZ = z < Infinity ? z : backZ(0, y)
      const anchor = new Vector3(x, y, safeZ)
      return leather.add(new Vector3(x, y, safeZ - lift*mm), ink(shade), anchor)
    })
    if (lastBack) leather.join(lastBack, row, false)
    lastBack = row
  }

  // Brass buckles on the front straps and clips at the 4 trouser waistband attachments.
  const brass = new Color(0xc79e4a), darkBrass = new Color(0x7a5c24)
  const addBox = (cx, cy, cz, dirZ, w, h, d, tone) => {
    const anchor = new Vector3(cx, cy, cz)
    const z0 = cz + dirZ*d*.15, z1 = cz + dirZ*d
    const corners = [
      [cx - w/2, cy + h/2, z0], [cx + w/2, cy + h/2, z0], [cx + w/2, cy - h/2, z0], [cx - w/2, cy - h/2, z0],
      [cx - w/2, cy + h/2, z1], [cx + w/2, cy + h/2, z1], [cx + w/2, cy - h/2, z1], [cx - w/2, cy - h/2, z1]
    ]
    const v = corners.map(([x, y, z], k) => hardware.add(new Vector3(x, y, z), k >= 4 ? tone : darkBrass, anchor))
    const faces = dirZ > 0
      ? [[4, 5, 6, 7], [0, 4, 7, 3], [5, 1, 2, 6], [0, 1, 5, 4], [7, 6, 2, 3]]
      : [[7, 6, 5, 4], [3, 7, 4, 0], [6, 2, 1, 5], [4, 5, 1, 0], [3, 2, 6, 7]]
    for (const [a, b, c, e] of faces) hardware.index.push(v[a], v[b], v[c], v[c], v[e], v[a])
  }

  for (const s of [1, -1]) {
    // Front brass buckle just below the chest bar.
    const by = yBar - 52*mm, bx = s*mix(frontX, shoulderX, ease(.42, .05, .95))
    const bz = sampleFront(bx, by)
    if (bz > -Infinity) {
      addBox(bx, by + 7*mm, bz + 1.5*mm, 1, 30*mm, 4.5*mm, 4.5*mm, brass)
      addBox(bx, by - 7*mm, bz + 1.5*mm, 1, 30*mm, 4.5*mm, 4.5*mm, brass)
      addBox(bx - 13*mm, by, bz + 1.5*mm, 1, 4*mm, 18*mm, 4.5*mm, brass)
      addBox(bx + 13*mm, by, bz + 1.5*mm, 1, 4*mm, 18*mm, 4.5*mm, brass)
    }
    // Front & back waistband clips.
    const fa = frontAnchors[s].p, ba = backAnchors[s].p
    addBox(fa.x, fa.y - 2*mm, fa.z + 1.2*mm, 1, 26*mm, 16*mm, 4.5*mm, brass)
    addBox(ba.x, ba.y - 2*mm, ba.z - 1.2*mm, -1, 26*mm, 16*mm, 4.5*mm, brass)
  }

  yield* mesh('Braces', leather, { name: 'leather', side: DoubleSide, roughness: .52 }, i => shirtTies(leather.anchors[i]), 1)
  yield* mesh('BracesHardware', hardware, { name: 'brass', side: DoubleSide, roughness: .35, metalness: .65 }, i => shirtTies(hardware.anchors[i]), 1)
}

/** Chunky ribbed crew-neck collar for a knitted Christmas jumper. */
export function* crewCollar(cut, ring, skin, { low, mm }, spent) {
  const centre = mean(ring), near = skin.filter(p => hypot(p.x - centre.x, p.z - centre.z) < 110*mm && p.y > centre.y - 60*mm && p.y < centre.y + 80*mm)
  const round = ring.map(p => atan2(p.x - centre.x, p.z - centre.z))
  const wall = (a, y) => {
    let out = 0
    for (const p of near) if (abs(p.y - y) < 14*mm) {
      const x = p.x - centre.x, z = p.z - centre.z, off = abs(atan2(sin(atan2(x, z) - a), cos(atan2(x, z) - a)))
      if (off < .3) out = max(out, hypot(x, z)*cos(off))
    }
    return out
  }
  let last = ring.map(p => cut.add(p, cut.dye.clone().multiplyScalar(.72), p))
  const rows = low
    ? [[0, 3.5, .86], [10, 4, .98], [18, 2.2, .92], [11, .8, .52]]
    : [[-2, 3.5, .74], [3, 4.4, .94], [10, 4.2, 1], [17, 3.2, .96], [19, 1.8, .88], [15, .8, .62], [6, .6, .46]]
  for (const [up, off, tone] of rows) {
    if (spent()) yield
    const snug = ease(up, 0, 16)
    const next = ring.map((p, i) => {
      const a = round[i], y = p.y + up*mm, rim = hypot(p.x - centre.x, p.z - centre.z), neckR = wall(a, y)
      const rib = 1 + .08*sin(24*a)
      const base = neckR > 10*mm ? mix(rim, neckR + 2.5*mm, .65*snug) : rim
      const r = max(neckR + 2*mm, base + off*mm)
      return cut.add(new Vector3(centre.x + r*sin(a), y, centre.z + r*cos(a)), cut.dye.clone().multiplyScalar(tone*rib), p)
    })
    cut.join(next, last)
    last = next
  }
}

/** Chunky ribbed hem band at the bottom of a knitted Christmas jumper. */
export function* ribbedHem(cut, ring, { low, mm, wall }, spent) {
  const centre = mean(ring)
  const round = ring.map(p => atan2(p.x - centre.x, p.z - centre.z))
  const rows = low
    ? [[42, .4, .75], [40, 2.8, .96], [2, 2.6, .94], [0, -1, .55]]
    : [[44, .4, .72], [42, 3, .95], [28, 3.2, 1], [14, 3, .98], [2, 2.5, .92], [0, .5, .72], [2, -2.5, .48]]
  let last
  for (const [up, off, tone] of rows) {
    if (spent()) yield
    const next = ring.map((p, i) => {
      const a = round[i], rib = 1 + .09*sin(42*a)
      const out = new Vector3(p.x - centre.x, 0, p.z - centre.z).normalize()
      const q = p.clone().addScaledVector(out, off*mm)
      q.y += up*mm
      // Where the shirt narrows over the hem, the band lies along it.
      if (wall && up > 0) {
        const axis = new Vector3(centre.x, q.y, centre.z), far = wall(axis, out)
        if (far < 1) q.copy(axis).addScaledVector(out, far + off*mm)
      }
      return cut.add(q, cut.dye.clone().multiplyScalar(tone*rib), p)
    })
    if (last) cut.join(last, next)
    last = next
  }
}

const along = (rows, t) => { const s = t*(rows.length - 1), i = min(rows.length - 2, Math.floor(s)); return rows[i].map((v, k) => mix(v, rows[i + 1][k], s - i)) }
/**
 * The hood of a hoodie, lying down. It starts on the rim of the shirt's neck. At the front and over the shoulders it is
 * a thick roll, and behind the neck a bag that hangs down the back. `over` is how far outside the shirt it lies.
 */
export function* hood(cut, ring, { index, points, skin, over = 0, low, mm }, spent) {
  const centre = mean(ring), near = skin.filter(p => hypot(p.x - centre.x, p.z - centre.z) < 110*mm && p.y > centre.y - 60*mm && p.y < centre.y + 90*mm)
  const wall = (a, y) => near.reduce((out, p) => {
    const x = p.x - centre.x, z = p.z - centre.z, off = abs(atan2(sin(atan2(x, z) - a), cos(atan2(x, z) - a)))
    return abs(p.y - y) < 14*mm && off < .3 ? max(out, hypot(x, z)*cos(off)) : out
  }, 0)
  const top = reach(index, points, ['x', 'z', 'y']), behind = reach(index, points.map(p => new Vector3(p.x, p.y, -p.z)), ['x', 'y', 'z'])
  // Out from the rim, up from it and the shade, from the neck over the edge and down.
  const front = [[1, 7, .6], [3, 15, .85], [7, 20, 1], [13, 19, 1], [17, 11, .98], [17, 0, .9], [13, -7, .72], [6, -10, .5]]
  const side = [[1, 14, .5], [3, 29, .75], [9, 38, 1], [20, 38, 1], [32, 27, 1], [39, 10, .95], [36, 0, .75], [24, 0, .5]]
  // Behind: how far out at the top and how thick lower down, up, the shade and how wide.
  const back = [[1, 20, .5, 1], [4, 36, .8, 1.02], [11, 41, 1, 1.05], [17, 27, .42, 1.06], [25, 36, .9, 1.12], [41, 37, 1, 1.18], [55, 18, 1, 1.24], [50, -22, .98, 1.3], [48, -62, .95, 1.3], [39, -98, .88, 1.2], [22, -122, .74, 1.02], [3, -130, .5, .88]]
  const rows = low ? 8 : 14
  let last = ring.map(p => cut.add(p, cut.dye.clone().multiplyScalar(.5), p))
  for (let j = 0; j < rows; j++) {
    if (spent()) yield
    const t = j/(rows - 1), f = along(front, t), s = along(side, t), b = along(back, t)
    const next = ring.map(p => {
      const a = atan2(p.x - centre.x, p.z - centre.z), rim = hypot(p.x - centre.x, p.z - centre.z), turned = ease(abs(a), .35, 1.5), hangs = ease(abs(a), 1.5, 2.1), deep = 1 - .34*(1 - ease(abs(a), 1.9, 2.75))
      const [out, up, tone] = f.map((v, k) => mix(v, s[k], turned)), y = p.y + (up - 9*(1 - ease(abs(a), 0, .5))*ease(up, -10, 10))*mm
      const r = max(rim + (out + over*ease(t, .2, .6))*mm, up > 0 ? wall(a, y) + 2*mm : 0), q = new Vector3(centre.x + r*sin(a), y, centre.z + r*cos(a))
      // The roll rests on the shoulder.
      if (t > .45) q.y = max(q.y, top(q.x, q.z) + (over + 2 + 10*(1 - ease(t, .7, 1))*ease(turned, 0, 1))*mm)
      if (!hangs) return cut.add(q, cut.dye.clone().multiplyScalar(tone), p)
      const x = centre.x + (p.x - centre.x)*b[3], h = p.y + b[1]*(b[1] < 0 ? deep : 1)*mm, cloth = -behind(x, min(h, p.y - 12*mm)), high = ease(b[1], -24, 16)
      const z = mix(min(cloth, p.z) - (b[0] + over)*mm, p.z - (b[0] + over*ease(t, .2, .6))*mm, high)
      // A seam runs down the middle.
      const seam = low || t < .4 ? 1 : 1 - .3*Math.exp(-(((x - centre.x)/(5*mm))**2))
      q.lerp(new Vector3(x, h, z), hangs)
      // Between the shoulder and the back it lies on whichever is there.
      if (q.y < top(q.x, q.z)) q.z = min(q.z, -behind(q.x, q.y) - (over + 3)*mm)
      return cut.add(q, cut.dye.clone().multiplyScalar(mix(tone, b[2], hangs)*seam), p)
    })
    cut.join(next, last)
    last = next
  }
}

/** The front pocket of a hoodie, open at both slanted sides, from `bottom` up. */
export function* frontPocket(cut, { index, points, bottom, low, mm }, spent) {
  const z = reach(index, points, ['x', 'y', 'z']), rows = low ? 5 : 10, cols = low ? 6 : 14, tall = 178*mm, half = v => mix(132, 78, ease(v, .18, .92))*mm
  let last
  for (let j = -1; j <= rows + 1; j++) {
    if (spent()) yield
    const v = min(1, max(0, j/rows)), rimmed = j < 0 || j > rows
    const row = Array.from({ length: cols + 3 }, (_, i) => {
      const u = min(1, max(0, (i - 1)/cols)), edge = i < 1 || i > cols + 1, x = (2*u - 1)*half(v), y = bottom + v*tall
      const lift = edge || rimmed ? .6 : 5, open = v > .18 && v < .92
      const p = new Vector3(x, y, z(x, y))
      // The folded edge leans out a little, so its corners have a direction too.
      return cut.add(new Vector3(x + (edge ? sign(i - 1)*mm : 0), y + (rimmed ? sign(j)*mm : 0), p.z + lift*mm), cut.dye.clone().multiplyScalar(edge ? open ? .35 : .55 : rimmed ? .55 : u === 0 || u === 1 || v === 0 || v === 1 ? .84 : .97), p)
    })
    if (last) cut.join(row, last, false)
    last = row
  }
}

/** Two cords out of the front of the hood, hanging on the chest. */
export function* drawstrings(cut, ring, { index, points, low, mm }, spent) {
  const z = reach(index, points, ['x', 'y', 'z']), centre = mean(ring), front = ring.filter(p => p.z > centre.z), sides = low ? 4 : 7, rows = low ? 4 : 12
  const dye = cut.dye, light = .3*dye.r + .55*dye.g + .15*dye.b, cord = new Color(light > .45 ? 0x77736b : 0xe8e3d6), tip = new Color(0x9a9ca0)
  for (const side of [-1, 1]) {
    const from = front.reduce((a, b) => abs(b.x - side*27*mm) < abs(a.x - side*27*mm) ? b : a), long = (side < 0 ? 150 : 138)*mm
    let last
    for (let j = 0; j <= rows + 2; j++) {
      if (spent()) yield
      const t = min(1, j/rows), end = j > rows ? 1 : 0, y = from.y - 2*mm - t*long - end*(j - rows)*7*mm, x = side*(27 + 5*t + 1.5*sin(5*t))*mm, r = (end ? 3.1 : 2.6)*(j === rows + 2 ? .5 : 1)*mm
      const on = new Vector3(x, min(y, from.y - 6*mm), 0)
      on.z = z(on.x, on.y)
      const lift = (3 + 15*(1 - ease(t, 0, .12)))*mm
      const row = Array.from({ length: sides }, (_, i) => cut.add(new Vector3(x + r*sin(i*tau/sides), y, on.z + lift + r*cos(i*tau/sides)), (end ? tip : cord).clone().multiplyScalar(!end && j % 2 ? .9 : 1), on))
      if (last) cut.join(last, row)
      last = row
    }
  }
}

// 16x13 pixel-knit motifs (reindeer and pine tree) for the Fair Isle Christmas jumper.
const reindeer = [
  '....#....#......',
  '...#.#..#.#.....',
  '....##..##......',
  '.....####.......',
  '....######......',
  '....###.........',
  '....#########...',
  '...###########.#',
  '...##########...',
  '....#########...',
  '....##.....##...',
  '....#.......#...',
  '...##.......##..'
]
const pineTree = [
  '.......##.......',
  '......####......',
  '.....######.....',
  '......####......',
  '....########....',
  '...##########...',
  '.....######.....',
  '...##########...',
  '..############..',
  '.##############.',
  '......####......',
  '......####......',
  '.....######.....'
]
const snowflake = [
  '....#....',
  '.#..#..#.',
  '..#.#.#..',
  '...###...',
  '#########',
  '...###...',
  '..#.#.#..',
  '.#..#..#.',
  '....#....'
]

/** Bakes a procedural Fair Isle knitted Christmas jumper texture and assigns seam-free UVs. */
export function christmasKnit(shirt, sleeves, baseDye, mm) {
  const light = .3*baseDye.r + .55*baseDye.g + .15*baseDye.b
  const cream = light > .48 ? new Color(0x1f2d47) : new Color(0xf4eee2)
  const isRed = baseDye.r > baseDye.g*1.35 && baseDye.r > baseDye.b*1.35
  const accent = isRed ? new Color(0x225a36) : new Color(0xb52924)
  const gold = new Color(0xd8a83e)

  // 64 stitches wide by 80 stitches tall -> 256 x 320 pixels (4x4 per knit stitch).
  const cols = 64, rows = 80, cell = 4, width = cols*cell, height = rows*cell
  const grid = Array.from({ length: rows }, () => new Uint8Array(cols)) // 0: base, 1: cream, 2: accent, 3: gold

  const set = (r, c, v) => { if (r >= 0 && r < rows) grid[r][((c % cols) + cols)%cols] = v }
  const stamp = (art, r0, c0, v) => {
    for (let y = 0; y < art.length; y++) for (let x = 0; x < art[y].length; x++) {
      if (art[y][x] === '#') set(r0 + art.length - 1 - y, c0 + x, v)
    }
  }

  // Lower hem accent stripe and chevron border.
  for (let c = 0; c < cols; c++) {
    set(8, c, 2); set(9, c, 2)
    set(11, c, (c % 2) ? 1 : 0)
    set(12, c, 3)
    set(14 + abs((c % 8) - 4), c, 1)
  }

  // Main chest Fair Isle band (rows 38..68).
  for (let r = 38; r <= 68; r++) for (let c = 0; c < cols; c++) {
    if (r === 38 || r === 68) set(r, c, 3)
    else if (r === 39 || r === 67) set(r, c, 1)
    else if (r >= 40 && r <= 44 || r >= 62 && r <= 66) {
      const dr = r <= 44 ? r - 40 : r - 62
      set(r, c, abs((c % 8) - 4) === dr ? 1 : 2)
    }
  }
  // Alternating reindeer and pine trees across the chest band.
  for (let k = 0; k < 2; k++) {
    stamp(reindeer, 47, k*32 + 1, 1)
    stamp(pineTree, 47, k*32 + 17, 2)
    // Gold star atop each pine tree.
    set(60, k*32 + 24, 3); set(60, k*32 + 25, 3)
  }
  // Snowflakes above and below the main band.
  for (let k = 0; k < 4; k++) {
    stamp(snowflake, 22, k*16 + 3, 1)
    stamp(snowflake, 70, k*16 + 11, 1)
  }
  // Falling snow dots.
  for (let r = 18; r < 37; r += 5) for (let c = 0; c < cols; c += 8) set(r, c + (r % 3)*2, 1)

  const palette = [baseDye, cream, accent, gold]
  const data = new Uint8Array(4*width*height), colour = new Color()
  for (let py = 0; py < height; py++) {
    const r = Math.floor(py/cell), fy = (py % cell + .5)/cell
    for (let px = 0; px < width; px++) {
      const c = Math.floor(px/cell), fx = (px % cell + .5)/cell
      // Stockinette V-stitch knit shading within each stitch cell.
      const vDist = abs(abs(fx - .5)*1.4 + fy - .85)
      const stitch = .84 + .22*(1 - clamp(vDist*1.8)) - (fx < .2 || fx > .8 ? .08 : 0)
      colour.copy(palette[grid[r][c]]).multiplyScalar(stitch).convertLinearToSRGB()
      data.set([byte(colour.r), byte(colour.g), byte(colour.b), 255], 4*(py*width + px))
    }
  }

  const map = Object.assign(new DataTexture(data, width, height), {
    name: 'christmas knit', colorSpace: SRGBColorSpace, wrapS: RepeatWrapping, wrapT: ClampToEdgeWrapping,
    magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, anisotropy: 4, needsUpdate: true
  })

  const period = 320*mm
  const shirtPts = pointsOf(shirt)
  const minY = min(...shirtPts.map(p => p.y)), maxY = max(...shirtPts.map(p => p.y)), spanY = max(1e-4, maxY - minY)
  const shirtUv = shirtPts.flatMap(p => [p.x/period + .5, clamp((p.y - minY)/spanY)])
  shirt.geometry.setAttribute('uv', new BufferAttribute(new Float32Array(shirtUv), 2))
  shirt.material.color.set(0xffffff)
  shirt.material.roughness = .92
  shirt.material.map = map

  if (sleeves) {
    const sPts = pointsOf(sleeves)
    const sMinY = min(...sPts.map(p => p.y)), sMaxY = max(...sPts.map(p => p.y)), sSpan = max(1e-4, sMaxY - sMinY)
    // Map sleeves so the lower forearm/cuff picks up the snowflake & chevron band.
    const sleeveUv = sPts.flatMap(p => [(p.x + p.z)/period, clamp(mix(.04, .42, (p.y - sMinY)/sSpan))])
    sleeves.geometry.setAttribute('uv', new BufferAttribute(new Float32Array(sleeveUv), 2))
    sleeves.material.color.set(0xffffff)
    sleeves.material.roughness = .92
    sleeves.material.map = map
  }
}
