# Teglets solskuggor på uteplatsen

Samma låsta kamera den 24 december och 21 juni 2026 kl. 14.00, klart väder. Webben visar sitt ordinarie parasolläge, 0 i december och 1 i juni. Webbläsartestet sparade 1 440 × 810. Windows Unreal 5.8.4 (D3D12 SM6) sparade 640 × 360. Webben skalades till 640 × 360 för mätning och bildmontage.

Solens skuggflagga stängdes av tillfälligt och återställdes. Solen förblev tänd på samma styrka. Alla fyra återställda bilder matchade sina original pixel för pixel. Windows körde klart med kod 0 och tillgångarnas SHA-256 var identiska före och efter.

Maskerna låstes från webben innan Windows-värdena beräknades. Den omgivande tegelklassningen använder röd tegelkulör för att undvika ljusa fogar. En tagen pixel måste förlora minst 0,005 linjär Rec.709-luminans och 5 % när webbens solskuggor slås på. Mätningen använder medelvärdet av skillnaden i samma pixlar med skuggorna på och av. Minst 50 pixlar krävs per redovisat utsnitt. Originalkravet är 0,80–1,20 gånger webbens kontrast.

| Låst tegelutsnitt | Påvisade skuggpixlar på webben | Kontrast Unreal / webb | Motsvarande Unreal-pixlar med minst 0,005 skuggförlust |
| --- | ---: | ---: | ---: |
| 24 december, ovanför terrassdörren | 527 | 0,692 | 335 |
| 24 december, mellan dörrarna | 2094 | 1,031 | 2074 |
| 21 juni, ovanför terrassdörren | 51 | -0,286 | 0 |
| 21 juni, mellan dörrarna | 66 | -0,178 | 4 |

**Underkänt.** Vinterbilderna visar faktisk skugga på teglet. De två bildparen visar också skillnader i skuggornas form och placering. Kvoterna avser samma bildkoordinater, där en skillnad i både skuggans läge och kontrast påverkar utfallet. #2423 är öppet tills skillnaden kan åtgärdas och båda årstiderna verifieras.

![Vinter, den 24 december](patio-christmas-comparison.png)

![Sommar, den 21 juni](patio-summer-comparison.png)

[Frysta fysiska skuggmasker](web-shadow-masks.json) · [Numeriskt resultat](score.json) · [Webbavläsning](web-readback.json) · [Unreal-avläsning och bildhashar](native-readback.json) · [Tidigare isolerat stamprov](../windows-single-trunk/README.md).
