# #3252 verification: the score total in Unreal

Unreal: `tools/unreal-engine/tests/test_score.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`). Web: the real page
(a Playwright capture with the same counters in `stats` and the same target score, then one `bump('pvpHits')`).

- `web-score-plus.jpg` / `unreal-score-plus.jpg`: the score contract's fixture counters (steps, stairs, doors with two
  distinct doors, taps, washing up, coffee, sitting, lying, the turbo, the wands' magic, cucumber slices, sandwiches, hand
  washing, a clean room, greetings, two hits on players with 3 range points) and a target day score of 4, then one more hit
  on a player: 138 and "+5" on both (the web's badge top left, whose "+5" pop covers the value while it shows; its text
  reads "Poäng 138+5"; Unreal's line top left under the FPS line, "Poäng 138  +5").
- `unreal-score-minus.jpg`: `Penalize('pvpHurt')` (hit in a fight): "Poäng 136 −2 Träffad!".
- `result.json` checks: `RawScore` 133.14 and `TotalScore` 133 equal the web's own `rawScore` / `totalScore` for the
  fixture (`score-contract.json`, 141.64 with the web's 12.5 target score, here with the 4.0 the Nerf's own `CreditTarget`
  wrote to `SG_LundenNerfTarget`); the line "Poäng 133"; a hit adds 5 and shows "+5"; the penalty takes 2 (`penalties.pvpHurt`
  1, `penaltyPoints` 2); `BumpThing` on one door twice and another once counts 3 uses and 2 distinct doors.
- Also green: `test_combat.py` again (the fight's hurt now goes through `Penalize`), `score-contract.mjs --check`,
  `stats-contract.mjs --check`, `build_stats.py --check`, `build_combat.py --check`.
- Differences: the yellow "Multiple directional lights …" line is the editor's PIE message, not the game's. The web's
  badge also holds the weather, temperature and level cells; Unreal shows the score alone (those cells are other features).
