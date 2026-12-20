# #3129 verification: the home's deductions off the score total in Unreal

Unreal: `tools/unreal-engine/tests/test_score_penalties.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`). Web: the
real page (a Playwright capture: the score contract's fixture counters in `stats`, then the fridge lid's own
`onAlarm(false)`, main.js's hook, which calls `penalize('fridgeOpen')`).

- `web-fridge-open-minus.jpg` / `unreal-fridge-open-minus.jpg`: the fridge's door alarm starting: "−5 Kylen stod öppen"
  next to the score on both (the web's badge top left; Unreal's line top left under the FPS line, "Poäng 95  −5 Kylen
  stod öppen"). The Unreal view is wherever the test stood the player; the line is what the picture shows.
- `result.json` checks, each through the feature's own tick: the fridge door open as its alarm clock passes
  `FRIDGE_ALARM.after` takes 5 (`penalties.fridgeOpen`); open twice as long, 2 more (`fridgeLonger`); shut, nothing
  more; the freezer likewise 5 with "Frysen stod öppen" (`freezerOpen`); the chicken burning on the tray in the shut
  oven takes 3 ("Bränt!") once; the fish finger burning on the tray takes 3 and counts `burnt` (the medal's counter);
  a caught fish burning on the lit courtyard grill takes 3 and says "Fisken blev bränd"; the indoor cat's
  `PenalizeScore('catShot:dart')` takes 5 ("Stackars katten!").
- Also green: `score-contract.mjs --check`, `stats-contract.mjs --check`, `build_hand.py --check`, `build_player.py
  --check`, `build_ui.py --check`, and `test_oven.py` again (the oven's tick now checks the burn).
- Not tested in PIE: the dart actually hitting the cat (`HurtStep` → `Hurt`, unchanged since #2938, now ending in
  `PenalizeScore`) and the fish finger burning in the pan (the same check as on the tray, in the pan's branch).
- Differences: the yellow "Multiple directional lights …" line is the editor's PIE message, not the game's. The web's
  badge also holds the weather, temperature and level cells; Unreal shows the score alone (other features).
