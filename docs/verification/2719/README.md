# #2719: what a landing looks and sounds like in Unreal

Design: [Unreal docs, Landing feedback (#2719)](../../development/unreal.md#landing-feedback-2719).
Unreal Editor 5.8.4 (`5.8.4-58902052+++UE5+Release-5.8`), Windows (OLW-B-W11), Play In Editor on `L_Lunden`, source
base `0c646725` plus this change; the web answers are from the same tree (`landing-params.json`, `export-landing.mjs`).

Before this change Unreal had #2284's fall damage and #2300's death blackout only: no eye dip, no thud, no "Aj!", no
jolt and no red flash of a survived hurt (the old *Not ported* line in the Death section).

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/export-landing.mjs --check` | `landing-params.json is current` (16 web cases from `src/fall.js` itself) |
| `build_landing.py`, then `--check`; `build_player.py`, then `--check` | `BPC_LundenLanding` saved with 8 sounds; player rebuilt with the new `Landing` row (17 rows); both checks pass |
| `landing-audio-browser.cjs` + `landing-audio-compare.py` (the web's own `sfx.landing(k)` and `sfx.ouch()` rendered offline in Chromium) | all 8 waves within 0.7 dB peak and 0.3 dB RMS, envelope correlation ≥ 0.9995, spectral centroid within 3 Hz. [landing-audio.json](landing-audio.json) |
| `test_landing` (PIE, `-RenderOffScreen`, silent live mixer) | passed: 7 landings. [result.json](result.json) (every frame), [mixer.json](mixer.json) |

## The landings against the web (same drop, web answer from `Fall.land` / `resolve` / `update`)

| Landing | Unreal drop (cm) | Kind | Eye dip (web) | Lowest eye in the real camera | Sounds (web) | Lives | Cover |
|---|---|---|---|---|---|---|---|
| Space jump on the street | 0 | none | 0 (0) | 0 | none (none) | 10 → 10 | 0 |
| 0.5 m | 50.0 | dip | 5.0 (5) | 3.43 | none (none) | 10 → 10 | 0 |
| 0.9 m | 90.0 | dip | 9.0 (9) | 6.15 | none (none) | 10 → 10 | 0 |
| 1.5 m | 150.0 | soft | 30 (30) | 20.71 | landing k 0.1 (k 0.125) | 10 → 10 | 0 |
| 2.5 m | 250.0 | soft | 30 (30) | 20.66 | landing k 0.4 (k 0.375) | 10 → 10 | 0 |
| 4.5 m | 450.0 | hurt | jolt 90 (90) | 90.00 | landing 1 + ouch (same) | 10 → 5 | 0.527 (web 0.55) |
| 6.5 m | 650.0 | hurt, fatal | jolt 90 (90) | 90.00 | landing 1 + ouch (same) | 5 → 10, 1 death | 0 (blackout) |

The lowest *drawn* eye is the dip times one frame's ease, as on the web: there `land` lowers the eye and `settleEye`
eases it in the same update before the frame is drawn (the test allows `1 − min(1, 14 × dt)`). The jolt sets the
eye directly, so it is exact. 1.5 s after each landing the eye was back at 162.0 cm. The camera manager's own camera
followed the eye in every frame. The cover value is the alpha given to `SetManualCameraFade` (sampled per frame;
the web's peak is 0.55 at 0.3 s). #2284's `LastFallDrop` reads 1.1–1.5 cm more than the walking-height drop (it
measures at first contact); the damage thresholds are unaffected. After all landings W walked at 160.0 cm/s,
Space jumped 69.8 cm and lives were 10/10.

The mixer, with `au.LinearGainScalarForFinalOutut=0` so nothing reached the speakers: the 2.5 m landing peaked at
0.313 on the main submix (the web's `sfx.landing(0.4)` × master 0.8 = 0.316). The 4.5 m hurt peaked at 0.831
(`sfx.landing(1)` × 0.8 = 0.830), with the ouch 120 ms later. Left and right differ by at most 0.0015 (2D, like the
web's `out(null)`).

![The eye after each landing and the red cover, Unreal against the web](eye-and-cover.png)

Left: the eye relative to standing in the camera, per frame, after each landing (dots Unreal, dashed the web at
60 fps). Right: the survived hurt's red cover, the alpha given to the camera fade against `src/fall.js` `paint`.

![Standing at START and the lowest eye after the 2.5 m landing](standing-vs-soft-dip.jpg)

Game-viewport shots (HighResShot) at START: standing, and right after the 2.5 m landing with the eye about 20 cm lower.
*Not in a picture:* the red cover. Unreal draws the camera fade as an overlay of the game viewport, and neither `shot`
nor HighResShot of the off-screen PIE viewport captures it. That shot shows the plain view, so the red flash is shown
by the per-frame fade values above instead.

## Not covered

- The online path (a hurt confirmed by the room) was not run in PIE. It uses the same Lives/Deaths change that
  #2293 verified for shared-room falls; the component waits up to `FALL.ackMs` (10 s) for it.
- The jetpack's soft landing, the Spider-Man suit and swimming are not ported to Unreal.
- The packaged Windows game was not built for this change; the evidence is PIE in the 5.8.4 editor.

Other visible differences in the pictures (not landing feedback): the street at START is snow-covered and almost white
from the real December weather (#2609's snow cover); its brightness against the web was not compared here.
