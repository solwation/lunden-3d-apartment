# Olof behåller sitt ansikte i spegeln (#3401)

`tools/oloface3401browser.cjs` kör den riktiga appen i Chromium med SwiftShader. En anonym spelare får alla val.
Efter att namnet ”Olof” skrivits in byts figuren direkt till Olof. Längd, hals, glasögon och tröja ändras i spegeln
och ansiktet är kvar. ”Slumpa” ändrar inte ansiktet och ”Återställ till Olof” ger exakt samma utseende som från början.

- [Efter ändringar, dator](edited-desktop.png): gul tröja, 160 cm och glasögon.
- [Efter återställning, 390 × 844](reset-phone.png).

`tools/olofnametest.mjs` provar varje låst fält, 50 slumpade utseenden och koden som andra spelare får.
Ingen fysisk telefon ingick. Unreals utseendemeny är inte ändrad.
