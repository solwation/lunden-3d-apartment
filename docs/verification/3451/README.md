# Svart loftsäng med skrivbord · #3451

Provet körs i den riktiga webbscenen med lokala filer, Three r170, Chromium och SwiftShader.
Det öppnar Möblera om i en tillfällig profil med lokal lagring och utan anslutning till molnet.
Ingen inredning i den delade lägenheten ändras.

```sh
bash tools/browsertest.sh node docs/verification/3451/verify.cjs /tmp/loft
bash tools/browsertest.sh node docs/verification/3451/verify.cjs /tmp/loft phone
node --test cloudflare/layout.test.mjs cloudflare/materialcatalog.test.mjs
node --test tools/{mugtest,xmastreetest,bottlegeometrytest}.mjs
for model in mug winter loft-bed; do bash "tools/build-$model.sh" --check; done
```

## Arbetsgång

- Båda ordinarie våningssängarna finns kvar vid start. Bäddningsexportens
  `bedCareRows` ger sex rader med trianglar för de obäddade täckena. Ett försök
  att byta modell på plats i vartdera rummet namnger byrån som står i vägen.
- I det första rummet flyttas byrån till x 0,7 och z 3,8. Ett nytt försök
  pekar nu ut vägglampan. Dess skärm gick in genom bordet i första bildprovet.
  Flytta även sängen till x 0,8 och z 2,2. Knappen i möbelmenyn
  byter till en loftsäng med en sovplats och tomt bord. Därefter väljs stationär
  dator, lampa, böcker och hörlurar i samma meny.
- Sikta med koppen över datorn och bortom skivans kanter. Dessa punkter ger
  ingen bordsyta. Bredvid datorn tar bordet emot en kopp på 73 cm höjd,
  men en till kopp får inte plats på samma punkt.
- Ligg ned, res dig och bädda. Vikten för täckets enda formändring går från
  1 via ett mellanläge till 0, basgeometrin och koppens position är oförändrade.
  Modellbyte nekas medan koppen står på skrivbordet.
- Vrid ett halvt varv och flytta sängen till x 1,8 och z 2,9. Koppens lokala
  läge bevaras. Lägg dig igen, lämna sidan och öppna på nytt. Kontrollera
  möbelval, matriser, obäddat täcke och kopp inom en millimeter. Sikta på
  koppen och plocka upp den. Prova bärbar dator och återställ våningssängen.
  Underslafen ska fortfarande vara obäddad och överslafen bäddad.

## Modell och begränsningar

Foundry v0.20.0 (`faa14ef28dd5228658428580ff09b4c1a2b2e5d4`) har synkats
med utgåvans `tools/sync.js`. De fem befintliga modellerna har oförändrade
källfiler. Verifiering mot låsfilen och tre modellprov i
`test/loft-bed.test.js` godkändes, inklusive alla 24 kombinationer av dator
och tillbehör. Layout och material gav 30 godkända prov och tidigare modeller
21. Textkontrollen `node tools/nocheathints.cjs` ger sex äldre anmärkningar
i ändringsloggen. Hela utskriften är identisk med basen `dfeb47227`.

Delad lagring har provats med layoutvaliderarens lokala tester. Ett driftsatt
system behöver den uppdaterade valideraren för att spara loftval.
Windows behöver en egen port av modellvalet, bäddningen och bordsytorna.
Här prövas bara exporten av grundscenens bäddningsdata.

## Ordning för publicering

Publicera valideraren före webbmenyn. `materialVersion` är fortsatt 1 eftersom
fält och lagringsformat är desamma. Vid kontrollen före ändringen gav
`GET /furniture` version 1. Koden i senaste serverbygget `4a6c98e95`
(körning 52746734716) nekade båda sängarna i en lokal kontroll av
`validMaterialChoice(id, 'variant', 'loft-desktop-7')`. Den nya valideraren
godtar båda. `node --test cloudflare/deploypaths.test.mjs` bekräftade
att publiceringsflödet bevakar möbelkatalogen. Inga ändringar skrevs till
den delade bostaden. Klienten inväntar godkänd sparning före modellbytet.

## Bildgranskning

Datorprovet i 1280 × 720 klarade 44 kontroller med en minnestopp på 2 350 MiB.
Jämförelsen visar våningssängen i grundläget innan några möbler flyttas.
`desktop-empty.png` visar den nya ramen med fri arbetsskiva.
`desktop-room.png` visar placeringen mellan byrån och fönstret.
I `desktop-desk.png` syns koppen till höger om musen. Den gamla läslampan
går nu fri från bordsskivan. Byråns och sängens lägen, spelarens hand efter
att koppen satts ned samt kameran som följer sängen är avsiktliga skillnader.

Pekprofilen i 844 × 390 med låg minnesbudget klarade samma 44 kontroller,
med en minnestopp på 1 810 MiB. `phone-room.png` och `phone-desk.png` visar
samma placering och utrustning med enklare geometri. Muggens dekor kan
variera mellan profilerna. Provet styr menyn och spelets handlingar via
skript i Chromium. Ingen fysisk telefon användes.
