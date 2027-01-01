import { AnimationClip, Bone, BufferAttribute, BufferGeometry, DoubleSide, Group, Matrix4, Mesh, MeshStandardMaterial, NumberKeyframeTrack, QuaternionKeyframeTrack, Skeleton, SkinnedMesh, SphereGeometry, Vector3, VectorKeyframeTrack } from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { ball, cone, place, skinSteps, solid } from './implicit.js'
import { drain, never } from './steps.js'
import { random } from './fur.js'
import { ages, bodyOf, conditions } from './hedgehog-body.js'
import { colours, furOf, mantleOf, painter, spineColours, spinesOf, whiskersOf } from './hedgehog-coat.js'

const { sin, cos, PI, max, min, abs } = Math, tau = 2*PI
const durations = { walk: .76, run: .38, sniff: 1.6, listen: 2, eat: 2.4, freeze: 1, curl: 1.25, ball: 1, uncurl: 1.45, rest: 3, squirm: 2.4 }
const walking = Object.keys(durations).filter(name => name !== 'squirm'), lying = ['rest', 'squirm']
const smooth = x => { const t = min(1, max(0, x)); return t*t*(3 - 2*t) }, mix = (a, b, t) => a + (b - a)*t
const levels = { full: { spines: 3900, thick: .072, fur: 5000, hair: .03, whiskers: 9 }, light: { spines: 1500, thick: .19, fur: 700, hair: .12, whiskers: 0 } }

/** A European hedgehog, from newborn to adult. Feet on Y=0, nose toward +Z, in metres. */
export function hedgehog(options) { return drain(hedgehogSteps(options)) }

/** The same hedgehog in steps, for a host that spreads the work over several frames: see steps.js. */
export function* hedgehogSteps({ age = 'adult', condition = 'normal', detail = 'full', pose = 'walk' } = {}, spent = never) {
  for (const [name, value, known] of [['age', age, ages], ['condition', condition, conditions], ['detail', detail, levels], ['pose', pose, durations]]) if (!Object.hasOwn(known, value) || name === 'pose' && value === 'squirm') throw RangeError(`Unknown hedgehog ${name}: ${value}`)
  const light = detail === 'light', level = levels[detail], b = bodyOf(age, condition, light), { head, limbs, mid } = b, unit = .01*b.size, next = random(347)
  const actions = b.walks ? walking : lying, start = b.walks ? pose : 'rest'
  const root = new Group()
  root.name = 'European hedgehog'

  // Bones, with their pivots in centimetres.
  const bones = [], pivots = [], at = {}
  const joint = (name, parent, p) => {
    const bone = new Bone(), up = at[parent]
    bone.name = name
    bone.position.set(...p.map((v, i) => (v - (up === undefined ? 0 : pivots[up][i]))*unit));
    (bones[up] ?? root).add(bone)
    pivots.push(p)
    at[name] = bones.push(bone) - 1
  }
  joint('Body', null, [0, mid, -1])
  joint('Mantle', 'Body', [0, mid, -1])
  joint('Head', 'Body', head.o)
  joint('Jaw', 'Head', head.hinge)
  joint('Mouth', 'Head', head.mouth)
  const legs = []
  for (const sign of [-1, 1]) for (const name of ['Fore', 'Hind']) {
    const side = sign > 0 ? 'Left' : 'Right', l = limbs[name], mirror = ([x, y, z]) => [sign*x, y, z], foot = side + (l.front ? 'Paw' : 'Heel')
    joint(side + name, 'Body', mirror(l.top))
    joint(foot, side + name, mirror(l.ankle))
    legs.push({ leg: at[side + name], foot: at[foot], front: l.front, sign })
  }

  const skin = yield* skinSteps(b.parts, { centre: [0, 5, 1], size: 32, levels: 9 }, spent), { position, normal, index, lists } = skin, count = lists.length, wide = bones.length
  const mantle = yield* mantleOf(b, spent), where = []
  for (let i = 0; i < count; i++) { if (spent()) yield; where.push(mantle(position[3*i], position[3*i + 1], position[3*i + 2])) }
  where.of = mantle
  // Bones and regions from the parts that a vertex lies on, evened out along the skin.
  const names = { Fore: ['RightFore', 'LeftFore'], ForeFoot: ['RightPaw', 'LeftPaw'], Hind: ['RightHind', 'LeftHind'], HindFoot: ['RightHeel', 'LeftHeel'] }, regions = []
  let rows = new Float32Array(count*wide)
  for (let i = 0; i < count; i++) {
    if (spent()) yield
    const [x, y, z] = position.subarray(3*i, 3*i + 3), near = lists[i].map(p => [b.parts[p], b.parts[p].d(abs(x), y, z)]), least = min(...near.filter(([p]) => !p.cut).map(([, d]) => d))
    regions.push((near.find(([p, d]) => p.cut && abs(d) < .03) ?? near.filter(([p]) => !p.cut).reduce((a, c) => c[1] < a[1] ? c : a))[0].region)
    for (const [{ bone, cut }, d] of near) if (!cut) {
      const name = bone === 'Body' && where[i].t < 1 ? 'Mantle' : names[bone]?.[x < 0 ? 0 : 1] ?? bone
      rows[i*wide + at[name]] += Math.exp((least - d)/(bone === 'Jaw' ? .12 : .35))
    }
  }
  // The mantle slides over the crown, so the spines there follow only part of each nod.
  where.forEach(({ t }, i) => { if (t < 1) { const row = i*wide, slack = .6*smooth((1 - t)*6)*rows[row + at.Head]; rows[row + at.Head] -= slack; rows[row + at.Mantle] += slack } })
  const even = () => { for (let i = 0; i < rows.length; i += wide) { let t = 0; for (let j = 0; j < wide; j++) t += rows[i + j]; for (let j = 0; j < wide; j++) rows[i + j] /= t } }
  even()
  for (let pass = 0; pass < (light ? 2 : 5); pass++) {
    if (spent()) yield
    const now = rows.map(v => 2*v)
    for (let i = 0; i < index.length; i++) { const a = index[i]*wide, c = index[i % 3 < 2 ? i + 1 : i - 2]*wide; for (let j = 0; j < wide; j++) now[a + j] += rows[c + j] }
    rows = now
    even()
  }
  const joints = new Uint8Array(4*count), weights = new Uint8Array(4*count)
  for (let i = 0; i < count; i++) {
    if (spent()) yield
    const best = [...rows.subarray(i*wide, (i + 1)*wide)].map((w, j) => [w, j]).sort((p, q) => q[0] - p[0]).slice(0, 4), total = best.reduce((t, [w]) => t + w, 0)
    let left = 255
    best.forEach(([w, j], k) => { const v = Math.round(w/total*255); weights[4*i + k] = v; left -= v; joints[4*i + k] = v ? j : 0 })
    weights[4*i] += left
  }

  // The ball that the mantle closes into. Its seam looks forward and down.
  const R = 5.75*b.fat**.8, tilt = -.62, centre = [0, mid, -1]
  const ballAt = ({ t, phi }) => {
    // Evenly spread, so that the back stays as dense as it was.
    const a = Math.acos(max(-.9995, 1 - 2*min(1, t)**1.75)), x = sin(a)*sin(phi), y = cos(a), z = sin(a)*cos(phi)
    return [x*R*1.05, mid + (y*cos(tilt) - z*sin(tilt))*R*.93, -1 + (y*sin(tilt) + z*cos(tilt))*R*1.06]
  }
  ballAt.centre = centre

  // The mesh: skin, spines, fur and whiskers. Each vertex tells where it lies now and on the ball.
  const P = [], N = [], C = [], J = [], K = [], I = [], onBall = [], ballN = [], paint = painter(b)
  const unitOf = v => { const l = Math.hypot(...v) || 1; return v.map(x => x/l) }
  const vertex = (p, n, c, from, q = null, m = n) => {
    P.push(...p); N.push(...unitOf(n)); C.push(...c); onBall.push(q); ballN.push(m)
    for (let k = 0; k < 4; k++) { J.push(joints[4*from + k]); K.push(weights[4*from + k]) }
    return onBall.length - 1
  }
  const light3 = v => v.map(x => min(1, x))
  for (let i = 0; i < count; i++) {
    if (spent()) yield
    const p = [...position.subarray(3*i, 3*i + 3)], n = [...normal.subarray(3*i, 3*i + 3)], w = where[i], q = w.t < 1 && regions[i] !== 'ear' ? ballAt(w) : null
    const m = q && new Vector3(...q).sub(new Vector3(...centre)).normalize().toArray()
    vertex(p, n, light3(paint(...p, regions[i], w.t)), i, q, m ?? n)
  }
  for (const i of index) I.push(i)
  const plus = (p, ...more) => p.map((v, i) => more.reduce((t, [d, k]) => t + d[i]*k, v))
  const cross = (a, c) => { const v = [a[1]*c[2] - a[2]*c[1], a[2]*c[0] - a[0]*c[2], a[0]*c[1] - a[1]*c[0]], l = Math.hypot(...v) || 1; return v.map(x => x/l) }
  for (const s of yield* spinesOf(b, skin, regions, where, next, Math.round(level.spines*b.spines), ballAt, light ? .38 : .75, spent)) {
    if (spent()) yield
    const states = Object.fromEntries(Object.entries(s.states).map(([name, { at, n, d }]) => { const side = cross(d, n), up = cross(side, d); return [name, { at, d, side, up }] }))
    const tint = spineColours(s, 1 - b.old, light), r = level.thick*(s.white && !b.old && !light ? 1.5 : 1), from = index[s.face]
    const make = (u, k, width, colour) => {
      const [p, q] = ['lying', 'ball'].map(name => { const { at, d, side, up } = states[name]; return [plus(at, [d, u*s.length], [side, k*width], [up, k ? 0 : width]), plus([0, 0, 0], [side, k*.75], [up, k ? .66 : 1])] })
      return vertex(p[0], p[1], light3(colour), from, q[0], q[1])
    }
    const a = make(-.06, 0, 0, tint[0])
    if (light) {
      const [l, m, n] = [-1, 0, 1].map(k => make(.5, k, r, tint[1])), tip = make(1, 0, 0, tint[2])
      I.push(a, m, l, a, n, m, l, m, tip, m, n, tip)
      continue
    }
    const [l, m, n] = [-1, 0, 1].map(k => make(.42, k, r, tint[1])), [x, y, z] = [-1, 0, 1].map(k => make(s.band, k, r*.82, tint[2])), tip = make(1, 0, 0, tint[3])
    I.push(a, m, l, a, n, m, l, m, y, l, y, x, m, n, z, m, z, y, x, y, tip, y, z, tip)
  }
  const strand = (from, p, d, n, length, width, low, high) => {
    const side = cross(d, n), a = vertex(plus(p, [side, -width]), n, light3(low), from), c = vertex(plus(p, [side, width]), n, light3(low), from), e = vertex(plus(p, [d, length], [n, -length*length*.06]), n, light3(high), from)
    I.push(a, c, e)
  }
  for (const h of yield* furOf(b, skin, regions, where, paint, next, Math.round(level.fur), spent)) {
    if (spent()) yield
    strand(index[h.face], h.at, h.d, h.n, h.length, level.hair*(h.length > .6 ? 1.25 : .8), h.colour.map(v => v*h.tone*.72), h.colour.map(v => v*h.tone*1.3))
  }
  const nearest = p => { let best = 0, least = Infinity; for (let i = 0; i < count; i++) { const d = (position[3*i] - p[0])**2 + (position[3*i + 1] - p[1])**2 + (position[3*i + 2] - p[2])**2; if (d < least) { least = d; best = i } } return best }
  if (b.fur) for (const w of whiskersOf(b, next, level.whiskers)) { const i = nearest(w.at); strand(i, [...position.subarray(3*i, 3*i + 3)], w.d, [0, 1, 0], w.length, .01, colours.dark, colours.dark) }
  // Eyes and nose shine. In light they lie in the same mesh.
  const shiny = []
  if (b.open) for (const sign of [1, -1]) {
    const g = new SphereGeometry(head.R*.97, light ? 8 : 20, light ? 6 : 14)
    g.translate(sign*head.eye[0], head.eye[1], head.eye[2])
    shiny.push(g)
  }
  if (!light) shiny.push(yield* noseOf(head, spent))
  const wet = shiny.length > 0 && mergeGeometries(shiny.map(g => { g.deleteAttribute('uv'); return g }))
  shiny.forEach(g => g.dispose())
  if (light && wet) {
    const from = nearest(head.world([0, 1, 1])), { position: p, normal: n } = wet.attributes, first = onBall.length
    for (let i = 0; i < p.count; i++) vertex([p.getX(i), p.getY(i), p.getZ(i)], [n.getX(i), n.getY(i), n.getZ(i)], n.getY(i) > .6 && n.getZ(i) > .2 ? [.55, .55, .55] : [.006, .004, .004], from)
    for (const i of wet.index.array) I.push(first + i)
  }
  if (spent()) yield
  const total = onBall.length, geometry = new BufferGeometry(), metres = list => Float32Array.from(list, v => v*unit)
  geometry.setAttribute('position', new BufferAttribute(metres(P), 3))
  geometry.setAttribute('normal', new BufferAttribute(Float32Array.from(N), 3))
  geometry.setAttribute('color', new BufferAttribute(Uint16Array.from(C, v => Math.round(65535*max(0, v))), 3, true))
  geometry.setAttribute('skinIndex', new BufferAttribute(Uint8Array.from(J), 4))
  geometry.setAttribute('skinWeight', new BufferAttribute(Uint8Array.from(K), 4, true))
  geometry.setIndex(new BufferAttribute(total > 65535 ? Uint32Array.from(I) : Uint16Array.from(I), 1))
  geometry.morphTargetsRelative = true
  geometry.morphAttributes.position = [new BufferAttribute(new Float32Array(3*total), 3)]
  geometry.morphAttributes.normal = [new BufferAttribute(new Float32Array(3*total), 3)]
  geometry.morphAttributes.position[0].name = 'Curl'
  const mesh = new SkinnedMesh(geometry, new MeshStandardMaterial({ name: 'Spines and fur', vertexColors: true, roughness: .78, side: DoubleSide }))
  mesh.name = 'Hedgehog'
  root.add(mesh)
  if (!light) {
    const shine = new Mesh(wet.translate(...head.o.map(v => -v)).scale(unit, unit, unit), new MeshStandardMaterial({ name: 'Wet', color: b.old > .5 ? 0x0d0a0a : b.old ? 0x2a1a18 : 0xc4786e, roughness: .16 }))
    shine.name = 'Nose'
    bones[at.Head].add(shine)
  }
  root.updateMatrixWorld(true)
  mesh.bind(new Skeleton(bones))
  mesh.frustumCulled = false

  // How far the head dips until the mouth is 4 mm above the lawn.
  const lower = 1.1*(b.walks ? 1 : 0), arm = [head.mouth[1] - head.o[1], head.mouth[2] - head.o[2]], dip = (() => { let low = 0, high = 1.5; for (let i = 0; i < 20; i++) { const a = (low + high)/2; if (head.o[1] - lower + arm[0]*cos(a) - arm[1]*sin(a) > .4/b.size) low = a; else high = a } return low })()
  const gaits = { walk: { reach: 1.7, duty: .62, up: .75, bob: .12 }, run: { reach: 2.7, duty: .42, up: 1.1, bob: .4 } }
  const clear = mid - 4.3, low = [], point = new Vector3(), moved = new Vector3(), matrix = new Matrix4()
  function setPose(action, t) {
    const gait = gaits[action], phase = tau*t, rest = action === 'rest', squirm = action === 'squirm', eating = action === 'eat', sniff = action === 'sniff', listen = action === 'listen'
    const curl = action === 'ball' ? 1 : action === 'curl' ? smooth((t - .14)/.76) : action === 'uncurl' ? 1 - smooth((t - .1)/.8) : 0
    const down = eating ? smooth(t*5)*(1 - smooth((t - .33)*4)) : 0, breath = .5 - .5*cos(phase*(rest ? 1 : 2))
    const crouch = lower*(eating ? max(.35, down) : sniff ? .8 : rest ? 1.05 : curl ? 1.2*curl : 0), bob = gait ? gait.bob*(1 - cos(2*phase)) : 0, sink = bob - min(crouch, max(0, clear + .9))
    const body = bones[at.Body]
    body.position.y = (mid + sink)*unit
    bones[at.Mantle].scale.setScalar(1 + .012*breath*(rest || squirm || listen ? 1 : 0))
    mesh.morphTargetInfluences[0] = curl
    const nod = eating ? dip*down - .16*sin(PI*t)*(1 - down) + .05*(1 - down)*sin(4*phase)*smooth((t - .6)*5)*smooth((1 - t)*8) : sniff ? dip*.72 + .05*cos(4*phase) : listen ? -.34 - .07*cos(phase) : rest ? .2 + .02*breath : squirm ? -.12 + .14*sin(2*phase) : gait ? .05*sin(2*phase) : 0
    // The head goes in first, and the mantle closes over it.
    const h = bones[at.Head], tucked = smooth(curl*1.6)
    h.position.set(0, mix(head.o[1] - mid, -.3, tucked)*unit, mix(head.o[2] + 1, 2.1, tucked)*unit)
    h.rotation.set(mix(nod, 2, tucked), (listen ? .4*sin(phase) : sniff ? .16*sin(phase) : squirm ? .3*sin(phase) : gait ? .05*sin(phase) : 0)*(1 - tucked), 0)
    h.scale.setScalar(1 - .42*tucked)
    bones[at.Jaw].rotation.x = eating ? .3*sin(4*phase)**2*smooth(t*12)*smooth((1 - t)*8) : squirm ? .16*max(0, sin(2*phase))**2 : 0
    for (const { leg, foot, front, sign } of legs) {
      const [px, py, pz] = pivots[leg], [, ay, az] = pivots[foot], side = (sign > 0 ? 0 : .5) + (front ? 0 : action === 'run' ? .5 : .25)
      let z = az, y = ay - sink
      if (gait) {
        const s = ((t + side) % 1 + 1) % 1, { duty, reach, up } = gait
        if (s < duty) z += reach*(1 - 2*s/duty)
        else { const a = (s - duty)/(1 - duty); z += reach*(2*smooth(a) - 1); y += up*sin(PI*a)**1.2 }
      }
      if (squirm) { z += .55*sin(phase*2 + side*tau); y += .35*max(0, cos(phase*2 + side*tau)) }
      if (rest) z += front ? .5 : 1
      const oy = ay - py, oz = az - pz, ty = y - py, tz = z - pz, turn = Math.atan2(-tz, -ty) - Math.atan2(-oz, -oy), a = turn
      const c = cos(a), s = sin(a), slideY = ty - (oy*c - oz*s), slideZ = tz - (oy*s + oz*c), tuck = (front ? .9 : -1)*curl
      bones[leg].rotation.x = a*(1 - curl) + tuck
      bones[foot].rotation.x = -a*(1 - curl) + tuck*.3
      bones[leg].position.set(px*(1 - .35*curl)*unit, mix(py + slideY - mid, -1, curl)*unit, mix(pz + slideZ + 1, (pz + 1)*.5, curl)*unit)
    }
  }
  // The world matrix of every bone against its bind pose, in the frame of the root.
  const own = bones.map(() => new Matrix4()), skinned = bones.map(() => new Matrix4()), inverses = mesh.skeleton.boneInverses
  function settle() {
    bones.forEach((bone, i) => { bone.updateMatrix(); own[i].copy(bone.matrix); const up = bones.indexOf(bone.parent); if (up >= 0) own[i].premultiply(own[up]); skinned[i].multiplyMatrices(own[i], inverses[i]) })
  }
  const blended = i => { const e = matrix.elements; e.fill(0); for (let k = 0; k < 4; k++) { const w = K[4*i + k]/255; if (w) { const m = skinned[J[4*i + k]].elements; for (let q = 0; q < 16; q++) e[q] += m[q]*w } } return matrix }
  const { position: now } = geometry.attributes, [curlBy] = geometry.morphAttributes.position, curlN = geometry.morphAttributes.normal[0]
  // Where each vertex must lie before the bones of the ball move it. What is not mantle stays inside.
  setPose('ball', 0)
  settle()
  const heart = new Vector3(...centre).multiplyScalar(unit), lift = bones[at.Body].position.y - mid*unit, inside = .7*R*unit
  for (let i = 0; i < total; i++) {
    if (spent()) yield
    point.fromBufferAttribute(now, i)
    blended(i)
    if (onBall[i]) moved.set(...onBall[i]).multiplyScalar(unit)
    else {
      moved.copy(point).applyMatrix4(matrix).y -= lift
      moved.sub(heart)
      const far = moved.length()
      if (far > inside) moved.multiplyScalar(inside/far)
      moved.add(heart)
    }
    moved.y += lift
    matrix.invert()
    moved.applyMatrix4(matrix).sub(point)
    curlBy.setXYZ(i, moved.x, moved.y, moved.z)
    if (onBall[i]) { moved.set(...ballN[i]).transformDirection(matrix); curlN.setXYZ(i, moved.x - N[3*i], moved.y - N[3*i + 1], moved.z - N[3*i + 2]) }
  }
  const heightOf = i => {
    const c = mesh.morphTargetInfluences[0]
    point.fromBufferAttribute(now, i)
    if (c) { point.x += curlBy.getX(i)*c; point.y += curlBy.getY(i)*c; point.z += curlBy.getZ(i)*c }
    let y = 0
    for (let k = 0; k < 4; k++) { const w = K[4*i + k]; if (w) { const e = skinned[J[4*i + k]].elements; y += w/255*(e[1]*point.x + e[5]*point.y + e[9]*point.z + e[13]) } }
    return y
  }
  // Only the vertices that come lowest in some pose decide how high the body stands.
  const near = Array.from({ length: total }, (_, i) => i).filter(i => P[3*i + 1] < 3.2 - b.drop*.5 || P[3*i + 2] > head.o[2] + 3), everyone = Array.from({ length: total }, (_, i) => i), chosen = new Set()
  for (const action of actions) for (let s = 0; s <= (action === 'uncurl' || action === 'ball' ? 0 : action === 'curl' ? 20 : 8); s++) {
    if (spent()) yield
    setPose(action, s/(action === 'curl' ? 20 : 8))
    settle()
    const list = action === 'curl' ? everyone : near, heights = list.map(heightOf), least = heights.reduce((a, v) => min(a, v), Infinity)
    list.forEach((i, k) => { if (heights[k] < least + .00025*b.size) chosen.add(i) })
  }
  low.push(...chosen)
  // The nose is a mesh of its own on the head. Its outermost points all round stand for it.
  const tips = new Set(), snout = light ? null : bones[at.Head].getObjectByName('Nose').geometry.attributes.position
  if (snout) for (let k = 0; k < 24; k++) { let far = -Infinity, best = 0; for (let i = 0; i < snout.count; i++) { const d = snout.getY(i)*sin(k*tau/24) + snout.getZ(i)*cos(k*tau/24); if (d > far) { far = d; best = i } } tips.add(best) }
  const nosed = [...tips].map(i => new Vector3().fromBufferAttribute(snout, i))
  function frame(action, t) {
    setPose(action, t)
    settle()
    bones[at.Body].position.y -= min(...low.map(heightOf), ...nosed.map(p => moved.copy(p).applyMatrix4(own[at.Head]).y))
  }

  // Bake the same absolute pose function used for direct, seekable playback.
  function* clip(action) {
    const times = [], tracks = [], add = (node, key, Track = VectorKeyframeTrack) => tracks.push({ node, key, Track, values: [] }), rotate = i => add(bones[i], 'quaternion', QuaternionKeyframeTrack)
    add(bones[at.Body], 'position')
    add(bones[at.Mantle], 'scale')
    add(bones[at.Head], 'position')
    add(bones[at.Head], 'scale')
    rotate(at.Head)
    rotate(at.Jaw)
    for (const { leg, foot } of legs) { add(bones[leg], 'position'); rotate(leg); rotate(foot) }
    add(mesh, 'morphTargetInfluences', NumberKeyframeTrack)
    for (let i = 0; i <= 32; i++) {
      if (spent()) yield
      times.push(durations[action]*i/32)
      frame(action, i/32)
      for (const { node, key, values } of tracks) values.push(...(node === mesh ? node[key] : node[key].toArray()))
    }
    return new AnimationClip(action, durations[action], tracks.map(({ node, key, Track, values }) => new Track(node.name + '.' + key, times, values)))
  }
  root.animations = []
  for (const action of [start, ...actions.filter(name => name !== start)]) root.animations.push(yield* clip(action))
  function seek(action, t) {
    if (!actions.includes(action) || !Number.isFinite(t) || t < 0 || t > 1) throw Error('Unknown hedgehog frame')
    frame(action, t)
    root.updateMatrixWorld(true)
  }
  seek(start, 0)
  // How fast the ground passes, in metres per second, when the feet do not slide.
  const speed = b.walks ? Object.fromEntries(Object.entries(gaits).map(([name, { reach, duty }]) => [name, 2*reach*unit/(duty*durations[name])])) : { walk: 0, run: 0 }
  return { root, mesh, seek, mouth: bones[at.Mouth], speed, clips: root.animations }
}

/** The bare, wet tip of the nose with its two nostrils and the groove between them. */
function* noseOf({ nose, H, o, pitch }, spent) {
  const [, y, z] = nose.at, parts = [
    { d: ball([0, y, z], [.47*H, .4*H, .4*H]), k: .05, cell: .12*H },
    { d: ball([.24*H, y - .02*H, z + .1*H], [.25*H, .27*H, .3*H]), k: .12*H, cell: .12*H },
    { d: cone([.22*H, y - .02*H, z + .5*H], [.46*H, y - .1*H, z + .22*H], .085*H, .06*H), k: .05*H, cell: .05*H, cut: true },
    { d: cone([0, y + .1*H, z + .5*H], [0, y - .45*H, z + .42*H], .05*H, .05*H), k: .06*H, cell: .06*H, cut: true }
  ].map(p => ({ ...p, d: place(o, pitch, p.d) }))
  const { position, normal, index } = yield* skinSteps(parts, { centre: [0, o[1] + y, o[2] + z], size: 2*H, levels: 6 }, spent), g = new BufferGeometry()
  g.setAttribute('position', new BufferAttribute(Float32Array.from(position), 3))
  g.setAttribute('normal', new BufferAttribute(normal, 3))
  g.setAttribute('uv', new BufferAttribute(new Float32Array(position.length/3*2), 2))
  g.setIndex(index)
  return g
}
