# #2699 Unreal: the hidden fishing quest (Fiskelycka)

The Windows game now has the web's hidden fishing quest (`src/fishquest.js`, #1754): find the rod, catch a fish in Höje å,
fry it without burning it (eating it is optional). As on the web nothing about it shows until it is completed; then the
badge "Hemligt uppdrag klart: Fiskelycka! +150" appears once and the task list (Meny → Vardagsuppdrag) shows the card on
top. The record lives with the player's statistics (`stats.fishQuestSteps` on the web, the statistics slot in Unreal), so it
survives a restart and Återställ hemmet. The web has no introduction for it (the quest is secret); none is added.

## Checks

- **Contract** `node tools/unreal-engine/fishquest-contract.mjs --check` (source hashes of `src/fishquest.js` and the script;
  the main.js / fishing.js lines that reach each step, the badge and the card in main.js / tasks.js are required verbatim):
  the four steps and labels, the optional one, `SCORE.first.fishQuest` 150, the texts, and nine fixtures of the web's own
  `FishQuest.step` on step orders (out of order, repeats, unknown, completion once, a second run on the same record).
  `tasks-contract.mjs --check` and `fishing-contract.mjs --check` stay current.
- **PIE** `tests/test_fish_quest.py` (-WithRhi, ordinary L_Lunden, a fresh isolated profile): no record and no card at the
  start; `cook` and `catch` before the rod count nothing (the contract's fixtures); E takes the rod (`rod`); a landed roach
  (LandCatch, the station's struck-bite function) is `catch`, still nothing shown; put back into the river with E the
  progress stays; a second catch kept and stowed; PIE restarted half-way reads rod and catch back; in the kitchen the pan
  from its drawer onto the hob, switched on, the catch fried in it with E and taken out cooked and not burnt: `cook`
  completes the quest (day 20261212 stored), the station says the web's badge words; the card on top of Vardagsuppdrag;
  four bites eat it (`eat`, no second completion); PIE restarted: the same record, no step counts twice, the same card
  with eat ticked. [result.json](result.json)
- **Regression PIE** on the same build: `test_tasks.py` (#2645, the window and goals) passes; `test_river_catch.py` (#2697)
  failed once on its last bite (checked 0.35 s after the press) and passed on the rerun.
- **Web** `tests/fishquest-web.cjs` (Windows node with Chrome, offline): the same steps through main.js's own hooks
  (`fishing.onRod`, `onCatch`, `onTakenCooked`, `onEaten`); the badge; the card; the same record after a reload.
  [web-summary.json](web-summary.json)

| Picture | What it shows |
|---|---|
| ![](web-quest-before.png) | The web's task note before the quest is completed: no trace of it. |
| ![](web-quest-card.png) | The web: completed, the secret card on top (three steps ticked, the optional one open). |
| ![](web-quest-card-after-reload.png) | The web after a reload, the fish eaten: all four ticked. |
| ![](unreal-quest-badge.png) | Unreal: the moment the fried roach comes out of the pan into the hand (the viewport capture leaves the UI out; the notice is in the next picture). |
| ![](unreal-quest-card.png) | Unreal: Vardagsuppdrag with the card on top; the station's notice line above the menu reads "Hemligt uppdrag klart: Fiskelycka! +150" (the editor's own `shot showui`, as test_tasks.py takes it). |
| ![](unreal-quest-card-after-restart.png) | Unreal after a PIE restart: the same card, eat ticked. |

Visible differences: no emoji (🎣, ☑ / ☐, ✓; the Windows UI font has none), `[x]` / `[  ]` instead of the check boxes, no
strike-through and no green card; the badge is the station's notice line rather than the web's badge pop and chime; the
150 points are shown, not added (the Windows game has no score yet, as #2645 keeps the task points for it). The web pictures
show the tasks the web picked at random that day; Unreal shows its own day's selection below the card.
