import { Float32BufferAttribute, MeshStandardMaterial, MeshPhysicalMaterial } from 'three'
import { steelDetail, brassDetail, lacquerDetail, velvetDetail } from './finishes.ts'

// Linear roughness, sRGB base colour. Starting values for an environment-lit scene.
export const finishes = {
  brass: { color: 0xc59252, metalness: 1, roughness: .34, detail: brassDetail },
  walnut: { color: 0x704126, metalness: 0, roughness: .4, detail: lacquerDetail },
  mahogany: { color: 0x5c2414, metalness: 0, roughness: .3, detail: lacquerDetail },
  velvet: { color: 0x683041, metalness: 0, roughness: .8, detail: velvetDetail },
  porcelain: { color: 0xf3ebd6, metalness: 0, roughness: .24 },
  ink: { color: 0x152122, metalness: 0, roughness: .46 },
  gilt: { color: 0xf2b84b, metalness: 1, roughness: .24 },
  steel: { color: 0xa2adb2, metalness: 1, roughness: .31, detail: steelDetail },
  enamel: { color: 0xac2c1c, metalness: 0, roughness: .26 },
  creamware: { color: 0xe6dcc6, metalness: 0, roughness: .3 },
  celadon: { color: 0x7fa08c, metalness: 0, roughness: .2 },
  glass: { color: 0xfaffff, metalness: 0, roughness: .055, transmission: .98, ior: 1.51, thickness: .002 }
}

export function material(name, { resolution = 0, polish, ...options } = {}) {
  if (!Object.hasOwn(finishes, name)) throw RangeError('Unknown finish: ' + name)
  const { detail, ...base } = finishes[name]
  if (![0, 64, 128, 256, 512, 1024].includes(resolution)) throw RangeError('Invalid map resolution')
  const maps = resolution && detail ? { ...detail(resolution, polish), roughness: 1 } : {}
  const Material = base.transmission ? MeshPhysicalMaterial : MeshStandardMaterial
  return new Material({ name, ...base, ...maps, ...options })
}

/** 64 mm per repeat. Project handling marks continuously through round parts,
 * so coincident points agree even on a split seam or a closed end. On a
 * lathe, distance along the profile keeps the grain level over the shoulder. */
export function steelUV(g, direction = 'sheet', scale = 1) {
  const { position: p } = g.attributes
  const uv = new Float32BufferAttribute(new Float32Array(p.count * 2), 2)
  const rows = direction === 'turned' ? g.parameters.points.length : 0
  let distance = 0
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), z = p.getZ(i)
    let u = x + .6 * z, v = y + z
    if (rows) {
      distance = i % rows ? distance + Math.hypot(x - p.getX(i - 1), y - p.getY(i - 1), z - p.getZ(i - 1)) : 0
      v = distance
    } else if (direction === 'length') {
      u = z
      v = x + .6 * y
    } else if (direction === 'loop') {
      u = x + y
      v = z
    }
    uv.setXY(i, u * scale / .064, v * scale / .064)
  }
  g.setAttribute('uv', uv)
}
