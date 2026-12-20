# Tid under ytan i Unreal

På webben skickar `Player.swimStep` tiden till statistiken när spelaren är under ytan
både vid stegets början och slut. Unreal använder samma jämförelse runt den befintliga
`DiveStep` i `SwimSurface`, före beslutet om att gå upp på banken eller räddas.
Simsteget tillhör den lokala spelaren. Tid på ytan, övergångssteget genom ytan,
klättring och räddning ger ingen tid under ytan. Tidssteget måste vara större än
noll och högst 0,1 sekunder, från webbens rörelsekontrakt.

Spelet sparar hela sekunder till den befintliga Dykare-medaljen och topplistan.
Sparfilen behåller även delsekunder vid det ordinarie sparintervallet på två sekunder
och vid avslut. Äldre statistikfiler börjar med noll delsekunder. Statistikmenyn
inkluderar ännu osparad tid och visar hela sekunder i `m:ss` eller timmar och minuter
från en timme, enligt webbens `fmtTime`.

Windows-provet `test_river_dive` använder W på den vanliga kartan för att simma ut
i Höje å, vänster Ctrl för att dyka och släppet av Ctrl för att stiga mot ytan.
Provet följer spelarens position till mittfåran efter vatteninträdet. Det mäter
båda ytkorsningarna och läser den ordinarie sparningen efter att spelaren klättrat
upp på banken och startat om. Windows RHI klarade 24 av 24 kontroller. Spelaren
samlade 8,55 sekunder helt under ytan. Sparningen gav 8 hela sekunder och en sparad
del på 0,55 sekunder, med samma värden efter omstart. Menyn visade `0:08`. En äldre
statistikfil från ritprovet i `fe6ee16c4` behöll sina fyra ritade teckningar.

Provbygget använde den ordinarie spelkartan och byggde om simmaren med dagens
`river_swim.build` och den aktuella simprofilen. Simprofilen matchade kartans
exporterade profil exakt. Den lokala kartan gav varningar om ankornas äldre
animationsdata under körningen.

- [Statistikmenyn efter omstart](unreal-statistik-dyktid.png)
- [Spelprovets mätvärden](unreal-result-dyktid.json)
