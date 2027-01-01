import { DecorBatch, surface, sections, pointAt, supportsFor } from './decor.js'
import { clothPanel } from './cloth.js'
import { textile, lacquerDetail, noise } from './finishes.ts'
import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import { candleFlame } from './lamp.js'
import { tree, addSprays } from './winter-tree.js'

const greens = [0x1d4a2a, 0x245a31, 0x2f6a38, 0x183f25]
const ribbons = {
  red: [0x9e1022, 0x8a0d1d, 0xb3142a],
  gold: [0xc4931c, 0xa87a14, 0xd2a42e],
  green: [0x21584a, 0x174138, 0x336950],
}
const baubles = [0xa3121f, 0xd6a640, 0xc9ccd2, 0x7a0f22, 0xe4b84c]

// A fleck changes gloss at submillimetre scale without denting the globe.
function glitterMap() {
  const size = 128, data = new Uint8Array(size * size * 4), random = noise(571)
  for (let i = 0; i < data.length; i += 4) {
    const fleck = random()
    data.set([0, 20 + 120 * fleck, fleck < .13 ? 100 : 255, 255], i)
  }
  const map = new THREE.DataTexture(data, size, size)
  map.wrapS = map.wrapT = THREE.RepeatWrapping
  map.generateMipmaps = true
  map.minFilter = THREE.LinearMipmapLinearFilter
  map.magFilter = THREE.LinearFilter
  map.needsUpdate = true
  return map
}

class Decor extends DecorBatch {
  bulbs = []
  bulbFrames = []
  sprays = []
  treeSprays = []
  wicks = []
  garlandSprigs = true
  emitters = []
  foliage = surface('Fir', .78, 0, { side: THREE.DoubleSide })
  brass = surface('Brass', .28, .93)
  ceramic = surface('Porcelain', .35)
  matte = surface('Paper and trunk', .82)
  felt = surface('Felt', .9)
  mirror = surface('Mirror', .06, 1)
  satin = surface('Satin', .42, .35)
  glitter = surface('Glitter', .3, .9)
  tinsel = surface('Tinsel', .14, 1, { side: THREE.DoubleSide })

  constructor(seed, compact, ribbon, finish) {
    super(seed, compact)
    this.ribbonColours = ribbons[ribbon]
    this.finish = finish
    this.baubles = baubles
    const velvet = { name: 'Velvet', roughness: .62, vertexColors: true, side: THREE.DoubleSide }
    this.velvet = compact ? new THREE.MeshStandardMaterial(velvet) : new THREE.MeshPhysicalMaterial({
      ...velvet, sheen: .8, sheenColor: new THREE.Color(this.ribbonColours[2]), sheenRoughness: .32,
    })
  }

  /** Needles around a drooping rope, as for a fir garland. Tinsel uses the
   *  same strands, shorter and in metal. */
  garland(points, tinsel, fullness = 1, spacing = 1) {
    const curve = new THREE.CatmullRomCurve3(points)
    const samples = Math.ceil(curve.getLength() / (spacing * (this.compact ? .016 : .011)))
    const positions = []
    const colors = []
    const dir = new THREE.Vector3()
    const side = new THREE.Vector3()
    const up = new THREE.Vector3(0, 1, 0)
    for (let s = 0; s <= samples; s++) {
      const p = curve.getPointAt(s / samples)
      const axis = curve.getTangentAt(s / samples)
      const outward = Math.abs(axis.z) > .98 ? up : new THREE.Vector3(0, 0, 1)
      const lateral = new THREE.Vector3().crossVectors(axis, outward).normalize()
      // Keep the original seed sequence even when replacing strips with shoots.
      for (let n = 0; n < (tinsel ? 6 : this.compact ? 7 : 9); n++) {
        const a = this.random(), b = this.random(), c = this.random(), length = this.random()
        const palette = tinsel ?? greens
        const color = new THREE.Color(palette[Math.floor(this.random() * palette.length)])
        if (!tinsel) {
          const count = this.garlandSprigs ? (this.compact ? 2 : 4) : 1
          if (n >= count) continue
          const sign = (count === 1 ? s : n) % 2 ? 1 : -1
          dir.copy(axis).multiplyScalar(.15 + a * .9)
            .addScaledVector(lateral, sign * (.6 + b * .7))
            .addScaledVector(outward, .16 + c * .72).normalize()
          side.crossVectors(dir, outward).normalize()
          const normal = new THREE.Vector3().crossVectors(side, dir)
          const matrix = new THREE.Matrix4().makeBasis(dir, normal, side)
          matrix.scale(new THREE.Vector3(.063 + length * .034, .1, .1).multiplyScalar(fullness)).setPosition(p)
          if (this.frame) matrix.premultiply(this.frame)
          this.sprays.push({ matrix, color })
          continue
        }
        dir.set(a - .5, b - .55, c * .8 + .05).normalize()
        side.crossVectors(dir, up).normalize().multiplyScalar(.0018)
        const end = p.clone().addScaledVector(dir, fullness * (.022 + .014 * length))
        const quad = [p.clone().add(side), p.clone().sub(side), end.clone().sub(side), end.clone().add(side)]
        for (const i of [0, 1, 2, 0, 2, 3]) {
          positions.push(quad[i].x, quad[i].y, quad[i].z)
          colors.push(color.r, color.g, color.b)
        }
      }
    }
    if (!tinsel) {
      this.place(new THREE.TubeGeometry(curve, 2 * points.length, .003, 3), this.foliage, 0x372c15)
      return
    }
    const g = new THREE.BufferGeometry()
    g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
    g.computeVertexNormals()
    g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
    this.batch(g, this.tinsel)
  }

  string(points, step, closed = false, sockets = false, wrapped = false) {
    const curve = new THREE.CatmullRomCurve3(points)
    const segments = this.compact && wrapped ? 2 : 4
    const cable = new THREE.TubeGeometry(curve, segments * points.length, .0011, 4)
    // On a wreath or swag the bulbs already have fixed mounting points.
    // Lift just the wire. On a hanging string the supports fix the wire.
    if (wrapped) cable.translate(0, .017, 0)
    this.place(cable, this.foliage, 0x14210f)
    const count = Math.max(2, Math.round(curve.getLength() / step))
    for (let i = 0; i < count + (closed ? 0 : 1); i++) {
      const p = curve.getPointAt(i / count)
      if (sockets) p.y -= .017
      this.bulb(p, sockets || wrapped ? -1 : 0)
    }
  }

  bulb(at, direction) {
    if (direction) {
      const socket = new THREE.CylinderGeometry(.003, .0045, .012, this.compact ? 5 : 8, 1, this.compact)
      if (direction > 0) socket.rotateX(Math.PI)
      this.place(socket.translate(at.x, at.y - direction * .011, at.z), this.foliage, 0x18371f)
    }
    this.bulbFrames.push({ direction, size: this.frame?.getMaxScaleOnAxis() ?? 1 })
    this.bulbs.push(this.frame ? at.applyMatrix4(this.frame) : at)
  }

  ball(x, y, z, r, color, onTree = false) {
    // Spend most of the segments on the 70 mm showcase ornament.
    const [around, rings] = this.compact ? [8, 6] : onTree ? [24, 14] : r < .025 ? [32, 20] : [56, 32]
    const pick = this.random()
    const finish = this.finish === 'mixed' ? (pick < .4 ? this.mirror : pick < .75 ? this.satin : this.glitter) : this[this.finish]
    const sphere = this.compact && finish === this.glitter
      ? new THREE.IcosahedronGeometry(r, 1)
      : new THREE.SphereGeometry(r, around, rings)
    if (this.compact && finish === this.glitter) {
      // Jitter identical vertices together so adjacent facets always meet.
      const pos = sphere.attributes.position
      for (let i = 0; i < pos.count; i++) {
        const k = 1 + .0175 * Math.sin((pos.getX(i) + 3 * pos.getY(i) + 5 * pos.getZ(i)) * 43 / r + pick)
        pos.setXYZ(i, pos.getX(i) * k, pos.getY(i) * k, pos.getZ(i) * k)
      }
      sphere.computeVertexNormals()
    }
    const uv = sphere.attributes.uv
    this.place(sphere.translate(x, y, z), finish, color)
    if (!this.compact && finish === this.glitter) {
      // The batch strips unused UVs. Keep only the glitter finish mapped.
      for (let i = 0; i < uv.count; i++) uv.setX(i, 2 * uv.getX(i))
      sphere.setAttribute('uv', uv)
      finish.roughness = 1
      finish.roughnessMap ??= glitterMap()
      finish.metalnessMap = finish.roughnessMap
    }
    // Fluted cap and a wire hook.
    const cap = new THREE.CylinderGeometry(r * .26, r * .32, r * .35, this.compact ? 8 : onTree ? 24 : 48)
    const p = cap.attributes.position
    if (!this.compact) for (let i = 0; i < p.count; i++) {
      const flute = 1 + .065 * Math.cos(12 * Math.atan2(p.getX(i), p.getZ(i)))
      p.setXYZ(i, p.getX(i) * flute, p.getY(i), p.getZ(i) * flute)
    }
    this.place(cap.translate(x, y + r * 1.02, z), this.brass, 0xd6a640)
    this.place(new THREE.TorusGeometry(r * .17, r * .035, this.compact ? 4 : onTree ? 6 : 10, this.compact ? 8 : onTree ? 16 : 28).translate(x, y + r * 1.34, z), this.brass, 0xc9a24c)
  }

  /** a pine cone of overlapping scales, hanging tip down. */
  pineCone(x, y, z, size = .02) {
    const rows = this.compact ? 4 : 7, around = this.compact ? 5 : 8
    const core = new THREE.SphereGeometry(size, around, rows).scale(.57, 1.38, .57)
    this.place(core.translate(x, y, z), this.foliage, 0x321808)
    const positions = [], colors = [], indices = []
    const pitch = 2 * Math.PI / around
    for (let row = 0; row < rows; row++) {
      const t = (row + .5) / rows
      const radius = (.86 - .32 * t) * Math.sin(Math.PI * t) ** .48
      for (let j = 0; j < around; j++) {
        const angle = pitch * (j + row * .5)
        const k = positions.length / 3
        function point(turn, r, h, color) {
          const a = angle + turn * pitch
          positions.push(Math.sin(a) * r * radius, 1.29 - 2.58 * (t + h / rows), Math.cos(a) * r * radius)
          colors.push(...new THREE.Color(color).toArray())
        }
        // Each scale starts in the dark core and curls over the next row.
        point(0, .45, -.67, 0x321807)
        point(-.59, 1.12, .23, 0x744321)
        point(0, 1.34, .18, 0xa26537)
        point(.59, 1.12, .23, 0x573319)
        point(0, 1.23, .72, 0xb57842)
        indices.push(k, k+1, k+2, k, k+2, k+3, k+1, k+4, k+2, k+2, k+4, k+3)
      }
    }
    const scales = new THREE.BufferGeometry()
    scales.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
    scales.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
    scales.setIndex(indices)
    this.batch(scales.scale(size, size, size).translate(x, y, z), this.foliage)
  }

  light(material, strength, y = null, flame = null) {
    this.emitters.push({ material, colour: material.emissive.clone(), strength, y, flame, phase: Math.PI * 2 * this.random(), speed: .35 + .2 * this.random() })
  }

  flame(at) {
    if (this.frame) at.applyMatrix4(this.frame)
    this.wicks.push(at)
    if (this.externalLights) {
      // Consume the same phase and speed without allocating a flame.
      this.random()
      this.random()
      return
    }
    const flame = candleFlame(this.compact ? 16 : 32, 0xffb467, 1, !this.compact)
    flame.name = 'Flame ' + (this.emitters.length + 1)
    if (!this.compact) flame.children[0].name = 'Core ' + (this.emitters.length + 1)
    flame.position.copy(at)
    if (this.frame) flame.scale.setFromMatrixScale(this.frame)
    this.root.add(flame)
    this.light(flame.material, flame.material.emissiveIntensity, at.y, flame)
  }

  build(lightTrees = false) {
    // A bare run uses one row per twig. Share the trees' row when possible.
    if (!this.garlandSprigs && this.sprays.length) {
      if (lightTrees && this.treeSprays.length) {
        for (const twig of this.sprays) this.treeSprays.push(twig)
      } else addSprays(this, this.sprays, true, 'Fir twigs')
      this.sprays.length = 0
    }
    if (lightTrees && this.treeSprays.length) addSprays(this, this.treeSprays, true)
    const sprays = lightTrees ? this.sprays : this.treeSprays.concat(this.sprays)
    if (sprays.length) addSprays(this, sprays)
    this.treeSprays.length = this.sprays.length = 0
    // The bar keeps seven bulbs steady for every slow fade. Batch the
    // changing bulbs by height for Lunden's wave up through the crown.
    const groups = new Map()
    const lenses = new Map()
    const bulbs = this.externalLights ? [] : this.bulbs
    bulbs.forEach((p, i) => {
      const row = i % 8 ? 'steady' : Math.floor(p.y * 2)
      if (!groups.has(row)) {
        const mat = surface('Fairy lights ' + groups.size, .22, .08, { emissive: 0xffb459 })
        groups.set(row, mat)
        this.light(mat, 2.4, i % 8 ? null : p.y)
      }
      const { direction, size } = this.bulbFrames[i]
      if (!lenses.has(direction)) {
        const profile = this.compact ? [[.0035, -.006], [.003, .005], [0, .008]]
          : [[.0035, -.006], [.0034, 0], [.0029, .005], [.0016, .007], [0, .008]]
        if (!direction) profile.unshift([0, -.006])
        const lens = new THREE.LatheGeometry(profile.map(p => new THREE.Vector2(...p)), this.compact ? 5 : 8)
        lens.normalizeNormals()
        if (direction <= 0) lens.rotateX(Math.PI)
        lenses.set(direction, lens)
      }
      const bulb = lenses.get(direction).clone().scale(size, size, size)
      this.place(bulb.translate(p.x, p.y, p.z), groups.get(row), 0x665549)
    })
    // The wax glows with its flames. Steady, and without a phase of its own, so every other light keeps its own.
    if (this.wax?.emissiveMap && !this.externalLights && !this.emitters.some(e => e.material === this.wax)) {
      this.emitters.push({ material: this.wax, colour: this.wax.emissive.clone(), strength: this.wax.emissiveIntensity, y: null, flame: null, phase: 0, speed: 0 })
    }
    for (const [material, parts] of this.parts) {
      const mesh = new THREE.Mesh(mergeGeometries(parts), material)
      mesh.name = material.name
      // Only the two free ends move. Keep the knot, loops and ribbon
      // wound round the greenery fixed, even in the same batched mesh.
      let first = 0
      for (const part of parts) {
        const count = part.attributes.position.count
        const tail = part.userData.tail
        if (tail) {
          const mark = clothPanel(this.root, 'ribbon', tail.start, { tip: tail.end })
          const stride = part.userData.stride
          for (let i = 0; i < count; i++) {
            if (stride) {
              mark(mesh, first+i, Math.floor(i / stride) / (count / stride - 1))
              continue
            }
            const row = Math.floor(i/6) + Number([2, 4, 5].includes(i%6))
            mark(mesh, first+i, row/(count/6))
          }
        }
        first += count
      }
      this.root.add(mesh)
    }
    this.parts.clear()
  }
}

function controller(emitters, lights, reduced) {
  function twinkle(seconds, reducedMotion = reduced, level = 1) {
    if (!Number.isFinite(seconds) || !Number.isFinite(level) || level < 0 || level > 1) throw RangeError('Check time and light level')
    const on = !reducedMotion && lights !== 'off' && level > 0
    const moving = on && lights === 'twinkle'
    for (const { material, colour, strength, y, flame, speed, phase } of emitters) {
      const fade = moving && y !== null ? Math.sin(seconds * speed + phase) : 0
      const wave = moving && y !== null ? Math.sin(seconds * .9 - y * 2.6) : 0
      // Black emission needs no KHR_materials_emissive_strength extension.
      if (on) material.emissive.copy(colour)
      else material.emissive.set(0)
      material.emissiveIntensity = on ? level * strength * (1 + .125 * fade + .09 * wave) : 1
      if (flame) {
        const flicker = moving ? .7 * Math.sin(.51 * seconds + phase) + .3 * Math.sin(.73 * seconds + phase + 1.3) : 0
        flame.visible = on
        const core = flame.children[0]
        if (core) {
          core.material.emissive.set(on ? 0xffec9e : 0)
          core.material.emissiveIntensity = on ? 7 * material.emissiveIntensity / strength : 1
        }
        flame.rotation.z = .03 * flicker
        flame.scale.y = flame.scale.x * (1 + .045 * flicker)
      }
    }
  }
  twinkle(0)
  return twinkle
}

// Carry the ribbon frame past vertical tangents at the top and bottom of a wreath.
function bow(decor, x, y, z, size = 1) {
  const [loops, tails, knot] = decor.ribbonColours
  const at = (dx, dy, dz = 0) => new THREE.Vector3(x + dx * size, y + dy * size, z + dz * size)
  for (const s of [-1, 1]) {
    // A loop out to one side and back, wider at its end, like a folded ribbon.
    decor.ribbon([at(0, 0), at(s * .04, .035, .012), at(s * .085, .03, .016), at(s * .095, -.005, .012),
      at(s * .05, -.02, .008), at(0, 0)], loops, .034 * size, 0, 0, false, true)
    const fall = decor.compact ? [at(s * .02, -.06, .01), at(s * .035, -.12, .004)] :
      [at(s * .018, -.044, -.004), at(s * .025, -.085, .01), at(s * .045, -.133, .003)]
    decor.ribbon([at(0, -.005), ...fall, at(s * .05, -.17)], tails, .028 * size, decor.compact ? 0 : .08 * s, 0, true, true)
  }
  if (!decor.compact) {
    // The short binding wraps both loops, pulled in at its middle.
    const wrap = [[.014, -.016], [.018, -.015], [.019, -.013], [.017, -.006],
      [.016, 0], [.017, .006], [.019, .013], [.018, .015], [.014, .016]]
    const band = new THREE.LatheGeometry(wrap.map(([r, h]) => new THREE.Vector2(r, h)), 32)
    band.rotateZ(Math.PI / 2).scale(size, size, .7 * size)
    decor.place(band.translate(x, y, z + .006 * size), decor.velvet, knot)
    return
  }
  decor.ribbon([at(-.012, .012, .014), at(0, .016, .018), at(.012, .012, .014), at(.012, -.014, .014), at(0, -.016, .018), at(-.012, -.014, .014)],
    knot, .03 * size)
}

function waxGlow() {
  const map = new THREE.DataTexture(Uint8Array.from({ length: 32 }, (_, i) => i % 4 === 3 ? 255 : 255 * Math.floor(i / 4) / 7), 1, 8)
  return Object.assign(map, { magFilter: THREE.LinearFilter, minFilter: THREE.LinearFilter, needsUpdate: true })
}

// A shallow pool inside a scalloped lip. The wick pivots are in the
// host's coordinates, independent of how far down the wax has melted.
function candle(decor, x, base, radius, height, wick, lit, phase) {
  decor.wax ??= new THREE.MeshPhysicalMaterial({
    name: 'Wax', vertexColors: true, roughness: .46, transmission: .12,
    thickness: .012, ior: 1.44, attenuationColor: 0xffdb94, attenuationDistance: .022,
  })
  const depth = lit ? .004 : .001
  const rim = [[0, 0], [.98, 0], [1, .001], [1, height - .006], [.99, height - .001],
    [.93, height], [.82, height], [.68, height - depth * .7], [.45, height - depth], [0, height - depth]]
  const shape = new THREE.LatheGeometry(rim.map(([r, h]) => new THREE.Vector2(radius * r, h)), 36)
  const p = shape.attributes.position
  for (let i = 0; i < p.count; i++) {
    const a = Math.atan2(p.getX(i), p.getZ(i)) + phase
    const fall = lit ? .0012 + .0007 * Math.sin(3 * a) + .0005 * Math.cos(5 * a) : .0002
    if (i % rim.length >= 4 && i % rim.length <= 7) p.setY(i, p.getY(i) - fall)
  }
  decor.place(shape.translate(x, base, 0), decor.wax, 0xfff0ce,
    p => .88 + .12 * Math.max(0, (p.y - base) / height) ** 4)
  if (!decor.externalLights) {
    // Light from the flame reaches some way down into the wax.
    const uv = new THREE.Float32BufferAttribute(new Float32Array(2 * p.count), 2)
    for (let i = 0; i < p.count; i++) uv.setXY(i, .5, lit ? Math.max(0, 1 - (base + height - p.getY(i)) / .024) ** 2 : 0)
    shape.setAttribute('uv', uv)
    decor.wax.emissiveMap ??= waxGlow()
    decor.wax.emissive.set(0xff9a30)
    decor.wax.emissiveIntensity = .55
  }
  const bottom = base + height - depth - .0005, top = wick + (lit ? .0045 : 0)
  const thread = new THREE.CylinderGeometry(.0005, .0008, top - bottom, 8)
  decor.place(thread.translate(x, (top + bottom) / 2, 0), decor.ceramic, lit ? 0x241814 : 0x907453)
}

function candlestick(decor, lit) {
  const { compact } = decor, apart = .054, around = compact ? 6 : 32
  const at = k => (k - 1.5) * apart
  decor.place(new THREE.BoxGeometry(.226, .014, .06).translate(0, .012, 0), decor.brass, 0xb3823e)
  decor.place(new THREE.BoxGeometry(.236, .005, .07).translate(0, .021, 0), decor.brass, 0xc99a4c)
  for (const s of [-1, 1]) for (const f of [-1, 1]) {
    decor.place(new THREE.SphereGeometry(.008, 8, 4).translate(s * .1, .008, f * .02), decor.brass, 0xb3823e)
  }
  // Moss heaped round the candles' feet, lingonberries on it.
  // Sink the edges into the tray. The same height function supports
  // the lingonberries, independent of how finely the surface is sampled.
  const moss = (x, z) => {
    const edge = Math.max(0, 1 - (x / .115) ** 8) * Math.max(0, 1 - (z / .033) ** 4)
    const swell = .012 + .002 * Math.sin(142 * x + 36 * z) + .002 * Math.cos(204 * z - 58 * x)
    return .023 + Math.sqrt(edge) * (swell + .0012 * Math.sin(397 * x - 277 * z + 2 * Math.sin(243 * z + 119 * x)) * Math.sin(341 * z + 153 * x))
  }
  const pad = new THREE.PlaneGeometry(.23, .066, compact ? 20 : 60, compact ? 4 : 16).rotateX(-Math.PI / 2)
  const p = pad.attributes.position
  for (let i = 0; i < p.count; i++) p.setY(i, moss(p.getX(i), p.getZ(i)))
  pad.computeVertexNormals()
  decor.place(pad, decor.foliage, 0x698838, p =>
    .36 + 46 * (p.y - .023) + .38 * (decor.random() - .5))
  const berries = compact ? 5 : 11
  for (let i = 0; i < berries; i++) {
    const x = .206 * ((i + .5) / berries - .5), z = .014 * (i % 3 - 1) + .009
    const berry = new THREE.IcosahedronGeometry(.0048, compact ? 0 : 1)
    decor.place(berry.translate(x, moss(x, z) + .002, z), decor.ceramic, 0xb01320)
  }
  for (let k = 0; k < 4; k++) {
    // Successively shorter candles starting at the left.
    const tall = .15 - .024 * Math.max(0, lit - k)
    decor.place(new THREE.CylinderGeometry(.0135, .014, .022, around).translate(at(k), .034, 0), decor.brass, 0xc99a4c)
    if (compact) {
      decor.place(new THREE.LatheGeometry([[0, 0], [.0105, 0], [.0105, tall - .003], [.009, tall], [.004, tall - (k < lit ? .003 : 0)], [0, tall - (k < lit ? .003 : 0)]].map(([r, h]) => new THREE.Vector2(r, h)), around)
        .translate(at(k), .035, 0), decor.ceramic, 0xf3ead6)
      decor.place(new THREE.CylinderGeometry(.0009, .0009, .011, 4).translate(at(k), .04 + tall, 0), decor.ceramic, k < lit ? 0x201a16 : 0xe9e0cc)
    } else candle(decor, at(k), .035, .0105, tall, .043 + tall, k < lit, k)
    if (k < lit) decor.flame(new THREE.Vector3(at(k), .043 + tall, 0))
  }
}

function paintedStep(decor, x, h) {
  decor.paint ??= surface('Painted wood', 1, 0, lacquerDetail(128))
  decor.paint.metalnessMap = decor.paint.roughnessMap
  const profile = new THREE.Shape()
  profile.moveTo(-.0235, 0).lineTo(.0235, 0).lineTo(.0235, h - .003).lineTo(-.0235, h - .003).closePath()
  const step = new THREE.ExtrudeGeometry(profile, {
    depth: .037, bevelSize: .0015, bevelThickness: .0015, bevelSegments: 3,
  })
  decor.place(step.translate(x, .0015, -.0185), decor.paint, 0xa92a24)
}

function bridge(decor) {
  for (let i = -3; i <= 3; i++) {
    const x = .05 * i, h = .05 + .028 * (3 - Math.abs(i))
    if (decor.compact) {
      decor.place(new THREE.BoxGeometry(.05, h, .04).translate(x, h / 2, 0), decor.ceramic, 0xf1e9da)
      decor.place(new THREE.CylinderGeometry(.01, .014, .009, 12).translate(x, h + .0045, 0), decor.brass, 0xc99a4c)
      decor.place(new THREE.CylinderGeometry(.007, .007, .05, 12).translate(x, h + .025, 0), decor.ceramic, 0xfaf6ee)
    } else {
      paintedStep(decor, x, h)
      decor.place(new THREE.CylinderGeometry(.01, .014, .009, 32).translate(x, h + .0045, 0), decor.brass, 0xc99a4c)
      candle(decor, x, h, .007, .047, h + .05, true, i)
    }
    decor.flame(new THREE.Vector3(x, h + .05, 0))
  }
}

// A point is 130 mm long, with a valley 19 mm to either side. Punch two
// rows into each fold. The unused corner samples the bright inner diffuser.
function paperPixels(width, height) {
  const pixels = new Uint8Array(width * height * 4)
  for (let i = 0; i < width; i++) {
    for (let j = 0; j < height; j++) {
      const x = (i + .5) * 130 / width, y = (j + .5) * 40 / height - 20
      const hole = (start, end, offset) => {
        const centre = start + 11 * Math.round((x - start) / 11)
        return centre >= start && centre <= end && Math.hypot(x - centre, Math.abs(y) - offset) < 2.2
      }
      const punched = hole(19, 96, 4.5) || hole(35, 68, 11)
      const glow = (y > 0 ? 1 : .65) * (1 - .007 * x)
      const color = x > 115 && y > 12 ? [255, 255, 255, 255]
        : [228 * glow, 109 * glow, 22 * glow, punched ? 0 : 255]
      pixels.set(color, 4 * (j * width + i))
    }
  }
  return pixels
}

// Cache only the two immutable patterns. A host can edit or dispose of
// each piece's own texture without affecting the next decoration.
const paperPatterns = new Map()
function paperMap(compact) {
  const width = compact ? 64 : 256, height = width * 5 / 16
  if (!paperPatterns.has(width)) paperPatterns.set(width, paperPixels(width, height))
  const pixels = paperPatterns.get(width).slice()
  const map = new THREE.DataTexture(pixels, width, height)
  map.magFilter = map.minFilter = THREE.LinearFilter
  map.needsUpdate = true
  return map
}

function paperStar(decor) {
  if (!decor.paper) {
    const map = paperMap(decor.compact)
    decor.paper = surface('Folded paper', .88, 0, {
      emissive: 0xffe6c6, map, emissiveMap: map, alphaTest: .5,
    })
    decor.light(decor.paper, 1.6)
  }
  const positions = [], uv = [], indices = [], colors = []
  for (const liner of [false, true]) {
    const vertex = (x, y, z, u, v) => {
      const scale = liner ? .96 : 1
      positions.push(x * scale, y * scale, z * scale)
      uv.push(...(liner ? [.96, .94] : [u, v]))
      colors.push(...(liner ? [.04, .02, .01] : [.87, .62, .39]))
      return positions.length / 3 - 1
    }
    const front = vertex(0, 0, .028, 0, .5)
    const back = vertex(0, 0, -.028, 0, .5)
    for (let i = 0; i < 8; i++) {
      const a = i * Math.PI / 4
      const tip = vertex(.13 * Math.cos(a), .13 * Math.sin(a), 0, 1, .5)
      for (const side of [-1, 1]) {
        const b = a + side * Math.PI / 8
        const valley = vertex(.05 * Math.cos(b), .05 * Math.sin(b), 0, .355, (side + 1) / 2)
        if (side > 0) indices.push(front, tip, valley, back, valley, tip)
        else indices.push(front, valley, tip, back, tip, valley)
      }
    }
  }
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  g.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3))
  g.setIndex(indices)
  decor.batch(g, decor.paper)
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2))
  const loop = new THREE.TorusGeometry(.005, .0009, decor.compact ? 3 : 6, decor.compact ? 5 : 12)
  decor.place(loop.translate(0, .132, 0), decor.brass, 0xc99a4c)
}

function wreath(decor) {
  const ring = Array.from({ length: 25 }, (_, i) =>
    new THREE.Vector3(.13 * Math.cos(i * Math.PI / 12), .13 * Math.sin(i * Math.PI / 12), 0))
  decor.garland(ring, undefined, .9)
  decor.string(ring.map(p => p.clone().setZ(.047)), .045, true, false, true)
  for (let k = 0; k < 3; k++) {
    const a = -.6 - k * .9
    decor.ball(.13 * Math.cos(a), .13 * Math.sin(a), .052, .016, baubles[k])
  }
  for (const a of [Math.PI / 6, Math.PI / 2, 5 * Math.PI / 6]) {
    const x = .13 * Math.cos(a), y = .13 * Math.sin(a)
    const stalk = new THREE.CylinderGeometry(.0015, .0015, .038, 4)
    decor.place(stalk.rotateX(Math.PI / 2).translate(x, y + .009, .045), decor.foliage, 0x4a2c15)
    decor.pineCone(x, y, .064, .011)
  }
  decor.ribbon(ring.map(p => p.clone().setZ(.028)), decor.ribbonColours[0], .014, 7, .028)
  bow(decor, 0, -.13, .074, .7)
}

function swag(decor, supports, sag, fir) {
  const offset = (p, z) => p.clone().setZ(p.z + z)
  for (let b = 1; b < supports.length; b++) {
    const start = supports[b - 1], end = supports[b]
    const path = Array.from({ length: 9 }, (_, i) => {
      const t = i / 8, p = start.clone().lerp(end, t)
      p.y -= sag * Math.sin(Math.PI * t)
      return p
    })
    if (!fir) {
      decor.string(path, .07, b < supports.length - 1, true)
      continue
    }
    const length = start.distanceTo(end)
    decor.garland(path)
    decor.ribbon(path.map(p => offset(p, .035)), decor.ribbonColours[0], .014, Math.max(1, Math.round(7.5 * length)), .023)
    if (!decor.compact) {
      const lower = path.map((p, i) => offset(p, .036).setY(p.y - .04 * Math.sin(Math.PI * i / 8)))
      decor.garland(lower, [0xe8c25a, 0xf4dc8a, 0xc99a3a])
    }
    decor.string(path.map(p => offset(p, .055)), .07, b < supports.length - 1, false, true)
    if (length < .25) continue
    for (const i of [2, 6]) {
      const p = path[i]
      decor.pineCone(p.x, p.y - .03, p.z + .046, .013)
    }
    const hang = length > .65 ? [1, 3, 4, 5, 7] : [2, 6]
    for (const [k, i] of hang.entries()) {
      const p = path[i], drop = .035 + .05 * ((k * 3) % 4) / 3, r = .022 + .008 * (k % 2)
      decor.place(new THREE.CylinderGeometry(.0007, .0007, drop, 4).translate(p.x, p.y - drop / 2, p.z + .032), decor.brass, 0xc99a4c)
      decor.ball(p.x, p.y - drop - r * 1.48, p.z + .032, r, baubles[k])
    }
  }
}

const pieces = {
  tree, wreath, paperStar, bridge,
  candlestick: (d, o) => candlestick(d, o.lit),
  garland: (d, o) => swag(d, o.supports, o.sag, true),
  lights: (d, o) => swag(d, o.supports, o.sag, false),
  bow: d => bow(d, 0, 0, 0),
  bauble: d => d.ball(0, 0, 0, .035, baubles[0]),
}

/** One decoration in metres. Points and the motion preference belong to the host. */
export function winter({
  piece = 'tree', size = 1, seed = 571, ribbon = 'red', finish = 'mixed', detail = 'high',
  lights = 'twinkle', lit = 4, sag = .07, bays = 2,
} = {}, { points, reducedMotion = false } = {}) {
  if (!Object.hasOwn(pieces, piece)) throw RangeError('Check winter decoration')
  const decor = createDecor(seed, detail, ribbon, finish, lights)
  if (![size, sag].every(Number.isFinite) || size < .5 || size > 2 || sag < 0 || sag > .25 ||
    ![lit, bays].every(Number.isInteger) || lit < 0 || lit > 4 || bays < 1 || bays > 4) throw RangeError('Check size, candles and bays')
  const strand = piece === 'garland' || piece === 'lights'
  if (points !== undefined && !strand) throw RangeError('Points require a garland or lights')
  const supports = strand ? supportsFor(points, bays) : []
  pieces[piece](decor, { supports, sag, lit })
  const twinkle = finishDecor(decor, lights, reducedMotion, size)
  const root = new THREE.Group()
  root.name = 'Winter ' + piece
  const body = decor.root
  body.name = 'Decoration'
  root.add(body)
  body.scale.setScalar(size)
  // Leave the physical centre of the stand on the Y axis. Centre hanging
  // ornaments on their extents and expose the shifted supports in metres.
  if (piece !== 'tree') {
    const bounds = new THREE.Box3().setFromObject(body, true)
    bounds.getCenter(body.position).negate().setY(-bounds.min.y)
    body.updateMatrixWorld()
  }
  const anchors = supports.map(p => p.multiplyScalar(size).add(body.position))
  root.userData.supports = anchors.map(p => p.toArray())
  return { root, anchors, twinkle }
}

function finishDecor(decor, lights, reducedMotion, size, lightTrees = false) {
  decor.build(lightTrees)
  if (!decor.compact) {
    for (const part of decor.root.children) {
      if (part.material === decor.paint) {
        const { position: p } = part.geometry.attributes
        const uv = new THREE.Float32BufferAttribute(new Float32Array(p.count * 2), 2)
        for (let i = 0; i < p.count; i++) uv.setXY(i, p.getY(i) / .16, (p.getX(i) + p.getZ(i)) / .15)
        part.geometry.setAttribute('uv', uv)
      }
      if (part.material === decor.felt) textile(part, 'pile', size)
      if (part.material === decor.velvet) textile(part, 'silk', size)
    }
  }
  return controller(decor.emitters, lights, reducedMotion)
}

function createDecor(seed, detail, ribbon, finish, lights) {
  if (!Number.isInteger(seed) || seed < 0 || seed > 65535 || !Object.hasOwn(ribbons, ribbon) ||
    !['mixed', 'mirror', 'satin', 'glitter'].includes(finish) || !['low', 'high'].includes(detail) ||
    !['twinkle', 'steady', 'off'].includes(lights)) throw RangeError('Check winter decoration and finishes')
  return new Decor(seed, detail === 'low', ribbon, finish)
}

function checkRibbon(width, turns, radius, step) {
  if (![width, turns, radius, step].every(Number.isFinite) || width <= 0 || radius < 0 || step < .001) throw RangeError('Check ribbon dimensions')
}

/** Pairs of edges along a twisted ribbon, in path coordinates. */
export function ribbonSections(points, width = .016, turns = 0, radius = 0, step = .009) {
  checkRibbon(width, turns, radius, step)
  return sections(supportsFor(points), width, turns, radius, step)
}

/** Collect a room's decorations in metres, then batch once. No recentring. */
export function winterParts({
  seed = 571, detail = 'high', ribbon = 'red', finish = 'mixed', lights = 'twinkle',
  lightTrees = false, garlandSprigs = true, externalLights = false, reducedMotion = false,
} = {}) {
  if (![lightTrees, garlandSprigs, externalLights, reducedMotion].every(x => typeof x === 'boolean')) throw RangeError('Check winter switches')
  const decor = createDecor(seed, detail, ribbon, finish, lights)
  decor.garlandSprigs = garlandSprigs
  decor.externalLights = externalLights
  const anchors = []
  let built = false
  function open() {
    if (built) throw Error('Winter decorations already built')
  }
  return {
    place(piece, at, { yaw = 0, size = 1, lit = 4 } = {}) {
      open()
      if (!Object.hasOwn(pieces, piece) || piece === 'garland' || piece === 'lights') throw RangeError('Check mounted piece')
      if (!Number.isFinite(yaw) || !Number.isFinite(size) || size <= 0 ||
        !Number.isInteger(lit) || lit < 0 || lit > 4) throw RangeError('Check placement')
      const origin = pointAt(at)
      decor.frame = new THREE.Matrix4().makeRotationY(yaw).scale(new THREE.Vector3().setScalar(size)).setPosition(origin)
      pieces[piece](decor, { lit })
      decor.frame = null
      anchors.push(origin)
    },
    swag(points, sag = .07, piece = 'garland') {
      open()
      if (!['garland', 'lights'].includes(piece) || !Number.isFinite(sag) || sag < 0 || sag > .25) throw RangeError('Check swag')
      const supports = supportsFor(points)
      pieces[piece](decor, { supports, sag })
      anchors.push(...supports)
    },
    garland(points, tinsel, fullness = 1, spacing = 1) {
      open()
      if (![fullness, spacing].every(Number.isFinite) || fullness <= 0 || spacing < .1 ||
        (tinsel !== undefined && (!Array.isArray(tinsel) || !tinsel.length))) throw RangeError('Check garland')
      const path = supportsFor(points)
      decor.garland(path, tinsel, fullness, spacing)
      anchors.push(...path)
    },
    ribbon(points, color = decor.ribbonColours[0], width = .016, turns = 0, radius = 0, tail = false) {
      open()
      checkRibbon(width, turns, radius, .009)
      const path = supportsFor(points)
      if (typeof tail !== 'boolean' || (tail && (radius || path[0].equals(path.at(-1))))) throw RangeError('A loose tail needs an open centreline')
      decor.ribbon(path, color, width, turns, radius, tail)
      anchors.push(...path)
    },
    string(points, step = .07, omitEnd = false, sockets = false) {
      open()
      if (!Number.isFinite(step) || step < .005 || typeof omitEnd !== 'boolean' || typeof sockets !== 'boolean') throw RangeError('Check light spacing and sockets')
      const first = decor.bulbs.length
      const path = supportsFor(points)
      decor.string(path, step, omitEnd, sockets)
      anchors.push(...path)
      return decor.bulbs.slice(first).map(p => p.clone())
    },
    pineCone(x, y, z, size = .02) {
      open()
      if (![x, y, z, size].every(Number.isFinite) || size <= 0) throw RangeError('Check pine cone')
      decor.pineCone(x, y, z, size)
    },
    ball(x, y, z, radius = .035, color = baubles[0]) {
      open()
      if (![x, y, z, radius].every(Number.isFinite) || radius <= 0) throw RangeError('Check bauble')
      decor.ball(x, y, z, radius, color)
    },
    build() {
      open()
      built = true
      const { root, bulbs, wicks } = decor
      root.name = 'Winter decorations'
      root.userData.supports = anchors.map(p => p.toArray())
      const twinkle = finishDecor(decor, lights, reducedMotion, 1, lightTrees)
      return { root, anchors, bulbs, wicks, twinkle }
    },
  }
}
