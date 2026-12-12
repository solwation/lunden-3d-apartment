# #2717: the fridge's issue post-its in the Windows game

Revision: branch `issue-2717` from `de8b73af`. Unreal 5.8.4 Windows editor PIE with `-WithRhi` on `L_Lunden`
(OLW-B-W11); the notes built by `build_todo_notes.py`, the tables written by the launcher's own `TodoBridge` code.

The same published data on both: the web reads `data/todo.json` through `src/todo.js`; the game reads the table the
launcher projects from the same file. The fixtures are the lists of `tools/unreal-engine/todo-contract.json`: `sample`
(the committed `data/todo.sample.json`, 7 issues), `long` (15 issues: 11 notes and "+ 4 till …") and `cleaning` (4 issues
whose titles need cleaning).

| Web (`tests/todo-web.cjs`) | Windows (`tests/test_todo_notes.py`) | List |
| --- | --- | --- |
| `web-fridge-sample.png` | `unreal-fridge-cached.png` (offline start with an earlier copy) | `unreal-list-cached.png` |
| `web-fridge-long.png` | `unreal-fridge-published.png` (published during the visit) | `unreal-list-published.png` |
| `web-fridge-cleaning.png` | `unreal-fridge-updated.png` (the next publication) | |
| | `unreal-fridge-empty.png` (offline start with nothing fetched: no notes) | |

Checks:

- `node tools/unreal-engine/todo-contract.mjs --check`: the web's `cleanTitle`, `byPriority` and the guarded copy of
  `loadTodo` / `buildTodoNotes` on the four fixtures.
- `TodoBridgeTests` (Linux and Windows `dotnet test`, 4 tests): the projection equals the contract note for note
  (number, text, kind, pågår, colour, row, column, offset, tilt, link); fetch → table; a publication during the visit
  replaces the table; offline with the last copy ("Senast hämtade ärenden"); offline without a copy (no table); the
  replace waits while a reader holds the file and never shows half a file (#3046's race, for this bridge).
- `test_todo_notes.py` (PIE, `-WithRhi`, `result.json`): no table → no notes, pick box and use target off, E there opens
  the fridge as before; a table arriving during the visit → the door shows the same notes in the same order with the
  web's tilt; E on the notes → the list with the rows and issue links; a publication while the list is open → list and
  door follow (11 + "+ 4 till …"); a row gives its issue link; Stäng gives the game back (no cursor, S walks); the next
  publication (4 notes at the hinge side); the table gone → the door is empty again.

Differences web ↔ Windows: the list read up close is Windows-only (the web's notes are a teaser without a reading view,
#431). The notes use the game's font instead of the web's handwriting font, three text sizes instead of the web's
measured shrinking, and no paper curl or shadow. The fridge steel is darker in Windows (#2863). Taped drawings are not yet
kept clear of the notes (the web's `posters.js` reserved area; the changelog note's `overNote` is also not ported).
