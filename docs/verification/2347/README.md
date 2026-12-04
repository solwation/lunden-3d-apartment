# Kanel i Djurboken

När spelaren står på gården och tittar på Kanel blir kort #18 **Maine coon · rödrandig** märkt **Sedd**. Den ordinarie menyn **Djurbok** visar webbens artbeskrivning och ett foto från spelarens position. Regn som får Kanel att gömma sig, eller att titta bort, utlöste ingen upptäckt. Fotot är lokalt och hör till den aktiva spelprofilen.

- [Kanels sparade foto](kanel-saved-photo.png) är konverterat från spelets 320 × 240 BMP till PNG med oförändrade färgvärden. Ett räcke skymmer en del av motivet.
- [Djurboken i profil A efter omstart](profile-a-reopen.png) visar samma kort och foto i den ordinarie menyn.
- [Djurboken i profil B efter byte via spelarmenyn](profile-b-empty.png) visar den separata profilens tomma samling.

Den ordinarie Lunden-kartan kördes i två separata dolda och tysta Windows-processer med Unreal 5.8.4 och D3D12. Den andra processen jämförde det sparade fotots SHA-256, bytte profil via spelarmenyn och bekräftade att borttagning endast raderade profil A:s djurbok. Båda profilerna var syntetiska. [Mätprotokoll](result.json)

Från provets riktning mot Kanel till färdigt spar var det 1 063 ms. Det längsta uppmätta intervallet mellan bildrutorna under väntan var 32 ms, jämfört med 406 ms i föregående diagnostik med BMP-kodning i en enda bildruta. Den nya kodningen bearbetar högst 2 048 pixlar per bildruta. Scenfångsten döljer spelarens egen förstapersonsfigur och spegelavatar, medan vanliga världsobjekt finns kvar.

Webbkällan för dagens Kanel och grunden för den testade kartan var `50b2c3739aea0634f04a925397dd7adcfd0e7ab4`. Den tillkommande artmetadata kontrollerades mot den publicerade exporten från den revisionen. 16 webbtester passerade. Separat öppning och kontroll av Bestiary-, Save-, Player- och UI-paketen passerade. Nio befintliga authored-paket ändrades, fyra tillkom och 277 förblev byteidentiska. [Pakethashar](authored-packages.json)

Andra djur och variantkort, skillnaden mellan **Sedd** och **Hittad** vid interaktion, upplåsningar och webbens rullande album med tre foton per djur återstår i #2347. Denna del är verifierad i Windows PIE.
