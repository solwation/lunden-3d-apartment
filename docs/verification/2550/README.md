# #2550 Instanced usage on Generated vegetation materials

## 1. Fix & NullRHI import check (`66455ced`)

Linux UE 5.8.4 (`run-linux.py`, NullRHI), worktree `g4-2550` on base `c55dab14`, export `c6674f1d`
(`vegetation.glb` `a49a6a5d0f74`). Only the `vegetation` zone was imported.

**Cause.** `build_vegetation.py` draws the `vegetation` zone's meshes as foliage instances. Only its leaf master
set the InstancedStaticMeshes usage. The bark, birch bark, hedge and shrub slots keep the importer's instances,
and nothing set the usage on them.

| Run | Result |
|---|---|
| Base import (`20261201T130600315389-878805`) | `LUNDEN_IMPORT_OK` |
| Base probe (`20261201T132324575506-1150755`) | all four: `usage: false`, `override: false` |
| Fixed import (`20261201T134034802771-1395350`) | `importing (changed: instancedUsage)`; `4 materials checked, 5 saved` (four instances and the Generated hedge master `M_c93a2823b29d070e`); fingerprint `426adc088dcaea6a` unchanged |
| Fresh-process probe (`20261201T134220171658-1419823`) | all four: `usage: true`, `override: true`; the hedge's Generated master has `baseUsage: true` |
| `import_world.py --zones vegetation --check` (`20261201T134354398989-1441444`) | 21 package files byte-identical, `4 materials checked, 0 saved (check)`, fingerprint matches, `LUNDEN_CHECK_OK` |

The 275 tracked `unreal/Lunden/Content` and `Config` files were byte-identical (SHA-256) before and after.
`probe_instanced_usage.py` is the read-only probe.

## 2. Rendered Linux PIE verification (`633a0453`)

Linux UE 5.8.4 (`run-linux.py --render --allow-cpu-device --cpu-automation-wait 30 --render-size 960x540`, Vulkan SM5 on llvmpipe),
worktree `opus-2550-20261203` on branch `g4-2550-20261203` from `633a0453`, export `42ca0da1` (`vegetation.glb` `a49a6a5d0f74`,
`instancedUsage` stamp `3e73d00d62b5c72df5e43a218c287731408bbd4a7ec9764320c287e30876221d`).

| Run | Result |
|---|---|
| `build_vegetation.py` (`20261203T144339558203-329039`, 119.1 s) | `LUNDEN_VEGETATION_BUILD`: 4,163 foliage instances in 7 foliage types; `LUNDEN_INSTANCED_MATERIALS`: 7 materials have persisted usage; 4 versioned vegetation materials unchanged; `LUNDEN_VEGETATION_BUILD_OK` |
| `build_exterior.py` (`20261203T144547034901-357999`, 614.8 s) | Rebuilt missing `Level_exterior_collision.umap`; exit 0, `passed: true` |
| `compose_world.py --check` (`20261203T145615401669-490380`, 379.1 s) | `L_Lunden` unchanged (all 16 sub-levels including `Level_vegetation_foliage`), `LUNDEN_COMPOSE_OK` |
| `import_world.py --check` (`20261203T150234606333-583119`, 613.3 s) | All 14 zones verified; `vegetation`: 21 package files byte-identical, `4 materials checked, 0 saved (check)`, fingerprint `426adc088dcaea6a` matches; `LUNDEN_CHECK_OK` |
| Rendered PIE `Editor.Python.Lunden.test_vegetation_2550` (`20261203T151316655749-728866`, 1025.2 s) | `exitCode: 0`, `passed: true`, `logErrors: []`, `screenshotCheck: "passed"`, `LUNDEN_2550_PIE_OK 3`; **0** `missing usage flag InstancedStaticMeshes` lines (down from **8** in #2544 rendered-2); **0** `LogMaterial` warnings/errors |

All 4,163 foliage instances in `Level_vegetation_foliage` loaded and rendered in PIE on `L_Lunden`, including all four
target Generated materials (each confirmed `visible: true`, `usage: true`, `override: true` in `pie-capture.json`):

- `/Game/Lunden/Generated/vegetation/Materials/std_48733c_r92_m0_vc_tex` (`SM_Veg_hedge_mesh_l0_xm2010_zm320_y33`, 1 instance)
- `/Game/Lunden/Generated/vegetation/Materials/std_6e8342_r100_m0_ds` (`SM_Veg_other_mesh_park-shore-growth_l0_x4085_z13774_ym649`, 1 instance)
- `/Game/Lunden/Generated/vegetation/Materials/std_f2efe8_r100_m0_tex_birch` (`SM_Veg_trunk_mesh_tree-birches-1-0_l0_xm664_z10908_ym57`, 15 instances)
- `/Game/Lunden/Generated/vegetation/Materials/std_8a735f_r100_m0_tex_bark` (`SM_Veg_trunk_mesh_tree-trunks-1-1_l0_xm1939_zm1917_y206`, 812 instances)

The Interchange engine parent `/InterchangeAssets/gltf/M_Default` remained untouched and produced no warnings with the
persisted per-instance overrides from `66455ced`. The only 2 warnings in `automation/index.json` were unrelated offline
`LogHttp` timeouts to `https://www.google.com/generate_204`.

### Result images (`960×540` live PIE viewport, 2026-06-21 14:00)

- `hedge.png` (`cace479e...`): Entrance boxwood hedge (`std_48733c_r92_m0_vc_tex`) outside Hus L showing mottled green boxwood clump texture and shading on the instanced foliage mesh (no default fallback material).
- `bark-and-shrub.png` (`57eb5143...`): River-park tree trunk (`std_8a735f_r100_m0_tex_bark`) in foreground with vertical brown bark striations, plus double-sided olive-green shore-growth reeds/shrubs (`std_6e8342_r100_m0_ds`) lining Höje å and white birch trunks behind.
- `birch-and-shrub.png` (`3aba7794...`): Instanced river-park birch trunks (`std_f2efe8_r100_m0_tex_birch`) with crisp white bark and dark horizontal lenticel markings, flanked by green shrubs and double-sided shore-growth tuft (`std_6e8342_r100_m0_ds`) in the bottom-left foreground.

### Integrity and limitations

- All 279 tracked files under `unreal/Lunden/Content` and `unreal/Lunden/Config` remained byte-identical (SHA-256) before and after all runs.
- Unit checks passed: `instanced_materials_test.py` (5/5), `check-import.test.mjs` (7/7), `closure_alias_test.py` (3/3).
- `node tools/unreal-engine/check-import.mjs` reported 0 zone problems across all 14 zones (including `vegetation`'s `instancedUsage` stamp); only the worktree's untracked `Generated/sync-stamp.json` remained from an earlier export (`e3570246`) because unrelated derived builders (`build_site`, `build_lighting`, `build_facade`, `build_interaction`, etc.) were not re-run in this scoped verification.
- The 960×540 CPU Vulkan (llvmpipe) `HighResShot` captures show a faint 1–2 px magenta/green border pixel artifact along the outer bottom/right frame edge (local Linux CPU renderer capture artifact unrelated to #2550 vegetation materials; cf. #2470's 640×360 profile investigation).
