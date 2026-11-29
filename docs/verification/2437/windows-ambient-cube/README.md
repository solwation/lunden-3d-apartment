# Hemisfärkubens ljus vid entrén och på gården

Det låsta provet kördes i Windows Unreal 5.8.4, D3D12 SM6, med de två publicerade kamerorna i #2437, den 21 juni 2026 kl. 14.00 i klart väder. Bilderna är 640 × 360. De laddade löven använder atlasen och klippgränsen 0,4 från #2449.

Efter en oförändrad kontrollbild sänktes enbart Ambient-kubens intensitet från 4,565 till 0 och återställdes. Blandningsvikten 0,231873, SkyLight-intensiteten 2,0 och MPC-värdet WindowAmbientFill 1,058500 behöll sina värden. Både den oförändrade kontrollen och den återställda bilden matchade sina original pixel för pixel i båda vyerna. Windows avslutades med kod 0. SHA-256 för samtliga 5 439 Content-filer var identiska före och efter.

| Mätning relativt låst webbreferens | Ordinarie kub | Kubintensitet 0 | Intervall |
| --- | ---: | ---: | ---: |
| Entrégräs, R/G/B | 0,623 / 0,724 / 0,764 | 0,000 / 0,000 / 0,015 | 0,90–1,10 |
| Gårdskronornas mättnad, vänster/mitten/höger | 0,857 / 0,804 / 0,986 | 1,571 / 1,541 / 1,752 | 0,85–1,15 |

Kubprovet ändrade 207 795 RGB-pixlar i entrén och 215 185 på gården. När kuben är avstängd blir skuggade delar nästan svarta. Entrégräset och mittkronan är fortfarande utanför mätgränserna med ordinarie ljus. #2437 är öppet för gräs- och kronmatchningen.

![Entré A och gården med ordinarie respektive avstängd kub](comparison.png)

[Full mätning och bildhashar](measurements.json) · [Sparad Unreal-avläsning](native-readback.json).
