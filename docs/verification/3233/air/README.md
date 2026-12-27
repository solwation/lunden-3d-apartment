# #3233: andra spelares luftposer, näsan under masken och nätet som vapen

- `unreal-air-poses.jpg`: tre andra spelare med `am` i Unreal (PIE): till vänster klättrar (3, stiger 1 m/s), i mitten svingar
  (2), till höger flyger (1). Klättraren har ena foten lyft på klättringens fas.
- `web-air1.jpg`, `web-air2.jpg`, `web-air3.jpg`: webbens figur flygande, svingande och klättrande
  (`capture-avatar-looks.cjs … CODE:air1|air2|air3`), annan kamera och annat ljus.
- `unreal-suit-face.jpg`: en medspelare i dräkten nära, näsan platt under masken (morfen `suit_nose`).
- `web-suitface.jpg`: webbens maskerade huvud nära (`CODE:suitface`).
- `unreal-web-streak.jpg`: en annan spelares nätskott som vit stråle från handen (`test_weapons_shared` steg 6).

Kontroller: `test_spider_peers` (PIE, `-WithRhi -FixedFps 20`) med luftposerna, näsan och vår egen rad 22;
`test_weapons_shared` steg 6; `PlayerBridgeTests` och `WeaponsSharedTests` (Linux dotnet, lokal Worker).

Medvetna skillnader: klättrarens knän pekar inte utåt som på webben (knäpolen), och flygarens ben vinklas inte åt sidan.
Figuren med nätet håller armen framåt, inte webbens enhandssikte.

Resultat och bilder: [slutkommentaren i #3233](https://github.com/solwation/lunden-3d-apartment/issues/3233#issuecomment-8120014151).
