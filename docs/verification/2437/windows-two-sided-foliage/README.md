# Kronorna med Two Sided Foliage (#2437)

Lövmastern `M_LundenFoliage` byggs nu med Unreals skuggningsmodell Two Sided Foliage. Bladens egen färg används som genomlysningsfärg och `OpticalOpacity` är 0,02 (`LEAF_OPTICAL_OPACITY` i `tools/unreal-engine/python/build_vegetation.py`, en kalibrering och därmed en *guess*). Ändringen gäller `MI_LundenLeaf`, `MI_LundenVine` och `MI_LundenPerennial`. Assets är byggda med den vanliga `build_vegetation.py`, och `--check` passerade. Kronornas markskuggor och husskuggan från #2438 finns kvar.

Proven kördes i ordinarie PIE-spelvy (UE 5.8.4, D3D12/SM6, `-RenderOffScreen`) på `L_Lunden` med grafikprofil Hög. Profil 3, `r.ShadowQuality=5` och `r.Shadow.Virtual.Enable=1` lästes tillbaka. Övriga villkor var klart väder den 21 juni 2026 kl. 14.00, vegetationsmånad 6 och låsta kameror med 104,5049° horisontellt synfält. Bilderna är original från spelviewporten i 640 × 360 och togs med fixturen [`test_crown2437.py`](test_crown2437.py). Mätningen gjordes med [`measure.py`](measure.py), som använder samma utsnitt och metod som [`crown-contract.json`](../crown-contract.json) och gräsutsnittet i ärendet. Alla siffror finns i [`measurements.json`](measurements.json).

Fixturen återger den tidigare serien. Ordinarie kronor gav 1,1996 / 1,1224 / 1,3066 mot tidigare 1,1931 / 1,1214 / 1,2962.

| Läge | Kronmättnad vänster / mitten / höger mot webben | Entrégräs R / G / B mot webben, likvärdig sol |
| --- | --- | --- |
| Före (Default Lit) | 1,1996 / 1,1224 / **1,3066** | 1,0672 / 1,0838 / 1,0818 |
| Optisk opacitet 0,04 | 1,0549 / 1,0558 / 1,1391 | 1,0673 / 1,0841 / 1,0824 |
| 0,04, upprepad körning | 1,0531 / 1,0550 / 1,1378 | 1,0673 / 1,0839 / 1,0823 |
| **0,02 (levererad)** | **1,0473 / 1,0552 / 1,1229** | **1,0672 / 1,0842 / 1,0821** |
| Tolerans | 0,85–1,15 | 0,90–1,10 |

Gräset mäts med webbens solkastare enligt [beslutet om likvärdig sol](https://github.com/solwation/lunden-3d-apartment/issues/2437#issuecomment-7345656458). Det betyder att bara de fyra byggnadsdelarna från #2438 har `CastShadow` av, och bara i bilden `entrance-a-sun`. I den ordinarie entrébilden ligger rutan i husskugga, med 0,59 / 0,74 / 0,54, och den skuggan är avsiktlig. Lövändringen påverkar inte gräset.

Högerkronans marginal är 0,027 vid 0,02. Två körningar med samma material skilde sig med högst 0,0018. Kronorna blir också ljusare. Högerkronans HSL-ljushet steg från 0,239 till 0,281, och webben har 0,313.

**Annan zon med samma lövmaterial.** Skolgårdens stora träd på campus (#2603) mättes i ett eget kronutsnitt [0,10, 0,06, 0,30, 0,20]. Webbsidan av [`campus-schoolyard.jpg`](../../2603/campus-schoolyard.jpg) användes som referens. Mättnadskvoten gick från 1,127 till 0,995 och ljusheten från 0,139 till 0,176, mot webbens 0,187. Unrealkameran är en ungefärlig ögonhöjd och inte pixelmatchad, så siffran är en kontroll av att resultatet inte blivit sämre, inte en acceptansmätning.

![Webben, Unreal innan och efter, gården](comparison-courtyard.png)

| Innan | Efter |
| --- | --- |
| ![](before-courtyard.png) | ![](after-courtyard.png) |
| ![](before-entrance-a-sun.png) | ![](after-entrance-a-sun.png) |
| ![](before-entrance-a.png) | ![](after-entrance-a.png) |
| ![](before-campus-schoolyard.png) | ![](after-campus-schoolyard.png) |
