# Soffans varmgula ljus, #2447

Windows Unreal 5.8.4 (D3D12), produktionskälla `00403556ec8ea691b563eb718756e1344fad0aea`.
Klart väder den 21 juni 2026 kl. 14, lampor av. Kameran från #2310 är i (332, 935, 162) cm med yaw 90°, pitch −38° och horisontell bildvinkel 104,505°. [Fångstdata](capture.json) anger exponering och laddade nivåer. SceneCapture körde med Nanite av i minnet. UnrealEditor-Cmd gav kod 0, en bild och inga fångst- eller shaderfel.

| Källa | Högra ryggens nedre del mot dess övre del | Högra sitsens bakre del mot dess främre del |
| --- | ---: | ---: |
| Webben, samma [fruktskålsvy](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2394/web/fruit-bowl.jpg) från #2394 | 20,31 | 2,13 |
| [Windows Unreal](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2447/unreal-fruit-bowl.png) | 17,33 | 2,08 |
| Rapporterad Unreal-vy från #2429 | 0,39 | −1,14 |

Värdena är skillnaden mellan utsnittens medelvärden av (R+G)/2−B i 8-bitars sRGB. Rektanglarna anges som x0, y0, x1, y1 med övre gräns utesluten. Ryggens nedre del (302, 112, 334, 126), ryggens övre del (302, 95, 334, 106), bakre sits (288, 139, 332, 149), främre sits (288, 154, 332, 164). Två av de tre varmaste rutorna om 5 × 5 px på högra ryggen har samma centrum i båda nya bilderna, (329, 123) och (334, 123).

Den riktade varmgula fläcken är synlig i höger ryggdyna och svagare på höger sits. Produktkoden är densamma som för provet. Färg och detaljteckning på övrigt tyg, matta och bord har egen uppföljning. Se även #2446 (fjärrkontrollen), #2459 (glas), #2428 (tegel), #2462 (grill), #2487 (golv) och #2476 (bildkamerans transparens).
