# #3066 verification: the harpoon gun in Unreal

Unreal: `tools/unreal-engine/tests/test_harpoon.py` (PIE `-WithRhi`, fixed 20 fps, 13:00 with the sky's clock stopped)
green (`result.json`). Web: the real page (a Playwright capture: the box's lid toggled open, the gun taken, one shot with
`Harpoon.shoot` stepped until the spear is as far from the eye as in the Unreal picture) from the Unreal pictures' eyes.
Left web, right Unreal.

- `pair3066-box-open.jpg`: the cushion box on Höje å's south shore with its lid up, eye (-219.63, -4.16, 232.94) m: the gun
  lies in it on its side on both, its muzzle and spear point through the box's end (a web bug, #3250, carried over).
- `pair3066-held.jpg`: the gun taken, held over the box towards the river, the hand round its grip.
- `pair3066-shot.jpg`: the spear 6.5 m out on its line, a moment after the click.
- `unreal3066-box-shut.jpg`: the shut box (the gun hidden and out of reach until the lid is opened).
- Differences: the dark board with a figure in the web pictures is an overlay of the capture, not in the scene; the Unreal
  line is a 1.5 mm cylinder where the web draws a 1 px line; the ducks and the player's own foot (#2669) are where the
  game has them at that moment.
- `result.json` `play`: `shut` (gun hidden, grab box off), `open` (E on the lid: shown, grab box on), `shot` (a second shot
  refused while out, the line shown, flight 2516 → 2382 cm/s in the water, stuck in the river bed under the water line,
  reeled back and docked, the line hidden), `strike` (a course put through a river fish from 2 m before it: struck, the
  fish hidden in the river and shown on the spear), `landed` (a kept catch at the feet, `Catches` + 1, "Du harpunerade en
  öring, 31 cm! Den ligger vid dina fötter."), `put back` (E at its home), `shut again` (E on the lid: hidden again).
- Also green: `node --test tools/unreal-engine/tests/harpoon-contract.test.mjs` (the contract current), `build_harpoon.py`
  twice (the second a rebuild in place, exit 0) and `--check`, `build_river_fishing.py` (`KeepLaid`), `build_hand.py` and
  `--check`, `check-export.mjs` on the export, and `tests/test_bow.py` again on the rebuilt hand (#3065).
