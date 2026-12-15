# #2913 · Mjölk i kaffekoppar i Unreal

Mjölkkartongen i handen häller nu i en kaffekopp i Windows-versionen, som `src/cups.js` `pourFrom` gör på webben.
I en tom kopp blir det en kopp mjölk (`DRINKS.pour.cup.milk.empty`, 0,8). I kaffe blir det en skvätt (`add`, 0,15),
aldrig över kanten och högst det som är kvar i kartongen. Kartongen förlorar `DRINKS.ml.cup` × det som hälls.
Kaffet får café au lait-färg med webbens egen blandformel (`Contents.color`). Mjölken kyler kaffet och dämpar ångan
(`CUP_STEAM.milk`, `steamLevel`). Koppens fyllnad och mjölkdel sparas. Kaffeytan står nu på `Cup.show`s höjd för
fyllnaden; tidigare stod den alltid vid kanten. Detaljer: [Unreal-versionen](../../development/unreal.md#milk-in-coffee-cups-2913).

## PIE i Unreal 5.8.4, 15 december 2026

`test_coffee_milk` (`-RenderOffScreen`, 1280 × 720, isolerad sparprofil) kördes på `L_Lunden` efter `build_coffee.py`
och `build_drinks.py`. Resultat: 24 av 24 kontroller och `LUNDEN_COFFEE_MILK_PIE_OK`. Hela tillståndet finns i
[resultatet](unreal-result.json).

| Kontroll | Resultat |
| --- | --- |
| E på kaffet (0,6) häller en skvätt | fyllnad 0,75, mjölk 0,15, kartongen 1000 → 970 ml |
| Café au lait | BaseColorFactor (0,1061, 0,0586, 0,0274) = webbformeln inom 1e-6 |
| Mjölken kyler och dämpar ångan | värme 0,999 → 0,474 (förväntat 0,481 minus avsvalning), ånga 0,78 → 0,38 |
| E på den tomma koppen | en kopp mjölk 0,8, kartongen 810 ml, mjölkvit, ingen ånga |
| Skvättar till kanten, sedan "Koppen är full" | 0,95 → 1,0, därefter vägrat, kartongen oförändrad |
| Kartongens sista 10 ml, sedan "Mjölken är slut" | +0,05 kopp, kartongen 0 |
| Sparprofilen | `l1007.coffee.cup.<i>`, `l1007.coffee.milk.<i>`, `l1007.drinks.milk` |
| Efter omstart | fyllnad, mjölk och färger tillbaka; café au lait ångar svagare (värme 0,37), mjölken inte |
| En klunk | fyllnad 0,8 → 0,6, mjölk 0,2 → 0,15, bara kaffedelen (0,15) räknas till Kaffeturbo |

Även `test_coffee` (#2875: bryggning, servering, ånga, omstart) gick igenom med ändringen. `test_drinks` fallerar redan
när glaset ska ställas på bänken (handens stråle träffar en lådfront); det rör inte #2913:s kod och är #3134.

`python3 tools/unreal-engine/python/coffee_milk.py` kontrollerar hashen av de fem webbfunktioner som värdena är
avskrivna från; `python3 tools/unreal-engine/python/coffee_steam.py` är oförändrat grönt.

## Bilder

| Före omstart | Efter omstart |
| --- | --- |
| ![Två koppar på bänken: café au lait med ånga och en kopp mjölk](unreal-milk-in-cups.png) | ![Samma koppar efter omstart](unreal-milk-after-restart.png) |

Till vänster står koppen med mjölk (0,8, sedan full efter omstart), till höger kaffet med en skvätt mjölk. Det ångar
svagt. Mjölkkartongen hålls i handen. Café au lait-färgen är mörk, eftersom webbens formel väger 0,6 kaffe mot 0,15 mjölk
× tint 2,5.

Slutkommentar: [#2913](https://github.com/solwation/lunden-3d-apartment/issues/2913#issuecomment-7746236448).
