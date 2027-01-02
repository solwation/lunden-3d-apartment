import * as THREE from 'three'
import { squirrelRigGeometry, SQUIRREL_JOINTS, TAIL } from './squirrel-coat.js'

// Lunden joint order and pivots, in metres relative to the parent.
const layout = [
  [-1, 0, 0, 0],
  [0, 0, 0.075, -0.065],
  [1, 0, 0.02, 0.065],
  [2, 0, 0.02, 0.055],
  [3, 0, 0.02, 0.038],
  [4, 0, -0.012, 0.045],
  [4, 0.021, 0.028, -0.01],
  [4, -0.021, 0.028, -0.01],
  [3, 0.026, -0.045, 0.015],
  [8, 0, -0.03, 0.015],
  [9, 0, -0.025, 0.01],
  [3, -0.026, -0.045, 0.015],
  [11, 0, -0.03, 0.015],
  [12, 0, -0.025, 0.01],
  [1, 0.04, -0.015, 0.005],
  [14, 0, -0.05, 0.015],
  [1, -0.04, -0.015, 0.005],
  [16, 0, -0.05, 0.015],
  ...TAIL.rest.map(([y, z], i) =>
    i ? [17 + i, 0, y - TAIL.rest[i - 1][0], z - TAIL.rest[i - 1][1]] : [1, 0, 0, -0.035],
  ),
]
const coats = {
  summer: { color: 0xb65c2c, belly: 0xf3dbbb, tail: 0xa74922, tip: 0xe79556, width: 1 },
  winter: { color: 0x89695a, belly: 0xf3e7d4, tail: 0x844635, tip: 0xd9b7a0, width: 1.08, winter: true },
}

// Local X angles in radians. The back feet stay planted as the torso rises.
const sit = { Haunch: -0.91, Head: 0.68, Thigh_L: 0.91, Thigh_R: 0.91, Tail_0: 0.61 }
const poses = {
  standing: {},
  sitting: { ...sit, Arm_L: -0.23, Arm_R: -0.23, Forearm_L: -0.48, Forearm_R: -0.48 },
  holding: { ...sit, Head: 0.88, Arm_L: -0.54, Arm_R: -0.54, Forearm_L: -1.03, Forearm_R: -1.03 },
  hop: { Arm_L: -0.87, Arm_R: -0.87, Thigh_L: 0.84, Thigh_R: 0.84, Tail_0: -0.43, Tail_2: -0.28 },
  ascending: { Root: -Math.PI / 2, Arm_L: -0.32, Arm_R: 0.19, Thigh_R: 0.32, Thigh_L: -0.19, Tail_0: -0.55 },
  descending: { Root: Math.PI / 2, Arm_L: 0.19, Arm_R: -0.32, Thigh_L: 0.32, Thigh_R: -0.19, Tail_0: -0.55 },
}
export function squirrel({ coat = 'summer', detail = 'full', pose = 'standing' } = {}) {
  if (!Object.hasOwn(coats, coat) || !Object.hasOwn(poses, pose) || !['full', 'light'].includes(detail))
    throw Error('Unknown squirrel option')
  const root = new THREE.Group()
  root.name = 'Red squirrel'
  const mesh = new THREE.SkinnedMesh(
    squirrelRigGeometry(coats[coat], detail === 'light'),
    new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92 }),
  )
  mesh.name = 'Squirrel_Mesh'
  root.add(mesh)
  const bones = SQUIRREL_JOINTS.map((name) => Object.assign(new THREE.Bone(), { name }))
  layout.forEach(([parent, x, y, z], i) => {
    bones[i].position.set(x, y, z)
    ;(bones[parent] ?? root).add(bones[i])
  })
  root.updateMatrixWorld(true)
  mesh.bind(new THREE.Skeleton(bones))
  for (const bone of bones) bone.rotation.x = poses[pose][bone.name.slice(6)] ?? 0
  if (pose === 'holding') {
    for (const i of [9, 12]) bones[i].rotation.z = i === 9 ? -0.38 : 0.38
    const nut = new THREE.Mesh(
      new THREE.SphereGeometry(0.014, 12, 8),
      new THREE.MeshStandardMaterial({ color: 0x773819, roughness: 0.55 }),
    )
    nut.name = 'Hazelnut'
    nut.scale.y = 1.12
    nut.position.set(0, -0.003, 0.182)
    bones[1].add(nut)
  }
  root.updateMatrixWorld(true)
  mesh.computeBoundingSphere()
  mesh.computeBoundingBox()
  const bounds = new THREE.Box3().setFromObject(root, true)
  root.position.y = -bounds.min.y
  if (pose === 'ascending') root.position.z = -bounds.max.z
  if (pose === 'descending') root.position.z = -bounds.min.z
  root.updateMatrixWorld(true)
  return { root, mesh, bones }
}
