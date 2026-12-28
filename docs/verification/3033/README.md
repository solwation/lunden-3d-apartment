# #3033: turning wheels and pedals, jumps over crests and the "no safe place" line for the bicycles in Unreal

Unreal 5.8.4, OLW-B-W11, `-WithRhi`, fixed 20 fps game time, 14:00 in June. `build_yard_bicycle.py` cut all 16 bound
bikes (4 yard, 2 courtyard, 10 bike-room) into their fixed frame and turning pieces: every bike has both wheels, the
crank and two pedals (the bike rooms' bikes have their left arm and pedal too). `build_scooters.py` rebuilt the
scooters on the shared ride.

## Pictures

| Picture | What it shows |
|---|---|
| `pair-side.jpg` | The Hus L yard bike ridden and seen from its right (the chain side): the web (left, `yard-0-2` after 1.6 s of W) and Unreal (right, after its aisle ride, coasting): the crank stands turned with the pedals level. |
| `pair-riding.jpg` | The rider's own view while riding, web and Unreal. |
| `unreal-strip-jump-side.jpg` | The jump on the test strip: the bike in the air past the kicker's top, the frame turned toward its path. |

## Checks

- `test_bicycle_motion` (PIE): [result.json](result.json).
  - Yard aisle, W 1.6 s: 473 cm travelled; the wheels turned −13.95 rad against −13.52 rad for the distance over the
    0.35 m wheel radius (3 %: the wheel follows the frame's end speed, the travel its mean speed, as `stepBikeRide`
    against `bikeStep`); the crank turned 5.2 rad; the pedals stayed level with the frame (0.0°); the wheel pivots
    carry `WheelAngle`.
  - Test strip with a 3 m kicker rising 45 cm: W from rest, take-off at the ramp's top at 593 cm/s (launchSpeed 550)
    with the ground's rise (64 cm/s a frame after the take-off; maxLift 300), 48.9 cm clear of the deck at most, the
    frame from +4.9° to −11.8° in the air, landed 2.5 m beyond the top. The kicker's leading edge gave a 4 mm hop,
    as the web's rule does at such a kink.
  - E in the air and E on the narrow strip (no ground either side): the rider stays on and the badge says
    "Här finns ingen säker plats att kliva av.".
- `test_scooters` (#2703) passed after the change. `test_bicycles` (#2702; the ramp ride shortened to 1.1 s, since the
  slope term speeds the bike up as on the web) and `test_yard_bicycle` (#2357; counting each copy's cut pieces) logged
  their OK lines with every check met; the automation still failed them on `BP_LundenWaste.HideSpentBags` runtime
  errors after the restart in each (#3227, not the bicycles).
- `node --test tools/unreal-engine/tests/bicycles-export.test.mjs` and `node tools/unreal-engine/bicycle-contract.mjs --check`.

## Differences from the web

- The crank turns the way the wheels do (pedalling forward); the web turns it backwards (#3223).
- The line is on the badge; the web says it in the rider's speech bubble.
- A drop beyond `maxDrop` without a take-off still stops the bike; the web rides off and falls.
- The steered fork and handlebar came with #3226 ([docs/verification/3226/](../3226/README.md)); the own bike's lean and standing climb are not on the web either.
- The yard's paving near the rack differs (#3225).
