# Deployment, startup and updates

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans and module maps are relative to the repository root.

Related: [storage](storage.md), [verification](verification.md).
## Module and test map

```text
src/viewport.js        renderer/camera sizing is attached before scene loading, including rotations during awaits (#567)
src/warmup.js          phone shader/geometry warm-up runs in slices before the first complete scene (#697);
                       main.js keeps the loading/resume cover until that scene has rendered
index.html            dependency-free inline recovery guard before bootstrap, including failed static dependencies (#864)
index.html #splash    splash before loading: Unreal download or play online, graphics level (#2802; tools/splashtest.cjs)
src/startuprecovery.js bounded startup JSON requests with one transient retry; covered recovery and retained startup cause (#864, #1065)
src/loadingstep.js     loadingStep(name, fraction): names the current startup step on the loading card; awaiting it
                       paints once (rAF, at most STARTUP.stepYield ms) before a long synchronous block (#1130)
                       loadingYield(fraction): progress inside a step + one paint, between build parts (#1133)
src/longtasks.js       startup long tasks (PerformanceObserver 'longtask', buffered) with their loading step, until the
                       card is done: __lundenLoading.long = {top: [[ms, step]…], n, sum}; crashlog.js beats it as `long` (#1133)
src/bootstrap.js       lightweight startup gate: bounded version check before importing main.js (#512)
src/resourceprofile.js startup resource profile (#1511): light/full chosen once in main.js after the renderer's texture
                       cap and before the world is built; `profilePath` swaps listed files for their textures/light/ copies
src/startup.js         fresh HTML/build check + cache-busted early update; loop guards; no scene on outgoing page
src/version.js         BUILD/CONTENT stamps + polling for publications later during a visit
src/changelog.js       changelog list + the note on the freezer (newest `t` first, "Nytt" by the highest `t` seen, #341; E to read; `scrollNote`: ↑ ↓ / W S, PageUp/Down, Space,
                       Home/End scroll it, the wheel is passed on under pointer lock, #275)
src/install.js         iPhone "add to home screen" sheet (no fullscreen API there); install link
                       where the browser offers beforeinstallprompt; exports standalone(), which main.js uses to hide
                       the menu's Avsluta button and its heading in an installed app (window.close() does nothing there, #1721)
manifest.webmanifest   web app manifest; icons/ = icon.svg rendered to PNG (192, 512, apple-touch 180)
                       + qr-site.svg, the start screen's QR code to the site (#193; made with OpenCV's
                       cv2.QRCodeEncoder, level M, and checked with cv2.QRCodeDetector on a screenshot; hidden on phones)
data/changelog.json    what changed, for visitors (see Workflow rules); `"platform": "unreal"` rows only in Unreal (#2804)
tools/firstframetest.cjs phone frame-zero / first full-view shader, texture and buffer counts; loading/resume cover order,
                       partial warm-up renders hidden, public dismissal guards and five warmed start-view turns (#697)
tools/notetest.html    headless test of the changelog note ("Nytt", read/close, no walking, swings with the freezer door;
                       scrolling keys, a W held from before ignored, #275)
tools/updatetest.html  headless test of the update notice on a phone-sized touch screen (on top, 44 px, touch works);
                       `isNewer`: a new SHA with the same content hash is no reload, a changed hash is (#304; on a stamped
                       site it also checks the page's own version.json);
                       the countdown 5 … 1, cancelled by a key / mouse move / the stick / a touch, held back by brewing (#277)
tools/stamp.sh         build the published site with a version stamp (used by CI); exits 1 with `::error::` if the stamped
                       data/changelog.json is not a non-empty list of entries with id/date/text/`t` (empty fridge note, #655)
                       or if the output holds a Git LFS pointer or an Unreal package (.uasset/.umap/.pak/.utoc/.ucas, #2243)
tools/changelog_stamp.py the published changelog.json (run by stamp.sh): `t` per entry from git history, newest first,
                       a warning on duplicate / out-of-order ids (#341)
```

## Startsida före webbladdningen (#2802)

`index.html` visar en splash-sida (`#splash`) innan något av webbspelet laddas: ladda ned Unreal-versionen eller
**Spela online**. Huvudets inline-skript sätter `html.splash` vid ett vanligt besök; den hoppas över när ett besök
fortsätter efter en verklig omladdning (F5) eller "Ladda om" (`__lundenResumeSkipsSplash`). iOS hemskärmsapp behåller
sessionStorage när appen startas om; i en hemskärmsapp (`navigator.standalone`, `display-mode`) hoppar därför bara
"Ladda om"-posten över splash, och i webbläsaren bara en verklig omladdning. Annars visas splash och `resuming` läggs tillbaka efter
**Spela online**, vid övriga URL-parametrar (delade länkar, testkitets `&test`). Den visas även i
den installerade hemskärmsappen. `?splash` tvingar fram den. Uppdateringsomladdningens
`v`/`_update` räknas inte: en cachad gammal sida laddar om till den nya med dem vid ett vanligt besök. Medan den visas väntar
`window.__lundenSplash`: `src/bootstrap.js` importerar sina moduler först därefter (deras statiska importer drar in den
stora `config.js`), och 120-sekundersvakten och "tar ovanligt lång tid"-notisen startar när spelaren går vidare
(`__lundenLoading.restart()` nollställer även sekundräknaren).

- **Nedladdning** visas på Windowsdatorer. `tools/unreal-engine/stable-download.mjs` uppdaterar
  installationslänken i `stable-windows-download`. På Linux, macOS och telefoner går spelaren direkt
  vidare med Spela online. `tools/splashtest.cjs` kontrollerar alternativen för varje plattform (#3420).
- **Grafiknivå:** Auto/Låg/Medel/Hög (nivå 1–3 i `QUALITY.names`) skrivs till samma nycklar som Inställningar →
  Grafik (`lunden.quality.mode`, `lunden.quality.manual`) och är förvald nästa gång. Valet skrivs bara om spelaren
  ändrar det, så ett sparat Lägsta/Ultra står kvar.
- **Telefoner** (samma test som `src/lowmemory.js`) erbjuds Auto/Låg/Medel: ett manuellt Hög från första bildrutan
  misstänks ha kraschat iPhone under laddningen (#2806). Ett sparat Hög sänks till Medel vid Spela online.
- **Statiska vyer (#2805):** splash- och laddningsvyn scrollar aldrig (`overflow: hidden`); på smala och låga skärmar
  krymper typsnittet, extrarader döljs och bara topplistan (`#loading-scores`) scrollar.
- Test: `tools/browsertest.sh node tools/splashtest.cjs` (serverar repot från disk utan server-URL).

## Välkomstbild under laddningen (#1997)

`index.html` har samma välkomstlayout under laddningen och när besöket är redo:
varm grön/beige färgskala, serifrubrik och en riktig spelbild från startpunkten
([`icons/welcome-lunden.webp`](../../icons/welcome-lunden.webp), #2232; den
tidigare SVG-illustrationen är borttagen). Bilden är dekorativ, ligger i `icons/` och
följer med i `stamp.sh`-kopian och innehållshashen som SVG:n gjorde (ingen separat
förladdning eller service worker finns). Den renderas av `tools/welcomebg.cjs`
i exakt `START` (`src/config.js`: x 2,875, z −12, gir 180°, lutning 8°), full kvalitet,
klart väder, kl. 12 den 10 juni, utan HUD, överlägg eller andra spelare; ta om den när
`START`, huset eller omgivningen ändras:
`python3 -m http.server 8700 &` och sedan
`tools/browsertest.sh node tools/welcomebg.cjs http://localhost:8700 icons/welcome-lunden.webp 1600 900 0.7`
(storlek och WebP-kvalitet styr filstorleken, mål ≤ ~150 KB). Referensen är publicens `index.html`/`style.css` vid
`e9b4e7f88ecc7359bea6c3e89473605438d7e456` (hämtad origin/main; dessa filer är
oförändrade från `8be9d8dd`). Layoutkänslan är anpassad till originalets spel,
spelare och topplista; ingen kod har kopierats från publicens historik.

Bootstrap startar `startWelcome()` parallellt med den befintliga versionskontrollen.
`src/welcome.js` visar en begränsad, skrivskyddad topplista och öppnar samma
`MenuSettings`-instans som huvudappen sedan använder. Den valfria `/scores`-läsningen
har egen femsekundersgräns (`STARTUP.welcomeScoresTimeout`, plus en sekund för svar som väntat medan telefonen byggt huset, och fyra försök innan
meddelandet visas, #3507) och inväntas aldrig
av program-/världsladdning eller inträde. Tomt, trasigt, frånkopplat och avstängt
svar får lugn text; namn skrivs med `textContent`. Ingen ny lagring eller identitet
införs. `cloud=` och utvecklingslägets avstängda moln följs; den dynamiska
config-URL:en bär BUILD vid publicering.

Kontrollerna kan läsas före världsladdningen. Grafik/chatt/återställning/data är
märkta som väntande och visas först när `hideLoading` får släppa det befintliga
förstabildsskyddet. Instruktionsknappen ägs av `MenuSettings` redan från början,
vilket undviker dubbla klicklyssnare när main anländer. Om namnfrågan kommer medan
inställningarna är öppna hålls den undan tills inställningarna stängs, och får då
fokus. De gamla mus-/pek-/ljud-/fullscreen-/pointer-lock-funktionerna används
oförändrade. Fler val använder ett vanligt details-element; paus öppnar det.
Laddningssteg, tidsgränser, återförsök och telefonens varmkörningsskydd är kvar.
Start-/inställningsvyn kan läsas stående på telefon; spelvyn behåller vridrådet.

Verifiering: `tools/welcometest.mjs` och en hållen faktisk desktop-/telefonstart,
inklusive korrigering på samma Page och slutliga isolerade skal-/versionsprov.
[Resultat, källhashar, bilder och begränsningar](../verification/1997/README.md).
Publicen har redan den välkomstvy som är förlaga och sin egen kontroller-/hjälpruta.
Nya topplistan, spelarflödena och molnläsningen gäller bara originalet; ingen
publik överföring behövs. Ingen byggnadsgeometri eller A/B/C/L-variant ändras.

## Publishing and update lifecycle

Static site, no build step for development, no npm. Every push to `main` deploys to
https://solwation.github.io/lunden-3d-apartment/ (public repo) via
`.github/workflows/pages.yml`, which runs `tools/stamp.sh`: it copies the site to `_site`,
writes the commit SHA into `src/version.js` (`BUILD`) and `version.json`, and appends
`?v=SHA` to module imports / `data/plan.json` so a reload never mixes cached old modules.
It also writes a **content hash** (`CONTENT` in version.js, `content` in version.json, #304) of what the page loads:
index.html, the manifest, icons/, src/, data/, textures/, music/, models/*.glb and stamp.sh — not tools/, docs/, the PDF or the .md files.
The mirror customizer also carries `BUILD` explicitly on its lazy `avatarpreview.js` import (#1998);
the static-import stamp does not rewrite dynamic imports. Local `dev` keeps its plain path.
All twelve production GLBs are copied in `models/` and participate in CONTENT (#1913).
Model attribution Markdown stays outside CONTENT. `src/modelurl.js` explicitly carries
`?v=BUILD` from the stamped importing module to HTTP(S) model URLs: `new URL` alone
does not inherit a module's query. Node `file:` URLs remain unversioned, and existing
filesystem loader branches keep their paths. Missing-model fallback policies are unchanged.
The model corrections #1906–#1912 were published before enabling this delivery path.
Scoped packaging/loader checks: [#1913 evidence](../verification/1913/README.md).

The published package contains no `tools/` at all (#745): the test pages are not part of the site and several embed the unlock phrases; `tools/stamp.sh`, `changelog_stamp.py` and `todo.py` run from the checkout. `tools/todo.py` skips issues whose title or `Lapp:` line matches the hidden-feature word filter (`HIDDEN`), so no post-it can hint at them; `tools/nocheathints.cjs` guards changelog.json and data/*.json.
It also writes `data/todo.json` from the repo's open issues (`tools/todo.py`, REST API with the workflow's
GITHUB_TOKEN, `[]` on any error) AFTER the hash and outside it (#340): a changed TODO list reloads nobody; the Pages
workflow also runs once a day (schedule) so the post-its follow the issues. Locally `data/todo.sample.json` is used.
Commits that only touch docs/, material/, cloudflare/, `*.md`, cloud.yml, `unreal/`, `tools/unreal-engine/` or `shared/schema/` do not deploy at all (`paths-ignore`; the Unreal version and its LFS rules: [unreal](unreal.md#web-protection), #2243).
The Worker job (cloud.yml) runs on `cloudflare/**` and on every `src/` file the Worker imports, listed in its `paths`; `cloudflare/deploypaths.test.mjs` follows the Worker's import graph and fails (in CI: a warning) when a newly imported `src/` file is missing there (#1606).
Crash reports (#629): the Worker (cloudflare/crash.js) must be deployed (cloud.yml does it on `cloudflare/**` pushes) before reports
arrive; until then POST /crash gets 404 and the client just queues at most three and gives up silently. Read them with
`curl -H "Authorization: Bearer $ADMIN_TOKEN" <CLOUD_URL>/crash` (list, newest first) and `…/crash/<id>`; `DELETE /admin/crash` clears.
An agent can only read them when the user supplies `ADMIN_TOKEN` (an environment secret) or pastes the output.
Required plan loading (#1065) allows two attempts, each covering request and JSON body with the existing 15 s deadline,
separated by 250 ms. Network failures/timeouts and HTTP 408/429/5xx retry once without cached failure responses;
404 and malformed JSON fail immediately. Permanent failures remain covered and show the existing retry button.
The guard retains one bounded technical error (name/message/stack/build/time) in sessionStorage, stripping URL query/fragment
values. Bootstrap forwards its caught cause instead of dropping it. On the next load, the existing enabled CrashLog consumes
records at most one hour old and reports `fel/startup` with `why: next-load` and the failed build. The snapshot belongs to that
next load, not to the failed scene. Disabled crash reporting stays disabled; no saved home/resume data is deleted.
The pure fetch-retry part is also applicable to the backend-free downstream; crash reporting is not imported there.
`tools/startupnetworktest.cjs BASE` covers real index/bootstrap and data failures with only the scene body substituted,
plus actual one-shot CrashLog delivery to a local sink. It does not reproduce the user's computer-specific incident.

At startup, `bootstrap.js` waits at most 2.5 seconds for `startup.js` to check `version.json` and (when needed) fresh HTML before importing the expensive scene. A coherent new build navigates to `?v=<SHA>` before `main.js` runs; network/HTML errors continue the working version. Session and URL guards prevent repeated startup navigation. Saved home/settings/resume data remain intact. No service worker is installed by this project; a legacy registration with exactly this app's scope is retired only for an early update, without touching parent-site registrations.

During a visit the page polls `version.json` every minute; when its content hash differs from `CONTENT` (`isNewer`; a file without a
hash falls back to the SHA) it reloads by itself — a new SHA with the same content (tests, reference images) is no
reload, so a reload without a note entry means an invisible fix (#192, `autoReload` in
main.js, `AUTO_RELOAD` in config): once the visitor has been still for 2.5 s (no keys/stick/mouse/touch, not walking, no panel,
no music, nothing time-bound: coffee brewing, frying, the airfryer, the dishwasher (#385), the grill, Kaffeturbo, the car's music, a ball in the air) "Uppdateras om
5 … 1" counts down at the top (#277, `#countdown`; any input or movement cancels it: "Uppdatering avbruten"), then the
picture fades out, the place and the world are saved (resume record) and `?v=<new SHA>` loads, fading back in with "Ny version laddad";
only if they are never still for 5 min does the old "new version" notice (top centre) appear. Its buttons react to a lifted touch as well as a click (`onTap`,
#41), and "Ladda om" (as well as the automatic reload) verifies that the new HTML is published and ready before reloading and navigates with a unique `_update` parameter alongside `?v=<new SHA>` so browser/CDN HTTP document caches cannot serve a stale shell (#1878; `tools/updateflowtest.mjs`, `tools/updatetest.html`). That button stores a one-time record (`src/resume.js`: position, level, view,
clock, input mode, mute, fullscreen; sessionStorage + localStorage, < 2 min) which the next load reads, deletes and resumes from (not with `?at=`; a spot
inside a wall falls back to START); F5 uses the running record below (a new tab starts at START). The automatic update and "Ladda om" also put
a `world` part in it (#277, `src/keep.js` `saveWorld` / `loadWorld`, versioned plain JSON, every part optional and read tolerantly): the
game's clock and date (spooled / paused — only a new visit starts at the real time, #143), the car (`Car.saveState`: arriving / leaving
carries on along its path, parked with its doors, the music), open doors / lids / fronts / windows, room lamps + small lamps (on/off and the
dusk state, not the pool), TV / PC / hob / hood / grill, the coffee in the jug, the Sonos, the parasol's hand choice, things put down and the
one in the hand (cups with pattern and contents, glasses, the served beer), sitting / lying (`sitAt`), the cat. Fresh as before: the
chicken / fish fingers / fries in the air fryer (the bag itself is kept like the milk), taps, a drawing in the hand, F5 (place only).
A record made mid-visit skips the start screen (#181, `continueAfterReload`): touch plays at once (sound/fullscreen on the
first touch), mouse & keyboard gets the see-through `#arm` (the next click takes the mouse, #190); "Ny version laddad" fades out at the top after 3 s.
F5 (#203): while visiting, the place (+ view, mode, mute, `BUILD`) is written to this tab's sessionStorage every 2 s and on
`pagehide` (`saveSession`), so an F5 carries on the same way — the note only if the build changed; a new tab starts as usual.
An inline script in index.html's <head> sees a valid record with a mode before anything is drawn and sets
`html.resuming` (start screen hidden, a dark "Laddar…" cover) until main.js has resumed — or drops it on a bad record (#222).
A record made on the start screen (no mode) shows it with "Du fortsätter där du var" + "Börja från start". The start screen
always offers "Gå till startplatsen" (only the place, #665: the clock carries on; "Börja från start" also sets the clock and calendar back to now, `realNow`)
and "Återställ" (#303, `src/reset.js`, `resetHome` in main.js): after a question (#reset-confirm, Avbryt / Esc changes nothing)
every 'lunden.*' key in local/sessionStorage goes except the whitelist `RESET_KEEP` in config (the cloud's queue and
seen list, the desk drawing, the stats/score, the leaderboard name + id, conveniences) — a new key is reset unless it is
added there — and the page reloads clean (no resume / F5 record): START, the real time, everything shut / off / at home,
"Hemmet är återställt" on the start screen. IndexedDB is never touched: every taped-up drawing stays (synced ones, and
with the cloud off the visitor's own — their creations, not the home's state), the cat photos too; nothing is sent to
the cloud (`tools/resettest.html`, with `node cloudflare/dev.mjs`)
(`tools/reloadtest.html`). Locally `BUILD = 'dev'` and no checks run. Keep imports
between `src/` files in the form `from './x.js'` on one line so the stamp regex finds them.
Use relative paths only.

## Pages artifact visibility (#2266)

The upload action returns `artifact_id`. The job checks that its Actions Results
listing contains exactly one `github-pages` with that ID (up to 13 checks five
seconds apart). It then sends the numeric ID, commit SHA and workflow OIDC token
directly to the Pages deployments API. In
[run 44805994088](https://github.com/solwation/lunden-3d-apartment/actions/runs/44805994088),
the upload and first list agreed on ID 14662957175, but the second list in
`deploy-pages@v4` returned zero 0.3 seconds later. Passing the verified ID
removes that second lookup. [GitHub Pages deployment API](https://docs.github.com/en/rest/pages/pages#create-a-github-pages-deployment)

An explicit artifact-not-found rejection from Pages allows up to 13 creation
checks five seconds apart. A permission error, invalid content or uncertain
creation result stops the job. In particular, check the run before retrying
after a lost response or HTTP 502. After acceptance the job polls the returned
deployment ID for up to ten minutes. Only a `succeed` status publishes the
environment URL. On workflow cancellation, timeout or repeated status-read
failures the job requests cancellation of that pending deployment.

Keep the run ID, upload ID, commit and Pages deployment ID when investigating.
Run `node --test .github/actions/wait-for-pages-artifact/*.test.cjs` for the
offline visibility, creation, status and cancellation checks.

## Pages recovery after duplicate artifacts (#2236)

The original `pages.yml` has one job for both upload and deployment. Rerunning
it can upload another `github-pages` artifact into the same run. The preflight
rejects multiple matching artifacts. Previous `deploy-pages@v4` runs reported
`Multiple artifacts named "github-pages"` or `Artifact count is 2` in this case.

Use a **new workflow run**, coordinated by the current integration/publishing
owner. Keep the failed run ID and full `headSha`; check that remote `main` still
points to the intended revision and that the new run will not cancel another
owner's active publication (`concurrency: pages`, `cancel-in-progress: true`).
If `main` has advanced, coordinate the intended release instead of silently
claiming to republish the old revision or reverting it.

In Actions, select **Deploy to GitHub Pages → Run workflow → main**, rather than
**Re-run failed jobs** on the old run. The equivalent CLI command is shown below;
it starts a publication and is for the publishing owner, not a read-only check:

```sh
gh workflow run pages.yml --repo solwation/lunden-3d-apartment --ref main
```

Record the **new run ID** and verify its event is `workflow_dispatch` and its
`headSha` is the intended full SHA. Inspect its upload and deploy steps to completion;
a successful upload or queued deployment alone is not a successful publication.
Artifact metadata is read-only at `repos/OWNER/REPO/actions/runs/RUN_ID/artifacts`
(`gh api`): the new run should have one `github-pages` artifact. Preserve existing
artifacts and other owners' runs; this recovery needs no deletion, workflow edit,
product commit or change to the ordinary publication/closure checks.

Observed on **2026-11-20 UTC**, revision
`c2753825c674a0f5ad4b80a77f522b785b693a30`:
[run 44771544197](https://github.com/solwation/lunden-3d-apartment/actions/runs/44771544197)
attempt 1 failed creating the Pages deployment with HTTP 502; attempt 2 failed at
artifact metadata with two matching artifacts. The separate
[workflow_dispatch run 44772411503](https://github.com/solwation/lunden-3d-apartment/actions/runs/44772411503)
used the same SHA, had one matching artifact and completed upload **and deployment**
successfully at 16:21 UTC. This is evidence for that recovery, not a guarantee that
every Pages failure has the same cause. GitHub documents the separate
[manual-run operation](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow).

The public downstream's [pages.yml](https://github.com/solwation/kvarteret-lunden/blob/main/.github/workflows/pages.yml)
also puts upload/deploy in one `publish` job
and supports `workflow_dispatch` with the same concurrency group; its earlier
steps run npm tests/build and upload `dist`, rather than the original's stamped
`_site`. The recovery principle therefore also applies if that same symptom occurs
there, but this incident does not demonstrate a public failure. No public workflow
change is needed. The corresponding documentation-only transfer is tracked in
[public #350](https://github.com/solwation/kvarteret-lunden/issues/350);
[delivery evidence for #2236](https://github.com/solwation/lunden-3d-apartment/issues/2236#issuecomment-7044715697).

## Recent implementation notes

Startkontroll (#512): `tools/startuptest.html` har 20 kontroller av aktuell/ny version, samma innehåll efter dokumentationsändring, HTML som inte hunnit publiceras, blockerad lagring, loopskydd, offline/fel, tidsgräns och sena svar, samt appens/andra sidors serviceworker-scope. Webbläsarintegration verifierar fem startscenarier (ny, aktuell, offline versionskontroll, utdraget svar, halvpublicerad HTML), en enda scenimport, cachebustad navigation och bibehållna hem-/inställnings-/resume-data. `loadingtest` och `updatetest` passerar; `stamp.sh` cachebustar bootstrap och dess små beroenden innan `main.js?v=BUILD` importeras.


Changelog robustness (#655): `loadChangelog` accepts only an OK answer that is a non-empty list; it tries `data/changelog.json?v=…` twice (5 s timeout each), then once without `?v` (built as `['data','changelog.json'].join('/')` so stamp.sh does not rewrite it), and falls back on the last good answer kept in localStorage (`lunden.changelogCache`, 200 entries). `changelog.fresh` is false when the server did not answer; main.js then runs `retryChangelog` in the background (5/20/60/180 s) and redraws the list and the paper (`note.refresh`) on the first fresh answer. Start is never blocked longer than the two timeouts.

Freezer history limit (#543): loadChangelog marks/sorts the complete original history, summarizes supported explicit `group` topics, then selects CHANGELOG_NOTE.limit (100) display rows for both the note texture and readable list. data/changelog.json retains the complete history and seen metadata still tracks the full input. notetest covers publication order with a late low-id entry, New markers and histories below/at/above the cap.

Phone first view (#697, #3169): low-memory devices start sliced warm-up immediately. Only the starting view and its shadows are drawn, with no second pass for the phone mirror (see [performance](performance.md#startup-on-phones-and-desktops-3169)). Ordinary scene/mirror renders wait for `WarmUp.done`; slice renders stay behind the loading screen or the existing `html.resuming` cover. `hideLoading`, screenshot mode and `showOverlay(false)` cannot dismiss the cover early. The first complete ordinary scene render removes the resume cover and starts the loading fade. Desktop warm-up timing and explicit headless skips keep their previous behaviour. This can extend the visible loading period; no claim is made about iPhone watchdog recovery.


Shared layout verifier (#853): `.github/workflows/cloud.yml` also watches `src/privatecodes.js` (alongside the shared beer-shelf schema). Its compatible Worker accepts both exact legacy input and version-1 hash credentials; deploy it before the later credential-sending client (#856), because independent Pages/Worker jobs can complete in either order. Keep legacy support for cached older clients. The public hash credential is replayable game behavior, not authentication; see [protocol and explicit test inputs](storage.md#versioned-layout-credentials-853).

Loading steps (#1130): a dependency-free inline script right after `#loading` defines `window.__lundenLoading` with `step(name, fraction)`, a step log (`steps`, `name`, `last`) and a heartbeat time (`beat`). Bootstrap reports the version check and the program download; `main.js` reports Hämtar planritningen, Bygger huset, Möblerar, Förbereder grafiken and Värmer upp vyn via `src/loadingstep.js`. The pulse dot, seconds counter and determinate bar are driven by `requestAnimationFrame`, not CSS animation, so they freeze while the main thread hangs. The three awaited steps cost at most one frame each; phone warm-up renders still stay behind the cover. Stall detection (#1131), error texts (#1132) and long-task splitting (#1133) should read `last`/`beat`/`steps` rather than add a second API.

Stall notice (#1131): the same inline script checks every 500 ms whether the current step has lasted `api.stallMs` (literal 40000, in sync with `STARTUP.stallSeconds` = 40, *guess*: above a normal phone "Bygger huset", below the 120 s hard limit; SwiftShader/headless runs may show it harmlessly). It then unhides `[data-startup-slow]` ("Det här tar ovanligt lång tid." + "Försök igen", a plain reload that keeps saved position/home) and records `__lundenLoading.stalled = {name, at}`; it also lifts the `html.resuming` cover so the card is visible. Loading continues underneath. A hung main thread freezes this timer and the heartbeat alike, so the notice appears on the first tick after a blocking step releases. Time in a hidden tab does not count. The 120 s guard stays the hard limit: its failure card hides the notice, and the notice never appears once `[data-startup-retry]` exists. `tools/startuprecoverytest.html` runs the real inline script with a real blocking loop; `.cjs` checks the notice before the hard limit and a real blocking step in native index with the stall time shortened by route rewrite.

Startup error view (#1132): when the index guard's `fail(error)` receives an error (bootstrap script error, a rejected `main.js` import, or anything thrown while `main.js` evaluates: plan fetch, WebGL context, scene build), it reads the running step from `__lundenLoading.name` and classifies the cause as `import`, `network`, `webgl` or `scene` (`causeOf`, kept in sync with `startupCause`/`startupErrorText` in `src/startuprecovery.js`). It adds `[data-startup-error]` ("Fel i steget ”Hämtar planritningen”: nätverket svarade inte.") above the single shared `[data-startup-retry]` reload and hides the step row; the 120 s deadline passes no error and keeps the general text. `main.js` names "Startar 3D-grafiken" just before `WebGLRenderer`, so a failed context is attributed to it. The `lunden.startupFailure` record gains `step` and `cause`; the next load's crash log reports them as fields and prefixes `msg` with `[step]`. Saved position/home are untouched. `tools/startuprecoverytest.cjs` runs the real `main.js` with an aborted `plan.json`, a page without WebGL and a malformed `plan.json` (phone and desktop), checks the text, retry, preserved storage and the crash report through a fake `&cloud=`; `.html` covers classification and the fixture fallback. The early-resume screenshot uses CDP capture because `page.screenshot` waits for frames that never come while `page.clock` is paused.

Import retry (#1627): `importWithRetry` (`src/startuprecovery.js`, tunables `STARTUP.importRetries/importRetryDelay/importReloadWindow`, *guess*) wraps bootstrap's `main.js` import. Only load failures (`startupCause` = `import`) are retried; errors thrown while main.js evaluates (plan, WebGL, scene) are not. The browser caches a failed module per URL, so the retry waits 3 s (a Pages deploy may be finishing), runs `prepareStartup` again (a newer build navigates to `?v=<SHA>`) and imports `main.js?v=BUILD&r=1`. Static dependencies keep their URL, so if the retry fails too the page reloads once per 5 minutes (`lunden.importReload` in sessionStorage) before the error view appears; with blocked storage there is no reload. The first failed module URL (from the Chrome message, else main.js; query stripped) and the try count are attached to the error (`startupModule`, `startupTries`), stored in the `lunden.startupFailure` record (also by index.html's guard) and sent by the crash log as `module`/`tries`. `tools/importretrytest.cjs` covers normal start (one request, no delay), one 404 or network failure (recovers on `r=1`) and persistent 404 (error view, record); `startuprecoverytest.cjs` advances its virtual clock past the retry delay.

Startup recovery (#864): optional fridge issue-list requests and their JSON bodies each get 5 s, then try the local sample and finally an empty list. Beer-shelf cached JSON and final prepared-snapshot cache writes use the existing 8 s deadline; label decoding still finishes normally without a short image timeout. Bootstrap catches failed scene imports and offers “Försök igen” on the loading cover. A 120 s watchdog also offers that retry if an import or phone warm-up never finishes; it never starts an incomplete scene, and cancels on normal loading-cover dismissal. Resumed visits show the same recovery card without clearing saved position/home. Required plan data uses a separate 15 s budget. These are safeguards, not a confirmed diagnosis of the physical phone report. `tools/startuprecoverytest.html` verifies request/body/cache stalls, fallbacks, preserved storage, resume recovery and normal cancellation without WebGL; `.cjs` exercises real bootstrap with failed/stalled module requests and actual retry navigation using stub scene imports.

Import stall (#1630): a hung connection never makes `import()` reject, so #1627's retry would not run and the 120 s guard fired instead (two Chrome 142 reports at "Hämtar programfilerna"; cause unconfirmed). `importWithRetry` now also treats the import as a load failure when no request has finished (Resource Timing `resource` observer) for `STARTUP.importStallTimeout` (30 s, *guess*) while the card still says "Hämtar programfilerna"; main.js's first loading step ends the watch because its top-level await spans the whole start (build, warm-up: CPU work without downloads). The existing retry (`r=1`) and guarded reload follow, so a stuck start recovers after about 33 s plus a reload instead of 120 s. Slow networks that keep finishing files never trigger it. Measurements (gzip server, CDP throttling, 355 modules = 1.8 MB gzip, +0.7 MB beer shelf data, textures): [docs/verification/1630/](https://github.com/solwation/lunden-3d-apartment/issues/1630). The largest single file is three.js (258 KB); nothing else dominates, so no preload/caching change was made (the beer-shelf awaits before "Bygger huset" are deliberate, see main.js). `tools/importretrytest.cjs` covers the stall cases.

Early startup recovery (#864): the inline classic script at the end of `index.html` starts the 120 s guard before the bootstrap request and all static dependencies. The bootstrap script error event offers retry immediately on download/import failure; stalled requests keep the normal cover until the deadline. `watchStartup()` reuses this guard, including its timer and single retry handler. The guard has no fetch/import dependency and never reads or clears saved data. Its literal deadline must stay in sync with `STARTUP.recoveryTimeout`; the native probe asserts this. Standalone module fixtures retain the configurable `watchStartup({timeout, retry})` implementation. **Time in the background does not count (#3582):** nothing is drawn there, so the warm-up stands still; while `document.hidden` the guard never fails, and coming back arms a full 120 s again (the same rule as the stall notice's). `tools/startuprecoverytest.cjs` covers both, and opens the page with a query so that the splash (#2802) does not cover the card.

Early-guard verification: source-matched old-index comparison reproduced ten stuck early abort/stall cases after simulated 120 s; the two existing main-import cases still recovered. The updated native probe passed 16 checks, including twelve actual aborted/stalled requests, real clicked retry/reload, exact resume/home preservation, a late successful dismissal and both normal dismissal signals. Standalone recovery fixture passed all 12 checks. The 390×844 resume-failure screenshot was visually reviewed. Artifacts: `/tmp/lunden-earlystartup864-surface/{before,after}`, `before.log`, `after.log`, `unit.log`; no apartment/WebGL or physical-phone claim.

Freezer summaries (#958, #2226): historical id/date/text and `changelog_stamp.py` publication times remain unchanged. `summarizeChangelog` uses the topic table in `src/changelog.js`: two or more entries in a known topic become a short Swedish heading and 2–4-word description with the sorted, deduplicated union of their `issues: [N, …]`. Its first display-ordered member supplies id/date/t, and any member's `isNew` marks the summary. Singleton topics and unknown/missing groups retain the original row; legacy `head-hits` and `nerf-improvements` still summarize even a singleton. Both DOM and actual canvas/refresh use the same idempotent projection. Marking/sorting occurs before grouping and the 100-display-row limit; the raw 200-entry offline cache retains original metadata. With many collapsed topics, that bounded cache can naturally cover fewer display rows than the full online history; seen id/t never move backwards. Neither cache policy nor publication stamping is changed.

For each new player-visible changelog entry, supply its actual `issues` and a matching topic `group` when applicable. Keep the full original sentence in history; put summary wording only in the shared label table. Add a table row for a new supported topic rather than branching in the grouping function. Backfill references only from a verified original issue or source commit, never from a bulk reformat/integration commit. The bounded Nov 6–20 backfill and exact source commits are recorded in `docs/verification/2226/backfill.json`. `tools/changelogtest.cjs` covers the pure projection and real loader/cache; `freezersummarytest.cjs` covers native DOM/canvas and `notetest.html` covers actual in-game interaction.


### Optional crash-layout editing flag (#669)

Compatible Worker6a917ecd384223e2dd8f94f132ffd43b3a5a4b68 was published first: actual run38567577189/job115864086763 checked out that SHA and executed Wrangler, Deployed2026-10-14T12:55:59.2261633Z/version492630bb-1208-45b9-828c-bfce4363d645. It only preserves strict optional layout.editing0/1 in public reports; old clients/reports remain supported. Client focus/inset classification follows this deployment. No production crash POST is used for tests, no heartbeat TTL/quotas/quality/startup reload policy changes, and the internal diagnostic correction needs no player changelog entry.

Shared picnic (#1864) rollout: publish the tested server-stage commit (PlayerRoom+picnic+pure wire/config and cloud.yml path) and await actual Worker deployment before its client commit. Older clients ignore the added welcome field. New clients require capability and acknowledged get before shared mutations, so an older/unreachable Worker cannot create a private replacement stock. The client commit also touches heldcategory.js and triggers Worker deployment; await both real Pages and Worker deployments. [Exact ordered commits and tests](../verification/1864/README.md).

## Persistent shared clock rollout (#1865)

Deploy the server checkpoint first: `cloudflare/roomtime.js`, narrow PlayerRoom time wiring,
`src/worldtime.js` and its existing config dependency; the new module is listed in cloud.yml
trigger paths and deploypaths.test.mjs passes. No new binding/service. Then deploy the v2
TimeSync, chained welcome/own-ACK path and clock/calendar/cheat hooks. Legacy offsets cannot
write the persistent clock; a new client requires a v2 welcome before writes. Preserve
sibling welcome fields/listeners (notably picnic) at integration. Docs/local tests do not
prove deployment: root verifies the actual Worker then Pages before closure.
