import { Box3, BufferAttribute, BufferGeometry, ClampToEdgeWrapping, Color, DataTexture, DoubleSide, LinearFilter, LinearMipmapLinearFilter, Mesh, MeshStandardMaterial, RepeatWrapping, SkinnedMesh, SRGBColorSpace, Vector3 } from 'three'
import { drain, mapped, never } from './steps.js'

// One mesh for a low-detail person from people.js, so that a room full of them costs a draw call
// each. Colours move to the vertices, and every map that can be seen at room distance shares one
// picture. A second picture holds the roughness and metalness of each part.

const { abs, ceil, floor, hypot, max, min, round } = Math
const gutter = 8, block = 4 // Texels round each piece, and how many of them share one roughness.
const grain = .012 // A cloth's weave or stitch that repeats within 12 mm is only its mean from a few metres.
const widest = [384, 256] // Longer runs of a pattern are drawn at half the size.
const up = (v, step) => ceil(v/step)*step

// The place in a map's data of a texel beside it, as the map repeats or stops.
const inside = (v, n, wrap) => wrap === RepeatWrapping ? ((v % n) + n) % n : max(0, min(n - 1, v))
const uvOf = (geometry, map) => geometry.attributes[map.channel ? 'uv' + map.channel : 'uv']

/** Metres on the surface for one repeat of a map, or Infinity for one that never repeats. */
function repeatOf({ attributes: { position }, index }, uv) {
  let metres = 0, turns = 0, low = Infinity, high = -Infinity
  for (let i = 0; i < uv.count; i++) for (const v of [uv.getX(i), uv.getY(i)]) { low = min(low, v); high = max(high, v) }
  if (low >= 0 && high <= 1) return Infinity
  for (let t = 0; t < index.count; t += 3) for (let k = 0; k < 3; k++) {
    const a = index.getX(t + k), b = index.getX(t + (k + 1) % 3)
    metres += hypot(position.getX(a) - position.getX(b), position.getY(a) - position.getY(b), position.getZ(a) - position.getZ(b))
    turns += hypot(uv.getX(a) - uv.getX(b), uv.getY(a) - uv.getY(b))
  }
  return metres/turns
}

/** The mean of one channel of a map, as light for a colour map. */
function mean(map, k) {
  const { data } = map.image, one = new Color()
  let sum = 0
  for (let i = k; i < data.length; i += 4) sum += map.colorSpace === SRGBColorSpace ? one.setRGB(data[i]/255, 0, 0, SRGBColorSpace).r : data[i]/255
  return sum/(data.length/4)
}

/**
 * Lays a map's triangles on one stretch of it. A picture of pictures cannot repeat, so each triangle moves by
 * whole repeats to the start, and a vertex between two that move differently is written twice.
 */
function unroll({ index }, uv, turns) {
  const from = [], at = [], drawn = [], copies = new Map(), low = [Infinity, Infinity], high = [-Infinity, -Infinity]
  for (let t = 0; t < index.count; t += 3) {
    const ids = [0, 1, 2].map(k => index.getX(t + k)), shift = [0, 1].map(k => turns[k] && floor(min(...ids.map(i => uv.getComponent(i, k))) + 1e-5))
    for (const i of ids) {
      const key = i + (shift[0] + 512)*2**20 + (shift[1] + 512)*2**30
      if (!copies.has(key)) {
        copies.set(key, from.length)
        from.push(i)
        for (const k of [0, 1]) { const v = uv.getComponent(i, k) - shift[k]; at.push(v); low[k] = min(low[k], v); high[k] = max(high[k], v) }
      }
      drawn.push(copies.get(key))
    }
  }
  return { from, at, drawn, low, high }
}

/** What each byte of a colour map becomes when `change` has worked on its light. */
const brighter = change => Float32Array.from({ length: 256 }, (_, i) => i).reduce((out, i) => {
  const c = change(new Color().setRGB(i/255, i/255, i/255, SRGBColorSpace)).convertLinearToSRGB()
  out.set([c.r*255, c.g*255, c.b*255], 4*i)
  return out
}, new Float32Array(1024))

/** Places the pieces in rows and gives the picture's size. */
function pack(cells) {
  const sorted = [...cells].sort((a, b) => b.height - a.height || b.width - a.width), most = max(...cells.map(c => c.width))
  let best
  for (let width = up(most, 64); width <= max(most, 1024); width += 64) {
    let x = 0, y = 0, row = 0
    const spots = sorted.map(cell => {
      if (x + cell.width > width) { x = 0; y += row; row = 0 }
      const spot = [x, y]
      x += cell.width; row = max(row, cell.height)
      return spot
    }), height = y + row
    if (!best || width*height < best.width*best.height) best = { width, height, spots }
  }
  sorted.forEach((cell, n) => { [cell.x, cell.y] = best.spots[n] })
  return best
}

const picture = (name, data, width, height, extra) => Object.assign(new DataTexture(data, width, height), { name, wrapS: ClampToEdgeWrapping, wrapT: ClampToEdgeWrapping,
  magFilter: LinearFilter, minFilter: LinearMipmapLinearFilter, generateMipmaps: true, needsUpdate: true }, extra)

/**
 * Replaces the opaque meshes among `pieces`, children of `root` that share a skeleton or have none, with one
 * called Figure. Each part keeps its own run of vertices, listed in userData.parts for figurePart. Transparent
 * pieces stay as they are, since they are drawn after the rest.
 */
export function mergeFigure(root, pieces) { return drain(mergeSteps(root, pieces)) }

export function* mergeSteps(root, pieces, spent = never) {
  const solid = pieces.filter(({ material }) => !material.transparent), cells = [], plain = new Map(), cutout = max(...solid.map(p => p.material.alphaTest))
  const parts = yield* mapped(solid, mesh => {
    const { geometry, material } = mesh, { map, roughnessMap, metalnessMap } = material, tint = material.color.clone()
    const uv = map && uvOf(geometry, map), seen = map && repeatOf(geometry, uv) > grain
    if (map && !seen) [tint.r, tint.g, tint.b] = [tint.r*mean(map, 0), tint.g*mean(map, 1), tint.b*mean(map, 2)]
    // Fine cloth has a pale bloom at the edges. From afar that is a little light over all of it.
    const glow = colour => colour.multiplyScalar(1 - .157*material.sheen).add(material.sheenColor.clone().multiplyScalar(bloom*material.sheen))
    if (material.sheen && !seen) glow(tint)
    // A finish painted on the same outline as a visible map keeps its pattern.
    const own = seen && roughnessMap?.channel === map.channel && metalnessMap?.channel === map.channel
    const finish = [[material.roughness, roughnessMap, 1], [material.metalness, metalnessMap, 2]].map(([value, m, k]) => own || !m || !value ? value : value*mean(m, k))
    let cell, spread
    if (seen) {
      spread = unroll(geometry, uv, [map.wrapS, map.wrapT].map(wrap => wrap === RepeatWrapping))
      const size = [map.image.width, map.image.height], start = [], count = []
      for (const k of [0, 1]) {
        while (size[k] > 16 && (spread.high[k] - spread.low[k])*size[k] > (abs(spread.high[k] - spread.low[k]) > 1 ? widest[k] : Infinity)) size[k] /= 2
        start[k] = floor(spread.low[k]*size[k]); count[k] = ceil(spread.high[k]*size[k]) - start[k]
      }
      cells.push(cell = { map, tones: material.sheen && brighter(glow), own: own && material, finish, size, start, width: up(count[0] + 2*gutter, block), height: up(count[1] + 2*gutter, block), alpha: material.alphaTest && cutout/material.alphaTest })
    } else {
      const key = finish.map(v => round(v*255)).join()
      if (!plain.has(key)) { plain.set(key, cell = { finish, width: 4*block, height: 4*block }); cells.push(cell) }
      cell = plain.get(key)
    }
    return { mesh, tint, cell, ...spread ?? { from: Array.from({ length: geometry.attributes.position.count }, (_, i) => i), drawn: geometry.index.array } }
  }, spent)

  const { width, height } = pack(cells), total = new Float32Array(4*width*height).fill(255), wide = width/block, tall = height/block, finish = new Uint8Array(4*wide*tall).fill(255)
  for (const { map, tones, own, alpha, finish: [rough, metal], size, start, x, y, width: w, height: h } of cells) {
    if (map) {
      const { data, width: across, height: rows } = map.image, [sx, sy] = [across/size[0], rows/size[1]], share = 1/(sx*sy)
      const columns = Int32Array.from({ length: w*sx }, (_, i) => 4*inside(i + (start[0] - gutter)*sx, across, map.wrapS))
      for (let j = 0; j < h; j++) total.fill(0, 4*((y + j)*width + x), 4*((y + j)*width + x + w))
      for (let j = 0; j < h; j++) for (let b = 0; b < sy; b++) {
        if (spent()) yield
        const line = 4*across*inside((j - gutter + start[1])*sy + b, rows, map.wrapT)
        let at = 4*((y + j)*width + x)
        for (let i = 0; i < w; i++, at += 4) for (let a = 0; a < sx; a++) {
          const from = line + columns[i*sx + a]
          for (let k = 0; k < 3; k++) total[at + k] += (tones ? tones[4*data[from + k] + k] : data[from + k])*share
          total[at + 3] += alpha ? data[from + 3]*share*alpha : 255*share
        }
      }
    }
    for (let j = 0; j < h/block; j++) for (let i = 0; i < w/block; i++) {
      if (!(i & 15) && spent()) yield
      const at = 4*((y/block + j)*wide + x/block + i), painted = (m, k) => {
        const { data, width, height } = m.image
        let sum = 0
        for (let n = 0; n < block*block; n++) {
          const u = floor((block*i + n % block + .5 - gutter + start[0])/size[0]*width), v = floor((block*j + floor(n/block) + .5 - gutter + start[1])/size[1]*height)
          sum += data[4*(inside(v, height, m.wrapT)*width + inside(u, width, m.wrapS)) + k]
        }
        return sum/(block*block)
      }
      finish[at + 1] = round(rough*(own ? painted(own.roughnessMap, 1) : 255))
      finish[at + 2] = round(metal*(own ? painted(own.metalnessMap, 2) : 255))
    }
  }

  if (spent()) yield
  // Not `from`, which takes 200 ms in Chrome for what the constructor copies in one.
  const colour = new Uint8ClampedArray(total)
  if (spent()) yield
  const count = parts.reduce((sum, p) => sum + p.from.length, 0), geometry = new BufferGeometry(), spans = {}, index = []
  // Every attribute that some part has, and 0 where the others lack it.
  const gather = (find, itemSize, Type = Float32Array, normalized = false) => {
    const data = new Type(count*itemSize)
    let first = 0
    for (const { mesh, from } of parts) {
      const source = find(mesh.geometry)
      if (source) from.forEach((i, n) => { for (let k = 0; k < itemSize; k++) data[(first + n)*itemSize + k] = source.array[i*itemSize + k] })
      first += from.length
    }
    return new BufferAttribute(data, itemSize, normalized)
  }
  for (const name of ['position', 'normal', 'skinIndex', 'skinWeight', '_cloth']) {
    const like = parts.map(p => p.mesh.geometry.attributes[name]).find(Boolean)
    if (spent()) yield
    if (like) geometry.setAttribute(name, gather(g => g.attributes[name], like.itemSize, like.array.constructor, like.normalized))
  }
  const colours = new Float32Array(3*count), uvs = new Float32Array(2*count)
  let first = 0
  for (const { mesh, tint, cell, from, at, drawn } of parts) {
    if (spent()) yield
    const shade = mesh.material.vertexColors && mesh.geometry.attributes.color
    from.forEach((i, n) => {
      ['r', 'g', 'b'].forEach((k, c) => { colours[3*(first + n) + c] = min(1, tint[k]*(shade ? shade.getComponent(i, c) : 1)) })
      uvs[2*(first + n)] = (cell.x + (at ? at[2*n]*cell.size[0] - cell.start[0] + gutter : cell.width/2))/width
      uvs[2*(first + n) + 1] = (cell.y + (at ? at[2*n + 1]*cell.size[1] - cell.start[1] + gutter : cell.height/2))/height
    })
    for (const i of drawn) index.push(first + i)
    spans[mesh.name] = [first, from.length]
    first += from.length
  }
  geometry.setAttribute('color', new BufferAttribute(colours, 3))
  geometry.setAttribute('uv', new BufferAttribute(uvs, 2))
  geometry.setIndex(index)
  // Live expressions: a target for each name that some part has, still where the others lack it.
  const names = new Set(parts.flatMap(({ mesh }) => (mesh.geometry.morphAttributes.position ?? []).map(target => target.name)))
  for (const key of ['position', 'normal']) if (parts.some(({ mesh }) => mesh.geometry.morphAttributes[key])) {
    geometry.morphTargetsRelative = true
    geometry.morphAttributes[key] = yield* mapped([...names], name => Object.assign(gather(g => g.morphAttributes[key]?.find(target => target.name === name), 3), { name }), spent)
  }

  const [{ mesh: skin }] = parts, sheet = picture('figure finish', finish, wide, tall)
  const material = new MeshStandardMaterial({ name: 'figure', vertexColors: true, map: picture('figure', new Uint8Array(colour.buffer), width, height, { colorSpace: SRGBColorSpace, anisotropy: 4 }),
    roughnessMap: sheet, metalnessMap: sheet, roughness: 1, metalness: 1, alphaTest: cutout, side: solid.some(p => p.material.side === DoubleSide) ? DoubleSide : skin.material.side })
  const figure = new (skin.isSkinnedMesh ? SkinnedMesh : Mesh)(geometry, material)
  figure.name = 'Figure'
  figure.userData.parts = spans
  if (skin.isSkinnedMesh) figure.bind(skin.skeleton, skin.bindMatrix)
  names.forEach(name => {
    const { morphTargetDictionary: at, morphTargetInfluences: weights } = solid.find(p => name in (p.morphTargetDictionary ?? {}))
    figure.morphTargetInfluences[figure.morphTargetDictionary[name]] = weights[at[name]]
  })
  root.children[root.children.indexOf(skin)] = figure
  figure.parent = root; skin.parent = null
  for (const piece of solid.slice(1)) root.remove(piece)
  // Glass seen from both sides would be drawn once for each.
  for (const { material } of pieces) if (material.transparent) material.forceSinglePass = true
  return figure
}
// How much of the bloom a figure shows on the whole, for the same mean brightness as the separate cloth.
const bloom = .1

/** A part of a person by name: its own mesh, or its run of vertices in the merged one, also after a GLB round trip. */
export function figurePart(root, name) {
  const own = root.getObjectByName(name)
  if (own) return own
  const figure = root.getObjectByName('Figure'), span = figure?.userData.parts?.[name]
  if (!span) return
  const geometry = new BufferGeometry()
  for (const [key, { array, itemSize, normalized }] of Object.entries(figure.geometry.attributes))
    geometry.setAttribute(key, new BufferAttribute(array.subarray(span[0]*itemSize, (span[0] + span[1])*itemSize), itemSize, normalized))
  const all = figure.geometry.index.array, index = new (span[1] > 65535 ? Uint32Array : Uint16Array)(all.length)
  let count = 0
  for (let k = 0; k < all.length; k++) if (all[k] >= span[0] && all[k] < span[0] + span[1]) index[count++] = all[k] - span[0]
  geometry.setIndex(new BufferAttribute(index.slice(0, count), 1))
  return { name, geometry, isSkinnedMesh: figure.isSkinnedMesh, skeleton: figure.skeleton }
}

/** The space a part fills as it is posed now, in world metres. Cloth or skin that is left out under another layer does not count. */
export function partBox(root, name) {
  root.updateWorldMatrix(true, true)
  const own = root.getObjectByName(name)
  const box = new Box3(), at = new Vector3()
  if (own?.isMesh && own.geometry.index) {
    for (const i of new Set(own.geometry.index.array)) box.expandByPoint(own.getVertexPosition(i, at).applyMatrix4(own.matrixWorld))
    return box
  }
  if (own) return box.setFromObject(own, true)
  const figure = root.getObjectByName('Figure'), span = figure?.userData.parts?.[name]
  if (!span) return
  for (let i = span[0]; i < span[0] + span[1]; i++) box.expandByPoint(figure.getVertexPosition(i, at).applyMatrix4(figure.matrixWorld))
  return box
}
