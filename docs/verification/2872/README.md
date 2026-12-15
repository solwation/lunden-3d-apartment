# #2872: the oven and its tray in Unreal (first slice)

L1007's oven as the web runs it (`src/ovens.js`, `src/oventray.js`, `src/chicken.js`, `src/fishfingers.js`,
`src/cookrules.js`): the drop-down door, the tray carried out and slid back, the lamp, and the chicken and a fish finger
cooked on the tray, with the ordinary E binding. How it works: [unreal.md](../../development/unreal.md#oven-and-oven-tray-2872).

## Checks

- `node tools/unreal-engine/check-export.mjs --dir <export>`: current, 73 files, 12,311 nodes, 478 sources;
  `node tools/unreal-engine/tests/home-things-export.mjs <export>`: the tray is a carry item and the oven rows are complete.
- `sync-import.ps1` (incremental, warm Windows checkout), then `build_oven.py`, `build_hand.py` and `compose_world.py`,
  all exit 0.
- `test_oven` (PIE on `L_Lunden`, `-WithRhi`, real E presses, a temporary save profile): 40 of 40 checks pass, see
  [result.json](result.json). The tray is taken out of the open oven and put down. The chicken from the fridge into the
  open oven without the tray is refused ("Lägg maten på ugnsplåten"). It is laid on the tray and rides along when the
  tray is slid back. The shut oven roasts it with the lamp lit, and a power cut or an open door stops it. It turns golden.
  The profile keeps its cooking and its place on the tray, and after a restart it lies there roasted. Taken off, a fish
  finger from the freezer goes on the tray, and then the chicken is refused ("Det ligger redan fiskpinnar på
  ugnsplåten"). The fish finger bakes golden, does not go back into its pack ("Den är stekt nu – ät upp den!") and is
  eaten in three bites.

Not checked: the egg refusal ("Ägg steker man i stekpannan") is built but no PIE step tries it. The test puts things
down on the floor in front of the oven, because on the worktop the drawers' and the hob's use boxes under the view ray
take E first. That happens with every carried thing, not only the oven's (test_cold_food and test_hob aim at the same
worktop).

## Pictures

From x 3.9 m on the oven's line, eye height, 21 June 14:00, the door open.

![The chicken on the tray in the open oven](chicken-on-tray-open-oven.png)

![The roasted chicken after a restart](chicken-roasted-after-restart.png)

![The baked fish finger on the tray](fish-finger-baked.png)
