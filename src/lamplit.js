import { AVATAR_LIGHT } from './config.js';
import { LAMP_FDECL, lampGlsl, lampUniforms } from './avatarlight.js';

// Small things on the ground in the light of the outdoor lamps (#3572), which have no light of their own: the same warm light as on the
// avatars (#2039, src/avatarlight.js), on materials of any kind. Without it a hedgehog is a black spot on a lit lawn.

/** Gives `root` its own copies of its materials, lit by one value: returns (k) => void, 0 (no lamp near) … 1. */
export function lampLit(root) {
  const { uLamp } = lampUniforms(), copies = new Map();
  const own = (m) => {
    if (copies.has(m)) return copies.get(m);
    const c = m.clone(), hook = m.onBeforeCompile, key = m.customProgramCacheKey;
    c.onBeforeCompile = function (shader, renderer) {
      hook.call(this, shader, renderer);
      shader.uniforms.uLamp = uLamp;
      shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>\n${LAMP_FDECL}`).replace('#include <opaque_fragment>', `${lampGlsl()}\n#include <opaque_fragment>`);
    };
    c.customProgramCacheKey = () => `${key.call(m)}|lamplit`;
    copies.set(m, c);
    return c;
  };
  root.traverse((o) => { if (o.isMesh && o.material?.visible !== false) o.material = Array.isArray(o.material) ? o.material.map(own) : own(o.material); });
  return (k) => { uLamp.value = k; };
}
/** The height to ask `lampLight` for when the thing lies at `y`: it reckons with somebody's chest. */
export const lampHeight = (y) => y - AVATAR_LIGHT.lamp.chest;
