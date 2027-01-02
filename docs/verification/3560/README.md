# #3560: a quieter wind

`tools/windlevel3560browser.cjs` renders the game's own `src/audio.js` in an offline audio graph (headless Chromium), 4 s per row at a
strong gust (0.8). Level: A-weighted, relative to full scale. Tone: how far the strongest third octave between 500 Hz and 5 kHz stands
above its neighbours. Before = f7ed76fdf. Nobody has listened to it here; the levels are the evidence.

| Wind | Before, dBA | After, dBA | Tone before → after, dB |
|---|---|---|---|
| Outdoors, summer, 4 m/s | -39.8 | -46.0 | 1.3 → 1.2 |
| Outdoors, summer, 9 m/s | -31.4 | -42.4 | 2.7 → 1.7 |
| Outdoors, summer, 18 m/s | -29.8 | -41.6 | 2.9 → 1.5 |
| Outdoors, winter, 4 m/s | -47.2 | -59.6 | 2.0 → 1.3 |
| Outdoors, winter, 9 m/s | -31.9 | -48.8 | 2.6 → 2.1 |
| Outdoors, winter, 18 m/s | -30.0 | -47.1 | 2.8 → 1.7 |
| Indoors, 4 m/s | -64.9 | -74.7 | 1.9 → 1.2 |
| Indoors, 9 m/s | -54.3 | -66.7 | 5.4 → 2.0 |
| Indoors, 18 m/s | -53.1 | -65.6 | 4.4 → 1.9 |
| Open window, 4 m/s | -41.9 | -54.2 | 0.8 → 1.4 |
| Open window, 9 m/s | -36.8 | -49.4 | 0.8 → 1.1 |
| Open window, 18 m/s | -35.8 | -48.4 | 0.8 → 1.0 |
