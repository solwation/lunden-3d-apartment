# #2810: translucent textured materials are no longer dark in Unreal

Cause: the game's ambient light is the post process `M_LundenWindowDaylight` (the hemisphere cube x `WindowAmbientFill`
and, in a flat, the web's window light), which only reaches opaque GBuffer pixels; the sky light is off. Every lit
translucent glTF instance (on `M_LundenGltfSurfaceForward`) got only the direct lights, so the bread bag's print was black
in the pantry's shade. The texture, alpha and blend mode were already right. Fix: `tools/unreal-engine/python/translucent_light.py`
adds the same diffuse light to that master's emissive (see `docs/development/unreal.md`, "Diffuse light on translucent glTF surfaces").

Pictures (web left, Windows Unreal right; Unreal after the fix):

- `pantry-open-web-vs-unreal.jpg`, `pantry-taken-web-vs-unreal.jpg`: the open pantry and the bread bag in hand, from
  `tests/test_storage.py`'s PIE camera (-WithRhi, 50 of 50 checks); the web from the same camera (Playwright, 21 June 14:00).
- `curtains-living-day-web-vs-unreal.jpg`, `curtains-bedroom3-day-web-vs-unreal.jpg`: the printed curtains (textured,
  translucent, double-sided) in the living room and Sovrum 3 on 21 June 14:00 (`capture-streamed.ps1`, `capture-web-lighting.cjs`).

`ratios.json`: mean linear luminance; curtains 1.052 and 1.003 of the web; the shared living-room day view 0.5271 before and
0.5313 after (web 0.5081).

Affected instances on the common master (import check counts): l1007 44, l1007-coffee 5, l1007-hob 4, hus-l 3,
hus-l-visit-taps 2, omgivning 2, kvarteret, l1007-showers, l1007-tap-water, l1007-uteplats and santa 1 each. Textured among
them: the bread bag's print, the six printed curtain textures, the Snorlampan shade, the coffee jar, the shower glass and the
taps' water. The portico pane keeps its own #2454 calibration.

Checks: `import_world.py --check` (all zones, material check of the generated masters), `tests/test_materials.py` against
the CI export of 8a4e4ab69 (MATERIAL_COVERAGE_OK), `tests/test_storage.py` in PIE.
