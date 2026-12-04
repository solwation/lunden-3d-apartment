# Lokalt fotbollsspel på campus #2351

På den befintliga campusplanen kan spelaren sikta på bollen och ta den med E. När bollen är vid fötterna går det att dribbla, släppa med E, skjuta med vänsterklick och passa med högerklick. Den lokala tavlan räknar mål när hela bollen har passerat linjen inom öppningen. Efter mål eller spel utanför området läggs bollen tillbaka på startpunkten. Ordinarie interaktion, upptagen hand, mätläge och menyer begränsar när bollstyrningen tar emot inmatning.

## Verifiering

- Ordinarie `L_Lunden` i dold och tyst D3D12 Play in Editor på Unreal 5.8.4 passerade `test_football` 1/1 med en ny syntetisk profil. Samma E tog först en vanlig frukt i lägenheten. Bollen kunde sedan tas först när handen var fri, mätläget var avstängt och siktlinjen var fri. Bollen dribblades 33,07 cm med W. Skottet avancerade 102,60 cm under de första uppmätta stegen och gick totalt 12,70 m. Tavlan visade 0–1 efter en giltig passage. Bollen stannade 12,585 m längs planen och 1,27 cm från målets mitt. Högerpassningen mättes till 684 cm/s efter de första rullstegen och återställdes efter spel utanför området utan fler poäng. Den ordinarie spelmenyn pausade världen.
- Stockimporten valde den upplysta vertexfärgen för den nya bollen. En separat kall kontroll bekräftade importstämpeln `92c4c86c92c0d392` och exakt fyra genererade paket. Den avgränsade Chromium-exporten använde källhash `0eb83a0cce116419d`, med campusgeometrin byteidentisk mot den tidigare officiella exporten (`7ca8fb39bc36bff7`) och separat boll-GLB `72b03b1b12effd34`. Webbens och det nya exportkontraktets testsviter passerade 13/13.
- En ny varm Football Bake och separat Football Check passerade med `7049b8c49750501b`. Den ordinarie Player Bake/Check passerade med samma tre Player-paket. Av 291 befintliga handredigerade LFS-paket förblev 288 byteidentiska. Tre nya fotbollspaket tillkom. [Pakethashar](package-check.json)

Provet täcker en lokal boll på marken och lokal poängräkning. Bollkontakter, luftskott och nickar, delade rum med spelare och åskådare, basket, gym och installerade spelprover återstår. Originalbilderna från `shot showui` innehåller editorns ram för att visa den verkliga HUD:en. Windowsprocessen kördes dold.

[Spelprovets mätvärden](result.json) · [SHA-256 för originalbilder och mätvärden](sha256.txt)

![Svartvit boll och lokal 0–0-tavla på den ordinarie campusplanen](campus-ball.png)

![Det ordinarie campusmålet efter skottet och den lokala tavlan på 0–1](campus-goal.png)
