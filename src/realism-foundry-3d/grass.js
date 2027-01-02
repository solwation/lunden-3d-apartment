import { BufferAttribute, BufferGeometry, Color, DataTexture, DoubleSide, DynamicDrawUsage, Frustum, Group, InstancedBufferAttribute, InstancedBufferGeometry, LinearFilter, LinearMipmapLinearFilter, Matrix4, Mesh, MeshStandardMaterial, RGFormat, RepeatWrapping, SRGBColorSpace, Sphere, Vector3, Vector4 } from 'three'
import { flowerMix, flowerShape, flowers, flowersIn, standing } from './grass-flowers.js'
import { grassLength, insideOutline } from './grass-length.js'
import { along, clamp, grassPicture, grassSettings, grassTile, kinds, levels, lightAt, linear, profile, profileGLSL, seasons, smooth, tileTurn, turned, waves, wavesGLSL } from './grass-parts.js'
import { leafLight } from './leaf-light.js'
import { noise } from './noise.js'

export { flowers, grassLength, kinds, seasons }

// Grass and meadow. `grass` makes a piece to look at or save. `grassField` covers the ground of a running app round its
// viewer. Both are made from the same square metre of blades and cut by the same length map. Metres.

const { PI, ceil, cos, floor, fround, hypot, max, min, sin } = Math
const fract = v => v - floor(v)
const stemRows = [0, .45, .74, .8, .87, .94, 1]
const rowsOf = (stem, rows) => stem ? rows > 1 ? stemRows : [0, .74, .87, 1] : Array.from({ length: rows + 1 }, (_, i) => i/rows)
/** How wavy the height is where the map says `v`: a bitten or mown lawn is even. */
const cutLength = (v, top, jitter) => v*top*(.82 + .36*jitter)
const jitterOf = (rank, hash) => fract(rank*57.31 + hash*13.7)
/** Each metre is also moved within itself, or its blades would stand in rows towards the horizon. */
const shifted = hash => fract(hash*37)
const shareIn = name => .6 + .3*fract(name*7.13)

const pictureMap = ({ pixels, size }) => {
  const map = new DataTexture(pixels, size, size)
  map.name = 'Grass from above'
  map.magFilter = LinearFilter
  map.minFilter = LinearMipmapLinearFilter
  map.wrapS = map.wrapT = RepeatWrapping
  map.colorSpace = SRGBColorSpace
  map.anisotropy = 4
  map.generateMipmaps = map.needsUpdate = true
  return map
}
const leafy = name => leafLight(new MeshStandardMaterial({ name, vertexColors: true, roughness: .74, side: DoubleSide }), .42)
/** How much darker the ground is under grass of this length, where blades stand on it. */
const underAt = (settings, v) => 1 - (1 - settings.shade)*.75*smooth(.02, .25, v*settings.height)

/**
 * A square of grass on a little soil, standing on y = 0. `length` is its length map and `refresh()` shows a change of it.
 * Everything in it is ordinary geometry, so it can be saved.
 */
export function grass({ size = 1.5, flowers: wanted, bloom = 12, month, bitten = 0, detail = 'full', ...rest } = {}) {
  const extra = Object.keys(rest).find(key => !['type', 'season', 'height', 'density', 'width', 'lean', 'tufts', 'dry', 'seed'].includes(key))
  if (extra) throw RangeError('Unknown option: ' + extra)
  const settings = grassSettings(rest)
  if (!Object.hasOwn(levels, detail)) throw RangeError('Invalid detail: ' + detail)
  if (!Number.isFinite(size) || size < .3 || size > 3) throw RangeError('Invalid size: ' + size)
  if (!Number.isFinite(bitten) || bitten < 0 || bitten > 1) throw RangeError('Invalid bitten: ' + bitten)
  const mixture = flowerMix({ flowers: wanted, bloom, month, type: settings.type, season: settings.season })
  const half = size/2, level = levels[detail], map = grassLength({ x0: -half, z0: -half, x1: half, z1: half, cell: max(.03, size/64) })
  for (let n = 0, r = settings.seed*.37; bitten && n < 90*bitten; n++) map.cut(size*(fract(r + n*.618034) - .5)*(.3 + .7*bitten), size*(fract(r + n*.381966*1.7) - .5)*(.3 + .7*bitten), size*.11, settings.height > .2 ? .06 : .3)

  // What stands where, once. `shape` then bends and cuts it by the length map.
  const blades = [], plants = [], base = grassTile(settings)
  for (let i = floor(-half); i < ceil(half); i++) for (let j = floor(-half); j < ceil(half); j++) {
    // A piece is small, so each square metre of it is its own. The one from the middle is the field's.
    const [turn, hash] = tileTurn(i, j, settings.seed), tile = i || j ? grassTile({ ...settings, seed: (settings.seed + 211*i + 977*j) >>> 0 }) : base
    for (let b = 0; b < ceil(tile.count*level.keep); b++) {
      const [x, z] = turned(turn, tile.x[b] - .5, tile.z[b] - .5), fx = i + fract(x + .5 + hash), fz = j + fract(z + .5 + shifted(hash))
      if (Math.abs(fx) < half && Math.abs(fz) < half) blades.push([b, fx, fz, turned(turn, cos(tile.heading[b]), sin(tile.heading[b])), hash, tile])
    }
    for (const plant of flowersIn(mixture, [i, j], settings.seed, waves)) if (Math.abs(plant.x) < half*.96 && Math.abs(plant.z) < half*.96) plants.push(plant)
  }
  const mesh = (name, count, material) => {
    const g = new BufferGeometry()
    for (const key of ['position', 'normal', 'color']) g.setAttribute(key, new BufferAttribute(new Float32Array(3*count), 3))
    const m = new Mesh(g, material)
    m.name = name
    m.castShadow = m.receiveShadow = true
    return m
  }
  const rows = blades.map(([b, , , , , tile]) => rowsOf(tile.stem[b], min(level.rows, kinds[settings.type].rows))), index = []
  let count = 0
  for (const r of rows) { for (let k = 1; k < r.length; k++) { const a = count + 2*k - 2; index.push(a, a + 1, a + 2, a + 1, a + 3, a + 2) } count += 2*r.length }
  const green = mesh('Blades', count, leafy('Grass blades'))
  green.geometry.setIndex(index)
  const shapes = {}, heads = plants.length && mesh('Flowers', plants.reduce((n, p) => n + (shapes[p.name] ??= flowerShape(p.name, detail === 'full')).on.length, 0), leafy('Flowers and leaves'))
  if (heads) { const list = []; let from = 0; for (const { name } of plants) { for (const v of shapes[name].index) list.push(from + v); from += shapes[name].on.length } heads.geometry.setIndex(list) }

  function shape() {
    const { position, normal, color } = green.geometry.attributes, p = position.array, n = normal.array, c = color.array
    let at = 0
    for (const [q, [b, x, z, [dx, dz], hash, tile]] of blades.entries()) {
      const wave = waves(x, z), v = map.at(x, z), stem = tile.stem[b], lean = tile.lean[b], tall = tile.height[b]*(1 + settings.waves*wave), limit = v > .996 && !settings.mown ? 1 : min(1, cutLength(v, settings.top, jitterOf((b + .5)/tile.count, hash))/tall)
      const deep = min(settings.height, settings.top*max(v, .03)), wide = tile.width[b]/2*level.widen, tone = 1 + .13*wave
      for (const row of rows[q]) {
        const t = min(row, limit), [out, up] = along(t, tall, lean), w = wide*profile(t, stem), light = lightAt(up, deep, settings.shade)*tone, paler = limit < 1 && row >= limit ? settings.mown ? .1 : .3 : 0
        const rise = 1 - .76*lean*t, run = 2*lean*t, l = hypot(rise, run)
        for (const s of [-1, 1]) {
          const nx = -.45*dx*rise/l - .28*s*dz, ny = 1 + .45*run/l, nz = -.45*dz*rise/l + .28*s*dx, m = hypot(nx, ny, nz)
          p[at] = x + dx*out - dz*w*s; p[at + 1] = up; p[at + 2] = z + dz*out + dx*w*s
          n[at] = nx/m; n[at + 1] = ny/m; n[at + 2] = nz/m
          for (let k = 0; k < 3; k++) c[at + k] = min(1, (tile.colour[3*b + k]*(1 - paler) + straw[k]*paler)*light)
          at += 3
        }
      }
    }
    for (const a of [position, normal, color]) a.needsUpdate = true
    green.geometry.computeBoundingSphere()
    green.geometry.computeBoundingBox()
    if (heads) shapeFlowers()
  }
  function shapeFlowers() {
    const { position, normal, color } = heads.geometry.attributes, p = position.array, n = normal.array, c = color.array
    let at = 0
    for (const plant of plants) {
      const { offset, normal: turnedTo, colour, on, head } = shapes[plant.name], v = map.at(plant.x, plant.z), tall = standing(plant.name, plant.tall, settings.height), whole = v > shareIn(plant.rank), limit = whole ? 1 : min(1, v*settings.top/tall), a = cos(plant.turn), b = sin(plant.turn), dye = detail === 'full' ? [1, 1, 1] : linear(flowers[plant.name].dot), R = detail === 'full' ? plant.size : plant.size*flowers[plant.name].size
      for (let i = 0; i < on.length; i++, at += 3) {
        const t = min(on[i], limit), gone = !whole && head[i] || on[i] > limit && on[i] > 0 ? 0 : 1, k = (detail === 'full' ? plant.size : head[i] ? R : 1)*gone*(on[i] ? 1 : .35 + .65*v), ox = offset[3*i]*k, oy = offset[3*i + 1]*k, oz = offset[3*i + 2]*k, [out, up] = along(t, tall, plant.lean)
        p[at] = plant.x + a*ox - b*oz + a*out; p[at + 1] = max(0, up + oy); p[at + 2] = plant.z + b*ox + a*oz + b*out
        n[at] = a*turnedTo[3*i] - b*turnedTo[3*i + 2]; n[at + 1] = turnedTo[3*i + 1]; n[at + 2] = b*turnedTo[3*i] + a*turnedTo[3*i + 2]
        const light = head[i] ? 1 : lightAt(up + oy, min(settings.height, settings.top*max(v, .03)), settings.shade)
        for (let q = 0; q < 3; q++) c[at + q] = min(1, colour[3*i + q]*(head[i] ? dye[q] : 1)*light)
      }
    }
    for (const a of [position, normal, color]) a.needsUpdate = true
    heads.geometry.computeBoundingSphere()
    heads.geometry.computeBoundingBox()
  }
  const straw = linear(seasons[settings.season].dead), root = new Group(), [soil, rim] = groundSlab(size, settings, base, level.picture)
  root.name = 'Grass'
  root.add(soil, rim, green)
  if (heads) root.add(heads)
  shape()
  let shown = map.version
  /** Shows the length map as it is now. */
  const refresh = () => { if (shown !== map.version) { shown = map.version; shape() } }
  return { root, blades: green, flowers: heads || null, ground: soil, length: map, refresh, settings: { ...settings, flowers: mixture } }
}

/** A turf with the grass's own picture on top, and a rim of soil. */
function groundSlab(size, settings, tile, picture) {
  const half = size/2, dark = underAt(settings, 1), part = (name, material) => {
    const position = [], normal = [], color = [], uv = [], index = []
    return { position, normal, color, uv, index, done: () => {
      const g = new BufferGeometry(), mesh = new Mesh(g, material)
      for (const [key, list, w] of [['position', position, 3], ['normal', normal, 3], ['color', color, 3], ['uv', uv, 2]]) if (list.length) g.setAttribute(key, new BufferAttribute(new Float32Array(list), w))
      g.setIndex(index)
      mesh.name = name
      mesh.receiveShadow = true
      return mesh
    } }
  }
  const top = part('Ground', new MeshStandardMaterial({ name: 'Ground', vertexColors: true, roughness: 1, map: pictureMap(grassPicture(settings, tile, picture)) })), rim = part('Soil', new MeshStandardMaterial({ name: 'Soil', vertexColors: true, roughness: 1 }))
  for (let j = 0; j <= 1; j++) for (let i = 0; i <= 1; i++) { top.position.push(size*i - half, 0, size*j - half); top.normal.push(0, 1, 0); top.color.push(dark, dark, dark); top.uv.push(size*i - half, size*j - half) }
  top.index.push(0, 2, 1, 1, 2, 3)
  const n = min(160, ceil(size*40)), brown = linear(0x5d4632), dusty = linear(0x86694b)
  for (const [ax, az] of [[0, 1], [1, 0], [0, -1], [-1, 0]]) for (let i = 0; i <= n; i++) for (let low = 0; low < 4; low++) {
    const s = size*(i/n - .5), k = rim.position.length/3, x0 = ax*half + az*s, z0 = az*half - ax*s, rough = low && i % n ? .007*noise(x0*40, low*3.1, z0*40) - .002*low : 0, x = x0 + ax*rough, z = z0 + az*rough
    rim.position.push(x, -(.035 + .006*noise(x0*22, 1, z0*22))*low/3, z)
    const nx = ax + .6*noise(x0*90, low*2.3, z0*90), nz = az + .6*noise(z0*90, low*2.3, x0*90), l = hypot(nx, nz) || 1, t = .5 + .5*noise(x0*60, low*1.7, z0*60)
    rim.normal.push(nx/l, 0, nz/l)
    rim.color.push(...brown.map((v, c) => (v + (dusty[c] - v)*t)*(low ? 1 : .6)))
    if (i && low) rim.index.push(k - 5, k - 4, k - 1, k - 1, k - 4, k)
  }
  return [top.done(), rim.done()]
}

/** How many of the blades are drawn at a distance in metres. They get wider instead. */
const keepAt = (d, near) => min(1, (near/max(d, 1e-3))**1.7)
const ranges = { full: { near: 2.2, steps: [0, 2, 3.5, 6, 10, 17, 27], far: 1, plants: 6 }, light: { near: 1.3, steps: [0, 1.2, 2.2, 4, 8, 14], far: .5, plants: 3 } }

/**
 * Grass over the ground of a running app. `outline` is its edge as [x, z] corners, and `ground(x, z)` gives the height.
 * Add `root` to the scene and call `update(camera)` in every frame. Give `ground.material` to the mesh that is the lawn.
 *
 * `push` is GLSL for wind and feet: the body of `vec2 grassPush(vec2 foot, float height, float phase)`, which returns how
 * many metres the top of a blade is moved. Its uniforms are in `uniforms`, and may be declared in `pars`.
 */
export function grassField({ outline, ground = () => 0, cell = .25, bytes, length: shared, flowers: wanted, bloom = 12, month, detail = 'full', far, push, pars = '', uniforms: own = {}, ...rest } = {}) {
  if (!Array.isArray(outline) || outline.length < 3 || !outline.flat().every(Number.isFinite)) throw RangeError('An outline needs three corners or more')
  if (!Object.hasOwn(ranges, detail)) throw RangeError('Invalid detail: ' + detail)
  if (far !== undefined && !(far >= 4 && far <= 200)) throw RangeError('Invalid far: ' + far)
  const settings = grassSettings(rest), reaches = far ?? kinds[settings.type].far*ranges[detail].far, range = { ...ranges[detail], far: reaches, steps: ranges[detail].steps.filter(from => from < reaches) }, mixture = flowerMix({ flowers: wanted, bloom, month, type: settings.type, season: settings.season })
  const xs = outline.map(p => p[0]), zs = outline.map(p => p[1]), map = shared ?? grassLength({ x0: min(...xs), z0: min(...zs), x1: max(...xs), z1: max(...zs), cell, bytes }), tile = grassTile(settings), straw = new Color(seasons[settings.season].dead)
  // The map for the shader: the length, and which side of the outline each cell is on.
  const cells = new Uint8Array(2*map.width*map.height)
  for (let j = 0; j < map.height; j++) for (let i = 0; i < map.width; i++) cells[2*(j*map.width + i) + 1] = 255*clamp(.5 + insideOutline(outline, map.x0 + (i + .5)*map.cell, map.z0 + (j + .5)*map.cell)/map.cell/2)
  const lengths = new DataTexture(cells, map.width, map.height, RGFormat)
  lengths.magFilter = lengths.minFilter = LinearFilter
  lengths.unpackAlignment = 1
  let shown = -1
  const upload = () => { if (shown === map.version) return; shown = map.version; for (let i = 0; i < map.bytes.length; i++) cells[2*i] = map.bytes[i]; lengths.needsUpdate = true }
  upload()

  const uniforms = {
    ...own, grassMap: { value: lengths }, grassArea: { value: new Vector4(map.x0, map.z0, 1/(map.width*map.cell), 1/(map.height*map.cell)) }, grassEye: { value: new Vector3() },
    grassSize: { value: new Vector4(settings.top, settings.height, settings.shade, settings.waves) }, grassFar: { value: new Vector4(range.near, range.far, settings.mown ? 2 : .996, range.plants) }, grassStraw: { value: straw }
  }
  const common = `
    uniform sampler2D grassMap; uniform vec4 grassArea, grassSize, grassFar; uniform vec3 grassEye, grassStraw;
    ${pars}
    ${wavesGLSL}
    ${profileGLSL}
    vec2 grassPush(vec2 foot, float height, float phase) { ${push ?? 'return vec2(0.);'} }
    float grassLight(float y, float deep) { return grassSize.z*.5 + (1. - grassSize.z*.5)*smoothstep(0., 1., y/max(.005, deep*.85)); }
    vec2 grassAlong(float t, float height, float lean) { return vec2(height*lean*t*t, height*t*(1. - .38*lean*t)); }`
  const shaded = (material, attributes, main) => {
    const before = material.onBeforeCompile, key = material.customProgramCacheKey
    material.onBeforeCompile = function (shader, renderer) {
      before.call(this, shader, renderer)
      Object.assign(shader.uniforms, uniforms)
      shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\n' + attributes + common)
        .replace('#include <uv_vertex>', main + '\n#include <uv_vertex>')
        .replace('#include <color_vertex>', '#include <color_vertex>\nvColor.rgb = grassColour;')
        .replace('#include <beginnormal_vertex>', 'vec3 objectNormal = grassNormal;')
        .replace('#include <begin_vertex>', 'vec3 transformed = grassAt;')
    }
    material.customProgramCacheKey = function () { return key.call(this) + '|' + material.name + settings.mown + push + pars }
    return material
  }
  const bladeMaterial = shaded(leafy('Grass blades'), 'attribute vec4 bend, lie, corners; attribute float rank;', `
    float ca = lie.z == 0. ? 1. : lie.z == 2. ? -1. : 0., sa = lie.z == 1. ? 1. : lie.z == 3. ? -1. : 0.;
    vec2 inTile = position.xz - .5, way = vec2(cos(bend.x), sin(bend.x));
    inTile = vec2(ca*inTile.x - sa*inTile.y, sa*inTile.x + ca*inTile.y);
    way = vec2(ca*way.x - sa*way.y, sa*way.x + ca*way.y);
    vec2 part = fract(inTile + .5 + vec2(lie.w, fract(lie.w*37.))), foot = lie.xy + part;
    float level = mix(mix(corners.x, corners.y, part.x), mix(corners.z, corners.w, part.x), part.y);
    vec2 cover = texture2D(grassMap, (foot - grassArea.xy)*grassArea.zw).rg;
    float away = distance(grassEye, vec3(foot.x, level, foot.y)), keep = min(1., pow(grassFar.x/max(away, .001), 1.7)), wave = grassWaves(foot), v = cover.r;
    float there = step(.5, cover.g)*smoothstep(0., .25, (keep*(1. - smoothstep(grassFar.y*.72, grassFar.y, away)) - rank)/keep + (keep < 1. ? 0. : .25));
    bool stem = bend.y < 0.;
    float lean = abs(bend.y), phase = fract(rank*57.31 + lie.w*13.7), tall = position.y*(1. + grassSize.w*wave);
    float limit = v > grassFar.z ? 1. : min(1., v*grassSize.x*(.82 + .36*phase)/tall), t = min(bend.w, limit), deep = min(grassSize.y, grassSize.x*max(v, .03));
    vec2 curve = grassAlong(t, tall, lean)*there;
    vec2 pushed = grassPush(foot, tall*limit, phase)*t*t/max(.01, limit*limit);
    float w = bend.z*grassProfile(t, stem)*pow(max(1., away/grassFar.x), .8)*there;
    float down = min(curve.y*.92, dot(pushed, pushed)/max(.02, 2.*tall));
    vec3 grassAt = vec3(foot.x + way.x*curve.x - way.y*w + pushed.x, level + curve.y - down, foot.y + way.y*curve.x + way.x*w + pushed.y);
    float rise = 1. - .76*lean*t, run = 2.*lean*t, l = length(vec2(rise, run)), s = sign(bend.z);
    vec3 grassNormal = normalize(vec3(-.45*way.x*rise/l - .28*s*way.y, 1. + .45*run/l, -.45*way.y*rise/l + .28*s*way.x));
    vec3 grassColour = mix(color, grassStraw, limit < 1. && bend.w >= limit ? ${settings.mown ? .1 : .3} : 0.)*mix(grassLight(curve.y, deep), 1., .35*smoothstep(8., 30., away))*(1. + .13*wave);`)
  const plantMaterial = shaded(leafy('Flowers and leaves'), 'attribute vec2 part; attribute vec4 plant, habit; attribute vec3 dye;', `
    vec2 foot = plant.xy, way = vec2(cos(plant.z), sin(plant.z));
    vec2 cover = texture2D(grassMap, (foot - grassArea.xy)*grassArea.zw).rg;
    float away = distance(grassEye, vec3(foot.x, habit.x, foot.y)), v = cover.r, rank = habit.w, tall = plant.w;
    float there = step(.5, cover.g)*(1. - smoothstep(grassFar.y*(.3 + .5*rank), grassFar.y*(.5 + .5*rank), away));
    bool whole = v > .6 + .3*fract(rank*7.13);
    float limit = whole ? 1. : min(1., v*grassSize.x/tall), t = min(part.x, limit);
    float gone = (!whole && part.y > .5) || (part.x > limit && part.x > 0.) ? 0. : 1.;
    vec3 off = position*(dye.x < 0. ? 1. : part.y > .5 ? habit.z*sqrt(max(1., away/8.)) : 1.)*(dye.x < 0. ? habit.z : 1.)*gone*(part.x > 0. ? 1. : .35 + .65*v)*there;
    vec2 curve = grassAlong(t, tall, habit.y)*there, pushed = grassPush(foot, tall, rank)*t*t;
    vec3 grassAt = vec3(foot.x + way.x*off.x - way.y*off.z + way.x*curve.x + pushed.x, habit.x + max(0., curve.y + off.y - dot(pushed, pushed)/max(.02, 2.*tall)), foot.y + way.y*off.x + way.x*off.z + way.y*curve.x + pushed.y);
    vec3 grassNormal = vec3(way.x*normal.x - way.y*normal.z, normal.y, way.y*normal.x + way.x*normal.z);
    vec3 grassColour = color*(part.y > .5 ? max(dye, step(dye, vec3(-.5))) : vec3(1.))*(part.y > .5 ? 1. : grassLight(curve.y + off.y, min(grassSize.y, grassSize.x*max(v, .03))));`)

  // One geometry of blades that all levels share. Each draws fewer of them, with fewer steps.
  const position = [], bend = [], color = [], rank = [], first = [], most = kinds[settings.type].rows
  for (let b = 0; b < tile.count; b++) {
    first.push(rank.length)
    for (const t of rowsOf(tile.stem[b], most)) for (const s of [-1, 1]) { position.push(tile.x[b], tile.height[b], tile.z[b]); bend.push(tile.heading[b], tile.stem[b] ? -tile.lean[b] : tile.lean[b], s*tile.width[b]/2, t); color.push(tile.colour[3*b], tile.colour[3*b + 1], tile.colour[3*b + 2]); rank.push((b + .5)/tile.count) }
  }
  const shape = { position: new BufferAttribute(new Float32Array(position), 3), bend: new BufferAttribute(new Float32Array(bend), 4), color: new BufferAttribute(new Float32Array(color), 3), rank: new BufferAttribute(new Float32Array(rank), 1),
    // The shader makes the normals. Without this three.js would shade each triangle flat.
    normal: new BufferAttribute(new Int8Array(4*rank.length).fill(127), 4, true) }
  const root = new Group(), perLevel = range.steps.map((from, n) => {
    const g = new InstancedBufferGeometry(), index = [], rows = max(settings.height > .2 && n < 4 ? 2 : 1, most - n), outer = range.steps[n + 1] ?? range.far, room = ceil(PI*(outer + 1.5)**2 - PI*max(0, from - 1.5)**2) + 16
    for (let b = 0; b < tile.count*keepAt(from, range.near); b++) {
      const all = rowsOf(tile.stem[b], most), used = tile.stem[b] ? n < 3 ? all.map((_, i) => i) : all.length > 4 ? [0, 2, 4, 6] : [0, 1, 2, 3] : Array.from({ length: rows + 1 }, (_, i) => Math.round(i*most/rows))
      for (let k = 1; k < used.length; k++) { const a = first[b] + 2*used[k - 1], c = first[b] + 2*used[k]; index.push(a, a + 1, c, a + 1, c + 1, c) }
    }
    for (const [name, a] of Object.entries(shape)) g.setAttribute(name, a)
    g.setIndex(index)
    return { from, ...instanced(g, { lie: 4, corners: 4 }, room, 'Blades' + n, bladeMaterial) }
  })
  function instanced(g, sizes, room, name, material) {
    const data = Object.entries(sizes).map(([key, size]) => { const a = new InstancedBufferAttribute(new Float32Array(room*size), size); a.setUsage(DynamicDrawUsage); g.setAttribute(key, a); return a })
    g.instanceCount = 0
    const mesh = new Mesh(g, material)
    mesh.name = name
    mesh.frustumCulled = false
    mesh.receiveShadow = true
    root.add(mesh)
    return { mesh, data, room, used: 0 }
  }
  const plantGeometry = (name, full) => {
    const { offset, normal, colour, on, head, index } = flowerShape(name, full), g = new InstancedBufferGeometry(), part = new Float32Array(2*on.length)
    on.forEach((v, i) => { part[2*i] = v; part[2*i + 1] = head[i] })
    for (const [key, a, w] of [['position', offset, 3], ['normal', normal, 3], ['color', colour, 3], ['part', part, 2]]) g.setAttribute(key, new BufferAttribute(a, w))
    g.setIndex(new BufferAttribute(index, 1))
    return g
  }
  const sum = Object.values(mixture).reduce((a, b) => a + b, 0), habits = { plant: 4, habit: 4, dye: 3 }, near = {}
  for (const [name, n] of Object.entries(mixture)) near[name] = instanced(plantGeometry(name, true), habits, ceil(PI*(range.plants + 1.5)**2*(2.2*n + 1)), name[0].toUpperCase() + name.slice(1), plantMaterial)
  const dots = sum && instanced(plantGeometry('daisy', false), habits, min(60000, ceil(PI*range.far**2*(2.2*sum + 1))), 'FlowersFar', plantMaterial)
  root.name = 'GrassField'

  // A flower close by has its own colours and no dye.
  const unseen = [-1, -1, -1], heights = new Map(), known = new Map(), heightAt = (i, j) => { const key = i + ',' + j; let y = heights.get(key); if (y === undefined) heights.set(key, y = fround(ground(i, j))); return y }
  const metre = (i, j) => {
    const key = i + ',' + j
    let m = known.get(key)
    if (m !== undefined) return m
    const middle = insideOutline(outline, i + .5, j + .5)
    if (middle < -.72) m = null
    else {
      const corners = [heightAt(i, j), heightAt(i + 1, j), heightAt(i, j + 1), heightAt(i + 1, j + 1)], lists = {}, dotted = [[], [], []], add = (name, full, ...v) => v.forEach((a, k) => (full ? lists[name] ??= [[], [], []] : dotted)[k].push(...a))
      for (const p of flowersIn(mixture, [i, j], settings.seed, waves)) if (middle > .75 || insideOutline(outline, p.x, p.z) > .02) {
        const u = p.x - i, v = p.z - j, y = (corners[0]*(1 - u) + corners[1]*u)*(1 - v) + (corners[2]*(1 - u) + corners[3]*u)*v, tall = standing(p.name, p.tall, settings.height)
        add(p.name, true, [p.x, p.z, p.turn, tall], [y, p.lean, p.size, p.rank], unseen)
        add(p.name, false, [p.x, p.z, p.turn, tall], [y, p.lean, p.size*flowers[p.name].size, p.rank], linear(flowers[p.name].dot))
      }
      m = { lie: [i, j, ...tileTurn(i, j, settings.seed)], corners, y: (corners[0] + corners[3])/2, near: Object.entries(lists).map(([name, l]) => [name, l.map(v => new Float32Array(v))]), far: dotted.map(v => new Float32Array(v)) }
    }
    known.set(key, m)
    return m
  }
  const put = (to, ...values) => { const n = values[0].length/to.data[0].itemSize; if (to.used + n > to.room) return; values.forEach((v, k) => to.data[k].set(v, to.used*to.data[k].itemSize)); to.used += n }
  const view = new Matrix4(), frustum = new Frustum(), ball = new Sphere(new Vector3(), 0), eye = uniforms.grassEye.value, all = [...perLevel, ...Object.values(near), ...dots ? [dots] : []], lastView = new Matrix4().set(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
  /** Places the grass round this camera. Cheap when it has not moved. */
  function update(camera) {
    upload()
    camera.updateMatrixWorld()
    root.updateWorldMatrix(true, false)
    view.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse).multiply(root.matrixWorld)
    if (view.equals(lastView)) return
    lastView.copy(view)
    frustum.setFromProjectionMatrix(view)
    root.worldToLocal(eye.setFromMatrixPosition(camera.matrixWorld))
    for (const to of all) to.used = 0
    const reach = range.far
    for (let j = floor(max(map.z0, eye.z - reach)); j < min(map.z0 + map.height*map.cell, eye.z + reach); j++) for (let i = floor(max(map.x0, eye.x - reach)); i < min(map.x0 + map.width*map.cell, eye.x + reach); i++) {
      if (hypot(i + .5 - eye.x, j + .5 - eye.z) > reach + .7) continue
      const m = metre(i, j)
      if (!m) continue
      ball.center.set(i + .5, m.y + settings.height/2, j + .5)
      ball.radius = 1 + settings.height
      if (!frustum.intersectsSphere(ball)) continue
      const away = ball.center.distanceTo(eye), closest = max(0, away - .9)
      if (closest < reach) put(perLevel[range.steps.findLastIndex(from => closest >= from)], m.lie, m.corners)
      if (away < range.plants) for (const [name, list] of m.near) put(near[name], ...list)
      else if (sum && away < reach) put(dots, ...m.far)
    }
    for (const { mesh, data, used } of all) {
      mesh.geometry.instanceCount = used
      mesh.visible = used > 0
      for (const a of data) { a.clearUpdateRanges(); if (used) { a.addUpdateRange(0, used*a.itemSize); a.needsUpdate = true } }
    }
  }

  const above = grassPicture(settings, tile, detail === 'full' ? 512 : 256), picture = pictureMap(above), groundMaterial = new MeshStandardMaterial({ name: 'Grass ground', map: picture, roughness: 1 })
  const bloomColour = Object.entries(mixture).reduce((s, [name, n]) => { const c = linear(flowers[name].dot), part = n*PI*flowers[name].size**2; return [s[0] + c[0]*part, s[1] + c[1]*part, s[2] + c[2]*part, s[3] + part] }, [0, 0, 0, 0])
  groundMaterial.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms, { grassBloom: { value: new Vector4(...bloomColour) }, grassFrame: { value: root.matrixWorld }, grassSide: { value: new Vector3(...above.side.map((v, c) => v/above.mean[c])) } })
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nuniform mat4 grassFrame; varying vec3 grassHere;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\ngrassHere = (inverse(grassFrame)*modelMatrix*vec4(transformed, 1.)).xyz;')
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
      uniform sampler2D grassMap; uniform vec4 grassArea, grassSize, grassFar, grassBloom; uniform vec3 grassEye, grassStraw, grassSide; varying vec3 grassHere;\n${wavesGLSL}`)
      .replace('#include <map_fragment>', `
        vec2 here = grassHere.xz;
        // The same picture twice, turned and scaled, so that no square metre is seen to repeat.
        vec3 above = mix(texture2D(map, here).rgb, texture2D(map, mat2(.79, .61, -.61, .79)*here*.731 + .37).rgb, smoothstep(-.25, .25, grassWaves(here*.9 + 7.)));
        float v = texture2D(grassMap, (here - grassArea.xy)*grassArea.zw).r, away = distance(grassEye, grassHere), wave = grassWaves(here), far = smoothstep(grassFar.y*.25, grassFar.y, away);
        float stands = v*grassSize.y;
        above *= 1. + .13*wave;
        // Bitten grass is paler and lets the soil show.
        above = mix(mix(above, grassStraw*.5, .3), above, smoothstep(0., .7, v));
        above *= mix(1. - (1. - grassSize.z)*.75*smoothstep(.02, .25, stands), 1., far);
        // Far away it is seen from the side, where the lit tops hide what is below them.
        above *= mix(vec3(1.), grassSide, far*(1. - clamp(dot(normalize(grassEye - grassHere), vec3(0., 1., 0.)), 0., 1.))*min(1., v*1.5));
        above = mix(above, grassBloom.rgb/max(grassBloom.a, 1e-6), min(.5, grassBloom.a*1.6)*far*smoothstep(.6, .9, v));
        diffuseColor.rgb *= above;`)
  }
  groundMaterial.customProgramCacheKey = () => 'grassGround'
  /** What a picture takes to draw now: triangles and draws. */
  const cost = () => all.reduce((s, { mesh, used }) => ({ triangles: s.triangles + used*mesh.geometry.index.count/3, draws: s.draws + (used > 0) }), { triangles: 0, draws: 0 })
  const metres = to => { if (!(to >= 0)) throw RangeError('Invalid length: ' + to); return min(1, to/settings.top) }
  return {
    root, length: map, settings: { ...settings, flowers: mixture }, ground: { material: groundMaterial }, uniforms, update, cost,
    /** Bitten round a point down to `to` metres. Returns what was eaten, in square metres of full grass. */
    graze: (x, z, radius = .09, to = .02) => map.cut(x, z, radius, metres(to)),
    /** Mown along a line to `to` metres. */
    mow: (from, until, width = .5, to = .04) => map.mow(from, until, width/2, metres(to)),
    grow: amount => map.grow(amount),
    dispose() { for (const { mesh } of all) mesh.geometry.dispose(); for (const o of [bladeMaterial, plantMaterial, groundMaterial, picture, lengths]) o.dispose() }
  }
}
