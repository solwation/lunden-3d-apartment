# Välja och starta film på hem-TV:n, och sovrummens delning i PIE (#3016)

Nu går det att välja och starta en film från hem-TV:n i Unreal. Det fungerar när rummet delar TV:n med de andra spelarna. Klicka med fjärrkontrollen på TV:n, så öppnas filmväljaren. Den är samma dialog som i Bion (`WBP_LundenCinema`), men titeln är webbens skärmnamn: "TV · Vardagsrummet", "TV · Sovrum 1" eller "TV · Sovrum 3". Om rummet visar en film öppnar även strömknappen väljaren. [Väljaren](../../../tools/unreal-engine/python/tv_chooser.py) · [Delningen](../../../tools/unreal-engine/python/tv_shared.py) · [PIE-testet](../../../tools/unreal-engine/tests/test_home_tv_chooser.py)

Väljaren följer webben (`TVMedia.show` och `CinemaPlayer`):

- När väljaren öppnas begär spelet kontroll över TV:n. Kontrollen behålls så länge väljaren är öppen.
- Sökningen och förslagen går via launcherns CinemaBridge, och resultaten visas med sina bilder.
- En vald film skickas till rummet med `select`. Om filmen väljs innan kontrollen har kommit, väntar valet på kontrollen. Om någon annan tar kontrollen först, släpps valet.
- Spela, Pausa, 10 s och Stäng av fungerar för den som styr en film.
- När väljaren stängs släpper spelet kontrollen, en gång.

Filmen visas sedan på alla som tittar på den TV:n, både i webben och i Unreal.

## Verifiering

Källrevisionen bygger på `origin/main` 568f2701 och kördes med Unreal 5.8.4 på Windows (D3D12, fast tidssteg 20 fps).

- PIE-testet `test_home_tv_chooser.py` gav 23 av 23 godkända kontroller ([resultat](result.json)). Rummets rader når spelet genom spelarbryggans `peers.csv`.
  - **Sovrum 1 och Sovrum 3:** rummets TV visas bara på den egna TV:n. Mushjulet ger claim, sedan `tv` och release, en gång var. E nekas med webbens text när en webbspelare styr.
  - **Väljaren i Sovrum 1 med den riktiga fjärrkontrollen:** väljaren öppnas med rätt titel och skickar claim. Förslagen söks via launchern och resultaten visas. Med kontrollen står det "Du styr TV · Sovrum 1. Filmen visas på TV-skärmen.", och kontrollen behålls. Vald film ger `select` och sedan release, och väljaren stängs. Rummets film kontrolleras och täcker skärmen.
  - **Val innan kontrollen:** först claim, sedan `select` när kontrollen kommer, sedan release.
  - **Pausa:** skickar `pause` med rummets position, och stängning släpper kontrollen.
  - **Utan rum:** fjärrkontrollens vanliga klick finns kvar.
- Launcherns `dotnet test --filter HomeTv` gav 3 av 3 godkända tester (WSL). Det levande testet mot en lokal Worker har ett nytt steg 10: spelets paket från väljaren i Sovrum 1 (claim, `select`, release) når webbspelaren där som en spelande film, och ingen behåller kontrollen.
- `test_home_tv_shared.py` (vardagsrummets delning, #2688) gick igenom igen.
- `build_cinema.py`, `build_lounge_tv.py`, `build_santa.py` och `build_new_year.py` gick igenom med `--check`.
- `test_cinema.py` kördes inte. Bions dialog har bara fått en ändring: titeln ligger nu i ett utbytbart textfält. Testet behöver launcherns CinemaBridge mot den riktiga Workern och YouTube. Samma dialog provades i stället med väljartestet: öppna, sökresultat, val, knappar och stängning.

## Bilder

| Webben | Unreal |
|---|---|
| ![Webbens filmväljare för Sovrum 1](web-bedroom1-chooser.png) | ![Unreals filmväljare för Sovrum 1](unreal-bedroom1-chooser.png) |

Webbens bild är tagen utan anslutning till rummet, därför har den inga sökresultat. Webbens namndialog syns bakom väljaren. I Unreal kommer resultaten från testets svar från launchern, med en ersättningsbild som miniatyr.

![Sovrum 1 visar rummets program](unreal-bedroom1-shared-on.png)
![Sovrum 1 visar den valda filmen med titel och tid](unreal-bedroom1-film.png)

## Avsiktliga skillnader

- På webben öppnar även E väljaren när spelaren står i rummet. I Unreal är E fortfarande den vanliga av/på-knappen.
- Dialogen i Unreal saknar knappen "Vanliga TV-kanaler". Det sköter E, mushjulet och fjärrkontrollens strömknapp.
