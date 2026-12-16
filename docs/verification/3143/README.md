# #3143 — full sync rebuilds the door classes; `build_interaction.py --check` fails

Not visual: no images. Windows checkout `C:\LundenBuilds\opus55-2876`, all editor runs `-nullrhi` (`run-python.ps1`,
`sync-import.ps1`, `run-tests.ps1`).

## Causes

1. **Stale committed classes.** `BP_LundenSwingDoor` and `BP_LundenInteractionListener` carry `Lunden.SpecHash`, the
   sha256 of `build_interaction.py` + `garage_control.py` + `tap_audio.py` (CRLF normalised). The committed packages held
   `bbd826e3…`, the hash at `148e5e73` (#2848). `ef253314` (#2872, oven/microwave door sounds) changed
   `build_interaction.py` (hash `d994380b…`) without committing the rebuilt classes, so every sync rebuilt and saved
   both. The hash is plain ASCII in the package: `strings -n 64 <uasset> | grep -E '^[0-9a-f]{64}$'`.
2. **`--check` could never pass since #2849.** `df481248` added `"Blocked"` to the door's checked graphs, and the
   listener-call count ran per graph, so `Blocked` always reported "0 calls of OnInteractableChanged". Fixed: the count
   runs on the event graph only; `Blocked` is still checked for compile errors.
3. **Fresh-checkout "exit 1" is the #2867 case, not a failure.** In the #3137 checkout's logs, `build_river_fishing`
   (generated, unversioned `BP_LundenRiverFishing`) and the door rebuild made `BPC_LundenHand` (`EatCatch`, `UseCatch`)
   and `WBP_LundenHud` (`Blocked`) log compile errors meanwhile; the editor exited 1, and `run-python.ps1` then ran
   `check_blueprints.py` on those callers in a fresh editor, which passed (`LUNDEN_BLUEPRINTS_CHECKED 1`), so both
   steps ended with exit 0. With the classes committed current, the door's part of this no longer happens.

## Checks

| Check | Result |
|---|---|
| `--check` on the sync-rebuilt classes at `ad850c80` (before the fix) | failed: `BP_LundenSwingDoor: 0 calls of OnInteractableChanged` |
| sync 1: `sync-import.ps1 -ExportFrom` (new export at `b8f30bfe`; #2873's grill changed export sources) | `LUNDEN_SYNC_IMPORT_OK`, 55 min 36 s; rebuilt both classes (spec `87bfa023…`), `build_interaction` exit 0 via the #2867 HUD recheck |
| `build_interaction.py --check` | exit 0, `LUNDEN_INTERACTION_CHECK_OK spec 87bfa0232a8f` |
| committed both classes (`a86b48d4`), then sync 2 (incremental, same export) | `LUNDEN_INTERACTION listener unchanged` / `class unchanged, nothing saved`, no caller compile errors; `git status` clean afterwards (see below) |
| door PIE test | not run to completion: the worker went past its time box and was stopped; the conductor ended the hanging `test_oven` run |
| conductor, after the stop: `build_interaction.py --check` in the same checkout | exit 0, `LUNDEN_INTERACTION_CHECK_OK spec 87bfa0232a8f`; `git status` clean |
| main since the base (`39c4dd005`) | no change to the spec inputs (`build_interaction.py`, `garage_control.py`, `tap_audio.py`) or the committed classes, so they stay current |
