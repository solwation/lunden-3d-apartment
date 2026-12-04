# Windows 0.2.14

Innehåll 16 och signerad startapp 0.2.2 byggdes från `a5980d93650a2736a6b75106585a942ea476a0b6`. Den kanoniska exporten omfattade 19 filer, 9 835 nod-ID:n och 353 källor. Unreal 5.8.4 verifierade samtliga 18 importzoner. `gard-kanel` matchade exportens SHA-256 och 17 sparade skelettpaket. Windows IoStore innehöll möbleringsmottagaren, vattningskomponenten, Kanels rigg, gång- och viloklipp samt deras nivåer. Alla 286 källpaket i Git LFS behöll sina hashvärden genom bygget. [Käll- och byggversioner](provenance.json) · [Importgrind](build-info.json) · [Kanels 17 pakethashar](import-stamp-gard-kanel.json) · [Kokade paket](cooked-packages.txt)

## Signerade uppgraderingar

Test och stabil har egna isolerade Windowsinstallationer och syntetiska profiler. För varje kanal verifieras den signerade 0.2.13-payloaden, den verkliga signerade byteshjälparen, de nedladdade 0.2.14-filerna och den verifierade 0.2.13-reserven. Sparobjektets pose, inventariet och `bUseVSync=True` jämförs över uppgraderingen och spelstarterna. Windows App Control avvisade den separata testassemblyn. Provets signerade hanterade uppdateringskod och möbelbrygga kördes därför i WSL över den isolerade disken. Windows körde den signerade byteshjälparen, verifierade Authenticode och startade samma orörda Shipping-motor som följer med utgåvan.

## Återläsning i det installerade spelet

Shipping läste garderobsblommans verkliga ID och en syntetisk lokal Worker-pose framför kameran vid vanlig spawn. De två spelstarterna med brygga visade växten på samma plats. Kontrollstarten utan brygga visade samma miljö utan den syntetiska placeringen. Ingen spelprocess hade ett huvudfönster. Alla körde D3D12 med ljudet avstängt. Testkameran hoppar över startmenyn för att direkt mäta den ordinarie spelkartan.

| Kanal | Lokal Worker-pose | Efter omstart | Offlinekontroll |
| --- | --- | --- | --- |
| Test | [Bild](furniture-test-visible.png) | [Bild](furniture-test-restart.png) | [Bild](furniture-test-offline.png) |
| Stabil | [Bild](furniture-stable-visible.png) | [Bild](furniture-stable-restart.png) | [Bild](furniture-stable-offline.png) |

Vattningens handflöde och sparade jord, Kanels patrull och vila samt flytt och textilval i L1007 har separata D3D12 PIE-prov. Den fulla ordinarie möbleringskedjan med två klienter följs i #2649. [Möblering](../2339/README.md) · [Vattning](../2342/README.md) · [Kanel](../2344/README.md)

Båda kanalerna hämtade tre signerade innehållsfiler på sammanlagt 396 798 398 byte per uppgradering och återanvände 20 verifierade filer. Spelbildens analys fann 15 806 och 15 821 synliga växtpixlar i test och 15 813 och 15 812 i stabil. 15 774 respektive 15 779 pixlar återkom på samma plats efter omstart. Varje kanal loggade fem lokala möbelanrop innan offlineprovet och noll under offlineprovet. [Testkvitto](windows-test-install.json) · [Stabilt kvitto](windows-stable-install.json)

## Publicering

Det skyddade publiceringsjobbet verifierade anonymt 37 unika objekt på fyra kanaler och gjorde `app-v0.2.14` till senaste utgåva kl. 12:13:14 UTC. Alla åtta senaste manifest- och signaturfiler hämtades och verifierades på nytt. Linux stabil och test ligger kvar på 0.3.5 med innehåll 25. Linuxkanalernas fyra filer är byteidentiska med föregående release. Den signerade Windows-installationsfilen verifierades anonymt mot det senaste stabila manifestet innan länkarna uppdaterades. [Publiceringskvitto](publication.json) · [Manifestens hashvärden](latest-manifests.sha256) · [Skyddat jobb](https://github.com/solwation/lunden-3d-apartment/actions/runs/47331813081) · [Windowsutgåva](https://github.com/solwation/lunden-3d-apartment/releases/tag/app-v0.2.14)
