# #3314: sliced shader compile on desktops

Headless Chromium 1280×800, SwiftShader, `?warm&life&cloud=` (the warm-up forced), same machine, before = `d26ac7be1`.

| | before | after |
|---|---|---|
| most new shader programs in one frame | 335 | 20 |
| longest frame in the compile stages | 12.2 s (+ 21.1 s first normal frame, 86 programs) | 1.7 s |
| first normal frame | compiles 86 programs | after the screen compile, behind the cover |
| warm-up time after `__app` (SwiftShader) | 107 s | 146 s |

SwiftShader draw times do not predict a real GPU; the program counts do. The desktop draw stage is still one frame.
`desktop-after-warmup.png`: the start view after the warm-up, the scene drawn behind the start menu.
Checks: `node tools/warmviewtest.mjs`, `tools/firstframetest.cjs` (phone path unchanged, ALL PASS).
