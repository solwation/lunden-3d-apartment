# #3147 — build_mess.py on a second run

No images: a tooling fix with no visible change.

## Cause

`spot_material()` deleted `M_LundenMessCrumb`/`M_LundenMessDust` and created them again every time the generated
level was rebuilt, and did not check the result of `delete_asset`. The materials are committed, LFS-lockable assets, so
in a checkout without their lock they are read-only (the editor log of the first run here: `Cannot remove
.../BP_LundenMess.uasset as it is read only!`). The delete then fails silently and `create_asset` stops with "asset
already exists" (`CanCreateAsset` false). Any run that rebuilds the level (a stale `build-stamp-mess.json`, a sync) hit it.

## Fix

`spot_material()` now loads the existing material and keeps it when its `Lunden.SpecHash` stamp (the source of
`spot_material` plus the kind) matches; otherwise it clears its expressions (`delete_all_material_expressions`) and
rebuilds it in place, like `build_dishwasher.py`. A failed save raises. The Blueprint already reused its asset and the
level is generated (deleted after a blank map is loaded, with a checked result), so neither needed a change.

## Checks (Windows checkout `C:\LundenBuilds\opus55-2876`, builder at 0760b75b, `run-python.ps1 -Summary`, `-nullrhi`)

| Run | State | Result |
|---|---|---|
| 1 | BP and materials read-only (no local lock) | exit 1, BP_LundenMess read-only (expected: the builder changed, so the BP must be rebuilt) |
| 2 | assets made writable | exit 0, `LUNDEN_MESS_BUILD_OK spots=80 candidates=104` (BP, both materials stamped, level) — 30 s |
| 3 | second run in a row | exit 0, `LUNDEN_MESS_BUILD_OK (unchanged)`; BP, materials, level and stamp byte-identical to run 2 — 31 s |
| 4 | `--check` | exit 0, `LUNDEN_MESS_CHECK_OK` — 29 s |
| 5 | assets read-only again, level stamp deleted (the sync case) | exit 0, level rebuilt, `LUNDEN_MESS_BUILD_OK spots=80 candidates=104`; BP and materials untouched (same hashes) — 25 s |
| 6 | `--check` | exit 0, `LUNDEN_MESS_CHECK_OK` — 22 s |

After runs 3–6, `git status` shows only the three assets rebuilt in run 2 (`BP_LundenMess`, `M_LundenMessCrumb`,
`M_LundenMessDust`); the level and its stamp are generated and ignored.
