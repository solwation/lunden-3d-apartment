# Regn och snö (#3095, rad #2842)

`rain-snow.jpg`: regn (överst) och snö (underst) med styrka 0,8, ögonhöjd 1,62 m, vågrät blick och mörk bakgrund. Till vänster webbens
droppar enligt `src/weather.js`, i mitten och till höger koden i `M_LundenPrecipitation` före och efter. Inget är byggt eller sett i Unreal.

| Ljus som läggs till, mot webben | innan | efter |
| --- | --- | --- |
| Regn, vågrät blick / 20° nedåt | 1,6 / 2,2 | 1,2 / 1,6 |
| Snö, vågrät blick / 20° nedåt | 3,6 / 4,3 | 1,3 / 1,7 |

Webben sprider dropparna jämnt i luften. Unreal fyllde samma andel rutor på åtta cylindrar runt ögat, så det låg 19 gånger för många
droppar på 1,2 m. De bortre strecken tonades dessutom ned, medan webben ritar alla streck lika starkt. Cylindrarna har kvar lite fler nära
droppar än webben i den nedåtriktade vyn.
