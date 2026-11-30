# Windows patio glazing light source probe

Fixed June 21, 2026 14:00 patio view at 640 × 360, clear sky and no lamps. Source revision `9be237228f1bef79ce4c199abeef73439fae9c5a`. The web JPEG is byte-identical to the prior locked reference. The Windows run used Epic UE 5.8.4 CL58902052, D3D12 SM6, Quadro P620, Lumen and a headless editor SceneCapture. The shared capture helper temporarily uses non-Nanite meshes.

The browser read linear RGBA16F values at 25 actual pane ray hits in each of the three areas. The all-light term equals the sum of painted environment and scene-light terms to within 0.000489 linear units, with a zero dark control. Isolating the glass and its lights on a temporary camera layer preserves the source shadow maps. Replaying the exact cube UV samples and the four source lighting terms from the recorded normals and rays reproduces the isolated browser results to within 0.000166 linear units. The first isolation run left the lights off for auxiliary screen PNGs after its dark pass. Those PNGs are excluded from evidence. Its linear readback sets each light explicitly and is valid. Identical isolated linear samples with and without scene fog bound any fog contribution in this view.

The targeted overlay test restored all source lights before each screen frame. The upper pane averaged RGB 166.84/191.36/202.92 with the complete scene and 204/234/248 with destination-color-multiplying meshes hidden. Removing only the four wall-AO meshes left the upper mean identical. At the door the same wall-AO test accounted for the entire smaller RGB shift. Fully isolating the glass reproduced the no-multiply RGBA16F values at all 75 samples; the difference therefore comes from the scene's multiplicative composition. The upper overlay's individual mesh identity is the subject of a follow-up test.

Windows read all 86,016 texels of the 336 × 256 environment as exact RGBA16F bits on the GPU. The only package written was the temporary ignored source atlas. The separate Windows experiment reused that atlas and set an unsaved unlit material on all 35 original pane slots. The shader substituted the browser's painted environment and fixed daytime light logic for the native glass shading. Its exposure-normalized variant used the same source-to-native exposure ratio of 5.85634 for every pane. The experiment restored every binding and changed no persisted file.

| Windows capture | Door Y / S | Lower window Y / S | Upper window Y / S |
| --- | ---: | ---: | ---: |
| Original | 1.0381 / 0.8324 | 0.9473 / 0.9874 | 1.0154 / 1.3001 |
| Source light, opacity 0.1 | 0.9899 / 0.9266 | 0.9175 / 1.1323 | 0.9969 / 1.3505 |
| Source light with exposure ratio, opacity 0.1 | 1.2924 / 0.4416 | 1.1246 / 0.8313 | 1.1007 / 0.8959 |
| Restored original | 1.0378 / 0.8344 | 0.9464 / 0.9686 | 1.0136 / 1.3084 |

The opaque exposure-normalized image is a diagnostic. The source light trial passes two areas and the exposure-normalized trial passes one. The locked gate remains ±15% for both quantities in every area. The fixed-day light substitution omits the general dynamic lighting and runtime reflection behavior. No product change is proposed from this test.

`measure.py` recomputes the locked statistics from the saved PNGs and `web/web-patio-day.jpg`. `check-atlas-light.py` replays the isolated glass-light values from `web-capture.json`, the filename used when the browser runner writes to its output directory, and `painted-environment.rgba16f`. The atlas is stored starting with the bottom row. `measure-overlays.py` measures the corrected full-scene and isolated screen frames. The preliminary browser isolation JSON is kept in `web/preliminary-isolation-rgba16f.json`.
