# #2937: Miele and kittens behind L1007's doors in Unreal

Source: `main` at b689e3bb plus this change (`export-indoor-cats.js`, `export-courtyard-cat.js` `catRig`,
`build_indoor_cats.py`, `tests/test_indoor_cats.py`). Windows Unreal 5.8, the composed `L_Lunden` in PIE with the ordinary
player character, `-RenderOffScreen` (D3D12). Web: the real app (`indoor-cats-web.cjs`, Windows Chrome, 1280 × 720).

## Checks

1. **Export:** `export-world.mjs` (all zones) adds 19 zones, Miele (`innekatt-miele-miele`, with her two painted tabby maps)
   and 18 kittens (`innekatt-<breed>-<coat>-kattunge`, seven clips each). Every earlier file is byte-identical to the
   previous export; only `measurements.json` changed (`interaction.indoorCats` version 3).
   `node tools/unreal-engine/check-export.mjs`: current, 96 files, 13,392 nodes.
2. **Import and build:** `sync-import.ps1 -Zones <the 19 zones>` imported them, including its import check.
   `build_indoor_cats.py`: `LUNDEN_INDOOR_CATS_OK 37 models (18 kittens, Miele 18), 17 doors, 1398 spots`;
   `build_hand.py --check`: `LUNDEN_HAND_OK`.
3. **PIE `test_indoor_cats`: Success** (`unreal-result.json`). The earlier #2655 checks still pass, and these were added:
   - **Miele:** a draw of her is named Miele and locks her. Standing in the doorway with her in view counts her as seen
     today. If she vanishes behind the reopened door she stays locked, so the next draw of her gives a huskatt. After she
     has walked off the lock opens.
   - **MieleDaily:** with her weight taken out, the day's 8th cat is her (extra 1.0). The 1st is not (extra 0, and the
     day's count goes to 1). Once she has been seen today she is not drawn, and the count stays the same.
   - Her coat and tail draw the two imported maps through `BaseColorTexture` on the ordinary coat master.
   - **Kittens:** KITTEN.chance 1 gives the kitten of the drawn breed and coat, with a kitten name ("Pyttan"); chance 0
     gives the grown cat. Miele is never a kitten.
   - **Kittens on furniture:** with the furniture chance at 0.0001 and KITTEN.furniture at 1, a kitten-to-be goes up on
     the furniture (set 1) and a grown cat stays on the floor (set 0).
   - **Play:** after its wait, a kitten plays one of its games on the spot (here `PlayBat`) for 1.3 s. It then sits again
     without moving, and the next wait is drawn within KITTEN.every.
   - **Walking off:** a kitten leaves at 96 cm/s, KITTEN.run × CAT_LEAVE.speed. On the chair it turns away where it is.
4. **PIE `test_cat_carry`: Success.** Every web breed now has a model, Miele too, so the test's "no model" case uses a
   breed index past BREEDS. Its "petted on its way" step now waits for the cat on the sofa to turn away. It used to wait
   a fixed 2.3 s after the photograph, and the capture time could use up the 1.7 s before the cat fades out.

## Pairs (web left, Unreal right; the eye in the doorway, 30 cm on the player's side)

| Scene | Web | Unreal |
|---|---|---|
| Miele on the floor of Tilly's room, July 14:00 | ![](miele-floor-web.png) | ![](miele-floor-unreal.png) |
| A black-and-white huskatt kitten up on a dining chair | ![](kitten-chair-web.png) | ![](kitten-chair-unreal.png) |

Close-ups of the same pictures (web left, Unreal right):

![Miele close-up](miele-close-web-unreal.png)

![Kitten on the chair close-up](kitten-chair-close-web-unreal.png)

A grey huskatt kitten batting at nothing on the floor of Tilly's room (Unreal, `PlayBat`):

![Kitten at play](kitten-play-unreal.png)

## Visible differences

- Miele's brown parts and tail are a little darker in Unreal. Her coat goes through the same coat shader and lighting
  as the other cats (#2921), and the white and the floor match.
- The web's kitten on the chair is lit a little more brightly from the window. The pose is the same: the Wash clip,
  sitting.
- Not ported, tracked in #3183: a kitten batting a cup over, its pounce at the hand after a pat, Miele's heart fireworks
  and badge, and the kittens' bestiary cards.
