# #2784 — Unreal: white terrain, hedges and backdrop houses, snow on the parked cars

Design: [Unreal docs, Snow cover (#2609)](../../development/unreal.md#lighting-sky-and-weather-2283) (the #2784
paragraph). The backdrop roofs came with #2331 and the south land with #2963; this delivers the rest.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/snow-cover-fixture.mjs` | `SNOW_COVER_FIXTURE_OK 179 samples` (snow-params.json `hedge`, `upBy`) |
| `python3 tools/unreal-engine/tests/test_materials.py` | `MATERIAL_COVERAGE_OK` (the terrain rule and the plain lawns' explicit catches) |
| `build_materials.py` / `--check` (UE 5.8.4) | `MI_LundenGrassTerrain`, `M_LundenGltfVertexColorSnowRoof` created, the masters and frost copies rebuilt; `LUNDEN_MATERIALS_CHECK_OK 80 materials` |
| `snow_cover_check.py` | `LUNDEN_SNOW_COVER_TEST_OK` |
| local zones (scratch, as an import would) | 4 terrain slots on `MI_LundenGrassTerrain`, the `edge-houses` mesh copy in `fond`, the patio hedge's new clump parent in `l1007-uteplats` and `hus-l` (`LUNDEN_HEDGE_CLUMP`) |

## Web and Unreal (20 January 14:00, forced cover 0.25 / 0.5: snow lies from 0.3)

- [The street lawns and the terrain](web-unreal-kerb-trees.jpg): green at 0.25, white as a whole at 0.5 in both (before:
  Unreal's terrain was patchy, see #2782's picture).
- [Hus L's patio hedges](web-unreal-husl-hedges.jpg): green at 0.25, snow white at 0.5 in both.
- [Parked cars](web-unreal-street-car.jpg): clean at 0.25; at 0.5 the roofs and the rear glass catch patchy snow in both
  (the patches lie elsewhere: the GPU hash noise is not bit-identical).

Not imaged: the far `edge-houses` (beyond the views' range) and the river banks by the paddock (part of the same terrain
mesh, `mesh_site-terrain-*`, so the switch covers them).
