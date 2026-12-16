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

Unreal: `run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_mess`. Web: `tools/browsertest.sh node
tools/unreal-engine/tests/mess-web.cjs http://localhost:PORT OUT docs/verification/2900/unreal-result.json`.

Visible differences: the web's crumbs and dust are drawn textures (crust-brown and pale bits; a grey bunny with threads),
Unreal draws them from engine material nodes (noise speckles; a soft dark disc), so the crumbs are finer and paler and the
dust has no threads. In this run the dust spot fell on the bathroom's dark tiles, where it is hard to see in both
pictures; the floor crumbs in `unreal-vacuum-before.png` show a floor spot drawn over the 1.7 cm floor finish.
