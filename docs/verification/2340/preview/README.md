# #2340: the preview of the sheet in the hand

`windows-preview.png`: Windows, UE 5.8 PIE. The sheet in the hand is in front; the faint copy with tape corners on the
wall behind it is where E tapes it up.

`test_drawing_preview` (run with `-WithRhi`) passed: preview 9 mm off the wall with the held picture, hidden at the
desk and after taping, a full wall says the web's text twice over 3 s, and the earlier spot rules (top bunk, wall
outline, full wall) hold. The launcher harness (`DrawingCloudTests`, which runs `test_drawings` against a loopback
Worker) was not run: Windows App Control blocked the unsigned test DLL.
