# Ryck vid träff och omkullslagen figur (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud. Webbsidan: `avatar-held.html?key=knock-hit` och `key=knock-fall`
(`capture-avatar-held.cjs`). Unreal: `tests/test_peer_knock.py` vid ån, med den andra spelaren genom den riktiga
mottagaren och launcherns `lv`-rad.

- `web-hit-front.png` / `unreal-hit-front.png`: en träff framifrån, 0,1 s efter: överkroppen viker sig framåt och huvudet
  slår bakåt.
- `web-knock-fall.png` / `unreal-knock-fall.png`: utslagen med skytten bakom, 0,83 s in i fallet: figuren har sjunkit
  ihop och faller framåt, bort från skytten, där den stod. Namnskylten är dold under fallet.
- `unreal-standing.png`: samma figur stående före träffen.

Bildvinklarna är bara ungefär desamma: webben visar figuren från höger sida i en tom studio, Unreal från dess högra sida
på gräset.
