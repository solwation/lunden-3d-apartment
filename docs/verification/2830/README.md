# #2830 · Prassel när man sätter sig, lägger sig och reser sig (Unreal)

Webbens `sfx.rustle` (bandpassat brus 900 Hz, Q 0,7, 0,4 s, och en triangelton 140 → 95 Hz från 0,15 s, `out(pos, 0.8)`) är
bakad till `Audio/Rest/SW_LundenRestRustle` av `rest_rustle.py`, med en SHA-256-vakt mot funktionens text i `src/audio.js`.
`BPC_LundenRest` spelar den vid platsens ögonpunkt när `BeginRest` tar en plats (webbens `spot.pos`) och vid de stående
ögonen när `StandUp` är klar (webbens `camera.position`), genom `BFL_LundenAudio.PlayRoomSound` (#2839).

## Jämförelse med webbens offlinerendering

`tests/rustle-audio-browser.cjs` renderar webbens egen `sfx.rustle(null)` i Chromium (torrt, utan mastervolym) och
`tests/rustle-audio-compare.py` jämför med den bakade vågen: [mätvärden](rustle-audio.json).

| Nivå (RMS) | Topp | Hölje r | Största höljesavvikelse | Hörbart slut | Spektral tyngdpunkt webb / bakad |
| --- | --- | --- | --- | --- | --- |
| −0,13 dB | −0,44 dB | 0,971 | 4,1 dB | 0,30 s | 1 480 / 1 493 Hz |

Gränser: nivå ±1,5 dB, hölje r ≥ 0,9, tyngdpunkt ±15 %. Webben drar nytt brus varje gång; den bakade vågen är en fast dragning.

## PIE i Unreal 5.8.4, 28 december 2026

`test_rest_rustle` (`-WithSound -WithRhi`, tyst levande mixer, `au.LinearGainScalarForFinalOutut=0`) på `L_Lunden`: sätta sig
i fåtöljen och lägga sig på dagbädden från webbens ingångar (#2363), resa sig med `Use()`. [Resultat](unreal-result.json).

| Handling | Prassel räknade | Plats | Mixerns starkaste 50 ms i 500–1500 Hz (tyst före / under) |
| --- | --- | --- | --- |
| sätta sig i fåtöljen | 1 | platsens ögonpunkt | −62,1 / −49,4 dB |
| resa sig | 1 | stående ögon | −65,6 / −44,7 dB |
| lägga sig på dagbädden | 1 | platsens ögonpunkt | −65,2 / −40,5 dB |
| resa sig | 1 | stående ögon | −65,8 / −44,6 dB |

Samma våg spelad 2D gav −38,6 dB i samma band.

## Kända avvikelser

- En positionerad källa exakt på lyssnaren blir tyst i Unreal; webbens panorering lämnar den centrerad. `ATT_LundenRest`
  gör därför ljudet gradvis icke-rumsligt inom 40 → 15 cm. Prasslet när man reser sig ligger då ungefär 6 dB under samma
  våg spelad 2D (webben: −3 dB per kanal i mitten).
- Med `-nullrhi` följer lyssnaren inte kameran i PIE, så provet kräver `-WithRhi`.
- Utegymmet sätter spelaren med sin egen `Begin` (inte `BeginRest`) och prasslar inte ännu.
