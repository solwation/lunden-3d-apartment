// Mussels adapted from the Lunden valve profile. See PROVENANCE.md.
import * as THREE from 'three'
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js'
const C = {
  shape: { width: 0.5, thick: 0.34, taper: 0.42, segments: [12, 8] },
  river: { shell: 0x24241c, band: 0x635838, edge: 0x161812, umbo: 0x9b865f },
  blue: { shell: 0x0f1220, band: 0x29355c, edge: 0x1a1f33, umbo: 0x868ca6 },
  crack: {
    gape: { ajar: 0.38, open: 0.85 },
    colors: { inside: 0xb9c3d6, meat: 0xf0c58a, rim: 0x3a4468 },
    meat: { size: [0.56, 0.2, 0.3], at: [0.06, -0.03, 0.04], segments: [8, 5] },
  },
}
const smooth = (t) => {
  t = Math.max(0, Math.min(1, t))
  return t * t * (3 - 2 * t)
}

/** One shell (both valves closed), 1 long along x with the hinge end at -x, lying on its side (thickness along y); vertex colours. */
function musselGeometry(light, colors) {
  const F = C.shape,
    g = new THREE.SphereGeometry(0.5, ...(light ? F.segments : [32, 24])).rotateZ(Math.PI / 2),
    p = g.attributes.position,
    col = new Float32Array(p.count * 3)
  const shell = new THREE.Color(colors.shell),
    band = new THREE.Color(colors.band),
    edge = new THREE.Color(colors.edge),
    umbo = new THREE.Color(colors.umbo),
    c = new THREE.Color()
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i),
      u = x + 0.5,
      f = F.taper + (1 - F.taper) * smooth(u * 1.5),
      y = p.getY(i) * 2,
      z = p.getZ(i) * 2 // (u: 0 at the hinge, 1 at the broad end)
    p.setXYZ(i, x, y * 0.5 * F.thick * f, z * 0.5 * F.width * f + 0.07 * Math.sin(u * Math.PI)) // a teardrop with one straighter and one rounder side
    c.copy(shell).lerp(band, 0.55 * smooth(Math.sin(u * 22 + z * 0.6) * 1.5 - 0.3) * smooth(u * 3)) // growth bands across the shell
    if (!light) {
      const ridge = Math.sin(75 * u + 1.6 * z)
      c.multiplyScalar(0.95 + 0.22 * ridge)
      p.setY(i, p.getY(i) * (1 + 0.018 * ridge))
    }
    c.lerp(edge, smooth(1 - Math.abs(y) * 2.2)) // the seam between the valves
    c.lerp(umbo, 0.7 * smooth(1 - u * 5)) // the worn hinge end
    col.set([c.r, c.g, c.b], i * 3)
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3))
  g.deleteAttribute('uv')
  // Weld the duplicated UV seam and poles before averaging the valve normals.
  g.deleteAttribute('normal')
  const shellGeometry = mergeVertices(g, 1e-6)
  g.dispose()
  shellGeometry.computeVertexNormals()
  shellGeometry.computeBoundingSphere()
  return shellGeometry
}

/** The opened shell, in the closed shell's frame: the lower valve as it lay, the upper one standing open `crack.gape` rad about the
 * hinge, both with a pearly inside, and the pale meat lying in the lower valve. One non-indexed vertex-coloured geometry. */
function crackedGeometry(closed, gape) {
  const K = C.crack,
    g = closed.toNonIndexed(),
    p = g.attributes.position,
    nr = g.attributes.normal,
    cl = g.attributes.color,
    n = p.count
  const blob = new THREE.SphereGeometry(0.5, ...K.meat.segments).toNonIndexed(),
    bp = blob.attributes.position,
    bn = blob.attributes.normal
  const total = n * 2 + bp.count,
    P = new Float32Array(total * 3),
    N = new Float32Array(total * 3),
    K3 = new Float32Array(total * 3)
  const inside = new THREE.Color(K.colors.inside),
    rim = new THREE.Color(K.colors.rim),
    meat = new THREE.Color(K.colors.meat),
    c = new THREE.Color()
  const cos = Math.cos(gape),
    sin = Math.sin(gape)
  let w = 0
  const put = (x, y, z, nx, ny, nz, up) => {
    // (the upper valve turns about the hinge line: z through x = -0.5)
    if (up) {
      const dx = x + 0.5
      x = -0.5 + dx * cos - y * sin
      y = dx * sin + y * cos
      const mx = nx * cos - ny * sin
      ny = nx * sin + ny * cos
      nx = mx
    }
    P.set([x, y, z], w * 3)
    N.set([nx, ny, nz], w * 3)
    K3.set([c.r, c.g, c.b], w * 3)
    w++
  }
  for (let t = 0; t < n; t += 3) {
    const up = p.getY(t) + p.getY(t + 1) + p.getY(t + 2) >= 0,
      half = (i) => (up ? Math.max(0, p.getY(i)) : Math.min(0, p.getY(i))) // each valve ends at the seam
    for (const k of [0, 1, 2]) {
      const i = t + k
      c.fromBufferAttribute(cl, i)
      put(p.getX(i), half(i), p.getZ(i), nr.getX(i), nr.getY(i), nr.getZ(i), up)
    } // the outside, as it was
    for (const k of [0, 2, 1]) {
      const i = t + k,
        y = half(i)
      c.copy(inside).lerp(rim, smooth(1 - Math.abs(y) / 0.035))
      put(p.getX(i), y, p.getZ(i), -nr.getX(i), -nr.getY(i), -nr.getZ(i), up)
    } // the inside
  }
  const [sx, sy, sz] = K.meat.size,
    [ax, ay, az] = K.meat.at
  for (let i = 0; i < bp.count; i++) {
    const l = Math.hypot(bn.getX(i) / sx, bn.getY(i) / sy, bn.getZ(i) / sz) || 1
    c.copy(meat).lerp(rim, 0.25 * smooth(Math.abs(bp.getZ(i)) * 4 - 1)) // a darker mantle edge
    put(
      ax + bp.getX(i) * sx,
      ay + bp.getY(i) * sy,
      az + bp.getZ(i) * sz,
      bn.getX(i) / sx / l,
      bn.getY(i) / sy / l,
      bn.getZ(i) / sz / l,
      false,
    )
  }
  const out = new THREE.BufferGeometry()
  out.setAttribute('position', new THREE.BufferAttribute(P, 3))
  out.setAttribute('normal', new THREE.BufferAttribute(N, 3))
  out.setAttribute('color', new THREE.BufferAttribute(K3, 3))
  out.computeBoundingSphere()
  g.dispose()
  blob.dispose()
  closed.dispose()
  return out
}

// Both valves and the mantle share one draw, including in an instanced bed.
export function mussel({ species = 'river', pose = 'shut', detail = 'full' } = {}) {
  if (!['river', 'blue'].includes(species) || !['shut', 'ajar', 'open'].includes(pose) || !['full', 'light'].includes(detail))
    throw RangeError('Unknown mussel option')
  const closed = musselGeometry(detail === 'light', C[species])
  const g = pose === 'shut' ? closed : crackedGeometry(closed, C.crack.gape[pose])
  g.scale(0.075, 0.075, 0.075)
  g.computeBoundingBox()
  g.translate(0, -g.boundingBox.min.y, 0)
  const mesh = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ roughness: 0.32, vertexColors: true }))
  mesh.name = 'Valves'
  const root = new THREE.Group()
  root.add(mesh)
  return { root, mesh }
}
