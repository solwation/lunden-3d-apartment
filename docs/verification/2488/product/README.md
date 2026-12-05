# Kvällslager i L-husets glas (produktändring)

Unreal-ändringen för [#2488](https://github.com/solwation/lunden-3d-apartment/issues/2488). Den bygger på
[diagnosen](../claude-1205/README.md). Glasmastern `M_LundenGlass` får webbens kvällslager (`EVENING` i
`build_materials.py`). Den nya styrenheten `BP_LundenWindowMirror` (`build_window_mirror.py`) avgör om besökarens rum
är tänt. Beskrivningen finns i [unreal.md](../../../development/unreal.md) under glasmastern.

Uppställning: Windows-klonen `L2423-1205` med det byggda resultatet. `build_materials.py` byggde om bara
`M_LundenGlass`. Därefter kördes `build_window_mirror.py` (13 glasytor i `Level_l1007_interaction`) och
`build_patio_glass.py`. Bilderna kommer från editorfångst med spelets låsta exponering och `capture_lighting.py`-vägen
(UE 5.8.4, D3D12 SM6, 640 × 360, 21 juni). Glödvarianten med `EveningGlow` 0 renderades i samma körning, och värdena
återställdes före nästa vy. [Mätvärden](measurements.json).

## Kontroller

| Kontroll | Resultat |
| --- | --- |
| `build_materials.py --check` | OK, 67 material |
| `build_window_mirror.py`, andra körningen | `changed=False` |
| `build_patio_glass.py --check` | OK |
| Kvällens styrka kl. 22 | DuskLight .1245 ger nattfaktor .905 och opacitet .317, webben har .31735 |
| Dagsvy kl. 14 före och efter | pixelidentiska |
| Uteplatsen kl. 22 från utsidan, med och utan glöd | pixelidentiska (glöden är av utomhus, #2388) |
| Inomhusväggen i vardagsrummet | oförändrad |

## Vardagsrummet kl. 22, alla lampor tända

![Dörrglaset: webb, Unreal före, Unreal efter, efter med släckt rum](door-crops-evening.png)

| Kvot mot webben (R G B), luminans Y | Plattor | Gräs | Tegel |
| --- | --- | --- | --- |
| Före | .59 .46 .32, Y .48 | .19 .36 .01, Y .33 | .33 .15 .07, Y .20 |
| Efter | .81 .78 .58, Y .77 | 1.22 .94 .73, Y .97 | .92 1.36 .99, Y 1.21 |

Den mörkgröna tonen är borta. Gräset är fortfarande grönast, nu med R G B .044 .070 .027 mot webbens .036 .074 .037.
Teglet och plattorna har samma huvudsakliga kulör som på webben. Full 0,90–1,10 per kanal nås inte. Webben blandar
glaset efter tonmappningen, så slöjan blir starkare över ljus bakgrund. Unreal blandar i linjär HDR. Plattornas blå
kanal påverkas dessutom av Unreals varmare uteplatsljus (#2734).

![Unreal före](unreal-evening-before.png)
![Unreal efter](unreal-evening-after.png)

När rummets lampor är släckta (`lamps none`) faller styrkan till webbens `unlit`-andel .3:
![Efter, rummet släckt](unreal-evening-room-dark.png)

## Andra vyer

Övervåningens södra fönster i Hus L är ett annat L1007-glas, sett inifrån. Glöden verkar där på samma sätt:
![Övervåningen utan glöd](unreal-upper-floor-evening-noglow.png)
![Övervåningen efter](unreal-upper-floor-evening-after.png)

Uteplatsen sedd utifrån är oförändrad:
![Uteplatsen kl. 22](unreal-patio-evening-after.png)

Dagsvyn kl. 14 är oförändrad:
![Dag kl. 14 efter](unreal-day-after.png)

## Husekvivalenter

`M_LundenGlass` och `MI_LundenWindowGlass` används av all L-husglasning. Kvällslagret gäller därför i hela Hus L när
kameran står inne i husets box (`MPC_LundenWeather` Box0). Webbens `M.glass` med `windowReflect` gäller på samma sätt
alla fönster i hemmet. Glas utanför `Level_l1007_interaction` får rumsläget tänt, som webbens övriga enheter.
Hus A, B och C ligger utanför Box0. Inifrån deras besöksbara enheter visar Unreal alltså inget kvällslager. Det är inte
kontrollerat om webben gör det där. Den avvikelsen är okontrollerad.
Överljuset ovanför verandadörren får slöjan även på webben: i dekompositionen var skillnaden mellan
ordinarie och svart grundfärg .05–.08 i dess rader.

## Avvikelser (*guess*)

- `EveningGlow` (1.3, 1.5, 1.1) är provnivån g6 för vardagsrummet kl. 22, ingen källsiffra. Glödens svar är olinjärt
  mot exponeringen, så andra kvällstimmar och väder är inte mätta.
- Rumsläget är tänt när en synlig, påslagen lampa står inom 3,5 m från kameran. Native-porten har inga rumszoner.
- Den fullständiga matchningen 0,90–1,10 kräver blandning efter tonmappningen. Det blir en separat uppföljning.

## Korrigering: neutral glöd (efter granskning)

Den första glöden (1.3, 1.5, 1.1) gav en olivgrön slöja. Teglet blev grått och olivfärgat, med G 1,36 gånger webbens.
Webbens uppmätta slöja (med glas − (1 − .317) × dolt glas, linjärt) är nästan neutral: R G B .84 : 1 : .90 över de tre
fälten. Exakt den färgen gav ett grått tegel med R ≈ G (v2 nedan). En neutral glöd (1.2, 1.2, 1.2) ger tegel med
R > G > B, som på webben. [Mätvärden och varianter](neutral/measurements.json).

![Dörrglaset: webb, före, f47274ae (olivgrön), neutral glöd](neutral/door-crops-evening.png)

| Variant, kvot mot webben (R G B) | Plattor | Gräs | Tegel |
| --- | --- | --- | --- |
| f47274ae (1.3, 1.5, 1.1) | .81 .78 .58 | 1.22 .94 .73 | .92 1.36 .99 |
| webbens slöjfärg v2 (1.09, 1.3, 1.17) | .75 .72 .60 | .90 .80 .80 | .76 1.12 1.09, R ≈ G |
| neutral (1.2, 1.2, 1.2), levererad | .78 .69 .61, Y .71 | 1.06 .72 .85, Y .77 | .84 1.01 1.13, Y .97 |

Ingen kanal överstiger webbens med mer än 1,13 gånger. Teglets R G B är .057 .045 .040, med R > G > B som webbens
.068 .045 .035. Dagsvyn kl. 14 och uteplatsen kl. 22 sedd utifrån, med och utan glöd, är fortfarande pixelidentiska.
När rummet är släckt faller lagret till andelen .3.

![Unreal efter, neutral](neutral/unreal-evening-after.png)
![Övervåningen efter, neutral](neutral/unreal-upper-floor-evening-after.png)
![Efter, rummet släckt](neutral/unreal-evening-room-dark.png)
