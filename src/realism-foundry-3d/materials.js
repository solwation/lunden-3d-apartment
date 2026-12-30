import { MeshStandardMaterial, MeshPhysicalMaterial } from 'three'
import { brassDetail, lacquerDetail, velvetDetail } from './finishes.ts'

// Linear roughness, sRGB base colour. Starting values for an environment-lit scene.
export const finishes = {
  brass: { color: 0xc59252, metalness: 1, roughness: .34, detail: brassDetail },
  walnut: { color: 0x704126, metalness: 0, roughness: .4, detail: lacquerDetail },
  mahogany: { color: 0x5c2414, metalness: 0, roughness: .3, detail: lacquerDetail },
  velvet: { color: 0x683041, metalness: 0, roughness: .8, detail: velvetDetail },
  porcelain: { color: 0xf3ebd6, metalness: 0, roughness: .24 },
  ink: { color: 0x152122, metalness: 0, roughness: .46 },
  gilt: { color: 0xf2b84b, metalness: 1, roughness: .24 },
  steel: { color: 0xa2adb2, metalness: 1, roughness: .31 },
  enamel: { color: 0xac2c1c, metalness: 0, roughness: .26 },
  creamware: { color: 0xe6dcc6, metalness: 0, roughness: .3 },
  celadon: { color: 0x7fa08c, metalness: 0, roughness: .2 },
  glass: { color: 0xfaffff, metalness: 0, roughness: .055, transmission: .98, ior: 1.51, thickness: .002 }
}

export function material(name, { resolution = 0, ...options } = {}) {
  if (!Object.hasOwn(finishes, name)) throw RangeError('Unknown finish: ' + name)
  const { detail, ...base } = finishes[name]
  if (![0, 64, 128, 256, 512, 1024].includes(resolution)) throw RangeError('Invalid map resolution')
  const maps = resolution && detail ? { ...detail(resolution), roughness: 1 } : {}
  const Material = base.transmission ? MeshPhysicalMaterial : MeshStandardMaterial
  return new Material({ name, ...base, ...maps, ...options })
}
