# #3226: the handlebar and front wheel steer with the bicycle in Unreal

Unreal 5.8.4, OLW-B-W11, `-WithRhi -FixedFps 20`, 14:00 in June. `build_yard_bicycle.py` cut all 27 bound bikes again:
each has its steered pieces (the fork legs, stem, handlebar with grips, front fender and lamp) on a steering pivot at
`BIKE_RIDE.steerPivotX`, with the front wheel's pivot under it. `build_scooters.py` rebuilt the scooters on the shared ride.

## Pictures (web left, Unreal right)

| Picture | What it shows |
|---|---|
| `pair-steer-riding.jpg` | The rider's view with the bar at `steerMax` (25.8°) to the right. Unreal's hands hold the turned grips; the web's stay on the unturned bar. |
| `pair-steer-above.jpg` | The same bike from above behind: the fork, front wheel, fender and bar turned, the frame straight. |

The web halves come from `web-shots.cjs` (Unreal's bike place, heading and cameras from `result.json`). The yard racks'
instanced bikes on the web, the Hus L one among them, take no steering (`streetlife.js` place()), so a courtyard bike
(red) stands in at the Unreal bike's place. Bike colour and avatar look differ by that choice and the test's look.

## Checks

- `test_bicycle_motion` (PIE): [result.json](result.json), `LUNDEN_BICYCLE_MOTION_PIE_OK`.
  - With the ride's tick held and the steering pivot at 25.78°: two steered meshes and the front wheel on the pivot; the
    front wheel's yaw 25.78° from the frame; the right hand 0.0 cm moved in the steered frame and 12.7 cm in the bike's.
  - On the test strip, D 1 s turning on the spot: the steer rose to +25.78° (never past `steerMax`), the pivot and the
    front wheel showing it exactly; A 1 s: −25.78°; 0.8 s after release: −0.12°.
  - The earlier checks (wheels by the distance, crank, level pedals, the kicker jump, the refused dismounts) passed as before.
- `node tools/unreal-engine/bicycle-contract.mjs --check`, `node --test tools/unreal-engine/tests/bicycles-export.test.mjs` (4 pass).

## Differences from the web

- Unreal's hands follow the turned grips; the web's stay where the unturned grips are (#2952: more plausible).
- The frame's tubes stay fixed; the web's per-vertex rule bends their front ends with the bar.
- Every bound bike steers in Unreal; on the web only the courtyard and bike-room bikes do.
- The ridden bike does not lean or rise from the saddle, as on the web (only another player's bike does; `cameraRoll` 0).
