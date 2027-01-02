# Golv, kakel och uteplats (#3096, rad #2741)

Bilderna är ritade med `tools/unreal-engine/shader-floor.mjs`: samma golv, ögonhöjd 1,62 m och lutning 30° nedåt, med webbens egen
karta till vänster och Unreal-materialets kod till höger. De visar bara grundfärgen, inte ljus eller TSR. Inget är byggt eller sett i Unreal.

| Yta | Fogarnas mörkhet mot webben innan | efter |
| --- | --- | --- |
| Uteplats och gångar (1-14 m) | 0,84-0,87 | 0,92-0,96 |
| Kakelvägg L1007 (1-14 m) | 1,34-2,58 | 0,89-1,00 |
| Badrumsgolv L1007 | negativ: ljusare fog än platta | 0,86-0,97 |
| Hallgolv L1007 | negativ: ljusare fog än platta | 0,85-0,93 utan plattornas slumpvisa variation |

- `hall.jpg`: hallens golv. Webbens fog är `#46484a`; Unreal hade kvar den ljusgrå `#b9bbbb`.
- `paving.jpg`: uteplatsens plattor.

På 8-14 m är stänkskyddets och standardkaklets fogar fortfarande 1,15-1,46 gånger webbens. Så långt ifrån ses de inte inomhus.
Granitkeramikens prickar ritas inte.
