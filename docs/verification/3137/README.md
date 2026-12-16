# #3137 — sharp mirrors in Unreal

Cause: `BP_LundenMirror` sized its one capture target once, at BeginPlay, from half the viewport
(`GetViewportSize`). A packaged game's viewport can still be 0 x 0 at that point, so the target came out at the
64 px floor and every glass showed a smear (the user's 92 FPS screenshot, `before/`). `FitTarget` now resizes the
target to the viewport before every capture: the full viewport at Medel and up, half at Lägsta/Låg.

Pictures: PIE off screen (`-RenderOffScreen`), 1014 x 550 viewport, Medel, 14:00 clear, eye 1 m in front of the
glass, the player's figure shown (`tools/unreal-engine/tests/capture_mirror_sharpness.py`).

| file | what |
|---|---|
| `lindbyn-before-64px.png` | round LINDBYN before, target 64 x 64 px: the packaged game's state, as in the user's screenshot |
| `lindbyn-after.png` | the same view after: target 1014 x 550 |
| `hall-before-half.png` | hall NISSEDAL before in the editor, where the viewport was already sized: half the viewport, 507 x 275 |
| `hall-after.png` | the same view after: the full viewport |
| `lindbyn-after-refit-from-64px.png` | after: the target shrunk to 64 px by the test, refitted before the next capture |
| `probe-before.json`, `probe-after.json` | target sizes, picked glass, frame rates of the probe runs |

GPU time (`ProfileGPU`, one frame each, the capture's own `HallMirror` render; the GPU shared with two other editor
runs, so only rough): hall before (half) 20.4 ms of an 86 ms frame, after (full) 5.2–9.0 ms of 24–36 ms; LINDBYN after
8.3–15.6 ms of 19–28 ms. The editor's off-screen frame rate (4–10 FPS, throttled) is not a game frame rate and says
nothing about the 92 FPS game. Expect the capture to cost a large part of a frame while a mirror is in view, as before;
at full size roughly up to four times the half-size pixels.

Checks: `build_avatar_looks.py --mirror-only` then `--check` (LUNDEN_AVATAR_LOOKS_OK); `tests/test_mirrors.py -WithRhi`
off screen, `LUNDEN_MIRRORS_OK 8 glasses` (`test-mirrors-result.json`: every glass picked in turn, glass/room 0.94–1.10,
the hall target shrunk to 64 px and refitted; the editor runs at Lägsta there, so its targets are half size, 507 x 275).
