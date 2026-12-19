# #3036 verification: another swimmer's stroke, crawl tempo and diving mask in Unreal

Unreal (`tests/test_peer_swim_stroke.py`, PIE `-WithRhi`, `-FixedFps 20`, stock `L_Lunden`, 14:00 in June) sees a
web-like swimmer arrive through `BPC_LundenNetworkPeers.ApplyPeers`. The web (`tests/peer-swim-web.cjs`,
`SHOTS=swim,stroke,dive`, Windows Chrome) sees the Unreal player through `src/ghosts.js`.
`unreal-result.json` holds every check and sample.

| | Web | Unreal |
|---|---|---|
| One stroke with the jump button, about 0.25 s in | `web-sees-unreal-stroke.jpg` | `unreal-sees-web-stroke.jpg` |
| Close-up of the stroke (web left, Unreal right) | `stroke-closeup-web-unreal.jpg` | |
| Diving with the mask | `web-sees-unreal-diving.jpg`, `web-mask-closeup.jpg` | `unreal-sees-web-diving.jpg` |

Checks (all passed):
- **Crawl tempo:** the crawl clock runs at 1.000 at `SWIM.speed`, at 0.600 at 40 cm/s (the clamp) and at 1.222 at 110 cm/s
  (110 / 90). No stroke is seen in any of them.
- **One web stroke:** a row whose speed through the water jumps to 340 cm/s starts the stroke. 0.25 s in, `KickT` is 0.25,
  `KickAmt` is 1, and the avatar has the same values. A second jump inside the pause does not restart it (0.45 s on). The
  stroke ends after 0.7 s (`KickAmt` 0).
- **Mask:** while diving, the mask is shown, hangs on the look's `head` bone (0 cm from the socket) and goes at the
  surface. A stroke under the water also works (`KickAmt` 1).
- **Our own stroke as others see it:** after Space, our pawn's speed through the water, sampled at the room's 6 rows a
  second, reads 0, 122, 124, 79, 34 cm/s. That passes the web's threshold of over 115 cm/s with a jump of more than
  45 cm/s. Floating still reads 0.

Known difference: the stroke's arms (#3228). On the web the hands sweep out to the sides, 98–106 cm apart. In Unreal
they come together in front of the chest, 11 cm apart. The crawl is also narrower (34 cm against 50 cm). The cause is the
Web-to-Mannequin retarget the swim clips share since #2707. It is not caused by this change.

Not tested: our own stroke against a live web page (`cloudflare/dev.mjs`). It is checked only against the web's rule on
the pawn's motion.
