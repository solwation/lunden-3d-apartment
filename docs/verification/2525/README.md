# #2525 Auto graphics level and frame target (Windows Unreal)

Grafiknivå in the Unreal settings now cycles Auto, Lägsta, Låg, Medel, Hög, Ultra, and Bildmål toggles 60/30 FPS.
Auto uses the engine's overall scalability levels (Lägsta–Hög) and is driven by `WBP_LundenHud.UpdateAutoQuality`,
a port of `src/quality.js` (details and deviations: [Unreal docs](../../development/unreal.md#menu-settings-and-compass-2286)).
Delivered in [49df6830](https://github.com/solwation/lunden-3d-apartment/commit/49df68302af6a125aef70f5cc5753f75474d8ef7).

## Checks

1. `build_ui.py` (two runs) and `build_ui.py --check`: spec `f814ca995a87cf69`, check passed.
2. `test_ui` (PIE, `-nullrhi`, `run-tests.ps1 -Filter Editor.Python.Lunden.test_ui`): passed 1, failed 0. It covers
   a new save starting in Auto at 60 FPS, the cycle Auto → Lägsta … Ultra → Auto, the regulator with synthetic
   frame times (`autoRegulator` below) and a restart that keeps the manual level Låg and the 30 FPS target.
   Result: [test-ui-auto.json](test-ui-auto.json).
3. Rendered PIE run ([measure_auto.py](measure_auto.py), GPU, `-RenderOffscreen`, 1440×810, frame cap off):
   a loaded and a light view per target with real frame times. Result: [measure.json](measure.json).

| Target | View | Start | Window means (ms) | Result | Median frame, second half |
| --- | --- | --- | --- | --- | --- |
| 60 FPS (budget 16.7 ms) | loaded, high over the block | Hög | 37.7, 38.0 | two over windows: down to Medel after 3 s, then 17.6–20.2 | Medel, 17.9 ms |
| 60 FPS | light, inside L1007 | Medel | 17.0–17.5 | five headroom windows: trial Hög at 7 s (one 458 ms switch frame), trial window 23.5 ms: back to Medel, 60 s backoff | Medel, 17.2 ms |
| 30 FPS (budget 33.3 ms) | loaded | Hög | 24.8–28.6 | under 1.3 × budget: stays | Hög, 25.6 ms |
| 30 FPS | light | Hög | 22.3–24.7 | stays (Hög is Auto's top) | Hög, 23.1 ms |

Saved after the run: `graphics.auto` 3 (the last Auto level), then the manual choice `graphics.mode` manual,
`graphics.quality` 1 (Låg), `graphics.fps` 30. The synthetic `test_ui` rows (level after each feed, 60 FPS unless
noted): start Medel, 30 ms frames → Låg, 25 ms at 30 FPS → trial Medel kept, 25 ms at 60 FPS → Låg, 10 ms after the
20 s block → Medel trial, 30 ms in the trial → back to Låg with a 58 s backoff left, 0.5 s stalls → no step, manual
Lägsta with 50 ms frames → no step. A restart kept Låg, 30 FPS and Auto off.

| | |
| --- | --- |
| ![Settings in Auto at 60 FPS](unreal-settings-auto-60.png) | ![Settings with manual Låg at 30 FPS](unreal-settings-manual-30.png) |
| Settings: "Grafiknivå: Auto (just nu Hög)", "Bildmål: 60 FPS" | Settings after choosing Låg and 30 FPS |
| ![Loaded view at 60 FPS](unreal-view-60-loaded.png) | ![Light view at 60 FPS](unreal-view-60-light.png) |
| Loaded view, 60 FPS target, Auto at Medel (58 FPS shown) | Light view, 60 FPS target, Medel (59 FPS) |
| ![Loaded view at 30 FPS](unreal-view-30-loaded.png) | ![Light view at 30 FPS](unreal-view-30-light.png) |
| Loaded view, 30 FPS target, Auto keeps Hög | Light view, 30 FPS target, Hög |

The two settings pictures come from the first rendered run, whose PIE world had no generated sub-levels (the dark
background); the later run's menu pictures caught the editor viewport instead of the game, so its numbers and view
pictures are used. The PIE sky was at night during the run.

## Limits

- Not tested on an installed release build: no installed build of this revision exists yet (releases are built by the
  release owner from a fixed `main` revision), so the real-frame run is a PIE session in the Windows editor on the
  Quadro P620 laptop (its frame times include the editor's own overhead). The packaged game runs the same Blueprint.
- The PIE world used the generated sub-levels of a same-day local import (they are not in Git).
