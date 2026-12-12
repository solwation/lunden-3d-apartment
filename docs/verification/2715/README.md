# #2715: shared Nerf between players (Unreal)

## Receipt

- Source: branch `issue-2715` on `51a61d666` (see the commits that add this file). Web page, Worker and contract
  come from the same revision.
- Unreal: UE `5.8.4-58902052+++UE5+Release-5.8` (`nerf-shared-result.json` `engine`). Built in the Windows clone
  `L2671-1209` with `build_network.py`, `build_network_peers.py` and `build_nerf.py`
  (`LUNDEN_NERF_OK parts=26 blasters=3`). Tested on the ordinary `L_Lunden` map in PIE with `-WithRhi`.
- Launcher: `unreal/Launcher` net10.0 Debug, run in WSL.
- Isolated test world: a local `cloudflare/dev.mjs` on a free loopback port, started and stopped by the test. The
  production Worker was never contacted.
- Web: the real game page, served locally, in headless Chromium (swiftshader). It is set to 13:00 on
  2026-12-12, clear weather.

## A round with two ordinary clients (launcher + web player, local Worker)

`unreal/Launcher.Tests/NerfSharedTests.cs` `NerfRoundWithAWebPlayerThroughTheLocalWorker` passed. Its log is
[launcher-live.log](launcher-live.log). Two clients play the round:

- The launcher's real `PlayerBridge` (`PlayerRoom` + `SharedRoom`) is fed the game's frames.
- A web player, `tools/unreal-engine/tests/nerf-web-client.mjs`, uses the web's own wire rules.

The round:

1. **Both arm.** The web sees `h: 'nerf'` from the game. The game's "i" row for the web player is `nerf`, and its tag
   shows `❤ 10` (it shows lives only while both players are armed).
2. **Our dart hits the web player.** The web gets our `a` (drawn) and a `hurt` by us down to 9 lives. We get the room's
   `hit` row `9 0 5 0`: 5 points, the same as `pvpHitPoints` at that distance. The web player's tag shows `❤ 9`.
3. **A miss.** The web draws it and no hurt follows.
4. **The web's dart hits us.** We get its `a` row in Unreal cm (`-450 150 140`, speed 30) and a `hurt`, and our lives
   drop to 9. The web's award equals `pvpHitPoints`.
5. **Away and back** through the launcher's away token (`CLOSE.away`). We return with the same id and 9 lives,
   still armed. The web player is still at 9 and armed.
6. **Unarmed.** The web sees `h: ''`, and the web player's tag shows no life.
7. **Message budget.** The busiest second carried 3 messages; the room's limit is 6.

`NerfShotsUseTheWebWire` checks the rounding against `combat.js`: `o` to cm, `d` to thousandths, `to` only on a hit.
It also checks the rows the game reads (`a` in Unreal axes; `hit to l dead points head`) and rejects bad input.
In total, 177 of 177 launcher tests passed; 7 were skipped, all Windows or signing tests.

## The game over its real bridge (PIE)

`tools/unreal-engine/tests/test_nerf_shared.py` passed. All 15 checks are in
[nerf-shared-result.json](nerf-shared-result.json).

1. **Arming.** E takes blaster 0, and `HeldState` is `nerf`.
2. **The other player's blaster.** The other player (launcher rows) holds the orange blaster; its lamp is hidden.
   `Foes` counts 1.
3. **Our shots.**
   - A click at its chest sends one `shared a nerf … p-web`. The prediction met the body after 4 of the dart's 20 ms
     segments.
   - A click past it sends a shot without `to`.
   - With the other player unarmed, nothing is sent.
4. **The room's rows.**
   - Its dart at the target is drawn and stops on the face without scoring.
   - Our `hit` gives "Träff!" and 5 points, once only.
   - Its `hurt` triggers our flash and "aj", and the room's lives become 9.
   - Its dart is gone after `COMBAT.shotLife`.
5. **Disarming.** E hangs the blaster back, and `HeldState` is empty.

## Pictures from both players' perspectives

| Unreal player's view | Web player's view |
|---|---|
| ![](unreal-sees-web-armed.jpg) | ![](web-sees-unreal-armed.jpg) |
| ![](unreal-fires-at-web.jpg) | ![](web-sees-unreal-dart.jpg) |
| ![](unreal-hit-receipt.jpg) | ![](web-sees-unreal-hit.jpg) |
| ![](unreal-hurt-flash.jpg) | ![](web-sees-unreal-hurt.jpg) |

**Unreal pictures.** These come from the PIE run. In order:

- the armed web player, holding the blaster out where the web's aim pose holds a long weapon;
- our shot at it;
- after our hit;
- after its hit on us, with its dart stuck in the target's bullseye.

**Web pictures.** These are from the real page, standing where the web player stood in the PIE run and looking at
the Unreal player. The page receives the same messages the room would send:

- the Unreal player's state with `h: 'nerf'`;
- its dart (the launcher's rounding of the shot the PIE run sent);
- our hit receipt ("Träff!");
- our hurt (red flash, `❤ 9/10`).

## Visible differences

- **The other player's arms.** On the web the arms lift into the aim pose and hold the blaster. In Unreal the arms
  hang, and the blaster is held out at the same point. Needs its own issue.
- **Missing UI in Unreal pictures.** The viewport capture leaves out the UI and the camera fade. The badge
  ("Träff!") and the red hurt flash are checked by state (`BadgeText`, `HurtsTaken`) rather than shown. The web
  pictures include its HUD.
- **The heart on the name tag.** In Unreal, the life line above the name renders without the heart glyph: the
  TextRender font lacks `❤`, from #2720. Needs its own issue.
- **No hearts HUD in Unreal.** The web shows `❤ 9/10` in its HUD during a fight. Unreal has no hearts HUD. Needs its
  own issue, together with adding PvP points to the score total.
- **Scenery** (snow, the target's fence) is the same December world on both sides. Differences there belong to their
  own groups.
