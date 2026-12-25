# #2348: the phone while typing or away

- `web-held-phone.png`: the web figure with the typing pose (`capture-avatar-held.cjs`, shot `phone`).
- `unreal-phone-typing.png`, `unreal-phone-screen.png` (over the shoulder), `unreal-phone-night.png` (the screen's
  light on the face): another player in PIE, `test_peer_phone.py` (passed; `-WithRhi -FixedFps 20`).

Not tested: two real game clients, the launcher's "ty" row against a real room from the game, sitting with the phone.
Deviations: a real small light instead of the web's shader glow (much fainter on clothes in daylight); no flat grip;
the web mirror's "…" bubble over the own figure is not ported.
