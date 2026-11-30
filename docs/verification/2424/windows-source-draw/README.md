# Windows source ambient and directional fill on the fresh map

The experiment used stock Unreal Engine 5.8.4 with D3D12 SM6 and the freshly imported #2548 map. All 14 zones matched the export at `3ad6a9999c2cb59b653d6b54fdc367fea07f1cb1`. Chromium used the same browser source bytes and captured both 640×360 reference views, with the same camera, date, time and clear weather. The measurements use the existing rug rectangle and green-leaf pixel rule. The 640×360 patio reference matches the earlier locked image byte for byte. The current living-room image differs in other pixels and has the same RGB and luminance in the locked rug rectangle.

NullRHI prepared the actual saved rug slot `std_ffffff_r100_m0_tex_tbb86da1e3d` and palm leaf slot `std_ffffff_r68_m0_vc_ds` with the shared source material function. The render loaded their saved copies in a separate process. The controlled candidate removed Unreal's ambient cubemap, SkyLight and window-light postprocess. The shared source function then lit the selected rug or leaf slot. In the directional comparison a temporary shadowless directional light added the source fill at 2.333333 lux, using the existing 20 lux / 3 source-sun conversion. Native readbacks checked the light direction, color and disabled atmosphere and shadow flags.

| Locked measure | Ordinary Unreal | No ambient or window pass | Source diffuse | Source diffuse and directional fill |
| --- | ---: | ---: | ---: | ---: |
| Rug linear luminance / web, interval 0.80–1.25 | 0.826174 | 0 | 0.772750 | 0.854228 |
| Palm RGB / web, each interval 0.90–1.10 | 1.2744 / 1.1770 / 1.3878 | 0.7192 / 0.6740 / 0.5488 | 1.0178 / 1.0231 / 1.0092 | 1.0399 / 1.0395 / 1.0422 |

The no-ambient frames are from the first draw. The other table columns use the second draw. The first draw also passed the palm color gate with the shared diffuse function and reproduced the rug luminance failure without directional fill. The added fill changed every pixel in the 1,302-pixel rug mask. The two measured surfaces pass together with directional fill. Other surfaces in the test still lack the equivalent shared diffuse response. The full images show overly dark surfaces and a bright band under the parasol when the temporary directional light is present. Whole-scene acceptance is open.

Each draw produced eight unmodified PNGs and exited 0 in the editor, runner and supervisor. The material overrides and lighting properties were restored in memory. In the directional run, restored full-frame mean absolute changes were 0.097 RGB levels in the living room and 0.0043 levels on the patio. All 5,545 original scene and import files and the eight new trial files retained exact SHA-256 after drawing. All 259 authored packages retained their original LFS bytes and read-only state. Seven Python and three browser-source CPU contracts passed. Global Source Ambient stayed disabled throughout; this experiment was confined to the Windows test copy.

[Diffuse receipt](diffuse-native-proof.json), [directional receipt](fill-native-proof.json), [diffuse measurements](diffuse-measurements.json), [directional measurements](fill-measurements.json) and [browser readbacks](web-capture.json).
