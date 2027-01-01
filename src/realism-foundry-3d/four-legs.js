import { AnimationClip, Box3, BufferAttribute, BufferGeometry, Color, DataTexture, Float32BufferAttribute, Group, Matrix4, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, QuaternionKeyframeTrack, Ray, SkinnedMesh, Sphere, Triangle, Uint16BufferAttribute, Uint8BufferAttribute, Vector3, VectorKeyframeTrack } from 'three'
import { coarse, details, hideSteps, edgesOf, spread } from './four-legs-skin.js'
import { bump, clamp, ease, hairMaps, noise, painter, random, skinMaps } from './fur.js'
import { solid } from './implicit.js'
import { lithe, paces, resting, rigOf } from './four-legs-rig.js'
import { material } from './materials.js'
import { never } from './steps.js'

const mix = (a, b, t) => a + (b - a)*t

/** Where a point lies in the animal's own proportions, for the pattern and the hair. */
function surveyor(b, frame) {
  const { S, W, N, D } = frame.size, T = b.build, { o, pitch } = frame, c = Math.cos(pitch), s = Math.sin(pitch), rows = b.trunk, first = rows[0][0], last = rows.at(-1)[0], { fore, hind } = b, C = T/.72 // a cat of ordinary size measures its stripes in centimetres
  const at = (z, k) => { let i = 0; while (i < rows.length - 2 && z > rows[i + 1][0]) i++; return mix(rows[i][k], rows[i + 1][k], clamp((z - rows[i][0])/(rows[i + 1][0] - rows[i][0]))) }
  const jawC = Math.cos(frame.open), jawS = Math.sin(frame.open), stop = frame.zz(9.6), tip = frame.zz(18.6), near = b.head.size ? .74*frame.R : 1
  return (x, y, z, region) => {
    const v = y - o[1], w = z - o[2]
    let hy = c*v - s*w, hz = s*v + c*w
    if (region === 'jaw') { const a = hy - frame.jawLocal[1], d = hz - frame.jawLocal[2]; hy = frame.jawLocal[1] + jawC*a - jawS*d; hz = frame.jawLocal[2] + jawS*a + jawC*d }
    const n = noise(x/2.4/T, y/2.4/T, z/2.4/T)*.7 + noise(x/T + 9, y/T, z/T)*.4, p = { x: x/(7*T), n, fine: noise(x*2.6/T, y*2.6/T + 5, z*2.6/T), at: [x/C, y/C, z/C], face: b.head.size ?? S, long: b.hair ?? 1, inside: 0, trunk: 0, neck: 0, head: 0, ear: 0, arm: 0, thigh: 0, leg: 0, tail: 0, tailAt: 0, inner: 0, throat: 0, socket: 0, brow: 0 }
    const isFore = z > (first + last)/2, limb = isFore ? fore : hind
    p.height = (y - at(z, 2))/(at(z, 1) - at(z, 2))
    p.along = (z - first)/(last - first)
    p.front = clamp((z - first)/(last - first), 0, 1.2) - .55*ease(p.height, .45, 1)
    p.knee = (y - limb.paw[1])/((isFore ? fore.elbow[1] : hind.stifle[1]) - limb.paw[1])
    p.up = (hy + 3.2*D)/(5.2*D)
    p.snout = (hz - stop)/(tip - stop)
    p.stripe = bump(x, (.75 + .5*ease(p.snout, -.2, .4))*W)
    const ex = Math.abs(x) - frame.eye[0], ey = hy - frame.eye[1], ez = hz - frame.eye[2]
    p.brow = bump(Math.hypot(ex + .55*W, ey - 1.45*S, ez*.7), .85*S)
    p.socket = bump(Math.hypot(ex, ey, ez - .8*near), 1.7*near)
    p.hy = hy; p.hz = hz
    if (region === 'trunk') p.trunk = 1
    else if (region === 'neck') { p.neck = 1; p.trunk = ease(-hy - hz*.4, 1*T, 9*T); p.throat = ease(-hy, 2.5*D, 4*D)*ease(hz, 1.5, 5) }
    else if (region === 'fore') { p.leg = 1 - ease(y, fore.elbow[1] - 1*T, fore.elbow[1] + 3*T); p.trunk = 1 - p.leg; p.arm = p.trunk }
    else if (region === 'hind') { p.leg = 1 - ease(y, hind.stifle[1] - 3*T, hind.stifle[1] + 2*T); p.thigh = 1 - p.leg; p.trunk = p.thigh*ease(p.height, .5, .9); p.inner = (1 - ease(p.height, .25, .6))*p.thigh*ease(-Math.abs(x), -hind.hip[0], -hind.hip[0]*.4) }
    else if (region === 'paw' || region === 'toe' || region === 'pad') p.leg = 1
    else if (region === 'tail') { p.tail = 1; p.tailAt = (b.tail.base[1] - z)/(b.tail.length*.94); p.up = (y - (b.tail.base[0] + (b.tail.base[1] - z)*.36))/b.tail.r[0] }
    else if (region === 'ear') p.ear = 1
    else p.head = 1
    if (p.leg) p.inside = ease(mix(limb.paw[0], (isFore ? fore.elbow : hind.stifle)[0], clamp(p.knee)) - Math.abs(x), -.2*T, .8*T)
    return p
  }
}

/** The height of a mesh's lowest vertex in the world, as its bones hold it now. */
function lowestOf(mesh) {
  const { position, skinIndex, skinWeight } = mesh.geometry.attributes, p = position.array, whole = mesh.matrixWorld.clone(), rows = []
  if (mesh.isSkinnedMesh) for (const [i, bone] of mesh.skeleton.bones.entries()) {
    const e = whole.copy(mesh.matrixWorld).multiply(mesh.bindMatrixInverse).multiply(bone.matrixWorld).multiply(mesh.skeleton.boneInverses[i]).multiply(mesh.bindMatrix).elements
    rows.push([e[1], e[5], e[9], e[13]])
  }
  let low = Infinity
  const [a, b, c, d] = [1, 5, 9, 13].map(k => whole.elements[k])
  for (let i = 0; i < position.count; i++) {
    const x = p[3*i], y = p[3*i + 1], z = p[3*i + 2]
    let h = mesh.isSkinnedMesh ? 0 : a*x + b*y + c*z + d
    if (mesh.isSkinnedMesh) for (let k = 0; k < 4; k++) {
      const w = skinWeight.array[4*i + k]/255
      if (w) { const r = rows[skinIndex.array[4*i + k]]; h += w*(r[0]*x + r[1]*y + r[2]*z + r[3]) }
    }
    if (h < low) low = h
  }
  return low
}

/** Leave the textured coat intact. All the other surfaces share one draw, including
 * rigid parts such as teeth which follow a single joint. Each part samples one
 * texel in the standard glTF roughness (G), metalness (B) and specular (A) maps. */
function* mergeParts(root, coat, name, spent, all = false) {
  const parts = [], { bones, boneInverses } = coat.skeleton
  root.traverse(m => { if (m.isMesh && (all || m !== coat)) parts.push(m) })
  const count = parts.reduce((n, m) => n + m.geometry.attributes.position.count, 0)
  const position = new Float32Array(3*count), normal = new Float32Array(3*count), color = new Float32Array(3*count)
  const uv = new Float32Array(2*count), indices = new Uint16Array(4*count), weights = new Uint8Array(4*count)
  const pixels = new Uint8Array(4*parts.length), faces = [], v = new Vector3()
  let offset = 0
  for (const [k, part] of parts.entries()) {
    const { geometry, material } = part, { attributes: a, index } = geometry
    const n = a.position.count
    pixels.set([255, ...[material.roughness, material.metalness, material.specularIntensity ?? 1].map(x => Math.round(x*255))], 4*k)
    normal.set(a.normal.array, 3*offset)
    if (part.isSkinnedMesh) {
      position.set(a.position.array, 3*offset)
      indices.set(a.skinIndex.array, 4*offset)
      weights.set(a.skinWeight.array, 4*offset)
    } else {
      // ride() stores points relative to the joint. Rest rotations are all identity.
      const joint = bones.indexOf(part.parent), origin = new Vector3().setFromMatrixPosition(boneInverses[joint]).negate()
      for (let i = 0; i < n; i++) {
        v.fromBufferAttribute(a.position, i).add(origin).toArray(position, 3*(offset + i))
        indices[4*(offset + i)] = joint
        weights[4*(offset + i)] = 255
      }
    }
    for (let i = 0; i < n; i++) {
      if (!(i % 512) && spent()) yield
      const j = offset + i
      if (a.color) v.fromBufferAttribute(a.color, i)
      else v.setScalar(1)
      color[3*j] = v.x*material.color.r
      color[3*j + 1] = v.y*material.color.g
      color[3*j + 2] = v.z*material.color.b
      uv[2*j] = (k + .5)/parts.length
      uv[2*j + 1] = .5
    }
    for (let i = 0; i < (index?.count ?? n); i++) faces.push(offset + (index ? index.array[i] : i))
    offset += n
    part.removeFromParent()
    geometry.dispose()
    material.dispose()
  }
  const g = new BufferGeometry()
  g.setIndex(faces)
  for (const [name, array, size] of [['position', position, 3], ['normal', normal, 3], ['color', color, 3], ['uv', uv, 2],
    ['skinIndex', indices, 4], ['skinWeight', weights, 4]]) g.setAttribute(name, new BufferAttribute(array, size, array === weights))
  let material
  if (all) {
    // From afar one plain surface will do.
    g.deleteAttribute('uv')
    material = new MeshStandardMaterial({ name, vertexColors: true, roughness: .7 })
  } else {
    const map = new DataTexture(pixels, parts.length, 1)
    map.needsUpdate = true
    material = new MeshPhysicalMaterial({ name, vertexColors: true, metalness: 1, roughnessMap: map, metalnessMap: map, specularIntensityMap: map })
  }
  const mesh = new SkinnedMesh(g, material)
  mesh.name = all ? 'Coat' : 'Parts'
  mesh.bind(coat.skeleton, coat.bindMatrix)
  mesh.boundingBox = coat.boundingBox.clone()
  mesh.boundingSphere = coat.boundingSphere.clone()
  root.add(mesh)
}

/** A weighted vertex lies inside the union's bounding box if every joint that
 * influences it includes the vertex. Scan once, then transform just the boxes. */
function boundsOf(root, skeleton, meshes) {
  const { bones, boneInverses } = skeleton
  const local = bones.map(() => new Box3()), v = new Vector3()
  for (const mesh of meshes) {
    const { position, skinIndex, skinWeight } = mesh.geometry.attributes
    if (!mesh.isSkinnedMesh) {
      const box = local[bones.indexOf(mesh.parent)]
      for (let i = 0; i < position.count; i++) box.expandByPoint(v.fromBufferAttribute(position, i))
    } else {
      for (let i = 0; i < position.count; i++) for (let j = 4*i; j < 4*i + 4; j++) if (skinWeight.array[j]) {
        const k = skinIndex.array[j]
        local[k].expandByPoint(v.fromBufferAttribute(position, i).applyMatrix4(boneInverses[k]))
      }
    }
  }
  const box = new Box3()
  return out => {
    root.updateWorldMatrix(true, true)
    out.makeEmpty()
    for (let i = 0; i < bones.length; i++) out.union(box.copy(local[i]).applyMatrix4(bones[i].matrixWorld))
    return out
  }
}

const bare = { nose: 1, pad: 1, gum: 1 }
export const collarColours = { none: null, leather: 0x4a2d1c, black: 0x1d1c1e, red: 0xa32a24, blue: 0x24518a, teal: 0x17665f, yellow: 0xd0982c, purple: 0x71336a }

const known = (name, value, table) => { if (typeof value !== 'string' || !Object.hasOwn(table, value)) throw RangeError(`Unknown ${name}: ${value}`) }
const within = (name, value, low, high) => { if (!Number.isFinite(value) || value < low || value > high) throw RangeError(`Expected ${name} from ${low} to ${high}`) }
// The skin of the last animal, since most changes leave it as it is.
let last
function* skinFor(kind, b, which, detail, spent) {
  if (last?.kind !== kind || last.which !== which || last.detail !== detail) last = { kind, which, ...yield* hideSteps(kind, b, detail, spent) }
  return last
}

/** One animal of `kind`, facing +Z with the paws on Y=0. Returns { root, joints, setPose, withers, box }.
 * `kind` holds what sets it apart: name, breeds, partsOf, coats, masks, poses and its own `choices`, each a table or [low, high].
 * It yields wherever `spent()` is true. `made` is what the kind's own skin steps made, a good half of the work, perhaps in a worker. */
export function* animalSteps(kind, options = {}, spent = never, made) {
  const o = { coat: 'usual', size: 1, pose: 'standing', collar: 'none', mouth: 0, detail: 'full', meshes: 'parts', ...kind.defaults }
  for (const [key, value] of Object.entries(options)) {
    if (!Object.hasOwn(o, key)) throw RangeError('Unknown option: ' + key)
    if (value !== undefined) o[key] = value
  }
  const { breeds, coats, poses } = kind, grounded = Object.fromEntries(Object.entries(poses).filter(([, way]) => !way.held && !way.climb)), { breed, coat, size, pose, collar, mouth, detail } = o
  known('breed', breed, breeds); known('coat', coat, { usual: 1, ...coats }); known('pose', pose, poses); known('collar', collar, collarColours); known('detail', detail, details)
  known('meshes', o.meshes, { parts: 1, merged: 1 })
  for (const [name, table] of Object.entries(kind.choices ?? {})) known(name, o[name], table)
  within('size', size, .7, 1.3); within('mouth', mouth, 0, 1)

  const b = kind.bodyOf(o), which = kind.skinOf(o), look = coat === 'usual' ? b.coat : coat, colours = kind.coloursOf?.(coats[look], o) ?? coats[look], far = detail === 'distant', light = detail !== 'full'
  if (made && (made.detail !== detail || kind.skinOf({ ...o, ...made }) !== which)) throw RangeError(`Expected the skin of a ${which} in ${detail} detail`)
  const { position, normal, index, lists, from: starts, joints, weights } = made ?? (yield* skinFor(kind, b, which, detail, spent)), { parts, frame } = kind.partsOf(b, coarse(detail)), scale = .01*size, count = starts.length - 1
  const rig = rigOf(b, frame, scale), T = b.build
  const survey = surveyor(b, frame), paint = painter(colours, kind.masks), rgb = new Float32Array(count*3), owner = new Array(count), places = new Array(count), dim = new Float32Array(count), bareAt = new Float32Array(count)
  const rim = new Color(colours.rim).toArray(), leather = new Color(colours.nose).toArray(), gum = new Color(0x7d4341).toArray(), pinna = new Color(colours.pinna ?? 0xb98472).toArray()
  const gumPart = parts.find(p => p.region === 'gum'), nosePart = parts.find(p => p.region === 'nose'), muzzlePart = parts.find(p => p.region === 'muzzle'), holePart = parts.find(p => p.hole), jawPart = nosePart?.shield && parts.find(p => p.region === 'jaw'), black = [.006, .004, .004]
  for (let i = 0; i < count; i++) {
    if (spent()) yield
    const x = position[3*i], y = position[3*i + 1], z = position[3*i + 2], ax = Math.abs(x)
    let best = Infinity, part
    for (let q = starts[i]; q < starts[i + 1]; q++) { const d = Math.abs(parts[lists[q]].d(ax, y, z)); if (d < best) { best = d; part = parts[lists[q]] } }
    const region = owner[i] = part.region, p = places[i] = survey(x, y, z, region)
    let c = paint(p)
    const over = (to, k) => { if (k > 0) c = c.map((v, n) => mix(v, to[n], clamp(k))) }
    const nosy = nosePart.shield ? ease(-nosePart.d(ax, y, z), -.1*frame.R, -.03*frame.R) : /nose|muzzle/.test(region) ? ease(muzzlePart.d(ax, y, z) - nosePart.d(ax, y, z), -.1, .22) : 0
    if (region === 'nose') { over(rim, .5); over(leather, nosy); if (holePart) over(black, ease(-holePart.d(ax, y, z), -.09*frame.R, .01)) }
    else if (region === 'pad') over(leather, .92)
    else if (region === 'gum') { over(gum, nosePart.shield ? .35 : 1); over(rim, ease(-p.hy, 1.9*frame.size.D, 2.6*frame.size.D)) }
    else if (region === 'ear' && frame.shell) {
      // Bare skin lies in the hollow of the ear, darker deep down, and a fringe of hair covers its edge.
      const [across, along, out] = frame.shell(ax, y, z), bare = ease(out, -.05*frame.size.E, .12*frame.size.E)*(1 - ease(Math.abs(across) + .08*p.fine, .5, .95))*(1 - ease(along, 3.1, 3.9))
      over(pinna.map(v => v*(1 - .45*bump(across - .1, .5)*(1 - ease(along, .6, 2.6)))), .85*bare)
      bareAt[i] = bare
    }
    else if (region === 'ear') { if (b.ear.kind !== 'rose') over(pinna, (colours.pinna ? .8 : .5)*ease(b.ear.kind === 'pricked' ? normal[3*i + 2] : -normal[3*i]*Math.sign(x), .72, .97)) }
    else if (region === 'muzzle' || region === 'jaw' || region === 'head') {
      // Dark lips and eyelids.
      if (region !== 'head' && gumPart) over(rim, (nosePart.shield ? .6 : 1)*ease(-Math.abs(gumPart.d(ax, y, z)), -.3*frame.size.N, -.05))
      const { N, D } = frame.size
      if (region === 'muzzle') over(rim, .9*ease(-normal[3*i + 1], .25, .8)*ease(-p.hy, 2.6*D, 3.3*D))
      // The line of the mouth, where the lips meet.
      if (jawPart && region !== 'head') { const a = jawPart.d(ax, y, z), m = muzzlePart.d(ax, y, z); over(rim, .9*bump(a - m, .16*frame.size.N*coarse(detail))*(1 - ease(Math.max(a, m), .2*frame.size.N, .7*frame.size.N))) }
      if (region === 'jaw') { const lip = nosePart.shield ? .42 : 0; over(rim, (.85 - lip)*ease(normal[3*i + 1], -.1 + lip, .3 + lip)); over(gum, ease(normal[3*i + 1], .4 + lip, .75 + .6*lip)) }
      if (region === 'muzzle' && !nosePart.shield) over(rim, .55*bump(Math.hypot(x*.7, p.hy + .8*N, p.hz - frame.zz(18.4)), 1*N))
      if (frame.socket) over(rim, .95*(1 - ease(frame.socket(ax, y, z), .03*frame.R, .17*frame.R)))
      else over(rim, .4*bump(Math.hypot((ax - frame.eye[0])*.9, (p.hy - frame.eye[1])*1.25, p.hz - frame.eye[2] - frame.R*.9), frame.R*.85))
      if (nosy) over(leather, nosy)
    } else if (region === 'toe') over(rim, .25*(1 - ease(y, 0, 1)))
    // Less light reaches the inside of the legs and the skin between them.
    const hidden = /fore|hind|trunk|tail/.test(region) ? 1 - .38*ease(-normal[3*i]*Math.sign(x), .1, .9) - .18*ease(-normal[3*i + 1], .3, 1) : 1
    dim[i] = hidden
    rgb.set(c.map(v => clamp(v*hidden)), 3*i)
  }

  const long = b.hair ?? 1, bald = long === 0, nk = frame.neck, nc = Math.cos(nk.up), ns = Math.sin(nk.up)
  // How far a point lies in front of the middle of the collar, along the neck. Only the neck and the chest around it count.
  const strap = { wide: 1.05*Math.sqrt(T), thick: .32, puff: long > 1 ? .06 : .12 }, worn = collarColours[collar] !== null
  const ahead = (x, y, z) => ns*(y - nk.o[1]) + nc*(z - nk.o[2]) - nk.length*.5
  // Long hair carries its colour over its neighbours, so no edge follows a part of the body.
  if (long > 1) {
    const run = owner.map(r => /trunk|neck|fore|hind|tail/.test(r)), sum = new Float32Array(count*4)
    for (let pass = 0; pass < 14; pass++) {
      if (spent()) yield
      sum.fill(0)
      for (let i = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) { const a = index[i + k], c = index[i + (k + 1) % 3]; for (let j = 0; j < 3; j++) sum[4*a + j] += rgb[3*c + j]; sum[4*a + 3]++ }
      for (let i = 0; i < count; i++) if (run[i] && sum[4*i + 3]) for (let j = 0; j < 3; j++) rgb[3*i + j] = mix(rgb[3*i + j], sum[4*i + j]/sum[4*i + 3], .6)
    }
    // Less light reaches the parting beside the collar.
    if (worn) for (let i = 0; i < count; i++) if (/trunk|neck|fore/.test(owner[i]) && position[3*i + 1] > b.trunk.at(-1)[2]) {
      const dim = 1 - .3*bump(Math.max(0, Math.abs(ahead(position[3*i], position[3*i + 1], position[3*i + 2])) - strap.wide), .7)
      for (let j = 0; j < 3; j++) rgb[3*i + j] *= dim
    }
  }

  // Hair direction and the place in the hair texture, one unrolled piece per region.
  const chart = region => ({ trunk: 'trunk', neck: 'neck', fore: 'fore', hind: 'hind', paw: 'paw', toe: 'paw', pad: 'paw', tail: 'tail', ear: 'ear' })[region] ?? 'head'
  const { fore, hind } = b
  const line = (pts, y) => { let i = 0; while (i < pts.length - 2 && y < pts[i + 1][1]) i++; const [p, q] = [pts[i], pts[i + 1]], t = clamp((y - p[1])/(q[1] - p[1]), -.2, 1.2); return [mix(p[0], q[0], t), mix(p[2], q[2], t)] }
  const unroll = {
    trunk: (x, y, z) => [Math.atan2(x, y - (b.trunk[3][1] + b.trunk[3][2])/2), 7*T, -z],
    neck: (x, y, z) => { const v = y - nk.o[1], w = z - nk.o[2]; return [Math.atan2(x, nc*v - ns*w), 5*T, -(ns*v + nc*w)] },
    head: (x, y, z, p) => [Math.atan2(x, p.hy - .4), 4.4*frame.size.S, -p.hz],
    fore: (x, y, z) => { const [cx, cz] = line([fore.shoulder, fore.elbow, fore.wrist, fore.paw], y); return [Math.atan2(cz - z, (Math.abs(x) - cx))*Math.sign(x), 1.9*T, -y] },
    hind: (x, y, z) => { const [cx, cz] = line([hind.hip, hind.stifle, hind.hock, hind.paw], y); return [Math.atan2(cz - z, (Math.abs(x) - cx))*Math.sign(x), 2.6*T, -y] },
    paw: (x, y, z) => [x, 1, z - y*.6], tail: (x, y, z) => [Math.atan2(x, y - b.tail.base[0] + (z - b.tail.base[1])*.36), 1.6*T, -z], ear: (x, y, z) => [z*Math.sign(x), 1, -y], hollow: () => [0, 1, 0]
  }
  const flows = {
    trunk: () => [0, -.4, -1], neck: () => [0, -ns, -nc], head: (x, y, z, p) => [x*.35, .25, -1], fore: () => [0, -1, -.22], paw: () => [0, -.5, 1],
    hind: (x, y, z) => y > hind.stifle[1] - 1 ? [0, -.8, -.6] : y > hind.hock[1] ? [0, -.8, -.75] : [0, -1, .1], tail: () => [0, .34, -.94], ear: () => [0, -1, -.1]
  }
  // Dark hair shows the body by its sheen, a highlight across the hairs. Light hair shows it by its shade.
  const base = new Color(colours.base), gloss = 1 - ease(.2126*base.r + .7152*base.g + .0722*base.b, .01, .05), shiny = long === 1 && gloss > 0, combed = (long > 1 || shiny) && (yield* comb())
  const tile = 5.2*Math.min(1.3, Math.sqrt(T))
  const sources = [] // the vertex of the skin and the piece of texture behind each vertex of the coat
  const hollow = v => owner[v] === 'ear' && frame.shell && bareAt[v] > .5
  function* build(keep, name, mat, textured) {
    const made = new Map(), P = [], Nn = [], C = [], U = [], J = [], W = [], I = []
    for (let i = 0; i < index.length; i += 3) {
      if (spent()) yield
      const tri = [index[i], index[i + 1], index[i + 2]], regions = tri.map(v => owner[v])
      if ((regions.filter(r => bare[r]).length > 1) === keep) continue
      const which = tri.every(hollow) ? 'hollow' : chart(regions.find(r => !bare[r]) ?? 'paw'), un = tri.map(v => unroll[which](position[3*v], position[3*v + 1], position[3*v + 2], places[v]))
      tri.forEach((v, k) => {
        let id
        if (textured) {
          // Keep the three corners on the same side of the seam.
          let turn = 0
          if (un[k][1] !== 1) { const d = un[k][0] - un[0][0]; turn = d > Math.PI ? -1 : d < -Math.PI ? 1 : 0 }
          const key = v*64 + (turn + 1)*16 + ['trunk', 'neck', 'head', 'fore', 'hind', 'paw', 'tail', 'ear', 'hollow'].indexOf(which)
          id = made.get(key)
          if (id === undefined) { made.set(key, id = P.length/3); add(v, which + Math.sign(position[3*v])); U.push((un[k][0] + turn*2*Math.PI)*un[k][1]/tile, un[k][2]/tile) }
        } else { id = made.get(v); if (id === undefined) { made.set(v, id = P.length/3); add(v) } }
        I.push(id)
      })
    }
    function add(v, piece) { if (textured) sources.push([v, piece]); for (let k = 0; k < 3; k++) { P.push(position[3*v + k]*scale); Nn.push(normal[3*v + k]); C.push(rgb[3*v + k]) } for (let k = 0; k < 4; k++) { J.push(joints[4*v + k]); W.push(weights[4*v + k]) } }
    return skinned(name, mat, P, Nn, C, J, W, I, textured && U)
  }
  function skinned(name, mat, P, N, C, J, W, I, U) {
    const g = new BufferGeometry()
    g.setAttribute('position', new Float32BufferAttribute(P, 3))
    g.setAttribute('normal', new Float32BufferAttribute(N, 3))
    if (U) g.setAttribute('uv', new Float32BufferAttribute(U, 2))
    if (C) g.setAttribute('color', new Uint8BufferAttribute(colour(C), 4, true))
    g.setAttribute('skinIndex', new Uint16BufferAttribute(J, 4))
    g.setAttribute('skinWeight', new Uint8BufferAttribute(W, 4, true))
    if (I) g.setIndex(I)
    const m = new SkinnedMesh(g, mat)
    m.name = name
    return m
  }
  const root = new Group()
  root.name = kind.name
  root.add(rig.joints.Hips)
  // Three.js draws the material made first, first. Long hair hides most of the skin, which then costs nothing to draw.
  const fur = new MeshPhysicalMaterial({ name: 'Fur', vertexColors: true, roughness: mix(.7, .55, gloss), specularIntensity: mix(.28, .34, gloss) })
  const hair = new MeshPhysicalMaterial({ name: 'Coat', vertexColors: true, roughness: long > 1 ? .8 : mix(.6, .48, gloss), specularIntensity: long > 1 ? .28 : mix(.28, .34, gloss), anisotropy: long > 1 ? 0 : .8*gloss, ...(bald ? skinMaps() : hairMaps()) })
  hair.normalScale.setScalar(long > 1 ? .4 : .75)
  if (bald) Object.assign(hair, { roughness: .58, specularIntensity: .5 }).normalScale.setScalar(.28)
  const coatMesh = yield* build(true, 'Coat', hair, !far), skin = yield* build(false, 'Skin', new MeshStandardMaterial({ name: 'Bare skin', vertexColors: true, roughness: .45 }))
  if (spent()) yield
  if (!far) along(coatMesh.geometry)
  if (spent()) yield
  // The body in the rest pose, for hair that has to stay outside it.
  const solids = parts.map((_, i) => i).filter(i => !parts[i].cut), whole = solid(parts), inside = (x, y, z) => whole(x, y, z, solids)
  root.add(coatMesh, skin)
  addFace()
  if (kind.whiskers && !far) addWhiskers()
  if (spent()) yield
  if (!far) addClaws()
  if (spent()) yield
  if (collarColours[collar] !== null) root.add(...yield* collarOf())
  root.updateMatrixWorld(true)
  root.traverse(m => { if (m.isSkinnedMesh) m.bind(rig.skeleton) })

  /** The hair direction at every vertex, running evenly from one part of the body to the next. */
  function* comb() {
    let now = new Float32Array(count*3)
    const edges = edgesOf(index), n = new Vector3(), way = new Vector3(), lay = (out, i) => {
      n.fromArray(normal, 3*i)
      way.addScaledVector(n, -way.dot(n))
      if (way.lengthSq() > 1e-6) way.normalize().toArray(out, 3*i)
    }
    for (let i = 0; i < count; i++) { way.fromArray(flows[chart(owner[i])](position[3*i], position[3*i + 1], position[3*i + 2], places[i])).normalize(); lay(now, i) }
    for (let pass = 0; pass < 24; pass++) {
      if (spent()) yield
      const next = now.slice()
      spread(next, now, edges)
      for (let i = 0; i < count; i++) { way.fromArray(next, 3*i); lay(next, i) }
      now = next
    }
    return now
  }
  /** Tangents across the hairs, so that every viewer shows the relief the same way. */
  function along(g) {
    g.computeTangents()
    const { tangent, normal } = g.attributes, t = new Vector3(), n = new Vector3()
    for (let i = 0; i < tangent.count; i++) {
      t.fromBufferAttribute(tangent, i)
      if (Math.abs(t.length() - 1) < .001) continue
      n.fromBufferAttribute(normal, i)
      t.set(1, 0, 0).addScaledVector(n, -n.x)
      if (t.length() < .1) t.set(0, 0, 1).addScaledVector(n, -n.z)
      t.normalize()
      tangent.setXYZW(i, t.x, t.y, t.z, 1)
    }
    if (!shiny) return
    // A highlight needs the same direction on both sides of a texture seam. Each piece keeps the side its relief faces.
    const across = sources.map(([v], i) => { n.fromBufferAttribute(normal, i); return new Vector3().fromArray(combed, 3*v).cross(n).normalize() }), facing = {}
    sources.forEach(([, piece], i) => { facing[piece] = (facing[piece] ?? 0) + across[i].dot(t.fromBufferAttribute(tangent, i)) })
    sources.forEach(([, piece], i) => { if (across[i].lengthSq() > .5) { t.copy(across[i]).multiplyScalar(facing[piece] < 0 ? -1 : 1); tangent.setXYZ(i, t.x, t.y, t.z) } })
  }
  /** Where the pose puts every vertex of the skin, in centimetres. */
  function posed() {
    const out = new Float32Array(count*3), e = rig.order.map(name => new Matrix4().makeTranslation(...rig.rest[name].clone().negate().multiplyScalar(scale)).premultiply(rig.joints[name].matrixWorld).elements)
    for (let i = 0; i < count; i++) for (let k = 0; k < 4; k++) {
      const w = weights[4*i + k]/255, m = e[joints[4*i + k]]
      if (w) for (let a = 0; a < 3; a++) out[3*i + a] += w*(m[a]*position[3*i] + m[4 + a]*position[3*i + 1] + m[8 + a]*position[3*i + 2] + m[12 + a]/scale)
    }
    return out
  }
  function areaOf(at, [a, b, c]) {
    const u = [0, 1, 2].map(k => at[3*b + k] - at[3*a + k]), v = [0, 1, 2].map(k => at[3*c + k] - at[3*a + k])
    return Math.hypot(u[1]*v[2] - u[2]*v[1], u[2]*v[0] - u[0]*v[2], u[0]*v[1] - u[1]*v[0])
  }
  /** Loose hairs over the skin, a triangle each. */
  function* tufts() {
    const next = random(77), P = [], N = [], C = [], J = [], W = [], areas = [], tris = [], share = long > 1 ? { neck: .8, hind: 1.3, fore: 1.5, tail: 1.25, paw: .8, ear: .6 } : {}
    // Long hair covers the skin where it is stretched the most, in any of the poses.
    const stretched = []
    if (long > 1) for (const way of Object.values(grounded)) {
      if (spent()) yield
      rig.pose(way)
      stretched.push(posed())
    }
    let total = 0
    for (let i = 0; i < index.length; i += 3) {
      if (spent()) yield
      const t = [index[i], index[i + 1], index[i + 2]]
      if (t.some(v => bare[owner[v]] || owner[v] === 'toe')) continue
      const [a, c, d] = t.map(v => new Vector3(position[3*v], position[3*v + 1], position[3*v + 2]))
      total += Math.max(c.sub(a).cross(d.sub(a)).length(), ...stretched.map(at => areaOf(at, t)))/2*(share[owner[t[0]]] ?? 1)*(long > 1 ? 1 + 5*ease(places[t[0]].tailAt, .82, 1) : 1)*(long > 1 && worn && /neck|trunk|fore/.test(owner[t[0]]) && position[3*t[0] + 1] > b.trunk.at(-1)[2] ? 1 + 3*bump(Math.abs(ahead(...position.subarray(3*t[0], 3*t[0] + 3))) - strap.wide - .5, 1.4) : 1)
      areas.push(total); tris.push(t)
    }
    const amount = bald || far && long === 1 ? 0 : Math.round((far ? 400 : light ? 1400 : kind.lithe ? long > 1 ? 7500 : 9500 : 6500)*(long > 1 ? kind.lithe ? 3 : 2.2 : 1)), n = new Vector3(), at = new Vector3(), flow = new Vector3(), wide = new Vector3()
    const put = (e, normal, colour, v, u = v) => {
      P.push(e.x*scale, e.y*scale, e.z*scale); N.push(normal.x, normal.y, normal.z); C.push(...colour.map(q => clamp(q)))
      if (u === v) { for (let j = 0; j < 4; j++) { J.push(joints[4*v + j]); W.push(weights[4*v + j]) } return }
      // The end of a long hair follows the skin below it as much as its root.
      const sum = {}
      for (const w of [v, u]) for (let j = 0; j < 4; j++) if (weights[4*w + j]) sum[joints[4*w + j]] = (sum[joints[4*w + j]] ?? 0) + weights[4*w + j]
      const { ids, bytes } = influences(sum)
      J.push(...ids); W.push(...bytes)
    }
    // The next vertices along the skin, to find what lies under the end of a long hair.
    const beside = long > 1 && Array.from({ length: count }, () => [])
    if (beside) for (let i = 0; i < index.length; i++) beside[index[i]].push(index[i % 3 === 2 ? i - 2 : i + 1])
    const under = (e, v) => {
      const far = u => (position[3*u] - e.x)**2 + (position[3*u + 1] - e.y)**2 + (position[3*u + 2] - e.z)**2
      for (let least = far(v), on = true; on;) { on = false; for (const u of beside[v]) { const d = far(u); if (d < least) { least = d; v = u; on = true } } }
      return v
    }
    for (let i = 0, t = 0; i < amount; i++) {
      if (spent()) yield
      const want = (i + next())/amount*total
      while (areas[t] < want) t++
      const tri = tris[t], q = next(), r = next()*(1 - q), w = [1 - q - r, q, r], v = tri[0], region = owner[v], which = chart(region), p = places[v]
      at.set(0, 0, 0); n.set(0, 0, 0)
      tri.forEach((u, k) => { at.x += position[3*u]*w[k]; at.y += position[3*u + 1]*w[k]; at.z += position[3*u + 2]*w[k]; n.x += normal[3*u]*w[k]; n.y += normal[3*u + 1]*w[k]; n.z += normal[3*u + 2]*w[k] })
      n.normalize()
      if (region === 'jaw' && n.y > 0 || (frame.socket ? p.head && frame.socket(Math.abs(at.x), at.y, at.z) < .2*frame.R && n.z > 0 : p.socket > .46)) continue
      // Where the hair points straight out, as at the end of the tail, it stands instead of lying over the skin.
      const outward = long > 1 ? Math.max(0, flow.fromArray(flows[which](at.x, at.y, at.z, p)).normalize().dot(n)) : 0
      if (long > 1) flow.fromArray(combed, 3*v)
      else flow.fromArray(flows[which](at.x, at.y, at.z, p)).normalize()
      flow.addScaledVector(n, -flow.dot(n))
      if (flow.length() < .15) continue
      flow.normalize()
      const own = [0, 1, 2].map(j => (rgb[3*tri[0] + j]*w[0] + rgb[3*tri[1] + j]*w[1] + rgb[3*tri[2] + j]*w[2]) + .002*gloss)
      // A hair has the colour of its own place, so a marking is as sharp on a coarse skin.
      const tint = at => { if (kind.lithe && /trunk|neck|fore|hind|tail|head/.test(region)) paint(survey(at.x, at.y, at.z, region)).forEach((c, j) => { own[j] = c*dim[v] + .002*gloss }) }
      if (long <= 1.5 || p.head) tint(at)
      if (b.ear.kind === 'pricked' && kind.lithe && region === 'ear' && !bald && n.z > .2) continue
      if (long > 1) { longHair(at, n, flow, own, which, p, v, outward, tint); continue }
      if (worn && which !== 'ear' && which !== 'head') {
        const on = ahead(at.x, at.y, at.z), wide = 1.05*Math.sqrt(T)
        if (on > -wide - .2 && on < wide + 1.1*Math.sqrt(T) && at.y > b.trunk.at(-1)[2]) continue
      }
      const lengthOf = { trunk: 1.2, neck: 1.2, head: .5, ear: .6, fore: .8, hind: 1.1, tail: 1.3, paw: .5 }[which]*(which === 'head' ? ease(-p.snout, -.4, .3)*.8 + .2 : 1)
      const l = lengthOf*long*Math.sqrt(T)*(.6 + .7*next()), lift = .07 + .11*next()
      wide.crossVectors(n, flow).multiplyScalar(mix(kind.lithe ? .045 : .065, .04, gloss)*Math.sqrt(T)*(far ? 3.5 : light ? 1.5 : 1)*(.7 + .6*next()))
      flow.addScaledVector(wide, (next() - .5)*3)
      const tone = (kind.lithe ? .7 : .82) + (kind.lithe ? .6 : .36)*next(), root = at.clone().addScaledVector(n, -.05)
      // A coarse triangle can bridge a hollow at a joint or cut through a corner.
      // Skip strands whose roots would miss the smooth skin there.
      if (Math.abs(whole(root.x, root.y, root.z, lists.subarray(starts[v], starts[v + 1]))) > (light ? .5 : .2)) continue
      const tip = root.clone().addScaledVector(flow, l).addScaledVector(n, l*lift)
      for (const [e, k] of [[root.clone().add(wide), .86], [root.clone().sub(wide), .86], [tip, 1.12]]) put(e, n, own.map(q => q*tone*k), v)
    }
    if (b.ear.kind === 'pricked' && kind.lithe && !bald) for (const t of tris) {
      if (owner[t[0]] !== 'ear' || normal[3*t[0] + 2] < .25) continue
      const [a, c, d] = t.map(v => new Vector3(position[3*v], position[3*v + 1], position[3*v + 2])), size = c.clone().sub(a).cross(d.clone().sub(a)).length()/2
      n.fromArray(normal, 3*t[0])
      for (let left = size/frame.size.E**2*(far ? 0 : light ? 16 : 90); left > next(); left--) inEar(a.clone().lerp(c, next()).lerp(d, next()*.7), n, t[0])
    }
    // A lynx tuft stands on the tip of each ear.
    if (b.ear.tuft) for (const side of [1, -1]) {
      let top = -1
      owner.forEach((which, v) => { if (which === 'ear' && position[3*v]*side > 0 && (top < 0 || position[3*v + 1] > position[3*top + 1])) top = v })
      const E = frame.size.E, tone = paint({ ...places[top], ear: 1 })
      for (let i = far ? 0 : light ? 12 : 44; i--;) {
        const root = new Vector3(position[3*top], position[3*top + 1], position[3*top + 2]).add(new Vector3((next() - .5)*.3*E, -.5*next()*E, (next() - .5)*.16*E))
        const way = new Vector3(side*.12 + (next() - .5)*.4, 1, -.12 + (next() - .5)*.3).normalize(), l = E*b.ear.tuft*(.9 + 1.1*next()), shade = .5 + .3*next()
        n.set(0, .3, 1).normalize(); wide.crossVectors(n, way).normalize().multiplyScalar(.04*E*(light ? 2 : 1))
        for (const [e, k] of [[root.clone().add(wide), 1], [root.clone().sub(wide), 1], [root.clone().addScaledVector(way, l), .8]]) put(e, n, tone.map(q => q*shade*k), top)
      }
    }
    return skinned('Fur', fur, P, N, C, J, W)

    /** Long soft hair that grows from both edges of a pricked ear, most from the inner one, and fans out over the opening. */
    function inEar(at, n, v) {
      const E = frame.size.E, side = Math.sign(at.x), [across, along, out] = frame.shell(Math.abs(at.x), at.y, at.z)
      if (out < 0 || along > 2.9 || along < .25 || across < .25 && across > -.72) return
      const inner = across > 0, l = E*(inner ? 1 + 1.5*next() : .5 + .6*next())*(1.15 - .25*along), root = at.clone().addScaledVector(n, -.03)
      const way = new Vector3(side*(inner ? .5 + .6*next() : -.5 - .4*next()), .75 + .3*next(), .3 + .35*next()).normalize(), tone = .8 + .35*next(), pale = paint({ ...places[v], ear: 1 }).map((q, j) => q*.45 + [.38, .33, .27][j])
      wide.crossVectors(n, way).normalize().multiplyScalar(.02*E*(light ? 2 : 1))
      const tip = root.clone().addScaledVector(way, l)
      for (const [e, k] of [[root.clone().add(wide), .75], [root.clone().sub(wide), .75], [tip, 1.1]]) put(e, n, pale.map(q => q*tone*k), v)
    }
    /** A long coat has a dense undercoat that stands, and fewer, longer hairs that lie over it. Neighbours turn together. */
    function longHair(at, n, flow, own, which, p, v, outward, tint) {
      const S = Math.sqrt(T), clump = noise(at.x/1.5 + 31, at.y/1.5, at.z/1.5), over = next() < .22, free = p.head || which === 'ear' || which === 'paw'
      // Behind the front legs and the thighs the hair is long too.
      const fringe = which === 'fore' ? ease(-n.z, .1, .7)*ease(at.y, fore.wrist[1], fore.wrist[1] + 3*T) : which === 'hind' ? ease(-n.z, 0, .5)*ease(at.y, hind.hock[1] - T, hind.hock[1] + 2*T) : 0
      const short = p.leg*(1 - fringe), base = { trunk: 1.65, neck: 1.75*(1 + (b.ruff && !b.young ? .65*ease(-n.y, -.6, .4) : 0)), head: .55 + (kind.lithe ? .8*ease(-p.hz/p.face, -5.4, -1) : 0) + (b.ruff && p.head ? 1.5*ease(-p.hz/p.face, -5.2, -2)*ease(-p.hy/p.face, -1.6, .2) : 0), ear: .6, fore: 1.3, hind: 1.65, tail: b.ruff && kind.lithe ? 2.3 : 1.65, paw: .5 }[which]*(which === 'head' ? ease(-p.snout, -.4, .3)*.8 + .2 : 1)
      let l = base*long*S*(b.plush ?? 1)*mix(1, .85, short)*(over ? .88 + .22*next() : .7 + .28*next()), up = free ? .42 + .14*next() : mix(over ? .55 + .15*next() : .82 + .2*next(), .5, short), broad = 1, pressed = false
      if (b.lie) up *= b.lie
      if (p.tail) { up += .4*outward**2; l *= 1 + .15*ease(p.tailAt, .7, 1); broad = 1 + .5*outward }
      const side = new Vector3().crossVectors(n, flow), turn = clump*.6 + (next() - .5)*.6, pull = new Vector3()
      const way = flow.clone().multiplyScalar(Math.cos(turn)).addScaledVector(side, Math.sin(turn))
      // Long hair hangs: on the flanks it turns towards the ground.
      if (kind.lithe && !free && !b.young && long > 1.5) { way.y -= .55*(1 - Math.abs(n.y)); way.addScaledVector(n, -way.dot(n)).normalize() }
      if (worn && !free && !p.tail && at.y > b.trunk.at(-1)[2]) {
        const on = ahead(at.x, at.y, at.z)
        if (on > .55 - strap.wide && on < strap.wide + .12) return
        if (on > 0 && at.z > nk.o[2]) l *= 1 - .4*bump(at.x, 3*S)
        if (on > 0 && on - l < strap.wide*1.3) {
          // The collar presses the coat. Hair in front of it falls over its edge in uneven tufts that leave the tag free.
          const y = nc*(at.y - nk.o[1]) - ns*(at.z - nk.o[2]), r = Math.hypot(at.x, y), around = Math.atan2(at.x, y)*r/1.5 + .3*clump, tuft = Math.floor(around), chance = noise(tuft*.77 + 3, 1.5, .5)
          const reach = strap.wide*(1 + .95*chance + .55*next())*(1 - .6*(y < 0 ? bump(at.x, 2.2*S) : 0))
          way.copy(flow)
          pull.copy(side).multiplyScalar((around - tuft - .5)*1.5*.7)
          l = Math.min(l, on - strap.wide + reach); up = .58; broad = 1.7; pressed = true
        } else if (on < 0 && at.z > nk.o[2]) { const tag = bump(at.x, 1.8)*bump(Math.max(0, -on - 3*S), 2*S); up *= 1 - .9*tag; l *= 1 - .55*tag }
        if (l < .4) return
      }
      l = Math.min(l, 4.2/Math.sin(up))
      wide.crossVectors(n, way)
      const root = at.clone().addScaledVector(n, -.05), tip = root.clone().addScaledVector(way, l*Math.cos(up)).addScaledVector(n, l*Math.sin(up)).add(pull)
      // Keep the hair outside the body where the skin turns toward it, and above the band.
      for (let k = 0; k < 3; k++) { const d = inside(tip.x, tip.y, tip.z); if (d < .15) tip.addScaledVector(n, .17 - d) }
      if (pressed && ahead(tip.x, tip.y, tip.z) < strap.wide + .3) tip.addScaledVector(n, Math.max(0, strap.puff*.6 + strap.thick + .15 + .4*next() - inside(tip.x, tip.y, tip.z)))
      // The markings are those at the middle of the hair, so that long hairs do not smear the stripes.
      if (long > 1.5 && !p.head) tint(at.clone().addScaledVector(way, .55*l*Math.cos(up)))
      const roll = (next() - .5)*(1.2 + 2*outward)
      wide.multiplyScalar(Math.cos(roll)).addScaledVector(n, Math.sin(roll)).multiplyScalar((kind.lithe ? .054 : .068)*S*(light ? 1.5 : 1)*(.7 + .6*next())*broad)
      // Lit like the skin below it, and a little more from above, as light passes through the tips.
      const tone = 1 + .08*clump + .2*(next() - .5), lit = n.clone(), deep = n.clone()
      if (!free) { lit.y += .45; deep.y += .15; deep.normalize() }
      for (const s of [1, -1]) put(root.clone().addScaledVector(wide, s), deep, own.map(q => q*tone*.8), v)
      put(tip, lit.normalize(), own.map(q => q*tone*1.1), v, under(tip, v))
    }
  }

  /** A plain mesh that rides on one joint. Points are given in the body's centimetres. */
  function ride(name, joint, mat, points, normals, triangles, colourList) {
    const g = new BufferGeometry(), at = rig.rest[joint]
    g.setAttribute('position', new Float32BufferAttribute(points.flatMap(p => [(p[0] - at.x)*scale, (p[1] - at.y)*scale, (p[2] - at.z)*scale]), 3))
    if (colourList) g.setAttribute('color', new Uint8BufferAttribute(colour(colourList.flat()), 4, true))
    g.setIndex(triangles)
    if (normals) g.setAttribute('normal', new Float32BufferAttribute(normals.flat(), 3))
    else g.computeVertexNormals()
    const m = new Mesh(g, mat)
    m.name = name
    rig.joints[joint].add(m)
    return m
  }
  function addFace() {
    const { eye, R, yaw, on } = frame, { N, D } = frame.size, zz = frame.zz, seg = far ? 6 : light ? 12 : 40, soft = (kind.eye?.thin ?? 1) < 1
    const iris = new Color(colours.eye), inner = new Color(colours.eye).lerp(new Color(0x8f9a4a), .5), sclera = new Color(0x311e16), black = new Color(0x050404), brown = new Color(0x1d100a)
    const wet = new MeshStandardMaterial({ name: 'Eye', vertexColors: true, roughness: .09 }), lidMaterial = new MeshPhysicalMaterial({ name: 'Eyelid', vertexColors: true, roughness: .55, specularIntensity: .5 })
    // How far the lids are apart above and below, in radians, and a pupil that narrows to an upright slit.
    const { open: [above, beneath], slit, tall, tilt, aside, liner, thin } = { thin: 1, open: [.4, .26], slit: 1, tall: 1, tilt: .07, aside: .14, liner: [1, 1, 1, .96, .72, .35, .18], ...kind.eye, ...frame.eyes, ...kind.eyeOf?.(o) }
    for (const s of [1, -1]) {
      const side = s > 0 ? 'Left' : 'Right', c = Math.cos(yaw), n = Math.sin(yaw)
      // Eye space: x outward along the lids, y up, z out of the eye.
      const place = ([x, y, z]) => on([s*(eye[0] + c*x + n*z), eye[1] + y, eye[2] - n*x + c*z]), turn = v => { const a = place(v), o = place([0, 0, 0]); return a.map((q, i) => q - o[i]) }
      const P = [], C = [], Nn = [], I = [], wide = soft ? 58 : 51, rings = far ? [0, 20, 22, 50, 56, 75] : soft ? [0, 10, 17, 20, 22, 28, 36, 44, 51, 57, 61, 66, 76, 105] : [0, 10, 17, 20, 22, 30, 38, 47, 51, 56, 61, 70, 85, 105]
      rings.forEach((deg, r) => { for (let k = 0; k < seg; k++) {
        const a = deg*Math.PI/180, f = k/seg*2*Math.PI, q = R*(1 + .055*ease(-deg, -44, -14)), gx = -aside, round = ease(deg, 20, 47)
        const v = [Math.sin(a)*Math.cos(f)*mix(slit, 1, round) + gx*Math.cos(a), Math.sin(a)*Math.sin(f)*mix(tall, 1, round), Math.cos(a)], l = Math.hypot(...v), d = v.map(x => x/l)
        P.push(place(d.map(x => x*q))); Nn.push(turn(d))
        // Fibres run out from the pupil to a dark rim. The upper lid throws a shade, and light gathers below.
        const out = (deg - 20)/(wide - 20), spoke = 1 + (.2*Math.sin(k*2.4 + 3*Math.sin(k*1.7)) + .12*Math.sin(k*5.3 + deg))*(deg > 20 && deg < wide)
        const shade = (1 - .62*ease(d[1], -.05, .4))*(1 + .35*ease(-d[1], -.1, .5))
        const tone = (.62 + .5*bump(out - .5, .42))*spoke*shade*(1 - .55*ease(out, .78, 1))
        const col = deg <= 20 ? black : deg < wide ? iris.clone().lerp(inner, .55*(1 - ease(out, .05, .5))).multiplyScalar(tone) : deg < wide + 9 ? brown : sclera
        C.push(col.toArray().map(x => clamp(x)))
        if (r) { const a0 = (r - 1)*seg + k, a1 = (r - 1)*seg + (k + 1) % seg, b0 = a0 + seg, b1 = a1 + seg; I.push(...(s > 0 ? [a0, b0, b1, a0, b1, a1] : [a0, b1, b0, a0, a1, b1])) }
      } })
      ride('Eye' + side, 'Head', wet, P, Nn, I, C)
      for (const [joint, up] of [['UpperLid', 1], ['LowerLid', -1]]) {
        const P = [], C = [], I = [], across = far ? 4 : light ? 8 : 16, reach = (soft ? 70 : 66)*Math.PI/180
        const near = survey(s*eye[0], ...place([0, up*R*1.3, R*.5]).slice(1), 'head'), fur = paint({ ...near, socket: soft ? .3 : 1 })
        // A thin lid goes on far enough to cover the eye when it is shut, and its edge is dark.
        const deep = [[-.02, 1.0], [-.02, 1.045], [.03, 1.1], [.12, 1.115], [.3, 1.115], ...(soft && !far ? [[.5, 1.115]] : []), [.7, 1.11], ...(soft && !far ? [[1.02, 1.11]] : []), [1.3, 1.1]].filter((_, j) => !far || j % 2 === 0)
        deep.forEach(([back, r], j) => { for (let i = 0; i <= across; i++) {
          const a = (i/across*2 - 1)*reach, e = (i/across*2 - 1), arch = frame.socket ? (1 - e*e)**.75 : Math.sqrt(1 - e*e), rimAt = (up > 0 ? above*arch*(1 - .18*e) + .02 : beneath*arch) + .02*e*up, t = up*(rimAt + back), q = R*(1 + (r - 1)*thin + (up > 0 ? soft ? .022 : .012 : 0) - (soft ? .07*ease(back, 1.05, 1.3) : 0))
          const u = Math.sin(a)*q, v = Math.cos(a)*Math.sin(t)*q
          P.push(place([...frame.socket ? [u*Math.cos(tilt) - v*Math.sin(tilt), v*Math.cos(tilt) + u*Math.sin(tilt)] : [u, v + tilt*u], Math.cos(a)*Math.cos(t)*q]))
          const k = liner[far ? 2*j : j] ?? 0
          C.push(fur.map((v, m) => clamp(mix(v*(soft ? .86 : 1), rim[m]*(soft && back < .1 ? .4 : 1), k))))
          if (j && i) { const m = across + 1, b1 = j*m + i, a1 = b1 - m; I.push(...((s > 0) === (up > 0) ? [a1 - 1, a1, b1, a1 - 1, b1, b1 - 1] : [a1 - 1, b1, a1, a1 - 1, b1 - 1, b1])) }
        } })
        ride(joint + side, joint + side, lidMaterial, P, null, I, C)
      }
    }
    if (far) return
    // Teeth and tongue.
    const mouthZ = frame.mouth.zz, ivory = new MeshStandardMaterial({ name: 'Teeth', color: 0xe4dcc6, roughness: .3 }), k = N
    for (const [name, joint, up] of [['UpperTeeth', 'Head', 1], ['LowerTeeth', 'Jaw', -1]]) {
      const P = [], I = [], sides = light ? 4 : 7, inJaw = p => { const a = p[1] - frame.jawLocal[1], d = p[2] - frame.jawLocal[2], c = Math.cos(frame.open), n = Math.sin(frame.open); return on([p[0], frame.jawLocal[1] + c*a + n*d, frame.jawLocal[2] - n*a + c*d]) }
      const tooth = (x, z, h, r, lean = 0) => {
        const y = up > 0 ? frame.mouth.upper ?? -1.62*D : frame.mouth.lower ?? -1.95*D, start = P.length
        for (let j = 0; j < 4; j++) for (let i = 0; i < sides; i++) {
          const t = j/3, a = i/sides*2*Math.PI, q = r*(1 - t**1.6*.92)
          const p = [x + Math.cos(a)*q*.8, y - up*(h*t - .15), mouthZ(z) + Math.sin(a)*q + lean*t*t]
          P.push(up > 0 ? on(p) : inJaw(p))
          if (j) { const i1 = (i + 1) % sides, a0 = start + (j - 1)*sides + i, a1 = start + (j - 1)*sides + i1, b0 = a0 + sides, b1 = a1 + sides; I.push(...(up > 0 ? [a0, a1, b1, a0, b1, b0] : [a0, b1, a1, a0, b0, b1])) }
        }
      }
      for (const s of [1, -1]) {
        tooth(s*1.25*k*(up > 0 ? 1 : .85), up > 0 ? 16.3 : 15.9, 1*k, .27*k, up > 0 ? -.3 : .1)
        for (const i of [0, 1, 2]) tooth(s*(.18 + .34*i)*k*(up > 0 ? 1 : .8), (up > 0 ? 17.6 : 16.8) - .2*i*i, .42*k, .17*k)
        for (const i of [0, 1, 2, 3]) tooth(s*(1.5 + .1*i)*k*(up > 0 ? 1.03 : .85), 15.2 - 1.25*i, (.35 + .12*i)*k, (.32 + .07*i)*k)
      }
      ride(name, joint, ivory, P, null, I)
    }
    const P = [], I = [], C = [], pink = new Color(0xb4585a).toArray(), round = light ? 8 : 14, rows = light ? 7 : 12
    const local = frame.jawLocal, co = Math.cos(frame.open), si = Math.sin(frame.open)
    for (let j = 0; j <= rows; j++) for (let i = 0; i < round; i++) {
      const t = j/rows, a = i/round*2*Math.PI, w = 1.25*k*Math.sqrt(Math.max(0, 1 - Math.max(0, (t - .72)/.29)**2))*(.9 + .1*t), h = .32*D*Math.sqrt(Math.max(.02, 1 - Math.max(0, (t - .8)/.21)**2))
      const x = Math.cos(a)*w, y = -1.72*D + Math.sin(a)*h - .16*D*bump(x, .25*k)*(Math.sin(a) > 0) - local[1], z = mouthZ(mix(7.5, 16.2, t)) - local[2]
      P.push(on([x, local[1] + co*y + si*z, local[2] - si*y + co*z])); C.push(pink.map(v => v*(.75 + .3*t)))
      if (j) { const i1 = (i + 1) % round, a0 = (j - 1)*round + i, a1 = (j - 1)*round + i1; I.push(a0, a1, a1 + round, a0, a1 + round, a0 + round) }
    }
    ride('Tongue', 'Jaw', new MeshStandardMaterial({ name: 'Tongue', vertexColors: true, roughness: .35 }), P, null, I, C)
  }
  /** Long stiff hairs on both sides of the muzzle and above the eyes, each a thin blade that narrows to a point. */
  function addWhiskers() {
    const P = [], N = [], I = [], next = random(41), { eye, R, on } = frame, W = frame.size.W/.62, H = b.head.size, steps = light ? 3 : 6
    const grow = (root, way, length, bend) => {
      const start = P.length, side = new Vector3(0, 1, 0).cross(new Vector3(...way)).normalize(), up = new Vector3(...way).cross(side).normalize()
      for (let j = 0; j <= steps; j++) {
        const t = j/steps, r = (light ? .034 : .026)*H*(1 - .85*t), at = root.map((v, k) => v + way[k]*length*t + (k === 1 ? -bend*length*t*t : 0))
        for (const a of [0, 1, 2]) { const c = Math.cos(a*2.0944), s = Math.sin(a*2.0944), d = [0, 1, 2].map(k => side.getComponent(k)*c + up.getComponent(k)*s); P.push(on(at.map((v, k) => v + d[k]*r))); N.push(d) }
        if (j) for (const a of [0, 1, 2]) { const c = (a + 1) % 3, q = start + 3*j; I.push(q - 3 + a, q - 3 + c, q + c, q - 3 + a, q + c, q + a) }
      }
    }
    const length = (b.young ? 5 : 7)*H*(bald ? .45 : 1), unit = v => { const l = Math.hypot(...v); return v.map(x => x/l) }
    for (const s of [1, -1]) {
      for (let row = 0; row < (light ? 2 : 4); row++) for (let k = 0; k < (light ? 3 : 4); k++) {
        const q = light ? row*1.6 : row, jitter = next() - .5
        grow([s*(1.02 + .17*k)*W, (-.62 - .22*q)*H, frame.whisker - .24*k*H], unit([s, .22 - .17*q + .1*jitter, .3 - .2*k + .1*jitter]), length*(.72 + .3*next()), .12 + .1*next())
      }
      for (let k = 0; k < (light ? 1 : 3); k++) grow([s*(eye[0] - .25*R + .2*k*R), eye[1] + 1.25*R, eye[2] + .55*R], unit([s*(.35 + .25*k), 1, .35]), length*.5*(.8 + .4*next()), .25)
    }
    ride('Whiskers', 'Head', new MeshStandardMaterial({ name: 'Whisker', color: 0xe9e4da, roughness: .5 }), P, N, I)
  }
  function addClaws() {
    const horn = new MeshStandardMaterial({ name: 'Claw', color: colours.claw, roughness: .4 }), sides = light ? 4 : 6
    for (const bone of ['FrontPaw', 'HindPaw']) for (const [side, s] of [['Left', 1], ['Right', -1]]) {
      const P = [], I = []
      for (const { at, r, length } of frame.claws.filter(c => c.bone === bone)) {
        const start = P.length
        for (let j = 0; j < 4; j++) for (let i = 0; i < sides; i++) {
          const t = j/3, a = i/sides*2*Math.PI, q = r*(1 - .9*t**1.4)
          P.push([s*(at[0] + Math.cos(a)*q*.75), at[1] - length*.62*t*t - length*.12*t + Math.sin(a)*q*(1 - .4*t), at[2] - .25 + length*(1.1*t - .25*t*t) + Math.sin(a)*q*.5*t])
          if (j) { const i1 = (i + 1) % sides, a0 = start + (j - 1)*sides + i, a1 = start + (j - 1)*sides + i1, b0 = a0 + sides, b1 = a1 + sides; I.push(...(s > 0 ? [a0, a1, b1, a0, b1, b0] : [a0, b1, a1, a0, b0, b1])) }
        }
      }
      ride('Claws' + bone + side, bone + side, horn, P, null, I)
    }
  }
  // Hair tips and the collar share the strongest four influences from the skin.
  // glTF requires a zero joint index for every weight that rounds down to zero.
  function influences(sum) {
    const best = Object.entries(sum).sort((a, b) => b[1] - a[1] || a[0] - b[0]).slice(0, 4)
    const total = best.reduce((t, [, w]) => t + w, 0), bytes = best.map(([, w]) => Math.round(w*255/total))
    bytes[0] += 255 - bytes.reduce((t, w) => t + w, 0)
    return { ids: Array.from({ length: 4 }, (_, j) => bytes[j] ? +best[j][0] : 0), bytes: Array.from({ length: 4 }, (_, j) => bytes[j] ?? 0) }
  }
  function* collarOf() {
    const at = nk.length*.5, P = [], I = [], J = [], W = [], round = light ? 24 : 48
    const { wide, thick, puff } = strap
    const section = light && long > 1
      ? [[-1, -.15], [-.91, .94], [-.27, 1.22], [.27, 1.22], [.91, .94], [1, -.15]]
      : [[-1, -.15], [-.94, .8], [-.8, 1], [.8, 1], [.94, .8], [1, -.15]]
    // Cast out from the neck through the actual triangulated skin. Each edge of
    // the band must bend with the coat below it when the head drops or turns.
    const faces = [], ray = new Ray(), tri = new Triangle(), hit = new Vector3(), bary = new Vector3()
    const offset = i => ahead(position[3*i], position[3*i + 1], position[3*i + 2])
    for (let i = 0; i < index.length; i += 3) {
      const a = offset(index[i]), b = offset(index[i + 1]), c = offset(index[i + 2])
      if (Math.min(a, b, c) <= wide && Math.max(a, b, c) >= -wide) faces.push(i)
    }
    function fit(angle, e) {
      const z = at + e*wide, y = Math.cos(angle)
      ray.origin.set(0, nk.o[1] + ns*z, nk.o[2] + nc*z)
      ray.direction.set(Math.sin(angle), nc*y, -ns*y)
      let radius = Infinity, face
      for (const i of faces) {
        tri.a.fromArray(position, 3*index[i])
        tri.b.fromArray(position, 3*index[i + 1])
        tri.c.fromArray(position, 3*index[i + 2])
        if (!ray.intersectTriangle(tri.a, tri.b, tri.c, false, hit)) continue
        const r = hit.distanceTo(ray.origin)
        if (r >= radius) continue
        radius = r
        face = i
        tri.getBarycoord(hit, bary)
      }
      if (face === undefined) throw Error('Collar misses the neck of ' + which)
      const sum = {}
      for (let k = 0; k < 3; k++) for (let j = 0; j < 4; j++) {
        const v = 4*index[face + k] + j
        if (weights[v]) sum[joints[v]] = (sum[joints[v]] ?? 0) + bary.getComponent(k)*weights[v]
      }
      return { radius, ...influences(sum) }
    }
    for (let i = 0; i < round; i++) {
      if (spent()) yield
      section.forEach(([e, o], j) => {
        const { radius, ids, bytes } = fit(i/round*2*Math.PI, e), m = section.length
        P.push(...ray.at(radius + puff*.6 + o*thick, hit).multiplyScalar(scale).toArray())
        J.push(...ids); W.push(...bytes)
        if (j) { const n = (i + 1) % round; I.push(i*m + j - 1, i*m + j, n*m + j, i*m + j - 1, n*m + j, n*m + j - 1) }
      })
    }
    const g = new BufferGeometry()
    g.setAttribute('position', new Float32BufferAttribute(P, 3))
    g.setAttribute('skinIndex', new Uint16BufferAttribute(J, 4))
    g.setAttribute('skinWeight', new Uint8BufferAttribute(W, 4, true))
    g.setIndex(I)
    g.computeVertexNormals()
    const band = new SkinnedMesh(g, new MeshStandardMaterial({ name: 'Collar ' + collar, color: collarColours[collar], roughness: .5 }))
    band.name = 'Collar'
    // A ring and a round tag below the throat.
    const brass = material('brass'), anchor = fit(Math.PI, 0), bottom = anchor.radius + puff*.6 + thick, RP = [], RI = [], hang = (x, down, out) => [x, nk.o[1] - nc*bottom + ns*at - down, nk.o[2] + ns*bottom + nc*at + out], ring = (down, R, r) => {
      const m = light ? 14 : 28, n = light ? 5 : 8, start = RP.length/3
      for (let i = 0; i < m; i++) for (let j = 0; j < n; j++) {
        const a = i/m*2*Math.PI, c = j/n*2*Math.PI, q = R + r*Math.cos(c)
        RP.push(...hang(q*Math.sin(a), down + q*Math.cos(a), .1 + r*Math.sin(c)).map(v => v*scale))
        const i1 = (i + 1) % m, j1 = (j + 1) % n
        RI.push(start + i*n + j, start + i1*n + j, start + i1*n + j1, start + i*n + j, start + i1*n + j1, start + i*n + j1)
      }
    }
    ring(.35, .55, .09)
    const start = RP.length/3, m = light ? 16 : 32
    const face = [[0, .07], [.85, .07], [.95, .03], [.95, -.03], [.85, -.07], [0, -.07]]
    for (let i = 0; i < m; i++) face.forEach(([r, h], j) => { const a = i/m*2*Math.PI; RP.push(...hang(r*Math.sin(a), 1.75 - r*Math.cos(a), .1 + h).map(v => v*scale)); if (j) { const n = (i + 1) % m, k = face.length; RI.push(start + i*k + j - 1, start + i*k + j, start + n*k + j, start + i*k + j - 1, start + n*k + j, start + n*k + j - 1) } })
    const rg = new BufferGeometry(), total = RP.length/3
    rg.setAttribute('position', new Float32BufferAttribute(RP, 3))
    rg.setAttribute('skinIndex', new Uint16BufferAttribute(Array.from({ length: total }, () => anchor.ids).flat(), 4))
    rg.setAttribute('skinWeight', new Uint8BufferAttribute(Array.from({ length: total }, () => anchor.bytes).flat(), 4, true))
    rg.setIndex(RI)
    rg.computeVertexNormals()
    const tag = new SkinnedMesh(rg, brass)
    tag.name = 'Tag'
    return [band, tag]
  }

  // Let the skin find how low each end can go.
  const { low, S0, H0 } = rig, v = new Vector3(), main = coatMesh.geometry.attributes, first = i => rig.order[main.skinIndex.getX(i)]
  const groups = { trunk: /Chest|Loin/, rear: /Hips|Thigh|Shin|Tail1/, head: /Head|Jaw/, ear: /Ear/, all: /^(?!Tail)/, whole: /./ }, members = Object.fromEntries(Object.entries(groups).map(([k, re]) => [k, Array.from({ length: main.position.count }, (_, i) => i).filter(i => re.test(first(i)))]))
  const lowest = group => { let least = Infinity; for (const i of members[group]) least = Math.min(least, coatMesh.getVertexPosition(i, v).y); return least/scale }
  Object.assign(low, { chest: S0.y - Math.min(...b.trunk.map(r => r[2])) + .5, hips: H0.y - b.trunk[1][2] + .5, sit: H0.y*.3, neck: 1.2 })
  const rests = long > 1 ? .45*(b.plush ?? 1)**2*(b.young ? .7 : 1) : .05*T // the hair lies between the skin and the ground
  for (let i = 0; i < 5; i++) {
    rig.pose({ hips: 0, chest: 0 })
    low.chest += rests - lowest('trunk')
    if (spent()) yield
    low.hips += rests - lowest('rear')
    if (spent()) yield
    rig.pose({ hips: 0, chest: 1 })
    low.sit += rests - lowest('rear')
    if (spent()) yield
  }
  let from = 0, to = 2.2
  for (let i = 0; i < 10; i++) { if (spent()) yield; low.neck = (from + to)/2; rig.pose({ hips: 0, chest: 0, look: 0 }); if (lowest('head') > .1) from = low.neck; else to = low.neck }
  if (b.ear.kind === 'hanging') for (let i = 0; i < 12 && lowest('ear') < .05; i++) { if (spent()) yield; low.ear += .12; rig.pose({ hips: 0, chest: 0, look: 0 }) }
  if (kind.lithe) for (let i = 0; i < 2; i++) {
    if (spent()) yield
    rig.pose({ hips: 0, chest: 0, curl: 1 })
    low.curl += rests - lowest('all')
    for (const way of ['climb', 'held']) { rig.pose({ hips: way === 'held' ? 0 : 1, [way]: 1 }); low[way] += rests + (long > 1 ? long : 0) - lowest('whole') }
  }
  const tuft = yield* tufts()
  root.add(tuft)
  root.children.splice(root.children.indexOf(skin) + 1, 0, root.children.pop())
  tuft.updateMatrixWorld(true)
  tuft.bind(rig.skeleton, coatMesh.bindMatrix)
  /** Long hairs that would run through the collar or its tag in one of the poses. */
  function* pierced() {
    const found = new Set(), hit = new Vector3(), ray = new Ray()
    const at = (mesh, count) => Array.from({ length: count }, (_, i) => mesh.getVertexPosition(i, new Vector3()))
    for (const way of Object.values(grounded)) {
      rig.pose(way)
      const close = new Box3()
      // The faces in short pieces, each with the ball around it.
      const pieces = ['Collar', 'Tag'].flatMap(name => {
        const mesh = root.getObjectByName(name), { index: { array }, attributes: { position: { count } } } = mesh.geometry, points = at(mesh, count)
        for (const p of points) close.expandByPoint(p)
        return Array.from({ length: Math.ceil(array.length/30) }, (_, i) => { const corners = [...array.subarray(30*i, 30*i + 30)].map(k => points[k]); return { corners, ball: new Sphere().setFromPoints(corners) } })
      })
      close.expandByScalar(5*Math.sqrt(T)*scale)
      const crosses = (a, b) => {
        const l = a.distanceTo(b)
        if (l < 1e-7) return false
        ray.set(a, b.clone().sub(a).divideScalar(l))
        for (const { corners, ball } of pieces) if (ball.center.distanceTo(a) < l + ball.radius) {
          for (let f = 0; f < corners.length; f += 3) if (ray.intersectTriangle(corners[f], corners[f + 1], corners[f + 2], false, hit) && hit.distanceTo(a) < l) return true
        }
        return false
      }
      // The neck, and also the tail where it curls over the back.
      for (let i = 0; i < hairs; i++) {
        if (spent()) yield
        if (found.has(i) || !close.containsPoint(tuft.getVertexPosition(3*i, v))) continue
        const [a, b, tip] = [0, 1, 2].map(k => tuft.getVertexPosition(3*i + k, new Vector3()))
        if (crosses(a, tip) || crosses(b, tip) || crosses(a.lerp(b, .5), tip)) found.add(i)
      }
    }
    return found
  }
  // Flatten hairs that would stick into the ground in one of the poses, and leave out the few that still do.
  const hairs = tuft.geometry.attributes.position.count/3, strand = tuft.geometry.attributes.position, upright = tuft.geometry.attributes.normal
  function* below(among) {
    const found = new Set()
    for (const way of Object.values(grounded)) {
      rig.pose(way)
      for (const i of among) {
        if (spent()) yield
        if (!found.has(i)) for (let k = 0; k < 3; k++) if (tuft.getVertexPosition(3*i + k, v).y < .0002) { found.add(i); break }
      }
    }
    return found
  }
  let buried = yield* below(Array.from({ length: hairs }, (_, i) => i))
  for (const keep of [.35, 0]) {
    for (const i of buried) {
      const middle = [0, 1, 2].map(a => (strand.array[9*i + a] + strand.array[9*i + 3 + a])/2), n = [0, 1, 2].map(a => upright.array[9*i + a]), out = [0, 1, 2].map(a => strand.array[9*i + 6 + a] - middle[a])
      const lift = out.reduce((s, q, a) => s + q*n[a], 0)
      for (let a = 0; a < 3; a++) strand.array[9*i + 6 + a] = middle[a] + (out[a] - n[a]*lift*(1 - keep))*(keep ? .85 : .6)
    }
    buried = yield* below(buried)
  }
  if (long > 1) for (let i = 0; i < hairs; i++) {
    if (spent()) yield
    if (inside(...[6, 7, 8].map(a => strand.array[9*i + a]/scale)) < -.1) buried.add(i)
  }
  if (long > 1 && worn) for (const i of yield* pierced()) buried.add(i)
  const kept = Array.from({ length: hairs }, (_, i) => i).filter(i => !buried.has(i))
  for (const [name, { array, itemSize, normalized }] of Object.entries(tuft.geometry.attributes)) {
    const out = new array.constructor(kept.length*3*itemSize)
    kept.forEach((i, n) => out.set(array.subarray(3*i*itemSize, 3*(i + 1)*itemSize), 3*n*itemSize))
    tuft.geometry.setAttribute(name, new BufferAttribute(out, itemSize, normalized))
  }
  tuft.geometry.setIndex(null)
  // Any pose stays inside this box, so a moving animal is never culled or missed by a ray.
  const reach = 1.15*Math.max(frame.on([0, 0, frame.zz(19)])[2], b.tail.length - b.tail.base[1])*scale, box = new Box3(new Vector3(-reach, -.1*reach, -reach), new Vector3(reach, kind.lithe ? 4*b.withers*scale : 1.5*Math.max(reach, b.withers*scale), reach))
  root.traverse(m => { if (m.isSkinnedMesh) { m.boundingBox = box.clone(); m.boundingSphere = box.getBoundingSphere(new Sphere()) } })

  const chosen = { ...poses[pose], jaw: mouth }, withers = b.withers*scale
  rig.pose(chosen)
  // The last hundredths of a millimetre.
  let floor = Infinity
  root.updateMatrixWorld(true)
  const touching = []
  root.traverse(m => { if (m.isMesh && /Skin|Coat|Fur|Claws/.test(m.name)) touching.push(m) })
  for (const m of touching) {
    if (spent()) yield
    floor = Math.min(floor, lowestOf(m))
  }
  // What hangs or climbs is lifted by itself, so that the other poses stay on the ground.
  low[chosen.climb ? 'climb' : chosen.held ? 'held' : 'floor'] += (chosen.climb || chosen.held ? -1 : 1)*floor/scale
  rig.pose(chosen)
  if (!kept.length) tuft.removeFromParent()
  if (far || o.meshes === 'merged') yield* mergeParts(root, coatMesh, far ? 'Coat' : kind.name + ' parts', spent, far)
  const meshes = []
  root.traverse(m => { if (m.isMesh) meshes.push(m) })
  let bounds
  const moves = kind.lithe ? { ...resting, ...lithe } : resting
  root.userData = { breed, ...o.age && { age: o.age }, coat: look, withers }
  const setPose = (next = {}) => {
    for (const [key, value] of Object.entries(next)) {
      if (!Object.hasOwn(moves, key)) throw RangeError('Unknown movement: ' + key)
      if (!Number.isFinite(value)) throw RangeError('Expected a number for ' + key)
    }
    const { breath = 0, travel = 0 } = next
    rig.pose({ ...chosen, ...next, breath: breath/scale, travel: travel/scale })
  }
  if (o.motions === 'all') {
    // Each motion starts from a standing animal, whatever pose it is made in.
    for (const [name, [seconds, state]] of Object.entries(kind.motions)) {
      const frames = Math.max(22, Math.round('strides' in state(0) ? 24 : 12*seconds)), times = [], turns = rig.order.map(() => []), places = []
      for (let f = 0; f <= frames; f++) {
        if (spent()) yield
        setPose({ ...moves, ...state(f/frames) })
        times.push(f/frames*seconds)
        rig.joints.Hips.position.toArray(places, 3*f)
        rig.order.forEach((bone, i) => {
          const q = rig.joints[bone].quaternion, k = 4*(f - 1), last = turns[i]
          // The short way round from the frame before.
          const sign = f && q.x*last[k] + q.y*last[k + 1] + q.z*last[k + 2] + q.w*last[k + 3] < 0 ? -1 : 1
          last.push(q.x*sign, q.y*sign, q.z*sign, q.w*sign)
        })
      }
      // A bone that keeps still needs one key.
      const tracks = rig.order.map((bone, i) => { const moved = turns[i].some((v, k) => Math.abs(v - turns[i][k % 4]) > 1e-5); return new QuaternionKeyframeTrack(bone + '.quaternion', moved ? times : [0], moved ? turns[i] : turns[i].slice(0, 4)) })
      root.animations.push(new AnimationClip(name, seconds, [new VectorKeyframeTrack('Hips.position', times, places), ...tracks]))
    }
    setPose()
  }
  // The tip of the nose, measured on the skin, so that two animals can touch noses.
  let tip = 0
  for (let i = 0; i < count; i++) if (owner[i] === 'nose' && position[3*i + 2] > (tip ? tip[2] : -Infinity)) tip = [0, position[3*i + 1], position[3*i + 2]]
  tip = (tip ? new Vector3(...tip).sub(rig.rest.Head) : new Vector3()).multiplyScalar(scale)
  return { root, joints: rig.joints, withers, nose: (out = new Vector3()) => { rig.joints.Head.updateWorldMatrix(true, false); return rig.joints.Head.localToWorld(out.copy(tip)) }, box(out = new Box3()) {
    bounds ??= boundsOf(root, rig.skeleton, meshes)
    return bounds(out)
  }, setPose, ...kind.lithe && { stride: (run = 0) => mix(paces.walk, paces.run, run)*withers } }
}
/** Linear colours as bytes with room for the dark ones: glTF reads COLOR_0 as linear. */
function colour(list) {
  const out = new Uint8Array(list.length/3*4)
  for (let i = 0; i < list.length/3; i++) { for (let k = 0; k < 3; k++) out[4*i + k] = Math.round(list[3*i + k]*255); out[4*i + 3] = 255 }
  return out
}
