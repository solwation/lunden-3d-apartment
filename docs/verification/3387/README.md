# #3387: the visited flats' toilets in Unreal

- Export `0fe8e4ce2` (CI run 52307174082, artifact `unreal-export-c1470b5e864307f8`): `hus-l.glb` has the four toilets of
  L1004 and L1201 as `int_toalettlocket_*` interactive nodes (1,431 nodes, mesh count unchanged at 1,328).
  `check-export.mjs` passed on the artifact (13,995 node ids, 581 sources).
- Full `sync-import.ps1` from that artifact: `LUNDEN_SYNC_IMPORT_OK`, 47 of 47 checks.
- `build_toilet.py`: `LUNDEN_TOILET_OK toilets=6`.
- `test_toilet` (PIE, `-WithRhi -FixedFps 20`): success, all checks including the new section 9
  (`toilet-report.json`).

| Picture | What it shows |
|---|---|
| `web-visit-lid-open.png` | the web: L1004's downstairs toilet with its lid open (`visitUse`) |
| `unreal-visit-lid-open.png` | Unreal: the same toilet after E, lid open |
| `unreal-visit-flushing.png` | Unreal: the same toilet flushing (the swirl on the water), uncounted |

Completion comment: https://github.com/solwation/lunden-3d-apartment/issues/3387#issuecomment-8155115543
