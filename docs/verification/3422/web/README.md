# Sekretären på webben · #3422

Jämförelse för Windowsversionen. Från projektroten, med Playwright tillgängligt, kör `python3 -m http.server 8422 --bind 127.0.0.1` och i en annan terminal

```sh
tools/browsertest.sh node tools/secretarymove3422.cjs http://127.0.0.1:8422
```

Provet kör Chromium med en tom profil, utan molnanslutning. Det anger en fast
flytt i ommöbleringens förhandsvisning och bekräftar den med spelets ordinarie
lokala sparning. Sekretären går från (5,50 · 0 · 9,35) till (3,15 · 0 · 8,85)
meter och vrids ett kvarts varv från −X till +Z. En ny flik läser in samma
profil. Bilderna visar denna återlästa möblering i juni kl. 12 med spelets
testgrafik och 72° vertikalt synfält.

| Bild | Kamera (x, y, z) | Siktpunkt (x, y, z) |
| --- | --- | --- |
| [Gamla platsen vid tv:n](wall.png) | 4.39, 0.87, 9.78 | 5.45, 0.78, 9.10 |
| [Bil och papper i stora lådan](car.png) | 3.13, 0.91, 9.53 | 3.18, 0.58, 9.19 |
| [Kritor med nedfälld skrivskiva och bilen på golvet](crayons.png) | 3.32, 1.35, 9.27 | 3.35, 0.93, 9.15 |

I webbkoden är varje sak hemma i sin egen låda. Det gäller elva vanliga saker
och arton möjliga fynd i den hemliga lådan, där bara ett syns åt gången.
Provet jämför lägena före och efter flytten och kontrollerar returmålen.
Det öppnar alla åtta lådor och använder bilens plock- och returmål.
En stängd låda blockerar returen. När bilen läggs på golvet ligger den kvar
där även om sekretären återställs. Sedan kan bilen läggas tillbaka igen.
