# #2782 — Unreal: snow lingers in the lee under crowns and along north facades

Design: [Unreal docs, Snow cover (#2609)](../../development/unreal.md#lighting-sky-and-weather-2283). The export writes the
web's own shelter map (`src/snowground.js` `shelterData`, as `main.js` `buildSnowShelter` builds it on desktops) as
`measurements.json` `site.snowShelter`; `build_materials.py` imports it as `T_LundenSnowShelter` and the ground masters'
`LundenSnow` step samples it.

## Checks

| Check | Result |
|---|---|
| Export (`export-world.mjs`, WSL, full) vs the running web game (`?snow=…`, desktop Ultra) | the export PNG's decoded RGBA bytes and the game's `uSnowShelter` texture have the same FNV-1a hash (713667971), 256 × 256, box x0 −190, z0 −180, 300 m |
| `node tools/unreal-engine/tests/snow-cover-fixture.mjs` | `SNOW_COVER_FIXTURE_OK 179 samples` (snow-params.json now carries `shelter`, `ridge`, `shelterMap`) |
| `build_materials.py` / `--check` (UE 5.8.4) | `T_LundenSnowShelter` imported; `M_LundenGrass`, `M_LundenGravel`, `M_LundenTiled` updated; `LUNDEN_MATERIALS_CHECK_OK 76 materials` |
| `snow_cover_check.py` | `LUNDEN_SNOW_COVER_TEST_OK` (179 samples, 0 failures) |

## Web and Unreal (20 January 14:00, forced cover 0.3 / 0.5)

Left web (`capture-web-views.cjs`, SwiftShader), right Unreal (`capture-streamed.ps1`, the ticked Nanite frames).

- [Hus L's north facade](web-unreal-lee-facade.jpg): at 0.3 the pavement strip along the facade (paving hold 0.48, lowered
  0.3 in the 3.2 m north band) is white in both while the open asphalt is bare; at 0.5 the asphalt gets its first
  patches (they lie in other places: the GPU hash noise is not bit-identical, as in #2609).
- [The street and the crowns north of it](web-unreal-kerb-trees.jpg): the pavements under the crowns and the kerb edges
  keep snow in both. At 0.3 the web's main terrain is white as a whole (its `bed` lawn variant keeps the whole-material
  switch, `src/grass.js`) while Unreal's lawn is patchy; recorded in #2784.
