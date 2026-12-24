# #3296: sync-import.ps1 in a warm clone with missing or stale generated assets

Clone `C:/LundenBuilds/opus55-2860`, base `fee8ad448`, Windows, UE 5.8.4, 2026-12-24.

## Before

| Case | Step | Error |
|---|---|---|
| `Generated/Car` never built | `build_new_year` (40 s, exit 1) | `RuntimeError: Could not create a node` (`new_year_flutes.py` reads `BP_LundenOlof`, which `build_car` creates later) |
| Boules court rebuilt (#2350 logs, 04:46 and `codex19-2898` 04:13 UTC) | `build_site` | `LoadAsset failed: … /Game/Lunden/Billiards/Audio/SW_LundenBilliardBall` (wrong folder, and the sounds are baked by the later `build_billiards`) |
| Spider suit older than the shared room (with the two fixes above) | `build_site` (3m07s, exit 1; sync 5m09s) | `BPC_LundenSharedRoom … Could not find a function named "Cheat" in 'BP_LundenSpiderSuit_C'` |
| Cold release clone (`orkester-20261204-release-win`, log 04:40 UTC) | `hand-classes` | only compile errors in the versioned hand, shared room, harpoon and spray, reading classes not built yet |

The `BP_LundenJetpack` / `BP_LundenRiverSwim` errors at `build_site` are the ordinary #2867 transient (the step deletes
and rebuilds the swim class); they failed the step only because of the billiard errors beside them, which also stopped
the recheck. The `CleanUp` / `BP_LundenWaste` line is the same transient while `build_waste` runs.

## Changes

1. `build_new_year` runs after `build_car`.
2. The boules court bakes and loads the billiard impact sounds itself (`billiard_audio.build`). Before this, the court's
   `Sounds` were empty.
3. The sync's build steps put off a caller's compile errors; `deferred-blueprints` compiles them after the last builder.

## After

`Generated/Car` (with Olof), `Generated/NewYear` and `Generated/Billiards/Audio` moved away, stale spider suit in place:
`sync-import.ps1` ran end to end, **exit 0 in 49m14s** (2955 s): `deferred-blueprints` compiled
`BP_LundenIndoorCat`, `BP_LundenSpiderSuit`, `BPC_LundenSharedRoom` and `BPC_LundenHand` (30 s), 43 of 43 final checks
passed, stamp written, release gate passed, `LUNDEN_SYNC_IMPORT_OK`. `check-import.mjs` is still current after restoring
the rewritten versioned assets. `tests/editor-test.ps1` passes.

Not tested: a full sync of a completely cold clone.

The run rewrote `BP_LundenMess`, `BP_LundenOven`, `BP_LundenWaste` and the eight saber sounds, none of them from
sources changed here; they were restored (the oven and saber part is #3287).
