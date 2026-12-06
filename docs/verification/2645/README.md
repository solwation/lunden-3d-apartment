# #2645: daily everyday tasks in the Windows game

Unreal 5.8.4 on OLW-B-W11, `test_tasks.py` in Play In Editor on `L_Lunden` with rendering (`-RenderOffScreen`), every
Lunden slot moved aside first. Web: `tests/tasks-web.cjs` against a local server of the same web revision, offline
(`&cloud=` empty), with the same day, the same set (makeBed, washDish, snackClean) and the web's own events.

| State | Unreal (Meny → Vardagsuppdrag) | Web (the note's panel) |
| --- | --- | --- |
| After a real E rest in the L1007 bed, lain in twice: only "Vila i en säng" registered | `unreal-rest.png` | `web-rest.png` |
| All three done (the unported goals through `CompleteGoal` / the web's events), bonus 15 once | `unreal-done.png` | `web-done.png` |
| Next day: rest + bed again, makeBed pays 3 (repeat), the others show their repeat rewards | `unreal-next-day.png` | `web-next-day.png` |

`unreal-test-result.json`: 18 of 18 checks (rest registers once, repeats and unselected/unknown goals refused, rewards
15/10/10 then 3, statistics `tasks` 1 → 3 → 4, bonus 15 once, own slot per player, kept across a profile switch, a new
day clears goals and keeps counts). `web-summary.json`: the web's goals, done tasks, points, counts and bonus for the
same steps, with the same values.
