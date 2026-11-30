# L1007 patio glazing and source ambient occlusion on Windows

The locked acceptance uses the patio camera and the web JPEG recorded in [the existing contract](../linux-partial/locked-acceptance.json). The compiled game assets were reloaded by the stock Windows Unreal 5.8.4 commandlet, D3D12 SM6 and Epic Lumen on a Quadro P620. The test loaded the normal persistent level with the L1007 interaction and lighting sublevels. Its edited packages were byte-identical before and after the capture.

The floor and ceiling textures, both floors’ wall geometry, furniture-contact footprints and the painted environment come from the actual exporter. The replacing tonemapper blends certified patio glass in display space and then applies the source ambient occlusion. The eight pane materials use the existing translucency from interior views. The exterior path follows four moveable components through a saved level actor. Only the static, dark TV screen receives the local specular override.

| Clear June 21, local time | Door luminance / saturation | Lower window | Upper window |
| --- | --- | --- | --- |
| 14:00, locked acceptance | 1.064026 / 0.850320 | 0.986108 / 1.038404 | 0.934171 / 1.090967 |
| 18:00, repeat with live weather | 1.075972 / 0.860216 | 0.943808 / 0.939329 | 0.923760 / 1.095631 |
| 22:00, additional lights-off diagnostic | 1.731707 / 0.970915 | 1.559494 / 1.039662 | 1.016807 / 1.179155 |

The first two rows pass all three locked crop thresholds of ±15%. At 22:00, the door and lower window still show a brighter underlying room, and the upper window exceeds the saturation threshold. The source browser pairs and the weather data are in [the preceding diagnostic](../geometry-composition-windows/live-lighting).

The saved door glass centre moved from (1.45665, 1.06350, 12.69860) m to (0.95470, 1.06350, 13.20055) m, and its normal turned through 90°. The open image uses the original authored door stop. The same saved Blueprint function supplies poses to the renderer and to editor captures.

A separate same-process pass toggled the eight glass materials and the TV screen between stock and the patch. It measured the day, evening and evening with the living-room pendant switched off. The largest patch-to-nearest-stock mean channel difference was 0.00782 of 255 across ten existing #2322 furnishing crops and 0.00428 across twelve #2372 wall and ceiling crops. The three stock and patched sequences and crop measurements are under [indoor-ab](indoor-ab).

The full source export contained 15 manifest files and 9,446 unique GLB node IDs. The ordinary lighting build succeeded in the no-renderer commandlet, both calls to the apartment glass step succeeded, the second made no changes, and the ordinary lighting check passed all 28 stair light functions. The Windows render was then repeated in a fresh process. The exported AO footprint positions represent the authored furnishing layout.
