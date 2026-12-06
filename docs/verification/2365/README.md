# Rumsnotiser i Unreal · #2365

Den vanliga spelrumsanslutningen visar korta notiser när andra spelare kommer in och lämnar. Första ögonblicksbilden, egna spelaren och korta återbesök passerar tyst. Visningsytan är tillfällig, använder publika visningsnamn och låter spelets ordinarie inmatning fortsätta.

## Verifiering 4 december 2026

- Windows Unreal 5.8.4, D3D12, dolt och tyst PIE på `L_Lunden`. Produktkod `d44cb9939a2f7aa74101bd60b0bab01fd4075c83`, bildfixtur `3ddcf81c468ea8cd540052ce3914b5ba253b363c`. En installerad klocka och en Kanel fanns kvar.
- Den befintliga byggkedjan bygger och öppnar den genererade gårdsnivån. Alla fyra bygg- och återöppningskontroller passerade, inklusive referenserna som cooken behöver. Alla 295 versionsstyrda Unreal-paket och alla fyra berörda genererade paket hade oförändrade kontrollsummor efter spelproven.
- Ordinarie **W** flyttade spelaren **18,822 cm** medan notisen syntes och pekarfokus låg kvar i spelet. Samma spelruta visade både ankomst och avfärd. Den gömdes när den lokala filen togs bort och gick också ut på egen timer när testfilen låg kvar. Ett oförändrat gammalt paket dök inte upp på nytt. [Mätkvitto](room-notices.json)
- 4/4 .NET-prov med syntetiska roller, verklig lokal WebSocket till startappens brygga och den befintliga lokala Workerns återkomst. 6/6 aktuella webbtester. Officiell webbexport från `8bb3bf8f240450a0b10aa74cce1bb5a47239e0a5` verifierad på kandidaten med 24 filer, 10 053 unika noder och 378 källor.

Unreal-provet läste syntetiska paket i samma lokala filformat som .NET-proven verifierade. Den installerade startappen 0.2.2 skriver ännu ingen notisfil. Den nya bryggan behöver ingå i nästa samlade signerade prov av startappen och spelet. [Sanerad täckningsöversikt](coverage.md)

## Originalbilder

Samma ordinarie spelkamera, med syntetiskt dagsljus för läsbarheten. De tre PNG-originalen är 1280 × 720 och innehåller Unreal-redigerarens vanliga PIE-ram. [Kontrollsummor](captures.sha256)

![Spelbild före den första notisen](01-before.png)

![Spelbild med en grupperad ankomstnotis](02-arrival.png)

![Spelbild med en avskedsnotis](03-departure.png)

Module audit from 2026-12-06: [inventory-2026-12-06.md](inventory-2026-12-06.md), entry load check [entry-load.json](entry-load.json).
