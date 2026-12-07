# #2792 — Unreal: hoar frost on the parked cars' paint and glass and on the benches

Design and limits: [Unreal docs, Hoar frost (#2610)](../../development/unreal.md#lighting-sky-and-weather-2283)
(the #2792 part of that paragraph).

## Checks

| Check | Result |
|---|---|
| `python3 tools/unreal-engine/tests/test_materials.py <export at 445262f7>` (current for `main`, `check-export.mjs`) | no new errors against `main`'s baseline; the 337 pre-existing errors (cats' vertex colour, the goal nets' graph, hob labels) are #2958 |
| `import_world.py --zones omgivning,gard` and `--check` (UE 5.8.4, via `sync-import.ps1 -Zones omgivning,gard`) | `LUNDEN_IMPORT_INSTANCE_OVERRIDES zone omgivning: 10 overridden instances, each as listed` (eight paint keys, the glass key, the bus-stop furniture's mesh copy), `zone gard: 1` (the bench slats) |
| `build_materials.py --check` | `LUNDEN_MATERIALS_CHECK_OK 73 materials` (with the three `gltf-frost` copies) |
| `run-python.ps1 tools/unreal-engine/tests/frost_cover_check.py` (#2610 regression: grass and roof, cover and easing) | `LUNDEN_FROST_COVER_TEST grid=177 series=178 frosty=8 bare=132 worst=0.00000 failures=0` |

## Web and Unreal at the same frost cover (21 June 14:00, forced cover 0 / 0.5 / 1)

Left web (`capture-web-views.cjs`, `&frost=`), right Unreal (`capture-streamed.ps1`, the ticked pictures, Nanite kept;
the final `capture_lighting.py` pictures keep the last shot's frost: #2960).

- [Car park](web-unreal-cars.jpg) (web `x -36, z -6.5, yaw -40.5, pitch -13.8`; Unreal `[-3600, -650, 162]`, yaw −49.5):
  the bonnets, roofs and windscreens frost in patches at 0.5 and all over at 1 in both, the glass on the tilted rear
  windows too; at 0 the paint is clean in both. Patches lie elsewhere (GPU hash noise). The nearest red car's place and
  the hedge light differ as before: #2793.
- [Courtyard benches](web-unreal-bench.jpg) (web `x -16.2, z 29.4, yaw 180, pitch -30`; Unreal `[-1620, 2940, 162]`, yaw 90):
  the seats whiten at 0.5 and 1 in both, the upright backrests stay bare. The bench wood's colour and grain and a shadow
  over the path differ independently of the frost: #2959.

The bus stop's furniture uses the same `wood` copy (import check above); it has no picture here.
