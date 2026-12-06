# #2336: several profiles, saved home and resumed everyday life in Unreal

## Acceptance check 2026-12-06, main a97c2c40

Unreal Editor 5.8.4 on Windows (solwation-w11), hidden and offscreen with D3D12 (`-RenderOffScreen -D3D12`). The checkout was
`C:\LundenBuilds\opus-20261206-2720` at `a97c2c40`, whose code is identical to `d82f66fb`. One editor process ran the save
tests of #2288, #2624, #2625, #2626 and #2614 on the same revision:

| Test | Result | What it covers |
| --- | --- | --- |
| `test_save` | pass ([save-result.json](save-result.json)) | the frozen version-0 save read and migrated to version 3; place and facing after a PIE restart within 0.0 cm and 0.0°; a save from another map is not applied |
| `test_players` | 16/16 ([players-result.json](players-result.json)) | the player list made from the old save; a second player with its own slot; shared settings; the first slot unchanged while the second plays; removing the other player; in PIE the window restarts as the new player and switches back |
| `test_home_save` | 22/22 ([home-result.json](home-result.json)) | two profiles over four PIE starts: profile 1's moved remote and held ball are back after restart; profile 2 has its own layout; profile 1's file is byte-identical while profile 2 plays; the version-1 fixture migrates |
| `test_inventory` | 19/19 ([inventory-result.json](inventory-result.json)) | five places filled with real E presses; the version-2 fixture's held item moves into the first place; order and active place after restart |
| `test_reset` | 16/16 ([reset-result.json](reset-result.json)) | "Återställ hemmet" for a test player keeps name, id and look and empties the home; the other player's save, Lime score, both bestiaries and the player list are byte-identical |

`test_storage` (#2615) failed in this checkout before its first check: the generated interaction level held no
`furn_life_pantry_0`, because the checkout's export (`ec9f78b5`) was newer than its last import. This is a stale local
import, not a code fault. The same test passed 23/23 at `ec9f78b5` after a full `sync-import.ps1`
([#2619](../2619/storage-result.json)). Later commits changed only the flashlight's input (`d82f66fb`), so that result
was reused instead of re-importing.

![The remote is still beside the book and the ball is back in the hand after the restart](home-after-restart.jpg)

`test_home_save` after the restart: profile 1's remote is back beside the book and the basketball is in the new hand.
The remote lying beside the book is #2808, and the own body seen when looking down is #2669.

![The "Byt spelare" window over the pause menu](players-window.png)

`test_players`' picture of the "Byt spelare" window: the first player ("Gammal sparfil", from the old save) can be
removed, and the active player has no Ta bort. #2624 had no picture of this window.

## Acceptance

- [x] **Two profiles, switch back, compare home and hand after restart:** `test_home_save` and `test_inventory` above,
  and earlier at `9df1a527` (#2626). The menu's switch is `test_players`.
- [x] **Progress per player:** Lime's best score (`LundenKlossar-<id>`) and the bestiary (`LundenBestiary-<id>`, with
  Kanel's photo, `1da1f868`) are per player and stay with them through another player's reset (`test_reset`). Coffee,
  plants, curtains (`KitchenValues`) and lifts (#2599, `test_lift_save`) are in the player's own save.
- [x] **Reset one test profile without changing the other:** `test_reset` 16/16 above, and at `eee2e9b6` (#2625).
- [x] **Local and shared, as the web decides** ([storage](../../development/storage.md#local-player-profiles-1515)):
  settings are shared by every player (`SG_LundenPlayers.Settings`). The home, hand, inventory, look, name, score and
  bestiary belong to the player. A reset leaves the player list, the shared settings and the other players alone. The
  loose things the room shares (#2616) follow the room when online and the save when offline.
- [x] **Older saves:** version 0 (`test_save`), 1 (`test_home_save`) and 2 (`test_inventory`) are frozen fixtures that
  migrate to version 3. A save from a newer build (a launcher rollback) is read as far as this build knows it.
- [x] **After an update, in parts:** the save is outside the installation. It was unchanged by the signed Windows launcher
  update 0.1.1 → 0.1.2 (#2288). Both real saves were unchanged by Linux 0.3.4 → 0.3.5 (#2544). The save format is
  version 3 from the signed 0.2.15 (`a417cd3d`) to `main`, so the next version reads it without a migration.
- [x] **Revision and Windows build:** UE 5.8.4 PIE at `a97c2c40`, above.

## Remainders, each with its own issue

- #2841: an installed Windows version with two players' homes, updated by the launcher to the next signed version (for
  example 0.2.15 → 0.2.16, #2825). The parts are proven above, but this whole round has not been tried.
- #2840: the web keeps doors, windows, fronts and lamps per player (`keep.js`). Unreal starts them in their authored state
  after every restart.
- #2781 (open): shared things can lose the room's rows about our own things after a player switch.
- #2780 (open): a damaged bestiary file crashes the game at start.
- #2814 (in progress): the fridge, the freezer and the drawers.
- Not yet ported, and their issues own their persistence: everyday chores and food (#2341, #2342), quests, score and
  statistics (#2343), discoveries and photos (#2347).

## Not tried

- A packaged game. The checks above ran in PIE. The packaged evidence is #2288's Shipping restart and launcher update.
- A real launcher update with these saves (#2841).
