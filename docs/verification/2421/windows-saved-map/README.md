# Den sparade natten vid START i Windows

START den 16 november 2026 kl. 18.15, klart väder, 640 × 360. Kameran stod vid x 287,5 cm, y −1200 cm och z 162 cm med yaw 90°, pitch 8° och horisontellt synfält 104,50487°. Bilderna använder spelets låsta exponering. [Webbreferensen](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-display-wash/web-start-night.jpg) och [de sju mätområdena](../windows-display-wash/crops.json) är desamma som i fasadskenets tidigare Windowsprov.

![Webben](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-display-wash/web-start-night.jpg)

![Unreal före nattjusteringen](unreal-start-night-before.png)

![Unreal med den sparade nattjusteringen](unreal-start-night.png)

| Utsnitt | Y före / webb | Y efter / webb | R/B före | R/B efter | R/B webb |
| --- | ---: | ---: | ---: | ---: | ---: |
| Himmel | 0,989 | 0,989 | 0,644 | 0,644 | 0,621 |
| Övre puts på Hus L | 1,941 | 1,024 | 0,902 | 0,911 | 1,167 |
| Bollplan | 0,401 | 1,150 | 0,155 | 0,032 | 0,030 |
| Entrésken 1 | 1,104 | 1,104 | 2,255 | 2,255 | 2,111 |
| Entrésken 2 | 1,148 | 1,148 | 2,329 | 2,329 | 2,107 |
| Entrésken 3 | 1,157 | 1,157 | 2,344 | 2,344 | 2,212 |
| Vänstra grannfönstret | 0,557 | 0,557 | 1,198 | 1,198 | 1,139 |

Y är linjär Rec. 709-luminans. R/B är kvoten mellan medelvärdena för röd och blå kodad bildkanal. Himlen klarar ärendets gräns 0,8–1,25 gånger webbens luminans. Grannfönstret syns tänt. Entréerna visar det brunrosa fasadskenet från den tidigare ändringen. Putsen är fortfarande kallare än webben och planen har något högre luminans inom den valda mätmasken. Nyansen utgår från en avgränsad kalibrering av tre materialbindningar i den låsta vyn.

Importen kopierar den befintliga vertexfärgsputsen på Hus L och låter dess befintliga ocklusion gå från 0,5 gånger ursprungsvärdet i mörker till ursprungsvärdet i dagsljus. Gårdsasfaltens linjära färg får faktorerna 0,60 / 1,05 / 1,70 i mörker innanför bollplanens källmått, med 50 cm mjuk kant. Asfaltens färg och källa bevaras i dagsljus. Faktorerna och kantbredden är provkalibrerade värden. Den exporterade asfalten saknar källans färgtextur och använder fortfarande Unreal-materialets befintliga asfalt. Bara de två markdelarna som korsar planen får materialkopian. Färgblandningen lämnar marken utanför planens yta vid sitt ordinarie värde.

## Dags- och lägenhetskontroller

![START den 21 juni kl. 14](unreal-start-day.png)

START och vardagsrummet kl. 14 var pixelidentiska med den föregående sparade kartan i bildruta 24 och 192. I de tre kvällsvyerna var den största medeländringen 0,0047 steg per åttabitarskanal. Samtliga uppmätta utsnitt i lägenheten hade samma avrundade värden som före nattjusteringen. Vitrinskåpets luminans och nyans, de tre spotutsnitten och de fyra hela lägenhetsbildernas luminans passerade sina gränser. Vardagsrummets gardin låg kvar på 0,716 gånger webbens luminans dagtid och på 0,836 gånger webbens B/G-kvot på kvällen. Samma två äldre avvikelser uppmättes före importändringen. [Vardagsrum dag](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-saved-map/unreal-living-room-day.png), [vardagsrum kväll](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-saved-map/unreal-living-room-evening.png), [övre plan kväll](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-saved-map/unreal-upper-floor-evening.png), [trappa kväll](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-saved-map/unreal-stairs-evening.png).

## Körning

Ordinarie Windows-synk i Unreal 5.8.4 passerade alla 14 zoner, de härledda nivåerna, kompositionskontrollen och återläsningen. Den verifierade exporten från `ef18464f` gav 9 446 stabila nod-ID:n. Sex nya genererade materialpaket tillhör de tre målzonerna. Samtliga 259 skyddade originalpaket behöll LFS-hash och skrivskydd.

Ny dold D3D12/SM6-process läste `L_Lunden` och de tre sparade materialbindningarna. Det ordinarie referensprovet använde konventionella skuggor och temporär Nanite-fallback i minnet. Bildruta 24 och 192 var pixelidentiska i var och en av de sex vyerna. Efter fotograferingen var samtliga 5 551 innehålls-, export- och stämpelfiler byteidentiska med den synkade kartan.

[Orundade nattmått](night-unrounded.json), [bildmätning](crop-stats.json), [pixeldifferenser](pixel-comparison.json), [kameror och ljus](capture.json), [sparade materialbindningar](saved-state.json) och [paketjämförelse](canonical-package-diff.json).

## Bildprov med Nanite och virtuella skuggkartor

Samma START-kamera kördes två gånger i separata D3D12/SM6-processer. Båda läste `r.Nanite`, `r.Nanite.ProjectEnabled` och `r.Shadow.Virtual.Enable` som 1. Övervåningens luminans gick från 1,865 till 0,994 gånger webben. Bollplanen gick från 0,403 till 1,183 gånger webbens luminans och från R/B 0,154 till 0,034. Himlen låg kvar på 0,981 gånger webben. Bildruta 24 och 192 är byteidentiska i båda körningarna.

Stora fasadtrianglar och smala gröna markstråk syns i båda helbilderna. Fynden gäller det dolda Windows-bildprovet. Fasaderna följs i [#2547](https://github.com/solwation/lunden-3d-apartment/issues/2547) och marken i [#2557](https://github.com/solwation/lunden-3d-apartment/issues/2557).

![Föregående sparade karta med Nanite och virtuella skuggkartor](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-saved-map/unreal-start-night-nanite-before.png)

![Ny sparad karta med Nanite och virtuella skuggkartor](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2421/windows-saved-map/unreal-start-night-nanite.png)

[Renderingsdata](nanite-capture.json), [orundade mått](nanite-unrounded.json) och [verifieringskvitton](verification.json).
