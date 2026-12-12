# Kanel i Djurboken

När spelaren står på gården och tittar på Kanel blir kort #18 **Maine coon · rödrandig** märkt **Sedd**. Den ordinarie menyn **Djurbok** visar webbens artbeskrivning och ett foto från spelarens position. Regn som får Kanel att gömma sig, eller att titta bort, utlöste ingen upptäckt. Fotot är lokalt och hör till den aktiva spelprofilen.

- [Kanels sparade foto](kanel-saved-photo.png) är konverterat från spelets 320 × 240 BMP till PNG med oförändrade färgvärden. Ett räcke skymmer en del av motivet.
- [Djurboken i profil A efter omstart](profile-a-reopen.png) visar samma kort och foto i den ordinarie menyn.
- [Djurboken i profil B efter byte via spelarmenyn](profile-b-empty.png) visar den separata profilens tomma samling.

Den ordinarie Lunden-kartan kördes i två separata dolda och tysta Windows-processer med Unreal 5.8.4 och D3D12. Den andra processen jämförde det sparade fotots SHA-256, bytte profil via spelarmenyn och bekräftade att borttagning endast raderade profil A:s djurbok. Båda profilerna var syntetiska. [Mätprotokoll](result.json)

Från provets riktning mot Kanel till färdigt spar var det 1 063 ms. Det längsta uppmätta intervallet mellan bildrutorna under väntan var 32 ms, jämfört med 406 ms i föregående diagnostik med BMP-kodning i en enda bildruta. Den nya kodningen bearbetar högst 2 048 pixlar per bildruta. Scenfångsten döljer spelarens egen förstapersonsfigur och spegelavatar, medan vanliga världsobjekt finns kvar.

Webbkällan för dagens Kanel och grunden för den testade kartan var `50b2c3739aea0634f04a925397dd7adcfd0e7ab4`. Den tillkommande artmetadata kontrollerades mot den publicerade exporten från den revisionen. 16 webbtester passerade. Separat öppning och kontroll av Bestiary-, Save-, Player- och UI-paketen passerade. Nio befintliga authored-paket ändrades, fyra tillkom och 277 förblev byteidentiska. [Pakethashar](authored-packages.json)

Andra djur och variantkort, skillnaden mellan **Sedd** och **Hittad** vid interaktion, upplåsningar och webbens rullande album med tre foton per djur återstår i #2347. Denna del är verifierad i Windows PIE.

## Gruppens samlade acceptans på `4f0e22a1` (2026-12-12)

Hela gruppen kontrollerades på `main` `4f0e22a1`, efter att #2666–#2668 levererats. Kontrollen gjordes med Windows Unreal 5.8.4-58902052, D3D12 PIE (`-WithRhi -d3d12`) på OLW-B-W11, med `tests/test_bestiary.py` i två separata editorprocesser och en tom `Saved/SaveGames`.

- **Upptäckt:**
  - Kanel ska inte upptäckas när hon gömmer sig i regn eller när spelaren tittar bort. Båda kontrollerna passerade.
  - Kanel blir **Sedd** när hon syns och spelaren tittar på henne.
  - Testfotot (320 × 240, 2 352 olika färger i stickprovet) sparas i albumets egen slot: [foto](group-kanel-photo.png).
- **Efter omstart:** profil A öppnar boken i en ny process. Kortet är **Sedd**, albumet visar fotot och fotots SHA-256 är oförändrad (`383a4eff…`).
- **Egen samling per profil:** profil B, vald via den vanliga spelarmenyn, har en tom bok ("Sedda djur: 0 av 38"), inget foto och ingen egen bokslot: [bild](group-profile-b-empty.png).
- **Borttagning:** när profil A tas bort raderas A:s bok, och B förblir aktiv.
- **Webben som referens:** webbens djurpärm (`tools/bestiaryuitest.cjs` på samma revision) gav 19/19. Se [rutnät](group-web-grid.png), [kortsida](group-web-detail.png) och [kontroller](group-web-component.json).
- **Mätprotokoll:** [group-result.json](group-result.json).

Ändringar i testet, ingen spelkod:
- Testet följer Kanel under hennes runda.
- Det väntar upp till 3,5 s speltid på väderuret, som körs en gång i sekunden.
- Det ger fotokodningen 45 s.
- Det läser albumets förälder `DetailKnown`. Ett oupptäckt kort fäller ihop den, men `Thumb0` behåller sin egen synlighet.

Under provet körde två andra editorer på samma grafikkort, och videominnet tog slut (167 MB över budget). Därför tog bildrutorna upp till 578 ms, och fotot var sparat cirka 15 s efter att spelaren tittat på Kanel. Bilden av A:s bok efter omstart fångade nivåeditorns vy och inte PIE, så den är inte med. Omstarten är i stället bevisad med samma SHA-256 och kortets tillstånd.

**Kvar och länkat:**
- Webben har 65 kort. Unreal visar korten för de 38 djur som är portade, och resten följer respektive djurs porteringsärende.
- Hittad genom utfodring och skrämsel: #2939, #2947 och #2965.
- Kram av katt: #2975.
- Startmenyn bakom boken och klippta kort: #2971.
- Kanels foto: #2972.
