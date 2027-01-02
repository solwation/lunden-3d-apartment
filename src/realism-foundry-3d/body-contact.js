import { Box3, BoxGeometry, CylinderGeometry, Line3, Matrix4, Mesh, MeshStandardMaterial, TorusGeometry, Triangle, Vector3 } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { figurePart } from './merged-figure.js'
import { cross, unit } from './patches.js'
import { crossings, sitSteps } from './skeleton.js'
import { drain, mapped, never } from './steps.js'
import { reach } from './jackets.js'
import { skirtHanger } from './skirt.js'

// The seat's own middle and radius, in front of the origin, and how thick a surface and a stool's pad are.
const SEAT = { z: .02, radius: .18 }, BOARD = { thick: .04, deep: .5, wide: 1 }, PAD = .08, TUBE = .009

const prop = (name, shape) => {
  const mesh = new Mesh(shape, new MeshStandardMaterial({ name: 'ground', color: 0x8d8a83, roughness: .9 }))
  mesh.name = name
  return mesh
}

/** One round support for both a seated recipe and a standing figure sitting down. With a ring it is an open stool. */
export function seatProp(height, ring) {
  if (!ring) return prop('Seat', new CylinderGeometry(SEAT.radius, SEAT.radius, height, 48).translate(0, height/2, SEAT.z))
  const { y, radius, tube } = ring, spokes = [0, 1, 2].map(k => new CylinderGeometry(.005, .005, radius, 8).rotateX(Math.PI/2).translate(0, y, radius/2).rotateY(k*Math.PI*2/3))
  return prop('Seat', mergeGeometries([new CylinderGeometry(SEAT.radius, SEAT.radius, PAD, 48).translate(0, height - PAD/2, 0), new CylinderGeometry(.02, .02, height - PAD, 16).translate(0, (height - PAD)/2, 0),
    new CylinderGeometry(.17, .18, .015, 48).translate(0, .0075, 0), new TorusGeometry(radius, tube, 8, 64).rotateX(Math.PI/2).translate(0, y, 0), ...spokes]).translate(0, 0, SEAT.z))
}

/** The table that a hand rests on: a board from its near edge and away, on two gables. */
export function surfaceProp({ top, edge, turn }) {
  const { thick, deep, wide } = BOARD, middle = edge + deep/2
  return prop('Surface', mergeGeometries([new BoxGeometry(wide, thick, deep).translate(0, top - thick/2, middle),
    ...[-1, 1].map(s => new BoxGeometry(.03, top - thick, deep - .1).translate(s*(wide/2 - .015), (top - thick)/2, middle))]).rotateY(turn))
}

/**
 * What a seated figure rests on besides the seat, from the recipe's own options, or undefined for none.
 * held names the hands that are taken and below how far what they hold reaches under the grip.
 */
export function restPlan({ seat, rest, surface, surfaceEdge, surfaceTurn, legs, feet, ringHeight: ring, ringRadius }, held, below = .06) {
  const hands = { none: [], left: ['left'], right: ['right'], both: ['left', 'right'] }[rest], taken = hands.find(side => held.includes(side))
  if (taken) throw RangeError(`The ${taken} hand holds something and cannot rest on the surface. Choose the other hand`)
  const crossing = crossings[legs]
  if (feet === 'ring' && crossing?.[1] === 'ankle') throw RangeError('Crossed ankles need the floor. Choose crossed knees or both feet on the ring')
  if (feet === 'ring' && ring > seat - PAD - TUBE) throw RangeError(`A ring at ${ring} m does not fit under a seat at ${seat} m. Lower the ring or raise the seat`)
  if (!hands.length && !crossing && feet === 'floor') return
  return { crossing, rest: hands, below, board: hands.length ? { top: surface, edge: surfaceEdge, turn: surfaceTurn*Math.PI/180 } : undefined, ring: feet === 'ring' ? { y: ring, radius: ringRadius, tube: TUBE, z: SEAT.z } : undefined }
}

// How far ahead a point is, counted square to the board's edge, and how far to its side.
const aheadOn = ({ turn }, x, z) => x*Math.sin(turn) + z*Math.cos(turn), besideOn = ({ turn }, x, z) => x*Math.cos(turn) - z*Math.sin(turn)
// How far a point is from the board, below zero inside it. x and z are its own.
function fromBoard({ top, edge }, x, y, z) {
  const { thick, deep, wide } = BOARD, out = [Math.abs(x) - wide/2, Math.abs(y - top + thick/2) - thick/2, Math.abs(z - edge - deep/2) - deep/2]
  return Math.min(Math.max(...out), 0) + Math.hypot(...out.map(d => Math.max(d, 0)))
}

// A point and a normal as the bones carry them. moves holds a matrix for each bone.
function carry(position, normal, index, weight, moves) {
  const out = { position: new Float32Array(position.length), normal: normal && new Float32Array(position.length) }
  for (let i = 0; i < position.length/3; i++) {
    const p = [0, 0, 0], n = [0, 0, 0], [x, y, z] = position.subarray(3*i, 3*i + 3)
    for (let k = 0; k < 4; k++) {
      const w = weight[4*i + k]/255, m = moves[index[4*i + k]]
      if (w) for (let r = 0; r < 3; r++) {
        p[r] += w*(m[r]*x + m[4 + r]*y + m[8 + r]*z + m[12 + r])
        if (normal) n[r] += w*(m[r]*normal[3*i] + m[4 + r]*normal[3*i + 1] + m[8 + r]*normal[3*i + 2])
      }
    }
    out.position.set(p, 3*i)
    if (normal) out.normal.set(unit(n), 3*i)
  }
  return out
}

// How much a foot must rise to lie on the ring. Only what is over or in the tube counts.
function onRing({ y, radius, tube, z }, parts) {
  let lift = -Infinity
  for (const { position: at, index } of parts) for (let i = 0; i < index.length; i += 3) {
    const [a, b, c] = [0, 1, 2].map(k => 3*index[i+k]), out = [a, b, c].map(k => Math.hypot(at[k], at[k+2] - z) - radius)
    if (Math.min(...out) > .03 || Math.max(...out) < -.03) continue
    const long = Math.max(...[[a, b], [b, c], [c, a]].map(([m, n]) => Math.hypot(at[m] - at[n], at[m+1] - at[n+1], at[m+2] - at[n+2]))), steps = Math.min(30, Math.ceil(long/.003))
    for (let u = 0; u <= steps; u++) for (let w = 0; w <= steps - u; w++) {
      const [px, py, pz] = [0, 1, 2].map(k => at[a+k] + ((at[b+k] - at[a+k])*u + (at[c+k] - at[a+k])*w)/steps), off = Math.hypot(px, pz - z) - radius
      if (Math.abs(off) < tube) lift = Math.max(lift, y + Math.sqrt(tube*tube - off*off) - py)
    }
  }
  return lift === -Infinity ? 0 : lift
}

// The triangles of a posed part, each as three corners.
const corners = ({ position: at, index }) => Array.from({ length: index.length/3 }, (_, f) => [0, 1, 2].map(k => ({ at: [...at.subarray(3*index[3*f+k], 3*index[3*f+k] + 3)] })))

// Triangles with sides no longer than so many metres. Two that share a side split it alike.
function fine(faces, long = .03) {
  const out = [], left = [...faces]
  while (left.length) {
    const f = left.pop(), far = f.map(({ at: a }, k) => { const b = f[(k + 1)%3].at; return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) }), k = far.indexOf(Math.max(...far))
    if (far[k] <= long) { out.push(f); continue }
    const [a, b, c] = [f[k], f[(k + 1)%3], f[(k + 2)%3]], half = (x, y) => x.map((v, i) => (v + y[i])/2), middle = { at: half(a.at, b.at), ...a.up && { up: half(a.up, b.up), share: (a.share + b.share)/2 } }
    left.push([a, middle, c], [middle, b, c])
  }
  return out
}

// How far a point is from the nearest of some triangles, below zero inside them, and the way out from there.
// Beyond reach it is only told to be far.
// Each corner is { at }. Where they leave a hole, as a leg does at the hip, inside is where most of the
// surroundings are covered.
// Loose cloth folds so deeply that a fold may face a point inside it, so there every near point is looked up.
function* signedDistance(coarse, spent, loose = false) {
  const faces = fine(coarse)
  if (spent()) yield
  const points = new Map(), sides = new Map(), face = new Triangle(), c = new Vector3(), share = new Vector3(), key = at => at.map(x => Math.round(x*1e5)).join(), [u, v] = [0, 1].map(() => new Vector3())
  for (const [n, f] of faces.entries()) {
    if (!(n & 63) && spent()) yield
    const keys = f.map(({ at }) => key(at))
    const turn = u.fromArray(f[1].at).sub(c.fromArray(f[0].at)).cross(v.fromArray(f[2].at).sub(c)).clone()
    f.forEach(({ at }, k) => { if (!points.has(keys[k])) points.set(keys[k], { at, round: [], normal: new Vector3() }); points.get(keys[k]).round.push(f); points.get(keys[k]).normal.add(turn) })
    f.keys = keys
    for (let k = 0; k < 3; k++) { const side = [keys[k], keys[(k + 1)%3]].sort().join('/'); sides.set(side, (sides.get(side) ?? 0) + 1) }
  }
  if (spent()) yield
  const list = [...points.values()], rim = new Set([...sides].flatMap(([side, n]) => n === 1 ? side.split('/') : []))
  if (spent()) yield
  for (const f of faces) { f.rim = f.keys.some(key => rim.has(key)); f.normals = f.keys.map(key => points.get(key).normal.normalize()) }
  // The solid angles that all faces fill round a point, halved.
  const flat = Float64Array.from(coarse.flatMap(f => f.flatMap(({ at }) => at)))
  const covered = q => {
    let sum = 0
    for (let i = 0; i < flat.length; i += 9) {
      const ax = flat[i] - q.x, ay = flat[i+1] - q.y, az = flat[i+2] - q.z, bx = flat[i+3] - q.x, by = flat[i+4] - q.y, bz = flat[i+5] - q.z, cx = flat[i+6] - q.x, cy = flat[i+7] - q.y, cz = flat[i+8] - q.z
      const a = Math.sqrt(ax*ax + ay*ay + az*az), b = Math.sqrt(bx*bx + by*by + bz*bz), c = Math.sqrt(cx*cx + cy*cy + cz*cz)
      sum += Math.atan2(ax*(by*cz - bz*cy) + ay*(bz*cx - bx*cz) + az*(bx*cy - by*cx), a*b*c + (ax*bx + ay*by + az*bz)*c + (bx*cx + by*cy + bz*cz)*a + (cx*ax + cy*ay + cz*az)*b)
    }
    return sum > Math.PI
  }
  // The corners by the cell of space they lie in, so only those round a point need a look.
  const cell = .025, cells = new Map(), code = (i, j, k) => (i + 512)*1048576 + (j + 512)*1024 + k + 512
  for (const corner of list) { const at = code(...corner.at.map(x => Math.floor(x/cell))); if (!cells.has(at)) cells.set(at, []); cells.get(at).push(corner) }
  // Many points ask from the same cell, so the corners in each shell of cells round it are kept.
  const shells = new Map()
  const shell = (i, j, k, ring) => {
    const at = 8*code(i, j, k) + ring
    let found = shells.get(at)
    if (!found) {
      found = []
      for (let a = -ring; a <= ring; a++) for (let b = -ring; b <= ring; b++) {
        const step = Math.max(Math.abs(a), Math.abs(b)) === ring || !ring ? 1 : 2*ring
        for (let c = -ring; c <= ring; c += step) for (const corner of cells.get(code(i + a, j + b, k + c)) ?? []) found.push(corner)
      }
      shells.set(at, found)
    }
    return found
  }
  const box = new Box3().setFromPoints(list.map(({ at }) => new Vector3(...at)))
  if (spent()) yield
  return (q, reach = Infinity) => {
    if (reach < Infinity && box.distanceToPoint(q) > reach) return { far: Infinity }
    const nearest = [], look = corner => {
      const at = corner.at, d = (at[0] - q.x)**2 + (at[1] - q.y)**2 + (at[2] - q.z)**2
      if (nearest.length === 5 && d >= nearest[4].d) return
      let n = nearest.length
      while (n && nearest[n-1].d > d) n--
      nearest.splice(n, 0, { d, corner })
      if (nearest.length > 5) nearest.pop()
    }
    const [i, j, k] = [q.x, q.y, q.z].map(x => Math.floor(x/cell))
    let ring = 0
    // One shell of cells after another, until all further ones are further away.
    for (; ring < Math.min(6, reach/cell + 2) && !(nearest.length === 5 && nearest[4].d <= ((ring - 1)*cell)**2 && ring); ring++) for (const corner of shell(i, j, k, ring)) look(corner)
    if (reach < Infinity ? !nearest.length : nearest.length < 5 || nearest[4].d > ((ring - 1)*cell)**2) {
      if (reach < Infinity) return { far: Infinity }
      nearest.length = 0; for (const corner of list) look(corner)
    }
    let best = Infinity, on, out, open
    for (const f of new Set(nearest.flatMap(({ corner }) => corner.round))) {
      face.a.fromArray(f[0].at); face.b.fromArray(f[1].at); face.c.fromArray(f[2].at)
      face.closestPointToPoint(q, c)
      const d = c.distanceToSquared(q)
      if (d >= best || !face.getBarycoord(c, share)) continue
      best = d; on = c.clone(); open = f.rim
      out = f.normals[0].clone().multiplyScalar(share.x).addScaledVector(f.normals[1], share.y).addScaledVector(f.normals[2], share.z).normalize()
    }
    // Cloth turned up inside a hem faces the other way, and in a coarse mesh it may lie outermost.
    const to = q.clone().sub(on), far = Math.sqrt(best), beyond = to.dot(out) >= 0, sign = (far > .002 && (open || far > .004 && (!beyond || loose && box.containsPoint(q))) ? !covered(q) : beyond) ? 1 : -1
    return { far: sign*far, way: far > .002 ? to.multiplyScalar(sign/far) : out, open }
  }
}

function* distances(solids, spent, loose) {
  const out = []
  for (const faces of solids) out.push(yield* signedDistance(faces, spent, loose))
  return out
}

/** Measure the actual weighted surfaces using the supplied bones, live or detached. */
export function contacts(root, skeleton) {
  const all = skeleton.bones
  const moves = () => all.map((bone, i) => new Matrix4().multiplyMatrices(bone.matrixWorld, skeleton.boneInverses[i]).elements)
  const posed = mesh => { const { position, normal, skinIndex, skinWeight } = mesh.geometry.attributes; return carry(position.array, normal.array, skinIndex.array, skinWeight.array, moves()) }
  const skin = figurePart(root, 'Skin').geometry.attributes, feel = {}, hand = side => {
    const own = new Map(all.flatMap(({ name }, i) => name.startsWith(side) && /Hand|Thumb|Index|Middle|Ring|Little/.test(name) ? [[i, [name, []]]] : [])), ids = []
    for (let i = 0; i < skin.position.count; i++) if (own.has(skin.skinIndex.array[4*i])) ids.push(i)
    const pick = ({ array, itemSize }) => new array.constructor(ids.flatMap(i => [...array.subarray(itemSize*i, itemSize*(i + 1))]))
    const every = [skin.position, skin.skinIndex, skin.skinWeight].map(pick), some = new Map()
    // With names, only the points on those bones.
    return names => {
      const key = names?.join() ?? ''
      if (!some.has(key)) {
        const keep = ids.flatMap((_, i) => !names || names.includes(own.get(every[1][4*i])[0]) ? [i] : [])
        some.set(key, every.map((array, k) => names ? new array.constructor(keep.flatMap(i => [...array.subarray((k ? 4 : 3)*i, (k ? 4 : 3)*(i + 1))])) : array))
      }
      const [position, index, weight] = some.get(key)
      for (const [, points] of own.values()) points.length = 0
      const { position: now } = carry(position, null, index, weight, moves())
      for (let i = 0; i < position.length/3; i++) own.get(index[4*i])[1].push(now.subarray(3*i, 3*i + 3))
      return [...own.values()].filter(([, points]) => points.length)
    }
  }
  const each = position => Array.from({ length: position.length/3 }, (_, i) => [...position.subarray(3*i, 3*i + 3)])
  // Points all over a coarse cloth, so a finger can rest between its corners.
  const spread = mesh => {
    const { position, normal } = posed(mesh), index = mesh.geometry.index.array, at = [...position], up = [...normal]
    for (let i = 0; i < index.length; i += 3) {
      const [a, b, c] = [0, 1, 2].map(k => position.subarray(3*index[i+k], 3*index[i+k] + 3)), side = [0, 1, 2].map(k => b[k] - a[k]), down = [0, 1, 2].map(k => c[k] - a[k])
      const steps = Math.min(5, Math.floor(Math.max(Math.hypot(...side), Math.hypot(...down))/.016))
      if (steps < 2) continue
      const face = unit(cross(side, down))
      for (let u = 0; u <= steps; u++) for (let w = 0; w <= steps - u; w++) { at.push(...a.map((v, k) => v + (side[k]*u + down[k]*w)/steps)); up.push(...face) }
    }
    return { position: Float32Array.from(at), normal: Float32Array.from(up) }
  }
  // How near the middle the knees come when the thighs meet, from the bare legs at rest.
  function together() {
    const { position } = (figurePart(root, 'Trousers') ?? figurePart(root, 'Legs')).geometry.attributes, place = name => new Vector3().setFromMatrixPosition(skeleton.boneInverses[skeleton.bones.findIndex(b => b.name === name)].clone().invert())
    const hip = place('leftUpperLeg'), knee = place('leftLowerLeg')
    let room = Infinity
    for (let i = 0; i < position.count; i++) {
      const share = (hip.y - position.getY(i))/(hip.y - knee.y)
      if (position.getX(i) > 0 && share > .3 && share < 1.2) room = Math.min(room, position.getX(i)/Math.min(1, share))
    }
    return knee.x - room
  }
  // The points of some meshes on the bones that match, as posed, with the triangles between them.
  function limb(meshes, on, keep = () => true) {
    const named = new Set(all.flatMap(({ name }, i) => on.test(name) ? [i] : []))
    const cut = meshes.map(mesh => {
      const { position, normal, skinIndex, skinWeight } = mesh.geometry.attributes, ids = [], place = new Map()
      for (let i = 0; i < position.count; i++) if (named.has(skinIndex.array[4*i]) && keep(position.getX(i), position.getY(i), position.getZ(i))) { place.set(i, ids.length); ids.push(i) }
      const pick = ({ array, itemSize }) => new array.constructor(ids.flatMap(i => [...array.subarray(itemSize*i, itemSize*(i + 1))])), index = []
      for (let i = 0, t = mesh.geometry.index.array; i < t.length; i += 3) if ([0, 1, 2].every(k => place.has(t[i + k]))) index.push(...[0, 1, 2].map(k => place.get(t[i + k])))
      return { mesh, ids, index, own: [position, normal, skinIndex, skinWeight].map(pick) }
    })
    return () => cut.map(({ mesh, ids, index, own }) => ({ mesh, ids, index, ...carry(...own, moves()) }))
  }
  const worn = () => skeleton && (figurePart(root, 'Skin').parent?.children ?? root.children).filter(m => m.isSkinnedMesh)
  // How far some posed points keep from the board. A triangle's side that passes the near edge counts where it does.
  function clearance(board, parts) {
    let least = Infinity
    for (const { position: at, index } of parts) {
      const x = i => besideOn(board, at[i], at[i+2]), z = i => aheadOn(board, at[i], at[i+2])
      for (let i = 0; i < at.length; i += 3) least = Math.min(least, fromBoard(board, x(i), at[i+1], z(i)))
      for (let i = 0; i < index.length; i++) {
        const a = 3*index[i], b = 3*index[i%3 === 2 ? i - 2 : i + 1], over = (board.edge + 1e-4 - z(a))/(z(b) - z(a))
        if (over > 0 && over < 1) least = Math.min(least, fromBoard(board, x(a) + over*(x(b) - x(a)), at[a+1] + over*(at[b+1] - at[a+1]), board.edge + 1e-4) - 1e-4)
      }
    }
    return least
  }
  /** Measures the crossed legs, and lets them give where one lies on the other. */
  function crossed(p, [top, where], surfaces, seat, open, spent) {
    const low = top === 'left' ? 'right' : 'left', legs = [top, low].map(side => limb(surfaces, RegExp('^' + side + '(Upper|Lower)Leg|^' + side + '(Foot|Toes)')))
    const hip = p.rest.get(top + 'UpperLeg').y, knee = p.rest.get(top + 'LowerLeg').y, shares = legs[0]().map(({ mesh, ids }) => ids.map(i => (hip - mesh.geometry.attributes.position.getY(i))/(hip - knee)))
    const upShares = legs[1]().map(({ mesh, ids }) => ids.map(i => (hip - mesh.geometry.attributes.position.getY(i))/(hip - knee)))
    const [shoes, others] = [top, low].map(side => limb(worn(), RegExp('^' + side + '(Foot|Toes)')))
    const solid = parts => signedDistance(parts.flatMap(corners), spent, slack > 0)
    // Full thighs flatten more: by what they are thicker than most just above the knee.
    const size = p.rest.get(top + 'UpperLeg').distanceTo(p.rest.get(top + 'LowerLeg'))/.415, round = legs[0]().at(-1), across = round.ids.filter((_, i) => Math.abs(shares.at(-1)[i] - .75) < .05).map(i => round.mesh.geometry.attributes.position.getX(i)*(top === 'left' ? 1 : -1))
    const soft = Math.min(.03, Math.max(0, 1.5*(Math.max(...across) - Math.min(...across))/size - .27))
    // Wide trousers hang well clear of the shin. The slack folds away where the legs meet.
    const shin = p.rest.get(top + 'LowerLeg').y, sole = p.rest.get(top + 'Foot').y, below = round.ids.map(i => [0, 1].map(k => round.mesh.geometry.attributes.position.array[3*i+k])).filter(([, y]) => y < shin - .25*(shin - sole)).map(([x]) => x)
    const hang = figurePart(root, 'Trousers') && below.length ? (Math.max(...below) - Math.min(...below))/size : 0, slack = hang > .2 ? hang - .155 : 0
    let torso, other = {}
    const forearms = {}
    const between = {
      // How much of the calves may lie into each other before they flatten: cloth gives more than skin.
      give: (figurePart(root, 'Trousers') ? .035 : .02) + soft + slack,
      slack: slack*size,
      soft,
      skirted: !!(figurePart(root, 'Coattails') ?? figurePart(root, 'ApronSkirt') ?? figurePart(root, 'Skirt')),
      * gap(from) {
        // The other leg stands still while this one looks for its place.
        const yours = legs[1](), now = [yours[0].position[0], yours[0].position.at(-1), yours[0].position.at(-2)].join()
        if (now !== other.now) other = { now, far: yield* solid(yours.slice(-1)) }
        let least = Infinity
        for (const [n, { position }] of legs[0]().entries()) for (const [i, share] of shares[n].entries()) {
          if (share < from) continue
          if (!(i & 15) && spent()) yield
          least = Math.min(least, other.far(new Vector3(...position.subarray(3*i, 3*i + 3)), .05).far)
        }
        return least
      },
      // Seen from above, the widest gap that a straight line between the feet can have.
      feet() {
        const [mine, yours] = [shoes, others].map(foot => foot().flatMap(({ position }) => each(position)))
        return Math.max(...Array.from({ length: 36 }, (_, i) => {
          const along = q => q[0]*Math.cos(i*Math.PI/18) + q[2]*Math.sin(i*Math.PI/18)
          return Math.min(...mine.map(along)) - Math.max(...yours.map(along))
        }))
      },
      // How far a forearm and its hand keep from the body.
      * arm(side) {
        if (spent()) yield
        torso ??= yield* solid(limb([figurePart(root, 'Jacket') ?? figurePart(root, 'Shirt') ?? figurePart(root, 'Skin')], /^(hips|spine|chest|upperChest)$/i)())
        if (spent()) yield
        const points = (forearms[side] ??= limb(worn(), RegExp('^' + side + '(LowerArm|Hand|Thumb|Index|Middle|Ring|Little)')))().flatMap(({ position }) => each(position)).map(q => new Vector3(...q))
        let least = Infinity
        for (const [i, q] of points.entries()) { if (!(i & 15) && spent()) yield; least = Math.min(least, torso(q, .05).far) }
        return least
      },
      * stack() {
        // The skin of a coarse leg may meet between its corners too.
        const [mine, yours] = [[legs[0], shares, share => share > .5 && share < 1], [legs[1], upShares, share => share > .65 && share < 1.05]].map(([leg, shares, near]) => {
          const faces = leg().flatMap(({ position, normal, index }, m) => corners({ position, index }).map((face, f) => face.map(({ at }, k) => { const i = index[3*f+k]; return { at, up: [...normal.subarray(3*i, 3*i + 3)], share: shares[m][i] } })).filter(face => face.some(({ share }) => near(share))))
          return [...new Map(fine(faces).flat().filter(({ share }) => near(share)).map(point => [point.at.join(), point])).values()]
        })
        let deep = -Infinity
        const under = mine.filter(({ up }) => up[1] < -.3)
        for (const { at: [x, y, z], up } of yours) {
          if (up[1] < .5) continue
          if (spent()) yield
          for (const { at } of under) if (Math.hypot(at[0] - x, at[2] - z) < .035) deep = Math.max(deep, y - at[1])
        }
        return deep === -Infinity ? .02 : deep
      },
      // How far the calves and the feet keep from the seat, which is only a pad when it has a ring.
      pad() {
        // A coarse calf may meet the pad between its corners too.
        const calf = (leg, shares) => fine(leg().flatMap((part, m) => corners(part).filter((_, f) => [0, 1, 2].every(k => shares[m][part.index[3*f+k]] > 1)))).flat().map(({ at }) => at)
        const at = [calf(legs[0], shares), calf(legs[1], upShares), ...[shoes, others].map(foot => foot().flatMap(({ position }) => each(position)))].flat()
        return Math.min(...at.map(([x, y, z]) => Math.max(Math.hypot(x, z - SEAT.z) - SEAT.radius, y - seat, open ? seat - PAD - y : -Infinity)))
      },
      floor: () => Math.min(...shoes().flatMap(({ position }) => position.filter((_, i) => i%3 === 1).length ? [position.reduce((least, y, i) => i%3 === 1 ? Math.min(least, y) : least, Infinity)] : []))
    }
    return { between, press: where === 'knee' || slack ? () => press(p, [top, low], where, slack*size, [...['Seams', 'Bindings'].map(name => figurePart(root, name)).filter(Boolean), ...surfaces], spent) : undefined }
  }
  // Two legs that lie on each other flatten there. Where both would be, each gives way until it is as far inside itself as
  // inside the other. The shape is kept at rest, so the bones still carry it.
  function* press(p, sides, where, loose, surfaces, spent) {
    const size = p.rest.get('leftUpperLeg').distanceTo(p.rest.get('leftLowerLeg'))/.415, room = .0006*size, now = moves(), blend = new Matrix4(), q = new Vector3()
    const own = sides.map(side => new Set(all.flatMap(({ name }, i) => RegExp('^' + side + '(Upper|Lower)Leg').test(name) ? [i] : []))), legs = [[], []], faces = [[], []]
    const cloths = yield* mapped(surfaces, mesh => {
      const { position, normal } = posed(mesh), { skinIndex, skinWeight } = mesh.geometry.attributes, index = mesh.geometry.index.array, points = []
      for (let i = 0; i < position.length/3; i++) {
        const share = own.map(bones => [0, 1, 2, 3].reduce((sum, k) => sum + (bones.has(skinIndex.array[4*i+k]) ? skinWeight.array[4*i+k]/255 : 0), 0)), n = share[0] >= share[1] ? 0 : 1
        const shin = [0, 1, 2, 3].reduce((sum, k) => sum + (/LowerLeg/.test(all[skinIndex.array[4*i+k]].name) ? skinWeight.array[4*i+k] : 0), 0) > 127
        points.push({ i, n, shin, share: share[n], at: [...position.subarray(3*i, 3*i+3)] })
      }
      // Briefs lie on skin that is there under them too, so the skin alone tells where a leg is.
      if (mesh === surfaces.at(-1)) for (let i = 0; i < index.length; i += 3) {
        const face = [0, 1, 2].map(k => points[index[i+k]]), n = face[0].n
        if (face.every(point => point.n === n && point.share > (loose ? .3 : .5))) faces[n].push(face)
      }
      const cloth = { mesh, points, before: position, at: position.slice(), normal, moved: new Set() }
      for (const point of points) if (point.share) { legs[point.n].push(point); point.cloth = cloth }
      return cloth
    }, spent)
    // The flesh by the hip moves with the body, and behind the hip there is no leg to meet.
    const ramp = t => { const x = Math.min(1, Math.max(0, t)); return x*x*(3 - 2*x) }, hips = sides.map(side => p.place(side + 'UpperLeg')), ways = sides.map((side, n) => p.place(side + 'LowerLeg').sub(hips[n]))
    for (const n of [0, 1]) legs[n] = legs[n].filter(point => (point.give = ramp((point.share - .15)/.6)*ramp((q.fromArray(point.at).sub(hips[1-n]).dot(ways[1-n])/ways[1-n].lengthSq() - .03)/.15)))
    // Loose cloth gives way as a whole, so what one point moves is shared with those round it. What is sewn on it follows.
    const worn = cloths.at(-1), beside = loose && worn.points.map(() => new Set()), trims = []
    if (loose) {
      for (let i = 0, t = worn.mesh.geometry.index.array; i < t.length; i++) { const a = t[i], b = t[i%3 === 2 ? i - 2 : i + 1]; beside[a].add(b); beside[b].add(a) }
      for (const n of [0, 1]) {
        trims.push(...legs[n].filter(({ cloth }) => cloth !== worn))
        legs[n] = legs[n].filter(({ cloth }) => cloth === worn)
      }
    }
    const moved = i => [0, 1, 2].map(k => worn.points[i].at[k] - worn.before[3*i+k])
    const share = passes => {
      let by = worn.points.map((_, i) => moved(i))
      for (let pass = 0; pass < passes; pass++) by = by.map((own, i) => own.map((x, k) => { let sum = 2*x; for (const j of beside[i]) sum += by[j][k]; return sum/(beside[i].size + 2) }))
      for (const [i, point] of worn.points.entries()) if (Math.hypot(...by[i]) > 1e-5) { point.at = by[i].map((x, k) => worn.before[3*i+k] + x); worn.moved.add(i) }
    }
    // The leg on top gives way upwards from the other and that one downwards, never out on the far side.
    // Crossed ankles give way ahead and back.
    const low = where === 'ankle', [lower, upper] = [1, 0].map(n => low ? p.place(sides[n] + 'Foot').sub(p.place(sides[n] + 'LowerLeg')) : ways[n])
    const apart = lower.cross(upper.clone()).normalize()
    if ((low ? apart.z : apart.y) < 0) apart.negate()
    // The shins in wide trousers part the nearest way.
    const clear = (way, n, { shin }) => { if (loose && shin) return way; const by = way.dot(apart)*(n ? -1 : 1); return by < .45 ? way.addScaledVector(apart, (n ? -1 : 1)*(.45 - by)).normalize() : way }
    if (loose) {
      // First it falls in against its own leg where the other is near. What is left is what fitted trousers have.
      const lines = sides.map(side => ['UpperLeg', 'LowerLeg', 'Foot'].map(name => p.place(side + name))).map(([hip, knee, foot]) => [new Line3(hip, knee), new Line3(knee, foot)]), on = new Vector3()
      const from = (n, q) => { let best; for (const line of lines[n]) { const at = line.closestPointToPoint(q, true, on), far = at.distanceTo(q); if (!best || far < best.far) best = { far, at: at.clone() } } return best }
      for (const n of [0, 1]) for (const point of legs[n]) {
        if (spent()) yield
        q.fromArray(point.at)
        // By the groin the cut is as narrow as any.
        const mine = from(n, q), down = point.shin ? 1 : ramp((lines[n][0].closestPointToPointParameter(q, true) - .35)/.35), by = down*Math.min(.5*loose, Math.max(0, mine.far - .05*size))*(1 - ramp((from(1-n, q).far/size - .1)/.12))*point.give
        if (by > 0) { q.addScaledVector(mine.at.sub(q).normalize(), by).toArray(point.at); worn.moved.add(point.i) }
      }
    }
    let near = yield* distances(faces, spent, loose)
    for (const n of [0, 1]) for (const [i, point] of legs[n].entries()) {
      if (!(i & 7) && spent()) yield
      q.fromArray(point.at)
      if (near[1-n](q).far >= room) continue
      for (let pass = 0; pass < 24; pass++) {
        const mine = near[n](q), yours = near[1-n](q), miss = yours.far - mine.far - 2*room
        if (Math.abs(miss) < 1e-4) break
        const way = clear(yours.way, n, point).sub(mine.way), steep = Math.max(.6, way.lengthSq())
        q.addScaledVector(way, -Math.max(-.04*size, Math.min(.04*size, miss))/steep)
      }
      // A point of loose cloth that found its balance on the wrong side starts over below, the nearest way out.
      if (loose && q.distanceTo(new Vector3(...point.at)) > .07*size) { point.to = new Vector3(...point.at); continue }
      point.to = q.clone().sub(new Vector3(...point.at)).multiplyScalar(point.give).add(new Vector3(...point.at))
    }
    // What still lies in the other then goes out the nearest way.
    for (let round = 0; round < (loose ? 7 : 5); round++) {
      for (const point of legs.flat()) if (point.to) { point.to.toArray(point.at); point.cloth.moved.add(point.i); point.to = null }
      if (loose && round === 2) share(2)
      near = yield* distances(faces, spent, loose)
      for (const n of [0, 1]) for (const [i, point] of legs[n].entries()) {
        if (!(i & 15) && spent()) yield
        const { far, way } = near[1-n](q.fromArray(point.at))
        if (far < room) point.to = q.addScaledVector(clear(way, n, point), Math.min(.02*size, .6*(room - far))*point.give).clone()
      }
    }
    for (const point of trims) {
      if (spent()) yield
      const round = []
      for (let i = 0; i < worn.points.length; i++) round.push([Math.hypot(...point.at.map((x, k) => x - worn.before[3*i+k])), i])
      const close = round.sort((a, b) => a[0] - b[0]).slice(0, 4), sum = close.reduce((sum, [d]) => sum + 1/(d + 1e-4), 0)
      if (close[0][0] > .04*size) continue
      point.at = point.at.map((x, k) => x + close.reduce((by, [d, i]) => by + moved(i)[k]/(d + 1e-4)/sum, 0))
      point.cloth.moved.add(point.i)
    }
    // Round the raised hip the seat of the trousers stays inside the shirt.
    if (figurePart(root, 'Trousers') && figurePart(root, 'Shirt')) {
      if (spent()) yield
      const mesh = figurePart(root, 'Jacket') ?? figurePart(root, 'Shirt'), shirt = yield* signedDistance(corners({ ...posed(mesh), index: mesh.geometry.index.array }), spent)
      for (const [i, point] of legs[0].entries()) {
        if (!(i & 15) && spent()) yield
        if (q.fromArray(point.at).z > hips[0].z + .06*size) continue
        const { far, way, open } = shirt(q)
        if (open || far > .025*size || far < -.003*size) continue
        q.addScaledVector(way, -(far + .003*size)).toArray(point.at)
        point.cloth.moved.add(point.i)
      }
    }
    for (const { cloth, at, i } of loose ? [...worn.points.map(point => ({ ...point, cloth: worn })), ...trims] : legs.flat()) if (cloth.moved.has(i)) cloth.at.set(at, 3*i)
    for (const { mesh, before, at, normal: turn, moved } of cloths) {
      if (spent()) yield
      const { position, normal, skinIndex, skinWeight } = mesh.geometry.attributes, index = mesh.geometry.index.array, key = i => [0, 1, 2].map(k => Math.round(before[3*i+k]*1e5)).join()
      // The normals turn as far as the faces round each point do.
      const [flat, bent] = [before, at].map(at => {
        const sums = new Map()
        for (let i = 0; i < index.length; i += 3) {
          const [a, b, c] = [0, 1, 2].map(k => at.subarray(3*index[i+k], 3*index[i+k] + 3)), face = cross([0, 1, 2].map(k => b[k] - a[k]), [0, 1, 2].map(k => c[k] - a[k]))
          for (let k = 0; k < 3; k++) { const of = key(index[i+k]), sum = sums.get(of) ?? [0, 0, 0]; sums.set(of, sum.map((v, k) => v + face[k])) }
        }
        return i => unit(sums.get(key(i)))
      })
      for (let i = 0; i < position.count; i++) {
        if (!(i & 63) && spent()) yield
        const a = flat(i), b = bent(i)
        if (!moved.has(i) && a.every((v, k) => Math.abs(v - b[k]) < 1e-4)) continue
        // Back to rest through the same weighted bones.
        const e = blend.elements.fill(0)
        for (let k = 0; k < 4; k++) for (let j = 0; j < 16; j++) e[j] += skinWeight.array[4*i+k]/255*now[skinIndex.array[4*i+k]][j]
        blend.invert()
        position.setXYZ(i, ...q.fromArray(at, 3*i).applyMatrix4(blend))
        normal.setXYZ(i, ...q.set(...[0, 1, 2].map(k => turn[3*i+k] + b[k] - a[k])).transformDirection(blend))
      }
    }
  }
  const settle = (p, seat, size, held, plan) => drain(settleSteps(p, seat, size, held, plan))
  function* settleSteps(p, seat, size, held, plan, spent = never, rests) {
    // Either trousers or the briefs and exposed thighs support the hands.
    const surfaces = (!figurePart(root, 'Trousers') ? ['Briefs', 'Legs'] : figurePart(root, 'Legs') ? ['Trousers', 'Legs'] : ['Trousers']).map(name => figurePart(root, name))
    const shins = new Set(all.flatMap((b, i) => /LowerLeg|Foot|Toes/.test(b.name) ? [i] : []))
    const lap = surfaces.map(({ geometry }) => {
      const { skinIndex, skinWeight } = geometry.attributes
      return Array.from({ length: skinIndex.count }, (_, i) => i).filter(i => !shins.has(skinIndex.array[4*i]) || skinWeight.array[4*i] < 100)
    })
    const points = () => surfaces.flatMap((mesh, n) => {
      const { position } = posed(mesh)
      return lap[n].map(i => [...position.subarray(3*i, 3*i + 3)])
    })
    // Legs that cross or slope down to a ring rest on the front of the seat, not on what hangs beyond it.
    const lowest = over => Math.min(...points().filter(q => !over || Math.hypot(q[0], q[2] - SEAT.z) < SEAT.radius).map(q => q[1]))
    const coat = figurePart(root, 'Coattails'), skirt = coat ?? figurePart(root, 'ApronSkirt') ?? figurePart(root, 'Skirt'), hands = ['left', 'right'].filter(side => !held.includes(side)), { crossing, board, ring } = plan ?? {}
    const arms = {}, shoes = ring && Object.fromEntries(['left', 'right'].map(side => [side, limb(worn(), RegExp('^' + side + '(Foot|Toes)'))]))
    let top, cloth, solids, panelHeight
    const known = new Map()
    function* rested() {
      if (skirt) {
        // It lies on the lap and under the hands, once the legs have found the seat.
        if (spent()) yield
        const hanger = skirtHanger(root, skeleton)
        if (spent()) yield
        hanger.hang()
      }
      if (!hands.length) return
      if (spent()) yield
      const over = skirt && spread(skirt)
      if (spent()) yield
      cloth = skirt ? [over, posed(figurePart(root, 'Trousers') ?? figurePart(root, 'Legs'))] : surfaces.map(posed)
      if (spent()) yield
      top = [...points(), ...skirt ? each(over.position) : []]
      // Between crossed legs the nearest point alone does not tell on which side of the cloth a finger is.
      if (coat && !plan) {
        const { position } = posed(coat)
        panelHeight = reach(coat.geometry.index.array, each(position).map(p => new Vector3(...p)), ['x', 'z', 'y'])
      }
      if (plan) solids = yield* distances((skirt ? [skirt, figurePart(root, 'Legs') ?? figurePart(root, 'Trousers')] : surfaces).map(mesh => corners({ ...posed(mesh), index: mesh.geometry.index.array })), spent)
    }
    // From the cloth, or straight down to a level. every measures all points anew.
    function* gaps(side, level, every) {
      feel[side] ??= hand(side)
      const found = new Map()
      for (const [name, points] of feel[side]()) {
        let least = Infinity
        if (level !== undefined) least = Math.min(...points.map(p => p[1])) - level
        else if (solids) {
          // A distance changes no more than its point moves. So a point that was too far off to be the nearest, and has
          // not moved enough since, needs no new measure. Those that may be nearest go first.
          const key = side + name, last = known.get(key), fresh = every || last?.solids !== solids.length
          const low = points.map((p, i) => fresh ? -Infinity : last.low[i] - 1.02*Math.hypot(p[0] - last.at[i][0], p[1] - last.at[i][1], p[2] - last.at[i][2]))
          for (const i of [...low.keys()].sort((a, b) => low[a] - low[b])) {
            if (low[i] >= least) break
            if (spent()) yield
            low[i] = .05
            for (const far of solids) low[i] = Math.min(low[i], far(new Vector3(...points[i]), .05).far)
            least = Math.min(least, low[i])
          }
          known.set(key, { solids: solids.length, low, at: [...points] })
        }
        else for (const p of points) {
          if (spent()) yield
          const [x, y, z] = p
          let best = Infinity, at = 0, nearest
          for (const surface of cloth) {
            const { position } = surface
            for (let i = 0; i < position.length; i += 3) {
              const dx = position[i] - x, dy = position[i + 1] - y, dz = position[i + 2] - z, d = dx*dx + dy*dy + dz*dz
              if (d < best) { best = d; at = i; nearest = surface }
            }
          }
          least = Math.min(least, [0, 1, 2].reduce((sum, k) => sum + (p[k] - nearest.position[at + k])*nearest.normal[at + k], 0))
        }
        if (panelHeight && level === undefined) for (const [x, y, z] of points) least = Math.min(least, y - Math.max(panelHeight(x, z), panelHeight(x + Math.sign(x)*.004*size, z)) - .008*size)
        found.set(name, least)
      }
      return found
    }
    yield* sitSteps(p, seat, size, { knees: skirt ? together() : undefined, hands, rested, lap: rests, under: lowest, gaps,
      over: (x, z) => Math.max(...top.filter(q => Math.hypot(q[0] - x, q[2] - z) < .035*size).map(q => q[1])),
      plan: plan && { ...plan, front: SEAT.z + SEAT.radius, ...crossed(p, crossing ?? ['left'], surfaces, seat, !!ring, spent),
        // The next hand may come to lie on this one.
        * laid(side) {
          for (const part of limb(worn(), RegExp('^' + side + '(Hand|Thumb|Index|Middle|Ring|Little)'))()) if (part.index.length) { top.push(...each(part.position)); solids.push(yield* signedDistance(corners(part), spent)) }
        },
        ring: ring && { ...ring, lift: side => onRing(ring, shoes[side]()) },
        board: board && { ...board, arm: side => clearance(board, (arms[side] ??= limb(worn(), RegExp('^' + side + '(Upper|Lower)Arm')))()), free: side => clearance(board, limb(worn(), RegExp('^' + side + '.*(Arm|Hand|Thumb|Index|Middle|Ring|Little)'))()) } } }, spent)
    // What a hand holds stands clear of a raised knee, and of the board.
    const clear = level => { if (held.length) p.above = level + Math.max(.06*size, plan.below) + .03*size }
    if (crossing?.[1] === 'knee') clear(Math.max(...points().map(q => q[1])))
    if (!board) return
    if (spent()) yield
    // Nothing else may be where the board is.
    const cuts = on => clearance(board, limb(worn(), on)()) < -.0005
    if (cuts(/Leg|Foot|Toes/) || skirt && clearance(board, [{ position: spread(skirt).position, index: [] }]) < -.0005) throw RangeError(`A surface at ${board.top} m cuts the legs under it. Raise it${crossing?.[1] === 'knee' ? ', cross the ankles instead' : ''} or lower the seat`)
    if (spent()) yield
    if (cuts(/^(hips|spine|chest|upperChest)$/i)) throw RangeError(`The body reaches past the edge of the surface, ${board.edge} m ahead. Move the edge further away`)
    for (const side of ['left', 'right']) if (!plan.rest.includes(side) && !held.includes(side) && cuts(RegExp('^' + side + '.*(Arm|Hand|Thumb|Index|Middle|Ring|Little)'))) throw RangeError(`The ${side} hand on the thigh has no room under a surface at ${board.top} m. Raise it, lower the seat or rest both hands`)
    clear(board.top)
  }
  return { posed, hand, settle, settleSteps }
}
