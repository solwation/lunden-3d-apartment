# #2357: the storage cages' bicycles in Unreal (slice)

Unreal 5.8.4, `-WithRhi -FixedFps 20`, 14:00 in June. Export from `5f801a12` with this change (full local export,
`check-export.mjs --dir` current: 104 files, 13990 nodes); `kvarteret` re-imported and the builder chain rebuilt
(`build_yard_bicycle.py`: `bikes=27 areas={"courtyard": 2, "garage": 10, "storage": 11, "yard": 4}`).
The dismount/return pass reran `tests/test_storage_bicycle.py` on that build (no builder change).

| Picture | What it shows |
|---|---|
| `cage-bike-door-open.png` | Cage 7 (ours) with its door opened, seen from the doorway: the full bike in the cage. |
| `cage-bike-riding.png` | `storage-cage-7` taken out through the door and ridden 2.5 m east along the storage aisle; the room's open floor by its door on the right. |
| `cage-bike-back-in-cage.png` | The same view after the rider stepped off on the open floor: the bike is back in its cage as it stood. |
| `our-cage-bike-back-in-cage.png` | Our cage's half-drawn bike (`storage-cage-7-partial`) back in the cage after its own ride and dismount. |

## Checks (`tests/test_storage_bicycle.py`, [result.json](result.json)): passed, `LUNDEN_STORAGE_BICYCLE_PIE_OK`

For both bikes in cage 7 (the full one and our half-drawn one):

- With the cage door shut `Mount` refuses (`mountWithDoorShut` false); the door opens; the stock pick from the doorway
  hits that bike's pick; E takes it out to its measured exit (0.3 cm off), only that bike's parts hidden.
- The storage aisle is about 1.6 m wide, so no side within `BICYCLE.stand` is free there (the web's "no safe place").
  The test rides east along the aisle and turns south into the room's open floor in front of its door (the bay without
  a second south cage, `GARAGE.storage.skipSouth`, x -2.6 … 0 m, z 4.8 … 7.5 m) and E puts the rider down there.
- The bike is back in its cage (`RestoreHome`, the web's `restoreOnDismount`): home 0 cm, heading 0°, pick at home,
  parked parts shown and ride copy hidden, `LeftSource` false, and the rider walks again.
- The full bike is taken out a second time through the still open door, ridden to the open floor and returns again
  (`remounted`, `backAgain`).

Other checks:

- `tests/test_bicycles.py` (`-WithRhi -FixedFps 20`): passed (`LUNDEN_BICYCLES_PIE_OK`), the other bikes unchanged.
- `node --test tools/unreal-engine/tests/bicycles-export.test.mjs`: 4 passed (incl. the storage exit and door id).
- `node --test tools/unreal-engine/tests/graph-literals.test.mjs`: 2 passed (first pass; the builder is unchanged since).
