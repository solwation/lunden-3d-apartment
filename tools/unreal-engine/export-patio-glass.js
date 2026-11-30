// Original-only patio glazing inputs from the same objects used by the web renderer.
import * as THREE from 'three';
import { COLORS, ROOM_PROBE, UNIT_TOP } from '../../src/config.js';
import { roomEnv } from '../../src/roomprobe.js';

function base64(bytes) {
  let output = '';
  for (let start = 0; start < bytes.length; start += 8192) {
    output += String.fromCharCode(...bytes.subarray(start, start + 8192));
  }
  return btoa(output);
}

function paintedEnvironment() {
  const renderer = new THREE.WebGLRenderer();
  try {
    const pmrem = new THREE.PMREMGenerator(renderer);
    try {
      const target = pmrem.fromEquirectangular(roomEnv());
      try {
        const { width, height } = target;
        if (target.texture.type !== THREE.HalfFloatType || width !== 336 || height !== 256) {
          throw new Error('Unexpected source painted-environment format');
        }
        const pixels = new Uint16Array(width * height * 4);
        renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels);
        const gl = renderer.getContext();
        if (gl.getError() !== gl.NO_ERROR || gl.isContextLost() || !pixels.some(Boolean)) {
          throw new Error('Cannot read the source painted environment');
        }
        return { width, height, format: 'rgba16f-le-bottom-up',
          data: base64(new Uint8Array(pixels.buffer)),
          paintedNight: ROOM_PROBE.paintedNight, intensity: ROOM_PROBE.k.window };
      } finally { target.dispose(); }
    } finally { pmrem.dispose(); }
  } finally {
    renderer.dispose();
    renderer.forceContextLoss();
  }
}

function exportedPanes(root, depth) {
  const panes = [];
  root.updateMatrixWorld(true);
  let surface;
  root.traverseVisible(mesh => {
    const m = mesh.material;
    if (!mesh.isMesh || !m?.color || m.color.getHex() !== COLORS.glass ||
        m.opacity !== 0.1 || m.roughness !== 0.02 || m.metalness !== 0) return;
    const box = new THREE.Box3().setFromObject(mesh, true);
    if (box.max.z < depth - 0.2) return;
    if (box.max.z - box.min.z >= 0.025 || !mesh.userData.id) {
      throw new Error('Unexpected patio pane in the actual L1007 GLB tree');
    }
    const params = { base: m.color.toArray(), opacity: m.opacity, roughness: m.roughness };
    if (surface && JSON.stringify(surface) !== JSON.stringify(params)) {
      throw new Error('Source patio panes no longer share identical material inputs');
    }
    surface = params;
    panes.push({ id: mesh.userData.id, min: box.min.toArray(), max: box.max.toArray() });
  });
  if (panes.length === 0 || new Set(panes.map(pane => pane.id)).size !== panes.length) {
    throw new Error('Missing or duplicated exported patio pane');
  }
  return { surface, panes };
}

function sourceOverlays(world, width, depth) {
  const planar = [], walls = [], contacts = [];
  const point = new THREE.Vector3(), instance = new THREE.Matrix4();
  world.object.updateMatrixWorld(true);
  const insidePlan = (x, z) => x >= -0.015 && z >= -0.015 && x <= width + 0.015 && z <= depth + 0.015;
  world.object.traverseVisible(mesh => {
    const m = mesh.material;
    if (!mesh.isMesh || m?.blendSrc !== THREE.DstColorFactor || mesh.renderOrder !== 1) return;
    const p = mesh.geometry.getAttribute('position');
    if (mesh.name === 'contact-shadows' && mesh.isInstancedMesh) {
      const half = mesh.geometry.getAttribute('aHalf');
      for (let i = 0; i < mesh.count; i++) {
        mesh.getMatrixAt(i, instance);
        instance.premultiply(mesh.matrixWorld);
        const values = instance.elements;
        if (!insidePlan(values[12], values[14]) || values[13] < -0.01 || values[13] > UNIT_TOP
            || !Math.hypot(values[0], values[2]) || !Math.hypot(values[8], values[10])) continue;
        contacts.push({ world: instance.toArray(), half: [half.getX(i), half.getY(i)],
          soft: m.uniforms.uSoft.value, radius: m.uniforms.uRadius.value, strength: m.uniforms.uStrength.value });
      }
      return;
    }
    const vertices = Array.from({ length: p.count }, (_, i) =>
      point.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld).toArray());
    if (!vertices.every(([x, y, z]) => insidePlan(x, z) && y >= -0.01 && y <= UNIT_TOP)) return;
    if (m.depthWrite || !m.depthTest || m.side !== THREE.FrontSide ||
        m.polygonOffsetFactor !== -2 || m.polygonOffsetUnits !== -2 || m.toneMapped) {
      throw new Error('Unexpected source patio AO depth or blend contract');
    }
    const distances = mesh.geometry.getAttribute('aDist');
    if (mesh.name === 'wall-ao' && distances) {
      if (mesh.geometry.index || p.count % 3 !== 0 || distances.count !== p.count) {
        throw new Error('Invalid source wall AO triangles');
      }
      walls.push({ vertices, distances: Array.from({ length: distances.count }, (_, i) =>
        [distances.getX(i), distances.getY(i), distances.getZ(i), distances.getW(i)]),
      coefficients: Object.fromEntries(['Floor', 'Ceil', 'Corner'].map(key =>
        [key.toLowerCase(), m.uniforms['u' + key].value.toArray()])) });
    } else if (m.isMeshBasicMaterial && m.map?.image?.toDataURL && p.count <= 16) {
      const uv = mesh.geometry.getAttribute('uv');
      if (m.map.flipY || m.map.colorSpace !== THREE.SRGBColorSpace || !uv || !mesh.geometry.index) {
        throw new Error('Invalid source floor or ceiling AO map');
      }
      planar.push({ vertices, uv: Array.from({ length: uv.count }, (_, i) => [uv.getX(i), uv.getY(i)]),
        indices: Array.from(mesh.geometry.index.array), png: m.map.image.toDataURL('image/png').split(',')[1] });
    }
  });
  if (planar.length !== 4 || walls.length !== 2 || contacts.length === 0) {
    throw new Error(`Incomplete source patio AO geometry (${planar.length} planes, ${walls.length} walls, ${contacts.length} contacts)`);
  }
  return { planar, walls, contacts };
}

export function patioGlassData(world, l1007Root, width, depth) {
  return { version: 1, ...exportedPanes(l1007Root, depth),
    ...sourceOverlays(world, width, depth), environment: paintedEnvironment() };
}
