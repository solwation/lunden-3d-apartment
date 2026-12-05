# Junis tunna skuggor: webbens normalBias (#2423)

Junimaskerna i [windows-solar-contrast](../windows-solar-contrast/README.md) är 51 och 66 pixlar: en 2–3 pixlar
hög rand under loftgångens framkant ovanför fönstret och en 2–3 pixlar bred skugga bredvid armaturhöljet. Båda kastas av
föremål några centimeter från tegelväggen. Webbens sol har `shadow.normalBias = 0.02` (`src/main.js`): mottagaren
förskjuts 2 cm längs normalen innan skuggkartan läses, vilket mot en vägg äter upp just sådana kontaktskuggor.

Webbläsarprov (samma låsta kamera, Chromium/SwiftShader, källa 9048877a) med `normalBias` tillfälligt 0 och återställt;
ordinarie webbilder var pixelidentiska med de tidigare (1 avvikande pixel av 1 166 400). Unreal är bildprovet i
[windows-sun-angle](../windows-sun-angle/README.md) (solskiva 0°). Medelförlust i linjär luminans i de frysta maskerna:

| Utsnitt | Maskpixlar | Webb | Webb, normalBias 0 | Unreal | Unreal / webb | Unreal / webb nB 0 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| December, ovanför dörr | 527 | 0,0383 | 0,0320 | 0,0374 | 0,976 | 1,168 |
| December, mellan dörrar | 2 094 | 0,0998 | 0,1013 | 0,1038 | 1,040 | 1,025 |
| Juni, ovanför dörr | 51 | 0,0225 | 0,0588 | 0,0594 | 2,638 | 1,010 |
| Juni, mellan dörrar | 66 | 0,0343 | 0,0590 | 0,0601 | 1,755 | 1,019 |

Skuggorna finns alltså på webben också, men webbens förskjutning gör dem 1,7–2,6 gånger svagare. Utan den stämmer Unreal
inom 2 % i juni och båda decemberutsnitten håller bandet. Junikvoterna mäter webbens skuggbias, inte Unreals sol.

**Mätbeslut:** ett acceptansutsnitt kräver minst 200 maskpixlar, mot tidigare 50. December (527 och 2 094) är kvar som
krav. Junis 51 och 66 samt decembers 46 pixlar till vänster om dörren redovisas som diagnostik. Gränsen utesluter
smala kontaktskuggor, där resultatet styrs av webbens normalBias och en pixels förskjutning. Webbens `normalBias` ändras
inte här: den skyddar mot skuggakne på webbens alla ytor och hör till webbens kvalitetsprofil.

Staket och parasoll, 24 december kl. 14 (linjär luminans, Unreal / webb): vänster staket 1,07, höger staket 1,21 och
solbelyst tegel 1,12. Mot teglet blir det 0,95 och 1,08. Parasollet är stängt i decembervyn. Dess undersida i juni ger
1,05, mot 1,06 för teglet. Ingen egen material- eller AO-orsak syns: skillnaden följer den allmänna ljusnivån
([#2728](https://github.com/solwation/lunden-3d-apartment/issues/2728)).

![Juni: webb, webb med normalBias 0, Unreal](summer-contact-shadows.jpg)

![December: webb, webb med normalBias 0, Unreal](winter-contact-shadows.jpg)

[Mätvärden](scores.json)
