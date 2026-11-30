Root återupptar ett konkret, avgränsat steg i #2473 under `olw-win10-codex-20261130`. Implementering, granskning och publicering: Root. `linux_release` arbetar separat med #2478 och har inget aktivt #2473-anspråk.

Nästa naturligt nödvändiga #2491-prov är nu godkänt efter egen plan-/käll-/filgranskning; det startar ingen editor för #2473. Jag återanvänder den oförändrade, granskade 175-raders instansobservatören SHA `e564fea969af597c9b39e5e2b793360b522f3c8069dbf291180cd093e27c1a53`, högst600s yttre/500s observation. Innan någon aktivering binds den faktiskt existerande egna wrapperns exakta PID/startTicks/exe/argv till en ny unik tracefs-instans. Endast den wrappern och vår nya root-observer får vara signalmottagare i filtren. Ingen ptrace, editor-/shaderinsamling, global traceändring, ny native eller syntetisk signal ingår.

Den tidigare 6,8-sekundersbufferten saknade positiv sample. En längre del av ett redan behövligt förlopp kan ge verkliga normala signalhändelser och/eller den spontana avvikelsen; inget sådant utfall antas. Scope är två egna huvudtrådar, inte hela verktygsinfrastrukturen. Ingen orsak eller fix är ännu bevisad. Separat finalizer, egna tidsgränser och oförändrad native-deadline gäller. Äldre råbevis lämnas orörda, ingen retry planeras.

[Samordning](https://github.com/solwation/lunden-3d-apartment/issues/420#issuecomment-7279302187).
