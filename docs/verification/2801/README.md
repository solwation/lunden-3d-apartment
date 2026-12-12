# #2801: interaction Basic materials imported as unlit labels (Unreal)

After 5592f0318 the hob's glow ring and digit, the pan's smear and the paddock shelter's winter bulbs are exported as
unlit labels (`unlit`, `powerCut` 1), so the importer puts them on the label master with the display gain
([unreal.md](../../development/unreal.md)).

## Checks (Windows clone at 6e1e39233, UE 5.8.4, 2026-12-12)

- `test_materials.py` on CI's export `unreal-export-55cc350775d69f20` (run 49006404084, also the export of 6e1e39233):
  exit 0, `MATERIAL_COVERAGE_OK`.
- `sync-import.ps1 -ExportFrom` that export, to the end: `LUNDEN_SYNC_IMPORT_OK` (every builder and `--check` step exit 0).
  `import_world.py --check`: `l1007-hob` 3 and `paddock` 1 unlit label keys, each unlit with its source map/vertex
  colour and power share.
- `test_hob` (PIE, `-WithRhi`): 33/33 checks pass ([hob-result.json](hob-result.json)).
- `test_paddock_weather` (PIE, `-WithRhi`): the winter check (`winter-stalls-rugs-decor`) and the rain checks pass. The
  two clock checks fail on this revision, independent of #2801: the ponies' cursor is 0.7–1.7 samples behind the sky's
  clock (limit 0.5). The winter picture was taken with a local copy that records those two instead of stopping
  ([paddock-weather-result.json](paddock-weather-result.json)).

## Pictures

The web halves are the earlier captures from the same views (#2642, #2660); the web has not changed for these parts.

Winter bulbs: web, Unreal before (#2660) and Unreal after. The bulbs now shine like the web's (#2964).

![Winter bulbs, web, before and after](winter-bulbs-web-before-after.jpg)

![Paddock shelter in winter, web and Unreal](winter-web-unreal.jpg)

Hob while frying: the glow ring sits under the pan in both views, so it does not show. The pan's smear (an unlit
label now) comes out brighter and more orange than on the web (sRGB about 85/54/5 against 53/36/12; before the change
it was too dark, 34/18/1). The paddock's ground stays green under snow (#2963).

![Hob and pan, web and Unreal (crop)](hob-web-unreal-crop.jpg)

![Kitchen view, web and Unreal](hob-web-unreal.jpg)
