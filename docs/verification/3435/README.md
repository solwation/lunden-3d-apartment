# Foundry 0.4.0 i Lunden

Jämför revision 7b9f6a181 med den här ändringen. Följ [figurprovet](../3428/README.md) och [köksprovet](../3429/README.md) med Node 24, Three.js r170 och lokal Chromium 1248 i båda arbetskopiorna. Kör verify och check enligt [AGENTS.md](../../../AGENTS.md) från den nya taggen. Verktyget i v0.3.0 söker fortfarande efter den borttagna filen mannequin.js.

- Spelet läste aldrig mannequin.js. Modulvalet mannequin behåller kroppsform och fotstöd. Vid exakt samma höjd som en rad i bålen använder shadern nu samma normalberäkning som CPU. Största breddskillnaden mellan CPU och GPU i 36 mätningar blev mindre än 0,000000028 m. Befintliga ansikten, sparade koder och profilval är orörda.
- De raka muggarna använder standardvärdet 0 för bowl. Tre storlekar gav exakt samma koordinater, normaler, UV, index, kulörer och råhet som i den föregående webbmodulen. Prova detta genom att köra tools/mugtest.mjs med locked hämtad från föregående src/foundry-mug.js. Antalet trianglar är kvar på 5 856. Grepp, placering och de 18 exporterade delarna kontrollerades i köksprovet.
- Båda bilderna för telefon är emulerade på dator. Webbläsarproven använder SwiftShader. Unreal-kontrakten för figur, delar och disk är oförändrade. Ingen ny spelkontroll i Windows gjordes för den här uppdateringen.

De fem figurbilderna, muggens närbild och mätfilerna var byteidentiska mellan versionerna. I köksvyn fanns bildskillnader på lappen och kaffeburken, utanför muggarna. Även mobilvyn skilde sig utanför muggarna i högerkant.
