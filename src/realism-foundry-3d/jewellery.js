import { BufferAttribute, Color, DataTexture, SRGBColorSpace, Triangle, Vector3 } from 'three'
import { hit } from './hats.js'
import { partsWithin, surface, sweep, torsoParts, within } from './headgear.js'
import { Form } from './patches.js'

// Earrings, necklaces, rings, bracelets and wristwatches for people.js, fitted to
// the drawn skin and clothes in world millimetres before posing.

const { abs, atan2, cos, hypot, max, min, round, sign, sin, PI } = Math
const tau = 2*PI, clamp = (x, a = 0, b = 1) => min(b, max(a, x)), mix = (a, b, t) => a + (b - a)*t
const V = (x, y, z) => new Vector3(x, y, z)
const bend = (v, p) => sign(v)*abs(v)**(2/p)

export const earringShapes = ['none', 'studs', 'hoops', 'drops', 'pearl-studs']
export const necklaceShapes = ['none', 'chain', 'pearls', 'pendant', 'gold-chain']
export const ringPlaces = ['none', 'left-thumb', 'left-index', 'left-middle', 'left-ring', 'left-little',
  'right-thumb', 'right-index', 'right-middle', 'right-ring', 'right-little']
export const braceletStyles = ['none', 'left-band', 'left-braided', 'left-cuff', 'right-band', 'right-braided', 'right-cuff']
export const watchStyles = ['none', 'left-classic', 'left-square', 'left-sport', 'right-classic', 'right-square', 'right-sport']
export const metalColours = { gold: 0xe0b83c, silver: 0xd2d6db, copper: 0xc2703d, titanium: 0x2b2d33 }

const EAR = { gold: 0xd4af37, pearl: 0xf1ece2 }
const NECK = { chain: 0xc9ccd1, pearl: 0xf1ece2, pendant: 0xd4af37, gold: 0xe0b83c }
const WATCH = { classic: 0x5b3a25, square: 0x23252b, sport: 0x2f5d4a, dial: 0x14161b, face: 0xe9e6dc }

/** A Form that remembers which bone carries every vertex, so several pieces can share one mesh. */
class RigForm extends Form {
  bones = []
  bone = 0

  patch(tint, cols, rows, vertex) {
    const start = this.position.length/3
    super.patch(tint, cols, rows, vertex)
    for (let i = this.position.length/3 - start; i > 0; i--) this.bones.push(this.bone)
  }
}

/** A closed ellipsoid with outward normals in right-handed frame (a, b, n). */
function ball(form, tint, c, rx, ry, rz, cols, rows, a = V(1, 0, 0), b = V(0, 1, 0), n = V(0, 0, 1)) {
  form.patch(tint, cols, rows, (u, v) => {
    const t = tau*u, q = PI*(v - .5), cq = cos(q), x = rx*cq*cos(t), y = ry*cq*sin(t), z = rz*sin(q)
    return [c.x + a.x*x + b.x*y + n.x*z, c.y + a.y*x + b.y*y + n.y*z, c.z + a.z*x + b.z*y + n.z*z]
  })
}

/** A closed revolved or superellipse solid along `n` in right-handed frame (a, b, n). */
function lathe(form, tint, c, a, b, n, profile, cols, { power = 2, aspect = 1 } = {}) {
  form.patch(tint, cols, profile.length - 1, (u, v) => {
    const [r, h, shade = 1] = profile[Math.round(v*(profile.length - 1))], t = tau*u
    const x = r*bend(cos(t), power), y = r*aspect*bend(sin(t), power)
    return [c.x + a.x*x + b.x*y + n.x*h, c.y + a.y*x + b.y*y + n.y*h, c.z + a.z*x + b.z*y + n.z*h, shade]
  })
}

/** A closed rectangular box in right-handed frame (a, b, n) with outward normals. */
function box(form, tint, c, a, b, n, hx, hy, hz) {
  const corners = [[-hx, -hy], [hx, -hy], [hx, hy], [-hx, hy]]
  const at = (x, y, z) => [c.x + a.x*x + b.x*y + n.x*z, c.y + a.y*x + b.y*y + n.y*z, c.z + a.z*x + b.z*y + n.z*z]
  const rows = [
    () => at(0, 0, -hz),
    i => at(...corners[i % 4], -hz),
    i => at(...corners[i % 4], hz),
    () => at(0, 0, hz)
  ]
  form.patch(tint, 4, 3, (u, v) => rows[Math.round(v*3)](Math.round(u*4)))
}

/** Smooths a closed radial contour and restores its floor so no point dips back inside. */
function smoothClosed(raw, passes = 2) {
  let rs = [...raw]
  const n = rs.length
  for (let p = 0; p < passes; p++) rs = rs.map((r, i) => (rs[(i + n - 1) % n] + 2*r + rs[(i + 1) % n])/4)
  return rs.map((r, i) => max(r, raw[i]))
}

/** Fits earrings to both ear lobes, clear of the lobe skin and jaw. Follows the head bone. */
function* addEarrings(metal, pearls, skinTris, sp, ears, o, { hs, low, headBone }, spent) {
  metal.bone = pearls.bone = headBone
  const q = V()
  for (const side of [1, -1]) {
    const rim = ears.map(i => q.fromBufferAttribute(sp, i).clone().multiplyScalar(1000)).filter(p => p.x*side > 0)
    if (!rim.length) continue
    const minY = min(...rim.map(p => p.y)), maxY = max(...rim.map(p => p.y))
    const minZ = min(...rim.map(p => p.z)), maxZ = max(...rim.map(p => p.z))
    const minX = min(...rim.map(p => p.x*side)), maxX = max(...rim.map(p => p.x*side))
    // Scan nearby Skin vertices to capture the very bottom of the fleshy lobe.
    const lobeVerts = []
    for (let i = 0; i < sp.count; i++) {
      if (!(i & 255) && spent()) yield
      q.fromBufferAttribute(sp, i).multiplyScalar(1000)
      if (q.x*side > minX - 10*hs && q.x*side < maxX + 6*hs && q.y > minY - 8*hs && q.y < minY + 14*hs && q.z > minZ - 4*hs && q.z < maxZ + 4*hs) {
        lobeVerts.push(q.clone())
      }
    }
    const lobeY = lobeVerts.length ? min(...lobeVerts.map(p => p.y)) : minY
    const lowVerts = lobeVerts.filter(p => p.y <= lobeY + 7*hs)
    const lobeZ = lowVerts.length ? lowVerts.reduce((a, p) => a + p.z, 0)/lowVerts.length : (minZ + maxZ)/2
    const pierceY = lobeY + 5.2*hs

    const lo = side > 0 ? [minX - 28*hs, lobeY - 46*hs, minZ - 24*hs] : [-(maxX + 24*hs), lobeY - 46*hs, minZ - 24*hs]
    const hi = side > 0 ? [maxX + 24*hs, maxY + 8*hs, maxZ + 24*hs] : [-(minX - 28*hs), maxY + 8*hs, maxZ + 24*hs]
    const beside = within(skinTris, lo, hi), inward = V(-side, 0, 0)
    const reach = (y, z) => {
      const d = hit(beside, V(side*160, y, z), inward)
      return Number.isFinite(d) ? 160 - d : 0
    }
    let outerX = 0
    for (const dy of [-2.4*hs, 0, 2.4*hs]) for (const dz of [-2.4*hs, 0, 2.4*hs]) outerX = max(outerX, reach(pierceY + dy, lobeZ + dz))
    if (!outerX) outerX = maxX
    // Outermost jaw/neck/cheek reach below the lobe so hoops and drops hang cleanly free.
    let jawMax = 0
    for (let y = lobeY - 34*hs; y <= lobeY + 1*hs; y += 3*hs) for (const dz of [-12*hs, -6*hs, 0, 6*hs, 12*hs]) {
      if (spent()) yield
      jawMax = max(jawMax, reach(y, lobeZ + dz))
    }

    const cols = low ? 6 : 12, rows = low ? 4 : 8
    const out = V(side, 0, 0), up = V(0, 1, 0), fwd = V(0, 0, side) // out × up = fwd (right-handed for both sides)
    if (o.earrings === 'studs') {
      const r = 4.0*hs, depth = 2.4*hs
      ball(metal, EAR.gold, V(side*(outerX + depth + .35*hs), pierceY, lobeZ), depth, r, r, cols, rows, out, up, fwd)
    } else if (o.earrings === 'pearl-studs') {
      const r = 5.0*hs, depth = 3.8*hs
      lathe(metal, EAR.gold, V(side*(outerX + .3*hs), pierceY, lobeZ), up, fwd, out,
        [[0, 0], [3.0*hs, 0], [3.4*hs, 1.4*hs], [0, 1.4*hs]], low ? 5 : 12)
      ball(pearls, EAR.pearl, V(side*(outerX + depth + .9*hs), pierceY, lobeZ), depth, r, r, cols, rows, out, up, fwd)
    } else if (o.earrings === 'hoops') {
      const hoopR = 11.5*hs, wire = 1.45*hs, studR = 2.4*hs
      // Small gold stud on the outer lobe plus a full gold hoop hanging right below the lobe bottom.
      const hx = max(outerX + wire + .9*hs, jawMax + wire + 1.4*hs)
      const hy = lobeY - hoopR - wire - .4*hs
      const studAt = V(side*(outerX + 1.6*hs), pierceY, lobeZ), topHoop = V(side*hx, hy + hoopR, lobeZ)
      ball(metal, EAR.gold, studAt, 1.4*hs, studR, studR, low ? 6 : 10, low ? 3 : 6, out, up, fwd)
      const mid = studAt.clone().lerp(topHoop, .5); mid.x = side*max(abs(mid.x), hx)
      sweep(metal, EAR.gold, [studAt, mid, topHoop], low ? 4 : 6, () => [wire*.7, wire*.7], { out: () => out })
      const steps = low ? 14 : 28
      const path = Array.from({ length: steps }, (_, i) => {
        const a = tau*i/steps
        return V(side*hx, hy + hoopR*cos(a), lobeZ + hoopR*sin(a))
      })
      sweep(metal, EAR.gold, path, low ? 4 : 8, () => [wire, wire], { closed: true, out: () => out })
    } else if (o.earrings === 'drops') {
      const studR = 3.2*hs, wire = .85*hs, dropLen = 13.5*hs, pR = 4.8*hs, pH = 6.2*hs
      const studAt = V(side*(outerX + 1.9*hs), pierceY, lobeZ)
      const dx = max(outerX + 3.2*hs, jawMax + pR + 1.4*hs)
      const topWire = V(side*dx, pierceY - 1.5*hs, lobeZ)
      const botWire = V(side*dx, pierceY - dropLen, lobeZ)
      const pearlAt = V(side*dx, pierceY - dropLen - pH*.95, lobeZ)
      ball(metal, EAR.gold, studAt, 1.7*hs, studR, studR, low ? 6 : 10, low ? 3 : 6, out, up, fwd)
      sweep(metal, EAR.gold, [studAt, topWire, botWire], low ? 4 : 6, () => [wire, wire], { out: () => out })
      ball(pearls, EAR.pearl, pearlAt, pR, pH, pR, cols, rows, out, up, fwd)
    }
  }
}

/** Fits a necklace around the neck base and upper chest, clear of skin, shirt and collar. Follows upperChest. */
function* addNecklace(metal, pearls, torsoTris, o, { neck, neckZ, s, low, isChild, ucBone }, spent) {
  metal.bone = pearls.bone = ucBone
  const ahead = V(0, 0, -1)
  // Core point deep inside the upper chest: rays outward from `core` hit chest, collarbones,
  // neck and collar nearly perpendicularly, never skimming off onto the outer shoulders.
  const core = V(0, neck.y - 98*s, neckZ - 8*s)
  const reachHoriz = (a, y) => {
    const dir = V(sin(a), 0, cos(a)), from = V(0, y, neckZ).addScaledVector(dir, 240)
    return 240 - min(240, hit(torsoTris, from, dir.clone().negate()))
  }
  // Measure actual neck/collar width & depth right at the neck (well above the shoulder slope).
  let rSide = 50*s, rBack = 46*s
  for (const dy of [8*s, 16*s, 24*s]) {
    if (spent()) yield
    rSide = max(rSide, reachHoriz(PI/2, neck.y + dy), reachHoriz(-PI/2, neck.y + dy))
    rBack = max(rBack, reachHoriz(PI, neck.y + dy))
  }
  rSide = clamp(rSide + 5*s, 56*s, 88*s)
  rBack = clamp(rBack + 5*s, 50*s, 84*s)
  const yBack = neck.y - 18*s

  const coreHit = (dir, clear) => {
    const backDir = dir.clone().negate()
    // Build two small perpendiculars so the full tube/pearl cross-section clears the surface.
    const t1 = V(0, 1, 0).addScaledVector(dir, -dir.y)
    if (t1.lengthSq() < 1e-6) t1.set(1, 0, 0)
    t1.normalize()
    const t2 = dir.clone().cross(t1).normalize()
    let dMax = 0
    for (const [o1, o2] of [[0, 0], [clear, 0], [-clear, 0], [0, clear], [0, -clear], [clear*.7, clear*.7], [-clear*.7, -clear*.7], [clear*.7, -clear*.7], [-clear*.7, clear*.7]]) {
      const from = core.clone().addScaledVector(dir, 300).addScaledVector(t1, o1).addScaledVector(t2, o2)
      const h = hit(torsoTris, from, backDir)
      if (h < 300) dMax = max(dMax, 300 - h)
    }
    return dMax
  }

  function* sampleLoop(drop, clear, n) {
    const dirAt = a => {
      const ca = cos(a), sa = sin(a), u = abs(a)/PI, t = clamp(u/.58), front = 1 - t*t*(3 - 2*t)
      const x = sa*rSide*(1 - .14*front), z = neckZ + (ca > 0 ? ca*rSide*1.08 : ca*rBack), y = yBack - drop*front
      return V(x, y, z).sub(core).normalize()
    }
    const dirs = [], rawD = [], half = PI/n
    for (let i = 0; i < n; i++) {
      if (spent()) yield
      const a = -PI + tau*i/n, dir = dirAt(a)
      dirs.push(dir)
      // Also probe halfway to neighbouring samples so narrow collar points or buttons never poke between segments.
      let d = 0
      for (const da of [-half, 0, half]) d = max(d, coreHit(dirAt(a + da), clear + 1.0*s))
      rawD.push(d > 30*s ? d + clear + 1.1*s : 110*s)
    }
    const ds = smoothClosed(rawD, 4)
    return dirs.map((dir, i) => core.clone().addScaledVector(dir, ds[i]))
  }

  const outOf = path => i => path[i].clone().sub(core).normalize()
  if (o.necklace === 'chain' || o.necklace === 'pendant') {
    const tubeR = 1.9*s, path = yield* sampleLoop(88*s, tubeR, low ? 24 : 56)
    sweep(metal, NECK.chain, path, low ? 4 : 8, () => [tubeR, tubeR], { closed: true, out: outOf(path) })
    if (o.necklace === 'pendant') {
      // Small gold eyelet and beveled circular disc resting tangent to the front chest below the chain's lowest point.
      const lowPt = path.reduce((a, b) => b.y < a.y ? b : a)
      const pR = 11*s, thick = 2.6*s, pY = lowPt.y - pR - 2.6*s
      const near = within(torsoTris, [-32*s, pY - 26*s, neckZ - 20], [32*s, lowPt.y + 12*s, neckZ + 240])
      const zAt = (x, y) => neckZ + 240 - min(340, hit(near, V(x, y, neckZ + 240), ahead))
      let sum = 0, gy = 0, vv = 0, n = 0
      for (const x of [-6*s, 0, 6*s]) for (const dy of [-8*s, 0, 8*s]) {
        const z = zAt(x, pY + dy)
        if (z < neckZ - 60) continue
        sum += z; gy += dy*z; vv += dy*dy; n++
      }
      const meanZ = n ? sum/n : lowPt.z
      const slope = vv > 1 ? clamp(-gy/vv, -.45, .45) : -.2
      const normal = V(0, slope, 1).normalize(), up = V(0, 1, 0).addScaledVector(normal, -normal.y).normalize()
      const axA = up, axB = normal.clone().cross(up).normalize() // axA × axB = +normal (right-handed)
      const into = normal.clone().negate()
      const pCenter = V(0, pY, meanZ)
      let lift = -Infinity
      for (let i = 0; i < 16; i++) for (const f of [0, .6, 1]) {
        if (spent()) yield
        const t = tau*i/16, q = pCenter.clone().addScaledVector(axA, f*pR*cos(t)).addScaledVector(axB, f*pR*sin(t))
        const hitD = 80 - min(180, hit(near, q.clone().addScaledVector(normal, 80), into))
        lift = max(lift, hitD + .9*s)
      }
      pCenter.addScaledVector(normal, lift)
      // Eyelet connecting the chain to the top of the disc.
      const eyeCenter = lowPt.clone().lerp(pCenter.clone().addScaledVector(up, pR*.95), .45)
      const eyeR = 2.8*s, eyeWire = .9*s, eyeN = low ? 8 : 16
      const eyePath = Array.from({ length: eyeN }, (_, i) => {
        const a = tau*i/eyeN
        return eyeCenter.clone().addScaledVector(axB, eyeR*cos(a)).addScaledVector(axA, eyeR*sin(a))
      })
      sweep(metal, NECK.pendant, eyePath, low ? 4 : 6, () => [eyeWire, eyeWire], { closed: true, out: () => normal })
      // Beveled gold disc lying flush on the chest.
      lathe(metal, NECK.pendant, pCenter, axA, axB, normal, [
        [0, 0, .85], [pR*.92, 0, .88], [pR, thick*.35, 1], [pR, thick*.65, 1], [pR*.92, thick, 1.05], [0, thick, 1]
      ], low ? 12 : 24)
    }
  } else if (o.necklace === 'pearls') {
    const beadR = 5.2*s, dense = yield* sampleLoop(64*s, beadR + .3*s, 128), len = [0]
    // The full-width rays leave air under a round bead on a sloping shoulder.
    // Settle the child's strand against the closest shirt or skin before spacing the pearls.
    if (isChild) {
      const tri = new Triangle(), q = V(), nearest = V(), pad = 12*s
      for (const p of dense) {
        if (spent()) yield
        const local = within(torsoTris, p.toArray().map(x => x - pad), p.toArray().map(x => x + pad))
        let gap = pad
        for (let i = 0; i < local.length; i += 9) {
          tri.a.fromArray(local, i)
          tri.b.fromArray(local, i + 3)
          tri.c.fromArray(local, i + 6)
          const distance = tri.closestPointToPoint(p, q).distanceTo(p)
          if (distance < gap) { gap = distance; nearest.copy(q) }
        }
        if (gap < pad) p.addScaledVector(nearest.sub(p).normalize(), gap - beadR - .95*s)
      }
    }
    for (let i = 1; i <= dense.length; i++) len.push(len.at(-1) + dense[i - 1].distanceTo(dense[i % dense.length]))
    const total = len.at(-1), count = max(12, Math.round(total/(beadR*2.04)))
    const cols = low ? 5 : 10, rows = low ? 3 : 6
    for (let k = 0, j = 0; k < count; k++) {
      if (spent()) yield
      const target = total*k/count
      while (j + 1 < dense.length && len[j + 1] < target) j++
      const p = dense[j % dense.length], q = dense[(j + 1) % dense.length]
      const f = (target - len[j])/max(1e-9, len[j + 1] - len[j]), c = p.clone().lerp(q, f)
      if (!isChild) {
        const dir = c.clone().sub(core), dist = dir.length()
        dir.divideScalar(dist)
        const need = coreHit(dir, beadR) + beadR + .8*s
        if (need > dist) c.copy(core).addScaledVector(dir, need)
      }
      ball(pearls, NECK.pearl, c, beadR, beadR, beadR, cols, rows)
    }
  } else if (o.necklace === 'gold-chain') {
    const tubeR = 3.8*s, path = yield* sampleLoop(56*s, tubeR + .3*s, low ? 24 : 52)
    sweep(metal, NECK.gold, path, low ? 4 : 8, () => [tubeR, tubeR*1.08], { closed: true, out: outOf(path), power: 3 })
  }
}

/** Fits a band ring around the proximal phalanx of the chosen finger. Follows that proximal finger bone. */
function* addRing(metal, skinGeo, skinIndex, skinTies, o, { joints, number, s, low, isChild }, spent) {
  const [side, finger] = o.ring.split('-')
  const cap = finger[0].toUpperCase() + finger.slice(1)
  const proxName = side + cap + 'Proximal', nextName = side + cap + (finger === 'thumb' ? 'Distal' : 'Intermediate')
  const proxIdx = number(proxName), nextIdx = number(nextName)
  metal.bone = proxIdx

  const a = V(...joints[proxIdx]).multiplyScalar(1000), b = V(...joints[nextIdx]).multiplyScalar(1000)
  const boneDir = b.clone().sub(a), boneLen = boneDir.length()
  boneDir.normalize()

  const pos = skinGeo.attributes.position
  const weightOf = (vIdx, target) => {
    const [bs, ws] = skinTies(vIdx)
    let w = 0
    for (let k = 0; k < 4; k++) if (bs[k] === target) w += ws[k]/255
    return w
  }
  // Use the full skin vertices to locate the finger shaft cleanly, then probe drawn triangles belonging to this finger.
  const fullIdx = skinGeo.index.array, drawnIdx = skinIndex ?? fullIdx
  const slice1 = [], slice2 = []
  const tLo = finger === 'thumb' ? .28 : .32, tMid = finger === 'thumb' ? .48 : .52, tHi = finger === 'thumb' ? .68 : .72
  for (let v = 0; v < pos.count; v++) {
    if (!(v & 63) && spent()) yield
    if (weightOf(v, proxIdx) <= .55) continue
    const p = V(pos.getX(v)*1000, pos.getY(v)*1000, pos.getZ(v)*1000)
    const t = p.clone().sub(a).dot(boneDir)/boneLen
    if (t >= tLo && t < tMid) slice1.push(p)
    else if (t >= tMid && t <= tHi) slice2.push(p)
  }
  const mean = list => list.reduce((acc, p) => acc.add(p), V()).divideScalar(list.length)
  const c1 = slice1.length ? mean(slice1) : a.clone().lerp(b, (tLo + tMid)/2)
  const c2 = slice2.length ? mean(slice2) : a.clone().lerp(b, (tMid + tHi)/2)
  const axis = c2.distanceTo(c1) > 1 ? c2.clone().sub(c1).normalize() : boneDir.clone()
  const center = c1.clone().lerp(c2, .5)
  // Smaller hands leave less space between fingers. Use a slimmer band a little farther from the web.
  if (isChild) center.addScaledVector(boneDir, boneLen*.12)

  // Collect triangles strictly on this finger (never coarse bridging triangles to a neighbouring finger).
  const shape = new Triangle(), nearest = V()
  const collectFinger = function* (index) {
    const out = []
    for (let i = 0; i < index.length; i += 3) {
      if (!(i % 96) && spent()) yield
      const vs = [index[i], index[i + 1], index[i + 2]]
      if (vs.filter(v => weightOf(v, proxIdx) + weightOf(v, nextIdx) > .35).length < 2) continue
      const pts = vs.map(v => V(pos.getX(v)*1000, pos.getY(v)*1000, pos.getZ(v)*1000))
      // A coarse triangle can pass the ring with all its corners far away.
      if (shape.set(...pts).closestPointToPoint(center, nearest).distanceTo(center) > 22*s) continue
      for (const p of pts) out.push(p.x, p.y, p.z)
    }
    return new Float32Array(out)
  }
  const fullTris = yield* collectFinger(fullIdx), drawnTris = skinIndex ? yield* collectFinger(drawnIdx) : fullTris

  let u = V(0, 0, 1)
  if (abs(u.dot(axis)) > .9) u.set(1, 0, 0)
  u.addScaledVector(axis, -u.dot(axis)).normalize()
  const v = axis.clone().cross(u).normalize()

  const n = low ? 12 : 24, halfW = 1.8*s, thick = (isChild ? .9 : 1.35)*s, clear = (low ? .75 : .55)*s
  const raw = []
  for (let i = 0; i < n; i++) {
    if (spent()) yield
    const th = tau*i/n, dir = u.clone().multiplyScalar(cos(th)).addScaledVector(v, sin(th)), into = dir.clone().negate()
    let rMax = 0
    for (const tris of drawnTris === fullTris ? [fullTris] : [fullTris, drawnTris]) {
      for (const h of [-halfW, 0, halfW]) {
        const from = center.clone().addScaledVector(axis, h).addScaledVector(dir, 24*s)
        const d = hit(tris, from, into)
        if (d < 24*s) rMax = max(rMax, 24*s - d)
      }
    }
    raw.push(rMax > 2 ? rMax + clear : 8.5*s)
  }
  const rs = smoothClosed(raw, 2)
  const path = rs.map((r, i) => {
    const th = tau*i/n, rr = r + thick/2
    return center.clone().addScaledVector(u, rr*cos(th)).addScaledVector(v, rr*sin(th))
  })
  const out = i => { const th = tau*i/n; return u.clone().multiplyScalar(cos(th)).addScaledVector(v, sin(th)) }
  sweep(metal, metalColours[o.metal], path, low ? 4 : 8, () => [thick/2, halfW], { closed: true, out, power: 2.6 })
}

/** Measures the exact wrist cross-section at `dist` mm proximal of the hand joint. */
function* wristFrame(root, skinIndex, side, dist, halfW, n, { joints, number, s }, spent) {
  const elbow = V(...joints[number(side + 'LowerArm')]).multiplyScalar(1000)
  const hand = V(...joints[number(side + 'Hand')]).multiplyScalar(1000)
  const armDir = hand.clone().sub(elbow).normalize()
  const base = hand.clone().addScaledVector(armDir, -dist)

  // Dorsal (back of wrist) direction from the hand's own frame so watch faces point outward.
  const midP = V(...joints[number(side + 'MiddleProximal')]).multiplyScalar(1000)
  const idxP = V(...joints[number(side + 'IndexProximal')]).multiplyScalar(1000)
  const litP = V(...joints[number(side + 'LittleProximal')]).multiplyScalar(1000)
  const handAlong = midP.clone().sub(hand).normalize()
  const handAcross = idxP.clone().sub(litP).addScaledVector(handAlong, -idxP.clone().sub(litP).dot(handAlong)).normalize()
  const palm = handAlong.clone().cross(handAcross).multiplyScalar(side === 'left' ? 1 : -1).normalize()
  const out = palm.clone().negate().addScaledVector(armDir, palm.dot(armDir)).normalize()
  const across = armDir.clone().cross(out).normalize() // armDir × out = across -> out × across = armDir

  const lo = [base.x - 75*s, base.y - 75*s, base.z - 75*s], hi = [base.x + 75*s, base.y + 75*s, base.z + 75*s]
  const wristTris = yield* partsWithin(root, ['Skin', 'Sleeves'], skinIndex, lo, hi, spent)

  // Refine cross-section centre from opposing rays.
  const probe = (c, dir, h = 0) => {
    const d = hit(wristTris, c.clone().addScaledVector(armDir, h).addScaledVector(dir, 70), dir.clone().negate())
    return d < 70 ? 70 - d : 0
  }
  const rOut = probe(base, out), rIn = probe(base, out.clone().negate())
  const rAc = probe(base, across), rOp = probe(base, across.clone().negate())
  const center = base.clone()
    .addScaledVector(out, rOut && rIn ? (rOut - rIn)/2 : 0)
    .addScaledVector(across, rAc && rOp ? (rAc - rOp)/2 : 0)

  const clear = 1.0*s, raw = []
  for (let i = 0; i < n; i++) {
    if (spent()) yield
    const th = tau*i/n, dir = out.clone().multiplyScalar(cos(th)).addScaledVector(across, sin(th))
    let rMax = 0
    for (const h of [-halfW, 0, halfW]) rMax = max(rMax, probe(center, dir, h))
    raw.push(rMax > 6 ? rMax + clear : 26*s)
  }
  return { center, armDir, out, across, rs: smoothClosed(raw, 2), tris: wristTris, bone: number(side + 'LowerArm') }
}

/** Fits a bracelet (band, braided or cuff) around the wrist. Follows the lower arm bone. */
function* addBracelet(metal, root, skinIndex, o, ctx, spent) {
  const [side, kind] = o.bracelet.split('-'), { s, low } = ctx, tint = metalColours[o.metal]
  if (kind === 'band') {
    const n = low ? 12 : 28, halfW = 1.9*s, thick = 1.8*s
    const { center, out, across, rs, bone } = yield* wristFrame(root, skinIndex, side, 20*s, halfW, n, ctx, spent)
    metal.bone = bone
    const path = rs.map((r, i) => { const th = tau*i/n, rr = r + thick/2; return center.clone().addScaledVector(out, rr*cos(th)).addScaledVector(across, rr*sin(th)) })
    const radial = i => { const th = tau*i/n; return out.clone().multiplyScalar(cos(th)).addScaledVector(across, sin(th)) }
    sweep(metal, tint, path, low ? 4 : 8, () => [thick/2, halfW], { closed: true, out: radial, power: 2.5 })
  } else if (kind === 'braided') {
    const n = low ? 24 : 56, tubeR = 1.75*s, amp = 2.0*s, turns = 7
    const { center, armDir, out, across, rs, bone } = yield* wristFrame(root, skinIndex, side, 20*s, amp + tubeR, n, ctx, spent)
    metal.bone = bone
    const radial = i => { const th = tau*i/n; return out.clone().multiplyScalar(cos(th)).addScaledVector(across, sin(th)) }
    for (const phase of [0, PI]) {
      const path = rs.map((r, i) => {
        const th = tau*i/n, w = turns*th + phase
        const rr = r + tubeR + .65*s*(1 + sin(w)), h = amp*cos(w)
        return center.clone().addScaledVector(out, rr*cos(th)).addScaledVector(across, rr*sin(th)).addScaledVector(armDir, h)
      })
      sweep(metal, tint, path, low ? 4 : 6, () => [tubeR, tubeR], { closed: true, out: radial })
    }
  } else if (kind === 'cuff') {
    const n = low ? 14 : 32, halfW = 6.2*s, thick = 2.1*s
    const { center, out, across, rs, bone } = yield* wristFrame(root, skinIndex, side, 20*s, halfW, n, ctx, spent)
    metal.bone = bone
    const path = rs.map((r, i) => { const th = tau*i/n, rr = r + thick/2; return center.clone().addScaledVector(out, rr*cos(th)).addScaledVector(across, rr*sin(th)) })
    const radial = i => { const th = tau*i/n; return out.clone().multiplyScalar(cos(th)).addScaledVector(across, sin(th)) }
    sweep(metal, tint, path, low ? 6 : 10, () => [thick/2, halfW], { closed: true, out: radial, power: 3.6 })
  }
}

/** Fits a wristwatch proximal of the bracelet, with the dial on the back of the wrist. Follows the lower arm bone. */
function* addWatch(metal, watch, root, skinIndex, o, ctx, spent) {
  const [side, kind] = o.watch.split('-'), { s, low } = ctx, tint = metalColours[o.metal]
  const spec = {
    classic: { halfW: 5.8*s, thick: 2.0*s, strap: WATCH.classic, r: 14.8*s, h: 5.8*s, dial: WATCH.face, hand: WATCH.dial },
    square: { halfW: 6.4*s, thick: 2.0*s, strap: WATCH.square, rx: 10.5*s, ry: 12.2*s, h: 5.5*s, dial: WATCH.dial, hand: WATCH.face },
    sport: { halfW: 7.8*s, thick: 2.3*s, strap: WATCH.sport, r: 17.6*s, h: 7.6*s, dial: WATCH.dial, hand: WATCH.face }
  }[kind]
  const { strap, dial } = ctx.hexes ?? {}
  if (strap != null) spec.strap = strap
  // The hands stand out from a dial in any colour.
  if (dial != null) Object.assign(spec, { dial, hand: new Color(dial).getHSL({}, SRGBColorSpace).l > .5 ? WATCH.dial : WATCH.face })
  const n = low ? 14 : 32
  const { center, armDir, out, across, rs, tris, bone } = yield* wristFrame(root, skinIndex, side, 52*s, spec.halfW, n, ctx, spent)
  metal.bone = watch.bone = bone

  // Strap wrapping smoothly round the wrist.
  const strapPath = rs.map((r, i) => { const th = tau*i/n, rr = r + spec.thick/2; return center.clone().addScaledVector(out, rr*cos(th)).addScaledVector(across, rr*sin(th)) })
  const radial = i => { const th = tau*i/n; return out.clone().multiplyScalar(cos(th)).addScaledVector(across, sin(th)) }
  sweep(watch, spec.strap, strapPath, low ? 4 : 8, () => [spec.thick/2, spec.halfW], { closed: true, out: radial, power: 3.2 })

  // Place the watch case flush outside the dorsal wrist surface (and clear of the strap).
  const caseRx = spec.rx ?? spec.r, caseRy = spec.ry ?? spec.r, into = out.clone().negate()
  let baseOut = rs[0] + spec.thick*.45
  for (let i = -2; i <= 2; i++) for (let j = -2; j <= 2; j++) {
    const q = center.clone().addScaledVector(across, i*caseRx*.45).addScaledVector(armDir, j*caseRy*.45)
    const d = hit(tris, q.clone().addScaledVector(out, 70), into)
    if (d < 70) baseOut = max(baseOut, 70 - d + .9*s)
  }
  const caseAt = center.clone().addScaledVector(out, baseOut)
  // Right-handed basis for lathe along `out`: across × armDir = -out, so use (armDir, across, out)?
  // Check: across = armDir × out -> armDir × across = armDir × (armDir × out) = -out.
  // Therefore (across, armDir, out) has across × armDir = (armDir × out) × armDir = +out!
  const axA = across, axB = armDir, cols = low ? 10 : 24

  if (kind === 'square') {
    const aspect = spec.ry/spec.rx
    lathe(metal, tint, caseAt, axA, axB, out, [
      [0, 0, .85], [spec.rx*.94, 0, .85], [spec.rx, spec.h*.25, 1], [spec.rx, spec.h*.85, 1], [spec.rx*.92, spec.h, 1.05], [0, spec.h, .95]
    ], cols, { power: 4, aspect })
    // Recessed dark dial standing slightly proud of the case top so there is no z-fighting.
    lathe(watch, spec.dial, caseAt, axA, axB, out, [
      [0, spec.h + .05*s], [spec.rx*.78, spec.h + .05*s], [spec.rx*.78, spec.h + .45*s], [0, spec.h + .45*s]
    ], low ? 8 : 20, { power: 4, aspect })
    // Hands on the dial (hour and minute bars).
    box(watch, spec.hand, caseAt.clone().addScaledVector(out, spec.h + .65*s).addScaledVector(axB, -spec.ry*.18), axA, axB, out, .65*s, spec.ry*.28, .22*s)
    box(watch, spec.hand, caseAt.clone().addScaledVector(out, spec.h + .72*s).addScaledVector(axA, spec.rx*.16), axA, axB, out, spec.rx*.24, .55*s, .22*s)
    // Winding crown on the distal (+armDir) side.
    lathe(metal, tint, caseAt.clone().addScaledVector(out, spec.h*.5).addScaledVector(axB, spec.ry*.96), out, axA, axB,
      [[0, 0], [1.6*s, 0], [1.6*s, 2.2*s], [0, 2.2*s]], low ? 5 : 10)
  } else {
    const r = spec.r, h = spec.h, dialR = r*(kind === 'sport' ? .78 : .84)
    lathe(metal, tint, caseAt, axA, axB, out, [
      [0, 0, .85], [r*.93, 0, .85], [r, h*.25, 1], [r, h*.78, 1], [r*.94, h, 1.05], [dialR, h, .9], [0, h, .9]
    ], cols)
    lathe(watch, spec.dial, caseAt, axA, axB, out, [
      [0, h + .05*s], [dialR, h + .05*s], [dialR, h + .45*s], [0, h + .45*s]
    ], cols)
    // Hour and minute hands (at roughly 10:10 / classic watch pose).
    const hDir = axB.clone().multiplyScalar(-.6).addScaledVector(axA, -.8).normalize(), hPerp = out.clone().cross(hDir).normalize()
    const mDir = axB.clone().multiplyScalar(-.75).addScaledVector(axA, .66).normalize(), mPerp = out.clone().cross(mDir).normalize()
    box(watch, spec.hand, caseAt.clone().addScaledVector(out, h + .68*s).addScaledVector(hDir, dialR*.26), hDir, hPerp, out, dialR*.28, .65*s, .22*s)
    box(watch, spec.hand, caseAt.clone().addScaledVector(out, h + .76*s).addScaledVector(mDir, dialR*.36), mDir, mPerp, out, dialR*.38, .52*s, .22*s)
    // Winding crown (and side pushers for sport).
    lathe(metal, tint, caseAt.clone().addScaledVector(out, h*.5).addScaledVector(axB, r*.95), out, axA, axB,
      [[0, 0], [1.8*s, 0], [1.8*s, 2.4*s], [0, 2.4*s]], low ? 5 : 10)
    if (kind === 'sport') for (const k of [-1, 1]) {
      const pDir = axB.clone().multiplyScalar(.84).addScaledVector(axA, k*.54).normalize(), pPerp = pDir.clone().cross(out).normalize()
      lathe(metal, tint, caseAt.clone().addScaledVector(out, h*.5).addScaledVector(pDir, r*.95), out, pPerp, pDir,
        [[0, 0], [1.4*s, 0], [1.4*s, 2.0*s], [0, 2.0*s]], low ? 4 : 8)
    }
  }
}

/**
 * Adds any worn jewellery (earrings, necklace, ring, bracelet, wristwatch) to a human figure
 * before posing, fitted to the actual drawn skin and clothes. Adds no meshes if none is worn.
 */
export function* dressJewellery(root, mesh, o, { joints, number, headScale, isChild, ears, skinIndex, skinTies, watchHex }, spent) {
  const any = o.earrings !== 'none' || o.necklace !== 'none' || o.ring !== 'none' || o.bracelet !== 'none' || o.watch !== 'none'
  if (!any) return
  if (spent()) yield
  const low = o.detail === 'low', s = o.height/1.75, hs = headScale
  const metal = new RigForm(), pearls = new RigForm(), watch = new RigForm()
  const skinGeo = root.getObjectByName('Skin').geometry
  const worldMM = (p, i, q) => q.fromBufferAttribute(p, i).multiplyScalar(1000)

  if (o.earrings !== 'none') {
    const skinTris = surface(skinGeo, worldMM, skinIndex ?? skinGeo.index.array)
    yield* addEarrings(metal, pearls, skinTris, skinGeo.attributes.position, ears(), o, { hs, low, headBone: number('head') }, spent)
  }
  if (o.necklace !== 'none') {
    const neck = V(...joints[number('neck')]).multiplyScalar(1000), head = V(...joints[number('head')]).multiplyScalar(1000)
    const lo = [-230*s, neck.y - 240*s, neck.z - 200*s], hi = [230*s, head.y, neck.z + 220*s]
    const skinTris = yield* partsWithin(root, ['Skin'], skinIndex, lo, hi, spent), torsoTris = yield* partsWithin(root, torsoParts, skinIndex, lo, hi, spent)
    const fHit = hit(skinTris, V(0, neck.y - 14*s, neck.z + 220), V(0, 0, -1))
    const bHit = hit(skinTris, V(0, neck.y - 14*s, neck.z - 220), V(0, 0, 1))
    const neckZ = Number.isFinite(fHit) && Number.isFinite(bHit) ? (neck.z + 220 - fHit + neck.z - 220 + bHit)/2 : neck.z
    yield* addNecklace(metal, pearls, torsoTris, o, { neck, neckZ, s, low, isChild, ucBone: number('upperChest') }, spent)
  }
  if (o.ring !== 'none') yield* addRing(metal, skinGeo, skinIndex, skinTies, o, { joints, number, s, low, isChild }, spent)
  if (o.bracelet !== 'none') yield* addBracelet(metal, root, skinIndex, o, { joints, number, s, low }, spent)
  if (o.watch !== 'none') yield* addWatch(metal, watch, root, skinIndex, o, { joints, number, s, low, hexes: watchHex }, spent)

  const put = function* (name, form, material) {
    if (!form.position.length) return
    yield* mesh(name, form, material, i => [[form.bones[i], 0, 0, 0], [255, 0, 0, 0]], 1)
  }
  yield* put('Jewellery', metal, { name: 'jewellery', metalness: 1, roughness: .24 })
  yield* put('Pearls', pearls, { name: 'pearls', metalness: .1, roughness: .22 })
  yield* put('Watch', watch, { name: 'watch', roughness: .65 })
}

// Use the shared rest shape so the UV seam stays fixed across builds. The original, dense
// tips give the same landmarks at both detail levels. Carry their coordinates
// through the same vertex reduction and pose as the rest of the skin.
export function* nailBeds({ geometry }, rest, number, skinTies, length, spent) {
  const { position } = geometry.attributes, digits = new Map(), marks = new Float32Array(2*position.count).fill(NaN)
  for (const side of ['left', 'right']) for (const name of ['Thumb', 'Index', 'Middle', 'Ring', 'Little'])
    digits.set(number(side + name + 'Distal'), { name, points: [] })
  for (let i = 0; i < position.count; i++) {
    if (!(i & 255) && spent()) yield
    const [bones, weights] = skinTies(i)
    for (const [k, bone] of bones.entries()) if (digits.has(bone) && weights[k])
      digits.get(bone).points.push({ i, p: V(...rest[i]), weight: weights[k] })
  }
  for (const { name, points } of digits.values()) {
    if (spent()) yield
    const mean = set => set.reduce((sum, { p }) => sum.add(p), V()).divideScalar(set.length)
    const base = mean(points.filter(v => v.weight < 130)), centre = mean(points)
    const along = centre.clone().sub(base).normalize()
    const tip = mean(points.sort((a, b) => b.p.dot(along) - a.p.dot(along)).slice(0, 7))
    along.subVectors(tip, base).normalize()
    const thumb = name === 'Thumb', back = thumb ? V(0, -.45, 1) : V(0, -1, 0)
    const across = V().crossVectors(along, back).normalize()
    // About 11 or 16 mm on the middle finger. Scale both axes with the distal phalanx.
    const size = tip.distanceTo(base), half = .17*size, reach = (length === 'long' ? .53 : .37)*size
    const setback = (length === 'long' ? .045 : .095)*size
    for (const { i, p } of points) {
      const d = p.clone().sub(tip)
      marks[2*i] = d.dot(across)/half
      marks[2*i+1] = 1 + 2*(d.dot(along) + setback)/reach
    }
  }
  geometry.setAttribute('_nail', new BufferAttribute(marks, 2))
}

// One rounded lacquer swatch for all ten fingers in the skin map. Preserve
// the face's UVs in texels and pad the new end so linear filtering stays local.
export function* paintNails({ geometry, material }, polish, skin, spent) {
  const { map } = material, { data, width, height } = map.image
  const side = 192, w = max(width, side), h = height + side + 8
  const rgb = new Uint8Array(4*w*h), finish = new Uint8Array(4*w*h).fill(255)
  const relief = material.normalMap && new Uint8Array(rgb.length)
  if (relief) for (let k = 0; k < relief.length; k += 4) relief.set([128, 128, 255, 255], k)
  for (let y = 0; y < height + 8; y++) {
    const row = min(y, height - 1)*width*4
    rgb.set(data.subarray(row, row + width*4), y*w*4)
    if (relief) relief.set(material.normalMap.image.data.subarray(row, row + width*4), y*w*4)
    if (material.roughnessMap) finish.set(material.roughnessMap.image.data.subarray(row, row + width*4), y*w*4)
    for (let x = width; x < w; x++) rgb.set(data.subarray(row+4*width-4, row+4*width), 4*(y*w+x))
  }
  const shade = skin.clone()
  for (let y = 0; y < side; y++) {
    if (spent()) yield
    for (let x = 0; x < side; x++) {
      const u = (x + .5 - side/2)/32, v = (y + .5 - side/2)/32
      const rim = (abs(u*(1 + .06*v))**3 + abs(v)**3)**(1/3)
      const paint = clamp((1 - rim)*32 + .5), cuticle = .18*max(0, 1 - abs(rim - 1.03)*12)
      const k = 4*((height + 8 + y)*w + x)
      shade.copy(skin).multiplyScalar(1 - cuticle).lerp(polish, paint)
        .multiplyScalar(1 - .17*paint*u*u).convertLinearToSRGB()
      rgb.set([round(255*shade.r), round(255*shade.g), round(255*shade.b), 255], k)
      finish[k+1] = round(255*(1 - .6*paint))
    }
    const start = 4*((height + 8 + y)*w + side)
    for (let k = start; k < start + 4*(w - side); k += 4) rgb.copyWithin(k, start-4, start)
  }
  map.image = { data: rgb, width: w, height: h }
  if (relief) material.normalMap.image = { data: relief, width: w, height: h }
  if (material.roughnessMap) material.roughnessMap.image = { data: finish, width: w, height: h }
  else material.roughnessMap = material.metalnessMap = Object.assign(new DataTexture(finish, w, h), {
    magFilter: map.magFilter, minFilter: map.minFilter, generateMipmaps: true, needsUpdate: true
  })

  // Only the triangles that face the back of the hand. Split at the UV seam,
  // copying all weights and morph targets. No overlay, gaps or extra draws.
  const { _nail: marks, uv } = geometry.attributes, index = geometry.index.array, copies = new Map()
  geometry.deleteAttribute('_nail')
  for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i)*width/w, uv.getY(i)*height/h)
  for (let t = 0; t < index.length; t += 3) {
    if (!(t % 1536) && spent()) yield
    const a = index[t], b = index[t+1], c = index[t+2]
    if (!Number.isFinite(marks.getY(a)) || !Number.isFinite(marks.getY(b)) || !Number.isFinite(marks.getY(c))) continue
    if (max(marks.getY(a), marks.getY(b), marks.getY(c)) < -1.2) continue
    const x = marks.getX(a), y = marks.getY(a)
    if ((marks.getX(b)-x)*(marks.getY(c)-y) <= (marks.getY(b)-y)*(marks.getX(c)-x)) continue
    for (let k = t; k < t+3; k++) {
      if (!copies.has(index[k])) copies.set(index[k], uv.count + copies.size)
      index[k] = copies.get(index[k])
    }
  }
  const extend = ({ array, itemSize, normalized, name }) => {
    const values = new array.constructor(array.length + itemSize*copies.size)
    values.set(array)
    for (const [from, to] of copies) values.set(array.subarray(from*itemSize, (from+1)*itemSize), to*itemSize)
    return Object.assign(new BufferAttribute(values, itemSize, normalized), { name })
  }
  for (const [key, a] of Object.entries(geometry.attributes)) geometry.setAttribute(key, extend(a))
  for (const [key, targets] of Object.entries(geometry.morphAttributes)) geometry.morphAttributes[key] = targets.map(extend)
  const at = v => side/2 + 32*clamp(v, -2.95, 2.95)
  for (const [from, to] of copies) {
    geometry.attributes.uv.setXY(to, at(marks.getX(from))/w, (height + 8 + at(marks.getY(from)))/h)
    geometry.attributes.color.setXYZ(to, 1, 1, 1)
  }
}
