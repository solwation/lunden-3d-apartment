import { bodySteps } from './four-legs-body.js'
import { never } from './steps.js'

// The skin of an animal on four legs and what moves it, in plain numbers. Nothing here needs Three.js, so a worker can do it.
export const details = { full: 1.6, light: 2.8, distant: 5 }
/** How much thicker the thin parts are, so that a coarse skin still finds them. */
export const coarse = detail => details[detail] > 2 ? 1.6 : 1
const LIMBS = ['Ear', 'EarTip', 'UpperLid', 'LowerLid', 'Shoulder', 'UpperArm', 'Forearm', 'Wrist', 'FrontPaw', 'Thigh', 'Shin', 'Hock', 'HindPaw']
/** The bones in the order of the rig, whatever the breed. */
export const jointNames = ['Hips', 'Loin', 'Chest', 'Neck', 'Nape', 'Head', 'Jaw', ...Array.from({ length: 6 }, (_, i) => 'Tail' + (i + 1)),
  ...['Left', 'Right'].flatMap(side => LIMBS.map(name => name + side))]
const centre = /^(Hips|Loin|Chest|Neck|Nape|Head|Jaw|Tail\d)$/

/** From and to of every side of the triangles: each vertex and the next one round. */
export function edgesOf(index) {
  const edges = new Uint32Array(2*index.length)
  for (let i = 0, e = 0; i < index.length; i += 3) for (let k = 0; k < 3; k++) { edges[e++] = index[i + k]; edges[e++] = index[i + (k + 1) % 3] }
  return edges
}
/** Adds to every vertex the three numbers of its neighbours. Apart, because it runs for millions of them. */
export function spread(next, now, edges) {
  for (let e = 0; e < edges.length; e += 2) {
    const a = edges[e]*3, b = edges[e + 1]*3
    next[a] += now[b]; next[a + 1] += now[b + 1]; next[a + 2] += now[b + 2]
  }
}
/** The same for rows of `wide` weights, which are nearly all 0. A row's joints that are not are bits in two words. */
function blend(next, now, edges, wide, held, holds) {
  for (let i = 0; i < next.length; i++) next[i] = 3*now[i]
  holds.set(held)
  for (let e = 0; e < edges.length; e += 2) {
    const a = edges[e], b = edges[e + 1]
    for (let word = 0; word < 2; word++) {
      let bits = held[2*b + word]
      holds[2*a + word] |= bits
      for (const to = a*wide + 32*word, from = b*wide + 32*word; bits; bits &= bits - 1) { const j = 31 - Math.clz32(bits & -bits); next[to + j] += now[from + j] }
    }
  }
}
/** Makes every row add up to 1. */
function even(data, wide) {
  for (let i = 0; i < data.length; i += wide) {
    let t = 0
    for (let j = i; j < i + wide; j++) t += data[j]
    for (let j = i; j < i + wide; j++) if (data[j]) data[j] /= t
  }
}
/** The four strongest joints of vertex i, as bytes that add up to 255. */
function strongest(row, i, joints, weights, wide) {
  const best = [0, 0, 0, 0], much = [0, 0, 0, 0]
  for (let k = 0; k < 4; k++) { let j = 0; for (let n = 1; n < wide; n++) if (row[n] > row[j]) j = n; best[k] = j; much[k] = row[j]; row[j] = 0 }
  const total = much[0] + much[1] + much[2] + much[3]
  let left = 255
  for (let k = 0; k < 4; k++) { const w = Math.round(much[k]/total*255); weights[4*i + k] = w; left -= w; joints[4*i + k] = w ? best[k] : 0 }
  weights[4*i] += left
}

/** Four joints and weights for each vertex, from the parts it lies on, evened out along the skin. */
function* weigh({ position, index, lists, parts }, spent) {
  const count = lists.length, wide = jointNames.length, edges = edgesOf(index), sides = ['Left', 'Right'].map(side => Object.fromEntries(jointNames.flatMap((name, i) => centre.test(name) ? [[name, i]] : name.endsWith(side) ? [[name.slice(0, -side.length), i]] : [])))
  let now = new Float32Array(count*wide), next = new Float32Array(count*wide), held = new Int32Array(2*count), holds = new Int32Array(2*count)
  const near = [], far = []
  for (let i = 0; i < count; i++) {
    if (spent()) yield
    const x = position[3*i], y = position[3*i + 1], z = position[3*i + 2], ax = Math.abs(x), id = sides[x < 0 ? 1 : 0], row = i*wide
    let n = 0, least = Infinity
    for (const p of lists[i]) if (!parts[p].cut) { near[n] = parts[p]; const d = far[n++] = parts[p].d(ax, y, z); if (d < least) least = d }
    for (let q = 0; q < n; q++) {
      const c = Math.exp((least - far[q])/.55)
      if (c <= .01) continue
      const { bone } = near[q]
      if (typeof bone === 'string') { now[row + id[bone]] += c; continue }
      for (const [name, w] of typeof bone === 'function' ? bone(ax, y, z) : bone) if (w > .001) now[row + id[name]] += c*w
    }
    for (let j = 0; j < wide; j++) if (now[row + j]) held[2*i + (j >> 5)] |= 1 << (j & 31)
  }
  even(now, wide)
  for (let pass = 0; pass < 6; pass++) {
    if (spent()) yield
    blend(next, now, edges, wide, held, holds)
    even(next, wide);
    [now, next] = [next, now];
    [held, holds] = [holds, held]
  }
  const joints = new Uint16Array(count*4), weights = new Uint8Array(count*4)
  for (let i = 0; i < count; i++) {
    if (spent()) yield
    strongest(now.subarray(i*wide, (i + 1)*wide), i, joints, weights, wide)
  }
  return { joints, weights }
}

/** The skin of the body `b` of one `kind`: { detail, position, normal, index, joints, weights } and, for each vertex i, the parts of
 * the body it lies near, lists[from[i]] up to lists[from[i + 1]]. Only numbers in typed arrays, so a worker can hand it over. */
export function* hideSteps(kind, b, detail = 'full', spent = never) {
  if (!Object.hasOwn(details, detail)) throw RangeError('Unknown detail: ' + detail)
  const body = yield* bodySteps(kind, b, details[detail], spent), { position, normal, index, lists } = body, from = new Uint32Array(lists.length + 1)
  lists.forEach((list, i) => { from[i + 1] = from[i] + list.length })
  return { detail, position, normal, index: Uint32Array.from(index), lists: Uint8Array.from(lists.flat()), from, ...yield* weigh(body, spent) }
}
