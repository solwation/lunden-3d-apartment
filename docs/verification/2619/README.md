# #2619: a hand holds the thing in Unreal's view

Design: [Unreal docs, the arm and hand round the held thing](../../development/unreal.md) (`export-hand.js`, `hand_arm.py`).
Unreal Editor 5.8.4, Windows (OLW-B-W11), Play In Editor on `L_Lunden`, full `sync-import.ps1` of this revision's export.

## Checks

| Check | Result |
|---|---|
| `node tools/unreal-engine/check-export.mjs --dir <the new export>` | current: 24 files, 10100 nodes; `interaction.carry.hand` and every carry item's `hand` pass the schema |
| `sync-import.ps1` | `LUNDEN_SYNC_IMPORT_OK` |
| `build_hand.py`, then `--check` | `LUNDEN_HAND_OK`; hand meshes for the curls 0.14, 0.70, 0.75, 0.90 and 1 (2543 vertices, 4536 triangles each), cuff and sleeve |
| `test_hand` (`-WithRhi`) | 22 of 22 steps, [result](hand-result.json): the remote and the ball each show the three parts with the item's mesh (curl 0.75 and 0.14) at the exported poses in the camera's frame, and all three hide when the thing goes home |
| `test_storage` (`-WithRhi`) | 23 of 23 checks, [result](storage-result.json): the bread bag, a plate and a glass taken out of their stores are held by the hand (curl 0.75) |

## Pictures

- [`web-vs-unreal.jpg`](web-vs-unreal.jpg): left the web (#2620's capture), middle Unreal before (#2620, no hand), right Unreal
  after; the remote held and the ball held upstairs, same eye, target and 72° vertical view. The capture hides the
  capture-only mirror figure (`BP_LundenAvatar`) that the game's own view never shows and uses the engine's 10 cm near plane.
- [`remote-zoom.jpg`](remote-zoom.jpg): the remote's hand, web left, Unreal right.
- [`storage-held.jpg`](storage-held.jpg): the game's own view (PIE viewport) with the bread bag, a plate and a glass in the hand.
  The yellow line about directional lights is the editor's test message.
