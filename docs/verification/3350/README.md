# #3350: the squirrels in Unreal as on the web

## Slice 1: Windows leads, other players scare (Refs #3350)

- **Windows as leader:** `unreal/Launcher/SharedSquirrels.cs` (lead 2, `Report`, `Web`, `Snapshot`) and
  `tools/unreal-engine/python/squirrel_share.py` (`ReportCells`, `ReportLead`).
- **Other players scare:** `tools/unreal-engine/python/squirrel_scare.py` (`WatchPeers`, `ByMe`).

Checks:

- `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~Squirrel` (Linux dotnet 10): 8/8 passed.
  - `SharedSquirrelsWindowsLeaderSendsItsOwnSquirrels`: the round trip per clip and state, the drawDist and byte limits,
    and the yield when the game does not report.
  - `WindowsFollowsTheWebSquirrelLeaderThroughTheLocalWorker`: a web follower (the web's own `SquirrelSync`) adopts the
    Windows leader's snapshot. Shown back through `Unreal`, it is the reported pose within 1.5 cm and 1°.
- PIE (`run-tests.ps1 -WithRhi -FixedFps 20`):
  - `test_squirrel_scare`: [scare-result.json](scare-result.json). A peer standing still does not scare a squirrel. A
    running peer scares it, and so does one rising from a crouch. The local bestiary keeps 2.
  - `test_squirrel_share`: [share-result.json](share-result.json). A silent solo leader reports nothing. With lead 2,
    all ten squirrels are reported as they play.
  - `test_squirrels` and `test_squirrel_feed`: passed.
