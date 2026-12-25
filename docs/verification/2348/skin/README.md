# Hudens detaljer, smink och åldersrynkor i Unreal (#2348)

Windows, Unreal 5.8, dolt. Webbens bilder kommer från `avatar-looks.html?face=1` (`capture-avatar-looks.cjs CODE:face`),
Unreals från `tests/capture_avatar_looks.py` med raderna `CODE:face` i `Saved/avatar-looks-shots.txt` (`-WithRhi -FixedFps 20`).
Kameran står 0,55 m framför figuren och 1,6 m upp, 600 × 800. Bakgrund, ljus och huvudets hållning skiljer sig som i
[face/](../face/README.md): jämför i första hand varje Unreal-bild med Unreals egen grundbild.

| Kod | Vad | Webb | Unreal |
|---|---|---|---|
| `310231011177` | grund | `web-310231011177-face.png` | `unreal-310231011177-face.png` |
| `310231011177c568` | mycket fräknar, födelsemärken, placering 5 | `web-310231011177c568-face.png` | `unreal-310231011177c568-face.png` |
| `310231011177p550` | mascara och eyeliner, tydligt rouge | `web-310231011177p550-face.png` | `unreal-310231011177p550-face.png` |
| `012340100` | grund (man) | `web-012340100-face.png` | `unreal-012340100-face.png` |
| `012340100c336` | måttligt med fräknar, lätt ojämn hudton | `web-012340100c336-face.png` | `unreal-012340100c336-face.png` |
| `012340100q100` | ålder 10: rynkor, påsar, grått hår | `web-012340100q100-face.png` | `unreal-012340100q100-face.png` |
| `310231011177c192q80` | ålder 8 och lätt ojämn hudton | `web-310231011177c192q80-face.png` | `unreal-310231011177c192q80-face.png` |

Kontroller:

- `avatar-parts.mjs --check`: fläcktabellen stämmer med webbens egna uniforms för 1 120 utseenden (7 placeringar × 10
  hudtoner × alla val), eyelinerns vikt med webbens ögonlocksfärger för 1 164 hörn. `avatar-looks.mjs --check`:
  4 000 slumpade utseenden, 16 prov och 186 600 menyval (45 val) stämmer. `avatar-life.mjs --check` och
  `graph-literals.test.mjs` 2/2.
- Ett editorpass med `-WithRhi -FixedFps 20`: `test_avatar_looks` (16 koder, 16 figurer, 5 nya hudfall med webbens
  `SkinVar` / `SkinMake`, fläcktabellen i materialet, normal och AO kopplade), `test_avatar_choices` (45 val med
  menyns knapp), `test_self_hit` och bildtagningen gick igenom.

Avvikelser: webbens grundtoning av huden (varma kinder, näsa och öron, ögonhålor) har Unreal aldrig ritat, så rouget
ligger på en blekare hud. Rynkornas normal bär bara ålderns former, inte webbens övriga fina ansiktsformer. Pannans
rynkor syns svagare än på webben (håret och solljuset): en rad till #3097.
