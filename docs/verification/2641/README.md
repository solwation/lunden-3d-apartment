# #2641: milk from the fridge, poured into a drinking glass and drunk, in Unreal

The first cold drink of G13 (#2341): the milk carton in L1007's fridge, poured into a drinking glass and drunk with the
ordinary inputs. How it works: [unreal.md](../../development/unreal.md#milk-from-the-fridge-poured-and-drunk-2641).

## Checks

- `node tools/unreal-engine/check-export.mjs --dir <export>`: current, 26 files, 10,215 nodes, 405 sources. The new zone
  `l1007-drinks` (35 nodes, 9,584 triangles) is the only new GLB; `l1007.glb` is byte-identical to #2652's export of the
  same base and the other GLBs to the previous imports.
- `sync-import.ps1 -ImportOnly -Zones l1007-drinks`, then `build_drinks.py`, `build_hob.py` (level only), `build_hand.py`
  (exit 1 from the known #2867, `LUNDEN_HAND_OK` written) and `compose_world.py`; afterwards `build_drinks.py --check`,
  `build_hand.py --check` and `compose_world.py --check`.
- `test_drinks` (PIE on `L_Lunden`, `-RenderOffScreen`, real E presses and left clicks, a temporary save profile):
  30 of 30 checks, [result.json](result.json). It covers the shut fridge blocking the carton, two pours (200 ml, then
  50 ml to the brim), the full glass refused, the carton back on its shelf, two sips by left click (the glass dirty
  through `BPC_LundenDishes.Soil`), the profile values, a restart (750 ml in the carton, 170 ml in the glass, the glass in
  place with its milk), the last 30 ml of the carton and "Mjölken är slut", the glass drunk empty and
  "Dricksglaset är tomt" without putting the glass down. The empty-carton case sets the carton to 30 ml directly instead
  of pouring three more glasses.

## Pictures

Web (`tests/drinks-web.cjs`, the glass placed where the Unreal test left it, with the same amount and dirt) and Unreal
(`test_drinks`, the ordinary game camera), from x 4.3 m on the worktop's line, facing east, 30° down, 21 June 14:00.
The two cameras' fields of view differ.

![The glass filled to the brim, web and Unreal (the carton in the Unreal hand)](poured-web-unreal.jpg)

![After a restart: 170 ml left in the dirty glass, web and Unreal](after-restart-web-unreal.jpg)

![The glass in the hand after a sip, Unreal](in-hand-unreal.jpg)
