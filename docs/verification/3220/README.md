# #3220: the light spot on the living-room TV's foot (Unreal)

- The spot was not light: it was the held TV remote's put-down ghost (`M_LundenPlaceGhost`, unlit white at 0.35) on the
  foot plate under the crosshair. #3013's capture held the remote only in its "on" view, so it seemed to follow the
  power. Hiding the Ambilight spots, the screen or their specular left it in place; hiding the ghost removed it.
- `foot-before-after.jpg`: the foot plate under the screen with the remote aimed at the set, before (the white
  ghost) and after (no ghost, as the web's `remoteAim`). `unreal-tv-on-remote-aimed.jpg`: the whole view after.
- `test_tv_signals.py` (PIE with RHI, OLW-B-W11, real time) passed with two new checks: no ghost while the remote aims at
  the TV, and the ghost back when aiming at the floor. At the default fixed 20 fps an older check fails (#3266).
