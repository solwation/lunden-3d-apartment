# Lunden 0.2.13 för Windows

## Nytt

- Delade vägg- och takteckningar visas i Windows-spelet när du spelar online.
- I L1007 kan du brygga kaffe och servera en kopp. Bryggningen sparas med spelarprofilen.
- Öppna **Topplistor** i spelmenyn för att se webbens listor över klara vardagsuppdrag och utmärkelser. Menyn visar en status när topplistorna är otillgängliga.

Den här uppdateringen innehåller Windows-startapp 0.2.1. Linuxkanalerna behåller sin befintliga version.

## Kända begränsningar

- Du kan se delade vägg- och takteckningar i Windows. Du ritar och redigerar dem på webben.
- Topplistorna kräver en anslutning och visas när startappen har nätfunktionerna aktiverade.

## Installera

1. Ladda ned [Kv-Lunden-Unreal-L1007-Setup-0.2.1-win-x64.exe](https://github.com/solwation/lunden-3d-apartment/releases/download/app-v0.2.13/Kv-Lunden-Unreal-L1007-Setup-0.2.1-win-x64.exe) (64-bitars Windows).
2. Kör filen. Den installerar Lunden för din egen Windowsanvändare, utan administratörsbehörighet, och lägger en genväg i
   Startmenyn. Startprogrammet hämtar spelets innehåll och uppdaterar det före varje spelstart.
3. Avinstallera under **Inställningar → Appar → Installerade appar**. Dina sparade spel ligger kvar.

## Kontrollera filen

- Utgivare: **Svep Design Center AB** (Microsoft Artifact Signing, tidsstämplad signatur).
- SHA-256 för `Kv-Lunden-Unreal-L1007-Setup-0.2.1-win-x64.exe`: `a8565405a78b33151c5f1046908d46cf2e029365609b9c5b7dd0801df8756f74`
- Startprogrammet byggdes från commit `b81083ad04a50e92041e63017bd2c47b2a721fec` och kontrollerar själv varje nedladdad fil mot det signerade
  uppdateringsmanifestet (stabil kanal).

## Om Windows visar en SmartScreen-varning

En ny signerad fil kan vara ovanlig för Windows. Stäng varningen och högerklicka på den nedladdade filen i Utforskaren.
Öppna **Egenskaper → Digitala signaturer**, välj **Svep Design Center AB** och öppna **Information**. Windows ska ange att den
digitala signaturen är giltig. Avbryt installationen om signaturen saknas, utgivaren skiljer sig eller Windows fortsätter
att blockera filen. [Microsofts beskrivning av SmartScreen](https://learn.microsoft.com/windows/apps/package-and-deploy/smartscreen-reputation)

Webbversionen spelas som vanligt på https://solwation.github.io/lunden-3d-apartment/.
