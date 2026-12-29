# Smulor, damm och dammsugarens lampa när möblerna döljs

I [#3414](https://github.com/solwation/lunden-3d-apartment/issues/3414)
lämnade **Möbler och prylar** kvar smulor i luften ovanför golvet, damm på
golvet och en lysande punkt på väggen i Windows. Webben döljer dem tillsammans
med inredningen. När spelaren visar möblerna igen ska smutsen vara kvar.

| Utsnitt med möblerna av | Windows före | Windows efter | Webb |
| --- | --- | --- | --- |
| Soffbord | ![Före vid bordet](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/57ae3b1452f57a37fd74ff927b5526e6ce94264b/docs/verification/3414/before/ue/off-table.png) | ![Efter vid bordet](ue/off-table.png) | ![Webb vid bordet](web/off-table.png) |
| Golv | ![Före på golvet](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/57ae3b1452f57a37fd74ff927b5526e6ce94264b/docs/verification/3414/before/ue/off-floor.png) | ![Efter på golvet](ue/off-floor.png) | ![Webb på golvet](web/off-floor.png) |
| Laddare | ![Före vid väggen](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/57ae3b1452f57a37fd74ff927b5526e6ce94264b/docs/verification/3414/before/ue/off-dock.png) | ![Efter vid väggen](ue/off-dock.png) | ![Webb vid väggen](web/off-dock.png) |

| Utsnitt | Windows på | Webb på | Windows på igen | Webb på igen |
| --- | --- | --- | --- | --- |
| Soffbord | ![Bord](ue/on-table.png) | ![Bord](web/on-table.png) | ![Bord](ue/restored-table.png) | ![Bord](web/restored-table.png) |
| Golv | ![Golv](ue/on-floor.png) | ![Golv](web/on-floor.png) | ![Golv](ue/restored-floor.png) | ![Golv](web/restored-floor.png) |
| Laddare | ![Lampa](ue/on-dock.png) | ![Lampa](web/on-dock.png) | ![Lampa](ue/restored-dock.png) | ![Lampa](web/restored-dock.png) |

## Var hamnar en ny smula?

I [Chromium](web/web.json) faller en smula från 100 cm höjd över soffbordet
vid x 398, y 1056 cm. När bordet syns landar den på skivan 48,4 cm över
golvet. När bordet döljs hamnar den vid spelarens fötter, x 430, y 1056 cm
på golvet. Köksbänken har kvar sin yta på 93 cm i alla tre lägen.
Webbprovet återläser de tre ursprungliga fläckarna efter varje tugga.
Deras sparade värden är identiska genom hela växlingen.

[Windowsprovet](ue/result.json) behåller de två nya smulorna vid fötterna
och på köksbänken genom en omstart medan möblerna är dolda. Varje rad i
`spots` anger sort, yta, mängd och position i centimeter med höjden sist.
Provet matar även in delade fläckar direkt som rumspaket i editorn.
Det testar hur en uppdatering tas emot medan möblerna är av.
Ingen extern spelare deltog.

[Bildprovet för webben](../../../tools/unreal-engine/tests/mess-visibility.cjs)
och [Windowsprovet](../../../tools/unreal-engine/tests/test_furniture_mess.py)
använder horisontell bildvinkel 60° i 960 × 600. De enskilda partiklarna
placeras separat i respektive motor.

## Vad visade Windowsprovet?

I Unreal Editor 5.8.4 före rättningen syntes tre fläckar, åtta partiklar och
laddlampan när möblerna var av. Smulan ovanför det dolda soffbordet stannade
48,4 cm över golvet. Efter rättningen hamnade den vid fötterna på golvet.
Smulan ovanför köksbänken landade på 93 cm i båda proven.

Med möblerna av syntes nu ingen av de fem sparade fläckarna, inga partiklar
och ingen laddlampa, även efter omstart. När möblerna visades igen fanns
alla fem fläckar kvar. I rumsprovet flyttades båda fläckarna från x 364 till
x 374 cm medan de var dolda. Båda syntes på det nya stället vid återgång.
När rummet kopplades bort återkom de fem lokala fläckarna.

Partiklarna på Windowsbilderna kommer från ett provanrop till dammsugarens
sugeffekt. Webbprovet visar smulorna och dammet utan sugeffekt.
