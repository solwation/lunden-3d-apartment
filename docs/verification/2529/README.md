# #2529 Steglösa gardiner och plisségardiner i L1007 (Unreal)

Windows 11, Unreal Engine 5.8.4, sammansatta `/Game/Lunden/Maps/L_Lunden` i dolt spelläge (`-RenderOffscreen -D3D12`,
1440 × 810). Export från `8d1752f2` med `interaction.windowCoverings[].motion` (21 lägen per gardin). Webbens bilder togs
med `tools/unreal-engine/capture-web-views.cjs` och samma vyer (`tools/unreal-engine/tests/coverings-views.json`),
15 november 2026 kl. 14.00, klart väder. Spelprovet är `tools/unreal-engine/tests/test_window_coverings.py`
([mätresultat](unreal-result.json)).

![Plisségardinen i köket vid 0, 50 och 100 %](plisse-kok.jpg)

![Den tryckta gardinen i Sovrum 1 vid 0, 50 och 100 %](gardin-sovrum1.jpg)

**Läge och form.** Alla 13 gardiner och plisségardiner placerades i mittläget. Varje rörlig del låg inom 0,0001 cm
från webbens `Blind.set`/`Curtain.set` (centrum och halvmått). I de två bildvyerna stämde 0, 0,5 och 1 inom 0,0001 cm.

**Rörelse med E** (riktig tangent genom spelarens kontroll):

| | håll E | läge vid släpp (förväntat) | tryck: tillbaka till 0 | tryck: hela vägen till 1 | ljud |
|---|---|---|---|---|---|
| Plisségardin, kök | 1,551 s | 0,2659 (0,2698) | 1,554 s (1,529) | 5,789 s (5,749) | 0 och 0 (webben: inga) |
| Gardin, Sovrum 1 | 1,565 s | 0,5704 (0,5865) | 1,560 s (1,522) | 2,714 s (2,668) | 4 och 7 (förväntat 4 och 7) |

Efter släppt tangent stod gardinen still (samma läge 0,5 s senare). Tangentens upprepning medan den hålls (63 respektive
49 händelser) räknades som samma tryck. Varje stopp skrev läget i spelarens sparfil.

**Omstart.** En ny spelsession återställde plisségardinen till 0,142003 och gardinen till 0,233434, exakt som de lämnades.

Ljusgenomsläpp genom tyget följs i #2751 och luftdraget i #2752.
