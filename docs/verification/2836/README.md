# #2836: spelarnas porträtt i topplistorna (Unreal)

- `web-portraits.png`: webbens `drawPortraitThumb` för de två syntetiska profilerna (Åva `120310101175u1`, Bosse utan kod),
  stora och i 22 px som i topplistan (`tools/unreal-engine/tests/capture-board-portraits-web.cjs`).
- `unreal-portrait-ava.png`: Åvas porträtt ur `BP_LundenPortraits` (128 px renderingsmål, 3×), läst i PIE.
- `unreal-topplistor.png`: Topplistor i pausat L_Lunden PIE med porträtt och siluett per rad.
- `pair.png`: webb och Unreal sida vid sida. `board-portraits.json`: testets värden.

Körning: `build_board_portraits.py --fresh`, `build_board_portraits.py`, `build_menu_views.py --force Boards`,
`build_board_portraits.py --check`, sedan `test_board_portraits.py` med
`run-tests.ps1 -WithRhi -FixedFps 20 -ExtraArgs "-LundenBoardsBridge=<tom katalog> -ResX=1280 -ResY=720 -ForceRes"`
(UE 5.8.4, Windows, efter full synk från CI-exporten).

Avsiktlig skillnad: webben visar utseenderedigerarens 2D-teckning, Unreal sin egen 3D-figur för samma kod (obelyst
grundfärg), alltså samma figur som spelarna ser i spelet.
