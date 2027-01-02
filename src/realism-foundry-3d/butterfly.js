import * as T from 'three'
const A = {
  span: 0.085,
  length: 0.055,
  wingY: 0.003,
  hinge: 0.004,
  fore: {
    contour: [
      [0.06, 0.2],
      [0.32, 0.82],
      [0.72, 1],
      [0.96, 0.83],
      [1, 0.47],
      [0.86, 0.15],
      [0.48, -0.04],
      [0.06, -0.12],
    ],
    hub: [0.34, 0.34],
    mark: [0.72, 0.57, 0.065],
  },
  hind: {
    contour: [
      [0.06, 0.03],
      [0.47, -0.06],
      [0.76, -0.35],
      [0.69, -0.69],
      [0.43, -0.91],
      [0.15, -0.85],
      [0.05, -0.5],
    ],
    hub: [0.29, -0.38],
    mark: [0.48, -0.55, 0.075],
  },
  markLift: 0.00032,
  body: [
    { at: [0, 0.003, -0.012], scale: [0.004, 0.004, 0.027] },
    { at: [0, 0.004, 0.014], scale: [0.006, 0.005, 0.012] },
    { at: [0, 0.004, 0.032], scale: [0.004, 0.004, 0.006] },
  ],
  antenna: { root: [0, 0.004, 0.035], end: [0.011, 0.006, 0.052], width: 0.0012 },
  fold: { min: 0.1, max: 1.5, hz: 16 },
}

// Lunden outlines and body proportions. Spans in metres are illustrative.
const speciesData = {
  peacock: [0.06, 0xbe3717, 0x382527],
  tortoiseshell: [0.05, 0xf57412, 0x241712],
  brimstone: [0.056, 0xf6e74a, 0xb6ac42],
}

export function butterfly({ species = 'peacock', pose = 'open', detail = 'full' } = {}) {
  if (
    !Object.hasOwn(speciesData, species) ||
    !['open', 'closed', 'flap'].includes(pose) ||
    !['full', 'light'].includes(detail)
  )
    throw Error('Unknown butterfly option')
  const light = detail === 'light',
    lemon = species === 'brimstone',
    eye = species === 'peacock'
  const [span, ground, edge] = speciesData[species],
    scale = span / (2 * A.span)
  const positions = [],
    colors = []
  function tri(a, b, c, tint) {
    positions.push(...a, ...b, ...c)
    const ink = new T.Color(tint)
    for (let j = 0; j < 3; j++) colors.push(ink.r, ink.g, ink.b)
  }
  const mix = (p, q, t) => p.map((v, i) => v * (1 - t) + q[i] * t)
  for (const side of [-1, 1])
    for (const shape of [A.fore, A.hind]) {
      const fore = shape === A.fore
      const point = ([x, z], layer = 0) => [
        side * x * A.span,
        A.wingY + (fore ? 0.00075 : 0) + layer * A.markLift,
        z * A.length,
      ]
      function disk(x, z, r, ink, layer) {
        const n = light ? 6 : 14
        const rim = (i) =>
          point([x + r * Math.cos((i * 2 * Math.PI) / n), z + r * 1.25 * Math.sin((i * 2 * Math.PI) / n)], layer)
        for (let i = 0; i < n; i++) tri(point([x, z], layer), rim(i), rim(i + 1), ink)
      }
      const { hub, contour } = shape
      const root = point([A.hinge / A.span, 0])
      tri(root, point(contour[0]), point(contour.at(-1)), edge)
      // Matte reverse with pale rays visible when the wings are folded.
      const underside = lemon ? 0xd4d365 : eye ? 0x50372e : 0x754421
      for (let i = 0; i < contour.length; i++) {
        const a = contour[i],
          b = contour[(i + 1) % contour.length]
        const u = mix(hub, a, lemon ? 0.95 : 0.82),
          v = mix(hub, b, lemon ? 0.95 : 0.82)
        tri(point(hub, -1), point(a, -1), point(b, -1), i % 2 ? underside : lemon ? 0xe0dc72 : 0x583f30)
        tri(point(hub), point(u), point(v), ground)
        tri(point(u), point(a), point(b), edge)
        tri(point(u), point(b), point(v), edge)
        if (!light) tri(point(hub, 1), point(u, 1), point(mix(u, v, 0.026), 1), lemon ? 0xd4c53b : 0x872911)
        if (!lemon && !eye && i > 0 && i < contour.length - 2) {
          const [x, z] = mix(mix(a, b, 0.5), hub, 0.1)
          disk(x, z, 0.025, 0x62acda, 2)
        }
      }
      const [x, z, r] = shape.mark
      disk(x - 0.12, z, 0.035, lemon ? 0xc17a38 : 0xbba172, -1.7)
      if (eye) {
        disk(x, z, r * 2.7, 0xf6ca64, 2)
        disk(x, z, r * 2.13, 0x231b2d, 3)
        disk(x + 0.018, z - 0.028, r * 1.31, 0x516cb8, 4)
        disk(x + 0.034, z + 0.01, r * 0.54, 0xe8edfa, 5)
      } else if (lemon) disk(x - 0.14, z, 0.031, 0xe47a19, 2)
      else {
        disk(x - 0.1, z, r, edge, 2)
        if (fore)
          for (const [x, z, c] of [
            [0.33, 0.68, edge],
            [0.46, 0.75, 0xffdb73],
            [0.58, 0.81, edge],
            [0.73, 0.8, 0xfff7dc],
            [0.44, 0.28, edge],
          ])
            disk(x, z, 0.069, c, 2)
      }
    }
  const wingCount = positions.length / 3
  for (const side of [-1, 1]) {
    const anchor = (x, z) => [x * side, A.wingY, z]
    tri(anchor(0, 0), anchor(A.hinge, -0.015), anchor(A.hinge, 0.011), 0x2d2117)
  }
  for (const part of A.body) {
    const g = new T.OctahedronGeometry(1, light ? 0 : 1)
    const p = g.attributes.position
    const at = (i) => part.at.map((v, j) => v + part.scale[j] * p.getComponent(i, j))
    for (let i = 0; i < p.count; i += 3) tri(at(i), at(i + 1), at(i + 2), 0x2d2117)
    g.dispose()
  }
  for (const side of [-1, 1]) {
    const { root: a, end, width: w } = A.antenna,
      b = [side * end[0], end[1], end[2]]
    const shift = ([x, y, z]) => [x + side * w, y, z]
    tri(a, b, shift(b), 0x251916)
    tri(a, shift(a), shift(b), 0x251916)
  }
  const g = new T.BufferGeometry()
  const attribute = (a) => new T.Float32BufferAttribute(a, 3)
  g.setAttribute('position', attribute(positions.map((v) => v * scale)))
  g.setAttribute('color', attribute(colors))
  g.computeVertexNormals()
  // Two relative targets span an exact rotation. Mirrored wings turn in opposite directions.
  g.morphTargetsRelative = true
  for (const key of ['position', 'normal']) {
    const p = g.attributes[key],
      radial = new Float32Array(p.count * 3),
      tangent = radial.slice()
    for (let i = 0; i < wingCount; i++) {
      const side = Math.sign(positions[3 * i])
      const x = p.getX(i) - (key === 'position' ? side * A.hinge * scale : 0)
      const y = p.getY(i) - (key === 'position' ? A.wingY * scale : 0)
      radial.set([x, y, 0], 3 * i)
      tangent.set([-side * y, side * x, 0], 3 * i)
    }
    g.morphAttributes[key] = [attribute(radial), attribute(tangent)]
  }
  const mesh = new T.Mesh(g, new T.MeshStandardMaterial({ vertexColors: true, side: T.DoubleSide, roughness: 0.8 }))
  mesh.name = 'Butterfly'
  const root = new T.Group()
  root.add(mesh)
  const weights = (a) => [Math.cos(a) - 1, Math.sin(a)]
  function fold(amount) {
    if (!Number.isFinite(amount) || amount < 0 || amount > 1) throw Error('Fold must be between 0 and 1')
    mesh.morphTargetInfluences.splice(0, 2, ...weights(A.fold.max * amount))
  }
  fold(pose === 'closed' ? 1 : 0)
  if (pose === 'flap') {
    const times = Array.from({ length: 25 }, (_, i) => (i * Math.PI) / (24 * A.fold.hz))
    const values = times.flatMap((t) =>
      weights(A.fold.max - (A.fold.max - A.fold.min) * Math.abs(Math.sin(t * A.fold.hz))),
    )
    root.animations = [
      new T.AnimationClip('Flap', times.at(-1), [
        new T.NumberKeyframeTrack('Butterfly.morphTargetInfluences', times, values),
      ]),
    ]
  }
  root.position.y = -new T.Box3().setFromObject(mesh, true).min.y
  root.updateMatrixWorld(true)
  return { root, mesh, fold }
}
