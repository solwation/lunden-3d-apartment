import { BufferAttribute, BufferGeometry, Color } from 'three'

// The bar's grid of shaded patches. Patterns are cut in mm and assembled in metres.
export class Form {
  position = []
  colours = []
  index = []

  patch(tint, cols, rows, vertex) {
    const color = new Color(tint)
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
      const [x, y, z, shade = 1] = vertex(i / cols, j / rows), n = this.position.length / 3
      this.position.push(x / 1000, y / 1000, z / 1000)
      this.colours.push(color.r * shade, color.g * shade, color.b * shade)
      if (i && j) this.index.push(n - cols - 2, n - cols - 1, n, n - cols - 2, n, n - 1)
    }
  }
}

/** The same number between 0 and 1 for the same i and salt. */
export const jitter = (i, salt = 0) => { const x = Math.sin(i*12.9898 + salt*78.233)*43758.5453; return x - Math.floor(x) }

const sub = (a, b) => a.map((v, i) => v - b[i])
export const cross = (a, b) => [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]
export const unit = a => { const l = Math.hypot(...a) || 1; return a.map(v => v/l) }

// weld: vertices at the same place share a normal.
export const normalsOf = (position, index, weld) => normalSteps(position, index, weld, () => false).next().value

export function* normalSteps(position, index, weld, spent) {
  const out = new Float32Array(position.length), at = i => [position[3*i], position[3*i+1], position[3*i+2]]
  for (let i = 0; i < index.length; i += 3) {
    if (!(i % 768) && spent()) yield
    const [a, b, c] = [index[i], index[i+1], index[i+2]], A = at(a), n = cross(sub(at(b), A), sub(at(c), A))
    for (const v of [a, b, c]) for (let k = 0; k < 3; k++) out[3*v+k] += n[k]
  }
  if (weld) {
    const same = new Map(), key = i => at(i).map(v => Math.round(v*1e6)).join()
    for (let i = 0; i < out.length/3; i++) { if (!(i & 255) && spent()) yield; const k = key(i), sum = same.get(k) ?? [0, 0, 0]; for (let n = 0; n < 3; n++) sum[n] += out[3*i + n]; same.set(k, sum) }
    for (let i = 0; i < out.length/3; i++) { if (!(i & 255) && spent()) yield; out.set(same.get(key(i)), 3*i) }
  }
  for (let i = 0; i < out.length; i += 3) {
    if (!(i % 768) && spent()) yield
    out.set(unit([...out.subarray(i, i + 3)]), i)
  }
  return out
}

// The same geometry in the whole figure and on a host's head.
export const surfaceGeometry = (source, unit = 1) => surfaceSteps(source, unit, () => false).next().value

export function* surfaceSteps(source, unit, spent) {
  const { position, normal, index, colours, uv } = source
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new BufferAttribute(Float32Array.from(position, v => v*unit), 3))
  if (normal) geometry.setAttribute('normal', new BufferAttribute(Float32Array.from(normal), 3))
  if (spent()) yield
  if (colours) geometry.setAttribute('color', new BufferAttribute(Float32Array.from(colours, v => Math.min(1, v)), 3))
  if (uv) geometry.setAttribute('uv', new BufferAttribute(Float32Array.from(uv), 2))
  if (spent()) yield
  geometry.setIndex([...index])
  if (spent()) yield
  if (!normal && !(source instanceof Form)) geometry.computeVertexNormals()
  if (source instanceof Form) {
    const n = yield* normalSteps(position, index, true, spent)
    for (let i = 0; i < n.length; i += 3) if (!n[i] && !n[i+1] && !n[i+2]) n[i+1] = 1
    geometry.setAttribute('normal', new BufferAttribute(n, 3))
  }
  return geometry
}
