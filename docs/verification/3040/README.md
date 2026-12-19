# #3040: the e-scooter's take-off, jump slow motion, chase camera, speedometer and eye in Unreal

Unreal 5.8.4, OLW-B-W11, `-WithRhi`, fixed 20 fps game time, 14:00 in June. `build_scooters.py` rebuilt
`BP_LundenScooter` with `scooter_ride.py` and `WBP_LundenSpeedo`; `build_yard_bicycle.py` rebuilt the bicycles on the
shared ride. The web pictures come from the web's own scooter at the Unreal pose (`player.mountBicycle`, `bikePose`,
`speedo.show`, `chaseCamera`); the Unreal pictures are the editor viewport with its HUD (`shot showui`), cropped.

## Pictures

| Picture | What it shows |
|---|---|
| `pair-scooter-speedo.jpg` | Riding scooter-0 along its pavement, web (left) and Unreal (right): the eye 1.72 m over the ground and the speedometer at the bottom centre with "MAX 20" (11 km/h on the web; Unreal had coasted to 10 km/h by its picture). |
| `pair-scooter-chase.jpg` | The chase camera's pose at the same scooter (slow motion fully in): 4.2 m behind, 1.5 m up, looking at 0.9 m over the scooter. |
| `unreal-scooter-chase.jpg` | The chase camera during a real flight off the test strip's kicker, in the slow motion. |
| `unreal-scooter-jump-side.jpg` | The same flight from the side: the scooter past the kicker over the lower deck. |

## Checks

- `test_scooter_motion` (PIE, new): [result.json](result.json).
  - Pavement: eye 172.0 cm over the ground (`SCOOTER.eye` 1.72 m; walking eye back after the dismount); the
    speedometer visible with the ride's whole km/h and "MAX 20", collapsed after the dismount.
  - Test strip (an upper deck ending in a 3 m kicker rising 45 cm over a lower deck 4 m down): take-off at the
    kicker's top at 550 cm/s (launchSpeed 350), 450 cm clear at most, 62 frames in the air; the slow motion latched on
    the first flight frame (clear 447.5 cm, jump.slowmo 100 cm) and SlowK eased in at 1 − exp(−6 · dt); with SlowK
    over 0.97 the ride's step was 0.326 → 0.303 of the 0.05 s frame (jump.scale 0.3); the chase camera was the view
    target and stood 0.9 cm from the web's chaseCamera point; after the landing on the lower deck the slow motion
    eased out to 0 and the first-person view came back; E put the rider down beside the scooter.
- `test_scooters` (#2703) and `test_bicycle_motion` (#3033) passed after the change.

## Differences

- The speedometer is drawn smaller in Unreal at this 1014 × 790 viewport: UMG scales the whole HUD by the viewport's
  short side (the DPI curve), so it follows the other Unreal HUD widgets rather than the web's fixed pixels.
- Not ported (documented in `docs/development/unreal.md`): tuning with the screwdriver ("Trimmad · max 90"), the
  scooter statistics and the record-jump badge.
