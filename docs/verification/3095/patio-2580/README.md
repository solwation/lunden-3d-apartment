# Patio string lights in frozen reference views (#3095, #2580)

The [original web measurements](../../2459/captures.json) put the patio directly after
six shots with all lamps on. At 14:00 on June 21 the patio recorded daylight 1 and
`forced: false`, but both fence lights were still in the pool with share 1.
The [Windows viewport receipt](../../2459/saved-view-receipt.json) recorded zero lamps on.
The two pictures therefore compared different illumination.

At daylight 1 the web switch turns off above 0.4. A zero-time step leaves the one-second
fade at 1. The next 1/60 s frame still leaves both lights above the pool cutoff of 0.01.
The capture tools now settle the strings independently for each shot. The game keeps its fade.

Run from the root with a local server on port 8395 and the browser setup in
[local development](../../../development/local-development.md).

```sh
node --test tools/unreal-engine/tests/capture-patio.test.mjs
LUNDEN_CAPTURE_SHOTS=docs/verification/3095/patio-2580/shots.json \
  bash tools/browsertest.sh node tools/unreal-engine/tests/capture-web-lighting.cjs \
  http://127.0.0.1:8395 /tmp/patio-2580
```

All three shots use the original patio camera. Compare the first daylight view with
the return after forcing all lamps on. The expected `patioGlow` sequence is 0, 1, 0.

Chromium with SwiftShader, Three.js 0.170.0, 800 × 450 on 2027-01-01. The
[recorded glow and active light slots](measurements.json) were 0/0, 1/3 and 0/0.
The mean absolute sRGB difference on the fence (x 140–367, y 180–249) was
40.83/27.80/12.41 levels with the lights on, then 0.007/0.007/0.007 on returning.
Cloud and foliage phase can advance between rendered frames. The original Windows
daylight shot remains the reference. No new editor build or runtime change was needed.
