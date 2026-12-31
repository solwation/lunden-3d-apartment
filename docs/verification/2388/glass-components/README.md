# Glazing and room color contributions

The same native and web cameras were rendered on the exact game sources used in the [Windows D3D12 comparison](../windows-d3d12/README.md). Each renderer captured the real glazing at 0.1 opacity, then the same material at 0 and 1, then the restored original. In the web scene, rays through all 75 frozen pixel centers hit the source glazing. One material was changed on 17 visible meshes. In Unreal, a transient instance overrode only opacity on 35 slots. The web original and restored PNGs are byte-identical. In the 75 Windows samples the restoration error is at most 0.864 RGB levels RMS. Both native exit codes are zero, and the frozen authored, generated and import files are byte-identical.

The table reports the mean RGB shift of the original minus the zero-opacity capture at each 5 × 5 sample. Values are display-encoded RGB levels out of 255.

| Region | Web ΔR/G/B | Windows ΔR/G/B |
| --- | --- | --- |
| Patio door | +0.64 / +3.64 / +5.68 | −4.08 / −3.68 / −2.08 |
| Lower window | −1.40 / +3.16 / +6.56 | −5.52 / −4.96 / −2.72 |
| Upper window | −2.52 / +0.64 / +3.24 | −5.84 / −3.44 / −2.16 |

Across the locked rectangles, blending the web's zero and one images in display RGB at alpha 0.1 reproduces its original to within 0.39 RGB levels RMS. Using the same model with the Windows background and the web glass gives the following ratios to the current web PNG. The reverse combination uses the web background with the Windows glass.

| Region | Windows background / web glass, Y / S | Web background / Windows glass, Y / S |
| --- | --- | --- |
| Patio door | 1.1150 / 0.8385 | 0.9122 / 1.1082 |
| Lower window | 0.9994 / 0.8066 | 0.9196 / 0.9954 |
| Upper window | 1.0374 / 1.0754 | 0.9357 / 1.1215 |

These are calculations on captured images. Accurate source glass color could address the upper window on this background. The two lower regions depend on differences within the room, and a glass-only correction can make the lower window's saturation comparison worse. The on-screen glass color includes shading and compositing. [Sample data](components-meter.json) · [Composition calculation](components-counterfactual.json)

![Web through the temporarily clear glazing](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2388/glass-components/web/web-glass-zero.png)

![Windows through the temporarily clear glazing](windows/patio-opacity-zero.png)
