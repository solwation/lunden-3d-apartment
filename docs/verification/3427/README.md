# Väglagningen vid HepCat (#3427)

Vid x = 24,6 och z = −4 låg asfaltslagningen vågrätt 227–281 mm över den sluttande vägen.
Nu följer alla nio lagningarna samma höjdunderlag som brunnslocken. Avståndet till asfalten
är 4 mm. Inga ändringar av elsparkcykelns rörelse eller förmåga att klättra över hinder.

## Windows

Kör Editor.Python.Lunden.test_scooter_motion med -WithRhi och miljövariabeln
LUNDEN_SCOOTER_ROAD=1 i Windows. Provet använder E för att kliva på i L_Lunden.
Det anropar sedan TryRideStep med steg om 5 cm och tidssteg för 20 respektive
90 km/h från båda håll. Sträckan är 4,5 m längs vägen, med start 2,25 m från mitten.
Det här testar spelets kollision direkt. Bilderna tas med stillastående fordon.

I UE 5.8.4 före ändringen stannade båda hastigheterna efter 19 steg åt ena hållet
och 17 åt andra hållet. Se [mätvärden före](before/result.json).
Efter ny export, import av omgivning och ombyggnad av SiteWorld klarade båda hastigheterna
90 av 90 steg i båda riktningarna. Se [mätvärden efter](windows/result.json),
[startbild](windows/approach.png) och [slutbild](windows/end.png).

## Webb

[Webbprovet](web/README.md) täcker även vägen tvärs över gatan. Tolv av tolv körningar
passerade både före och efter ändringen. Webben använder markhöjd för hjulen medan
Windows även har kollision med själva lagningen.
