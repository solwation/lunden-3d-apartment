# #2876: rum och tak besökta i Unreal

`test_stats` (UE 5.8.4, `-WithRhi`, PIE på L_Lunden) 77/77. `unreal-result.json` har besökskontrollerna:
vardagsrummet och ett rum på övre plan räknas en gång var, garagets hall (`g:Garage`) och Hus L:s hisskorg (`g:Hiss`)
räknas som rum, och taket `L-roof` räknas som ett tak men två besök (upp, upp igen, ner på gatan och upp igen).

- `unreal-statistik-tak.png`: spelare A:s statistik med raden "Tak besökta 1" efter "Ute i vädret".
- `unreal-statistik-rum.png`: spelare B:s statistik, slutet: "Rum besökta 0 av 33" mellan "Fall" och "Tid i lägenheten"
  (B har inte gått in; A:s rad "Rum besökta 6 av 33" kontrolleras som text i provet).
