# Elsparkcykel på Sankt Lars väg, webb (#3427)

Webbläsarprovet kördes i Chromium med den riktiga världen och en elsparkcykel från spelet.
I varje körning placerades den redan påstigna föraren på startpunkten med full fart.
Provet höll W nedtryckt i `Player.bikeStep` med 1/60 s per steg och mätte
förflyttning, lägsta hastighet och största luftgap. Bilderna visar platsen med
stillastående fordon [söderut](south.jpg), [norrut](north.jpg) och [mot butiken](store.jpg).
Inga spelarprofiler eller delade rum behövdes.

- Längs gatan kördes x = 24,6 och x = 26, båda från z = −16 till 0 och tillbaka.
  Det täcker den sluttande lagningen framför HepCat (24,6, −4) och den plana vid
  norra hörnet (26, −12). Minsta fart var 19,96 respektive 88,58 km/h för
  vanlig och trimmad elsparkcykel.
- Vid z = −4 kördes x = 19 till 26,5 och omvänt, över kantstenen vid L-huset.
  Minsta fart var 18,87 respektive 88,10 km/h och luftgapet vid hopp 0,26–1,09 m.
- Samtliga tolv körningar gav identiska mätvärden [före](before.json) (e0e6daa83)
  och [efter](result.json). Webben använder mark- och kantstenshöjder för hjulen.
  Den svävande lagningen stoppade inte fordonet här.

Höjdmätningen kastade lodräta strålar mot de ritade vägytorna i nio punkter per lagning.
Vid HepCat var avståndet till asfalten 227–281 mm, 254 mm i mitten.
Efter rättningen följer lagningen lutningen med 4 mm avstånd, samma som på övriga åtta.
Antalet trianglar är oförändrat. Varken körfysik eller kollisionsgränser ändrades.

Kör från projektroten med en lokal HTTP-server på port 8427, Playwright och
three 0.170.0 i node_modules eller THREE_DIR. För föreprovet används samma
provskript mot en server med källorna från e0e6daa83 och sista argumentet `before`.

```sh
node --test tools/{streetwear,scooter2229,bike1856final,bikemotion1856}test.mjs
tools/browsertest.sh node tools/scooter3427browser.cjs http://127.0.0.1:8427 /tmp/3427-web
```
