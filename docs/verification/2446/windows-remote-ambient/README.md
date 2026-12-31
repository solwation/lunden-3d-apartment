# Fjärrkontrollens hölje i den rättade fruktskålsvyn

Samma 1 440 × 810-kamera den 21 juni 2026 kl. 14.00, klart väder och lampor av. Windows Unreal 5.8.4, D3D12 SM6. Webben använder den publicerade skuggmottagningen från #2507. Webbläsarens strålprov mot fjärrkontrollen låste 107 inre pixlar på höljets ovansida och uteslöt knappar och kanter. Samma kamera och positionsbundna pixlar användes i Windows.

Den laddade Unreal-delen är `furn_remote_l0_x398_z1072__1`. Dess effektiva basfärg #17181b, roughness 0,55, metalness 0,1 och världsläge matchar webben.

| Ljusläge | Genomsnittligt RGB på 8-bitarsskalan | Linjär luminans |
| --- | ---: | ---: |
| Webb med #2507 | 2,00 / 3,00 / 9,00 | 0,000978 |
| Unreal, ordinarie | 40,07 / 44,36 / 50,02 | 0,025121 |
| Unreal, hemisfärkubens intensitet 0 | 3,44 / 1,56 / 0,00 | 0,000561 |
| Unreal, direkt solintensitet 0 | 40,07 / 44,36 / 50,02 | 0,025121 |

Hemisfärkuben står för merparten av överljuset i provet. När dess intensitet stängs av sjunker höljets mätta luminans 97,8 % och 107 av 107 pixlar ändras. Att stänga av den direkta solen lämnar samtliga 107 pixlar exakt lika. Avstängd kub ger fortfarande en färgskillnad och är olämplig som global åtgärd enligt #2437.

En oförändrad kontroll och båda återställda bilderna matchar originalet pixel för pixel. Windows avslutades med kod 0 och hela Content-hashlistan matchade före och efter.

![Höljet på webben och i Unreal med separata ljusprov](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2446/windows-remote-ambient/comparison.png)

[Hel webbild](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2446/windows-remote-ambient/web-fruit-bowl.png) · [Hel Unreal-bild](https://github.com/solwation/lunden-3d-apartment/blob/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2446/windows-remote-ambient/unreal-fruit-bowl.png) · [Färgdata](measurements.json) · [Webbens mätmask](web-readback.json) · [Unreal-avläsning](native-readback.json).
