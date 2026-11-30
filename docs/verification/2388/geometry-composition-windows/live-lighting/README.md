# Patio glazing with the live Windows weather collection

These isolated captures use the stock Unreal Editor commandlet in D3D12 SM6 with Epic Lumen on Windows 11 and the Quadro P620. The source and baseline are Windows stable 0.2.5/content7 at `9be237228f1bef79ce4c199abeef73439fae9c5a`. Before and after the test, 5,526 guarded files were byte-identical. The compositor and the TV screen’s specular override were injected in memory for these captures.

The diagnostic reads Daylight, Overcast, Flash, SunDir, MoonDir and MoonPh from the active Unreal weather collection. It applies the source outdoor light and exposure functions, the painted environment, the actual pane poses and source AO in display order. The camera, three rectangles and metric formulas are fixed in ../../linux-partial/locked-acceptance.json. The browser’s 14:00 JPEG reproduces the image hash in that contract. The later shots use the same camera and rectangles for additional comparisons.

| Clear June 21 | Door Y / S | Lower window Y / S | Upper window Y / S |
| --- | --- | --- | --- |
| 14:00 | 1.0432 / 0.8525 | 0.9857 / 1.0376 | 0.9418 / 1.0893 |
| 18:00 | 1.0537 / 0.8613 | 0.9438 / 0.9393 | 0.9312 / 1.0937 |
| 22:00 | 1.7003 / 0.9730 | 1.5595 / 1.0397 | 1.0242 / 1.1773 |

At 22:00 the browser light pool and small lamps were confirmed off. Both engines sampled a daylight factor of approximately 0.12452 and used moon direction. The native background remains brighter than the browser in the two lower openings. The evening results are additional diagnostics and require their own verification if used for game-wide parity. The three locked daytime crops pass in the in-memory diagnostic.
