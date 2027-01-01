import { Bone, BufferAttribute, BufferGeometry, Color, Matrix4, Ray, SkinnedMesh, Triangle, Vector3 } from 'three'
import { hatOnHeadSteps } from './hats.js'
import { drain, never } from './steps.js'

// A head of the host's own on a figure from people.js. Everything that hangs on the figure's head goes, the host's
// is bound to the same skeleton, and the two necks run into each other, so no gap or edge shows however it turns.

const { abs, hypot, max, min, round } = Math
const smooth = (from, to, x) => { const k = min(1, max(0, (x - from)/(to - from))); return k*k*(3 - 2*k) }
const whole = ['Eyes', 'Lashes', 'Mouth', 'Bristles', 'Hair']

/** Where a host's head sits and how the necks join, in metres. Heights are down from its eyes. */
export const headFit = {
  up: .042,               // Its eyes over the joint of the head.
  ahead: .037,            // Its middle before the joint of the neck.
  turns: [.07, .122],     // Its skin goes over from the head's turn to the neck's between these.
  hangs: [.015, .042],    // What lies this far before its middle is chin and beard, and turns with the head.
  onto: [.084, .116],     // Its neck comes down onto the body's between these,
  below: .004,            // and in under that one's skin at its end.
  into: { under: .1, radius: .046, ahead: .025 } // The body's neck goes on up into it, to a ring this far down and this wide, so far before the joint.
}

/** How much of the skin at a place of the head turns with it. The rest turns with the neck. */
export const headShare = (y, z, { turns, hangs } = headFit) => max(1 - smooth(turns[0], turns[1], -y), smooth(hangs[0], hangs[1], z))

/** Every list of numbers per vertex: attributes and the targets of live expressions. */
const listsOf = ({ attributes, morphAttributes }) => [...Object.values(attributes), ...Object.values(morphAttributes).flat()]

/**
 * The skin of the body's neck round its axis, as built: where a ray from the axis meets it, its normal there and the bones it follows.
 * Of the skin that stays: where the old chin was, the throat below it counts.
 */
function neckSkin({ geometry }, [from, count], { gone }, eyes, axis) {
  const { position, normal, skinIndex, skinWeight } = geometry.attributes, index = geometry.index, triangles = []
  for (let t = 0; t < index.count; t += 3) {
    const corners = [0, 1, 2].map(k => index.getX(t + k))
    if (corners[0] < from || corners[0] >= from + count || corners.some(i => gone[i])) continue
    const ys = corners.map(i => position.getY(i) - eyes)
    if (max(...ys) > -.17 && min(...ys) < -.06) triangles.push({ corners, shape: new Triangle(...corners.map(i => new Vector3().fromBufferAttribute(position, i))) })
  }
  const ray = new Ray(), hit = new Vector3(), by = new Vector3(), one = new Vector3()
  return (x, y, z) => {
    ray.direction.set(x, 0, z - axis).normalize()
    let nearest, radius = Infinity
    for (let down = 0; down < .07 && !nearest; down += .004) {
      ray.origin.set(0, y - down, axis)
      for (const triangle of triangles) {
        const { a, b, c } = triangle.shape
        if (!ray.intersectTriangle(a, b, c, false, hit)) continue
        const away = hit.distanceTo(ray.origin)
        if (away < radius && away > .02) { radius = away; nearest = triangle; triangle.shape.getBarycoord(hit, by) }
      }
    }
    if (!nearest || radius > .09) return
    const facing = new Vector3(), bones = new Map()
    by.toArray().forEach((share, k) => {
      const i = nearest.corners[k]
      facing.addScaledVector(one.fromBufferAttribute(normal, i), share)
      for (let n = 0; n < 4; n++) { const bone = skinIndex.getComponent(i, n); bones.set(bone, (bones.get(bone) ?? 0) + share*skinWeight.getComponent(i, n)) }
    })
    return { radius, facing: facing.normalize(), bones }
  }
}

/** Leaves out of a mesh what hangs on the head: the parts in `whole`, and every triangle with a corner that mostly follows it. */
function behead(mesh, onHead) {
  const { geometry, userData: { parts } } = mesh, { position, skinIndex, skinWeight } = geometry.attributes, gone = new Uint8Array(position.count)
  for (const name of whole) if (parts?.[name]) gone.fill(1, parts[name][0], parts[name][0] + parts[name][1])
  for (let i = 0; i < position.count; i++) {
    let share = 0
    for (let n = 0; n < 4; n++) if (onHead.has(skinIndex.getComponent(i, n))) share += skinWeight.getComponent(i, n)
    if (share > .5) gone[i] = 1
  }
  const { array } = geometry.index, kept = []
  for (let t = 0; t < array.length; t += 3) if (!gone[array[t]] && !gone[array[t+1]] && !gone[array[t+2]]) kept.push(array[t], array[t+1], array[t+2])
  return { gone, kept }
}

/** Leads the neck from where it was cut up into the host's: a ring of new skin, laid in the places of the old face's. */
function leadNeck(mesh, [from, count], { gone, kept }, eyes, middle, neck, fit, headAt, neckAt) {
  const { geometry } = mesh, { position, normal, skinIndex, skinWeight } = geometry.attributes, { array } = geometry.index
  const skin = i => i >= from && i < from + count, lists = listsOf(geometry), { under, radius, ahead } = fit.into, axis = neck.z + ahead
  // By place, as a vertex on a seam is there twice.
  const place = i => [position.getX(i), position.getY(i), position.getZ(i)].map(v => round(1e5*v)).join(), cut = new Set()
  for (let t = 0; t < array.length; t += 3) {
    const corners = [array[t], array[t+1], array[t+2]]
    if (skin(corners[0]) && corners.some(i => gone[i])) corners.forEach((i, k) => { const next = corners[(k+1) % 3]; if (!gone[i] && !gone[next]) cut.add(place(i) + ' ' + place(next)) })
  }
  const led = new Map(), used = new Set(kept)
  let spare = from
  const lead = i => {
    if (led.has(i)) return led.get(i)
    while (used.has(spare)) spare++
    if (!skin(spare)) throw Error('No room for the new neck')
    const to = spare++, x = position.getX(i), y = position.getY(i), z = position.getZ(i) - axis, r = hypot(x, z) || 1
    for (const { array, itemSize } of lists) array.copyWithin(to*itemSize, i*itemSize, (i+1)*itemSize)
    const high = max(eyes - under, y + .005), share = headShare(high - eyes, axis + z/r*radius - middle, fit)
    position.setXYZ(to, x/r*radius, high, axis + z/r*radius)
    normal.setXYZ(to, x/r, 0, z/r)
    skinIndex.setXYZW(to, headAt, neckAt, 0, 0)
    skinWeight.setXYZW(to, share, 1 - share, 0, 0)
    led.set(i, to)
    return to
  }
  for (let t = 0, all = kept.length; t < all; t += 3) for (let k = 0; k < 3; k++) {
    const a = kept[t+k], b = kept[t + (k+1) % 3]
    // The triangle that went ran along this edge the other way.
    if (skin(a) && position.getY(a) > eyes - .2 && cut.has(place(b) + ' ' + place(a))) kept.push(b, a, lead(a), b, lead(a), lead(b))
  }
  // What is left of it over where the host's comes down lies inside that one.
  for (const i of new Set(kept)) {
    const x = position.getX(i), z = position.getZ(i) - axis, r = hypot(x, z), over = position.getY(i) - eyes + fit.onto[1]
    if (!skin(i) || over <= 0 || over > .06 || r > .09 || r <= radius) continue
    const k = 1 - min(r - radius, .35*over)/r
    position.setXYZ(i, x*k, position.getY(i), axis + z*k)
  }
  for (const list of lists) list.needsUpdate = true
}

function check(head, { surface, scale, fit, tint }) {
  const at = head?.geometry?.attributes?.position, normal = head?.geometry?.attributes?.normal
  if (!at || !normal || !head.geometry.index) throw RangeError('Expected a head as a mesh with an index and normals')
  if (surface.length !== 2 || !surface.every(Number.isInteger) || surface[0] < 0 || surface[1] > at.count || surface[0] >= surface[1]) throw RangeError('Expected surface as the first vertex of its skin and the one after the last')
  if (scale.length !== 3 || !scale.every(v => Number.isFinite(v) && abs(v) >= .5 && abs(v) <= 2) || scale[1] < 0 || scale[2] < 0) throw RangeError('Expected scale as three numbers from 0.5 to 2, with the first below 0 for a mirrored head')
  for (const [key, value] of Object.entries(fit)) {
    if (!Object.hasOwn(headFit, key)) throw RangeError('Unknown fit: ' + key)
    const like = headFit[key], sound = Array.isArray(like) ? value?.length === 2 && value.every(Number.isFinite) && value[0] < value[1] : typeof like === 'number' ? Number.isFinite(value) : Object.entries(value ?? {}).every(([k, v]) => Object.hasOwn(like, k) && Number.isFinite(v))
    if (!sound) throw RangeError('Check fit ' + key)
  }
  if (tint) new Color(tint)
}

/** wearHead in short steps, for a host that shares the frame with other work. It yields wherever `spent()` is true. */
export function* wearHeadSteps(root, head, { surface = [0, head?.geometry?.attributes?.position?.count], scale = [1, 1, 1], tint, hat, fit: changes = {} } = {}, spent = never) {
  check(head, { surface, scale, fit: changes, tint })
  const meshes = []
  root.traverse(node => { if (node.isSkinnedMesh) meshes.push(node) })
  const mesh = meshes.find(({ name }) => name === 'Figure') ?? meshes.find(({ name }) => name === 'Skin'), skeleton = mesh?.skeleton
  const at = name => skeleton ? skeleton.bones.findIndex(bone => bone.name === name) : -1, headAt = at('head'), neckAt = at('neck')
  if (headAt < 0 || neckAt < 0) throw RangeError('A head of your own needs a figure with a skeleton')
  const fitted = hat == null ? null : yield* hatOnHeadSteps(head.geometry, { surface, scale, hat }, spent)
  const fit = { ...headFit, ...changes, into: { ...headFit.into, ...changes.into } }, range = mesh.userData.parts?.Skin ?? [0, mesh.geometry.attributes.position.count]
  const rest = i => new Vector3().setFromMatrixPosition(skeleton.boneInverses[i].clone().invert()), neck = rest(neckAt), eyes = rest(headAt).y + fit.up, middle = neck.z + fit.ahead, axis = neck.z + fit.into.ahead
  // Everything that hangs on the head: its own bone and those below it.
  const onHead = new Set()
  skeleton.bones[headAt].traverse(bone => { const i = skeleton.bones.indexOf(bone); if (i >= 0) onHead.add(i) })
  const own = behead(mesh, onHead), around = neckSkin(mesh, range, own, eyes, axis)
  if (spent()) yield
  for (const piece of meshes) {
    if (piece !== mesh && whole.includes(piece.name)) { piece.removeFromParent(); piece.geometry.dispose(); continue }
    const left = piece === mesh ? own : behead(piece, onHead)
    if (piece === mesh) leadNeck(mesh, range, left, eyes, middle, neck, fit, headAt, neckAt)
    piece.geometry.setIndex(left.kept)
    if (!left.kept.length) { piece.removeFromParent(); piece.geometry.dispose() }
    if (spent()) yield
  }
  if (tint) {
    // The body's skin takes the head's colour: `tint` is how much of each light it keeps.
    const by = new Color(tint), { color } = mesh.geometry.attributes
    if (color) { for (let i = range[0]; i < range[0] + range[1]; i++) color.setXYZ(i, color.getX(i)*by.r, color.getY(i)*by.g, color.getZ(i)*by.b); color.needsUpdate = true }
    else mesh.material.color.multiply(by)
  }

  const place = new Matrix4().makeScale(...scale).setPosition(0, eyes, middle), back = place.clone().invert()
  const { normal } = head.geometry.attributes, position = fitted?.position ?? head.geometry.attributes.position, indices = new Uint16Array(4*position.count), weights = new Float32Array(4*position.count)
  const laid = new Float32Array(3*position.count), faces = new Float32Array(3*position.count), p = new Vector3(), way = new Vector3(), { onto, hangs, below } = fit
  for (let i = 0; i < position.count; i++) {
    if (!(i & 63) && spent()) yield
    p.fromBufferAttribute(position, i).toArray(laid, 3*i)
    way.fromBufferAttribute(normal, i).toArray(faces, 3*i)
    const y = p.y*scale[1], z = p.z*scale[2], share = headShare(y, z, fit)
    indices.set([headAt, neckAt], 4*i)
    weights.set([share, 1 - share], 4*i)
    const on = i >= surface[0] && i < surface[1] ? smooth(...onto, -y)*(1 - smooth(...hangs, z)) : 0
    p.applyMatrix4(place)
    const skin = on && around(p.x, p.y, p.z)
    if (!skin) continue
    const r = hypot(p.x, p.z - axis), to = skin.radius - below*smooth(onto[1] - .006, onto[1] + .01, -y), k = (r + (to - r)*on)/r
    p.set(p.x*k, p.y, axis + (p.z - axis)*k).applyMatrix4(back).toArray(laid, 3*i)
    // Normals in the head's own frame, which may be stretched or mirrored: the transpose of the way there.
    skin.facing.set(skin.facing.x*scale[0], skin.facing.y*scale[1], skin.facing.z*scale[2]).normalize()
    way.lerp(skin.facing, on).normalize().toArray(faces, 3*i)
    const { bones } = skin
    for (const [bone, weight] of bones) bones.set(bone, weight*on)
    for (const [bone, weight] of [[headAt, share], [neckAt, 1 - share]]) bones.set(bone, (bones.get(bone) ?? 0) + weight*(1 - on))
    const most = [...bones].sort((a, b) => b[1] - a[1]).slice(0, 4), all = most.reduce((sum, [, weight]) => sum + weight, 0)
    most.forEach(([bone, weight], n) => { indices[4*i + n] = bone; weights[4*i + n] = weight/all })
  }
  // The host's own geometry but for where its neck ends. The rest is shared, not copied.
  const geometry = new BufferGeometry().setIndex(head.geometry.index)
  for (const [name, attribute] of Object.entries(head.geometry.attributes)) geometry.setAttribute(name, attribute)
  for (const [name, data, size] of [['position', laid, 3], ['normal', faces, 3], ['skinIndex', indices, 4], ['skinWeight', weights, 4]]) geometry.setAttribute(name, new BufferAttribute(data, size))
  if (fitted?.color) geometry.setAttribute('color', fitted.color)
  Object.assign(geometry.morphAttributes, head.geometry.morphAttributes)
  geometry.morphTargetsRelative = head.geometry.morphTargetsRelative
  for (const { start, count, materialIndex } of head.geometry.groups) geometry.addGroup(start, count, materialIndex)
  const worn = new SkinnedMesh(geometry, head.material)
  worn.name = 'Host head'
  worn.frustumCulled = mesh.frustumCulled
  if (head.morphTargetInfluences) { worn.morphTargetInfluences = head.morphTargetInfluences; worn.morphTargetDictionary = head.morphTargetDictionary }
  // Mirrored itself too, or three would draw its inside.
  worn.applyMatrix4(place)
  worn.bind(skeleton, place)
  mesh.parent.add(worn)
  const frame = new Bone()
  frame.name = 'Host head frame'
  frame.applyMatrix4(new Matrix4().copy(skeleton.boneInverses[headAt]).multiply(place))
  skeleton.bones[headAt].add(frame)
  if (fitted) frame.add(fitted.hat)
  return { mesh: worn, frame, place, ...fitted && { hat: fitted.hat }, remove() {
    fitted?.remove()
    worn.removeFromParent()
    frame.removeFromParent()
    geometry.dispose()
  } }
}

/**
 * Puts `head`, a mesh of the host's own, on a figure with a skeleton in place of its own head. Its geometry is in metres:
 * +Y up, +Z ahead, its eyes at y = 0, with a neck that reaches at least 0.12 below them. The geometry is left as it is, and its material,
 * live expressions and influences are shared with what is drawn.
 * `surface` is the run of vertices that are skin, `scale` stretches it (the first number below 0 mirrors it), `tint` colours the body's skin and `fit` changes headFit.
 * Gives { mesh, frame, place, remove }: what hangs on the head goes in `frame`, and `place` takes the head's frame to the figure's as it was built.
 */
export const wearHead = (root, head, options) => drain(wearHeadSteps(root, head, options))
