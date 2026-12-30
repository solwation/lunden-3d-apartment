# #3418: what is not drawn for a while leaves the GPU (phones)

Headless Chromium (SwiftShader), iPhone profile (852×393 @3, touch, `&lowmem`), `main` at `8a1fbb4f0`–`5dd9a782b` plus the change;
"before" is the same build with `&noidlegpu`. Bytes counted from the WebGL calls. Route: kitchen, living room, upstairs, patio,
yard, 7 m up over the yard, then the reported spot on Hus A's roof (−1.0; 32.5, 12.9 m). The game's pause menu was open, so nothing moved.

| MB on the roof | before | after |
|---|---:|---:|
| textures | 117.9 | 73.6 |
| vertex and index buffers | 112.1 | 74.6 |
| render targets | 10.0 | 10.0 |
| sum | 240.0 | 158.2 |

The iPhone's own report had 112.9 MB of buffers there.

- `roof-before-after.jpg`: over the yard and on the roof; left before, right after.
- `home-before-after.jpg`: back in the kitchen and the living room after 24 s away; left before, right after.

No pixel differs by more than 15 of 255 in any of the ten compared views. No WebGL errors.
