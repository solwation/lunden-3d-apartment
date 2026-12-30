import * as THREE from 'three'

const height = 2.02
const reachAt = t => .55 * (1 - t) ** .9 + .07

// Lunden's overlapping serrated whorls fill the gaps inside the bar's branches.
function crown(decor) {
  const tiers = decor.compact ? 9 : 15
  const greens = [0x1d4529, 0x24532f, 0x2c6237, 0x1a3d26, 0x335f3a]
  for (let i = 0; i < tiers; i++) {
    const t = (i / tiers) ** 1.05, base = .51 + 1.36 * t
    const radius = reachAt(t) * .65
    const tall = Math.min(1.36 * 2.4 / tiers, height - .14 - base)
    const teeth = Math.max(8, Math.round(radius * (decor.compact ? 24 : 38)))
    const g = new THREE.ConeGeometry(radius, tall, teeth * 2, decor.compact ? 2 : 3, true)
    const { position: p, normal } = g.attributes
    const n = new THREE.Vector3()
    for (let k = 0; k < p.count; k++) {
      const x = p.getX(k), y = p.getY(k), z = p.getZ(k)
      if (Math.hypot(x, z) < 1e-6) continue
      const angle = Math.atan2(x, z), edge = (tall / 2 - y) / tall
      const tooth = (.5 + .5 * Math.cos(angle * teeth)) ** 2
      const f = 1 - edge * .18 * (1 - tooth) + .04 * Math.sin(angle * 3 + i)
      p.setXYZ(k, x * f, y - edge ** 2 * (.04 + .05 * tooth), z * f)
      n.set(x, 0, z).normalize().setY(.55).normalize()
      normal.setXYZ(k, n.x, n.y, n.z)
    }
    g.rotateY(decor.random() * 2 * Math.PI).translate(0, base + tall / 2, 0)
    decor.place(g, decor.foliage, greens[i % greens.length], p =>
      (.45 + .5 * Math.hypot(p.x, p.z) / radius) * (.89 + .22 * decor.random()))
  }
}

/** One fir sprig, 1 unit long along +x: a twig with needles fanning out
 *  forward and to both sides, flattened like a real spruce shoot. */
function sprigGeometry(compact, light) {
  const positions = []
  // Four pairs of pointed needles cover nearly the same area as
  // seven pairs of narrow quads.
  // For a room viewed at a distance, keep the same shoots and tips.
  // Two pairs of wider triangles cover the gaps between branches.
  const pairs = light ? 2 : compact ? 3 : 4
  const blade = (x, angle, length, lift, w = light ? .092 : compact ? .046 : .045) => {
    const dx = Math.cos(angle) * length, dz = Math.sin(angle) * length
    const nx = -Math.sin(angle) * w, nz = Math.cos(angle) * w
    positions.push(x + nx, 0, nz, x - nx, 0, -nz)
    if (compact && !light) {
      // Wider tips keep the crown from turning sheer at phone resolution.
      const tip = [x + dx - nx * .3, lift, dz - nz * .3]
      positions.push(...tip, x + nx, 0, nz, ...tip, x + dx + nx * .3, lift, dz + nz * .3)
    } else positions.push(x + dx, lift, dz)
  }
  for (let i = 0; i < pairs; i++) {
    const x = i / pairs
    const length = .46 * (1 - .4 * x)
    // Alternate pairs lift and dip, so the spray has some depth.
    for (const side of [-1, 1]) blade(x, side * (.95 - .3 * x), length, i % 2 ? .09 : -.04)
  }
  // The desktop twig tapers into the terminal needle. Phones omit the twig.
  if (compact && !light) blade(.9, 0, .16, .02)
  else blade(0, 0, 1.06, .02, .025)
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.computeVertexNormals()
  // Lit from above on both faces, like a flat spray of needles.
  const normals = g.getAttribute('normal')
  for (let i = 0; i < normals.count; i++) normals.setXYZ(i, 0, 1, 0)
  return g
}

function branches(decor) {
  const whorls = decor.compact ? 10 : 15
  const sprigs = []
  const tips = []
  const along = new THREE.Vector3(), up = new THREE.Vector3(0, 1, 0), side = new THREE.Vector3()
  const basis = new THREE.Matrix4(), turn = new THREE.Quaternion(), scale = new THREE.Vector3()
  const inner = new THREE.Color(0x10281a), outer = new THREE.Color(0x3f7f45)
  const sprig = (at, dir, length, fresh) => {
    along.copy(dir).normalize()
    side.crossVectors(along, up)
    // The upright leader has no horizontal: any side will do.
    if (side.lengthSq() < 1e-6) side.set(1, 0, 0)
    side.normalize()
    const normal = new THREE.Vector3().crossVectors(side, along)
    basis.makeBasis(along, normal, side)
    turn.setFromRotationMatrix(basis)
    const matrix = new THREE.Matrix4().compose(at, turn, scale.setScalar(length))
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
      tips.push(previous)
      // Older, shaded growth between the branches, near the trunk.
      const fill = new THREE.Vector3(Math.cos(a + 3.14 / branches), -.25 - .3 * decor.random(), Math.sin(a + 3.14 / branches))
      sprig(new THREE.Vector3(0, y - .02, 0), fill, reach * .62, 0)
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

export function addSprays(decor, sprigs, light = false) {
  const geometry = sprigGeometry(decor.compact, light)
  const needles = new THREE.InstancedMesh(geometry, new THREE.MeshStandardMaterial({ name: 'Spruce needles', roughness: .82, side: THREE.DoubleSide }), sprigs.length)
  needles.name = 'Fir sprigs'
  sprigs.forEach(({ matrix, color }, i) => {
    needles.setMatrixAt(i, matrix)
    needles.setColorAt(i, color)
  })
  decor.root.add(needles)
}

function star() {
  const shape = new THREE.Shape()
  for (let i = 0; i < 10; i++) {
    const r = i % 2 ? .026 : .064
    const a = Math.PI / 2 + i * Math.PI / 5
    if (i) shape.lineTo(r * Math.cos(a), r * Math.sin(a))
    else shape.moveTo(r * Math.cos(a), r * Math.sin(a))
  }
  return new THREE.ExtrudeGeometry(shape, { depth: .006, bevelEnabled: true, bevelThickness: .003, bevelSize: .003, bevelSegments: 1 })
    .translate(0, 0, -.006)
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
  decor.place(new THREE.TorusGeometry(.166, .009, 6, sides).rotateX(Math.PI / 2).translate(0, .271, 0), decor.brass, 0xe7bd61)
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
  crown(decor)
  const tips = branches(decor)
  // Three small swags per turn around the outside of the crown.
  const path = Array.from({ length: 161 }, (_, i) => {
    const t = i / 160, angle = t * 9 * Math.PI + .7, r = reachAt(.91 - .83 * t) * .94
    const sag = .05 * Math.abs(Math.sin(t * 13.5 * Math.PI))
    return new THREE.Vector3(Math.cos(angle) * r, 1.8 - 1.15 * t - sag, Math.sin(angle) * r)
  })
  decor.place(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(path), decor.compact ? 128 : 300, .005, 4), decor.brass, 0xe8c25a)
  const hung = []
  tips.forEach((tip, i) => {
    const at = new THREE.Vector3(0, tip.y, 0).lerp(tip, .94)
    at.y += .017
    if (!decor.compact || i % 2 === 0) decor.bulb(at)
    if (i % (decor.compact ? 3 : 2) || hung.some(p => p.distanceTo(tip) < .108)) return
    const r = .025 + .012 * decor.random()
    decor.ball(tip.x, tip.y - 1.49 * r, tip.z, r, decor.baubles[hung.length % decor.baubles.length], true)
    hung.push(tip)
  })
  const gold = new THREE.MeshStandardMaterial({ name: 'Star', color: 0xe8b83e, metalness: .6, roughness: .3, emissive: 0xffae36 })
  decor.place(new THREE.ConeGeometry(.012, .12, 8).translate(0, height + .014, 0), decor.brass, 0xe8b83e)
  const topper = new THREE.Mesh(star().scale(1.45, 1.45, 1.45), gold)
  topper.name = 'Tree star'
  topper.position.y = height + .1
  if (decor.frame) topper.applyMatrix4(decor.frame)
  decor.root.add(topper)
  decor.light(gold, .78)
}
