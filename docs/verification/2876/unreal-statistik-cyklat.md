# Cyklad sträcka i Unreal

Samma händelse ger cykelmeter i båda versionerna. Webbens `Player.bikeStep` summerar
accepterad horisontell förflyttning innan eventuell räddning och skickar den vanliga cykelns
summa till `recordMovement`. Unreal mäter skillnaden före och efter varje godkänt
`TryRideStep` i den vanliga cykelns `RideFrame`. Det följer den körda vägen även över
flera delsteg under samma bildruta. Båda begränsar summan till 11 m/s gånger det
tidssteg cykeln använde. Raden **Cyklat** avrundar till närmaste hela meter.

På- och avstigning, gång, stillastående, sväng på stället och den del
av ett steg som blockeras av ett hinder ger ingen sträcka. Elsparken och andra
spelares cyklar rapporterar sin rörelse via egna vägar. Statistikkomponenten samlar
bråkdelar i minnet och sparar dem varannan sekund och vid avslut. Äldre statistikfiler
utan fältet läses med noll bråkdel. Cyklistmedaljen och topplistan får hela meter
enligt den befintliga katalogen.

Det renderade Windows-provet använder `test_yard_bicycle` på den ordinarie kartan.
Det tar cykeln vid Hus L med E, kör med W, prövar cykelstället som hinder och svänger
med D. Provet jämför räknaren med den uppmätta horisontella färdvägen, låter det
ordinarie sparintervallet löpa och läser **Cyklat** i statistikmenyn efter omstart.
Det valfria provet med en äldre sparfil använder en isolerad fil från ritprovet i
`fe6ee16c4` och kontrollerar att de fyra ritade teckningarna finns kvar.

Spelprovet mätte 8,371464865 meter och läste tillbaka samma värde efter omstart.
Lagringen innehöll 8 hela meter och bråkdelen 0,371464865 meter. Statistikmenyn
visade **Cyklat 8 m**. Alla tio statistikmätningar passerade.

- [Statistikmenyn efter omstart](unreal-statistik-cyklat.png)
- [Spelprovets mätvärden](unreal-result-cyklat.json)
