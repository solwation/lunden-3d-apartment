# Fresh Windows exterior lighting and material coverage

The stock Unreal 5.8.4 D3D12 experiment used the same #2548 map and verified its actual saved material copies. Source diffuse used the same function as the rug and palm draw. Fifteen hedge slots and one bridge steel slot were selected by exported mesh and material identity. The comparison used the locked #2411 hedge rectangle, the four #2391 rail rectangles and unchanged camera, date, time and clear weather. The source directional light remained at 2.333333 lux. The gloss A/B changed only that light's specular scale between 1 and 0, with RGB, direction, intensity and flags verified in the final world.

| Hedge relative to web | Luminance | R/B | Saturation |
| --- | ---: | ---: | ---: |
| Ordinary Unreal | 1.11445 | 0.52885 | 0.68417 |
| Source diffuse | 0.85571 | 0.95394 | 0.98056 |
| Source diffuse and fill with gloss | 0.94386 | 0.84191 | 0.93490 |
| Source diffuse and fill with specular scale 0 | 0.92923 | 0.92901 | 0.97181 |

The hedge passes its ±15% color bounds with specular scale 0. In the fixed underside parasol rectangle the bright band went away, with approximately 0.0050 times the luminance of the specular-on variant. The surrounding experimental scene still lacks ambient replacement on unselected materials. With specular scale 0 the rug remained within its 0.80–1.25 luminance interval at 0.844705 of the web reference.

The bridge comparison also captured lossless 640×360 images with the same neutral matte linear 0.04 rail material in the two engines, matching the #2391 reference rule. The normalized candidate still fails the ±10% rail limit. Its worst shaded channel is 38.3%, compared with 180.7% in the ordinary image using the same denominator. The displayed rail and neutral reference used the same candidate lighting. The neutral Unreal material divided out the bicycle bridge's actual exported vertex RGB before assigning 0.04. The first scoring invocation fed the wrong text columns to the historical script and produced no lines. The final invocation used the original column format, required all four regions and the decision line, and ran the existing normalization implementation with its original tolerances.

## Material census

The separate read-only NullRHI census loaded the actual saved map and matched all 14 imported GLB fingerprints. It saw 8,431 actors, 6,224 effective material slots and 917 groups. There were 4,133 structurally supported source-lit adapter candidates and 564 source Basic slots already unlit. Another 1,511 authored or custom slots were already unlit and need an explicit policy designation. Six unlit tap splash slots use their authored water-effect path. Ten genuinely lit slots lack recognized source keys, comprising two shower streams, four tap levers and four basin streams. The scanner already resolved 26 alternate curtain parts back to exact originals.

The two D3D12 batches recorded 14 and eight original images and exited 0 at all three layers. The NullRHI control also exited 0. At postflight all 5,559 watched scene, import and trial inputs retained exact hashes and all 259 LFS packages remained read-only. Source Ambient remains disabled globally. Wider material binding, window and curtain integration and whole-scene acceptance are open.

[Exterior measurements](exterior-measurements.json), [normalized bridge measurements](bridge-normalized-candidate.txt), [neutral controls and rug measurements](bridge-rug-measurements.json), [census summary](material-census-summary.json) and [input guard](postflight.json).
