# Rita, tejpa upp, flytta och ta bort delade teckningar i Unreal (#2637)

Utgångspunkt `1e881068` (webb och Worker oförändrade), Unreal Engine 5.8.4 och .NET SDK 10 på Windows.
`BPC_LundenDrawings` byggdes om med `run-python.ps1 tools/unreal-engine/python/build_drawings.py`.

## Vad spelaren kan göra

- E (eller handkontrollens X) vid skrivbordet i Sovrum 3 med tom hand: arket kommer upp i synfältet och ett tomt ark
  ligger kvar. Ritläget vid skrivbordet är inte portat, så arket bär en syntetisk kritteckning (840 × 594 bildpunkter).
- E på en giltig vägg: teckningen sitter uppe direkt och launchern skickar webbens `PUT /drawings/<id>` med PNG.
- E på en uppsatt teckning: den tas ner med samma id. E på en annan vägg flyttar den (ny `PUT`, ingen ny bild).
- E vid skrivbordet med en nedtagen teckning: den kastas för alla (`DELETE /drawings/<id>`).

## Prov

`dotnet test unreal/Launcher.Tests/Lunden.Launcher.Tests.csproj --filter FullyQualifiedName~DrawingCloudTests` med
`LUNDEN_TEST_DRAWINGS_EDITOR` (stock `UnrealEditor-Cmd.exe`), `LUNDEN_TEST_DRAWINGS_WORKER_PORT` (en ny lokal
`cloudflare/dev.mjs` på loopback, aldrig produktionens Worker) och `LUNDEN_DRAWINGS_TEST_KEEP`: 2 av 2 godkända.
PIE-delen (`test_drawings`) använder den riktiga launcherbryggan och spelarens `TryUse()`:

- 29 av 72 siktriktningar runt Sovrum 3 gav en giltig plats. Övriga avvisades: dörr, fönster, kant eller utom räckhåll.
- Ny teckning: revision 1, PNG 840 × 594, 19 249 byte (webbens gräns är 300 KiB).
- Flytt: revision 2, platsen ändrades 1,11 m längs väggen och bilden var bytevis oförändrad.
- Borttagning: Worker svarar 404 på den andra teckningen efter `DELETE`.

Webbläsaren (`tools/drawingreadback2637browser.cjs` via `tools/browsertest.sh`, ny profil, alltså en omstartad andra
klient) läste den flyttade teckningen från samma lokala Worker med samma position (`samePlace: true`), revision 2
och 12 807 kritpunkter i bilden. [Maskinläsbart resultat](result.json)

![Unreal: arket tejpat på väggen ovanför tv:n](native-taped-drawing.png)

![Unreal: samma teckning flyttad med E till en annan del av väggen](native-moved-drawing.png)

![Webben: en ny webbläsare visar teckningen som Unreal satte upp, på samma plats](web-reads-native-drawing.png)

## Inte portat än

Ritläget med kritorna vid skrivbordet och det delade skrivbordsarket (`/paper`), webbens väggkonturprov
(`DRAWING.wallGap`, så en plan skåpsida räknas också), överslafens tak, kyl- och frysdörrar, gränsen på 30
teckningar, tejpremsorna och pappersramen i bilden, och omförsök när ett anrop misslyckas.
