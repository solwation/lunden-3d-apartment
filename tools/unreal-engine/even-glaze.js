// #3457: Foundry's glaze (src/realism-foundry-3d/glaze.js) keeps a mug's gloss in a 3 x 2 lookup strip on the second UV
// channel, which the Unreal export drops. The strip's middle texel is the wall: one even gloss for the whole mug, and its
// tint where the mug has no pattern of its own. (Lost: the pooled glaze on the floor and the bare clay of the foot ring.)
import * as THREE from 'three';

/** The material without its lookup strip, or null when it has none. */
export function evenGlaze(m) {
  const strip = m.roughnessMap;
  if (strip?.channel !== 1 || strip.image?.width !== 3 || strip.image.height !== 2) return null;
  const out = new THREE.MeshStandardMaterial({ name: m.name, color: m.color, roughness: m.roughness * strip.image.data[5] / 255, metalness: m.metalness, side: m.side });
  if (m.map && m.map.channel !== 1) out.map = m.map;
  else if (m.map) out.color.multiply(new THREE.Color().setRGB(...[4, 5, 6].map((k) => m.map.image.data[k] / 255), THREE.SRGBColorSpace));
  out.userData = m.userData;
  return out;
}
