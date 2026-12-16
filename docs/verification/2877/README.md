# #2877: medal levels on the server, a removed player's statistics

Source: the commit that adds this file (build_stats.py, build_save.py, BoardsBridge.cs and their assets).

No picture: the slice has no visible change of its own beyond the restored level in Meny → Statistik, which the test
reads as text ("Dörrvakt  ·  Nivå 3  ·  1 jan. 2026"). The spinning medal and bonus points are not part of it.

Checks:

- `node tools/unreal-engine/stats-contract.mjs --check` and `run-python.ps1 build_stats.py --check`: pass
  (`LUNDEN_STATS_OK 40 medals … 55972ad0a12c7cb5`).
- `dotnet test unreal/Launcher.Tests --filter FullyQualifiedName~BoardsBridge` (WSL, local `cloudflare/dev.mjs` on
  loopback, no production endpoint): 6 passed. `UploadsTheCountersAndRestoresTheMedalLevels`: a sync without counters
  only asks (restore) and stores nothing; doors 600 is posted and answered `ok\tdoors:1:<today>`, an unknown counter is
  dropped, a bad id is `unavailable`; a new bridge with empty statistics gets `doors:1` back; a stopped Worker is
  `unavailable`. `ShowsTheDayAsTheWebsMedals`: "6 dec. 2026".
- `run-tests.ps1 -Filter Editor.Python.Lunden.test_stats -ExtraArgs "-LundenBoardsBridge=C:\LundenBuilds\boards-2877"`
  (-nullrhi, the test plays the launcher in that folder): passed, 0 problems ([result](test_stats-result.json)).
  The request carries A's id, name and only board counters (`doors=2;sat=1;steps=4;stairs=4;`, no lights, cabinets or
  fridge); the answer `doors:3:1 jan. 2026;bogus:4:x;sat:1:2 feb. 2026` raises doors to 3 and sat to 1 with their days
  and ignores the unknown medal; a lower level (`doors:1`) changes nothing; the window shows the restored level.
  Removing player B (not active) deletes `LundenStats-<B>.sav` and keeps A's.

The run's one warning is the start menu's top list (`WBP_LundenMenu.ShowBoards`) indexing an empty split when the
bridge folder has no launcher to answer; it predates this change.
