# Tygval på alla mattor i det delade hemmet (#2648)

Webbens materialväljare ger varje matta i L1007 samma 15 platta tygval inklusive Original (`MATERIAL_CHOICES`).
Unreal visar nu alla sex mattor med sina val, sin egen UV-repetition och sin egen ytrevision. Den runda
sovrumsmattan från #2339 ingår oförändrad.

| Matta | Webb-id | Repetition (u × v) | Val i Unreal | Inte portat än |
| --- | --- | --- | --- | --- |
| Vardagsrummet | `f-rug-0-3.9-10.6-0-0` | 12 × 8 | 15 | *Blågrå långlugg*, ytan *Lugg* |
| Sovrummets sicksackmatta | `f-rug-1-4.34-2.44-0-0` | 9,6 × 13,6 | 15 | ytan *Lugg* |
| Badrumsmattan, övervåningen | `f-rug-1-1-6.33-0-0` | 4 × 4 | 15 | ytan *Lugg* |
| Badrumsmattan, entréplanet | `f-rug-0-1.4-7.13-0-0` | 4 × 4 | 15 | ytan *Lugg* |
| Rund matta vid KLK | `f-rug-1-4.401-4.66-0-0` | 2,88 × 2,88 | 15 | ytan *Lugg* |
| Rund sovrumsmatta (#2339) | `f-rug-1-1.65-2.25-0-0` | 6,4 × 6,4 | 15 | ytan *Lugg* |

Långluggen byter mattans geometri och höjer dess överyta. Den och övriga ytor ligger kvar i #2339:s barnärende
för återstående tygytor.

## Unreal 5.8.4, dold D3D12, ordinarie spelkarta

`tools/unreal-engine/tests/test_furniture_fabric.py` körde `L_Lunden` med en isolerad filbrygga
([resultat](unreal-fabric.json)):

1. Delat läge: vardagsrummet Olivgrön (revision 5) och sicksackmattan Sandrutor (3) syns på rätt matta. Övriga fyra är Original.
2. En äldre rad för vardagsrummet (Sand, revision 4) ignoreras. I samma tabell tillämpas badrumsmattans Blågrå (2).
3. `/möblera tyg Blågrå ränder` förhandsvisar bara vardagsrumsmattan. `/möblera avbryt` återställer Olivgrön.
   E skickar `textile`, `rug-stripe` och ytans egen basrevision 5. Kvittensen ger revision 8.
4. En ny förhandsvisning (Sand) på vardagsrummet återställs när spelaren siktar på badrumsmattan och väljer Sandrutor.
   E skickar basrevision 2.
5. Sicksackmattan går från Sandrutor till Ljusgrå med basrevision 3.
6. Alla 88 möbeldelar med webb-id har exakt samma pose före och efter. Inga andra mattor ändrades.

Den befintliga `test_furniture_layout.py` (plantans flytt och den runda mattans Sand) passerade i samma bygge.

## Två separata klienter mot den riktiga layouttjänsten

`FurnitureMaterialSharingTests` startar `cloudflare/dev.mjs` med repots `cloudflare/layout.js` och två separata
Launcher-bryggor med egna mappar och HTTP-klienter. A flyttar plantan och sparar vardagsrummets Olivgrön.
B nekas innan upplåsning och får konflikt med föråldrad basrevision 0, och läser då in A:s val.
B:s sparning på sicksackmattan lyckas eftersom ytan har egen revision. Därefter sparar B Sand på vardagsrummet.
Ett långluggsval på badrumsmattan och ett gardinval avvisas. A läser B:s val via ordinarie pollning, och plantans
pose är oförändrad hos båda. A:s sparning från sin gamla revision ger konflikt i stället för att skriva över.

## Webb och Unreal från samma kamera

`tools/fabric2648browser.cjs` läste Unreal-kamerorna och samma tygval och fotograferade webben med 72° synfält
([webbens val](web-fabric.json)).

| Vy | Webb | Unreal |
| --- | --- | --- |
| Vardagsrummet, Olivgrön | [webb](web-living-accepted.png) | [Unreal](unreal-living-accepted.png) |
| Vardagsrummet, sparade Blågrå ränder | [webb](web-living-saved.png) | [Unreal](unreal-living-saved.png) |
| Badrumsmattan, sparade Sandrutor | [webb](web-bath-saved.png) | [Unreal](unreal-bath-saved.png) |
| Sicksackmattan, Sandrutor | [webb](web-zigzag-accepted.png) | [Unreal](unreal-zigzag-accepted.png) |
| Sicksackmattan, sparad Ljusgrå | [webb](web-zigzag-saved.png) | [Unreal](unreal-zigzag-saved.png) |

Mönstrets riktning, rutstorlek och färg stämmer. Synliga skillnader i övrigt följer befintliga ärenden. Badrummet
är mycket mörkare i Unreal, och det nya buggärendet tas upp i issue-kommentaren. Duschprofilerna och fogarna beskrivs i #2576.
Vardagsrumsgardinens mörkare ton finns i #2560, och den allmänt 5–15 % mörkare texturnivån inomhus i #2746.
