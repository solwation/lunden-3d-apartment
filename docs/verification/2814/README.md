# #2814: putting things into the fridge, freezer, cold drawers and kitchen drawers in Unreal

`test_storage` (real E presses in PIE, 960x540, `-RenderOffScreen`) on the export of this revision, with
`BPC_LundenHand` rebuilt locally by `build_hand.py`: 44/44 checks (`storage-result.json`).

- `fridge-web-unreal.jpg`, `freezer-web-unreal.jpg`: the web (`?at=` the same spot, door opened through
  `world.lids`) beside Unreal after E opened the door.
- `fridge-cheese-moved.jpg`: the cheese taken from the bottom shelf and put on another free slot.
- `crisper-cucumber.jpg`: the cucumber in the opened crisper drawer; after a restart the reopened drawer still carries it
  (it then goes back to its own shelf slot, which a second restart keeps).
- `freezer-peas-moved.jpg`: the peas on another free freezer slot (E at the shut door first opens it, the peas stay
  in the hand).
- `utensils-pantry-knife.jpg`: E opens the cutlery drawer and the knives ride out; the kitchen knife goes into the
  pantry (another cupboard).

The yellow line about competing directional lights is the editor's PIE message, not part of the game.
