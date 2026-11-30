# Combined Sun, diffuse and window-light checks

This third world lighting comparison used the locked #2394 fruit-bowl and basketball cameras, the #2386 Christmas patio, the #2366 START weather cameras, and the same rug, palm and hedge views as the [previous follow-up](../rug-and-fill/README.md). Every non-stock shot used the measured .53 Sun specular scale with the diffuse-only cubemap, SkyLight at zero, and both Lumen methods None. The original bindings and the existing window pass were retained. Native UE5.8 Windows D3D12/SM6 captured frames 24 and 192 of all 50 persistent views. Native and runner exited 0 with all 5,559 expected files and the 259 protected authored packages byte-identical.

The #2394 rectangles are the original predeclared six fruit-bowl and three basketball RGB masks. The two individual variants pass all nine at ±10% per channel. The combined variant has two fruit-bowl sofa errors of 14.19% and 10.33%. The exact results of the two individual variants are:

| Frame 192 measure | Source directional fill | Diffuse gain 1.12, guess |
| --- | ---: | ---: |
| Window masks within tolerance | 9/9 | 9/9 |
| Largest window mask deviation | 8.64% | 8.22% |
| Daytime rug luminance ÷ web | .818 | .834 |
| Palm RGB ÷ web | .984/1.000/.961 | 1.028/1.037/1.018 |
| Hedge R/B and saturation ÷ web | 1.086/1.030 | 1.084/1.031 |
| Christmas patio whole-frame luminance ÷ web | .945 | .995 |

The weather shots set `FlashT` and `FlashK` before the ordinary sky update. The actual flash peak .675 and live `WindowAmbientFill` were read back for each shot, with matched flash-off controls. With the 1.12 diffuse gain, the rain and night whole-frame linear luminance increased by 0.07464 and 0.19769. The ordinary stock increases were 0.08743 and 0.21078. The night sky rectangle went up 0.46450 versus 0.46471 stock. The rain sky by itself was nearly steady, while the whole scene visibly brightened. These are matched peak response checks, independent of the existing time-envelope unit and PIE tests.

The gain-only path is the candidate for a canonical saved build. It uses the existing diffuse and window light inputs and does not add a new directional light. The 1.12 diffuse gain remains labelled as a guess. No invisible material bindings, production settings or authored files were changed in these captures. #2424 remains open during saved build and verification.

[Per-crop results and reference hashes](score.json), [camera and renderer readbacks](capture.json), [actual Sun and window settings](readbacks.json), [weather and physical fill values](fill-readbacks.json), and [PNG stream receipts](image-streams.json) accompany the selected complete frames.
