# Kaffebryggning i L1007

Play In Editor på den permanenta kartan `L_Lunden` i Unreal Editor 5.8.4 på Windows. Direct3D 12 använde RTX 3080 med `-RenderOffscreen`. Den isolerade Windows-kopian utgick från `12b21e40`. Den provade källrevisionen var `fa127772`. Projektets ordinarie spelare och E-bindning tog kannan, fyllde den vid köksblandaren och stängde kranen med kannan i handen. Spelaren hällde vattnet i tanken, tog malet kaffe ur burken, fyllde filtret och startade bryggaren. En ny sparprofil användes. Provet återställde de tidigare lokala sparfilerna efter körningen.

- Den ordinarie spelvyn visar den tända bryggaren, vattenbehållaren och kannan på värmeplattan. [Pågående bryggning](brewing-before-restart.png)
- Den randiga koppen står på bänken efter servering. Kannan i handen innehåller återstoden. [Servering](served-coffee.png)
- 22 kontroller passerade utan varningar. Strömavbrottet pausade bryggningen på 4,371 spelsekunder med 0,74290 av tankvattnet kvar och 0,12471 av kannans kapacitet fylld. Alla tre värden var exakt lika i sparfilen. Efter omstart fortsatte processen 0,800 spelsekunder, lika länge som den nya spelvärlden hade gått. En kopp förbrukade en fjärdedels kanna. En andra omstart återställde koppens placering och de båda mängderna. [Mätresultat](result.json)

Den avgränsade Chromium-exporten använde webbens Moccamaster, kaffeburk, skopa, koppmodeller och riktiga köksblandare. Den nya kaffezonen hade 65 nät och 4 052 trianglar. Befintliga fem L1007-GLB-filer var byte för byte identiska mellan de två avgränsade exportkörningarna. Den slutliga zonens SHA-256 var `0df9d2817d09a3afc591f11ef611aa48d88b9f87aae2d9896846f07c2dc08ea6`. [Exportkvitto](export-proof.json)

Den här delkontrollen gäller kaffe från vatten och malet kaffe till servering. Måltider från förvaring till rester, övriga drycker, kyl/frys, häll, ugn, mikrovågsugn, grill och andra apparatfamiljer ingår i det fortsatta arbetet i #2341. Kaffets ljud och övriga webbdetaljer har ännu ingen motsvarande verifiering här.

Kopiera provet till Unreals sökväg för Python Automation i en hydratiserad Windows-kopia och välj det enskilda provet.

```powershell
Copy-Item tools/unreal-engine/tests/test_coffee.py unreal/Lunden/Content/Python/
$env:LUNDEN_VIEWPORT_SIZE = '1280x720'
tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_coffee
```
