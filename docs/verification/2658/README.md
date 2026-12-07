# #2658 verification: the paddock's two ponies in Unreal

Source revision: the commit that adds this file (rebased WIP `ea33c0ff` on `8cbbe6b9`).
Unreal 5.8.4, full `sync-import.ps1 -ExportFrom` of this revision's export (57 files, 11 684 nodes, `check-export.mjs`
and `check-import.mjs` green), then `tests/test_paddock_ponies.py` in PIE on `L_Lunden` with RHI:
`Result={Success}` (`unreal-result.json`).

| Stretch | Unreal cm/s | Web sample cm/s | Hooves above Unreal ground | Heading dot |
| --- | --- | --- | --- | --- |
| Zoey walk | 46.3 | 37.5 | 1.1 cm | 1.00 |
| Princess walk | 73.2 | 64.7 | 0.1 cm | 1.00 |
| Princess graze | 0.0 | 0.0 | 0.0 cm | 1.00 |
| Zoey idle | 0.0 | 0.0 | 1.0 cm | 1.00 |

The walking speed is 13–23 % above the web sample over the measured window, inside the test's 25 % + 5 cm/s bound.

Web side: `capture-web-ponies.cjs` reads `unreal-result.json`, places both web ponies at the same positions, headings and
states and renders the same camera (50° horizontal, 960 × 600) at 13:00 on 2026-06-15 (`web-result.json`).
The script calls the game's `frame()` before it sets the camera; the first run set it after and got the game's own
72° vertical field of view.

| Unreal | Web |
| --- | --- |
| ![Zoey walking, Unreal](unreal-zoey-walk.png) | ![Zoey walking, web](web-zoey-walk.png) |
| ![Princess walking, Unreal](unreal-princess-walk.png) | ![Princess walking, web](web-princess-walk.png) |
| ![Princess grazing, Unreal](unreal-princess-graze.png) | ![Princess grazing, web](web-princess-graze.png) |
| ![Zoey standing, Unreal](unreal-zoey-idle.png) | ![Zoey standing, web](web-zoey-idle.png) |

Visible differences and where they are tracked: the grass mask's tufts (#2951); the walking web pony stands about
0.3 m further along its route because the web script steps the paddock a few frames to settle the clip pose; curiosity,
head turn, procedural motion and clip crossfade (#2950); petting and hay (#2659); shelter, seasons and rugs (#2660).
