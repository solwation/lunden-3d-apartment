# #2656: pet, carry and put down the indoor cat in Unreal, and another player's carried cat

Unreal 5.8.4 on OLW-B-W11, source `a06954e7` plus this change (export from that tree, `check-export.mjs`: current).
Every Worker here is a private `cloudflare/dev.mjs` on a loopback port, never production; the players are synthetic.

## What was ported

- **Pet and take up** (`build_indoor_cats.py` `UseCat`, `Pet`, `PickUp`; hook `python/cat_hand.py` first in
  `BPC_LundenHand.TryUse`): E/X/left mouse on the cat pets it for `PET_TIME` (4.5 s), then it walks off; a second press
  while it purrs, with a free hand, takes it into the arms (camera child at `MIELE.held`, the Look clip as its sitting
  pose). *Decided:* Unreal has no choice menu, so petting comes first and the second press takes it up.
- **Put down** (`NoteIndoorSpot`, `PutDownAim`, `PutDown`, `PutBack`): the nearest bed or sofa (the export's soft
  places) takes it; a table or worktop refuses it (`softOnly`); else the floor, or the ground outdoors where it stays.
  It looks at the player for `MIELE.linger` and then walks off (on a sofa it turns away where it is). While carried
  every press is the cat's; anything taken into the hand puts it down at the feet; a door never moves it.
- **Other players** (`PlayerRoom.cs` `HeldCat`, `BPC_LundenNetwork.FormatFrame`, `BP_LundenPeer.ShowHeldCat`): the
  game's twelfth presence row becomes the web's `cat: [breed, coat, kitten]`; the launcher gives the game one
  `k\tid\tbreed\tcoat\tkitten` row per figure; the peer shows that breed and coat in front of the figure.

## Checks

- `tests/test_cat_carry.py` (PIE on `L_Lunden`, rendering, real `Input.+key E` presses, `-LundenPlayersBridge` with
  the fixture marker): all 17 checks pass ([unreal-cat-carry-result.json](unreal-cat-carry-result.json)): pet (Look
  clip, 4.5 s), take up (camera child, hand still empty, `HeldCatState` and the presence frame's twelfth row `1,0,0`),
  the kitchen worktop refused (it stays in the arms), the sofa (sits at 44 cm, turns away after the linger), petted
  on its way and taken up again, the floor (looks, then walks off 3 m), a busy hand only pets, and another player's
  red tabby shown, gone while offline, shown again after the fresh welcome, hidden when put down and for Miele.
- `tests/test_indoor_cats.py` (#2655, unchanged behaviour): passes. `build_hand.py --check`, `build_player.py --check`:
  exit 0.
- `dotnet test unreal/Launcher.Tests`: 111 passed, 7 skipped (opt-in), 0 failed; the new `HeldCatLookUsesTheWebField` and
  `HeldCatCrossesTheLocalWorkerBothWaysAndAfterReconnecting` (launcher ↔ local Worker ↔ a raw web socket: Windows'
  cat reaches the web, the web's cat reaches the game's `k` row, an unknown look is dropped by the room, both sides
  reconnect and carry on) pass. `SharedChatDoorsAndFallUseTheSameLocalWorkerConnection` timed out once while the
  export ran beside it and passed on rerun.
- Opt-in `HeldCatReachesTheWebPageAndBackThroughTheLocalWorker` (`LUNDEN_TEST_BROWSER_PEERS=1`, under
  `tools/browsertest.sh`): the web's own Ghosts client in a page (`tests/held-cat-web.cjs`) draws Klara's cat, sends its
  own, and both survive Windows going away and the page reconnecting. Passed.

Not run: a live PIE leg through the launcher's real socket (`LiveNetworkEditor`); the PIE test writes the launcher's
`peers.csv` itself with the rows the launcher tests show it writes, and the web half runs the launcher's real bridge.

## Pictures (Unreal left / web right, the same eye, view and field of view)

| Unreal | Web |
|---|---|
| ![](01-pet-unreal.png) | ![](01-pet-web.png) |
| ![](02-carrying-unreal.png) | ![](02-carrying-web.png) |
| ![](03-table-refused-unreal.png) | ![](03-table-refused-web.png) |
| ![](04-on-the-sofa-unreal.png) | ![](04-on-the-sofa-web.png) |
| ![](05-put-down-unreal.png) | ![](05-put-down-web.png) |

Another player carrying a cat: Unreal before and after the reconnect (06, 07); the web page's view of the Windows
player carrying, after it reconnected, and after it put the cat down.

| | |
|---|---|
| ![](06-other-player-carries-unreal.png) | ![](07-after-reconnect-unreal.png) |
| ![](web-sees-windows-carrying.png) | ![](web-after-windows-reconnect.png) |

The web pictures come from `tests/cat-carry-web.cjs` (the real app, the same cat, put where the Unreal cat was) and
`tests/held-cat-web.cjs`.

## Visible differences (each has an open issue)

- No petting hand, shut eyes or stars; no hug ("Krama") or hands round the carried cat in the first-person view; no
  refusal text or place ring; no choice menu; put down on the floor the web cat stands up before it goes, the Unreal
  cat keeps sitting (05): #2956.
- The other player's arms do not hold the carried cat: #2957.
- Purring and the meow on release: #2938. Kittens and Miele: #2937.
- Outside this issue, seen in 03: the grey stone worktop (#2813) and the cutting board on the splashback (#2812).
- Found along the way: `BP_LundenCoffee`/`BP_LundenHob` are stale since `6caaac2e`, which stops sync-import in an
  unlocked checkout: #2955 (restored unchanged here).
