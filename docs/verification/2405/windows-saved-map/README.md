# Parked-car glass and dark paint in the saved Windows map (#2405)

The grey sky reflection visible in the [original Windows image from #2374](https://github.com/solwation/lunden-3d-apartment/blob/cb7863f0a2d836c8a7045b3a09c793b260e5a46d/docs/verification/2374/parked-street-unreal.jpg)
is gone after the shared lighting change in #2424. Parked-car glass is dark
blue-green, and the dark tailgate is nearly black. The reference web tailgate still
has a visible blue-green tint from the paint's own environment. The dark colour
shift remains follow-up work for the parked paint. The source glass uses no
environment map.

The stock Windows UE 5.8.4 D3D12/SM6 commandlet loaded the saved map at
`e9b3bb2ffe6d4447ba4437753b9dd3c35899a03e`. Both renders used the original
parked-street camera at 640×360, June 21, 2026 at 14:00, clear skies, game
exposure and lamps off. Native, runner and supervisor each exited 0 in both runs.
Frames 24 and 192 are byte-identical within each run. The ordinary verification
capture used the existing in-memory mesh fallback with Nanite and virtual
shadows disabled. The second capture preserved Nanite and virtual shadows, with
all three profile switches read back as 1. In that capture the asphalt and parts of
the wheels have visible geometry defects. The glass and dark body still lack the
old grey reflection in both captures. A packaged Windows build was outside this
verification.

| Fixed region | Older Linux / web Y | Windows verification / web Y | Windows Nanite / web Y |
| --- | ---: | ---: | ---: |
| Nearest white-car glass | 5.506 | 1.200 | 1.199 |
| Black-car rear glass | 3.477 | 0.423 | 0.422 |
| White SUV side glass | 5.115 | 0.673 | 0.632 |
| Black-car body | 5.629 | 0.341 | 0.322 |

The ratios reuse the four [published fixed rectangles](../source-lighting-trial/diagnostic-rois.json)
and the exact [web frame](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2405/source-lighting-trial/web-parked-street.jpg). Mean
linear luminance is computed from decoded sRGB pixels with Rec. 709 weights.
The rectangles can include neighbouring surfaces and carry no pass threshold.
The older equal-size image was recorded under a different Linux renderer. The
older Windows image provides a separate whole-view comparison.

The saved Weather volume set GI and reflections to None. The ambient cube was
empty, Skylight intensity was zero, and the diffuse window-light pass was active
at weight 1. All 80 parked-car slots with the three reported material keys were
joined by exported node ID. The 45 outdoor and 23 garage glass slots were opaque
with the exported colour, 0.05 roughness and 0.55 metallic. The 12 outdoor dark
paint slots retained 0.20 roughness and 0.12 metallic. No car, house-window or
light-paint material was edited for this verification. All 259 authored packages
were byte-exact and read-only, and the full 5,545-entry protected fingerprint
showed no added, removed or changed files.

[Capture settings](capture-summary.json) · [Measurements](measurements.json) ·
[Lighting readback](lighting-readback.json) · [Material summary](material-summary.json) ·
[Material readback](material-readback.json)

![Saved Windows map using the ordinary verification capture](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2405/windows-saved-map/unreal-parked-street.png)

![Same saved Windows map with Nanite and virtual shadows active](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2405/windows-saved-map/unreal-parked-street-nanite.png)
