# Soldatlistens mipnivåer, #2498

Den ljusa vågiga överkanten över Å-husens fönster är vikning (aliasing) i soldatlistens textur. Interchange importerade
den 256 × 320 stora atlasen `site-opening-soldiers` utan mipnivåer (`MipGenSettings` NoMipmaps, `ListTextures`: 1 nivå),
eftersom bilden inte har tvåpotensstorlek. På avstånd samplar Unreal då enstaka texlar och de ljusa fogarna mellan de
stående teglen bildar bågar. TSR (Windows Hög) jämnar ut det mesta men inte allt. FXAA, som den äldre Linuxprofilen
använde, visar hela mönstret. Webben bygger mipnivåer för varje canvas och visar raka skift.

Rättning: importören (`import_world.py`, version 12) ger varje importerad textur som Interchange lämnat utan mips
`FromTextureGroup`. UE 5.8 bygger då 9 nivåer för atlasen utan att ändra storleken. Import och `--check` underkänner en
importerad textur utan mips (`LUNDEN_IMPORT_TEXTURE_MIPS`). Atlasen delas av Hus A, B och C. Hus L har inga soldatskift.
Samma importregel gäller alla zoners importerade bilder; 81 av de 203 texturerna under `Generated/` har icke-tvåpotensstorlek (bland annat Hus L:s och lägenhetens bilder).

![Gården: webb, äldre Linux, Windows FXAA och TSR före och efter](courtyard-compare.png)

![Entré A, Hus C i bakgrunden: samma jämförelse](entrance-compare.png)

## Prov

Windows, UE 5.8.4, D3D12 SM6, Hög, Nanite och VSM på, samma låsta kameror och väder som tidigare prov i #2498
(21 juni 2026 kl. 14, klart, lampor släckta, 1440 × 810, horisontell FOV 104,5°). Bara kantutjämningen
(`r.AntiAliasingMethod` 4 = TSR, 1 = FXAA) och atlasens mipinställning växlades.

| Gårdsmask, 18 listpixlar | Ljusa neutrala | Median Y | p90 Y |
| --- | ---: | ---: | ---: |
| Webb | 0 | 0,054 | 0,060 |
| Äldre Linux (#2428) | 5 | 0,085 | 0,173 |
| Windows FXAA före, två bilder | 3 / 3 | 0,037 / 0,037 | 0,169 / 0,169 |
| Windows TSR före, två bilder | 0 / 0 | 0,042 / 0,048 | 0,058 / 0,069 |
| Windows FXAA, mips i minnet | 0 | 0,073 | 0,090 |
| Windows FXAA, mips + utsträckt 256 × 512 | 0 | 0,079 | 0,105 |
| Windows FXAA efter importen, två bilder | 0 / 0 | 0,073 / 0,073 | 0,090 / 0,090 |
| Windows TSR efter importen, två bilder | 0 / 0 | 0,080 / 0,076 | 0,086 / 0,084 |

Windows med FXAA återskapar Linuxbildens bågar på samma ställen (3 ljusa neutrala pixlar, p90 0,169 mot Linux 0,173),
och två bilder i följd är identiska. Med mips försvinner bågarna i både FXAA och TSR. TSR-bildernas p90 skiljer nu
0,002 mellan två bilder, mot 0,011 före (och 0,021 i det tidigare skuggprovet). Utsträckning till tvåpotens behövs
inte. Listen är något ljusare än på webben (median 0,073–0,080 mot 0,054), eftersom fogarna nu blandas in på avstånd.

Efter importen läste spelet den sparade atlasen med 9 mipnivåer (`ListTextures`). Hela `import_world.py` kördes sedan
med den nya importören för alla zoner (export från 33883427, `check-export.mjs` aktuell): varje zon importerades om
(`changed: importerVersion`), kontrollen `LUNDEN_IMPORT_TEXTURE_MIPS` godkände 145 importerade texturer i 20 zoner (kvarteret 25,
hus-l 14, l1007 85 med flera) och körningen slutade med `LUNDEN_IMPORT_OK`, exit 0, på 11 minuter. De härledda nivåerna
byggs om av den vanliga `sync-import.ps1`. Linux kördes inte; den använder samma import.

Filer: [provfixture](test_window_soldier_mips.py) och [efterprov](test_window_soldier_mips_after.py) med körskript
([2498-mips.ps1](2498-mips.ps1), [2498-mips-after.ps1](2498-mips-after.ps1)) och kameralåset
[../fixture/2498-lock.json](../fixture/2498-lock.json), mätvärden [courtyard-soldier-mask.json](courtyard-soldier-mask.json),
fångstkvitton [native/capture-trial.json](native/capture-trial.json) och [native/capture-after.json](native/capture-after.json),
originalbilder före och efter i [native/](native/).
