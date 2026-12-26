# #2356: the hot-air balloon in Unreal

Web (`src/balloon.js`, wall clock pinned to 1798241400 s / 1798241420 s, June 15 2026 14:00, clear) against Unreal
(`tests/test_balloon.py`, `-WithRhi`, the controller's clock at the same times, Unreal 5.8.4).

| View | Web | Unreal |
|---|---|---|
| From the courtyard (-25, 22.5), looking up at it | ![web](web-from-courtyard.png) | ![unreal](unreal-from-courtyard.png) |
| Standing in the basket, looking out (yaw 200, pitch -25) | ![web](web-aboard.png) | ![unreal](unreal-aboard.png) |

Checks (`result.json`): `ScaleAt` / `PosAt` against the web's `balloonScale` / `balloonPos` at 16 times (scale 0, position
0.00005 cm); mid window drawn at full size where `PosAt` says and solid; 3 s aboard, carried 26 m along the circle at the
same place in the basket (0 cm drift); the fade out lets go (not active, not aboard, no collision, the visitor 3 m under
the floor and falling, the balloon still in sight); out of its window hidden without collision. The test's own checks
all pass (`ok: true`); the automation run is still marked failed by 512 Blueprint runtime errors on reinstanced
(`TRASH_`) objects of `BPC_LundenSharedRoom` and the hand's `PoseGhost`, not of the balloon.

Differences: the web shows its cloud deck as a white sea from 250 m; Unreal shows the ground (its volumetric clouds lie
elsewhere). The web's envelope is lit by its Lambert material and the Unreal one by the sun and sky (#2952). Not checked:
a jump inside the basket (in the slow off-screen run the player ended on the rim).
