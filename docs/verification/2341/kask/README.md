# Kaffekask, en kopp som rinner över och ljudet när dricksglaset fylls (#2341)

Play In Editor på `L_Lunden` i Unreal Editor 5.8 på Windows, renderat utanför skärmen (`-WithRhi -FixedFps 20`,
960 x 600). Källrevision: origin/main `d26ac7be1` med ändringarna i den här leveransen. Webbens bilder togs med
`coffee-kask-web.cjs` från samma öga, samma koppar (K och W) och samma vy (40° horisontellt).

| | Unreal | Webben |
|---|---|---|
| Kaffe med en skvätt whisky (0,60 kaffe + 0,12 whisky) | ![](unreal-kask.png) | ![](web-kask.png) |
| Full kopp: whiskyflaskan rinner över, spillet bredvid koppen | ![](unreal-cup-run-over.png) | ![](web-cup-run-over.png) |

- `test_coffee_kask`: 23 kontroller godkända ([resultat](result.json)): tipset "Tryck E för att hälla whisky i koppen",
  E häller 0,12 whisky, flaskan tippar, färgen inom 0,004 från `Contents.color`; full kopp ger "Koppen är full", spill
  7 cm bredvid och avdrag; kannan med kaffe rinner över (kannan tappar 0,05), en nästan tom kanna gör det inte; whiskyn
  sparas och kommer tillbaka efter omstart med sin färg; en klunk räknas som `kask` och bara kaffedelen som kaffe.
- `test_drinks_water`: 31 kontroller godkända, bland dem att glaset låter när det fylls (`SW_LundenDrinksFill`, 1,65 s
  = `LIFE.drink.fill` + 0,05 s) vid båda fyllningarna ([utdrag](fill-sound-result.json)).
- `test_coffee_milk` (mjölkkartongen på full kopp rinner nu också över) och `test_wine` godkända i samma körning.

Skillnader mot webben i bilderna: spillet är en rund skiva i Unreal (webben stänker; dokumenterad avvikelse i
`drinks_wine.py`), flaskan i handen syns bara i Unreal (webbilden håller ingenting), koppens vridning är vald i
webbskriptet, och kaffeytan och bokstäverna ser mörkare/blekare ut i Unreal (färgnyans, rad i #3096).
Inte provat: att ljuden hörs, handkontroll, delat rum, installerat bygge.
