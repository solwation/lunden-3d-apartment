// Body width shaping before skinning. Plain JavaScript without dependencies.
// Metres, +Y up, front toward +Z, in the bind pose of the mesh.
//
// One signed gain drives everything: 0 keeps the input exactly, positive widens,
// negative narrows. Each vertex carries three weights in the attribute shapeWeight:
//   x  trunk amount 0-1, scaled about the body axis by height
//   y  limb amount 0-1, scaled radially about one limb axis
//   z  index of that limb axis
// A vertex with x = y = 0 never moves. Use that for the head, hands and feet.

const finite = (...values) => values.every(Number.isFinite)

// trunk: rows { y, width, depth, z } sorted by height. width and depth are the
//        relative growth at gain 1. z is the body axis (default 0).
// limbs: rows { from:[x,y,z], to:[x,y,z], girth } with girth as relative growth.
export function bodyShape({ trunk, limbs = [] }) {
  if (!Array.isArray(trunk) || trunk.length < 2) throw RangeError('Expected at least two trunk rows')
  if (!Array.isArray(limbs)) throw RangeError('Expected a list of limbs')
  const rows = trunk.map(({ y, width, depth, z = 0 }) => [y, width, depth, z])
  if (!rows.every(row => finite(...row))) throw RangeError('Expected finite trunk rows')
  if (rows.some((row, i) => i && row[0] <= rows[i-1][0])) throw RangeError('Sort trunk rows by rising y')
  const axes = limbs.map(({ from, to, girth }) => {
    if (from?.length !== 3 || to?.length !== 3 || !finite(...from, ...to, girth)) throw RangeError('Expected finite limb axes')
    if (Math.hypot(...to.map((v, i) => v - from[i])) < 1e-6) throw RangeError('Limb axis has no length')
    return { from: [...from], to: [...to], girth }
  })
  // Slopes for a cubic through the rows, so that growth has no visible bands.
  const slopes = rows.map((row, i) => [1, 2, 3].map(k => {
    if (!i || i === rows.length - 1) return 0
    const a = rows[i-1], b = rows[i+1], p = (row[k] - a[k])/(row[0] - a[0]), q = (b[k] - row[k])/(b[0] - row[0])
    return p*q <= 0 ? 0 : 2*p*q/(p + q)
  }))
  return { trunk: rows, slopes, limbs: axes }
}

// A gain that would shrink any part below a tenth of its width is rejected.
export function checkGain(shape, gain) {
  if (!Number.isFinite(gain)) throw RangeError('Expected a finite shape gain')
  const rates = [...shape.trunk.flatMap(row => [row[1], row[2]]), ...shape.limbs.map(limb => limb.girth)]
  if (rates.some(rate => 1 + gain * rate < .1)) throw RangeError('Shape gain ' + gain + ' collapses the body')
  return gain
}

// Growth and axis at one height, with their slopes. Constant beyond the ends.
function trunkAt({ trunk: rows, slopes }, y) {
  if (y <= rows[0][0]) return [rows[0][1], rows[0][2], rows[0][3], 0, 0, 0]
  for (let i = 1; i < rows.length; i++) {
    const a = rows[i-1], b = rows[i]
    if (y >= b[0]) continue
    const h = b[0] - a[0], t = (y - a[0]) / h, r = 1 - t
    const m = slopes[i-1], n = slopes[i]
    return [1, 2, 3].map(k => a[k]*r*r*(1 + 2*t) + b[k]*t*t*(3 - 2*t) + h*t*r*(m[k-1]*r - n[k-1]*t))
      .concat([1, 2, 3].map(k => 6*t*r*(b[k] - a[k])/h + m[k-1]*r*(1 - 3*t) - n[k-1]*t*(2 - 3*t)))
  }
  const end = rows.at(-1)
  return [end[1], end[2], end[3], 0, 0, 0]
}

// Shape one vertex. Returns [x,y,z,nx,ny,nz].
export function shapeVertex(shape, gain, [x, y, z], [nx, ny, nz], [trunk, limb, index]) {
  const [width, depth, axis, dWidth, dDepth, dAxis] = trunkAt(shape, y)
  const g = gain * trunk, a = 1 + g * width, b = 1 + g * depth
  let px = x * a, py = y, pz = axis + (z - axis) * b
  let mx = nx / a, mz = nz / b
  let my = ny - mx * x * g * dWidth - mz * (dAxis * (1 - b) + (z - axis) * g * dDepth)
  if (limb > 0) {
    const { from, to, girth } = shape.limbs[Math.round(index)]
    const dx = to[0]-from[0], dy = to[1]-from[1], dz = to[2]-from[2], l2 = dx*dx + dy*dy + dz*dz
    const t = Math.min(1, Math.max(0, ((x-from[0])*dx + (y-from[1])*dy + (z-from[2])*dz) / l2))
    const grow = gain * limb * girth
    px += (x - from[0] - dx*t) * grow
    py += (y - from[1] - dy*t) * grow
    pz += (z - from[2] - dz*t) * grow
    const along = (mx*dx + my*dy + mz*dz) / l2, s = 1 / (1 + grow)
    mx = (mx - along*dx) * s + along*dx
    my = (my - along*dy) * s + along*dy
    mz = (mz - along*dz) * s + along*dz
  }
  const length = Math.hypot(mx, my, mz) || 1
  return [px, py, pz, mx/length, my/length, mz/length]
}

// Shape flat arrays of xyz positions, normals and weights. The inputs stay intact.
export function shapeBody(shape, gain, { position, normal, weight }) {
  checkGain(shape, gain)
  if (position.length % 3 || normal.length !== position.length || weight.length !== position.length) {
    throw RangeError('Expected matching xyz arrays')
  }
  const out = { position: new Float32Array(position), normal: new Float32Array(normal) }
  if (gain === 0) return out
  for (let i = 0; i < position.length; i += 3) {
    if (!weight[i] && !weight[i+1]) continue
    if (weight[i+1] > 0 && !shape.limbs[Math.round(weight[i+2])]) throw RangeError('Unknown limb index')
    const v = shapeVertex(shape, gain, position.subarray(i, i+3), normal.subarray(i, i+3), weight.subarray(i, i+3))
    out.position.set(v.slice(0, 3), i)
    out.normal.set(v.slice(3), i)
  }
  return out
}

// The same math for WebGL 2. foundryShape(inout position, inout normal, weight).
export function shapeGLSL(shape) {
  const rows = shape.trunk.length, limbs = Math.max(1, shape.limbs.length)
  return `
uniform float foundryGain;
uniform vec4 foundryTrunk[${rows}];
uniform vec3 foundrySlope[${rows}];
uniform vec4 foundryFrom[${limbs}];
uniform vec3 foundryTo[${limbs}];
attribute vec3 shapeWeight;
void foundryShape(inout vec3 p, inout vec3 n, vec3 weight) {
  if (foundryGain == 0. || (weight.x == 0. && weight.y == 0.)) return;
  vec3 at = foundryTrunk[0].yzw, slope = vec3(0.), q = p;
  for (int i = 1; i < ${rows}; i++) {
    vec4 a = foundryTrunk[i-1], b = foundryTrunk[i];
    if (q.y >= b.x) { at = b.yzw; continue; }
    if (q.y >= a.x) {
      float h = b.x - a.x, t = (q.y - a.x) / h, r = 1. - t;
      vec3 m = foundrySlope[i-1], o = foundrySlope[i];
      at = a.yzw*r*r*(1. + 2.*t) + b.yzw*t*t*(3. - 2.*t) + h*t*r*(m*r - o*t);
      slope = 6.*t*r*(b.yzw - a.yzw)/h + m*r*(1. - 3.*t) - o*t*(2. - 3.*t);
    }
    break;
  }
  float g = foundryGain * weight.x, a = 1. + g*at.x, b = 1. + g*at.y;
  p = vec3(q.x*a, q.y, at.z + (q.z - at.z)*b);
  n.x /= a; n.z /= b;
  n.y -= n.x*q.x*g*slope.x + n.z*(slope.z*(1. - b) + (q.z - at.z)*g*slope.y);
  if (weight.y > 0.) {
    int k = int(weight.z + .5);
    vec3 from = foundryFrom[k].xyz, d = foundryTo[k] - from;
    float grow = foundryGain * weight.y * foundryFrom[k].w;
    p += (q - from - d*clamp(dot(q - from, d)/dot(d, d), 0., 1.)) * grow;
    vec3 along = d*dot(n, d)/dot(d, d);
    n = (n - along)/(1. + grow) + along;
  }
  n = normalize(n);
}
`
}

const attached = new WeakSet()

// Add the shaping to a Three.js material. It runs before morphing and skinning.
// An existing onBeforeCompile hook and program cache key keep working. Attach the
// same shape to customDepthMaterial when the mesh casts shadows.
export function attachShape(material, shape, gain = 0) {
  if (attached.has(material)) throw Error('Shape already attached')
  const uniforms = {
    foundryGain: { value: checkGain(shape, gain) },
    foundryTrunk: { value: shape.trunk.flat() },
    foundrySlope: { value: shape.slopes.flat() },
    foundryFrom: { value: shape.limbs.length ? shape.limbs.flatMap(l => [...l.from, l.girth]) : [0, 0, 0, 0] },
    foundryTo: { value: shape.limbs.length ? shape.limbs.flatMap(l => l.to) : [0, 1, 0] }
  }
  const before = material.onBeforeCompile, cacheKey = material.customProgramCacheKey
  const original = Object.create(material, { onBeforeCompile: { value: before } })
  material.onBeforeCompile = function (shader, renderer) {
    before.call(this, shader, renderer)
    Object.assign(shader.uniforms, uniforms)
    const swap = (chunk, text) => { shader.vertexShader = shader.vertexShader.replace(chunk, text) }
    if (!shader.vertexShader.includes('#include <begin_vertex>')) throw Error('Unsupported vertex shader')
    swap('#include <common>', '#include <common>\n' + shapeGLSL(shape))
    swap('#include <beginnormal_vertex>', `#include <beginnormal_vertex>
{ vec3 foundryPosition = position; foundryShape(foundryPosition, objectNormal, shapeWeight); }`)
    swap('#include <begin_vertex>', `#include <begin_vertex>
{ vec3 foundryNormal = vec3(0., 1., 0.); foundryShape(transformed, foundryNormal, shapeWeight); }`)
  }
  material.customProgramCacheKey = () => cacheKey.call(original) + '|foundry-shape-' + shape.trunk.length + '-' + shape.limbs.length
  material.needsUpdate = true
  attached.add(material)
  return { uniforms, setGain(value) { uniforms.foundryGain.value = checkGain(shape, value) } }
}
