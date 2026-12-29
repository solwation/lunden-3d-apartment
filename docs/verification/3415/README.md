# Uppdragslappen i koppskåpet (#3415)

## Webb

På 5dd9a782b försvann lappen från luckan men strålen träffade fortfarande lappen.
[Provet före ändringen](web-before.json) visar att uppdragslistan öppnades trots att
`visible` och `furniture` var falska. Lappen är sin egen träffyta på webben.
Övriga osynliga hjälpytor, exempelvis på kranarna, behöver fortfarande kunna träffas.

`tools/browsertest.sh node tools/unreal-engine/tests/furniture-task-note.cjs`
kör Chromium med samma siktpunkt i alla fyra lägen. Provet klickar på
`furniture-btn`, hämtar fokus och anropar spelets användningsfunktion.
Med dolda prylar skickar provet även in ett gammalt fokus på själva lappen.
Bilderna visar den öppna luckan före användning. [Mätvärdena](web.json)
visar vad som hände därefter.

| Läge | Träff | Resultat |
| --- | --- | --- |
| [På](web-start.png) | Lappen | Uppdragslistan öppnades |
| [Av](web-off.png) | Luckan | Luckan stängdes |
| [Omladdning med Av](web-restart.png) | Luckan | Luckan stängdes |
| [På igen](web-on.png) | Lappen | Uppdragslistan öppnades |

## Unreal, Windows

`Editor.Python.Lunden.test_furniture_task_note` körs med `-WithRhi` i L_Lunden och ett separat
sparläge. Provet öppnar luckan med E och läser den synliga lappen. Därefter anropar det
`Open`, `ShowSettings`, `ToggleFurniture` och `Close` i pausmenyn. Det riktar kameran
mot lappens mitt och skickar E via `Input.+key` och `Input.-key`. Det kontrollerar
uppdragsfönstrets ursprung, räknaren för pappersljudet och luckans öppningsläge.
`state` visar för varje aktör paret [dold, kollision aktiverad].

Före ändringen var lappen synlig både [med kopparna](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/0200722c6b0ae3041775f0362502274492a2b2c6/docs/verification/3415/before/visible.png)
och [när kopparna försvunnit](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/0200722c6b0ae3041775f0362502274492a2b2c6/docs/verification/3415/before/off.png). E stängde luckan vid den testade
punkten efter att spelaren först läst lappen och sedan dolt prylarna.
[Kontrollerna](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/0200722c6b0ae3041775f0362502274492a2b2c6/docs/verification/3415/before/checks.json) visar att alla tre aktörerna hade kvar kollisionen.
Provet avbröts på kontrollen `off all parts disabled`.

Efter ändringen passerade [22 kontroller](result.json). Bilderna visar den öppna
luckan precis före E. Vid båda Av-proven var alla tre aktörerna dolda och hade
kollision avstängd. När prylarna visades igen återfick varje del sina ursprungliga
inställningar, inklusive den normalt osynliga träffytan.

| Läge | E på lappens plats | Antal nya pappersljud enligt räknaren |
| --- | --- | --- |
| [På](visible.png) | Uppdragslistan öppnades | 1 |
| [Av](off.png) | Luckan stängdes | 0 |
| [Ny spelstart med sparat Av](restart.png) | Luckan stängdes | 0 |
| [På igen](restored.png) | Uppdragslistan öppnades | 1 |

`build_ui.py` byggde om de fyra menyresurserna. Under bygget saknades tillfälligt
menyreferenser i fyra andra Blueprints. Alla fyra kompilerades i en ny editorprocess.
`build_ui.py --check` godkände `ffac60147a2be331`. Spelprovet returnerade 0 med
en varning om tidsgräns för en nätverkskontroll. Linux använder samma Blueprint
men kördes inte separat. Den publika visningen saknar uppdragen.

### Separat observation

[Två vita koppar](https://github.com/solwation/lunden-3d-apartment/issues/3419) syns åter på hyllan i [omstartsbilden](restart.png) trots
sparat Av. De saknas på [bilden direkt efter avstängning](off.png).
Lappen förblev dold i båda lägena. Provet mäter bara lappens och luckans
funktion, så det avgör inte om kopparna gick att plocka upp.
