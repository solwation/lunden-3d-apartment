# Lösa brödskivor på bänken och korvbröd på skärbrädan i delat rum (#2341)

Play In Editor på `L_Lunden` i Unreal Editor 5.8 på Windows, renderat utanför skärmen (`-WithRhi -FixedFps 20`),
`test_life_share` steg 7 och 9. Webbens bilder togs med Playwright på samma platser (testets `spots` i
[result.json](result.json): brädan på `spots[0]`, vriden 30°, den lösa skivan på `spots[1]`), sedda från spelarens sida.

| | Unreal | Webben |
|---|---|---|
| En smörad, en gång biten skiva som webben lagt på bänken (`world`) | ![](unreal-slice-laid-loose.png) | ![](web-slice-laid-loose.png) |
| Ett korvbröd som webben lagt på skärbrädans plats 3 | ![](unreal-bun-on-board.png) | ![](web-bun-on-board.png) |

- `test_life_share`: 38/38 kontroller godkända ([resultat](result.json)). Nytt: rummets lösa skiva ligger där webben lade
  den (x, y, z och vridning) och syns; spelets rapport säger samma sak och skickar inget nytt; ett klick tar skivan i
  handen och rapporteras som en ny rapport. Rummets korvbröd ligger på brädans plats 3 i brädans ram, rapporteras som
  `b,8,…,3`, tas med E och rapporteras i handen; rummet äter upp det.
- Launcherprov (Linux `dotnet`): 18/18 godkända, 1 överhoppad (släppaketets signaturprov), för skivor, bröd, korv,
  frysmat och livsprotokollet, med två nya prov i `SharedBoardAndBreadTests.cs`: rader och rapporter för lösa skivor och
  korvbröd på brädan, och en rundtur genom lokal Worker (`cloudflare/dev.mjs`) med webbens egna `Items`/`LifeShare`.
- `test_sandwich` och `test_sausages` godkända, `graph-literals` 2/2, `source-parts` 10/10.

Skillnader i bilderna: Unreal-brädan bär också testets släta skiva på plats 0 (webbens bild har bara brödet); Unreals
korvbröd ligger längs brädan och webbens tvärs (brädans vridning i webbens bild). Spelet lägger själv ännu inte ner en
skiva löst: det är webbens E och väntar på E för mackan i handen (kvar i #2341). Inte provat: handkontroll,
installerat bygge, två riktiga spelare.
