# #2348: reaching for doors and things

- `web-held-reach-handle.png`, `web-held-reach-low.png`: the web's `reachPose` at full weight
  (`capture-avatar-held.cjs`, shots `reach-handle` / `reach-low`), from the figure's right.
- `unreal-reach-handle.png`, `unreal-reach-low.png`: the same targets for another player in PIE
  (`test_peer_reach.py`, passed; `-WithRhi -FixedFps 20`), also checked: rest afterwards, the other hand when holding a
  cup, none while seated or out of range, a door and a thing looked up by their wire ids.

Not tested: two real game clients (the launcher's "rc" row is covered by its unit test only).
Deviations: the Unreal arm is shorter, so the wrist stops about 12 cm short of a target at full stretch.
