import { DataTexture, LinearFilter, SRGBColorSpace, Uint16BufferAttribute, Vector3 } from 'three'

// A three by two lookup table. Across the first row: thin rim, wall, pooled glaze.
// The second row is the exposed clay. Linear filtering blends between the samples.
// Use the ordinary glTF dielectric reflection so even a core viewer gets the gloss.
function strip(channel, samples, clay) {
  const pixels = [...samples, clay, clay, clay].flatMap(rgb => [...rgb, 255])
  const texture = new DataTexture(new Uint8Array(pixels), 3, 2)
  texture.magFilter = texture.minFilter = LinearFilter
  texture.channel = channel
  texture.needsUpdate = true
  return texture
}

export function glaze(material, geometry, profile) {
  if (!['creamware', 'porcelain', 'celadon', 'Glaze'].includes(material.name)) return
  const { position, normal, uv } = geometry.attributes
  if (!material.roughnessMap) {
    const channel = uv ? 1 : 0
    material.map = strip(channel, [[255, 255, 255], [244, 246, 245], [218, 234, 230]], [229, 209, 185])
    material.map.colorSpace = SRGBColorSpace
    material.roughness = 1
    material.metalnessMap = material.roughnessMap = strip(channel, [[0, 52, 0], [0, 30, 0], [0, 20, 0]], [0, 205, 0])
  }

  // Keep the decoration UVs. Sample by position so the slight waviness of
  // the fired surface meets across the seam without moving contact points.
  const coords = new Uint16BufferAttribute(new Uint16Array(position.count * 2), 2, true)
  const p = new Vector3(), n = new Vector3()
  for (let i = 0; i < position.count; i++) {
    const { x, y, z } = p.fromBufferAttribute(position, i)
    n.fromBufferAttribute(normal, i)
    const [depth, bare = 0] = profile ? profile(y, Math.hypot(x, z), n.y) : [0]
    coords.setXY(i, .5 + depth / 3, .25 + bare / 2)
    if (profile) {
      n.x += .009 * Math.sin(375 * x + 215 * y + 93 * z)
      n.z += .009 * Math.cos(127 * x - 243 * y + 345 * z)
      n.normalize()
      normal.setXYZ(i, n.x, n.y, n.z)
    }
  }
  geometry.setAttribute(uv ? 'uv1' : 'uv', coords)
}
