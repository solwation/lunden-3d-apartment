# #2598 · Hissljud i Unreal

Hissarna i Hus L, A, B och C spelar nu webbens ljud: klick vid knapptryck, dörrarnas glidljud, motorbrum och vajersus
medan korgen kör, ett tyst pling för varje passerad våning och tvåtonsplinget vid ankomst. Allt kontrollerades tyst:
Unreals slutliga utgång stod på noll (`au.LinearGainScalarForFinalOutut=0`), och ljudet spelades in från mixern före
enhetsutgången.

## PIE i Unreal 5.8.4, 6 december 2026

`test_lift_audio` (hidden `-RenderOffScreen`, levande men tyst mixer) på `L_Lunden` efter `build_interaction.py`.
Spelaren står i korgen på nedersta stoppet och trycker på översta stoppets korgknapp. Resultat: `LUNDEN_LIFT_AUDIO_OK 2 lifts`,
editorn avslutades med kod 0. [Tillstånd och ljudlogg](unreal-result.json).

| Hus | Upp | Ned | Strömavbrott halvvägs |
| --- | --- | --- | --- |
| L (4 stopp) | klick vid knappen, 2 tick, pling upp, dörr | dörr stänger; klick, 2 tick, pling ned, dörr | inget brum, inget pling, dörr när korgen stannat vid stopp 1 |
| A (5 stopp) | klick vid knappen, 3 tick, pling upp, dörr | dörr stänger; klick, 3 tick, pling ned, dörr | inget brum, inget pling, dörr vid stopp 1 |

- Klicket hördes vid den tryckta knappen (inom 1 cm, korgknappen där korgen är nu).
- Tick och pling hördes mitt i dörröppningen 1,1 m över korgens golv; ticket när närmaste stopp byts, halvvägs mellan två
  stopp (inom 30 cm), aldrig för målet. Pling och dörr vid översta stoppets dörröppning.
- Brummet fanns i varje bildruta medan korgen körde och var borta efter ankomsten och 0,2 s efter strömavbrottet.
  `HumHz` gick 54,9–78,0 Hz, `WhirrGain` upp till 0,020, som webbens `move()` vid 1 m/s.

Alla fyra hissar använder samma `BP_LundenLift`; B och C kördes inte separat.

## Tyst jämförelse med webbsyntesen

Webbens egna funktioner (`sfx.click`, `slide`, `liftChime`, `liftHum`) renderades i Chromium med `OfflineAudioContext`,
torrt och utan mastervolym (`tests/lift-audio-browser.cjs`). Brummet följde Hus A:s inspelade fart bildruta för
bildruta. `tests/lift-audio-compare.py` jämför: [mätvärden](lift-audio.json), [kurvblad](lift-audio.png).

| Ljud | Nivå webb / bakad (dBFS) | Längd till −40 dB | Spektral tyngdpunkt webb / bakad | Hölje r | Mixern: vågform / topp |
| --- | --- | --- | --- | --- | --- |
| klick | −28,86 / −28,88 | 0,015 / 0,015 s | 11 798 / 11 845 Hz | 0,999 | 0,78 / −0,6 dB |
| dörr (1,4 s) | −35,57 / −35,72 | 1,420 / 1,420 s | 2 100 / 2 080 Hz | 0,983 | 0,99 / −3,6 dB |
| pling upp | −34,36 / −34,36 | 0,690 / 0,690 s | 1 163 / 1 173 Hz | 1,000 | 0,98 / +0,7 dB |
| pling ned | −34,36 / −34,36 | 0,690 / 0,690 s | 875 / 881 Hz | 1,000 | 0,98 / +2,5 dB |
| tick upp | −53,16 / −53,16 | 0,365 / 0,365 s | 880 / 880 Hz | 1,000 | 0,98 / +0,1 dB |
| tick ned | −53,16 / −53,16 | 0,365 / 0,365 s | 1 175 / 1 175 Hz | 1,000 | 0,98 / +0,3 dB |

Gränser: nivå ±1,5 dB, längd ±10 %, tyngdpunkt ±10 %, hölje r ≥ 0,95; mixertagningen (2D-uppspelning i PIE) måste börja
med de bakade samplen (normaliserad korskorrelation över 50 ms ≥ 0,75) och toppen ligga inom ±4 dB. Mixern lägger till
projektets rumsklang (0,03–0,23 s längre svans), som den torra webbrenderingen saknar med flit.

Brummet: modellen av det Unreal spelar (loopar omsamplade till `HumHz`/78, suset med `WhirrGain`/0,02, tonade 0,6 s in
och 0,5 s ut) mot webben: grundton högst 0,49 Hz ifrån var 0,25 s under färden, nivå −32,45 / −32,47 dBFS, hölje r 0,996.
Mixerns inspelning av färden i Hus A: grundton högst 1,39 Hz ifrån efter 0,32 s förskjutning (inspelningsstart plus
mixerns fördröjning, inte åtskilda), brumbandets effekt i båda kanalerna +0,9 dB mot webbens mono-röst (källan rakt under
örat panoreras åt höger). [Färden från mixern](unreal-ride-up-hus-a.wav), 48 kHz stereo med ursprunglig nivå.

## Kända avvikelser

- Brummets lågpass följer tonhöjden i Unreal: exakt vid 78 Hz (full fart), vid 55 Hz (start och inbromsning) inom 0,7 dB
  på de tre första övertonerna, −3 dB på den fjärde och −6 dB på den femte.
- Klicket hörs vid den tryckta knappen; webben placerar det vid våningens hisspanel 1,1 m upp (även för korgknappar).
- Webbens brus dras på nytt varje gång; de bakade vågorna är en fast dragning (samma statistik, se tabellen).
