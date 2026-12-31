# Trapphusens dagsljus i Unreal (#2452)

Windows Unreal 5.8.4 jämförd före och efter den källstyrda vertexblandningen. Samma låsta kameror och spel-EV för Unreal-bildparen. Webbkolumnen använder referensbilderna i [#2431](../2431/README.md) och [#2436](../2436/README.md).

![Hus L och Hus A i dagsljus, samt Hus A på kvällen. Varje rad visar webb, Unreal före och Unreal efter.](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/edce16c49397d8c6561fd22fff98b16bc14de298/docs/verification/2452/fore-efter.jpg)

Tabellen visar linjär relativ luminans som faktor av webben vid kl. 14.00. Alla utsnitt är frysta från de tidigare proven.

| Utsnitt | Före | Efter |
| --- | ---: | ---: |
| Hus L, dörrblad | 1,420 | 0,935 |
| Hus L, golv | 1,365 | 0,985 |
| Hus L, övre vägg | 1,053 | 0,977 |
| Hus A, övre vägg | 1,101 | 0,993 |
| Hus B, övre vägg | 1,102 | 0,993 |
| Hus C, övre vägg | 1,077 | 0,970 |
| Hus A, hallglas | 1,289 | 1,046 |
| Hus A, överljus | 1,109 | 0,993 |
| Hus L, portikdörrglas | 0,920 | 0,831 |

A och B:s fyra kvällsutsnitt ändras högst 0,0001 gånger webbens nivå. Hus L:s dörr och golv har samma RGB-pixlar som före när Daylight sätts till 0 i samma dagvy eller kommer från skyn kl. 18.15. Vid kvällsströmavbrott är dörrens RGB 31/18/1 i båda proven. Portikens separat belysta glas ligger 1,484 gånger webben på kvällen i båda proven och blir mörkare i dagsprovet när den bakade ytan bakom glaset dämpas. [Fullständiga utsnitt och mätvärden.](crop-stats.json)

Källkandidat `5a87b6e949f8944d1c1fc65e5925ca38776f68d2`, bas `21fcfcce`. Före- och efterprovet körde 19 D3D12-bilder var med stock `capture_lighting.py` och full Nanite-rasterfallback i minnet. Efterprocessen läste den sparade materialgrafen och exakt sju märkta mesh i sammansatt värld. Unreal loggade noll motorfel och noll varningar i efterprovet. Faktiska MPC-värden för Night, Daylight, Rain, Snow och PowerAvailable var identiska i båda serierna.
