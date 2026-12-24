# #2344: innekatten finns kvar efter omstart (Unreal)

`tools/unreal-engine/tests/test_cat_keep.py`, Windows, Unreal 5.8 Play-in-Editor på `L_Lunden` med dold rendering
(2026-12-24). Varje omstart är en ny PIE-session där bara sparfilen bär läget.

| Bild | Visar |
|---|---|
| [found.png](found.png) | Katten dyker upp på en matstol bakom vardagsrumsdörren. |
| [restart.png](restart.png) | Efter omstart: samma katt (ras, päls, namn), samma plats och riktning, sittande. |
| [kitten-restart.png](kitten-restart.png) | En kattunge sparas och kommer tillbaka på samma sätt. |

Godkänt: [result.json](result.json). Buren katt sparas inte, nedsatt katt som ska stanna sparas och finns kvar efter
omstart, en katt som går sin väg glöms, och Återställ hemmet glömmer katten.

Inte provat: det paketerade spelet och att byta spelare (posten ligger i den aktiva spelarens sparfil).
Jämförelsebild från webben togs inte: webbens beteende är oförändrat (`src/keep.js` `cat`).
