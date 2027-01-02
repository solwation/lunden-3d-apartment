// #3561: the library's woven patterns, one drawing for rugs, curtains, upholstery and the swatches in Konfigurera.
// Every pattern fills one n × n tile that repeats. `share` = how much of a stripe's tile the ink takes.
export function drawFabric(ctx, choice, n, share = 1 / 2) {
  const { pattern } = choice;
  ctx.fillStyle = choice.color; ctx.fillRect(0, 0, n, n);
  ctx.fillStyle = choice.ink ?? choice.color;
  if (pattern === 'stripe') ctx.fillRect(0, 0, n * share, n);
  else if (pattern === 'check') { ctx.fillRect(0, 0, n / 2, n / 2); ctx.fillRect(n / 2, n / 2, n / 2, n / 2); }
  else if (pattern === 'dots') {
    const dot = (x, y) => { ctx.beginPath(); ctx.arc(x, y, n * 0.1, 0, Math.PI * 2); ctx.fill(); };
    dot(n / 4, n / 4); dot(n * 3 / 4, n * 3 / 4);
  } else if (pattern === 'gingham') { // two sets of half-dense threads, twice a tile
    ctx.globalAlpha = 0.5;
    for (const at of [0, n / 2]) { ctx.fillRect(at, 0, n / 4, n); ctx.fillRect(0, at, n, n / 4); }
    ctx.globalAlpha = 1;
  } else if (pattern === 'zigzag') {
    for (const at of [0, n / 2]) for (const wrap of [-n / 2, 0, n / 2]) {
      const y = at + wrap; ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(n / 2, y + n / 4); ctx.lineTo(n, y);
      ctx.lineTo(n, y + n / 5); ctx.lineTo(n / 2, y + n / 4 + n / 5); ctx.lineTo(0, y + n / 5); ctx.fill();
    }
  } else if (pattern === 'rainbow') choice.inks.forEach((ink, i, { length }) => { const x = Math.round(n * i / length); ctx.fillStyle = ink; ctx.fillRect(x, 0, Math.round(n * (i + 1) / length) - x, n); });
}
