# #3265: the BIO in PIE again

- `unreal-bio-players.jpg`: `test_player_react.py` (PIE with RHI, OLW-B-W11, fixed 20 fps) in the BIO's central aisle:
  Sarah cries, Anna laughs, Olof B screams. The player stands on the BIO floor (`in_bio` ok) and every check passed.
- Cause: the checkout's `Level_kvarteret_interaction` had been rebuilt by a standalone `build_interaction.py`, which
  drops every later builder's actors (the clubhouse floor, `BP_LundenCinema`). Re-running the builders after it in
  `sync-import.ps1`'s order restored them. `build_interaction.py` now warns `LUNDEN_INTERACTION_RERUN`, and the test
  stops at once when no `cinema:2677` actor is in the game world.
