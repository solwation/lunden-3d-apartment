# Stekt ägg och korv i mikron, korv på tallrik och matljud (#2341)

Play In Editor på `L_Lunden` i Unreal Editor 5.8 på Windows, renderat utanför skärmen (`-WithRhi -FixedFps 20`).
Källrevision: origin/main `826187080` med ändringarna i den här leveransen. Webbens bilder togs med
`microwave-food-web.cjs` från samma öga och samma horisontella synfält som `test_microwave_food` (104,5°).

| | Unreal | Webben |
|---|---|---|
| Grillad korv och stekt ägg på tallriken i mikron | ![](unreal-on-plate.png) | ![](web-on-plate.png) |
| Efter en minut i mikron (varma), luckan öppnad igen | ![](unreal-warm.png) | ![](web-warm.png) |

- `test_microwave_food`: 20 kontroller godkända ([resultat](result.json)): E öppnar korvpaketet med ett klick och tar
  en korv med prassel, E på tallriken i mikron lägger korven mitt på den (den följer med tallriken), en minut ger
  "varm" (60 displaysekunder) och en 'microwaved' för både korven och ägget, en minut till ger bränt (tre 'microwaved',
  tillagningstiden minst `SAUSAGE.burnAt` / `EGG.burnAt`), värmen sparas och finns kvar efter omstart, E tar korven från
  tallriken (den minns tallriken) och en tugga låter.
- `test_sausages` (41 kontroller) och `test_sausage_appliances` (24) godkända i samma körning, med de nya ljudkontrollerna
  ([utdrag](sound-results.json)): klick när påsen och paketet öppnas, prassel när något tas ur, en tugga per bett på
  korv och varmkorv, och fräsandet vid airfryerns korg medan den steker en korv.

Skillnader i bilderna: i Unreal ligger korven och ägget båda mitt på tallriken (ägget under korven), på webben på var
sin plats; mikrons lampa lyser starkare i Unreal (verkligt ljus, #2952). Som på webben syns värmen inte på maten;
namnen "(varm)", "(het)" och "(bränd)" visas inte i Unreal.
Inte provat: att ljuden hörs (proven kör utan ljud och räknar dem), handkontroll, delat rum, installerat bygge.
