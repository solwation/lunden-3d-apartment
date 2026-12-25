# #2348: lying down, getting up and sleep (Windows)

- `web-held-sleep-*.png`: the web figure at the sequence's stations (sitting, legs up, lying) and turned on its side
  (`capture-avatar-held.cjs`).
- `unreal-sleep-*.png`: another player in PIE at the river at the same stations (`test_peer_sleep.py`; the bed is a
  point over the grass).
- `unreal-lie-bed.png`: another player lying in the L1007 bed, with the corrected `AS_LundenLie` (`test_avatar_lie.py`).

Checks: `test_peer_sleep` (the sequence both ways, eyes, breath, the turn on the side), `test_avatar_lie` (bed, mirror,
peer), `test_avatar_rig`, `avatar-sleep.mjs --check`. Not tried: two real game clients; the mirror's sequence is only
checked for being under way, not by picture.
