# Kontroller i Unreal (#2333)

Kontroller finns i startmenyn före Spela och i pausmenyn. Sidan visar spelets nio bindningsrader för rörelse, blick, springa, huka, hoppa, använda, mäta, visa kartan och pausa. Tillbaka och Esc går tillbaka till rätt meny. Spelet förblir pausat och fokus återvänder till Kontroller.

![Kontrollhjälpen från startmenyn i ett Windows PIE-prov](kontroller.png)

Bild från spelets riktiga menywidget i ett isolerat offscreen PIE-prov på Windows Unreal 5.8.4. Testet tar även en bild av startmenyn med knappen Kontroller.

![Startmenyn med knappen Kontroller](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/startmeny.png)

Den funktionella Automation-körningen använder ordinarie klickhändelse från start och paus, Tillbaka från start samt injicerad Esc från paus. Den jämför etiketter och tillstånd och kontrollerar även den befintliga inställningsvägen efter omstart. Grafiken byggs med projektets UI-byggare och de fyra versionerade paketen öppnas i en separat kontrollprocess. Inställningarna och läsningen av menyn provas med separata sparfiler. [Sparade testresultat](menu-result.json).

Den här leveransen täcker kontrollhjälpen och menyvägen. #2333 innehåller fler HUD-funktioner som följs separat i ärendet.

## Använd ett objekt

Hjälpen **E · Använd** visas när sikten träffar ett användbart objekt inom 2,2 meter. HUD och E använder samma sikt- och målval. Hjälpen döljs direkt om pausmenyn öppnas. Under spel uppdateras siktkontrollen var 0,1 sekund.

| Blick mot dörren | Blick åt andra hållet |
| --- | --- |
| ![Hjälptexten visas i sikte mot dörren](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/anvand-inom-rackhall.png) | ![Hjälptexten döljs när spelblicken vänds](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/anvand-annan-riktning.png) |

Utsnitten kommer från samma offscreen-prov i den sammansatta spelvärlden på Windows Unreal 5.8.4. Testet inväntade HUD:ens ordinarie bildruteuppdatering och kontrollerade att E aktiverade den utpekade entrédörren exakt en gång. Motorn avslutade med kod 0. Bildprovet loggade en varning när ett separat anslutningsprov fick timeout.

Det funktionella provet kontrollerade fri och skymd sikt, avstånd, pausning och återupptaget spel. Det provade att E aktiverar målet inom räckhåll och lämnar det orört när målet är för långt bort eller dolt. [Sparade provresultat](use-prompt-result.json).

## Minikarta för L1007

Med **K** kan du tillfälligt visa eller dölja kartan under spel. **Visa minikarta** under Inställningar visar eller döljer kartan och sparar valet. Kartans två plan kommer från webbens rumskartor. Markören visar spelarens läge och riktning i L1007 och döljs utanför planens område.

| Entréplan | Övre plan |
| --- | --- |
| ![Spelmarkören på entréplanet vid trappan](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/minikarta-entreplan.png) | ![Spelmarkören på övre plan efter gång i trappan](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/minikarta-ovre-plan.png) |

Windowsprovet gick med W från entréhallen upp till övre plan och tillbaka. HUD visade plan 0, 1 och 0 vid de tre kontrollpunkterna. Det funktionella testet kontrollerade att markören följer position och riktning, döljs utanför planen och att kartvalet finns kvar efter omstart. [Sparade provresultat](minimap-result.json).


![K visar minikartan under spel i Windowsprovet](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/minikarta-k.png)

Windowsprovet tryckte K via spelets tangentbindning, kontrollerade att kartan inte ändras under paus och att K lämnar det sparade valet kvar. Efter omstart gällde inställningen från menyn. [Sparade provresultat](map-shortcut-result.json).

## Mät två punkter

Tryck **Q** och klicka på två punkter i sikte. HUD visar avståndet i meter och drar en röd linje mellan punkterna. Ett tredje klick på en yta börjar ett nytt mått. Q eller pausmenyn avslutar mätläget.

![Mätläget visar 5,75 m mellan de röda punkterna på provytan](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/matverktyg.png)

I det dolda Windowsprovet mätte spelets siktlinje 5,7530005 meter mellan två punkter på en provyta. Avståndet mellan dem kom från planritningens bredd på 5,753 meter. Provet kontrollerade också att en miss behåller första punkten, att mätläget tar över vänsterklick och E och att E fungerar igen när spelet återupptas. Offscreen-bildprovet körde samma HUD med DirectX 12.

I L1007:s importerade modell träffade samma mätfunktion de båda synliga ytterväggarna och gav 5,7494 meter. Det är 3,6 millimeter från ritningens 5,753 meter. Modellen och mätunderlaget matchade exporten från `c9c68ab4`. [Sparade provresultat](measure-result.json).

## Se hur många som spelar

När du har valt **Spela** och anslutit till spelrummet visar HUD antalet under bildfrekvensen. Din egen spelare räknas med från serverns välkomstmeddelande. Räknaren döljs när spelet är pausat eller offline.

![Spelare online visar tre spelare i Windowsprovet](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2333/spelare-online.png)

Windowsprovet matade samma lokala tabell som startprogrammet skriver. Det såg 3 vid anslutning och 1 när två spelare försvann. Under paus och vid frånkoppling doldes räknaren. Den kom tillbaka efter återanslutning. En tabell från ett äldre startprogram och en borttagen tabell gav också dold räknare. Det fullständiga HUD-provet kontrollerade kartan, mätverktyget och sparade inställningar efter omstart.

Startprogrammets lokala nätprov bekräftade att en spelare räknas redan före sitt första positionsprov. Proven kontrollerade även bortaläge, lämnad anslutning och återanslutning. [Sparade provresultat](visitors-result.json).
