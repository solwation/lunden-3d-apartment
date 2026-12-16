# #2885: last accepted shared layout at an offline start (Unreal)

`tools/unreal-engine/tests/test_furniture_offline.py` (`run-tests.ps1 -WithRhi`, off screen; 2026-12-16, source
`ebd7c256` plus the test's camera change, full `sync-import.ps1` from an export current for `1d416bd5`). Three game
starts on one isolated save ([unreal-offline.json](unreal-offline.json), 10 checks):

1. With a bridge: revision 12 moves and turns the wardrobe plant 45°, turns the round bedroom rug 30° and sets its
   textile to Sand (surface revision 3). The hub stores both packets in the save's shared settings.
2. Without a bridge (no `-LundenPlayersBridge`, as a launcher started `--offline`): the cached poses and Sand return.
   A bridge then answers with revision 13 (plant back home) and textile revision 4 (original); both replace the cache.
3. Without a bridge again: revision 13 and the original textile are shown.

| Offline start: the rug in Sand | Offline start: the moved plant |
| --- | --- |
| ![](unreal-rug-offline.png) | ![](unreal-plant-offline.png) |

The rug is the round one in the bunk-bed room (export: original beige weave); the plant is the potted ZZ plant in
front of the cabinet, 50 cm from its export place and turned 45° (the palm stays in its corner). The test
fixes the sun at 14:00 without rain or snow.

`furniture_layout.py --check` (hash and graphs of `BP_LundenFurnitureLayout`) exits 0 (`LUNDEN_FURNITURE_LAYOUT_CHECK_OK spec b17444a7851a`).
