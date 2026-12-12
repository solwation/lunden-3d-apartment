# #2811: the drinking glasses read as clear glass in Unreal

Cause: the glasses (`phys_f5fafb_*_ds`, the web's `MeshPhysicalMaterial` #f5fafb at opacity 0.23-0.25, exported as plain
glTF without clear coat) are on `M_LundenGltfSurfaceForward` like every lit translucent instance. #2810's diffuse-light
term on that master lacked the post process's `View.OneOverPreExposure`, so each of a glass's four walls added about a
sixth of the light the wall behind it gets, and the stack read as grey solid glass (the bread bag too dark as well).
`translucent_light.py` now applies the same factor. Twice the factor made the glasses and the bag white.

Pictures (web left, Windows Unreal right, after the fix; `tests/test_storage.py` PIE camera, -WithRhi, 50 of 50 checks):
`glasses-back-web-vs-unreal.jpg` (the glass cabinet), `glasses-taken-web-vs-unreal.jpg` (a glass in hand),
`pantry-open-web-vs-unreal.jpg`, `pantry-taken-web-vs-unreal.jpg` (#2810's views with the corrected term), and
`curtains-living-day-web-vs-unreal.jpg`, `curtains-bedroom3-day-web-vs-unreal.jpg` (21 June 14:00, `capture-streamed.ps1`).

`ratios.json`: mean linear luminance, Unreal / web: living-room curtains 1.034, Sovrum 3 curtains 1.027, the shared
living-room day view 1.037 (1.046 with the #2810 term).

Checks: `import_world.py --check` after syncing the CI export of 28b5962d9, `tests/test_materials.py` against it
(MATERIAL_COVERAGE_OK), `tests/test_storage.py` in PIE.
