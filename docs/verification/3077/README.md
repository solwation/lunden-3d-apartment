# #3077 verification: the fight's hearts and the PvP points in Unreal

Unreal: `tools/unreal-engine/tests/test_combat.py` (PIE `-WithRhi`, fixed 20 fps) green (`result.json`), over the game's real
players bridge as `test_nerf_shared.py` drives it (the other player "Webb" and the room's `hit` / `hurt` rows written into
`peers.csv`). Web: the real page (a Playwright capture with `combat.lives = 9`).

- `web-hearts-9.jpg` / `unreal-hearts-hurt.jpg`: a life missing (9 of 10), no weapon in the hand: "❤ 9/10" on both, the
  web's dark rounded line and Unreal's under the HUD compass (the web hangs it under its own compass when that shows; this
  capture's HUD has none, so it sits in the middle).
- `unreal-hearts-fight.jpg`: in the room, the blaster in the hand and Webb armed in front of us: a fight is on, "❤ 10/10".
- `unreal-hearts-offline.jpg`: offline, after a 4.5 m fall on the target's lawn: "❤ 5/10" (#2284's rule, half the lives).
- `result.json` checks: no hearts at full lives offline; a fall shows them; one life back per `HealSeconds` (the test
  sets 1 s for the web's real minute) until full, when they go; armed alone, no hearts; armed foe, hearts; the foe
  unarmed, none; the room's `hit` with award 7 counts `pvpHits` + 1 and `pvpRangePoints` + 2, and Statistik's row reads
  "Träffar på spelare   1  ·  2 avståndspoäng"; the `hurt` counts `penalties.pvpHurt` + 1 and shows "❤ 9/10"; online
  nothing heals locally; the blaster back on its hook, the hearts stay while a life is missing.
- Differences: the yellow "Multiple directional lights …" line is the editor's PIE on-screen message, not part of the
  game; the life on the other player's name plate shows no heart (#3081). Unreal has no score total yet, so the points
  are kept in the statistics slot and not added up (#3252).
- Also green: `build_combat.py --check`, `build_stats.py --check`, `build_player.py --check`, `combat-contract.mjs --check`,
  `stats-contract.mjs --check`.
