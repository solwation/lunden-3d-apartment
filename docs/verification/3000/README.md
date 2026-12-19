# #3000: billiards, numerals, the cue in the hand, sounds and the power meter (Unreal)

The tests ran on OLW-B-W11 with UE 5.8.4, in PIE with RHI on `L_Lunden`, revision `0fcb1240` plus this change.

The web pictures come from `web-capture.cjs` (Windows Chrome with SwiftShader, `main` web code, a local server). They use
the same table-local views as `tools/unreal-engine/tests/test_billiards.py`.

## Checks

- `node --test tools/unreal-engine/tests/billiard-contract.test.mjs` passed 3/3. `billiard-contract.mjs --check` is
  current.
- `build_billiards.py` gave `LUNDEN_BILLIARDS_OK balls=16 picks=4 respot=301 fixtures=5`, with no Blueprint errors.
- `test_billiards.py` run 3 passed every #3000 check:
  - The physics fixtures `cushion`, `pair` and `pocket` make the web's onSound calls. Kind and speed match within 1e-4.
  - All 16 balls wear `M_LundenBilliardBall`.
  - A ball moved half its radius along the table turns its top 0.479 towards the motion. The web gives sin 0.5.
  - Without a cue the table is blocked with "Hämta en kö i stället först", and the held cue is hidden.
  - With a cue the table is free, and the held cue rides on the camera manager.
  - While aiming, the table's cue shows and the held one hides.
  - The meter shows the charge within 3 percentage points while charging, and goes when the stroke is struck.
  - The break sounds the cue and the balls, and rolls the balls.
  - A pause cancels the charge and hides the meter.
  - The round over the contract still gives the web's messages.
  - E on the finished table shows "Spelet är slut – ställ upp en ny omgång på tavlan" on the badge.
- The run then stopped at the old walk to the board for "Ny omgång" (#3213). That walk overshoots at about 8 fps while
  another editor renders. Runs 1 and 2 stopped earlier: run 1 on the roll's sign, which is now fixed; run 2 on the same walk.

## Pictures

| What | Web | Unreal |
|---|---|---|
| The rack (numerals, stripes) | ![](web-balls.jpg) | ![](unreal-balls.jpg) |
| The rack, close | ![](web-rack-crop.jpg) | ![](unreal-rack-crop.jpg) |
| The cue in the hand | ![](web-held-cue.jpg) | ![](unreal-held-cue.jpg) |
| Charging: the power meter | ![](web-charging.jpg) | ![](unreal-charging.jpg) |
| The refusal's badge | | ![](unreal-refused-badge.jpg) |

## Differences in the pictures

- **The numeral discs' direction.** In the first Unreal rack pictures the discs face the side of the table instead of its
  ends. That was the balls' rest rotation: Unreal kept them in world axes, not in the table's frame. `NewRack` now turns
  them to the table's frame (local X along its length); #3213's green run shows them facing the ends
  ([../3213/](../3213/)).
- **Light and colours.** The Unreal clubhouse is lighter, with a brighter felt and orange rails. #3095 collects this
  (from #2989).
- **The arm.** The web's arm holds the cue; the first Unreal pictures showed the cue without an arm, as a cylinder. The
  second delivery adds the arm at the web's pose and the web's tapered cue with its light tip (`unreal-held-cue-arm.jpg`,
  `unreal-held-cue-arm-crop.jpg`; while charging the hand stays closed below the view, as the web's,
  `unreal-charging-arm.jpg`). The skin and sleeve are the visitor's own look in both versions.
- **The meter.** It is one amber fill instead of the web's gradient, and plain words instead of key caps (documented
  deviations).
- The editor's on-screen messages (video memory, competing directional lights, #2754 in #3095) come from the test
  environment.
