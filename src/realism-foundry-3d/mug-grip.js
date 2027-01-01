import { Matrix4, Object3D, Vector3 } from 'three'
import { mug } from './mug.js'
import { handFrame, liftHand } from './skeleton.js'

// Use the same mug for every hand, with room for one finger through its bow.
// Coordinates in the hand are across the palm, up and forward to the mug.
export function* holdMug(p, side, size, skin, spent) {
  liftHand(p, side, size)
  const { along } = handFrame(p, side)
  along.applyQuaternion(p.facing(side + 'Hand')).setY(0).normalize()
  const up = new Vector3(0, 1, 0), across = along.clone().cross(up), palm = across.clone().multiplyScalar(side === 'left' ? 1 : -1)
  const base = p.place(side + 'IndexProximal')
  const spot = (x, y, z) => base.clone().addScaledVector(palm, x).addScaledVector(up, y).addScaledVector(along, z)
  function curl(digit, angles) {
    const bones = ['Proximal', 'Intermediate', 'Distal'].map(part => side + digit + part)
    for (const name of bones) p.bones.get(name).quaternion.identity()
    bones.forEach((name, i) => {
      const start = p.place(name)
      const end = i < 2 ? p.place(bones[i+1]) : start.clone().add(start.clone().sub(p.place(bones[1])))
      const aim = start.clone().addScaledVector(palm, Math.sin(angles[i])).addScaledVector(along, Math.cos(angles[i]))
      p.aim(name, end, aim)
    })
  }
  function points(digit) {
    return skin().filter(([name]) => name.startsWith(side + digit)).flatMap(([, pts]) => pts.map(point => {
      const v = new Vector3(...point).sub(base)
      return [v.dot(palm), v.y, v.dot(along)]
    }))
  }
  const radius = .04, handle = .029, tube = .004, attachment = .0495
  if (spent()) yield
  const { root } = mug({ radius, handle, tube, attachment })
  const bow = root.getObjectByName('Handle').geometry
  bow.computeBoundingBox()
  const reach = bow.boundingBox.max.x - tube

  // Pass the middle phalanx through the opening. Look for the section of
  // finger with most room between the cup wall and the inside of the tube.
  if (spent()) yield
  curl('Index', [.31, 1.48, 2.5])
  if (spent()) yield
  const index = points('Index'), centre = p.place(side + 'IndexIntermediate').lerp(p.place(side + 'IndexDistal'), .5).sub(base)
  const y = centre.y
  let best = -Infinity, x, z
  for (let i = -10; i <= 10; i++) {
    const plane = centre.dot(palm) + .0005*i
    let min = -Infinity, max = Infinity
    for (const [a, b, c] of index) {
      const d = a - plane
      if (Math.abs(d) < radius) min = Math.max(min, c + Math.sqrt(radius*radius - d*d) - reach)
      if (Math.abs(d) < tube) {
        const inner = handle - Math.sqrt(tube*tube - d*d)
        const available = inner*inner - (b-y)**2
        if (available < 0) { max = -Infinity; break }
        max = Math.min(max, c + Math.sqrt(available) - handle)
      }
    }
    const room = max - min
    if (Number.isFinite(room) && room > best) { best = room; x = plane; z = max - .0003 }
  }
  if (!(best > .0003)) throw RangeError('The index finger does not fit through this handle')
  // Support the lower bend from below and oppose it with the thumb above.
  // Leave a fraction of a millimetre for contact between skin vertices.
  function* fit(digit, pose, low, high) {
    for (let i = 0; i < 8; i++) {
      if (spent()) yield
      const mid = (low + high)/2
      pose(mid)
      const gap = Math.min(...points(digit).map(([a, b, c]) => Math.hypot(a-x, Math.hypot(b-y, handle+z-c) - handle) - tube))
      if (gap < .00015) low = mid
      else high = mid
    }
  }
  yield* fit('Middle', angle => curl('Middle', [angle, angle+1.23, angle+2.16]), .86, 1.56)
  curl('Ring', [.95, 2.25, 3.2])
  curl('Little', [.95, 2.24, 3.2])
  const meta = side + 'ThumbMetacarpal', thumb = side + 'ThumbProximal', tip = side + 'ThumbDistal'
  p.aim(meta, p.place(thumb), spot(.017*size, .024*size, -.045*size))
  yield* fit('Thumb', h => p.aim(thumb, p.place(tip), spot(x, h*size, .002*size)), .022, .059)

  const grip = new Object3D()
  grip.name = side + 'Grip'
  grip.position.copy(spot(x, y, z))
  grip.quaternion.setFromRotationMatrix(new Matrix4().makeBasis(along.negate(), up, across.negate()))
  root.position.set(-reach, -attachment, 0)
  grip.add(root)
  return grip
}
