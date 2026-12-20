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

## Kritans ljud vid ritbordet den 20 december 2026

I Windows-spelet ger en punkt inget skrapljud. När musen dras över arket följer ljudstyrkan dragets längd per bildruta. Kritan kan höras på nytt efter 120 ms. De fem ljuden har filterfrekvenser mellan 2 800 och 4 300 Hz. Webbens filter rör sig steglöst mellan samma ändvärden.

Provet använde ritbordet i Sovrum 3 i den vanliga spelkartan, Unreal Engine 5.8.4 med D3D12 på Windows, från källbasen `61dee5931622dfe14e85e7faf5dc9205fa306290`. Spelaren öppnade ritläget med E och drog kritan över ett tomt ark. Testet använde en isolerad sparplats, körde utan nätbrygga och spelade in kritan genom ljudmixern med högtalarutgången tystad. Kör kommandot för ritpaketen ovan och kör `tools/unreal-engine/run-tests.ps1 -WithRhi -WithSound -Filter Editor.Python.Lunden.test_crayon` med `test_crayon.py` i projektets `Content/Python`.

PCM-topparna var 0 för en punkt, 580 för det korta draget och 1 536 för det långa på en skala till 32 767. Samma värden uppmättes vid två körningar. Spelprovet passerade med befintliga kartvarningar, bland annat om flera riktade ljus. Webbens fem synkprov passerade också.

[Båda dragen som WAV, kort följt av långt](crayon-strokes.wav). Utdraget behåller den starkare främre kanalens samplingsvärden utan nivåjustering.

![Det syntetiska blå kritstrecket på ritbordet](crayon.png)
