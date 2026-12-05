# Klotgrillens fyllnadsreflex (#2462)

Windows Unreal 5.8.4, D3D12/SM6, virtuella skuggkartor. Ljuset är ombyggt med `build_lighting.py` på 9048877a
plus ändringen: `BP_LundenSky` har ett eget `Fill`-ljus som motsvarar webbens skuggfria nordostliga fyllnadsljus
(`LIGHTING.sky.fill`). Det ger bara glans, med solens glanskalibrering 0,50, och stängs tillfälligt av i
före-bilderna. `--check` gav `LUNDEN_LIGHTING_OK`. Bildprovet läste tillbaka 2,336 lux i januari och 2,333 lux i juni
(= 20/3 × fyllnad × dagsljus) och riktningen (−0,716, 0,447, −0,537). Kameran är `patio-snowman` från #2445 på
1 440 × 810, kl. 14.00, klart väder. Webbilderna och mätområdena är desamma som i [föregående prov](../README.md).

Medelluminans, Unreal/webb (linjär Rec.709):

| Utsnitt | Jan. före | Jan. efter | Juni före | Juni efter |
| --- | ---: | ---: | ---: | ---: |
| Lock | 0,876 | 0,878 | 1,058 | 1,066 |
| Skål | 0,940 | 0,940 | 0,944 | 0,943 |
| Blå reflex (`leftGlint`) | 0,058 | 1,375 | 0,056 | 1,356 |
| Bord, kontroll | 1,208 | 1,279 | 1,243 | 1,316 |

Locket och skålen var redan svarta och nära webben i den här bildvägen efter #2423:s solskiva 0°. Det som saknades
var den blå reflexen till vänster på locket. Den fanns inte alls i Unreal (0,06) och sitter nu på webbens plats, något
starkare (1,36–1,38). Samma material (`std_ffffff_r38_m15_vc`) används bara av grillens lock och skål i hela exporten.

Ljuset gäller hela världen, som på webben. Kontrollvyer: uteplatsen den 24 december ändrade 64 671 av 1 166 400
pixlar, varav 1 088 med mer än 10 RGB-steg (främst en glanslinje på stupröret). Hus A den 16 november ändrade 319 952
pixlar, varav 2 758 med mer än 10 steg (glans på fönsterbleck och räcken).

![Grillen i januari](grill-jan.jpg)

![Grillen i juni](grill-jun.jpg)

![Uteplatsen före och efter](patio-fill.jpg)

![Hus A före och efter](facadea-fill.jpg)

[Mätvärden](scores.json) · [Avläsningar](readbacks.json)
