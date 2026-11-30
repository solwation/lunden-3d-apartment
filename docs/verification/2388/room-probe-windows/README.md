# Patio view room and overlay probes

Both renderers used the fixed 640 × 360 patio camera and June 21, 2026 at 14:00 with a clear sky and lamps off. The web reference and the source, views and hardware match the [Windows source light probe](../source-light-windows/README.md).

## Upper-floor ceiling

The browser raycast found one textured four-vertex ceiling AO plane at Y=6.043 m through all 25 upper glass samples. The plane draws with destination-color multiplication and render order 1. Hiding only that plane gave the exact same 25 screen RGB triplets as hiding all product-color-multiplying meshes. The means changed from 166.84/191.36/202.92 to 204/234/248 with glass opacity 1. Hiding the wall AO alone gave the original upper values. Each test restored the original full scene, confirmed by the byte-identical PNG. The ceiling plane is behind the glass in world space.

## Downstairs screen

The first Windows test used zero glass opacity and camera-only show flags. The separately configured specular, reflections and sky-light flags produced differences comparable to the repeat capture. Disabling diffuse global illumination increased the mean RGB of the 688 source-near-black pixels from 31.53/32.53/33.55 to 38.17/37.95/35.91. The native capture retained the original imported TV material, whose RGB factors match the glTF source.

The second test hid exactly the downstairs TV screen mesh `furn_tv_l0_x425_z798__1`. At 284 of those 688 pixels, hiding that mesh changed at least one encoded channel by more than 12 levels. Within this independently confirmed subset, the web mean was RGB 0/0/1 and the original Windows mean was 25/26.13/27. A temporary MID inherited the original base color, 0.12 roughness and 0.4 metallic factor. Setting its dielectric `SpecularFactor` to zero gave 0/1/4. A separate unlit diagnostic using the exact native base color gave 0/1/2. The restored screen sample mean was exact.

The room-light and screen probes restored 35 glass material bindings and the screen's visibility and original material after each frame. All 5,526 input hashes were identical at the beginning and end of both runs. The setup remains a fixed-camera source investigation under #2388.

The browser also sampled 170 rays on the actual downstairs TV surface. The view uses L1007's window lighting, with neither a material environment map nor a scene environment map. The display values were exactly RGB 0/0/1 under full source lighting. The mean linear RGB was 0.001270/0.001333/0.001484. Disabling the window lighting changed the output to 0/1/2. Window lighting by itself displayed 0/0/0. The original web PNG after the control was identical.

## Material-level scene color control

The scratch Windows material could return the native scene color before any new glass color was applied. This identity control differed from the actual zero-opacity background by 12.72, 9.28 and 17.37 RGB levels on average in the three locked rectangles. UE's SceneColor material expression uses a decoded scene-color copy and the final viewport image has further composition. The material-level candidate is rejected on this failed prerequisite. Its opaque source display values remain comparable to the isolated web measurement.

The temporary TV adjustment restored the lower area's saturation ratio from 0.773 to 1.033 in that same rejected candidate. The door and upper area still exceeded the tolerance. The probe restored all original bindings, including the TV surface. Its six saved frames are provided with the locked statistics and file guard.
