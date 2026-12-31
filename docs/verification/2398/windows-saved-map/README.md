# Winter sun on the saved Windows map

The normal saved Windows map from
`e9b3bb2ffe6d4447ba4437753b9dd3c35899a03e` meets the original four locked
color limits. This map uses the source-driven Sun colour, the shared
diffuse environment from #2424 and the direct-sun factor 0.50 from #2391.
The image and PIE runs use the same verified 14-zone import.
[Native runs and guard results](../../2391/saved/native-verification.json)

The original 640 × 360 camera points at the same patio at 14:00 in clear
weather with lamps off. The saved December parasol is folded, and the June
parasol is open. Captures at frames 24 and 192 are byte-identical for each
season. The comparison uses the unmodified web images and the rectangles
locked in the November contract. [Camera readback](cameras.json) ·
[Locked rectangles and web image hashes](../linux-split/locked-solar-contract.json)

| Date | Brick R/B relative to web | Frame R/B relative to web |
| --- | ---: | ---: |
| 24 December | 0.98297 | 1.06228 |
| 21 June | 1.05044 | 0.98380 |

All four ratios meet the inclusive 0.90–1.10 limit. The actual Windows Sun's
maximum linear RGB component deviation from the web rule is 0.001834.
`check-sun.mjs` matched all 150 source values and reported a worst direction
difference of 0.0000° across 24 Sun and Moon directions. [Locked crop values](locked-crops.json)
· [Sun colour readback](solar-source.json) · [Direction and source check](check-sun.txt)

![Web winter](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2398/linux-split/web-patio-christmas.jpg)

![Saved Windows winter](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2398/windows-saved-map/unreal-patio-christmas.png)

![Web summer](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2398/linux-split/web-patio-summer.jpg)

![Saved Windows summer](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2398/windows-saved-map/unreal-patio-summer.png)
