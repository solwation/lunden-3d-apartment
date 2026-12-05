# Fjärrkontrollens hölje efter den gemensamma diffusa ljusvägen (#2519)

Samma 1 440 × 810-kamera och samma 107 höljespixlar som i [#2446](../2446/windows-remote-ambient/README.md),
21 juni 2026 kl. 14, klart väder, lampor av. Windows Unreal 5.8.4, D3D12, `capture_lighting.py`:s spelexponering
(CSM i stället för virtuella skuggkartor), revision `d85597d4`. Webbreferensen är #2446:s bild (webbens ljuskod är
oförändrad sedan dess). `capture_isolation.py` kör samma fångst och stänger av en ljusterm i taget i minnet; inget sparas.

| Läge | RGB 0–255 | Linjär luminans | Unreal ÷ webb per kanal |
| --- | ---: | ---: | ---: |
| Webb | 2 / 3 / 9 | 0,000978 | – |
| Unreal 29/11 (#2446, ambientkub) | 40,1 / 44,4 / 50,0 | 0,025121 | 20 / 14,8 / 5,6 |
| Unreal nu | 2,0 / 4,0 / 10,3 | 0,001223 | 1,00 / 1,33 / 1,14 |
| Nu, fyllnadsljusets reflex av | 1,0 / 3,0 / 9,9 | 0,000936 | 0,50 / 1,01 / 1,10 |
| Nu, fönster-/hemisfärpassets fyllnad av | 0 / 0 / 0,7 | 0,000016 | – |
| Nu, sol av | 2,0 / 4,0 / 10,3 | 0,001223 | 1,00 / 1,33 / 1,14 |

Överljuset kom från den gamla ambientkuben, som #2424 (`82c9fa35`) har ersatt med `M_LundenWindowDaylight`
(diffus hemisfär med skärmrymds-AO, ingen speglande kubterm). Höljet är nu 1,25 × webbens luminans; skillnaden är en
kodnivå i grönt och 1,3 i blått. Fyllnadsljusets speglande reflex (#2462) står för 0,00029 av luminansen.

![Höljet i webben, Unreal före och nu, samt isoleringsprov](comparison.png)

[Hel Unreal-bild](unreal-fruit-bowl.png) · [Mätning](measurements.txt) · [Fångst](capture.json) · [Kamera](scene.json) · [Mätskript](measure.py)
