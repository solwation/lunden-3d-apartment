# #2888: the task note in the cup cabinet, the tips button and hidden tasks (Unreal)

Windows checkout `C:\LundenBuilds\opus-20261206-2635`, UE 5.8, off screen (`run-tests.ps1 -WithRhi` = `-RenderOffScreen`).

- `build_tasks.py --force`, then `--check`: `LUNDEN_TASKS_OK 7 tasks 4 signals beds 4 d06899ae0178ad46`.
- `build_task_note.py`, then `--check`: the note at (522.22, 132.92, 189.0) cm, roll 2.29°, on "Coffee cupboard door";
  `build_coffee.py` afterwards: `LUNDEN_COFFEE_BUILD_OK (unchanged)` (its stamp knows the level with the note).
- `test_tasks.py` (PIE, real E): 32/32 checks, `unreal-test-result.json`. Section 5 is #2888.

Pictures:
- `unreal-note-open-cabinet.png`: the open cup cabinet with the note on the door's inside (the day's set, one done).
- `unreal-note-window.png`: real E on the note opened Vardagsuppdrag over the game, Tips På, the hints shown.
- `unreal-note-tips-off.png`: after the button, Tips Av, no hints.

No web picture was taken: the web's note and panel are unchanged by this work (#2645's `web-*.png` show the panel).
