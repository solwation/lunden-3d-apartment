# Teckningar på kyl- och frysdörrarna och webbens tejpram i Unreal (#2638)

Utgångspunkt `4c6aa786` (webb och Worker oförändrade), Unreal Engine 5.8.4 och .NET SDK 10 på Windows.
`BPC_LundenDrawings`, `BP_LundenDrawing` och `M_LundenDrawing` byggdes om med
`run-python.ps1 tools/unreal-engine/python/build_drawings.py` (kartan och `measurements.json` från exporten `a1b19858`).

## Vad som ändrats

- Launcherns `DrawingPose.ToWire` skickar nu också teckningar med `surface` `fridge`/`freezer`, med läget i dörrens
  egen ram, och lägger till ytan och `time` sist i raden (15 fält).
- `ApplyRow` räknar om en dörrteckning genom dörrpivotens aktuella läge och fäster den på pivoten, så den svänger med
  dörren. En teckning som flyttas tillbaka till en vägg lossnar.
- Spelaren kan tejpa upp ett ark på kyl- och frysdörren. Posten får `surface` och `pos`/`normal` i dörrens ram, som
  webbens `tape()` skriver dem.
- Uppsatta teckningar ritas som webbens affischduk: pappret, den tunna kanten och fyra tejpbitar från webbens seedade
  slump (`time`), så tejpen ligger likadant i båda. Det gäller också väggteckningar (#2856). I handen och på skrivbordet
  syns bara arket.

## Prov

`dotnet test unreal/Launcher.Tests/Lunden.Launcher.Tests.csproj --filter FullyQualifiedName~DrawingCloudTests` med
stock `UnrealEditor-Cmd.exe`, en ny lokal `cloudflare/dev.mjs` på loopback (aldrig produktionens Worker) och
`LUNDEN_DRAWINGS_TEST_KEEP`: 2 av 2 godkända. Utan editorn: 2 av 2. PIE-delen (`test_drawings`) gör nu också detta:

- En syntetisk teckning per dörr läggs upp via Workern. Var och en sitter på sin dörrs ram (0,0 cm avvikelse) stängd,
  öppen (kylen −105°, frysen 90°) och stängd igen.
- Spelaren tar ett ark vid skrivbordet och tejpar det på kyldörren. Workern får `surface: "fridge"`,
  `pos` [0,297, 0,85, −0,0598] och `normal` [0, 0, −1], alltså dörrens ram. Arket följer med när dörren öppnas.
- Efter en omstart av PIE sitter teckningarna på sina dörrar igen.
- Väggflödet från #2637 (tejpa, flytta, kasta) är fortfarande grönt.

Webbläsaren (`tools/drawingdoors2638browser.cjs` via `tools/browsertest.sh`, ny profil) läste samma Worker. Den
fotograferade från samma pose som Unreal (öga 405, 345, 162 cm, söderut, −6°). Världslägena stämmer på 0,0 cm för båda
dörrarna, stängda och öppna, och normalerna pekar åt samma håll (skalärprodukt ≥ 0,9999).
[Maskinläsbart resultat](result.json)

| Webben | Unreal |
|---|---|
| ![Webben: stängda dörrar](web-doors-closed.png) | ![Unreal: stängda dörrar](native-doors-closed.png) |
| ![Webben: öppna dörrar](web-doors-open.png) | ![Unreal: öppna dörrar](native-doors-open.png) |

Unrealbilden av stängda dörrar togs innan spelaren tejpade sitt ark på kyldörren. Därför har webbens bild ett tredje
ark (huset nere till höger). Arkets läge är kontrollerat med siffror, inte i bilden. I öppet läge vänder teckningarna
utåt och syns inte från den här posen i någon av bilderna.

![Unreal: väggteckningen från #2637 med tejpbitar i hörnen](native-wall-drawing-tape.png)

## Andra synliga skillnader i bilderna

- Kylens och frysens stål är mörkgrått i Unreal och ljust i webben.
- Webbens lappar på kyldörren (att göra-listan) finns inte i Unreal.
- Texten på ändringslappen på frysen går inte att läsa i Unreal.
- Innehållet skiljer sig: mjölken, kycklingen och burkarna i kylen och fiskpinnarna och den orange påsen i frysen
  saknas i Unreal.
- Airfryern på bänken till vänster saknas i Unreal.
- Tavlan till höger är brun och vit i webben, svart och vit i Unreal.
- QR-rutan finns bara i webben (gränssnitt).

## Inte portat än

Avståndet till ändringslappen på frysdörren (`overNote`), gränsen på 30 teckningar och omförsök (#2855) och kritorna
(#2854).
