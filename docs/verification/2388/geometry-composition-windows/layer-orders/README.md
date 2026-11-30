# Source AO through the patio glazing

This is an offscreen Windows editor diagnostic at original game source
`9be237228f1bef79ce4c199abeef73439fae9c5a`, Unreal 5.8.4 D3D12 SM6. The browser
redrew the existing source room with individual multiply layers hidden. Its
ordinary patio JPEG remained byte-identical to the locked acceptance image
(SHA-256 `2809213185dca1b6aa17076983bc019514dbe27bd403b3b82fc0cba59f5f9851`).

## Browser interventions

The samples cover the full locked rectangles. At source glass opacity 1,
disabling the lower floor overlay changes 1,160 door pixels and disabling
furniture contact shadows changes 230. There is overlap between interventions.
The wall overlay changes 691 door and 365 lower-window pixels. The upper ceiling
overlay changes 2,973 pixels and the upper wall overlay changes 106. The floor
and ceiling textures are the actual 231×508 sRGB source canvases. The saved
geometry contains their original vertices, UVs and front-face winding. The
contact data capture contains the 21 visible ground-floor instances in the
courtyard building bounds and the source rounded-rectangle uniforms.

## Windows interventions

The Windows diagnostic uses the eight real facade panes in closed pose, source
glass lighting, 0.1 display alpha and the existing opaque scene depth. A
temporary TV screen override removes its additional dielectric reflection
during the composite captures. The test intersects all 514 browser ground-floor
wall-AO triangles and interpolates the actual four distance attributes.

| Windows diagnostic | Door Y / S | Lower Y / S | Upper Y / S |
| --- | --- | --- | --- |
| Foreground AO first frame | 1.12507 / 0.84662 | 0.98902 / 1.03695 | 1.04817 / 1.08184 |
| Foreground AO repeat | 1.12567 / 0.84735 | 0.98924 / 1.03413 | 1.04803 / 1.08218 |
| Wall AO after display blend | 1.09678 / 0.84975 | 0.98566 / 1.03770 | 1.04803 / 1.08178 |

The door saturation remains below the locked 0.85 floor. The Windows rows use
only the source wall AO. The floor and contact interventions above were measured
in the browser. Both Windows runs completed and verified 5,526 files byte for
byte after restoring the original material bindings.

Rebuild the first proof shader by passing the parent `glass-post.hlsl` and
`web/wall-source.json` to `add-wall-ao-to-composition.py`. For the second variant
insert the after-composition branch directly before the shader's final return.

```hlsl
if (ApplyWallAO > 1.5) return lerp(Background, glass, CompositionAlpha) * throughput;
```
