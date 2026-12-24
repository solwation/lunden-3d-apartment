# #3161: folder clears and used meshes (builders in the synced import)

OLW-B-W11, UE 5.8.4, warm checkout, `run-python.ps1`, "Execution of commandlet took". "Legacy" means the log
reports that `Editor.UseLegacyGetReferencersForDeletion` was switched on.

## Change

- `build_l1007.py`, `build_exterior.py`: delete the generated level first, then the rest of the folder with one
  `delete_directory`, instead of one `delete_asset` per package (each one collects garbage; the level's meshes were
  deleted while it still placed them). The build stamp file keeps the folder, so the builders check that no asset is left.
- `build_jetpack.py` (three meshes), `billiard_look.py` (cue): `asset_reuse.fresh_mesh` rebuilds the existing
  StaticMesh in place instead of deleting it and duplicating the Plane again.

## Times

| builder | case | before | after |
| --- | --- | ---: | ---: |
| `build_exterior.py --force` | full rebuild, 1100+ packages | 465.5 s | 83.6 s |
| `build_l1007.py --force` | full rebuild, 16 packages | 21.6 s and 25.1 s (legacy) | 5.5 s and 6.3 s |
| `build_jetpack.py` | meshes stale | 27.6 s (legacy) | 19.1 s |
| `build_billiards.py` | cue stale | 31.8 s | 30.1 s |

Deleting the exterior folder went from 436 s (first to last "Force Deleting" in the log) to a small part of the
84 s run. Tried and rejected: level first but still one `delete_asset` per package (the exterior run was stopped;
l1007 15.9 s), and `delete_directory` alone (exterior: deletion about 290 s, with the legacy search).
The `l1007` "after" figure of 29.1 s seen once was with 6 GB free memory and is not used.

## Checks

- Jetpack and cue: triangle counts, material slots and bounds after the in-place rebuild are identical to before.
- `build_jetpack.py --check` and `build_billiards.py --check` pass; `build_l1007.py` and `build_exterior.py`
  (no `--check` mode) skip as unchanged on the next run.
- The exterior build reports the same content before and after: 1206 collision actors from 1135 mesh copies.
- `test_jetpack` (`-WithRhi -FixedFps 20`) passes after the in-place mesh rebuild.
- `test_l1007` (`-WithRhi -FixedFps 20`) passes. In real time it fails a walking step both with this change and with
  the unchanged `build_l1007.py` (at different points).
- `test_exterior` fails one of its measurements, `garage_wall`: the trace hits `parked_garage_car_31`, 115 cm in
  front of the wall. Not compared against an unchanged build (8 minutes to rebuild); the actor counts are identical.
- No tracked asset changed; all rebuilt packages are under the untracked `Generated/`.
