# #3138: sharp mirrors on the web

Cause: three's `Reflector` projects its render target over the whole screen (its virtual camera has the main camera's
projection), so the shared 512² (Hög) / 256² (Låg, Medel) target was spread over the full canvas and the mirror itself
only got the part of it that it covers: the hall NISSEDAL at 1 m on a 1920×1080 canvas got ~150 texels across.
Fix (`src/reflections.js`): the pass renders only the mirror's rectangle as the virtual camera sees it (cropped
projection, so the pass also culls everything outside it) at the canvas's own pixel density, into a corner of the
shared target whose side is the level's cap (`QUALITY.mirror` [0, 384, 512, 1024, 1536]); the reflector's texture
lookup is scaled and clamped to that corner. A mirror counts as in view when any part of its glass is on screen
(was: its centre within ~70° of the view direction) within `MIRROR_VIEW.maxDist` 6 m (was 4 m).

Checks (`tools/mirrorsharp3138.cjs`, headless SwiftShader, 1280×720 CSS px at DPR 1.5, camera 1 m in front of the glass,
0.25 m to the side, after first looking at another mirror; before = origin/main 9676f7aa0 served unchanged):

| view | level | target before → after | mirror pixels rendered | pass draw calls | pass time* |
|---|---|---|---|---|---|
| hall NISSEDAL | 3 Hög | 512² over 1920×1080 → 560×886 of 1024² | 886 rows (was ~420 of 512 spread over the screen) | 427 → 296 | 54.7 → 24.1 ms |
| hall NISSEDAL | 1 Låg | 256² → 243×384 of 384² | | 423 → 296 | 93.7 → 23.9 ms |
| living-room LINDBYN | 3 Hög | 512² → 838×783 of 1024² | | 638 → 513 | 75.1 → 66.5 ms |
| hall NISSEDAL, `&lowmem` (8-bit phone path) | 2 / 1 | 324×512 / 243×384 | | 239 | 16.4 / 17.6 ms |

\* the mirror pass alone between two `gl.finish()` calls, median of 5 draws, SwiftShader (CPU rasteriser) under a shared
load: relative only, not a GPU's frame time. The crop never adds draw calls (it culls the room outside the mirror), and
the fill is the mirror's own on-screen pixels, capped per level.

In every run the looked-at mirror was the active one on the very first frame after switching from another mirror.
GPU memory of the shared target (crashlog.js's 56 B/texel estimate): levels 1–4 8 / 15 / 59 / 132 MB (before 3.7 / 3.7 / 15 / 15);
the lowest level still has no mirror image (#1207).

Existing tests: `tools/mirrortest.html` ALL PASS (30 checks: every mirror active in front of it, nothing in front of the glass,
SKOGSGRÄNSEN / LINDBYN hand-over, the avatar drawn once inside the pass). Run through a small Playwright driver whose iframe
gets `?shot&cloud=`: the page's own bare `../index.html` stays on the welcome screen and never sets `__app` (also via
`tools/runtests.cjs`; independent of this change). `tools/loosemirrorstest.html` ALL PASS (35 checks).

Images: `before/hall-nissedal-1m-q3.png` → `hall-nissedal-1m-q3.png`, `before/hall-nissedal-1m-q1.png` →
`hall-nissedal-1m-q1.png`, `before/living-lindbyn-1m-q3.png` → `living-lindbyn-1m-q3.png`, and
`hall-nissedal-1m-q2-lowmem.png` (the phone path's 8-bit target). Not tested: a real GPU, a phone or the Surface Pro.
