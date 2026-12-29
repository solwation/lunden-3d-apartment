# Sekretären i Windows · #3422

Jämför [webbprovet](../web/README.md). Samma flytt går från (550, 935) till
(315, 885) cm och vrider sekretären ett kvarts varv. Bilderna är tagna i juni
klockan 12 med samma ögon- och siktpunkter som i webbprovet, 960 × 600 pixlar.
Återanslutningen använder 83° vågrätt synfält för jämförelsen med det gamla
Windowsprovet. De övriga använder 72° lodrätt.

| Efter ändringen | Vad bilden visar |
| --- | --- |
| [Flytt](wall.png) och [omstart utan anslutning](offline.png) | Gamla väggen vid tv:n |
| [Återanslutning](welcome.png) | Samma vägg efter inläsning av tidigare felaktiga sparposter |
| [Ovansidan](top.png) | Ugglan, kaktusen och yuccapalmen |
| [Stora lådan](drawer.png) | Bilen och papperet efter flytt och omstart |
| [Kritorna](crayons.png) | En utdragen liten låda bakom nedfälld klaff |

## Så kördes provet

Med den komponerade kartan i Windowskopian, lägg tillfälligt
`tools/unreal-engine/tests/test_secretary_layout.py` i
`unreal/Lunden/Content/Python`. Kör från projektroten och ta bort testkopian
efteråt.

```powershell
tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_secretary_layout
```

[Protokoll](result.json) och bilder sparas i `unreal/Lunden/Saved/Secretary3422`.
Provet kör tre spelstarter med isolerade sparfiler. Det matar in lokala
möbleringspaket via bryggans CSV-fil och anropar rummets mottagare med
simulerade svar om delade saker. Ingen publik server eller andra spelare deltar.

Första starten provar en ny flytt, anslutning och ytterligare en förflyttning
på två centimeter där gamla och nya lådlägen överlappar. Andra starten läser
möbleringen utan anslutning. Därefter skriver provet samma typ av felaktiga
sparposter som uppstod i den gamla versionen, där alla 29 saker låg som lösa
föremål vid sina flyttade fack. Tredje starten läser tillbaka dem utan
nollställning. Provet jämför läge, riktning och infästning vid lådfronterna
för elva vanliga saker och arton möjliga fynd i den hemliga lådan.

Provet öppnar alla åtta lådor, tar bilen och lägger tillbaka den. Stängd
låda hindrar retur. Vid nästa flytt och vridning behåller spelaren papperet
i handen, ugglan är hos en annan spelare och bilen ligger kvar på golvet.
Returerna ska följa den nya möbleringen även om anslutningen bryts.
Provet jämför dessutom yuccapalmens jord, siktmål och vattenstrålens
slutpunkt med deras ursprungliga lägen i möbelns koordinatsystem.
Det kontrollerar att de andra krukornas slutpunkter ligger kvar.

## Bildjämförelse

I båda versionerna är väggen tom. Den röda bilen ligger till vänster om
papperet, och kritorna ligger till vänster om de tre kulorna i den lilla lådan.
På webben har bilen redan lagts på golvet när bilden av kritorna tas. I
Windowsprovet sker det först vid nästa flytt. På Windows syns också svagare
träådring, mörkare lådbottnar och mindre tydlig skugga under sekretären
(#3095, #3096).

## Resultat den 29 december 2026

77 av 77 kontroller godkända i Windows PIE. Alla 29 lådsaker återfick sin
infästning efter inläsning av äldre sparposter. Största lägesfelet blev
0,0071 cm. Vattenstrålens mål gick från (539, 913, 116,8) till
(293, 896, 116,8) cm och sedan till (272,222, 833,335, 116,8) cm vid
nästa vridning. Övriga krukors mål förblev oförändrade.

Den hemliga lådan gav en teckensnittsvarning om saknat U+1F92B (#3097).
Båda byggkontrollerna var gröna i nystartad editor. Åtta automatiska
kontraktsprov för delade saker och basket samt tio prov för sparisolering
gick igenom. Basketens separata spelprov ingick inte i denna körning.
