# Delade väggteckningar i Unreal

Den vanliga spelkontrollern visar teckningar från webbens befintliga Worker när Windows-spelet startas genom den uppdaterade launchern med nätfunktioner aktiva. Launchern hämtar världens teckningar och lämnar bildfiler och placeringar i en privat katalog som lever under spelprocessen. Unreal sätter upp bilden med webbens storlek, centrum, normal och rotation. Flytt uppdaterar samma bildobjekt. Borttagna och utgångna teckningar försvinner vid nästa lyckade uppdatering.

Visaren omfattar väggar och tak i världens koordinater. Webbens lokala teckningar och det privata hemmets bilder behandlas fortfarande enbart av respektive klient. Kyl- och frysdörrarnas lokala koordinater, skrivbordets ritverktyg, tejpramen och redigering i Windows hör till återstående arbete under #2340.

## Bygg och verifiera

Utgångspunkten var `12b21e40fe1665ba04768afd9c3e3c713b565369` med originalets webb- och Worker-filer. Windows körde Unreal Engine 5.8.4 och .NET SDK 10.0. De versionsstyrda paketen för inventariet och sparningen verifierades som oförändrade mot den revisionen.

Kör genereringen i Unreal-projektets byggkopia.

```powershell
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/build_drawings.py
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/build_player.py
.\tools\unreal-engine\run-python.ps1 tools/unreal-engine/python/build_player.py --check
```

`node --test cloudflare/drawing-sync.test.mjs` provar giltiga ändringar, tidsgräns, återspelning och webbklienternas konvergens. `dotnet test unreal/Launcher.Tests/Lunden.Launcher.Tests.csproj --filter FullyQualifiedName~DrawingCloudTests` använder samma Worker med syntetiska bilder och ny loopbackport. Provet täcker vanlig läsning från en andra klient, bildens oföränderlighet under samma id, utbyte av skrivbordspapper och borttagning.

När `LUNDEN_TEST_DRAWINGS_EDITOR` pekar på Unreal-installationens `UnrealEditor-Cmd.exe` kör det sistnämnda kommandot också stock Unreal PIE i `L_Lunden`. `LUNDEN_TEST_DRAWINGS_OUTPUT` anger en ny resultatkatalog. Testet stänger av ljud och använder ett separat användardataområde. Det bekräftar att den ordinarie spelkontrollern hämtar en syntetisk PNG från lokal Worker, behåller samma bildobjekt efter en flytt på 18 cm, återställer senaste placeringen vid omstart och tar bort bilden när den andra klienten raderar den. Inga teckningar i den publika världen används under provet.

Launcherproven gav 2 av 2 godkända på Windows och Worker-proven 5 av 5 godkända. PIE gav ett godkänt prov med en varning från editorns egen anslutningskontroll. Den lokala Worker-fixturen svarade i alla steg. [Maskinläsbart provresultat](native-drawing-result.json)

Den publicerade exporten från utgångspunkten passerade `check-export.mjs` med 17 filer och 9 717 unika noder. Spelarens värden och de 144 delade dörrarnas id:n är identiska mellan den exakta exporten och den varma provmiljön. Fem av provmiljöns GLB-zoner kom från tidigare verifierade delbyggen. Provet täcker den ordinarie ritningsvisaren i PIE. Ett komplett paketerat installationsprov återstår.

![Syntetisk blå teckning i spelarvyn, placerad framför kameran av den isolerade testfixturen](native-shared-drawing.png)
