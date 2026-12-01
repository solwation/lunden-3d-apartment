# Window colour at the entrance of Hus C (#2455)

The locked camera looks towards the east entrance from `[-4650,2320,162]` cm,
yaw −180°, pitch 6°, vertical FOV 72°, 1440 × 810. The primary condition is clear
weather on 16 November 2026 at 18:15. A second capture uses the same camera at
14:00, with the window schedule dark. The Hus A facade at 18:15 is the control
raised in the issue.

The three parts of the target opening use `Hus C:e:0:25.53` and the same warm
lamp RGB, at level 0.33348. The routine carries no TV. The wide lower pane has
a parallax room. The narrower pane and transom fall below the web room map's
minimum and retain the procedural outdoor reflection.

The web isolation toggled only that material's cube intensity (0.12 for the
evening frame) and the existing window-light instance visibility. Both restored
the original frame exactly. With the reflection hidden, the unlit narrow and
upper glass lost most of its green and blue. In the native control, the two
small panes were nearly black once the overlay was hidden.

The native material uses the source cube palette and pane tints, samples the
reflection direction and uses an approximate low-frequency irradiance and
filter. The glazing mesh uses raster geometry. A separate light material adds
the same window schedule/shape over the small opaque detailed panes in display
space. Default room overlays still use the existing material. The exterior
scene retains active Nanite and VSM.

## Saved Windows result

The standard import and its separate composition and readback checks passed on
all 14 zones. The kvarteret import reported 310 Nanite meshes and nine raster
meshes. The shared glass mesh was the additional raster mesh. The saved
capture ran offscreen on Windows with Unreal 5.8.4, D3D12/SM6 and virtual
shadow maps. Nanite was active in the primary shots. The explicit control
disabled Nanite and the three locked panes were pixel-identical. Hiding and
restoring their light overlays also restored the pixel values exactly. All
5,553 package and import hashes and the bytes and read-only state of all 259
authored packages matched before and after the capture.

| Locked region at C | Web G − R | Windows before G − R | Windows after G − R |
| --- | ---: | ---: | ---: |
| Narrow left pane | +9.97 | −17.17 | +4.07 |
| Wide lower right pane | −15.37 | −16.14 | −15.76 |
| Right transom | +7.62 | −17.36 | +3.81 |

The narrow pane and transom regain the green-blue balance. Their evening
luminance reaches 110% and 102% of the respective web values. At 14:00 both
reach about 85% of web luminance, with red-to-blue ratios 0.720 and 0.716
against 0.728 and 0.722. This environment approximation still warms the
small panes slightly in the evening and omits the web reflection's
fine cloud detail. The wide room-bearing pane keeps its warm appearance
at about 81% of web evening luminance and 63% in daylight. Its existing
room material is relevant to the broader translucency work in #2459.

At A, the unlit top pane measures RGB 1.17/23.75/32.07 after the change,
compared with 0.14/4.08/6.05 before and 1.06/24.43/33.67 on web.
The lit middle pane measures 95.78/104.36/95.60 after, compared with
77.32/62.90/42.69 before and 97.18/107.30/100.17 on web. A's before frame has
Nanite off and keeps virtual shadow maps. C's before and after frames both
have Nanite on. Both A frames use the same camera and light settings.

The native scene uses the saved source tint and vertex colour, actual shading
normal and eye direction. Exactly the higher two overlays at C use
`M_FacadeDisplayWindow`. The lower wide pane keeps `M_Facade_window`.
[capture.json](capture.json) records the source IDs, actor readbacks, raw
pane scores and fixed surroundings crops. The published source tree adds
one changelog row to the render-tested tree. The validated export still
matches its canonical source hash.

## Surroundings in the full frames

The entrance and balcony geometry errors with Nanite active are tracked in
[#2547](https://github.com/solwation/lunden-3d-apartment/issues/2547).
The muted late-season paving is missing its scattered leaves
([#2457](https://github.com/solwation/lunden-3d-apartment/issues/2457)).
Grass and crown colour are tracked in
[#2437](https://github.com/solwation/lunden-3d-apartment/issues/2437).
Daylight branch-softness on C is tracked in
[#2502](https://github.com/solwation/lunden-3d-apartment/issues/2502).
The independent evening differences have their own issues for the
[Hus A bollards](https://github.com/solwation/lunden-3d-apartment/issues/2563),
[Hus C window spill](https://github.com/solwation/lunden-3d-apartment/issues/2564),
[Hus C brick](https://github.com/solwation/lunden-3d-apartment/issues/2565) and
[Hus B background window](https://github.com/solwation/lunden-3d-apartment/issues/2566).

[Windows before at C](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/e3570246e766afb610b0f5cedffa60d0699effd9/docs/verification/2455/windows-facade-reflections/before/native-entrance-c-before.png)
and [Windows before at A](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/e3570246e766afb610b0f5cedffa60d0699effd9/docs/verification/2455/windows-facade-reflections/before/native-facade-a-before.png) accompany the
whole result frames here.
