# Kontroller i Unreal (#2333)

Kontroller finns i startmenyn före Spela och i pausmenyn. Sidan visar spelets sju bindningsrader för rörelse, blick, springa, huka, hoppa, använda och pausa. Tillbaka och Esc går tillbaka till rätt meny. Spelet förblir pausat och fokus återvänder till Kontroller.

![Kontrollhjälpen från startmenyn i ett Windows PIE-prov](kontroller.png)

Bild från spelets riktiga menywidget i ett isolerat offscreen PIE-prov på Windows Unreal 5.8.4. Testet tar även en bild av startmenyn med knappen Kontroller.

![Startmenyn med knappen Kontroller](startmeny.png)

Den funktionella Automation-körningen använder ordinarie klickhändelse från start och paus, Tillbaka från start samt injicerad Esc från paus. Den jämför etiketter och tillstånd och kontrollerar även den befintliga inställningsvägen efter omstart. Grafiken byggs med projektets UI-byggare och de fyra versionerade paketen öppnas i en separat kontrollprocess. Inställningarna och läsningen av menyn provas med separata sparfiler. [Sparade testresultat](menu-result.json).

Den här leveransen täcker kontrollhjälpen och menyvägen. #2333 innehåller fler HUD-funktioner som följs separat i ärendet.
