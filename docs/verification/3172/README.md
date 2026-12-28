# #3172 verification: the frozen-meal boxes open, rustle and chew in Unreal

Unreal: `tools/unreal-engine/tests/test_frozen_meals.py` (PIE `-WithRhi`) green (`result.json`).

- `unreal-billys-box-open.jpg` / `unreal-billys-box-open-zoom.jpg`: the Billys box out of the freezer, on the worktop beside
  the microwave: its lid stands up at the back (the web's `hinge.rotation.z = -1.9`) and its three pizzas lie stacked in it,
  wrapped and frosty, the top one above the rim as in the web's `box()`.
- `result.json` checks (#3172 lines): out of the freezer the Billys box is open with its three pizzas attached in it, their
  films shown and their grab boxes off, while the Gorby's box in the freezer stays shut (`BoxOpen`, the hinges' turns);
  taking one rustles once and leaves the other two in the box; the pizza's name is "den inplastade pizzan", then
  "den frysta pizzan" unwrapped, then "den varma pizzan" after 60 display seconds; each of the four bites chews once.
  The earlier checks of the flow (#2933) stay green.
- Also green: `node tools/unreal-engine/frozen-box-contract.mjs --check`, `build_frozen_meals.py`.
- Sounds: the rustle and the chew are the waves already baked from `src/audio.js` `sfx.rustle` (`waste_audio.py`) and
  `sfx.chew` (`hob_audio.py`); the test counts each play (`Rustles`, `Chews`), no recording.
- Differences: the ice cream box opens its lid but shows no miniature cones (not exported); no held piece's name is on
  screen (Unreal's HUD shows no prompt for E's simple actions, #3154).
