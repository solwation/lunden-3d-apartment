import * as THREE from 'three'

// Store a travelling wave as two quadrature morphs. The same weights drive
// the skin and its normals, including the eyes, fin roots and scale edges.
export function bends(g, length, amplitude, waves, rigidHead = 0) {
  const { position, normal } = g.attributes
  g.morphTargetsRelative = true
  g.morphAttributes.position = []
  g.morphAttributes.normal = []
  for (const phase of [0, Math.PI / 2]) {
    const offsets = [],
      normals = []
    for (let i = 0; i < position.count; i++) {
      const tail = THREE.MathUtils.clamp((0.5 - position.getZ(i) / length - rigidHead) / (1 - rigidHead), 0, 1)
      const angle = phase - tail * waves
      const slope = amplitude * tail * (-2 * Math.sin(angle) + tail * waves * Math.cos(angle))
      offsets.push(length * amplitude * tail * tail * Math.sin(angle), 0, 0)
      normals.push(0, 0, (-slope * normal.getX(i)) / (1 - rigidHead))
    }
    g.morphAttributes.position.push(new THREE.Float32BufferAttribute(offsets, 3))
    g.morphAttributes.normal.push(new THREE.Float32BufferAttribute(normals, 3))
  }
}
