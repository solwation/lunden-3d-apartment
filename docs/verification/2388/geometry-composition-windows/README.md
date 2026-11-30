# Patio glass over the completed Windows scene color

The fixed patio camera, date, source revision, D3D12 SM6 hardware and locked reference match the [source light runs](../source-light-windows/README.md). Eight closed south-facade panes come from the actual imported L1007 GLB. All 75 known three.js pane hit positions fall on the corresponding exported front plane at the recorded dimensions. The coverage test computes ray-plane intersections from camera and opaque scene position, so nearer opaque geometry clips the temporary effect.

The diagnostic temporarily clears the authored windows in memory. It adds the reconstructed source glass at display alpha 0.1 to the scene color from the active neutral tonemapper's existing display graph. The identity frame with alpha zero reproduces the clear native scene to mean absolute RGB differences of 0.057, 0.025 and 0.029 levels in the fixed areas. The previous material-level technique was off by 9.28 to 17.37 levels. The original Windows tone graph, all 35 materials and the TV screen material are restored, and all 5,526 input files retain identical hashes.

| D3D12 capture | Door Y / S | Lower window Y / S | Upper window Y / S |
| --- | ---: | ---: | ---: |
| Original after restore | 1.036 / 0.834 | 0.946 / 0.960 | 1.013 / 1.310 |
| Display alpha 0.1 | 1.129 / 0.847 | 1.000 / 0.827 | 1.048 / 1.082 |
| Display alpha 0.1 with isolated TV adjustment | 1.129 / 0.847 | 0.989 / 1.034 | 1.048 / 1.082 |
| Repeated frame with TV adjustment | 1.129 / 0.847 | 0.989 / 1.034 | 1.048 / 1.082 |

The door saturation remains below 0.85 in both runs. The lower and upper windows pass together. This fixed-day diagnostic uses the exact closed-pose export and assumes a south-facing pane. Moving panes, transparent occlusion, the live day cycle and the #2322/#2372 regression views remain outstanding for a production change.

The initial variant bound a copied tonemapper to the weather actor's post-process component. Changing the component reset the sun direction by 109.210°, so that commandlet run was rejected. The accepted camera/sun proof used a temporary edit to the active tonemapper graph in the isolated copy instead.
