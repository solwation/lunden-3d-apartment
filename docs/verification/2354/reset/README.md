# #2354: Återställ hemmet släpper ljusläget i Unreal

Unreal 5.8.4, Windows, D3D12 utanför skärmen, fixerade 20 bilder/s, PIE på `L_Lunden`.

Webben släpper ljusläget när sidan laddas om efter Återställ hemmet (`src/main.js` resetHome). I Unreal startar
`WBP_LundenReset` om kartan på samma sätt, så läget och de hållna lamporna följer med bort utan någon ny kod. Webbens F
(dölj möblerna) finns inte i Unreal.

`tests/test_nest_modes.py` del 5 visar det (`LUNDEN_NEST_MODES_TEST_OK`, [result.json](result.json) `afterReset`),
och `test_nest.py` gick grönt i samma körning (2 av 2):

- klockan 22 håller "bara fönsterlampor" de skymningsstyrda småljusen släckta och inget av dem följer skymningen;
- pausmenyns Återställ hemmet och sedan Återställ startar om kartan;
- efter omstarten finns inget läge (`Active` -1), varje småljus har samma `Auto` som före lägena (19 av 21) och
  skymningen klockan 22 tänder de lampor som läget höll släckta.

Ingen bild: ändringen syns inte, den bekräftar ett beteende som redan fanns.
