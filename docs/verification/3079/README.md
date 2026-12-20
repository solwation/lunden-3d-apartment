# #3079 verification: the wand, the saber, the bow, the ball and the rifle in shared fights (Unreal)

Launcher: `dotnet test unreal/Launcher.Tests --filter "FullyQualifiedName~PlayerBridgeTests|FullyQualifiedName~SharedRoom|FullyQualifiedName~PeerHeld"`
92/92, among them `WeaponShotsUseTheWebWire` and `WeaponRoundWithAWebPlayerThroughTheLocalWorker` (a web player from
`tools/unreal-engine/tests/nerf-web-client.mjs` through a local `cloudflare/dev.mjs` on loopback): for each of the five weapons
both arm (`h` both ways, the life on the name tag), our shot with `to` is drawn by the web player with the weapon and takes a
life, our `hit` row carries the weapon and the room's award, and the web player's shot with that weapon reaches us as an `a`
row with the weapon and a hurt (`launcher-live.log`).

Unreal: `tools/unreal-engine/tests/test_weapons_shared.py` (PIE `-WithRhi`, fixed 20 fps) green (`weapons-shared-result.json`),
over the game's real players bridge as `test_nerf_shared.py` drives it. Web: the real page (`weapons-shared-web.cjs`, Windows
Chrome), the Unreal player sent into `Ghosts.message` with each weapon and the launcher's rounding of the shot the PIE test sent
passed to `combat.remote` (`web-weapons-shared.json`).

- `unreal-sees-web-wand.jpg` / `web-sees-unreal-wand-armed.jpg`: both hold a wand; the other player's figure holds the pink wand
  with its star.
- `unreal-wand-at-web.jpg`: a real E took wand 0 (`HeldState` "wand") and a real click waved it at the figure: one
  `shared a wand … p-web`; waved past it, the shot went without `to`.
- `unreal-sees-web-saber.jpg` / `web-sees-unreal-saber-shot.jpg`: the saber (hilt and lit blade) 1.7 m away; the web's ghost
  swings it on the Unreal player's saber shot. `unreal-sees-web-saber-cut.jpg`: the room's saber row sweeps the figure's saber.
- `unreal-sees-web-bow.jpg` / `web-sees-unreal-bow-armed.jpg`: the bow upright in the hand. `unreal-sees-web-arrow.jpg`: the
  other player's arrow from the bow's pool (it scores nothing on the target).
- `unreal-sees-web-ball.jpg` / `web-sees-unreal-ball-armed.jpg`, `web-sees-unreal-ball-shot.jpg`: the orange ball in the hand and
  a thrown one in the air.
- `unreal-sees-web-rifle.jpg` / `web-sees-unreal-rifle-armed.jpg`: the AK-47 held out.
- `unreal-sees-web-wand-streak.jpg`: the other player's wand shot: the violet streak to the wall with sparkles.
- `unreal-hit-receipt-wand.jpg`: the room's `hit` with the wand: "Träff!" and 5 points, no `sfx.playerHit` (the blaster's only).
- `web-hurt-by-unreal-wand.jpg`: the web player hurt by the Unreal player's wand: the red flash and "❤ 9/10".
- `weapons-shared-result.json` checks: the saber's swing, the rifle's shot along `LastDir`, the basketball's throw and the bow's
  loose each send one shot of their weapon with `to`; a free throw sends nothing; each figure prop shows alone; the streaks,
  arrow, ball and cut are drawn and gone after `COMBAT.shotLife`; a hurt; the wand hung back, `HeldState` "".
- Differences: the two pictures stand at the same place in the game's coordinates but the web page runs its own December
  (snow) and Unreal's test sky is clear and dry; the Unreal camera's wider view and the editor's PIE lines are not the game.
  The figure props are simplified boxes, tubes and spheres of the web's ghost props; the web's saber picture is taken from the
  far spot. The saber's, rifle's and ball's own shots are driven through their counters in the test (a real click reaches them
  the same way, `test_saber.py`, `test_rifle.py`, `test_basketball.py`); the bow through `BowLoose`.
- Also green: `build_network_peers.py`, `build_network.py`, `build_network_shared.py`, `build_nerf.py`, `build_hand.py` and
  `build_combat.py` with `--check`, `export-nerf.mjs --check`.
