// #2461: preserve the original small leaf atlas. A repeating bake of the nonperiodic
// Worley field made mirrored rings; Unreal evaluates that field from these source numbers.
import { HEDGE_CLUMP, PATIO, SITE } from '../../src/config.js';
import { CLUMP_MEAN } from '../../src/hedgeclump.js';

export function hedgeProfile(material) {
  const patio = material.name === 'patio-hedge';
  const period = patio ? PATIO.hedge.texturePeriod : SITE.life.strip.hedge.texturePeriod;
  const size = patio ? HEDGE_CLUMP.size.patio : HEDGE_CLUMP.size.boxwood;
  return { source: 'src/hedgeclump.js#CLUMP_COLOR', reference: 'side', uvScale: period / size,
    mean: +CLUMP_MEAN.toFixed(4), jitter: HEDGE_CLUMP.jitter, edge: HEDGE_CLUMP.edge,
    creviceDark: HEDGE_CLUMP.creviceDark, dome: HEDGE_CLUMP.dome,
    fade: [...HEDGE_CLUMP.fade], aa: [...HEDGE_CLUMP.aa] };
}

export function hedgeTexture(material) {
  const map = material.map.clone();
  map.name = material.name;
  return map;
}
