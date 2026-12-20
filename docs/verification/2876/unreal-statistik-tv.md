# Tv / dator på i Unreal (#2876)

När spelaren använder E vid en tv i lägenheten (eller motsvarande handkontrollsknapp) anropar tv:ns vanliga indatagraf `UseScreen`. Ett godkänt lokalt tryck som faktiskt slår på tv:n räknas, enligt `src/main.js` och webbens rad `tv + pc` i `src/stats.js`. Varje påslag läggs till i `tv`. Tv:ns ID skiljer första påslaget från senare påslag av samma apparat när poängen räknas. Avslag, kanalbyte, fjärrkontroll och mottaget tillstånd från det delade rummet ger ingen ökning.

`sync-import.ps1` kör `build_lounge_tv.py`, som genererar `BP_LundenLoungeTV` och verifierar placeringen av alla tre tv-apparater i L1007. Tv-kontrollern ingår i den genererade nivån. Den versionshanterade `BPC_LundenStats` läser och visar summan från statistikavtalet. Båda Blueprint-byggkontrollerna kördes i Unreal 5.8.4.

Webbens `pc` räknas när den lokala speldatorns reservväg slår på skärmen efter att `ComputerHub.show` avstått. Den delade appstarten och laptopen passerar andra grenar i webbkoden. Unreals speldator öppnar redan ett lokalt Klossar-spel utan rum, och har ett strömläge via det delade rummet. Det lokala av/på-flöde som webben räknar återstår därför under #2876. Skillnaden i det befintliga datorflödet dokumenterades i [leveransen för #3024](https://github.com/solwation/lunden-3d-apartment/issues/3024#issuecomment-7870572684). [#3221](https://github.com/solwation/lunden-3d-apartment/issues/3221) gäller fler appar och en annan dator.

Det fokuserade Unreal-provet klarade alla 22 kontroller. Provet använde E för två påslag, startade om spelet med samma isolerade sparplats och läste `tv=2` samt en unik tv. Tre syntetiska PC-händelser lades till via sparningen för att kontrollera summan. Statistikmenyn visade `Tv / dator på 5` efter omstart. [Maskinläsbart provresultat](unreal-result-tv.json).

`stats-contract --check` och `score-contract --check` godkändes. Det äldre `tv-contract --check` rapporterade att kontrollsummorna för `src/config.js` och `src/furniture.js` behövde uppdateras redan i basrevisionen `263b10cc1`. Det rekonstruerade tv-kontraktet hade samma tv-apparater, program och provvärden.

![Statistikmenyn i Unreal visar Tv / dator på](unreal-statistik-tv.png)
