# Windows 0.2.13 med innehåll 15

Windowsutgåvan byggdes från `b81083ad04a50e92041e63017bd2c47b2a721fec` i Unreal Engine 5.8.4. Den innehåller den ordinarie visaren för delade ritningar, kaffebryggningen i L1007 och menyn Topplistor. Startappen är 0.2.1. [Delade ritningar](../2340/README.md) · [Kaffebryggning](../2341/README.md) · [Topplistor](../2343/README.md)

Den gröna Unreal-kontrollen återanvände den officiella exporten från `def856ac`. De två revisionerna hade samma 335 exportkällor. Exporten hade 18 filer och 9 783 unika nod-ID:n. Jämfört med 0.2.12 var 15 exportfiler byteidentiska. Kaffe tillkom som egen zon. Hus L hade samma geometri och metadata. Den enda bildskillnaden i zonen var högst ett steg på en 8-bitars färgskala. [Unreal CI](https://github.com/solwation/lunden-3d-apartment/actions/runs/47309872606) · [Exportjämförelse](export-comparison.json) · [Källkontroller](source-checks.json)

Alla 283 författade Unrealpaket matchade den låsta revisionen före och efter bygget. De 17 importzonerna och den sammansatta kartan passerade kontrollerna. Cook rapporterade 7 067 paket och sju plattformsundantag. En Zen-varning om namnuppslagning (11001) följdes av lyckat cook- och IoStore-resultat. Arkivet innehåller bland annat L1007:s kollisions- och interaktionsnivåer, kaffebryggaren, ritningsvisaren, menyn Topplistor och inventariet. [Källpaket](authored-packages.tsv) · [Bygginformation](windows-build-info.json) · [Cookresultat](cook-summary.txt) · [Kontroll av kokta paket](cooked-packages.txt)

Den signerade startappen och dess identiska installationsfil kontrollerades med Windows Authenticode. Den faktiska signerade byteshjälparen från 0.2.0 installerade 0.2.1 i en isolerad testinstallation. Den ersatta startappen körde sin ordinarie kommandorad med omdirigerad utdata. De två bryggorna provades från den signerade startappens exakta hanterade assembly mot en loopback-Worker med syntetiska klienter. [Signerad startapp 0.2.1](https://github.com/solwation/lunden-3d-apartment/actions/runs/47311083590) · [Uppdateringens regressionstest](launcher-regression.txt)

Windows App Control stoppade körning av en fristående verifieringsassembly med 0x800711C7. Releaseprovet använde därför den signerade startappens exakta hanterade uppdaterings- och bryggkod på WSL över ett isolerat Windowsfilsystem. Windows egna verktyg verifierade filernas Authenticode-signaturer och startade det faktiska Shipping-spelet. Topplistor i normal meny provades tidigare i dold D3D12 PIE tillsammans med tomt onlineläge och offlinestatus. Det paketerade provet kontrollerade menypaketen och den signerade dataförbindelsen. [Ordinarie menyprov för Topplistor](../2343/README.md)

Kaffets ordinarie E-interaktion, bryggning, sparning och servering kördes i dold D3D12 PIE i #2341. Installationsprovet för 0.2.13 verifierade att kaffeobjektet och köksnivån levererades och att den paketerade världen gick att starta. [Kaffets spelprov](../2341/README.md)

## Signerad uppgradering i testkanalen

Startappen uppgraderades först via den signerade 0.2.0-hjälparen. Det verifierade innehållet i testkanalens ursprungliga 0.2.12/innehåll 14 matchade stabila kanalens spelfiler. Uppgraderingen till 0.2.13/innehåll 15 hämtade tre filer på sammanlagt 396 372 324 byte och återanvände 20 filer. Den signerade 0.2.12-installationen fanns kvar som verifierad reserv. Den syntetiska version 3-profilen behöll sitt ID, sitt namn, den sparade fjärrkontrollens transform, basketbollen i första inventarieplatsen och sin VSync-inställning. [Testsignering](https://github.com/solwation/lunden-3d-apartment/actions/runs/47315711910) · [Testkvitto](windows-test-install.json)

Tre dolda och tysta D3D12-starter provade det paketerade spelet. Testbilden placerades framför kameran i den isolerade världen för att skilja den tydligt från bakgrunden. En syntetisk webbklient publicerade bilden via den lokala Worker-tjänsten och en andra klient läste tillbaka koordinaterna. Bildens centrum flyttades från x 246,0 till x 391,4 i den renderade vyn. Omstarten återställde den till x 391,8. Borttagning gav noll magentapixlar. Den tredje starten kördes utan ritningsbrygga medan bilden fanns kvar i Worker. Varken uppdateraren eller ritningsvisaren gjorde HTTP-anrop i offlinedelen. [Worker-logg](windows-test-worker.txt)

![Syntetisk ritning efter publicering i det installerade spelet](drawing-initial.png)

![Samma syntetiska ritning efter flytten](drawing-moved.png)

![Det installerade spelet i offlineläget](drawing-offline.png)

## Signerad uppgradering i stabila kanalen

En ny isolerad installation gick från stabila 0.2.12/innehåll 14 till 0.2.13/innehåll 15. De tre hämtade filerna, de 20 återanvända filerna och den verifierade reservversionen matchade testresultatet. Version 3-profilen och VSync-inställningen bestod även här. Tre dolda och tysta D3D12-starter gav en bildflytt från x 246,1 till x 391,8 och återställning till x 392,0 efter omstart. Efter borttagningen återstod 15 bakgrundspixlar i färgmätningen, under gränsen 30. Offlineläget gav noll magentapixlar och gjorde inga HTTP-anrop till uppdateraren eller ritningstjänsten. [Stabil signering](https://github.com/solwation/lunden-3d-apartment/actions/runs/47317354564) · [Stabilt kvitto](windows-stable-install.json) · [Stabil Worker-logg](windows-stable-worker.txt)

![Syntetisk ritning efter flytten i den stabila installationen](drawing-stable-moved.png)

![Stabila installationen i offlineläget](drawing-stable-offline.png)

## Publicering

Det skyddade jobbet verifierade 37 unika objekt på totalt 1 600 657 232 byte över alla fyra kanaler. Det markerade `app-v0.2.13` som senaste utgåva den 4 december 2026 kl. 10:47:49 UTC. Alla åtta manifest- och signaturfiler hämtades sedan anonymt via latest. Windows stabil och test verifierades som 0.2.13/innehåll 15. Linux stabil och test verifierades som 0.3.5/innehåll 25. Båda Linuxmanifesten och båda Linuxsignaturerna är byteidentiska med 0.2.12-utgåvans filer. [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.13) · [Skyddat publiceringsjobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/47318935819) · [Kontrollsummor](latest-manifests.sha256) · [Versionsanteckningar](release-notes.md)
