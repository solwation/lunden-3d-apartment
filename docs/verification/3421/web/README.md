# Ansiktsval i spegeln på webben (#3421)

Starta en lokal server från projektroten med `python3 -m http.server 8421 --bind 127.0.0.1`.
Kör sedan `tools/browsertest.sh node tools/oloface3401browser.cjs http://127.0.0.1:8421`
med Playwright och projektets Three.js lokalt installerade. För en tillfällig bildmapp
kan en sökväg anges efter adressen.

Chromium med SwiftShader öppnar spelets spegelmeny via testgränssnittet i en egen
webbläsarprofil. Världens animationsslinga pausas efter laddning. Menyn ritar
sin vanliga 3D-förhandsvisning, som provet väntar in före bildtagning.

* [Nio ansikten på dator, 1000 × 760](mirror.png). Välj Smalt, tryck högerpil
  för Brett och tryck sedan två gånger på Slumpa nytt ansikte. Efter varje tryck
  kontrolleras att valet ändras och övriga utseendevärden är identiska.
  Provet jämför även pixlar i förhandsvisningen och läser den sparade ansiktsformen efter Klar.
* [Olof som tionde val](portrait.png). Bekräfta namnet Olof för den anonyma
  spelaren. Ändra längd, hals, glasögon och tröja. Kontrollera att porträttet
  sitter på rätt höjd, att Slumpa för hela avataren behåller det och att
  Återställ till Olof ger tillbaka ursprungsutseendet.
* [Sparat val i mobilvy, 390 × 844](saved-phone.png). Slumpa ett annat ansikte,
  kontrollera att Hår återkommer och att en hel slumpning nu behåller ett vanligt
  ansikte. Välj halssteg 6 och Hjärtformat. Klicka på Klar och ladda om spelet med
  samma lokala lagring. Kontrollera både halsen och den markerade ansiktsformen.
* [Porträtt valt med pekskärm](portrait-phone.png). Tryck på Olof. Halssteget
  finns kvar och Hår döljs igen. Provet kontrollerar att samtliga ansiktsval,
  slumpknappen och sidfotens knappar ryms i bredd och är minst 44 CSS-pixlar höga.

Mobilprovet använder Chromiums emulering av skärm och pekinmatning.
Ingen fysisk telefon ingår. Slumpade utseenden varierar mellan körningar.

Det samlade provet gick igenom den 29 december 2026. När spelaren tryckt på
Klar i datorvyn läste testet in samma lagring i en ny webbläsarkontext med
pekstöd. Den visade Hjärtformat och halssteg 6. Alla fyra bilderna kommer
från den körningen.

[Ett separat prov av profilväljaren](../profiles.png) renderade tre sparade
spelare i samma lista med spelets ordinarie profilkort. Olof hade valt Markerad
käke, Per-Olof hade kvar porträttet och Liv hade valt Kantigt.

Samma utseendekod som i [Windowsprovet](../unreal.md) ritades i webbens
`AvatarPreview` med närbild och samma kamera. [Porträtt](code-portrait.png)
med `044000003150c1k8a7g42q40f132x3i6z98m40s9` följdes av
[Avlångt](code-selected.png). Bilden av Avlångt stämde byte för byte med
både direktvisning av `044000003150c1k8w64a7g42q40f132x3i6z98m40` och
återläsning av nätverkskoden. Provet använder förhandsvisningens ytterkläder.
