// How human-data.js stores the body types: what a vertex differs from a good guess, as small numbers that
// compress well. tools/human-data.js writes them and people.js reads them, with the one rule below. Whole
// numbers throughout, so what comes out is what went in.

/** A list of whole numbers as bytes: near nought to either side is small, and the low bytes come first. */
export function planes(values) {
  const out = new Uint8Array(2*values.length)
  values.forEach((value, i) => {
    const step = value << 16 >> 16, folded = (step << 1 ^ step >> 31) & 0xffff
    out[i] = folded; out[i + values.length] = folded >> 8
  })
  return out
}
/** The number at a place of `planes`, of `count` in all. */
export function planeAt(bytes, start, count, i) {
  const folded = bytes[start + i] | bytes[start + i + count] << 8
  return folded >>> 1 ^ -(folded & 1)
}

/**
 * Each vertex's neighbours in the triangles that come before it: those of vertex `i` lie in `list` from
 * `from[i]` up to `from[i + 1]`.
 */
export function earlier(count, triangles) {
  const room = new Uint32Array(count + 1), from = new Uint32Array(count + 1)
  for (let t = 0; t < triangles.length; t++) room[Math.max(triangles[t], triangles[t % 3 < 2 ? t + 1 : t - 2]) + 1]++
  for (let i = 1; i <= count; i++) room[i] += room[i - 1]
  const all = new Uint16Array(triangles.length), held = new Uint32Array(count)
  for (let t = 0; t < triangles.length; t++) {
    const a = triangles[t], b = triangles[t % 3 < 2 ? t + 1 : t - 2], i = Math.max(a, b), j = Math.min(a, b), start = room[i]
    let n = start
    // Two triangles share most edges. Each neighbour counts once.
    while (n < start + held[i] && all[n] !== j) n++
    if (n === start + held[i]) { all[n] = j; held[i]++ }
  }
  let at = 0
  for (let i = 0; i < count; i++) {
    for (let n = 0; n < held[i]; n++) all[at++] = all[room[i] + n]
    from[i + 1] = at
  }
  return { from, list: all.subarray(0, at) }
}

/**
 * The guess for the coordinate `k` of vertex `i`, from the vertices of `shape` before it. `twins[i]` is 0, or twice the
 * number of one before it plus 2 for the same place, plus 3 for its mirror image. Anything else lies amid its neighbours, off their
 * middle by as much as in the shape `like`, if there is one.
 */
export function guess(shape, like, i, k, twins, { from, list }) {
  const twin = twins[i]
  if (twin) return (twin & 1 && !k ? -1 : 1)*shape[3*((twin >> 1) - 1) + k]
  const start = from[i], end = from[i + 1]
  if (start === end) return i ? shape[3*(i - 1) + k] + (like ? like[3*i + k] - like[3*(i - 1) + k] : 0) : 0
  let sum = 0
  for (let n = start; n < end; n++) sum += shape[3*list[n] + k] - (like ? like[3*list[n] + k] : 0)
  return Math.round(sum/(end - start)) + (like ? like[3*i + k] : 0)
}
