# #2340: acceptance run

Windows UE 5.8 (stock editor, PIE), tree of `35ae8bc48` plus the cue return committed with this file. Local loopback
Worker only (`cloudflare/dev.mjs`), synthetic drawings, never production.

Windows App Control blocks the `Launcher.Tests` DLL on this PC, so the launcher's real `DrawingBridge` ran in a
temporary Linux host and served the Windows game through its folder (`-LundenDrawingsBridge`).

- `test_drawings` (`-WithRhi`) passed twice: draw at the desk, tape up, move, take down and throw away, fridge and
  freezer doors, desk paper replaced, PIE restart with the drawings still up.
- After the editor had exited and the bridge was closed, the Worker still listed the player's drawings, and a fresh
  web browser read the player's moved drawing at the same place (`web-reads-native-drawing.png`, `web-readback.json`,
  `tools/drawingreadback2637browser.cjs`).
- `DrawingCloudTests` 4/4 on Linux (launcher protocol, restart, offline queue).

Not tested: an installed (packaged) Windows build, and the public Worker.
