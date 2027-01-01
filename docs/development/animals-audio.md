# Animals, audio and smart devices

The clubhouse cinema search endpoint and first browser selection slice are
documented in [interactions](interactions.md).
It uses the private Worker secret `YOUTUBE_API_KEY`; never put its value in
source, test fixtures, logs, or issue comments. Shared playback ownership,
late-arrival position and reconnect handling are implemented on the physical
duk (#1476/#1477), and the same shared controls support all three home TVs (#1483).

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans and module maps are relative to the repository root.

Related: [interactions](interactions.md), [graphics](graphics.md).

Clubhouse media uses the shared screen apps (see [interactions](interactions.md#shared-computers-1488)).
The disco lamp makes no sound of its own: the #1330 synth drum loop ticked whenever
no music played and was removed (2026-10-29). The DJ/speaker music (`PlayroomMusic`)
belongs to BILJARD: its mix passes a room gain set each frame from the listener's
room (`PLAYROOM.speakers.rooms`: full in BILJARD, `hall` in the hall, `other` = 0 in
BIO and SPEL, eased over `fade` s), since the open passages are no sound barrier.
Master mute applies to all effects.

`BilliardPhysics.onSound` reports cue, approaching ball, cushion and pocket contacts
without changing simulation values. `Billiards` transforms their positions through
the real table matrix and forwards only while active. `PlayroomSound.hit` filters
quiet/repeated contacts and `sfx.billiard` uses the shared voice cap/master with
short, distinct synth envelopes. No new media downloads or network messages.
Tuning lives in `PLAYROOM.sound`; gameplay is excluded from the public downstream.
Tests: `tools/playroomsoundtest.mjs`, actual Web Audio/World
`tools/playroomsoundtest.cjs`, existing billiard and speaker transport regressions.

## Softer surface footsteps (#1519)

`footsteps.js` synthesizes a sine body and low-pass sole scuff through independent
zero-start18ms envelopes, a smooth release to zero and bounded variation. It
replaces the abrupt old tone and bright2200Hz outside band. `FOOTSTEPS` contains
artistic wood/hard/grass/gravel profiles; they are not measured material acoustics.
Both `sfx.step(surface)` and `sfx.playAt(pos,'step',gain,surface)` use the same
synth. Positional fade, master mute and eight-voice cap remain; each peer contact
reserves the full new envelope lifetime. No new sound files are loaded by the game.

`stepsurface.js` runs only when a stride emits: existing apartment/tiled-room,
core/garage, elevated roof/deck, actual horizontal patio, paving, courtyard and
path metadata pick the profile. Path bounds are precomputed and reject distant
segments. Timber bridge wood is height-gated so its underpass does not inherit
wood. Unclassified exterior ground falls back to grass; this is an acoustic
approximation, not a new collision/material map. Self and peer callbacks share
the classifier; movement, stride cadence and network packets do not change.

`tools/footstepstest.cjs BASE OUT` renders deterministic before/after PCM using
real OfflineAudioContext, compares high-frequency energy and sample jumps,
then drives the real World controller over representative surfaces and checks
the production nearby-player callback, mute, range and voice cap. L1007 room/
patio, courtyard paving/grass/gravel and the timber bridge are representative;
this is not an exhaustive survey of every remote footpath or furnishing.
### Weather and place variants (#2193)

`stepsurface.js` `stepInfo` returns `{ surface, where, road, stairs }` (`stepSurface` is its `.surface`); `footsteps.js` `pickStep(info, env)`
(pure) turns that and `{ snow, wet, temp, month }` into a `FOOTSTEPS.profiles` key, once per audible step (`main.js` `stepProfile`, used by the
own steps and `ghosts.onStep`): `stair` (stairwell tread, not a landing within `floorTol`), `snow` / `snowCold` (snow cover >= `snowMin`,
squeak at <= `squeakTemp`; not on ploughed roads), `wet` (hard ground with `groundWet.wet` >= `wetMin`), `leaves` (grass/gravel in
`leafMonths`), else the #1519 profile; snow outranks leaves. The synth stays one noise source: `grain` adds a flickering value-curve gain
(crackle), `partial` one extra short sine (squeak, stair ring). All numbers are artistic *guess*es in `FOOTSTEPS`. Occlusion (#2181) and the
voice cap are unchanged: the variant only changes the synth, the position/occlusion path is the same single source. Tests:
`tools/stepvarianttest.mjs` (pick), `tools/stepvariantbrowser.cjs` (real audio graph per variant + real controller; evidence in
`docs/verification/2193/`); `footstepstest.cjs` pins the page to July so the autumn variant does not replace grass/gravel.

The public walkthrough has no audio engine or footsteps; this audio-only game
change introduces no applicable geometry/navigation port or new public subsystem.

#1830: Kattmatare uses the existing `catFishFeeds` counter (first level 25, gameplay guess), including roaming cats and the promoted `CatSpawner`. Promotion sets `on:null` for the ground cat so raw-fish feeding stays enabled; `leave()` retains its fade in place via the `outdoorCat` marker. Furniture feeding remains gated. Outdoor petting preserves the ordinary `cat.onPet` callback and `petted` counter. No additional raw-fish score is awarded.

## Bird song and gull calls (#2178)

`src/birdsong.js` (pure, config-only; `BIRD_SONG` in config.js, all *guesses* by ear and by the Swedish song calendar) holds the schedule and the
phrases. `songPlan({ month, hour, rise, set, rain })` gives a phrase rate (per minute, peak 14) and a species mix: a dawn chorus Mar-Jul around
sunrise (`timeFactor`), a smaller evening session before sunset, a flat day base, silence at night, thin late summer and winter where only
robin and great tit sing (blackbird / chaffinch weights 0 Aug-Feb), and nearly silent rain (`rainFactor`, 4 % left in a downpour).
`songPhrase(species)` builds blackbird flute notes (+ a twitter), great tit "ti-tu", a falling chaffinch trill with a flourish and a robin's thin
warble; `gullCall('call' | 'laugh' | 'alarm')` the gull cries. `pickPerch` chooses a random treetop (`aoTrees` crown top) within 40 m (3D);
`BirdSong` (main.js, every `BIRD_SONG.every` s, only with audio started and not underground) draws Poisson events: songs from treetops,
gull calls/laughs from the circling flock (`Birds.gullPoint`, within 60 m, only while the gulls are shown), and an alarm cry at a flushed
gull (`GullRoost.flushed` / `lastFlush`, counted in `flush`). Indoors the level is x0.2. `sfx.birdCall(call, pos, level)` (audio.js) plays
one call as ONE oscillator through ONE band-pass with per-note pitch and gain automation; a `VoiceCap(2)` (songbirds and gulls together)
refuses a third voice. The master's under-water muffle (#1949) and mute still apply. #2129 motion, #1924 gull art/LOD and #1699 are untouched.
Tests: `tools/birdsongtest.mjs` (pure, node), `tools/birdsongbrowser.cjs` (real graph in an OfflineAudioContext). Table and levels:
docs/verification/2178/README.md.

## Module and test map

```text
docs/development/rigged-cat-evaluation.md #1892 architecture & mobile performance evaluation for rigged GLB cats
tools/riggedcattest.html  #1892 interactive & headless prototype for rigged vs procedural cat evaluation
tools/riggedcattest.mjs   #1892 automated model validation for rigged GLB cat evaluation
src/corvids.js         #2196 corvid counts by species/season, CorvidFlock (walk/hop gaits) (node test tools/corvidtest.mjs, browser tools/corvids2196browser.cjs)
src/birdsong.js        #2178 bird song / gull call schedule, phrases, perch pick, scheduler (node test tools/birdsongtest.mjs, browser tools/birdsongbrowser.cjs)
src/cat.js             the cat: random coat, washing animation, appears/moves/vanishes behind doors
src/catlife.js         #2125 pure helpers: sitting habits, grooming kind, tail spring + mood flicks, ear aim/twitch, stretch (node test tools/catlifetest.mjs)
src/catrest.js        #2192 pure helpers: where a cat that turns up behind a door sleeps: `sunOnFloor` (the window's sun patch on the floor from `day.sunDir`), `inWarmZone` (floor in front of a window = radiator), `restPlan` (sun / evening bed / radiator), CAT_REST in config.js (node test tools/catresttest.mjs; browser tools/catrest2192browser.cjs)
src/catfur.js          #2125 coat shader on the cats' own materials: strand clumps, strand sheen, tail bend (browser tools/catlife2125browser.cjs)
src/outdoorcatroute.js the outdoor cats' loops as a pure function of the clock (#1767; node test src/outdoorcatroute.test.mjs, #1882 coverage/site checks)
tools/catrange1882browser.cjs  development planner/site capture for the #1882 loops (docs/verification/1882/site.json, proposed.json)
tools/outdoorcats1882browser.cjs  #1882 real scene: added routes walkable, pictures of new cats, binder pages, meet/pet, draw-call delta
src/outdoorcats.js     the outdoor cats (#1767): puppets / merged far meshes, notice, become the ordinary cat, walk home; isOut (#1772); eating a raw fish (#1782)
src/outdoorcathunt.js  "Hitta alla utekatter" (#1885): rounds of found cats, the N av X text (node test src/outdoorcathunt.test.mjs; browser tools/outdoorcathuntbrowser.cjs)
src/outdoorcatbrain.js the outdoor cats' brains (#1772): personality, utility AI per rest stop, outings, meeting the visitor (node test tools/outdoorcatbraintest.mjs)
tools/catmedaltest.cjs  #1830 real indoor / promoted / roaming raw-fish callbacks, held feeding, outdoor pet counter and medal progress
tools/catmedaltest.mjs  #1830 shared client/Worker Kattmatare boundary, history and counter limits
tools/outdoorcatfishtest.cjs  outdoor cats eat a raw caught fish on the lawn or held out; cooked fish ignored; points once (#1782)
tools/outdoorcatstest.cjs  outdoor cats in the real scene: routes, movement, pet/carry, walking home, rain/snow, draw calls; climb, butterfly, social approach (#1772)
src/miele.js           Miele (#328): `HeartFireworks` (heart shells that pop into small hearts) and `MieleHeld` (a Holdable with no
                       home: the cat object rides in it, hand.js 'hug'; click / "Krama" hugs; put down she walks off)
src/fireworks.js       midnight fireworks over the block (#1200, FIREWORKS in config): `init`/`start()`/`update(dt)`; a pool of rockets that burst
                       into sparks (two additive Points = 2 draw calls; phone `?lowmem` uses fewer), each burst lifts the existing hemi/ambient
                       light for a moment (no new or shadow light; called after `day.update`), `sfx.firework` (launch / bang / crackle) plays at
                       a stand-in position ≤ `soundDistance` m away, delayed by distance/340. `?fireworks` starts it 4 s after load (add `&time=0`
                       for night); #1199's midnight trigger calls `showFireworks.start()`. Game feature: not carried to the public downstream.
src/olof.js            OlofDriver only (#900): existing car driver/greeting; the skeleton and pose/IK exports also serve Avatar.
                       #2146 Olof lives at the wheel: `OlofDriver.update(dt, visitorHead)` uses the avatars' own `updateEyes` (blinks, saccades, gaze; avatargaze.js) and
                       chest breathing (avatarbreath/avatarchest, times OLOF_DRIVE.breathGain), looks at the visitor's head when greeted or while the car is parked within
                       OLOF_DRIVE.range (head turns, eyes take the rest; no more fixed angles), turns the wheel and his hands with the path's curvature (`Car.drive`:
                       steer / accel / lat / reversing, car.js `driveFeel`; the wheel is its own node `Steering_Wheel_plastic` in models/car-megane.glb (tools/buildcarglb.mjs) and a small mesh in the procedural fallback: one extra draw, the car only),
                       looks over his shoulder while backing out of the garage (glancing back to the road every few seconds) and leans / sways on braking, starting and bends.
src/olofdrive.js       #2146 pure helpers (curvature, wheelAngle, curveWindow, wheelHands, shoulderWeight, driverFocus, headToward, bodyMotion); numbers OLOF_DRIVE in config.js.
tools/olofdrivetest.mjs  node --test: the helpers above (wheel sign / reverse flip / cap, gaze target choice, reverse look rhythm, hands on the rim, body motion).
tools/olofdrive2146browser.cjs  tools/browsertest.sh: before/after through the cabin (bend, reversing, greeted, blink) into docs/verification/2146.
                       #1156: `buildOlof` draws him with the players' Avatar in a fixed look (`olofLook`: OLOF.look + OLOF.colors;
                       top = TOPS[10], a grey beard via the look's `beard`), one SkinnedMesh/draw call like one player, no shadow;
                       his mouth follows the joke (main.js passes `olofDriver.avatar` to greet.say, `Avatar.updateMouth`).
                       No indoor Olof constructor or seat reservations.
tools/oloftest.html    car-only regression (#900): legacy ?olof=0 cannot spawn/reserve indoor seats; normal updates, driver geometry,
                       arrival, greeting/score and saved parked-car restoration; #1156 his Avatar look and the talking mouth.
                       Original car sequence stays in olofcartest.
tools/olofcartest.html headless test (#599): the key brings the car with Olof at the wheel (seat, hands on the wheel), "Hälsa på
                       Olof" → a dad joke, he sits on (again: new joke, no points); the car drives off with him; the driver's door and seat work after; back with the next call; he stays when a door opens and when you sit beside him (#663), a restored parked car has him, the driving seat is free only in the garage
tools/carsoundtest.html headless test (#664): rain level (AnalyserNode RMS) outdoors / in the car with a door open / all doors shut, gradual change, mute, no streaks in the cabin (needs `--autoplay-policy=no-user-gesture-required`)
src/audio.js           synthesised positional sound effects (Web Audio): doors, slides, meow, steps; #604: `mainsBuzz` (100 Hz buzz +
                       thickening crackles), `fuseBang`, `breakerOn`
src/pingping.js        Pingping (#269, PINGPING): the penguin cushion between the pillows in the Sovrum 1 bed, a Thing (kind 'pingping'):
                       held in both arms (hand.js `handPose: 'hug'`, `hugGrips`; the left arm = the right one mirrored); click /
                       "Krama" hugs (pulled in + squashed, sfx.squeak, rising hearts, stats pingpingHugs); `soft` = may go down on
                       the bed's / sofa's `soft` surfaces too (furniture surfaces with `soft: true`: not for cups, not cat tables)
src/catphoto.js        `snapshot` (the 4:3 offscreen render of a cat's head, a JPEG data URL) that main.js `cat.onPhoto` take for a card.
                       The kitchen cork board (src/catboard.js, CAT_BOARD, BoardPanel #170) was REMOVED in #1255 once the binder showed the migrated photos;
                       its IndexedDB 'catPhotos' is left untouched (read once by catcards.js `migrate`, never written any more).
src/catbinderprop.js   the binder as an object (#1255, `CAT_BINDER`): a small ring binder (cover, spine, sheets, a gold paw; three flat-colour
                       materials merged into three meshes, no texture, no light, no shadow caster) lying on the coffee table's slat shelf; built by
                       furniture.js `coffeetable`, so it is the table piece's child and moves with it (F rearranging, saved layouts). Target kind
                       'binder' (E / the action button); `occluded()` refuses a pick through the table top from above (the pick ray has no table in it).
src/bestiaryimages.js  portrait renderer for the animal binder index (#1848): renders into its own WebGLRenderTarget and must NOT call renderer.setViewport (it is multiplied by the world pixel ratio and shrank/cropped
                       every portrait, cats looked empty, #1984). Cache key ends in PORTRAIT_REV; bump it when portrait rendering changes. Test: tools/bestiaryportrait1984test.cjs.
                       #2008 validates disk PNG dimensions/alpha before accepting a cache hit, replaces only invalid entries at the same key, and rejects empty new GPU readbacks before caching.
                       Valid disk entries are decoded once per memory miss and reused without a new model render. No discovery/photo store is reset. See docs/verification/2008/README.md.
src/catbinder.js       `BinderPanel` (#1848, main.js `showBinder`): responsive numbered animal grid grouped by family, with generated 96px model portraits for known entries and silhouettes for unknown ones.
                       Visible images are scheduled through IntersectionObserver/requestIdleCallback and BestiaryImages; this index does not depend on an encounter photo.
                       Click/touch opens 320px detail portraits, discovery/action statistics, facts, forms and a separate strip of saved encounter photos. Arrow/Home/End keys move through the grid;
                       previous/next browse detail entries; E/Esc returns through the photo/detail/panel layers. Rarity decorations use CAT_CARD.fx and index.html CSS.
                       Tests: tools/bestiaryuitest.cjs (component UI); tools/binder2008browser.cjs plus tools/bestiarycache2008check.js (actual normal-start grid/cache regression).
src/catcards.js        legacy cat-photo data model (#1249, #1254–#1257); its former four-pocket photo UI was replaced by the #1848 model-driven animal index. Legacy data is retained. No DOM: one slot per BREED (`CAT_CARD.breeds`, Miele last;
                       a game cat is random — breed + coat + random name — so there are no fixed individuals), points from SCORE (breeds;
                       Miele `first.miele` 1000), rarity tier = highest `CAT_CARD.tiers` entry reached (common <30, ovanlig 30–99, sällsynt
                       100, episk 250, legendarisk = Miele). A card = a photo of a find; normal max `CAT_CARD.max` 8 per breed, a new one rotates
                       out the oldest unsaved, all saved → not added (`add` returns null). Counters: finds = `stats.byBreed` / `stats.miele`,
                       pats / hugs = new `stats.petsByBreed` / `stats.hugsByBreed` (main.js `cat.onPet`, `miele.onHug`). Cards in IndexedDB
                       'catCards' (idb.js version 3), written by main.js `cat.onPhoto`. The old
                       'catPhotos' are COPIED in once (`migrate`, flag `lunden.catCards.migrated` in RESET_KEEP, ids `legacy-<id>` so no
                       duplicates): kept → saved, 'Miele' → her slot, the rest (no breed was stored) → the legacy page (`CAT_CARD.legacy`),
                       none deleted. Weights / facts in CAT_CARD are typical breed figures, all *guess*. Test: `node --test tools/catcardstest.mjs`.
src/laptop.js          Sovrum 4's laptop on the vanity (#283, LAPTOP): an unbranded rose-gold laptop with stickers; `Feed` draws "Klipp",
                       an invented short-video app (no real brand / people) on a canvas — eight canvas clips (`CLIPS`) in a phone
                       column, user, caption, likes, progress bar — swiping up every `swipe` s; two E targets (kind 'laptop'): the
                       screen (on, then the next clip) and the keyboard (on / off); a quiet beat per clip (sfx.beat), the Sonos
                       ducked within `near` m; each clip kind counts once (stats `clips`); F / toggleFurniture switches it off
src/nest.js            smart speakers (#325, NEST): a smart display (screen + fabric base) on the kitchen window board and two round
                       ones in wall mounts (the living room's west wall by the patio door corner, #689; the upstairs hall), our own plain look (no logo); builders
                       `nesthub` / `nestmini`, E target kind 'nest'. `Nests` (main.js): E wakes one (four white dots / the screen),
                       sfx.nest chime, then a random answer never the same twice in a row (`choose`): the game's time (`timePhrase`),
                       date, weather, the coffee, jokes, Lund / Höje å / cat facts, pep, silliness, or a sound (fanfare, drum roll,
                       boop); speech = Web Speech sv-SE (silent when muted), a bubble over a round one, a caption card on the display;
                       the display idles with a clock + weather icon, Miele's photo now and then, dimmed by night (canvas redrawn on
                       change); the Sonos ducked while one talks near; stats `nest` (first per speaker); F hushes / hides them
src/lightmodes.js      light modes from the speakers (#1176, LIGHT_MODES): E opens a menu (≤ 4 rows a page) — Prata (the random
                       answer), Ljuslägen … (allt på, extrabelysning, fönsterlampor), Myslägen … (mys, kvällsmys), Avsluta
                       ljusläget; Lights.preset switches the existing lamps (no new light) and holds the dusk; end = Lights.restore
                       (what the visitor switched meanwhile stays; dusk lamps catch up); power cut / F / reset release the mode.
                       Disco (#1177, Myslägen …, LIGHT_MODES.disco): extrabelysning + every small lamp a new colour each beat
                       (FloorLamp.tint: glow, pool light, wash; never `color`, so keep.js saves none; colorSnapshot/restoreColors
                       put them back except a lamp recoloured meanwhile, colorRev); quiet speakers play the `synth` channel and
                       Avsluta / another mode pause them and put the channel back only while Sonos.rev is still the disco's
src/sonos.js           music in the SYMFONISK speakers (#187, SONOS): six CC BY 4.0 channels, two recordings each, one mix
                       → a panner per speaker (walls / the other floor muffle), #sonos-panel (⏮ ⏭ ⏯ volume, reading mode);
                       `Composer` (channel sub-mix + scheduling) is shared with the car's `CarRadio` (#268).
                       Real music (#416): a channel's `tracks` (files in music/, licences in music/CREDITS.md) stream through
                       an <audio> + MediaElementAudioSourceNode into its sub-mix, fetched only when it plays (`trackSrc`
                       picks .ogg / .mp3 by canPlayType); failed formats try the alternative and then the other channel track; all failed = silent status; the
                       panel / car screen show "title – artist". Twelve studio recordings (84.62 MB combined alternatives, 96 kbps Opus / 128 kbps MP3 stereo, all full length),
                       checked/downloaded 2026-10-08. Titles/artists/source links/licences/edits in music/CREDITS.md and
                       music/index.html ("Om musiken" in the start/pause menu); original hashes in music/sources.json.
src/music.js           shared lazy MusicFile transport: format fallback, 8 s stall timeout, release media on stop;
                       MusicLoop for the positional PC/laptop and non-positional Kaffeturbo (faster near the end).
                       MUSIC in config selects tracks; the original sound effects stay synthesised. PC game/film gets
                       game/ambient music; TVs have no programme audio and remain silent. tools/musictest.html checks
                       every real Opus/MP3, audible samples, lazy loading, failed formats, mute and loop cleanup;
                       tools/musicintegrationtest.html covers appliance playback, radio rotation, shutdown and fallback
                       (click its Starta musiktest button with a real browser/Playwright click to activate iframe media); musicreloadtest checks actual saved-channel/volume reload
tools/cattest.html     headless test of cat placement behind every door/wardrobe; up on seats, beds and tables (#200)
tools/catignoretest.cjs headless test (#1154): ignored cat walks off at CAT_IGNORED.after, engagement resets, reload record
tools/pettest.html     headless test of petting the cat (eyes, hand, stats counter, the photo; then it walks off and is gone)
tools/mieletest.html   headless test of Miele (#328, &miele): her coat, first sight (fireworks, +1000, once), taken up (both hands, not
                       hit by a shot), the board photo "Miele", a hug, not on a table, down on the floor → walks off, found again
                       (+100), F while held, the rarity (seeded draws, ~1 in 68), the daily guarantee (#1134) and the lock
tools/sonostest.html   headless test: music in all three speakers, songs, volume, panel, pause, upstairs, F; each channel
                       rendered offline (only outside --virtual-time-budget; there it says SKIP)
tools/laptoptest.html  headless test: Sovrum 4's laptop (#283) on with E on the screen, swipes by itself and with E, every clip kind
                       counted once, off with the keyboard, not through the wall from Sovrum 2, F
tools/nesttest.html    headless test (#325): aim at the display and both round speakers, press: an answer, the wake light, the
                       caption / bubble, the (mocked) speech call, counted, the Sonos ducked, quiet after; 300 presses never repeat;
                       the time answer follows the game clock; the weather; muted = no speech; not through a wall; F hides them
tools/lightmodestest.cjs headless (#1176): `PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/lightmodestest.cjs BASE OUT` — the
                       menu by native E / number keys, every mode's lamps + a picture, manual change kept, dusk, power cut, F, phone;
                       the disco (#1177): colours per beat + wash, nothing saved, Hue Go choice kept, music start / restore /
                       the visitor's channel kept, another mode, power cut, F, two disco pictures (media/AudioContext state only)
tools/kittentest.html  headless test of kittens (#363): the seeded draw (~KITTEN.chance, never Miele), found (stats, points, badge), smaller
                       with paws on the floor, plays on the spot, a pat (kittenPets, more points, the photo marked), a pounce then a
                       fast scamper, a cup on the floor batted over (no deduction), hurt: faster and a bigger deduction
```

## Olof, car-only (#900)

- The indoor random actor, sofa/armchair reservation and forced `?olof[=i]` spawn are removed. Apartment seats are never
  occupied by Olof. The old constructor/appear/wave API is absent, including from the app diagnostic export.
- Shared `buildOlof`, skeleton, proportions, `poseOlof`, IK and pose helpers remain unchanged for OlofDriver and Avatar.
- At the wheel (#599, `OlofDriver`): the shared figure, a child of the car's group, shown when the key
  calls the car (car.js `call` → 'arriving'); `drivingPose` puts his hips on the driving seat's cushion, the feet at the
  pedals and both hands on the wheel (`OLOF.car`, placed by eye; the can's vertices collapsed into the fist). Parked,
  "Hälsa på Olof" (kind `olofcar`, a pick box out through the driver's window above the door handle so the door still
  opens): your hello, a dad joke from `OLOF.car.jokes` in a wrapping bubble (`.say.long`) and a wave, then he sits on at the
  wheel (#658; state back to `drive`, the hand comes down). Greeting again gives a new joke, but `claimScore()` lets only the
  first greeting per arrival count (stats `olof`, id `car`; *guess*, so it cannot be farmed). The key then sends the car off
  with him in it; `update` hides him when the car is in the garage or gone, so the next call (`show()`) brings him back with
  a fresh score. He is always in the car while it is out (#663): opening doors changes nothing, the visitor sitting down
  does not remove him (the driving seat is his: `car.driverTaken` keeps it out of `car.targets`, you sit beside him in the
  passenger seat; in the garage, where nobody is in the car, the driving seat is free), and a car restored arriving / parked /
  leaving gets him back (`update`: state `away` + `carOut` → `show()`). Only in its stall / gone is he away. Power cuts, night and light do not touch
  him. `&car&olofcar` still selects the driver for screenshots; old `&olof` has no effect.

## Carried cats on other players (#1147)

`src/ghostcat.js` reads the actual MieleHeld/cat state for the main Ghosts factory.
The optional `cat: [breedIndex, coatIndex, kittenBoolean]` state uses the existing
5 Hz movement channel, including changes while standing still. PlayerRoom bounds
both indices against the current eight-breed catalogue and forbids kitten Miele;
missing/invalid data clears the visual. Welcome snapshots include it. Older clients
ignore the field and old senders retain empty hands. No cat names, gameplay, saves
or ownership transfer are sent.

`createHeldCatVisual` in cat.js reuses the existing geometry, breed/coat and held
pose without spawning, audio or simulation. Its materials are cloned before the
shared local-cat materials are restored in `finally`. GhostCat batches visible
parts per material, shares snapshots with reference counts and releases geometry
and cloned materials on the last user's release/disconnect; shared tabby textures
remain owned by cat.js. Both arms cradle the natural-size cat. The visual follows
the final skinned hand midpoint and body heading, including crouching and the local
mirror pass. Bicycle stow removes it until the same holder is restored. It has no
interaction or combat raycasts.

Run `PLAYWRIGHT_MODULE=… CHROME_PATH=… node tools/ghostcattest.cjs GAME WORKER OUT`
with `node cloudflare/dev.mjs PORT`, plus `node --test cloudflare/players.test.mjs`.
The bounded browser fixture uses actual CatSpawner/MieleHeld, the exact main state
factory, two Ghosts clients and local PlayerRoom. It renders ordinary cat, kitten
and Miele front/side, checks coat isolation, late welcome, real bicycle stow/restore,
mirror, crouched hand attachment and release/disconnect. It suppresses apartment
bootstrap; this is no full World, physical-phone or performance acceptance.
The existing catcarrytest covers the real main pickup options and local carry flow.
This personal-cat/gameplay feature does not apply to the public downstream.

## Cat put down outdoors (#1287)

A held cat goes down wherever the visitor stands outside the flat (ground, roofs, terraces, bridges: `outdoorSpot` in main.js, the
spot is level with the feet, no wall between, within reach; `cat.outdoorAt`). `cat.outdoor`: the cat sits there (`on = 'sit'`, no walk-off,
no height change), until picked up or, left alone `CAT_OUTDOOR.stay` s (600, *guess*), it fades where it sits. F in the air puts it on
the surface below (`miele.dropSpot`). Kept across a reload (keep.js `out: 1`, same spot, the count goes on). Test: `tools/catputdowntest.cjs`.

## Outdoor cats (#1767)

Four cats of their own (`OUTDOOR_CATS.cats` in config.js: names, breeds, coats, loops and rests all *guess*) roam two zones: Sotis and Kanel
the courtyard lawns, Findus and Smulan the river park's central lawn; #1882 added eight more in further areas ([More outdoor cats (#1882)](#more-outdoor-cats-1882)). `src/outdoorcatroute.js` (no three.js) makes each a **pure function of
the wall clock**: a closed loop of route points walked at `speed`, a rest at each point, the rest's activity (wash / look / sleep) hashed per
lap, so every client sees roughly the same cat in the same place without any sync. `src/outdoorcats.js` draws them: within `near` m (3D
distance from the eye) the real animated cat (`cat.js createCatPuppet`, its own cloned transparent materials, ~22 draw calls), out to
`drawDist` (`drawDistPhone` on `lowMemory`) one merged vertex-coloured mesh in the sitting or standing pose (1 call), beyond that nothing.
Their meshes carry `userData.noDetail`: the small-detail culler would otherwise judge them by their start-up spot and hide them.
A visitor within `notice` m makes it stop, sit and look; within `take` m, while the ordinary cat is free, it **becomes** the ordinary cat
(`CatSpawner`, sitting outdoors as in #1287, `outdoorCat` = its name), so petting, carrying and putting down are the cat's own. Left alone
`release` m away on the ground it turns back into the roaming cat and walks home to its loop (`returnSpeed`); a road, water, a drop
(`clearWay`, `maxStep`) or more than `maxReturn` m in the way and it fades and is back on its loop after `away` s; put down indoors it stays
the ordinary cat until that cat leaves, then the same.
Hidden (faded) underground, in the snow months and in rain over `rain`. On snow days (#1773) a cat still goes out for short outings
(`FOOTPRINTS.catOuting`: the first `out` s of some `slot`-s windows, hashed per cat and window, more often for playful/curious and less
for lazy personalities when it has `traits`; `footprinttrail.js catOut`, a pure function of the clock) and leaves paw prints
([graphics.md](graphics.md#footprints-in-the-snow-1773)). `&nooutdoorcats` disables the module. Feeding a roaming cat: see
[Feeding the outdoor cats raw fish (#1782)](#feeding-the-outdoor-cats-raw-fish-1782). Tests: `node --test src/outdoorcatroute.test.mjs`; browser `tools/outdoorcatstest.cjs` (routes on
dry walkable ground off the roads, movement, pet/carry, walking home, rain/snow, draw calls). Images: [docs/verification/1767](https://github.com/solwation/lunden-3d-apartment/issues/1767).

### Personalities and brains (#1772)

Each cat has `traits` (social, play, lazy, shy, curious, 0 … 1) and a `kind` in `OUTDOOR_CATS.cats`: Sotis social, Kanel lazy, Findus
playful, Smulan shy and curious (*guess*). `src/outdoorcatbrain.js` (no three.js; modelled on `SquirrelBrain`) is the cat's brain, and
the cat record in `outdoorcats.js` *is* an `OutdoorCatBrain` with the meshes added. It has two layers:

- **Schedule (shared, deterministic).** At every rest stop of its loop a utility AI weighs the needs energy, play, social and hunger by the
  traits (`utilities`, plus hashed noise `brain.noise`) and picks rest, sleep, seek (wait for company), explore (sniff about), stalk
  (creep and pounce), butterfly (chase one) or climb (a tree). The needs drift per stop at trait-dependent rates and each behaviour spends
  its own (`brain.needs`). They are re-run from a hashed start at each block of `brain.block` stops, so the choice is a pure function of
  the stop number. The outing itself is a list of timed segments (`outingAt`) that goes out and back the same way and ends at the stop's
  point when the rest ends. Positions, the tree and the butterfly's flight are pure functions of the time into the stop, so every client
  sees the same cat doing the same thing without sync. The squirrels' leader model (#1686) was not used: there are no shared objects to
  hand over, and a leader would add traffic for animals that are only seen from a few metres.
- **Visitor (local, as #1767's notice).** A social cat walks up from `seekRange` × social m (×0.55 unless it is waiting for company),
  stops `seekStop` m away and sits; it then becomes the ordinary cat as before. Demoted, a social cat (≥ 0.6) follows for `followTime`
  s. A shy cat (> 0.5) moves off within `shyRange` m until the visitor has stood still `shyCalm` s. During a stalk it may creep after a
  squirrel on the ground (`prey()`). A chasing cat ignores the visitor, and so does a climbing one. Afterwards it walks home to its
  schedule; if it is up a tree, it waits at the trunk.

Outings only use stops whose rest is long enough (`minRest`). Each way is checked with `clearWay` (walkable: no road, no water, no
drop) and main.js `free` (player `isFree` with a cat-sized radius, so no wall or fence while the visitor is at street level). A
butterfly's whole flight disc is checked too. Trees come from `treeFeet`/`aoTrees` within `climbReach` (big, ordinary and birch trunks;
trunk radius and height are derived from the crown). The cat climbs nose-up against the bark to `branchHeight` (just under the crown),
sits on a limb, then climbs down head-first. Butterflies (1 draw call each, only within `near`) appear by day in `butterflyMonths`.
Far away (beyond `drawDist` + `brain.margin`) the brain does not plan and the cat stays on its loop. The snow/rain rule is the single
`OutdoorCats.isOut()`. Tests: `node --test tools/outdoorcatbraintest.mjs` (fixed seed: personality mixes, the social cat by the visitor,
climbing and chasing, never in water or on a road, the shy one); browser `tools/outdoorcatstest.cjs` (7)–(9). Images:
[docs/verification/1772](https://github.com/solwation/lunden-3d-apartment/issues/1772).

### Butterfly surfaces (#1925)

The existing yellow/orange chase companions use `src/butterflymodel.js` and the
visual guesses in `BUTTERFLY_SURFACE`: one shared 82-triangle surface with a small
body/antennae, wing contours and restrained vertex markings. `OutdoorCats.step`
updates a single fold uniform while each wing pair turns around the body; the
whole insect no longer narrows along X. Near/season/time/chase/visibility rules
remain in the existing cat controller and brain. The collection uses the same
surface/material recipe. Original-only ambient chase/gameplay: no public port.
[Matched views, consumer checks, geometry/texture costs and limits](../verification/1925/README.md).

### Feeding the outdoor cats raw fish (#1782)

A roaming cat eats a raw caught fish on its own, without becoming the ordinary cat, so it works while that cat is busy. main.js passes
`food: () => fishing.feedable` (raw, off the heat, lying loose or held out, as #1766) and `onFed: fishing.eatenByCat`. `OutdoorCats.feed`
scans every `OUTDOOR_CATS.food.scan` s for a cat on the ground in `route`/`home`/`notice`/`seek`/`follow`/`flee`: a fish within `food.reach`
× (0.8 … 1.2 by curiosity) on the ground (±0.15 m) or held out up to `food.held` m above it, within `maxReturn` − 5 m of its loop, on a
`clearOut` way (no road, water, drop or wall), not already claimed. The fish gets `outdoorCat` = the cat's name (no other cat takes it;
main.js leaves it out of the ordinary cat's `fishSource`, and a fish the ordinary cat is already after is skipped). The brain's `goFor`
starts state `food`: it hesitates `foodWait()` (`food.wait` × personality: social/curious at once, lazy slower, shy slowest; a shy cat's wait
only runs while the visitor near it stands still, up to `food.maxWait`), then walks at `food.speed` (the way checked every 0.5 s as other
moves) to `CAT_FISH.stop` × its size short, following a fish held out. State `eat`: head down, the fish shrinks over `CAT_FISH.eat` s with
`sfx.chew`, then `onFed` (gone, `catFishFeeds` once, never `fishEaten` or the hidden quest), a purr, and home to its loop. Taken off, cooked,
blocked, faded or out of drawing range: it lets go (the fish whole again) and walks home. All numbers *guess*. Tests:
`node --test tools/outdoorcatbraintest.mjs` (the food test); browser `tools/outdoorcatfishtest.cjs` (raw fish eaten with the ordinary cat
busy, points once, cooked/burnt ignored, shy Smulan and a fish held out). Images: [docs/verification/1782](../verification/1782/).

### Living cats (#2125)

The fur materials of every cat (the ordinary cat, each puppet's clones, the outdoor cats' far LOD) carry one shared coat shader
(`src/catfur.js`, cache key `|catfur1`; the nose, eyes and pupils get the same program with the effect off, so no program is added):
strand clumps stretched along the lie of the coat (back and down per part, along the tube on the tail) fade out by screen size, and a
Kajiya-Kay strand sheen follows the light the surface already gets. A sphynx gets `CAT_LIFE.fur.naked` of both. The tail bends in the
vertex shader (`uCatTail`, uv.x along the tube; registered as a bounded vertex edit of `TAIL_SLACK` m); the tip blob uses the CPU twin
`bendPoint`. `src/catlife.js` (no three.js) holds the behaviour: `TailMotion` (a spring trailing the body's turn rate plus mood flicks that
are a pure function of the clock, low-passed and clamped), `earYaw`/`earTwitch`, `sitChoice` (blocks of `sit.block` s, a multiple of the
6 s washing cycle: the first always grooming as before, then grooming, the tail round the paws or looking about), `groomKind` (some
washing cycles lick the flank) and `stretchPose`. `CatSpawner.live` (run by `pose`) applies ears and tail for every cat; `senses` sets the
ordinary cat's mood and listens to the visitor moving near it, a fish finger, a kitten's toy and a door opening (`onOpen` → `hear`). Up
after `stretch.after` s of sitting (the tail-up idle) it stretches before it turns. Outdoors `OutdoorCats.animate` maps the brain's
activity to a mood, folds the legs for `creep`/`crouch` (`CAT_LIFE.crouch`, a low stalk towards squirrels), aims the ears at the prey,
the butterfly or a visitor walking near, picks sitting habits on the shared wall clock (`now − epoch`, so every client sees the same)
and stretches over the last `stretch.secs` of a scheduled rest (`OutdoorCatBrain.restTimes`, read only; choices and tests unchanged).
No new network field, draw call, texture or pass; ghost/held snapshots keep the unbent tail. Tunables: `CAT_LIFE` (all *guess*).
Tests: `node --test tools/catlifetest.mjs`; browser `tools/catlife2125browser.cjs` (before/after frame sequences).
[Verification](../verification/2125/README.md).

## Cat and sound

- Opening an interior door/wardrobe: 30 % chance a cat appears on the far side (random free
  floor spot visible from the doorway, or inside the wardrobe). Close + reopen that door:
  50 % it's gone, else it moved. A cat appearing from nowhere gets a new random coat.
- Breeds (`BREEDS` in cat.js) have a weight and a shape (size, fluff, ears, muzzle, tail); perser
  and sphynx are `rare` and count as "ovanliga katter". `&catb=i` picks a breed for screenshots.
  Rare breeds have a `voice` ('trill' perser, 'rasp' sphynx) passed to `sfx.meow`/`sfx.purr`, and
  stars (one additive `Points`, raycast disabled) rise around them while they are petted.
- With free hands, ordinary adult cats and kittens offer the existing action menu: Klappa first (E / click / 1), Ta upp second (2 / wheel then E / touch row), restoring direct petting (#1066). Miele keeps Ta upp first and Klappa second. Pickup uses the existing `MieleHeld` arms (#1061); occupied hands retain a single pet action. Click / Krama cuddles (ordinary `petted`/`kittenPets` plus one photo per appearance; Miele keeps her special counters). Its native cat scale and size-adjusted arm grips are preserved. Short cancellable, listener-relative purrs renew while held and stop on release, hide or bicycle stow; the same cat returns on dismount. E on the floor/bed/sofa puts it down, then it meows and walks off (on furniture it fades there). F also lets a carried cat finish leaving. Tables stay blocked. Ordinary cats remain transient, including reload during bicycle stow; the Miele-only bicycle save adds the optional local photo-attempt guard (#1400). `tools/catcarrytest.cjs GAME OUT` verifies the actual cat/holder/hands/audio and exact main cat options factory in a bounded rendered scene, without full World or physical-phone acceptance.
- E / Klappa pets it (also with occupied hands): purring (`sfx.purr`), eyes shut, head rubs the visitor's hand
  (`PET_TIME` in cat.js). Raycasts ignore visibility, so main.js only adds the cat as a target
  while it is visible. Tests must call `updateMatrixWorld` on objects they move (no render runs).
- Room detection: labels come from the PDF plus `EXTRA_ROOMS` (WC/dusch upstairs, the passage by
  the stair = Hall); `ROOM_DIVIDERS` split open-plan areas (hall | kitchen | passage | living room).
- Walking (#224, `CAT_WALK`, `pose` in cat.js): the cat blends between two poses (`POSE.sit` / `POSE.stand`, size-1 local
  metres; the legs are turned, tapering `limb`s, #241): it rises in `rise` s before it walks (fish fingers, leaving after a pat) and sits down again when it stops;
  standing, the hips (hind legs on hip pivots: haunch + a hock pivot with shin and paw) are at shoulder height, the back
  level, the tail up. Behaviours set `wantStand`, call `stride(m)` for the diagonal-pair gait and put head offsets in
  `headOff`; `pose` runs after them every frame (the tail tube is rebuilt only while the pose changes). `&catwalk` (with
  `&cat=`) = walking on the spot.
- Tail up (#262, `CAT_TAIL_UP`, `updateTail` / `tailIdle` in cat.js): now and then (sooner while it is on its feet, and
  `leave` of the times it walks off after a pat) the cat gets up, raises its tail straight up (`TAIL_UP`, blended over either
  pose; the tube is rebuilt while `tailU` changes), turns round on the spot and a small dark X (`parts.butt`) shows under the
  tail root; sitting it never does, a pat lowers it. Seen from behind (`buttFacing`: within `cone`° and `dist` m, main.js
  `checkCatButt`: on screen, not `behindWall`) it counts once per tail-up (`tailPeriod`): stats `catButts`, SCORE.first per cat.
- Miele (#328, `MIELE` in config, `MIELE_COAT` + the BREEDS entry 'Miele' with `superRare` in cat.js, src/miele.js): the family's
  own cat (the photo on the Sovrum 1 window board, #322), a brown mackerel tabby and white (docs/miele-foto-ram.jpg): the tabby
  is painted on canvases (`tabbyTextures`: the coat material's map — white below the middle, stripes, a white V up the face —
  and rings on the tail), the rest plain colours; amber eyes. Drawn by her BREEDS `weight` (~1 in 68 cats, plus the daily guarantee below), never through
  `&catb`; `mieleLock` keeps a second one out until she has walked off. Named "Miele" always. First seen (main.js
  `checkMiele`: within `see` m, on screen, not `behindWall`) once per time she turns up: heart fireworks, a trill + pling,
  stats `miele` (SCORE.first 1000, again 100), "💖 Du hittade Miele!"; not counted as a found cat / breed. E takes her up
  (`cat.pickUp` into `MieleHeld.model` in the camera; pet only with the hand busy): held she sits, paws forward, looking up,
  no fish fingers / leaving / tail-up, out of the E and weapon raycasts (`cat.held`); click / "Krama" hugs (stats
  `mieleHugs`); her album photo at the first pet or hug (pickup alone takes none). E on the floor / a bed / a sofa (`softOnly`: a table
  says "Miele får inte vara på bordet") puts her down (`putDown`): she looks at you, meows, then `leave`s; F or another
  thing in the hand puts her down at your feet. Not kept across a reload while held / walking off.
- Every new cat gets a name (`CAT_NAMES`); petting it puts a card in the cat binder under the coffee table 0.7 s in
  (#1255; the kitchen cork board is gone, the calendar now hangs centred under the wall clock).
- Up on the furniture (#200, `CAT_FURNITURE`, `furnitureSpot` in cat.js): a cat turning up behind a door sits on a seat,
  bed or table top in that room `chance` of the time (one seen straight from the doorway within `reach`; the height from a
  ray down onto the furniture, so it sits on the cushion and never in something on a table; `cat.on` = 'sit'/'lie'/
  'table'). `chooseSpot` skips the seat it is on; after a pat it fades where it sits; it ignores fish fingers up there.
- Miele's daily guarantee (#1134, `MIELE.weight`/`MIELE.daily` in config, cat.js `MieleDaily`/`mieleExtra`/`localDay`): base
  weight 1.5 (~1 in 68 cats). Until she has been seen on the local date, the k-th new cat that day gets an extra chance
  clamp((k − grace)/(by − grace)) = 0, 0, 1/6 … 1 (grace 2, by 8, *guess*): median about the 5th cat, never later than the 8th.
  The record `{ day, seen, cats }` lives in the saved statistics (`stats.mieleDay`, `keepMieleDay`, try/catch storage); main.js
  wires it to the main cat and `checkMiele` marks her seen. A new date or a broken record re-arms it; resetting the statistics
  too. Spawners without `mieleDaily` (seeded tests) keep the pure weight draw and RNG sequence; `mieleLock`, &miele/&catb and
  "never a kitten" are unchanged. Scores unchanged: one 1000 first find, then SCORE.again.miele 100 about once a day (≈ a
  kitten's 120). Test: tools/mieletest.html (400 seeded fresh days, reset after seen, unseen-but-drawn, next day, broken record).
- Kittens (#363, `KITTEN` in config): a new cat (any breed and coat, never Miele) is a kitten with `KITTEN.chance` (~1 in 30,
  *guess*; `cat.kitten`, `setCat(breed, coat, kitten)`); the same parts and POSE re-proportioned by `shapeOf` (× KITTEN.shape:
  half size, bigger head / eyes / ears, short muzzle, short legs — `legs` lowers the body in `pose` — a thin short tail,
  fluffier); a squeaky 'kitten' voice (`sfx.meow` / `sfx.purr`); named from `KITTEN.names` or "Lilla …"; up on the furniture
  more often. It plays on the spot (`updatePlay`: pounce with `hopY`, tail chase, batting; never moves), after a pat may pounce
  at you (`leaving.pounce`) and runs `KITTEN.run` × faster (hurt too), and bats a cup standing on its floor over (`updateToy`,
  main.js `toySource` / `onTip`: emptied, a splash, no deduction). Stats `kittens` (SCORE.first / again) / `kittenPets`
  (SCORE.each, on top of `petted`), the "🐾 Kattunge!" badge, a "kattunge" tag on its board photo, `kittenShot` deductions.
- Hurt (#288, `hurt(weapon, from)`, CAT_HURT): a rifle bullet, a dart, the lightsaber or a wand's magic on the cat makes it
  hiss (`sfx.hiss`) and run off (`leave`, faster, no pat stops it), once per flight; no cat turns up behind a door for
  `away` s; `onHurt` → a deduction. Nothing graphic.
- After a pat (#206, `CAT_LEAVE`, `leave`/`updateLeaving` in cat.js) the cat turns, walks off away from the visitor along
  the clearest straight line (walls, doors, furniture) and fades out (its materials are transparent at opacity 1 all
  the time: no recompile); petted again on the way, it stays. The board photo is taken 0.7 s of game time into the pat
  (`cat.onPhoto`).
- Ignored (#1154, `CAT_IGNORED.after` 60 s *guess*, `countIgnored` in cat.js): a cat left alone that long walks off the
  same way (`leave`, away from the visitor's current position; on furniture it fades there) and is gone. Held, just put
  down, petted, after a fish finger or a kitten's cup, or already leaving resets the count; a found/moved cat starts at 0.
  The count is kept in the reload record (`keep.js` `cat.i`; older records start at 0). An unseen Miele who walks off
  frees `mieleLock` without spending the daily guarantee (#1134). There is no adoption in the game.
  `tools/catignoretest.cjs GAME OUT` (bounded scene, actual cat.js/keep.js) covers all of this.
- Fish fingers (#163, `CAT_FISH`, `updateFish` in cat.js): a visible cat scans `cat.fishSource()` (the fish fingers
  lying out) for one on its own floor within `reach` with a straight, wall- and door-free path (= the same room),
  turns its head and meows, gets up and walks there, eats it (head down, it shrinks,
  `sfx.chew`, then a purr) and washes again; taken up first → it looks at the visitor. Petting, hide and a new spot
  cancel it. Counted as `catFish` in the stats.
  A raw caught fish (#1766) is food too: main.js feeds `cat.fishSource` with `fishing.feedable` as well, where
  `CaughtFish.state` is `'placed'` only while the fish is raw, off the heat and lying loose or held out (cooked and burnt
  fish are ignored). `CaughtFish.middle()` gives the eating spot: on the ground, or the hand itself for a fish held out
  (the floor check allows the hand's height, and the walk follows the hand). The last bite calls `Fishing.eatenByCat`, which
  removes the fish and fires `onCatFed` → `catFishFeeds` (`SCORE.each.catFishFeeds`, *guess*), never `onEaten`, so
  `fishEaten` and the hidden fishing quest stay untouched. Test: `tools/catfishtest.cjs`.
- Interaction raycasts only test pickables, so `behindWall` in main.js rejects hits whose eye →
  hit line crosses a wall outline (`levels[i].wallSegments`) or a slab / ceiling outside the stair hole (`throughSlab`, #446) — no
  switching lamps through walls, no bed upstairs through the kitchen ceiling.
- Kitchen (#221): the under-cabinet LED ("bänkbelysningen", a rocker under the first wall cabinet after the cup cabinet)
  and the hood's light (a button on the hood's front) are lamps of their own in `world.lamps` (lights.js FloorLamp with
  `glows` = additive washes on the worktop/splashback, `light` = pool-light overrides), not the room's switch. #271: their pool lights sit under the cabinets / hood, weak and away from the tiles, the washes ease
  out and fade at the ends (`KITCHEN.underLights`), the splashback is matt (roughness 0.82) — no glare spots or hard edges.
  #285: the bench light is one continuous 1 cm strip behind the front edge of every wall cabinet (cup cabinet → sink →
  corner → the return over the corner unit), one even wash per run (ends at the hood cross-fade with the hood's wash, ends
  in the corner do not fade), and two weak pool-light anchors (FloorLamp `anchors`: [{ offset, height, light }], one
  candidate each), one over each run, so the sink is as lit as the hob end.
- Lights: switches are placed automatically by the latch side of each interior swing door (room
  side), snapped onto a wall outline segment that faces the room and covers the whole plate (`wallFace`,
  #76; lighttest checks every switch has a wall right behind it) plus `LIGHTING.manual` for open rooms and the downstairs Klk (door spans the whole wall).
  Lamp emissive parts use one material per room (`lampMaterials` in interior.js). Extra additive glows register
  with `addLampGlow` (switched by opacity); a material with `userData.lit` keeps its own lit colours (Sovrum 1's black
  string shade, `style: 'string'` in `LIGHTING.pendants`, #174). Never add
  per-lamp PointLights — reuse the pool (constant light count = no shader recompiles).
  Small lamps vs ceiling lamps (#234): everything in `world.lamps` (furniture `lights` + interior `mirrorLamps`: the floor
  lamp, the NYMÅNE work and bunk reading lamps, the SYMFONISK lamp, the BESTÅ spots with their washes — a lamp of their own
  now, E on a spot — the bench light, the bathroom mirror LED) is a `FloorLamp`; unless its spec has `auto: false` (the
  cooker hood's light) it goes on below `LIGHTING.auto.on` daylight and off above `.off` with a `fade` (also when the clock
  is spooled); an E toggle holds until that state next changes (`updateAuto`). None of that depends on where the visitor
  is, and since #276/#294 neither does how a lit lamp looks: its light in the shaders (`src/lampwash.js`) lights its room
  (furniture too) whether the visitor is near, in another room, on the other floor or outside (lit windows all night), and
  cross-fades with its pool light; the ceiling lamps have it too (#295: a room lit by its switch is lit from anywhere). A
  lamp spec's `wash` scales it. The lit parts of every lamp (materials tagged `userData.lamp` by lights.js) are never culled
  as small detail (#294). lighttest checks every room switch: glow, a pool light standing in the room, its wash on/off.
  The ceiling lamps start off and follow only their switches. The pool (`update`) gives the few lamps that matter real
  point lights (specular glints) instead of their shader light: candidates are scored by distance, × `poolPick.otherRoom` outside the visitor's room
  (rooms.js), × `hidden` behind a wall/door leaf (a lamp behind a wall in another room gets none: it would only shine
  through the wall), × `behind` for one behind the look direction (#276), ÷ `stick` for the lamp already held; a pool light that moves fades out and in over `poolFade`
  (the old nearest-4 jump made a lit room go dark as you walked out of it).
- Day cycle: `DAY` in config. Every visit starts at the browser's own time and date (#95; `&time` /
  `&month` / `&day` override, `&month` alone = the 15th); the date rolls over at midnight. The sun
  position is computed (declination, hour angle, equation of time, CEST in summer) for Lund and
  rotated into plan axes by `DAY.planNorth`. The wall clock in the kitchen (centred on the wall between the hall and the Badrum door, over the calendar) opens a strip at the bottom
  (`reading` mode, so no walking, but looking works): hold A D / ← → / ⏪ ⏩ to spool, Space / ⏸ pause. The
  date is picked on the cat calendar under the clock (`src/calendar.js`, `CALENDAR`): E opens
  #cal-panel, A D / ← → / ◀ ▶ months, W S / ↑ ↓ days (held keys repeat; a key already held while walking up is ignored), or click a day; "Idag" / N (#3471) sets the date and the time back to now as the clock's "Nu" (`tools/calendartoday3471browser.cjs`). The neighbours' windows are one instanced additive mesh with a
  random evening/morning routine per window (`buildWindowLights` in surroundings.js).
- Trees (#130): big old trees with several crown lobes by the school (`SITE.bigTrees`), slim young maples along our
  pavement (`treeAreas` `young`), a shrub row (`SITE.shrubs`); all lobes are one instanced mesh coloured by the season.
- Seasons (#73, `SEASON` + `src/seasons.js`): crowns get a colour per month (fresh, deep green, mixed autumn
  per tree, bare in Dec–Feb; some blossom in Apr–May) and in `SEASON.snowMonths` registered materials
  (`registerSnow`: lawn, park, roads, paving, hedges, roofs) turn white. Only colours/instance matrices
  change, once per month change (`applySeason` in the loop).
- Statistics (`src/stats.js`): cats found per coat, cats petted, doors, toilet lids, steps/metres,
  stair trips, time inside; reset on the start screen.
- Sound effects are synthesised and positional; music uses lazy licensed recordings; unavailable media stays quiet (#500). The AudioContext is started by the
  start-screen buttons (browser autoplay rules). M / the speaker button mutes.


Cat placement test (#542): chance.appear=1 guarantees an attempt, not a safe spot from roomSpot's bounded random search. tools/cattest.html checks every successful placement and requires each door side to receive a cat across the two fixed furniture seeds; a single exhausted search is reported with door coordinates, side and seed. A placement regression affecting both seeds still fails.

Closet cat floor (#542): roomSpot uses stairUnderside with CAT_FLOOR_HEADROOM (0.8 m assumed resting-cat clearance) for Entréplan floor below flight B/winders. It still excludes flight A's solid/low underside and the upper-storey stair footprint. Previously rejecting every stairHeight footprint left only a narrow west strip in the Klk; seed 4242 from west of the door (centre 3.3514,6.15435) missed it in all 120 attempts. cattest retains this regression and checks actual lowest/highest visible vertices against the floor/soffit, at least one cat below the high soffit, and no upper floor cat in the stair hole.

Miele fireworks verification (#547): mieletest observes spark colours over the first three seconds rather than sampling only at the end (the random 0.65–0.95 s pop times can leave no sparks then). Separate checks retain single counting and eventual expiry; deterministic random endpoints cover both extremes. ?only=fireworks scopes the browser test to coat/discovery/hearts without carrying/photo/rarity loops. Production effects/timing are unchanged.

Music refresh (#500): all twelve #416 recordings are retired; previous-sources-416.json preserves original source history. Josh Woodward instrumental pop/folk/rock, Kevin MacLeod bossa/jazz/ukulele and Scott Buckley piano/cello/strings replace them. Stable channel ids/order retain saved index meanings despite Lugn pop/Lätt och glatt/Pop och rock names. Full-length stereo and higher encoding rates are explicit changes, not re-encoding of the retired files. CREDITS.md, sources.json and the public credits page include CC BY 4.0 attribution, source/artist links, original hashes and processing notices; preview controls preload nothing. Composer removes generated CHANNELS and makes a bounded attempt at both channel recordings before a load status. PC/laptop/Turbo remove their generated fallback scheduling; their visual/game flows continue with unavailable audio. Browser tests cover all 24 formats, lazy requests, mute, channel rotation, touch controls, failed streams with zero generated oscillators, media shutdown and real saved-state reload. Human listening review remains outstanding; these technical checks do not establish subjective musical quality.


### Speaker fabric materials (#1027)

The two existing SYMFONISK bookshelf fronts, the lamp's black knitted speaker
base, both Nest mini fabric domes and the Nest hub fabric base each expose one
explicit `speaker-fabric` surface in the existing upholstery library. Six
canonical movable IDs are whitelisted in `SPEAKER_MATERIAL_IDS`; the shared
layout protocol remains version1. Each builder creates private material handles
and marks only its actual cloth part before the ordinary static merge. The
existing helper adds UV1 for metre-scaled patterns while preserving original
UV0, shape, color, map and finish for Original. There is no scene traversal or
shared/global recoloring.

Bookcase shells, control strips/buttons, IKEA tabs and status LEDs remain
separate. The lamp's smoke glass, inner glowing opal diffuser and collar keep
their materials; its independent FloorLamp still switches only the light. Nest
mounts, cords, shells, screens and animated dots keep their materials and
controller identities. The Sonos/Nests implementations and audio model are
unchanged. Saved materials use the ordinary shared UI, revisions and reload
path independently of furniture position.

### Cat carrying verification (#1061)

`PLAYWRIGHT_MODULE=/tmp/lunden-testdeps/node_modules/playwright node tools/catcarrytest.cjs http://localhost:8941 /tmp/lunden-cats1061/native3` passed 29/29 in actual Chrome 155.0.8059.39 (CLI 0, no browser exceptions). Actual cat, holder, both Hand models and Web Audio cover adults, kittens, maine coon and Miele: native scale/arm grips, continuing purr and nonzero sampled RMS, floor release with one meow and walking/fade, occupied hands, hurt flight, bicycle stow/restore, immediate hide cancellation, replacement item, ordinary-versus-Miele hug counts and Miele-only save. Original main cat-dispatch and F-hide condition are executed verbatim. Source SHA256, individual checks and raw result live in that output directory; raw CLI output is `/tmp/lunden-cats1061-run3.log`. Adult/kitten/large arms and released PNGs were opened and inspected (kitten is lifted into view without enlargement). The scene uses empty obstacle maps, so it does not certify whole-apartment navigation, complete E/touch/F event dispatch, furniture placement, physical phone comfort, production save writes or FPS. Existing obstacle-aware walking and floor/soft-only placement paths remain shared.

### Pet and pickup input regression (#1066)

`tools/catpetinputtest.cjs GAME OUT` runs complete verbatim main focus, use,
Choices, keyboard, mouse and touch listeners in Chromium with real CatSpawner,
MieleHeld and Hand. Native raycasts target each adult/kitten head; both pet and
pickup paths, occupied hands, Miele defaults and the riding guard are checked.
Screenshots show the actual desktop/touch menu. Obstacles and World collaborators
are controlled; photos are callbacks, not persisted board renders. No full World
or physical-phone claim follows from this fixture. Run catcarrytest alongside it
for rendered arms, size, purr audio, release and bicycle stow regression.

This is personal animal gameplay, excluded from the public downstream scope.

Ponies (#1280, #1293, corrected rig #1906, surfaces #1919): Zoey (grey/white) and Princess (bay,
black points, white star) live in the fenced paddock on the kidney-shaped meadow
(environment.md, "Pony paddock"). `tools/buildponyglb.mjs` bakes the retained
photo-based `ponyGeometry()` loft into `models/pony-rigged.glb`: 2,652 triangles,
one skinned mesh/material per pony, 22 bones and idle/walk/graze/watch/pet clips.
The complete bone hierarchy is attached and updated before inverse bind matrices
are calculated. Five padded UV palette regions preserve the two animals' coats,
points, muzzle, eyes/hooves and optional star without overlapping atlas paint.
`PONY_SURFACE` centralizes authored smooth loft profiles/density, shallow eye/nostril
lenses and tapered hair. The export preserves the shared surface normals across
palette regions. Pony thumbnail modelVersion 2 invalidates the earlier generated
factory images. [Comparable forms, costs and limits](../verification/1919/README.md).
The rigid torso retains the existing rug frame; look offsets are removed before
mixer updates so idle heads cannot accumulate yaw. The previous instanced shader
mesh remains the asynchronous fallback and the rug/interaction anchor.
`tools/riggedponytest.mjs` tests actual neutral/posed skinning and grazing reach;
`tools/ponyvisualtest.html` exercises actual Paddock consumers on controlled flat
ground. [Scoped evidence and limits](../verification/1906/README.md).
**Secondary motion (#2127):** `src/ponymotion.js` (no three.js objects, `tools/ponymotiontest.mjs`) advances a per-pony motion state
from the existing synced state (no new network fields; followers derive it locally): the weight shifts between sides every 8–22 s
(the body rolls ≈1.4° about its ground line in the shared instance matrix, so the winter rug follows, and the unloaded hind leg rests
on its toe), chewing with the head down, ears turning independently (forward while watching/petted, flattened by a fly), a damped
three-joint tail spring driven by `siteWind` (sitewind.js, real weather since #2117) via `ponyWind`, and in `PONY_MOTION.flies.months`
(dry weather, not winter) a skin twitch at a random flank spot plus a tail swat. `Paddock.ponyOffsets` applies these as local
post-rotations after the clip (restored before the next mixer update, like the head-turn offset); `patchPonyMotion` gives the rigged
material `uPonyMane` (mane/forelock in the wind) and `uPonyTwitch` with one shared program key, no new pass or draw. While grazing on a
cropped bite the pony takes a slow step of 0.4–0.9 m every 5–12 s (`driftPony`, fence/trunk-checked; the existing crop contract
holds). Tunables: `PONY_MOTION` (*guess*). Browser: `tools/ponymotion2127browser.cjs`; [evidence](../verification/2127/README.md).
Not targets for rays and darts (like the gulls). **Klappa (#1293):** `Paddock.targets()` gives
one invisible pick box per pony (kept out of the scene, tested only by main.js's focus ray, `HOLD.reach`) with `userData.door` = {kind 'pony', verb 'klappa', pet()}; E / click runs `use()` → `pet()`: the arm reaches out (generic
`hand.reach`), the pony stops (`state 'pet'`, `PADDOCK.pony.pet` s), turns its head and body to the visitor, lowers its muzzle, flicks its ears, swishes its tail and (**#1320**) whinnies happily (`sfx.whinny`, synthesised; `sfx.nicker` stays for other uses), pink hearts rise from its head (`Hearts` from pingping.js, one per pony, `PADDOCK.pony.hearts/heartScale`) and `Paddock.onPet` → `bump('ponyPets')` scores 1 point (`SCORE.each.ponyPets`). Only a fresh pat counts: re-patting while it is still in `state 'pet'` renews the pose without a new whinny, hearts or point. Stats panel shows "Klappade hästar" once non-zero. **Weather (#1316):** in rain they go under the shelter's roof or a shade tree and stand there until it has been dry for a while; in the snow months both stand visibly inside the field shelter (#1352). See environment.md, "Pony paddock".
**Voices and cold breath (#2188):** `src/ponysound.js` (pure, `tools/ponysoundtest.mjs`) is a per-pony schedule: `stepPonyVoice(v, dt, state, dist, cold)` returns the sound due now (`step` hoof beats while walking, `tear` while grazing, `shuffle`/`snort` while standing, a greeting `nicker` the first time a pony looks up at a visitor within `greetRange` (then `cooldown`), a rare far `whinny`; nothing beyond `range`, while petted, which keeps its own whinny, #1320). `Paddock.voices` calls it per frame and plays it with `sfx.ponySound(pos, kind, pitch)` (audio.js: the existing tone + noise parts, `sfx.nicker` finally in use, one `VoiceCap(PONY_VOICE.maxVoices)` over all of them, through `out()` so sound occlusion #2181 applies). Breath: `breathCold(temp, kind)` (visible below `breath.warm` °C, full at `breath.cold`, at least `snowMin` in snow) and `stepPonyBreath` (an exhale every `period` s by state, a snort is an immediate bigger one); the exhale is a short plume (`plume`, two nostrils) emitted into the avatars' shared `BreathPuffs` pool (`sharedPuffs()`, #2037; `emit(..., scale)`): no per-pony mesh, no draw while no puff lives, nothing below the threshold. The muzzle and head direction come from the `Joint_Head` bone (`PONY_VOICE.breath.muzzle/snout`). Tunables: `PONY_VOICE` (*guess*). Browser: `tools/pony2188browser.cjs` (before/after frame, draws, offline audio-graph metrics); [evidence](../verification/2188/).
**Grazing and grass length (#1315):** the paddock's long grass is ONE instanced mesh (`paddock-grass`, `Paddock.grass`, ~8 500 tufts of two crossed quads (4 triangles; #1342: three overlapping rows of fine blades are cut out in the fragment shader, a low shaggy carpet instead of big tufts; nothing collides, the grass never hindered walking: held-W walks in paddocktest/farwalktest) on a jittered `PADDOCK.grass.spacing` grid inside the fence, no raycast, no shadows, +1 draw call, hidden with the ponies beyond `viewDist` and in `SEASON.snowMonths`). The vertex shader takes each tuft's height from a coarse grass-length mask (`Paddock.gm`, a `cell` m grid over the fence bbox, 0 grazed .. 1 long; a `DataTexture` R8, uploaded at most every `period` s) so a grazed area is flat and the rest `long` m tall. The mask starts per session with random grazed patches plus the places round the trough and shelter (`initGrass`), a pony with its head down (`state 'graze'`, neck over 1.1) crops `bite` m round its muzzle (`eatAt`), and the grass regrows `regrow` per REAL second (#1342: 1/72 h, the game day is real time; `growGrass` uses the larger of simulated and wall-clock time, also while far away). The mask is saved in localStorage (`lunden.paddockGrass`, every `save` s and on pagehide, with its time stamp) and caught up on the next load (`loadGrass`); the random starting patches only apply without a saved mask. `decide` makes a pony walk on to a longer place (`longPlace`: best of a few random waypoints) when the grass under its muzzle is below `hungry`, and wandering also prefers long grass; it grazes on arrival. All numbers *guess*, in `PADDOCK.grass`. Checked by `tools/grazetest.cjs` (verification.md).

Sounds from other players (#1302): the bicycle bell (B while riding, the touch button `#bell-btn` in the turn button's slot, `ringBell()` in main.js) plays `sfx.bell(null)` for us and sends
`ghosts.sound('bell')` (Worker relay: storage.md). Everything others make goes through `sfx.playAt(pos, kind, gain)` (audio.js; kinds 'bell' | 'step' | 'jet'): squared distance fade to nothing at
`SOUNDS.range[kind]` (spatialsound.js `distanceGain`), the panner's direction from the camera listener, at most `SOUNDS.maxVoices` (8) at once (`VoiceCap`), silent when muted / before the audio unlock.
Footsteps and the jetpack roar are derived in `Ghosts.soundTick` from each ghost's interpolated speed, crouch, pose, `bk` and `jp` (no extra traffic, no per-frame allocation): one step within 25 m
while walking on the ground (#2003: one per footfall of the avatar's own gait, `Avatar.footfalls`, so sound and feet stay in step; `SOUNDS.stride` is only the fallback for a figure without it), a roar burst every 0.35 s from the 2 nearest thrusting ghosts. Shots already sound through `combat.remote` (`sfx.nerf`). Tests: `node --test cloudflare/spatialsound.test.mjs cloudflare/players.test.mjs`;
`node tools/playersoundpeertest.cjs GAME WORKER` (real Ghosts clients through `node cloudflare/dev.mjs PORT`) and `node tools/bellapptest.cjs GAME WORKER` (the whole app on a phone context: B / the button ring, not riding: nothing).

Shelter hay (#1396): `PaddockFeed` is an isolated ambient feeding controller; the normal pony
walk/neck animation, native pat target, hearts/whinny and score callback remain in `Paddock`.
Patting interrupts bites, then the pony can finish its portion. Feeding does not crop the grass mask.
See environment.md for assumed dimensions/timing, refill and shelter priorities.

### Shared paddock (#1644)

The ponies, their hay and the grass mask are shared by the players near the paddock. `cloudflare/paddock.js` (`RoomPaddock`, relay
only, no storage) makes ONE player within `PADDOCK_SYNC.enter` m (= `PADDOCK.viewDist`, leave hysteresis +15 m) the leader: the
earliest to arrive, the next one when it walks away or disconnects. The leader's client simulates exactly as before and, only while
others are present (`{ t: 'pk', k: 'L', n }` with n > 0), sends a snapshot `{ t: 'pk', k: 's', p: [[x, z, yaw, state, gone]…], h }`
every second and the grass mask `{ t: 'pkg', W, H, v }` (one base64 character = 6 bits per cell; the one message the room accepts above
`PLAYERS.maxBytes`) every 30 s and when somebody arrives (`need`). Followers (`Paddock.following()`) glide each pony to the latest
snapshot over one interval, animate legs/neck/ears/head turn locally (`Paddock.animate`, shared with the leader), crop the mask
locally where a pony grazes and take the leader's mask when it comes. A follower's pat shows hearts and scores at once and goes to
the leader as `{ t: 'pk', k: 'pet', i }`; the room adds the patter's feet, and the leader's pony stops and turns to that player
(`pony.face`) without scoring. Snapshots older than 3.5 s, no room or solo play: the local simulation as before (`Paddock.resume`).
Tests: `node --test cloudflare/paddock.test.mjs` and `node tools/paddockpeertest.cjs GAME WORKER OUT` (two real Ghosts + Paddock
clients through `node cloudflare/dev.mjs PORT`, plus an offline one); `tools/paddocktest.cjs` for the solo paddock.
A network interruption (#2659, `node tools/paddockdropouttest.cjs GAME WORKER OUT`): the cut-off follower simulates its
ponies locally once the leader's snapshot is 3.5 s old (its own pats score only there), the leader carries on alone, and
the ghosts' retry brings the follower back to the leader's ponies and hay ([evidence](../verification/2659/README.md)).

## Wind sound outdoors (#2177)

`src/windsound.js` (pure, config-only; `WIND_SOUND` in config.js, all *guesses* by ear) turns the weather's wind (#2117, `weather.wind` →
`windPower`), a gust sweep (`gustAt`: two slow sines, deeper in strong wind), leaf cover (`SEASON.trees[month][3]`), nearness of the
nearest tree (`treeNearness` over `treeFeet`, 14 m) and indoors into the settings of ONE looping noise through two filters
(`sfx.windBed()`, audio.js; built once at the first update after audio starts): a low-pass body (whoosh, rounder in strong
wind) and a band-pass (summer: broad rustle near trees; winter: lower, hollow sough in bare branches). #3560: the user's ears hurt, so the levels
are far lower and no filter may resonate enough to whine (`tools/windsoundtest.mjs`; measured with `tools/windlevel3560browser.cjs`). main.js updates them every
`WIND_SOUND.every` s with `ease` s smoothing. Indoors (not outdoors / below / core / playroom) the gain is x0.18 and the low-pass capped at 420 Hz
(the master's own muffle for water still applies). The open-window wind (`sfx.wind`) follows the same strength through `setWindPower`
(gain and low-pass; its slow LFO swing is `window.gust` / `window.lfoHz`). Tests: `tools/windsoundtest.mjs` (pure, node), `tools/windsoundbrowser.cjs` (real graph in an
OfflineAudioContext: built once, params update). Parameter table: docs/verification/2177/README.md. #2101/#2117 sway and wind are untouched.

## Ambient bed: Höje å and the distant city (#2190)

`src/ambientbed.js` (pure, config-only; `AMBIENT_BED` in config.js, all *guesses* by ear) drives `sfx.ambientBed()` (audio.js; built once at the first
update after audio starts): TWO looping noises sharing `noiseBuf`, a band-pass babble (`riverBabbleParams`: gain falls with the square of the
remaining share from `river.full` 6 m to `river.range` 70 m from the `riverPath` centreline, `distToPolyline`; duller far away) and a low-pass hum of
Malmövägen / Lund (`cityHumParams` from `trafficLevel(hour)`: night floor, day base, rush swells at ~08 and ~17). main.js updates both in the wind
bed's `WIND_SOUND.every` block (4 Hz, `AMBIENT_BED.ease` smoothing, no per-frame work, no new nodes after build). Indoors model: ONE, here (`indoor`: own
gain and low-pass ceiling, using the wind bed's indoors test: not outdoors / below / core / playroom); the beds are listener-attached, so #2181
occlusion is deliberately not applied (no double attenuation). Wind, birds and occlusion are untouched; underwater dulling goes through the master (#1949).
Not modelled: stones/rapids hot spots, closed vs open windows, rain/wind masking. Tests: `tools/ambientbedtest.mjs` (pure, node),
`tools/ambientbedbrowser.cjs` (real audio.js graph in an OfflineAudioContext: 2 sources / 2 filters built once, RMS by distance and hour). Evidence:
[docs/verification/2190/](../verification/2190/README.md). Public downstream: the public walkthrough has no audio engine, so no port applies for now.

#### Rain by surround (#2200)

`src/rainsurface.js` (pure, config-only; `RAIN_SURFACE` in config.js, *guesses* by ear) turns the listener's surround into layer weights for the ONE
rain loop `sfx.rain()` (audio.js): base hiss (low-pass softer over grass) plus four band-pass layers on the same source: roof drumming (under a roof
via `weather.roofAt`, or indoors at `indoorRoof`), metal ping (in / near our car), leafy hiss (`treeNearness` x leaf season, #2177) and splashes
(`distToPolyline` to Höje å, #2190). main.js sets `weather.surround` in the wind block's cadence; Weather re-mixes every `RAIN_SURFACE.every` s. The
overall level and the indoor muffling stay Weather's single model (#1470, #248): layers sum into one bus before the shared low-pass and gain, so
the indoor model is not doubled. Not modelled: balcony rails / pergola as separate metal sources, drip after rain. Tests: `tools/rainsurfacetest.mjs`
(pure), `tools/rainsurfacebrowser.cjs` (real graph). Evidence: `docs/verification/2200/`.

## Blinking and living gaze (#2011)

Every avatar blinks (random 2-6 s apart, one in five twice) and looks at the nearest other player within `AVATAR_GAZE.range` m, the one talking first (`avatar.talking`, our own mirror image counts at the camera). Local only: nothing is sent, no new network field, mesh or draw call. The eye parts stay in the shared geometry: the iris and pupil have their own face part (`FACE_PART.iris`, 26) next to the eyeball and lids (`eye`), and the avatars' vertex shader (`faceShape` in `src/avatar.js`) squeezes both about the eye's centre by `uBlink` and moves the iris/pupil by `uGaze`, clamped inside the almond so the lids cover the rest. `Avatar.updateEyes` (called from `update`) adds the head's share to the `turn` / `pitch` it poses: `solveGaze` in `src/avatargaze.js` takes `headShare` of the angle, at most `maxYaw` / `maxPitch`; the eyes the remainder up to `eye` m; a target more than `cone` rad off the head, a kiss, a BIO reaction, swimming or a wall climb leave the head alone. Small saccades run at rest. `Avatar.eyesHidden` (Spider-Man suit, sunglasses, diving mask): nothing blinks or looks. `Ghosts.updateGazes` picks the target every `retarget` s (`chooseGazeTarget`) and `Avatar.lookAt` takes it. Tunables `AVATAR_BLINK` / `AVATAR_GAZE` (*guess*, by eye). Checks: `node --test tools/avatargazetest.mjs` (blink timing, clamps, hidden eyes) and `tools/browsertest.sh node tools/avatargazetest.cjs SITE docs/verification/2011` on `tools/avatargaze.html` (frames and `joints.json`).


## Hair and hem secondary motion (#2014)

Long hair (styles 1 and 4), the bun (2) and the top's hem swing a little behind the body. Cheap, local, no network field, mesh or draw call: one damped spring per group (`src/avatarsway.js`, tunables `AVATAR_SWAY`, *guesses* by eye) driven by the **rendered** head's (hair, bun) or torso's (hem) world matrix, whose second differences give the acceleration and yaw acceleration in the bone's own axes (low-passed, capped; a teleport or first frame resets the history). `Avatar.updateSway` (called from `update`) steps the springs with fixed sub-steps and writes `uSwayHair` / `uSwayBun` / `uSwayHem`; the offsets are applied in the avatar vertex shader after `faceShape` (`swayGLSL`): the hair curtain with a weight growing with depth below the hairline (off under headwear), the bun by distance from its centre, the hem only on vertices skinned wholly to the torso and within `hemFade` of the waist (sleeves stay). The offsets only flare outward (from the head axis, the bun centre `AVATAR_HAIR.bunAt`, the torso axis), never towards the body, so hair on the back/shoulders and the hem never enter the sweater or trousers. Each group has min/max walls in its bone's frame the velocity into a wall is removed, so nothing passes through the shoulders or head. Cost: about 1.5 us per avatar and frame in node, about 2 us (inside the noise) for `Avatar.update` of 20 avatars in the browser; the vertex shader adds a few ALU operations on hair and torso vertices. `avatar.noSway = true` turns it off. Without sway (`tools/avatarswaytest.cjs` with `SWAY_OFF=1`) the hair ends and the hem edge look just as rough: that is the existing geometry (the hair ends under the sweater, the hem against the trousers), not the sway (`docs/verification/2014/before/`; fixed in #2019, see graphics.md). Checks: `node --test tools/avatarswaytest.mjs` (stability, bounds, settling, walk-stop-turn) and `tools/browsertest.sh node tools/avatarswaytest.cjs SITE docs/verification/2014` on `tools/avatarsway.html` (frames, `sway.json`, update cost).

Wet and snow (#2018): outdoors in rain hair and clothes gradually soak (darker, glossier), in snowfall a thin patchy layer gathers on the crown and shoulders; inside they dry and the snow melts. Local per avatar, no network field, mesh or draw call. `src/avatarweather.js` holds the state machine `stepWet` (`wet`, `snow` 0 … 1; rates, look and thresholds `AVATAR_WET` in config.js, all *guesses*: full soak about 80 s of rain, drying about 5 min inside / 15 min outside, full snow about 100 s, melt about 2.5 min inside, snow only thaws outdoors above 0 °C, melted snow wets a little) and the GLSL pieces. `Avatar.updateWeather(outdoors)` (called from `Ghost.animate`) integrates the real time since its last call (capped `maxGap`, so a figure not drawn for a while catches up) from the shared `wetEnv` (main.js sets `rain`, `kind`, `temp` from `weather` each frame and `outdoorAt(ghost)`: ours `player.outdoors`, others by position outside our footprint / garage / core) and writes `uWet` / `uSnow`. The avatar fragment shader darkens the colour (skin less, `skin`) and lowers roughness by `uWet`, and covers upward faces (world-normal.y from the bind-pose normal via `vWetUp`) above the chest with `snowColor` (matt, with noise patches) by `uSnow`; hail wets at half strength. Cache key suffix `-wet`. Checks: `node --test tools/avatarweathertest.mjs` and `tools/browsertest.sh node tools/avatarweathertest.cjs SITE docs/verification/2018` on `tools/avatarweather.html` (dry, soaked, snowy, indoors 1 min and ~7 min later; 3 draw calls for 3 avatars in every state; `updateWeather` about 0.2 us per avatar). The game wiring (`wetEnv` in main.js) is not browser-tested in the real app, only the component page.

Facial expressions (#2031): a smile (mouth corners up and out, cheeks lifted, eyes narrowed), surprise (brows and forehead raised, eyes widened, the mouth a little open) and a grimace (brows lowered and drawn in, eyes squeezed, mouth stretched) as vertex offsets in the avatars' own shader. Local only: no network field, mesh, texture or draw call. `src/avatarface.js` holds the weights (`smile`, `surprise`, `grimace` 0 … 1): `faceGoal` maps the figure's cues (a greeting wave, a hug, a kiss or a laugh smile; a scream surprises; a hit, crying, gym work (stronger mid-rep from `gx`) and running grimace; a grimace mutes the others), `stepFace` eases each towards its goal (`rise` / `fall` 1/s, so no jumps, exactly back to neutral). `updateFace(avatar, dt, cues)` is called from `Ghost.animate` after `Avatar.update` (also our mirror image), `flinch(avatar)` from `Combat.hit` (the one hit) and `Combat.hurt` (our mirror image). `faceExprShader` splices `uniform vec3 uExpr` and the offsets after `<morphtarget_vertex>` (after the face shape, sway, kiss and talking mouth, before skinning). The offsets are smooth fields of the bind position (round the mouth corners, the cheeks, a brow band), applied to the head skin, eyes, nose, brows and lips/beard alike, so the beard, brows and lips stay seated on the skin whatever the face sliders; hair, glasses, hats and earrings stay put; nothing under the Spider-Man mask; a kiss keeps its pout (the smile's mouth part yields to `uKiss`). The eyes squint/widen about their centre where the head-length slider and neck put them. Tunables `AVATAR_EXPR` (*guess*, by eye). Cache key suffix `-expr2031`. Far avatars (not posed beyond `AVATAR.poseFar`) keep their last weights. Checks: `node --test tools/avatarexprtest.mjs` (cue mapping, easing/neutral, splice order, hooks) and `tools/browsertest.sh node tools/avatarexprtest.cjs SITE docs/verification/2031` on `tools/avatarexpr.html` (three looks × front/three-quarter × four expressions, the bearded look in a three.js Reflector, a smile filmstrip, `expr.json` with the weight trace, draw calls and render cost).

Breath in the cold, flush and sweat (#2037): local per avatar, no network field, texture or mesh. `src/avatarbreath.js` holds the state (`heat`, `flush`, `sheen` 0 … 1 and the breathing `phase`): `stepBreath` builds `heat` from the same run / gym signal the #2031 face uses (`effortOf`: the gait's run share, a gym pose at `gym`; walking is no effort) over `build` s and cools it over `cool` s, so a short dash does nothing, a ~10 s sprint starts a flush, ~30 s of running or a gym session gives the full flush and a light sweat sheen, gone about a minute later. Breathing runs at `rate` (≈ 15/min at rest, ≈ 48/min running, kept up by the heat after the effort), one exhale per cycle. `updateBreath(avatar, dt, cues, figure)` is called from `Ghost.animate` after `updateFace`; it writes `uExert` (flush, sheen) and, when `coldness(wetEnv.temp, wetEnv.kind)` > 0 (from `warm` °C down, at least `snowMin` in snowfall) and `wetEnv.outdoorAt(figure)` (#2018's indoor test; our own mirror image passes no figure), emits a puff at the mouth (`mouth` in the head bone's frame, last frame's head matrix) along the face's forward axis, denser, faster and more frequent while running. All puffs live in `BreathPuffs` (made by `Ghosts`, in its group): one `THREE.Points` with a procedural soft-disc `ShaderMaterial` (fog, tone mapping), a pool of `max` puffs, hidden (no draw call) while empty, `warmDraw` so the warm-up compiles it; each puff drifts, rises, grows and fades and is lit by the scene level (#2017 `sceneLevel`) times its avatar's `uLight`. `exertShader` splices the skin change just before `<normal_fragment_begin>`: the albedo times `flushColor` (full on the cheeks, `flushFace` on the rest of the face, `flushBody` on other bare skin, none under snow), roughness towards `sheenRough` (forehead and nose fully, `sheenFace` / `sheenBody` elsewhere); bare skin only, nothing under the Spider-Man suit. Tunables `AVATAR_BREATH` (*guess*, by eye). Cache key suffix `-exert2037`. Far avatars (not posed) neither breathe nor change. Checks: `node --test tools/avatarbreathtest.mjs` (effort, cold, flush timing, breathing rate, puffs only outdoors in the cold, the pool, the splice) and `tools/browsertest.sh node tools/avatarbreathtest.cjs SITE docs/verification/2037` on `tools/avatarbreath.html` (frost outdoors vs indoors and mild weather, a rested face beside the same face after a 40 s sprint, 30 s and 75 s later, a close-up in frost, 12 running avatars: puffs add exactly one draw call, about 0.4 us per avatar; and the real `Ghosts` / `Ghost` wiring with a running figure). The in-app weather wiring is shared with #2018 and not browser-tested in the full app.

## Wind in the hair and hem outdoors (#2110)

Outdoors the site wind (#2101: `siteWind` power / direction / clock from src/sitewind.js, eased from the weather) stirs long hair, the bun and the sweater hem. `src/avatarwind.js` (`stepWind`, tunables `AVATAR_WIND`, *guesses* by eye) computes one target offset per group from #2101's own `siteWindOffset` (gusts travelling downwind, side sway, fast flutter; the bone's position picks the phase, so neighbours do not move in step) plus a small steady downwind lean and, for hair and bun, a little lift; it is capped by `max` and turned into the bone's frame. `stepSway` passes it to `stepSpring` as `push`, a target the #2014 spring relaxes to, so the springs keep their own damping, walls and outward-only flare, and walking/turning still adds on top. Indoors means `wetEnv.outdoorAt(figure)` (the same test #2018's wet hair uses; `Avatar.updateWeather` stores it as `windOutdoors`): the push fades to exactly zero within `AVATAR_WIND.ease`, so a door never pops. Figures never handed an outdoor flag (the mirror preview, tools) get no wind. Derived locally, no network field, mesh, texture, uniform or draw call; about 1 µs per outdoor avatar and frame in node (0.08 µs indoors). Calm clear breeze: hair peaks ~4 mm, storm ~35 mm (hem 23 mm, bun 10 mm).

## Fingers close round what is held (#2016)

Every avatar's hands have five fingers of two lathe segments each (the thumb too; `src/avatargrip.js`), still on the hand bone: the 15-bone rig, the single skinned draw call and the GLB are unchanged (+268 triangles per avatar; each digit is a 5-sided lathe with joint-centred rounded ends so a bend opens no gap). The vertex shader bends each segment about its knuckle and middle joint from `uFing` (ten vec2, the face-part ids `FACE_PART.finger` + side * 10 + finger * 2 + segment, outside the `facePart > 0.5` block so a Spider-Man suit keeps its fingers; the ring follows its finger's knuckle). A small set of grips (`AVATAR_GRIP.shapes`: relaxed, cylinder, pistol, pinch, flat; *guesses* by eye) is chosen by `gripFor(hi, h)` from what the other players already receive: a weapon's `h` first (Nerf, rifle: pistol; saber, wand, bow: cylinder), else the held category `hi` (heldcategory.js; `AVATAR_GRIP.byCategory`), else relaxed. `Avatar.setGrip(side, name)` sets the target, `updateGrip(dt)` (called by `update`) eases there (`AVATAR_GRIP.ease` per second, exponential, so pick-up and release are smooth) and uploads only while it changes. `Ghost.animate` sets the right hand's grip; no new network field, so other players, our own mirror image and the customizer preview (`AvatarPreview.draw(look, { grip })`) share it. A compact held proxy (< `AVATAR_GRIP.compact` m) is placed by its box centre at the grip's `point` (palm side, in the hand's frame, `Avatar.gripAt`); a long one (cue, rod, pan) and weapons keep their authored grip origin at the hand. Check: `node --test tools/avatargriptest.mjs`; close-ups (cup, Nerf, food, empty hand, mirror, preview) with `tools/browsertest.sh node tools/avatargripbrowser.cjs GAME OUT` on `tools/avatargrip.html`. Not done: the left hand always stays relaxed (only the right holds things), a two-handed grip, finger spread, and no collision test against the proxy (the shapes are tuned by eye in close-ups).

## Living rest while standing still (#2035)

Standing still the legs are straight under an upright body (#3097, `AVATAR_STAND`): `Avatar.update` lifts the hips from their ordinary 0.88 m, which bends the knees 25 degrees and which the walk, dances and jumps build on, by up to 1.8 cm, and moves them 2 cm forward, over the ankles. Each leg's own reach limits the lift, so both soles stay down when the weight shifts or the ground is uneven; held and hanging hands move with the shoulders. It fades out with the walk, crouch, air, swimming, dance and kiss blends. The PvP head boxes keep their 0.88 m hips (1.8 cm lower than a standing figure's). Test: `node --test tools/avatarstand3097.test.mjs`.

A standing avatar no longer holds one pose. `src/avataridle.js` (tunables `AVATAR_IDLE`, *guesses* by eye) runs from the time standing still and a random stream seeded per player (`Avatar.idleSeed`, the Ghost's id; else the look), so two avatars never move in step and nothing is sent. Its weight moves from leg to leg every few seconds: the hips shift over the loaded foot and tilt (`poseOlof`'s optional `hipRoll`, the shoulders tilt back by `torsoRoll`), so the free knee bends; the feet keep their planted ground targets (#2003 / #2015) and the leg IK follows. Now and then it glances aside (added to the head's `turn`/pitch) — only while nobody is looked at (#2011's `gazeTarget` wins) and the player has left the view alone for `look.quiet` s; our own mirror image (`idleLook` false) never glances. After `gesture.after` s with both hands free it crosses its arms, puts its hands in its front pockets or stretches overhead (each once in a seeded order before repeats); a held item, a wave or a cat fades the free hand back. Walking, crouching, seats/beds/gym/bike (`groundEnabled` false), dancing, swimming, flying, kisses and BIO reactions turn it off and blend it out; `copyPose`/`transitionPose` carry `hipRoll`/`torsoRoll` into a seat transition. `avatar.noIdle = true` turns it off (fixed-pose measurements such as `tools/avatarshouldervolume.mjs`). Cost: no geometry or shader change; `Avatar.update` of 20 standing avatars in the browser is unchanged within the noise. Limits: the hands stay straight along the forearm (no wrist roll), so folded arms show the palms. Checks: `node --test tools/avataridletest.mjs` (60 s sequences for three seeds: ≥ 3 variations, ankle drift < 3 mm, hip roll, the free knee bends; two seeds out of step and one repeatable; crouch, seat, held hand, gaze, a turning view and the mirror image) and `tools/browsertest.sh node tools/avataridletest.cjs SITE docs/verification/2035` on `tools/avataridle.html` (contact sheets, `idle.json`, update cost).

## Visible breathing (#2108)

The chest, belly and shoulders follow #2037's breath. `stepBreath` (src/avatarbreath.js) now also keeps `pant`, a short-term breathlessness that follows the effort (rising over `AVATAR_BREATH.pant[0]` s, calming over `pant[1]` s), and `drive` = max(effort, pant, heat · `heatBreath`): the rate uses max(effort, pant), so a figure that just stopped running keeps breathing fast for a few seconds (the cold-weather puffs follow, their density from `drive`). `src/avatarchest.js` (pure; tunables `AVATAR_CHEST`, *guesses* by eye) maps the same `phase` to a wave (inhale eased up until `AVATAR_BREATH.exhale`, where the puff leaves, exhale eased down, a short `pause`) and `drive` to [rest, out of breath] amplitudes. `Avatar.update` reads last frame's `this.breath` (stepped by `Ghost.animate`'s `updateBreath`): it writes one `uBreathe` vec3 (chest, belly, shoulder m), adds the upper body's straightening to `poseOlof`'s lean (subtracted from the head pitch so the gaze stays) and drives the old hip lift in step. The vertex snippet (`chestGLSL`, after the sway in the begin-vertex chain, key suffix `-chest2108` after #2107's) moves bind-pose vertices before skinning: Gaussian fields push the chest (a little up too) and the belly forward on the body's front and lift both shoulder tops. The field is continuous in the bind position, so seams between parts stay closed; CPU raycasts and the head-box collider see the plain body. Diving (`diveAmt`) gates it off; a figure nobody steps (the one-frame mirror preview #1994, fixed-pose measurements) does not breathe and keeps its old hip lift. No network field, bone, mesh, texture or draw call; far figures (#1966) do not pose. Checks: `node --test tools/avatarchesttest.mjs` and `tools/avatarchest2108browser.cjs` on `tools/avatarchest2108.html` ([result](../verification/2108/README.md)).

## Turn lead, inward lean and steadied head (#2109)

Walking and running avatars no longer turn as one rigid block. `src/avatarlean.js` (`stepLean`, tunables `AVATAR_LEAN`, *guesses* by eye) low-passes the **rendered** body's yaw rate (the Ghost's motion frame, else the root's last world matrix; a teleport or long gap restarts it at zero) and, weighted in from a slow walk by ground speed, gives: the head a quick yaw ahead into the turn (`head`, short `tau`), the torso a smaller, slower yaw the same way (`torso`, it follows the head; `poseOlof`'s new optional `torsoYaw`, the head's `turn` reduced by it so the head stays where #2011's gaze / the view put it plus the lead), and an inward lean of a share of atan(v·ω/g) (`lean`): part by the hips shifting over the planted feet (`hipX`, the leg IK keeps #2003/#2004 contacts), the pelvis tilting (`hipRoll`), the torso rolling (`torsoRoll`) and the head righting itself partly (`headTilt`). Against the run's hip bounce the head pitches to hold the gaze `stab.distance` ahead, and the shoulders tilt back against the gait's side sway so the head stays over the line. Everything is bounded, decays to zero after the turn, standing still, and in the air / water / dance / kiss / reaction / crouch; straight walking gives zero turn terms. No network field, mesh, texture, draw call or shader change; the head boxes (combat) are unchanged; far figures (#1966) do not pose. `copyPose`/`transitionPose` carry `torsoYaw`. `avatar.noLean = true` turns it off. Cost: a few dozen flops per avatar and frame (`Ghost.animate` unchanged within the noise, about 15–25 µs before and after). Checks: `node --test tools/avatarleantest.mjs` and `tools/avatarlean2109browser.cjs` on `tools/avatarlean2109.html` ([result](../verification/2109/README.md)).

## Leaning into a start and against a stop (#2159)

The third term of `stepLean` (`stepAccel` in `src/avatarlean.js`, tunables `AVATAR_ACCEL_LEAN`, *guesses* by eye) gives the body weight when the speed changes. It differentiates the figure's **forward** speed. A remote Ghost passes the #2139 playback curve's velocity along the body's heading as `Avatar.update`'s `fwd`; without it, `update` uses the ground speed along `gaitDir`. There is no network field. Before differentiating, the input is slew-limited to `slew` m/s² per second, which cuts a one-frame glitch or a teleport frame down to almost nothing. It is low-passed before and after the derivative, and a dead band removes the playback's ripple. The target torso pitch is `share` × atan(a/g), within `forward` / `back` rad (`back` is small, 0.14: braking sinks the body rather than leaning it far), so a sprint start leans far more than setting off at a walk. The upper body follows the target as an under-damped spring (`omega`, `zeta`; its swing is capped at `overshoot` × the bounds), so after a sudden stop it swings lightly past upright and settles. `poseOlof`'s lean gets −`accel` (+ forward), and the head takes back `head` of it so the gaze stays level. While braking, `brace` (0 … 1) moves the free swinging hands forward / up by `arm` m as a counterweight and sinks the hips by `knee.drop` m (and `knee.back` m back) so the leg IK bends both knees about 0.25 rad while the feet keep their gait height. Held hands (#2144 carry, #2149 aim, a wave) keep their targets. The term adds to #2109's turn terms, the run lean, breathing, #2140's jump and #2144's carry lean. It springs back to zero, with the speed only tracked, whenever stepLean is off: in the air, swimming, dancing, kissing or reacting. Seated, gym, bike (#2148) and hug figures pass `groundEnabled` false, which also turns it off, so it never fires on the return. A frame gap longer than `resetTime` restarts the tracking. `avatar.noLean` turns it off together with #2109. The cost is a few dozen flops per avatar and frame: `Ghost.animate` while running stayed within the measurement noise (22.4 → 22.4, 42.6 → 35.2 and, walking, 19.4 → 20.4 µs before → after in three runs). There is no mesh, texture, draw-call, uniform or wire change, and the head boxes follow the pose as before. The braking step itself (a foot planted ahead) is not modelled; the feet keep #2003's gait (the test checks their height is unchanged through the stop). Checks: `node --test tools/avataraccelleantest.mjs` and `tools/avataraccel2159browser.cjs` on `tools/avataraccel2159.html` ([result](../verification/2159/README.md)).

## Relaxed hands and talking gestures (#2038)

A free hand (relaxed grip and no arm override from an item, weapon, wave or hug) no longer hangs with the nearly straight `relaxed` grip: `src/avatargrip.js` adds a rest layer on top of the grip's current angles (`newRest` / `stepRest` / `restFingers`, tunables `AVATAR_GRIP.rest`, *guesses* by eye): an extra curl growing from the index to the little finger and for the thumb, varied per figure and side (so the hands are uneven and differ), a little more closed while running, and the fingers lag the arm swing on a damped spring so they move with the walk. Its weight eases with the grip's own rate (`AVATAR_GRIP.ease`) and is exactly 0 for a hand that holds something, so the #2016 grips and the weapon pose are unchanged once settled. `Avatar.updateGrip` applies it (the free sides come from `update`'s `hands` overrides, `handBusy`) and now uploads `uFing` every frame while a hand is free.

While a figure talks (`avatar.talking`, the #1122 mouth from a chat line or speech) `src/avatartalk.js` makes small conversational gestures (`stepTalk`, tunables `AVATAR_TALK`, *guesses*): every 0.6-2 s a free hand (mostly the right, sometimes the left or both) lifts towards the middle and forward and its fingers open a little, the head nods with it, and the head tilts slowly (`Avatar.headTilt`, the roll `poseOlof` adds). Everything is weighted by a talking amount that eases in and back to exactly 0 within about 2 s of the talk ending; running and crouching mute it, a dance, swim, air pose, BIO reaction or kiss turns it off, and a hand held by something never moves. Local only: no network field, mesh or draw call (about 0.4 µs per avatar and frame in node for both layers); seated poses (`applyRestPose`) keep their own hands, only the tilt shows there. Checks: `node --test tools/avatartalktest.mjs` (decay to zero, busy hands, the rest curl, a held cup / Nerf in lockstep with a silent twin) and `tools/browsertest.sh node tools/avatartalkbrowser.cjs SITE docs/verification/2038` on `tools/avatartalk.html` (hand close-ups at rest / walking / running, a talk frame strip, held grips while talking; `BEFORE=1` for the before images).

## Mutual kiss sound (#1398)

`sfx.kiss(pos)` synthesizes a short two-part closed-lip hum followed by filtered noise and a falling pop for “mmm-smack”. It uses the existing AudioContext, positional panner and master mute; it creates no file or speech-synthesis utterance. `Ghosts.updateKisses` starts the hum before contact so the smack aligns with hearts and love points. Only a server-accepted complementary Sarah/Olof pair creates the effect, within `KISS.soundRange`. See the mutual-kiss contract in interactions.md and `tools/kisspeertest.cjs` for native Web Audio signal, pose and three-client checks.

Older cat archives above eight (#1399) show every photograph and reject new additions without
rotation or trimming, even with unsaved photos. Save/unsave and confirmed deletion remain usable;
only explicit deletion down to normal capacity restores ordinary rotation. Capture/instance policy
is unchanged here (separate #1400). See storage.md and the model/UI tests.

## One photograph per physical encounter (#1400)

`CatSpawner.photoOnce()` is the shared local guard for the existing delayed pet photograph
(0.7s into the pat) and the held hug. It takes `photoDone` before calling `onPhoto`, including
asynchronous storage, and catches callback failure without stopping the interaction. All breeds
and kittens use it; pickup alone never photographs. The real scene/head `snapshot` and normal
`CatCards.add` remain unchanged. Photo statistics/bonus occur once per attempted encounter photo;
ordinary pet/kitten/hug and Miele hug counters/points retain their existing action policy.

A new `setCat`/spawn starts a new physical encounter and resets the guard. Moving the same cat,
pickup, putting it down, re-petting, or bicycle stow/restore retains it. Hide ends that visible
encounter; the next actual appearance calls `setCat`. No UUID, global identity registry or peer
field is introduced. Keep/resume and Miele-only stow persist the optional `photo` boolean and
restore it immediately after `setCat`, including false for a seen but untouched Miele. Legacy
records without it use `seen` only for Miele, conservatively suppressing a possible old duplicate;
ordinary legacy cats do not infer a photograph from discovery. Ordinary F5 without an existing
world/stow keep still follows the previous transient-cat policy; a kept physical cat retains its guard.

Full albums, protected older archives, blocked IndexedDB or snapshot/save failure consume the
attempt for this encounter: no automatic retry or repeated JPEG generation. Blocked IDB retains
its visit-only photo fallback. Existing photos/IDs/saved flags and statistics are not migrated.
The private guard and JPEGs never enter Ghosts/peer state. Tests: `tools/catphototest.cjs` and
existing cat carry / card model regressions; see verification.md for the actual reload cases.

## Billiard-room speakers (#1423)

`PlayroomMusic` uses one existing licensed local recording (Morning Blue, Josh Woodward;
`music/CREDITS.md`) through `MusicFile` → local gain → `audioParts().master`.
Since #1664 the DJ booth has separate physical play/pause, record selection, fader,
master, stop, shuffle and dance targets; the speakers have no interaction.
The master uses the existing SONOS 0–10 gain curve.
No request before a play gesture. Global mute applies; exit, hidden document and
pagehide release media/nodes and never restart automatically. No new engine or track.
`MusicFile.pause/resume` invalidate pending play promises, so pause during loading
cannot misclassify AbortError as a corrupt track or start the fallback while paused.
Real decode fallback retains pause; existing auto-start callers keep their behaviour.

Speaker dimensions/placement in `PLAYROOM.speakers` are guesses. Originally a high rear-wall pair; since #1645
four larger ceiling speakers hang in the clubhouse's corners (`inset`, `drop`, `tilt` toward the centre), merged
into the existing furniture batch (no new mesh, material or texture) and exposed as `Playroom.speakerPositions`.
#1658 keeps them in the billiard/DJ room corners and uses a 0.32 m centre drop: the tilted 0.4 × 0.3 m box
extends 0.2393 m upward, leaving about 8 cm below the ceiling. The panner positions follow the same drop.
`tools/playroomspeakerstest.cjs` observes the actual transformed production boxes before merging and checks
ceiling clearance, inward/downward orientation, room bounds and sound-source alignment; it captures the north/south views.
#1669 raises the woofer centre to `speakers.wooferY=-0.065` m, leaving a 5 mm lower edge margin within the
0.4 m box. The same fixture projects all eight transformed front-driver geometries onto their actual box
axes and checks the full front contour; against the pre-fix builder, `WOOFER_BASELINE=1` records the old 5 cm protrusion.
They have no pick box: only the DJ booth (`djControls.pickables`) controls the music. `PlayroomMusic.setSpeakers`
routes the mix through one Web Audio `PannerNode` per speaker (inverse distance, `ref`/`rolloff` *guess*), and
`listen(camera)` moves the listener each frame while inside; without speakers or `createPanner` it falls back to the
direct connection. `tools/playroommusictest.mjs` checks four panners at the speaker positions and no speaker pick. Outside the whole room remains hidden; collision and billiard yaw π/2 match
14530bfe exactly. Matched actual-app desktop 960×600 and touch 844×390 views measured
17 calls / 11,966 → 12,134 triangles; these are targeted interior views, not global profiles.
`node --test tools/playroommusictest.mjs`: five native lifecycle/race/fallback tests.
Actual app E and touch verified real .ogg progression, same-element pause/resume,
master mute/zero-volume RMS 0, OFF, room exit and native pagehide release (0 page errors).
A 3 s delayed real media request remained paused at time 0 through load, resumed on
explicit touch and did not poison failedFiles; OFF during pending load also stayed OFF.
Headless popup/freeze did not change visibility, so hidden-event coverage is native
unit coverage, not a claimed physical browser-background measurement. Early E before
pointer-lock settled and two missing analyser fixture calls were superseded by final
native-* logs; unsupported visibility CDP command was not an app failure or a pass.
Raw evidence: local orkester state `codex-surface-20261020/speakers1423/final/`.
A/B/C/L: clubhouse gameplay only. Public downstream has no clubhouse/MusicFile;
its building viewer excludes this personal gameplay/audio feature, so no port applies.

## Quieter rain (#1470)

`WEATHER.sound` is0.07 instead of0.22 (an assumed comfortable level, about10dB
lower). This changes only the continuous weather/rain source; the master gain,
other effects/music, rain appearance and weather strength are unchanged. The
existing indoor30%/low-pass and interpolated car-cabin mix still apply. Rain
remains nonzero, snow remains silent and mute retains control.

## TV volume and audible billiards (#1502/#1503)

`TVVolume` (`src/tvsound.js`) applies scalar distance/head-direction volume through YouTube's API for the three home TVs, clubhouse TV and Santa's local loop. TV_MEDIA.sound centralises falloff, rear gain, range and message cadence. Global mute is immediate. This intentionally implements the user's approved volume approximation, not stereo/HRTF panning of inaccessible iframe audio. #1641: the BIO film also counts the clubhouse's speakers (`playroomCinema().speakers`, world centres of the fronts, centre, surrounds, rears and height speakers; `playroom.cinemaSpeakers` → `CinemaPlayer.soundSpeakers`): each is an omnidirectional source weighted by `TV_MEDIA.sound.speakerGain`, added in power to the screen's gain and clamped to 100, so the nearest speaker dominates and walking up to one raises the volume. This is still one scalar iframe volume: there is no per-speaker direction or panning for the film (its iframe audio has no Web Audio nodes; the clubhouse music's own panners from #1645 are separate). `tools/cinemaspeakertest.cjs` and `tools/tvvolumetest.mjs` cover it.

Playroom billiards retain physical cue/ball/pocket event positions and the existing positional master graph. Impact mix is stronger and square-root strength makes soft collisions audible; pocket drops no longer depend on horizontal ball speed. `sfx.billiard` adds a short pocket rattle after the drop. Scoped tests include real Web Audio RMS and mute/exit silence; no physics rules changed.

### DJ bench: physical two-deck controls (#1664)

`PlayroomDJ` replaces the single choice-menu pick box with separate labelled targets:
PLAY/PAUSE per record, previous/next track buttons, channel VOLYM faders, CROSSFADER,
MASTER, STOP, SLUMP and DANSA. Aim + E/click operates a control; ←/→ changes the aimed
record, channel fader, crossfader or master. Touch taps the actual control; each record
also has physical previous/next buttons. Taps on the fader rails set their position;
looking around by dragging does not activate a control. The crossfader blends the two
independently playing decks with cosine/sine equal-power gains, multiplied by channel
volume and then the shared master. Load the next record, press its PLAY, then move the
crossfader toward it. Pausing one deck preserves its position and leaves the other alone.

The two displays show the track title/artist. The 24 licensed `PLAYROOM_TRACKS` remain
unchanged; SLUMP chooses a random different track when a record's next/previous button
is used. The vinyl spins only for its own playing deck. STOP, leaving, background and
pagehide release media; dancing still ends when all music stops or the visitor walks away.

#1667 seats the controls on `PLAYROOM.dj.panel` (the actual 1.7 × .53 m black surface),
not above the wider wooden counter. Front/rear controls and LCDs have a checked margin;
the mixer inset is flush so it cannot hide the channel labels. Static bezels/rails join
the furniture batch. All button faces share two small batches (inactive and emissive),
with active PLAY, SLUMP and DANSA faces/label quads depressed 6 mm. Other labels/displays
and moving button-label quads share one atlas; handles retain their existing batch.
No lights are added. `PLAYROOM.dj.controls` centralizes the design guesses. Vinyl uses
a 128² groove/soft-reflection map and restrained Standard-material gloss (parameters
in `PLAYROOM.dj.vinyl`); the reflection is painted, not a live mirror.

PLAY and SLUMP follow authoritative `djState` on every visitor. DANSA indicates anyone
currently dancing in the room: local `dancing` or an existing peer's synchronized
`dance`/feet state, supplied by `ghosts.others`. Pressing it still toggles only your own
dance; no new pose, protocol, polling or per-frame network message is introduced.
The UI has no DJ choice menu.

The room protocol adds `{t:'mus',k:'d',c,s?,v?}` operations (`play`, `track`, `gain`,
`cross`, `volume`, `shuffle`, `stop`). The same room-owned `mus` storage carries `dj`
with two indices, playing flags and elapsed positions plus the faders/master/shuffle.
Operations are validated with `src/djstate.js`, rate-limited as before, broadcast only to
inside players and restored after hibernation. Only commands generate messages; no
frame traffic or new polling. Legacy transport commands remain supported. A late join
starts each playing deck at its elapsed position; unchanged decks are reused on a fader
change. Media-load/seek latency remains approximate, as in the previous transport.

Tests: `node --test tools/playroommusictest.mjs cloudflare/roommusic.test.mjs`;
`tools/browsertest.sh node tools/playroomdjcontroltest.cjs GAME OUT` checks native desktop
E/arrows and emulated touch surface taps against the production `DJInput` module and actual
`Playroom` in a small integration fixture. Main retains its locked/stats/reading gates,
passes its overlay/measurement readiness, wall and ordinary `use` callbacks, and invokes
the DJ key handler before movement keys. This is scoped input/room evidence, not a full-world
startup, physical-phone or hardware-performance claim. Clubhouse gameplay is excluded downstream.

### Playroom dances: floss (#1622) and Gangnam Style (#1757)

**Dance button (#1636):** everybody inside the room gets their own `#dance-btn` ("Dansa floss" / "Gangnam Style" / "Sluta dansa" since #1757, key **G** shown on the
button on desktop) while `PlayroomMusic.canDance` (inside and playing, or already dancing) — no need to aim at the booth or speaker.
main.js `updateDanceButton()` runs each frame; click/tap or G calls main.js `toggleDance()`, which cycles the dances (#1757). On touch it is a short pill in a third ring above
the power button (`hudicons.css`) and is registered in `touchlayout.js` TOUCH_CONTROLS. The speaker menu row below stays. Test:
`tools/playroommusictest.mjs`.

While the local room music plays, the physical DJ dance button and the room-wide dance button
toggle `Dansa floss` / `Sluta dansa`. `PlayroomMusic.dancing` ends when the music is paused or stopped, the player leaves the room or
walks further than `DANCE.stepAway` from where the dance began (`tick`, called from `Playroom.update`).
The pose is a boolean in the existing player state: `dn: 1` (main.js `state()`, sent in the normal 5 Hz
state; a change counts as movement; Worker `cleanState` keeps only literal `1`, also in the late welcome).
`Ghost.push/draw` carry it per snapshot (`g.dance`), the own mirror image copies it from our state.
`Avatar.update({ dance })` blends `danceAmt` in over `DANCE.ease`: hips sway one way with the feet targets
moved the other way (planted), both arms sweep across the hips (one forward, one back), a small bob and lean;
no new mesh, light or message. Tunables: `DANCE` in `src/config.js` (*guess*, by eye). The music itself is
shared since #1624 (section below). Tests: `node --test tools/playroommusictest.mjs cloudflare/players.test.mjs` and
`tools/flosstest.cjs GAME WORKER OUT [--render]` (dancer + observer through the Worker, mirror, two render phases).

**Gangnam Style (#1757):** a second dance, `dn: 2`. The dance button / G (`PlayroomMusic.cycleDance`) steps
not dancing → floss → Gangnam Style → stop, and its label names the next step (`Dansa floss`, `Gangnam Style`, `Sluta dansa`;
`danceCode` is what main.js `state()` sends). The speaker menu offers `Dansa floss` and `Dansa Gangnam Style` side by side. The
DJ booth's physical button still calls `toggleDance` (floss / stop any dance). Switching keeps `danceAt`, and the end rules
are the floss's. Worker `cleanState` keeps a literal `1` or `2` (late welcome too); `Ghost.push`, the mirror and `g.dance` carry
0/1/2. An old client that gets `dn: 2` simply shows no dance (it only accepted `1`). `Avatar.update({ dance })` takes 1 (or
`true`) / 2 and blends `flossAmt` and `gangnamAmt` separately (`danceAmt` is their sum): hips down `squat` plus a per-beat
`bounce` (bent knees through the leg IK), a gallop with one foot lifted and forward per beat, wrists crossed in front holding
the reins (`gangnamHands`), and in sections 2 and 4 of every four (`section` s, smoothstep `blend`) the left, then the right
hand circles a lasso overhead while the other keeps the reins. Existing joints only; no mesh, light or message. Tunables:
`DANCE.gangnam` (*guess*, by eye, ~132 beats a minute). No music or lyrics were added; the dance follows the room's playlist.
Tests: the `#1757` cases in `tools/playroommusictest.mjs` and `cloudflare/players.test.mjs`, `tools/flosstest.cjs` (Gangnam
phase: observer switch, bent knees, bounce, alternating feet, crossed reins, both lassos, mirror; `--render` adds four Gangnam
shots) and `tools/dancebuttontest.cjs GAME OUT` (production button code + CSS with a real `PlayroomMusic`: desktop clicks,
844×390 / 390×844 taps, pill inside the screen and clear of the other touch controls).

### BIO reactions: cry, laugh, scream (#1639)

Inside the BIO (the clubhouse's film room, west of the hall and billiards walls; main.js `bioHere()`, standing or seated) three
pills `#react-cry` / `#react-laugh` / `#react-scream` ("Gråta", "Skratta", "Skrika"; keys **Y / U / I** shown on the buttons on desktop)
appear (`updateReactBar`, hidden while reading / measuring / in the avatar editor / with a cinema, computer or TV dialog, drawing or
rearranging). Keys need pointer lock like the other game keys; touch uses the buttons, a text-pill column in a fifth column in
`hudicons.css` (clear of the jetpack column), registered in `touchlayout.js` TOUCH_CONTROLS.
`Ghosts.react(k)` (k an index of `REACT.kinds`, never text) starts our mirror image's pose and sends ONE event `{ t: 'rx', k }`; the
Worker (`cleanReact`, `PLAYERS.reactions` / `reactEvery`) forwards `{ t: 'rx', i, k }` only for a sender whose last state is in the BIO
(`inBio`) to the players within `PLAYERS.soundRange`, never echoed. It is deliberately NOT a player-state field (the state is near
`PLAYERS.maxBytes`, #1637). `Ghost.startReact` plays it for `REACT.duration` s; `src/reactpose.js` `reactionPose` returns the pose
(hips bob, lean, head, mouth, hand targets) that `Avatar.update({ react })` (standing) and `applyRestPose(..., react)` (seated) blend in
over `REACT.ease`: cry = hands over the face, head down, shoulders shaking; laugh = head back, hands on the belly, bobbing, mouth
opening; scream = hands up beside the head, head back, mouth wide open, trembling. No mesh, light or draw call; no sound. Tunables:
`REACT` in `src/config.js` (*guess*, by eye). Tests: `node --test cloudflare/players.test.mjs` (the `reactions` test) and
`tools/reactpeertest.cjs GAME WORKER OUT` (two real apps: keys / buttons, outside-BIO hidden, B sees A's pose, rate limit, seated, draw calls).

### Shared playroom music (#1624)

The room owns ONE transport, like the billiard table (#1355) and under the same presence (`a.pr`, the last state's
position inside the children's room). Protocol (details in the `cloudflare/players.js` header):
client → room `{ t: 'mus', k, ix? }` with `k` = `p` play/resume, `z` pause, `o` off, `n` next (cut), `m` mix to the next track
(`ix` = the track the sender saw, a stale `n`/`m` is refused; both are also refused while off or mixing); the room
answers everybody inside (the sender too) with `{ t: 'mus', st: off|playing|paused, ix, pos, mx?: { to, el } }`. `pos`/`el`
are elapsed milliseconds, so no clock sync is needed (latency error only). Server state `{ st, ix, at, pos, mx }` lives in
memory + storage `mus`, a finished crossfade is settled lazily, pausing freezes `pos` and the fade, and the state is dropped
when the last player leaves the room (`poolTrim`). A player entering the room while something plays gets the state at once (late
welcome); a refused or too-fast (`PLAYERS.music.every`) sender gets a resync. Only commands are sent, never per frame.
Client: `PlayroomMusic.play/pause/stop/next` send the command when `net.ready()` (main.js wires `net` to `ghosts.music`) and
do nothing locally; the room's answer is applied by `sync(m)`, which is idempotent (same track and state: no rebuild),
seeks a joining deck to `pos % duration`, starts a running mix at its fade position, ignores malformed state and keeps a state that
arrives before the client is inside until `setInside(true)`. Without a connection the old local behaviour remains
(`playLocal/pauseLocal/stopLocal/nextLocal`; visibility/pagehide/leaving the room stop only the local playback, the room keeps
playing). The floss (#1622) stays local and is offered while `state === 'playing'`, which follows the shared state.
*Limits:* positions are approximate (media load/seek, latency), and a second command within `every` x 0.8 s is only
answered with a resync. Tests: `cloudflare/roommusic.test.mjs` (validation, outside sender, stale/mix/pause, late welcome,
hibernation, empty room), the `#1624` case in `tools/playroommusictest.mjs`, and `tools/roommusictest.cjs GAME WORKER OUT`
(four real pages through `node cloudflare/dev.mjs PORT`: start, next, mix, late joiner, pause, off, outsider silent).

### Reused media elements (#1629)

Chrome keeps every `MediaElementAudioSourceNode`, with its element and listeners, alive for as long as its `AudioContext`
lives, even after `disconnect()`, a removed `src` and `load()`; an element can feed only one source node. `MusicFile` used to
create `new Audio()` plus a source node per start, so every DJ track change, crossfade or appliance restart left one element,
about four listeners and two audio nodes behind (measured with `Runtime.queryObjects` after forced GC: +2 elements and +8
listeners per cycle). `src/music.js` now leases `{ el, node }` slots per `AudioContext` (`leaseSlot`/`releaseSlot`); `drop()` aborts the
file's listeners (`AbortController`), resets the element and returns the slot. Anything that hangs a listener on `file.el`
must use `file.ac.signal` (as the DJ join seek in `playroommusic.js` does), otherwise it follows the element to the next track.
Measured over 3 min in the clubhouse (track changes, disco, billiards, computers, console every ~10 s): elements 0 → 30 before,
constant 2 after; listeners 745 → 865 before, constant after; JS heap about +1.3 MB before, flat after
([graph](../verification/1629/heap.png)). The leak was small (tens of KB per track), so it does not explain a 450–600 MB desktop heap.
Test: the `#1629` case in `tools/playroommusictest.mjs` (9 tests).

### Speaker placement correction (#1658)

The four ceiling music speakers and their positional audio sources use the inner
BILJARD/DJ bounds (`PLAYROOM.speakers.bounds`), rather than the full clubhouse.
They face the centre of that room; no DJ speaker sits in BIO, SPEL or the hall.
This gameplay-only room has no A/B/C/L house variant or public downstream equivalent.

### Cats and birds (#2182)

Local layer only (no schedule change, no network field): `src/outdoorcatprey.js` (pure; `src/outdoorcatprey.test.mjs`) holds `pickPrey` (nearest ground
prey within `brain.preyRange`, birds counted `birdBias` x), `pickPerched`, `wantsChatter` (hash per cat and stop), `leapTo`/`leapPose`/`leapOutcome`
(always a miss: nothing is ever caught) and `chatterAt`. `OutdoorCatBrain` gets the states `prey` (now also for birds: creep to `stop` m, a
bottom wiggle for `wait` s), `leap` (`leapLen` m in `leapSecs` s, looks after the birds `after` s, then `huntCool` s without hunting) and `chatter`
(a cat resting or stalking within `chatterRange` m of a bird perched >= `chatterUp` m above: sits up, head up at it, jaw/tail tip in bursts
`chatterAt`, one `sfx.catChatter` click burst per burst, `chatterCool` s between). main.js feeds `env.prey()` with pooled `{ kind: 'bird' }` wrappers of
`Birds.groundBirds()` and `env.perched()` from `Birds.perchedBirds()` (`SmallFlock.perchedBirds`); `birdThreats` gives each cat a flush scale `k`
(`SmallFlock.danger`): `stalkFlush` while it stalks a bird, `restFlush` while it sits, 1 when it walks or leaps, so a cat can get close and the leap
lifts the flock. Animation: `OutdoorCats.animate` (`chatter` pose, head lift after the leap); mood 'stalk' for `chatter` (`catlife.moodOf`). Tunables:
`OUTDOOR_CATS.brain.hunt` (*guess*). No new mesh, light, pass, texture or program. Tests: `node --test src/outdoorcatprey.test.mjs tools/outdoorcatbraintest.mjs`;
browser `tools/outdoorcathunt2182browser.cjs` (before/after frame sequences). [Verification](../verification/2182/).

## Small birds and landing gulls (#2129)

`src/birdflock.js` (no three.js; `tools/birdflocktest.mjs`) holds the behaviour; `src/birds.js` draws it. `collectPerches` takes landing places only
from existing surfaces: tree crowns (`aoTrees`, just inside the crown shell, never under a roof or within 0.6 m of a `SITE.blocks` house), edges of the
walkable `world.roofs` surfaces (nothing above), rail lines (the pergolas' side beams, the park bridge's handrails) and ground patches (courtyard
gravel and two lawn rectangles, the park's central glade; paths, sandboxes, pergolas, beds, play equipment, benches, park paths, roads and water
excluded). Two flocks (`BIRD_LIFE.flocks`: courtyard 9 birds, park 8; phones only the courtyard's 6) are simulated only within `wake` m. `SmallFlock`:
cohesion/alignment/separation with a limited steering acceleration (round turns), bounding flight (wingbeat bursts, short folded glides), a glide slope
down and a flare onto each bird's own spot; on the ground hops and pecks inside the patch, up high an occasional turn; after `dwell` s the flock moves to
another group. The eye or an outdoor cat inside `flush[kind]` m sends the flock up within `react` s to a tree or roof at least `flee` m away. The low
gulls (`GullRoost`) leave their circle every 150–320 s for a seeded roof-top or river-bank spot, stand 35–90 s with folded wings and rejoin the circle;
someone within 9 m sends a standing gull up early. Everything is seeded and local (no network state); feeding, scores and the bestiary rules are
unchanged (the observer reads a landed gull's real position via `Birds.gullPoint`). `Birds.groundBirds()` lists birds sitting on the ground: an
optional hook for stalking cats (#2125), not used yet. Tunables: `BIRD_LIFE` (*guess*). Browser: `tools/birds2129browser.cjs`;
[evidence](../verification/2129/README.md).

### Corvids all year (#2196)

Jackdaws, hooded crows and magpies (`CORVIDS` in config.js, all *guesses*) live in the same two home areas as the #2129 flocks and use the same perches
(`collectPerches` groups are shared) and the same `SmallFlock` rules; `src/corvids.js` (no three.js; `tools/corvidtest.mjs`) adds `corvidCount`
(species x home x month: jackdaws gather in winter and pair off while nesting, crows stay a pair, phones keep only courtyard jackdaws and crows at half
the number) and `CorvidFlock`, which overrides the ground behaviour: jackdaw and crow STRIDE (`walkSpeed` m/s, `stride` legs, body rock per step,
pauses, pecks), the magpie hops and flicks its tail (a short pitch kick of the whole body; there is no separate tail bone). Drawing: `corvidGeometry(kind)`
(gullmodel.js, ~150 triangles each, legs included) on the gull shader, ONE instanced mesh per species (three draws at most, none on phones for the
magpie) with a CLONE of the gull material (same shader source, so no new program) whose `uFade`/`uTime` are the corvids' own: they are shown by
daylight in the area whatever the weather or snow (the gulls and small birds stay gated by rain/snowfall and the cloud whiteout). Cats stalk their ground
birds and chatter at their perched ones through the existing `groundBirds()` / `perchedBirds()`. Calls: `corvidCall(species)` (birdsong.js; jackdaw
"kjack", crow "kraa", magpie chatter) and `corvidRate`, drawn by `BirdSong` from a random corvid within `corvidRange` m through `sfx.birdCall`, so the
shared `VoiceCap(2)` and `BIRD_SONG.indoors` apply. Debug `&nocorvids`. Not done: bestiary entries (`bird:*` has no sparrow entries either), winter
gull/redwing numbers. Browser: `tools/corvids2196browser.cjs`.

## Squirrels and nuts (#1672)

Ten squirrels: three (the big one, the white-tail-tip one, the slim darker one) live in the crowns along Höje å, the river park and the pony
paddock, and roam the whole valley over time (#1716 below); seven more each keep to a home area (#1780 below). `src/squirrelbrain.js` (no three.js, node-testable) holds the per-animal state machine (perch, leap, down, forage, search,
fetch, eat, toTree, flee, up, approach, take) and the `NutField` (at most `SQUIRRELS.maxNuts` acorns/hazelnuts,
expiring and respawning). #1831 reserves eight existing slots for safe pathside pairs near river trees; remaining slots use the
ordinary tree/visitor/heap placement. `src/squirrels.js` draws them (one merged vertex-coloured mesh per squirrel, shared
material, no light or shadow caster; the nut in the mouth is a child shown only while carried) and wires them to the game: trees come
from `treeFeet`/`aoTrees` (patches of `SITE.riverPark` plus `PADDOCK.trees`, so trees added there are used automatically), the nuts are
ordinary `Holdable`s pushed onto main.js `holdables` (flag `isSquirrelNut`, excluded from keep.js), and a crouched (`player.crouched`),
still (< `SQUIRRELS.still` m/s) visitor holding a nut lures squirrels within their personality's `lure` range; the take scores
`SCORE.each.squirrelFeeds` (stats key `squirrelFeeds`) and bursts hearts (`Hearts` from pingping.js). Standing up or moving aborts the approach.
In the snow months (`registerSeasonal`, `SEASON.snowMonths`) nothing is visible, no AI runs and no nuts exist. Cost control: AI every frame
within `simDist`, every `farStep` s up to `farDist`, beyond only the coarse tree-graph step (#1716); `&nosquirrels` disables the module. Config: the `SQUIRRELS` block at the end
of `src/config.js` (all *guess*). Test: `node --test tools/squirrelbraintest.mjs`; browser check `tools/squirrelstest.cjs`. #1686 below.

### Squirrel life: tail, eating, caching season, scanning (#2128)

`src/squirrellife.js` (no three.js) holds pure, deterministic helpers tuned by `SQUIRREL_LIFE` in `src/config.js` (all *guess*):
`seasonLife(month)` (autumn buries most found nuts, summer keeps the old 0.4, winter/March and lighter spring dig up caches they smell and
eat them, everybody now and then stops to `scan`), `tailWave` (seven tail-joint offsets: an S wave, a counter-swing against each hop, the
plume opening in a leap, a tighter curl sitting up and siteWind flutter, bounded by `tail.max`), `scanHead` (still holds with snaps) and
`eatPaws` (forearms folded to the mouth, the nut turned). The brain gets `env.month()` (squirrels.js from `registerSeasonal`), the `scan`
ground state (wire `search`) and eats a found nut from its paws (`hasNut`, off the ground at once). `Squirrels.pose()` resets the life
joints to rest before the mixer, then adds the offsets; everything is derived from the shared pose, so squirrelsync has no new field.
`SQUIRREL_SURFACE.tail` is wider with a ragged `fringe` of hair locks (same vertices; bestiary `modelVersion` 3). #2132's `limb`
climbing state joins the air states with a WIRE entry (below). Tests: `node --test tools/squirrellifetest.mjs`; browser `tools/squirrel2128browser.cjs`.
[Before/after frame sequences](../verification/2128/README.md).

### Squirrels climbing the real trees (#2132)

`src/squirrelclimb.js` (no three.js) turns each tree's world skeleton (treeform.js `treeSkeleton(matrix, bark, { orders: 2 })`, #2131;
squirrels.js matches `treeForms` by position) into a `climbFrame`: the leaning, tapering stem and its main limbs, each carried on by the
second limb that continues it. Points are put `cling` m off the drawn bark: `section` rebuilds a stem's 5-gon / a limb's 3-gon as
foliage.js `trunkGeometry` draws it (stretched by `aspect`, then the instance matrix), so a squirrel sits on the limb the visitor sees, not
the skeleton's round radius. The brain (a tree with `t.cf`) climbs `climbRoute` (a loose spiral, `turns` per m, belly to the bark, nose
up) to a limb and out to a perch `lf` along it, comes down the reverse head first, runs along limbs / round the stem in the new `limb`
state (wire: `up`) and jumps only between branch points at most `hop` m apart: linkTrees makes two framed trees crown neighbours
(`near`) only when `bestHop` finds such a pair (`t.hops[j]`), otherwise they are joined by ground runs; within a crown it hops between
limbs or runs along them (`stay`). Out on a limb squirrels.js adds #2101's `siteWindOffset` (weight `sway` x `swayWeight(lf)`) on the
leader / a solo visitor; the woody limbs themselves do not sway. Trees without a frame keep the old crown-surface perches. Cats
(`prey()` in main.js) still only stalk squirrels within 0.15 m of the ground. Config `SQUIRREL_CLIMB` (*guess*). Tests:
`node --test tools/squirrelclimbtest.mjs` (against the drawn trunk geometry); browser `tools/squirrel2132browser.cjs`.
[Before/after frame sequences](../verification/2132/README.md).

### Continuous squirrel surfaces (#1920)

The shared `squirrelParts` recipe now uses a closed, tapered trunk and face, inset
smaller eyes and one curved, filled tail plume with shallow fur flow, rather than
stacked core/lock volumes. `SQUIRREL_SURFACE` contains the authored shape/density
estimates. All ten palettes, scales and widths, including pale tail tips and the
slim dark animal, use the same near/far topology. The existing 25-bone binding,
five clips, three fallback morphs and sole `Squirrels.pose()` authority remain;
nose, feet, haunch, carried-nut and paw frames are unchanged. The ten squirrel
thumbnail versions are now 2, invalidating disposable images without changing IDs,
discoveries or saved photographs.

Submitted near/far cost is one draw and 3062/1228 triangles per squirrel (historical
#1908: 3382/1396). All ten rig+retained fallback/morph geometry views total 3562800 B
near and 1614000 B far, versus 5844000/2635440 B before. The separately retained
neutral loaded GLB geometry is 132492 B; the binary asset is 147840 B. These are
scoped geometry/resource figures, not total heap or GPU memory. No new texture,
light, material cache, per-frame surface builder or AI/sync change was introduced.
`tools/riggedsquirreltest.mjs` checks all looks, neutral binding and all five clips;
`tools/capture-squirrel-quality.cjs` exercises actual production poses, missing-GLB
fallbacks and all ten actual `BestiaryImages` recipes. Matched images, source
hashes, warm software-renderer timings and limitations are recorded in
[#1920 verification](../verification/1920/README.md).

### Historical anatomical rig correction (#1908)

At #1908 the GLB baked the established rounded `squirrelParts` recipe instead of boxes:
cheeks, muzzle, separate eyes/nose, tufted ears, articulated paws and a continuous
bushy curved tail. `squirrelRigGeometry(spec, far)` keeps the exact vertex colours
and proportions of all ten configured looks, including the pale tail tip and slim
dark animal. It supplies the same skin weights to the offline export and runtime
near/far geometries. The skeleton's complete world matrices precede binding.
All five clips use normalized local rotations; the consumer owns the whole-body
sit/climb pivot and the carried nut remains a separately visible game object.
At that revision near/far stayed at the original 3382/1396 triangles and one material/draw per squirrel;
there was no three-to-one draw-call saving. The GLB was 229824 bytes (old box file
52648 bytes). That restored visual detail rather than establishing a performance gain.
At #1908, `tools/riggedsquirreltest.mjs` checked every rest vertex, all looks against
the then-current recipe, triangle parity and deformed bounds for all five clips. Actual consumer
views and limits: [#1908 verification](../verification/1908/README.md).

### Roaming the valley and a fluffier look (#1716)

Trees: besides the park patches and the paddock, every `treeFeet` trunk within `SQUIRRELS.roam.valley` m of the river centre line and inside
`WALK` (today the park patches already cover the whole river, 236 trees, s 0-526 m). `linkTrees(trees, { path, walkable, crossings })` builds a
tree graph: crown hops (`near`, ≤ `leapRange`), ground runs ≤ `roam.link` m that stay on land (`walkable` sampled every 2 m, #1764: on the same bank too, where
the river bends), one run over each bridge in `crossings` (the timber footbridge and the gc bridge: `via` holds the two bridge ends, the deck leg is
level between them) and Kruskal joins of separate pieces up to `roam.join`; `comp` marks the piece, `s`/`side` the position along / beside the river
(`riverFrame`). `treeRoute` is a plain Dijkstra over `links` (only on a journey start).

Brain: the home range is `roam.range` m either side of a centre that drifts along the river with the **wall clock** (`homeS()`: three slow sine
waves, `roam.periods`/`weights`/`span`, per-animal `phase`), so every client agrees roughly where each squirrel is. A perch ends through `plan()`:
outside the range it follows it (a route through the graph); sometimes (`roam.journey` x activity x boldness) a longer move to a ripe cache, a
favourite tree (most visited) or another tree in the range; otherwise the old hop / ground trip. Journey legs are leaps or `travel` runs. Ground
movement goes in dashes and wary stops (`dashTo`: half sitting up, quick yaw jerks, a tail flick); trunks are climbed in a spiral (`roam.spiral`
turns). A found nut is buried `cache.chance` of the time (`stash` → `bury`) and dug up later (`seek` → `dig` → `eat`); two foraging squirrels
sometimes `chase`. The day (`SQUIRRELS.day`, from `DayCycle.hour` via `Squirrels.update(…, hour)`): busiest round the morning/afternoon peaks,
asleep in the drey (`nest`, hidden in the crown, no lure) from `sleep` to `wake`. Beyond `farDist` the `coarse(dt)` brain runs every `roam.coarse` s:
perch to perch through the graph with the travel time as delay, no animation; a gap over `roam.catchUp` s puts it straight into its range. When a
follower starts simulating again, `resync()` settles each brain on its nearest tree. On the wire the new states map to old ones (`WIRE` in
squirrelsync.js: travel/stash/seek → toTree, bury/dig → eat, chase → flee, nest → perch), so the room's validation is unchanged.

Historical #1716 look (superseded by #1920 above): `squirrelParts` built a head with cheeks, muzzle, nose, eyes with a glint, cone ears with dark hair tufts, fore legs with paws, hind legs with
long feet, a mottled coat (vertex colour noise) and a flat bushy tail (wide core blobs plus 66 soft rounded hair locks lying flat towards the tip, frosted; the tip
colour per animal). Still one merged mesh and draw call per squirrel, with three morph targets (tail flick, head left, head right) driven in
`pose()`; the group's origin sits at the haunch (`HAUNCH`), so sitting up (`rise`) pivots there and the head turns less while sitting. Two geometries: the detailed one (~3.3 k triangles) within `SQUIRRELS.look.near` m, a cheaper one (~1.4 k, before: ~1.9 k for every
distance) beyond. Tests: `tools/squirrelbraintest.mjs` (valley graph, hours of roaming, coarse brain, day/nest, caches, chase, wire states).
Pictures: `docs/verification/1716/`.

### Never through the water (#1764)

The squirrels ran down into Höje å and up the far bank: only the graph's cross-bank runs were tested against the water, so a same-bank run
across a bend, a forage/stash goal on the far bank (only the end point was `walkable`), a run to the nearest trunk or a cache's tree across
the river all went straight through it (measured with the real terrain, park trees and bridges: 2316 of 228 033 ground samples in the water
over four simulated hours, seed 7). Now `clearPath` (exported) tests every straight ground run: the graph's runs (every 2 m), and in the brain
(`clear()`, every 1 m) the forage and stash goals, the found nut, the chase, the trunk `startToTree` picks (the nearest reachable one, else
the nearest reachable anywhere), a cache's tree and its dig-up, and the lure's hand (`lureClear`, cached; a visitor across the river lures
nobody). The last guard is `moveTo`: a step from land into the water (off a bridge deck) is never taken, `blocked()` picks something on land.
Banks change only over the timber footbridge and the gc bridge (the `via` runs) or along a bridge deck that `walkable` sees as ground. A
follower's dead reckoning (squirrelsync.js) waits at the leader's last place rather than glide past the bank. main.js `squirrelWalk` answers
`true` without the terrain lookup farther than the river's half width + `SQUIRRELS.dry` m from its centre line (the wet strip reaches 5.6 m;
the test checks the shortcut changes no answer), which keeps the graph's extra checks to ~30 ms more at the start (desktop node: 59 → 88 ms).
Tests: `node --test tools/squirrelbraintest.mjs` (#1764 cases: the synthetic valley and the real river with zero wet samples and bank
changes only on bridges, a lure across the river, the `moveTo` guard, the follower's glide). Pictures: `docs/verification/1764/`.

### More squirrels in home areas (#1780)

"Hard to find": three squirrels drifting over a 500 m valley were rarely near anybody. Now `SQUIRRELS.animals` has nine (*guess*); the
first three are unchanged, the six newer ones have `home` naming an entry of `SQUIRRELS.areas`: `court` (the courtyard deck's trees south of
Hus L, 30-45 m from the start), `green` (the lawn between Hus A and Hus B), `clock` (the grove on Klockhuset's park side north of the campus
road), `south` (the old trees east of Sankt Lars väg 42, `southTreeFeet`, which now carry `y`/`cy`/`r` from southbackdrop.js), `west` / `east`
(Höje å beyond the two foot bridges). An area's home range is `r` m round its centre `at`, which wanders up to `wander` m on the same
wall-clock waves (`homeS()` returns `{ x, z }` instead of an s along the river; `homeDist`/`inRange`/`rangeTrees`/`homeTree` handle both), so
journeys, favourites and caches still happen but inside the area. An area with `box` is an own grove: `squirrels.js` adds the trees inside
(trunk and a 1 m ring inside the fence, `groveTreeOk`) as tree group `g`; `linkTrees` never links two groups, samples a grove's runs every 0.5 m
against `fences[g]` (`groveFences`: inside the box, `walkable`, and off every road: `roads.js onVehicle` with `roadMargin`, remembered per
half-metre cell because it is costly), and keeps the bridges and the valley's s extent to the valley. A grove squirrel's `walk` is its fence
(runs, foraging, stash, `moveTo` guard, the follower's glide); every brain only uses its own group's trees (`mine`). A nut within 1.5 x `spread`
of a box lies inside it, so none lands in a house or on a road beside a grove. `startTree` picks each squirrel's first tree (by its area's
centre). The road bridge's deck over the river counted as land for `squirrelWalk` (parkGround is the deck), so a squirrel could forage out over
the water and change banks there; near the water `squirrelWalk` now also wants the terrain itself above it (the runs along each bank over the
bridge's land ends still link the east part of the valley). Each look (colours, width, tail tip) builds its geometry once (`geoCache`).
Sharing: an 's' snapshot of nine poses could pass `PLAYERS.maxBytes` (512: the room closes the socket), so `snapshotAnimals` sends only the
animals within `drawDist` of a visitor (`b.ds`, from `Squirrels.update`), nearest first, within `sync.bytes` (480) characters, `null` for
the rest; the room accepts nulls (at least one pose). The chirp's `ref` (3 m) makes it carry about 2.5 x as far. Tests: `squirrelbraintest`
(the real site with the groves and real roads: every squirrel starts in its area and stays there over two hours, zero water / fence samples
over four hours with all nine), `cloudflare/squirrels.test.mjs` (the widest snapshot fits; nulls), `tools/squirrelstest.cjs` (areas in the
real scene). Pictures: `docs/verification/1780/`.

### Predictable river-path nuts (#1831)

The 20-slot field and existing nut size/short8m glints remain unchanged. `src/nutpaths.js` derives four
small pairs from the existing sourced `SITE.riverPark.paths` and squirrel trees. It samples grass1m beyond
the path edge, within14m of a squirrel tree and clear of trunks, then checks a short sampled approach
against actual `farWalls` and ground relief. `main.js` supplies that collision callback. Only valid candidates
near the guessed river-area anchors are selected, deterministically. All tuning is in `SQUIRRELS.pathNuts`.
The first eight ordinary `NutField` slots return to these points when they need a new life; ordinary
respawn waits, birth counters, expiry, winter, take/put and remote ownership stay unchanged. Held and
put-down live nuts are never repositioned. Invalid/absent preferred spots fall back to the original
validated placement. Other slots still use heaps/tree/visitor bias and may add to a pathside group.
No AI/wire changes, new nut slots, geometry, light, texture or distant markers are introduced. The
source-based candidate search runs once at scene construction, not each frame.
[Actual path views, native pickup/feeding, tests and limits](../verification/1831/).
Public#237 excludes nuts/feeding, so this original-only interaction is not transferred.

### More nuts, better visibility and valley squirrel (#1787)

Mobile player feedback: nuts and squirrels were too rare and hard to find outdoors.
Nuts: `SQUIRRELS.maxNuts` raised from 18 to 20, respawn accelerated from `[6, 20]` to `[4, 12]` s,
spread increased to 11 m, visitor bias raised to 75 % within 65 m, and heap chance to 45 %. Nut size
increased from 2.4 to 2.6 for better mobile contrast. Glint ring/beam markers (`markDist` 8 m, `markFade` 4.5 m)
and close nut meshes (`nutNear` 16 m) ensure clear detection without cluttering the distant landscape.
Squirrels: a tenth squirrel, `Parkekorren` (scale 1.08, ground probability 0.72, lure 22 m), was added to
strengthen presence in the river valley and park. Midday activity (`day.midday`) increased from 0.45 to 0.65,
perch times shortened to `[3.5, 8]` s, and ground foraging lengthened to `[16, 36]` s, with higher ground
probabilities across all squirrels so they are seen foraging more frequently during daylight hours.
Tests: `tools/squirrelbraintest.mjs`, `cloudflare/squirrels.test.mjs`, `tools/squirrelstest.cjs`,
`tools/squirrelratetest.cjs`. Pictures: `docs/verification/1787/`.

### More nuts and shared squirrels (#1686)

Diagnosis of "impossible to find a nut": only 6 nuts over the whole river park (a handful of trees each), 4.5 cm and the colour of the
ground, no marker, and the squirrels ate them quickly (sense 6 m, respawn 20-60 s). Now `SQUIRRELS.maxNuts` is 18 (all *guess*), `nutSize`
2.4 (7 cm), respawn 6-20 s, `sense` 4.5; `NutField.spot()` puts 70 % of new nuts under the trees within `nutNearPlayer` (60 m) of a visitor
(`anchors()`: you and the other players' ghosts) and 40 % in a heap (`heap`, `heapRadius`) beside a nut already out. Every nut lying out has
a glint, a flat ring and a thin fading beam (`markGeometry`, ONE `InstancedMesh`, additive, up to `markDist` 6 m, #1742: full within `markFade` 3.5 m and shrinking away to nothing at 6 m, so the park is not lit up from afar);
a nut's own mesh is drawn only within `nutNear` 14 m, so the draw calls stay at the nuts nearby + 1.
#1697: the glint's opacity follows `DayCycle.daylight` (`markStrength`, `markDay`, `markNight`): full by day, gone at night and dusk (no light, no extra draw call).

Sharing (`src/squirrelsync.js` client, `cloudflare/squirrels.js` room relay; message type `{ t: 'sq', k }`, protocol in both file headers):
the room, like the pony paddock (#1644), simulates nothing and stores nothing (memory only, **no KV**, no timers). The players within
`SQUIRRELS.sync.enter` (120 m) of a squirrel send `on` (`off` beyond 160 m); the earliest is the leader and keeps simulating the brains and
the `NutField`; it sends the animals' poses (`s`, every 0.5 s) and the nuts lying out (`n`, on change, at most every 0.4 s, 4 ints per nut).
The others follow: no simulation, they adopt the snapshots and glide (dead reckoning, 8/s); 3 s without a snapshot and they simulate on
their own again. A solo visitor leads with nobody to tell and sends nothing. A take is `t { s, b }` (slot, spawn count): the room arbitrates
(first wins `ok`, a later or stale one gets `no` and its nut leaves the hand), everybody else gets `g`, the leader `t` and keeps the slot
out of play (`slot.held` + `slot.by`). A put-down is `p` (within `sync.reach` of the player), a feeding is the leader's `f` and the others
get `F`: hearts for all, the point and the nut for the feeder only. Other players lure through their ghosts (`hi: 'nut'`, crouched, still;
the new held category in `heldcategory.js`) and only for a nut the room says they hold. If the leader leaves, the next one leads from the
snapshots it has, the room hands it the claims (`L.c`); a player leaving with a nut drops it. The claims include the leader's own nut, which stays in
its hand, and a player may hold several (`heldBy`; #3490). Tests: `node --test cloudflare/squirrels.test.mjs`
(validation, arbitration, hand-over, through the real PlayerRoom) and the two-browser `tools/squirrelsynctest.cjs` (needs `cloudflare/dev.mjs`). `tools/squirrelratetest.cjs` (#1763) measures the leader's messages per type and checks its own state still reaches the follower every ~0.5 s.
Known limits: the squirrels' poses are 2 Hz snapshots (visible smoothing, no per-frame sync); the leader is whoever came first, not the
nearest; ghosts further than the others' `G.max` are not lures.

### Squirrel chirp (#1699)

Taking a nut plays `sfx.chirp(pos, pitch)` (audio.js; synthesised, three short rising sine chirps, `SQUIRRELS.chirp`, all *guess*) from
the squirrel through the ordinary positional/mute path. `Squirrels.chirp` is called beside the hearts burst: in `take` (leader, own or a
remote player's nut) and in `fedBy` (followers, when the shared 'F' is applied), so everyone hears it once and no new traffic exists.
`tools/squirrelstest.cjs` swaps `S.sfx` for a mock and checks both paths. The sound itself is untested by ear.

### Shy squirrels (#1698)

"Still" is now strict: under `SQUIRRELS.still` (0.12 m/s, smoothed over ~0.1 s) for `stillFor` (0.5 s), crouched, with a nut; any movement
ends the lure at once (`Squirrels.trackVisitor`, per visitor id; ghosts use the `vh` speed the ghost already estimates from its position
snapshots, so there is no new traffic or KV write). `Squirrels.cand` (every visitor the leader knows: `v`, `rose`) is also `env.scares` of the brains;
`SquirrelBrain.scared()` frightens a ground/approach/take squirrel when any visitor, local or remote, moves faster than `scareSpeed` or has just
risen from a crouch (`roseFor` s) within `scareReach` x its `shy` range, or is within `touch` m and not a lure holder. `frighten()` runs it up the nearest tree
(`startToTree(true)`) and sets `calmT` = `scareTime` x the animal's `calm`: it perches at least that long and ignores lures meanwhile.
A visitor standing still, even close, no longer scares (the old "standing within `shy`" rule is gone). All *guess*.

## Fish in Höje å (#1752, part of #1751)

Eighteen fish (`RIVER_FISH.count`) swim in the modelled river: roach, perch, bream, pike, trout and the rare eel (`RIVER_FISH.species`,
sizes, colours and weights *guess*). `src/riverfishswim.js` (no three.js, used by the Worker and node tests) makes every fish a **pure function
of (seed, id, born, time)**: `fishSpec(id, born)` picks a species and a home stretch of the centre line (`swimIntervals`: inside
`RIVER_FISH.ends`, outside the road bridge's piers, whose positions it re-derives from `SITE.bridges` exactly like `riverbridge.js pierBoxes`);
`fishAt(f, t)` gives the position (two slow sine waves along, a share of the free half width sideways with blended vertex normals so a bend
does not jump, depth between `bedAt` and `waterAt`, the #1350 fall anchored at the road bridge), heading and the `rise` (one chance per
`rise.every` slot); `ringsAt(f, t)` the rings of the last rise (two per rise, `ring.second` s apart). Time is seconds since `RIVER_FISH.epoch`.
`src/riverfish.js` draws them in two instanced meshes (`river-fish`, `river-fish-rings`; no texture, no light, no shadow, `warmDraw`): the water
is opaque, so a fish under it is a flattened, widened, darkened, half-transparent shape just over the surface (`look`), getting its full height
and colour when it rises so its back breaks the surface; rings are additive flat rings that grow and fade, dimmed at night. Both meshes are
hidden (no draw call) unless the eye is within `drawDist` m of the river centre line, and only fish within that distance are filled in.
From above, each fish fades towards the water colour and loses opacity as it approaches the bed (#2967). A fish at
the surface keeps its contrast. Below the surface the fish keeps its full silhouette and the existing dive fog applies.
`&nofish` disables the module. Sync: see [environment](environment.md#fish-in-höje-å-1752) and `src/riverfishsync.js`; the room
(`cloudflare/riverfish.js`) supplies its clock, the seed and the caught fish, in memory only. Ready for #1753: `RiverFish.near(x, z, r)` lists
the fish within reach, `RiverFish.catchFish(id)` takes one out of the room (arbitrated, reach-checked; it returns as `born + 1` after
`sync.respawn` s), `onCaught(id, ok)` reports the answer. Tests: `node --test cloudflare/riverfish.test.mjs`; browser `tools/riverfishtest.cjs`
(two clients against `cloudflare/dev.mjs`); perfcount view `river`.

Feeding and scaring (#1946) is a local drawing layer over these shared fish (`src/riverfishfeed.js`; a diver also sees the fish at their real
depth): see [environment](environment.md#feeding-the-fish-with-mussels-fish-scared-by-strokes-1946).

Schools, still moments and takes (#2130) are a second local drawing layer (`src/riverfishschool.js`, no three.js; tunables
`RIVER_FISH_SCHOOL`, *guess*). Roach and bream (one group) and perch whose home stretches lie within `homeGap` m in the same swim stretch form a
school under the lowest id (pike, trout and eel stay alone); a member whose own shared place is within `join` m of its leader's takes a slot
beside it and follows the leader's path `lag` s per rank later, so the school turns together. In seeded slots a fish alone or a school stands
still for 6–11 s in the lee of the nearest stone (≥ `minStone`) or lily pad within `reach` m (RiverFlora's `cover`, lilies only while their leaves
are out; `main.js` sets `riverFish.flora`), heads against the current, and ends early once its shared place is `far` m off. Rarer seeded takes
(about one in five minutes per fish or school) dart one fish to the surface and spread three brighter, wider rings there, visible from the road bridge;
the shared rises' rings are moved to where the fish was drawn. Everything is a pure function of the seed, the present fish (id, life), the room
clock and the cover, so clients agree; nothing is sent. `RiverFish.near`, `shown[i].x/y/z`, the room's catch check and the feeding layer keep
the shared places (`shown[i].school` is the drawn offset, at most about 15 m; the harpoon aims at it); a fed or scared fish drops its school
offset while `riverfishfeed.js` has it, and any sudden change is followed at `settle` m/s. Cost: no new draw call, program or texture (the ring
batch holds `count × 5`); about 0.1 ms per `RiverFish.update` near a school in software rendering. Checks: `node --test
tools/riverfishschooltest.mjs`, `tools/riverfishschool2130browser.cjs`; [frame sequences](../verification/2130/README.md).

## Fishing rod, bites and caught fish (#1753, part 2 of #1751)

`src/fishing.js`, tunables `FISHING` (all *guess*). A 2 m rod (`FishingRod`, a Holdable, `isFishingRod`) lies on the north shore flat under the
road bridge deck (`FISHING.home`, beside the north pier pair); it is taken, held, put down on the bank (`outdoorPlace`) and put back like any loose
thing, kept by keep.js `things`, drawn only within `drawDist` m (nothing new at the start) and never a target from the deck above (more than 2.4 m
height apart). It is no weapon. Held, a click / E / the touch button (`useLabel`: Kasta, Veva in, Haka!) casts where the eye's ray meets the river
(`Fishing.aim`: `cast.min`…`max` m, `cast.edge` m off the bank, via `riverProject` / `riverPoint` / `waterAt`); while the line is out or the eye aims at
the water the rod's `noPlace` stops main.js offering "put down", so the click stays the rod's. The float flies on an arc, lands with one additive
ring and bobs; the line is a 12-point `THREE.Line` from the rod tip. A bite is a hazard per second: `wait.rate` x the sum over `RiverFish.near(float,
wait.radius)` of the species' appetite (`FISHING.species[name].bite`) x closeness, never before `wait.min` s. Within `wait.window` s a strike calls
`RiverFish.catchFish(id)` (the room arbitrates; the fish is gone for everybody); a miss makes that fish shy for `wait.shy` s and the float waits on.
No answer within `wait.answer` s: `RiverFishSync.giveUp(id)` (the room's catch rate limit drops a request silently). A catch makes a `CaughtFish`
(Holdable, `isCaughtFish`, name "en abborre, 23 cm", `catchCm(id, born, seed, range)` from `riverfishswim.js`, the same for everybody), lays the rod
on the bank at your feet and puts the fish in the hand. It can be put down outdoors and indoors, has no home (taking something else lays it at your
feet), and keep.js's `fishing` part (`saveState` / `loadState`, at most `FISHING.keep`) restores it in the hand or where it lay. `info` = `{ species,
cm, raw }` is what #1754's cooking will use; its model is the species' own since #1765 (below). The others see the held categories `rod` / `fish` (ghostprops.js, 46 / 42 triangles) and the float
through the player state `fb` = `[x, y, z, bite]` (cloudflare/players.js `cleanFloat`); `Fishing.updateRemote` draws their floats and lines
(from the rod proxy's `ROD_PROXY_TIP`) within `remoteDist` m. While the line is out the players connection stays open (`ghosts.keepConnected`),
since an angler stands still. Tests: `node --test cloudflare/riverfish.test.mjs cloudflare/players.test.mjs src/heldcategory.test.mjs`; browser
`tools/fishingtest.cjs` (two clients); `tools/ghostitemtest.cjs`. Images: [docs/verification/1753](../verification/1753/).

**Rod returns home (#1781).** `Fishing.rodWatch()` (each `update`): a rod that is not held/stowed, lies `placed` more than 1 m from `FISHING.home` and has no line out is "away"; `awaySince` (wall-clock ms from the injectable `Fishing.now`) starts then and resets whenever it is held or home. After `FISHING.respawn` s (240, *guess*) the SAME rod `goHome()`s (never a second one, never while held or the line is out; hidden quest step unaffected). keep.js `fishing` stores `ra` (= `awaySince`); `loadState` (after `things`) sends it home when the gap has passed, otherwise carries the timer on. Local per client (the rod is not synced; the others only see the held category). Test: `tools/fishrespawntest.cjs GAME OUT` (solo, injected clock; images [docs/verification/1781](../verification/1781/)).

## Cooking the catch and the hidden fishing quest (#1754, part 3 of #1751)

`src/fishing.js` `CaughtFish`, tunables `FISHING.cook` / `FISHING.points` (all *guess*). A caught fish not yet bitten into, aimed at either kettle grill
(the courtyard's or L1007's patio kettle: the grill itself or a spot within 0.4 m of its grate) gives main.js's focus `grillCatch` ("lägga fisken på
grillen"), at the pan standing on the hob `fryCatch` ("lägga fisken i stekpannan"); refused while the chicken lies on that grill, or while the pan holds
anything (`pan.occupied` now includes the fish, so fish fingers, eggs and sausages wait too). `intoGrill` / `intoPan` lay it on the grate / in the pan
(a child of the grill's group / the pan's model, posed with `restPose`); it cooks only while the grill burns / the hob is on (`cookTick`, rate per heat
source): raw → cooked at `cook.done` s (golden, renamed "en grillad / stekt abborre, 23 cm", `bump('fishCooked')`) → burnt at `cook.burn` s (charred,
"en bränd …", one `penalize('burnt')`). Taken off, a cooked fish is eaten with a right click / "Ät" in `cook.bites` bites (`bump('fishEaten')`); a raw
one says it needs cooking. The grill's lid stays open over it (`occupied`), and F leaves the pan with a fish where it stands. keep.js's `fishing` record
adds `ck` (cook seconds), `by` (grill / pan), `b` (bites) and `on` (`grill<i>` / `pan`), so a fish cooking is restored on its grill or in its pan.
Each catch counts `stats.fishCaught` (the medal "Fiskelycka", `src/medalcatalog.js`, base 5; Worker counter `fishCaught` in `src/boardcatalog.js`)
and `stats.fishBySpecies` (scored per species like the cat breeds, `FISHING.points`: the ål most).

The hidden quest (`src/fishquest.js`, `stats.fishQuestSteps` = `{ s, t }`): `rod` (the rod taken), `catch`, `cook` (a cooked, not burnt fish taken off
the heat), optional `eat`; steps only count in order and are saved at once. Completing the required ones writes `t`, saves, then pays
`bump('fishQuest')` (`SCORE.first.fishQuest` 150, once; no `again`) with the badge "Hemligt uppdrag klart: Fiskelycka!". Nothing shows before; afterwards
the task list (tasks.js `secretQuests`, set by main.js) shows it on top with its steps. Tests: `node --test src/fishquest.test.mjs
cloudflare/medals.test.mjs cloudflare/boards.test.mjs`; browser `tools/fishcooktest.cjs` (solo). Images: [docs/verification/1754](../verification/1754/).

## Shared six-species fish surfaces (#1922)

`fishsurface.js` now supplies authored mört/abborre/braxen/gädda/öring/ål forms at
separate fixed live/caught densities, using `FISH_SURFACE` art estimates and the
existing `CAUGHT_FISH` dimensions/palettes. Pike have a broad flat beak and rear
fins, bream a deep compressed profile, and eel a continuous slender tail/fin and
blunt head. Caught surfaces have smoother sections, skin-bound smaller eyes,
cambered fins and the established species markings. Original length data, nose
plane, hand pose, surface anchors, raw/cooked species IDs and all cooking rules
remain; contact lift continues through the ordinary `restPose` path.

The live object remains one `InstancedMesh` and one material; **it submits two
transparent DoubleSide passes**, as before. It contains 411 triangles per filled
fish (822 submitted), versus the historical 433 (866 submitted). Rings are the
unchanged separate batch. Five quantized target attributes pack position XYZ and
two oct-normal bytes; base position/normal plus colour and instancing use 14
active attribute slots (measured MAX_VERTEX_ATTRIBS 16, highest location 15).
Temporary source surfaces are dropped after packing. `RiverFish.update()` keeps
all fishAt/rise/murk/opacity/distance rules and drives one bounded visual phase
from its existing clock; there is no new mixer or per-frame surface build.
Matching neutral GLB position/index views are shared; missing/older GLB uses all
six source forms. The asset's five bones/two clips are inspection data, not live
per-fish animation or eighteen skinning/mixer systems.

Caught/binder species cache one geometry each, 743/743/743/847/879/743 triangles
and one draw. Their six thumbnail versions are now 2; stable IDs, discoveries and
photographs are preserved. Shared world drops already carry species metadata and
use these same CaughtFish forms. The remote **held category proxy remains generic** because the existing player
protocol says only `hi=fish`, with no species field. Its old sphere/cone is now
a 161-triangle neutral shared-recipe fish (5,754 B cached geometry, one draw),
using the exact old hanging envelope/hand frame. No protocol expansion is included. Shark uses its unchanged legacy
custom-spec recipe and asset.

The conservative live raw budget was 25860 B; final geometry+18 instance data is
19539 B. All six caught caches total 135540 B within 164424 B. The GLB is 44576 B,
with loaded neutral views counted separately and shared attributes deduplicated.
Actual production-water pixels, twelve natural up/down states, six held species,
raw/cooked/contact views and both binder sizes were checked; source hashes and
bounded software timings: [#1922 verification](../verification/1922/README.md).

## Historical caught-fish look (#1765)

`src/caughtfish.js` builds a caught fish's model per RIVER_FISH species from `CAUGHT_FISH` (config.js, all *guess* after general pictures):
`caughtFishGeometry(name)` is cached and shared by every fish of that species (never dispose it), in units of the fish's length (nose at
z = +0.5), so CaughtFish scales it by the caught length alone. The body is a loft of elliptical sections from the caudal peduncle to the nose
(`depth`, `width`, `peak`, `ped`, `top`, the `nose` taper exponents: the pike's flat beak), with a section at each perch bar and at the gill
line; fins are flat polygons (forked / rounded tail, dorsal, the perch's spiny dorsal, adipose, anal, pectoral and pelvic pairs, the eel's long
fin); eyes and spots are small discs on the skin. Everything is vertex colour: no texture, one draw call, 409–547 triangles per species. The
material is double-sided (the fins are single polygons) and white when raw; cooking (#1754 `paint`) tints it towards `FISHING.cook.golden` /
`char`, divided by the species' mean skin luminance (`geometry.userData.lum`) and scaled by `cook.skin`, so every species browns alike with its
pattern faintly showing. The river fish keep the cheap `fishGeometry()`; the `fish` ghost proxy is unchanged. Tests: `node tools/caughtfishtest.mjs`
(triangle budget, one shared geometry, finite data, distinct shapes); browser `tools/fishingtest.cjs`, `tools/fishcooktest.cjs`. Images:
[docs/verification/1765](../verification/1765/).

## The rare shark in Höje å (#1769)

About once a week (`SHARK.schedule`: one window of 10–20 min per week of the room's fish clock, placed pseudo-randomly in its week from the
seed and the week's number, all *guess*) a large shark's fin cuts the surface of Höje å. `src/sharkswim.js` (no three.js; the Worker and node
tests use it) makes it a pure function like the fish: `sharkWindow(k)` / `sharkNow(t)` / `nextSharkWindow(t)`, `sharkAt(w, t)` (back and forth
along up to `span` m of one of the fish's swim stretches, so clear of the road bridge's piers, a little sideways, at the surface; `show` lets it
rise at the start and sink at the end), `sharkPhase(record, ms)` ('body' for `SHARK.body` s, 'bones' for `SHARK.bones` s, then null) and
`cleanSharkRecord`. `src/shark.js` now uses the authored `sharksurface.js` / `SHARK.surface`
recipe (#1926): a tapered shark head, underside mouth, five gills, swept paired fins
and asymmetric tail. The landed/binder body is 852 triangles and deliberately
lacks the removed first dorsal. The fin is 66 triangles, smoothly swept, in the
same height/hand frame. The existing shadow shares the body's geometry, flattened
in its original centre/heading/material; wake, rings and phase authority remain.
The actual swim phase submits five shark passes (the transparent DoubleSide wake
already uses two), not four inferred from object count. Body/skeleton/held phases
remain one call. The 660-triangle skeleton is unchanged. Absence or far distance
builds no shark meshes; the existing one-hour body/day skeleton schedule remains.
`RiverFish` owns it (`riverFish.shark`, updated in `RiverFish.update`). The shark's
thumbnail version is 2; ID/number 57 and saved photos remain stable.
[Matched images, all retained views, submitted costs and limits](../verification/1926/README.md).


Fishing (#1753): `Fishing.appetite` adds the shark (`shark.near`, id −1) with appetite `SHARK.bite`; its bite must be struck within
`strike.window` s and tears loose with chance `strike.slip` before the room is asked ("Något stort slet sig loss!"). A strike calls
`RiverFishSync.catchShark(p, yaw)` with the landing spot (`dropSpot(1.7)`); the room answers `sok` / `sno`. Caught: `landShark` lays the rod
down and puts `SharkFin` ("hajfenan", a Holdable with no home, at most `keepFins`) in the hand; keep.js's `fishing` record gets `fins` (`h`, or
`p` / `q`). The others see it as held category `sharkfin` (ghostprops.js shared-profile proxy, 66 triangles/one draw, exact legacy hand envelope). main.js `onSharkCatch` pays `bump('sharkFin')`
once (`SCORE.first.sharkFin` 400 with its badge); nothing about the shark is listed beforehand.

Sync (`src/riverfishsync.js`, `cloudflare/riverfish.js`, protocol in that file): 'L' carries `sh` (the room's live catch record) and `sk: 1`
when the room runs the test schedule; 'S' { sh } tells everybody near about a catch; 'sc' { p, r } asks for it. The room accepts one catch per
window, from a player within `SHARK.reach` m of the shark, landing within `land` m of that player, and shares the fish catch's rate limit. The
record (`{ w, at, p, r }`) is the one thing the players room keeps for the river in its own Durable Object storage (key `shark`, see
[storage](storage.md#the-sharks-catch-record-1769)), so it outlives hibernation for the skeleton's day. Solo / offline the catch is local and kept
in `localStorage` `lunden.shark`. Test: `&shark=now` (client) or `LUNDEN_SHARK_TEST=1 node cloudflare/dev.mjs` (the room; the clients follow its
`sk`) open a window for the whole of every `SHARK.test.period`; push `riverFish.sync.offset` forward to see the phases. Tests: `node --test
cloudflare/shark.test.mjs` (schedule, path, arbitration, phases, hibernation, solo, through the Worker); browser `tools/sharktest.cjs` (two
clients). Images: [docs/verification/1769](../verification/1769/).

### The harpoon gun (#1953)

A harpoon gun (`src/harpoon.js`, [interactions](interactions.md)) lies in a cushion box on the south shore of the river's downstream end. Its
spear, on a line, catches **only fish**: every other creature and player is simply not a target.

- A river fish it meets is asked for like a hooked one (`Fishing.spear(pick, done)` → `RiverFish.catchFish`, the room decides; solo at once).
  `Fishing.caught` hands the verdict to the spear's request first (`speared`), so the rod's own pending catch is untouched. The fish rides
  back on the spear; when the spear is in the gun again `Fishing.landSpeared` adds the `CaughtFish` (size from `catchCm`, as a hooked fish)
  **lying** at `spearSpot`: at the visitor's feet on land, or for a swimmer on the nearest dry bank spot on their side (searched up to
  `HARPOON.bank` m from the channel). The gun stays in the hand; `onCatch` runs as for the rod (statistics, bestiary, fish quest). A refused or
  unanswered request (`HARPOON.verdict` s, `giveUpSpear`) is "Fisken slet sig från harpunen".
- The shared weekly shark (#1769) within `HARPOON.hit.shark` m of its fin: `Fishing.spear({ shark: true })` → `RiverFishSync.catchShark` with
  `spearSpot` as the carcass's place; accepted, `landSpearedShark` lays the fin there and runs `onSharkCatch`.
- The shark that attacks a swimmer (#1947) is local and has no record: `SharkHunt.harpooned()` ends the attack (it sinks, the usual
  `again` pause) and `landSpearedShark` gives its fin; no carcass.

Checked by `tools/harpoontest.cjs` (fish from the bank and under water, the attacking shark); the weekly shark's path and a room's refusal
are not covered by a browser test.

### The shark bites swimmers (#1947)

Swimming in Höje å ([#1943](environment.md#swimming-in-höje-å-1943)) carries a small risk. `src/sharkattack.js` (pure, no three.js;
`node --test src/sharkattack.test.mjs`) is the state machine `attackStep(st, w)`: while the visitor swims there is a chance per second
(`SHARK.attack.perMinute` 0.12 = about one attack per 8 min in the water, none in the first `calm` 20 s of a swim nor for `again` 120 s after
one) that a shark surfaces `speed x warn` (2.5 m/s x 8 s = 20 m) up or down the river and makes for the swimmer at `speed`, round bends along
the channel, never over a bank; its fin within `bite` (1.4 m) of a swimmer bites. On land the visitor is safe: the shark goes to where they left
the water, waits `linger` s (it bites if they come back in) and sinks (`sink`). All of `SHARK.attack` is *guess*, tuned by feel.
`src/sharkhunt.js` (`SharkHunt`, main.js `sharkHunt`, updated right after `player.update`) gives the rules the real river (`riverAt`,
`swimWater`, a spawn point on the centre line by chainage), and hands the attacking shark to `Shark.hunter`: `Shark.update` draws it with the
#1769 fin, shadow and wake (`Shark.place`; no rings, no mesh / material / light of its own, built on the first attack). "In the water" is
`player.swim` without `swim.exit` (so #1944's dive counts and a swimmer being helped up a bank is already safe). The attacking shark is
**local**: nothing travels and other players do not see it. The **shared weekly shark** bites too: a swimmer within `SHARK.attack.shared`
(3 m) of its fin (`shark.near`) is bitten at once, and while its window is open no local shark turns up.

The bite is a death through the existing fatal-fall path: main.js `onBite` plays `sfx.splash` + `sfx.chew`, calls `fall.hurt(0, true, cause)`
(`Fall.hurt`'s new `cause` = { html, sound, onWake }: the same red → black cover with "Hajen bet dig …", `sfx.ouch`, the eye pulled under from
the surface instead of the fall's jolt, no fall deduction, then `wake` → `respawnOutdoors` and the `onWake` hooks as after a fatal fall, so held
items, jetpack and binoculars behave as there) and asks for the lives with `combat.fall(FALL.maxReport, FALL.maxReport)`, the existing
fatal-damage request (the room's when online, else the offline holder's): every life gone, full again, `combat.deaths` counted; no protocol
change. Badges: "🦈 En haj! Simma i land!" (it surfaced), "Hajen gav upp – du klarade dig" (escaped), "🦈 Hajen tog dig – du lever igen"
(awake). #1949's drowning uses the same path ([Air while diving](environment.md#air-while-diving-1949)). Fishing for the shark (#1769) is unchanged. Debug: `&shark=attack` uses `SHARK.attack.test` (an attack about 2 s into every swim;
`&shark=now` still opens the shared shark's window). Browser check `tools/sharkattacktest.cjs` (warning, escape to the bank, bite, wake at a
free outdoor spot with all lives, the shared shark's bite, its unchanged drawing); images in [docs/verification/1947](../verification/1947/).


## Ducks by the river (#1815)

The original fixed-reach description below is historical; #1839 expands the habitat and adds mixed pairs as documented in the following section.

`duckbrain.js` owns a four-duck local flock's pure walking/swimming, food approach, eating pause,
distance-driven waddle phase and seeded occasional quacks. `ducks.js` draws one shared 640-triangle,
vertex-coloured model per duck, with no lights, shadow casters or material textures. The guessed home
reach is centred near (-160, 207), west of the timber bridge ramps. Shore goals are on the northern
bank, clear of the paddock fence. Existing river shape, terrain, water and shore levels are unchanged.
Surface contact uses the actual supplied park ground and `waterYAt`; 3D stride length slows the duck
on steep banks. The fixed reach avoids bridge decks and valley walls. AI sleeps beyond 65 m or
underground; meshes are hidden beyond 100 m. A shared three-second cooldown bounds positional
`audio.js` quacks, which follow the ordinary AudioContext and global mute path.

E / the touch action button on a duck feeds **one existing bread bite**, not a spawned item. A normal
Life bread bag is opened and dispenses a held `breadSlice` (one unit, four bites). `heldBread` validates
the authoritative live Items instance, physical hand, plain bread and idle action runner. `feedBread`
uses `Items.consume(amount / bites)`, preserving view/save notifications; the last bite removes the
instance through Items. Feeding has reach/height checks and a chewing cooldown. Bags, topped bread,
stowed/stale hands and a reserved Life action cannot feed a duck. Player eating/health is unchanged;
#1827 adds the successful-feed counter and capped reward described below. The flock is local gameplay, without a new multiplayer protocol or
public-project transfer. Checks and images: [#1815 verification](verification.md#river-ducks-1815).

When a steep bank blocks a step (#2941), the duck tries diagonal and sideways steps subject to the same stride and
habitat bounds. A blocked follower can therefore reach its waiting mate. A duck with a wandering goal picks a new one
if all directions fail. The Unreal day export uses the same movement logic.

Duck habitat, model dimensions, movement and feeding tuning are centralized in `DUCKS` in `src/config.js`; `duckbrain.js` reexports the same object. Native keyboard/touch integration was rerun after this mechanical relocation (#1815).

## Duck feeding rewards (#1827)

`Ducks.onFeed` fires once, only after `feedBread` successfully consumes an existing held Life bread bite.
`main.js` maps that to `bump('duckFeeds')`; the full counter drives the Ankmamma medal and accepted board lists.
The source remains the kitchen pantry's ordinary bread bag, with four finite bites per dispensed slice.
No new bread source, reach, cooldown or portion rule is introduced. The 6-point reward, 120 direct points
per local day and medal base50 are gameplay guesses; the existing independent medal-level bonuses remain.
`duckscore.js` persists a separate score/day ledger in the statistics so the full medal count cannot bypass
the daily cap through generic `SCORE.each` multiplication. Counters and medal progress continue after the cap.
The Worker's board counter ceiling is100/minute (four ducks with2.4s cooldown, before bread/approach time).
[Actual kitchen bread, native feeding and medal-progress evidence](../verification/1827/). Gameplay remains original-only.

## Duck pairs and river range (#1839)

The count remains four with the same2.4 s per-duck feeding cooldown (at most100 feeds/min, so Worker counter limits stay unchanged). Two females have seeded mottled brown vertex colours, dark eye stripes and brown/orange bills; both sexes have blue wing patches. Male and female geometry have identical640-triangle topology, one shared material and one mesh per bird. No added draw, light, texture or shadow caster.

`DuckFlock` seed-selects stable mixed pairs. The female leads and waits if her mate falls behind; the male follows at about1 m. Every320 s a95 s loose grouping interval lets the second pair approach the first; groups dissolve back into pair territories. These timings/distances are `DUCKS.social` guesses. Brains sleep as a pair whenever either partner is outside65 m; all bodies hide outside100 m or underground. Quacks retain bounded seeded delays and the shared audio cooldown.

`duckHabitat` follows actual `riverPath` chainage rather than a straight home tangent. Four resting offsets0/24/48/72 m downstream of the familiar(-160,207) place are guesses. Pair0 retains the0/24 m territory; pair1 starts at48 m and ranges over24/48/72 m. Short curve waypoints and per-step validity enforce the bounded water/low northern shore corridor, road/bridge exclusion and a1.65 m height ceiling above local `waterYAt`; no valley-side or road crossing. The Ducks callback in main uses `renderedTerrainY` directly because the analytic-max park callback can float above drawn bank triangles. Outdoor cats also use drawn park triangles south of the courtyard boundary since #1840; other existing callbacks remain unchanged.

Bread lure, real finite Life portions, native E, `onFeed`, daily score cap and Ankmamma remain unchanged. Food temporarily overrides following only within the bounded habitat/reach/height. Local-only behavior, no wildlife synchronization. [Source-bound tests, actual terrain rays, two river reaches, feeding and images](../verification/1839/README.md).

## Larger outdoor-cat territories (#1840; main schedule superseded by #1844)

The earlier #1840 implementation used explicit larger, locally validated patrol loops; #1844 below supersedes their main schedule. Sotis covers the courtyard, lazy Kanel keeps a smaller courtyard loop, playful Findus ranges furthest through the park and shy Smulan overlaps its quieter interior. Per-cat `route`, `rest` and `vary` guesses remain in `OUTDOOR_CATS`; zero rests mark navigation bends. Each wall-clock lap hashes clockwise/anticlockwise; both start/end at the same point with identical period/rest budget. `routePlan` precomputes bounded time tables, and `catAt` selects a leg in O(1), without pathfinding or random state per frame. `OutdoorCatBrain` resolves stop/outing anchors and caches against the selected direction. All original personality/outing, fish, promotion and pet behavior remains.

Over24 h, both hull and box envelopes exceed4× their source baseline for every cat (measured8.69–19.86× hull,9.17–15.75× box). Loops take9–19 minutes; Kanel's30 m width respects the available courtyard while Findus spans110 m. All route segments were checked against actual scene solids/walls, source roads/buildings, dry ground and height changes. OutdoorCats uses rendered park triangles south of `OUTDOOR.z1`, retaining the garage/courtyard floor callback north of it. Desktop32 m / phone18 m / puppet7 m and models/draw budget are unchanged. [Source composition, raw measurements, interactions and inspected clock/overview images](../verification/1840/README.md).


## Goal-driven outdoor-cat exploration (#1844)

The four existing cats opt into `OUTDOOR_CATS.exploration`. `catexploration.js` chooses goals using novelty, gradually discovered range, hashed identity/day/decision and existing social/play/lazy/shy/curious traits. A small, source-validated affordance graph (`cataffordances.js`) provides reusable connections rather than a mandatory polygon loop. All-pairs paths are prepared once; per-cat/day planning has a fixed goal/evaluation bound, a bounded cache, and binary pose lookup. Fewer decisions and longer rests distinguish lazy cats. Remaining rest is distributed through the day rather than leaving every cat at home all afternoon. Daily endpoints meet at home; ordinary local encounters pause that cat's own schedule and resume it without chasing a distant moving target. Reloads/other visitors use the shared wall-clock plan; local interactions remain local as before.

Ground contacts use the existing garage courtyard deck, drawn terrain triangles, the northern feathered skirt and the Nordic parking quad, through `createCatGround` in `cathabitat.js`. The latter two samplers reproduce existing surfaces; architecture and player WALK bounds are unchanged. Mapped footprints still exclude local outings beyond the player's collision buckets. One explicit reversible climb reaches Hus A's existing entrance roof beside its brick pillar. `catclimb.js` aligns existing paw bounds to the measured brick plane and keeps the full/LOD hull outside it, without new geometry or draws. Stable elevated surfaces retain local feeding/promotion/petting/carry support; a cat carried off an unreachable surface uses the existing fade/return lifecycle. Social states can pause/return through the same interface without resetting discovery (the separate social encounter/effect work is #1845).

The old `route`/`rest` entries remain for legacy fallback, small outing tests and tree relevance; they no longer prescribe the four named cats' main schedule. No new meshes, lights, sync, storage or services. Desktop32m / phone18m / puppet7m remain. [Source-derived checks, actual travel, inspected images and limitations](../verification/1844/README.md).

### Outdoor cat nose greetings (#1845)

`src/catnuzzle.js` is a bounded local social override for one pair of available ground cats in the same zone, within the existing animated-puppet distance and the camera image. A periodic probability weighted by sociability starts a short clear-ground approach; rotation precedes movement, then contact settles before a gentle head rub. `OUTDOOR_CATS.nuzzle` centralises timing/metre/effect guesses (3 s scan, 150 s per-cat cooldown, 5 m reach). It creates no score, medal, storage, target or sync traffic. Bound/promoted, feeding, elevated/climbing, sleeping, weather-hidden, far or visitor-occupied cats are excluded. Feeding may take over an active social cat. Lost visibility, blocked ground or occupation releases the partner without overwriting the busy actor's state.

The agreed #1844 brain boundary is `set('social')` to freeze its exploration clock and `set('home')` to return to its frozen anchor before resuming; no social code edits the brain's exploration/affordance state. `OutdoorCats` applies the small pose override after the normal brain tick and before drawing. `src/catnuzzlepose.js` measures the actual standing nose from `cat.js`'s named existing nose mesh, including breed/head/leg scale, and aligns the two nose surfaces while the torsos stay on opposite sides. Only the head moves for the rub; feet remain supported.

One lazily-created reusable `Hearts` from pingping.js emits five short particles at contact, with no new lights and one visible Points draw (zero extra triangles). The ordinary desktop/phone draw and puppet distances remain unchanged. Tests: `node --test tools/catnuzzletest.mjs`; optional `CAT_BRAIN_SOURCE` checks the exact composed #1844 brain. `tools/catnuzzlebrowser.cjs` records the actual scheduled meeting, model contact, return and draw delta. [Saved evidence and source composition](../verification/1845/README.md).

### More outdoor cats (#1882)

Eight more cats (12 in all) make cats easy to find outdoors. Each has its own area, an existing `cat.js` breed/coat form not used
outdoors before, a personality reusing the four `kind`s with its own trait mix, and a direction-varied #1840 loop (`route`/`rest`/`vary`,
no `explore`) that is a pure function of the wall clock:

| Cat | Form | Zone (`zone`) | Kind |
|---|---|---|---|
| Greta | brittiskt korthår, blå | gräsmattan mellan husen (Hus A/B) | lazy |
| Misan | siames | klocktornsparken (grove north of the campus road) | social |
| Musse | huskatt, grå | skolgårdarna (Montessori yard) | shy |
| Tiger | maine coon, brunrandig | hästhagen (east of the paddock fence, south bank) | playful |
| Snöboll | norsk skogkatt, vit | ån västerut (north bank) | shy |
| Ludde | norsk skogkatt, svartvit | ån österut (north bank before the bend) | playful |
| Molly | perser, gräddvit (rare) | söder om ån (old trees between the hospital roads) | lazy |
| Pelle | huskatt, svartvit | södra åstranden (meadows south of the river) | social |

Anchors, names, rests and phases are *guess*. `tools/catrange1882browser.cjs` planned the loops on the actual scene with #1840's rules
(drawn cat ground, dry, off roads and vehicle ways, outside solids/walls/player obstacles/mapped buildings, ≤0.31 m height step per 0.25 m) and keeps
them outside the pony paddock (its OSM field plus 3 m); it captured a 1 m local site per cat (`docs/verification/1882/site.json`).
`src/outdoorcatroute.test.mjs` checks every 0.25 m of the new loops against that site, closed/deterministic laps in both directions
and coverage: over a sampled day, a cat is within 60 m at least half the time at ten of twelve usual outdoor places (test floor: nine,
*guess*), against two before. Every cat now has `roams`, a short Swedish phrase. `registerCats` (bestiarymetadata.js) names each outdoor cat
and its zone in the adult form's `where` and first fact; ids, numbers, chains and `modelVersion` are unchanged, so saved collections
keep their numbers and progress. Meeting, petting, carrying, raw-fish feeding, snow-day outings and medal counters are the existing
per-cat paths. The new cats are alone in their zones, so #1845 nose greetings stay between Sotis/Kanel and Findus/Smulan.
Budget: `drawDist`/`drawDistPhone`/`near` unchanged; an animated near cat adds about 24 draw calls as before, a far one one merged call (measured +1), none beyond the draw distance. [Evidence](../verification/1882/README.md).

### Award: find all outdoor cats (#1885)

The medal **Kattspårare** (`outdoorcats`) rewards finding every named outdoor cat. `OutdoorCats` calls `onSeen(name)` once per approach when a
cat is drawn as the full puppet (within `near`), faded in (`alpha > 0.5`) and inside the camera frustum (`socialVisible`), or when it
becomes the ordinary cat (`promote`); `c.huntSeen` re-arms only once the cat is beyond `near` (or not drawn) again, so the cat that ends a
round is not at once the first of the next, and looking away and back does not count it again. `main.js` forwards it to `stats.js foundOutdoorCat`, which uses the pure
`src/outdoorcathunt.js`: a name already found this round (or not in `OUTDOOR_CATS.cats`) shows nothing; a
new one is saved at once and shows the badge "🐈 N av X utekatter hittade". The last one finishes the round (`outdoorCatRounds` + 1,
found list emptied) and shows "🎉 Alla X utekatter hittade! Nivå N+1 börjar" (after `MAX_LEVEL`: "Omgång N+1"). X is always the current
`OUTDOOR_CATS.cats`, so a cat added later joins the round in progress while counted rounds, and so levels, stay. Levels and the bonus are
the medal system's ([interactions.md](interactions.md#find-all-outdoor-cats-1885)). Test: `node --test src/outdoorcathunt.test.mjs`;
browser `tools/outdoorcathuntbrowser.cjs` ([evidence](../verification/1885/)).

## Duck mate greetings (#1846)

`src/duckkiss.js` lends one existing mixed pair a short local pose/approach pause; it never changes pair id, mate id, home, goal, normal mode or random seed. Only available nearby birds inside the camera image on the same nearly level water/land surface can start, outside a flock-grouping interval. `DUCKS.kiss` contains explicit guesses: 10 s scan, 12% chance, 180 s per-pair-member cooldown, 12 m visual reach and five reusable Hearts at scale 2.5. The ordinary 65 m brain / 100 m body distance rules are not extended.

The female first moves a little forward if turning space is needed; both turn toward their mate, approach the actual merged model's bill fronts and pause for contact. `duckBill` measures the existing vertex positions, including the low-poly front's vertical interval, rather than treating a guessed sphere radius as the model tip. A brief withdrawal creates room before restoring their previous headings and ordinary female-led following. Position follows the existing habitat surface throughout; bob/waddle is damped during the greeting to keep contact steady. Normal walk/swim animation resumes unchanged afterwards.

Ducks pauses only those two brains through the existing flock active-pair gate. Food lures, feeding/eating cooldown, lost view, hidden state, invalid surface or timeout release both immediately; successful real feeding still consumes one normal finite bread bite and fires its unchanged `onFeed` once. No social score, medal, new sound, interaction button, storage or network call is created. A single lazy Hearts pool expires or hides on abort, adding one visible Points draw with five particles, zero triangles/lights.

Checks: `tools/duckkisstest.mjs` (stable mates/timing/return/abort and actual model bill/body spacing), existing `tools/ducktest.mjs` / `tools/duckrewardtest.mjs` for unchanged finite bread/rewards, and one `tools/duckkissbrowser.cjs` scene for a natural seeded-flock encounter, measured contact, return and effect delta. [Inspected images and exact source](../verification/1846/README.md).

## Djurpärmen registry and discoveries (#1848)

Animal/figure source modules now self-register stable numbered forms with facts, rarity, ID-chain and lazy production-model recipe. The current 65-entry source inventory is documented in [verification/1848](../verification/1848/README.md); UI has no parallel species list. Outdoor/proxy cats share actual breed/coat/age IDs; ghostcat is a held-cat proxy, not a new species. Live/caught fish share IDs. New forms append unused numbers and bump modelVersion when their recipe changes.

A 0.75 s observer considers actual visible near instances, including shader-driven birds, and at most two occlusion checks. It only records seen. Genuine local interaction paths record found/actions without changing existing scoring/caps/food/catch validation. Mås and the two ambient chase butterflies are explicitly sighting-only. Cats retain their old score/first-find semantics; the new registry adds no bonus. Tabletop binder replaces the old breed-pocket/rotation UI; personal historical stores remain untouched.

### Shared food objects (#1855)

CaughtFish uses `SharedFish` for authoritative stable-ID pickup/drop/consume; foreign world views cannot independently feed cats, and transfer never calls onCatch. Existing cooking/eating/cat callbacks run for the confirmed custodian, final consumption after durable ACK. Natural nut spawning/animal snapshots remain near-gated; explicit three-dimensional nut drops use the room's bounded persistent list. They are excluded from autonomous ground foraging (including a pending fetch/eat), but ordinary hand-feeding uses the original actual feeder callback after committed F. [Implementation, limits and checked table contacts](../verification/1855/README.md).

### Rounded rigged mallards (#1909)

The GLB export now uses the established `duckModel` form and anatomical vertex colours,
with folded wings, a white drake collar, smaller eyes, short legs and a tapered low tail.
`duckRigGeometry` preserves the original bill coordinates; idle leaves them still for
DuckKiss. Runtime selects the correct male/female geometry rather than a generic atlas.
The correctly world-bound14-joint rig has idle/swim/waddle/flap/eat clips. One draw/bird,
960/896 male/female triangles; this restores visual quality without claiming a saving.
[Checks, whole-model and actual consumer views](../verification/1909/README.md).

### Mallard surface refinement (#1921)

`duckModel` now lofts central `DUCK_SURFACE` profiles for an elongated body,
tapered head/bill, neck seated in the breast, low folded wings/tail and webbed feet.
Male/female plumage remains vertex colour, with a collar, eye stripe, subdued
feather variation and blue wing patch. The same indexed surface recipe serves
live rigged geometry, fallback and collection thumbnails (modelVersion 2).
Bill z/y/half-height remain exactly unchanged. Existing rig/clips/brain/rewards
are retained. One draw/bird, 1,312 triangles; four actual loaded birds submit
5,248 triangles. Full retained raw geometry, including the decoded unused GLB
template, increases 206,016→224,328 bytes; download falls 62,808→60,324 bytes.
These remain stylised mallards, with visible part joins and broad colour patches.
[Matched views, costs and limitations](../verification/1921/README.md).

### Mallard body language and V wake (#2126)

`src/duckmotion.js` is a pure, seeded layer over `DuckBrain`. Swimming birds get a small forward surge, roll and
neck/head bob tied to the existing stroke phase. Every 7–21 s a resting behaviour may start: dabbling (water only; the
model tips about a waterline pivot so the bill goes under and the tail up), preening (neck turned back, nibbling) or a
short shake. These set `brain.hold`, which pauses wandering but never a bread lure; eating, a lure or a DuckKiss
cancels them and a kissing bird keeps an exact neutral pose. A player running at a duck (within 2.6 m, over 2.2 m/s
toward it, no bread) starts a 2–2.6 s take-off: lift to 0.75 m with the existing `flap` clip, 25 s cooldown. Each bird
has its own seed stream, so goals/quacks, feeding, rewards and sync are unchanged and no network field is added.
Rigged poses are added to the mixer result after resetting the touched bones to rest; the procedural fallback gets the
body-level pitch/roll/lift. A faint V wake (Kelvin half-angle, fading ribbons with travelling ripple alpha) follows
real swim speed only, never still/ashore/airborne birds, and is clipped where the drawn bank rises above the water
(mask refreshed every 0.2 s). All four wakes share one transparent DoubleSide Lambert batch (112 vertices, 96
triangles), hidden when no bird leaves a wake; #2082's water surface is untouched. Cost: one extra draw while any
wake shows, one extra program, zero textures. Tunables: `DUCK_MOTION` in `src/config.js` (*guess*). Checks:
`tools/duckmotiontest.mjs`, `tools/duckmotion2126browser.cjs`; [frame sequence](../verification/2126/README.md).

### Mallard calls and shore sleep (#2202)

`ducklife.js` supplies a smooth fixed local-hour night weight (settle 18–20, wake 05–07; artistic guesses, not a seasonal
sunrise model), a four-note fading female quack, a shorter/lower drake rasp and a tucked-neck sleeping pose. `main.js` passes
`day.hour` to `Ducks`; `DuckFlock` sends each stable pair to two cached dry-bank points within its original territory at dusk.
The normal habitat waypoints/slope checks get it there; no teleport, new brain range, mesh, light or render pass. At arrival
wandering stops and the existing rig's idle mix receives additive neck/head offsets and a slight low breathing body. The
procedural asset-failure fallback retains its whole-body rest but has no neck bones to tuck. Morning resumes existing goals.
Nearby valid bread, eating and a rushing visitor wake the pair; take-off holds it awake for 15 seconds. Kisses cannot start
while roosting and their exact neutral bill pose, feeding/rewards, pair ids, distance freeze and network protocol are retained.
The original quack clock runs at eight percent at full night and sleeping birds emit no ambient quack; a feeding response
still calls. `sfx.quack(pos, female)` and `sfx.duckWings(pos, water)` share a two-slot VoiceCap; the existing take-off/landing
transitions emit one short whistle/wing-beat phrase, with splash noise only over water. All use the existing positional/mute
and room-acoustics path; sounds are synthesised approximations, no new files. `DUCK_LIFE` holds explicit guesses.
Checks: `tools/ducklifetest.mjs`, original duck/motion/pair/kiss/reward checks, and `tools/ducklife2202browser.cjs` in the real
app. [Own views, exact setup and limits](../verification/2202/README.md).

### Historical fish export quality correction (#1911)

`riverfishmodel.js` supplies the same finned, eyed neutral geometry to the unit-sized
static/skinned GLB and the fallback; instance species dimensions are applied once.
At #1911 river fish still used one generic underwater batch; #1922 above supersedes it. The detailed per-species caught and
bestiary models remain the existing `caughtFishGeometry`, not a claimed full migration.
Shark export uses the existing anatomical body, correctly sized fin and detailed
skeleton. `Shark_whole` is a separate intact inspection variant; the actual carcass
retains its intentionally detached first dorsal. No anatomy is reduced to an ellipsoid
and cones. [Whole views, measurements and actual consumers](../verification/1911/README.md).

Santa fallback startup and whole actual-sofa sitting/sleeping evidence: [#1914](../verification/1914/README.md).

## Restored cat geometry and breed/coat parity (#1910; historical baseline)

This 2026-11-11 restoration precedes #1918. Its budgets and asset size below are
historical; [current cat surfaces/costs](../verification/1918/README.md) and the
[corrected GLB evaluation](rigged-cat-evaluation.md) supersede them.

The foreign generic GLB/atlas path from #1894 is replaced by the established articulated
cat recipe. The neutral legacy-named `cat-rigged.glb` now supplies matching immutable
primitive geometry only; original part references, breed/kitten transformations,
eye/coat materials, Miele's existing photo-bound maps and walking/washing/petting/
eating/held/play/climbing pose code remain authoritative. No SkinnedMesh/second mixer
or generic colour overlay replaces them. Missing/invalid assets preserve the source
recipe; shared primitive buffers retain CPU attributes for later snapshot/LOD clones.
Cat-only modelVersion 2 refreshes generated binder thumbnails without changing saved photos.

Measured component budget returns to the existing Pages fallback:24 mesh calls/10008tri
with open eyes,22/8968 with closed eyes, existing one-mesh far LOD. Neutral GLB45880bytes;
no frame-rate/startup/memory improvement is claimed. Whole five-form views, actual
CatSpawner/OutdoorCats setup and actual96/320px BestiaryImages,37-form vertex parity,
phone cleanup/clone and preservation checks: [#1910](../verification/1910/README.md).
Public cd79c14 retains its generic procedural catpuppet without the faulty migration,
so no restoration applies there; no Miele/gameplay/service transfer. Final model
publication/full-app acceptance is tracked by #1913/#1914.

Final whole-model/actual-consumer audit of all12 new GLBs, independent visual
acceptance and published full-app delivery: [#1905](../verification/1905/README.md).

## Room acoustics (#2153)

`src/roomreverb.js` gives every effect the room it is heard in. `audio.js` `out()` adds one send (after the positional panner, so
distance fades the wet signal too) into ONE shared bus, `RoomReverb.input`, which feeds two `ConvolverNode`s (crossfaded between
zones, time constant `ROOM_REVERB.fade`) and returns into `master`, so the volume setting, mute and the underwater low-pass (#1949)
apply to the wet signal. Music, TV and rain connect to `master` directly and stay dry. Impulse responses are generated at startup/first
use from decaying, darkening, seeded noise at the context's sample rate (no files; a `ConvolverNode` requires the context rate) and cached
per zone. Zones come from the listener's feet (`reverbZone`, sampled every 0.25 s in `main.js`): `stepsurface.js` `indoorRoomClass`
(same data as the footstep surface: playroom/rooms = `soft`, bathroom/WC/laundry/hall tile = `bright`, stairwell core and garage =
`concrete`), then the `ROOM_REVERB.courtyard` rectangle (`courtyard`: short tail plus two slap taps between the facades), else `open` (dry).
`lowMemory` creates one mono convolver with a capped tail (`ROOM_REVERB.lowMemory`) and swaps its impulse response per zone. All
numbers are *guess* values in `config.js`. Tests: `tools/roomreverbtest.mjs` (zones, IR RT60/determinism, crossfade plan, phone mode) and
`tools/roomreverbbrowser.cjs` (real `audio.js` in an OfflineAudioContext: graph, per-zone RT60 and tail energy, dry music path, phone
mode, underwater; real-world zone coverage); measured values are saved in `docs/verification/2153/roomreverb.json`.

## Sound occlusion (#2181)

`src/soundocclusion.js` (pure) estimates how much a wall, slab, facade or closed door dulls a source: `cellOf` classifies a point (playroom,
stairwell core, garage, visited flat, home room by `world.roomAt`, or outside); `occlusionFor(world, listener, source)` returns `null`
when both are in the same cell or nothing is in between (so no filter is ever built), else `{ gain, hz, parts }`. Same storey in the
home: crossing a `levels[].wallSegments` entry = `wall`, else a `world.doors` segment on the line (live `segment()`) = `door` when its
animation `t < OCCLUSION.doorClosedT`, else `openDoor`; a height difference over `OCCLUSION.floorGap` between home/core = `floor`;
indoors vs outdoors = `facade` (an open entrance door counts as `openDoor`); other cells = `wall`. Losses add (capped by `maxDb`), the
lowest cut-off wins. All numbers are *guess* values in `config.js` `OCCLUSION`. No per-frame rays: `audio.js` `out()` asks once when a
one-shot starts and inserts ONE lowpass biquad plus a gain only on an obscured voice. Loops (`pcFan`, `hobHum`, `dishwasher`, `fan`)
pass `loop = true`: `occludedLoop` creates the filter lazily and `updateOcclusion()` (main.js, every `OCCLUSION.loopEvery` s) re-estimates
and eases cut-off/gain (`OCCLUSION.ramp`), so a door opening or the listener walking is followed. The world is handed over by
`setAcousticWorld`. Not covered (own models kept): Sonos speakers (#187 `behindWall`), playroom speakers (#1641), TV volume
(YouTube iframe), the car's shut doors (#664), rain/thunder `inside` (weather.js), music files. Reverb zones (#2153) are
unchanged; the wet send comes after the occluded voice. Tests: `tools/soundocclusiontest.mjs` (pure) and `tools/soundocclusionbrowser.cjs`
(real app world and real audio graph); evidence: `docs/verification/2181/`.

Indoor cat sleeping (#2192, src/catrest.js, `CatSpawner.restSpot` / `restBehave`): when a cat turns up behind a door, with probability `CAT_REST.chance` it looks (up to `reach` m beyond the door, only floor points visible from the doorway) for a place the moment favours: a floor point in the window's sun patch while the sun shines in (sun height x clear sky >= `minSun`), else the bed (`lie` rest spots) in the evening / night, else the strip of floor in front of a window where its radiator stands. Nothing found, or no `comfortSource` (main.js gives `{ sunDir, overcast, hour }`), leaves the old random choice and its draws unchanged. It then sleeps curled up (the outdoor cats' pose: head down, tail round it, eyes shut, slow breath, mood `sleep`) until the visitor comes within `CAT_REST.wake` m, when it stands up and stretches (`stretchPose`) and sits as before; a pat, a pick-up, a scare or a hurt wakes it at once, and the "left alone" timer (CAT_IGNORED) runs `stayScale` times as fast for a sleeper. Blinds are not considered (the patch is geometric: window rectangle shrunk by `margin`), and warm appliances are not yet a sleeping place. `&catsleep[=sun|warm|bed]` with `&cat=` forces the pose for screenshots. No new draw calls, lights or textures.
