# Kontroller i Unreal (#2333)

Kontroller finns i startmenyn före Spela och i pausmenyn. Sidan visar spelets sju bindningsrader för rörelse, blick, springa, huka, hoppa, använda och pausa. Tillbaka och Esc går tillbaka till rätt meny. Spelet förblir pausat och fokus återvänder till Kontroller.

![Kontrollhjälpen från startmenyn i ett Windows PIE-prov](kontroller.png)

Bild från spelets riktiga menywidget i ett isolerat offscreen PIE-prov på Windows Unreal 5.8.4. Testet tar även en bild av startmenyn med knappen Kontroller.

![Startmenyn med knappen Kontroller](startmeny.png)

Den funktionella Automation-körningen använder ordinarie klickhändelse från start och paus, Tillbaka från start samt injicerad Esc från paus. Den jämför etiketter och tillstånd och kontrollerar även den befintliga inställningsvägen efter omstart. Grafiken byggs med projektets UI-byggare och de fyra versionerade paketen öppnas i en separat kontrollprocess. Inställningarna och läsningen av menyn provas med separata sparfiler. [Sparade testresultat](menu-result.json).

Den här leveransen täcker kontrollhjälpen och menyvägen. #2333 innehåller fler HUD-funktioner som följs separat i ärendet.

## Använd ett objekt

Hjälpen **E · Använd** visas när sikten träffar ett användbart objekt inom 2,2 meter. HUD och E använder samma sikt- och målval. Hjälpen döljs direkt om pausmenyn öppnas. Under spel uppdateras siktkontrollen var 0,1 sekund.

| Blick mot dörren | Blick åt andra hållet |
| --- | --- |
| ![Hjälptexten visas i sikte mot dörren](anvand-inom-rackhall.png) | ![Hjälptexten döljs när spelblicken vänds](anvand-annan-riktning.png) |

Utsnitten kommer från samma offscreen-prov i den sammansatta spelvärlden på Windows Unreal 5.8.4. Testet inväntade HUD:ens ordinarie bildruteuppdatering och kontrollerade att E aktiverade den utpekade entrédörren exakt en gång. Motorn avslutade med kod 0. Bildprovet loggade en varning när ett separat anslutningsprov fick timeout.

Det funktionella provet kontrollerade fri och skymd sikt, avstånd, pausning och återupptaget spel. Det provade att E aktiverar målet inom räckhåll och lämnar det orört när målet är för långt bort eller dolt. [Sparade provresultat](use-prompt-result.json).

## Minikarta för L1007

**Visa minikarta** under Inställningar visar eller döljer kartan och sparar valet. Kartans två plan kommer från webbens rumskartor. Markören visar spelarens läge och riktning i L1007 och döljs utanför planens område.

| Entréplan | Övre plan |
| --- | --- |
| ![Spelmarkören på entréplanet vid trappan](minikarta-entreplan.png) | ![Spelmarkören på övre plan efter gång i trappan](minikarta-ovre-plan.png) |

Windowsprovet gick med W från entréhallen upp till övre plan och tillbaka. HUD visade plan 0, 1 och 0 vid de tre kontrollpunkterna. Det funktionella testet kontrollerade att markören följer position och riktning, döljs utanför planen och att kartvalet finns kvar efter omstart. [Sparade provresultat](minimap-result.json).
