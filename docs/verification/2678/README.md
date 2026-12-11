# #2678 Unreal: the BIO's shared film, control and late join

Unreal: PIE `Editor.Python.Lunden.test_cinema_shared` with `-WithRhi` (UE 5.8.4, L_Lunden), Windows clone on
origin/main fc07350d plus the #2678 patches; the film bridge from `ServesAPieRun`. The test writes the launcher's
`peers.csv` rows from `tools/unreal-engine/wire/cinema-shared.json` (the real `RoomCinema` on a fixed clock) and reads
the game's `shared ci` packets back. All nine steps passed ([result.json](result.json)): entering, peer_chose,
peer_paused, controlled (claim 4, play 5, pause 6, release 7), peer_unavailable, poster_while_owned (no select, the
screen keeps the room's film), room_refused, reconnected (same state at q 10), way_out.

Web: two Windows Chrome players (Klara, Webb) on a local `cloudflare/dev.mjs` room, [web-capture.cjs](web-capture.cjs).
YouTube's player and the Worker's search are not reachable from that local headless run, so the web screen shows its
own loading/YouTube error rather than the film.

| Web | Unreal | What it shows |
|---|---|---|
| ![](web-shared-peer-paused.png) | ![](unreal-shared-peer-paused.png) | Another player's film on the screen. Unreal: picture, title, "Pausad 0:42 · Webb styr". |
| ![](web-shared-dialog-control.png) | ![](unreal-shared-dialog-control.png) | The dialog in control: Spela, Pausa, 10 s back/forward, Stäng av. |
| | ![](unreal-shared-peer-playing.png) | The peer's film playing ("Spelar 0:00 · Webb styr"). |
| | ![](unreal-shared-unavailable.png) | The room's film is unavailable: the web's "Filmen saknas eller är privat. Välj en annan film." |

Launcher: `dotnet test unreal/Launcher.Tests --filter Cinema` 17/17, including the live room test (the web's own
CinemaPlayer and the game: choose, claim, pause, control handover, refusal, late join, reconnect, no repeated revisions).

Known differences: the Unreal screen shows the film's picture and state, not the moving film (no web view in the stock
runtime); the Unreal dialog's status line keeps "Välj vad alla ska se på bioduken." after the suggestions arrive, where
the web's says who controls.
