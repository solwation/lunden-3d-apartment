# #2340: drawings kept on the launcher's disk

The web keeps taped drawings in IndexedDB and unsent changes in localStorage. The Windows launcher now does the same
under `Drawings/Local/` in its user data: `DrawingLocal` holds an outbox of unanswered changes and a mirror of the walls
and the desk sheet.

- `web-offline-kept-drawing.png`: a synthetic drawing put with no Worker running, the bridge closed, then a new bridge
  and a local Worker. A fresh browser reads it (`tools/drawingreadback2637browser.cjs`, same place, 18 156 ink pixels).
- `windows-taped-drawing.png`: the Windows player's own taped sheet at the same wall spot (rendered PIE run of
  `test_drawings` through the new bridge).

Checks (local loopback Worker only, never production):

- `DrawingCloudTests`, 4 of 4 on Windows with `LUNDEN_TEST_DRAWINGS_EDITOR` (stock UE 5.8 PIE with restarts) and on Linux.
  `DrawingsStayOnTheWallsAndUnsentChangesGoOutAtTheNextStart` covers: changes written as the launcher closes, the walls
  and the sheet shown after a restart with no Worker, a move behind the unsent put, delivery in order at the next start,
  and a delete with no Worker (also with `--offline`).

Not tested: a game restart with the Worker away inside Unreal (the bridge's snapshot is covered by the launcher test,
the game's reading of it by `test_drawings`), and an installed release build.
