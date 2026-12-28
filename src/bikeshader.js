// #2148: turns a bicycle mesh's wheels, crank (pedals stay level) and steered parts in the VERTEX SHADER, from the `aBike` attribute
// (part, steered; bikeride.js bikeVertexParts) and the per-bicycle uniform `uBike` = (wheel, crank, steer): no extra draw call, no CPU rewrite.
// One material (and uniform) per bicycle - three.js re-uploads a built-in material's uniforms only when the material changes between
// draws - sharing one program (the cache key).
import * as THREE from 'three';
import { BIKE_RIDE as R } from './config.js';
import { bikeVertexParts } from './bikeride.js';

/** Give `geometry` the `aBike` attribute (kind: 'frame' | 'tyres' | 'metal' | 'spokes' | 'any', see bikeVertexParts). */
export function addBikeParts(geometry, kind) {
  const n = geometry.attributes.position.count, { parts, steered } = bikeVertexParts(geometry.attributes.position.array, kind, n), b = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) { b[i * 2] = parts[i]; b[i * 2 + 1] = steered[i]; }
  geometry.setAttribute('aBike', new THREE.BufferAttribute(b, 2));
  return geometry;
}

/** The vertex-shader patch: turn by `src` (a vec4/vec3 expression: wheel, crank, steer), declared by `decl`. */
function patchBike(material, decl, src, key, uniforms = {}) {
  const k = R.steerPivotX.toFixed(3), previous = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    previous?.call(material, shader, renderer);
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = `attribute vec2 aBike;\n${decl}\nvec2 bikeRot(vec2 p, vec2 c, float a) { float s = sin(a), k = cos(a); vec2 d = p - c; return c + vec2(d.x * k - d.y * s, d.x * s + d.y * k); }\n`
      + shader.vertexShader.replace('#include <begin_vertex>', `#include <begin_vertex>
  vec3 bikeTurn = ${src}.xyz;
  float bikePart = aBike.x;
  if (bikePart > 0.5 && bikePart < 1.5) transformed.xy = bikeRot(transformed.xy, vec2(-0.5, 0.34), bikeTurn.x);
  else if (bikePart > 1.5 && bikePart < 2.5) transformed.xy = bikeRot(transformed.xy, vec2(0.42, 0.34), bikeTurn.x);
  else if (bikePart > 2.5 && bikePart < 3.5) transformed.xy = bikeRot(transformed.xy, vec2(-0.05, 0.36), bikeTurn.y);
  else if (bikePart > 3.5) { float c0 = transformed.y > 0.36 ? 0.53 : 0.19, dy = c0 - 0.36; transformed.xy = vec2(-0.05 - dy * sin(bikeTurn.y), 0.36 + dy * cos(bikeTurn.y)) + vec2(transformed.x + 0.05, transformed.y - c0); }
  if (aBike.y > 0.5) { float k = cos(bikeTurn.z), s = sin(bikeTurn.z), dx = transformed.x - ${k}; transformed.x = ${k} + dx * k + transformed.z * s; transformed.z = -dx * s + transformed.z * k; }`);
  };
  material.customProgramCacheKey = () => key + material.type;
}

/** Patch a Lambert / Basic `material` (vertex colours) so that it turns by `uniform.value` (Vector4: wheel, crank, steer). Returns the uniform. */
export function turnableBikeMaterial(material) {
  const uBike = { value: new THREE.Vector4() };
  patchBike(material, 'uniform vec4 uBike;', 'uBike', 'bike-turn-2148-', { uBike });
  return uBike;
}

/** #3377: patch the material of an InstancedMesh of bikes so that each instance turns by its own (wheel, crank, steer) in the
 * `aBikeTurn` instance attribute; adds that attribute to `mesh.geometry` (zeros) and returns it. The geometry needs addBikeParts(). */
export function turnableInstancedBikes(mesh, attribute = null) {
  const a = attribute ?? new THREE.InstancedBufferAttribute(new Float32Array(mesh.count * 3), 3);
  a.setUsage(THREE.DynamicDrawUsage);
  mesh.geometry.setAttribute('aBikeTurn', a);
  patchBike(mesh.material, 'attribute vec3 aBikeTurn;', 'aBikeTurn', 'bike-turn-instanced-3377-');
  return a;
}
