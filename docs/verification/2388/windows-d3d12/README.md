# Patio glass on Windows D3D12

The current Windows 0.2.5 source and its complete 14-zone import were verified at revision `9be237228f1bef79ce4c199abeef73439fae9c5a`. The offscreen Windows editor capture ran on a Dell Precision 3551 with a Quadro P620, D3D12 SM6, Lumen and Epic quality. It used the canonical capture helper and disabled Nanite in memory for the capture. The web capture used the same game sources, Three r170 and Chromium Ultra. Its JPEG was byte-identical to the pinned reference. [Web reference](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2388/linux-partial/web-patio-day.jpg)

All three images use the same camera at (230, 1610, 162) cm, yaw −82°, pitch 12°, vertical FOV 72° and 640 × 360 pixels. The date is June 21, 2026 at 14:00 with clear skies and no lamps. The game exposure bias was −1.965037 EV in each pass.

Ratios are Windows divided by web. The original 0.85–1.15 bounds still apply to both mean linear luminance and mean pixel HSV saturation. Each image was measured in the three previously locked rectangles.

| Region | Original luminance | Original saturation | Original passes both | Windows and prior web with opacity zero, luminance / saturation |
| --- | ---: | ---: | --- | --- |
| Patio door | 1.0363 | 0.8350 | No | 1.1276 / 0.8255 |
| Lower window | 0.9460 | 0.9600 | Yes | 0.9899 / 0.5012 |
| Upper window | 1.0131 | 1.3095 | No | 1.0426 / 1.0454 |

With the panes transparent in both captures, the upper window's background falls within both bounds. Its saturation difference therefore depends on the glass contribution. The door and lower window still differ in saturation with the panes transparent. In Windows the original glass lowers saturation at the door and raises it in the lower window compared with the same background at zero opacity.

The transient material inherited the original window material and overrode only opacity. All 35 material slots restored their original asset. The three locked regions differ by at most 0.018 average absolute RGB channel levels between the original and restored Windows frames. There is variation elsewhere in the full frame. The native and wrapper exit codes were zero. Checksums for the authored assets, generated packages and imports all matched before and after, and the Windows checkout remained clean. [Artifact integrity](artifact-integrity.json)

This probe leaves #2388 open. The separate web and native color contribution still needs to be measured before selecting a material change.

![Windows original patio glass](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2388/windows-d3d12/patio-original-before.png)

![Windows patio glass with opacity zero, diagnostic](patio-opacity-zero.png)

![Windows patio glass after restoration](patio-original-after.png)
