# #2640: the microwave in Unreal (first slice)

The first slice of the ready-meal chain of G13 (#2341): L1007's microwave with its door, panel, time button, display and a
plate on the turntable, with the ordinary E binding. The frozen meals (Billys and Gorby's out of the freezer, heated,
eaten and kept) are #2933; the hum, ding, lamp and turning plate are #2934. How it works:
[unreal.md](../../development/unreal.md#microwave-2640).

## Checks

- `node tools/unreal-engine/check-export.mjs --dir <export>`: current, 37 files, 10,754 nodes, 408 sources. No GLB
  changed (every GLB is byte-identical to the previous export of `b36f9ccd`); `measurements.json` gains the microwave's
  storage row and `interaction.microwave`.
- `sync-import.ps1 -ImportOnly -Zones l1007`, then `build_interaction.py`, `build_microwave.py`, `build_hand.py` and
  `compose_world.py`, all exit 0; then `build_hand.py --check` and `compose_world.py --check` after the display's dark face.
- `test_microwave` (PIE on `L_Lunden`, `-RenderOffScreen`, real E presses, a temporary save profile): 26 of 26 checks
  pass, see [result.json](result.json): the refusals "Ställ in en tallrik först", "Stäng luckan först",
  "Strömmen är borta", "Stoppa mikron först" and "Mikron är igång"; the door opened and shut with E; a plate from its
  cupboard onto the turntable; the presets 1:30, 2:00, 0:30, 1:00; the countdown; pause with the door open; stop on the
  panel and by a power cut; "End" at 0:00, cleared by the opened door; after a restart off at 1:00 with the plate still
  inside.
- Web half: `tests/microwave-web.cjs` from the same camera ([web-summary.json](web-summary.json)).

Not checked: whether the door's open state survives a restart (it was shut when the test left the game; the web keeps
the microwave door as an openable). No sound is played by the microwave itself (#2934).

## Pictures

From x 4.0 m on the turntable's line, facing east, 12° down, 21 June 14:00.

![30 s running, web and Unreal](running-web-unreal.jpg)

![Finished, "End", web and Unreal](end-web-unreal.jpg)

![The plate on the turntable with the door open, Unreal](open-plate-unreal.jpg)

![After a restart: off at 1:00, the plate still inside, Unreal](after-restart-unreal.jpg)
