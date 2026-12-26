# Hudens grundtoning och ansiktets fina former i Unreal (#2348)

Windows, Unreal 5.8, dolt (`run-tests.ps1 -WithRhi -FixedFps 20`). Webbens bilder kommer från `avatar-looks.html`
(`capture-avatar-looks.cjs`), Unreals från `tests/capture_avatar_looks.py`. `unreal-before-*` är samma bild med materialet
från `2176d8ea6`, `unreal-*` efter. Huvudets vridning skiljer sig mellan körningarna (vilorörelsen), så paren jämförs
med ögat, inte pixel för pixel. Bakgrund, ljus och kamera skiljer sig som i [face/](../face/README.md).

| Kod | Vad |
|---|---|
| `012340100` | varm hudton, man, framifrån och i profil |
| `112340100u33` | olivton |
| `412340100u81` | djup ton (starkare rodnad) |
| `310231011177` | kvinna |
| `012340100q80` | ålder 8: åldersvecken tillsammans med de nya fina formerna |

Kontroller:

- `avatar-parts.mjs --check`: 103 bitar; `skin.shading` (kinder, nästipp, läppkant, öron i undertonens färg per hudton,
  ögonhålor, skuggan under käken, händer och armar/ben, näsborrarna) och `shape.ageLook.sculpt` (kindbensformerna,
  nasolabialvecket, filtrum, mungiporna, läppkantens rundning och läppkantens färgövergång). `graph-literals.test.mjs` 2/2.
- `test_avatar_looks` och `test_avatar_choices` gick igenom i samma körning, med RHI, så materialets shader kompilerades och
  figurerna ritades.
