# #2343 group acceptance: daily tasks, statistics, medals, score and boards

Unreal 5.8.4 on solwation-w11, checkout `C:\LundenBuilds\opus55-2860` at main `cd0f6f804`, PIE on `L_Lunden` with
rendering (`run-tests.ps1 -WithRhi`), every Lunden save slot isolated (`save_isolation`). The launcher tests ran with
Linux .NET 10 on a `git archive` copy of the same revision (Windows .NET is blocked by Smart App Control on this PC).
Every Worker is a private `cloudflare/dev.mjs` on a loopback port; the players are synthetic profiles. No packaged
Windows build was made.

## Results

| Check | Result | What it covers |
| --- | --- | --- |
| Launcher: `WebAndWindowsShareTheChoresThroughTheLocalWorker` | pass | two clients (the launcher's room bridge and a web player running the web's own `choresync.js` / `completeGoal`) do "Bädda efter vilan" in one Worker: each contributes a goal, both paid once (+15), repeated goals pay nothing, the web player's reconnect gets the list and is not paid again, a new Windows connection re-sends its goal |
| Launcher: `SharedChoresUseTheWebProtocol`, `WebAndWindowsShareTheBedsThroughTheLocalWorker`, `SharedBedsUseTheWebPartProtocol`, `SharedChatDoorsAndFallUseTheSameLocalWorkerConnection`, `RoomClockTests`, `BoardsBridgeTests` (7 cases) | 12/12 pass | the wire, shared beds, one room connection, the room's day, both boards across launches and an outage, medal levels restored from the server, portrait codes |
| Launcher: `WindowsGameAndWebShareTheChoresLive` | not run | opt-in; needs Windows .NET to start `UnrealEditor-Cmd.exe` (`LiveNetworkEditor`); last run in #2646 |
| PIE `test_chores` | 24/24 | real rest (E) told to the room, the other player's goal finishes ours, paid once; repeats, a third player's same goal and a real E on the rumpled bed pay nothing; reconnect says `hi`; a task done by the others alone pays 0 and blocks the day's bonus; record and key survive a restart; another day's rows skipped |
| PIE `test_tasks` | 35/35 | three of the visible tasks per local day, a goal once, 15/10/10 and the day bonus 15 once, statistics `tasks` 1 → 3, player B's own day, A's list after the switch back, the next day (`ShiftDay`) clears the goals and pays `again` (3), the note in the cup cabinet, hints, hidden tasks |
| PIE `test_stats` | 65/65 | the ported statistics rows and medals for two isolated profiles; one event counts once; restarts keep each profile |
| PIE `test_score` | 8/8 | the score total against the web's `rawScore` / `totalScore` fixture, `+5` / `−2 Träffad!`, distinct things, daily ceilings |
| `tasks-contract`, `stats-contract`, `score-contract`, `fishquest-contract` `--check` | pass | the web sources have not drifted |

The first PIE run failed `test_tasks` on a missing local sound (`SW_LundenTaskPling` under the git-ignored
`Content/Lunden/Generated/`, which this warm checkout had not generated since #2888); with the generated sound in place it
passed. That is the checkout, not the game.

## Gap found: the daily tasks do not reach the score

![All three tasks done, "Alla uppdrag avklarade · +15", yet the score line reads "Poäng 2"](unreal-tasks-all-done-poang-2.png)

The record pays 15 + 10 + 10 and the day bonus 15 (`SG_LundenTasks` `Points`, `Counts`, `BonusPoints`), but
`score_total.py` `RawScore` never read them, so "Poäng N" stayed at 2. The web's `rawScore` adds `taskCounts` × the task
rewards and `taskBonusPoints`. The same holds after a shared task ([chores](unreal-chores-shared-done.png)). The fix
(`TaskScore()` in `RawScore`, the contract's `tasks` table and a task fixture, a step 6 in `test_score`) is the
slice that follows this run.

Files: `test_*-result.json` (the PIE checks), `launcher-tests.txt` (the launcher test names and results),
`unreal-stats-a.png` (the statistics window of profile A).
