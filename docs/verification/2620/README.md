# #2620: Unreal's field of view matches the web (72° vertical)

Design: [Unreal docs, Player: field of view (#2620)](../../development/unreal.md#player-2284). Delivered in `df530f95`.
Unreal Editor 5.8.4, Windows (OLW-B-W11), Play In Editor on `L_Lunden`, export of the change (`spawn.player.fov` 72).

## Checks

| Check | Result |
|---|---|
| `build_player.py`, then `--check` | `LUNDEN_PLAYER /Game/Lunden/Player: check passed, spec 7e21b223…` → rebuilt with `DefaultFOV` 104.505, `DefaultAspectRatio` 1.7778 and the `AspectRatio_MaintainYFOV` LocalPlayer constraint in `DefaultEngine.ini` |
| `build_avatar_looks.py --mirror-only`, then `--check` | `LUNDEN_AVATAR_LOOKS_OK` (the mirror capture converts to the viewport's horizontal angle) |
| `test_view_fov` (`run-tests.ps1 -WithRhi`) | passed: on a 1014×550 PIE viewport (aspect 1.84, not 16:9) points at half the web's vertical and horizontal half angles land exactly at a quarter of the height/width (137.5 / 760.5 px), corner 963.3, 522.5 = want; vertical FOV 72.000. A first build with `DefaultFOV` 72 at the engine default `DefaultAspectRatio` 4:3 put them at 91.7 / 845 px (about 90° horizontal), which is why the camera uses 16:9 and 104.5°. [Result](view-fov-result.json) |
| `test_hand` (`-WithRhi`) | passed; the capture of the player's view now has 104.5° horizontal at 1280×720 (= 72° vertical). [Result](hand-result.json) |
| `test_avatar_looks_capture` (`-WithRhi`, the mirror) | passed; [the mirror seen from the player's view](unreal-mirror.jpg): the figure and the horizon line up with the room behind the camera |
| `node tools/unreal-engine/check-export.mjs --dir <the new export>` | `Unreal export is current: 24 files, 10058 nodes` |
| Web (headless Chromium) | `camera.fov` 72, `PLAYER.fov` 72, `BINOCULARS.baseFov` 72, no page errors |

## Web and Unreal, same eye and target

[`web-vs-unreal.jpg`](web-vs-unreal.jpg): left the web (#2613's capture, 72° vertical, 16:9), middle Unreal before (90° horizontal), right Unreal
after. Rows: the remote held, the remote put down at 3.70, 10.60, the basketball held upstairs. The sofa, table, rug,
posters and ball now have the web's size and framing.

Other differences in the pictures (not field of view): the web shows a hand holding the remote and the ball, Unreal
none; Unreal's scene captures show the capture-only own figure (red hair, blue shoulder) that the real view hides;
the sofa and floor are lighter and the table more orange in Unreal; the remote lies under the book on the web at
3.70, 10.60 but beside it in Unreal (#2613).
