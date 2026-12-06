# #2642: hob, frying pan and egg in Unreal

The first cooking chain of G13 (#2341): the induction hob, the frying pan in its drawer and one egg from the fridge, fried,
served and eaten, with the ordinary E binding. The oven (#2872), the grills (#2873) and the hob's remaining parts (#2874)
are follow-ups. How it works: [unreal.md](../../development/unreal.md#hob-frying-pan-and-egg-2642).

## Checks

- `node tools/unreal-engine/check-export.mjs --dir <export>`: current, 25 files, 10,180 nodes, 401 sources. The new zone
  `l1007-hob` is the only new GLB; every other GLB is byte-identical to the previous export.
- `sync-import.ps1 -ImportOnly -Zones l1007-hob`, then `build_interaction.py`, `build_hob.py`, `build_hand.py` (exit 1
  from the known #2867, `LUNDEN_HAND_OK` written) and `compose_world.py`.
- `test_hob` (PIE on `L_Lunden`, `-RenderOffScreen`, real E presses, a temporary save profile): see `result.json`.
- Re-run on `main` d3260766 (with #2651's 0cc745e5): all 32 checks pass, through washing the pan under the tap, the
  dirty pan refused by its open drawer, the clean pan put back and riding in with the drawer.

## Pictures

Web (`capture-web-views.cjs` with the hob's state set through `window.__app`) and Unreal (`test_hob`), from x 4.0 m on the
hob's line, facing east, 38° down, 21 June 14:00.

![The egg frying, web and Unreal](frying-web-unreal.jpg)

![The fried egg, web and Unreal](fried-web-unreal.jpg)

![The half-eaten egg put down beside the carton, Unreal](leftover-unreal.jpg)

After #2906 (the E boxes stay hidden too): the white cube over the pan is gone.

![The egg frying in Unreal, no cube over the pan](frying-unreal-no-cube.jpg)
