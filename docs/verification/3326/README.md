# #3326 verification: the bridge pike in test_river_fish

`test_river_fish` (#2664) failed in view `4-gädda-bridge`: 0–1 pixels changed with and without the pike.

Cause: the fish's cull distance (`site.riverFish.drawDistanceCm` 4500 cm, the web's `RIVER_FISH.drawDist`) is scaled by
`r.ViewDistanceScale`. The editor's scalability on this PC (`%LOCALAPPDATA%/UnrealEngine/5.8/Saved/Config/WindowsEditor/EditorSettings.ini`,
shared by every checkout) is Lägsta, `sg.ViewDistanceQuality=0`, scale 0.4: 1800 cm, short of the pike 2075 cm from the
bridge eye. A diagnostic run showed the pike in place (10 cm under the water line), visible, with its material, yet 0
pixels with occlusion queries or HZB off, 0 with the water hidden, and 238 with its bounds scaled 20 times. The water,
the fish material, the winter cover (d42432e2e) and the in-place material rebuild (3d88d38f3) are not involved; the game
is unchanged (at Låg and up the pike shows; Lägsta trading distant detail is the engine's scalability design).

Fix: the test pins the overall scalability at Medel (view distance 0.8, as `capture_mirror_sharpness.py`) and puts the
previous level back (as `test_ui.py`), and fails with a clear message when a view's fish lie past the scaled cull distance.

| Before (editor at Lägsta) | After (pinned at Medel) |
| --- | --- |
| (before image removed in the fixing commit; see the issue comment) | ![after](after/unreal-pike-bridge-medel.png) |

The pike is the slim grey shape near the picture's centre in the after picture (240 changed pixels; #2664 had 236).
The white flecks on the water are #2665's drifting flecks (ported after #2664's pictures).
