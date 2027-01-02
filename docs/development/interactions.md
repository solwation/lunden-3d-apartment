# Interactions, controls and HUD

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans and module maps are relative to the repository root.

Related: [life](life.md), [storage](storage.md), [verification](verification.md).

Clubhouse devices (#1365): `playroomDevice` targets use the existing focus,
keyboard E and touch action path. The cinema screen opens Bion with film
suggestions and search (#1475); the armrest remote is removed. The screen can
be selected from either seat row within BIO; hall and billiards-room positions
never gain the longer screen-only reach. The four computer screens open the shared
app selector (#1488). Cinema and computer chairs use normal rest reach and stand-up handling. The idle screen (#1570, `PlayroomDevices.drawIdle`) is a cinema vignette with no instruction line: the ordinary aim/action prompt says how to choose a film. While a film runs (`cinema.state.video`, read by main.js into `Playroom.setFilm`) the BIO's wall sconces and the room's ambient dim softly and the disco spots rest; switching the disco light on overrides the dimming until the film changes, while switching it off keeps (or restores) it and, dimmed, the ambient is the same with or without the disco (#1610), and the 7.1/height speakers and sconces live in `src/playroomcinema.js` (PLAYROOM.cinemaAudio / sconces, *guess*). [Device lifecycle and tests](verification.md#clubhouse-device-controls-1365).

Cinema search (#1472 first slice): the Bion dialog queries the Worker's
`/youtube-search?q=…` endpoint and renders returned titles/channels as text.
The Worker keeps `YOUTUBE_API_KEY` server-side and returns only validated video
IDs and bounded display strings. Requests require `videoEmbeddable=true` and
`videoSyndicated=true`, following the [YouTube search filters](https://developers.google.com/youtube/v3/docs/search/list#videoEmbeddable).
Opening the chooser loads short-film suggestions, with thumbnail cards and category
buttons. A request counter prevents late suggestions from replacing a newer search.
YouTube may still restrict a film for a particular account, network or region; its
player remains authoritative and reports an actionable error (including restriction151). Search is limited by the existing per-IP
Worker request limiter. Film choice, play and pause are synchronized by the Worker (#1476/#1477).
The chooser acquires exclusive control. Selecting a film immediately closes it,
restores world input and queues release after selection (#1490). The physical
screen shows a CSS loading spinner before the API/iframe is ready, until actual
PLAYING (not merely onReady); buffering restores it, errors/timeouts replace it
with a message, and stale callbacks cannot touch a replacement film. Normal
playback hides the film HUD; a local audio/autoplay activation prompt remains
available only when needed. Manual close also releases control while the film
continues on the physical screen. Viewers enable local audio separately. Tests: `node --test cloudflare/youtubesearch.test.mjs`;
two-client world playback is covered by `tools/cinemapeertest.cjs` with an isolated
local Worker and live YouTube access.

BIO film posters (#1575, `src/cinemaposters.js`): six framed posters on the BIO's north wall, south partition and east wall
(PLAYROOM.cinemaPosters, *guess*: clear of the screen, curtains, passage, signs and #1570's sconces/speakers) show the day's
*trailers* (#1591: only short videos titled "trailer" from allow-listed channels, at most two per channel; #1663: half children's films, half current cinema films from Swedish distributor/cinema channels, a new deterministic pick every day) from the Worker's `GET /cinema/posters` ([cloudflare/README.md](../../cloudflare/README.md#bions-affischer-1575)).
Each shows the video's own `i.ytimg.com/vi/<id>/hqdefault.jpg` thumbnail (that host answers `Access-Control-Allow-Origin: *`, so
no image proxy is needed) and its title, painted on one canvas atlas; the frames join the room's furniture batch and the faces are
one extra MeshBasic draw inside (none outside), dimmed with the sconces while a film runs. The atlas is repainted only when the list
changes. The fetch starts when the visitor enters the playhouse (8 s deadline; once a day after a success, a failure waits 5 minutes);
start-up never waits for it. Fallback: the last good list in localStorage `lunden.cinemaPosters` (`v: 3`), else generic "Snart på bion"
posters whose pick boxes are hidden (not clickable). E / click / the touch action button on a poster (prompt "visa trailer", button "Visa trailer") calls
`CinemaPlayer.playPoster(id)`: claim if the screen is free, the ordinary `choose` → `select`, release: the same `RoomCinema`
ownership and sync rules as the dialog; a refusal shows the dialog's wording as a badge (`cinema.onNotice`). Ids are
pattern-checked again in the client; titles/channels are drawn on the canvas or shown as `textContent` only. Test:
`tools/cinemapostertest.cjs` (fallback, live list, desktop E, touch, refusal, saved list, draws).

Clubhouse music (#1664): speakers have no target. The DJ booth's separate `djControl`
targets use E/click or a direct short touch tap on the surface. `DJInput` owns only
these new key/tap handlers; main supplies focus, readiness, wall checks and ordinary `use`. ←/→ on a record changes
only its track; on a fader/master it adjusts the value. Each record also has physical
previous/next buttons for touch. Crossfader/channel rail taps choose the tapped position.
A drag remains camera look, and secondary/cancelled touches do nothing. All controls
are labelled on the table, with track displays and concise prompts; there is no DJ HUD
choice menu. Since #1667 every target/label stays on the real black panel; active
PLAY/SLUMP/DANSA buttons glow and depress with their labels. DANSA lights while anybody
in the room dances (the existing shared pose); the action still changes only your dance (floss / stop).
See [audio](animals-audio.md#dj-bench-physical-two-deck-controls-1664).
The room-wide `#dance-btn` (G on desktop, the `dance-btn` pill in `touchlayout.js` TOUCH_CONTROLS on touch) cycles
floss → Gangnam Style → stop since #1757 and names the next step; `tools/dancebuttontest.cjs` checks the labels,
clicks/taps and the pill's place at 844×390 and 390×844 ([audio](animals-audio.md#playroom-dances-floss-1622-and-gangnam-style-1757)).

Cats (#1061): free-hand E / touch action takes adults and kittens into both arms; click / Krama cuddles, E on floor/bed/sofa puts them down. Occupied-hand E still pets. The shared `MieleHeld` preserves cat scale and adjusts hug grips; carry purrs cancel on release/hide/bicycle stow. See [animal behavior and verification](animals-audio.md#cat-and-sound).
## Quit in the menu (#1873)

`main.js` updates Avsluta from the actual selected input mode whenever the menu
opens or mouse play starts. Phones and touch mode hide it; desktop mouse mode
keeps it, including installed apps and computers with touch capability. The App &
fönster heading remains while either Quit or Install is visible; install-button
visibility changes refresh it too. Quit still saves the current session and dirty
life state, calls `window.close()` directly in the user gesture, and shows manual
close instructions if the browser refuses. `tools/quitmenutest.cjs` covers the
browser/PWA/mobile/hybrid matrix and actual mode changes.

## Outdoor movement statistics and medals (#2230)

`Player.bikeStep` emits accepted horizontal bicycle travel before any river rescue;
`swimStep` emits own horizontal strokes after current drift and collision/bank clipping,
plus simulated time only when both interval ends are actually diving. Exit climbs,
teleports and current-only drift are excluded. The existing active-player gate freezes
these producers for the menu/statistics panel. No positions or routes are stored.
`movementstats.js` bounds finite positive increments by the physical speed and a maximum
0.1-second step; `stats.recordMovement` uses ordinary dirty saving without per-frame
badges or points. Old saves default `cycleMetres`, `swimMetres`, `diveSeconds` to zero.

The statistics panel shows metres cycled, metres actively swum and submerged time.
Cyklist / Åsimmare / Dykare use the existing medal UI, bonus and exponential curve
(factor 1.5, cap 10); first levels 1000 m / 100 m / 60 s are gameplay guesses. Only medal
bonuses award points. The shared Worker catalog syncs floored aggregate counters:
`cycleMetres` 720/min, start 100000; `swimMetres` 180/min, start 10000;
`diveSeconds` 60/min, start 3600 (generous guessed physical/history allowances, with the
existing one-minute per-write rate slack). No new list or network/storage mechanism.
Scooter counters/records/medals belong separately to #2229 and are not included by the
bicycle-only producer. This first batch leaves all previous medal families intact.

Checks: `node --test tools/movementstatstest.mjs cloudflare/medals.test.mjs
cloudflare/boards.test.mjs` and `tools/browsertest.sh node tools/movementstatsbrowser.cjs
BASE OUT`. [Source-bound results and native app panels](../verification/2230/README.md).
The isolated local Worker test is not production-service evidence. No public port:
personal gameplay achievements and the leaderboard have no neutral-viewer consumer.

## Outdoor exercise (#1811)

`src/outdoorgym.js` owns `outdoorGym` targets and transient station/effort/repetition state. `main.js` registers its targets and collision, starts the ordinary Rest entry glide with a moving `follow` spot, updates effort before Rest, and gives active exercise a short status plus “Avsluta träningen”. The Rest API is unchanged; setupTouch has an optional blocked predicate to suspend look/stick input during exercise. E/click or the native touch action begins; E, Space/C or the touch action ends via ordinary stand-up, preferring the still-free original entry location. Menu teleport/death's usual stand path clears gym state and resets the moving press log. Pausing freezes the exercise; station/animation state remains transient and no ordinary sitting/lying point is awarded. Since #1828, completed cycles alone call `onRep(n)` → `bump('gymReps', n)`; the cumulative counter and awarded exercise points share the existing statistics save. Entry requires empty hands and standing without flight/riding/climbing/equipment. The original delivery used existing multiplayer Rest poses; #1842 extends the optional spectator pose hint below. The scoring protocol remains unchanged.

#1836: exercises require fresh F key presses (auto-repeat is ignored) or real vertical touch reversals in the exercise HUD's own pad. E, Space/C and the touch action still stand up. `gymeffort.js` owns the transient meter and reversal threshold: impulses raise force, active time without impulses lowers it, reaching the top arms one repetition, and only a full descent to zero fires `onRep`. Partial lifts, idle time, entry, exit and station switches award nothing. Pause/overlays/background freeze the meter and reject input. `OUTDOOR_GYM.effort` holds all gameplay guesses; no avatar/storage/sync state is added. Touch look/stick are suppressed while exercising; the optional setupTouch blocked guard defaults to false elsewhere. The HUD is not a menu. Its title preserves singular/plural and its progressbar is labelled Kraft. Keyboard capture shows no touch pad.

`tools/gymefforttest.mjs` checks the pure meter/reversal contract; updated `tools/gymrepstest.mjs` checks actual OutdoorGym effort completion and unchanged score/medal/cap paths. `tools/gymeffortbrowser.cjs` uses native F and CDP touch on all three stations, including passive/held-key/one-way-drag exclusions and exit. Older `outdoorgymtest.cjs`/`gymrewardsbrowser.cjs` now drive explicit effort pulses for their geometry/reward checks; they no longer treat idle animation as exercise. [Evidence and fixture limits](../verification/1836/README.md).

`OUTDOOR_GYM` contains the guessed placement, dimensions and different motions for pull-up, bench press and step-up. `tools/outdoorgymtest.cjs` checks actual station geometry and native keyboard/touch start → explicit effort fixture/motion → clear entry return, plus menu interruption. Its mouse fixture must enter through #arm; its touch fixture must use the actual visible phone start-go button (which delegates to start-touch). Avoid `?shot` during touch setup: it can pre-hide the overlay, making showOverlay(false)'s early return leave the HUD parent hidden. This is a fixture constraint, not a product change. Browser screenshots live in [docs/verification/1811](../verification/1811/).

#1828: `SCORE.each.gymReps` is 1 point per completed cycle, capped at `OUTDOOR_GYM.scorePerDay` (30 per local day); both values are gameplay guesses. `gymscore.js` keeps awarded `gymScore` / `gymRewardDay` independently from the full `gymReps` medal count, so extra exercise keeps advancing Utegymmare (first level100, guess) without uncapped points. The ordinary raw-score loop excludes `gymReps`; medal bonuses retain their existing rules. `tools/gymrepstest.mjs` checks all three cycle boundaries, pause/abort/switch, daily cap/reload/new day, the actual stats score path and the Worker medal boundary. `tools/gymrewardsbrowser.cjs` uses one native-E station, pause and the real medal-progress card. [Evidence](../verification/1828/).

## All outdoor gym apparatus and observers (#1842)

The three original ids/callbacks remain. `gymapparatus.js` adds seven targets on the existing geometry: two inclined sit-up boards, dips at the padded transverse bar, the arm-walk portal, sideways rope-net climbing, the complete six-stump sequence and the three connected balance beams. The two tiered ordinary benches, bin and unlit lamp poles are scenery, not silently omitted exercise machines. Catalogue entries are inspectable in `outdoorGym.inventory`.

The existing F/reversing-touch effort meter remains. Stationary exercises require the same top→zero cycle. A route additionally requires its whole outward-and-return distance, advanced by accepted fresh impulses; at most one configured stride is queued. Idle does not start movement or credit. Each known 3D route follows the authored beam/rope/stump support, without a pathfinder. Entry/exit, pause/background gates, empty hands and the original safe standing return remain Rest-owned. Standing route headings follow the path with a bounded turn; hands stay anchored at the arm-walk beam, feet on the balance support. These are lightweight kinematic exercise poses, not a balance/rope physics simulation.

`gymbodypose.js` reuses the actual Avatar/Olof skeleton IK. Optional transient `gx:[kind,phase]` is validated by the shared `gymposewire.js`: 1 arm-walk,2 balance/stumps,3 net,4 dips,5 sit-ups,6 pull-up,7 bench press,8 step-up; phase is0…1. `remote-pose.js` supplies actual gym root/heading, while `Ghost.push/draw`, the self-reflection path and the Worker retain the hint. The head/name anchor follows the real head bone for gx too. Old clients ignore the optional hint and keep their legacy pose. There is no new persistent key, score counter, leaderboard, service or room occupancy protocol. Deploy the updated Worker before the client (cloud.yml watches the shared wire module).

The three original first-person positions/effort/repetition rules remain. The press stock's visual guesses are corrected to 0.95 m rest height and 0.34 m stroke times body height, so shorter avatars can actually reach it. The receiver moves the existing stock mesh from observed press phase: a local active press wins its own view; otherwise lowest visible remote id within the station radius wins. Disappearance resets the prop. No additional prop mesh/light is created. `onRep` still calls the original gymReps/score-cap/pump path; observing does not award anything.

[Checks, actual native and Room→Ghost evidence, source boundaries and fixture limits](../verification/1842/README.md).

## Two-point measurement (#1069)

`Measure.active` is an explicit mode, including before the first point. Q and
Mät avstånd toggle it; two locked crosshair clicks or canvas taps choose actual
visible mesh surfaces. Another pick starts a new pair; disabling clears both.
Visible glass is included; hidden ancestors and invisible face materials are
excluded. Core/garage targets accompany the apartment. The approximate-model HUD
retains Swedish metres and the original horizontal/vertical breakdown. Movement
and look stay available; primary mouse/touch actions, right-click and E/choices
cannot also use a door or held item. Touch drag/cancel does not pick a point.

`tools/measureinputtest.cjs` exercises actual main/World with native pointer lock
and mobile touch. `tools/measurecomponenttest.cjs` checks ray visibility and exact
known geometry in WebGL. [Evidence and limits](../validation/issue-1069/README.md).
The public viewer already supplies this interaction; no downstream import applies.

Visited-flat mid-level surfaces (#1999): `VisitUnit.buildMid` keeps native `Mesh.raycast` on its visible merged solid surfaces. The original detail parents are hidden in mid, so measurement must use the merged surface; only merged `LineSegments` keep a no-op raycast. `Measure.hit` still rejects hidden originals/ancestors and culled unit groups. No geometry, material, draw or door threshold changes. L1004/L1201 share this path; A/B/C/L stair cores do not use VisitUnit. [Production-component regression and inspected result](../verification/1999/README.md).

## Touch action layout (#1057)

`#touch-controls` in the native index groups gameplay controls at the lower right
(current slot layout: [thumb-arc placement (#1089)](#thumb-arc-placement-1089-part-3-of-1082)).
The primary contextual action has a reserved corner band; jump/crouch stay just above it.
Equipment uses named slots, so enabling lives or a jetpack never relocates buttons below
the top badges. Action choices replace the primary action with two columns and bounded
vertical scrolling, retaining full labels and every choice. Grid gaps pass through to the existing right-side look
input; buttons retain their original IDs/listeners. Desktop choice placement is unchanged.

[Apple Game controls](https://developer.apple.com/design/human-interface-guidelines/game-controls)
recommends thumb-reachable frequent actions, safe areas, meaningful symbols and
contextual visibility; it also describes left movement, direct right-side camera
panning and a floating thumbstick. Those existing input conventions remain.
[Android accessibility guidance](https://developer.android.com/guide/topics/ui/accessibility/views/apps-views)
recommends at least 48dp touch targets. Our web layout uses 56 CSS px icons, or
48 CSS px below 376px viewport height, with 8px separation and safe-area offsets.
These are practical CSS layout choices, not measured physical dp/pt equivalence
or a claim of platform compliance. Existing pressed/toggled feedback remains.
No handedness setting existed in #1057; the own layout (#1090, below) adds mirroring for left-handers.

`tools/touchlayouttest.cjs` checks native DOM masks, safe areas and CDP multi-touch
using actual `setupTouch`; complete main action/jump listeners retain press,
release/cancel/leave semantics with recorded collaborators. `hudlayouttest.cjs`
also checks real Combat lives against the controls. Neither is a physical-device
comfort test or a performance benchmark. The report's original image shows the
street without controls; placement decisions are based on the implementation and
guidance, not inferred from that image.

### Touch look and scale (#1087, part 1 of #1082)

The stick and the cluster share one calm glass family in `src/hudicons.css` (`.stick-face`, `#stick`, `#stick-hint`,
`#touch-controls`): a translucent dark disc with a light rim and four quiet chevrons, a frosted light knob, and round
glass buttons (scaled symbols, soft press scale, toggled = light face with a dark symbol). The primary action stays
neutral glass (#525) as a full pill with a brighter edge. The rim lights up toward the push (`--stick-a`/`--stick-m`
from `touch.js`, a masked conic gradient) and is full and bright while sprinting (`.sprint` from main.js).
Sizes follow the layout's short side: `TOUCH` in `src/config.js` (*guess* fractions/clamps tuned by eye; 48 px floor
from #1057) → `touchSizes()` in `touch.js` → `--stick-travel`, `--touch-button`, `--touch-gap` on `<html>`, re-measured
on resize/rotation and each stick touch (root `clientWidth/Height`, since iOS can leave `innerWidth` stale, #567).
At 844×390 the knob travels 58 px and buttons are 57 px; 667×375 → 56/54; tablets cap at 84/64. CSS fallbacks keep the
old 56/48 px when `setupTouch` never runs. `#stick-hint` is a faint resting stick at the lower left whenever touch play
is on and no walking thumb is down; the real stick still floats to where the thumb lands. The touch chat reserves room
above the hint. Physical-phone comfort remains unmeasured.

### Stick feel and eased look (#1088, part 2 of #1082)

`TOUCH.stick` (*guess*, tuned by eye): deflection r = distance / travel; `stickResponse(r)` in `touch.js` gives 0 inside
`deadZone` (0.1: a resting thumb's 3–5 px wobble no longer walks), then `t^curve` (1.5) up to `full` (0.9), and 1 beyond,
so the outer tenth reliably passes `PLAYER.sprintStick` (0.95, unchanged; player.js still compares the analog length).
The direction is kept; the knob and rim glow show the clamped thumb, the glow strength the output. `follow`: a thumb
dragged past the rim moves the base after it (`#stick` left/top), so pulling back slows down at once instead of first
travelling through a dead overshoot. Drag-to-look accumulates CSS px in `touch.js`; main.js `step` calls
`touch.update(dt)`, which hands on `1 − e^(−dt/TOUCH.look.smooth)` of it per frame (30 ms: ≈ 43 % per 60 Hz frame,
≈ 94 % after 5 frames, the last 0.01 px at once), and `onLook` scales by `TOUCH.look.sens` (0.005 rad/px, the old value).
The total turn equals the finger's travel; `smooth: 0` restores raw deltas. The own layout (#1090) covers placement, size and opacity, not look sensitivity.
`tools/touchlayouttest.cjs` checks dead zone, half-push output, follow and pull-back with native CDP touches.

### Thumb-arc placement (#1089, part 3 of #1082)

The cluster is laid out around a landscape right thumb resting near the lower-right corner (`src/hudicons.css`,
absolute named slots in a zero-size anchor at `16px + safe area` from the corner, 12 px on short landscape). The primary
action is a right-anchored pill (`2.5 × button + gap` wide, one row high, 15 px text that wraps) directly under the
resting thumb. Ring 1 is a short flick up: jump straight above the pill's rounded right end, crouch beside it, and
seated Stand just left of the pill, raised half a row. Ring 2 continues the arc outwards and down to the left: measure
above jump, the held item's alternate action (power/ball) above crouch, place-turn above Stand, and a fourth column for
equipment with jetpack down/up stacked from the bottom and the web shooter above them. Every button keeps its own slot
whatever else is visible (all 32 equipment masks × seated × choices). Neighbours keep at least the `TOUCH.gap` spacing;
the space between slots still passes through to look. Action choices take the corner band from the right edge to the
Stand column (two columns; two rows when there are three or more choices, height-clamped with bounded scrolling, one row
on short landscape). Choice labels wrap only between words (#1116, `fitChoiceLabels` in `src/hudicons.js`, `TOUCH.choiceFit`):
a word that does not fit its column first shrinks the font up to 2 px, then the row spans both columns, and only below
11 px may the word be split; while they show, the slots above the band and Stand/turn move up by its height, and the equipment
column stays. At 844×390 the cluster reaches 289 px in from the right edge (66 % across) and 211 px up; on 568×320 with
44 px insets it stays right of 45 % of the width. `tools/touchlayouttest.cjs` also checks the corner band, the 8 px
neighbour spacing and the distance order from the resting thumb (jump, then crouch, then the rest). The slot geometry is
a layout choice from common mobile-FPS practice and the guidance above, not a measured reach study; physical-phone comfort
remains the acceptance test.

### Own layout (#1090, part 4 of #1082)

The CoD Mobile model: *Anpassa touchknappar* in the pause menu's settings (shown only in touch mode: `activeMode`
touch or a phone) opens an editor over the paused HUD (`src/touchlayout.js`; CSS `body.touch-editing` in
`src/hudicons.css`). The menu stays logically open (`overlay.hidden` false, so the game remains paused) while CSS hides
it and shows the HUD; every cluster button and `#stick-hint` shows with a dashed outline, the rest of the HUD keeps its
boxes but is invisible, and a full-screen `#touch-edit` layer takes all touches, so no game listener fires. Drag a
control to move it; pinch with two fingers or use the bar's *Storlek* slider to resize the selected one; *Opacitet*,
*Spegla för vänsterhänta*, *Återställ standard*, *✕ Avbryt* (also Escape) and *Spara*. Only *Spara* stores; reset
and every change before it stay a draft.

Storage: `localStorage` `lunden.touchLayout` = `{ mirror, c: { id: { x, y, s, o } } }` per device, only non-default
controls; the default removes the key. Reads/writes are wrapped (blocked storage keeps the layout for the visit).
`normalizeLayout` drops unknown ids and clamps to `TOUCH.custom` (*guess*: buttons ×0.8–1.6, so a 57 px phone button
never goes below about 46 px; stick ×0.7–1.5; opacity 0.3–1; offsets ≤ 3 short sides; 4 px margin). Each control keeps
its #1089 CSS slot, IDs and listeners: `applyTouchLayout` measures the slot centre, adds the offset (× the short side,
so it scales with the screen), mirrors about the safe area's centre line, clamps the scaled box inside the safe area
and below `#score`/`#hud-top`, and writes inline `translate`/`scale`/`opacity` (reads first, then writes). It runs on
resize/rotation (also a frame and 450 ms later), when a control's `hidden` really changes (main.js writes the same value
every frame; old/new values are compared), when the choices are rebuilt, and when the HUD shows. The default layout
writes no inline styles at all. Choices follow the primary action's offset and mirror (not its size/opacity). The
stick: `touch.js` scales `--stick-travel` by the stick's size factor, applies its opacity to `#stick`/`#stick-hint`
(the hint × `TOUCH.hintOpacity`) and, when mirrored, takes the right 45 % of the screen for the floating stick instead
of the left. `tools/touchcustomtest.cjs` checks drag, clamp, slider/pinch size, opacity, mirror (stick side and choices),
save/reload, Esc, reset, a resize to 568×320 with notch insets, late-appearing equipment and blocked storage at 844×390
and 1180×820. Physical-phone comfort remains the acceptance test.

## Current shared head contract (#974, #893, #894, #979)

Version 2 uses three shared logical head boxes from `PVP_HEAD_BOXES` in `src/config.js`:
lower, middle and a smaller crown. Dimensions are gameplay approximations, not exact
mesh anatomy. `rifleBoxHeadContact` transforms the rounded shot by heading, existing
height scale (body build does not widen the head) and a simple crouch hip/lean transform, then finds the first slab
intersection. It has no hair, eye, greeting, idle-phase or standing-history gates.
Client `Combat.rifleContact` compares the boxes with actual skinned body contacts below
`rifleHeadBaseY`; the old capsule must not swallow head hits. World obstacles still
stop the nearest contact. Contacts above the neck outside the boxes, including
cosmetic hair, are misses rather than separate damage regions.

The client sends `hc:[2,x,y,z]`. `PlayerRoom` recomputes the head intersection from its
accepted target state and rounded shot; the coordinates in `hc` do not award damage.
Confirmed head/body damage stays 2/1; range, rate, points, marker, life recovery and
kill receipts are unchanged. Interpolated client poses can differ from the server's
latest snapshot, so a predicted head hit may still receive body damage. This does
not promise exact mesh contact or lag compensation.

Legacy version-1 cached-client rifle proofs retain their existing permissions and damage rules.
Since #2209 their profile/region x/z scale is also 1 for every body build, matching
the rendered head and the current three-box contract; no new anatomical region or
per-polygon acceptance is introduced. `tools/riflebuildtest.mjs` checks the same
legacy ray/packet for slim, medium and heavy builds, while the ordinary Worker and
Combat tests retain head/body/wall/damage coverage.

#893 reuses the same boxes for wand/web rays. `Combat.straightContact` preserves
existing capsule body targets and saber swing/cone eligibility; a saber receives
head damage only if its actual aim ray also reaches the selected head before a
native body surface or world obstacle. (Historical, removed in #1705: the jetpack no longer attacks.) The jetpack retained its old vertical flame
footprint and target order. It may add a head contact only along its actual downward
ray, from the existing feet+1m origin, before native body/world obstruction. Offset
flame contacts remain body damage. The shared `straightBoxHeadContact` validates the
weapon/ray/range and original jet footprint; PlayerRoom recomputes the intersection.
Cached packets without a v2 contact remain body damage. The jetpack's volume-based body fallback now checks solid world obstacles (#978)
from the actual rounded flame origin to the nearest surface of its existing body
capsule, including side-offset targets inside the unchanged flame volume. The full
finite ray reaches that contact without `clear()`'s .3 m shortening. A blocked body
fallback sends no target packet and retains the existing attempt cooldown, avoiding
a repeated wall query every frame. New straight head contacts retain their separate
body/world checks; range, cooldown, damage, points and recovery stay unchanged.
Transparent and moving props keep the existing combat-world exclusion policy;
there is no new Worker world map or persistence.

Nerf (#894) reuses the same boxes along its existing falling muzzle path. `src/nerf.js`
shares the 20 ms `stepNerf` segments, floor clip and travel limit with the Worker;
the client rounds the captured launch to the existing wire precision before prediction.
For each segment it compares the head boxes with the existing body capsule clipped
above the logical neck. Body contacts outside the cosmetic mesh stay valid; an earlier
body contact prevents a later head bonus on both client and Worker. The nearest armed player
wins; the existing asynchronous obstacle check still rejects walls, including its
unchanged conservative deadline/miss behavior. A version-2 Nerf `hc` requests server
recomputation from the accepted target pose and rounded launch, not trust in the
reported contact coordinates. Cached unversioned Nerf packets retain one-heart
damage. This adds no extra message, animation-history gate or anatomical classifier.


Bow (#979) reuses these same volumes along actual arrow-tip segments. `bowflight.js`
shares gravity-before-translation with `Arrows.update(dt)`, keeping its existing
variable-frame physics, draw speeds and world-contact policy. Combat and Worker
predict with the existing20ms resolution and BOW.len tip offset, bounded by the
original range and visible flight lifetime. The nearest existing body capsule
(clipped above the logical neck) or head wins; the client tests the full finite
world ray before accepting each prospective contact, including floors. PlayerRoom
recomputes the FIRST player contact from accepted pose and rounded launch when
v2 hc is present, so an earlier body or forged body-ray contact cannot award head.
It still has no World map: real obstacle rejection belongs to the client, as for
other weapon paths. Cached bow packets without v2 retain body1. Ball is a separate
functional slice (#980). The20ms predictor is not an exact claim for every variable
frame time; representative16.7/20ms native Arrows updates retain pre-change physics.

Version 1 and its historical helpers remain only for cached older clients. The
per-polygon notes below describe that legacy contract; their refinement requirements
are superseded by version 2. Deploy the compatible Worker before publishing a v2
client. Verify with `node tools/headboxestest.cjs`, `node --test cloudflare/headboxes.test.mjs
cloudflare/players.test.mjs` and `tools/headboxesbrowsertest.cjs` (two actual native
Ghosts/Combat peers and local Worker, plus a rendered Avatar/box debug view; no full
apartment or physical-phone performance claim).

## Outdoor seats and school swings (#1818)

`src/outdoorseats.js` registers only explicit outdoor seat records in `world.outdoorTargets`, separate from existing furniture/courtyard/car and exercise targets. The current desktop scene adds 47 targets: both shelter benches, four school benches, eight seats in four school swing frames, and 33 patio/terrace items (23 chairs, seven loungers, three sofas). `terracedecor.js` and `patiodecor.js` publish each authored seat's exact world origin, floor, yaw and model parameters in the existing item records; `OUTDOOR_SEATS` holds anchor dimensions matching those builders. Folded camping chairs in storage remain stored props.

All use ordinary `restTarget`/`Rest`, native E and touch action/Res dig. The explicit `outdoorSeat` and `returnToEntry` flags keep them scoped: `standUp` restores the saved safe approach point only for these fixed seats, preserving its old search for all other targets. No new save key or persistent rest state is introduced; Player stays at that standing point while Rest moves the camera. Hidden patio/terrace LODs suppress their seat targets through the existing `seasonHidden` check.

Schoolyard builders retain their fixed A-frames and beam; `OutdoorSeats` draws the seats/chains in one dynamic vertex-coloured mesh (288 triangles for eight seats, replacing 96 static seat triangles; one added visible batch, no texture/light). `world.updateSwings` updates both the existing courtyard owner and the school batch before Rest follows the moving eye. The school pick helper uses yaw-then-local-pitch (`YXZ`) just like the drawn matrix, including angled frames; unused seats settle gently, pause is inert, and dynamic CPU arrays are retained for phone uploads. Mobile targets follow the actual base geometry: optional desktop-only school details produce no invisible phone seats. Gameplay stays in the original project.

Checks: `tools/outdoorseatstest.mjs` (catalogue, authored transforms/heights, LOD, native Rest/follow/exit, paused/settled motion, 90° frame axes and cost) and `tools/outdoorseatsbrowser.cjs` (full real-scene inventory, existing 96 rest spots/courtyard swing, native keyboard bench and touch school swing). [Result images](../verification/1818/).

## Connected avatars and preserved appearances (#1907)

#1907 corrects #1899's GLB inverse bind matrices and skin-index order by exporting
the established detailed `avatarModelGeometry` recipe with `attachSkeleton`.
The loaded rig uses the same per-look geometry/attributes (clothing, hair, face,
accessories and gym pump), a private colour buffer/material and existing gameplay
IK. Standalone GLB clips remain available for inspection; no AnimationMixer competes
with seats, drivers, tool targets or multiplayer poses. Late loading preserves
retained mesh/bone references, and disposed avatars are not resurrected.

The six checked production variants submit 10,790–15,710 triangles, including
shader-hidden accessories, with one SkinnedMesh each. The neutral asset is
1,813,152 bytes. There is no replacement canvas atlas or claimed speed/memory
improvement. See [source-bound checks and complete figure/app views](../verification/1907/README.md).
Publication of `models/` is tracked separately by #1913; local loading does not
establish deployed asset availability. This personal/gameplay feature is original-only.

## Siffror vid reglagen (#3480)

Varje reglage i figurredigeraren har ett sifferfält bredvid sig (`addNumbers` i `customizer.js`, `sliderNumber` i `src/numberfield.js`). Längden är i centimeter;
de andra visar 0–100 vad de än har för steg (50 = mitten), och ett skrivet tal går till närmaste steg, så 40 blir 38 på ett reglage med nio steg. Talet går genom
reglagets egna `input` och `change`: samma kontroll, samma bild och ett steg i Ångra. Ett nytt reglage i `.customizer-controls` får sitt fält utan mer kod, om det har ett `id`
och ett namn i `span` eller `h3`. *Vrid* under bilden vrider bara förhandsvisningen och har inget fält. Prov: `tools/numberfield3480.test.mjs`, `tools/avatarnumbers3480browser.cjs`.

## Ålder (#2155)

**Åldern anges i hela år (#3479)** i ett sifferfält med knappar för ett år mer eller mindre (`src/numberfield.js`, avsnittet Kropp, `#avatar-age`; Enter, lämnat fält
eller knapp = ett steg i Ångra). `look.years` går först i utseendekodens tillägg som `s` + 100 + år; äldre klienter läser det gamla steget i `q` (närmaste, `setYears`)
och hoppar över taggen. Regeln (`AGE_YEARS`, *guess*): en vuxen är 18–90 år och ett barn 3–17, och år under 18 är ett barn vid alla längder (`isChildLook`, även
flörtspärren i `conversationwire.js` `childCode`). Byte mellan Barn och Vuxen minns den andras ålder. `ageYears(look)` ger en kod utan år en ålder: en vuxens ur steget
(25 + 6,5 per steg), ett barns ur längden. `ageAt(look)` är ansiktets ålder på den gamla skalan, mjuk mellan stegen: 25 år och yngre ser likadana ut (en rad under fältet säger det),
90 år är det äldsta. En kod med steg men utan år ritas exakt som förut. Blir koden längre än 60 tecken släpps åren och steget gäller. Olofs år följer hans födelsedatum (`OLOF.born`).
Prov: `tools/avatarage3479.test.mjs`, `tools/avatarage3479browser.cjs`.

Åldern styr `src/avatarage.js`
(tal i `AVATAR_AGE`, *guess*; programnyckel `-age2155`). Fältet `look.age` går i hattens `q`-tagg som hatt + 10 × steg (alla 26 taggar är
upptagna; de äldsta klienterna hoppar över `q` ≥ 5 och tappar bara hatten, Workern kontrollerar bara formen, ingen ny trådfält); saknat värde = ung.
Allt härleds per pixel ur steget och bindpositionen, så alla klienter ritar samma ansikte och hår: pann-, kråksparks- och
glabellaveck, en lätt påse med ränna under ögat och ett djupare nasolabialveck är extra former i `avatarsculpt.js` (`ageHeight`,
GLSL `scAge` i `scHeight`, alltså samma normalbump och hålrumsskugga som #2044:s veck; spåren mörknar dessutom albedot lite och påsen får
en svag mörkare ton i `ageColor`); huden blir lite mattare (`uAge.z` läggs på råheten).
**Grått hår (#3469)** har ett eget reglage (avsnittet Hår, `#avatar-grey`, `look.grey` 0–10, `greyStepOf`), skilt från åldern: hårfärgen man
väljer syns vid alla åldrar, och figurer sparade före reglaget får sin valda hårfärg. Steget går i brynens `v`-tagg som bryn (9 = som håret) +
10 × steg; en utseendekod som ändå blir för lång lägger det i `k` eller `a` (`compactLookExt`). Hår, skägg och bryn blir salt-och-peppar (en hash av bindpositionen i avlånga strån, `ageSeed` ger
varje figur sin egen fördelning, tinningarna och området runt munnen på ett skägg först, mot vitt vid de sista stegen). Två vec4-uniformer, ingen mesh, textur eller ny draw. `ageParams`/`greyAt`/`ageSeed` är rena och
testas i `tools/avataragetest.mjs`; före/efter (ung | medel | gammal): `tools/avatarage2155browser.cjs` ([bilder](../verification/2155/)).

## Hudtoner och undertoner (#2156)

Tio hudtoner (`SKIN_TONES` i `config.js`, från mycket ljus till djupt mörk; deep-undertonen tar dessutom bort råhet = mjuk glans (`sheen`); de fem första är de gamla `SKIN`) med en undertonsgrupp var
(`AVATAR_UNDERTONES`: warm, neutral, olive, deep, *guess*) som styr kinder/näsa/läpp/öra-rodnaden, ljusgenomsläppet (`sss`) och kantfärgen
(`rim`). Kodning som toppen i #1156: hudsiffran får närmaste gamla ton (`near`) och den riktiga tonen packas i `u`-taggen som topp + 16 × (ton − 4);
en äldre klient hoppar över `u` ≥ 11 och visar den närmaste tonen (tappar bara en ev. Olof-hoodie), saknad tagg = som förut, seedade
utseenden väljer bara bland de gamla fem. Tre uniformer per figur (`uSkBlush`, `uSkSss`, `uSkRim`, `src/avatartone.js`, programnyckel
`-tone2156`), ingen mesh eller draw; warm är exakt de gamla fasta färgerna. Rena hjälpare (`skinToneIndex`, `skinUndertone`,
`skinUndertoneOf`) testas i `tools/avatarskintonetest.mjs`; före/efter i dagsljus och lampljus: `tools/avatarskintone2156browser.cjs`
([bilder](../verification/2156/)). Speglens hudfärgsknappar (`index.html`, ordnade ljus till mörk) använder `SKIN_TONES`-index.

## Kön i ansiktets grundform (#2142)

`src/avatarfacegender.js` ger det valda könet (`gender`, 0 man / 1 kvinna, inget nytt fält) en liten, begränsad
förskjutning i vertex-shadern ovanpå ansiktsreglagen: ögonbrynsbåge, käkvinkel, hakans bredd, kindfyllighet,
läppfyllighet och brynens höjd. Talen (0,5–1,5 cm som störst vid käkvinkeln, *guess*) ligger i `AVATAR_FACE_GENDER` i `src/config.js`.
`genderFaceOffset` (JS, testad) och `genderFaceGLSL` (shaderns `genderFaceDelta`) delar siffror; fältet är symmetriskt i x,
noll vid ögonöppningarna (`keep`) och på läppspalten, och läppdelen tonar ut före läpparnas ytterkant. Ett uniform
(`uGender`, satt i `applyFaceShape`) styr det; träffytor på CPU-sidan använder bindposen och berörs inte. Test:
`node --test tools/avatarfacegendertest.mjs`; före/efter: `tools/avatargender2142browser.cjs` ([bilder](../verification/2142/)).
Skägg och mustasch delar del (`cowlHide`) med läpparna och följer därför samma fält som huden (kontrollerat visuellt med fullt skägg, inga glipor).

## Spegelns avatarval (#1994)

`customizer.js` grupperar de befintliga valen i Kropp, Hår, Ansikte, Kläder och
Tillbehör. En kategori visas åt gången; tillbehör har märkta vanliga vallistor.
Hårlängden ligger vid frisyren. Vald kategori kan bytas med piltangenter samt
Home/End. Klädernas ärmval visas när vald tröjmodell tillåter dem; värdet bevaras.
Alla utseendefält, koder, Slumpa, Återställ och spelarens sparande finns kvar.

**Frisyrerna (#3470)** är Foundrys: `growHair` i `src/realism-foundry-3d/hair.js` låter håret växa på figurens eget huvud, och
`src/avatarhaircut.js` lägger det på skelettet (ett ritanrop per figur, högst 24 frisyrer i minnet, glesare hår på telefoner). `AVATAR_HAIRCUTS` i
`src/config.js` listar 22 val under utseendekodens gamla frisyrsiffra. Den första i varje lista är vad siffran ensam betyder (Kort, Långt,
Knut, Lockigt), så äldre koder får Foundryhår utan att ändras. Resten är `look.haircut` 1–8 och ligger i hattens tagg:
`q = 100 + hatt + 5 · ålder + 55 · frisyr`. En äldre klient hoppar över en sådan tagg och ritar siffrans frisyr utan hatt och ålder.
Mössan (siffra 3) har kvar sitt eget hår. Hårlängden sträcker de frisyrer som har fritt hår; under hatt trycker Foundry ihop det
(`growHair`s `hat`; `hatRoom` i `avatarhaircut.js` mäter hattens rum på spelarens huvud). Foundry färgar det också, med grått och hårband (`hairDye`), och fördelar det på huvud och axlar (`hairHold`). Kroppens gamla hårskal finns kvar i geometrin för träffar och för figurer långt bort, men syns inte när det nya håret är på.
`tools/haircut3470.test.mjs` provar kod och hår, `tools/haircut3470browser.cjs` editorn på dator och telefon ([bilder](../verification/3470/README.md)).
Hår med bena faller från benan över tinningen och ramar in ansiktet, och långt hår ligger delvis framför axlarna (#3587, Foundry #373). Fallet, luggarna och knutarna ändras bara i Foundry.
`tools/haircut3587browser.cjs` ritar alla 21 frisyrer framifrån, snett och från sidan ([bilder](../verification/3587/README.md)).

**Skägg och ögonbryn (#3470, #3518)** är Foundrys: `growBristles` i `hair.js` låter dem växa strå för strå på ansiktets egna trianglar, färgar dem,
gråar hela strån och skuggar huden under. `src/avatarwhiskers.js` innehåller bara spelarens val och kopplingen. `whiskerPlaces` i `avatarhead.js`
är mallen med ögon och mun, så varje ansikte får samma strån. Stråna läggs i ansiktets egen mesh: inget extra ritanrop, och de följer
munnen. Datorn får varje strå (helskägget 21 000 trianglar, mot 7 000 före #3518), telefonen knippen om åtta i skägget men varje strå i brynen. Ett huvud med helskägg tar omkring sju gånger så lång tid att bygga som förut.
Kvinnors bryn är smalare, som på Foundrys hela figur. Kroppens gamla skäggskal ritas bara på avstånd. Unreal får samma skägg som egna delar
([Unreal](unreal.md), "Beards and brows"). Stubb ritas i huden som förut. Bockskägg är `beardCut` 3. Skäggets egen färg ligger i `x`-taggens
hundratal (`HAIR`-index + 1), som äldre klienter hoppar över. En figur med allt på en gång tappar i rummet först `d`, som bara äldre
klienter behöver, och sist skäggfärgen.

**Det gamla ansiktet ritas aldrig (#3478).** Foundryhuvudet läses in efter kroppen. Tills det sitter på är figuren tom
(`avatar.headless()` i `olofportrait.js`), och editorn behåller sin förra bild. Går huvudet inte att läsa in visas kroppens eget huvud.
Kropp och kläder är spelets egna tills Foundrys hela människa kan användas (#3440).

**Barn eller Vuxen (#3489)** är första valet under Kropp. Barn är 100–159 cm, Vuxen 145–200 cm (`heightRange`), och nya val börjar på
130 och 170 cm (`KIND_HEIGHT`, *guess*). Ett barn har varken ålder, gråa hår eller ansiktshår (`YOUNG`, `data-adult-only` i `index.html`);
det den vuxna hade kommer tillbaka när man väljer Vuxen igen (`chooseKind`), och Slumpa behåller valet. Koden är som förut utom för en
vuxen under 160 cm: då ligger märket `s8` sist (`look.adult`). `isChildLook` läser det bara från 145 cm, så ett litet barn kan inte
kallas vuxen. Äldre koder och klienter räknar som förut på längden. Olofs porträttmärke `s9` ersätter `s8` i rummet, så en
kort Olof med porträttet räknas där på längden. Proportionerna följer fortfarande bara längden (`avatarProportions`): en kort vuxen har ett
något stort huvud tills Foundrys barn- och vuxenmodeller finns (realism-foundry-3d#172, #3440).
`tools/avatarkind3489.test.mjs` provar regeln, `tools/avatareditor3424browser.cjs` valet i editorn ([bilder](../verification/3489/README.md)).

Editorn fyller hela skärmen (#3424): figuren till vänster och valen till höger, i stående läge figuren överst.
Kategorierna och knapparna längst ned ligger alltid framme; bara valen rullar. Alla mått finns i CSS under
`#avatar-customizer` i `index.html`, även för liggande och stående telefon.

`AVATAR_EDITOR` i `src/config.js` anger vyerna i meter av figuren, vilken vy varje kategori börjar i och vilken vy
varje ändrat fält flyttar till. Närbilden är 0,35 m hög, så huvudet fyller omkring två tredjedelar och hatt eller knut
får plats. Hår och ansikte visar huvudet, skor visar fötterna, halsband bysten, ring och klocka rätt hand vänd
mot tittaren, resten hela kroppen. Väljer spelaren själv Hela eller Närbild gäller det tills nästa kategori väljs.
Figuren vrids genom att dra på den eller med reglaget.

**Ångra** (även Ctrl+Z) tar tillbaka högst 50 steg, också efter Slumpa och Återställ. Ett drag i ett reglage är ett steg.
Historiken börjar om varje gång editorn öppnas.

`avatarpreview.js` laddas först när dialogen öppnas och ritar den riktiga `Avatar` med samma geometri, material,
huvudform och proportioner som spegelbilden. `resize` och `show` används av editorn: bildytan är lika stor som sin plats på
skärmen (pixeltäthet högst 2, högst 1,6 miljoner bildpunkter), och figuren byggs bara om när utseendet ändras, inte när
den vrids eller vyn byts. `draw` har kvar sitt fasta utsnitt på 220×310 för listornas porträtt och provsidorna.
Den ritas bara vid ändringar, högst en gång per bildruta. Stängning frigör avataren,
renderaren och dess kontext. Inga ljus eller renderinställningar i världen ändras.

`tools/avatareditor3424browser.cjs` provar utsnitt, vyer, vridning, Ångra och att allt får plats på dator, telefon
och de minsta skärmarna i båda riktningarna ([bilder](../verification/3424/README.md)).
`tools/avatarcustomizertest.mjs` kontrollerar koder och bakåtkompatibilitet.
`tools/avatarcustomizer1994browser.cjs` ersätter den gamla handskrivna DOM-mocken
med produktens riktiga HTML, huvudappens spegelval och riktiga bildpunkter.
Se [kontroller, före-/resultatbilder och begränsningar](../verification/1994/README.md).
Detta är personligt avatarinnehåll/gameplay och förs inte till den publika versionen.

## Ansikten i spegeln (#2218, #3401, #3421)

Under **Ansikte** väljer spelaren mellan den neutrala formen och åtta andra huvudformer.
**Slumpa nytt ansikte** väljer bland alla tillgängliga alternativ utom det aktuella.
Kläder, längd, kroppsbyggnad, hals och tillbehör följer med vid bytet.

Spelare med ”olof” någonstans i namnet får även välja Olofs porträtt. Det är deras standard
och används vid återställning. Regeln skiljer inte på stora och små bokstäver. Olofsson räknas,
Ólof gör det inte. Med porträttet valt styr `keepOlofFace` hår, skägg, hud, ålder, kön, smink
och ansiktsdrag. När spelaren väljer en vanlig form blir reglagen för de dragen tillgängliga igen.

`src/olofname.js` sparar en vanlig form i `lunden.avatar` som förut. Om en spelare med Olof i namnet
väljer en sådan form sparar spegeln dessutom namn och kod i profilens `lunden.avatar.faceChoice`.
När de stämmer med sparningen använder `sessionStartLook` spelarens val även efter omstart.
Val av porträtt eller återställning tar bort undantaget och ger säsongens Olof vid nästa start.
På nätet markerar `s9` i `encodeAvatarWireLook` ett valt porträtt. Mottagaren kontrollerar namnet.

`src/olofportrait.js` (#3324) läser porträttet från Untappdbolagets bar första gången figuren ritas. Modellen sitter på
Foundrys kropp: `wearHead` i `src/avatarhuman.js` sätter porträttets ögon där personens satt och låter Foundrys `host-head.js` ta bort
personens huvud och föra ihop halsarna (#3563). `MEET` säger var de möts och hur hudfärgerna går över i varandra, `TINT` färgar all bar hud.
Huvudets data delas av alla Olof på grafikkortet, så `dispose` får inte släppa den. Provet är `tools/olofneck3563browser.cjs`. En hatt provas ut på hans eget huvud med Foundrys `hat` (#3565): håret trycks in under den, och partyhatten sitter bakom luggen. `sew` syr ihop skarven
i bakhuvudet under provningen, annars ser den ut som ett hål. Provet är `tools/olofhat3565browser.cjs`. Figuren byggs då i delar (13–16 ritanrop). Blinkning, blick och mun styrs per figur. Mobilen använder en mindre modell. Se
[modellens ursprung](../../models/ATTRIBUTION.md#olofs-porträtt) och [bilderna](../verification/3324/).
Testerna finns i `tools/olofnametest.mjs`, `tools/olofportrait3324browser.cjs`, `tools/oloface3401browser.cjs` och `tools/olofname2218browser.cjs`.
Personligt innehåll, förs inte till den publika versionen.

## Foundrys gemensamma figur (#3440)

Spelarna ritas med Foundrys `human()` och `child()` (standard sedan v0.26.0). `?figur=lokal` ritar den lokala figuren för alla och hämtar inget
extra. Provsidorna i `tools/` och Node-proven använder den lokala figuren om de inte själva sätter `PEOPLE.on`.

- `src/avatarhumanlook.js` `humanRecipe(look)` översätter figurkoden till Foundrys val. `gaps` namnger allt som släppet inte kan visa. Har
  utseendet en enda lucka (sedan v0.29.0 bara ungdomar över 185 cm och färger utanför paletten) används den lokala figuren hel, så ingen förlorar ett val. Lägg inte till en ersättning här: lös luckan i Foundry.
- `src/avatarhuman.js` bygger personen i bitar om 5 ms (en i taget) och fäster den på `avatar.object`. Lundens skelett är kvar som det som
  poseras. `Follower` lämnar bara över var höfter, handleder och fotleder är och hur varje del är vriden. Foundrys `followPose` (#3519)
  räknar ut ryggrad, armar, ben och fingrar. Bäckenet följer med när bålen lutar eller ligger ned, och liggande eller simmande ben behåller
  knäets böjning (`foot.free`). `avatar.handFree` [V, H] (src/avatar.js `updateGrip`) är 1 för en tom hand, som håller sig utanför kläderna
  och vilar platt på låret, och 0 för en hand som håller i något och därför stannar exakt där spelet satte den.
  Sätt `avatar.handsOn` för en pose som håller i något utan `hands`, som cykelstyret, gymmet och ratten. Räkna inte ut leder här:
  ändra i Foundry. `poseOlof` anropar `avatar.human.sync()` sist.
- Den lokala figuren ligger kvar osynlig för träffar. Den ritas bara här (`AvatarHuman.worn` och `drawn`, #3542):
  - Spindelmannendräkten: dräktens bild är ritad för den lokala kroppens form, och Foundry har ingen heltäckande dräkt med huva.
  - Ungdomar över 185 cm: Foundrys `child` slutar där. Redigeraren släpper inte fram dem (ett barn blir högst 159 cm), så de finns bara i äldre koder.
  - Vår egen kropp i sängen: personens lår är tjockare och kommer upp genom täcket (`inBed`).
  - Telefonen i handen, och allt medan personen byggs i förstaperson eller om bygget misslyckas.
- Vår egen kropp i förstaperson är samma person som i spegeln (#3542), så kläderna stämmer. `markSelf` märker varje punkt med hur mycket den hör till huvudet,
  armarna och bålen. `SELF_CLIP` i `src/avatarselfview.js` klipper bort huvud och armar, och på en sits även bålen, som annars täcker knäna. Hår, ögon
  och glasögon ritas inte alls (`userData.ownBody`).
- Tränade armar (`setPump`) är Foundrys `humanArms` på den färdiga figuren, med ärmarna (#3542).
- Redigeraren och den egna spegelbilden får full detalj på dator (`closeUp`). Andra spelare får där mellannivån i ett nät (24 000 trianglar),
  och alla på telefon får låg detalj i ett nät (7 000).
- Smink är bara för vuxna: fälten göms för barn (`data-adult-only`), och `child()` har inga sådana val.
- Resten av Foundrys val (#3470) ligger i `look.extras`, 78 stycken i tabellen `EXTRAS` i `src/avatarextras.js`: figur, muskler, hud, skjorta, slips,
  kavaj, halsduk, strumpbyxor, skor, fler hattar, naglar med mera. Värdena är Foundrys egna, så `humanRecipe` lägger dem bara sist. I koden är de
  en svans `_` med två tecken per val, i rummet fältet `ay`. Äldre klienter läser resten av utseendet. Ett val som saknar sitt villkor
  (slips utan skjorta) sparas men bärs inte. Lägg nya val sist i tabellen och ändra aldrig en bokstav eller ordningen på värden.
  **Färger och mönster (#3574):** varje plagg har Foundrys 32 färger, de tygmönster Foundry har för plagget och en egen andra färg. Val efter de
  51 första skrivs med fyra tecken, `z` + eget tecken + `I` + värde, och hoppas över av äldre klienter. `chooseExtra` i `src/avatarwear.js` lägger
  närmaste av utseendets egna färger och mönster under det nya, så en äldre klient visar något likt. `topColour`, `bottomColour` och
  `shoeColour` där ger färgen som syns; läs aldrig `look.top` direkt för att rita. `src/avatarclothpicker.js` visar färgerna som rutor och
  mönstren som små bilder av Foundrys eget tyg (`clothPicture` i `src/avatarhuman.js`) i plaggets färger.
  `src/avatarextrascontrols.js` ritar fälten intill det de hör till. Att ta av tröja eller byxor erbjuds inte.
  Launchern tar bort svansen innan Unreal får koden och sätter tillbaka den när utseendet sparas (#3530).
- Ljus, gatlampor, egenskugga, väta och avståndstoning läggs på Foundrys material av `light` och `patchDitherLod`.
- `bash tools/build-people.sh` bygger `src/foundry-people.js` ur de låsta filerna. Kontrollera med `--check`.

Prov: `tools/avatarhuman3542browser.cjs` (egen kropp, sittande och tränade armar, före och efter), `tools/avatarhuman3440.test.mjs` (val, luckor, händer, fötter, ansikte), `tools/avatarhuman3440browser.cjs` (poser och kostnad) och
`tools/avatarhuman3440game.cjs` (medspelare, spegel, redigerare). De extra valen: `tools/avatarextras3470.test.mjs` och
`tools/avatarextras3470browser.cjs` ([bilder](../verification/3470/README.md), [färger och mönster](../verification/3574/README.md)). Bilder och mått: [verifiering](../verification/3440/figur.md).

## Spelarnas ansikten (#3396–3398)

Övriga spelare använder ett [gemensamt grundhuvud](../../models/ATTRIBUTION.md#gemensamma-avatarhuvuden).
`src/avatarhead.js` blandar former efter ålder, kroppsbyggnad, figur och spegelns reglage. Hudton påverkar aldrig
formen. [Huddetaljer från åtta källor](../verification/3397/) läggs ovanpå den valda hudtonen. Rörelser och
infästning går genom `src/olofportrait.js`. Första visningen hämtar huvud och hud. Lågminnesläget använder mindre filer.
`src/avatarheadfit.js` mäter avståndet från den gamla skallen till hår och skägg och överför det till det nya huvudet.
Den gamla geometrin behövs för träffytor, spindeldräkten och som reserv under laddning. Ögonhöjden är oförändrad.
Samma figur visas i spegeln, för medspelare och i spelarporträtten. Kort och topplistor delar en tillfällig 3D-visning
och använder 2D-bilden medan de väntar eller om WebGL saknas.

Nya spelare får ansikte och drag från namnet. I spegeln finns **Ansikte** under **Huvudform**.
`w` bär huvudbredden i entalet och ansiktet i tiotalet. Äldre utseenden behåller sina reglage med ansikte 0.
En äldre klient hoppar över ett kombinerat `w`. Överstiger tilläggen rummets 60 tecken, packar `compactLookExt`
också tre grupper av reglage och två tillbehörspar. Äldre klienter kan då hoppa över även dessa grupper.
Se [grundform och rörelser](../verification/3396/) och [inpassning, spegel och mätningar](../verification/3398/).
Windowsversionen följs upp i #3399. Den publika promenaden har inga spelare eller spegelval.

## Olofs längd och ålder (#2233)

`olofLook()` ger längden 186 cm (`OLOF.look.height`, hela cm som speglens reglage) och ett åldersteg (`age`, `AVATAR_AGE`, #2155)
som räknas fram från födelsedatumet `OLOF.born` (1983-01-06). Gäller bilens Olof (när han byggs) och namnspelare (varje sessionsstart,
#2218); ingen ny trådformatsfält. Datumet är den verkliga lokala (`new Date()`), inte spelklockan: den simulerar bara klockslag och
vald månad, inte år, så den kan inte åldra honom. Det lämnar aldrig webbläsaren. Omräkning år → steg (*guess*, `OLOF.ageMap`):
steg 0 till och med 25 år, sedan ett steg per 5 år (26–30 → 1, 31–35 → 2 …), tak vid sista steget (71+); 43–45 år ger steg 4.
`ageInYears` räknar hela år (födelsedagen räknas), `ageStepFromYears` mappar (båda i `src/config.js`). Test:
`tools/olofage2233test.mjs`; bilder: `tools/olofage2233browser.cjs` ([bilder](https://github.com/solwation/lunden-3d-apartment/tree/74f4743e95421447ff334f39b1065d896140a51b/docs/verification/2233)). Personligt, förs inte till den publika versionen.

**Sätet ställs efter längden (#2265).** Figuren skalas med längden, så `OLOF.car` `seat`, `wheel` och `pedals` (inställda för
175 cm) är fasta platser i bilen: `drivingPose` delar dem med skalan, och `driverFit(cm)` (`src/olof.js`, ren) ställer sätet med
`OLOF.car.fit`. Hjässan (skallens topp, `PVP_RIFLE_HEAD.skull`, plus kort hår) ska vid den mest framåtlutade posen (inbromsning,
`OLOF_DRIVE.maxLean`) ligga `headroom` under takets insida `roof` (1,42 m, uppmätt på GLB-modellens `Body_roof` med en stråle uppåt).
Behovet tas först genom att sänka sätet (högst `maxDrop`), resten genom att luta ryggstödet bakåt (högst `maxRecline`). Sedan glider
sätet (högst `maxSlide` åt något håll) tills axel–ratt-avståndet är samma andel av armen som i 175 cm-posen. För 186 cm blir det
8 cm lägre, 0,16 rad mer bakåtlutad och 3,5 cm framåt; huvudet nickar lika mycket framåt så att blicken är som förut. Värdena är *guess*.
Spelare i passagerarsätet (vilopose) får en egen anpassning, se "Seated under the car's roof (#2269)". Test: `tools/olofroof2265test.mjs`. Mätning och
bilder: `tools/olofroof2265browser.cjs` ([bilder](https://github.com/solwation/lunden-3d-apartment/tree/74f4743e95421447ff334f39b1065d896140a51b/docs/verification/2265)). Personligt, förs inte till den publika versionen.

Pilotsolglasögonen (#2234) finns i spegelns Tillbehör. De använder glasögontaggens lediga värde 4.
En äldre avkodare som bara känner till 0–3 hoppar över den taggen. Övriga taggar läses som tidigare.
Spelets kalendermånad styr Olofs glasögon. Juni–augusti ger pilotsolglasögon i bilen och när en
Olof-spelare börjar sin session. Föraren följer också månadsbyten under besöket. Spelarens eget
spegelval gäller som vanligt till nästa sessionsstart. Bågar och mörka glas sitter i huvudets
befintliga geometri och delar avatarens material och miljöreflektion.

## Module and test map

```text
src/interactionoutline.js  subtle target-only material brightness, normal depth testing, no edge geometry (#531)
src/compass.js         camera-relative geographic compass; shares DAY.planNorth calibration (#528)
src/hudicons.js        shared neutral SVG icons, pressed states and accessible labels (#525); `[data-help-icon]` spans in the touch help get the same SVGs (#1612: no Unicode 12 🧎 there); `setLabelIcon` gives the remote/cinema 10 s seek buttons (`[data-remote-seek]`, `[data-cinema-seek]`) rewind/forward SVGs beside their label, keeping their aria-label (#1616)
src/hudicons.css       neutral mobile/desktop button surfaces, focus states and no-blur fallback (#525)
index.html             page shell, HUD, start overlay, import map (three from jsDelivr, pinned)
src/player.js          WASD/arrow/joystick movement, circle-vs-segment collision, step-up, gravity; outdoors the terrain (`groundY`, #256);
                       #1943 swimming: on foot in Höje å `swimCheck` starts `Player.swim` and `swimStep` replaces the walking step (the same
                       keyboard / touch input: stroke at `SWIM.speed` + the current downstream, no jump / sprint / crouch speed, the eye at the
                       surface, a bank in reach = helped up, else the old rescue as last resort); rules in src/swim.js, details in
                       [environment](environment.md) "Swimming in Höje å". #1944: crouch held in the water dives (`player.swim.dive`, `.depth`, `player.diving`; "Diving in Höje å")
src/sharkattack.js     #1947 the shark that bites swimmers, pure rules (`attackStep`); src/sharkhunt.js = the real river + drawing hand-off; see
                       animals-audio.md "The shark bites swimmers"; `SHARK.attack` in config.js; src/sharkattack.test.mjs
src/swim.js            #1943 the pure swimming rules (no three.js): `currentDir` / `current` (the river's flow at a `riverAt` frame, downstream along
                       the centre line), `swimVelocity`, `exitDecision`, `swimEye`, #1944 `diveMax` / `diveStep` / `isDiving`; `SWIM` in config.js; src/swim.test.mjs
src/divelook.js        #1944 the view under the river's surface: the scene fog pulled in and tinted + one DOM wash, while a swimmer's camera is under the water line
src/diveair.js         #1949 the air while diving (`DiveAir`, main.js `diveAir`, updated after the player): the HUD meter `#air` (top middle, only under water and
                       until the air is back), the suffocation warning (red meter, camera shake, one DOM vignette), bubbles / heartbeat / gasp / muffling,
                       `onDrown` = a death through `Fall`; rules in swim.js (`upstreamPart`, `airRate`, `airStep`, `airWarning`), `SWIM.air`; see
                       [environment](environment.md) "Air while diving"
                       the jump (#636): Space / the touch #jump-btn (always on touch, suit or not) = a *press* (`spaceDown` / `jumpPress`) off
                       anything you stand on (in the river the same press is a swim stroke, #1951: environment.md), not with the jetpack, not in the stairwell / lift (`inCore`), only with room to stand; `PLAYER.jump`
                       m/s (#696: ~0.7 m, *guess*: just over a seat's ~0.45 m, not onto anything taller) or with the suit `SPIDER.jump` (2.5 m); `ceilingAt(x, z, y)` stops the head under the room's
                       ceiling (RH, `SOFFITS`, the stair's underside, a visited flat's levels, the garage's, outdoors roofs.js `above`) so
                       nobody jumps through the building; a collision segment with a fifth number (its top y: the boxwood hedge,
                       streetlife.js; since #693 also a sofa / armchair / ottoman footprint and the courtyard benches' seats) stops holding
                       once the feet are within `PLAYER.hurdle` of it (`pushOut` skips it by the live feet height, so you can walk about on
                       top too; `unstick` does not count standing on one as being stuck); a footprint polygon with a `top` (furniture.js /
                       rearrange.js `refresh` from `STAND_ON[type]`, courtyard.js `solid(…, SEAT_Y)`) is a platform in `world.platforms`
                       (world.js `setFurniture`, AABB + polygon) that `groundAt` offers as floor for feet already within `hurdle` of its top
                       (the jump snaps up onto it, standing is stable, walking off falls with ordinary gravity, a high drop onto it hurts via
                       fall.js; you cannot climb it by walking: the step stays held below `top − hurdle`; tools/jumpontest.html); the fall of a plain jump counts from where it left the ground (no thud, `fall.jump` / `low`) and
                       `restY()` is what a reload record keeps mid-jump (resume.js refuses a record in the air);
                       `isFree` / `obstacles` / `nearestFree` / `unstick` (#314, see Input notes); up on the roofs (#360): `aloft`
                       (outdoors > ROOFS.aloft m over the ground, over our flat above UNIT_TOP − 0.3) = `outdoors`, level 0, the
                       roofs' walls instead of a level's segments, no obstacles; `groundAt` takes the highest roof ≤ feet + stepUp
src/fall.js            falling (#361, FALL): player.js keeps `fall` (the highest feet since leaving the ground + the deepest free gap
                       under them) and calls `onLand(drop, gap)`; only a gap at least FALL.free counts (the stair's risers, the ramp never).
                       Over FALL.hurt (3 m) without the suit: request shared Combat damage; only a confirmed result calls the
                       existing fall penalty + stats once. A survivor gets sfx.landing/ouch, red and a jolt in place, can walk,
                       and never blacks out or invokes onWake. A confirmed death alone runs red/black/hold/wake/fade; the shared
                       checked outdoor respawn keeps the home intact and retains existing onWake hooks (jetpack home).
                       FALL.soft: a soft thud/knee-bend, including every suit landing. Off a roof/jetpack edge uses the real
                       drop (jetpack: landing speed v² / 2g); `&fall=h` drops from h m. No life counter or recovery timer in Fall.
src/jetpack.js         (#1250: `JETPACK.ceiling` 320 m *guess*, above the cloud deck of graphics.md; one tank of heat takes you to ~230 m)
                       (#1282: thin air, `JETPACK.thin` + `jetThin(h)` in config, *guess*: climb cap ×3, flying speed ×2.5, gravity ×0.6 between 10 and 200 m over the ground, smoothstep; ground to above the clouds 37.7 s -> 21.6 s, measured in tools/jetpacktest.html)
                       the jetpack (#359, JETPACK): our own unbranded pack (one vertex-coloured mesh) on the east wall of the portik's small room
                       (#520: `JETPACK.hook`, `face: -1`, `floor: 0`) under the yellow sign
                       "Låna Jetpack på eget ansvar. Se upp för fiskmåsar." (`sign`); E puts it on (hands free; outdoors and in the
                       garage — under the garage / stairwell / portik's ceiling no thrust, "Inte inomhus", walking back in keeps it on, #441),
                       `player.jet` = it: Space / ⬆ (#jet-up) thrust, C / Ctrl / ⬇ down faster, WASD / the stick steer at `speed` with
                       inertia (`player.flying`, `player.jv`), no thrust = falling; `ceiling`, OUTDOOR's edge and the roofs' walls
                       hold (+ `roofs.blocks` / `above`: a roof edge or canopy in the way of the body); the landing hurts by the speed
                       it came down at (v² / 2g as the drop, fall.js); heat (#jetpack bar, `heat`) cuts the thrust when full.
                       E with nothing else (`dropTarget`, touch: "Ta av dig jetpacken", outdoors only) stands it down in front of you;
                       #1783: walking in (the flat, a visited flat, the playroom: `!player.outdoors`) keeps it on, but `lift` gives 0
                       there (no flame/roar/heat, player.js keeps the walking physics: `jet` only outdoors, `jetOn` still blocks the jump),
                       #jet-up/#jet-down hidden while `inside`, `onIndoors` badge "Här inne går det inte att flyga" once per entry
                       (*guess*), `jp` never 2 indoors; put on / stood down outdoors only (*guess*), keep.js `worn` restores it
                       indoors too (`putOn(true)`); out again it flies at once; F / waking after a fall (`fall.onWake`) send it home; keep.js
                       part `jetpack`; flames (rig on your back) + smoke (one Points) + #jet-glow + sfx.jetRoar; stats `flights`
                       (SCORE.first: the first take-off); `&jetpack` = on from the start (tools/jetpacktest.html)
src/deathscene.js      (#3476: dying, `DEATH`) `DeathScene`: the own figure collapses where it stands (`deadPose` = the onlookers' knockPose that
                       ends stretched out), away from the shooter or the way one looks, with room for the body (`fallHeading`); from the air
                       (jetpack, suit) down to the ground first. The camera goes one turn round it, nearer and more from above where a wall
                       is close (`orbitReach`); reduced motion: one still picture. main.js `fall.onDeath` starts it, for a fight (`combat.onDie`),
                       a fall and the last life of a crash (the body lies there already); `Fall.lead` waits, then `DEATH.fade` s to black
                       without the red, and the move is in the dark (`Fall.wake`; a fight's own `cause.wake` keeps what one wears and holds,
                       #665). In the water (shark, out of air) the ordinary red cover. Everything runs on frame time, never on the network:
                       a lost connection or a hidden window only pauses it. No weapon, use or walking while `fall.active`; the room gets `cr`
                       (as in a crash) and no weapon, so nobody can be hit, and the others see the body lie until it is gone.
                       Tests: `node --test src/deathscene.test.mjs`, `tools/deathscene3476browser.cjs`
src/flightcamera.js    (#3475: the flight in the third person, `JETPACK.view`) `FlightCamera`: over `from` m up with the jetpack the picture
                       slides `ease` s out to behind, right of and over the eye, turned so that the cross stays on what the eye looks at `aim` m
                       ahead. main.js moves the camera only while drawing (`apply` / `restore` in frame()): aiming, movement and what
                       the others see keep the eye. main.js `flightView` says where the camera may be (ground, roofs, walls, crowns);
                       it comes nearer, and under `near` m the ordinary view is back. Reduced motion: no sliding. Our own figure
                       (ghosts.showSelf, with the pack and flames the others see) shows meanwhile, without the first-person flames and glow
                       (`jetpack.seen`). Test: `node --test src/flightcamera.test.mjs`
src/spidersuit.js      the Spider-Man suit (#597, SPIDER, all values *guess*): our own drawing (red top with web lines + a small spider,
                       blue under it, no licensed artwork) folded in the second drawer of Kian & Tuva's MALM (furniture.js names
                       that drawer box 'spidersuit-drawer'; its pick box only answers with the drawer open). E puts it on anywhere
                       (the jetpack's flow: `dropTarget` "Ta av dig dräkten" lays it folded in front of you, keep.js part
                       `spidersuit`, F home to the drawer); hand.js `suitHands` = red gloves, blue sleeve. `player.suit` = it:
                       outdoors only (`player.canClimb`: not in the flat, the garage, the stairwell, nor flying the jetpack), walking
                       or falling into a wall whose push-back faces you, with a roofs.js surface ≥ `minWall` over the feet behind it
                       (`roofAhead`), holds you on it (`player.climb` = the wall's normal); W / S (the stick) up / down at `climb`,
                       A / D sideways at `side` (stops at the building's side), Space lets go (a normal fall), down at its foot you
                       stand; a roof surface behind the wall within `reach` of the feet is pulled over onto. Webs: a click with
                       nothing in focus and empty hands (`click` → 'web') or the touch 🕸 (#web-btn) raycasts the drawn scene up to
                       `web.range`; a strand (one Line) flies out at `web.speed`, a splat (one plane) sticks on the hit face for
                       `web.life` s, at most `web.max`; sfx.thwip. `&spidersuit` = on from the start (tools/spidersuittest.html)
                       #891: actual `suit.worn` is the optional `sp:true` in the existing Ghosts state. Avatar.setSuit overlays the existing red/blue
                       colours and own folded-suit canvas artwork on the original skinned figure: red mask/white eyes, chest spider/webs, gloves/boots.
                       #1241: Spider-Man mask improved with classic expressive white lenses with black frames, radial webbing from the nose bridge,
                       skull bounding box projection fix, and collapsing hair, beard, ears, and facial features under the cowl.
                       The base look/colour attribute, skeleton, head silhouette, crouch and held props are untouched; removal restores the existing
                       solid/outline appearance. A suited unarmed figure is visually solid, while Ghost.solid/HP/combat eligibility keeps its armed rule.
                       The same temporary outfit appears in the local mirror; powers/fall/combat mechanics do not change.
                       #1799: legs off the ground. main.js state sends `am` (1 flying: `player.flying` or flung off a strand, 2 `player.swing`,
                       3 `player.climb`; the Worker's cleanState forwards only 1/2/3, older clients send none and walk as before). Ghost.animate
                       passes it with the velocity in the figure's frame to `Avatar.update({ air, airV })`: no gait; fly/swing legs hang almost
                       straight and trail back/against the movement (Superman), climbing is a ladder (feet to the wall, knees out, one foot up
                       at a time on a phase paced by the climbing speed, still when still). Each pose blends in/out (`AVATAR_AIR`, *guess*);
                       the mirror image uses the same path. Test: `tools/ghostairposetest.cjs BASE OUT [OLD_BASE]` (tools/ghostairpose.html).
                       #2003: walk and run (`AVATAR_GAIT`, `walkGait` in avatar.js). The leg cycle's phase follows the distance walked; each foot has an
                       explicit stance (planted, under the body at exactly the ground speed, heel strike to toe-off angle via `poseOlof`'s `pitch`) and
                       swing (Hermite arc, touch-down moving back at body speed). Stride/cadence by speed table (≈ 2.3 / 2.9 / 3.3 footfalls/s at 1.6 / 3.2 / 4.8 m/s),
                       stance duty < 0.5 when running (a flight phase), the hips sink as far as the legs' reach needs, arms swing against the legs
                       (elbows bent and lifted when running). `Ghost.animate` passes the travel direction (`gaitDir`, figure frame) so backing up and strafing step that way.
                       `avatar.gaitInfo` / `avatar.footfalls` expose the contact phase (per-foot `contact`, `stance` 0 … 1, `lastFoot`, `footfall` this frame) for
                       #2004 (start / stop / turn) and the footstep sounds. Crouch walking shortens the stride by `AVATAR_CROUCH.step`. Sideways (#2006) is a carioca: both feet share one narrow lane (`sideWidth`) and cross, the swing foot passing `sideCross` in front of
                       the planted one, so the planted foot travels at ground speed (slip ≤ 0.16 m/s up to 4.8 m/s; `sideMax` is the ankles' reach, `sideShrink` 0.25 → cadence ≈ 1.3 × forward). Limits: no terrain IK. Tests: `tools/avatargaittest.mjs`, `tools/ghostgaittest.cjs`.
                       #2004: `avatarmotion.js` retains the delivered steady gait, with ground-frame foot anchors during take-off,
                       sequential landing/settling steps and small turn-in-place adjustments. `Ghost.animate` derives ground motion from
                       its already rendered root; there is no new network field, root/input easing or collider change. Idle hips shift
                       gently over planted feet, and visual crouch follows with a bounded time constant. `poseOlof` optionally collects
                       pose targets so the Ghost pose chain resolves one final IK pose. Standing/seated transitions reframe the last
                       visible targets into the destination root frame before blending; explicit gym/bike/lie/long-sit poses retain
                       authority and standing hand overrides remain immediate. Teleports, large heading discontinuities and long
                       drawing gaps discard cached motion. Assumptions live in `AVATAR_MOTION`; no cloth collision (terrain: #2015 below).
                       [Actual own/remote sequence, contacts, exact hand comparisons and local warm cost](../verification/2004/README.md).
                       #2015: feet on stairs and slopes (`src/avatarfootik.js`, `AVATAR_FOOT_IK`). After the gait has planned its flat-floor feet,
                       `footGround` adds the ground height under each foot from the same `ground(x, z, feetY)` hook (`Player.groundAt`, wired in
                       main.js into `Ghosts.ground`, also used by #2010's shadows; `Ghost.ground` carries it into `Avatar.update({ ground, floorY })`),
                       so own mirror image and other players alike; it is only an offset recomputed per frame, never fed back into the gait's or
                       `groundMotion`'s foot state. The world height under a foot is smoothed (a planted foot keeps its height when the root steps; a
                       swinging foot rises onto the next tread and clears the riser by also reading the toe's ground). #2208 bounds a contacting
                       foot's filtered height by the live ground: no upward filter lag into a newly reached tread; swing and descent still ease.
                       Foundry's `solveFeet` (#3428) samples five points from heel to toe. A continuous ramp tilts the sole. At an edge
                       `edge: 'ankle'` (#3519) keeps the foot on the ankle's own tread over a different majority level. Losing support under one ankle eases
                       that foot's height and pitch back to zero independently. The hips follow half the
                       feet's mean offset before the existing leg-reach clamp (now also applied when standing on uneven ground) lowers them to the
                       legs' reach; the two-bone leg IK is poseOlof's unchanged `ik`. The offset fades out when the root is more than
                       `fade` over the ground (jump, flight) and in every non-ground pose. Limits: the heights are what the player walks on. Hus A/B/C's
                       stair walking height is a ramp line through the tread tops (`CoreHouse.stairY`, +-9 cm from the drawn treads, so soles sit within
                       that of them), not stepped; the gait does not choose where feet land, so a toe may overhang a riser.
                       [Results](../verification/2015/README.md).
                       #2172: the stair gait (`src/avatarstairs.js`, `AVATAR_STAIRS`; no wire field). `Avatar.update` reads the ground slope along the heading
                       (`ground` ahead / behind the body, `slopeAlong`; a stair's ~0.5 against a ramp's ~0.1) and `stepStair` gives, smoothed and scaled by the walking speed:
                       a forward lean and a higher swing-foot clearance (knee lift) going up, shorter (`downShrink`, via walkGait's stride scale), slightly backward-leaning
                       and bent-kneed steps going down. The hand: stair builders register their rail axes (`registerRail`: corehouse.js Hus A/B/C, core.js Hus L, stairs.js the flat's
                       own stair and L1201's) and `railTarget` finds the rail point nearest to 0.3 m in front of the hips, within `reach` to the side and a height band over the
                       root (never another storey's rail); the hand on that side (a held hand keeps its grip) is mixed to it and its target slides along the rail.
                       Tests: `tools/avatarstairstest.mjs` (helpers), `tools/avatarstairs2172browser.cjs` (Ghost up/down A, B, C and the flat's stair, before/after;
                       [images](../verification/2172/)).
                       #600: with it on fall.js never hurts (a soft landing). Space / the touch jump button (#jump-btn, directly right of 🧎 in the #1089 thumb-arc touch cluster;
                       on touch always, #636) is a *press* (`player.spaceDown` / `jumpPress`): standing it jumps at `jump` m/s (indoors
                       too, the ceiling stops it, `player.ceilingAt`); without the suit it is the low jump `PLAYER.jump`; on a wall it
                       lets go. A strand that sticks outdoors calls `player.attach`:
                       `player.swing` pulls you at `swing.pull` towards the anchor under `swing.gravity` of gravity, the strand
                       reeled in at `reel` (at its length the outward speed goes = the swing), at most `speed`; the walls hold
                       you (up the anchor's own façade you slide on; another façade to climb = onto it). At `arrive` m from the
                       hands: onto the anchor's façade when it is one to climb (`climb`), else let go; Space / the jump button,
                       `max` s or `stall` s getting no closer let go, the speed carries on in the air (`player.fling`, `fling`
                       drag) until the landing, and flung into a façade holds you on it. The strand stays taut while you swing.
                       #2140: the ordinary jump on figures (`src/avatarjump.js`, `AVATAR_JUMP`; no wire field). `Ghost.animate` passes `jump` { vy, height over `Ghost.ground`, ahead, off }
                       into `Avatar.update`; `stepJump` (pure) gives a phase (ground / crouch / rise / fall / land) and the amounts: a crouch before take-off (a remote figure's
                       `aheadSample` reads the 200 ms delayed snapshots `lead` s on; the mirror image has none), legs tucked on the way up and stretched, one foot ahead, on the
                       way down, arms out for balance, flailing arms after a fall of more than `flail.fall` m, and hips that compress by the fall height on landing and spring back.
                       The gait, ground anchors, foot IK and idle are suspended while airborne (`jumpOn`); `off` (jetpack, flying/swinging/climbing, swimming, seated, dance, hug,
                       BIO reaction) gives no jump pose at all. First person: `Fall.land` dips the eye a little after an ordinary jump (`AVATAR_JUMP.cameraDip`). Tests:
                       `tools/avatarjumptest.mjs`; before/after frames: `tools/avatarjump.html` + `tools/avatarjumpbrowser.cjs` (evidence [`docs/verification/2140/`](https://github.com/solwation/lunden-3d-apartment/tree/f1373e6ee02316bae3b5d0b3608b0f279cb7ff11/docs/verification/2140)).
src/touch.js           on-screen joystick (left) + drag-to-look (right), multi-touch pointer events
src/touchlayout.js     own touch layout (#1090): pause-menu editor, per-device localStorage, offsets/scale/opacity/mirror, clamping
src/viewport.js        early CSS-surface observer: keeps canvas buffer/camera in sync through startup rotation (#567)
src/main.js            renderer, lights, input modes, door raycast prompt/button, loop (step)
                       shortButtonLabel uses exact target-owned verbs for structural fronts, seats, taps, wiping, speakers and generic placement (#502).
                       Touch buttons/choice rows shorten only known unambiguous actions; small item/package names, specific transfer destinations and blocked reasons remain.
                       Desktop prompts keep their full context. tools/actionlabeltest.html covers actual utensils/package/transfer buttons; opentest checks all front labels.
src/rearrange.js       furniture cheat (#465): § / Enter (#596; not from a focused field/button nor in rearrange mode) / >_ inside the touch score badge opens the console; either private input unlocks rearrangement through the shared synchronous verifier (#856).
                       buildFurniture exposes stable movable ids and separates framed pictures before per-frame merging.
                       E/click selects and confirms, R/turn rotates, X/cancel abandons the local preview. Rugs never
                       carry things above them; support surfaces identify carried furniture and local Holdables/life items.
                       #3521: the preview is never hidden while a piece is in hand. `src/ghostlines.js` (`GhostLines`) draws the model's edges,
                       white (`REARRANGE.good`) where it can stand and red (`bad`) where it cannot; the blocked text stays, so colour is not the only
                       sign. `edgesOf` takes edges bent more than 29° and open ones; a body without such edges (a rounded box, a cushion)
                       also gets its softer bends. Found once per geometry, at most `lines.budget` ms a frame, then merged to one
                       geometry drawn four times: faint through walls, a dark copy a pixel to either side (for white walls) and the colour.
                       The lines use MeshBasicMaterial like the fill, so a phone compiles no new program (#1586). On an invalid spot
                       `showInvalid` moves only the preview: same aim, grid, turn and rug lift, stopped at the wall ahead (`wallAhead`) or at the
                       reach; a wall piece keeps facing as on the wall it left, or 3 m ahead (`ahead`) towards the eye. `valid`, `candidate` and
                       `confirm` are unchanged, so a red piece cannot be placed. The brightness highlight is no longer put on the preview.
                       #3531: the floor or a top behind a wall or an opaque door leaf (`wallAhead`) is no valid place, so nothing lands out of sight. Tests: `node --test tools/ghostlines.test.mjs`,
                       `tools/ghostlines3521browser.cjs GAME OUT [pictures|draws|numbers]`.
                       #1563: the laptop uses a separate rearrangement target on Sovrum 4's vanity. After the 5 cm grid
                       and rotation, its base and open lid must fit the free top ahead of the mirror. The ordinary
                       narrow cup surface stays unchanged; the laptop also follows the vanity when it is moved.
                       Confirmed world poses update footprints, seat targets, surface heights, light anchors/washes, rug data
                       and Marks caches. Local cached authoritative layout is lunden.furniture.layout; unlock is a convenience.
                       GET/PUT /furniture uses DrawingRoom's serialized durable storage, revision-checked atomic batches;
                       conflicts cancel and pull the winning layout, previews never sync. Decorative mirrors (LINDBYN, both NISSEDAL, SKOGSGRÄNSEN, pineapple, vanity and closet) are independent
                       wall pieces with their reflectors; furniture builders expose wallMirrors, detached before layout restoration.
                       Bathroom mirrors/cabinets remain fixed. tools/rearrangemirrortest.html and tools/loosemirrorstest.html verify
                       independent movement, reflection, restoration, reload and fixed-mirror exclusion.
                       #1110: every mirror offers "byt utseende vid spegeln" (customizer.js `mirrorChoice`/`mirrorTarget`, kind
                       'mirror'): the hall wall's LINDBYN, both NISSEDAL (the entrance one via its night-light pick box: E still
                       switches the lamp, the mirror choice is row 2), SKOGSGRÄNSEN and pineapple (world.furnitureTargets, hidden with F); the
                       vanity, closet and bathroom LED/cabinet mirrors through their lamp/door options; each house's lift car
                       (liftpanel.js pick box, Hus A/B/C/L); and the visited flats' bathroom mirrors (standardinterior.js
                       `mirrorPick`, L1004/L1201; main.js `use` skips visitUse for them). The key cabinet has no glass.
                       #1141: the editor dialog (#avatar-customizer, CSS in index.html) is full-screen inside the safe area when
                       `max-height: 500px` or `max-width: 600px`: one-line header with a 44 px ✕, 44 px footer buttons, only
                       .customizer-controls scrolls; landscape puts the whole preview beside a grid of choice sections, portrait a
                       smaller preview above them. New controls (#1140) are added as further .customizer-section blocks. Desktop is unchanged.
                       #1201: the phone rotate overlay (#rotate) is hidden while #avatar-customizer is open (via :has and .avatar-customizer-open),
                       so the portrait layout is usable on phones without the rotate banner blocking the editor; closing returns the overlay.
                       #1136: the first section is a height slider (`#avatar-height`, whole cm within config.js `AVATAR_HEIGHT`, *guess*
                       100–200): it sets `look.height` (shown: the seed's own base × tall until chosen) and applies live. Avatar scales the
                       whole figure by `avatarProportions(cm).body` and a child's head bone by `.head` (larger below `adult` cm; one
                       SkinnedMesh still). main.js `setMyLook` sets `PLAYER.eye = avatarEyeHeight(look)` (settleEye eases the camera;
                       old looks keep 1.62). `tools/avatarheighttest.cjs GAME WORKER` (local `node cloudflare/dev.mjs PORT`): 120/165/195 cm
                       mirror image, a peer through the Worker and the eye height, plus old codes unchanged.
                       #1137: the body follows too. main.js `applyBody` copies config.js `avatarBody(look)` into PLAYER (`eye`,
                       `crouchEye`, `headroom` in today's adult proportions of the eye height; `radius` scaled within `AVATAR_BODY.radius`,
                       *guess*); `stepUp`/jump stay the adult's so stairs and kerbs work. `Rest.scale` lowers a seated eye
                       (`Rest.eyeAt`: sitEye shrinks with the body; lying keeps the head on the mattress) and remote-pose `restState`
                       seats a chosen-height figure by its body scale. `rifleBoxPose` scales the three shared head boxes by the body scale
                       and a child's head around `AVATAR_HEIGHT.pivot`, so hits, the body/head boundary, crouch and rest follow; no
                       chosen height = unchanged. Tests: `node --test tools/avatarbodytest.mjs` (body values, head boxes at 120/165/195 cm,
                       crouched/seated/lying) and `tools/avatarbodytest.cjs GAME` (real Player: eye/crouch, wall radius, the stair
                       standing and crouched, the sofa, a door at handle height and the coffee jar on the worktop).
                       #1138: face sections (customizer.js `addFaceSections`, built from config.js `EYES` / `AVATAR_SHAPE`): eye-colour swatches
                       and 0–8 sliders (middle = the plain face) for eye size/opening, head width/length/jaw, nose size/width, ears and brow
                       thickness/height; the 2D preview follows them and stays sticky on desktop. The look code keeps its digits (nine, or
                       twelve with #1136's height) and appends tagged fields `[a-z]` + 1–3 digits, only non-default ones (`c` eye colour,
                       `e o w l j n b r t y`; #2111: `c` also carries the optional skin variation in its eights); unknown tags are skipped. On the wire the digits stay `av` (older clients) and the rest goes as
                       `ax` (ghosts.js `avatarWire`; Worker `cleanAvatarExt` checks only the form, ≤ 60 chars, and only beside a valid `av`).
                       #1139: "Kroppsbyggnad" slider (index.html `#avatar-build`, config.js `AVATAR_BUILD`, `avatarBuildStep`/`avatarBuildWidth`):
                       steps 0–8 give a width 0.86 … 1 … 1.16; the seed's old build 0/1/2 is steps 2/4/6 (0.93/1/1.08 exact), so codes
                       without the field keep their step. A chosen step (`look.bodyBuild`) is the `k<step>` tag; the wire also sends the
                       nearest old `d` for older clients (no new wire field for #2141).
                       #3428 uses Foundry's `shapeVertex` at four trunk heights. Local base proportions and linear interpolation
                       between these points preserve the legacy profile and Windows morphs. See [measurements](../verification/3428/README.md).
                       #2141: the width is no longer an object scale (Avatar's object scale is the height alone). src/avatarbuild.js turns
                       its gain g = width − 1 and the gender into a body shape (config.js `AVATAR_BODY_SHAPE`, *guesses*): a vertex-shader
                       field on the bind pose before skinning (4 vec4 uniforms `uBodyX/Z/Bump/Limb`, weighted by the vertex's own skin
                       weights) scales the trunk sideways / in depth at hips, waist, chest and shoulders, adds a forward belly and bust bump
                       and thickens the upper arm, forearm, thigh and calf about their bone axes (the legs' front only `leg.front` of it);
                       head-, hand- and foot-weighted vertices never move (long hair and a necklace below the neck follow the trunk).
                       Joints: `spreadBones` moves the shoulder / thigh bones by `spread`, poseOlof's IK reads `fig.spread`, and the resting
                       hands' x follows `spread.hand` (Avatar.update's rest arms only; held hands, seats and grips land exactly). Gender adds
                       a small base shape at every build (narrower waist and rounder hips / broader chest and shoulders); the medium build's
                       joints and resting hands equal the old figure's, so tools/avatarshouldertest.mjs keeps its pinned numbers there.
                       The head boxes no longer follow the build (rifleBoxPose: x/z only × a chosen height's body scale; the Worker shares
                       config.js); the far LOD figure keeps the old width as `avatar.farWidth` (ghostfar.js). CPU raycasts (the rifle's
                       body contact) see the spread bones but not the shader offsets, as with #2108. No new triangles, draws or textures.
                       Tests: tools/avatarbuildtest.mjs (regions per build/gender, head/hands/feet fixed on the real geometry, old looks,
                       sit/crouch/standing proxies on the posed skeleton), tools/avatarbodytest.mjs (head boxes equal for every build);
                       before/after images: tools/avatarbuild2141browser.cjs → [docs/verification/2141](../verification/2141/).
                       #1156: TOPS[10] is Olof's burgundy hoodie (OLOF.colors.hoodie). Tops past 9 write a fallback digit (TOPS_DIGIT: 10 → red,
                       what older clients show) plus a `u<index>` tag; seeded looks still pick among the first ten (TOPS_SEEDED).
                       § / Meny opens clickable rearrangement controls with a free cursor; Esc exits the mode and cancels the preview,
                       including native pointer-unlock events. Touch keeps its input mode when leaving the menu.
                       The compact edit panel shows selection/placement steps, selected-only Rotate/Cancel, Menu and Done.
                       Reset controls sit in a collapsible menu section and retain both confirmations; Enter inside the console only submits the code.
                       #1601: the admin menu's Möblera button stands a seated player up and shows hidden furniture (F) before starting;
                       when the mode still cannot start (something held, a drawing open) the console stays open with the specific reason
                       from main.js `busy` (rearrange.js `enable`), since the mode's own status line is hidden while the mode is off.
                       rearrangetest and rearrangeuitest start the mode with tools/rearrangesetup.js; the admin login is tools/privatecodetest.cjs's (#3487).
                       tools/rearrangeuitest.html covers the touch badge hit area, § and Enter (opens in play; submits inside; ignored in other fields, focused buttons and rearrange mode), panel states, cancellation and menu scrolling.
                       Original-position reset (button / Home) asks for confirmation and uses the same atomic move; detached Thing supports and the fruit bowl follow
                       furniture, including layouts saved before #475.
                       Whole-layout reset also asks for confirmation, writes every registered home pose atomically, and rejects a changed global revision (#481).
                       tools/rearrangeresettest.html covers both confirmations, cancellation, followers and all-room reset.
                       Physical bounds ignore Ambilight; the TV targets support surfaces and follows the TV bench in the same saved batch, repairing legacy sunk TV poses on load (#478, tools/rearrangetvtest.html). Browser tests: tools/rearrangetest.html, tools/rearrangefollowtest.html;
                       #3548: what hangs on a wall is listed in `placePiece` (`picture`, furniture.js; the Unreal layout reads the same list): wall lamps and the Nest Mini too. Its origin lies on the wall, or `userData.wallOrigin` m below where it is held (#3550: hook rails and towel hooks, whose origin is on the floor since saved places count on it; they also hang level and with all their clothes above the floor). Check: `tools/hooks3550browser.cjs`.
                       #3529: every TV has both forms, `userData.mount` in furniture.js (`set(hung)` builds the other body the first time): aimed at a
                       wall it hangs there, level and without a foot; aimed at a top or the floor it stands on its foot. The pose says which, so the
                       shared layout has no field for it: `hangs()` = the origin within `REARRANGE.wallGap` of the parallel wall behind it (a foot needs
                       14 cm), and the home pose always gives the form in config.js. It is refused where the wall does not go on behind all of it
                       (window, doorway, corner). The Ambilight is laid on the wall behind (none within 0.5 m: no glow). A hung TV belongs to no bench (`groupFor`). A wall TV
                       saved on the floor before this is lowered onto its foot. Pictures: `tools/tvform3529browser.cjs GAME OUT`.
                       Pendants (#1106, src/pendants.js): `piece.place` moves them along their own room's ceiling (aim at the
                       ceiling or the floor below; walls, other rooms and the stair opening refused), Höj/Sänk, the wheel or
                       PgUp/PgDn change the height within LIGHTING.pendantMove (lowest point ≥ 1.4 m, *guess*); the pose's y is the
                       hanging part's height, so older layouts need no new field. tools/pendanttest.html.
                       Wine racks use wall placement with their detached bottles; SYMFONISK lamps/speakers use support surfaces like the TV (#482).
                       tools/rearrangeplacementtest.html verifies wall rotation, bottle followers, sill/table placement and reload.
                       #1569, #3508: Olof's desk has the two shapes Rakt and Hörn; they are chosen in Konfigurera (#3484) and saved as
                       the surface `variant`. #1582: each
                       `#rearrange-help` button has `data-key` shown as a CSS `::after` label, hidden under `body.touch`.
                       #1568: Sovrum 4's basketball holder (`ball.holder`, src/basket.js `basketHolderFrame`) is a wall piece (`picture: true`, id
                       `f-basketholder-1-0.2-0-0`, pushed to `world.furniture.movable` in src/main.js before `new Rearrange`, type `basketholder`) placed
                       like a poster: origin on the wall, local +z out. The ball's home is local to the holder (`homeParent`/`local`, `Basketball.goHome`
                       adds the model to the holder), so a ball at rest moves with it and "lägga tillbaka" lands at the new place. A ball out of the
                       holder (hand, flight, floor) stays where it is: Möblera om needs an empty hand (`busy()`), and the ball goes home to the holder's
                       new place on its next return. Default place above the daybed = the piece's home pose (restore/reset). Saved in the ordinary
                       `pieces` layout format (no migration). Ball/holder dimensions are unchanged (BASKET.ball); no new draw calls.
                       #1611: the ball's save key (src/keep.js `holdKey`) uses `keepPos`, fixed to the pre-#1568 world home (west wall above the
                       daybed), not the holder-local `local.pos`, so saves from before the movable holder still find the ball; the key is only an
                       identity, the saved place is a world position, so a moved holder does not change it.
                       tools/rearrangebaskettest.html: move, reload, take/put back at the new place, a hand-built pre-#1568 save and a new save
                       restoring the ball on the court, restore.
                       #1586 (phones, best guess without a physical device): with lowMemory, Möblera om shows no brightness highlight on the
                       aimed piece or the preview (main.js updateFocus). Those first-focus variants are not warmed (warmCompiler covers
                       ordinary interaction targets only), so a newly aimed piece could compile new shader programs mid-game, the work iOS
                       kills the page for (#669). The action button/prompt still name the target; desktop keeps the highlight. The preview's
                       own `ghostMat` shares a program the warmed scene already has (measured: 0 new on pick). tools/rearrangephonetest.cjs:
                       iPhone profile, touch taps on >_ and Möblera, 0 new programs while aiming/picking/following, desktop highlight unchanged.
                       The Christmas tree (#571) is an ordinary piece ('julgranen') while it stands; out of season it is hidden and
                       not selectable. Pieces it hides (`userData.seasonHidden`, src/christmas.js) are not selectable either and
                       keep their poses; `apply` reveals them while poses change, `refresh` skips them; tools/christmastest.html.
                       Worker tests: cloudflare/layout.test.mjs. Development: cloudflare/dev.mjs and ?cloud=http://localhost:8145.
src/statspanel.js      Tab holds the full-width statistics panel open. T toggles it, and so does Paus → Inställningar → Statistik (#3407), which gets the focus back; `#stats` therefore lies outside `#hud`, hidden while paused. Esc closes it.
src/measure.js         tape measure mode (Q / 📏), two surface clicks/taps, distance label
src/rest.js            sitting / lying down (REST): seat & bed spots from furniture userData.rest, look clamp
src/playroom.js        eight individual cinema seats use the same `restTarget` / E / touch / stand-up flow, with a clear walk-up aisle
src/thingshare.js      #1975 (part of #1964): the weapons and tools are shared between the players: what one holds is gone for the others, what
                       one puts down lies there for everybody and can be taken; protocol, ids and rules in storage.md ("Shared loose things")
src/inventoryhud.js    #1954: the inventory's HUD row (`#inventory`, DOM only): five boxes with the key (F1–F4, F6: F5 stays the browser's
                       reload), an icon for the thing on top and a count for stacked nuts; the hand's box highlighted; a click / tap
                       chooses. Shown while something is carried; on touch behind the 🎒 button (`#inventory-btn`), closed again by a
                       choice. main.js: `pickSlot(i)` (keys, boxes; a badge when a thing that cannot be carried is held or on the
                       bicycle), the wheel → `cycleSlot` (after the binoculars' zoom, the choice list, the note and the pendant
                       listeners; 140 ms apart), `inventoryTick()` + `inventoryHud.update()` every frame. tools/inventorytest.cjs
                       #1954, the inventory (in src/holdable.js, INVENTORY): `slots` (5) places, one of them the hand. `setHeld(item)`
                       moves a held thing that can be carried (`pocketable`: the classes in `POCKET` = weapons, flashlight, binoculars,
                       spray cans, the ball, the rod, caught fish, shark fin, mussels, nuts; #1960: cups, glasses, bottles, beer cans, milk, fruit, fish
                       fingers, fries bunches/bags, popcorn tubs; #1961: every life instance except the fixed bins) to its place instead of sending it home,
                       so `handBusy(item)` is false while there is a place for `item`; `selectSlot(i)` / `cycleSlot(dir)` swap the hand.
                       A carried thing is detached like the bicycle's stowed hand (no hooks; `isStowed` covers both) and loses its
                       place if it was reset, broken or re-homed meanwhile (`inventoryTick`). Squirrel nuts stack, `stack` (8) to a
                       place; the next comes into the hand when the held one is gone. #1983: the whole chicken and its pieces are carried too (chicken.js keeps
                       `pieces`, a list: several pieces at once; `inventorychickentest.cjs`). Everything else (the
                       cat, drawings, paper) keeps one-at-a-time and cannot be swapped away. Saved across a reload (#1959, keep.js
                       `inventory`, see storage.md): every place, the nut stacks and the active place. `node --test src/inventory.test.mjs`,
                       tools/inventorykeeptest.cjs (real reload), tools/inventoryfoodtest.cjs (#1960: cup, fruit, fish finger, glass),
                       tools/inventorylifetest.cjs (#1961: rubbish bag, laundry, cucumber, knife)
src/holdable.js        things you take and hold (one at a time): home + pick box, held pose in camera space,
                       use = click / touch button / fast look; E on the home puts it back, E on a table top /
                       worktop / the floor (HOLD.reach) puts it down (`placeAt`, lying by its shape — `restPose`;
                       cups stand). While something is held other things are `blocked` ("Lägg ifrån dig …")
                       Bounds sampling restores world matrices with the parent and pose (#846), so detail culling
                       sees the actual held position instead of the temporary origin used to measure the shape.
                       #368: `placeAt(p, yaw)` + `poseAt(obj, p, yaw)` (every class that puts down its own way has one; Miele
                       none): main.js snaps the spot (LIFE.place: a 5 cm grid inside a table's / worktop's edges, 10 cm on the
                       floor), the turn = the view in 45° steps + R / the ⟳ button (#turn-btn), and a faint ghost of the thing
                       (`itemGhost`, its meshes with one see-through material) stands exactly where E will put it; without
                       `poseAt` the ring as before. Looking away cancels (still in the hand); a life item never goes under the floor.
                       #487 adds white depth-tested outlines (LIFE.place.outlineOpacity, 1 mm depth bias) to the same
                       ghost, including valid returns: Holdable.homeMatrix reads the live drawer/home frame, life
                       putIn/putOn preview the same free slot/anchor as their actions, cups preview their free shelf.
                       Blocked/closed targets and non-placement menu rows show no return ghost. Home targets take
                       precedence over the generic surface beneath them. tools/returnmarkerstest.html covers the
                       cloth, leaning board, fridge access, cups and a moved support; holdtest covers other placement.
                       #1887: the oven tray (src/oventray.js) is a Holdable whose home is a child of the oven's static parts;
                       the food on it is a child of its model and rides along (held, it sits below the view's centre ray and its
                       target is the back target), and it overrides `poseAt` to lie flat (its own rest pose would count that food).
src/hand.js            the visitor's arm + hand (HAND, #195, #238): three meshes in the camera (sleeve, cuff, the hand: palm,
                       thumb, four three-joint fingers of capsules + the bare wrist, with morph targets relaxed | grip |
                       spread), hidden when empty; holding a thing the fingers close round its `grip` (or the right edge of
                       its box; `handCurl` overrides how far they close: the fish finger is pinched) and follow it, `handPose: 'palm'`
                       (the basketball) carries it on the palm turned up; petting the cat with a free hand (#242) the palm
                       strokes it (`cat.petHand()`, its own spare hand only while you hold something) and `player.kneel` crouches;
                       E (main.js `use`) reaches towards the target and back with the fingers opening. #636: with the Spider-Man suit on
                       (`hand.suit`, set each frame by spidersuit.js `feedHand`; HAND.suit, all *guess*) both arms show it: climbing, both hands
                       flat on the wall (mode 'wall': fingers up, palm forward, drawn without depth test: the eyes are closer to the façade
                       than the hands' reach) alternate along the way you move (`cDir`, from how far you moved) at the pace you move
                       (`climbStride` m per cycle, `cPhase`), reaching loose and gripping on the pull, resting gripped when still; a shot web
                       (`webShot()`, `webHold` s) = the right hand in the classic web pose (4th morph target `web`: palm up, index and little
                       finger out, middle and ring finger folded in; the strand leaves its palm, `webAt`), the left stays down; swinging
                       both wrists stay near camera-local rest targets (`swingAt`, `swingLeftAt`), with small anchor-direction follow
                       (`swingFollow`, `swingLeftFollow`); the right keeps its web fingers and the left curls loosely. These visual
                       offsets are guesses, not body measurements. Only swing arm poses change: actual palm/strand origins,
                       shooting, attachment, movement, climbing and held-item priority remain unchanged. The left arm is the hug's mirrored
                       frame; no new meshes or lights, one more morph target. The detail culler (#189) looks again whenever the held thing changes (`refresh()`)
src/book.js            the book on the side table by the armchair (BOOK, #140), a Holdable: click / "Läs" opens
                       #book-panel (a spread; A D / ← → / click turn pages, E / Esc close; reading mode)
src/things.js          bottles and glasses (#152): furniture builders list `userData.things` (wine rack, BESTÅ), each
                       becomes a Holdable: take, stand on a table, back in its own place. Bottle: `drink`, tips while it
                       pours; Glass (#167): with something that pours in the hand (`drink` + `pour(secs)`), E on a glass
                       standing out pours (DRINKS.pour.glass); click / "Drick" sips; back in the BESTÅ = empty; a full
                       vessel's target has `blockedText` ("Vinglaset är fullt") instead of "Lägg ifrån dig …"
                       Trinket (#182): the secretary's things (`trinket()` in furniture.js, origin at the bottom centre, merged
                       per material); home = a local spot in its drawer (`homeParent`), so it rides along; its back box sits
                       in the drawer, raycasts only while held and is blocked ("Öppna lådan först") while the drawer is shut
src/secret.js           the secret drawer (SECRET, #183): all surprises (SECRETS in furniture.js) are Trinkets in it, one shown;
                       each open draws a new one by weight (never the same twice, rare ones pling, stats.secrets/secretKinds),
                       at most `keep` left lying around (older ones go home hidden); `&secret=i` picks the first one
src/saber.js           the lightsaber in Sovrum 2 (SABER), a Holdable; the blade burns marks where it cuts in (#96), the hilt is Foundry's (#3567), SABER.grip the middle of its ribs (#913)
src/rifle.js           the AK-47 (#196, RIFLE): a folding-stock AKMS lying in NORDLI's wide bottom drawer (a Trinket, KINDS.rifle,
                       rides with the drawer), explicit RIFLE.grip at wooden pistol grip (#913); click = a shot, held (`trigger`: mouse button / the touch button) = automatic;
                       hitscan from the eye → a 'hole' mark (marks.js), the lawn target scores, the cat meows; after RIFLE.mag
                       the empty magazine drops to the floor and a full one clicks in; F clears the dropped magazines
src/target.js          the Nerf target starts on the east landing (TARGET, #1017), visible with furniture (#1018).
                       Rings × distance, local board total/best and reset remain; #1708 keeps game score low with a daily cap.
                       #1820: after 50 shared board points it sinks, clears marks and rises on a random inspected park grass spot
                       45–55 m away, facing the triggering shooter. targetmove.js shares selection/offline state with the Worker.
                       PlayerRoom owns position/rotation/progress; Ghosts welcome includes current state and socket attachments
                       preserve it across hibernation without KV writes. Empty room resets it. Hit points remain client-reported,
                       bounded to actual ring×range values; this is shared movement, not server-side trajectory validation.
src/bow.js             the bow (#690, BOW): our own recurve bow (one vertex-coloured mesh, a Line string, a nocked arrow while
                       drawing), with explicit BOW.grip at the modeled leather grip centre (#910), + a quiver in the cushion box at the NW stair (patio.js `dynbox` inside 'bow'); seen / takeable only
                       while the lid is open, E on the box puts it back. `trigger(true/false)` (mouse button / touch action button,
                       main.js as the rifle) draws to full in BOW.drawTime and looses; under BOW.minDraw nothing; a click / tap
                       without a hold (`use`) looses at BOW.tap. Arrows (one pool `Arrows`, BOW.arrows) fly under gravity, point
                       along their path and stick in the first solid mesh (not moving things, skinned figures: the cats and Olof
                       are never hit) for BOW.stick s. In a fight it is weapon 'bow': each arrow is one shot message with its
                       speed; combat.js `aimArc` judges a hit along the arc, the others see the arrow in the same pool.
                       tools/bowtest.cjs (one page; frames driven by hand), combattest's bow step
src/harpoon.js         the harpoon gun (#1953, HARPOON, all *guess*): a band speargun (one vertex-coloured mesh, the spear a second one, a Line to it
                       while it is out) centred with its docked spear in a third cushion box on the south shore of Höje å (patio.js `dynbox` inside 'harpoon'); seen / takeable
                       only while the lid is open, E on the box puts it back (as the bow). A click / the touch action button (`trigger`,
                       `clickIsUse`) shoots the spear along the view, also while diving. Rules in src/harpoonflight.js (pure;
                       `node --test src/harpoonflight.test.mjs`): drag and a slight sink in the water, gravity in the air; it turns back
                       HARPOON.line m from the muzzle, sits `stuck` s in a solid mesh (bow.js `solidHit`, the water surface skipped) and is
                       reeled in before the next shot. Only fish are targets: `collect` lists RiverFish.shown (true place; from above the
                       water also the drawn place), the weekly shark's fin and `SharkHunt.target()`; a hit calls `Fishing.spear` /
                       `landSpeared` / `landSpearedShark` (animals-audio.md). No weapon: no `shoots` / `hitsTarget`, no weapon key, nothing
                       else is tested; local only (no message). `harpoon.step(dt)` runs every frame from main.js. tools/harpoontest.cjs
src/binoculars.js      the binoculars (#1706, BINOCULARS), a Holdable lying in the yellow letterbox (src/mailbox.js): take / hold / put down / put back and saving
src/fishing.js         the fishing rod under the road bridge, casting, bites and caught fish (#1753, FISHING; details in animals-audio.md): `noPlace` keeps the click for casting while the line is out or the eye aims at the river
                       are the ordinary holdable path (keep.js `things`, key `kikaren|home`). Right mouse button / the touch power button (`useAlt`, `altIcon` '🔭') raises
                       the scope: fov = baseFov / zoom, a black double-circle SVG mask (`#binoculars-mask`, no texture), look speed ÷ zoom (main.js `look`).
                       #1747: the zoom is one of `BINOCULARS.zooms` (2/4/8, start 4×): mouse wheel while zoomed (main.js captures it, nothing else sees it) or the −/+ buttons of `#binoculars-zoom`
                       (touch only; the "4×" read-out is always shown); a one-line hint badge on taking. Test: `tools/binocularstest.cjs`.
                       `setZoom(false)` on put/stow, menu, fall/death/wake, riding or reading (main.js `step` checks every frame). Not a weapon (no `clickIsUse`/`shoots`).
src/spraycan.js        the spray cans (#1707, SPRAY), six Holdables on the shelf of the grey electrical cabinet (src/elcabinet.js, its door an Openable in
                       world.lids); take / put back / saving as any loose thing. `clickIsUse` (a left click never becomes "put it down") + `trigger(on)`:
                       the left mouse button or the touch spray button (`useAlt`'s power button, held: main.js pointerdown/up) sprays; E / a tap = a S.tap burst.
                       Each started second costs SCORE.penalties.spray via stats.js `penalize('spray')` (−1 Sprayfärg); with 0 points it refuses and says so.
                       Not a weapon. src/graffiti.js paints spots where the eye's ray meets a surface (marks.js `segment`, no glass / leaf cards / E targets;
                       phones: walls, trunks and ground from the collision data, `collisionHit`, since #628 frees the meshes' CPU copies).
                       #1724: the paint is shared with the other players through the players' room (src/graffitisync.js; protocol in
                       storage.md "Shared spray paint"); it is still one InstancedMesh, so other players' spots add no draw call.
src/ghosts.js #673     greeting another player: each ghost has an invisible pick box (`Ghost.pick`, door { kind: 'ghost', verb
                       'hälsa på', name }) that main.js adds to what the look ray tries (`ghosts.targets()`, connected only, within
                       HOLD.reach like everything else); E / a tap → `greetPlayer`: `ghosts.greet(g)` picks a line from GHOSTS.hello
                       ({n} = their name; at most one every GHOSTS.greetEvery s), greet.js `sayMine` shows it at the bottom (speech
                       as for Olof), and one message { t: 'g', to, k } (k: the phrase's index, never text) goes through the outbox.
                       Everybody else sees the greeter's avatar wave (`Ghost.wave`: the right hand to avatar.js `armTarget.up` for
                       GHOSTS.wave s, no extra mesh or draw call) with the line in a bubble over it (greet.js `say`, `Ghost.head`). Points:
                       bump('greets', 1, 'player:<name>') once per player and session (SCORE.first / again.greets). tools/ghosttest.cjs
src/ghostinterp.js     #2139: playback of other players' 5 Hz states on a jittery network (pure, no three.js; tunables GHOST_PLAYBACK in
                       config.js, all *guess*). `receive` (Ghost.push): the arrival intervals of a moving player give a running mean and
                       mean deviation; a moving player's state is timed at the expected cadence (lost states counted from the distance at
                       the old pace), pulled only `timeGain` towards its jittery arrival; a gap is a pause (hold point, as before) only
                       when it is long or the player did not keep its pace; a teleport (snaps cleared, drawn at once) is beyond GHOSTS.jump
                       OR ≥ `teleportMin` m horizontally faster than `teleportSpeed` m/s (a respawn nearby, no streak), never a fall.
                       `playStep` (Ghost.draw): the delay aims at mean + `jitterK` deviations, floor GHOSTS.delay (a steady link plays as
                       before), cap `maxDelay`, slewed (`slewUp` / `slewDown`); a cubic Hermite curve with neighbour (centred) velocities,
                       limited per axis so it never overshoots a snapshot (stops, landings); past the last state a velocity that dies away
                       over `extrapMs` (lead ≤ v × extrapMs / 2), from `settleAfter` eased back onto the last state (a real stop ends
                       exactly where the room says); a curve change under the playhead fades as an offset (`blendMs`). The gait / footsteps
                       get the curve's velocity (`vh`, `vy`, `animate`), so lateness no longer reads as a stop (#2004). Hit tests
                       (combat.js `foes`, `feet`, rotation, crouch, pose) still read the drawn figure: same render-time playhead as what is
                       seen, never less than GHOSTS.delay behind; the room's head-box checks use its own latest state (unchanged, no new
                       wire field). Tests: `node --test tools/ghostinterptest.mjs` (`--print`: before/after freeze counts) and
                       `tools/browsertest.sh node tools/ghostjitterbrowser.cjs BASE OUT [BEFORE_REV]` (component page tools/ghostjitter.html:
                       the real Ghost before / after on a jittery series, trail + gait speed plots). [Results](../verification/2139/).
src/combat.js          fights between players (#667, on the ghosts of #666): only two players who BOTH hold a weapon (COMBAT.weapons:
                       saber, nerf, wand, rifle, ball, web = the suit with empty hands; the jetpack is NO weapon (#1705: it neither hurts nor arms, only a held weapon counts, also while flying); main.js `weaponKey`, in that
                       order; remove a key to leave it out) can damage each other (+ a small prop in the
                       avatar's hand; #1025: avatars always display their normal chosen appearance without ghost outline), the unarmed cannot be hit. main.js wraps each weapon's use (onUse / rifle.onShot /
                       suit.onShot) → `combat.fire(key)`: the nearest armed player along the view within the room's range (the
                       saber: in front within reach, `saberCone`; a vertical capsule COMBAT.body, `hitRadius`), not behind a wall
                       (a raycast; ghosts, see-through and `userData.moving` things ignored); ONE small message per shot, misses too ({ t: 'a', w, o, d, s?, to? }:
                       start, unit direction, speed for things on an arc — a dart from the blasters' pool, the ball; eye + view
                       otherwise; `to` = the id hit), sharing the 5 Hz budget with the states and sent first (ghosts.js `fire`, an
                       outbox of GHOSTS.outbox, a miss dropped before a hit); the room passes it on to the armed others, who draw it
                       (combat.js `remote`, only while both armed): a dart in the blasters' own pool (toys.js Darts `remote`: drawn
                       only, no paint / score / count, stops at a wall, gone after `shotLife`), a ball on its arc (COMBAT.balls),
                       streaks in one LineSegments (COMBAT.lines: rifle tracer, wand + toys.sparkles burst, the web from the
                       avatar's hand, the jetpack's flames down), the saber as a swing of the avatar's prop (ghosts.js `swing`).
                       The prop is the held weapon's own model (#1126, src/ghostprops.js `ghostProp`: rifleModel, the first
                       blaster in `blasterModel(0, { light, merged })` (nerfmodels.js), buildSaber's hilt + an unshaded blade, the first wand, bowGeometry; baked
                       lazily, grip at the hand, −z forward); the state's `h` carries no variant, so one blaster / wand stands for all.
                       Check: `node tools/ghostpropstest.cjs BASE OUT` (tools/ghostprops.html, one Ghost per weapon).
                       Bicycle bell (#1302): B while riding / the touch 🔔 button (hudicons `bell`, touchlayout 'Ringklocka', slot of the turn button) rings it; see animals-audio.md.
                       Jetpack on others (#1286): the wire field `jp` (1 worn, 2 thrusting; Worker `cleanState` validates, old clients ignore it; an older client's `h: 'jetpack'` counts as 1 and as unarmed, #1705) puts the real pack (jetpack.js `packGeometry`, 0.8 scale) on the ghost's torso bone, `Ghost.setJetpack` / ghostprops.js `ghostJetpack`, plus the flames child at jp 2. Checks: `node tools/ghostattachtest.cjs BASE OUT` (tools/ghostattach.html), `node tools/ghostjetpackpeertest.cjs GAME WORKER` (two real Ghosts via a local Worker).
                       Bicycle (#1286): wire field `bk` (the bike's heading in camera-yaw convention, only while `player.riding`; Worker: finite |bk| ≤ 100, rounded) → `Ghost.setBike` / `bikeAt` / `poseBike`: ghostprops.js `ghostBike` (bikemodel.js, 2 draw calls: body and spokes; sized with the rider, #3526), the body faces the bike's heading, the head the look, hands on the handlebar, feet on the pedals. `node tools/ghostbiketest.cjs GAME WORKER` mounts a real bike in the app and checks a peer sees it. Held items other than weapons: #1297. `node tools/ghostridestest.cjs BASE` (#3591) feeds the room's cleaned states to one Ghost and checks that the figure and its e-scooter, bicycle or jetpack are both drawn. The vehicle left behind is the room's (#3593).
                       Held things on others (#1297, part of #1286): wire field `hi`, a category key from the whitelist `HELD_CATEGORIES` (src/heldcategory.js: cup, plate, food, bottle, book, paper, tool, plant, cue, box — never a name, photo or drawing content). `heldCategory(heldItem())` (pure, by class name / life-item tags, unknown held things = `box`, a `BilliardCue` = `cue` (#1687: a 1.2 m stick at the hand, 48 triangles; hidden while `Ghost.cue` is set because billiards.js then draws the aiming cue), weapons / the cat = none) is sent by main.js's state callback (not while riding); weapons keep `h`. Worker `cleanState` drops anything not on the whitelist. `Ghost.setItem` → `ghostItem(key)` (ghostprops.js: flat-colour merged proxy, 12–96 triangles, one draw call, shared material, no textures) at the right hand like the weapon props; shown only within AVATAR.poseFar (the posed avatar), never with a weapon prop or on the bike; the mirror self-ghost shows our own. Tests: `node --test src/heldcategory.test.mjs cloudflare/players.test.mjs`, tools/ghostitemtest.cjs (component page tools/ghostitem.html), tools/ghostitempeertest.cjs (real app + Worker). **Aiming at the billiard table (#2162):** while `Ghost.cue` is set, billiards.js `giveCueRig` hands the figure the world-space cue frame (rest tip, tip-to-butt axis, eased pull-back) as `Ghost.cueRig`; `Ghost.poseCue` converts it to the figure's frame and `src/avatarcue.js` (`cueArms`, `strokePull`; tunables `CUE_ARM` in config.js, *guess*) puts the left hand as the bridge near the tip and the right hand on the grip (moving with the pull-back), clamped to arm reach, with a bounded forward lean; when the cue vanishes after a charge the forward stroke runs on the figure (`strokePull`, same curve as the table's cue), then the arms ease out. No new wire field, no new draw. Tests: `node --test tools/avatarcuetest.mjs`, tools/billiardaimtest.cjs (component page tools/billiardaim.html).
                       #1963 (a player's chicken looked like an apple to the others): the generic `food` / `tool` keys were split, so WHAT is
                       carried is seen: `chicken` (the whole one), `drumstick` (a piece), `fries`, `popcorn`, `fishfinger`, the fruit by its kind
                       (`banana`, `orange` incl. clementine, `pear`; an apple stays the red `food`), `pan`, `flashlight` (lit; `flashlightoff` when switched off, #3052), `remote` and #1953's
                       `harpoon` gun. Proxies in ghostprops.js ITEM_PARTS (*guess* shapes, <= 80 triangles each). Life-simulator food stays the
                       generic `food`, cloth / vacuum / scoop `tool`, unknown things `box`. A client or Worker older than this drops the new
                       keys (their whitelist), i.e. shows an empty hand until it has reloaded; the Worker deploys with the client (cloud.yml).
                       tools/ghostitempeertest.cjs (real chicken / apple / banana / orange / harpoon through the local Worker), tools/ghostitemtest.cjs
                       #1755: categories nut, binoculars, spray, gift, bag added (ghostprops.js ITEM_PARTS, <=80 triangles each; players.js reads the whitelist from heldcategory.js, no Worker change). Still the generic `box`: packaged food and other untagged life items, shoes/jackets, Toaster, FishPack, Trinkets, Pingping (documented, not worth a shape yet). A Holdable with `outdoorPlace: true` (the squirrel nuts) may be put down on open ground via outdoorSpot() like a cat; floorSpot() is indoor-only.
                       #1753: categories rod and fish added (46 / 42 triangles); `ROD_PROXY_TIP` is where another player's fishing line starts. The player state also carries `fb` (the fishing float, players.js `cleanFloat`).
                       The room checks a hit (cloudflare/players.js COMBAT: armed both, distance ≤ range +
                       slack, `every`, ≤ perMinute points a minute) and tells both: hit → bump('pvpHits') (unchanged SCORE.each.pvpHits base),
                       plus the confirmed shared distance bonus (#873), a splat, the badge; hurt → penalize('pvpHurt'), a red edge flash, sfx.ouch, checked life damage;
                       out of lives → main.js goToStart (#665: only the place) with all lives again, badge. #lives (made by
                       combat.js, top centre) shows ❤ n/10 while a fight is on or the local player is injured, including unarmed play. tools/combattest.cjs (three pages)
src/nerf.js            shared Nerf analytic step: configured gravity/speed/range, clipped floor contact and travel cap.
                       nerfFloor (#3241): Övre plan above its split, else the lower of Entréplan's floor and the
                       ground under the muzzle (Darts.groundAt = groundY; the Worker passes none), so darts fly in the
                       river park ~3 m under the courtyard, where the target moves after 50 points.
                       Travel is the sum of segment chords; different time steps agree within numerical tolerance.
src/combatworld.js     combat solid-hit acceleration (#715/#714): fresh semantic filtering, private 32³ occupancy bits,
                       bounded 64-bucket reordered native triangle views and per-shot native instanced candidate selection.
                       Native hit metadata, authored bounds, layers/custom propagation and unsafe fallbacks are preserved.
                       Buffer/index changes invalidate entries; disposal releases reservations. Removal without disposal
                       can consume lifetime quota and safely fall back. Bounds/index views never mutate render geometry.
                       Bitmap accounting 1 MiB and spatial typed arrays 16 MiB/max 1024 entries are caps, not measured JS heap.
                       Nerf obstacle validation is asynchronous: current-world segment traversal yields after ~2 ms work,
                       relevant cache jobs are prioritized, and a 2 s deadline conservatively sends a normal miss. Initial
                       legitimate cold hits can therefore miss. Queue 8, captured muzzle, cancel on reset/disconnect/unarmed;
                       one existing shot message, no additional protocol. Sync prediction remains for focused fixtures.
src/combatworld.js     combat solid-hit broad phase (#715): fresh filtered traversal keeps visibility, layers, moving/ghost roots,
                       custom raycast propagation and nearest-hit semantics. Native static Mesh geometry may use a private 32³-bit
                       conservative triangle-AABB occupancy grid; it only rejects an entirely empty finite query segment AABB,
                       then Three's native raycast remains authoritative. Instanced/skinned/morphed/custom meshes bypass the grid.
                       Combat constructor queues large geometries first; private bounds scan and cell fill advance in short idle
                       slices (timeout ensures progress), with native fallback until ready or after buffer/index version changes.
                       No geometry.boundingBox changes. Disposal releases pending jobs/accounting; removal without disposal can
                       consume the lifetime admission quota and safely fall back. COMBAT.collision caps bitsets plus reserved
                       bookkeeping, not measured JavaScript heap. No transforms or world membership are cached.
src/avatar.js          (#1943: `update({ swim, speed })` = crawl strokes / treading water, `swimAmt`, `swimLine`; ghosts.js lowers the figure to the water line; #1944: `dive` = level under the surface, `setMask` the diving mask on the head bone)
src/avatar.js          the players' avatars (#705): a neutral human figure on Olof's skeleton and IK (src/olof.js exports `attachSkeleton`, `poseOlof`, `bindAt`,
                       `lathe`; his look is untouched): a face (#1101, `addFace` / `faceWarp`, tunables `AVATAR_FACE`, *guess* by eye: eyeballs with
                       iris, pupil and upper/lower lids in a shaded socket under a brow ridge, arched brows, a bridge-to-tip nose with wings, two
                       lips in a skin-derived lip colour (region 6) with a seam, a chin; the whole head 7 % narrower and the jaw narrowing toward
                       the chin, applied to every head-bone part so the beard shell stays on the skin; skull and jaw rounder, their normals
                       blended at the seam), ears, the body (#1103, `bodyParts`: a torso with chest/bust,
                       shoulder blades and sloping shoulders, deltoid caps, wrists reaching flat hands with the palm to the thigh, fingers and a thumb,
                       a T-shirt with sleeve hems / long-sleeved top with elbow folds and cuffs, collar, hem, belt (no buckle, #1189), trousers with seat,
                       fly seam and hems, low trainers with a sole), trouser models (`legs` 0 straight / 1 shorts / 2 wide / 3 skirt / 4 dress (#2157, below), tag `p`) and top models (`cut` 0 T-shirt-or-long per `sleeves` / 1 tank / 2 hoodie, tag `m`; #1244, `AVATAR_CLOTHES`, part of the shared geometry cache key, component screenshots `tools/avatarclothestest.cjs BASE OUT` on `tools/avatarclothes.html`), one of five hair styles (short, long, bun, beanie, curly #1244/#1377 = style 4: scalp shell with continuous winding locks (`AVATAR_HAIR.curly`), plus body-cleared wavy curtain and connected side/back ringlets #1268 that scale with `hairLength`; the 2D preview also uses connected waves, look digit 5 may be 4, older clients reject such a code and fall back to a seeded look; #1102 `hairParts`, tunables

Own-body visibility and garment contours (#2211): `Ghost` marks its actual body mesh `noDetail` both at creation and look replacement. It is positioned after static detail collection, so a cached layer-7 decision at the initial origin must not hide it until the eye moves. Existing Ghost visibility/far-LOD owns dynamic bodies; static furnishings retain their normal culling. `fabricLight` multiplies the existing grazing sheen by N·V so its broad highlight fades at the exact silhouette instead of outlining torso/arms/trousers. Camera/head/arm clipping, alpha-to-coverage, skin/hair/metal effects and the authored light trainers' soles are unchanged. [Cause, source hashes and inspected actual-app/component views](../verification/2211/README.md).

When a mirror renders the already posed first-person body, it draws the full avatar at the player’s feet. The main camera regains its standing or crouching offset and its 12 cm clipping distance after the pass, including early exits (#2263).
The nested render uploads bone matrices at the mirror position. `Ghosts.afterMirror` refreshes the skeleton after restoring the offset because Three.js already collected the main draw list. Otherwise a mirror refresh moves the shirt 20 cm forward for a frame. The first-person pass also cancels forward lean beyond the crouch pose so that accelerating cannot put the collar in front of the eye. The mirror retains the full lean. `tools/self2211test.mjs` checks both restorations (#3509).

Outer layer (#2147): the customizer's Kläder panel chooses `outer` (0 none / 1 jacket / 2 coat) and `outerMode` (0 automatic / 1 always on). The choice shares the top's look tag `m` as `cut + 3 × (outer + 3 × outerMode)` (decoder in `decodeLookExt`, `AVATAR_OUTERWEAR` and `outerValue` in config.js); an older client reads only m0–m2, skips the value and shows the base top (T-shirt). Whether it is worn now is never sent: `src/avataroutwear.js` (`stepOuter`, `outerWeather`, `wornLook`, `outerColour`; tunables `AVATAR_OUTERWEAR`, all *guess*) derives it per figure in `Ghost.updateOuter` from `wetEnv` (`temp` below `coldBelow` 10 °C, or rain / snow / hail above `rainMin`, in the open; taken off `takeOffDelay` 4 s after going indoors, or above `warmAbove` 13 °C and dry) and rebuilds the body only when it goes on or off (`setAvatarLook` keeps wetness and idle). Worn = the shared geometry's top model `cut` 3 (zip jacket: hem 7.5 cm lower, collar, front zip strip) or 4 (coat: A-line skirt to mid-thigh, open front edge showing a dark lining, wide open collar), long sleeves, its own palette colour (`outerColour`, picked by the top's colour) in the top region, so seams (`seamLook`: plain hem at the layer's hem), cloth folds (`clothKinds`: sweater), wet / snow, hem sway and the Spider suit atlas apply as for the top. The customizer's mirror preview (`AvatarPreview.draw`) and our mirror image while the customizer is open (`Ghost.outerPreview`, set by main.js) always show the chosen layer. Cost: one more top model in the geometry cache (jacket ~+100, coat ~+200 triangles over the hoodie, no new draw call or texture). Known limit: the coat's hem lies on the torso bone, so a long stride can put a thigh through its front (the open front edge hides most of it). Checks: `node --test tools/avatarouterweartest.mjs`; `node --test tools/ghostposecollecttest.mjs` (#2463: a body rebuilt by `updateOuter` in the middle of `Ghost.animate` still collects a pose instead of handing `poseOlof` an undefined one); `tools/browsertest.sh node tools/avataroutweartest.cjs SITE OUT` (component page `tools/avataroutwear.html`) and `tools/avatarouterweargamebrowser.cjs SITE docs/verification/2147` (real app: customizer choice, own body outdoors in snow, doorway and indoors).

Skirt and dress (#2157): the trouser models gain `legs` 3 (Kjol: an A-line skirt in the trousers' colour) and 4 (Klänning: the same skirt, knee length, in the top's colour under the chosen top, read as one dress with a waist seam); the customizer's section is "Byxor och kjol". They are new values of the trousers' tag `p` (p3 / p4, `AVATAR_CLOTHES.legs.names`): an older client accepts only p0–p2, skips the value and draws straight trousers; the Worker only checks the form, so no wire or Worker change. `src/avatarskirt.js` (pure; tunables `AVATAR_SKIRT`, all *guess*) builds one open 32-sided tube in the hips' frame from a waist tucked ≥ 8 mm inside the top's hem (#2019, `tools/avatarhemtest.mjs` covers it) to the hem, plus a darker lining inside the last rows; `bodyParts` puts it on the hips with per-vertex weights between the hips and both thighs (`skirtWeights`: the hips' at the waist, wholly the thighs' from the hip crease in front / lower at the back, split left / right across the middle), draws the shorts under it in the skirt's colour and the seat in it, and leaves out the fly. The vertex shader (`skirtGLSL`, before the build's offsets and skinning) drapes it with #2034's thigh swing `uClothHip` towards a slim target stored in the skirt vertices' otherwise unused `faceAnchor` (facePart 0; that also identifies them), so a sitting, squatting or pedalling figure's skirt lies on the lap instead of standing out, and flares the hem outward with #2014's hem spring (`uSwayHem` × `sway`). The dress's tube counts as the top's body (`suitRole` 1: the top's folds, weave and side seams); the skirt has the trousers' (plain twill, `clothKinds`) seams with its hem as the leg hem (`seamLook.legY`). Swimming, the gym and flying need no swap: the cloth follows the thighs there too. Cost: +724 triangles over straight trousers (shared geometry cache, one more variant per kind), no draw call, texture, attribute or uniform. Known limits: knees spread wide (a deep squat) stretch the hem between them as a band; normals are not re-derived for the drape. Checks: `node --test tools/avatarskirttest.mjs` (skins the tube on plain arrays in 14 poses — stand, walk, run, sit, squat, cycle, swim kick, gym step-up, jump tuck — and fails if a vertex lies inside a thigh below the hip crease or a ring does not enclose a thigh's cross-section; it also fails a skirt hung on the hips alone; plus weights, geometry, look code and the GLSL gate); `tools/browsertest.sh node tools/avatarskirtbrowser.cjs SITE docs/verification/2157` (component page `tools/avatarskirt.html`: trousers / skirt / dress walking, sitting, squatting, pedalling and the mirror preview; the real app's customizer Kjol and a woman in a dress in the game view). Seat and squat (correction): the seated back half's drape target is lifted and slimmed to the thigh's own depth (`AVATAR_SKIRT.drape.backLift/backMargin/backBoost`, `backTarget`), so the back hem rests on the seat; on a fully flexed thigh (swing 1) the front and sides are shortened in the bind pose (`AVATAR_SKIRT.sag`, `hemSag`), so a squat's hem bunches on the lap instead of ringing the knees. Crouch strap (#2214): the rig's real crouch (thighs 1.62 rad, the same as a chair seat's swing 1) differs from a seat only by the knees being ~0.40 apart (a seat 0.03-0.11); `clothSignal` therefore also returns each thigh's outward splay (`AVATAR_CLOTH.spread`, uClothHip.z / .w, no new uniform), and with BOTH thighs flexed and apart the back panel's lower rows are lifted a further `AVATAR_SKIRT.tuck.drop` m in the bind pose (`hemTuck`, GLSL twin) so they stay with the hips instead of running forward under the thighs and showing between the knees as a thin hem strap; seat, walking and pedalling are unchanged (tests in `tools/avatarskirttest.mjs`, before/after [`docs/verification/2214/`](https://github.com/solwation/lunden-3d-apartment/tree/f1373e6ee02316bae3b5d0b3608b0f279cb7ff11/docs/verification/2214)).
                       `AVATAR_HAIR`: shells projected onto the skull ∪ jaw above a real hairline — forehead, temples, sideburns, over the
                       ears, nape — feathered at the edge, with per-column strand shading via a `shade` vertex attribute; long hair adds a
                       two-sided curtain kept off ears/neck/torso in the bind pose with a middle parting; the beanie is ribbed with a rolled cuff
                       above the brows; component screenshots: `tools/avatarhairtest.cjs BASE OUT [prefix]` on `tools/avatarhair.html`). Facial hair (`facial`): 1 / 3 =
                       one continuous full-beard shell (#1097, `beardShell`, tunables `AVATAR_BEARD`) projected onto the skull ∪ jaw ellipsoids,
                       fullest at the chin and tapering to the skin at its edges, a lips patch showing through the mouth notch / opening (3 adds
                       the upper-lip moustache band); 2 = two moustache boxes; +≈ 0.35 k triangles. It is cosmetic only (head hits use the
                       shared three-box collider). Skin and material shading (#1104, tunables `AVATAR_SKIN`): clothes and hair are
                       baked darker in folds per vertex (`clothShade`: armpits, crotch, behind the knee, hair underneath); bare skin
                       (shared `bare` attribute) gets warm cheeks / nose tip / lip surround, darker eye sockets, the shadow under the
                       jaw and in the ears and a reddish grazing edge in the same fragment shader (`skinShading`, off under the suit).
                       `look(seed)` (the player's id, ours
                       `me:<name>`) picks skin, hair, top, trousers, shoes, sleeves, hair style, build and height, so players differ. ONE SkinnedMesh
                       (one draw call) per avatar, no texture (current representative counts and #1907's GLB correction above;
                       `avatarTriangles(variant)`; shared variant geometries built lazily). An avatar owns a colour attribute,
                       a 15-bone skeleton and a material; #1138: the face sliders are uniforms on that material,
                       applied in the vertex shader via the shared `facePart` / `faceAnchor` attributes (avatar.js `faceShape`), the irises a
                       palette region; #1165/#1268: hair length (`hairLength` slider field, tag `h`: hair parts `facePart` 7 stretch below the crown, scaling straight long hair and curly hair in 3D and 2D customizer preview) and glasses (#1340: the beard and moustache are `facePart` 11 (`cowlHide`), not 7: they follow the head/neck warp but not the hair-length stretch, which squashed them into a band across the face at short hair) (look field `glasses` 0/1/2, tag `g`: frames in the shared head geometry as `facePart` 8/9/10, collapsed to a point in the shader unless chosen, ~360 extra triangles, still one draw call; #1220: the brows' own colour (look field `brows`, a HAIR colour or null = like the hair, tag `v` + HAIR index; the brows are colour region 9 in the per-player colour attribute, no extra draw call; editor row "Som håret" + hair swatches under Ögonbryn; the extension allows up to 24 tags); #1322 (#1318, headphones): look field `phones` 0 none / 1 on the ears / 2 round the neck, tag `f`, `AVATAR_PHONES` in `src/config.js`; `addPhones` in `src/avatar.js` puts both kinds in the shared geometry (face parts 18 band, 19 ear cups on the head bone; 20 round-neck band and chest cups on the torso bone, which the head warp and the neck slider skip) and the vertex shader keeps the chosen one (`uPhones`; collapse to the anchor otherwise, no extra draw call, ≈ +850 triangles); over headwear the band is lifted (`hatLift`) and a knitted hat pushes the cups out (`hatOut`); customizer section "Hörlurar" and a 2D preview; #1321 (#1318, accessories, parts #1322 headphones / #1323 necklaces / #1324 rings / #1325 more follow the same pattern): headwear (look field `hat` 0 none / 1 cap peak forwards / 2 cap peak backwards / 3 knitted hat / 4 brimmed hat, tag `q`, `AVATAR_HAT` in `src/config.js`; `addHats` in `src/avatar.js`: domes on the lifted skull ellipsoid in the top's colour as `facePart` 12–17, collapsed to a point in the shader unless chosen (`uHat`), ~1.2k extra triangles (all hats are in every avatar; see perfcount), one draw call; hair above the ears (bun, curls) is drawn in under a hat with a skull-surface limit (#1513); lined shells and closed rims stay opaque from below; the headshot collider is untouched; customizer section "Huvudbonad" via `addAccessorySection`, not part of Slumpa); component screenshots `tools/avataraccessoriestest.cjs BASE OUT` on `tools/avataraccessories.html` (every hairstyle × every hat), game test `tools/avataraccessorygametest.cjs GAME WORKER`); #1323 (#1318): necklaces (look field `necklace` 0 none / 1 thin chain / 2 pearls / 3 pendant / 4 thick gold chain, tag `x`, `AVATAR_NECKLACE` in `src/config.js`; `addNecklaces` in `src/avatar.js`: a path round the neck that hangs down the chest (on the torso profile) swept into tubes / strung with beads, on the torso bone as `facePart` 30–33, not warped with the head and not lengthened by the neck slider, collapsed in the shader unless chosen (`uNecklace`; the Spider-Man suit collapses all), ~800 extra triangles, one draw call; customizer section "Halsband" via `addNecklaceSection`, 2D preview in `drawAvatarPreview`, not part of Slumpa; the same screenshot tools with `FIELD=necklace`); #1324 (#1318, rings): look fields `ring` (0 none, 1-5 left hand thumb, index, middle, ring finger, little finger, 6-10 the right hand) and `metal` (0 gold, 1 silver, 2 copper, 3 black titanium), tags `i` and `z` (`z` only written with a ring and when not gold; the extension now allows 28 tags / 60 characters), `AVATAR_RING` in `src/config.js` (one ring per avatar, the simplest option that covers every finger + metal); `addRings` in `src/avatar.js` puts a small torus round each of the ten fingers in the shared geometry (`facePart` 40-49, mirrors `bodyParts`' hand; +~0.5 k triangles), the vertex shader collapses all but the chosen one (`uRingFinger`; the Spider-Man suit collapses it with everything else on the hands) and the fragment shader tints it with `uRingColor` plus a small emissive lift (no reflections), so no extra draw call; the customizer's "Ring" section (none, left / right hand rows of five fingers, metal row) and the 2D preview ring in `drawAvatarPreview`; the first-person hand (`src/hand.js`, #1227) draws it on its own morphing mesh (`ringGeometry` / `buildRing`: a thin torus round the first free joint in the four hand poses, a child of the right hand or the mirrored left one; `Hand.applyRing`, material `ringMat`, set by `handLook`); screenshot tools `FIELD=ring` in `tools/avataraccessoriestest.cjs` and `tools/handringtest.cjs` (on `tools/handring.html`); #1325 (#1318): earrings (look field `earrings` 0 none / 1 studs / 2 hoops / 3 drops / 4 pearl studs, `AVATAR_EARRINGS`; every lowercase extension tag is taken, so they share the glasses' `g` tag as `glasses + 10 * earrings`: `g1` unchanged, `g20` hoops, `g33` drops + sunglasses; `addEarrings` in `src/avatar.js`: parts on the head bone around the ear as `facePart` 21–24, scaled with the ear slider (`uEarrings`, `uEar`), hidden by long hair; the vertex shader's `torsoPart` test (id 20 and ≥ 30) replaced the old `< 20` test) and sunglasses (glasses kind 3: the square frames plus dark lenses as `facePart` 25, shown for `uGlasses` 3), customizer section "Örhängen" and a 2D preview, `FIELD=earrings` / `FIELD=glasses` screenshots; #1334 (#1318): bracelets and wristwatches (look fields `bracelet` / `watch`, 0 none, 1-3 the model on the left wrist, 4-6 on the right; bracelets thin / braided / wide cuff, watches classic / square / sport; they share the metal's `z` tag, `z` = `metal + 4 * (bracelet + 7 * watch)`, a ring-only code is the old `z<metal>` and older clients ignore the larger values; `AVATAR_WRIST`, `wristValue`; `addWrist` in `src/avatar.js`: parts on the elbow bone just below the cuff as `facePart` 50-55 bracelets and 60-95 watches (case / strap / dial / mark), collapsed by `uBracelet` / `uWatch`, metal parts (< 70) tinted by `uRingColor`, ~+650 triangles, no draw call; the Worker's extension limit was raised from 48 to the clients' 60 characters); customizer section "Armband och klocka" with a 2D preview; the first-person hand draws them as static parts on the hand meshes (`wristParts`, `Hand.applyWrist`); `FIELD=wrist` screenshots and `tools/handringtest.cjs`'s wrist cases; component screenshots `tools/avatarfacetest.cjs BASE OUT [prefix] [codes]` on `tools/avatarface.html`). The material is a MeshLambertMaterial patched with a
                       lit and opaque (#1025: players always see normal visible avatar appearance; ghost outline removed).
                       `update(dt, { speed, turn, hands, crouch })`: legs walk above AVATAR.walkSpeed (the phase follows the distance), arms swing,
                       a little breathing, the head turns `turn` rad against the body. **The arm surface for animations (#673 wave):**
                       `hands: { L, R }` = `{ at, pole }` targets in the figure's frame (`armTarget.rest / .forward / .up(side, phase)`), set per side,
                       replacing the swing; ghosts.js passes `Ghost.hands` through. ghosts.js `Ghost.animate`: the speed from the interpolated snapshots,
                       the body turns towards where it goes (not when that is behind / beside the look), the head to the look (`AVATAR.bodyTurn`),
                       a weapon is held out in the right hand and its prop follows that hand (the jetpack sits on the back). Not sent / not done: head
                       pitch (the room's state has only position and yaw), a shadow (the shadow map is redrawn rarely). Numbers: AVATAR in config.js
                       (*guess*, by eye). Posed only within AVATAR.poseFar m.
                       **Talking mouth (#1122, tunables `AVATAR_MOUTH`, *guess*):** `talk(text, secs)` walks the line's letters at
                       MOUTH.rate (vowels open wide, consonants a little, spaces nearly shut, punctuation shut for MOUTH.pause slots), for the
                       text's length capped at `secs` and MOUTH.maxSecs, eased by MOUTH.follow, shut at the end; `speechStart / speechBoundary /
                       speechEnd` follow a Web Speech voice (greet.js `speak(text, voice, avatar)`: onstart restarts the rhythm, each word
                       boundary jumps to that word and waits shut at its end, onend / onerror shuts; MOUTH.liveMax as a safety). No new mesh,
                       draw call or traffic: a shared per-vertex `mouth` weight (`mouthWeight`: lower lip whole, the dark lip seam's lower
                       half, chin / jaw front / lower beard fading to the corners and under the chin; with beard + moustache only below the
                       opening's lower edge) and one `uMouth` uniform move vertices down by up to MOUTH.drop in the vertex shader before
                       skinning. **Teeth, cavity and tongue (#2150, `AVATAR_TEETH`, `src/avatarteeth.js`, *guess*):** the dark seam ribbon is a
                       jaw-weighted strip with a deep-dark to lip-dark vertex gradient, plus an upper and a lower tooth row and a tongue (24 extra
                       triangles in the same mesh, per-vertex `vcolor` / `jawWeight` read by `base()`): each strip sits on the seam's height with
                       jaw weights `band`, so it is (band[1] - band[0]) × MOUTH.drop × the mouth value high - nothing when shut, never outside the
                       lips; `teethHeight / teethVisible` give that height. Same shader path for talking, laughing, screaming and surprise (all drive
                       `uMouth`). Test `tools/avatarteethtest.mjs`, browser `tools/avatarteeth2150browser.cjs`. Hit regions and the three-box collider keep the closed bind pose. Driven by chat.js `bubble` (a received
                       line; never for "skriver…", stopped with the bubble), ghosts.js `selfTalk` (our sent line, the mirror image),
                       greet.js `sayMine` (our spoken lines → the mirror image, `greet.mineAvatar`) and `onGreet` (a greeting player's avatar).
                       Component screenshots: `tools/avatarmouthtest.cjs BASE OUT` on `tools/avatarmouth.html` (four facial-hair variants
                       shut / open, a talked line's rhythm and caps); in the app: `tools/avatarmouthgametest.cjs GAME WORKER` (a module
                       peer's line, "skriver…", the hall mirror).
src/basket.js          Sovrum 4's basketball (BASKET): a Holdable in a wall holder over the daybed; click shoots it on an arc
                       through the point you look at (near the rim: at the rim, coming down at `entry`), right click / the
                       🏀 button (#power-btn, its icon = the held thing's `altIcon`) dribbles; out of the hand it bounces off
                       every raycast surface (`marks.segment`, glass and doors too), rolls out, lies still (placed), and is
                       caught when it passes the hand (or E). `Hoop`: a portable hoop on the asphalt west of our entrance,
                       up while the ball is out of its holder (rises like the Nerf target), analytic collision (rim, board,
                       pole, base); down through the rim = a basket (stats baskets / threes from beyond `three` m)
src/marks.js           marks on surfaces (MARKS, #96): `hit(from, to)` = first surface on a segment (glass, doors, lids
                       → none; the cat → meow), `add(kind, hit)` / `burn(hit)`; one ring buffer, an InstancedMesh per
                       kind (burn, glow, star, butterfly, splash) with a per-instance fade, a Points puff of smoke;
                       `magic(hit, eye)` = the wands' stars + fluttering butterflies (#97); darts splash paint (#98)
                       #1925: Flutter uses a stable body strip and two wing hinges in the same finite instanced mesh;
                       butterflymodel.js has Foundry's butterflies (#3559) and the 64px painted mark (BUTTERFLY).
                       Pool/fade/orbit/colours remain unchanged; the folded depth uses the same small scale as X/Y.
                       Before a cold TriGrid is built, private conservative position bounds reject distant static meshes (#715);
                       furniture invalidation clears both that bound and the triangle grid. Authored geometry boxes stay intact.
                       Physical rays include DetailCuller's shared hidden-render layer (#805); semantic ancestor visibility,
                       held/protected breakability and normal renderer/focus layers retain their existing policies.
src/breaking.js        shooting things to pieces (#263, BREAK): glasses, bottles, cups, the jug and the beer are registered
                       (`breaker.add(item, kind)`); Marks.hit with `{ weapon }` (rifle / dart / saber / wand; `glass: true`)
                       passes through ordinary transparent props. Production window panes registered with
                       `userData.projectileBarrier` stop weapon hits, including rifle and dart impacts. An open sash
                       moves with its pane, leaving the opening clear. Non-weapon physical queries keep their prior
                       glass policy. Regression coverage: `tools/combatworldtest.html` and
                       `tools/marksphysicstest.html`. Breakable kinds: `item.shatter()` (Holdable: hidden, no E target; a cup goes 'spare'), shards in two pooled
                       InstancedMeshes (glass / china) that bounce once and fade, a 'splash' of what it held, sfx.shatter,
                       a cat near meows; `mend()` after BREAK.back s or F. Stats shattered (first per kind) + shatterRange
                       (`Breaker.points`: distance × weapon)
src/trigrid.js         world-space triangle grid per big static mesh, so short segment hits skip three's full raycast
                       #1593: fine 0.5 m cells are refined lazily per 8 m tile (TILE = 16 cells), so a whole-site mesh (terrain,
                       south land, facades) whose bounds contain the flat no longer gets millions of cell arrays on the first short
                       indoor segment. Möblera om's per-frame wall check (`marks.hit`) retained ~410 MB that way on the phone profile.
                       Cell membership/order and hit visit order are unchanged (tools/trigridcopytest.cjs: exact hit parity with a336e30).
src/remote.js          the TV remote on the coffee table (REMOTE), a Holdable: click opens shared film choice;
                       right click / ⏻ = ordinary power or shared-film controls, with the existing wall/reach ray
src/nerfmodels.js      #3567: Foundry's blasters, dart, bandolier, goggles and sabre hilt (realism-foundry-3d/toys.js) in our colours and frame: barrel
                       along −z, the grip at TOYS.nerf.grip. On the wall each is one light mesh (2.2–4.2 k triangles); in the hand the near level in
                       parts (17–36 k, a phone keeps the light one), whose trigger, slide and drum follow the shot. Hooks measured on Foundry's outlines.
                       Checks: `node --test tools/nerfmodels.test.mjs`, `tools/nerfboard3562browser.cjs` (the board, and with `game` in the hand)
src/toys.js            Nerf blasters (#236: pistol, drum, long; the models: nerfmodels.js) + darts (Sovrum 2), magic wands + sparkles (Sovrum 3), the flashlight
                       (#604: on top of the fuse box in the hall's EL/C cabinet; one always-present SpotLight), all Holdables (TOYS)
src/power.js           the power cut (#604, POWER): the fuse box in the open EL/C cabinet (an invisible pick box, kind 'fusebox')
                       buzzes, flickers the lamps, bangs; Kv. Lunden dark until the action button is held on it POWER.repair s
src/drawing.js         crayon drawing on the paper on the Sovrum 3 desk (DRAWING): canvas texture, drawing mode
                       (view down, pointer free, palette #draw-panel, 1–9, E/Esc back), saved in localStorage;
                       "Ta teckningen" / T takes the sheet into the hand (a blank one stays), E on the desk puts it back
                       #3503: `lieOn(desk)` makes the sheet a child of its desk (main.js, before the saved layout is applied), so a
                       move, a turn, Förrådet, the preview and F take it along; `spot` = where it is in the world (never
                       `paper.position`), and the drawing view follows it. Drawing ends if someone puts the desk away.
                       Tests: src/drawing.test.mjs, tools/deskpaper3503browser.cjs
src/posters.js         drawings taped up (#176): HeldDrawing (the sheet in the hand, shares setHeld) and Posters — E on a
                       wall (near a wall outline, or a material with userData.poster) / the fridge or
                       freezer door (child of the door, swings with it) tapes it up if the whole sheet lies flat on one
                       mesh (9 probes); also the underside of a top bunk (material userData.posterCeiling, #199: facing
                       down, the picture's top = the viewer's screen-up, rec.up; within REST.reach.lie when lying in the
                       lower bunk); one plane + canvas texture with tape per poster; max DRAWING.maxPosted; IndexedDB
                       'lunden'/'drawings'
                       E on a poster (kind 'poster') opens #poster-panel (#177, reading mode): Släng (S) / Ta ner (T) /
                       Stäng (E, Esc, ×); Ta ner keeps its id, put back without taping = back up where it was
                       HOME_DRAWINGS (#618, #1099, config): the home's own drawings are ordinary drawings (`p.home`): Släng /
                       Ta ner / tape elsewhere, count towards maxPosted; local only (never onPut/onDelete, addRemote refuses
                       them, cloud.js sync skips them, so the 24 h expiry cannot touch them); a moved one is stored in
                       IndexedDB under its fixed id with its config picture/date; one not stored goes up at its default spot
                       on `load()`; put back from the hand it is rehung, never the desk sheet; `posters.own` = the visitors'
                       ones (tests). Empty since #1883: "Till mamma" is a framed FURNITURE `pictures` piece (furniture.md).
                       RETIRED_HOME_DRAWINGS (#1883): `load()` deletes a stored record with such an id instead of hanging
                       it, `addRemote` and `HeldDrawing.loadStowed` refuse it, so an old save never shows it as a drawing
                       next to its frame; tools/framedmammatest.html
src/paperball.js       a drawing thrown away (#177): crumpled in front of the camera, thrown, bounces on the floor (walls:
                       the level's collision segments), shrinks away after DRAWING.ballSeconds; not saved
src/calendar.js        the cat calendar (CALENDAR): a cat per month, the days, the chosen date; #cal-panel picks it
src/todo.js            the TODO post-its on the fridge door (#340, TODO_NOTES): loadTodo (data/todo.json, else
                       todo.sample.json), sorted by `byPriority` (high → medium → low, oldest first; no `prio` = low,
                       #431), `cleanTitle` (an issue title → a short phrase), one canvas atlas on one plane (a child of
                       the door, kept clear of drawings via posters.reserved); each note: the text, `#N` small top right,
                       a muted "pågår ✓", 🐞 / ★. Only a teaser (#431): no E target (the plane is out of raycasts), no
                       list to read; F keeps them
tools/todo.py          the open issues → data/todo.json at publish time (stamp.sh); `Lapp:` line, kind, in-progress,
                       `prio` from the `priority: …` label (none = low, for the post-its only), sorted like loadTodo
src/keycabinet.js      the IKEA LINDBYN mirror Ø 110 (living room since #205), the hall's IKEA NISSEDAL mirror (#226; a second upstairs, #332), IKEA SKOGSGRÄNSEN
                       over the secretary (#265, `SKOGSGRANSEN`: tinted glass + a tint overlay, copper bars below the horizon)
                       + the hall's Solstickan key cabinet (E) with the Renault key (E → beep beep);
                       the cabinet is in world.lids, the key (world.carKey) a target only while it is open
src/turbo.js           Kaffeturbo (#217, TURBO): TURBO.cups cups' worth of coffee (cups.js passes the coffee per sip) within
                       TURBO.window real seconds → `player.boost` = TURBO.speed (indoors too) for TURBO.seconds, the fov wider,
                       #turbo ("Kaffeturbo!" pops, then a small label with a bar) + #turbo-edge rainbow glow, our own
                       CC0 chiptune (generated fallback; Sonos ducked meanwhile); real time (`turbo.now`), `&turbo`
src/statspanel.js      interactive statistics (#886): Tab opens while held; releasing it closes. T pins the panel;
                       Tab/Shift-Tab then move focus inside it. Wheel, touch drag, arrows, PageUp/Down and Home/End
                       scroll the vertically constrained contents; existing ✕ and Escape close. Opening releases
                       pointer lock, held trigger/joystick and gameplay keys. It pauses movement/focus actions,
                       without opening the pause menu or disconnecting the room. Mouse return requires the existing
                       return affordance (click or Enter/Space); touch resumes its existing mode.
src/stats.js           visitor statistics (localStorage), "+1" badges per event, the HUD panel
                       (hidden; Tab held / T / the settings row shows it; touch, #245: narrower than the right-hand controls, scrolls with a
                       finger — touch.js ignores #stats — ⤢ full screen in columns, ✕ closes; rows go into #stats-body)
                       The score (#197/#198): `totalScore()` from SCORE in config shows top left (#score, `renderScore` after
                       every count) with a "+N" when it grows. Balanced (the user): you can grind for ever, but easy repeats give
                       little and rare / hard things a lot — `each` = points per event, `first` = per distinct thing the first
                       time (`bump(key, n, id)`, main.js `idOf(thing)` = name + position; doors, lamps, seats, taps, fronts,
                       songs, rooms, new cat coats) and `again` (fractions) every time after, `breeds` = per cat by how rare
                       its breed is, `secrets` = per surprise kind (+ rare kinds); `rawScore()` unrounded. Repeats show no badge
                       Reset (#712) deletes old own keys before restoring fresh defaults in the same exported stats object,
                       so dynamic/obsolete counters cannot retain points. It renders zero and saves immediately.
                       tools/statsresettest.html checks actual stats/score modules, object identity, dynamic counters,
                       repeated reset, persisted snapshot and actual reload without the apartment bootstrap.
                       Deductions (#288, SCORE.penalties, `penalize(key, sub)`): the fridge/freezer door alarm (and more while it
                       beeps), food burnt, the smoke alarm, a spill (E on a full glass/cup with a pourer: it runs over, a splash),
                       a cat shot / cut / hit (by weapon); a red "−N reason" by the score, `stats.penalties` counts, the "Avdrag"
                       row; a deduction takes at most what the score has (`penaltyPoints`): never below 0, no debt. The
                       leaderboard gets the net score (the Worker keeps each row's best; anonymous players have a row too, #677: see storage.md)
tools/walktest.html    headless movement test (+ #355: round the block, the stairs, the recess, the portik, sprint, nearestFree; #417: garage door → the
                       turn → the big hall → our stall → the basement door → the Hisshall; #415: the portik → down the stairwell → the garage lobby → up to
                       våning 3 → the loftgång)
tools/touchtest.html   headless touch-input test (synthetic pointer events); the choice menu (#367, &life): the butter's two rows as
                       buttons, a tap opens it without turning the view, a number / E pick, one action = the usual button, slice → plate
tools/measuretest.html headless test of the tape measure (wall to wall in the living room)
tools/scoretest.html   headless test: points from 0, a door (again: a little), the grill, a fish finger the cat eats, cats by breed
                       (+ a new coat), 100 sips (no cap), a basket / a three, secret kinds (+ rare), the balance; deductions (#288):
                       the fridge alarm (+ longer, the note pauses the freezer), a burnt fish finger, the smoke alarm, a spill, the cat
                       shot (hiss, flight, once, no cat for a while), never below 0 / no debt, the red "−N"; reset
tools/todotest.html    headless test of the TODO post-its (#340): the sample loads, sorted by priority (no label = low,
                       #431), on the fridge door (swing with it), no E target / no panel, no drawing over them, F keeps
                       them, cleanTitle
tools/keytest.html     headless test of the hall key cabinet: open, car key reachable only then, beep; the car starts in its stall (#358),
                       comes out through the opened garage door, parks, leaves back into its stall, the door shuts
tools/clicktest.html   headless test of left click as E (#443): nothing under #arm, the freezer and a fish finger by click, put down on
                       the table where the ghost showed, a blocked target nothing, eaten by click / right click with nothing in focus,
                       the rifle still shoots at the freezer, seated a click does not stand you up, the remote's right click = power
tools/tostarttest.html headless test of the menu's "Gå till startplatsen" (#665, `goToStart` in main.js): only the place changes —
                       up from a seat / bed / the car (`standUp`), off a wall / strand, a web on its way sticks to nothing, out of
                       a lift (it rides on alone), the basement, a visited flat, the air (jetpack / suit) — to START on the ground;
                       the clock, the date, what you hold, the jetpack / suit and crouching carry on. The start screen's
                       "Börja från start" (#restart) still sets the clock to now (`realNow`)
tools/esctest.html     headless test of Esc on the start screen (click-to-start cover, ignored over the note)
tools/crouchtest.html  headless test: C crouches (Ctrl too, other Ctrl shortcuts prevented), seated C stands up, leaving mid-visit
                       asks (beforeunload), not on the start screen nor on a new-version reload (#274)
tools/papertest.html   headless test: each toilet's paper holder — pull sheets out (the roll turns, max 4), tear the strip into the hand
                       (pulling blocked), throw it in the toilet (the lid opens, it flushes, counted, swirls away), F refills (#426)
tools/resttest.html    headless test (#900: Olof is car-only, with no indoor seat reservations): sit on every seat and lie in every bed (spot, no walking, up again looking the same way;
                       head turned, old spot behind: up in front, #202; every spot ahead / turned, from behind: free floor, #302; in every bed the eye clear of the bedding, #308; no two bedding surfaces within 1.5 mm, #335)
tools/stucktest.html   headless test (#314): a 5 cm scan of both floors (doors open; the free floor in one piece, pockets out of
                       reach listed), getting up from every seat / bed with the old spot inside it, F putting the sofa / bed back
                       round you, the car parking on you, the hoop rising under you, a door shut on you, a resume record in the bed
tools/falltest.html    headless test (#361): a 2.5 m drop is soft, a 5 m drop hurts (red, black, no walking, awake at checked outdoor ground,
                       counted + a deduction); the stair up / down (also crouched), the ramp,

tools/falltest.html    actual app/World fall regression (#869): 2.5 m soft, first lower fall survives in place with half shared lives,
                       second lower fall dies/red/black/no walking/safe wake, high fall dies from full; existing penalty/jolt/fade;
                       the stair up / down (also crouched), the ramp,
                       the outdoor stairs (#355), out of the top bunk, a resume record: no free fall
tools/jetpacktest.html headless test (#359): the jetpack on its hook in the portik room, E puts it on (hands free, HUD), Space lifts
                       (the climb cap, flames, heat, the first flight counted), letting go falls, a soft landing, the ceiling, C down faster,
                       OUTDOOR's edge, onto Hus C's roof (counted), stood down there and on again, keep.js round trip, Hus L / Hus A hold,
                       overheating cuts out, a cut high up hurts (home on its hook), in through the front door = stood down outside,
                       F home, touch ⬆ and "Ta av dig jetpacken"
tools/spidersuittest.html headless test (#597): the suit in the MALM drawer (no target through the shut drawer), E on, indoors no
                       climbing, laid on the floor and on again, keep.js round trip, onto Hus C's façade (W up, D sideways, S down,
                       Space lets go unhurt), up and over onto its roof, the area's edge not climbable, webs stick (max, gone after
                       `life`), F home, the `spiderman` cheat, touch: the stick climbs, 🕸 shoots, "Ta av dig dräkten";
                       #600: an 8 m drop is soft in the suit, Space jumps high (once per press), a web on the façade pulls you up
                       to it onto the wall, one held back by the pergola lets go, Space mid-swing flies on and lands unhurt, a
                       web on the street pulls you there; the jump button (right of 🧎) jumps; without the suit 8 m hurts;
                       #636: both hands climb (direction, tempo, resting grip), the web pose after a shot at the sky, both arms swinging;
                       (#1471: landing on / climbing onto the Å-husen's upper loggias, and the climb held under a loggia slab
                       overhead, are tools/loggia1471test.cjs)
                       the jump button stays without the suit; the low jump (#696: ~0.7 m, plain landing) with Space and the button, no web / no
                       climbing without the suit; the hedge holds a walker (z −3.64) and is cleared by Space from its edge with the suit
                       (walking) and without it at a sprint (Shift); indoors on both levels the head stays under the ceiling (suit or not), lower under the soffit,
                       back on the tread on flight A, `restY()` mid-jump, no jump in the stairwell
tools/sabertest.html   headless test: take the lightsaber, swing it, hang it back
tools/toystest.html    headless test: blaster (dart lands), wand (sparkles), flashlight (in the EL/C cabinet, beam follows the view)
tools/powertest.html   headless test (#604): the fuse box only with its cabinet open, buzz + flicker, bang, what goes dark and what
                       stays lit, the TV refused, touch hold to mend (paused on release / looking away), lamps back, a reload has power
tools/wandtest.html    headless test: a wand's magic on the wall (stars + butterflies), none in the sky, gone after a while
tools/nerfcombattest.html scoped Nerf range/trajectory/confirmed-audio and deferred-shot lifecycle fixture (#714)
tools/nerftest.html    headless test: a dart leaves a paint splash in the blaster's colour on the wall, drops, fades
tools/targettest.html  headless test: target points (rings × distance bonus), a dart in the bullseye, E clears the score;
                       down in the ground empty-handed, up with a blaster / the saber / a wand (#179); #1708: a bullseye is +10
                       in stats.target but only a few game points
tools/targetscoretest.mjs node test (#1708): `TARGET_SCORE` (src/config.js, src/targetscore.js): 0.1 game point per target point,
                       30 a local day for every weapon, older saves converted once; the server cannot see the source, so its
                       SCORE_RATE cap is unchanged
tools/booktest.html    headless test: take the book, read, turn pages, close, put it down, back on the side table
tools/holdtest.html    headless test: put things down (coffee table, dining table, floor), one at a time (#1954: the saber may be carried), F → home
                       (#1962: the apple's last bite leaves its core in the hand, thrown away with `discard`; the eat loop is bounded); the preview
                       (#368): the cup's ghost on the grid inside the table, ⟳ / R turn 45°, looking away cancels, down as the ghost;
                       the hand (#195): hidden when empty, at the saber's grip, a reach out and back; Pingping (#269): take him
                       (both hands on his sides), a hug (squashed, counted), onto the sofa (not a cup), back in the bed, F
                       the fruit bowl (#326): an apple bitten three times then eaten (counted), a pear on the dining table, an
                       orange back in the bowl, a cup not into it, F refills it
tools/drawtest.html    headless test: drawing mode, a crayon line from pointer events, clear, E back, saved
tools/baskettest.html  headless test: the daybed's drawers (shoes, hair things), take the ball → the hoop rises, dribble and
                       catch, a throw at the wall stays in the room, shots from 4 m (a basket) and 7.5 m (a three), a miss, F
tools/rifletest.html   headless test: the AK-47 rides with its drawer, 30 shots of automatic fire leave bullet holes, reload,
                       the magazine on the floor, a click = one shot, a shot in the lawn target scores, F
tools/turbotest.html   headless test: Kaffeturbo with an injected clock — three cups in five minutes (not spread out, not milk /
                       whisky), faster indoors, the text, more coffee adds time, over again; `walktest.html?turbo` walks at that pace
tools/calendartest.html headless test: today's date at the start, pick a date on the calendar, the sun follows
```

## Recent implementation notes

Sovrum 4's posters (#493): separate unmerged planes with stable per-art ids (suffix poster-nova/moon/bloom/lumi/starlyt). src/layoutmigrations.js retires only the former group id from cached and shared layouts, restoring default posters without overwriting later individual moves. Worker persists migration once and rejects writes by old group clients.

Artwork across storeys (#494): pictures/painting/individual kposters validate the entire preview against the destination floor and ceiling. Their current movable level is inferred from saved world Y in the disjoint LEVELS intervals on every apply, while homeLevel/home retain their original storey and matrix. Stable ids and layout schema remain unchanged; shared config item.level is never mutated. tools/artleveltest.html verifies both directions, destination selection, boundaries, reach, cancel, shared sync/reload and original restore.

Interaction target highlight (#513, corrected by #531): src/interactionoutline.js keeps the existing target/owner API but now raises only the active physical target's outgoing linear light by INTERACTION_OUTLINE.brightness (1.12). No edge geometry, topology cache, contour lines or extra draws remain. Temporary private shader materials forward live appearance properties to the originals, preserving lamp/appliance changes through stored references or mesh.material, textures and existing onBeforeCompile hooks (including lamp washes); #548 delegates periodic lamp shader discovery to the original source rather than decorating the focus wrapper twice; target change, blocked focus or clear restores the exact original material and disposes temporary clones. Original meshes and ordinary depth testing handle occlusion and animated leaves/drawers. Instanced figure shaders select gl_InstanceID so focusing one instance never highlights every one (the greetable neighbours it was made for are gone since #670; the mechanism stays generic). Invisible pick boxes use their existing physical outlineRoot/outlineOwner; selected allowed action rows, desktop/touch focus and rearrangement remain synchronized. tools/interactionoutlinetest.html checks actual utensil/leaf/drawer targets, exact restoration, stable allocation, contrasting background pixels, smooth detailed geometry, shared neighbours, wall occlusion, zero extra draws and actual selected-instance shader pixels; returnmarkerstest guards the separate placement/return preview outlines.

HUD controls (#525): src/hudicons.js supplies own 24 px/1.7-stroke SVGs and idempotent setIcon/setPressed helpers. initHudIcons inventories fixed HUD shortcuts, relevant panel controls/close icons and jet/vacuum indicator symbols. main.js keeps text actions and maps the held basketball alternate action separately; Sonos/ClockPanel/BlindPanel render current state/direction icons; the cat binder panel (#1255, was BoardPanel; photo menu with Spara / Kasta / enlarged view #1257) uses plain labelled text buttons and dynamic calendar/task buttons share the same surfaces. CSS vars in src/hudicons.css control neutral glass/edge/2 px blur; text/icon opacity stays 1, >=48 px icon targets, distinct pressed/active/disabled/focus states, @supports and hud-no-blur fallback. SVGs never intercept pointers. No renderer passes or icon library. Drawing palette represents real ink colors. docs/validation/issue-525/README.md inventories controls and day/night/snow/mobile/desktop before/after. hudiconstest checks accessibility, touch area, real button/alternate actions, state icons and fallback draw counts; touchtest/clocktest/blindtest/sonostest/bindertest/calendartest/taskstest guard existing behavior.

Top-right segmented badge (#582, unified by #707): `#hud-top` holds only the pause button (#3407, the user); statistics, sound and furniture are rows in Inställningar (`#stats-btn`, `#mute`, `#furniture-btn`, `setMenuSwitch` in hudicons.js), and the keys Tab / T, M and F still work. src/hudicons.css gives touch and desktop the same fixed shell and square transparent segments, dividers and pressed/active/focus states. touch.js ignores look drags starting on the group. Shared badge variables and responsive layout are described under #707 below; hudiconstest covers actual button handlers, and hudlayouttest checks layout without the game renderer.

## Input notes

- A visit starts outside, ~12 m in front of the entrance façade facing the house (`START` in config);
  the walkable outdoor area is `OUTDOOR` (#355): the whole block — in front of Hus L, behind it (our patio, out through
  the gap in the hedge), through the portik, round Hus A, B and C and down the stairs to the park level and the garage
  drive; Hus L's row is a wall except our façades; the neighbours' screen walls and hedges collide
  (`exterior.userData.segments`). walktest walks from `START` in through the front door and round the block.

- Start screen has two buttons: *Mus & tangentbord* (pointer lock) and *Touch* (joystick).
  A Surface has both, so the visitor chooses. Touch-only devices (`(pointer: coarse) and
  (hover: none)` → `body.phone`, set by an inline script in index.html) get a short start screen:
  no key list, one *Börja* button (= Touch). `&phone` forces it for screenshots.
- Esc on the start screen = *Mus & tangentbord*. Browsers don't treat Esc as a user activation, so
  it can't call requestPointerLock/start audio: it hides the start screen and shows `#arm` (see-through, a small "Klicka för att styra med musen" line, #190);
  the next click runs the same `startMouse()`. A refused pointer lock is retried once while the click still counts as a
  gesture, else `#arm` — never the start screen again. Ignored for 0.7 s after Esc frees the
  mouse and while the install sheet, note, board or rotate overlay is up (`tools/esctest.html`).
- App name everywhere (title, manifest name/short_name, apple-mobile-web-app-title): "Kv. Lunden L1007".
- iPhone (Safari/Chrome) can't go fullscreen, and the browser bars shifted the tap targets of the
  bottom-right buttons; `src/install.js` asks to add the page to the home screen first (skippable
  per session). The page uses `viewport-fit=cover` with `--sl/--sr/--st/--sb` safe-area insets on
  every HUD element, and `body` is `position: fixed` so iOS never scrolls/zooms it.
- Phones/tablets: the Touch button goes fullscreen and calls `screen.orientation.lock('landscape')`
  (Android); in portrait with a coarse pointer (≤ 1100 px wide) a "rotate" overlay covers the page
  (iOS can't lock). Headless Chrome doesn't emulate `pointer: coarse` — test the overlay by hand.
- Sprint (#43, #546, #1832): Shift or the touch stick past `PLAYER.sprintStick` runs at `PLAYER.runOutdoor` (4.8 m/s, +50% gameplay guess) outdoors. Ordinary walking stays1.6 m/s; flats, garage, hidden room and all stair cores retain `PLAYER.run` (3.2 m/s). `Player.runSpeed` uses the actual indoor/outdoor classification; `world.core.contains` includes attached A/B/C cores as well as L. Crossing a doorway changes the selected sprint pace. The stick knob turns green and footsteps use the existing longer stride. Movement retains5cm collision substeps. `tools/outdoorsprinttest.mjs`, `tools/walktest.html?sprint` and the native-input `tools/outdoorsprintbrowser.cjs` cover pace, shared indoor boundaries and stopping at thin walls. [Result images](../verification/1832/).
- Jump (#600, #636): Space / the touch ⤒ button (#jump-btn; hud icon 'jump'), always visible on touch.
  It sits straight above the primary pill, right of crouch, nearest the resting thumb; see [thumb-arc placement (#1089)](#thumb-arc-placement-1089-part-3-of-1082)
  for current target sizes, safe-area placement and equipment cells. A press, not a hold. Outdoors and indoors, off the floor, a stair tread, a roof; never with
  the jetpack (its own ⬆), in the stairwell / lift, not while kneeling to pet the cat, not without room to stand. The head stops under the ceiling
  (`ceilingAt`), so an indoor jump with the suit is at most ~1.1 m on Entréplan (RH 3.0), 0.95 m on Övreplan (2.8), 0.65 m under the 2.5 m soffits; the plain jump (#696, `PLAYER.jump` 3.7 m/s ≈ 0.70 m, *guess*) is under every ceiling, so it is never stopped by one (tools/spidersuittest.html measures both apexes).
  The clipped entrance hedge is a low collision obstacle (0.58 m, `SITE.life.strip.hedge`) that the plain jump clears at a sprint
  (#696 lowered it: at 3.7 m/s the feet stay above `top − hurdle` (hurdle 0.22) for ~0.5 s, ≈ 0.84 m of walk against the hedge's 0.88 m of
  path, so a walk just fails and a sprint clears it (3.2 m/s in the original #696 proof, now4.8 m/s outdoors); the suit's jump walks over it. The path is the
  body's radius on both sides + its 0.44 m depth). Space is always `preventDefault`ed in play (it never scrolls
  or presses a focused button) and the Space that stands you up from a seat is no jump.
  #693, #699: landing on low things (`STAND_ON` in config.js: sofa, armchair and ottoman at 0.45 m, the TV bench 0.74 m, the IDANÄS bed 0.64 m (+ a rug's few cm), Sovrum 4's daybed 0.59 m; the courtyard's benches 0.46 m; #701 the patio lounge's seat cushions 0.42 m and its slatted table 0.40 m, the courtyard's four raised beds 0.5 m; #702 the living room's coffee table 0.47 m): the plain
  jump reaches them, the suit's jump goes far above; tables (0.75 m), shelves, walls and fences are no platforms (a wall keeps its
  plain collision). Only a footprint rectangle without `solid: true` is standable (#699): the builders mark the sofa's / armchair's
  backrest strip and arms (`seatRects`), the bed's headboard and the daybed's back and ends `solid` (walls as before; the daybed is
  entered from its open front, the bed from the sides / foot; rearrange.js `refresh` honours the flag too). The TV on the TV
  bench has no footprint of its own, so it never blocks the bench top (you walk through its picture, *guess*). The bed and daybed
  heights follow the models' mattress tops (*guess*, 0.45 m step + 0.7 m apex + 0.22 hurdle reach ≈ 0.9 m at most). Left out on
  purpose: the MYDAL bunks (the lower mattress top 0.32 m is under the top bunk's 1.1 m base: no head room). The 1.8 m fence
  behind the bench (bench 0.46 + jump 0.7 does not clear it) is the user's call (#699), untouched.
  #701, #702 (outdoors and the rest of indoors): the patio's Verona lounge (patio.js `veronasofa`: its backs and arm strips are
  `solid`, the seats and the backless divans are standable), the slatted table, the coffee table and the courtyard's raised beds
  (courtyard.js `BED_Y`, `solid(…, BED_Y)`: they had no collision at all, you walked through the timber box) are platforms. No
  new per-frame cost: the platform list is built once in `setFurniture` and `groundAt` tests the bounding box first. Deliberately
  not platforms, with the reason: **kerbs** (granite 10 cm proud, the car park's concrete edges 5 cm) are under `PLAYER.stepUp`
  (0.45 m), you simply walk up on them and they have no collision; the street has no other low fixed object (the bus stop is a
  sign, cars / bike racks are > 1 m, the bollards Ø 14 cm caps at 0.8 m); the neighbours' hedges (1.1 m) and screen walls, the
  dining table (0.72–0.76 m, cups stand on it) and the patio's planters / cushion box (its lid moves) stay walls / obstacles;
  indoors the kitchen worktops are 0.9 m + a 3 cm counter = 0.93 m (just over the ~0.92 m reach) and the plinth is recessed under
  the carcass (no surface), the bedside tables are 40 cm tops with a lamp on them, the chairs have backs. Reconsider these only
  with a taller jump or measured plinths.
- Crouch (#70): hold Ctrl (or the 🧎 toggle on touch) → eye `PLAYER.crouchEye` 0.95 m at `crouchSpeed` (50 %),
  no sprint; you only stand up again where there is head room (`roomToStand`: not under the stair's
  upper flight). Released on blur / losing pointer lock so nobody gets stuck down.
  #274: the documented key is **C** (seated, C gets you up instead; its auto-repeats don't crouch), because Ctrl + W
  = the browser's close-tab, which a page cannot `preventDefault`. Ctrl still crouches, and while it is held other
  Ctrl shortcuts are prevented. In fullscreen made by the page (Touch start) `navigator.keyboard.lock(GAME_KEYS)`
  (Chromium) captures them, Ctrl+W too; released on leaving fullscreen. Mouse & keyboard is not forced fullscreen.
  Fallback: a `beforeunload` guard while visiting (not on the start screen); the page's own reloads (autoReload,
  "Ladda om") set `reloading` and pass.
- Never stuck (#314): `player.isFree(x, z, level)` = clear of every segment (walls, doors, furniture, moving parts) by the
  radius + a margin, inside no `obstacles()` (furniture footprints + `world.movingPolys`: the parked car, the hoop's base) and
  not in the stair hole. Collision is segments only, so a visitor put inside an obstacle (F putting the furniture back, the car
  parking on you, the hoop rising, a resume record) could never leave: `unstick()` (first thing in `Player.update`) glides
  them at `PLAYER.unstick` to `nearestFree` (spiral search, not through a wall or door); a resume does it at once. `&debug`
  logs each one. The gap at the foot of the double bed (past RÅGRUND) to the window side is only ~8 cm wider than the
  visitor: passable, but aim for it.
- Sit / lie (#71/#72, `src/rest.js`, `REST`): builders put `userData.rest = { kind: 'sit'|'lie', name, verb,
  spots }` (local x, seat/mattress y, z, optional dir); buildFurniture turns them into E targets
  (`world.furnitureTargets`). E picks the spot nearest the look ray (not one the cat sits on), the camera
  glides there (lying: looking at the ceiling), walking is off and looking is clamped; E / "Res dig" puts
  you back where you stood (including upstairs: `spawn()` alone would drop you to Entréplan), looking the way you looked while
  seated (lying: level); if your old spot is behind you, on a free spot in front (`standSpot`, #202); a spot counts as free only outside every furniture
  footprint (`levels[i].footprints`) and reached from the seat through no wall, window or other piece (`standFree`, #302: not on / over
  the dining table), else the old spot, else the nearest free one all round, else the nearest free floor; out of a bed the old
  spot whenever it is free (#314). While sitting / lying (#184) the
  focus works as standing but within `REST.reach` of the eye (not the seat itself, nothing to sit on): take the remote
  from the sofa, the book from the armchair, put things down within reach; E with nothing in reach, Space / C or the
  touch "Res dig" button (#stand-btn) get you up, keeping what is in the hand. Seats: the
  sofa (3 + the chaise), armchair, 4 dining chairs, the lounge sofa (3), RÅGRUND; beds: the double bed (2
  sides), both bunks (lower/upper), the daybed. F stands you up first.
- Courtyard swings (#1413): both existing seats are individual `restTarget` sit spots. `courtyard.updateSwings` rotates only their rubber seats and chains around the fixed beam while updating each pick box and rest eye/aim position. The moving vertices occupy fixed ranges in the existing toy/metal batches, preserving their materials and draw-call count; their positions and normals remain writable in phone low-memory mode. `Rest.update` follows the moving eye after the normal entry glide; `restState` reads that same spot for the avatar pose. E, Space, C and touch use the ordinary stand path, with its free-ground check. Menu teleport, death/respawn and another rest end the active swing through the existing rest path. The stand, foot collision and playground routes remain fixed; sitting on a swing does not grant the generic first-seat score. `COURTYARD.swing.angle/period/returnRate` are gameplay *guesses*.
- Left click as E (#443, #568, main.js `click`, the only place it is decided; touch keeps its buttons): reading the book, the
  next page; in another panel nothing. Holding a weapon or the ball (`clickIsUse` on the class: the rifle, blasters, the
  saber, wands, the basketball) a click always fires / throws. Otherwise, with something in focus a click is E on it (open,
  take, put down where the ghost shows, pour, sit, pet, greet, the menu's marked row) — a blocked target: nothing (spilling
  is E's only); with nothing in focus it uses what you hold (eat, drink, hug, read, light), empty-handed or seated nothing
  (E / Space / C get you up). The jetpack's "stand it down" fallback is E's only. Right click = the held thing's `useAlt`
  (the remote's power, the ball's dribble) if it has one, else its use (eat, drink …). Simple actions leave the crosshair clear (#3154).
  Keep the menu for multiple choices, refusal and progress messages, and the extra controls when clicking and E
  differ or a right click does something else. Touch retains its action button. The mousedown that
  takes the pointer lock (#arm, a click on the page) does nothing else: `locked` is still false then (tools/clicktest.html).
- GNOME's "disable touchpad while typing" (on by default) blocks touchpad look while a WASD key
  is held — not a bug in the app. Arrow keys ← → turn as a keyboard-only fallback.


HUD compass (#528): src/compass.js derives geographic bearing from camera world direction, clockwise from true north. DAY.planNorth=58 is the existing solar calibration from the north arrows in docs/peab/situationsplan.png and overview plans; positive YXZ yaw turns left so bearing=58−yaw. Red north arrow and N/Ö/S/V positions rotate, while letters counter-rotate to stay upright. Looking vertically keeps the last useful bearing. A small neutral glass surface uses safe-area insets. #767 puts it directly left of the right shortcut badge in `#hud-right`, with a 4 px gap and the shared `--badge-height` (50 px, 46 px at <=600 px). Cardinal text stays 10 px and uses the shared diameter for its radius. A ResizeObserver follows the grid/viewport and keeps the fixed lives centered below its measured compass position, including hidden-HUD startup. Centered update/reload/countdown messages hide it temporarily. No input capture, scene meshes, render passes, timers or persisted compass state. compasstest verifies cardinal directions, two turns, vertical view, movement/reload, phone/desktop, safe areas, control overlap and message priority.

Compass notifications (#541): Compass.update hides the compass whenever #badges has an event badge, including simultaneous badges and their fade-out. It returns after the last badge is removed by stats.js; bearing continues to update while hidden. Existing update/reload/countdown blockers still take precedence. compasstest uses actual stats.badge output for multiple desktop/touch widths, last-badge removal and real timed expiry.

Basement HUD (#549): main.js selects the garage/core label and room-statistics key before testing the apartment footprint. Storage directly beneath the kitchen therefore displays Förråd and records g:Förråd, while the kitchen above remains an Entréplan room. tools/basementhudtest.html covers both basement halves, the bike corridor, lift lobby, stairwell, apartment and street.

Console cheats (#514): `src/cheats.js` is the shared command catalogue for execution and bike-room writing. All nine public commands (`spiderman` since #597, `städa` since #1564) list code and Swedish meaning; the two private inputs are verified by `src/privatecodes.js` and excluded from the public catalogue/list (#856). #724: nothing in the player-facing UI hints that codes exist (control row, console label "Kommando", empty message line; no word "fusk" in shown text). The graffiti (`cheatList()` / `publicCheats()`, one source) is the only place listing the public codes. `help` is not a code: in the chat it lists only the ordinary commands (`COMMANDS` in `src/chat.js`: `/tysta`, `/prata`); every refused line, secret or not, gets the same `UNKNOWN` ("Okänt kommando."). The graffiti is drawn at 82 % ink and titled "psst..."; the note is read as "klottret". The existing console form stays available in the rearrangement menu. `src/cheatnote.js` renders one transparent marker-text plane on bikeNE's back west wall, added to the existing garage area/targets. A bundled 22 kB Kalam Bold Latin font (SIL OFL 1.1, attribution in data/fonts) loads with a two-second bound; no runtime third-party font request. CHEAT_NOTE dimensions/placement are explicit visual assumptions. The normal ray/read action opens a scrollable 17 px text dialog for phone/desktop, with E/Esc and a close button.

Commands use existing controllers: Lights.setAll, DayCycle.hour/update, Jetpack.putOn, SpiderSuit.putOn (`spiderman`, #597: anywhere, climbing still outdoors only) and original holdable paths. Jetpack refuses the flat interior with feedback, keeps roof restrictions and does not reset an already-worn pack's heat. Handsfree keeps the same item, uses valid original life storage/last placement or a grounded fallback, places ordinary holdables on a real surface, restores drawings through their existing desk path and parks paper in an existing toilet without flushing/hiding it. tools/cheattest.html covers the actual console, both secrets/public exclusion, repeated shortcuts, genuine ray reading and normal-home reload; rearrangeuitest still covers keyboard/touch console and edit controls.

Console catalogue cleanup (#565): `home` and its handler are removed; no restart/reset aliases exist. The retained commands provide cleanup, jetpack, time/lighting and hands-free shortcuts, plus the two secret rearrangement unlocks. Console opening, help and command responses never reveal the note location. The ordinary start/reset menu actions remain available. `tools/cheattest.html` rejects removed names (including case/whitespace variants) without changing player/inventory state and checks spoiler-free console output alongside the existing shortcuts and readable world note.

Chat (#675, `src/chat.js`): while the players' room is on (`ghosts.on` and not capped this month — the cloud is set, GHOSTS.enabled, no `?mp=0`) and not in rearrange mode, the same console (>_, § / Enter) opens as a slim bar at the top (`#terminal.chat`: no dark backdrop, title "Chatt", "Skicka"; a tap beside it closes). Decision on cheats: a line that is a code (exact, any case/spacing, the secret ones included) or starts with `/` (`/day`) is a command — `cheats.js isCommand`, run locally with its answer in the bar, never sent and never shown in the column; `/unknown` gets "Okänt kommando."; anything else is a chat line. the bike-room graffiti says "(i chatten: /kod)"; `/unknown` gets "Okänt kommando." (#724). A sent line closes the bar (Enter on an empty field just closes); a refused one keeps the text and says why (not connected, the client's rate limit = the room's: a burst of CHAT.burst then one per CHAT.everyMs). Text is cleaned like the room does (`cleanText`: control/zero-width/bidi out, whitespace folded, CHAT.max 140 characters, the JSON kept under the room's 256) and always shown with textContent; names as the room cleans them, "Anonym" without. The column `#chat-box` (left, under the badge and heat bars, z-index over the bar's transparent backdrop, `pointer-events: none`) shows as many complete messages as fit its actual available height, newest at the bottom, trimming the oldest when short of room (#765), each line ≤ 3 lines of text, fading over the last CHAT.fade s of CHAT.ttl (60 seconds); monotonic expiry is independent of capped render dt (#966); on touch it stops 150 px above the bottom (the stick's corner) and stays within 44 vw (the buttons are on the right). Main menu → Inställningar → `#menu-chat-setting` ("Visa chat: PÅ / AV") hides/shows both the log and ghost speech/typing bubbles immediately, retaining localStorage CHAT.hiddenKey (`lunden.chat.hidden`, '1' = AV) from older visits. It preserves messages, bubble TTL and outgoing typing state. The former HUD toggle is removed. Chat starts 4 CSS px inside the left safe area, with no toggle taking up row width. Actual wrapped row heights and gaps are remeasured on resize/orientation, visualViewport changes and container ResizeObserver callbacks; even while AV the retained log is trimmed to the current height. #966 preserves unexpired messages when height is temporarily zero, caps a wrapped row to usable space before trimming, and always retains the newest row even when the available pixels are less than its padding. If even one wrapped row exceeds the available space, its visible beginning is clipped to that space rather than discarding the new message; restoring height remeasures it. Server minute-limit refusals explicitly ask the player to wait up to a minute; the existing limits and reconnection protocol are unchanged. Without the room nothing of it shows and the console is the old cheat console. DOM only: no draw calls or textures. Tests: `cloudflare/players.test.mjs` (room limits, cleaning, cap) and `tools/chattest.cjs` (two pages against `cloudflare/dev.mjs`: send/receive as plain text, cheats stay local, rate limit, max lines, TTL, hide + count, phone layout clear of the buttons, screenshots).

Chat bubbles (#676, `src/chat.js`): while someone types in the chat bar, "skriver…" with three animated dots floats over their ghost for the others; their sent line replaces it as a bubble for the separate CHAT.bubbleTtl (10 seconds; #966), using monotonic elapsed time (a new line replaces the old: one bubble element per player). Only a flag goes to the room ({ t: 'k', on }, never the letters): on at the first key (`input` on the field, chat mode only), repeated every CHAT.typingAgain ms while still typing, off when sent (the room ends it with the line), when the bar closes, after CHAT.typingMs without a key or when the connection drops; someone else's goes off by itself after CHAT.typingStale ms without word and with their ghost (left, disconnected). The room passes a change (off always, on no sooner than 0.5 s, a refresh no sooner than 5 s). Bubbles reuse greet.js's `.say` bubble in the `#speech` layer (DOM, no draw calls or textures), placed CHAT.bubbleGap m over the name tag, full size within CHAT.bubbleNear m and smaller further away (down to CHAT.bubbleMin), hidden with the tag (far away, off screen) and behind walls (main.js `behindWall`). There is no own body in first person, so your own lines are in the column; the column holds only lines, never a "Du skriver…" row (#735: it used to stay after sending, because `send` cleared the flag without redrawing it, and the row is gone for good). The main-menu chat setting hides the bubbles together with the column (#765). Tests: `cloudflare/players.test.mjs` (typing flag limits) and `tools/chattest.cjs` (typing on/off, pause, closing, replacement, TTL, wall, leave, no extra 3D objects, screenshots).

Own mirror typing (#743): Chat supplies the existing Ghosts mirror hook with a predicate for an open, visible chat, a live room connection and a key within CHAT.typingMs. Only the own mirrored avatar gets a “Skriver” sprite; other players' bubbles remain DOM. Sending, closing, timeout, disconnect/reset or the menu's chat-hidden setting stops its visibility immediately. Reset uses Chat.stopTyping after room identity is cleared, so reconnecting cannot restore an old typing flag or queue an old-room off event. No own typing row is added to the chat column.

Chat filter and muting (#719): a short list of coarse words (`ROUGH` in `cloudflare/players.js` and `src/chatfilter.js`, kept equal by hand; `cloudflare/chat.test.mjs` compares them) becomes `***` as whole words in any case ("kukeliku", "horisont" stay): the room filters every line for everybody, the client shows its own line the same way and filters received ones once more. Muting is local and lasts until the page is reloaded (ghost ids change with every connection): in the chat bar `/tysta namn` hides that name's lines, "skriver…" and bubbles here ("Anonym" mutes every nameless player; not yourself), `/tysta` lists, `/prata namn` / `/prata` undoes one / all; `/help` in the chat adds these to the cheat list. Nothing is sent or stored; no report button (not needed now). `src/chat.js` `command` / `isMuted`, main.js handles them before cheats. Tests: `cloudflare/chat.test.mjs`, `tools/chattest.cjs`.

iPhone home-screen app (#3506): iOS sometimes lays the page out one status bar (59 pt) short of the screen, in both orientations, with `vh`/`lvh`
just as short (crash log: 393x793 of 393x852, 852x334 of 852x393), which showed the page background as a blue strip. A script in `index.html`'s head
compares `clientHeight` with `screen` (iPhone with `navigator.standalone` only, a gap of 2-100 px) on load, resize and rotation and sets
`html.short-page` and `--page-gap`; the body then reaches the screen's edge and is the containing block of every fixed element, the game surface
included. The crash log adds the gap to the window's height before judging the layout, and reports `layout` / `short-page` once a session with the
measures, so its message tells whether the page reached the edge (`canvas 393x852`). Top-layer `<dialog>`s still follow iOS's own height.
Test: `tools/shortpage3506browser.cjs` (a simulated iPhone; the iOS fault itself cannot be reproduced in Chromium).

Mobile viewport sizing (#567): the fixed `#game-canvas` uses plain `inset:0` + 100% CSS dimensions (no dvw/dvh: iOS WebKit can keep stale dynamic units after rotation). `bindGameViewport` starts immediately after renderer/camera creation, before fetching the plan or other scene data. It observes the canvas CSS box, updates only the drawing buffer with `setSize(w, h, false)` and derives the camera aspect from the same box. ResizeObserver catches late layout changes, and orientation events re-measure again after 120/350/800 ms; window/visual-viewport resize, orientation, fullscreen, pageshow and visibility events coalesce through requestAnimationFrame. Zero-size layouts retain the last valid projection and unchanged sizes do not allocate buffers. Adaptive pixel ratio stays under the existing controller. HUD safe-area rules and other canvases retain their own sizing. `tools/viewporttest.cjs` blocks the real plan request to exercise startup rotation, then verifies delayed CSS layout, repeated portrait/landscape transitions, buffer/aspect, adaptive resolution and real touch taps. Screen-space HUD code (joystick zone in `src/touch.js`, speech bubbles in `src/greet.js`/`src/nest.js`, `measure.update` in `src/main.js`) reads the exported `gameView` {w,h} from `src/viewport.js` (the canvas's real CSS size) and never `window.innerWidth/innerHeight`, which iOS leaves stale after rotation; `#stats` has no 100vh/100dvh height. Audited and left unchanged: `html, body {background:#bfd8ea}` (sky blue, never white), `body {position:fixed; inset:0}`, `viewport-fit=cover` + `--s*` safe-area vars, `100vh`/`100dvh` caps on cards/notes/panels (max-height only), `manifest.webmanifest` (`display:fullscreen`, `orientation:landscape`; iOS ignores both and uses `apple-mobile-web-app-capable` + `black-translucent`). A white area can only be the WKWebView's own backdrop outside the layout viewport (e.g. a stale layout width after rotation: left half game, right half white), which page CSS cannot colour; unproven without a device. `tools/viewporttest.cjs` also overrides `innerWidth/innerHeight` with stale values (startup and after loading) and checks the joystick zone. Physical Safari/Chrome device verification is still required; desktop touch emulation does not certify phone/PWA compositor behavior.

Power cut (#604): `src/power.js` `Power` is a small state machine on the EL/C cabinet's `fuse` (interior.js: the fuse box's plan points, the router's LED material). `on` → E / click / the action button "Pilla på elcentralen" → `buzz` (POWER.buzz s: sfx.mainsBuzz, `supply` jumps between dark and lit, small sparks; the target is blocked) → `off` (sfx.fuseBang, a big spark sprite, the router's LEDs dark). Mending is a hold, not a click: keydown E (not its auto-repeats, so the press that tripped it never mends), mousedown or the touch button's pointerdown start it; keyup E, mouseup, pointerup / cancel / leave and blur stop it; the touch `click` after pointerup is ignored for the fuse box. Progress counts only while the fuse box is in focus and **pauses** when let go (never lost: 30 s of holding is a lot on a phone); the prompt (shown on touch too while holding) has the % and a green bar (inline background). At POWER.repair s: sfx.breakerOn, power back. main.js carries the cut out: `lights.setSupply(power.supply)` each frame, `patio.supply`, `world.windowLights.update(…, power.on)`; `onCut` switches off TVs / the PC / laptops / Sonos / hob / hood, darkens the smart speakers (`nests.powered`), the TV's standby LED (`mains`), the stairwell (`core.setPower`, POWER.emergency) and the garage's sensors (`garage.powerOff`); `onRestore` undoes the device lights only (screens and music stay off). While it is out, E targets of the kinds in main.js `POWERED` (TV, PC, laptop, speakers, smart speakers, hob, hood, coffee maker, lift, garage door) say "Strömmen är borta" and the remote finds no TV. Nothing is saved: a reload always has power, and the switches / small lamps keep their own state through the cut (lights.js), so what was lit comes back lit. Appliances (#612): `onCut` / `onRestore` also call `mains(on)` on every `world.lids` entry that has one and on the dishwasher / washer / dryer programmes. The fridge and freezer (fridge.js: the lamp and the liner's glow dark, no door alarm) and the oven and microwave (ovens.js: no lamp) still open. A running Moccamaster (coffee.js), dishwasher (dishwasher.js) or washer / dryer (laundryprogramme.js: the panel dark) **pauses** with its switch still on and carries on with the time left when the power is back; none can be started without power ("Strömmen är borta"). The lift (core.js `Lift.mains`, via `core.setPower`) forgets its call, a moving car creeps down on its rescue drive (CORE.lift.rescue, *guess*) to the stop below and opens its doors there, so nobody is shut in; its light, display and buttons are dark.

Unified HUD badges (#707): `src/hudicons.css` owns both top shells: the same safe-area-aware top, height, radius, edge, shadow and single 2 px blur. The badges sit 4 px inside each safe-area edge (#766). The shared cell is 48 px (44 px at <=600 px), with prominent points spanning 2 cells, visitors 1, and the touch console 1. Time/weather (#970) share one column: the clock spans the upper half-height row, with the undivided weather icon + temperature below a continuous horizontal divider. Its width is 80 px on desktop and wider touch views, and 66 px at <=600 px (previous combined widths 120/97 px). Temperature keeps its existing 16/14 px type and accommodates −123° without clipping. Independent main.js updates and all three element IDs are unchanged. At <=600 px, the noninteractive data columns compact to fit a 568 px landscape viewport with two 44 px safe areas; content stays visible and every interactive shortcut/console remains 44 px. Gain/deduction feedback temporarily fills the points cell (long red reasons wrap); the existing stats timer restores its score/label. Every right shortcut is one cell, including on desktop; existing IDs/listeners and SVG conventions stay unchanged. `#level` still contains only the clock and keeps its place in `data-place`; weather remains outdoor weather in every room. main.js prepends weather/temperature/clock after stats.js builds the score, then appends the existing console button. Heat bars use `--hud-badge-bottom`; the desktop QR sits below the heat row. The compass stays in the top right row at every size. Touch gameplay controls retain their lower-right #1057 cluster during combat, clear of the lives. `tools/hudlayouttest.cjs` checks real index DOM/CSS and icon initialization at five landscape sizes and three safe-area cases, with game bootstrap suppressed; it does not certify gameplay or a physical phone compositor.

Privacy page (#723): the menu button `#menu-privacy` ("Integritet och cookies") opens `#privacy-dialog` (same card style as the leaderboard dialog; Escape / "Stäng" closes; listed in main.js `otherOverlay`). It describes in Swedish what is verified in the code: no cookies; localStorage `lunden.*` keys, IndexedDB `lunden` (cat photos, drawings), CacheStorage (beer shelf); sent to the Worker: leaderboard name/score + random player id, presence every 30 s, players' room (position, yaw, weapon, chat, not stored), shared drawings/furniture, anonymised crash reports; Open-Meteo (rounded coordinates + dates only); how to delete (Återställ keeps name, score and shared drawings, `RESET_KEEP`; clearing site data removes everything local; server rows stay). Keep it in step when a new key or request is added. The page opens with the section "Vad andra spelare ser" (#730: everyone playing at the same time in the one room sees you online, your avatar with name/"Anonym" + score + position/heading/weapon/typing, your chat lines; name + score stay on the leaderboard; no opt-out except no cloud; checked against ghosts.js / presence.js / chat.js / players.js). The start screen shows the note `#share-note` ("Andra spelare ser att du är online och ser din avatar…") when the cloud is on; there is no opt-out checkbox. `tools/anontest.cjs` checks both.

`tools/chatsettingtest.cjs` (#765) exercises the actual Chat module and production index DOM/CSS in Chrome with bootstrap suppressed: persisted PÅ/AV across real reloads, immediate existing/incoming speech and typing bubble visibility without altering outgoing typing flags, no own typing row (#735), 60-second expiry, and complete newest-message bounds after resizing/rotation at desktop and phone sizes with safe-area overrides and wrapped long names/text. This is DOM/module verification without apartment construction, rendering or live room networking. Run `PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/chatsettingtest.cjs http://localhost:8765 /tmp/lunden-chat765`.


#767 verification: 15 actual HUD DOM/CSS cases passed across five landscape/desktop sizes and three safe-area cases,
including hidden-HUD startup/reveal and resizing the same live Compass instance. Reviewed HUD-only screenshots cover
568×320 with 44 px left/right safe areas, 844×390 and 1280×720. The actual apartment `compasstest` then passed all
45 rows in 158.664 s, including original bearing/rotation/movement/notifications and a real reload, without `&test`.
Logs: `/tmp/lunden-hud767-lifecycle.txt`, `/tmp/lunden-hud767-lifecycle/layout-results.json`,
`/tmp/runtests-242392/compasstest.log` and `summary.json`. No pageerrors were recorded; no physical-phone/FPS claim.


Private command hashing (#856): `src/cheats.js` contains exactly the public entries (nine since #1564); `isCommand`/`runCheat` remain synchronous and retain the console's NFC → trim → remove one leading slash → trim → lowercase → collapse whitespace normalization (NFC since #1564, so a decomposed `ä` in `städa` matches). A matching private hash calls the existing unlock handler with canonical normalized input. Unknown/near-match input retains the same neutral `UNKNOWN` response. `Rearrange.unlock` separately applies only `code.trim()` before exact verification; accepted input synchronously sets/persists the boolean and calls the real `enable`, including when busy refuses activation. No input is stored, re-requested or made async. `Rearrange.write` sends the public version-1 fixed default credential through the unchanged authoritative revision/conflict/reset/pose paths; restored boolean state needs no original input. These replayable hashes are the existing game mechanic, not authentication. [Protocol and native integration](storage.md#versioned-layout-credentials-853).


Opponent life badges (#865): the existing ghost name/score sprite gains a compact `❤ n` row above both rows only while local and remote players hold recognized combat weapons. Name/score text keeps its original world placement; `Chat` anchors above the sprite's actual height so the bubble gap stays intact. Authoritative `l` comes from PlayerRoom state/welcome, not local COMBAT defaults or client-reported health. Stationary damage/death reset updates immediately; leaving releases the badge, and reconnecting starts with the server rule count. Unknown/invalid legacy life values hide the row. Immutable badge materials are cached per live name/score/displayed-life combination and released on replacement/disposal; toggling weapons creates no extra sprite and unchanged frames allocate no badge. Later #866/#867 may update the same authoritative attachment/publication path; this slice adds no fall damage or life timer.

Shared outdoor death spawns (#863): `src/respawn.js` exports synchronous `chooseRespawn`, `safeRespawnPoint` and `respawnOutdoors`. `Fall.wake` and main's `Combat.onDie` use the same checked random destination; the ordinary menu's `Gå till startplatsen` still uses START. Regions in `RESPAWN` derive from the front parking lot, A/B green gap and behind-house side toward the river, within unchanged OUTDOOR bounds. Insets and search counts are explicit gameplay guesses, not surveyed safe anchors. Each candidate uses its own actual Player ground/collision/headroom context, configured house/river exclusion, closed collision outlines and conservative current instance geometry bounds; private bounds never overwrite authored geometry boxes. Bounded random sampling falls back to checked grid candidates, never an unchecked fixed point. A completely obstructed search returns null and leaves the pose unchanged. Destination selection adds no damage, protection time or penalty; existing death life/score rules and wake hooks remain, including the jetpack going home on a fall. No private input, new persistence or room protocol is introduced.

#863 verification (2026-10-13): the inactive helper step `3f69bc2` passed 17 actual Chromium checks on a small controlled Three fixture without apartment bootstrap/WebGL. The subsequent caller integration passed 19 checks, including real Fall hurt/wake and Combat lethal-hurt callbacks, region membership, life refill, one existing deduction and retained equipment. One actual apartment then passed 45 focused checks: 36 distinct seeded destination queries covered all three regions and used its current ground/collision/instance data; real `Fall.land`/update and main Combat death callbacks preserved home state, door state and held equipment, with the existing jetpack hook behavior. Combat used synthetic death input, not a two-player network fight. Both actual-world images were reviewed (`/tmp/lunden-priority-863/app/fall.png`, `combat.png`); result JSON records no pageerrors after readiness. The finite owned harness exited 0 with no signal/timeout; its 150-second monitor wall time includes 15-second polling and is not a performance benchmark. Artifacts: `/tmp/lunden-priority-863/integration-native/`, `app/result.json`, `world.log`, `world-exit.json` and `world-source-hashes.json`. Existing fall/jetpack/combat drivers retain their actions and unrelated assertions; only the fixed death destination expectation now checks current safety and region membership. Their entire suites were not rerun for this change. No physical-phone, recovery-timer or live PvP claim.

Final rebase incorporated #864 startup guarding and #867 life-recovery messaging. Of 527 pre-run tracked non-documentation/non-changelog files, 518 remained byte-identical; the nine changed paths are recorded in `/tmp/lunden-priority-863/final-source-proof.json`. Main/Fall/player/world/helper and all three updated death drivers were unchanged. Combat gained a separate authoritative-life notification callback and Ghosts its dispatch; the hurt/death path was unchanged. No room network was enabled in the actual-world probe. The later `91c19ac` offline-recovery methods/update/reset addition was also preserved; it leaves the hurt/death path unchanged. The 19-case controlled native regression passed again after both rebases, including the changed Combat class (`/tmp/lunden-priority-863/final-native-91c19ac/`), exit 0 and no pageerrors. This is specific execution-path preservation, not a claim that every runtime file stayed identical.


Shared own health channel (#868): `Combat.lives` is the existing local replica, with PlayerRoom attachment `l` authoritative online; weapon pickup/drop does not reset either value (this was already a server invariant). Own welcome carries `l`; passive `{t:'life',l}` clamps integer values to the current rule without hurt, score, audio or death callbacks. New connections still start full; there is no cross-connection health persistence. `Combat.fall(drop,gap)` returns a Promise of `{l,dead}` or null, without invoking the landing/respawn or PvP-hurt paths. `src/falldamage.js` shares the configured free-gap/drop rule: small/no-free-gap falls cost zero, a harmful lower fall costs ceil(max/2), and a drop above FALL.fatal costs max. Fatal 6 m and max-report 100 m are explicit gameplay assumptions; the actual Fall.land/suit/penalty/visual hookup is a separate #869 slice. Offline damage uses the same replica and #867 recovery methods, never a second life counter.

Ghosts queues one `{t:'fall',id,drop,gap}` in its existing 5 Hz budget; the server accepts bounded finite measurements, never client HP. Results match the current request id. Disconnect resolves null and clears queued work; unmatched/duplicate late results are ignored. FALL.ackMs bounds a missing acknowledgement, including rate rejection; null applies no guessed offline damage. The server owns damage arithmetic, not authoritative physics or anti-cheat validation of the client-reported geometry. `tools/combatstepstest.cjs` preserves its existing readiness/cleanup checks and exercises actual Ghosts/Combat/local PlayerRoom, unarmed own HUD, weapon transitions, death/reset, passive updates and request cancellation without apartment bootstrap or WebGL. Its HUD-only screenshot is not a full-world or physical-device certificate.


#868 native acceptance (2026-10-13): `tools/combatstepstest.cjs` against local PlayerRoom on 8861/8862 completed 31 PASS, zero FAIL/pageerrors, ALL PASS and process exit 0 on source dc6eab7 (same tested runtime/driver bytes after final rebase). Node PlayerRoom/recovery suites completed 21 PASS (15+6). Reviewed `/tmp/lunden-priority-868/native.png` shows injured unarmed ❤5/10 in real index HUD DOM; bootstrap was deliberately suppressed and no WebGL renderer or actual-world fall was run. The original readiness/lifecycle checks remain, with explicit own-health, weapon-transition, passive update, offline damage and pending-request/disconnect/late-result checks added. Logs and post-run source hashes are retained in `/tmp/lunden-priority-868/` and `~/.local/state/lunden-orkester/20261013-priority/868-native-proof.json`. Earlier own harness mistakes remain separate from the final green run. This completes only the bounded shared-life slice; #869 owns real landing/penalty/suit/death visual integration, and #866 remains open.


Armed greeting/action priority (#872): main.js only offers ghost greeting pick boxes when the current `weaponKey()` is empty. `use(ghost)` rechecks the current weapon for an old focus and uses the same single held-item use/suit-web path as E or touch click; it never latches the automatic trigger. `greetPlayer` independently rejects armed calls, while `clickTarget` excludes a stale armed ghost target and touch pointerdown still reaches a held rifle trigger. Existing pointerup/cancel/leave and mouseup stop that trigger. Ordinary objects/NPCs and unarmed greeting stay on their original interaction paths. `tools/armedgreettest.cjs` executes complete verbatim production use/focus/click/greet/current-weapon functions and action, pointer, mouse and keyboard listener bodies in actual index DOM with real THREE raycasts/Ghosts. It checks weapon swaps, old focus, touch down/up/click and E/keyup release, suit/jetpack eligibility, unarmed greet packets and an ordinary door interaction. World collaborators/weapon effects are controlled stand-ins, without apartment bootstrap, renderer or projectile/hit acceptance.


#872 native verification (2026-10-13): final complete driver 22 PASS/zero FAIL/pageerrors, ALL PASS, actual exit0; original c25c564 main against the same driver 13 FAIL/exit1. Reviewed844×390 `/tmp/lunden-priority-872/armed-touch.png` shows “Skjut”, with no greeting label. Earlier22PASS before explicit latched-trigger checks is superseded by native5/final, which test pointerdown→pointerup→click and E→keyup firing state. Original/fixed source snapshots, raw logs and verbatim source-span hashes are retained under `/tmp/lunden-priority-872`, with final proof in `~/.local/state/lunden-orkester/20261013-priority/872-final-proof.json`. Final rebase preserved Surface's fall/recovery block and matched the tested complete main source; no actual-world/projectile or physical-phone result is claimed.

Defeated-player statistics (#871): the existing Ghosts server-hit delivery reaches `Combat.hit`; `recordPlayerKill` consumes only the server-generated lethal-hit UUID for another player. The original hit/score callback, victim death/wake, fall and recovery behavior are unchanged. The existing statistics panel gains “Dödade spelare”, with persistent count and receipt metadata; resetting visible statistics gives zero while old receipts remain consumed. [Persistence/protocol](storage.md) remains local statistics, not authentication or a new server fight log.
#872 native verification (2026-10-13): final complete driver 22 PASS/zero FAIL/pageerrors, ALL PASS, actual exit 0; original c25c564 main against the same driver 13 FAIL/exit1. Reviewed844×390 `/tmp/lunden-priority-872/armed-touch.png` shows “Skjut”, with no greeting label. Earlier22PASS before explicit latched-trigger checks is superseded by native5/final, which test pointerdown→pointerup→click and E→keyup firing state. Original/fixed source snapshots, raw logs and verbatim source-span hashes are retained under `/tmp/lunden-priority-872`, with final proof in `~/.local/state/lunden-orkester/20261013-priority/872-final-proof.json`. Final rebase preserved Surface's fall/recovery block and matched the tested complete main source; no actual-world/projectile or physical-phone result is claimed.
### Exposed front-side Jaw strips (#959)

A narrow pair of front-side strips extends the existing rigid lower-Jaw hit region. It
uses the unchanged Jaw mesh, first-profile entry, 8 mm Jaw residual, .08 front cone
and 1 mm whole-wire-cell margin. The added canonical patch is *guess* policy
(x .023–.030 m, y 1.53+.037–.040 m, front z≥.100 m). Only a strict named
`allowJawFrontSide` option opens it; PlayerRoom supplies that permission only while
its private `headPoseFixed` flag is literally true. The flag is created from the first
valid standing state and becomes permanently false after normalized position,
heading or crouch changes. It survives hibernation but is absent from public state and
late welcome. Existing Jaw core, other head regions and legacy options remain
independent; changed, crouched, unknown-history and old-client cases keep body damage.

`tools/riflejawstriptest.cjs` proves nearest actual Jaw triangles and whole-cell
corners for all60 canonical looks under bounded standing breath/pitch phases. Its
fresh-source-frozen Worker room covers a real body1 shot, four 2-HP Jaw receipts,
legacy fallback, lethal reset/UUID/replay, wall and miss, and wire budget. It uses no
apartment World or WebGL and does not establish full scene physics or phone behavior.

## Hit flinch (#2036)

`src/avatarhit.js` (numbers `AVATAR_HIT` in `src/config.js`, all *guess*) makes a hit avatar flinch: one under-damped
spring response per hit on the torso's and the head's bone-local pitch / roll / yaw, peaking after ~0.1 s, overshooting
once and fading to exactly zero within 1 s. A head hit snaps the head back (front), forward (behind) or tilts and turns
it away (side); a body hit folds the torso forward (front), shoves it forward with the head whipping back (behind) or
bends and twists it away (side). `poseOlof` applies `fig.hitFx` on top of the finished pose, so only the rendered bones
move: the #974 head boxes and pick body follow the network state, and the camera never reads the bones. The existing
room events drive it with no new network field: `Combat.hit` → `flinchGhost` (the target's Ghost, away from our camera)
on the shooter's client, `Combat.hurt` → `flinchSelf` (our mirror image, away from the shooter's Ghost; from the front
when unknown) on the target's client. Onlookers get no hit event, so they see no flinch (before #2167). Checks:
`node --test tools/avatarhittest.mjs` and `tools/browsertest.sh node tools/avatarhittest.cjs SITE OUT`
(component page `tools/avatarhit.html`, [result](../verification/2036/)).

## Confirmed-hit marker (#875)

`src/hitmarker.js` owns the brief Swedish text above the crosshair, attached only to `Combat.hit` (the
Ghosts server-receipt callback), never local firing/prediction/remote projectile rendering. Every confirmation
renews a wall-clock timer; `Combat.update` also checks expiry, and welcome/reset clears it. Timers therefore
expire with paused logic. `COMBAT.hitMarker` sets the 700 ms duration and 20 px offset (UX assumptions).
Missing/unknown `m.head` gives “Träff!”; strict server `m.head === true` gives “Huvudträff!” for the future
head-contact protocol. Score, damage and existing Nerf `sfx.playerHit` callbacks remain on their existing path.
The pointer-transparent fixed marker leaves the aim dot, prompt, HUD and shooting controls clear. Its polite
status region does not rewrite unchanged labels for quick repeated confirmations.
#904: on a confirmed receipt or actual viewport/HUD/lives resize, placement first restores the centered lane,
then checks real marker/lives rectangles. Only an overlap shifts it left by the required distance plus
`COMBAT.hitMarker.livesGapPx` (6 px, UI choice). The original 20 px above-reticle gap remains. ResizeObserver
accounts for the compass publishing its center after row layout; placement is coalesced and absent from
the Combat frame loop. Clear/reset cancel pending placement and restore the centered state.

`tools/hitmarkertest.cjs` uses actual index DOM/styles, actual Ghosts/Combat and a local PlayerRoom via native
WebSockets, with bootstrap suppressed and no WebGL. Accepted receipts, actual misses and rejected weapon
mismatches test the confirmation boundary; explicit optional head-receipt tests do not assert server head
classification. Phone 844×390/667×375/568×320 and desktop 1280×720 layout captures, real action-button clicks,
renewal/expiry and paused-logic/reset are covered.

Native #875 verification at `69c5d64` plus marker: 16 PASS, driver exit 0, no page errors. Real accepted-body
receipt 844×390 and optional-head layout 568×320/667×375/1280×720 captures were inspected; they are HUD-only,
not apartment/gameplay/physical-phone pictures. Local artifacts: `/tmp/lunden-hit875-surface/final/`.
The driver derives rapid-hit pacing from the actual Worker welcome cadence; it does not relax server limits.

#878 shared crouch: `Player.crouched` is the actual physics/input result sent by the
main Ghosts state callback as optional literal-true `c`; requested `Player.crouch` alone
never determines the remote pose. The existing Avatar crouch solver now receives the
interpolated remote pose, or the actual local pose in a mirror. Lowered head/torso,
bent knees, held hand/weapon and walking use the production skeleton and skinning.
Standing/legacy clients, name/score/life badge anchors and greeting anchors retain
their existing behavior. `tools/crouchposetest.cjs` uses actual Player/Ghosts/Avatar
modules to exercise stationary input, headroom release, moving crouch and native
welcome; the controlled-world native fixture does not boot the apartment.

#1149 realistic crouch: the pose is a deep squat set by `AVATAR_CROUCH` (`src/config.js`), every term
linear in crouch 0 … 1: hips down to about knee height and back behind the heels, the torso leaning
forward (the old pose leaned it back), knees forward and a little apart, the forearms over the knees,
and feet flat on the floor with the toes turned out. The shoes sit on new ankle bones (`footL`/`footR`
in `src/olof.js`; Olof is an Avatar too since #1156) that `poseOlof({ flat, toes, knee })` turns level;
no extra draw call. Hands held out (weapon, wave) move with the shoulder. `PVP_HEAD_BOXES` reads
`hipDrop`/`hipForward`/`crouchLean` from `AVATAR_CROUCH`, so the three shared head boxes, the Worker and
the drawn head stay together. Our mirror image eases down/up over `AVATAR_CROUCH.time`; other players
follow their interpolated states. The name tag stays at its standing height.


Distance rewards for confirmed player hits (#873): `PVP_SCORE` and pure `pvpHitPoints(distance)` in the already Worker-watched `src/config.js` are shared by PlayerRoom and Combat. The balance values are *guess*: the existing 5-point base is retained, with one extra point for each complete 2 m beyond 5 m, capped at 15 extra (7 m → 6, 15 m → 10, ≥35 m → 20). Geometry is the room's already accepted last-known shooter-feet→target-feet distance in 3D, the same distance used for the existing range/slack check; projectile origin/trajectory and obstacle predicates are not changed. Requests cannot supply reward points or award sequence. Actual awarded points consume the existing 60/minute cap; a hit above the remaining budget is refused rather than clipped. Existing per-weapon rates, participation, misses and damage rules remain.

The server appends `award:{i,seq,distance,points}` to its existing hit acknowledgement. `i` identifies the shooting connection and `seq` increases only for accepted hits in its hibernating attachment. Combat validates the shared formula and current `Ghosts.me`, then checks a scalar high-watermark before base callback, range bonus, hit counter, hit-marker restart or sounds. Ordered same-socket replay and late acknowledgements from an old socket add nothing. The independent #871 `kill` UUID receipt remains first and persistently idempotent, including when an unseen kill receipt arrives with an already-consumed score acknowledgement. A reconnect starts a new server sequence; an old connection cannot replay after reload. Cached old Workers without `award` keep the previous base-only callback. This is current-connection score dedup, not persisted hit receipt history or an authentication claim.

`stats.pvpHits` remains an integer hit count with its existing base contribution; `pvpRangePoints` is the separately saved extra amount added once by `rawScore`. Legacy saves retain already-earned base points, and reset clears both counts/extra points while #871's kill receipt replay protection stays intact. The original statistics panel adds “Träffar på spelare”, showing the hit count and a separate “avståndspoäng” subline. `tools/pvppointstest.cjs` checks the actual Worker/Ghosts/Combat/statistics DOM without apartment bootstrap/WebGL, including a real native raycast obstacle miss, confirmed short/middle/long shots, exact budget/refusal, controlled receipt replay, reconnect, reload and the visible original panel.

Shared fall integration (#869): `Fall.land` requests damage only for harmful unsuited free fall. `Fall.resolve(null)` releases a cancelled request without speculative injury; a confirmed response clears pending before starting the reaction, so duplicate completion cannot trigger a second penalty/wake. Main awaits `Combat.fall(drop,gap)` and passes its result/null to Fall.resolve. The Combat/Ghosts channel owns response matching, health and recovery. Survival red fades without stopping movement or changing pose/home/held weapon; only death runs the existing fatal sequence and #863 shared outdoor wake. `fallintegrationtest.cjs` separates native actual Player/Fall response/reaction checks from real Combat/Worker channel checks; `falltest.html` keeps the full-world route, stairs, rest and resume coverage.

#869 validation: actual Player/Fall/Ghosts/Combat/Worker native probe passed34; authored actual app/World fall fixture passed38; changed native respawn fixture passed19. All actual CLI exits0, no page errors. Reviewed full-render checkpoints show the same5/10 life HUD without a weapon and with the held blaster, death-only black and one safe outdoor wake; unchanged stairs/rest/resume and no extra PvP penalty also pass. Same health/recovery holder is used throughout; see [scope and source proof](verification.md).


### Always-visible frame rate (#884)

The existing top-left presence cell has two stacked rows: online visitors above FPS, separated by the badge divider. Presence updates only its count child, so successful/failed heartbeats preserve the FPS node. `FrameRate` counts completed ordinary main-camera draws against elapsed `performance.now()` time, publishing rounded half-second windows. Logic callbacks and separate warm-up/reflection/shadow renderer calls are excluded. Reading retains the reduced actual draw rate; pause, hidden document, portrait cover and incomplete startup clear the value to a dash. Visibility/pause transitions reset the baseline before resuming. Spurious and redundant overlay transitions during gameplay are ignored without wiping the active frame rate (#1660), and state transitions/resets are recorded in a rolling ring `__app.fpsDiag.events` (with query-parameter debug logging `?debugfps`) and reported in crash heartbeats. No extra network message, timer or per-frame allocation is introduced. The optional developer perf panel retains its separate diagnostic semantics.


HUD layout fixture health contract (#896): `tools/hudlayouttest.cjs` uses actual Combat updates and a mutable weapon input to distinguish full unarmed (hidden) from injured unarmed/offline (visible) and full armed combat (visible). Its original 15 viewport/safe-area geometry checks remain strict. The life-only correction passes its checks, but the complete native suite still exits 1 on nine pre-existing compact-cell clipping failures tracked in #902; no HUD runtime or geometry was altered by #896.
Spider avatar verification (#891): `PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/spideravatartest.cjs BASE WORKER OUTPUT [--render]`.
Default uses actual SpiderSuit/Player/Ghosts/Avatar and two real local PlayerRoom sockets without apartment startup or WebGL. It checks on/off,
equipped-before-connect, late welcome, reconnect, genuine reload through existing suit save/load, crouch/prop/name/health/base-colour preservation,
strict Worker booleans and shared atlas lifecycle. `--render` requires the graphics slot and adds four completed 640×420 actual remote-avatar images
(unarmed on/off, armed crouching on/off), saving raw facts before each capture and completing GL explicitly. This is component evidence, not
whole-apartment/live-FPS or a physical-phone claim.

#891 final bounded acceptance:20 native checks and21 checks including actual shader/render PASS, CLI0, zero page/console errors or context loss.
Four actual-peer pictures in `/tmp/lunden-suit891-surface/final-render/` were inspected: stable red mask/white eyes, spider/web chest, blue
limbs/red gloves/boots; removal restores the original purple beanie/top/trousers, outline when unarmed, held prop/HP10/name when armed.
The same peer/base-colour hash and3746 body triangles are retained in all four: two completed view calls unarmed (body+badge), three armed
(body+badge+prop); total3748/3760 triangles respectively, no outfit mesh/pass. Renderer programs2→3→4→4 include original outline/solid and prop
variants; do not infer one GPU program or live FPS. Actual GL/capture phase1300ms, hard20s browser-close bound. The initial accepted state checks
had a raster-only speckling error from exact comparison of interpolated float bone IDs; final floor(id+0.5) uses actual single-bone-per-triangle
data and corrected all four reviewed pictures. Original #892 canonical look, geometry-parts and pose functions remain byte-identical.

Compact HUD data (#902, original layout before #970): at <=600px, noninteractive columns were 18/39/40/72/26px,
with the console still 44px. The weather glyph is 18px, clock 12px, score 15.4px; temperature 14px.
Online/FPS remain two divided logical rows; compact FPS number/unit occupy two lines within its
existing lower row, with 1px separation. #970 subsequently stacks clock over weather/temperature (18/48 px), removing the separate 40 px clock column; points/visitors/touch targets retain their widths.
See [native evidence](../validation/issue-902/README.md); the independent marker/lives overlap is #904.

### Restricted standing rifle head contact (#897)

Rifle checks the nearest actual posed `SkinnedMesh` face of each settled standing
armed ghost. The world-obstacle ray ends at that exact contact, with no capsule's
old 0.3m clearance gap. Moving/crouched ghosts keep the earlier body capsule path;
other weapons keep their existing paths. Only canonical short hair (`style:0`)
and a central FRONT skull face qualify for v1: the whole r3 rounding cell must
fit the canonical feet/world frame x within±0.008m, y1.53+0.148–0.158m
(unscaled; avatar width/height and heading are applied), positive z, with the
actual internal `rifleSkull` vertex identity. This world-frame core replaces the
failed bone-local patch plus inflated pose extent. Boundary cells stay body1.
That original core remains unchanged; #920 adds the separately bounded frontal nose core described below. Hair, hats, ears and other unsupported surfaces retain body1.
`PVP_RIFLE_HEAD.skull` supplies the unchanged radius/segments/scale/centre to Avatar
and the pure Worker triangle profile. The added byte vertex attribute is shared
with the geometry, does not change normals/colours/materials or add a draw call.

`Combat.rifleContact` rounds origin to r2 and raw direction to r3 BEFORE its native
raycast, then sends that same ray with optional `hc:[1,x,y,z]` (world contact r3).
Head markers remain receipts: only the room's validated `head:true` creates
“Huvudträff!”. A predicted/forged head flag never changes the marker or damage.
The existing score/kill/replay gate and one-hit sound/marker effects are retained.
No draw, apartment-FPS or physical-phone acceptance follows from the native tests.

`tools/rifleheadtest.cjs` (retired in #2056, see below) ran real Avatar/Ghosts/
Combat and the local Worker without bootstrap/WebGL. It verifies the restricted
geometry profile and actual acknowledged head2/body1, nearest face, a real wall
within the old 0.3m gap, miss, forged point/version, crouch fallback, overkill from
1HP, shared reset, one kill/award and idempotent effects. Its PNG shows the actual
receipt marker/HUD and bounded measured protocol rows, not a rendered avatar.
Parents #892/#879/#874 remain open for #898/#899 and their other weapon/pose parts.

Retired in #2056: `tools/rifleheadtest.cjs` ("skull profile topology mismatch") and
`tools/riflejawtest.cjs` ("wrong actual jaw topology") compared the pure profiles
against the separate skull/jaw sphere shells that #1916 replaced with one continuous
head surface, so they failed before #2043. Head hits use the three-box collider; use
`headboxestest`, `headboxesbrowsertest` and the avatar tests (as for the retired
`riflenose*` tests, #1331).

## NW bicycles (#903, #905)

All nine existing NW-yard bicycles can be ridden (#905). The register follows
the actual seeded source order and occupied stall IDs, not the 18 rack positions.
Each uses its original matrix yaw (including the opposite-facing second rack).
Only the selected index moves in the same four instanced component batches;
the other eight matrices/colors, parking RNG and rack collision remain unchanged.
Interaction helpers share one invisible geometry/material and add no rendered model.
Aim at it and use E, the ordinary left-click action or the touch action button.
WASD/arrows or the existing touch joystick steer and drive; E/Space/C or the
existing stand button safely dismount. Repeated E is ignored for this bicycle
interaction only. Cycling has a saddle/handlebar camera and an explicit prompt,
without borrowing the crouch pose.

`BICYCLE` handling values are game-value guesses, not survey measurements. The
full wheelbase capsule and swept turn/travel substeps use actual Player collision,
reachable ground and headroom. #983 replaces the former flat-only support rule with wheel/terrain contact and a canonical local-Z pitch; both actual adapters expose the complete local-to-world `bike.matrix`.
Only initial physical extraction can ignore the selected rack's four edges;
subsequent riding ignores no rack/wall/door. Unsafe mount or dismount is refused.
Pause/zero dt preserves the bicycle pose.

The controls are checked in the real game by `tools/bicycleridetest.cjs` (see
[verification](verification.md#courtyard-bicycle-acceptance-906)). The notes below are the history of the removed
`bicycletest.cjs` runs (#3538).

The former `tools/bicycletest.cjs` ran the original index DOM,
actual StreetLife/Player, complete original input/save handlers and real touch
pointer gestures without WebGL. Controlled world/focus/lock collaborators are
explicit; it does not prove pointer lock, full World graphics or remote bike pose.
#905 extends the native driver to every NW identity: ordinary E mount, swept
turn and six-metre forward route, steering, pause, touch stand, safe reload and
exact snapshots of all eight other bicycles. #2228 accounts for real longitudinal
acceleration: the keyboard probe runs for 1.5 s and compares distance with walking
over the same duration; a 0.1 s steering probe stays inside the checked six-metre
route. A stopped bike remains still, releasing the pedal coasts/decelerates, and
the pause snapshot is taken after that coast while momentum is nonzero. Pause
must freeze position, component matrices, speed, yaw and ride state. This corrects
old instantaneous-speed/stop assumptions without changing Player physics.
`BICYCLE_BASELINE=/path/to/original/streetlife.js`
optionally compares the original visible geometry, all instance matrices/colors and
collision. `--small` adds an explicitly isolated StreetLife/Player render, requiring
the shared graphics slot; it does not build World.

The original #903 source/native stage passed29 checks (actual exit0). Final source/native
passed34 checks on `6f35db5`: original control/save paths plus mounted target
exclusion, exit labels and original CSS geometry at900×600,568×320,390×844.
Portrait keeps the existing rotate curtain; its check is underlying DOM geometry,
not interactive portrait gameplay. The short stand caption remains at least44px
and clear of measure/jump/crouch/action controls; the short touch prompt is also
clear. Full accessible exit text remains “Kliv av cykeln”.

`--app` is a separately coordinated, bounded heavy run: one real World,240s
readiness/300s driver guard and an external320s finite wrapper. Final actual
World passed22 checks with Node/wrapper exit0, no page errors: real ray focus,
touch action mount, visible original handlebars, supported6m in one simulated
second, actual pause button, safe touch stand exit and all other eight matrices
unchanged. Four guarded images are separate480×320 actual scene/camera renders
and900×600 DOM captures with the canvas explicitly `display:none`; they are
not composites. Existing four batches retain nine instances each; the invisible
interaction pick helper adds no rendered bike model.

#3378 brought `--app` back to green after later app changes: it sets `lunden.nameSkipped` before load
(the #441 name dialog otherwise covers `#start-go`), pulls the touch stick past the scaled stick travel
(`TOUCH.stickTravel`), and judges the touch drive like the #2228 fixture check: 1.5 s in 0.1 s steps must go farther
than 1.5× walking, within the checked route (4.72 m of 6 m). Source anchors are read with CRLF normalised to LF,
so the test also runs from a Windows (`core.autocrlf`) checkout.

Two earlier app attempts exited1: Touch→E was a fixture mode mismatch, then
calling showOverlay directly missed the actual pause handler's touch shutdown.
Their logs/images remain under `/tmp/lunden-priority-903`; early “hud” images
still included the canvas because the hidden attribute was overridden by CSS.
The final World HUD still used the longer stand/prompt captions; their measured
overlap was subsequently corrected and verified by the final DOM-only native
images. No extra World run followed those two text-only changes. Reversing exactly
those caption edits restores the tested main.js hash; Player/StreetLife/World
bytes match, while config additionally received unrelated #920 rifle nose/head
validation (BICYCLE unchanged, final native repeated). No blanket source parity,
measured hardware FPS, physical phone, remote cycling pose or all69-bike claim.
The real door-location rejection can also involve adjacent walls; the pause
probe adds controlled KeyW after a real pause tap, not a held joystick gesture.


### Bounded frontal nose contact (#920)

`PVP_RIFLE_HEAD.nose` supplies the exact existing8×6 sphere radius/scale/centre to
Avatar and cached `rifleNoseProfile`. Shared `rifleSphereProfile(shape)` and
`rifleProfileEntry(triangles,seed,state,o,d)` retain the original skull Float32
operations and front-triangle entry. An additive byte `rifleNose` identifies the
actual nearest production face without changing positions/normals/colours/bones
or suit shaders. Only a whole quantized cell in the small canonical front core
x±.005, y1.53+.083–.101, z≥.13 (width/height/heading applied) can qualify.
A frontal direction gate limits horizontal/vertical normalized components to.2;
side/back and covered boundaries stay body1. These are conservative *guess* policy
guards validated on the actual sampled model, not anatomical measurements.
The nose alone uses a6mm surface guard; the earlier skull15mm guard is unchanged.
No client pose/state/version/channel or new damage/life counter is introduced.
The same authoritative receipt controls marker, life, award and one fatal UUID.
#916 extends only the exposed central rifle skull core to canonical styles1/2/3.
Long hair and bun use the unchanged short-hair core; beanie uses a lower measured
core and a named guess vertical-ray bound0.08. Combat passes the original r2
origin/raw r3 direction to Avatar's classifier; the backend uses the same ray
with its existing range/origin/profile guards. Beanie shots without that ray or
on steeper angles stay body1, even if a client supplies a hidden-skull contact.
The internal tag and actual nearest posed face still reject nearer hair/hat.
Nothing changes weapon participation, wall/nearest-hit selection, score budget,
one lethal UUID, life recovery, or authoritative hit-marker receipts.
`tools/rifleheadtest.cjs` (retired in #2056) included all60 canonical variants, rounded nearest
unsupported/hidden-contact grids, a dense beanie oblique regression and actual
Worker/Ghosts/Combat new-style head2/covered-beanie-body1/steep-forgery-body1.
The DOM screenshot verifies the real head marker and measured protocol rows,
without WebGL, apartment rendering or a physical-phone claim. #898/#892/#879/
#874 remain open for independently assigned other surfaces and weapon/pose parts.


### Exposed lower rear skull (#933)

The original actual skull mesh/profile is reused without geometry/material/bone
changes. `rifleHeadRearRegion(seed,state,point,origin,direction)` adds two bounded
whole-cell rear patches: canonical short hair/bun styles0/2 x±.008, y1.53+.020–.024,
z−.09..−.05; beanie style3 x±.012, y1.53+.04–.055, z−.105..−.065. Width/height and
heading use canonical server-ID appearance. Long hair style1 has no rear bonus;
its actual hair remains present and first. These narrow guards are conservative
*guess* policy choices measured on sampled native contacts, not anatomical facts.
A rear approach must start at least.25 canonical metres behind the head, travel
forward with normalized lateral/vertical components≤.05, and include the exact
snapped `origin:r2`/`direction:r3` arrays. Missing ray, side/front/steep/interior
approaches and region boundaries fail closed. `Avatar.rifleHeadContact` accepts
optional origin/direction arguments; Combat supplies the SAME ray used for the
actual first SkinnedMesh contact and wire. Legacy core/nose calls remain compatible.
Rear uses unchanged original skull first-entry and15mm guard; nose retains6mm.
No new damage/recovery/scoring/kill mechanics or wire fields are introduced.
#928 adds only the measured lower-FRONT jaw core to settled standing rifle
contacts. Avatar's exact existing jaw receives its own `rifleJaw` byte identity;
raycast surfaces, vertex positions/normals/materials/head bones remain unchanged.
The shared helper applies whole r3-cell/actual frontal-ray guards, then the room
validates the FIRST canonical jaw triangle on the same o:r2/d:r3 ray. Side/back,
steep, covered and ambiguous jaw points keep body1; independently supported nose
and skull branches keep their own profile/region dispatch. Head2 still subtracts
from the single authoritative lives counter and only accepted receipts show the
existing “Huvudträff!” marker. Score budget, kill UUID, recovery and replay are
unchanged. `tools/riflejawtest.cjs` (retired in #2056) verified actual skinned contact/ray/Worker/
Ghosts/Combat and HUD DOM without game bootstrap/WebGL; its screenshot is
receipt/HUD evidence rather than a rendered-avatar or physical-phone claim.
### Extra exposed frontal skull (#931)

Rifle head damage also admits two narrow exposed skull strips beside the frontal face, using `PVP_RIFLE_HEAD.front` and `rifleHeadFrontRegion`. This additive branch requires the actual serialized origin/direction and a finite frontal cone; missing rays fail closed. The entire rounded contact cell must fit the canonical strip. Hair, nose/face, body, crouch and oblique hidden-skull contacts remain body-only in this branch. It shares the unchanged v1/range/first-skull-entry guards and two-HP authoritative receipt; no client damage/model/head flag is trusted. Existing central-core and frontal-nose branches remain separate. Bounds/cone are game-policy guesses validated against the stated actual production-model inventory, not an all-pose physics guarantee.

Current corrective restriction: the Worker admits this Front branch only with known fresh connection history, no accepted greeting and no later accepted heading change. A first valid heading establishes the new connection pose; later changed heading makes this branch body-only permanently for that connection, even after returning, death or recovery. Older hibernated attachments with unknown history are also body-only here. This restriction prevents a paused replica's rotated nose from preceding the deeper canonical skull; wall time does not prove animation completion. Other surface branches keep their separate policies. Full post-turn/greeting support remains open in #939; #931 is not complete.

### Exposed side temples (#932)

Stationary standing rifle contacts additionally support both exposed lateral skull temples across the four existing canonical hairstyles. The existing physical skull, hair/beanie, ear/face meshes, bones and materials stay unchanged. `Avatar.rifleHeadContact(hit,state,seed,origin?,direction?)` receives the SAME origin:r2/direction:r3 used for the native nearest skinned face; original core/nose callers remain compatible, but lateral calls without the ray fail closed. No client-selected damage/head/model/pose enters the wire.

The conservative support patch is a policy guess, not a physical measurement: canonical |x|0.075–0.105, y0.085–0.112 above existing headY1.53, z0.036–0.09, with the existing0.001m whole-cell margin after width/height/heading. Side approach must point inward from the matching side at canonical |origin.x|≥0.3, normalized |direction.z|≤0.18 and |direction.y|≤0.05. Unsupported sides/angles, hair/beanie/ear/face-first contacts, moving/crouched ghosts and old contact-less clients remain body1. Other head surface families remain in their own issues. Server confirmation still owns head2/body1, lives, award, lethal UUID and marker; no extra network budget, timer or scene ray is added.

The delivered lateral subset is restricted to target sockets that have NEVER sent an accepted greeting on their current attachment. PlayerRoom derives `allowLateral` from the absence of its existing authoritative `gt`; no client field, timer, animation anchor or elapsed-wave estimate is used. A paused/delayed right-arm wave can otherwise stand before the skull. After any greeting BOTH lateral sides remain body1 for that connection, including after death/hibernation; core/nose/rear remain independent. A fresh target socket starts without gt. Safe lateral re-enabling is tracked in #935; #932 stays open.

### Exposed frontal nose side cells (#934)

An additive `noseExtraPatch`/`rifleNoseExtraRegion` admits whole wire cells in
canonical x±.011, keeping the original y1.53+.083–.101, z≥.13, frontal direction
limit.2 and6mm exact first-Nose entry guard. These are fail-closed game-policy
*guesses*, not new geometry or an anatomical measurement. The original nose
core/profile/entry and physical nose/bones/material remain unchanged; Avatar
requires the actual nearest Nose-tagged skinned face and Combat's full obstacle
ray, while the Worker independently checks the same version1 serialized ray.
Upper/lower bands, wider lateral surfaces and animated phases without a whole
supported wire cell stay body1; this is not universal nose/pose coverage.

The initial wider y/front proposal failed640 exact-entry checks (13.33mm maximum),
so it was rejected without increasing tolerance. The narrowed actual60-appearance,
four-heading/four bind/standing-pose inventory admitted2,968 native contacts,
888 outside the old core. All23,744 independent cell-corner contacts stayed Nose;
207,643 unsupported nearest contacts gave no bonus and144 actually translated
near-limit contacts passed. Original position/normal/color/skin/skull arrays match
an independently loaded historical Avatar. Maximum admitted pose/wire residual
is4.789mm. The full attempt's CLI1 is retained: its taxonomy initially lacked a
Jaw-first route, followed by a coarse live-aim fixture failure. Supplementary
focused native proof covers3,940 earlier actual hair/skull/eye/jaw/neck/torso
contacts with no forged deeper-Nose bonus (CLI0).

Real Ghosts/Combat and a fresh owned local Worker passed21 protocol checks/CLI0:
new outside-core2HP, public/local health, body1, nearest body/obstacle/miss, legacy
client/invalid/crouch fallback, one low-HP kill UUID/award/reset and replay
idempotence on all four server-generated hairstyles. Fixture aiming reads actual
current skinned Nose triangles and waits at most12s for an admissible natural
standing phase; it overrides no bones/pose or policy. The inspected PNG is real
marker/HUD DOM with measured receipt rows, not a rendered avatar or apartment.

After integration with published Jaw/Rear/Front dispatch, a separate actual
Ghost push/draw/wave/swing probe sampled60 canonical appearances, r2 headings
0/.8/3.14/−1.6, armed/saber/wave phases and16/600ms first-draw delays. Its
40,320 rays contained7,784 outside-core actual Nose positives,29,976 Nose-first
contacts, no nearer-other/hidden-extra contact and no mismatch; CLI0/errors0.
This is not an observed arm-forgery case. The independent3940 hidden-contact
negative inventory remains the observed occlusion evidence. Earlier controlled
Avatar-pose runs are separate diagnostics: the first CLI1 required a hidden
contact it never found; neither is actual Ghost paused-wave acceptance.

The bounded safe family landed in bee59bb; further exposed band/pose surfaces
are tracked independently in #937 (inherited medium), rather than being marked
covered or silently accepted. #920/#918/#898/#892/#879/#874 remain open.


### Rear arm-first safety (#936, restoration #941)
The actual paused Ghost.draw greeting pose can put elbowR before a deeper pureSkull
entry. A serialized96-byte r2-origin/r3-direction/r3-hc rifle proof previously
received head:true and2HP despite that first arm surface. The existing Avatar
classifier already rejects that actual arm face; no Ghost animation or model changes
are needed. The initial #936 Worker independently disabled only the rear region after the
target attachment had an accepted private gt. #951 now restores only the verified
immutable first-standing exception; changed or unknown history retains that
fallback through pause, hibernation and observers joining after the greeting. Wall time
does not prove that replica draws completed the wave. Invalid/self/absent/rate-
rejected greetings do not set gt; a genuinely new socket starts fresh. Core/nose/jaw
remain independent. Immutable standing rear support is now delivered by #951; changed-history support remains #941, so the
full #936 parent stays open. This is a bounded safety fix, not full animated-world
intersection validation.

### Left temple after a greeting with immutable standing pose (#938)

A narrow left temple can additionally be confirmed after greeting only when the target's first valid state was standing and its normalized position, yaw and crouch state have never changed on that socket. The left (positive model-x) subregion stays inside the existing lateral ray, shape and 15mm entry guards; its named `greetingLeftPatch` vertical/front bounds are conservative game-policy guesses, tested against the actual unchanged Avatar/Ghosts family. The ordinary nearest-skinned-face client path still rejects a nearer arm, hair or face. The waving right side and any changed/crouched/legacy target retain #932's permanent post-greeting lateral fallback. Other head regions are independent.

This does not infer when a wave ends: paused and repeated waves remain possible. Held-weapon/suit/score changes alone preserve the history because they do not move the standing body/head; actual held-rifle and saber-swing poses are in the native verification. #935 remains open for the remaining after-greeting lateral family. There is no new geometry, animation clock, wire field, damage counter or rendering work.

### Lower central standing nose band (#937)

`noseBandPatch`/`rifleNoseBandRegion` adds canonical x±.005, y1.53+.080–.084 and z≥.132. Bounds are conservative game-policy *guesses*: every entire r3 wire cell must fit, and the original frontal direction and6mm FIRST Nose entry guards still apply. Avatar additionally requires its actual nearest Nose-tagged skinned triangle; the full Combat obstacle ray is unchanged. No geometry, profile, seed, bone, material, damage value or pose authority changes. Original core/nose-side/jaw/front/rear/lateral branches remain independent.

The read-only candidate survey found660 actual standing cells outside both published nose regions, with5280 correct corners and≤5.0284mm residual. The broader frozen native geometry stage measured720 new contacts over60 appearances/four headings/bind+three standing samples,5760 correct corners and71552 unsupported nearest contacts with0false bonus; its CLI1 retains an obsolete bind-only high-coordinate fixture expectation. The band has no measured bind support. A separate actual Ghost.push/draw/wave/held/saber/body-turn/paused-firstdraw grid measured8520 supported nearest Nose contacts/68160 correct corners over21600 rays,≤3.2714mm residual, no observed nearer-other arm case. Corrected moving/crouch samples4320 had0band cells and observed moving speed.5/gait.8; moving/crouching retain existing body-only gates. These are sampled poses, not all-animation/World/phone acceptance.

Remaining unsupported upper/lower/lateral cells stay body1; the broader nose parent #920 remains open. Native stage outcomes, exact packet/receipt proofs and source provenance are documented in verification/storage.


### Immutable after-greeting Front band (#943)

A separate `rifleHeadGreetingFrontRegion`/`greetingFrontPatch` reopens only a
narrow subset of the original Front strips after greeting. Canonical absx
.065–.071, y.086–.094 above headY, and frontal lateral/vertical cone.04 are
conservative *guess* policy values. Existing Front/profile/entry/wire padding
and all other surface branches are unchanged; no geometry, bone or draw changes.
The actual snapped origin/direction and entire r3 contact cell must fit.

PlayerRoom enables named `allowGreetingFront` only with accepted gt, existing
`headPoseFixed === true` and known fresh `turned === false`. This reuses938's
first REAL standing snapshot/immutable normalized p/r/c history, never competing
history or a client flag. No earlier visible default/no-snap pose is trusted.
Later movement/heading/crouch change stays body1 here even after returning,
hibernation, death or healing; legacy unknown history also stays body1. The old
pre-greeting Front policy remains intact and after-turn support is #944.

`tools/riflefrontgreetingtest.cjs GAME WORKER OUTPUT [GRID_PHASE_PROOF]` measures
actual Ghost push/draw/animate/wave/swing, repeated/delayed wave and capped first
draw, nearest surface/hidden pureSkull/cell corners, then real Combat/2WS Worker
receipts and HUD. Default always measures; explicit clean-grid reuse is strictly
bound to the complete producer function and every imported production hash.
This is bounded native geometry/DOM evidence, not rendered World/phone/allpose.


### Immutable after-greeting right/back temple (#946)

`rifleHeadGreetingRightRegion`/`greetingRightPatch` adds a separate right-only
subset of the original lateral policy: canonical x<0, y.098–.102 above headY,
z.038–.042, normalized side-ray depth≤.05/vertical≤.025. These are conservative
*guess* game-policy values based on actual sampled exposed rearward temple, not
anatomical measurements or a mirror of the broader left band. Original inward
side/range/origin/profile/whole-cell padding remains unchanged. The covered
z.055/.070 wave-elbow strip does not reopen. Geometry/animation/draws are intact.

PlayerRoom supplies named `allowGreetingRight` only for accepted gt, existing
`headPoseFixed === true` and known fresh `turned === false`. First real standing
snapshot/no-snap visibility and permanent normalized p/r/c history are unchanged.
Unknown legacy, moved/turned/crouched and returned targets stay body1 here; death,
healing and hibernation do not reset eligibility. Other named and legacy options
remain independent. Bigger changed families remain in935/947, not declared solved.

`tools/riflerighttest.cjs GAME WORKER OUTPUT [CLEAN_GRID_PROOF]` measures actual
Ghost held/wave/repeat/delayed/saber/suit/first-state/late-welcome poses, independent
nearest/hidden/corner negatives, then fresh owned actual Combat/2WS Worker/HUD.
Default measures; explicit grid reuse is strict function/runtime/complete-matrix
bound. `... OUTPUT --old-worker /absolute/older-config.js` intentionally boots
a fresh owned older-config validator for separate body-fallback compatibility;
it is not a stale external Worker or evidence of an actual cached live client.
Near-max positive/corner proof records240 finite cases at0.6m side origins; it
does not promise every distance/coordinate/continuous pose. No WebGL/World/phone.

### Narrow LEFT tiny-yaw family (#947)

The existing #938 left-temple patch can now retain its two-heart rifle receipt
when a greeted target changes only its normalized heading within 0.01 rad of its
first standing heading. This corridor is a conservative *guess*, verified for the
sampled ordinary Ghosts poses; the patch, surface entry and wire tolerances stay
unchanged. Coordinates and crouch state must remain exactly fixed. Leaving the
corridor, moving or crouching permanently closes this separate permission until
a fresh socket; returning, greeting again or waiting does not reopen it. Original
immutable LEFT, RIGHT, Front and Rear permissions remain independent.

A yaw-only 0.01 change is below the unchanged normal Ghosts publication threshold.
The supported server state can arrive with an ordinary score, held-weapon or suit
publication; no forced send or new message is introduced. Unknown legacy history
and clients without the optional head contact keep ordinary body damage. This
bounded slice does not establish larger-turn, moving or crouching lateral support;
#935 retains those remaining families.

### Narrow after-turn Front family (#944)
A separate measured subset of the old front skull patch can give rifle2HP after
a genuinely accepted small yaw change. `afterTurnFrontPatch` x .065–.071,
y .086–.094, cone .04 and first-yaw corridor .02rad are conservative *guesses*,
not physical measurements. The entire rounded hc cell must fit the old Front
shape and these smaller limits; original first-triangle/ray/range guards apply.
Avatar/Combat still requires the actual nearest Skull-tagged skinned surface and
the full obstacle ray. No bones, shape, material, motion or wire tolerance changes.

Eligibility requires a known private first-standing p/r anchor, unchanged normalized
p/c, every accepted heading inside ±.02rad of that first heading, at least one
accepted yaw change, and no accepted greeting on that attachment. An excursion,
movement or crouch permanently breaks the family; returning and waiting do not
restore it. This does not restore arbitrary body/head turns. Existing core/nose/jaw,
rear/lateral and greeting-Front permissions remain independent. A yaw-only change
this small does not cross the unchanged client .03rad send threshold; an ordinary
weapon/suit/score publication can carry the new yaw. The native protocol explicitly
uses a real saber→rifle switch, never forced previous state or an altered budget.

### Greeting combined with a tiny standing turn (#955)

The separate default-false named `allowGreetingAfterTurnFront` reuses exactly
`rifleHeadAfterTurnFrontRegion`: the whole rounded cell, original triangles/ray
entry and the existing guessed x/y/cone limits remain unchanged. This selects
the bounded Front band after an accepted greeting AND an accepted small yaw
change, while preserving the independent immutable-greeting943 and ungreeted
turn944 branches. No model, bone, animation, phase or wire changes are introduced.

The same known first-standing `frontTurn` anchor must remain valid. Position and
crouch cannot change; every accepted heading remains inside the existing guessed
±.02rad corridor. Movement/crouch/escape and return never restore it. Ordinary
yaw-only publication still requires the original .03 threshold; a normal held
weapon/suit/score update can carry a smaller accepted yaw without forced state.
Larger turns and unsupported poses retain body1; this is a finite support family,
not arbitrary-turn or all-pose restoration.

### Declared Front support and safety fallback (#939 / #931 audit)

All families use the unchanged actual nearest skinned Skull face, full obstacle
ray, shared triangles and whole rounded hc cell. The initial931 policy box was a
*guess* candidate, not a promise that every exposed point or pose gives head2.

| Target's accepted history | Front family | Bounded support |
| --- | --- | --- |
| Fresh, no gt, never turned | Original931 Front | Existing x.061–.075/y.078–.105/z.036–.11, cone.08 and complete-cell/profile guards |
| Accepted gt, immutable first standing p/r/c, known never-turned |943 greeting-Front | Narrow x.065–.071/y.086–.094/cone.04 |
| No gt, known first-standing anchor, accepted turn |944 turn-Front | Same narrow band; every accepted yaw within first±.02, fixed normalized p/c |
| Accepted gt AND accepted turn, same valid anchor |955 combined Front | Same narrow band/corridor; independent named permission |

Every value remains a conservative policy *guess* backed by the recorded finite
actual model/pose/cell matrix, not anatomical accuracy or continuous all-animation
validation. Moving/crouching, unknown/malformed history, leaving the corridor
and returning, wider unsupported cells/rays and arbitrary larger turns retain
body1 for these extra Front branches. This preserves the observed paused3.14
Nose-before-deeperSkull safety case; quiet time never proves rendering completed.
Normal tiny yaw-only publication still needs the original .03 threshold; ordinary
weapon/suit/score publication can carry the accepted smaller yaw. Other surface
families remain independent. Moving/crouch/other weapons belong893–895.

939's stated useful turn/greeting requirement includes the combined case;955
now supplies it. Parent closure is an explicit criterion audit, not a claim that
every initially proposed surface/turn must be positive.956 tracks possible larger
standing-turn support without becoming an automatic new parent requirement.

### Larger standing LEFT turns after greeting (#953)

A separate private first-standing history permits the existing narrow LEFT leaf
within a guessed ±0.30-rad accepted heading corridor (about 17 degrees). Its
normalized first p and standing c must remain fixed. Movement, crouching or
leaving the corridor permanently closes this additional permission; returning,
waiting or greeting again cannot restore it. The existing 0.01 tiny history and
fixed RIGHT/Front/Rear rules remain independent. This changes permission only,
with no geometry, animation, packet or entry/wire tolerance change.

The larger yaw naturally exceeds the unchanged ordinary Ghosts publication
threshold. Missing/malformed legacy history and unsupported contacts keep body 1.
An original tiny history can be permanently false while the independent larger
history remains valid, so the old .02-and-return room scenario now receives 2 HP;
.31 escape-and-return remains body 1. Larger turns outside the corridor, general
translation/crouching and RIGHT changed-pose support remain in #935/#954.

### Immutable Rear after greeting (#951)

The two existing bounded Rear patches can confirm rifle head damage after an
accepted greeting if normalized p/r/c never changed from the first valid standing
state on that connection. This uses the original `headPoseFixed === true`, not a
client pose flag or elapsed wave time. Actual held-item, greeting, repeated wave,
paused draw and late-welcome sampling supports this narrow permission. Changed
position, heading or stance permanently retains body-only Rear damage even after
return, healing, life reset or hibernation. The known 0 → 3.14 paused elbow-first
forgery remains body-only. Long hair and unsupported cells are unchanged.

`tools/riflereargreetingtest.cjs` checks actual first-surface/corner geometry and
ordinary Ghosts/Combat/Worker receipts without WebGL. It introduces no Avatar,
Ghosts, wire or Contact API changes. Other Front/LEFT/RIGHT/Nose/Jaw permissions
remain independent; #941/#936 retain the remaining changed-history scope.

### Small-yaw Rear after greeting (#952)

A separate named `allowGreetingAfterTurnRear === true` can select the existing
Rear leaf after a greeting and an accepted small heading change. It uses the
unchanged skull first-entry, 15 mm surface guard and rounded-cell bounds. No
anatomy, animation, wire or client hit authority changes. The existing ±.02 rad
first-standing corridor remains a **guess**, now sampled independently for Rear;
Front's physical proof is not reused as a Rear proof. Late observers initialized
at the opposite endpoint are sampled across the resulting .04 rad visible span.
Larger turns and position/stance changes remain outside this family (#941).
The historical #951 results describe its immutable permission at that revision;
a small turn can now qualify through this additional independent branch.

### Immutable central Nose depth (#950)

`noseDepthPatch` / `rifleNoseDepthRegion` describe a *guess* conservative central contact family: canonical x±.005, y.087–.092 relative to headY, z.127–.132, with the entire existing wire error margin inside each bound. Avatar only tags the actual nearest original Nose triangle. The shared validator admits this additive family only with strict `allowImmutableNoseDepth: true`; PlayerRoom derives that option from existing private `headPoseFixed === true`. First standing p/r/c must remain unchanged; any accepted change and return, crouching, or missing legacy history keeps this new family body-only. No new client state, animation authority, phase timer, geometry, triangles, cone, damage or tolerance is introduced. Original NoseCore/Extra/Band, Skull and Jaw dispatch remain independent. The finite native matrix includes all60 canonical appearances, initial/late states, wave/repeat/capped pause, held/saber and idle; it does not establish all continuous poses. Broader Nose coverage remains #920.

### First ordinary-turn Rear (#962)

Strict `allowGreetingFirstTurnRear === true` selects the same Rear surface after
a greeting and exactly one serialized r2 heading change of ±.04 rad. This
**guess** is the first standalone publication above Ghosts' existing .03 trigger;
no equip change, animation, geometry, ray/entry/cell tolerance or wire changes.
The private server history then requires the same endpoint and standing position.
Further accepted heading/p/c changes permanently disable this branch, including
a return. Existing #951/#952 branches retain their independent contracts.
Normalized r2 headings may be unwrapped (3.14 → 3.18); a rounded ±π alias
(3.14 → −3.10, wrapped difference ≈.043185) exceeds the studied exact family
and remains body1. Larger/repeated turns and stationary return remain #941.

### Immutable Nose prism (#971)

`noseSidePrism` / `rifleNoseSideRegion` is an additive ray-query policy generated by
`tools/riflenosesideproof.py` (removed in #1331, see verification.md) from actual native Float32 Nose geometry. It changes no
mesh or pose. The back plane z=.119 lies inside the intersection of every allowed
standing/bind Nose pose; the front plane z=1 is beyond the whole source-bounded
avatar. Every non-Nose head triangle is excluded from that segment by continuous
pose boxes (subdividing five triangles per style); source IK envelopes separately
exclude arms, torso and legs. At both planes, the rounded direction and all eight
WORLD r3-cell corner rays must lie inside the generated convex polygon. With a
fixed-sign denominator, line/plane coordinates are linear-fractional in the cell;
corner extrema and convexity cover intervening rays. The existing wire tube,
frontal cone and original6mm first-entry checks still apply independently.

`allowImmutableNoseSide === true` comes solely from the already private
`headPoseFixed === true`. Unknown/changed/returned p/r/c history stays body-only;
greeting and elapsed time establish no new authority. Avatar additionally requires
an actual nearest Nose-tagged native face. Core/Extra/Band/Depth and every other
surface permission remain independent. Source-derived continuous enclosures are
CPU geometric evidence, not a formal engine/libm/GPU proof or a World/phone claim.

This useful conservative family adds cells around canonical |x|=.0065–.0075;
it does not satisfy #971's original outer-shoulder inventory |x|>.011. That residual
remains open, alongside #920's other upper/lower, changed-heading and standing-return
scope. Active movement #893 does not circularly block a later standing return.

## Courtyard bicycles (#906)

All five existing courtyard bicycles use the same E/action, joystick/WASD, explicit cycling prompt, saddle camera and safe dismount as the NW bicycles. Their `courtyard-0` through `courtyard-4` identities keep the original rack coordinates. The shared world register now contains both groups; its collision polygons include every extracted bicycle. No new save key or mounted resume is introduced: reload returns bicycles to their original rack and restores the rider safely standing.


## Basketball PvP launch (#980)

`Combat` receives the actual `Basketball` object. `main.js` keeps its existing
`onUse` wrapper and captures `shotFrom` plus the original release velocity; the
ball-only branch rounds that launch to the ordinary WS precision. `ballflight.js`
predicts free flight using 20 ms outer slices and Basket.idle's existing gravity-before-
move / at-most-4-cm substep law. Actual visual dt can differ; this is a finite gameplay
prediction, not exact equality for every frame cadence. Basket.js and its bounce,
roll, catch, hoop and scoring behavior are unchanged.

The same three simple logical head boxes are padded by the ball's configured radius
(projected through appearance/crouch scale); the existing logical body capsule uses
that radius too. These padded boxes are a gameplay approximation, not exact sphere-
versus-anatomy geometry. The first head/body contact wins. Before awarding it, actual
`Basketball.cast` checks the forward radius and resting floor, and actual hoop
collision ends prediction. Glass and doors retain Basket.cast's original policy.
There are no additional PvP contacts after a bounce or obstacle. The Worker has no
world map; it recomputes the first head/body intersection from accepted target pose
and rounded launch. A v2 claim may become ordinary body damage if poses differ;
cached packets without the new contact remain body1. Rates, points, health/recovery,
marker and kill/replay rules use their existing paths.

`tools/ballheadtest.cjs GAME WORKER OUT` combines CPU trajectory/radius/body-first
checks, actual Basketball.onUse/release and representative idle16.7/20ms comparisons,
with native Combat and two real local Worker WS peers. No World/WebGL/phone/FPS
verification is implied by its DOM image or selected finite trajectories.

Final #980 native after the #979 merge passed 39/39 with actual CLI 0, including
cached body1, a forged head claim on a real product body path, authoritative rate,
first-body/later-head, and lethal/replay controls. Actual Basket.idle endpoint
errors in the selected free-flight inputs were 0.436 mm at16.7ms and 0 mm at20ms;
6 cm is the fixture acceptance threshold, not a measured error or an all-dt bound.
The unchanged Basket.js preserves bounce/roll/catch/hoop scoring. Focused existing
v2/Nerf/bow Node tests passed 11/11. The broad earlier suite remains 52/53 / CLI1
on the old v1 randomized lateral-greeting assertion (players.test.mjs:657/#945);
that failure and the first incomplete ball-fire integration/fixture attempt (37 checks/9 failures) are retained,
not counted as green. Native ack PNG verifies the ordinary Huvudträff HUD only.

Runtime `9da8c9e` actually deployed via Wrangler run38544206471/job115786107866
(uploaded/deployed, version `fa8f3f5c-dc3e-4057-8884-8853c71d6a68`) and Pages
run38544206428/job115786108544 (correct source deployment, reported success).
All51 frozen executable/producer files matched the publication; the ordinary main
basket injection was inspected separately, not executed as a full World test.
Raw provenance, exits and native images are retained in `/tmp/lunden-priority-980/`.


## Representative one-hand grip audit (#912)

The accessory-only `tools/handring.html` / `tools/handringtest.cjs` fixture (#1933)
uses a finite explicit palm grip and resets its off-axis camera per case. Non-hug
left accessory views deliberately mirror the production right-hand diagnostic pose;
the actual one-hand controller still prioritises the right hand. Hug uses the actual
two-hand controller. Full matrices, ancestor visibility, projection and intended
hand/ring/wrist pixels are required, including negative CLI failures. [Fixture evidence
and all36 retained cases](../verification/1933/README.md). No product hand form changed.

`tools/onehandgriptest.cjs GAME OUT` runs the actual Hand with five production
representatives: Cup with its explicit handle grip, FishPack/FishFinger with its
existing0.62 pinch, the first wine bottle with Bottle's generic fallback, the
source-bound BESTÅ wine-glass geometry with Glass's fallback, and CoffeeJar's actual
Scoop handle. It checks rest, drink/bite/pour/fill, and moved/turned camera states.
Glass geometry/material are extracted verbatim from the existing BESTÅ builder;
fixture supports/counters/freezer collaborators are minimal, not the apartment.

All15 native states preserve the whole item world matrix, parent, contents and
action state through Hand.update, with the modeled hand-contact point following
the existing grip. Bottle and wine-glass model root scales are1 throughout; the
suspected double-scale fallback problem is not established for these actual models.
Their cached local grips remain stable through the tested poses. This does not
certify arbitrary scaled models or every other holdable.

The original runtime remains unchanged: the five representative grips show no
confirmed small correction that warrants replacing an existing pose with a guess.
The bottle's coarse enclosing hand overlaps its body/label in the images; this is
not treated as proof of an incorrect coordinate basis or an exact surface-contact
measurement. Cup handle, fish pinch and scoop handle remain recognizable during
use; the glass follows its original close drinking pose. No anthropometric claim
follows from the pictures or the modeled contact coordinates.

Native audit passed36/36 / CLI0 with zero WebGL. `--render` requires the orchestrator's
exclusive graphics grant: one640×400/FOV72/DPR1 component renderer, simple lighting,
15 actual product/hand views, raw result/source and per-view JSON before PNG.
The accepted original run passed50/50 / CLI0 in4.277s, no page errors, with all46
frozen source/producer hashes unchanged. All15 images were inspected. The recorded
owned Node/Chrome processes exited, and their exact temporary profile was absent
after browser.close. Artifacts are retained under `/tmp/lunden-priority-912/` and
the orchestrator run archive. This is component/native evidence, not World,
physical-phone, saved-session reload or a general natural-grip guarantee. No gameplay
or changelog change was needed for this audit.

## Bicycle terrain (#983)

All currently registered NW/courtyard bicycles use the same Player rule; future garage adapters inherit it without creating new rideable models here. Named `BICYCLE.maxRise=.12` (#1300; was .075) and `maxDrop=.35` are gameplay guesses: the existing 5 cm yard concrete edging and the 10 cm street granite curb can be ridden up over; ordinary stair risers (15.5 cm) still stop upward travel, so `maxRise` must stay below them. Downward steps and ordinary ramps follow actual wheel support. A larger unsupported descent uses gravity and the existing single `onLand(drop,gap)` fall-damage request; safely supported pivoting before release is not counted as free fall. Airborne dismount is refused and the existing supported standing/save fallback is retained. `standDrop=.15` preserves the previous dismount height limit.

`bikeGround` adds bicycle-only tops from the exact rendered street curb boxes and the existing StreetLife concrete edging, spatially indexed in 2 m cells. Walking `groundY` is unchanged. Two round tyre profiles, a bounded pitch solve and the raised frame envelope follow nosings without moving through the tread. Both existing model adapters apply yaw then local-Z pitch to the original geometry; only the selected instance/ranges move, with original batches, other models, transformed normals and refreshed bounds preserved. Hull/headroom, closed doors, walls and rack exclusion rules remain active.

Relevant house routes use their existing data: Hus L/A east-gable ramp and east stair, Hus C NW stair, and the B/C south stair. They share Player terrain handling but do not share copied dimensions. Native route tests cover all three stairs in both directions, both ramp directions, reverse riding, the actual two curb types, and wall/door/headroom/fall/dismount boundaries. This is not a claim about basement entry routes or the unimplemented 44 garage bicycles (#907/#986–#989).

## Representative weapon first-person grip audit (#913)

`tools/weapongriptest.cjs GAME OUT` exercises actual Hand with four production
weapon representatives: AKMS (`Rifle`), Nerf blasters (`Blaster`: pistol, drum, long),
magic wand (`Wand`), and lightsaber (`Saber`). It verifies rest, firing/recoil/wave/swing,
and moved/turned camera poses without the full apartment.

The audit established that without explicit model-local grips, Rifle, Wand and Saber
used bounding-box fallback in `Hand.gripOf`:
- Rifle fallback placed hand contact ~37.6 cm forward on the barrel/handguard instead of the modeled wooden pistol grip, with 0.75 curl.
- Nerf blasters had hardcoded `[0.025, -0.075, 0.07]` in `Blaster`, placing hand contact 2.5 cm offset and forward of the modeled grip panels.
- Wand fallback offset the hand ~2.9 cm to the side of the vertical shaft with 0.75 curl.
- Saber fallback offset the hand ~3.5 cm from the ridged hilt segment with 0.75 curl.

Explicit centralized grips were added:
- `RIFLE.grip`: `[0, -0.062, 0.088]` at the wooden pistol grip center (*guess*, #913).
- `TOYS.nerf.grip`: `[0, -0.088, 0.092]` centered across blaster models (*guess*, #913).
- `TOYS.wands.grip`: `[0, 0.08, 0]` along the lower shaft (*guess*, #913).
- `SABER.grip`: `[0, 0.11, 0]` along the ridged hilt segment (*guess*, #913).

All held-item model matrices remain byte-exact between baseline and candidate across all
phases; projectile/hit origins (Rifle hitscan eye ray, Nerf origin `where() + dir * 0.3`,
Wand star world position and eye ray, Saber tip segment `localToWorld(0, hilt+blade, 0)`)
Native audit: 54/54 PASS / CLI 0. WebGL `--render`: 66/66 PASS / CLI 0 at 480×300/FOV72/DPR1.

## Pingping surface and collection cache (#1927)

The cushion's shared sewn surface changes no `Pingping`/`Hearts` controller,
`PINGPING.grips`, `held`, home, squash, pull or hug timing. Matched model/camera/grip
matrices remain exact in bed, held and compressed views. Pingping alone uses
`modelVersion:2`; actual `BestiaryImages`/IndexedDB checks reject a persisted v1
thumbnail, render/store v2 once and retain discovery metadata and personal photos.
Collection disposal releases its geometry/materials while preserving the shared
cushion maps. [Loaded/missing/late consumers and cache evidence](../verification/1927/README.md).

## Representative palm and two-hand grip audit (#914)

`tools/palmhuggriptest.cjs GAME OUT` exercises actual Hand with three production representatives:
Sovrum 4's basketball (`Basketball`, `handPose: 'palm'`), Pingping penguin cushion (`Pingping`, `handPose: 'hug'`),
and Miele the family cat (`MieleHeld`, `handPose: 'hug'`). It verifies rest, throw/hug actions,
and camera translation/rotation without the full apartment.

The audit established that:
- Basketball on palm used `grip: [b.r * 0.45, -b.r * 0.85, 0.02]` with an unpitched forearm-aligned hand pose, resulting in the palm resting inside the ball and fingers penetrating up to 3.4 cm into the sphere (6,707 vertices inside).
- In `Hand.pose`, `mode === 'palm'` only rotated roll around local Z without leveling the hand at the wrist, leaving fingers tilted upward by ~18° into the sphere.
- Pingping's hug grips were set at `P.h * 0.60`, placing the hands on Pingping's cheeks/face mask instead of around the flippers and mid-body.
- Miele's hug grips were placed at `[0.095, 0.16, 0.02]`, pinching the front paws and white bib rather than resting on the flanks of the ribcage.

Corrections:
- `HAND.palmPitch`: `-0.32` rad (*guess*, #914) leveling the open palm and fingers under the carried basketball.
- `HAND.palmCurl`: `0.14` (*guess*, #914) cupping the underside of the sphere naturally.
- `Basketball.grip`: `[b.r * 0.25, -b.r - 0.002, 0.015]` in `src/basket.js`, eliminating penetration (0 vertices inside, 0 cm max penetration) while keeping ball support within ~5 mm.
- `PINGPING.grips`: `[[0.188, 0.182, 0.03], [-0.188, 0.182, 0.03]]` (*guess*, #914, `P.h * 0.48`), placing hands on sides around the flippers.
- `MIELE.grips`: `[[0.108, 0.16, -0.005], [-0.108, 0.16, -0.005]]` (*guess*, #914), situating hands naturally on the flanks of her ribcage while keeping bib and paws clear.
- All held model matrices, softness, place, home, save, basketball throw origin (`hand()`), aim parabolas, FIBA scoring, and hug counters remain 100% preserved. Wrist/arm angles stay natural (<5° deviation).
Native audit: 18/18 PASS / CLI 0. WebGL `--render`: 17/17 PASS / CLI 0 at 640×400/FOV72/DPR1.


## Shared rug material library (#995)

Materials are chosen in [Konfigurera](#konfigurera-3484), which replaced the menu's library in #3484. A choice is tried on the
piece at once and saved with Klar.

All six real rug roots register one stable `textile` surface before their normal
per-piece merge. `src/materialcatalog.js` shares compact preset IDs and exact
existing furniture identities with the Worker. Each surface retains its original
material pointer and a bounded map of variants; deterministic preset maps share
by choice and UV dimensions. Only that rug's material binding changes, retaining
its original roughness/bump, geometry, UV, height and support. Both existing lamp
washes patch newly chosen materials before rendering, and focus decoration keeps
the chosen material when cleared. No long-pile geometry is introduced: #996 owns
the separately requested fuller silhouette and changed rug/support height.

### Rug pile choice (#1086)

Rugs show two surfaces in the material library: Mattans tyg (colour/pattern) and Lugg (`category: 'lugg'`, choices
Kort lugg = Original and Lång lugg = `pile-long`, `PILE_CHOICES` in `src/materialcatalog.js`). Each is saved as its own
`materials[id].pile` entry through the usual revision-checked material write; `validMaterialChoice` accepts `pile`
only for the six `RUG_MATERIAL_IDS`, so the Worker validates it from the shared catalogue
(`cloudflare/materialcatalog.test.mjs`). Saved layouts without `pile` keep the short look. Rendering: [graphics](graphics.md#shortlong-pile-on-every-rug-1086).

### Neutral textile shades (#1070)

`src/materialcatalog.js` `NEUTRAL_SHADES` appends nine plain neutral colours to each of the three textile families
(rug `rug-*`, curtain `curtain-*`, upholstery/linen/cushion/towel/shade `upholstery-*`): Vit, Gräddvit, Ljusbeige
(curtains: Sandbeige, as Linnebeige already exists), Gråbeige, Taupe, Ljusgrå, Mellangrå, Antracit and Svart. The hex
values are chosen design tones, not measured products. Existing IDs and order are unchanged, so saved choices still
resolve; the Worker validates the new IDs through the same shared catalogue (`cloudflare/materialcatalog.test.mjs`).

### More colours and patterns (#3561)

`MORE_NEUTRALS`, `COLOURS` and `PATTERNS` in `src/materialcatalog.js` add 6 neutrals, 19 colours and 7 patterns to each family, our own
picks, appended like the shades above. `src/fabricpattern.js` `drawFabric` draws every pattern (stripe, check, dots, gingham, zigzag, rainbow)
for rugs, curtains, upholstery, Långlampan's shade and the swatches. Konfigurera lists them under Neutrala, Färger and Mönster
(`choiceGroup`). Lace curtains are only dyed, so they list no patterns; a saved one still shows as its colour.
Check: `node tools/colours3561browser.cjs http://localhost:8137 OUT`.

### Curtain material library (#997)

All six existing Curtain sets are fixed `materialOnly` targets: E opens the same view as for rugs, with category `gardin`; they never enter movable pieces, pose ghosts or position-reset writes. Original restores the exact original cloth material/map, independently of legacy blind position. Existing BlindPanel keyboard/touch controls remain unchanged; the living-room three-panel set uses the same controls and saved blind ID.

### Interior surface selector (#1014)

A piece with several textiles gets a “Del” selector in the view: Klädsel plus the sofa's four cushions and folded throw, or the
armchair's two cushions and draped throw. Several parts can be changed before Klar, and one write saves them.

### Long-pile preview and supported objects (#1009)

The living-room rug library adds Blågrå långlugg through the existing local preview/confirm/cancel controls. `applyMaterialSurface` brackets height-affecting local previews and cancellation with actual snapshotRugSupport/reconcileRugSupport and refresh/changed hooks; accepted remote applies use #1008’s existing boundary. Derived furniture/stack/loose/rest/lamp heights need no extra PUT or revision. The floor-loose detector compares against current rugLift, so repeated pile previews/cancellation find items already standing on the taller rug. Original keeps the accepted rug pose. Main step synchronizes visible non-held/non-released floor cats immediately before existing cat.update; followRug’s null rugY leaves furniture-supported cats alone. The normal step runs while the library is reading; no new cat physics or held/release policy is added.

### Existing hanging-towel materials (#1029)

Seven existing towels reuse the shared library/surface selector and klädsel presets. `towelhooks` owns independent `towel-{seed}` surfaces; RÅGRUND owns `towel`. The existing `HandWash.kitchen` child uses the explicitly NEW `KITCHEN_TOWEL_MATERIAL` identity as a material-only target, without a second object or movable pose. Ordinary locked visitors receive shared choices without edit access. Preview/cancel stay local; confirm uses existing per-surface revisions.

Builder-owned private body/band/loop handles retain distinct Original colors/maps, UV0 and folds. `towelTarget`, keep/targets, six actual drying interactions, hand wetness/timing/swing, the oven-door child and chair rest/footprint remain unchanged; RÅGRUND gains no drying interaction. No garments, stored towels or cleaning cloths are added.

### Bicycle hands and temporary stow (#984, first useful vertical)

`BICYCLE_GRIP` names the grips' centres/radius/length on the model (#3526: Foundry's bicycle; `tools/bikemodeltest.mjs` checks them). `Hand.bikeArms` maps those contacts through the actual bicycle and camera matrices, including the existing mirrored left arm and supported pitch; it reuses the six hand/sleeve/cuff meshes. Riding has priority over held/suit/reach poses and preserves the separate ordinary/suit branches.

Successful Player mount reserves both hands through `stowBicycleHand`: current use becomes empty, the same model is detached, and its held pose/contents/owner place stay intact without onPut/onTake. Trigger cancellation happens after held=false, so a drawn bow does not fire. Denied mount/exit changes nothing; successful exit/spawn restores once. Busy-hand checks, Life action/view-sync and stale main menu/click paths cannot take/use the stowed item. The weapon/appearance key is empty while riding. Owner-reset/removal/shatter guards prevent resurrecting invalidated objects. Existing safe furniture reset first exits the bike.

The full parent remains open for explicit stow-only reload bridges #1034 (food) and #1035 (unique objects) for older transient owners; no general inventory model is introduced here.

### Admin choices below the console input (#1051)

The ordinary chat/command field remains `terminal-code`. Only after a valid
private code creates a session does `terminal-admin-menu` show the two choices
Rapportera and Möblera below it. The production `changed` callback grants
`rearrange.unlocked` without enabling editing. Möblera explicitly enables it and
closes chat; the existing Klart, Escape and X controls still exit editing.
Logout/expiry hides both choices and disables editing.

Rapportera opens a separate native `dialog` outside the terminal form. Its own
textarea, form submission and live status keep report prose separate from chat.
The native modal makes the rest of the page inert and contains keyboard focus;
production terminal keyboard routing defers to it, and the modal stops bubbling
keydown/keyup to gameplay. Escape or Stäng closes only the popup and returns focus
to Rapportera while leaving the unsent ordinary chat text unchanged. Expiry closes
the popup, hides the choices and preserves its draft for the next login.
Screenshot capture, pending UUID/image retries and in-flight draft preservation
use the existing report pipeline. Legacy slash aliases remain compatible but
are not advertised in public help or action rows.
The optional masked login field owns Enter (including numpad Enter): the document
capture handler lets that key reach the field, which prevents ordinary console
submission and starts one login request. Escape retains terminal close behavior (#1054).

### Photo in the report popup (#1181)

The report popup has a camera button backed by `#admin-report-file`
(`<input type="file" accept="image/*">`, without `capture="environment"` so mobile browsers offer
both photo album and camera choice, #1269); on a computer an image can
also be dropped anywhere on the popup. `src/reportphoto.js` decodes with the browser's own
codecs (`createImageBitmap(..., {imageOrientation:'from-image'})`, so EXIF orientation is
applied; HEIC only where the browser decodes it, otherwise a clear Swedish error), scales to
`REPORTS.imageEdge` and re-encodes through the shared `encodeReportJpeg` (also used by
`ReportCapture`) under `REPORTS.imageBytes`. Canvas re-encoding writes no EXIF, so GPS/device
metadata never leaves the browser. The additive `multiple` picker and desktop drop accept batches of pictures (#1841). Up to4 own pictures have separate previews and removable buttons; additional choices append, and an invalid batch never replaces the prior draft. Since#1866 the screenshot is an explicit optional choice: `#admin-report-screen` calls the existing render-complete capture, shows its own preview and provides replacement/removal. Default and send never capture; a missing/failed optional image permits text-only. Only a selected dialog screenshot becomes `image`; the first own picture remains optional `photo` (#1182), with additional pictures in bounded ordered `photos` (#1841).
Legacy chat `/rapport` is text-only and does not consume the dialog's separate image choices. A changed selection or changed cached image bytes gets a new report UUID; unchanged retries keep exact bytes/id/author. Successful completion clears only submitted IDs whose current bytes still match, preserving newer drafts/images. A successful send clears only submitted attachments, retaining later draft edits/selections. Limits:20 MiB original,4 own images,200 KiB/1280 px JPEG per image,800 KiB decoded total including selected screenshot,1200 KiB PUT. Errors retain text/previous images. Layout: full screen inside the safe area with a compact
one-line header on phones (`max-width: 600px` or `max-height: 500px`, as #1141), text and
photo side by side in landscape, and a large two-column modal on desktops of at least 1100×720.
Probe used: real index DOM + AdminReports with stubbed Worker routes, 4032×3024 EXIF-rotated
GPS-tagged JPEG via `setInputFiles` at 390×844, 844×390 and 1920×1080, sent photo checked
with `validReportImage` and the PUT body against `REPORTS.putBytes`.

### Shared dialog close corners (#1059)

`src/dialogclose.css` positions `.dialog-close` controls at the actual surface's
top-right corner, with a 48px target, Swedish `aria-label="Stäng"`, shared close
SVG and visible keyboard focus. `.dialog-card` marks cards/papers rather than
backdrops; compact tool panels and the native report dialog reserve their own
corner space. Book/poster close controls move above their content; the console
keeps its X while editing instead of replacing it with a text action.

Existing IDs, listeners, Escape routing and report focus/draft behavior remain
the dismissal authority. Four additional corners use `data-close-target` through
`initHudIcons`: install → browser-play skip, player name → anonymous skip, reset
→ cancel, drawing → finish drawing. Explicit cancel, destructive and drawing
actions retain their labels and behaviors. Statistics and existing note/tool/
avatar close controls use the same treatment. The update notice remains a status
notification with its existing dismiss button.

`tools/dialogclosetest.cjs` covers all 20 dialog/statistics surfaces in native
index DOM and the production safe dismiss routes; `tools/adminreportstest.cjs`
covers the actual console/document routing and native report modal.

Typed clock time (#1242): `src/clockinput.js` (`parseClockInput`: "14:30", "14.30", "1430", "930", "9"; 00:00–23:59 only, else null; `previewDigits`) feeds `ClockPanel.setTyped` in `src/wallclock.js`, which sets only the time of day (date, pause state and the real-time offset keep working: `realAt` reset, `day.update(0)`; saved by keep.js as before, the New Year countdown reads `day.hour`). With the mouse locked the digit keys (also numpad) fill a HH:MM preview in the strip's big time, Backspace deletes, Enter applies, Esc clears. On touch / a free pointer "Skriv tid" opens a numeric field (`inputmode=numeric`, auto colon, OK / Enter applies, Avbryt / Esc cancels, invalid shows "Ogiltig tid – skriv 00:00–23:59"); its key events stop at the form, so typing never walks or spools. Tests: `node --test tools/clockinputtest.mjs`, `tools/clockinputgametest.cjs GAME OUT` (real app, desktop + phone viewport), `tools/clocktest.html` unchanged.

Cat binder photo menu (#1257/#1379): four fixed collection pockets per page retain `CAT_CARD.breeds` order; undiscovered pockets show silhouettes. Found cards use an existing photograph as an uncropped portrait, with breed/name/rarity/points. Click/touch opens that variant's album, retaining weight/facts/counters and all photo actions; legacy pictures retain their extra page. `binderPanel.back()` (main.js capture keydown) closes the confirmation, then enlarged photo, then album, then panel. While a photo is enlarged ← → / A D / swipe browse photos instead of pages; paging never changes the hidden collection behind the album. Save/unsave keeps focus inside the enlarged view, and returning from the album focuses the selected collection card. All controls are >=44px; the collection works in portrait while its panel is open (the rotate cover returns on closing). Normal capacity is eight (#1399); at capacity the oldest unsaved photo rotates, all-saved slots reject finds. Older archives above eight show all photos with a distinct protected-archive message and reject incoming finds without automatic deletion. Test: tools/bindertest.cjs.

## Mutual Sarah/Olof kiss (#1398; replaces #1343)

`src/kiss.js` checks both names together: NFKC, case-insensitive substrings, exactly one Sarah category and one Olof category. A name containing both words matches neither. `Ghosts.canKiss` controls the existing E/touch target and the Worker independently checks both cleaned names, finite 3D positions and both weapons. Client range is 1.35m, server margin 1.6m (guesses). Other pairs retain normal greetings.

The reserved greeting index `KISS.phrase` is still never randomly chosen. New requests add a positive monotonic `q`; PlayerRoom persists the last accepted request per connection to reject replay even after cooldown. Both partners have a short busy window. Only accepted kisses are echoed to the initiator and broadcast with stable server `id` and `at`. Normal greetings retain their old non-echo protocol. New clients ignore legacy kiss packets without a receipt, so they cannot reward an old server's unconfirmed interaction.

`Ghosts.startKiss` validates participants and deduplicates a bounded receipt set. Both remote ghosts and the own mirror receive the same smooth approach/hold/return envelope. The pose faces the partner, adapts reach and hip height, and suppresses the wave. Player feet and camera are not teleported. `Avatar.update` applies the lean through the existing rig; the lip/muzzle shader attribute and `uKiss` narrow and extend the mouth within the existing SkinnedMesh. Adjacent skin follows the lips. Idle talking and normal pose reset the uniform; no new mesh, light or per-frame network state is added.

At approach end the ordinary positional/muted audio path makes a closed-lip hum then a smack. Hearts burst at contact through one reused pool (one extra draw only while visible). Initiator-only `onLove` calls `stats.awardLove(id)` at contact; a departure, weapon change or separation before contact cancels the event without reward. `SCORE.each.love` is exactly 100 (user); no greeting points are added. The HUD badge says “Kärlek +100”, the statistics panel shows kisses and love points, and bounded receipt ids are saved in the existing statistics record. Reset/disconnect clears pending poses; stale/duplicate events cannot run twice.

This is personal gameplay, excluded from the public downstream. Tests: `tools/kisstest.mjs`, `cloudflare/players.test.mjs`, `tools/kisspeertest.cjs`, `tools/kissapptest.cjs` and the unchanged talking-mouth regression `tools/avatarmouthtest.cjs`. All new tunable timings, reach, lip and audio parameters live in `KISS` (guesses except the requested score).

## Greet, hug or kiss another player (#1405)

Aiming at another player opens the existing choice menu. #1867 places the unchanged **Hälsa**
inside **Prata**, beside **Konversera** (Flörta, Kallprata, Skämta, Säg hejdå). A relevant
recent directed prompt also offers **Svara** in Prata; fixed replies use that exact sender
and context once. Tillbaka rows and Backspace return through the submenu levels; touch
uses the ordinary bounded scroll band (four choices plus a scrollable back row). Changing
or losing the target resets the page. Krama and eligible Sarah/Olof Pussa stay in the
main menu; the existing name pair/range/embrace behavior and greeting points are unchanged.
New fixed lines have no points and use the same Greetings.say/sayMine voice, mute, mouth
and over-avatar text paths. Main's current focus/reach/wall/weapon checks gate new sends;
stale rows cannot target a different player. Known IDs, sequence/rate/range and one-use
reply context are independently checked by the server. Accepted receipts alone produce
conversation speech; the client bounds pending waits and ACK-anchors its cooldown.
**Children (#3472):** nobody flirts with a child and a child flirts with nobody. The game knows no ages, so a figure
shorter than `AVATAR_HEIGHT.adult` (160 cm) counts as a child (`childHeight` / `childCode` in `src/conversationwire.js`), unless its
player chose Vuxen and it is at least `AVATAR_HEIGHT.grown` (145 cm) tall (#3489, the look code's `s8`).
The client leaves the row out, does not send, show or answer a flirt, and the Room drops one from any client by the
height in the sender's and receiver's look codes. Unreal has the same rule (`NoFlirt` in `shared_social.py`).
[Scoped evidence and limits](../verification/1867/README.md).

A hug uses the reserved greeting index `HUG.phrase` (14; never chosen at random, below the Worker's `greetPhrases`). The Worker (`cloudflare/players.js`) accepts it for any two connected unarmed players whose last known feet are within `HUG.serverRange` (3D, so another floor is refused), under the ordinary greeting budget, the kiss's monotonic `q` replay check and one busy window per partner that kisses and hugs share (no overlapping embraces). Accepted hugs are echoed to everybody, initiator included, with a stable `id`/`at`; old servers' unconfirmed packets are ignored. `Ghosts.startHug` checks participants and range, shares the kiss receipt set and gives both avatars (remote ghosts and the own mirror image) `hug = { start, toward }`. `Ghost.poseHug` turns the drawn figure to the partner, moves it half the remaining distance in (to `HUG.gap` between body centres; the feet's network positions and the camera stay) and blends both arms from rest to `HUG.hands` round the partner (one over the shoulder, one round the waist) with the `hugAmount` envelope; the head tips down a little. `updateHugs` ends the event after `HUG.duration` or at once when a partner leaves, draws a weapon or the pair is out of range, and `reset()` (disconnect) clears it; `animate` puts the figure back at its feet whenever no hug is running. The hugger's line “Kram på dig, {n}!” shows as their bubble (ours at the bottom). No score, sound or hearts for hugs; greetings and kisses keep their points, love, audio and hearts. No mesh, light or draw call is added.

Tests: `tools/hugtest.mjs` (menu rows by name pair, range, envelope), the hug case in `cloudflare/players.test.mjs`, `tools/hugpeertest.cjs` (three real Ghosts clients through the local Worker) and `tools/playerchoiceapptest.cjs` (the real World with E/1–3 or 844×390 touch buttons). Personal gameplay, excluded from the public downstream.

Cat encounter photos (#1400): E/Touch Klappa and held Krama share the physical cat's one photo
attempt; pickup alone does not take a photograph. Repeated pet/hug actions still animate and score
normally. Move/drop/pickup/stow retains the guard; a genuinely new appearance can add another photo
under the existing eight/full/archive policy. Kept Miele retains true or false across reload.

## Courtyard slide (#1414)

Aim at the existing ladder or top platform and use E / the touch action to climb,
sit, slide along the chute and step onto checked free ground. E, Space, C or the
primary touch action abort; the touch jump button also aborts without jumping.
`src/slidemovement.js` owns this transient movement, separate from Rest and swings.
Occupied hands, sitting, bicycle, flight, suit and other active movement modes
prevent entry. Normal walking resumes after completion or abort; an external
respawn always keeps its new position. A session saved during a ride uses checked
ground, including when starting on the top platform. Ride state is not saved, and riding awards no points. `COURTYARD.slide.ride` holds timing, eye and clearance guesses; the existing
visible slide and collision footprint remain unchanged.

## Home TV film controls (#1483)

All three TVs open a shared film chooser through nearby E/touch or the held remote
click/action button. The existing remote ray retains wall rejection and9m reach.
Each screen has independent exclusive control; other viewers see its controller
and disabled editing. Closing releases control and keeps the film playing.
There are no separate activation buttons. If the browser requires a sound/playback gesture, the next interaction with the physical screen activates that viewer locally before opening any chooser; TV, cinema and computer routes check this before unlocking the pointer. “Vanliga TV-kanaler”
returns to existing programmes. During a shared film the remote's power action
opens the same shared controls, preserving the exclusive owner rule.
#2257: ordinary channel and on/off are shared too. The controller sends `{k:'tv',on,ch}` (Worker `cinema.js`, `TV_MEDIA.channelLimit`;
stored as optional `state.tv`, owner-only, no stale check because it is an idempotent set); `TVMedia.switchTv` (remote, E, "Vanliga TV-kanaler")
claims control briefly when nobody has it, a non-controller gets a notice, and every viewer applies `state.tv` through `CinemaPlayer.onState`
(channel index wrapped to `PROGRAMS.length`). No shared session (offline, outside the room) or a state without `tv` keeps the old local behaviour,
and older clients ignore the field. The position inside a programme is not shared.
A viewer in the TV's room stays connected while a shared ordinary channel is on, including after
the normal two-minute movement timeout. Switching off the TV, leaving its room or hiding the
tab ends that viewing interest (#2262).
Unique dialog/input/title IDs and shared CSS replace the earlier cinema-only
selectors; `showNote(false)` also closes an open TV chooser.

## Shared computers (#1488)

`ComputerHub` opens an independent YouTube/Spel app selector through ordinary
E/touch on each of the seven registered computers, within `COMPUTER_MEDIA.reach`.
Olof's desk corner in Sovrum 4 (#1566) is the seventh: its landscape monitor is the
app screen, and the Batman chair is the ordinary seat in front of it; its screens, case
RGB and LED strip follow the same power snapshot (#1576, `src/tillydesk.js` `deskPower`).
E/touch anywhere on the desk reaches the computer ([furniture](furniture.md#personal-desk-corner-in-sovrum-4-1557)).
All start off: the first interaction requests shared power-on without opening a modal;
the next opens app selection. Walking near or sitting in a gaming/bunk chair never
powers a registered station on. The laptop keyboard toggles shared power, and every
app selector has a shutdown action. Power snapshots drive monitor darkness, hardware
lights/fans and laptop state; disconnect/room exit restores the dark off surface.
One RoomCinema lease controls each screen. Read-only visitors cannot change apps,
select films or join as that computer. YouTube uses the same official world-space
iframe and shared film clock as the TVs. Switching to a game stops that computer's
film; it does not change other computers, TVs or the cinema.

### Klossar (#3356)

All seven computers offer one game, Klossar (app `blocks`). Start a round with the
space bar or Starta. Steer and turn with the arrows or use the on-screen controls.
The game runs locally for the controller. Other people in the room see the same
board, score and round state on the monitor through the [screen relay](storage.md#computer-screen-pictures-for-onlookers-2241).
A spectator cannot steer. Returning to Startsida ends control of the game.

`src/gameboards.js` handles local results and the shared `/games/klossar` list.
The Worker validates the score, lines and elapsed time. The list keeps the best
round for each player. Old results for retired games are left in storage.

## Shared media transport (#1490)

Every CinemaPlayer chooser (TV/cinema/computer) includes ±10s buttons. The held
TV remote exposes matching touch buttons while aimed at a playing TV and J/L
keyboard shortcuts (bracket-key aliases retained). `Remote.seek` reuses the
existing click cooldown/LED feedback. `TVMedia.seek` calls `remoteSeek`; when
unowned it briefly claims the same exclusive lease, sends the bounded absolute
seek and releases it without opening a panel. Another controller cannot be
preempted. RoomCinema keeps the existing playing/paused flag and revision check,
so all viewers follow the same server-time anchor. No new sockets or timer tick.
The step size is a usability choice in `PLAYROOM.cinemaSync.seekSeconds`.

Lekstuga audio (#1330): the existing disco wall switch also gates a quiet local
synth rhythm. Manual speaker playback/pause takes precedence; billiard strokes
and contacts use positional, bounded effects. See [audio](animals-audio.md).

Biljard (#1495): a single wall screen on the left from the BILJARD entrance
replaces both rail controls. Its two E/touch targets select mode or start a new
round; group points, turns and the winner come from the shared table/rules.
Strokes still aim at the actual table. See [furniture](furniture.md#billiard-wall-control-and-points-1495).

## Christmas Eve guest and presents (#1406–#1410)

`src/santa.js` derives sitting (24 December 15:00–16:00), sleeping (16:00–21:00) and absence from DayCycle. Its merged figure, sipping tumbler and reused rising sleep sprite follow the actual sofa parent. Existing rest slots are reserved while present; an already occupied required seat makes Santa wait. E/touch works while sleeping too. Main routes one greeting, positional chuckle and delayed gift through the ordinary simulation step; leaving the visit cancels an unfinished interaction. Busy hands are preserved and concurrent clicks cannot create a second pending delivery.

`src/santagifts.js` reuses the existing car/crayons/crystal TRINKETS builders. Each package is an ordinary Holdable with its result chosen once at receipt. Opening changes that same model immediately, leaving no paper. `keep.js` restores the separate `christmasGifts` section after the existing hand owners, with stable IDs/results and real poses; generic things skip those items. Gifts already received survive the visitor's departure. Gameplay tuning is re-exported from `config.js` (`SANTA`, `SANTA_GIFTS`, `SANTA_TV`).

`src/santatv.js` uses the existing CinemaSurface/YouTube API on the living-room screen for the published Toy Tinkers excerpt `I0SW0f0ww84` (JoBlo Animated Videos), not the full Swedish Christmas broadcast. Automatic playback starts muted; a gesture activates sound subject to global mute. During the complete visit (15:00–21:00, including sleep), the living-room TV stays on Kalle in a loop: ordinary power/channel/chooser/seek commands cannot replace it. Shared TV playback pauses locally while Santa owns the screen. At 21:00 or loss of power/visible furniture the temporary player is destroyed; ordinary controls return. #2258: the clip position follows the UTC wall clock (`santaTvPosition(Date.now(), duration)` in `src/santatvconfig.js`, modulo the clip length once `getDuration()` is known), checked once per second by `SantaTV.sync`; it seeks only when the drift exceeds 1 s (3 s settle after a seek, only while playing), so clients agree within ~1 s without stutter. Headless test: `node tools/santatvsynctest.mjs`. Playback needs the external YouTube source; vendor errors appear on the screen and interaction retries the same clip.

Original-only characters, gifts and seasonal gameplay: no downstream transfer. Verification is limited to `tools/santatest.mjs`, the real-browser component `tools/santagiftstest.cjs` and the integrated `tools/santaapptest.cjs` route.

Santa seating correction (#1499): the seated legs are built from the actual LANDSKRONA front edge and the selected rest spot, with lower legs entirely in front of the cushion and boot soles on the sofa-local floor. A separate cached folded-leg geometry is selected during sleep; no per-frame geometry rebuild. The original seating correction added irises, cheeks/ears, a bent hat and fur/soles; #1923 later replaced the separate beard locks and capsule trousers with shared authored surfaces. These are visual anatomy guesses, not changes to furniture. `tools/santaseatingtest.cjs` checks every leg vertex below seat height against the actual sofa front, sole contact, the existing gift callback and the sleeping pose; only the affected sitting/sleeping images are reviewed. No public downstream transfer applies to this character.

## Santa surface recipe (#1923)

`src/santasurface.js` builds the coat, jaw/nose, beard, articulated arm/hand groups
and continuous bent trouser surfaces from the visual guesses in `SANTA.surface`.
The GLB exporter and failed/late-load fallback share that recipe, including blush
ranges; existing schedule, arm pivots, glass path, sofa-local seat/feet and visit
callbacks remain authoritative. No per-frame geometry or new texture/light is added.
`node tools/buildfiguresglb.mjs --santa-only` updates Santa without rewriting Pingping.
The separate collection missing-legs bug #1930 remains open: `santaFigure()` itself
still leaves leg selection to the real `Santa` controller; this art change does not
alter that consumer contract. This personal Christmas figure has no public port.
[Reviewed whole/normal/pose images, scoped cost and limitations](../verification/1923/README.md).

## Santa visit follow-ups (#1500–#1502)

Santa's cheek vertex colours interpolate toward red after completed glögg sips, capped at ten. The dynamic colour attribute is retained after phone upload. Interrupted/partial sips and calendar jumps do not award drinks; blush persists while sleeping and the optional `santa` keep section retains it through reload for the same calendar date. A new visit date resets it.

Wrapped gifts provide `ChristmasGifts.stackHit` for ordinary main placement. A valid top hit centres and aligns the new equal-sized package, bypassing floor grid snapping. World-matrix yaw handles rotations over 90°. Support IDs/poses are saved; taking a lower parcel settles its column and returning it places it on top. Opened trinkets supply no package support.

`src/tvsound.js` computes scalar YouTube volume from full 3D distance and camera-forward angle for all home TVs, the clubhouse TV and Santa's clip. The inverse-distance attenuation follows the Sonos approach, with quieter rear/side listening. Global mute disables it immediately; ordinary changes are coalesced to 10 messages/s. This is the user-approved volume approximation, not stereo panning or a Web Audio stream from the iframe. Computers are outside the TV request.


### Seated player gaze (#1504)

`remote-pose.js` keeps `restState.r` aligned with the seat and adds `look: [relativeYaw, cameraPitch]`
for seated poses 1 and 3. `Ghosts` detects head-only movement within its existing 5 Hz budget;
`Ghost.draw` interpolates the angles and `applyRestPose` uses them on the shared head bone.
The body/legs keep their existing rest pose. The mirror tracks the same angles. Missing angles
are neutral for older clients; lying keeps existing behaviour. `PlayerRoom.cleanState`
accepts only two finite angles, rounds them and includes them in forwarding/late welcomes.
Seated limits follow `REST.sit` (plus .01 rounding slack). #1505 also sends `[0, cameraPitch]`
when standing, walking, crouching or cycling; standing yaw stays in `r`, elevation is bounded by
±π/2. `Avatar.update` adds pitch to its existing idle/kiss head pose; the bicycle pose retains
its posture offset and adds the same pitch. Head-only changes use the existing movement slot. No new gameplay hit regions.
Scoped check: `tools/seatedlooktest.cjs BASE LOCAL_WORKER OUT`, two browser clients using the
actual main.js state callback; proof in `docs/validation/issue-1504/`.

### Seated legs on the real floor (#2158)

`restState` still roots every seated figure `REST.avatarSeat` (0.45 m, scaled) under the seat's surface, so the hips stay
on the cushion (#1150; the head boxes and pick capsule are unchanged). The legs no longer assume that nominal floor:
`Ghost.seatFeet` (others, the mirror image and the own first-person seated body) reads the floor once per seat,
`SEAT_LEGS.probe` in front of the root — `Ghosts({ seatFloor })` first (main.js: `Car.cabinFloorAt`, our car's cabin floor,
which the walkable ground does not know), else the ordinary `ground` — and again only after the root moved
`SEAT_LEGS.reread` m (a moving car). `src/seatlegs.js` `seatedLegs(seat, floor, pump)` turns that floor into ankle targets
for the existing IK: low seats (sofa/cinema chairs/car) raise the knees and put the feet forward on the floor, slightly high
ones (gaming chair) stretch the toes down, and beyond `SEAT_LEGS.reach` + `band` the legs hang free (`dangle`). On a
swing (#1818) the shins pump with the seat's forward speed (`seatPump`; never at vehicle speed or on a cabin floor).
`applyRestPose(…, feet)` takes them for pose 1 only; long sit (#1237), lying and Santa's own legs (#1499) are unchanged.
No wire field, mesh, draw call or texture; the cost is one floor query per seat and a 16-step bisection per posed seated
figure per frame. Tunables: `SEAT_LEGS` in `src/config.js` (*guesses* except `base`, which reproduces `seatedPose`).
Checks: `node --test tools/seatlegs2158test.mjs`; `tools/browsertest.sh node tools/seatlegs2158browser.cjs GAME OUT`
(another player on the clubhouse sofa, a cinema chair, the gaming chair and our car's passenger seat, before/after;
ankle-over-floor numbers in `browser.json`). Images in [`docs/verification/2158/`](https://github.com/solwation/lunden-3d-apartment/tree/f1373e6ee02316bae3b5d0b3608b0f279cb7ff11/docs/verification/2158).

### Seated under the car's roof (#2269)

Our car's front seats (`Car.spot`, marked `closed`) sit 0.54 m up with the roof's inner surface only `REST.closed.roof` (0.871 m)
above them, so the ordinary seated pose put a 175 cm crown 7.7 cm and a 186 cm crown 13.7 cm through the roof. As Olof's
driving seat (#2265, `driverFit`), the pure `closedSeatFit(scale, head)` (`src/remote-pose.js`; `closedSeatFitLook(look)` for a
look) keeps the crown (`s·(0.075 + NECK·cos lean + crown·head)` over the cushion) `headroom` under the roof: the hips sink first
(at most `maxDrop`, the hands on the thighs with them, the knees bending for the lower seat), the rest reclines the torso (at most
`maxRecline`) with the head pitched back by as much, so the gaze and the skull stay level. A recline that would take the head more
than `back` (0.13 m) back puts it into the headrest (first #2269 run: a 200 cm head 0.39 m back), so the hips slide forward on the
cushion instead (`slide`, at most `maxSlide`; feet and hands with them): a tall passenger slouches. Below ~155 cm nothing changes;
175 cm: 8 cm lower, 0.21 rad more recline; 186 cm: 0.42 rad, 14 cm forward; 200 cm: 0.59 rad, 26 cm forward. Measured crown
clearance to the GLB roof (browser): 175/186/200 cm 4.3 cm (was −7.7 / −13.7 / −21.3 cm). `restState` and the wire are unchanged: `Ghost.seatFeet`
already knows a vehicle seat from `seatFloor` (our car's cabin floor), so the peers, the mirror image and the own seated body all
take the fit from the figure's own look; `applyRestPose(…, feet, fit)` uses it for pose 1 only. The own first-person camera
(`Rest.eyeAt`, `rest.closedFit` set by main.js `applyBody`) moves down and back with the fitted eyes. Sofas, chairs, benches,
swings and every other open seat get no fit (no cabin floor, no `closed` spot); the parked street cars have no seats and the
bunks have no sit spot (#2269 equivalents). Values are *guess*es like the driver's. Checks: `node tools/passengerroof2269test.mjs`
(the crown for every height 100–200 cm, looking ahead/up/down; the camera; open seats untouched);
`tools/browsertest.sh node tools/passengerroof2269browser.cjs GAME OUT` (a peer in the passenger seat per height, before/after,
crown against a ray to the GLB roof; images and `browser.json` in [`docs/verification/2269/`](https://github.com/solwation/lunden-3d-apartment/tree/74f4743e95421447ff334f39b1065d896140a51b/docs/verification/2269)).

PVP boxes in the car seat (#2273): `closedSeatFit` now lives in `src/config.js` (re-exported by `src/remote-pose.js`; its skeleton
constants `SEAT_SIT`/`SEAT_NECK`/`SEAT_LEAN` equal olof.js), so the shared `rifleBoxPose` (clients and Worker) takes the same fit from
the look code. The Worker cannot see the car, so `restState` adds the wire flag `cs: 1` for a seated (pose 1) player on a `closed`
spot; `cleanState` keeps only the literal `1` with pose 1, the ghost carries it per snapshot and every combat state passes it. With
it the body capsule (`playerBodySegment`) uses the sunk, slid-forward hips and the reclined torso, and the three head boxes keep the
seated tilt but move with the head bone (an equivalent hip, `hip + NECK·(cos L − cos 0.1, −(sin L − sin 0.1))`), so the head and the
body hits land on the drawn figure. An old client without `cs` (and every open seat, lying, long sit, standing) keeps the plain seated
boxes; the drawn fit is still there for it, so its boxes stay off (≤ 24 cm high, 13 cm in front of a 200 cm head), as before #2273.
Check: `node --test tools/pvpseatfit2273test.mjs` (140/175/186/200 cm in both front seats on the posed skeleton: the boxes probed by
rays sit on the drawn skull as on an open seat, ≤ 1 mm; the capsule axis through the head bone; open seats/other poses/invalid `cs`
unchanged; Worker validation).

Headwear opacity (#1513): selected caps/knit/brimmed hats and the hairstyle beanie have
inward-facing lining and closed lower rims; cuffs also close at the top. Hair compression
is bounded by the analytic skull ellipsoid plus `AVATAR_HAT.hairGap`, preserving exposed
temple hair instead of pushing it through skin. All surfaces retain their original face part
and merged avatar material; no global DoubleSide or additional draw is used.
`tools/avatarhattest.cjs` adds genuine upward views, solid-interior rays and a GPU part-colour
check that adding a hat does not reveal skin where curly hair was visible.

## Saved player picker (#1515)

The start menu’s Byt spelare dialog lists local UUID profiles with the existing
Canvas2D avatar preview, choose buttons and confirmed local deletion. New names
create profiles; an existing name selects its profile without replacing data.
Avatar and persistence details: [local player profiles](storage.md#local-player-profiles-1515).

## Separate settings panel (#1518)

#1997: inställningarnas controller förbereds nu av `welcome.js` före världen.
Kontrollerna kan läsas redan under laddningen; huvudappen återanvänder samma
controller och frigör övriga val vid färdig förstavy. Den anropande knappen får
tillbaka fokus, och en väntande namnfråga får sedan fokus. Se
[välkomstbildens startkontrakt](deployment.md#välkomstbild-under-laddningen-1997).

The start/pause menu exposes `#menu-settings`; `#settings-dialog` owns the existing
chat toggle, instructions, touch-layout entry, home reset, statistics reset and
privacy entry. IDs and action listeners are preserved. `MenuSettings` keeps the
background menu inert, traps Tab, consumes settings keys before gameplay and
restores focus on close. Existing reset/privacy dialogs remain above it and own
Escape until dismissed; focus returns to the action that opened the child.
The touch editor temporarily hides settings, then returns to its entry button.
Leaving the menu closes settings without moving focus back into the hidden menu.

The same dialog holds the Grafik / Bildmål choice (#1509, performance.md): plain buttons, so keyboard, mouse and touch all work.

The public project already keeps keyboard/mouse/touch help and its touch editor
entry in a separate native `#help-dialog`; it has no chat, player statistics or
personal home-reset sections. This original menu reorganization needs no public
code transfer or gameplay import.

## Courtyard pétanque (#1370)

`src/boule.js` adds a pétanque game to the courtyard's boule court (`COURTYARD.boule`, *guess*). It is built in
`world.js` beside the courtyard (`world.boule`; the lectern's foot joins the outdoor collision) and wired in `main.js`
like the playroom billiards: standing in the throwing circle at the court's north end, the gravel is focusable across
the court (`BOULE.reach`, an extra raycast only when near the court) as kind `boule`; E / the touch action button throws
the jack or the next boule. A throw flies in a short arc to `BOULE.roll` m short of the aimed spot (with a small
distance-scaled scatter) and rolls on; E after a scored mène collects the boules. A lectern (pulpet) east of the court
carries one canvas scoreboard (sides, points, mène, whose turn, boules left, message, winner) with two real pickable
buttons, `bouleMene` ("Ny omgång": restart the mène, points kept) and `bouleGame` ("Nytt parti": 0–0). Three visible
draws (lectern + circle, seven instanced spheres, the board), no lights; hidden and frozen beyond `BOULE.near`.
Offline landings and impacts reuse `sfx.billiard`. When connected, `BouleClient` waits for the shared room’s accepted revision before replaying the throw; both sides see the same jack, boules, turn and result. A live opponent owns their side; alone, one player can still play both sides. The physical lectern and E/touch controls are unchanged. Shared state always stays synchronized, but shared HUD verdicts are only announced after the visitor has acted and remains near the court (#1863). Identical reconnect snapshots do not repeat a shown verdict; direct pending-request rejection and timeout feedback remain available after walking away. During a throw/reply, wait for the objects to rest. Loss of the shared connection freezes the shared game until reconnect; cloud-disabled visits retain local play. Protocol and rollout: [storage](storage.md#shared-courtyard-boule-1854).

`src/boulephysics.js` is renderer-free: constant gravel deceleration, mass-weighted boule/jack collisions, a weak timber
edge rebound and landing clamped into the court. `src/boulerules.js` is renderer-free pétanque for two sides of three
boules: the jack (valid `BOULE.jackMin`–`jackMax` m from the circle, shortened from the rules' 6–10 m to fit the court),
the side not holding the point plays, a side out of boules hands over, scoring per boule nearer than the opponent's
nearest, a tie scores nothing, the mène winner throws the next jack, first to 13 wins and a finished game blocks
throws. Sizes in `BOULE` follow the FIPJP ball/jack dimensions; the rest are playability guesses. Tests:
`tools/bouletest.mjs` (node) and `tools/bouletest.cjs` (real app, `MOBILE=1` for touch). Gameplay: never downstream.

Basketball flight visibility (#1655): only the ball mesh opts into `userData.noDistanceCull`;
`DetailCuller` keeps wall/opening occlusion, but no longer removes it by angular size or quality
distance. Boule uses one InstancedMesh, already excluded from DetailCuller. Paper balls are
created after its one-time collection and are not distance culled. This basketball gameplay
opt-in has no public downstream consumer. Checks: `tools/basketdistanceculltest.mjs` and
`tools/basketvisibilitytest.cjs`; saved app views in `docs/verification/1655/`.

BIO reactions on touch (#1683): the cry/laugh/scream pills (#1639) no longer stand open in the fifth column, where on a phone they covered the middle of the view. Touch shows one "Känslor" toggle (`#react-toggle`, bottom of that column, touch-only CSS in `src/hudicons.css`, listed in `touchlayout.js`); a tap unfolds the three pills above it, and a reaction, a second tap, leaving the BIO or 6 s folds them again (`applyReactButtons` in `src/main.js`). Desktop keeps the three buttons and keys Y U I. Unfolded pills are momentary and still reach the crosshair surroundings at 667×375 and 844×390. `tools/reacttouchtest.cjs` (production DOM/CSS and main.js listeners, no World; `before` mode for an older checkout) checks folded clearance of the 30–70 % middle and of the other controls at 390×844, 844×390 and 667×375, that taps fire reactions 0/1/2, and that desktop is unchanged.


## Medals with levels (#1711)

`src/medalcatalog.js` is the one catalogue (counter from `src/stats.js`, icon, name, `base`; exponential curve with a cap (#1748, below); secret medals show "???" until unlocked; one medal per everyday task via `task_<id>` = `stats.taskCounts[id]`). `src/medals.js` holds the logic (`evaluate`, `mergeServer`, `medalView`) and the `Medals` class: the grid in Meny → Medaljer (`#medal-dialog`), the CSS-spun medal in the middle (`#medal-pop`, ~2.6 s, one at a time from a queue of max 6, only while not in the menu, a dialog or the film; dropped and re-queued if the menu opens, watchdog 4.2 s) and the bonus.
State: `stats.medals = { id: { l, t: [time per level] } }`, `stats.medalsSeeded`, `stats.medalPoints`.
Curve (#1748, all *guess*): level L is reached at `base × (1.5^L − 1) / 0.5` (`thresholdOf`, `levelOf` is its inverse), i.e. the step to level L is `base × 1.5^(L-1)`, capped at `MAX_LEVEL` = 10 (top ≈ 113 × base: Rumpspanare 100, 250, 475, 813 … 11 333 cat butts). `base` is the first level; Rumpspanare 25 → 100 (user example) and Vandrare 20 000 → 10 000 steps. The bonus follows the step: `bonusFor(level)` = round(10 × 1.5^(level−1)) = 10, 15, 23, 34, 51, 76, 114, 171, 256, 384.
Migration (#1748): unlocked levels are never lowered and bonus never refunded. The client keeps a saved `stats.medals[id].l` (accepted up to `LEGACY_MAX_LEVEL` 50, the old cap); its next level is the new curve's level+1 (`medalView`), above `MAX_LEVEL` it shows as done. The Worker keeps a row's stored `mt` lengths (`medalsOf`/`record` in `cloudflare/boards.js`: level = max(stored, new curve)); a row older than `mt` is rebuilt with the old linear levels (`legacyLevelsFrom`, `oldBase` for the two changed bases) once. Levels never come from the client.
Medal top lists (#1749): `BOARD_LISTS` has `medaljer-total` (kind `medals-total`: the sum of all levels) and `medaljer-hogsta` (`medals-top`: the highest single level, shown as icon + name + "nivå N" from `MEDALS` via the row's `medal`). `medalStanding(row)` in `cloudflare/boards.js` derives both from `medalsOf` (so from validated counters and the stored `mt`, migrated rows included; never client claims) while the lists are built; nothing extra is stored or written per score. Ties: the sum is won by whoever's last level came first, the top level by the earliest time that level was reached, then the row's `t`. Tests: `cloudflare/boards.test.mjs`, browser `tools/boardstest.cjs`.
Bonus: paid through `bump('medalPoints', n)` (SCORE.each.medalPoints = 1), exactly once per level: the level is written before the points are added. Starting levels (first run with old counters) and levels restored from the Worker are unlocked silently with no bonus and at most one summary badge: the score is per device and those levels were paid where they were earned. Two devices that both cross a level offline each pay locally (the score is local). Server side and sync: `cloudflare/README.md` (`/boards`). Tests: `node --test cloudflare/medals.test.mjs` (curve, inverse, cap, migration), browser `tools/medalstest.cjs`.

Shared doors (#1775): a door you open or shut is seen by the other players with the same animation and a positional sound; the leaf is the same collision as for you, so a door someone else opened can be walked through. Protocol, ids and the decision on what is shared (the flat's doors, the stair cores, the förråd, the garage gate; not cabinets, wardrobes or visited flats) are in [storage](storage.md#shared-doors-1775).

### Current animal binder (#1848)

Djurpärmen replaces the old fixed CatCards pockets/photo rotation UI, retaining historical data untouched. The prop is on the coffee table's top; E opens it using the existing binder target/pointer-lock route. Family grids distinguish seen/found, stable entry numbers, unknown model silhouettes, rarity and all-seen completion. Details show metadata, arbitrary ID chains, local encounter actions/best catch and latest photos. Keyboard/mouse/touch and back/focus follow `BinderPanel({registry,collection,images},el)` with `open/show/back/key/render`. See [current source inventory and native evidence](../verification/1848/README.md); older binder-menu descriptions are historical.

## Shared grass-field football (#1853)

`football.js` provides two feet-level ball targets, independent of Holdable hands. E / touch claims
or drops a ball; movement dribbles from the existing shared body pose; click / touch kicks and
right-click / the pass button gives the lower impulse. An empty hand, actual ground contact and
no active Rest/riding/climbing/flying mode are required. The static `footballmodel.js` benches
use normal Rest targets; the fountain registers one ordinary cancellable timed Life action in
`footballlife.js`. The field's small rendered-terrain support is owned by `world.football`, not
by an initialized gameplay controller. Fixed posts/fittings enter the existing far-walk buckets;
ball mesh roots/surfaces are moving ray targets. See [scoped proof](../verification/1853/README.md).

### Bicycle downhill momentum and crest flight (#1856)

`src/bikemotion.js` supplies bike-only scalar speed: pedalling builds toward the existing6m/s level pace, actual wheel-derived pitch adds gravity downhill/removes speed uphill, neutral coasts, S/back brakes before reverse, and the guessed upper limit is11m/s. `BICYCLE.motion` contains explicitly guessed feel values. Player retains existing wheel contacts, swept tilted hulls, rise/headroom/closed-door restrictions, finite support and distance substeps. A positive support-height velocity can persist when the real crest unloads the tyres faster than gravity; it is not a Space jump or cosmetic lift. The launch gate was calibrated to5.5m/s (~20km/h), with vertical takeoff capped at3m/s and ordinary gravity/one meaningful landing event. Flat/slow riding gets no lift. Air pitch follows the trajectory within the existing model tilt range.

An explicit bike-only dismount guard rejects airborne/falling exit even when lastStanding is valid; new gupp flight would otherwise expose the old save-place fallback as a teleport. Grounded E/Space/touch exit and safe save fallback retain their previous owners. No walk/run, item-stow/profile, terrain/model, wire-field or5Hz changes. Existing player feet p and bicycle heading bk carry the elevated position to other clients; no new protocol is needed. [Scoped component/native inputs, phases and inspected images](../verification/1856/README.md).

Blocked landing (#1948): the air pitch (it follows `vy`, so a stopped airborne bicycle noses down) could put the nose or tail into rising ground a few centimetres above the landing; the swept fall then failed every frame, the speed was zeroed and the airborne dismount guard refused the exit, so the bicycle hung there for good (seen after an instant U-turn at ~8 m/s on the 0.5 bank south of Sankt Lars 44). When the swept fall is blocked within `BICYCLE.maxDrop` of the wheel support and the support's own contact pose is hull-clear, `bikeStep` now lands on that pose with zero speed; a block higher up (wall, ceiling) still only stops the bicycle. `tools/bike1856finaltest.mjs` holds the component case, `tools/farwalktest.html` ("på cykel runt 44:s byggnad") the real-terrain one.

## Jetpack ascent medal (#1857)

Astronaut is a new medal, distinct from the unchanged Jetpackpilot take-off counter. `Player.update` emits `onJetRise(metres)` only inside the jetpack vertical-physics branch after the existing ceiling clamp and before lift snaps/rescues. Only positive actual displacement with positive vertical velocity counts, including coasting upward while wearing the active outdoor pack. Walking, ground steps, falls, indoor movement, spawn and repositioning never emit altitude. Main forwards the fractional delta to the existing stats path. No new input, flight-time feature, per-frame network message or render resource is added. First level 100 m is a gameplay **guess**, followed by the existing 1.5× cumulative medal curve (100/250/475…). [Verification](../verification/1857/README.md).

## Find all outdoor cats (#1885)

Kattspårare (`outdoorcats`, counter `stats.outdoorCatRounds`) is the first `linear` medal: level L at L finished rounds
(`thresholdOf` = base × L, capped at `MAX_LEVEL`), so each round of all outdoor cats found is the next level. Its row's `bonus`
(`OUTDOOR_CATS.hunt.bonus`, 500, *guess*) makes `bonusFor(L, medal)` = 500 × L (500, 1000 … 5000), level with the biggest rewards in
the game (Miele 1000, the shark fin 400); it is paid through the ordinary `evaluate` path, once per level and device, and server
restores pay nothing. The medal card's bar shows the round in progress (found / all cats, also after the top level) and lists the
found names (`.mc-cats`). The finding and the badges: [animals-audio.md](animals-audio.md#award-find-all-outdoor-cats-1885).

### Shared loose food (#1855)

Normal E/touch takes and places caught fish/nuts; online transfer waits for durable Room ACK and retains the hand on failure/full cap. The existing rest pose and full quaternion preserve tables. A missing upgraded server capability gives an update/wait message instead of an optimistic private copy. Shared food freezes on disconnect; explicitly offline personal play stays local. Shared nuts are pickup/hand-feeding objects, not targets of independent autonomous ground foragers. [Source-bound two-client/table evidence and limits](../verification/1855/README.md).

## Held objects throughout the existing walk area (#1862)

Moving the aim with an ordinary item such as the screwdriver used to test large parts of the neighbourhood
each frame. Since [#3592](../verification/3592/README.md), a downward look outdoors builds the placement
picker on demand. Large static meshes keep local bounds per run of `LIFE.place.batchTriangles` triangles.
Only overlapping runs reach Three.js, using a private draw range with the original geometry, materials and
face order. Custom raycasts such as the disabled desktop terrain splits keep their original path.
Run `node --test tools/groundplacementtest.mjs tools/scooter2229test.mjs` after changing the picker.

`groundplacement.js` owns ordinary outdoor support picks: actual opaque visible upward triangles, existing Player.groundAt/roof support, dry river predicate, full3D reach, WALK and existing collision segments. It rechecks support after the LIFE.place.floorGrid snap. Registered walkable roofs retain their own slopes; ground uses WALK.maxSlope. Ground queries collect mesh references/bounds lazily, preserve authored bounds, cull rays by boxes and cache unchanged positive aim with validation. The hidden desktop site-terrain master is queried only with a visible identical split render mesh, as terraincells.js reserves physical raycast for that master. No extra rendered assets or lights.

`main.js` stops floorSpot from using an indoor plane outside, and allows ordinary placeAt items outside without requiring outdoorPlace. Authored tops/stacks/containers keep priority, noPlace and vacuum/floorOnly handling remain, cats retain outdoorSpot. In #1868, items with outdoorPlace (such as Nut, #1755) retain outdoorSpot directly to eliminate raycasting overhead while carrying nuts in the park, and GroundPlacement.hit discards non-candidate meshes by reach and ray intersection before matrix updates or visibility checks. Life.floorY outdoors follows existing support with LIFE.place.supportTolerance; this allows a real LifeItem below0 while retaining indoor floor protection. Keep/Life formats are unchanged. `tools/groundplacementtest.mjs` and the held real-app `tools/placeanywhere1862browser.cjs` cover the bounded risks. [Evidence, exact source phases and limits](../verification/1862/README.md). [Nut carrying performance](../verification/1868/README.md).

Shared roof picnic (#1864): PicnicClient attaches only to the three site drink items, the two Runner food actions and two Rest spots. E/touch uses existing targets; take/drop/sip/pour/bite/sit wait for canonical ACK. Standing leaves locally immediately and queues seat release after pending work. Ghosts retains existing pose3/cup/bottle/toast contracts. Private dish/stock/Keep and shatter paths cannot mutate these shared objects. [Scope and evidence](../verification/1864/README.md).

## Server-owned clock/calendar controls (#1865)

The existing clock strip (typed time, pause/play, Nu, held spool), calendar and day/night
cheats call one TimeSync change path. Server persistence and projection are documented
in [storage](storage.md#shared-world-calendar-1865-supersedes-1774-time-storage). Spool
start/reversal/stop are shared discrete changes; running time does not create frame messages.
Nu is explicit and uses server Lund time; ordinary restart never calls it. Local test-time
URLs opt out. Shared receive applies fields/render hooks without publishing another edit.

Optional report screenshot (#1866): `tools/optionalreporttest.mjs` covers frozen payload/author/image-byte identity, failed capture and in-flight newer draft protection. `tools/optionalreportbrowser.cjs` uses the actual index dialog, main AdminReports binding and main render-complete capture hook on a tiny Three component with native keyboard/touch and local PUT interception. [Source hashes, result images and limits](../verification/1866/README.md).

The bicycle GLB frame connection omitted by its exporter is restored in both LODs
(#1912): the low frame tube now joins the steering head. Grip points, four instance
batches, ride/exit code and the garage/courtyard's shared geometry factory remain.
[Whole models and actual yard/moved proxy verification](../verification/1912/README.md).

## Continuous avatar surfaces (#1916)

The shared Avatar/Olof recipe keeps the existing 15-bone rig and pose/IK authority,
with continuous elliptical limb surfaces blended across the adjacent joints. Head,
eyelid and garment surfaces are built once per cached appearance variant; all
appearance/accessory controls and private palette buffers remain. Mirrors, remote
Ghosts, the customizer and OlofDriver consume this same geometry. The gameplay
three-box head collider and first-person Hand are independent. Artistic surface
assumptions live in `AVATAR_SURFACE`; no new per-frame mesh or material is built.
[Matched images, actual consumers and bounded costs](../verification/1916/README.md).

## Avatar self shadow in the sun (#2143)

Figures take no shadow map, so `src/avatarselfshadow.js` shades the sun on them analytically, in their own material (no extra draw, texture, mesh or network field). The sun's ray from a surface point is tested against six capsules (head, torso, two upper arms, two forearms: `AVATAR_SELF_SHADOW.capsules`, inner proxies smaller than the body; a point nearer than `skin` x r to a capsule's axis is that capsule's own surface and is skipped) and the cap's peak / hat's brim (`brimShape(kind)`: an ellipse in the head's frame derived from `AVATAR_HAT` and the skull; none for no hat or the beanie). Occlusion is soft (`soft` of r plus `pen` per metre of ray), capped at `max`, and multiplies only the directional light whose view-space direction matches `uSelfSun` (a spliced `lights_fragment_begin`: `selfLightsChunk`), so hemisphere, ambient and `uLight` / lamp light (#2017, #2039, #2090) are unchanged. `GLSL` and the JS functions (`capsuleOcclusion`, `brimOcclusion`, `selfOcclusion`) are the same arithmetic. `AvatarLight.apply` calls `avatar.setSun(dir, k)` with `sunSelf` (`avatarlight.js`): only outdoors outside shade, strength = sun intensity / `sunRef` (overcast, dusk and night fade it); `SelfShadow` eases the strength (`ease`). `Avatar.update` calls `updateSelfShadow` once (last frame's bone matrices): 6 capsule uniforms (2 vec4/vec3 each), one head-frame mat4, sun / brim vec3 / vec4, about 1 us of CPU per avatar (measured in Chromium, `cpuUsPerUpdate`), nothing while the strength is 0; in the fragment ~6 capsule tests and the brim, skipped when `uSelfK` is 0. Not covered: shadow from the hair, the figure's shadow on the world (that is #2010) and the own first-person view / far figures. Cache key suffix `-self2143`. Checks: `node --test tools/avatarselfshadowtest.mjs`; `tools/browsertest.sh node tools/avatarselfshadowbrowser.cjs SITE docs/verification/2143` on `tools/avatarselfshadow.html` (left half off, right half on).

## Carry pose by held category (#2144)

`src/avatarcarry.js` (pure; `tools/avatarcarrytest.mjs`) maps the held category (`hi`, `src/heldcategory.js`) and the gaze pitch to hand targets, a torso lean and the proxy's shift/tilt; `Ghost.animate` (`src/ghosts.js`, the held-item block) applies it to remote avatars and the mirror self-ghost, so nothing new goes over the wire. Kinds (`AVATAR_CARRY` in `src/config.js`, all *guess* by eye): `one` (default, one hand out), `heavy` (box, gift, plant: both hands, back-lean), `tray` (plate, book), `hang` (bag, fish: relaxed arm at the side), `hug` (`plush`), `eyes` (binoculars, both hands up to the eyes), `aim` (flashlight, rod, spray can, harpoon, cue: the arm and proxy follow the gaze pitch, clamped). Every `HELD_CATEGORIES` entry has an explicit kind (tested). The lean is eased and added to the pending pose after `Avatar.update`; it is off when seated, in gym/bike/water, dancing, waving, hugging or airborne. `plush` is a new category (Pingping, `handPose: 'hug'`; Miele travels as the carried cat): the Worker's `cleanState` takes its whitelist from `heldcategory.js`, so **deploy the Worker before the client** (an old Worker drops `plush` to none). Browser check: `tools/ghostcarry.html` + `tools/ghostcarrytest.cjs` (front and side shots; `?plush=box` shows the old state); `tools/ghostitemtest.cjs` frames each close-up on the proxy's actual position.

`src/avatarmouth.js` (pure; `tools/avatarmouthtest.mjs`, #2160) times a sip / bite / toast on a remote figure: `mouthPose(kind, age)` gives the right wrist target (to the mouth, or the glass up and forward for a toast), a head tip-back and a small torso lean; `Ghost.animate` blends it over the existing hand targets, adds the head tip to the gaze pitch and the lean to the pending pose (`Ghost.startMouth`). Tunables: `MOUTH` in `src/config.js` (*guess*). Triggers: our own sip / bite call `sfx.mouth('sip' | 'bite')` (cups, beer, beer can, glass, dishes; fruit, fries, fish fingers, cooking, popcorn, chicken), `main.js` sends it as a `'snd'` event (`SOUNDS.kinds`, no new wire type; `Ghosts.sound` keeps its 0.5 s rate limit); a received `'snd'` sip/bite or the existing toast `'c'` starts the move on that ghost. Old clients drop the unknown kinds. The Worker's `PLAYERS.sounds` must list the kinds, so **deploy the Worker before the client**. Browser check: `tools/ghostmouth.html` + `tools/ghostmouthtest.cjs` (`?off=1` shows the old state).

`src/avatartype.js` (pure; `tools/avatartypetest.mjs`, #2174) shows a remote figure typing in the chat: the chat's existing "skriver…" flag (`Chat.bubble` sets `ghost.typing`, `unbubble` clears it; no wire field) eases a weight in / out (`typeStep`, `TYPING.up` / `down`), `typePose` gives the right wrist in front of the chest plus a head tip down and a small forward lean, and `Ghost.animate` blends it over the hand targets like the sip (`blendHand`). `typeAllowed` suppresses it while cycling, driving, swimming, armed, airborne, in a gym / lying pose, knocked out, kissed / hugged, or when a held item, sip / reach, wave, dance, cue or carried cat already has the hand. The phone in that hand is #2217's (below). Tunables: `TYPING` in `src/config.js` (*guess*). Browser check: `tools/ghosttype.html` + `tools/ghosttypetest.cjs` (`?off=1` shows the old state). #2216: an away player (`Ghost.away`, the room's `aw` state flag, see storage.md `src/ghosts.js`) takes the same pose until #2217 adds the phone.

`src/avatarphone.js` (pure helpers + GLSL; `tools/avatarphonetest.mjs`, #2217) puts a generic smartphone (rounded body, thin-bezel screen, camera island with three lenses on the back; no brand or logo) in that right hand. It is part of every variant's shared geometry on the hand bone (face parts 96–98, after the flyaways so earlier parts keep their vertex order, ~0.27 k triangles, `phoneExtraTriangles` for the budget tests) and collapses to a point until the typing weight reaches `AVATAR_SMARTPHONE.show` (`uPhone.x`, set by `Avatar.setPhone(w, dt)` from `Ghost.animate`, which also gives the hand the `flat` grip): no extra draw call, texture, program or light. The screen's content (a chat scrolling over a keyboard whose keys light up) is procedural in the avatar's fragment shader, and its cool light on the face / hand / chest is one directional term in the same shader (`phoneGlow` / `phoneLightGLSL`: weight × N·L × (spill + facing^focus) / (1 + (d/d0)²), faded out at `range`, aimed at the face: × `low` … 1 by the surface's height above the phone (`rise`) and × `cloth` on clothes and hair, so the face, eyes, lips and chin take the glow and the shirt below the collarbone and the holding hand only a faint spill); `uPhoneAt` / `uPhoneN` (the screen's world centre and normal) are set per render from the hand bone (`installPhone`, mesh `onBeforeRender`, so mirrors agree) and moved to view space with `viewMatrix`, so no new varying. The pose (and so the phone) also runs while `Ghost.away` is set (#2216's away figure). Far LOD figures (#1966) and the mirror preview (#1994) show no phone (weight 0). Tunables: `AVATAR_SMARTPHONE` in `src/config.js` (*guess*). Browser check: `tools/ghostphone.html` + `tools/ghostphonetest.cjs` (face and over-the-shoulder close-ups, day and evening; serve a pre-#2217 checkout for the before images).

`src/avatarreach.js` (pure; `tools/avatarreachtest.mjs`, #2161) makes a remote figure reach for a door handle or a loose thing another player used: `toFigureFrame` turns the world target into the figure's frame (root yaw + body turn), `reachPose` gives the nearer free wrist's target (limited to `REACH.arm` from where the squat and lean put the shoulder), a crouch / forward lean / head-down bend from the target's height (`bendFor`), over `REACH.up` 0.35 s + hold + return; targets farther than `REACH.range` or behind are ignored and seated / riding / posed / swimming figures skip it. `Ghost.startReach(world)` stores it; `Ghost.animate` blends the hand (the other hand when the near one is busy) and adds the bend to crouch / mouth head / lean. No wire field: `DoorSync.onRemote(by, where(id), m)` (door `dr` change with `by`, opening centre; `main.js` adds the handle height `REACH.handle`) and `ThingShare.onOther(by, pos, mode)` (a `th` take / put by someone else, before the thing moves) start it on `ghosts.others.get(by)`. Tunables: `REACH` in `src/config.js` (*guess*). Browser check: `tools/ghostreach.html` + `tools/ghostreachtest.cjs` (`?off=1` shows the old state).

## Cycling motion for riders and bicycles (#2148)

`src/bikeride.js` (pure, no three.js; `BIKE_RIDE` in `src/config.js`, all *guess* values) turns the speed, yaw rate and slope that every peer already
sees into a ride state: crank cadence from an auto-shifting gear (about 54 rpm at 5 m/s, 80 at 11, instead of the old ~240), a freewheel (crank stops, wheels
keep turning) when decelerating or on a downhill steeper than 3.4 degrees, lean into the curve (`atan(v * yawRate / g)`, bounded, smoothed; bike and rider roll
together), bike and rider pitch from the slope, standing out of the saddle on a steep climb (hip up, torso forward, small rocking with the pedals), the fork's
steering angle, where the hands sit on the turned handlebar (`bikeGrip`, about the model's leaning steering axis) and where the feet are (`bikeFoot`). `Ghost.poseBike` (`src/ghosts.js`, remote riders and the mirror self-ghost) feeds it
from the interpolated heading and `vy`; the bike mesh uses Euler order `YZX` (heading, pitch about z, roll about the forward x), the avatar object `YXZ`.
Wheels, crank (pedals stay level) and the fork/handlebar/front wheel turn in the vertex shader (#3526: Foundry's `turnCycle` with its per-vertex `cyclePart` = part, steered; `bikemodel.js` `turnBike` sets wheel,
crank and steer, one material per bicycle): the ghost bike (`ghostBike`), the ridden garage bikes (`garage.js`, `place(p, yaw, pitch, ride)`) and the yard-rack bikes by Hus L
(#3377: `bikeFleet`'s per-instance turns, which `streetlife.js` `place()` writes). Courtyard rack bikes live in a merged batch, so
`place()` rewrites their vertices on the CPU with the same parts (`bikePartMatrices`). The player keeps `riding.ride` (`Player.bikeStep`); an optional
camera roll `BIKE_RIDE.cameraRoll` is 0 (off). Tests: `node --test tools/avatarbiketest.mjs` (helper), `node --test tools/bikemodeltest.mjs` (the model against the rides), `tools/avatarbike.html` + `tools/avatarbiketest.cjs` (component page,
before/after images in [`docs/verification/2148/`](https://github.com/solwation/lunden-3d-apartment/tree/f1373e6ee02316bae3b5d0b3608b0f279cb7ff11/docs/verification/2148)), `tools/ghostbiketest.cjs` (the real app, also checks the own bike's wheel turns).

## Weapon aim from the gaze (#2149)

`src/avataraim.js` (pure; `tools/avataraimtest.mjs`) maps the weapon (`h`, `COMBAT.weapons`) and the gaze pitch (`look[1]`, already on the wire; no new field) to hand targets, a torso lean and the prop's tilt. `Ghost.animate` (`src/ghosts.js`, after the weapon-hand block) applies it to remote avatars and the mirror self-ghost: the wrist sits on the line from the shoulder at the look's elevation, the prop in the right hand is tilted by the pitch, and the torso leans back looking up / forward looking down (it reuses the eased `carryLean` of #2144; a weapon takes precedence over a carried item). Kinds (`AVATAR_AIM` in `src/config.js`, all *guess* by eye): `long` (rifle, Nerf: support hand on the fore-end), `bow` (bow out in the right arm, left hand drawing the string), `one` (wand, web: one arm along the gaze), `swing` (saber, ball: unchanged, no aim). Pitch is clamped to `pitchLimit`. Hit detection is unchanged: the client's skinned body contacts follow the posed arms (a raised arm is a body contact, the server computes head boxes itself). Browser check: `tools/ghostaim.html` + `tools/ghostaimtest.cjs` (side view of rifle / bow up, level and down, Nerf and saber).

Lying down, getting up and sleep (#2163): local per figure, no network field. `src/avatarmotion.js` `transitionPose(..., restKeys)` plays a short sequence when pose 2 (lying) is entered or left from poses 0/1/3 instead of a one-frame switch: `lieKeyframes` builds the stations in the bed's frame from the collected seated and lying poses (`sit`: seated torso with the hips where the lying hips are and the feet flat on the mattress, `legs`: legs straight out with the torso `legsMix` of the way back, `lie`), `sequenceAt(dir, age)` (pure) gives the leg and eased share (down: `AVATAR_SLEEP.down` s, up: `up` s), `mixPose` blends two collected poses. Getting up reframes the bed stations to the new root, so the figure rises where it lay. A root jump over `reset` m skips it. `Ghost.restKey(n)` supplies the collected rest poses. `src/avatarsleep.js` (pure) derives sleep from time in pose 2: after `eyes.after` s the lids shut (`Avatar.sleepEyes` is max'ed into `uBlink` in `updateEyes`) and open within `eyes.open` s on leaving; `depth` ramps up over `ramp` s and `updateBreath(..., { sleep })` slows the breathing to `breath` of its rate; once asleep the figure turns on its side (`roll` rad, `applySleepRoll` rotates `avatar.object` about the long axis around the hips, cosmetic: colliders and head boxes keep the plain body) every `turn.wait` s. Tunables `AVATAR_SLEEP` (*guesses*). Checks: `node --test tools/avatarsleeptest.mjs`; `tools/browsertest.sh node tools/avatarsleep2163.cjs SITE docs/verification/2163` on `tools/avatarsleep2163.html` (real `Ghost.animate`, before = frozen base modules under `/before/`; [result](../verification/2163/)).
- **#2167 onlookers see hits and knockouts** (`src/avatarknock.js`, `AVATAR_KNOCK` in config.js, `Ghost.noteLives`): derived from the state's `l` lives, no wire field. A drop flinches the figure (#2036) away from the nearest armed player (`Ghosts.shooterFor`); lives back up together with a teleport (the room resets a knocked-out player to the maximum and sends them to the start) is a knockout (#3319: the room sends the reset lives at once at the old place and the teleport only with the target's next state, a round trip later, so `knockPair` pairs a rise and a teleport in separate states within `AVATAR_KNOCK.pair` s in either order, collapsing where the figure stood before the teleport; a drop clears a pending half): the figure sinks into a squat and topples away from the shooter for `AVATAR_KNOCK.total` s drawn where it stood (`avatar.object` displaced, root visibility also from the old place), while the network place (head boxes, pick body) is already the new one. Tests: `tools/avatarknocktest.mjs`, `tools/ghostknocktest.cjs` (`tools/ghostknock.html`, real Ghosts, `?off=1` = before, `?order=rise|far` = the room's real two-state order, #3319).

Avatar reflections and clear lenses (#2173): the avatar's one material samples the shared painted room (`roomEnv()`, via `src/roomprobe.js`) in its own fragment shader (`uAvEnv`, one texture for all figures, `textureLod`, no per-avatar texture or program). `src/avatarenv.js` adds the reflection of metal (rings, bracelets, the watch case, earrings, chains, pendants; gold keeps its tint at grazing angles), the glasses' frames (dielectric f0 0.06) and the wet eyeball (inside `eyeGlint`'s block) before `outgoingLight *= uLight`, so the local light level dims it; outdoors (sun share `uEyeLit.y`) the hemisphere light's sky/ground gradient and a sun spot replace the room. The live probe maps (#2151) are PMREM cubes and are not used here. Glasses kinds 1 and 2 got clear lenses (`FACE_PART.lensRound` 27, `lensSquare` 28, collapsed unless chosen) drawn with alpha-to-coverage like the flyaways: coverage `lensAlpha` is faint head-on, stronger at grazing angles and where the reflected room is bright; without MSAA (`uFly.y` 0) only the strong parts are kept. The lens' shading normals curve outwards (`curveLens`), so the reflection varies across it. `src/avatarglasses.js` builds the rounder frames (torus 5 x 24; the square rim a tube along a rounded rectangle; round temples and bridge) and holds the pure maths; `glassesExtraTriangles()` (+~740 triangles in the shared head geometry, 17 096 -> 17 836 per avatar measured in the browser run) is subtracted by the head/nose/curl/short-hair/socket budget tests. `RING.shine` (the emissive stand-in) fell from 0.12 to 0.04. Tunables `AVATAR_ENV` (*guess*), cache key suffix `-env2173`. Checks: `node --test tools/avatarglassestest.mjs` and `tools/browsertest.sh node tools/avatarglasses2173test.cjs SITE docs/verification/2173` on `tools/avatarglasses2173.html` (indoors / outdoors close-ups of glasses, earrings, chain, ring, bracelet, watch). Result: [`docs/verification/2173/`](https://github.com/solwation/lunden-3d-apartment/tree/f1373e6ee02316bae3b5d0b3608b0f279cb7ff11/docs/verification/2173).

## Living Santa (#2171)

`src/santalife.js` holds the pure curves (belly breathing, head yaw/pitch toward a target clamped to a natural range,
sleeping pose with a slowly sagging head that snaps up in a nod, laugh shake, baked region weights); every number is a
visual guess in `SANTA.life`. The body keeps one mesh and one draw call: `livingBodyMaterial()` patches the existing
material so the head turns about the neck and the belly breathes/shakes from the per-vertex `region` weights (x head,
y belly). They are baked into `models/santa.glb` as `_REGION` (`node tools/buildfiguresglb.mjs --santa-only`, +68 KB) and
computed from the same function if a GLB lacks them (#1914 fallback). The shadow depth pass is not displaced.
Body, arms and glass live in a `torso` group: asleep Santa sits in the sofa corner with the legs unchanged and only
the torso leaning back (no more 90 degree roll and bob). `main.js` gives `santa.tv` (the lit living-room screen) and
`santa.viewer` (the camera); he looks at the TV, at the visitor during and 1.6 s after a greeting, and the laugh
shakes the belly in the last 0.8 s of the greeting, matching the HO HO sound. `tools/santalifetest.mjs` covers the
helpers and the real `Santa`; `tools/santalifeapp.cjs BASE OUT` captures the real-game images.

## E-scooters (#2229)

Ryde-style rental e-scooters (generic teal, no logo or text) stand on the pavements round the block. `src/scooters.js` builds them as one
`InstancedMesh` (one draw call plus one shadow call; `frustumCulled` off because the instances are spread over the area) from
Foundry's shared e-scooter (#3527: `scooterModel()`, `src/realism-foundry-3d/escooter.js` at its `low` level, 620 triangles, vertex colours
and one small finish map). The **tuning hatch** is the lid on the box on the stem. Where the deck, the grips and the hatch are comes from the
model, never from a number here. `SCOOTER` in `src/config.js` holds every value, all *guess*. Placement (`scootermotion.js
scooterSpots`, pure, deterministic): candidates every `SCOOTER.step` m along each road with `walks` (today Sankt Lars väg's two pavements),
`inset` of the pavement width out from the kerb, kept when `roads.js onWalk(x, z, -0.35)` and not `onVehicle(x, z, 0.6)`, inside
`SCOOTER.area` round the block, picked in a seeded order at least `spacing` apart: `count` 22, `lowMemoryCount` 8 on phones.

**Riding reuses the bicycle.** Each scooter is a record in `world.bicycles` (`isScooter`): the same E / click / touch mount, joystick or
WASD, support, hull, kerbs and crests, landing, splash, edge notice, dismount and touch buttons as the bicycles. `Player.bikeStep` takes
the speed profile from `bike.motionProfile()` (`bikemotion.js bicycleSpeed(…, P)` and `bicycleTakeoff(…, M)` gained an optional profile;
the bicycle's own is `BICYCLE`), `bikePose` the scooter's `eye` (standing on the deck), `cameraBack` and `cameraPitch`. The
first-person hands are not drawn on a scooter (its handlebar is below the standing rider's view; the speed display is the HUD's). The contact and hull geometry stays `BICYCLE`'s. Untuned: motor to 20 km/h, hard cap 20 km/h also downhill;
tuned: 90 km/h with a faster motor (`SCOOTER.tuned.motion.pedal` 6 against 2.2 m/s²). A scooter's launch speed is lower than the
bicycle's so a 20 km/h scooter hops a kerb; `maxLift` caps the take-off. The tuned profile's travel substep is `step` .12 m (the
bicycle's .05) so 90 km/h needs about as many substeps per frame as a bicycle at its top speed. Parked or left anywhere a scooter is solid (`footprint`). Where
one is left is shared by the room (#3593, below), as its tuning is (#3473); without a room a reload puts it back on its spot. The bell (B) works as on a bicycle.

**Tuning.** The screwdriver (`Screwdriver`, a Holdable, class in `POCKET`, held category `tool`) lies on the fuse box in the hall's EL/C
cabinet beside the flashlight (`SCOOTER.screwdriver`). With it in the hand, a ray hit within `SCOOTER.hatch.aim` m of a scooter's hatch
turns the focus into `scooterTune` (elsewhere on the scooter E still mounts it). Held E / the mouse button / the touch action button
advances the progress only while the hatch stays aimed at (`scootermotion.js tuneStep`, `Tuner` in scooters.js); letting go pauses it.
`SCOOTER.tune.time` 10 s in all (the fuse box's `POWER.repair` is 30 s); the prompt carries the same kind of progress bar as the fuse
box. Done: `scooter.tuned`, `stats.scooterTunes`. The speed display is a HUD element (`#speedo`, one DOM element): km/h and "Max 20" /
"Trimmad · max 90", shown only on a scooter.

**Jumps, slow motion and the chase camera.** `Player.bikeStep` keeps `riding.clear` (m clear of the ground in flight). `main.js
scooterFrame` (after the focus) counts a flight of at least `SCOOTER.jump.min` m on landing (`trackJump`), keeps the best in cm and
the top speed in km/h (`stats.js recordBest`), adds metres ridden, and runs `slowMoStep`: once a flight gets `SCOOTER.jump.slowmo` m
clear the slow motion latches until the landing; only the own physics dt (`player.update`) is scaled (to `jump.scale`), eased with the
real frame time. The network send rate, the world and other players are untouched. `scooterChase` eases the camera to `chaseCamera`
(behind and above, looking at the rider; the camera yaw stays the scooter's heading, which the bicycle steering reads), the render then
hides the camera's children (first-person hands) and shows the self-ghost standing on the deck with its hands on the grips, posed as
another rider (`sc`, `bikeAt`; #3537). Foundry's person takes a while to build, so `Ghosts.readySelf` starts it once the start-up is
over; otherwise the first jump had no rider. It eases back on landing.

**Statistics, medals, top list.** `lunden.stats` gains `scooterMetres`, `scooterJumps`, `scooterJumpCm` (best), `scooterTopKmh`
(best), `scooterTunes`; all five are `/boards` counters in `src/boardcatalog.js COUNTERS` (Worker validation is the generic clamp:
`perMin` / `start` sized for 90 km/h, one record jump up to `jump.maxCm`, the tune time). Top list `hogsta-scooterhopp` ("Högsta hopp
med elsparkcykel", kind `most` on the best jump in cm). Medals: `scooter-km` (first level 1 km), `scooter-jumps`, secret `scooter-tunes`.

**Shared world (#2235).** A rider on a scooter sends the optional wire field `sc` (the scooter's heading in the camera-yaw convention, as `bk`;
no `bk` is sent then, so an older client simply sees a standing figure and ignores `sc`). Worker `cleanState` keeps a finite |sc| ≤ 100,
rounded, only when no `bk` came; `cloudflare/trails.js` lays no footprints while `sc` is present (as for `bk`). `Ghosts.push` takes `sc`
into the snapshot slot `bk` uses (so `bikeWire`, the interpolation, the send-throttle and every riding gate behave as for a bicycle) plus a
`sc` 1 flag; `Ghost.setBike(on, scooter)` / `bikeAt` swap in `ghostprops.js ghostScooter` (the same `scooterModel()` geometry, one draw call,
one `MeshLambertMaterial` shared by every peer) and `poseScooter` stands the figure on the deck (the model's `hold.deck` lift, `SCOOTER_GHOST` hip /
lean / feet / knees in config.js, *guess*; hands on the model's `hold.grip` for a rider of any height, legs still, body along the heading). Cost: +1 draw call per remote
scooter rider. The own mirror (`Ghosts.mirrorAt`) stands on the deck from the local `mine.sc` but draws no second scooter (the real one is in
the world). Real app, two clients: `tools/browsertest.sh node tools/ghostscootertest.cjs GAME WORKER` (images [`docs/verification/2235/`](https://github.com/solwation/lunden-3d-apartment/tree/74f4743e95421447ff334f39b1065d896140a51b/docs/verification/2235)).

Tests: `node --test tools/scooter2229test.mjs` (caps, acceleration, braking, take-off, tuning progress, jump/slow-motion thresholds,
chase camera, spots, catalogue). Real app: `tools/browsertest.sh node tools/scooter2229browser.cjs BASE OUT` (placement and mounting,
draw calls with / without the batch, the screwdriver from the cabinet and hold-to-tune incl. pause, untuned cap and tuned speed on Sankt
Lars väg, kerb hop, a test-launched big flight with slow motion and the chase camera and its return; images in
`docs/verification/2229/`).

**Vehicles stand at the same place for everybody (#3593).** Every e-scooter, rideable bicycle and the jetpack has an id (`scooter-3`,
`yard-0-2`, `courtyard-1`, `garage-…`, `storage-cage-…`, `jetpack`; `VEHICLE_SYNC.id` is the room's list of accepted forms, so a new
kind is added there). `src/vehiclesync.js` compares what we ride / wear each frame with the frame before, so every way of getting off is
told: `{ t: 'vh', id, k: 'r' }` (mine), `k: 'p'` with place, yaw and lean (left there) or `k: 'h'` (home). The room
(`cloudflare/vehicles.js`, which documents the protocol) tells the others, saves the rows and lists them in every welcome (`vehicles`,
also empty: that is how the client knows the room has them; an older Worker leaves everything local). One rider at a time: the room
keeps the first, the other gets off (`VehicleSync.giveUp`, in the air only when down). While ridden the vehicle is kept out of sight
(`VEHICLE_SYNC.hidden`) and cannot be used; the change waits up to `wait` ms for the peer's later drawn figure. A rider who vanishes
leaves it where they were (`d: 1`: each client stands it on its own ground); a player away (#2216) keeps it. One left alone goes home
after `ms` (30 minutes, as a tuning), in the room and in every browser. The room wins over what a browser saved (the jetpack's `keep.js`
spot); only what was left without a connection is offered to it. Ids a client does not have (a phone has 8 scooters) are ignored.
Tests: `node --test cloudflare/vehicles.test.mjs`; `tools/vehicles3593browser.cjs GAME WORKER [OUT]` (two apps and a late phone).

**A tuning is shared and ends (#3473).** A tuned scooter is tuned for everybody until `SCOOTER_TUNING.ms` (30 minutes) after its last
ride, whoever rides it; it never runs out under a rider. `src/scootertuning.js` keeps `tunedUntil` on each record and sends
`{ t: 'sk', i }` ("tuned and in use now", `i` = the scooter's index, the same on every client) when it is tuned, mounted, left and
every `every` ms of a ride. The room (`cloudflare/scooters.js`) answers everybody with the time left, saves the ends in its own
storage (hibernation and an empty room do not end them) and lists them in the welcome (`scooters`). Without the room the same half hour
runs in the browser. In Unreal the launcher keeps the times (`SharedScooters.cs`, row `sk`) and `scooter_ride.py` `ReadTuned` / `UseTuned`
read and renew them. Tests: `node --test cloudflare/scooters.test.mjs`, `tools/unreal-engine/tests/scooter_tuning_test.py`,
`SharedScootersTests.cs`.

## Turning a piece freely in Möblera om (#3494)

While a piece is being placed the wheel turns it by any amount: `REARRANGE.wheelTurn` degrees per pixel (a mouse notch of
100 px = 2°, a trackpad as fine as its own steps), up = the way R turns, at most `wheelMax`° per event. R and a tap on ↻ still
turn `LIFE.place.turn` (45°); ↻ held down turns `holdTurn`° a second until it is let go (the way to do it by touch). The status
line shows how far the piece is turned. A pendant keeps the wheel for its height (#1106) and turns with Shift + wheel. In
`rearrange.js`: `twist`, `wheel`, `holdTurn`. Things in the hand (`turnPlacement`) keep their 45° steps.
Browser test: `tools/turn3494browser.cjs` (wheel, saved odd angle, pendant, button held by mouse and touch).

## Loose things and pot plants in Möblera om (#3491, #3492)

- What lies on a moved piece comes along, and so does the *home* of a thing that is elsewhere just now (in a hand, put down, in Förrådet):
  `homesOnPieces` / `carryHome` in `rearrange.js`. `reconcileRugSupport` lowers and raises a piece with everything on it when the rug
  under it changes. After an own confirmed move `thingShare.again` tells the room where the put-down things on it are.
  The New Year flutes stand in the coffee table's own frame (`newyear.js`).
- Every pot plant is a piece (`plantpieces.js`): the pots on the window boards (`f-pot-sill-<window>-<place>`) and the plants on furniture
  (`f-pot-<type>-<floor>-<n>`). It stays a Holdable that E lifts in ordinary play. The piece's pose is the plant's *home*, so moving it
  moves the place it is put back in, saved and shared like furniture. A pot moved from its window is drawn as its own model instead
  of in the merged plants (`SillPot.homeMoved`). It goes with the furniture its place is on, and can be put in Förrådet.
- Check: `node --test tools/plantpieces3492.test.mjs src/thingshare.test.mjs`, `node tools/rugsupporttest.cjs`.

## Curtains and blinds under a finger (#3549)

While `#blind-panel` is open on a touch screen a finger on the cloth draws it: `BlindPanel.drawByHand` (`src/blinds.js`) listens before
`touch.js`, puts the finger on the cloth's plane and asks `pull(p)` of the `Curtain` (the nearest leading edge follows) or `Blind` (the top
rail follows). Beside the cloth (`reach`) a finger looks around as usual. The arrows work as before; a long press brings up no menu.
On phones (`lowMemory`) the shadow map waits until the cloth has stopped (`Blinds.onRest`). On a computer it follows all the time. The map's
usual redraw (`QUALITY.shadowInterval`) goes on, and taking hold of a curtain no longer starts the 1.5 s of redraws that other things do.
Check: `node tools/curtaindrag3549browser.cjs http://localhost:8137 OUT`.

## Förrådet (#3481)

In Möblera om any piece can be put away: **Till Förrådet** (L) for the piece aimed at or held, **Förrådet (n)** (B) for the full-screen
view of what is there. A press on a thing takes it in hand as an ordinary move; cancelled, it is still in Förrådet.

- State: a piece's saved pose may carry `stored: true` (`cloudflare/layout.js`); the next move without it takes the piece out, and
  "Återställ allt" empties it, except for what lies there from the start. The pose is where it stood, so an older client simply shows it there.
- `rearrange.js`: `store`, `take`, `storedPieces`, `setAway`. A group (the TV on its bench) goes together; small loose things fall to
  what is under them. A stored piece has `userData.seasonHidden`: no collision, target, seat, surface or light anchor. A pendant's
  lamps get `away` (lights.js); `quietStored` in main.js turns off TVs, computers, laptops and speakers. The Christmas tree stays
  away in December too. A floor piece can only be placed on its own floor, like any move; the message says which.
- There from the start (#3543, #3544): a `FURNITURE` item with `stored: true` (`src/config.js`): the bookcase `laiva`, the desk `plaindesk` and
  the chair `deskchair`, and the cabinets `tonstad`, `alsted`, `anjavitrin`, `anjaskank` and `paula` (#3564–#3571, `oakCabinet`). Without an entry of its own in the layout such a piece is in Förrådet, in a first visit and in a saved home alike, so no
  migration is needed. It has no floor of its own: alone in hand it can be placed on the floor you are on (`roams`), and the saved height tells which.
- Glasses and bottles (#3578): when a piece is put away and one of the glasses or bottles that belong on it would land on a cabinet with
  glass doors, all of them stand on the shelves behind the glass, bottles lowest (`Rearrange.showcase`, `src/showcase.js`). Their own place
  moves there too. It is worked out from the layout at every load, so a home from before gets it as well; what somebody has put down
  by hand stays. `p.dropped` holds each thing's place on the piece, and the piece has them back when it comes out.
- Every shelf of the oak cabinets is a place to put things down. A shut door is the nearer target, so it must be open first.
- `storageview.js`: the view; `pieceproxy.js` draws each picture from the piece's own meshes, one a frame, kept until the piece changes.
- `storagepile.js`: the heap in our cage in the basement (`STORAGE_PILE`). Built when somebody is near, one piece a frame, into one
  vertex-coloured mesh in the cage's material (plus a mesh for each picture), simplified to a triangle budget. Poses follow from the
  piece ids and the order they were put away, so everyone sees the same heap. No targets; it blocks the way one metre inside the door.
- Check: `node tools/storage3481browser.cjs http://localhost:8137 OUT [function|phone|heap|new]` and `cloudflare/layout.test.mjs`.

### Copies and the view over everything (#3545)

- **A copy is an entry in the shared layout.** Its id says what it is: `f-copy-<number>-<the original's id without "f-">`
  (`src/piececopy.js`, read by the browser and the Worker). An older page ignores it. A copy of a copy is a copy of the original,
  with the shape and materials of the piece it was made from. A pose and a choice are saved the way an original's are, so moving,
  Konfigurera and Förrådet need nothing of their own.
- **Making one.** "Skapa kopia" (`N`, the button in the help panel, or a card in the view) puts a copy in hand under the rules of a
  piece taken out of Förrådet. It exists once it is put down; cancelled or refused it is gone. Two players who get the same number
  both keep theirs: the second takes the next one.
- **`src/copies.js`** builds it while the page runs, with the original's builder (`placePiece`), and connects what it does: seats,
  beds, lamps, speakers, drawers, screens, watering. Pictures, posters and mirrors share the original's meshes. What can be taken
  from a piece stays with the original, and a copied screen shows its own programme. Only the basketball holder and the Christmas
  tree cannot be copied. `drop` takes everything back out of the same lists; add a new list there as well as in `build`.
- A copy belongs to no floor: one taken from Förrådet is built again for the floor (a ceiling lamp: the room) one stands in.
- **Lamps.** The lamps' light has room for `PIECE_COPIES.lamps` more (`lampwash.js` `add` / `drop`, a count in the shader). The
  floor pools and halos are built again when a lamp comes or goes (`Lights.layers`).
- **Limits.** At most `PIECE_COPIES.max` copies. Only a copy that lies in Förrådet can be thrown away (`remove: true`), after a second
  press. "Återställ allt" puts the copies in Förrådet.
- **The view** (`storageview.js`) has a card for every kind of piece in the home: put away first, then by name, with "Utplacerad" and
  how many there are. Pieces share a card when they are built alike and have the same choices (`kindOf`). "Dölj utplacerade" is
  remembered per player. A picture is made when its card comes into view. The heap in the basement still shows only what is put away.
- Check: `node tools/copies3545browser.cjs http://localhost:8137 OUT [function|kinds|phone]` (`kinds` copies every kind of piece and
  fails if anything of it is left behind) and `cloudflare/layout.test.mjs`.

## Konfigurera (#3484)

In Möblera om a piece of furniture can be configured as well as moved: **Konfigurera \<name\>** (K) for the piece aimed at or held, the
same button in the menu, and E on what can only be configured (curtains, towels, shades). It opens a full-screen view: the piece large
and turnable (drag, wheel, pinch, arrow keys), its shape, its measurements and its materials beside it. **Klar** saves for everyone,
**Avbryt**/Escape leaves it as it was, **Återställ original** fills in the first look, saved with Klar. This is the only place where
materials are chosen; the menu's own material library, its corner/loft buttons and V are gone.

- `piececonfig.js` (no Three, no DOM; the Worker uses it too): the form of each piece. The options are Foundry's own description of the
  model (`foundry-parameters.js`, generated by `tools/foundry-parameters.mjs`) minus what the flat leaves out, with Swedish names and
  narrower limits. `encode(values)` gives one string, only what differs from the first look: `width=2.6;chaise=left`. The bunk keeps
  its older strings (`loft-laptop-3`). To make another piece configurable: build it from its Foundry model with `it.config`, and add
  its form.
- `pieceshape.js`: `userData.variant` of such a piece. `apply(choice)` builds the piece again with the new shape, the same way as at
  load, and swaps meshes, footprint, seats, surfaces and material handles in place.
- `rearrange.js`: a session `config` (`beginConfig`, `configure`, `confirmConfig`, `cancel`). Choices are tried on the piece itself,
  seen only here. The shape is the `variant` surface and is saved like a material, in one write with the revision of each choice: two
  visitors changing different things are both kept, the later of two changes to the same thing is refused and shown the first.
- No room: `configProblem()` says why, and **Flytta och spara** in place of Klar takes the piece in hand with its new shape; place and shape
  are saved in one write. Standing in another piece is allowed, as when moving, but said (`configNote`). A shape cannot change while
  something lies on the piece; what a new shape no longer carries falls to what is under it.
- `configureview.js`: the view. The game's renderer draws the piece alone, in tiles, only when something changed; the flat is not drawn
  meanwhile.
- Check: `node --test tools/piececonfig.test.mjs cloudflare/materialcatalog.test.mjs` and
  `CLOUD=http://localhost:8145 node tools/configure3484browser.cjs http://localhost:8137 OUT [sofa|desk|shared|all|phone]`.

## Riding into a wall (#3474)

At RIDE_CRASH.speed (4 m/s) or more *straight into* a wall the rider of a bicycle or an e-scooter is thrown off: the fall in the own slow motion and third
person, a few seconds on the ground, up again, one life shorter. `src/ridecrash.js` holds the pure parts (the speed into the wall from a fan of open
directions, the landing place, the pose, the clock, the camera's side); `player.js` `bikeCrash` is asked only where a forward move is blocked, so kerbs,
stairs, steep ground and the edge of the map never count, and nothing happens in the air or without room for the body. Hedges, cars and doors do count.

- The vehicle stays where it was. Riding again right after is safe for `rest` s.
- Life: `{ t: 'fall', id, crash: true }` costs RIDE_CRASH.lives in the room (`Combat.crash`; offline the same rule); the last life gives the ordinary
  blackout with its own text. No points are deducted.
- Others: the state's `cr` (the heading the body lies along) starts the same fall in their own time, and its end the way up. Old clients ignore it.
- Reduced motion: no slow motion and no camera sweep.
- Check: `node --test src/ridecrash.test.mjs`, `node tools/ridecrash3474browser.cjs http://localhost:8137 OUT`.

### Colliding with another player (#3594)

A grounded player outdoors sends `rc: 1` on the normal state packet, or `rc: 2` when riding at
least `RIDE_CRASH.speed` (4 m/s). No flag means ineligible. A change to this flag counts even at
a fixed position. The room keeps eligibility on the socket and never forwards the flag.
An older client does not take part. No new client command can name a victim.

`cloudflare/rideimpact.js` sweeps the front of a bicycle or scooter over the last accepted
movement segment. It checks timing, direction, height and travel against the configured
limits and picks the nearest player in the path. This is a geometric test on the reported
positions. The room has no map geometry. Both sockets get a guard during the fall and
recovery. The room charges a life each, updates observers and sends each participant
`life` then `{t:"impact",driver,yaw,dead}` with the direction of travel in riding radians.
Use the regular landing, fall, standing and last-life sequences. Do not send a second
fall charge for this event. Both players share their lying directions through `cr`.
See [tests and views](../verification/3594/README.md) and [Windows #3596](https://github.com/solwation/lunden-3d-apartment/issues/3596).
