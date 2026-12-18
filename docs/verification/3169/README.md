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

## Desktop and downstream checks

The desktop living-room probe (tools/selfmirrorwarmtest.cjs) completed warm-up
with 1,519 geometries and 94 textures registered. The hidden self avatar rendered
once in the screen draw and once in the mirror draw. Software rendering on this
Surface is too slow for a native device frame-rate comparison.

The export from efe8eb301 passed check-export.mjs for 75 files, 12,440 unique
nodes and 492 sources. Compared with 9f829b85, 73 zone files matched exactly.
The l1007 zone still has 3,093 nodes and 1,011,254 triangles. All 8,670 buffer
views matched except the three rug base colour images (50, 56, 62). Their
texture keys changed accordingly. No Unreal code change is needed for the
browser-only startup logic. The public walkthrough has neither the apartment's
rug painters nor this whole-scene warm-up.

## Starting from the splash

The iPhone profile in Chromium reached the menu at the default quality level 2
after 19 draw slices. The renderer reported 628 geometries and 67 textures at
that point. The run from the splash used the actual online button, a clean
profile and a local world with cloud sync disabled. Once the first complete view
had been drawn, the probe paused the animation loop, tapped the name, install
and start controls using their screen coordinates, then stepped game frames.
The touch controls were enabled and no WebGL loss event fired.

This was a functional test. Software rendering here took several minutes and
automatic locator stability waits timed out in the continuous-render phone and
desktop probes. This does not measure native GPU speed or confirm recovery on
Safari, and cannot rule out other causes of browser exits.

[Phone after entry](phone.png) shows the touch controls at frame 60. The
844 by 390 input run used DPR 1. The separate [desktop input check](desktop.png)
used the lighter local test mode (`?splash&test=lazy&life&cloud=`). It clicked
through the splash and name dialog, selected mouse control, checked that the
overlay closed and verified pointer lock. Neither input run raised a page
error. The FPS counters in these captures reflect controlled frame stepping.
