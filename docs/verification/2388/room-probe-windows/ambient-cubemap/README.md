# Ambient cubemap contribution on the downstairs TV

This is a Windows diagnostic of original game source `9be237228f1bef79ce4c199abeef73439fae9c5a`.
It uses the locked patio camera, opacity-zero glazing and five offscreen D3D12
captures in the same Unreal Editor 5.8.4 process. Temporary overrides were
applied to the capture's `AmbientCubemap` show flag and to the TV screen's
`SpecularFactor`. All 5,526 guarded checkout files matched after the control.

| Windows capture | Mean RGB at 284 confirmed screen pixels |
| --- | --- |
| Clear background, original settings | 25, 26.134, 27 |
| TV dielectric specular at zero | 0, 1, 4 |
| Ambient cubemap disabled | 0, 0, 1 |
| Both interventions | 0, 0, 1 |
| Both restored | 25, 26.134, 27 |

The independent TV hide/unhide pair in the parent evidence folder identifies
these 284 pixels. Their browser mean is 0, 0, 1. The installed engine's
`AmbientCubemapComposite.usf` adds diffuse and specular terms from the ambient
cubemap. Switching off the capture flag removes the observed TV uplift while
also changing the rest of the room. Recompute the measured RGB values with
`python3 ../measure-cubemap.py` from this folder. `display-model.json` holds a
numerical experiment that mixes browser opaque glass into the saved Windows
backgrounds in display RGB. Its door luminance falls to approximately 0.038 of
the locked reference with the cubemap disabled across the frame.
