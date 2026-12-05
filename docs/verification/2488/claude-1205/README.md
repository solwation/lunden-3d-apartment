# Kvällsglaset: webbens slöja och ett Unreal-glödprov (2026-12-05)

Fortsättning på [föregående mätning](../README.md). Källa `cd39b9be` (efter #2423, #2462 och #2484). Unreal: UE 5.8.4,
D3D12 SM6, editorfångst med spelets låsta exponering (`capture_lighting.py`-vägen, 640 × 360, kamera `living-room`,
21 juni kl. 22 med alla lampor, kl. 14 utan). Webben: `capture-web-lighting.cjs` 1440 × 810, nedskalad till 640 × 360.
Rutorna är desamma som i föregående mätning. [Alla värden](measurements.json).

## Baslinje på nuvarande huvudgren

Utan ändring ger Unreals glas fortfarande nästan inget bidrag på kvällen: plattor Y .0896 (webb .1869), gräs .0206
(.0631), tegel .0097 (.0490). Dolt glas ger .0981, .0222 och .0099. Det stämmer med föregående mätning inom .001 Y.

## Vad webbens glas gör på kvällen

`web-glass-decomposition.cjs` renderar samma bildruta fyra gånger med enbart glasmaterialet (`M.glass`) ändrat:
ordinarie, utan rumsprobe (`envMapIntensity` 0), med svart grundfärg (ingen diffus term, speglingen kvar) och dolt.

![Webbens kvällsglas: ordinarie, utan probe, svart grundfärg, dolt](web-evening-glass-decomposition.png)

| Ruta (Y) | Ordinarie | Utan probe | Svart grundfärg | Dolt |
| --- | ---: | ---: | ---: | ---: |
| Uteplatsplattor | .151 | .058 | .046 | .046 |
| Gårdens gräs | .072 | .018 | .011 | .013 |
| Fasadtegel | .062 | .013 | .011 | .007 |

Slutsatser:

1. Ungefär 75–85 % av webbens ljusa slöja är **diffus** belysning från rumsproben: glasets grundfärg × rummets
   irradians × `ROOM_PROBE.window.gain` (upp till 3) vid opacitet upp till .34 (#2179, `windowReflect`). Den speglande
   delen är liten, under .015 Y. Därför flyttade det tidigare kubspegelprovet bara en liten del av gapet.
2. Webben renderar direkt till canvas med `NeutralToneMapping`. Tonmappning och sRGB-kodning sker alltså per fragment,
   och glaset blandas i **visningsrymd**. Slöjan blir därför starkare i linjärt ljus bakom ljusa ytor. Längs dörrens
   glas är skillnaden ordinarie − svart .05 över mörk bakgrund och .10–.13 över ljus bakgrund. Unreal blandar
   genomskinligt i linjär HDR. Ett konstant tillägg kan därför inte träffa plattor, gräs och tegel samtidigt.

## Unreal-prov: opacitet och konstant rumsglöd

I minnet, aldrig sparat (`capture_glow_trial.py`): en vektorparameter `MirrorGlow` → Emissive på `M_LundenGlass` och
`M_PatioGlass`. Opaciteten sattes till webbens kvällsvärde .3174 på båda glasinstanserna. Ordinarie bild och återställd
bild har samma medelvärden i alla rutor.

![Dörrglaset: webbreferens, Unreal nu, prov g6, prov g7](door-crops-evening.png)

| Kväll, kvot mot webb (R G B) | Plattor | Gräs | Tegel |
| --- | --- | --- | --- |
| Unreal nu | .59 .46 .32 | .19 .36 .01 | .33 .15 .07 |
| Bara opacitet .317 | .49 .36 .22 | .19 .30 .02 | .28 .16 .06 |
| g6, glöd (1.3, 1.5, 1.1) | .84 .82 .62 | 1.39 1.04 .87 | 1.02 1.54 1.16 |
| g7, glöd (1.8, 2.1, 1.5) | .97 1.00 .77 | 2.18 1.50 1.43 | 1.44 2.30 1.78 |

![Unreal kväll med prov g6](unreal-evening-glow-g6.png)
![Unreal kväll utan ändring](unreal-evening-stock.png)

Med g6 försvinner den mörkgröna tonen. Gräsets luminans hamnar på 1.07 och plattornas på .81 av webbens, tegel på 1.37.
Ingen konstant glöd ger 0,90–1,10 per kanal i alla tre rutor: när plattorna träffar blir gräs och tegel 1,4–2,3 gånger
för ljusa. Plattornas låga blå kanal beror också på att Unreals uteplats är varmare belyst än webbens bakom dolt glas
(R G B .132 .093 .055 mot .095 .074 .062). Det är en separat skillnad i utomhusljuset.
Dagsbilden kl. 14 före och efter provet har samma medelvärden som baslinjen. Glöden provades inte i dagsljus, eftersom
webbens kvällsfaktor är 0 på dagen.

## Vad en leverans behöver

- En styrenhet som sätter glasets kvällsstyrka från `Daylight`/`Overcast` (webbens `edge` .06–.4) och om rummet är
  tänt (`unlit` .3). `BP_LundenCurtainLight` (`build_curtains.py`) läser redan rummets lampor för gardinerna.
  Glöden ska vara av när kameran står utomhus (#2388): webben lämnar glaset orört utanför en zon.
- En glödnivå som är kalibrerad mot exponeringen, inte en ren konstant. Glödens svar i bilden är starkt olinjärt
  (g2 = .33 gav +.003 Y i gräset, g4 = 2.6 gav +.13).
- Visningsrymdens blandning. För alla tre rutorna inom 0,90–1,10 behövs antingen att glaset blandas i visningsrymd
  (t.ex. scenfärg i materialet) eller att målet ändras till huvudkulör plus dokumenterad luminans, som ärendets egen
  acceptans anger.
- Överljusets glas: i Unreal får även överljuset slöjan, i webben inte. Det behöver kontrolleras innan leverans.
