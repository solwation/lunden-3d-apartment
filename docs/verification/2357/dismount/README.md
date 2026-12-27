# #2357: stepping off a bicycle where no side is free (Unreal, `bicycleSavePlace`)

Unreal 5.8.4, `-WithRhi -FixedFps 20`, 14:00 in June. Export: the `Unreal export` workflow artifact for `0d3a752af`
(`unreal-export-6c7d5caf1ae68e32`); incremental `sync-import.ps1` (47 of 47 checks passed, `LUNDEN_SYNC_IMPORT_OK`),
`build_yard_bicycle.py`: `bikes=27 areas={"courtyard": 2, "garage": 10, "storage": 11, "yard": 4}`; `build_scooters.py` rebuilt.

The web's `Player.dismountBicycle` puts the rider at `bikeStanding()` (`BICYCLE.stand` either side) and otherwise at
`bicycleSavePlace()`: back where they stood to get on (`riding.lastStanding`), when that spot is still clear and on its
ground. Unreal's `Dismount` only had the sides, so in a narrow corridor it said "Här finns ingen säker plats att kliva
av." where the web put the rider down. `TrySaved` (`yard_bicycle_ride.py`) now does the web's fallback with Mount's
`MountFrom`: the ground within 2.5 cm of the saved feet and no overlap for the standing capsule there. Bicycles and
e-scooters share the code.

| Picture | What it shows |
|---|---|
| `cage-corridor-riding.png` | Cage 7's bike (`storage-bicycle-0`) taken out and ridden 57 cm east along the 1.6 m storage aisle, cages on both sides. |
| `cage-corridor-dismounted.png` | After E there: the rider stands where they got on (the cage's doorway, 0.0 cm from `MountFrom`, 144 cm from where the bike stopped), looking down the aisle; the bike is back in its cage (handlebar at the bottom right). |

## Checks

- `tests/test_storage_bicycle.py`: passed, `LUNDEN_STORAGE_BICYCLE_PIE_OK` ([storage-result.json](storage-result.json)):
  the corridor dismount (`dismounted` true, `fromSavedCm` 0.0), the bike back in its cage (home 0 cm, 0°, pick 0 cm,
  parts back), taken out again, then the original route to the open floor and back twice; our half-drawn bike as before.
- `tests/test_bicycle_motion.py`: E in the air and E on the narrow test deck with the saved place taken away keep the
  rider on and show the line; E on the deck with it puts the rider down at the yard rack where they got on.
- `tests/test_bicycles.py` (the ramp refusal now with the saved place moved away), `tests/test_scooters.py`,
  `tests/test_peer_rides.py`: passed.
- `node tools/unreal-engine/bicycle-contract.mjs --check` (now also hashing `bicycleSavePlace`),
  `scooter-contract.mjs --check`, `node --test tests/graph-literals.test.mjs tests/bicycles-export.test.mjs
  tests/scooter-contract.test.mjs`.

Not run: the storage bikes of the A, B and C houses (same controller and code path as cage 7's; export checks only).
