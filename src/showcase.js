// Where glasses and bottles stand in a cabinet with glass doors (#3578): plain numbers, no three.js. src/rearrange.js puts them there when the
// cabinet they come from is put away and they would land on top of this one.
import { SHOWCASE as S } from './config.js';

/** `shelves`: [{ x0, x1, z0, z1, y, room }], `things`: [{ wide, high, bottle }] (m). The bottles stand lowest, then the glasses, spread evenly over the
 *  shelves, in one row or, where it is tight, in two. Returns a place { x, y, z } for each thing in the same order, or null for what has no room. */
export function showcasePlaces(shelves, things) {
  const out = things.map(() => null), order = things.map((t, i) => i).sort((a, b) => !!things[b].bottle - !!things[a].bottle || a - b);
  const tiers = [...shelves].sort((a, b) => a.y - b.y);
  tiers.forEach((s, k) => {
    const width = s.x1 - s.x0, here = [];
    let used = 0;
    for (const i of order.slice(0, Math.ceil(order.length / (tiers.length - k)))) {
      const t = things[i], step = t.wide + S.gap;
      if (t.high > s.room - S.above || used + step > 2 * width) continue;
      used += step; here.push(i);
    }
    for (const i of here) order.splice(order.indexOf(i), 1);
    const two = used > width, pitch = width / here.length;
    here.forEach((i, j) => { const mid = (s.z0 + s.z1) / 2, half = two ? Math.min((s.z1 - s.z0) / 4, things[i].wide / 2 + S.gap) : 0; out[i] = { x: s.x0 + (j + 0.5) * pitch, y: s.y, z: mid + (j % 2 ? half : -half) }; });
  });
  return out;
}
