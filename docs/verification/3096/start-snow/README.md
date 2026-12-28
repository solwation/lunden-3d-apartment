# Snö på gatan framför L1007

Kontroll av #2786 i den sammansatta spelkartan efter import. Gatuasfalten vid START använder `MI_LundenAsphalt_StartNight`. Båda spelvyerna står vid x = 2,875 m, z = −12 m med ögat 1,62 m över mark. De är riktade mot fasaden med −22° lutning (Unreal-yaw 90°). Datumet är 21 juni 2026 kl. 14, klart väder. Webben använder det tvingade snötäcket i spelet. Windows använder `BP_LundenRealWeather`, och provet läste tillbaka `SnowCover` före varje bild.

| Snötäcke | Spelbilder | Webb, ljusa pixlar på vägen | Windows, ljusa pixlar på vägen |
| --- | --- | ---: | ---: |
| 0 | [Barmark](street-0.jpg) | 0 % | 0 % |
| 0,5 | [Fläckvis snö](street-0p5.jpg) | 3,95 % | 0,86 % |
| 1 | [Heltäckande snö](street-1.jpg) | 100 % | 100 % |

Andelarna är uppmätta i okomprimerade Windowsbilder (1014 × 550) och webbens JPEG-bilder (1440 × 810), före storleksanpassning för jämförelsen. Mätområdet sträcker sig från 35 till 95 % av bildbredden och från 40 till 99,5 % av höjden. Var tredje pixel provtogs i varje led. En pixel räknas som ljus om 0,2126 R + 0,7152 G + 0,0722 B överstiger 180. Fläckarnas form och position skiljer mellan webben och Windows. På båda plattformarna blir vägen fläckvis snötäckt vid halvnivån och helt vit vid full nivå.
