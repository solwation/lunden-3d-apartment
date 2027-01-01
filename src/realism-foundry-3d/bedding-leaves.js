// Large cut-out leaves for a duvet cover and its pillowcase. Every leaf is a
// few brush strokes: points [across, down from the head, half width] in
// centimetres on the flat cut, joined by a smooth curve. Later leaves lie on
// top, with a white gap round them. `cut` strokes leave the white ground.
const ground = [246, 246, 244]
const inks = {
  sand: [[202, 185, 150], [190, 172, 138]],
  grey: [[208, 208, 209], [194, 194, 197]],
  pale: [[166, 190, 194], [138, 168, 176]],
  deep: [[72, 109, 111], [57, 73, 102]],
  cut: [ground, ground],
}

const cover = [
  ['grey', [[2, 23, 6], [3, 41, 6], [1, 62, 3]]],
  ['pale', [[-2, 7, 4], [13, 5, 3.4], [25, 3, 1]]],
  ['sand', [[44, 9, 3], [30, 18, 10], [16, 41, 9.5], [12, 66, 6]], [[21, 79, 7], [22, 100, 7], [21, 115, 2.5]]],
  ['cut', [[39, 14, 2.6], [38, 26, 2.8], [33, 39, 1.6]], [[21, 27, 3], [20, 39, 3.6], [23, 47, 3]], [[53, 18, 2], [50, 26, 2.5], [51, 33, 2]]],
  ['sand', [[63, 15, 3], [82, 20, 5.5], [103, 36, 7], [128, 41, 7], [150, 40, 4]]],
  ['cut', [[82, 13, 2], [89, 21, 2.2], [97, 23, 1.4]], [[112, 47, 1.8], [117, 39, 2], [124, 37, 1.2]], [[134, 47, 1.6], [139, 40, 1.8]]],
  ['grey', [[57, 26, 3.5], [34, 39, 3], [15, 66, 2.8], [8, 92, 2.3], [15, 121, 2.1], [20, 147, 1.9], [14, 175, .8]],
    [[46, 32, 6], [65, 35, 9.5], [85, 43, 6]]],
  ['pale', [[18, 64, 1.4], [34, 54, 6.5], [50, 56, 4.5], [64, 51, 1.4]]],
  ['cut', [[50, 36, 2.2], [57, 46, 3], [61, 53, 2]]],
  ['pale', [[53, 38, 1.5], [60, 48, 2.6], [70, 51, 1.4]]],
  ['grey', [[35, 77, 2.6], [49, 71, 5.4], [66, 65, 3.4], [83, 66, .8]]],
  ['deep', [[26, 147, 1.5], [30, 128, 6], [45, 121, 6.5], [60, 106, 6.5], [78, 98, 3.5], [87, 84, 4.6], [98, 85, .8]],
    [[67, 83, 2.6], [64, 100, 3]], [[50, 98, 2], [51, 113, 2.6]], [[36, 102, 2], [34, 119, 3.4]]],
  ['grey', [[104, 132, .6], [105, 104, 1.7], [97, 85, 3.4], [80, 77, 6], [57, 81, 7], [38, 92, 5.5]],
    [[32, 96, 3], [28, 107, 3.4], [26, 118, 2.5]], [[44, 90, 3.4], [41, 104, 3.8], [44, 117, 2.7]],
    [[57, 85, 4], [55, 100, 3.8], [56, 112, 2.7]], [[71, 81, 4], [72, 94, 3.4], [73, 102, 2.5]]],
  ['grey', [[54, 133, 1.7], [38, 147, 7], [27, 168, 8], [13, 191, 7], [8, 202, 6]]],
  ['pale', [[7, 118, 1.5], [5, 143, 3.8], [4, 157, 3.8], [6, 172, .8]]],
  ['deep', [[1, 81, 1.8], [1, 96, .9]], [[1, 157, 1.8], [2, 191, .8]]],
  ['pale', [[88, 96, 3.4], [82, 104, 7], [72, 126, 10.5], [63, 143, 12.5], [55, 168, 9], [51, 191, 5.5]],
    [[88, 100, 6], [97, 107, 3.8], [99, 126, 1.2]], [[74, 181, 6], [90, 172, 3.8], [107, 172, 1.2]]],
  ['grey', [[69, 198, 3], [86, 196, 3], [103, 196, 1.2]]],
  ['sand', [[25, 200, 3.8], [34, 189, 4.6], [39, 184, 1.7]], [[107, 200, 3.4], [116, 191, 3.8], [120, 186, 1]], [[145, 98, 3], [150, 104, 2.4]]],
  ['grey', [[128, 153, 3.4], [115, 138, 3.8], [120, 117, 6], [131, 102, 6], [139, 113, 7], [145, 143, 7], [148, 172, 4.2]]],
  ['cut', [[140, 126, 1.9], [139, 145, 2.1], [142, 157, 1.5]]],
  ['deep', [[131, 104, 2.1], [128, 121, 3.8], [124, 143, 3.4], [124, 155, 1.7]]],
  ['deep', [[95, 56, 4.6], [99, 66, 5.5], [107, 79, 3.4], [109, 92, .8]], [[105, 51, 3], [112, 62, 3.4], [115, 73, 1.2]]],
  ['cut', [[97, 59, 1.5], [103, 71, 1.5], [106, 83, .6]]],
  ['pale', [[120, 58, 3], [135, 60, 4.6], [150, 58, 3.4]], [[120, 74, 3], [133, 73, 3.4], [150, 71, 3]], [[118, 93, 2.5], [133, 91, 4.6], [150, 85, 4.6]]],
  ['sand', [[117, 62, 2.5], [116, 83, 2.1], [113, 104, 1.3], [110, 118, .4]], [[116, 82, 1.7], [128, 80, 2], [150, 78, 1.9]], [[117, 66, 2], [134, 66, 1.3], [150, 66, 2.4]]],
  ['deep', [[101, 148, 2.5], [120, 157, 3], [137, 168, 2.5], [150, 183, 1.7]],
    [[86, 107, 3], [88, 126, 5], [97, 140, 3.8], [103, 149, 2.5]], [[58, 152, 3.2], [74, 154, 5.5], [93, 148, 4.6], [116, 157, 2.5]],
    [[57, 184, 3.4], [69, 175, 5.5], [90, 164, 5], [112, 164, 4.2], [128, 168, 1.7]], [[97, 198, 3], [107, 181, 5.5], [124, 172, 4.2], [139, 172, 1.7]],
    [[120, 200, 3], [128, 185, 5], [143, 177, 2.5]], [[141, 200, 4.6], [150, 191, 3]]],
]

const sham = [
  ['pale', [[2, 9, 4], [14, 9, 4]], [[2, 23, 5], [15, 23, 4.5]], [[2, 38, 5], [10, 43, 5]]],
  ['sand', [[20, -2, 3], [22, 20, 2.6], [19, 38, 3], [13, 50, 2.4]], [[0, 15, 1.6], [12, 15, 1.8], [21, 11, 2]], [[0, 30, 1.6], [12, 31, 1.8], [21, 27, 2]]],
  ['deep', [[27, 8, 2.4], [29, 20, 3.6], [35, 32, 5.5], [44, 38, 5.5]], [[32, 4, 2], [41, 13, 3.4], [49, 25, 5], [45, 38, 5.5]],
    [[30, 8, 2], [37, 20, 5], [42, 31, 7]], [[15, 51, 2.6], [19, 41, 1]], [[27, 50, 3], [25, 38, 1.8], [25, 27, .8]]],
  ['cut', [[29, 7, .9], [32, 20, 1.5], [39, 33, 1.6]], [[33, 6, .9], [41, 18, 1.6], [45, 29, 1.5]], [[26, 26, .7], [29, 36, 1.2], [36, 44, 1]]],
  ['grey', [[42, 7, 1.2], [53, 15, 3.4], [62, 23, 5]], [[52, 47, 3], [61, 44, 4.6]]],
  ['deep', [[42, 5, 1.4], [52, 5, 2.8], [62, 3, 2.6]]],
]

const reverse = [
  ['sand', [[-4, 8, 3], [14, 9, 6], [38, 15, 7], [66, 11, 7], [92, 14, 6], [118, 8, 3]]],
  ['cut', [[10, 1, 1.6], [16, 9, 2], [25, 11, 1.2]], [[44, 24, 1.6], [47, 14, 1.9], [54, 10, 1.2]], [[74, 2, 1.6], [77, 11, 1.9], [85, 14, 1.1]]],
]

// Turn the points into short tapered pieces along a Catmull-Rom curve.
function strokes(list) {
  return list.map(([ink, ...lines]) => {
    const pieces = []
    for (const line of lines) {
      let last = line[0]
      for (let i = 0; i + 1 < line.length; i++) {
        const around = [line[Math.max(i - 1, 0)], line[i], line[i + 1], line[Math.min(i + 2, line.length - 1)]]
        for (let step = 1; step <= 7; step++) {
          const t = step / 7
          const next = [0, 1, 2].map(k => {
            const [a, b, c, d] = around.map(p => p[k])
            return b + t * (c - a) / 2 + t * t * (a - 2.5 * b + 2 * c - d / 2) + t ** 3 * (1.5 * b - a / 2 - 1.5 * c + d / 2)
          })
          next[2] = Math.max(next[2], .3)
          pieces.push([...last, ...next])
          last = next
        }
      }
    }
    return { ink, pieces }
  }).reverse()
}

const gap = 1.1
const art = { cover: strokes(cover), sham: strokes(sham), reverse: strokes(reverse) }

// Only the pieces near a small square can colour it, so find them once for each.
const cell = 3
const near = new Map()
function around(name, x, y) {
  const i = Math.floor(x / cell), j = Math.floor(y / cell)
  const key = `${name} ${i} ${j}`
  if (!near.has(key)) {
    const cx = (i + .5) * cell, cy = (j + .5) * cell
    near.set(key, art[name].map(({ ink, pieces }) => ({ ink, pieces: pieces.filter(([ax, ay, ar, bx, by, br]) => {
      const reach = Math.max(ar, br) + gap + 1 + cell / 2
      return cx > Math.min(ax, bx) - reach && cx < Math.max(ax, bx) + reach && cy > Math.min(ay, by) - reach && cy < Math.max(ay, by) + reach
    }) })).filter(layer => layer.pieces.length))
  }
  return near.get(key)
}

// How far outside the leaf a point is; negative inside.
function outside(pieces, x, y) {
  let best = 9
  for (const [ax, ay, ar, bx, by, br] of pieces) {
    const dx = bx - ax, dy = by - ay
    const t = Math.min(1, Math.max(0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)))
    const ox = x - ax - t * dx, oy = y - ay - t * dy
    best = Math.min(best, Math.sqrt(ox * ox + oy * oy) - ar - t * (br - ar))
  }
  return best
}

// `blur` is the width of an edge in centimetres, one pixel of the map.
function paint(name, x, y, blur) {
  const colour = [0, 0, 0]
  let left = 1
  const lay = (rgb, amount) => {
    for (let k = 0; k < 3; k++) colour[k] += rgb[k] * left * amount
    left *= 1 - amount
  }
  const wash = .5 + .3 * Math.sin(x * .11 + 1.7 * Math.sin(y * .07)) + .2 * Math.sin(y * .19 - x * .05)
  const mottle = 1 + .012 * (Math.sin(x * .83 + 2 * Math.sin(y * .31)) + Math.sin(y * .67 + 2 * Math.sin(x * .29)))
  for (const { ink, pieces } of around(name, x, y)) {
    const d = outside(pieces, x, y)
    const cover = Math.min(1, Math.max(0, .5 - d / blur))
    if (cover) {
      const [light, dark] = inks[ink]
      lay(light.map((c, k) => (c + (dark[k] - c) * wash) * (ink === 'cut' ? 1 : mottle)), cover)
    }
    if (ink !== 'cut') lay(ground, Math.min(1, Math.max(0, .5 - (d - gap) / blur)))
    if (left < .004) break
  }
  lay(ground, 1)
  return colour
}

// x runs towards the head and z across, in metres on the model's cut. The model's
// cover is smaller than a real one of 150 x 200 cm, so the print is drawn at four
// fifths of its size and keeps most of the leaves.
export function cutLeaves(x, z, cuff, isCase, pixel) {
  const scale = 100 / .8
  if (isCase) return paint('sham', z / .672 * 60, (.412 - x) / .412 * 50, pixel * 110)
  if (cuff) return paint('reverse', z * scale, (1.442 - x) * 100, pixel * scale)
  return paint('cover', 75 + (z - .432) * scale, 20 + (1.442 - x) * scale, pixel * scale)
}
