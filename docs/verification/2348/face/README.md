# Ansiktets och huvudets reglage i Unreal (#2348)

Windows, Unreal 5.8.4, dolt. Webbens bilder kommer från `avatar-looks.html?face=1` (`capture-avatar-looks.cjs CODE:face`),
Unreals från `tests/capture_avatar_looks.py` med raderna `CODE:face` i `Saved/avatar-looks-shots.txt`. Kameran står
0,55 m framför figuren och 1,6 m upp, 600 × 800. I Unreal tittar figuren mot kameran (`SetGazeOverride`). Bakgrund,
ljus och huvudets hållning skiljer sig: Unreals vilopose böjer och vrider huvudet lite, och solen ger hårda skuggor.
Jämför därför i första hand varje Unreal-bild med Unreals egen grundbild.

| Kod | Vad | Webb | Unreal |
|---|---|---|---|
| `012340100` | man, alla reglage i mitten (grund) | `web-012340100-face.png` | `unreal-012340100-face.png` |
| `012340100e8o0n8b8r0` | stora men smala ögon, stor och bred näsa, små öron | `web-…e8o0n8b8r0-face.png` | `unreal-…e8o0n8b8r0-face.png` |
| `310231011177` | kvinna, alla reglage i mitten (grund) | `web-310231011177-face.png` | `unreal-310231011177-face.png` |
| `310231011177e0o8w8l0j8` | små runda ögon, brett och kort huvud, kantig käke | `web-…e0o8w8l0j8-face.png` | `unreal-…e0o8w8l0j8-face.png` |
| `012341100177t8y0a8w0l8j0` | tjocka och låga ögonbryn, lång hals, smalt och långt huvud, spetsig käke | `web-…t8y0a8w0l8j0-face.png` | `unreal-…t8y0a8w0l8j0-face.png` |
| `410231011177n0b0r8t0y8a0e8o8` | liten smal näsa, stora öron, tunna höga ögonbryn, kort hals, stora runda ögon | `web-…n0b0r8t0y8a0e8o8-face.png` | `unreal-…n0b0r8t0y8a0e8o8-face.png` |

Kontroller (`c2dff204f` + ändringen):

- `avatar-parts.mjs --check`, `avatar-looks.mjs --check` (4 000 slumpade utseenden, 16 prov och 173 400 menyval stämmer
  med webben, 39 val) och `avatar-life.mjs --check`: stämmer. `graph-literals.test.mjs`: 2/2.
- `test_avatar_looks`: 16 koder åt båda hållen, 25 utseenden med webbens morfvikter (nu 11 nya för ansikte och huvud),
  ålder och `EyeScale`; bitarna bär de morfmål exporten skrev; spegel, meny och omstart i spel.
- `test_avatar_choices`: 39 val i spel med menyns egen knapp.
- `test_self_hit` 11/11 och `test_peer_sway` 6/6 (`-WithRhi -FixedFps 20`).

Avvikelser: morfmålen är exakta för ett reglage i taget. Med flera samtidigt lämnar summan ut produkten av två
reglageändringar (huvudets bredd gör också ett förstorat öga bredare), långt under en millimeter. Näsans form och
könets ansiktsform följer inte med ännu. Huvudets hållning i vila skiljer sig från webben, som förut.
