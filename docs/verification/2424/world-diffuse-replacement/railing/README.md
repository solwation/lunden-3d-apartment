# The global diffuse replacement on the locked river bridge

Stock Windows Unreal Editor 5.8 D3D12/SM6 captured five lighting modes at each of two sun specular scales on the same isolated map as the [world diffuse trial](../README.md). Each mode had both the ordinary imported rail and a paired neutral rail with linear .04 RGB, zero metalness and specularity, and the same .55 roughness. The neutral rail used a temporary instance of the same original imported material, and the component's ordinary binding was restored after each shot. The lower sun specular scale is the .53 measured from the [actual direct-sun comparison](../../direct-sun-parity/README.md).

The same [four lock masks](../../../2391/crops.json), the [same linear normalization](../../../2391/normalise.py), and the [pinned ordinary/neutral web images](../../direct-sun-parity/README.md) were used. Each persistent SceneCapture provided frames 24 and 192. The table reports the worst absolute normalized channel deviation across the three shaded surfaces.

| Global mode | Sun scale 1, frame 24 | Sun scale 1, frame 192 | Sun scale .53, frame 24 | Sun scale .53, frame 192 |
| --- | ---: | ---: | ---: | ---: |
| Stock | 177.2% | 179.2% | 163.0% | 163.1% |
| No IBL | 96.9% | 97.3% | 76.1% | 76.2% |
| Diffuse replacement | 36.7% | 36.8% | 28.0% | 28.1% |
| Diffuse replacement, GI off | 24.6% | 24.6% | **9.1%** | **9.1%** |
| 5% native cubemap with diffuse replacement, GI on, guess | 43.9% | 44.0% | 34.5% | 34.5% |

With the diffuse replacement, GI off and sun specular scale .53, the final normalized deviations are +3.2/+4.6/+2.8% on the lower shaded face, +3.1/+4.1/+2.4% on the post, and +9.1/+5.4/+4.5% on the upper shaded face. The sunlit lower-rail top is the separate fourth mask. It has deviations +12.5/+8.2/+6.6% and is outside the shaded-face gate's scope.

The selected global lighting mode passes the shaded rail gate in this controlled experiment. Its earlier [rug result](../README.md) remained .734 of the web luminance, below .80. The effect of subsequent shared-light changes on the bridge still has to be measured with the same neutral pairs. #2424 and #2391 remain open.

All 20 shots and 40 images completed. The native process and runner returned 0 and all 5,559 expected files, including 259 authored read-only packages, kept their exact bytes. [Paired measurement results](score.json), [actual material and sun values](normalization-readbacks.json), and [PNG stream receipts](image-streams.json) accompany the selected whole images.
