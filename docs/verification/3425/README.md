# Avatareditorn i Windows · #3425

Webbens [referensprov](https://github.com/solwation/lunden-3d-apartment/blob/b29e0cc35d15a8b3085d4a0730dc6a0a4bcc1e5c/tools/avatareditor3424browser.cjs) använder en vuxen figur med utseendekoden `045361100175`. Windowsprovet öppnar samma figur via spelets meny. De fem jämförelsevyerna följer samma ordning på båda plattformarna.

| Vy | Webb i 1280 × 800 | Windows |
| --- | --- | --- |
| Kropp | [Webb](https://github.com/solwation/lunden-3d-apartment/blob/b29e0cc35d15a8b3085d4a0730dc6a0a4bcc1e5c/docs/verification/3424/web/desktop-body.jpg) | [Windows](body.png) |
| Ansikte | [Webb](https://github.com/solwation/lunden-3d-apartment/blob/b29e0cc35d15a8b3085d4a0730dc6a0a4bcc1e5c/docs/verification/3424/web/desktop-face.jpg) | [Windows](face.png) |
| Hår | [Webb](https://github.com/solwation/lunden-3d-apartment/blob/b29e0cc35d15a8b3085d4a0730dc6a0a4bcc1e5c/docs/verification/3424/web/desktop-hair-side.jpg) | [Windows](hair-side.png) |
| Tillbehör | [Webb](https://github.com/solwation/lunden-3d-apartment/blob/b29e0cc35d15a8b3085d4a0730dc6a0a4bcc1e5c/docs/verification/3424/web/desktop-accessories.jpg) | [Windows](accessories.png) |
| Kläder | [Webb](https://github.com/solwation/lunden-3d-apartment/blob/b29e0cc35d15a8b3085d4a0730dc6a0a4bcc1e5c/docs/verification/3424/web/desktop-clothes.jpg) | [Windows](clothes.png) |

## Körning

Kontrollera först exporten mot de kontroller som webbens egen kod skapar.

```sh
tools/browsertest.sh node tools/unreal-engine/tests/avatar-editor.cjs
```

I en Windowsbyggkopia med importerad scen och komponerad L_Lunden, kopiera
`tools/unreal-engine/tests/test_avatar_editor.py` till `unreal/Lunden/Content/Python/` för provet.
Kör sedan från projektroten och ta bort testkopian efteråt.

```powershell
tools/unreal-engine/run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_avatar_editor
```

Bilder och kontrollprotokoll hamnar i `unreal/Lunden/Saved/AvatarEditor3425/`.
Provet isolerar sparfilerna. Tangentbord och handkontroll provas med en
virtuell Slate-användare. Knappar och reglage får sina händelser genom UMG.

## Resultat den 30 december

Unreal Editor 5.8.4 i 1280 × 720 gav [37 godkända kontroller](checks.json), inklusive namn och äldre kod för Liv. [Klockan](watch.png) och [skorna](feet.png) visar hur kameran följer valet. Dessutom klarade utseendemenyn 51 val och 130 kontroller av start och sparning. Tangenter och handkontrollknappar simulerades med Slate. Dragets koordinater och spakens värde skickades till redigerarens funktioner utan fysisk kontroll.

Vid äldre koder utan kroppsval följer förhandsbilden webbens namnregel. Den befintliga världsfiguren använder Medel i det fallet. På Smal syns byxorna genom tröjan vid ena höften och några hårstrån sticker ut. Windows har en annan grundställning och mörkare hår. Menyprovet för Utseende klarade fokus och återgång. Även fokus och återgång i Spelare godkändes efter #3426.

Vid kallstart kunde de första bildrutorna visa den grå reservytan. Förhandsvisningen uppdateras nu några extra gånger med ökande mellanrum upp till 6,4 sekunder när figuren kläs. Provet öppnar Liv i pausat spel och låter vyn stå orörd. Det läser av att tröjan blivit lila i färgbufferten och att omritningen har stannat.
