# Web startup on phones and desktops (#3169)

A Chromium trace of a cold launch identified the two procedural pile painters
as expensive callers before the first WebGL frame. On the original version,
phone crash reports also recorded loss of the WebGL context at the last
screen-wide draw slice. These observations do not establish the cause of an
individual crash.

## Isolated colour map comparison

Chromium with SwiftShader on the same Surface, same input and seeds. The
test loaded the unmodified painters from bf641bdb5 and the new versions into
one page, called each painter with its actual item from FURNITURE, drew the
result to the profile's upload dimensions and read the pixels back. Numbers
include the readback and all three rugs. One local run under load. These
are component costs, not game load times or physical device measurements.

| Profile | Before | After | Source pixels before | Source pixels after | Largest mean absolute RGBA difference (0–255) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Light | 59.107 s | 2.452 s | 4,236,841 | 709,120 | 2.65 or less |
| Full | 39.357 s | 2.103 s | 4,236,841 | 4,236,841 | 1.23 or less |

[Light colour maps](rugs-light.png). Direct rasterization at final size and
CPU canvas blending can change individual tufts slightly. The geometry,
pattern coordinates, stripe positions and roughness recipes are unchanged.

## View preparation

The Three r170 layer test in tools/warmviewtest.mjs checks visible,
off-screen and hidden objects, explicit avatar preloading and render failure
cleanup. The controlled Chromium phone run of tools/firstframetest.cjs used
software WebGL, a landscape 844 by 390 viewport at DPR 3 and the high quality
shot profile. The phone kept its loading cover until a complete view. The
screen draw took 13 slices. The first complete frame and five turns created
zero programs, the largest preparation burst was 8 programs (limit 12) and
all 341 programs linked. The phone mirror shares the screen program path.
