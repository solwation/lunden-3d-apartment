# Gatuasfalten vid START (#3096, #2843)

Webbens [junibilder](https://github.com/solwation/lunden-3d-apartment/blob/56b515adf850e59809a1f01e546f30032f69a7f0/docs/verification/2799/web-unreal-street.jpg)
och [januaribilder](../../2800/web-unreal-after-jump.jpg) har webbvyn i vänster kolumn.
[Kameror och väder](views.json) utgår från samma ögonpunkt (2,875, 1,62, −12) m, vridning 180°,
lutning −30° och vertikalt synfält 72°. Bilden av lagningen har en egen kamera.

## Vad som har ändrats

Tidigare delades asfalten in i två centimeter stora rutor med var sin ljushet.
Nu får vägbanan och lagningarna webbens 512 × 512 färg- och ytkartor. 224 korn över
1,6 meter ger ungefär sju millimeter per korn. Vägen har dessutom en långsam tonvariation.
Lagningarna får 62 procent av stenarnas linjära färg och 75 procent av råheten.
Materialet använder kartans gröna kanal för råhet. Den röda höjdkanalen används ännu inte.

## Kontroller

- `node tools/unreal-engine/export-asphalt-textures.mjs --check` jämförde varje färg- och
  ytkanal med `asphaltData()` och de fem inställningarna med `src/config.js`.
  Även `export-spel-textures.mjs --check` gick igenom efter att PNG-koden flyttats.
- `python3 tools/unreal-engine/tests/test_materials.py <export>` kontrollerade fyra asfaltmeshar
  och att enbart lagningarna väljer `AsphaltPatch=1`. `node tools/unreal-engine/tests/leaf-litter.test.mjs <export>`
  kontrollerade löv på åtta hårda ytor. Exporten var från `0fe8e4ce26c706e59f362bd6266b1af736e9ed30`.
- I Unreal byggdes de två texturpaketen, huvudmaterialet och instanserna för väg och lagning.
  Editorn verifierade texturernas storlek och inställningar, materialens kopplingar och instansernas parametrar.
  Underlaget för löven var identiskt i båda exporterna.

## Bilder från Windows

Unreal 5.8.4 körde `L_Lunden` i Play In Editor på exporten i [körprotokollet](capture.json).
Det lokala automationstestet använde de gamla materialkopiorna först. Sedan skapade det
tillfälliga kopior med `start_night.copy_chain` och kontrollerade bindningarna på vägmesharna
i `l1007-entre` och `omgivning`. Testet satte vattenfilm, pölar och regnringar direkt
enligt fältet `wet` i vyn. De fem sparade material- och texturpaketen var byte för byte
identiska med de testade. Testet gick igenom med varningar om HTTP-timeout.
Fullständig synkimport av zonerna, paketerat spel och Linux återstår att verifiera.

| Väg vid START | Före | Efter |
|---|---|---|
| Torr i januari | [Grov yta](jan-dry-before.png) | [Finare korn](jan-dry.png) |
| Efter regn i juni | [Rutor runt solblänket](june-soaked-before.png) | [Filtrerat korn](june-soaked.png) |

Även [torrt i juni](june-dry.png), [regn](june-rain.png) och [fukt i januari](jan-damp.png)
visar den finare strukturen. [Lagningen](patch.png) är mörkare än vägen.
[Påtvingat snötäcke](june-snow.png) döljer asfalten.
Tabellen och länkarna visar ett urval av de tolv tagningarna. Den första torra
förebilden från juni fångade editorn innan spelvyn var klar och har uteslutits.

I de två bildparen har de fyrkantiga blocken försvunnit (#2843).
Den torra vägen är fortfarande ljusare än på webben (#2853). Medelvärdet i sRGB
på vägen vid 55–75 procent av bildbredden och 80–95 procent av höjden var
i januari 85/84/87 på webben, 88/88/93 före och 93/93/97 efter i Unreal.
I juni var det 128/127/125 på webben och 133/133/130 efter i Unreal.
Webbilderna är JPEG i lägre upplösning, så jämförelsen är ungefärlig.
Sprickan i vägen (#2868), pölarnas utbredning och regnets utseende återstår.
