import * as THREE from 'three'

const height = 2.02
const reachAt = t => .55 * (1 - t) ** .9 + .07

// The old inner skirts used one rotation and a tint per vertex. Retain the
// random sequence so mounted bulbs, baubles and subsequent pieces stay put.
function skipSkirts(decor) {
  const tiers = decor.compact ? 9 : 15
  for (let i = 0; i < tiers; i++) {
    const radius = reachAt((i / tiers) ** 1.05) * .65
    const teeth = Math.max(8, Math.round(radius * (decor.compact ? 24 : 38)))
    const vertices = (2 * teeth + 1) * (decor.compact ? 3 : 4)
    for (let j = 0; j <= vertices; j++) decor.random()
  }
}

// A shoot is about 100 mm long and 54 mm across. Rasterise individual
// needles once, including a stem and variation along each blade.
function needlePixels(width, height) {
  const pixels = new Uint8Array(width * height * 4)
  // Use green even in transparent texels to avoid a dark fringe in mipmaps.
  for (let i = 0; i < pixels.length; i += 4) pixels.set([160, 180, 145, 0], i)
  function stroke(x, y, dx, dy, radius, brightness, stem = false) {
    for (let a = Math.floor(x - radius); a <= x + dx + radius; a++) {
      if (a < 0 || a >= width) continue
      for (let b = Math.floor(y + Math.min(0, dy) - radius); b <= y + Math.max(0, dy) + radius; b++) {
        if (b < 0 || b >= height) continue
        const u = Math.max(0, Math.min(1, ((a - x) * dx + (b - y) * dy) / (dx * dx + dy * dy)))
        const d = Math.hypot(a - x - u * dx, b - y - u * dy) / radius
        if (d > 1 - .38 * u * u) continue
        const v = brightness * (.6 + .4 * u) * (1 - .28 * d)
        pixels.set(stem ? [205, 48, 23, 255] : [v * .93, v, v * .86, 255], 4 * (a + b * width))
      }
    }
  }
  stroke(0, height / 2, width * .96, 0, width * .016, 1, true)
  for (let i = 0; i < 25; i++) {
    const t = i / 25
    for (const sign of [-1, 1]) {
      const phase = i * 2.4 + sign
      const x = width * (.015 + .77 * t + .007 * sign)
      const reach = .41 - .22 * t ** 4 + .05 * Math.sin(phase)
      stroke(x, height / 2, width * (.12 + .08 * t + .02 * Math.cos(phase)), sign * height * reach,
        width * .011, 214 + 40 * Math.sin(phase * 3))
    }
  }
  return pixels
}

// Cache only the two immutable patterns. A host can edit or dispose of
// each piece's own texture without affecting the next decoration.
const needlePatterns = new Map()
function needleMap(compact) {
  const width = compact ? 128 : 256, height = width / 2
  if (!needlePatterns.has(width)) needlePatterns.set(width, needlePixels(width, height))
  const pixels = needlePatterns.get(width).slice()
  const map = new THREE.DataTexture(pixels, width, height)
  map.magFilter = THREE.LinearFilter
  map.minFilter = THREE.LinearMipmapLinearFilter
  map.generateMipmaps = map.needsUpdate = true
  return map
}

// Several rows cross at the woody axis. Wind the underside separately so
// its lighter green survives glTF export without a custom shader.
function sprigGeometry(compact, light) {
  const positions = [], uv = [], colors = [], indices = []
  const rows = light ? 1 : compact ? 2 : 3
  for (let i = 0; i < rows; i++) {
    const angle = light ? .61 : Math.PI * ((i + .5) / rows - .5)
    for (const face of [1, -1]) {
      const k = positions.length / 3
      for (const [x, z] of [[0, -1], [0, 1], [1, 1], [1, -1]]) {
        positions.push(x * 1.08, .27 * z * Math.sin(angle), .27 * z * Math.cos(angle))
        uv.push(x, (z + 1) / 2)
        colors.push(...(face > 0 ? [.61, .7, .54] : [1, 1, 1]))
      }
      if (face > 0) indices.push(k, k+1, k+2, k, k+2, k+3)
      else indices.push(k, k+2, k+1, k, k+3, k+2)
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  g.setIndex(indices)
  g.computeVertexNormals()
  return g
}

function branches(decor) {
  const whorls = decor.compact ? 10 : 15
  const sprigs = []
  const tips = []
  const along = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), side = new THREE.Vector3()
  const basis = new THREE.Matrix4(), turn = new THREE.Quaternion(), scale = new THREE.Vector3()
  const inner = new THREE.Color(0x0c2615), outer = new THREE.Color(0x366536)
  const sprig = (at, dir, length, fresh, tint) => {
    along.copy(dir).normalize()
    side.crossVectors(along, up)
    // The upright leader has no horizontal: any side will do.
    if (side.lengthSq() < 1e-6) side.set(1, 0, 0)
    side.normalize()
    const normal = new THREE.Vector3().crossVectors(side, along)
    basis.makeBasis(along, normal, side)
    turn.setFromRotationMatrix(basis)
    const matrix = new THREE.Matrix4().compose(at, turn, scale.set(length, .105, .105))
    if (tint) {
      sprigs.push({ matrix, color: tint })
      return
    }
    const color = inner.clone().lerp(outer, Math.min(1, fresh)).multiplyScalar(.85 + .3 * decor.random())
    // Some sprigs bluer, some yellower, as on a real spruce.
    color.offsetHSL(.03 * (decor.random() - .5), 0, 0)
    sprigs.push({ matrix, color })
  }
  for (let w = 0; w < whorls; w++) {
    const t = (w + decor.random() * .5) / whorls
    const y = .55 + (height - .62) * t
    const reach = reachAt(t)
    const branches = Math.max(4, Math.round((decor.compact ? 7 : 9) * (1 - .4 * t)))
    const offset = 6.283 * decor.random()
    for (let b = 0; b < branches; b++) {
      const a = offset + 6.283 * (b + .35 * (decor.random() - .5)) / branches
      const length = reach * (.8 + .35 * decor.random())
      const out = new THREE.Vector3(Math.cos(a), 0, Math.sin(a))
      const steps = Math.max(2, Math.round(length / (decor.compact ? .078 : .055)))
      let previous = new THREE.Vector3(0, y, 0)
      for (let s = 1; s <= steps; s++) {
        const k = s / steps
        // Up a little from the trunk, then drooping toward the tip.
        const point = new THREE.Vector3(0, y, 0).addScaledVector(out, length * k)
        point.y += length * (.22 * k - .42 * k * k)
        const dir = point.clone().sub(previous)
        const size = (decor.compact ? .17 : .14) * (1 - .3 * k) + .02
        sprig(previous, dir, dir.length() * 1.35, k)
        if (k < .95) {
          for (const sign of [-1, 1]) {
            const shoot = dir.clone().applyAxisAngle(up, sign * (.7 + .25 * decor.random()))
            shoot.y -= .25 * dir.length()
            sprig(point, shoot, size, k + .2)
          }
          // A shoot hanging below the branch fills the gap to the whorl under it.
          if (s % 2 === 1) sprig(point, dir.clone().setY(-1.1 * Math.hypot(dir.x, dir.z)), size * .85, k * .7)
        }
        previous = point
      }
      // A second fan between the bar's whorls softens the serrated silhouette.
      const fan = new THREE.Vector3(Math.cos(a + .24), -.42, Math.sin(a + .24))
      for (let i = 0; i < (decor.compact ? 1 : 4); i++) {
        const reachRatio = .46 + .08 * i
        const base = new THREE.Vector3(0, y - .025, 0).addScaledVector(out, length * reachRatio)
        const dir = fan.clone().applyAxisAngle(up, i % 2 ? .4 : -.18)
        sprig(base, dir, .06 + .29 * length, .32 + .12 * i)
      }
      if (decor.compact) {
        // Fill between the more widely spaced tiers with a hanging fork.
        // Reuse the sister shoot's pigment to preserve the seed sequence.
        const fork = out.clone().multiplyScalar(.34 * length).setY(y)
        const droop = fan.clone().setY(-.85).applyAxisAngle(up, -.72)
        sprig(fork, droop, .105 + .32 * length, 0, sprigs.at(-1).color)
      }
      tips.push(previous)
      // Older, shaded growth between the branches, near the trunk.
      const fill = new THREE.Vector3(Math.cos(a + 3.14 / branches), -.25 - .3 * decor.random(), Math.sin(a + 3.14 / branches))
      sprig(new THREE.Vector3(0, y - .02, 0), fill, reach * (decor.compact ? .81 : .62), 0)
    }
  }
  // The leader: the crown's upright top shoot, below the star.
  for (let k = 0; k < 3; k++) {
    const at = new THREE.Vector3(0, height - .3 + k * .1, 0)
    sprig(at, new THREE.Vector3(0, 1, 0), .13, .9)
    for (const a of [0, 2.1, 4.2]) sprig(at, new THREE.Vector3(Math.cos(a + k), -.4, Math.sin(a + k)), .09 - .02 * k, 1)
  }
  if (decor.frame) {
    for (const sprig of sprigs) {
      sprig.matrix.premultiply(decor.frame)
      decor.treeSprays.push(sprig)
    }
  } else addSprays(decor, sprigs)
  return tips
}

export function addSprays(decor, sprigs, light = false, name = 'Fir sprigs') {
  const geometry = sprigGeometry(decor.compact, light)
  const needles = new THREE.InstancedMesh(geometry, new THREE.MeshStandardMaterial({ name: 'Spruce needles', roughness: .89, vertexColors: true, map: needleMap(decor.compact), alphaTest: .34 }), sprigs.length)
  needles.name = name
  sprigs.forEach(({ matrix, color }, i) => {
    needles.setMatrixAt(i, matrix)
    needles.setColorAt(i, color.clone().multiplyScalar(1.5))
  })
  decor.root.add(needles)
}

function star() {
  const positions = []
  for (const side of [-1, 1]) {
    for (let i = 0; i < 10; i++) {
      positions.push(0, 0, side * .021)
      for (const j of [i, i + side]) {
        const r = j % 2 ? .029 : .067
        const a = Math.PI / 2 + j * Math.PI / 5
        positions.push(r * Math.cos(a), r * Math.sin(a), 0)
      }
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.computeVertexNormals()
  return g
}

function base(decor) {
  const sides = decor.compact ? 24 : 48
  const skirt = (r, h, color) => decor.place(new THREE.CylinderGeometry(r, r, h, sides).translate(0, h / 2, 0), decor.felt, color)
  skirt(.5, .01, 0xa3222a)
  skirt(.46, .012, 0xf2efe8)
  const stand = new THREE.LatheGeometry([[0, .012], [.14, .012], [.17, .265], [.17, .272], [.16, .272], [.159, .25], [0, .25]]
    .map(([r, h]) => new THREE.Vector2(r, h)), sides)
  // Three r170 leaves the last lathe normal as long as the final profile edge.
  stand.normalizeNormals()
  decor.place(stand, decor.brass, 0xb3823e)
  decor.place(new THREE.TorusGeometry(.166, .009, decor.compact ? 5 : 6, sides).rotateX(Math.PI / 2).translate(0, .271, 0), decor.brass, 0xe7bd61)
  decor.place(new THREE.CylinderGeometry(.008, .034, height - .24, 10).translate(0, (height + .24) / 2, 0), decor.matte, 0x3e2616)
  // Three parcels with crossed bands, seated on the felt.
  for (const [x, z, w, h, color] of [[.22, .18, .16, .12, 0xa3121f], [-.2, .2, .13, .1, 0xe4b84c], [.02, .32, .11, .14, 0x21584a]]) {
    const turn = .6 * (decor.random() - .5)
    const place = (g, y, mat, c) => decor.place(g.rotateY(turn).translate(x, .012 + y, z), mat, c)
    const tie = color === 0xa3121f ? 0xe8c25a : decor.ribbonColours[0]
    place(new THREE.BoxGeometry(w, h, w), h / 2, decor.matte, color)
    place(new THREE.BoxGeometry(w + .002, h + .001, .018), (h + .001) / 2, decor.velvet, tie)
    place(new THREE.BoxGeometry(.018, h + .002, w + .002), (h + .002) / 2, decor.velvet, tie)
    for (const side of [-1, 1]) {
      const loop = new THREE.TorusGeometry(.018, .004, 5, 10).rotateY(-side * .6).translate(.017 * side, 0, 0)
      place(loop, h + .018, decor.velvet, tie)
    }
  }
}

export function tree(decor) {
  base(decor)
  skipSkirts(decor)
  const tips = branches(decor)
  // Three small swags per turn around the outside of the crown.
  const path = Array.from({ length: 161 }, (_, i) => {
    const t = i / 160, angle = t * 9 * Math.PI + .7, r = reachAt(.91 - .83 * t) * .94
    const sag = .05 * Math.abs(Math.sin(t * 13.5 * Math.PI))
    return new THREE.Vector3(Math.cos(angle) * r, 1.8 - 1.15 * t - sag, Math.sin(angle) * r)
  })
  decor.place(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(path), decor.compact ? 128 : 300, .005, decor.compact ? 3 : 4), decor.brass, 0xe8c25a)
  const hung = [], wire = []
  tips.forEach((tip, i) => {
    const at = new THREE.Vector3(0, tip.y, 0).lerp(tip, .94)
    at.y += .017
    if (!decor.compact || i % 2 === 0) {
      wire.push(at.clone().setY(tip.y))
      decor.bulb(at, 1)
    }
    if (i % (decor.compact ? 3 : 2) || hung.some(p => p.distanceTo(tip) < .108)) return
    const r = .025 + .012 * decor.random()
    decor.ball(tip.x, tip.y - 1.49 * r, tip.z, r, decor.baubles[hung.length % decor.baubles.length], true)
    hung.push(tip)
  })
  for (let i = 1; i < wire.length; i++) {
    const path = new THREE.LineCurve3(wire[i - 1], wire[i])
    decor.place(new THREE.TubeGeometry(path, 1, .0011, 3), decor.foliage, 0x14210f)
  }
  const gold = new THREE.MeshStandardMaterial({ name: 'Star', color: 0xe8b83e, metalness: .6, roughness: .3, emissive: 0xffae36 })
  decor.place(new THREE.ConeGeometry(.012, .12, 8).translate(0, height + .014, 0), decor.brass, 0xe8b83e)
  const topper = new THREE.Mesh(star().scale(1.45, 1.45, 1.45), gold)
  topper.name = 'Tree star'
  topper.position.y = height + .1
  if (decor.frame) topper.applyMatrix4(decor.frame)
  decor.root.add(topper)
  decor.light(gold, .13)
}
