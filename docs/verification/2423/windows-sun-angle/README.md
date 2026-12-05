# Skarpare solskuggor: solskiva 0° (#2423)

Unreal Engine 5.8.4, D3D12/SM6, virtuella skuggkartor (spelets profil), ombyggd `BP_LundenSky` från `build_lighting.py`
med `SUN_SOURCE_ANGLE = 0` via ordinarie `sync-import.ps1` (export de35bd74, källa d4285fd0 + ändringen). Samma låsta
kamera och samma frysta webbmasker som i [windows-solar-contrast](../windows-solar-contrast/README.md)
(`web-shadow-masks.json`, SHA-256 1543798f…). Webbens bilder är desamma som i [windows-shadow-saved-map](../windows-shadow-saved-map/README.md).
Kvoten är Unreals medelförlust i linjär luminans när solens skugga slås av, delad med webbens, i samma pixlar.
Godkänt: 0,80–1,20 per utsnitt.

| Bild | Dec. ovanför dörr | Dec. mellan dörrar | Juni ovanför dörr | Juni mellan dörrar |
| --- | ---: | ---: | ---: | ---: |
| Solskiva 0° (produkt), första bilden | 0,933 | 1,076 | 2,601 | 1,796 |
| Solskiva 0,5357° (tidigare standard, tillfälligt i samma körning) | 0,807 | 1,039 | 2,660 | 1,788 |
| Solskiva 0° efter återställning | 1,003 | 1,075 | 2,601 | 1,796 |

Decemberkontrasten ligger inom bandet i båda utsnitten. Tidigare uppmättes 0,734/1,058 med standardvinkeln efter uppvärmning
([sparad karta](../windows-shadow-saved-map/README.md)); i denna körning gav den 0,807 som första jämförelse efter produktbilden.
Juni påverkas inte av solskivan (2,60 → 2,66 och 1,80 → 1,79): de 51 och 66 maskpixlarna i juni är smala skuggor av fönsterbleck
och armaturhölje, där Unreal ger djupare skugga än webben oavsett skärpa. Den avvikelsen är kvar utanför bandet.

Solskivan gäller bara den skuggkastande `Sun`; den synliga solskivan i himlen ritas av `SunAtmosphere` och ändras inte.
Kontrollvy i annan zon: Hus A den 16 november kl. 14, med fasaden i skugga, ändrade bara 511 av 230 400 pixlar (29 med mer än
10 RGB-steg) mellan 0,5357° och 0°. Webbens skuggor av bänkar och pollare på gräset saknas fortfarande i Unreal med båda vinklarna.

![December](patio-christmas.jpg)

![Juni](patio-summer.jpg)

![Hus A i november](facade-a-november.jpg)

[Mätvärden](scores.json) · [Unreal-avläsning per bild](readbacks.json)
