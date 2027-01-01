export type Point = [number, number, number]
export interface Face { group: string; ids: number[] }
/** MakeHuman's `base.obj`: decimetres, y up, the face toward +z. */
export interface BaseMesh { vertices: Point[]; faces: Face[] }
/** A `.target`: sparse offsets, `[vertex, x, y, z]`. */
export type Target = [number, number, number, number][]

/** Vertices and faces (by `g` group) of a Wavefront file; normals and UVs are not read. */
export function parseObj(text: string): BaseMesh {
  const vertices: Point[] = [], faces: Face[] = []
  let group = ''
  for (const line of text.split('\n')) {
    if (line.startsWith('v ')) {
      const [, x, y, z] = line.trim().split(/\s+/)
      vertices.push([Number(x), Number(y), Number(z)])
    } else if (line.startsWith('g ')) group = line.slice(2).trim()
    else if (line.startsWith('f ')) {
      faces.push({ group, ids: line.slice(2).trim().split(/\s+/).map(corner => parseInt(corner.split('/')[0], 10) - 1) })
    }
  }
  return { vertices, faces }
}

export function parseTarget(text: string): Target {
  const out: Target = []
  for (const line of text.split('\n')) {
    if (!line.trim() || line.startsWith('#')) continue
    const [i, x, y, z] = line.trim().split(/\s+/).map(Number)
    if (Number.isFinite(z)) out.push([i, x, y, z])
  }
  return out
}

/** MakeHuman's macro variables, 0–1 each; `ethnic` sums to 1. */
export interface Profile {
  male: boolean
  age: number
  muscle: number
  weight: number
  height: number
  ethnic: { african: number; asian: number; caucasian: number }
}

/** The age variable for an adult of `years`: 0.5 is 25, 1 is 90. Anyone younger gets the body of 25; children have `childAgeOf`. */
export const ageOf = (years: number) => Math.min(1, 0.5 + Math.max(0, years - 25) / 130)

/**
 * The age variable for a child of 4–14 years. The source has a small child, a
 * child and a young adult. Measured by how many head heights go in the whole
 * height, and by the legs, they are about 2, 9 and 25 years old: 0, 0.25 and 0.5.
 * At 14 the body is still mostly the child's, with a head 7 to 8 % larger than
 * measured children's, since more of the adult would also bring an adult's
 * build. Scale it to the height wanted: the mix's own does not follow a growth curve.
 */
export function childAgeOf(years: number) {
  if (!(years >= 4 && years <= 14)) throw new RangeError('A child is 4 to 14 years old, not ' + years)
  return years < 9 ? (years - 2) / 28 : 0.25 + (years - 9) / 64
}

/** A variable's shares of the targets round it: `min` below a half, `max` above, the rest `average`. */
export function around(value: number) {
  return { max: Math.max(0, 2 * value - 1), min: Math.max(0, 1 - 2 * value), average: 1 - Math.abs(2 * value - 1) }
}

/**
 * MakeHuman's macro model: which `macrodetails` targets a profile mixes, and
 * how much of each. Gender and age pick the ethnic targets; with muscle and
 * weight they pick the `universal` ones; with those and height, the `height`
 * ones (the average height has no target). Weights at zero are left out, so
 * the script fetches only the targets a profile needs.
 */
export function macroWeights(profile: Profile): Map<string, number> {
  const out = new Map<string, number>()
  const add = (name: string, weight: number) => { if (weight > 1e-6) out.set(name, (out.get(name) ?? 0) + weight) }
  const old = Math.max(0, 2 * profile.age - 1)
  // Below 25 years: from the small child at 0 over the child at 0.25 to the young adult at 0.5.
  const early = Math.min(2, Math.max(0, 4 * profile.age)), baby = Math.max(0, 1 - early), grown = Math.max(0, early - 1)
  const ages = { baby, child: 1 - baby - grown, young: grown - old, old }
  const gender = profile.male ? 'male' : 'female'
  const muscle = around(profile.muscle), weight = around(profile.weight), height = around(profile.height)
  const parts = <T extends { max: number; min: number; average: number }>(v: T, unit: string) =>
    [[`max${unit}`, v.max], [`min${unit}`, v.min], [`average${unit}`, v.average]] as const
  for (const [age, a] of Object.entries(ages)) {
    for (const [ethnic, e] of Object.entries(profile.ethnic)) add(`${ethnic}-${gender}-${age}`, e * a)
    for (const [m, mw] of parts(muscle, 'muscle')) for (const [w, ww] of parts(weight, 'weight')) {
      add(`universal-${gender}-${age}-${m}-${w}`, a * mw * ww)
      add(`height/${gender}-${age}-${m}-${w}-maxheight`, a * mw * ww * height.max)
      add(`height/${gender}-${age}-${m}-${w}-minheight`, a * mw * ww * height.min)
    }
  }
  return out
}

/** The base's vertices moved by each weighted target. */
export function mix(vertices: readonly Point[], weights: ReadonlyMap<string, number>, target: (name: string) => Target): Point[] {
  const out = vertices.map(v => [...v] as Point)
  // In name order, so the sum's rounding (and the files) never depend on a Map's history.
  for (const name of [...weights.keys()].sort()) {
    const weight = weights.get(name)!
    for (const [i, x, y, z] of target(name)) {
      out[i][0] += weight * x
      out[i][1] += weight * y
      out[i][2] += weight * z
    }
  }
  return out
}

/**
 * Offline builder for one base and target set. Loader and cache keys are paths
 * below targets/ without .target, including macrodetails/ for body targets.
 * Each call returns fresh positions in the base's units and original order.
 * Use base.faces and the original skeleton and weights with them directly.
 */
export function humanBuilder(base: BaseMesh, loadTarget: (path: string) => Target | Promise<Target>, cache = new Map<string, Target>()) {
  const pending = new Map<string, Promise<Target>>()
  async function load(path: string) {
    if (path.split('/').some(part => !/^[a-zA-Z0-9_-][a-zA-Z0-9_.-]*$/.test(part))) throw RangeError('Invalid target path: ' + path)
    if (cache.has(path)) return
    let request = pending.get(path)
    if (!request) {
      request = Promise.resolve(loadTarget(path))
      pending.set(path, request)
    }
    try {
      cache.set(path, await request)
    } finally {
      pending.delete(path)
    }
  }

  return async (profile: Profile, details: Readonly<Record<string, number>> = {}): Promise<Point[]> => {
    const macro = macroWeights(profile)
    const extra = new Map<string, number>()
    for (const [path, weight] of Object.entries(details)) {
      if (!Number.isFinite(weight)) throw RangeError('Invalid detail weight: ' + path)
      if (weight !== 0) extra.set(path, weight)
    }
    for (const name of macro.keys()) await load('macrodetails/' + name)
    const body = mix(base.vertices, macro, name => cache.get('macrodetails/' + name)!)
    if (!extra.size) return body
    for (const path of extra.keys()) await load(path)
    return mix(body, extra, path => cache.get(path)!)
  }
}

export const idsOf = (faces: readonly Face[]) => [...new Set(faces.flatMap(f => f.ids))]

/** How tall (cm) the vertices `ids` stand. */
export function heightCm(vertices: readonly Point[], ids: readonly number[]) {
  let low = Infinity, high = -Infinity
  for (const i of ids) { low = Math.min(low, vertices[i][1]); high = Math.max(high, vertices[i][1]) }
  return (high - low) * 10
}

/** The height variable at which `tall(height)` (cm, rising with it) reaches `cm`, by bisection. */
export function solveHeight(cm: number, tall: (height: number) => number) {
  let low = 0, high = 1
  for (let step = 0; step < 20; step++) {
    const middle = (low + high) / 2
    if (tall(middle) < cm) low = middle; else high = middle
  }
  return (low + high) / 2
}

/** An eye from its helper sphere: its centre, its radius (half its height) and its foremost point. */
export function eyeOf(vertices: readonly Point[], ids: readonly number[]) {
  const centre: Point = [0, 0, 0]
  let low = Infinity, high = -Infinity, front = -Infinity
  for (const i of ids) {
    for (let k = 0; k < 3; k++) centre[k] += vertices[i][k] / ids.length
    low = Math.min(low, vertices[i][1]); high = Math.max(high, vertices[i][1]); front = Math.max(front, vertices[i][2])
  }
  return { centre, radius: (high - low) / 2, front }
}

export interface HeadCut {
  /** How far below the eyes (dm) the cut takes faces from, and how far out to the side. */
  below: number
  halfWidth: number
  /** Where the neck is ended flat (dm below the eyes): the collar takes over there. */
  neckEnd: number
}
/** The spike's cut: deep enough to reach under the flat end at the collar. */
export const HEAD_CUT: HeadCut = { below: 2.1, halfWidth: 1.3, neckEnd: 1.38 }

export interface Mesh {
  positions: Float32Array
  index: Uint32Array
  /** a body's per-vertex bytes (`PEOPLE_MESH_ATTRIBUTES`), carried through `thin`. */
  regions?: Uint8Array
  reach?: Uint8Array
  /** a hand's per-vertex finger thinness. */
  thin?: Uint8Array
  /** the bartender's hand: which digit carries each vertex, and how much each of the thumb's three bones does. */
  digit?: Uint8Array
  thumb?: Uint8Array
  thumbMiddle?: Uint8Array
  thumbTip?: Uint8Array
}

/**
 * The head and the top of the neck as triangles, in the head's own frame:
 * metres, the origin midway between the eye centres. Every body face wholly
 * inside the cut is taken, only the largest connected piece kept (the cut
 * leaves shoulder scraps), the neck's ragged end is flattened onto
 * `neckEnd`, and what that collapses is dropped.
 *
 * `decide` is the person whose shape decides WHICH faces are taken
 * (by default this one). A morph of a head is cut as its base head is, so
 * both have the same vertices and triangles in the same order, and the
 * difference between them is a list of offsets.
 */
export function cutHead(vertices: readonly Point[], body: readonly Face[], eyes: { l: { centre: Point }; r: { centre: Point } }, cut: HeadCut = HEAD_CUT,
  decide: { vertices: readonly Point[]; eyes: { l: { centre: Point }; r: { centre: Point } } } = { vertices, eyes }): Mesh {
  const middle = (of: { l: { centre: Point }; r: { centre: Point } }): Point => [0, 1, 2].map(k => (of.l.centre[k] + of.r.centre[k]) / 2) as Point
  const origin = middle(eyes), deciding = middle(decide.eyes)
  const inside = (i: number) => decide.vertices[i][1] > deciding[1] - cut.below && Math.abs(decide.vertices[i][0] - deciding[0]) < cut.halfWidth
  const kept = body.filter(f => f.ids.every(inside))
  const parent = new Map<number, number>()
  const find = (i: number): number => {
    let root = i
    while (parent.get(root) !== root) root = parent.get(root)!
    while (parent.get(i) !== root) { const next = parent.get(i)!; parent.set(i, root); i = next }
    return root
  }
  for (const f of kept) for (const i of f.ids) if (!parent.has(i)) parent.set(i, i)
  for (const f of kept) for (let k = 1; k < f.ids.length; k++) parent.set(find(f.ids[k]), find(f.ids[0]))
  const sizes = new Map<number, number>()
  for (const i of parent.keys()) sizes.set(find(i), (sizes.get(find(i)) ?? 0) + 1)
  // The largest piece; the lowest root on a tie, so the choice is stable.
  let main = -1, most = 0
  for (const [root, size] of [...sizes.entries()].sort((a, b) => a[0] - b[0])) if (size > most) { main = root; most = size }
  const place = (i: number): Point => {
    const [x, y, z] = vertices[i]
    return [(x - origin[0]) / 10, Math.max(y - origin[1], -cut.neckEnd) / 10, (z - origin[2]) / 10]
  }
  const remap = new Map<number, number>(), positions: number[] = [], index: number[] = []
  const take = (i: number) => {
    let n = remap.get(i)
    if (n === undefined) { n = remap.size; remap.set(i, n); positions.push(...place(i)) }
    return n
  }
  const flat = (ids: readonly number[]) => ids.every(i => decide.vertices[i][1] - deciding[1] <= -cut.neckEnd)
  for (const f of kept) {
    if (find(f.ids[0]) !== main) continue
    for (const corner of triangles(f.ids)) if (!flat(corner)) index.push(take(corner[0]), take(corner[1]), take(corner[2]))
  }
  return { positions: Float32Array.from(positions), index: Uint32Array.from(index) }
}

/**
 * The face's profile: for each height from `from` down to `to` (metres,
 * `step` apart), the foremost z of the surface on the midline (x = 0), by a
 * ray straight in from the front. NaN where the ray meets nothing.
 */
export function frontProfile({ positions, index }: Mesh, from: number, to: number, step: number) {
  const heights: number[] = [], depths: number[] = []
  for (let y = from; y >= to; y -= step) {
    let front = NaN
    for (let t = 0; t < index.length; t += 3) {
      const a = 3 * index[t], b = 3 * index[t + 1], c = 3 * index[t + 2]
      const ax = positions[a], ay = positions[a + 1], bx = positions[b], by = positions[b + 1], cx = positions[c], cy = positions[c + 1]
      if (Math.min(ax, bx, cx) > 0 || Math.max(ax, bx, cx) < 0 || Math.min(ay, by, cy) > y || Math.max(ay, by, cy) < y) continue
      // Barycentric weights of (0, y) in the triangle's front view.
      const det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
      if (Math.abs(det) < 1e-14) continue
      const u = ((by - cy) * (0 - cx) + (cx - bx) * (y - cy)) / det, v = ((cy - ay) * (0 - cx) + (ax - cx) * (y - cy)) / det
      const w = 1 - u - v
      if (u < -1e-9 || v < -1e-9 || w < -1e-9) continue
      const z = u * positions[a + 2] + v * positions[b + 2] + w * positions[c + 2]
      if (!(z <= front)) front = z
    }
    heights.push(y)
    depths.push(front)
  }
  return { heights, depths }
}

/** Where a chin ends: the profile falls back this far (metres) behind the chin's front within a few millimetres. */
const UNDER_CHIN = 0.015

/**
 * The midline landmarks of a head in its own frame (metres, y): the crown,
 * the brow (glabella, the profile's front above the nose's root), the
 * nose's root (nasion), tip and base (subnasale), the line between the lips
 * and under the chin (menton), and how far back the skull reaches. Read off
 * the front profile as an anatomist names it: tip, then each turn below it.
 *
 * The nose's base is a CORNER, not a turn under the tip the profile
 * falls back steeply to where the columella meets the lip, then runs nearly
 * flat to the philtrum's deepest point, a centimetre lower. The base is the
 * point between the tip and that deepest point lying farthest behind the
 * straight line joining them.
 */
export function headLandmarks(mesh: Mesh) {
  const { positions } = mesh
  let top = -Infinity, back = Infinity, low = Infinity
  for (let i = 0; i < positions.length; i += 3) {
    top = Math.max(top, positions[i + 1]); low = Math.min(low, positions[i + 1]); back = Math.min(back, positions[i + 2])
  }
  const step = 0.0005
  const { heights, depths } = frontProfile(mesh, top, low, step)
  const at = (y: number) => Math.max(0, Math.min(heights.length - 1, Math.round((top - y) / step)))
  const extreme = (from: number, to: number, most: boolean) => {
    let best = at(from)
    for (let i = at(from); i <= at(to); i++) if (Number.isFinite(depths[i]) && (most ? depths[i] > depths[best] : depths[i] < depths[best])) best = i
    return best
  }
  // The next turn of the profile below `i`: a height whose depth is the least (or most) within 3 mm either way.
  const turn = (i: number, most: boolean) => {
    const reach = Math.round(0.003 / step)
    for (let n = i + reach; n < heights.length - reach; n++) {
      let is = true
      for (let k = n - reach; k <= n + reach && is; k++) if (most ? depths[k] > depths[n] : depths[k] < depths[n]) is = false
      if (is && Number.isFinite(depths[n])) return n
    }
    return heights.length - 1
  }
  const noseTip = extreme(-0.02, -0.07, true)
  const nasion = extreme(0.02, -0.012, false)
  const brow = extreme(0.035, heights[nasion], true)
  const philtrum = turn(noseTip, false)
  let noseBase = philtrum, behind = 1e-4
  const run = heights[philtrum] - heights[noseTip], fall = depths[philtrum] - depths[noseTip]
  for (let i = noseTip + 1; i < philtrum; i++) {
    // How far the profile lies behind the tip-to-philtrum line here (the line's normal, in the profile's plane).
    const off = ((depths[i] - depths[noseTip]) * run - (heights[i] - heights[noseTip]) * fall) / Math.hypot(run, fall)
    if (off > behind) { behind = off; noseBase = i }
  }
  const upperLip = turn(philtrum, true)
  const mouth = turn(upperLip, false)
  const lowerLip = turn(mouth, true)
  const fold = turn(lowerLip, false)
  const chinFront = turn(fold, true)
  let chin = chinFront
  while (chin < heights.length - 1 && !(depths[chin] < depths[chinFront] - UNDER_CHIN)) chin++
  const y = (i: number) => heights[i]
  return { top, brow: y(brow), nasion: y(nasion), noseTip: y(noseTip), noseBase: y(noseBase), mouth: y(mouth), chin: y(chin), neckEnd: low, back }
}

/** `meshoptimizer`'s simplifier, as three.js ships it (`MeshoptSimplifier.simplify`). */
export type Simplify = (index: Uint32Array, positions: Float32Array, stride: number, target: number, error: number) => [Uint32Array, number]

/** `mesh` with about `share` of its triangles, its unused vertices dropped (in first-use order). */
export function thin(mesh: Mesh, share: number, simplify: Simplify): Mesh {
  return thinned(mesh, share, simplify).mesh
}

/** `thin`, and which of `mesh`'s vertices each kept one is (`source`):
 *  a morph of the mesh is thinned by taking the same ones. */
export function thinned(mesh: Mesh, share: number, simplify: Simplify): { mesh: Mesh; source: Uint32Array } {
  const target = Math.max(3, Math.floor(mesh.index.length * share / 3) * 3)
  const index = share >= 1 ? mesh.index : simplify(mesh.index, mesh.positions, 3, target, 1)[0]
  const remap = new Map<number, number>(), positions: number[] = [], source: number[] = []
  const out = new Uint32Array(index.length)
  for (let i = 0; i < index.length; i++) {
    let n = remap.get(index[i])
    if (n === undefined) {
      n = remap.size
      remap.set(index[i], n)
      source.push(index[i])
      positions.push(mesh.positions[3 * index[i]], mesh.positions[3 * index[i] + 1], mesh.positions[3 * index[i] + 2])
    }
    out[i] = n
  }
  const carry = (bytes?: Uint8Array) => bytes && Uint8Array.from(source, i => bytes[i])
  const regions = carry(mesh.regions), reach = carry(mesh.reach), fingers = carry(mesh.thin), digit = carry(mesh.digit), thumb = carry(mesh.thumb)
  const thumbMiddle = carry(mesh.thumbMiddle), thumbTip = carry(mesh.thumbTip)
  return {
    mesh: { positions: Float32Array.from(positions), index: out, ...regions && { regions }, ...reach && { reach }, ...fingers && { thin: fingers }, ...digit && { digit }, ...thumb && { thumb },
      ...thumbMiddle && { thumbMiddle }, ...thumbTip && { thumbTip } },
    source: Uint32Array.from(source),
  }
}

/** how far each of `source`'s vertices lies from the base mesh's in a `morph` cut as it was (`cutHead`'s `decide`): x, y, z each. */
export function morphOffsets(base: Mesh, morph: Mesh, source: ArrayLike<number>): Float32Array {
  if (morph.positions.length !== base.positions.length) throw new Error('morph: not cut as its base was')
  const out = new Float32Array(3 * source.length)
  for (let n = 0; n < source.length; n++) for (let k = 0; k < 3; k++) out[3 * n + k] = morph.positions[3 * source[n] + k] - base.positions[3 * source[n] + k]
  return out
}

/** A face as triangles: a quad split along its first diagonal (0–2), a triangle as it is. */
export const triangles = (ids: readonly number[]): [number, number, number][] =>
  ids.length === 4 ? [[ids[0], ids[1], ids[2]], [ids[0], ids[2], ids[3]]] : [[ids[0], ids[1], ids[2]]]

// Posing, from the default rig that comes with the base mesh.

/** Each bone's parent and the vertices whose mean is its head and its tail, so the joints follow any mixed body. */
export interface Bone { name: string; parent: string | null; head: number[]; tail: number[] }
/** A rotation (row-major 3×3) and a translation: p ↦ r p + t. */
export interface Transform { r: number[]; t: Point }
/** Each vertex's bones and weights, normalised to sum to one. */
export type Weights = ReadonlyMap<number, readonly [string, number][]>

export function parseSkeleton(text: string): Bone[] {
  const rig = JSON.parse(text) as { bones: Record<string, { parent: string | null; head: string; tail: string }>; joints: Record<string, number[]> }
  return Object.entries(rig.bones).map(([name, bone]) => ({ name, parent: bone.parent, head: rig.joints[bone.head], tail: rig.joints[bone.tail] }))
}

export function parseWeights(text: string): Map<number, [string, number][]> {
  const { weights } = JSON.parse(text) as { weights: Record<string, [number, number][]> }
  const out = new Map<number, [string, number][]>()
  for (const bone of Object.keys(weights).sort()) for (const [vertex, weight] of weights[bone]) {
    if (!(weight > 0)) continue
    let list = out.get(vertex)
    if (!list) out.set(vertex, list = [])
    list.push([bone, weight])
  }
  for (const list of out.values()) {
    const total = list.reduce((sum, [, w]) => sum + w, 0)
    for (const entry of list) entry[1] /= total
  }
  return out
}

/** How much of vertex `i` the `bones` carry: the sum of its weights on them. */
export const boneShare = (weights: Weights, bones: ReadonlySet<string>, i: number) =>
  (weights.get(i) ?? []).reduce((sum, [bone, w]) => sum + (bones.has(bone) ? w : 0), 0)

export const apply = ({ r, t }: Transform, [x, y, z]: readonly number[]): Point =>
  [r[0] * x + r[1] * y + r[2] * z + t[0], r[3] * x + r[4] * y + r[5] * z + t[1], r[6] * x + r[7] * y + r[8] * z + t[2]]
const times = (a: number[], b: number[]) => [0, 1, 2].flatMap(i => [0, 1, 2].map(j => a[3 * i] * b[j] + a[3 * i + 1] * b[3 + j] + a[3 * i + 2] * b[6 + j]))
export const sub = (a: readonly number[], b: readonly number[]): Point => [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
export const dot = (a: readonly number[], b: readonly number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
export const cross = (a: readonly number[], b: readonly number[]): Point => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
export const unit = (a: readonly number[]): Point => { const n = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / n, a[1] / n, a[2] / n] }

/** The rotation by `angle` (radians) about `axis` (Rodrigues). */
export function rotation(axis: readonly number[], angle: number): number[] {
  const [x, y, z] = unit(axis), c = Math.cos(angle), s = Math.sin(angle), k = 1 - c
  return [c + x * x * k, x * y * k - z * s, x * z * k + y * s, y * x * k + z * s, c + y * y * k, y * z * k - x * s, z * x * k - y * s, z * y * k + x * s, c + z * z * k]
}

/** The least rotation turning direction `from` onto direction `to`. */
export function turning(from: readonly number[], to: readonly number[]): number[] {
  const a = unit(from), b = unit(to), axis = cross(a, b), sin = Math.hypot(...axis), cos = dot(a, b)
  if (sin < 1e-9) return cos > 0 ? [1, 0, 0, 0, 1, 0, 0, 0, 1] : rotation(Math.abs(a[0]) < 0.9 ? cross(a, [1, 0, 0]) : cross(a, [0, 1, 0]), Math.PI)
  return rotation(axis, Math.atan2(sin, cos))
}

/**
 * A body being posed. Every bone holds the transform from the rest pose to
 * its posed place. A bone turned about its (posed) head turns its whole
 * subtree with it, so the rig is posed root first, then each limb.
 */
export class Pose {
  readonly rest = new Map<string, { head: Point; tail: Point }>()
  readonly world = new Map<string, Transform>()
  private readonly children = new Map<string, string[]>()
  constructor(skeleton: readonly Bone[], vertices: readonly Point[]) {
    const mean = (ids: number[]): Point => {
      const out: Point = [0, 0, 0]
      for (const i of ids) for (let k = 0; k < 3; k++) out[k] += vertices[i][k] / ids.length
      return out
    }
    for (const bone of skeleton) {
      this.rest.set(bone.name, { head: mean(bone.head), tail: mean(bone.tail) })
      this.world.set(bone.name, { r: [1, 0, 0, 0, 1, 0, 0, 0, 1], t: [0, 0, 0] })
      if (bone.parent) this.children.set(bone.parent, [...(this.children.get(bone.parent) ?? []), bone.name])
    }
  }
  /** A bone's head or tail where the pose has put it. */
  head(bone: string) { return apply(this.world.get(bone)!, this.bone(bone).head) }
  tail(bone: string) { return apply(this.world.get(bone)!, this.bone(bone).tail) }
  private bone(name: string) {
    const bone = this.rest.get(name)
    if (!bone) throw new Error(`pose: no bone named ${name}`)
    return bone
  }
  /** Turns `bone` and everything below it by `r` about its posed head. */
  turn(bone: string, r: number[]) {
    const centre = this.head(bone)
    for (const name of this.subtree(bone)) {
      const w = this.world.get(name)!
      const moved = apply({ r, t: [0, 0, 0] }, sub(w.t, centre))
      this.world.set(name, { r: times(r, w.r), t: [moved[0] + centre[0], moved[1] + centre[1], moved[2] + centre[2]] })
    }
  }
  /** Turns `bone` so the direction from its head toward `from` (posed) points toward `to`. */
  aim(bone: string, from: readonly number[], to: readonly number[]) {
    const head = this.head(bone)
    this.turn(bone, turning(sub(from, head), sub(to, head)))
  }
  /**
   * Two-bone reach: turns `upper` and then `lower` so the head of `end` lands
   * on `target` (or as near as the limb's length allows), the middle joint
   * bending toward `pole`. The bones between keep their rest angles.
   */
  reach(upper: string, lower: string, end: string, target: readonly number[], pole: readonly number[]) {
    const root = this.head(upper), middle = this.head(lower), tip = this.head(end)
    const a = Math.hypot(...sub(middle, root)), b = Math.hypot(...sub(tip, middle))
    const toward = sub(target, root)
    const d = Math.max(Math.abs(a - b) * 1.001, Math.min(Math.hypot(...toward), (a + b) * 0.9995))
    const u = unit(toward)
    const side = unit(sub(pole, u.map(x => x * dot(pole, u))))
    const cos = (a * a + d * d - b * b) / (2 * a * d), sin = Math.sqrt(Math.max(0, 1 - cos * cos))
    this.aim(upper, middle, root.map((x, k) => x + a * (cos * u[k] + sin * side[k])))
    this.aim(lower, this.head(end), root.map((x, k) => x + d * u[k]))
  }
  /** Linear blend skinning. Unweighted vertices stay. */
  skin(vertices: readonly Point[], weights: Weights): Point[] {
    return vertices.map((v, i) => {
      const list = weights.get(i)
      if (!list) return [...v] as Point
      const out: Point = [0, 0, 0]
      for (const [bone, w] of list) {
        const p = apply(this.world.get(bone) ?? { r: [1, 0, 0, 0, 1, 0, 0, 0, 1], t: [0, 0, 0] }, v)
        for (let k = 0; k < 3; k++) out[k] += w * p[k]
      }
      return out
    })
  }
  /** The bones in `bone`'s subtree, itself first. */
  subtree(bone: string): Set<string> {
    const out = new Set<string>()
    const visit = (name: string) => { out.add(name); for (const child of this.children.get(name) ?? []) visit(child) }
    visit(bone)
    return out
  }
}
