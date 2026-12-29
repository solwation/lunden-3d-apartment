# Kopparna i skåpet (#3419)

I [det tidigare provet av uppdragslappen](../3415/README.md) var hyllan tom
när spelaren dolde prylarna med öppen lucka. Efter omstart och en ny öppning
syntes två vita koppar i bildens högra kant. Nu riktar vi även kameran
rakt mot hyllan så att alla tre platserna syns.

## Webb

`tools/browsertest.sh node tools/unreal-engine/tests/furniture-task-note.cjs`
kör Chromium. Efter att ha provat lappen öppnar provet luckan om den stängts,
siktar på mittenkoppen och använder den om den går att nå. När en kopp tas upp
läggs den tillbaka på hyllan inför nästa steg.

| Inställning | Synliga koppar | Gick att ta upp |
| --- | ---: | --- |
| [På](cups-start.png) | 3 | Ja |
| [Av](cups-off.png) | 0 | Nej |
| [Omladdning med Av](cups-restart.png) | 0 | Nej |
| [På igen](cups-on.png) | 3 | Ja |

[Mätvärdena](cups.json) visar samma tre platser i alla lägen. Webbens spelkod är oförändrad.

## Unreal, Windows

### Före ändringen

[Kontrollerna](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/43337d04965506bd15db77c92f7896035a365033/docs/verification/3419/before/checks.json) i `Editor.Python.Lunden.test_furniture_task_note`
visar att både menyn och bryggaren var klara. När spelaren dolde prylarna med öppen
lucka doldes alla tolv koppdelar. Kollisionen stängdes av för de tre kopparna och
deras tre träffytor. E stängde luckan.

Vid nästa öppning, utan omstart, gick `Refilled` från 0 till 3. Alla sex
kollisioner var åter aktiva. [Alla tre kopparna](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/43337d04965506bd15db77c92f7896035a365033/docs/verification/3419/before/off-cups.png)
syntes som [före avstängningen](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/43337d04965506bd15db77c92f7896035a365033/docs/verification/3419/before/visible-cups.png), fast prylarna var av.
Handen var tom efter E riktat mot första koppen. Föreprovet läste handens
`HitActor`. Efterprovet kontrollerar även siktlinjen direkt, eftersom handen
kan ha kvar det tidigare målet.

`RefillBroken` använde avstängd kollision för att känna igen en trasig kopp.
Funktionen körs när luckan öppnas. Den kontrollerar nu den lokala spelarens
`lunden:furniture-off` innan den ersätter koppar. Bryggarens sparformat och
handens regler är oförändrade.

### Bygge och prov

Den lokala kopian saknade `import-stamp.json` för `l1007-coffee`. Vi
återimporterade bara den zonen från exporten till #3412. Båda mätfilerna
hade samma `interaction.coffee`. `import_world.py --zones l1007-coffee --check`
gick igenom. Efter `build_coffee.py` följde `build_task_note.py` för att
fästa lappen vid den nya luckan. Nästa kaffebygge gav
`LUNDEN_COFFEE_BUILD_OK (unchanged)` och lappens `--check` godkändes.

Kör `tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_furniture_task_note`.
Provet använder en tillfällig sparprofil i två spelpass i editorn.
Windows och Linux delar Blueprint. Vi har bara kört Unreal-provet på Windows.
Det publika projektet har inget motsvarande spelmoment.

### Efter ändringen

UE 5.8.4 godkände [49 kontroller](result.json). I [utgångsläget](visible-cups.png)
syns alla tre kopparna. Hyllan är tom vid [första](off-cups.png) och
[andra öppningen](off-again.png) efter Av och även [efter omstart](restart-cups.png).
Alla tolv koppdelarna är dolda. Kollisionen är av för både koppar och
träffytor. E mot första koppens plats lämnar handen tom och antalet
ersättningar är noll. Lappen går att läsa bara när prylarna visas.

[På igen](restored-cups.png) ger exakt tre koppar på rätt plats. Provet
anropar bryggarens funktioner för att göra kaffe och använder E för att
ta en kopp, ställa ned den, ta kannan och [fylla koppen](filled.png).
Kannan har då 75 procent kvar. Efter ännu en växling Av och På står
[tre tomma koppar på hyllan](reset-cups.png) och mängden i kannan är oförändrad.

Med prylarna på anropar provet spelets `BreakCup` direkt utan att skjuta
en pil. En kopp försvinner och dess träffyta stängs av. E öppnar luckan
och ersätter [exakt en kopp](replaced.png). De tre platserna har var sitt
unikt kopp-id och var sin träffyta.

Editorn varnade för ett nätanrop som tog för lång tid och en saknad
symbol i typsnittet (U+1F4A5). Den avslutades med kod 0.
