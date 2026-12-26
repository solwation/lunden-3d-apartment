# #3055 Unreal: the task cards' symbols, strike-through, green cards and the badges

Unreal's Vardagsuppdrag window now draws the web's `#task-note .task-card`s (`build_tasks.py` `Cards` / `ShowCard<n>`):
☑ / ☐ before each goal (pictures: the UI fonts have no such glyphs), a reached goal struck through and faded, a done card
green with "✓ Utfört", the tip on its yellow strip with 💡, and the completed fishing quest's card on top with 🎣. A finished
task says the web's `awardTask` badge "Uppdrag klart: title · +points" (and "Alla uppdrag avklarade · +15" for the day) with
the pling; the fishing quest's "Hemligt uppdrag klart: Fiskelycka! +150" moved from the station's notice line to the same
badge line with the web's pling at 1.4. The badge line has the web's `#badges` look. The points count on the score line
("Poäng 17 +15", "Poäng 165 +150").

## Checks

- **PIE** `tests/test_tasks.py` (-WithRhi, L_Lunden, isolated profiles), on top of its #2645 / #2652 / #2888 checks:
  the makeBed card after a real rest (☑ "Vila i en säng" struck and faded, ☐ "Bädda en säng efteråt", not green, the tip),
  the badge words once per task and the bonus once, all three done cards green with ✓ Utfört and every goal struck.
  [tasks-result.json](tasks-result.json): no problems.
- **PIE** `tests/test_fish_quest.py` (-WithRhi): the quest's badge on the tasks' badge line (not the station's line),
  `QuestPlings` 1 with `SW_LundenQuestPling`, the quest card on top: 🎣, green, ✓ Utfört, three steps struck, the optional
  one open; all 30 checks pass. [fish-quest-result.json](fish-quest-result.json)
- **Sync** `sync-import.ps1` on the change: 47 of 47 final checks; `node --test tools/unreal-engine/tests/graph-literals.test.mjs`.
- **Web** `tests/task-cards-web.cjs` (Windows node with Chrome, offline; the same set makeBed, washDish, snackClean):
  [web-summary.json](web-summary.json).

| Web | Unreal | What it shows |
|---|---|---|
| ![](web-cards-rest.png) | ![](unreal-cards-rest.png) | After the rest: ☑ struck through, ☐ open, the tips with 💡. |
| ![](web-cards-done.png) | ![](unreal-cards-done.png) | All three done: green cards, ✓ Utfört, every goal struck. |
| ![](web-badge-task.png) | ![](unreal-badge-task.png) | The badge when the bed is made, and +15 on the score line. |
| ![](web-badge-all.png) | — | The web's badges for the last two tasks and the day's bonus (Unreal's are checked in `Said`). |
| ![](web-cards-quest.png) | ![](unreal-cards-quest.png) | The fishing quest's card on top: 🎣, green, three steps struck, the optional one open. |
| ![](web-badge-quest.png) | ![](unreal-badge-quest.png) | The quest's badge, +150 on the score line. |

## Remaining visible differences

Lines in the collector #3097: the badge line has no emoji (📋, 🎣: one text line on the shared badge) and no pop
animation; the window is drawn at the editor viewport's UI scale with the engine font (the web uses Segoe Print on a
larger, tilted paper and a 📋 before the title); the Unreal window shows the day's three tasks in a scroll box where the
web's paper grows; the note on the cup cabinet door still writes `[x]` / `[  ]` (the web draws ☑ / ☐ there).
