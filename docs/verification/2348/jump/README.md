# #2348: the jump pose

Web side: `capture-avatar-held.cjs ... jump-up,jump-fall` (`avatar-held.html`). Unreal side: `test_peer_jump.py`
(another player through the production receiver at five positions per second, rendered PIE). The camera angles are only
roughly the web's.

- `*-jump-up`: on the way up, the legs tucked and the arms out.
- `*-jump-fall`: late in a 5 m fall, the arms flailing.
