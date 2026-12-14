# Auto-grafik i installerad Windows 0.2.19 (#2753)

Den signerade testinstallationen (startapp 0.2.6, innehåll 21, spel från `82990422b`, som innehåller `49df6830`) kördes i 1920×1080 på OLW-B-W11 (Quadro P620, Core i7-10850H). Spelet låg på ett dolt skrivbord och styrdes med tangenttryck. VSync var avslaget i testprofilen, och profilen återställdes efteråt.

| Läge | Vald nivå | Bildfrekvens ute i spelet | Grafikkort |
| --- | --- | --- | --- |
| Auto, mål 60 FPS | Lägsta | 50–52 FPS under 58 s | 99 % |
| Auto, mål 30 FPS, de första 45 s | Lägsta, höjer sedan | 50–53 FPS | 99 % |
| Auto, mål 30 FPS, efter ungefär 70 s | Låg | 31 FPS | 99 % |
| Manuell Medel, mål 30 FPS | Medel | 19 FPS | – |
| Samma efter omstart | Medel, ändras inte på 25 s | 19 FPS | – |

Med 60-målet stannar Auto på den lägsta nivån, som tar omkring 20 ms per bild mot målets 16,7. Med 30-målet höjer den till Låg, som tar omkring 32 ms mot målets 33,3.

## Begränsning

Bara vyn vid entrén mättes i den installerade versionen. Issuet bad om ett lätt avsnitt inne i L1007 och ett tungt högt över kvarteret. De vyerna är bara mätta i Play In Editor ([#2525](../2525/README.md)), eftersom det dolda fönstret inte kan styras med mus.

## VSync i ett dolt fönster

Med VSync på visar ett dolt fönster 12–13 FPS oavsett nivå, medan grafikkortet bara går på omkring 20 %. Auto tolkar det som hög belastning och sänker till Lägsta. Bildfrekvensen i tidigare fönsterprov (#2980, #3090) är därför inte spelets hastighet. Mät med `bUseVSync=False`.
