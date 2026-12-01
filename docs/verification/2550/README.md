# #2550 Instanced usage on Generated vegetation materials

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

The 275 tracked `unreal/Lunden/Content` and `Config` files are byte-identical (SHA-256) before and after.
`node tools/unreal-engine/check-import.mjs` reports `vegetation` as current from the Python stamp.

**Not reproduced here.** The engine's own warning appears only when the instances actually draw (#2544's PIE).
NullRHI and a commandlet SceneCapture frame of unsaved foliage drew nothing on the CPU device, and none of these
runs logged the warning, not even before the fix. Disappearance of the warning therefore still needs the next
PIE/rendered native run of the composed world after `build_vegetation.py`. The Interchange engine parents
(`/InterchangeAssets/gltf/M_Default`) stay without base usage. They cannot be saved, and the saved instance
override is the same pattern the project uses for Nanite (`prepare_nanite_materials.py`).

`probe_instanced_usage.py` is the read-only probe.
