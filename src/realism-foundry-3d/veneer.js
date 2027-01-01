import { BufferGeometry, DataTexture, Float32BufferAttribute, LinearFilter, LinearMipmapLinearFilter, MeshPhysicalMaterial, MeshStandardMaterial, MirroredRepeatWrapping, RepeatWrapping, SRGBColorSpace } from 'three'
import { noise } from './finishes.ts'

// What a joiner needs: veneer whose grain follows each part, and mouldings. Lengths are metres.

/** A moulding round the inside of a w by d opening, mitred at its corners. profile lists
 * [in from the edge, height] from the frame to the panel. It faces down and in.
 * The same profile listed backwards faces up and out, as the edge of a slab does.
 * sides picks its lengths: 0 and 2 run along X, 1 and 3 along Z. */
export function moulding(w, d, profile, sides = [0, 1, 2, 3]) {
  const position = [], index = [], corners = inset => [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([sx, sz]) => [sx * (w / 2 - inset), sz * (d / 2 - inset)])
  for (const s of sides) {
    const start = position.length / 3
    for (const [inset, y] of profile) {
      const at = corners(inset), a = at[s], b = at[(s + 1) % 4]
      position.push(a[0], y, a[1], b[0], y, b[1])
    }
    for (let k = 0; k < profile.length - 1; k++) {
      const v = start + 2 * k
      index.push(v, v + 1, v + 2, v + 1, v + 3, v + 2)
    }
  }
  const g = new BufferGeometry()
  g.setAttribute('position', new Float32BufferAttribute(position, 3))
  g.setAttribute('uv', new Float32BufferAttribute(new Float32Array(position.length / 3 * 2), 2))
  g.setIndex(index)
  g.computeVertexNormals()
  return g
}

// A table, because the grain of one worktop asks for four million sines. TURN * x is the place of x in it.
const SINES = Float64Array.from({ length: 16384 }, (_, i) => Math.sin(i * Math.PI / 8192)), TURN = 8192 / Math.PI

// Straight walnut grain that ripples round the darker heartwood. It repeats after 1.68 m along X.
export function walnut({ base, contrast = 1 }, seed) {
  const random = noise(4320 + seed), fibres = Float64Array.from({ length: 2048 }, random), scale = 1024 / 1.68
  // noise() again, written out below: the specks are drawn one for each point.
  let state = fibres[2047] * 4294967296 | 0
  return (xs, zs, fine) => {
    // What only the column decides.
    const turn = xs.map(x => x * scale * Math.PI / 512), wave = turn.map(Math.sin)
    return (row, out) => {
      let s = state
      for (let x = 0; x < xs.length / fine; x++) {
        let sum = 0
        for (let v = 0; v < fine; v++) for (let u = 0; u < fine; u++) {
          const t = turn[fine * x + u], y = zs[fine * row + v] * scale
          const d = y + 6 * SINES[TURN * (t + y * .026) & 16383] + 1.8 * SINES[TURN * (t * 3 - y * .037) & 16383]
          const ring = TURN * (d + 19 * SINES[TURN * (d * .032 + wave[fine * x + u]) & 16383])
          s = Math.imul(s, 1664525) + 1013904223 | 0
          // Good and lean years come in spells, or the lines look printed.
          const spell = 1 + .75 * SINES[.037 * ring & 16383]
          sum += .95 + contrast * (spell * (.13 * SINES[.16 * ring & 16383] + .09 * SINES[.47 * ring & 16383] + .06 * SINES[2.4 * ring & 16383])
            + .28 * (fibres[Math.floor(4 * d) & 2047] - .5) + .17 * ((s >>> 0) / 4294967296 - .5))
        }
        sum /= fine * fine
        // Dark lines are brown-black, and not only a darker red.
        const dark = .22 * contrast * Math.max(0, .95 - sum)
        for (let c = 0; c < 3; c++) out[4 * x + c] = base[c] * (sum + dark * (c - 1))
      }
      state = s
    }
  }
}

/** One picture of veneer covers this much wood, [along the grain, across it]. */
export const VENEER = [1.68, .84]
const sheets = new Map()

/** Neutral walnut veneer under lacquer, for vertex or material colours to stain. Lay it with grainUv.
 * sheen is the roughness of the lacquer. A low one is small and has no separate coat. */
export function veneer({ name = 'Lacquered veneer', low = false, sheen = .2, ...options } = {}) {
  // Grain is long and thin, so a small picture keeps its pixels for the way across.
  const [columns, rows] = low ? [64, 128] : [256, 512], key = columns
  if (!sheets.has(key)) {
    const fine = low ? 4 : 2, data = new Uint8Array(columns * rows * 4).fill(255), line = new Float64Array(4 * columns)
    const points = (count, metres) => Float64Array.from({ length: count * fine }, (_, i) => (i + .5) / fine / count * metres)
    const row = walnut({ base: [254, 254, 254] }, 9)(points(columns, VENEER[0]), points(rows, VENEER[1]), fine)
    for (let y = 0, i = 0; y < rows; y++) {
      row(y, line)
      for (let x = 0; x < columns; x++, i += 4) {
        // Dark lines in an almost white ground, so that a stain keeps its own colour.
        const n = line[4 * x]
        data.fill(n < 232 ? n : 255 - 23 * Math.exp((232 - n) / 23), i, i + 3)
      }
    }
    sheets.set(key, data)
  }
  // A copy each, since a model may work on its own.
  const map = new DataTexture(sheets.get(key).slice(), columns, rows)
  // The grain meets itself lengthwise. Across, neighbouring sheets are book-matched.
  map.wrapS = RepeatWrapping
  map.wrapT = MirroredRepeatWrapping
  map.generateMipmaps = true
  map.minFilter = LinearMipmapLinearFilter
  map.magFilter = LinearFilter
  map.anisotropy = 8
  map.colorSpace = SRGBColorSpace
  map.needsUpdate = true
  if (low) return new MeshStandardMaterial({ name, map, roughness: Math.min(1, sheen + .16), ...options })
  // Wood under a coat is dull. What shines is the coat, and most of all at a low angle.
  return new MeshPhysicalMaterial({ name, map, roughness: .55, specularIntensity: .25, clearcoat: 1, clearcoatRoughness: sheen, ...options })
}

/** Map a part from all sides, at scale repeats per metre [along the grain, across it]. Place the part first.
 * along is the axis its grain follows: x, y or z. Each seed is another piece of wood. A part that fits
 * inside one picture never crosses its edge. */
export function grainUv(geometry, along = 'x', seed = 0, scale = [1 / VENEER[0], 1 / VENEER[1]]) {
  const { position, normal } = geometry.attributes, uv = new Float32Array(position.count * 2), axes = []
  const at = { x: i => position.getX(i), y: i => position.getY(i), z: i => position.getZ(i) }
  const facing = { x: i => Math.abs(normal.getX(i)), y: i => Math.abs(normal.getY(i)), z: i => Math.abs(normal.getZ(i)) }
  const [a, b] = ['x', 'y', 'z'].filter(k => k !== along), low = {}, high = {}
  for (let i = 0; i < position.count; i++) {
    // Across the wood is the axis that lies in the face. A cut end shows the two others.
    const end = facing[along](i) > Math.max(facing[a](i), facing[b](i))
    axes.push(end ? a : along, end || facing[a](i) > facing[b](i) ? b : a)
  }
  // Each face starts at the same edge of the sheet, wherever the part stands.
  axes.forEach((axis, n) => {
    const k = axis + n % 2, place = uv[n] = at[axis](n >> 1) * scale[n % 2]
    low[k] = Math.min(low[k] ?? Infinity, place)
    high[k] = Math.max(high[k] ?? -Infinity, place)
  })
  const wide = Math.max(...Object.keys(low).filter(k => k[1] === '1').map(k => high[k] - low[k]))
  const shift = [(seed * .618034 + .13) % 1, (seed * .754878 + .07) % 1 * Math.max(0, 1 - wide)]
  axes.forEach((axis, n) => { uv[n] += shift[n % 2] - low[axis + n % 2] })
  return geometry.setAttribute('uv', new Float32BufferAttribute(uv, 2))
}
