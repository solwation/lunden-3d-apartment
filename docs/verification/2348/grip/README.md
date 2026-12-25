# Fingrarnas grepp och lutningen under tung last (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud. Webbsidan: `avatar-held.html` med `key=box&view=side`,
`key=cup&view=hand&noitem` och `key=free&view=hand`. Unreal: `test_peer_held.py` (saken gömd på handbilderna).

- `test_peer_held.py`: alla 35 steg godkända. Greppmorfen finns i figurens mesh och får webbens grepp per sak, lutningen
  är webbens (9,2 grader bakåt för lådan, huvudet går bakåt) och allt går tillbaka med tom hand.
- `test_own_held.py` (spegeln): alla steg godkända, koppens grepp 1,0 och lådans lutning -9,17.
- `test_avatar_looks.py`: `LUNDEN_AVATAR_LOOKS_TEST_OK`, 16 figurer som webbens.

Automationen markerar körningarna som misslyckade på körfel från `BP_LundenOven` (`ShowFriesServing`): klonens
genererade köksbanor är inte synkade efter #2341:s senaste ändring. Inga andra fel loggas.
