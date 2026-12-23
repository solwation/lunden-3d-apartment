# Kattstatistik i Unreal

Statistikmenyn i Windows har nu webbens rader "Katter hittade" (med päls eller ras, störst först),
"Ovanliga katter", "Kattraser N av 7", "Kattungar hittade" (med "N klappade") och "Kattfoton".

- En ny innekatt som dyker upp räknas (inte Miele, som har sin egen rad). En utekatt räknas en gång per besök.
- En ny klapp eller kram på en kattunge räknas också som kattungeklapp.
- En fysisk katt fotograferas en gång: 0,7 s in i en klapp eller vid en kram.
- Hittade raser, pälsar och kattungar ger poäng som i webbspelet. Poängdelen är kontrollerad med
  `score-contract.mjs --check`, inte med ett spelprov.
- "Kattrumpor sedda" är inte portad.

Spelprovet `test_stats` (PIE, renderat utan fönster, `-WithRhi`) låter tre innekatter och en utekatt
dyka upp, klappar en kattunge, läser räknarna och raderna, startar om PIE och läser dem igen. Alla
kattkontroller går igenom. Provet som helhet går **inte** igenom: fritörsteget, som fanns före den
här ändringen, hittar ingen fritöskorg (`FryerBasket` är `None` på ugnen) och dess räknare och rader
faller. Provet öppnade dessutom inte spelet efter att ha tagit bort statistikfönstret; det är rättat.

- [Resultat i JSON](unreal-result-katter.json)
- [Statistikmenyn efter omstart](unreal-statistik-katter.png)

Resultatfilen kommer från sista körningen, som även hade en tillfällig väntan på fritöskorgen (kontrollen
"the air fryer's basket is in", nu borttagen ur provet).
