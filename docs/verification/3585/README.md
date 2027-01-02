# Träden från Foundry (#3585)

Lönn, lind, ek, björk, körsbär och ung lönn växer nu i Realism Foundry 3D. Platser, antal och storlekar är desamma som förut.

| Bild | Visar |
| --- | --- |
| [juli.jpg](juli.jpg) | Gården, gångstråket och ån i juli, före (överst) och efter |
| [januari.jpg](januari.jpg) | Samma vyer i januari: kala träd med kvistar |
| [oktober.jpg](oktober.jpg) | Samma vyer i oktober: varje trädslag har sin egen höstfärg |
| [april.jpg](april.jpg) | April: körsbären blommar och de andra slår ut |
| [telefon.jpg](telefon.jpg) | Telefonprofilen (390 × 844) i juli |

De stora bladen närmast till höger vid ån är en äldre buske med lövklot. Den hör till #3586.

## Kontroller

- `tools/treeformtest.mjs` och `tools/squirrelclimbtest.mjs`: trädslag, storlekar, nivåer, månader och att ekorrarnas grenar följer den ritade veden.
- Spelet startat i dator- och telefonprofil med byte mellan juli, oktober, januari och april: inga fel, inga kvarglömda geometrier.
- Hela Unreal-exporten i webbläsare: 574 träd, samma som förut. `vegetation-look.test.mjs` och `vegetation_material_test.py` går igenom.
- Prestanda: tabellen i [performance.md](../../development/performance.md#the-sites-grown-trees-3585).

Inte provat: en riktig telefon, och Unreal i editorn. Unreal byggs och provas enligt #3466.
