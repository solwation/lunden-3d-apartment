# Hagstaketet ovanför åbrinken från parkstigen · #2970

Vyn `footpath` i `tools/unreal-engine/tests/test_river_habitat.py` (öga `[-25546.8, 24149.87, -417.03]` cm, 15 juli 13:00,
horisontell FOV 40°) visade i Unreal en hög ljusgrön platå där webben har åbrinken och hagstaketet.

**Orsak:** testets bild, inte spelet. `capture()` tog sina 24 bilder inom ett enda tick. Nanite strömmar en vys sidor bara
medan motorn tickar, så en ny vy ritades med nätens grövsta rotsidor: staketets tunna ribbor och stolpar försvann nästan
helt och den bortre slänten blev en grov platå. Exporten och Unreal-marken är desamma som webbens: marken längs vyn
(var fjärde meter, `south-land` och `site-terrain-remainder`) ligger på samma höjd i webben, i exportens GLB och i Unreals
spårningar (t.ex. −4,90 / −3,53 / −3,00 m 28, 32 och 44 m bort), och staketet står där webben har det (`paddock-fence`,
fri sikt till staketet 25,6–28,1 m bort).

**Rättning:** en bild från en ny vy tas först över 90 tick (`STREAM_TICKS`), så att Nanite hinner strömma vyns sidor.

| Webben (`river-habitat-web.cjs`) | Unreal efter rättningen |
|---|---|
| ![webb](web-footpath.png) | ![unreal](unreal-footpath.png) |

Bara staketet, före och efter strömningen (samma vy, endast `paddock-fence` ritad):

| Ett tick (före) | 90 tick (efter) |
|---|---|
| ![ett tick](unreal-footpath-fenceonly.png) | ![strömmat](unreal-footpath-fenceonly-streamed.png) |

Kontroller: `Editor.Python.Lunden.test_river_habitat` (-WithRhi) grön på synkad `main` (CI-export `05b3fd828a8fad1d`);
webbilden från samma öga och vy.

Kvarvarande skillnader: trädkronornas prickiga skuggor på slänten (Unreal är avsiktligt mer realistisk, #2441) och
hagens grästuvor bakom staketet (#2951).
