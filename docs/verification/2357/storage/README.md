# #2357: the storage cages' bicycles in Unreal (slice, partly verified)

Unreal 5.8.4, `-WithRhi -FixedFps 20`, 14:00 in June. Export from `5f801a12` with this change (full local export,
`check-export.mjs --dir` current: 104 files, 13990 nodes); `kvarteret` re-imported and the builder chain rebuilt
(`build_yard_bicycle.py`: `bikes=27 areas={"courtyard": 2, "garage": 10, "storage": 11, "yard": 4}`).

| Picture | What it shows |
|---|---|
| `cage-bike-door-open.png` | Cage 7 (ours) with its door opened, seen from the doorway: the full bike and the half-drawn one behind the cage's mesh front. |
| `cage-bike-riding.png` | `storage-cage-7` taken out through the door and ridden 3.7 m along the storage aisle. |

## Checks (`tests/test_storage_bicycle.py`, [result.json](result.json))

- Passed: with the cage door shut `Mount` refuses (`mountWithDoorShut` false); the door opened; the stock pick from the
  doorway hits the bike's pick; E takes it out to its measured exit (0.3 cm off) and W rides it 372.9 cm along the aisle.
- Not passed: the test's E at the end of the ride kept the rider on the bike. The aisle between the cages is about
  1.5 m wide, so no side within `BICYCLE.stand` (0.9 / 1.2 / 1.5 m) is free: the same "no safe place" rule as the web,
  but the test rode in the aisle instead of out to the wider garage floor. The return into the cage
  (`RestoreHome`), its pick and parts, the remount and our cage's half-drawn bike are therefore not yet verified in PIE.
- `node --test tools/unreal-engine/tests/bicycles-export.test.mjs`: 4 passed (incl. the storage exit and door id).
- `node --test tools/unreal-engine/tests/graph-literals.test.mjs`: 2 passed.
- The cage's mesh front blocks the view trace from the aisle, so the bike is picked from the open doorway.
