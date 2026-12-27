# #2969: blåmusslor att ta, knäcka, lägga ner och lägga tillbaka i Höje å

Unreal-bilderna är tagna av `tools/unreal-engine/tests/test_river_mussels.py` (vanlig PIE med `-WithRhi -FixedFps 20` på
L_Lunden, juni kl. 14, klart väder). Spelaren går från norra stranden ut i ån vid referenssträckan med W, simmar till
musselklungan närmast (spot 155, Unreal (4127, 12007) cm), dyker med Vänster Ctrl och använder E. Webbilderna är tagna av
`tools/unreal-engine/tests/mussels-web.cjs` (den riktiga webbsidan, samma klunga ur Unreals `unreal-result.json`, samma
klocka och väder, spelaren 0,45 m uppströms om musslan, `player.crouch` för dyket och webbens egna `Mussels.takeAimed`,
`strike` och `bedSpot`).

| Webb | Unreal | Vad bilden visar |
|---|---|---|
| ![](web-bed.png) | ![](unreal-bed.png) | Nere vid botten: en blåmussla i klungan framför dykaren. |
| ![](web-held-closed.png) | ![](unreal-held-closed.png) | E på musslan: stängd i handen, tipset "Slå musslan mot botten för att öppna den" en gång. |
| ![](web-held-cracked.png) | ![](unreal-held-cracked.png) | Tre slag mot botten: skalet öppet med köttet synligt, vänt mot ögat. |
| ![](web-cracked-on-bed.png) | ![](unreal-cracked-on-bed.png) | E mot botten: den knäckta musslan ligger på bottnen. |

## Kontrollerat i PIE (alla gröna)

- Kontraktets tal på flodfiskets station (`mussel-contract.json`: räckvidd 110 cm, tre slag, återväxt 45–120 s, 7 m, tre lösa).
- Bottnens 343 musslor hittas (habitatets foliage-instanser); simmar och dyker.
- E på en mussla: i handen, dess instans ritas som ingenting (skala 0,0001), storlek som platsens, tipset sagt, webbens grepp
  (37, 10, −11,5) cm i kamerans ram.
- Tre slag (`gap` isär): slag 1–3 räknas, det tredje knäcker skalet (öppna skalets mesh, ingen plats att gå tillbaka till), tre
  ljud vid slaget.
- E mot botten lägger ner den knäckta; E på den tar upp den igen; E mot botten lägger ner den igen.
- En andra mussla läggs tillbaka på sin egen plats: instansen ritas igen och platsen i förrådet blir ledig.
- Förrådet (`MUSSELS.loose` = 3): med alla ute skickas den som lagts ner längst tillbaka till ån och återanvänds.
- Återväxt (förkortad till 1–1,5 s i testet): nära dykaren förblir tagna platser tomma efter sin tid; 7 m bort växer de
  tillbaka, och en mussla i handen från en sådan plats kan inte längre läggas tillbaka.

Fullständiga värden: [unreal-result.json](unreal-result.json), [web-mussels.json](web-mussels.json).

## Skillnader som syns

- Undervattensvyn är brunare i Unreal än webbens gröna tvätt: dykvyn i HDR före tonmappningen (#2706, avsiktligt, #2952).
- Webbens ljusa bubblor och mörka slam under ytan (`RiverDriftUnder`) saknas i Unreal: nästa del av #2969.
- Redigerarens förhandsvisning visar sina egna rutor runt spelbilden och en varning om två riktade ljus (redigeraren, inte spelet).
- Unreal visar inventariet med 🦪 i handens plats; webbens HUD har ingen sådan rad i den här vyn.
