# #2783 — Unreal: thin snow on sills, copings, rails and benches

Design: [Unreal docs, Snow cover (#2609)](../../development/unreal.md#lighting-sky-and-weather-2283) (the snow cap
paragraph). The export marks each capped key (`measurements.json` `materials[].snowCap`); the brick instances of
M_LundenTiled set `SnowCap` 1, Interchange's capped instances in `hus-l`, `kvarteret` and `gard` move onto the generated
`gltf-snowcap` copies, and the frosted courtyard and bus-stop timber run the cap before their frost.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/tests/snow-cover-fixture.mjs` | `SNOW_COVER_FIXTURE_OK 179 samples` (snow-params.json `cap` from `SNOW_CAP` and `snowCapOn`'s gain 4) |
| `python3 tools/unreal-engine/tests/test_materials.py` (on the new export) | `MATERIAL_COVERAGE_OK` |
| `build_materials.py` / `--check` (UE 5.8.4) | masters, three brick instances and the four copies built; `LUNDEN_MATERIALS_CHECK_OK 78 materials` |
| `snow_cover_check.py` | `LUNDEN_SNOW_COVER_TEST_OK` |
| instance overrides (scratch run of `import_world.apply_instance_overrides` + `check_instance_overrides` on the local zones) | hus-l 4, kvarteret 5, gard 2 instances on the cap copies, each as listed |

The local zones were not re-imported: the new overrides were applied to the existing imports (a full sync re-imports
every zone, since material-map.json is part of each zone's stamp).

## Web and Unreal (20 January 14:00, forced cover 0.25 / 1)

- [A courtyard bench](web-unreal-court-bench.jpg): the seat slats are white at 0.25 (the cap is full at a quarter of the
  cover) and at 1 in both; the backrest (vertical) stays wood.
- [The pergola and the picnic tables](web-unreal-pergola-top.jpg): the table tops and benches are white in both; the
  pergola's beam tops are lighter. Other differences in these pictures have their own issues: the web's main terrain and
  hedges switch white as a whole (#2784), the pergola's and the paving's tone (#3096) and the missing sun shadows on the
  courtyard paving (#3095).
