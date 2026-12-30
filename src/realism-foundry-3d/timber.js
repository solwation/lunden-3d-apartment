import { BufferGeometry, Color, DataTexture, Float32BufferAttribute, Group, LinearFilter, LinearMipmapLinearFilter, Mesh, MeshStandardMaterial, MirroredRepeatWrapping, SRGBColorSpace, Uint16BufferAttribute, Vector3 } from 'three'

// Weathered outdoor timber, computed from each point's place in its own board.
// Lengths are metres. The remaining settings are ratios from 0 to 1.
export const timberDefaults = { grain: .006, fade: .85, wearWidth: .006, wear: .6, roughness: .82 }
export const timberLimits = { grain: [.002, .03], fade: [0, 1], wearWidth: [0, .03], wear: [0, 1], roughness: [.3, 1], seed: [0, 65535],
  length: [.1, 3], width: [.03, .4], thickness: [.008, .12] }

function checked(values) {
  for (const [name, n] of Object.entries(values)) {
    if (!Object.hasOwn(timberLimits, name)) throw RangeError('Unknown timber setting: ' + name)
    const [low, high] = timberLimits[name]
    if (!Number.isFinite(n) || n < low || n > high || name === 'seed' && !Number.isInteger(n)) throw RangeError(`Expected ${name} from ${low} to ${high}`)
  }
  return values
}

/** Record where every vertex sits in its board. Call this once per board, before
 * rotating, moving or merging the geometry. Positions stay as they are. */
export function markBoard(geometry, { grain = 'x', seed = 0 } = {}) {
  checked({ seed })
  if (!['x', 'y', 'z'].includes(grain)) throw RangeError('Expected grain along x, y or z')
  geometry.computeBoundingBox()
  const size = geometry.boundingBox.getSize(new Vector3()), centre = geometry.boundingBox.getCenter(new Vector3())
  // The wide face is spanned by the grain and the larger of the other two axes.
  const across = ['x', 'y', 'z'].filter(axis => axis !== grain).sort((a, b) => size[b] - size[a])
  const axes = [grain, ...across], { position } = geometry.attributes, place = [], board = [], p = new Vector3()
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i).sub(centre)
    place.push(...axes.map(axis => p[axis]))
    board.push(...axes.map(axis => size[axis]), seed)
  }
  return attach(geometry, place, board)
}

/** Give other geometry empty records, so that it can be merged with boards. */
export function markPlain(geometry) {
  const { count } = geometry.attributes.position
  return attach(geometry, new Float32Array(count * 3), new Float32Array(count * 4))
}
const attach = (geometry, place, board) => geometry
  .setAttribute('timberPlace', new Float32BufferAttribute(place, 3))
  .setAttribute('timberBoard', new Float32BufferAttribute(board, 4))

// The pattern exists twice, for the CPU and for the shader. Keep both in step:
// ci/shaders.js renders both and fails when colour, roughness or relief differ.
const mix = (a, b, t) => a + (b - a) * t
const clamp = (n, low, high) => Math.min(high, Math.max(low, n))
const smooth = (a, b, n) => { const t = clamp((n - a) / (b - a), 0, 1); return t * t * (3 - 2 * t) }
function hash(x, y, seed) {
  let h = Math.imul(x, 0x27d4eb2d) ^ Math.imul(y, 0x165667b1) ^ Math.imul(seed, 0x9e3779b9)
  h = Math.imul(h ^ h >>> 15, 0x85ebca6b)
  h = Math.imul(h ^ h >>> 13, 0xc2b2ae35)
  return ((h ^ h >>> 16) >>> 8) / 16777216
}
function noise(x, y, seed) {
  const i = Math.floor(x), j = Math.floor(y), fade = t => t * t * t * (t * (t * 6 - 15) + 10), u = fade(x - i), v = fade(y - j)
  return 2 * mix(mix(hash(i, j, seed), hash(i + 1, j, seed), u), mix(hash(i, j + 1, seed), hash(i + 1, j + 1, seed), u), v) - 1
}

const SILVER = [.30, .293, .273], PALE = [.50, .42, .31]
// One possible knot in each 0.7 m along the grain.
const knotIn = (cell, s) => ({ a: hash(cell, 0, s) < .55 ? .004 + .006 * hash(cell, 1, s) : 0,
  at: (cell + .3 + .4 * hash(cell, 2, s)) * .7, lane: (hash(cell, 3, s) - .5) * .16 })
/** Linear colour, roughness and relief in metres at one point of a board.
 * place: along the grain, across the wide face and through the board, from its centre.
 * board: length, width, thickness and seed. detail: size of one sample in metres. */
export function timberAt(place, board, { grain, fade, wearWidth, wear, roughness } = timberDefaults, { fresh = [.33, .16, .07], end = false, detail = 0 } = {}) {
  const [x, y, z] = place, s = board[3] * 16
  // Growth rings curve through the thickness and keep their spacing on the wide face.
  let v = end ? Math.hypot(y + .014, z + .026) : y + .45 * z + 6 * z * z
  const { a, at, lane: side } = knotIn(Math.floor(x / .7), s), kx = x - at, ky = v - side, r = Math.hypot(kx / 2, ky)
  const inside = !end && a > 0 && r < a, knot = end ? 0 : inside ? .55 : a ? .6 * (1 - smooth(a, 1.6 * a, r)) : 0
  if (!end && a) v -= ky * Math.min(1, a * a / Math.max(r * r, 1e-9)) * (1 - smooth(.1, .2, Math.abs(kx)))
  v += .0035 * noise(x * 1.7, v * 5, s + 1) + .0007 * noise(x * 9, v * 25, s + 2)
  // Each ring darkens slowly and ends sharply. Coarse samples get softer rings.
  const width = inside ? .0025 : grain, blur = clamp(detail / width, 0, .5)
  const rings = (inside ? r : v) / width + .45 * noise(v / grain * .37, x * .4, s + 3), ring = Math.floor(rings), f = rings - ring
  const late = mix(.25, smooth(.25 - .25 * blur, .86 - .4 * blur, f) * (1 - smooth(.9 - .5 * blur, 1, f)) * (.35 + .65 * hash(ring, 5, s)), 1 - smooth(.3, .7, detail / width))
  const fine = end ? noise(y * 645, z * 645, s + 4) : noise(x * 14, v * 1100, s + 4)
  const fibre = fine * (end ? 1 - smooth(.001, .0025, detail) : 1 - smooth(.0003, .001, detail))
  const strand = noise(x * 5, v * 420, s + 5) * (1 - smooth(.0009, .0024, detail))
  const stain = .6 * noise(x * 2.5, v * 9, s + 6) + .4 * noise(x * 11, v * 30, s + 7)
  // Drying splits: at most one short crack in each 16 mm lane of a 0.4 m stretch.
  const lane = Math.floor(v / .016), along = x / .4 + hash(lane, 6, s), stretch = Math.floor(along), id = lane * 57 + stretch
  const reach = 1 - ((along - stretch - .5) / (.15 + .3 * hash(id, 7, s))) ** 2, crack = .0007 * Math.max(0, reach), soft = .0002 + .6 * detail
  const split = !end && hash(id, 8, s) < .3 && reach > 0 ? Math.min(1, crack / soft) * (1 - smooth(crack * .5, crack * .5 + soft, Math.abs(v - (lane + .25 + .5 * hash(id, 9, s)) * .016))) : 0
  const age = clamp(fade * (1 + .25 * stain), 0, 1)
  const edge = Math.hypot(board[1] / 2 - Math.abs(y), board[2] / 2 - Math.abs(z))
  const worn = wearWidth ? wear * (1 - smooth(.35 * wearWidth, wearWidth, edge * (1 + .3 * noise(x * 28, y * 40, s + 10)))) : 0
  const shade = (1 - .4 * late) * (1 + .13 * fibre + .12 * strand + .14 * stain) * (1 - .8 * split) * (1 - knot) * (end ? .74 : 1)
  const rub = (1 - .25 * late) * (1 + .1 * fibre + .1 * strand)
  return {
    color: fresh.map((c, i) => clamp(mix(mix(c, SILVER[i], age) * shade, PALE[i] * rub, worn), 0, 1)),
    roughness: clamp(roughness * (1 - .2 * worn) + .05 * strand, .04, 1),
    relief: (.3 + .7 * age) * (.00015 * late + .00004 * fibre + .00007 * strand) * (1 - .6 * worn) - .0003 * split
  }
}

const vertexHead = `
attribute vec3 timberPlace;
attribute vec4 timberBoard;
varying vec3 vTimberPlace;
varying vec4 vTimberBoard;`
const fragmentHead = `
varying vec3 vTimberPlace;
varying vec4 vTimberBoard;
uniform float timberGrain, timberFade, timberWearWidth, timberWear, timberRoughness;
float timberHash(int x, int y, int seed) {
  uint h = uint(x) * 0x27d4eb2du ^ uint(y) * 0x165667b1u ^ uint(seed) * 0x9e3779b9u;
  h = (h ^ h >> 15) * 0x85ebca6bu;
  h = (h ^ h >> 13) * 0xc2b2ae35u;
  return float((h ^ h >> 16) >> 8) / 16777216.;
}
float timberNoise(float x, float y, int seed) {
  int i = int(floor(x)), j = int(floor(y));
  vec2 t = vec2(x, y) - floor(vec2(x, y));
  t = t * t * t * (t * (t * 6. - 15.) + 10.);
  return 2. * mix(mix(timberHash(i, j, seed), timberHash(i + 1, j, seed), t.x), mix(timberHash(i, j + 1, seed), timberHash(i + 1, j + 1, seed), t.x), t.y) - 1.;
}
vec3 timberColor(vec3 fresh, bool end, float detail, out float rough, out float relief) {
  float x = vTimberPlace.x, y = vTimberPlace.y, z = vTimberPlace.z, grain = timberGrain;
  int s = int(vTimberBoard.w + .5) * 16;
  float v = end ? length(vec2(y + .014, z + .026)) : y + .45 * z + 6. * z * z;
  int cell = int(floor(x / .7));
  float a = timberHash(cell, 0, s) < .55 ? .004 + .006 * timberHash(cell, 1, s) : 0.;
  float kx = x - (float(cell) + .3 + .4 * timberHash(cell, 2, s)) * .7, ky = v - (timberHash(cell, 3, s) - .5) * .16, r = length(vec2(kx / 2., ky));
  bool inside = !end && a > 0. && r < a;
  float knot = end ? 0. : inside ? .55 : a > 0. ? .6 * (1. - smoothstep(a, 1.6 * a, r)) : 0.;
  if (!end && a > 0.) v -= ky * min(1., a * a / max(r * r, 1e-9)) * (1. - smoothstep(.1, .2, abs(kx)));
  v += .0035 * timberNoise(x * 1.7, v * 5., s + 1) + .0007 * timberNoise(x * 9., v * 25., s + 2);
  float width = inside ? .0025 : grain, blur = clamp(detail / width, 0., .5);
  float rings = (inside ? r : v) / width + .45 * timberNoise(v / grain * .37, x * .4, s + 3), f = fract(rings);
  float late = mix(.25, smoothstep(.25 - .25 * blur, .86 - .4 * blur, f) * (1. - smoothstep(.9 - .5 * blur, 1., f)) * (.35 + .65 * timberHash(int(floor(rings)), 5, s)), 1. - smoothstep(.3, .7, detail / width));
  float fine = end ? timberNoise(y * 645., z * 645., s + 4) : timberNoise(x * 14., v * 1100., s + 4);
  float fibre = fine * (end ? 1. - smoothstep(.001, .0025, detail) : 1. - smoothstep(.0003, .001, detail));
  float strand = timberNoise(x * 5., v * 420., s + 5) * (1. - smoothstep(.0009, .0024, detail));
  float stain = .6 * timberNoise(x * 2.5, v * 9., s + 6) + .4 * timberNoise(x * 11., v * 30., s + 7);
  int lane = int(floor(v / .016));
  float along = x / .4 + timberHash(lane, 6, s), stretch = floor(along);
  int id = lane * 57 + int(stretch);
  float reach = (along - stretch - .5) / (.15 + .3 * timberHash(id, 7, s));
  reach = 1. - reach * reach;
  float crack = .0007 * max(0., reach), soft = .0002 + .6 * detail;
  float split = !end && timberHash(id, 8, s) < .3 && reach > 0. ? min(1., crack / soft) * (1. - smoothstep(crack * .5, crack * .5 + soft, abs(v - (float(lane) + .25 + .5 * timberHash(id, 9, s)) * .016))) : 0.;
  float age = clamp(timberFade * (1. + .25 * stain), 0., 1.);
  float edge = length(vTimberBoard.yz * .5 - abs(vTimberPlace.yz));
  float worn = timberWearWidth > 0. ? timberWear * (1. - smoothstep(.35 * timberWearWidth, timberWearWidth, edge * (1. + .3 * timberNoise(x * 28., y * 40., s + 10)))) : 0.;
  float shade = (1. - .4 * late) * (1. + .13 * fibre + .12 * strand + .14 * stain) * (1. - .8 * split) * (1. - knot) * (end ? .74 : 1.);
  float rub = (1. - .25 * late) * (1. + .1 * fibre + .1 * strand);
  rough = clamp(timberRoughness * (1. - .2 * worn) + .05 * strand, .04, 1.);
  relief = (.3 + .7 * age) * (.00015 * late + .00004 * fibre + .00007 * strand) * (1. - .6 * worn) - .0003 * split;
  return clamp(mix(mix(fresh, vec3(${SILVER}), age) * shade, vec3(${PALE.map(n => n.toFixed(2))}) * rub, worn), 0., 1.);
}`
const fragmentColor = `
bool timbered = vTimberBoard.x > 0.;
float timberRough = 0., timberRelief = 0.;
if (timbered) {
  // Screen derivatives give the sample size and tell sawn ends from long faces.
  vec3 timberDx = dFdx(vTimberPlace), timberDy = dFdy(vTimberPlace), timberFace = abs(cross(timberDx, timberDy));
  float timberDetail = max(length(vec2(timberDx.y, timberDy.y)), length(vec2(timberDx.z, timberDy.z)));
  diffuseColor.rgb = timberColor(diffuse, timberFace.x > max(timberFace.y, timberFace.z), timberDetail, timberRough, timberRelief);
}`
const fragmentNormal = `
if (timbered) {
  vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition), rx = cross(py, normal), ry = cross(normal, px);
  float area = dot(px, rx) * faceDirection;
  normal = normalize(abs(area) * normal - sign(area) * (dFdx(timberRelief) * rx + dFdy(timberRelief) * ry));
}`

const applied = new WeakMap()
/** Extend a Three.js material in place. Marked boards get the timber surface, with
 * material.color as the unweathered wood. Everything else that uses the material
 * looks as before. Call again to change the settings of the same material. */
export function weathered(material, settings = {}) {
  const values = checked({ ...timberDefaults, ...settings })
  for (const name of Object.keys(values)) if (!Object.hasOwn(timberDefaults, name)) throw RangeError('Not a surface setting: ' + name)
  let uniforms = applied.get(material)
  if (uniforms) {
    for (const [name, n] of Object.entries(values)) uniforms[uniformName(name)].value = n
    return material
  }
  uniforms = Object.fromEntries(Object.entries(values).map(([name, value]) => [uniformName(name), { value }]))
  applied.set(material, uniforms)
  const compile = material.onBeforeCompile, key = material.customProgramCacheKey, ownKey = Object.hasOwn(material, 'customProgramCacheKey')
  material.onBeforeCompile = function (shader, renderer) {
    compile.call(this, shader, renderer)
    Object.assign(shader.uniforms, uniforms)
    const add = (stage, chunk, code) => { shader[stage] = shader[stage].replace(`#include <${chunk}>`, found => found + code) }
    if (!shader.fragmentShader.includes('#include <color_fragment>')) throw Error('Timber needs a built-in lit or basic material')
    add('vertexShader', 'common', vertexHead)
    add('vertexShader', 'begin_vertex', '\nvTimberPlace = timberPlace;\nvTimberBoard = timberBoard;')
    add('fragmentShader', 'common', fragmentHead)
    add('fragmentShader', 'color_fragment', fragmentColor)
    add('fragmentShader', 'roughnessmap_fragment', '\nif (timbered) roughnessFactor = timberRough;')
    add('fragmentShader', 'normal_fragment_maps', fragmentNormal)
  }
  material.customProgramCacheKey = function () { return 'timber|' + (ownKey ? key.call(this) : compile.toString()) }
  material.needsUpdate = true
  return material
}
const uniformName = name => 'timber' + name[0].toUpperCase() + name.slice(1)

const FRESH = 0x9c7049, MOST_VERTICES = 120000
/** One eased board. The grain runs along X, the wide faces look along Z and the
 * lower edge rests on Y=0. By default the surface is stored in vertex colours with
 * relief normals and a fine fibre map. shader: true gives a light mesh with live detail. */
export function board({ length = 1, width = .1, thickness = .04, seed = 1, shader = false, ...surface } = {}) {
  checked({ length, width, thickness, seed })
  const settings = checked({ ...timberDefaults, ...surface }), step = shader ? Infinity : clamp(settings.grain / 5, .0005, .0014)
  const ease = Math.min(.0015, thickness / 6), w = width / 2 - ease, t = thickness / 2 - ease
  // Outline of the board's end with normals: four eased corners joined by straight faces.
  const outline = [], parts = size => Math.max(1, Math.ceil(size / step))
  for (const [turn, [y, z, side]] of [[w, t, 2 * w], [-w, t, 2 * t], [-w, -t, 2 * w], [w, -t, 2 * t]].entries()) {
    for (let k = 0; k <= 3; k++) {
      const angle = (turn + k / 3) * Math.PI / 2, ny = Math.cos(angle), nz = Math.sin(angle)
      outline.push([y + ease * ny, z + ease * nz, ny, nz])
    }
    const [y0, z0, ny, nz] = outline.at(-1), n = parts(side)
    for (let k = 1; k < n; k++) outline.push([y0 - nz * side * k / n, z0 + ny * side * k / n, ny, nz])
  }
  const position = [], normal = [], index = []
  function grid(rows, columns, at) {
    const first = position.length / 3
    for (let i = 0; i <= rows; i++) for (let j = 0; j <= columns; j++) {
      const [p, n] = at(i, j)
      position.push(...p)
      normal.push(...n)
      if (i === rows || j === columns) continue
      const a = first + i * (columns + 1) + j, b = a + 1, c = a + columns + 1
      index.push(a, b, c, b, c + 1, c)
    }
  }
  // Rows can be far apart along the grain, except where it bends round a knot.
  const turns = outline.length, rows = [-length / 2], least = turns * length / MOST_VERTICES
  while (!shader && rows.at(-1) < length / 2) {
    const x = rows.at(-1), { a, at } = knotIn(Math.floor(x / .7), seed * 16)
    rows.push(x + Math.max(least, a && Math.abs(x - at) < 4 * a ? .003 : .014))
  }
  if (rows.length > 1) rows.pop()
  rows.push(length / 2)
  grid(rows.length - 1, turns, (i, j) => {
    const [y, z, ny, nz] = outline[j % turns]
    return [[rows[i], y, z], [0, ny, nz]]
  })
  const shell = position.length / 3, top = outline.slice(0, 8 + parts(2 * w) - 1), layers = Math.min(parts(thickness), Math.ceil(MOST_VERTICES / 6 / top.length))
  for (const side of [1, -1]) grid(layers, top.length - 1, (i, j) => {
    const [y, z] = top[j]
    return [[side * length / 2, y, side * z * (1 - 2 * i / layers)], [side, 0, 0]]
  })
  const geometry = new BufferGeometry()
  geometry.setAttribute('position', new Float32BufferAttribute(position, 3))
  geometry.setAttribute('normal', new Float32BufferAttribute(normal, 3))
  geometry.setIndex(index)
  const material = new MeshStandardMaterial({ name: 'timber', color: FRESH, roughness: settings.roughness })
  if (shader) {
    markBoard(geometry, { seed })
    weathered(material, settings)
  } else {
    bake(geometry, shell, [length, width, thickness, seed], settings, step)
    material.color.set(0xffffff)
    material.vertexColors = true
    material.map = fibres(seed)
  }
  geometry.translate(0, width / 2, 0)
  const root = new Group(), mesh = new Mesh(geometry, material)
  root.name = 'Timber board'
  mesh.name = 'Board'
  root.add(mesh)
  return { root }
}

// Sub-millimetre fibres run between the mesh samples. Mirror a small tile so
// longer boards need no extra pixels. The two cuts use only their own rings.
function fibres(seed) {
  const width = 512, height = 256, data = new Uint8Array(width * height * 4)
  for (let j = 0; j < height; j++) for (let i = 0; i < width; i++) {
    const x = i / width, y = j + 2.5 * noise(4 * x, j / 60, seed)
    const thread = noise(x * 13, y * .62, seed + 1), pore = noise(x * 64, y, seed + 2)
    const fleck = hash(i, j, seed + 3) - .5
    const tint = Math.min(255, Math.round(232 + 22 * thread + 18 * pore + 34 * fleck - 44 * smooth(.53, .9, -thread)))
    data.set([tint, tint, tint, 255], (j * width + i) * 4)
  }
  data.fill(255, 0, 4) // UV (0, 0) on the ends
  const map = new DataTexture(data, width, height)
  map.wrapS = map.wrapT = MirroredRepeatWrapping
  map.magFilter = LinearFilter
  map.minFilter = LinearMipmapLinearFilter
  map.colorSpace = SRGBColorSpace
  map.generateMipmaps = map.needsUpdate = true
  return map
}

// Store the pattern in the vertices, with its relief as tilted normals.
function bake(geometry, shell, size, settings, detail) {
  const { position, normal } = geometry.attributes, colors = new Uint16Array(position.count * 4), fresh = new Color(FRESH).toArray()
  const uv = new Float32BufferAttribute(new Float32Array(position.count * 2), 2)
  const p = new Vector3(), n = new Vector3(), q = new Vector3(), step = detail / 2
  for (let i = 0; i < position.count; i++) {
    p.fromBufferAttribute(position, i)
    n.fromBufferAttribute(normal, i)
    const options = { fresh, end: i >= shell, detail }
    const relief = (axis, by) => timberAt(q.copy(p).addScaledVector(axis, by).toArray(), size, settings, options).relief
    const { color } = timberAt(p.toArray(), size, settings, options)
    if (!options.end) {
      uv.setXY(i, p.x / .36, (p.y + .6 * p.z + .002 * noise(p.x * 4, p.y * 12, size[3])) / .11)
      // Compensate for the mean absorption of the fibre map.
      for (let c = 0; c < 3; c++) color[c] = Math.min(1, color[c] * 1.26)
    }
    colors.set([...color, 1].map(c => Math.round(c * 65535)), i * 4)
    const axes = i < shell ? [new Vector3(1, 0, 0), new Vector3(0, -n.z, n.y)] : [new Vector3(0, 1, 0), new Vector3(0, 0, 1)]
    for (const axis of axes) n.addScaledVector(axis, 2 * (relief(axis, -step) - relief(axis, step)) / detail)
    n.normalize()
    normal.setXYZ(i, n.x, n.y, n.z)
  }
  geometry.setAttribute('uv', uv)
  geometry.setAttribute('color', new Uint16BufferAttribute(colors, 4, true))
}
