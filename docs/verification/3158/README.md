# #3158: the task note's letters and light (Unreal)

Windows checkout `C:\LundenBuilds\codex19-2898`, UE 5.8, off screen (`run-tests.ps1 -WithRhi`).

- `build_task_card_font.py` in the whole editor: `LUNDEN_TASK_CARD_FONT_OK` (F_LundenTaskCard: Selawik Regular/Bold, DejaVu Sans
  Bold as the fallback typeface).
- `build_tasks.py --force` (run-python.ps1): exit 0, Blueprint check `LUNDEN_BLUEPRINTS_CHECKED`.
- `test_tasks.py` (PIE, real E, -WithRhi): 40/40 checks, `unreal-test-result.json`, including the card's text
  (`<Task>✓ Bädda efter vilan · +3</>`, `☑ Vila i en säng`) and its lit material and font. The run used a local, uncommitted
  bypass of the bed-making step, which fails on main for another reason (#3375), and a local camera 42 cm in front of the note
  for `unreal-note-close.png`.

Pictures:
- `web-note.png`: the web (`web-shot.cjs`, headless Chromium in WSL, noon, December), camera 42 cm in front of the note in the open
  cup cabinet. Headless Linux Chromium has no emoji font (📋 shows as a box) and its system-ui is DejaVu Sans, which is wider than
  Windows' Segoe UI that Selawik stands in for.
- `unreal-note-close.png`: Unreal, the same view: 📋, the bold task lines with ✓, ☐ / ☑, the edge, the paper lit by the room.
- `unreal-note-open-cabinet.png`: Unreal, the test's own view of the open cabinet.
