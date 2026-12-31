# Tegelfasader på avstånd i den sparade Windows-kartan

Två låsta kameror från #2393 jämför 1 440 × 810 under klart väder den 21 juni 2026 kl. 14. Webbreferensen är tagen i desktop Ultra från revision 87b1518bf31d1de1a88f42ff3a959acf182b11c2. Windowsbilderna kommer från UE 5.8.4 med D3D12/SM6 och de virtuella skuggkartorna från den sparade kartan. [Kameror, utsnitt och gränser](../locked-acceptance.json).

Den tidigare integreringen ger tre avståndsutsnitt med tegel-L* över gränsen. I grundfärgsbufferten passerar alla fyra tegel-L*-värden. När enbart solen släcks är medelvärdet av den visade linjära luminansen i avståndsutsnitten 17,6–23,7 procent högre i Unreal. På Hus L är solens uppmätta bidrag nära samma i båda motorerna. Det gemensamma ljusprovet klarade tegelkraven men överskred gränsen på palmens blå kanal och häckens R/B. De samlade mätningarna finns i [diagnostiken](diagnostics.md).

Tegelfiltret går över till ett normaliserat tält för upplösta fogar när pixelns fotavtryck ökar i förhållande till källans texelbredd. Den kalibrerade boxen används vid närbilder och för fogar som blir för smala i bild. Shadern läser materialets befintliga FilterBrick och kalibrerar den diffusa responsen via materialocklusion. Den använder Daylight och Overcast från den befintliga vädersamlingen. 0,84 för klart dagsljus och filtertrösklarna är kalibreringsvärden för de låsta referenserna.

Alla 18 tegelmått hamnar inom 0,90–1,10 med den ordinarie bildinställningen, där provverktyget använder konventionella mesh-LOD:er. Värdena anger Unreal dividerat med webben.

| Utsnitt | Fogandel | Fog-L* | Tegel-L* |
| --- | ---: | ---: | ---: |
| Entré A, långt | 1,0662 | 0,9597 | 1,0430 |
| Hus A, mellan | 1,0657 | 0,9770 | 1,0543 |
| Hus L, långt | 1,0136 | 0,9608 | 1,0860 |
| Hus L, mellan | 0,9555 | 0,9877 | 1,0416 |
| Entré A, nära | 1,0648 | 1,0258 | 0,9729 |
| Hus A, nära | 0,9572 | 1,0129 | 0,9580 |

Den nativa byggningen skrev ett material och behöll 61. Det separata materialprovet verifierade alla 62. En full synk och export kontrollerade 14 zoner i 15 steg. Därefter verifierades 5 551 oförändrade indata och 259 skrivskyddade paket. [Materialavläsningen](material-readback.json) dokumenterar de faktiska materialplatserna. Klart dagsljus använde Daylight=1 och Overcast=0, natt 0 och 0 och regn 1 och 1.

Samtliga 18 [ljuskontroller](light-controls.json) från #2424 klarade sina gränser, inklusive palmen och häcken. De största skillnaderna i [lägenhets- och START-kontrollerna](apartment-deltas.json) var 0,0006 i luminans, 0,1 på sRGB-skalan 0–255 och 0,001 i R/B. De redan kända gardinvärdena i #2560 ligger kvar utanför sina absoluta gränser.

Med Nanite kvar i bildprovet passerar fem av sex utsnitt. I det sjätte korsar ljusa trianglar utsnittet Hus L långt, där tidigare karta gav 1,9882 / 1,4226 / 1,3308 och den uppdaterade ger 1,9732 / 1,4240 / 1,2770. [Gårdsbild före](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/unreal-nanite-stock-courtyard.png) och [efter](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/unreal-nanite-courtyard.png) visar trianglar på samma platser. #2547 följer felet i bildprovet och verifiering av den paketerade spelvyn. [Entré A före](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/unreal-nanite-stock-entrance-a.png) och [efter](https://github.com/solwation/lunden-3d-apartment/blob/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/unreal-nanite-entrance-a.png) finns också sparade.

De kompletta bildrutorna visar båda gårdsfasaderna och båda lägena vid entré A. Källbilderna öppnades i full upplösning för moirébedömningen.

| Vy | Webbreferens | Sparad Windows-karta |
| --- | --- | --- |
| Gård | ![Gården på webben](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/web-courtyard.jpg) | ![Gården i Windows](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/unreal-courtyard.png) |
| Entré A | ![Entré A på webben](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/web-entrance-a.jpg) | ![Entré A i Windows](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2428/windows-saved-material/unreal-entrance-a.png) |
