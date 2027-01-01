// #3560: how loud and how shrill the wind is: the game's own src/audio.js rendered offline, A-weighted level (dB re full scale) and the
// tonal peak (how far the strongest 1/3 octave between 500 Hz and 5 kHz stands above its neighbours), for each game given.
//   PLAYWRIGHT_MODULE=… tools/browsertest.sh node tools/windlevel3560browser.cjs http://localhost:8137 [http://localhost:8138 …]
const kit = require('./testkit.cjs');
const ANALYSE = `const aWeight = (f) => { const q = f * f, r = (12194 ** 2 * q * q) / ((q + 20.6 ** 2) * Math.sqrt((q + 107.7 ** 2) * (q + 737.9 ** 2)) * (q + 12194 ** 2)); return 20 * Math.log10(r) + 2; };
function power(x, n = 8192) { // mean power spectrum, Hann windows half overlapped
  const sum = new Float64Array(n / 2); let count = 0;
  for (let at = 0; at + n <= x.length; at += n / 2, count++) {
    const re = new Float64Array(n), im = new Float64Array(n);
    for (let i = 0; i < n; i++) { let j = 0; for (let b = 1, v = i; b < n; b <<= 1, v >>= 1) j = (j << 1) | (v & 1); re[j] = x[at + i] * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / n)); }
    for (let size = 2; size <= n; size <<= 1) for (let k = 0; k < size / 2; k++) {
      const c = Math.cos(-2 * Math.PI * k / size), s = Math.sin(-2 * Math.PI * k / size);
      for (let i = k; i < n; i += size) { const j = i + size / 2, tr = re[j] * c - im[j] * s, ti = re[j] * s + im[j] * c; re[j] = re[i] - tr; im[j] = im[i] - ti; re[i] += tr; im[i] += ti; }
    }
    for (let i = 0; i < n / 2; i++) sum[i] += (re[i] ** 2 + im[i] ** 2) * 2 / (n * n * 0.375);
  }
  return sum.map((v) => v / count);
}
window.analyse = (d) => { // [dB(A) re full scale, dB the strongest third octave stands above its neighbours]
  const p = power(d), hz = 48000 / 8192; let a = 0; for (let i = 1; i < p.length; i++) a += p[i] * 10 ** (aWeight(i * hz) / 10);
  const bands = []; for (let f = 400; f < 6400; f *= 2 ** (1 / 3)) { let s = 0, m = 0; for (let i = Math.ceil(f * 2 ** (-1 / 6) / hz); i * hz < f * 2 ** (1 / 6); i++) { s += p[i]; m++; } bands.push(10 * Math.log10(s / m)); }
  return [10 * Math.log10(a), Math.max(...bands.slice(1, -1).map((v, i) => v - (bands[i] + bands[i + 2]) / 2))];
};`;
(async () => {
  const browser = await kit.launch(['--autoplay-policy=no-user-gesture-required']), table = {};
  try {
    const games = process.argv.slice(2);
    for (const [g, base] of games.entries()) {
      const page = await (await browser.newContext()).newPage(); page.on('pageerror', (e) => { console.error(e.message); process.exitCode = 1; });
      await page.route('**/src/bootstrap.js', (r) => r.fulfill({ contentType: 'text/javascript', body: '//' })); await page.goto(base); await page.evaluate(ANALYSE);
      const sounds = await page.evaluate(async () => {
        const W = await import('/src/windsound.js'), P = await import('/src/windsim.js'), AC = window.AudioContext, rnd = Math.random, out = {}; let n = 0;
        const render = async (name, play) => {
          const ctx = new OfflineAudioContext(1, 48000 * 5, 48000); let seed = 7; Math.random = () => ((seed = seed * 16807 % 2147483647) / 2147483647); window.AudioContext = function () { return ctx; };
          try { const A = await import(`/src/audio.js?w=${++n}`); A.initAudio(); play(A); out[name] = window.analyse((await ctx.startRendering()).getChannelData(0).slice(48000)); } finally { Math.random = rnd; window.AudioContext = AC; }
        };
        for (const speed of [4, 9, 18]) for (const [place, o] of [['ute sommar', { leaves: 1, near: 1 }], ['ute vinter', { leaves: 0, near: 1 }], ['inne', { leaves: 0, near: 1, indoors: true }]]) await render(`${place} ${speed} m/s`, (A) => A.sfx.windBed().set(W.windSoundParams({ speed, gust: 0.8, ...o }), 0.001));
        for (const speed of [4, 9, 18]) await render(`öppet fönster ${speed} m/s`, (A) => { A.setWindPower(P.windPower(speed)); A.sfx.wind(null); });
        return out;
      });
      for (const [name, [level, tone]] of Object.entries(sounds)) (table[name] ??= [])[g] = `${level.toFixed(1)} dBA, tone ${tone.toFixed(1)} dB`;
    }
    for (const [name, row] of Object.entries(table)) console.log(name.padEnd(24), row.join('  |  '));
  } finally { await browser.close(); }
})().catch((e) => { console.error('FAIL', e.message); process.exit(1); });
