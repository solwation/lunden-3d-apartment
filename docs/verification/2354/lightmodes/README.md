# #2354: de smarta högtalarnas meny, ljuslägen och disco i Unreal

Unreal 5.8.4, Windows, D3D12 utanför skärmen, fixerade 20 bilder/s, PIE på `L_Lunden`. Webben: samma källa i
headless Chromium (`?time=22&weather=clear`), menyn ovanpå en riktig bildruta.

`tests/test_nest_modes.py` gick grönt (`LUNDEN_NEST_MODES_TEST_OK`, [result.json](result.json)), liksom `test_nest.py`
och `test_sonos_life.py` i samma körning (3 av 3):

- menyn vid skärmen i köket är webbens rader ("1  Prata  ◀ E", "2  Ljuslägen …", "3  Myslägen …" och tipsraden);
  riktig 2 och 1 tänder "allt på": alla 13 rumsbrytare och alla 21 småljus, hållna mot skymningen, och skärmen säger
  webbens replik; första sidan får "4  Avsluta ljusläget";
- ett nytt läge ovanpå behåller ögonblicksbilden från före det första; klockan 22 följer de hållna lamporna inte
  skymningen; hjulet markerar Avsluta och riktig E avslutar: spelarens egna brytare och lampa står kvar, resten går
  tillbaka och de skymningsstyrda lamporna tar skymningens läge;
- fönsterlamporna är SYMFONISK-lampan och Hue Go, som i webbens kommentar;
- discot (riktig 3, 3) startar musiken på discokanalen och byter lampornas färg i takt genom webbens palett; riktig 4
  ger tillbaka färgerna, pausar musiken och sätter tillbaka kanalen; musik som redan spelar lämnas orörd;
- ett strömavbrott släpper läget: lamporna står kvar och följer skymningen igen.

| Webb | Unreal |
|---|---|
| ![Menyn vid skärmen, webben](web-menu.png) | ![Menyn vid skärmen, Unreal](unreal-menu.png) |
| ![Disco i vardagsrummet, webben](web-disco.png) | ![Disco i vardagsrummet, Unreal](unreal-disco.png) |

Menybilderna är tagna vid olika tid (webben 22, Unreal 12) och lite olika ställen; de visar menyns rader. Kända
skillnader: Unreal visar menyn som en textruta med mindre text (webben har knappar), och discot färgar lampornas ljus
men inte skärmarnas sken, så färgerna blir svagare än på webben. Inget röstljud (motorn har ingen svensk röst).
