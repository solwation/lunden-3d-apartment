# Unreal foliage in the courtyard and park (#2449)

The Unreal master samples the web leaf atlas's exact alpha with the web's 0.4 clip threshold. The opacity still drops to zero for leafless months, and the existing annual crown-scale and wind calculations still drive world position. The courtyard evergreens use their corresponding web instance colours.

All views are 1440 × 810 and use the same camera poses, clear weather and 2026-06-21 at 14:00 with lamps off. The web capture runs at Ultra with time frozen. The two Unreal captures use the same composed map, editor version, capture script and locked exposure. Their capture metadata is byte-identical.

- [Courtyard, full view](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2449/courtyard-full.jpg) and [foliage detail](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2449/courtyard-foliage.jpg)
- [Park, full view](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2449/box-wall-b-full.jpg) and [shrub detail](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2449/box-wall-b-foliage.jpg)

| Courtyard crown over brick | Web | Unreal before | Unreal after | After vs web |
| --- | ---: | ---: | ---: | ---: |
| Mean CIE L* of green pixels | 55.961 | 51.267 | 53.112 | −5.09% |
| Share of pixels classified as visible red brick | 53.81% | 66.28% | 55.66% | +3.44% |

Both courtyard measurements fall within 15% of the web result. The fixed crown crop uses normalized bounds (0.812, 0.273, 0.915, 0.330). A green pixel has green at least 5 codes higher than red and 8 higher than blue. A red brick pixel has red at least 14 codes higher than both green and blue. The neighboring unobscured crop registers 100% brick in all three images. CIE L* uses sRGB decoding and D65 luminance. The measured brick share is an image-based estimate of how much of the red background shows through. Changing the red margin from 10 to 20 codes leaves the final relative background difference between +2.00% and +6.27%. Varying the green margins together by up to six codes above or four below the stated values keeps the final relative lightness difference between −5.34% and −4.99%.

At the centre of the isolated park shrub, mean L* rises from 28.690 to 53.309 against the web's 71.537. Its median changes from 17.399 L* below the neighboring grass to 6.416 L* above. The web shrub is 29.445 L* above its neighboring grass. The park view shows the corrected bright-to-dark relationship and the remaining brightness difference.

[Measurements](comparison.json) · [Unreal capture metadata](unreal-capture.json) · [Unreal camera inputs](unreal-scene.json) · [Web camera inputs](web-views.json)

Windows Unreal 5.8.4 ran `Editor.Python.Lunden.test_vegetation` with NullRHI using the candidate's export and materials. The test passed with zero warnings and matched the web colours of all 12 courtyard perennials. It also checked 507 trees, nine hedges and 4,163 foliage instances. See the [automation result](automation.json).
