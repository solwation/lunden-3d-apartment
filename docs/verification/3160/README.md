# #3160 verification: the medal bonus in Unreal's score

Unreal: `tools/unreal-engine/tests/test_score.py` (PIE `-WithRhi`) green, step 7 (`result.json`, `medal_*` checks).

- `unreal-medal-bonus.jpg` / `unreal-medal-bonus-zoom.jpg`: Klumpeduns (`falls`) reaches level 1 while playing: the spinning
  medal reads "NIVÅ 1", the name and the web's `.medal-bonus` line "+10 poäng" (bold, #ffd75e); the score total top left
  includes the 10 points.
- `result.json` checks: the level reached live pays `bonusFor(1)` = 10 once into `medalPoints` and the raw score
  (`medal_live_pays_once`) and the queued medal carries it; two more bumps of the same counter pay nothing
  (`medal_no_double_pay`; every `Bump` reads the saved slot again, so this is the state after a reload); a jump of two
  Kattspårare levels pays 500 + 1000 = 1500 (`medal_two_levels_pay_both`); a level 2 from the server (`TakeMedals`) pays
  nothing and does not spin, reaching it locally pays nothing, and level 3 pays only its own 23
  (`medal_server_level_never_pays`). Step 5's daily ceilings now leave out the duck medal's bonus the feeds reach.
- Also green: `node tools/unreal-engine/stats-contract.mjs --check`, `score-contract.mjs --check`, `build_stats.py` rebuild.
- Differences: the disc shows the level's number, not the medal's emoji (documented, #2877); the picture is taken mid-spin
  (the disc edge-on). The yellow "Multiple directional lights …" line is the editor's PIE message, not the game's.
