# #2900 verification: crumbs, dust and the stick vacuum in Unreal

- `unreal-crumbs-worktop.png` / `web-crumbs-worktop.png`: two crumbs added 8 cm apart on the kitchen worktop beside the
  sink, merged into one spot of amount 0.5 (eye 60 cm west, 60 cm south and 70 cm above it).
- `unreal-dust-floor.png` / `web-dust-floor.png`: a dust spot thrown by the real Tick on the entry level (eye 5 cm east and
  south, 1.2 m above it). The web picture puts the same spots (from `unreal-result.json`) into the web's `Mess`.
- `unreal-vacuum-before.png` / `unreal-vacuum-after.png`: the running vacuum in the hand, its head on the floor, before and
  after walking with W over a floor crumb spot 70 cm ahead (seen from the side, 1.1 m away and 0.9 m up). No web picture:
  the web's held vacuum is drawn in the player's own view only.
- `unreal-result.json`: `test_mess.py` (PIE on L_Lunden, `-RenderOffScreen`), every check passed: no mess at the start,
  dust appears over time and grows, two close crumbs merge, saved at once, E takes the vacuum from its dock, a click
  starts it, the head rests on the floor, walking over the crumbs sucks them up (`Vacuumed`), the worktop crumbs stay, a
  click stops it, the spots are the same after a restart and the coffee value survives the writes.

Charging LED, slurp bits and the clean room (second slice):

- `unreal-led-dock.png` / `web-led-dock.png`: the docked vacuum's blue charging LED (eye 35 cm west, 55 cm north and
  10 cm over the LED, looking 15 cm under it; the web picture from `mess-web.cjs` with the same `led` point).
- `unreal-slurp-bits.png`: the slurp bits round the running vacuum's head, seen from 65 cm above it (for the picture the
  bits are held for a moment; in play they live 0.20-0.32 s). No web picture: the web's bits live too briefly for its
  still capture.
- `unreal-result-look.json`: the same `test_mess.py` with the new checks: the LED is lit at its dock and out once taken,
  a crumb without a room takes the nearest candidate's room (here Klk), the suck-up bursts the bits, and sucking up the
  last spot of a room (Hall) says "Rent i hallen!" on the badge line.

Dust bin, meter, emptying and walls (third slice):

- `unreal-result-dust.json`: the same `test_mess.py` (33 checks) with the new ones: the dust bin holds what the vacuum
  took and the HUD meter shows it while the vacuum is in the hand; a nearly full bin takes only its room from a 0.5
  crumb (0.3 stays) and says "Dammbehållaren är full" once; the meter turns full; `Crosses` sees the longest entry-level
  wall between its sides and not along one side; a crumb across it is left (`WallSkips`) and the cloth's take (no wall
  rule) takes it; at the sink Matavfall refuses the dust ("Damm ska slängas i restavfall"), Restavfall takes it (+1,
  "Dammsugaren tömd") and an empty vacuum is refused ("Dammsugaren är redan tom"). No picture: the meter is HUD, which
  the test's scene capture does not draw (an attempt to put the widget on a world-space panel gave no usable image).

Vacuum statistics:

- `unreal-vacuum-statistics.png` shows the regular Statistics menu after restarting PIE, with "Dammsugit 1.4 m²".
- `unreal-result-statistics.json` records all 43 checks from the RHI `test_mess.py` run (`-FixedFps 20`). It covers the nozzle's motion while the motor runs,
  including with a full bin, the 3 m/s cap and vertical motion, the room counter and the saved whole and fractional m².
  The source contract checks the web's `Dammsugit` row, and the Mess builder checks the sweep and room rules.

The cat and the running vacuum:

- `unreal-vacuum-cat.png` shows the cat after moving away from the nozzle during the normal E and left-click test.
- `unreal-result-cat.json` records all 51 checks from the rendered `test_mess.py` run at 20 fixed fps. The cat stays with
  the motor off, out of horizontal or vertical range, or behind a wall. In range on the same side of the wall, it leaves
  at 1.5 times its ordinary adult speed and triggers one meow with the loaded sound wave and a positive pitch. The run
  used `-nosound`.

Vacuum motor pitch:

- `unreal-vacuum-motor.wav` contains the two active channels of the Windows PIE mixer recording at 48 kHz.
  `unreal-vacuum-motor.png` plots the right channel. Teal marks ordinary left clicks and amber marks direct calls
  through the production sound graph. Markers show when input was dispatched, with the audible response following.
- `unreal-result-motor.json` records 61 checks from `run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_mess`.
  E takes the vacuum from its dock. Left clicks start, stop and restart it. In this run the restart came 265 ms after
  the stop while the previous voice was still playing. A direct graph check also stops and restarts in one frame,
  confirms the new voice outlives the old one, and stops a separate voice during its attack.
- The web recipe sets 160 Hz for onset, 580 Hz for steady running, and 80 Hz for the end of release, with 350 ms
  pitch ramps. In the Unreal recording, example readings along the first rise are about 211, 287 and 399 Hz.
  The steady note measures 579.9 Hz and example readings along the first fall are about 375, 225 and 139 Hz.

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_mess`. Web: `tools/browsertest.sh node
tools/unreal-engine/tests/mess-web.cjs http://localhost:PORT OUT docs/verification/2900/unreal-result.json`.

Visible differences: the web's crumbs and dust are drawn textures (crust-brown and pale bits; a grey bunny with threads),
Unreal draws them from engine material nodes (noise speckles; a soft dark disc), so the crumbs are finer and paler and the
dust has no threads. In this run the dust spot fell on the bathroom's dark tiles, where it is hard to see in both
pictures; the floor crumbs in `unreal-vacuum-before.png` show a floor spot drawn over the 1.7 cm floor finish.
