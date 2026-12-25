# #2350: the four billiard cues shared with the room

Windows, UE 5.8.4, after a full incremental `sync-import.ps1` (45 of 45 checks passed).

Two cues are taken by others, one hangs in the fourth slot and one stands on the floor beside the rack:

| Web | Unreal |
|---|---|
| ![](web-cues-shared.png) | ![](unreal-cues-shared.png) |

The web picture is `web-capture.cjs <repo> <server> <out>` (the same state set directly on the rack). The Unreal picture is
`test_billiards_shared`'s `cues-shared`.

## Checks

| Check | Result |
|---|---|
| `dotnet test unreal/Launcher.Tests --filter "BilliardCues|SharedThing|CoffeeData"`: a web player and the launcher against a local Worker room take, refuse, hang in another slot and return cues | 3 of 3 pass |
| `test_billiards_shared` (PIE, `-WithRhi -FixedFps 20`): the launcher's `th d<i>` rows, commands, a refused take, an empty rack and offline | all steps pass (`LUNDEN_BILLIARDS_SHARED_OK`); the run is marked failed by a Blueprint runtime error in `BP_LundenMirror` `UpdateHeld` (#2348) |
| `test_billiards` (PIE): local game | all steps pass (`LUNDEN_BILLIARDS_PIE_OK`), marked failed by the same error |

Not covered: a PIE game against a live web browser; laying a cue down or picking up a laid one (not ported).
