# Stamskuggor på gården i januari och juni

Samma gårdskamera som #2325, den 15 januari och 21 juni 2026 kl. 14.00, klart och snöfritt. Webbens 1 440 × 810 bilder skalades till 640 × 360 för jämförelse mot Windows Unreal 5.8.4, D3D12 SM6.

Provet ändrade tillfälligt enbart skuggkastningen från webbens 25 stam- och björkbuntar, respektive Windows-komponenterna för 812 stammar och 15 björkar. Solens styrka och övriga skuggkastare var kvar, inklusive junis trädkronor. Original och återställda bilder var pixelidentiska för båda plattformar och datum. Windows avslutades med kod 0 och Content-filerna hade identiska SHA-256 före och efter.

| Utsnitt | Webbens skuggpixlar | Motsvarande Unreal-pixlar som reagerade | Skuggkontrast Unreal / webb |
| --- | ---: | ---: | ---: |
| Januari, gräs i tidigare diagnosutsnitt | 80 | 64 | 1,094 |
| Januari, högra gräset | 202 | 202 | 1,292 |
| Januari, staketets kant, explorativt | 335 | 331 | 1,183 |
| Juni, högra gräset | 101 | 23 | 0,275 |

Skuggkontrasten är medelvärdet av luminansskillnaden med och utan stamskuggor på de positioner där webben tappar minst 0,003 linjär Rec.709-luminans och 3,5 %. Den första låsta staketrutan hade ingen påvisad stamrespons i webben. Staketkanten valdes efter granskning av den fysiska skuggkartan och används som explorativt prov.

Januarivyn visar grenskuggor på både gräset och den närmaste staketkanten. Flera tunna konturer längre åt vänster skiljer sig fortfarande. Junivyn visar kvarvarande kronskuggor med samma aktiva trädgrupper före och efter återställningen. En historisk jämförelse av junivyn före och efter förändringen av den fysiska solen återstår.

![Januari, med och utan stamskuggor](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-branch-shadows/january-comparison.png)

![Juni, med och utan stamskuggor](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-branch-shadows/june-comparison.png)

![Januari, rött markerar minst 0,003 ökning i linjär luminans när stamskuggorna slås av](https://raw.githubusercontent.com/solwation/lunden-3d-apartment/6d54ba006c7d63eb1d56735f48deb4f141569b9d/docs/verification/2444/windows-branch-shadows/january-branch-map.png)

[Webbens skuggmasker](web-masks.json) · [Mätresultat](score.json) · [Webbavläsning](web-readback.json) · [Windows-avläsning](native-readback.json).
