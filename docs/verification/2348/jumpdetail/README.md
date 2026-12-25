# Hoppdetaljerna: hopsjunk före avstamp, jetpack och armgester (#2348)

Windows, Unreal 5.8.4, dolt och utan ljud. Webbsidan: `avatar-held.html?key=jump-crouch` och `key=jet-fly`.

- `test_peer_jump.py`: alla 13 steg godkända. Figuren sjunker 5 cm och för huvudet 3 cm framåt innan fötterna lämnar
  marken, jetpack-bäraren får luftposen utan hopppose och står igen, och en armgest tonas ur under ett hopp på stället.
- `test_peer_turn.py` och `test_avatar_rig.py`: godkända.
- Webben lutar bakåt i hopsjunket (se bilden), mot vad `config.js` säger. Unreal lutar framåt.

Importsynken stannade på full disk efter `build_patio_glass`; köksbanorna byggdes därefter en i taget, och proven loggar
inga körfel från `BP_LundenOven`.
