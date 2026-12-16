# #2908: the hand washing's sounds, towel swing and the kitchen towel in the Windows game

Follows #2653 ([its verification](../2653/README.md)). This slice adds:

- the kitchen towel on the oven door: `export-scene.js` hangs the web's own `HandWash.kitchenTowel` on the door before
  the export, so it is part of the door's node (`int_ugnen_l0_x494_z78`, id unchanged: the door's box leaves the towel
  out) and opens with the door; `measurements.json` `interaction.handWash.kitchenTowel` lists its four mesh nodes, which
  `BPC_LundenHandWash` dries the hands on like the bathroom towels;
- the wash and rub sounds (`sfx.handwash`, `sfx.towelRub`), baked by `handwash_audio.py`;
- the towel's swing while drying (`HandWash.addTowel`: sin(9 t) x `HANDWASH.swing`, fading over dry + 0.8 s).

The two arms with sleeves and the water drops on wet hands were already delivered by #2823 (`BPC_LundenHand.PoseHand`,
visible in `unreal-wash.png` / `unreal-dry.png`).

## Checks

- `check-export.mjs --dir` on the export of `9e7891db` (on #2900's `731cb4e49`): current (74 files, 12418 nodes); it
  includes `interaction.hallCare` (#2899), `interaction.mess` (#2900) and `interaction.handWash`.
- `build_handwash.py` and `--check`, `build_hand.py` and `--check` pass (Windows checkout at `9e7891db`, l1007
  re-imported); `build_hand.py` leaves #2900's `BPC_LundenHand` unchanged.
- `tests/test_handwash.py` (PIE on `L_Lunden`, normal E presses, `-WithRhi -WithSound`, off screen): 21/21,
  `result.json`:
  - at a shut basin tap E turns it on and washes nothing; at the running tap E washes and the tap keeps running
  - both hands rub in the view; the wash plays `SW_LundenHandWashWash` at the hands; it takes `HANDWASH.wash`
  - wet for `wetFor`, `handwash` counted, the rubbing hands hidden again, the wet look on
  - just washed, E turns the tap off; wet hands dry by themselves
  - E on a bathroom towel dries, plays `SW_LundenHandWashRub`, and the towel swings (> 0.5°) and settles back at rest
  - dry hands at a towel do nothing
  - the kitchen towel's meshes hang under the oven door's actor; after a second wash E on it dries the hands, swings it
    and counts `handdry`
  - the showers are not wash taps

## Pictures

The same eye in both versions: `web-shots.cjs` reads the Unreal camera from `result.json` (the web pictures were taken
from the previous, identical PIE run's poses).

| | Web | Unreal |
|---|---|---|
| Washing at the laundry room's basin tap, 0.9 s in | `web-wash.png` | `unreal-wash.png` |
| Drying on the bathroom towel, 0.6 s in | `web-dry.png` | `unreal-dry.png` |
| The kitchen towel on the oven door | `web-kitchen-towel.png` | `unreal-kitchen-towel.png` |

## Not tested / not ported

- The sounds are checked as playing components on the silent mixer; nobody has listened to them in the game.
- The swing of a towel while its door is opened at the same time uses the rest pose from when the drying started.
- The tap's choice menu and the Statistik row stay unported (#2653).
