# Life simulation and chores

Read [CLAUDE.md](../../CLAUDE.md) first for shared workflow rules. Paths in code spans and module maps are relative to the repository root.

Related: [food](food.md), [storage](storage.md), [interactions](interactions.md).
Chores are shared between the players in a room (#1976): a goal one player completes counts for the others' same chore, and
everybody who completed a goal is paid when the chore is done; see [storage](storage.md) ("Shared chores").

## Module and test map

```text
src/lifeshare.js       #1981: the life simulator's things as ONE kitchen for the players' room (`LifeShare`, `window.__lifeShare`): our
                       instances follow the room's records, our changes go out in batches; wire `src/lifesync.js`, room
                       `cloudflare/life.js`; `Items.record` / `Items.adopt` / `Items.mint` in items.js. Details: storage.md
                       ("Shared kitchen"). Tests: `src/lifeshare.test.mjs`, `tools/lifesharetest.cjs`
                       #1981 `LifeParts`: programmes, beds, plants, the milk; #1990 `MessShare`: crumbs and dust as changes of amount
                       per spot, dust made by one player only (`Mess.quiet`)
src/toilet.js          toilet (Ifö Spira 6260) with an animated lid and a flush button (`flush`, its own E target in
                       world.lids: dips, sfx.flush, the water drains and returns, no flush until refilled, #155); #321: a deep
                       bowl (rings `TOILET.bowl.profile`, all the porcelain one merged mesh), toilet-blue water (its own mesh);
                       a flush runs streaks down an inset copy of the bowl and swirls the water (emissive spiral), idle = no work
src/toiletpaper.js     toilet-paper holders (#426, TOILET_PAPER): brushed steel beside each toilet (on the tank's wall, the side away from it);
                       E on the roll pulls out a sheet (it turns, sfx.paper, up to `hang`), E on the strip tears it off into the hand as a
                       wad (no placeAt): E on a toilet (main.js `toiletPaper.aim`) opens the lid, drops it in and flushes, it swirls away
                       (stats toiletPaper); the roll thins; finite Items quantities and hanging sheets saved (#557), F clears wads without refilling
src/contents.js        what is inside cabinets/drawers (#228), shared: `attachContents(meshes, openable, { carry })` — world-space
                       meshes (merged per material), hidden while the front is shut, shown as it opens; `carry` = they ride
                       in the drawer (children of its pivot), else they stand in the carcass; no E targets; `openable.contents`.
                       #231 (CONTENTS in config): a `Pack` with two finishes (matte / gloss, vertex colours) + `frameMatrix(dir,
                       origin)` and the builders: the TV bench's drawers (#3493) `mediaDrawer` (games, pads, remotes | films) / `mediaConsole` /
                       `mediaRouter` (its board games and throws come with Foundry's model, #3517), `bestaContents` (per wooden door: board games, albums, napkins), `hallWardrobe`
                       (world.js: coats on hangers above cat height, hats/scarves/gloves, a slanted shoe rack along the back,
                       rubber boots — the middle of the floor stays free for the cat; always drawn, stays with F), `mirrorCabinet`
                       (Stage 50), `vanityDrawer` (towels | brushes, plasters, hair ties), `laundrySink` (detergent, basket, pegs)
src/water.js           running water: E on a tap/shower (world.taps from interior.js) → stream + hiss
src/handwash.js        washing the hands (#437, HANDWASH): a running basin tap (not a shower) with a free hand offers a menu
                       ("Tvätta händerna" | "Stänga av …", main.js `tap.options`): both hands rub under the stream (hand.js
                       `rub`, sfx.handwash) and are wet (`setWet`: glossier skin + drops) until dried or after `wetFor` s;
                       E on a towel ("Torka händerna på …", kind 'towel': the bathrooms' and Tvätt's `towelhooks` towels,
                       hooks.js `towelTarget`, and the kitchen towel on the oven's handle bar, built here) dries them, the
                       towel swings; stats handwash / handdry; F: dry. Not saved
src/life.js            the life simulator (epic #364) glue; the `&life` developer scenario (#365). What it builds on:
                       docs/livssimulator-inventering.md (the inventory: reuse / extend / missing per system).
                       `Life` (__app.life): the instances (`life.items`) + a view per instance, `LifeItem` (#366) = a Holdable
                       whose model follows the instance's place (world → `life.group`, a loose item; hand; a store slot's or a
                       carrier's anchor) and state (`view.show`); take / placeAt / putBack move the instance (never lost: home,
                       else where it last lay, else at your feet)
                       The kitchen's food (#373, LIFE_FOOD: `stock` [type, store, slot] + `amounts`): a cheese, a cucumber and a
                       butter in the fridge, frozen peas on the freezer's lower shelf beside the fish fingers, a bread bag in the
                       pantry, labels of our own (lifemodels.js `label`); #1124 adds a sausage pack (fridge slot 11) and hot-dog buns (pantry slot 1), see food.md. `life.restock(store)` gives every stock entry with no thing
                       of that type and home left anywhere a fresh one in its home: at the start of a visit (after `restore()`) and
                       whenever a store is opened after being shut (life.update) — never while the old one is in the hand / out / half used
                       The tools (#374, LIFE_TOOLS.stock, same restock): the kitchen knife, butter knife and cheese slicer on the
                       utensil drawer's towels, the cutting board on its long edge against the splashback between sink and hob
                       (store 'boardRack', only the board, "Ställa skärbrädan på sin plats")
src/tasks.js           optional everyday tasks (#392): TASK_NOTE card on the inside of the kitchen cup-cabinet door follows its hinge and opens a Swedish panel (E/click/touch).
                       #1754: `secretQuests()` (main.js) adds completed hidden one-time quests (src/fishquest.js) on top of the list.
                       Domain events prepared/bite/ate, washed/dishwasher, wipe, rubbishOut and vacuumed complete goals in any
                       order; real kitchen worktops only, empty bins need no disposal. Sets deduplicate goals; life.keepPart('tasks')
                       saves v3 daily selection/progress alongside immediate score-record receipts, without replaying bonuses on load. SCORE.tasks holds per-id first/repeat
                       rewards; stats.taskCounts counts each id, stats.tasks counts all completions. Hints persist as lunden.taskHints.
                       The panel releases pointer lock, closes with its button/E/Escape, and permits touch scrolling.
                       Browser regression: tools/taskstest.html (actual cooking, cloth and vacuum, permutations, save, UI/score).
                       A `hidden` task (tidyHall, #594) becomes eligible for later daily selections the first time the note is read (`read()` from showUI; saved
                       as `shown` in the tasks record) and emits 'tasksShown'; HallCare's 'hallTidied' event ticks its goals.
src/cooking.js         the life sim's kitchen work (M1): actions judged by the tags of the held tool and the food (LIFE_TOOLS.uses:
                       tool tag → food tag, `label`, `not`): the wrong tool is a blocked row "Osthyveln skär inte gurka", nothing used;
                       a new tool = an ITEMS entry with a 'tool:…' tag (ITEMS `noun` = the indefinite form in messages)
                       The cutting board as a station (#375): a cut (action 'cut', the Runner, LIFE.cut.seconds) needs the board on a
                       worktop (`life.worktopAt`, world.js's kitchen surfaces carry `userData.worktop`: "Lägg skärbrädan på
                       arbetsbänken först"), the food on its spot 0 (along the back) and a free result spot (two rows of four in front;
                       none: "Brädan är full", nothing used); a food's ITEMS `cut: { into, g }`; held at a plate, 'pushSlices' moves
                       the board's slices over (as many as fit)
                       Cutting (#376): 'cut' / 'cut3' ("Skära en skiva" / "tre skivor", LIFE.cut.seconds each): the knife chops down
                       per slice (sfx.chop), each cut exactly `cut.g` off and one slice of exactly that (the mass balance); the last
                       `cut.end` g are the end ("gurkänden", `items.namers`, `life.isEnd`: no slice, a scrap); stats cucumberSlices;
                       the slices' faces show the seeds (a canvas texture)
                       The bread bag (#377): 'open' takes its clip off; 'dispense' (ITEMS `dispense` / `dispenseLabel`, LIFE.dispense)
                       "Ta en brödskiva" — one at a time into a free hand, the loaf shorter, 0 = an empty package (pkg 'empty') that
                       stays. Carried (#3575), every package with `dispense` gives one too: action 'dispenseCarried' from the hand (the
                       package goes to its inventory place) or, with an empty hand and nothing in the crosshair, from the inventory
                       (`life.carriedControl`, E / the touch button). Its inventory box shows how many are left. Check:
                       `node tools/bread3575browser.cjs http://localhost:8137 OUT`. A thing with ITEMS `bites` is eaten with a click / the touch button ("Äta", LifeItem `useLabel` /
                       `onUse` → action 'eat', LIFE.eat): to the mouth, a bite off (the slice's outline rebuilt with bite marks),
                       sfx.chew; the last bite removes it; `life.emit` / `onEvent` domain events 'bite', 'ate'
                       Butter and cheese (#378, LIFE.butter / LIFE.slice): 'dab' — the butter knife at the open pack takes LIFE.butter.g
                       (the knife's `machine.load`, a yellow lump; the pack empty → pkg 'empty'); 'spread' — onto a slice of bread
                       anywhere but the hand, the bread's first part { type: 'butter', amount } (a yellow film, lifemodels.js
                       `sandwichLayers`); 'slice' — the cheese slicer at the block on the board / a worktop: a cheeseSlice of
                       ITEMS `slice.g` (on a free board spot / beside the block), the last one is what is left and the block goes;
                       the tools turn `clean: 'used'`
                       A sandwich (#379) = a slice of bread with `parts` (butter, cheeseSlice, cucumberSlice in order, any mix, at most
                       LIFE.sandwich.max): 'addTopping' — a slice in the hand onto the bread is removed and becomes a part of exactly
                       its amount (moved, never copied); named from its parts (`items.namers.breadSlice`: "ost- och gurkmackan",
                       "ostmackan", "gurkmackan", "smörgåsen"); three plates (LIFE_TOOLS.stock) stand in the wall cabinet over the free
                       worktop (store 'plates', interior.js stock 'platesLife': its static stack left out)
                       Eating it (#380): taken off a plate it remembers it (`machine.plate`); each bite gives that plate crumbs (clean
                       'used', the plate's `crumbs` shown) and a 'crumbs' event; the last bite emits 'ate' { name, parts, amount } and,
                       with anything on it, bump('sandwiches', 1, name) — SCORE.first per combination ("Du gjorde en macka!"), then
                       `again`; put back half eaten it stays (and is saved). A LifeItem's meshes a `show()` builds later (layers) get
                       its E target too (`refresh`)
                       The bin under the sink (#381): an ITEMS 'bin' (`fixed`: no "Ta", a target only with something in the hand) in
                       store 'sinkBins' — the grey bin behind the bins' door (interior.js gives that front `bin`: its bottom centre,
                       size; the anchor is scaled to it, the model built 1 × 1 × 1: "Avfall" label, a rising heap); 'throwAway' with
                       the front open: `life.wasteKind` = 'package' (an empty one) / 'food' (the end, slices, leftovers) — else "Det
                       där ska inte slängas"; amount += ITEMS `binVolume` (else 1 / 2) up to `capacity` ("Avfallshinken är full",
                       the waste stays in the hand); `parts` count the kinds (for LIFE-022). Another bin = a store slot + a stock entry
                       A non-life holdable is waste too when it has `wasteKind` + `discard()` (the empty milk carton, #382)
src/waste.js           the life sim's rubbish (M2). #386: three bins under the sink (game categories): ITEMS 'binFood' Matavfall
                       (green, store 'binsFood', behind either door), 'binPack' Förpackningar (small blue, 'binsPack', the left
                       door, `leftDoor` on the bins' front), 'bin' Restavfall (grey, 'sinkBins'); ITEMS `sort` / `label` / `bag` /
                       `fullText`. 'throwAway' names the bin ("slänga gurkänden i matavfallet"); the wrong one: "Gurkänden →
                       Matavfall", the waste stays in the hand (LIFE.rules.strictSorting; false = in it goes with a note);
                       scraps only into Matavfall. A bin with something in it is a target with a free hand: 'tieBag' "Knyta ihop
                       påsen" → an ITEMS 'rubbishBag' in the hand with the bin's amount + parts (moved), the bin empty with
                       `machine.nobag`; 'newBag' "Sätta i en ny påse" (off the roll: no item). items.js ITEMS_VERSION 2:
                       MIGRATIONS[1] splits a saved single bin's food / packages into the new bins
                       #387 `buildDropoff` (__app.dropoff): the drop-off along the portik's east/apartment-facing wall (#538, LIFE_WASTE.dropoff, a game
                       use of an unlabelled drawn space): three underground containers with a lid per category (life targets, `dropoff` = the
                       sort; their outline is collision + an obstacle polygon); 'dropBag' "Slänga matavfallspåsen i
                       matavfallsbehållaren" — only a rubbish bag ("Bara soppåsar här"), its own category while sorting is strict;
                       the bag is removed (one emptying, one reward: stats rubbishOut), the lid lifts and lands with a thud.
                       items.js `serialize` leaves out a default amount and a home that is the slot it is in (#387: the reload
                       record stays under reloadtest's limit; `create` gives both back)
src/dishes.js          the life sim's drinks and dishes (M2): #382 the drinking glass (ITEMS 'glass', amount = ml of drink up to
                       `capacity`, `machine.drink` 'water' | 'milk', one at a time): three at the front of the glass cabinet's lower
                       shelf (store 'glasses', LIFE_TOOLS.stock; kitchenstuff 'glasses' keeps its front row free); held at a running
                       basin tap the tap's rows (main.js wraps `tap.options`: life rows + handWash's) offer 'fillWater' (to the brim,
                       LIFE.drink.fill, "Dricksglaset är fullt") and 'pourOut'; the milk carton in the hand on a glass standing out
                       'pourIn' (LIFE.drink.pourMl, never over the brim, "Häll ut vattnet först", "Mjölken är slut"); 'drink' = a
                       click / "Dricka" (LIFE.drink.sip ml, the glass used, stats water / milk); the level is drinks.js GlassLiquid
                       #383 cleanliness (`clean` 'clean' | 'used' | 'dirty'; lifemodels smears, the glass's milky film, the cup's
                       ring): food on a plate / the board = used, eaten off a plate = dirty + `machine.crumbs`, a cut dirties the
                       knife and the board, butter / cheese the butter knife / slicer, milk drunk the glass, a sip the coffee cup
                       (cups.js `dirty`, keep.js `u`); 'scrape' (a plate at the open bin: its food + crumbs in, still dirty);
                       'wash' at the running kitchen tap (LIFE.wash.taps / seconds: a scrub + sfx.handwash, then clean; food on
                       it / a drink in it first); stores with `cleanOnly` (utensils, plates, glasses, boardRack) and the cup
                       cabinet refuse a used / dirty thing ("Diska den först") while LIFE.rules.washFirst (`life.rules`, free play
                       = false); 'pourOut' empties a coffee cup too; stats washed / scraped. items.set: a machine field set to
                       null is removed
src/things.js          (#1238) the cabinet's wine / whisky / champagne `Glass` is a dish like a cup (`isDishThing`, `dirty` = `used`, `wash()`,
                       `parkInRack`/`unpark`): dishes.js `wash` / `pourOut` and life.js/stores.js `putIn` (dwUpper, via `parkCup`) accept it
                       beside `isCup`; the dishwasher washes it with the cups. Test: `tools/glasswashtest.cjs`. A glass in the rack is saved as its rack slot (`rk` in keep.js things, #1245) and parked again on reload, open or shut door, dirty/clean kept. A coffee cup in the rack (`state 'dishwasher'`) is saved the same way: `rk` in the keep.js `cups` entries (#1264), restored via `dwUpper.parkCup` (an old save without `rk`, or a taken/out-of-range slot, leaves the cup spare); glasswashtest.cjs reloads both.
src/dishwasher.js      the dishwasher (#384, DISHWASHER): `buildRacks` (interior.js's DM unit) — two wire racks, Openable 'drawer's
                       in world.lids ("Dra ut / Skjuta in underkorgen"), `blocked` while the door is up ("Fäll ner luckan först");
                       the door is blocked while a rack is out ("Skjut in korgarna först"); a cutlery tray rides on the upper rack.
                       Invisible basket hit volumes follow the existing pivots inside the original bounds (#503), enabled only with the door down.
                       stores.js pickThrough lets actual contained dishes/cups through and disables the broad surface while loading an open rack.
                       tools/dishrackpicktest.html verifies real wire gaps, touch/mouse actions, moving surfaces and dish/cup selection.
                       Each rack's `slots` (world pose, size, accepts) become stores.js 'dwLower' (6 plates on edge), 'dwUpper' (6
                       glasses upside down), 'dwTray' (4 tools); a store's `refuse(item)` (life.js putIn): not `dishwasherSafe`
                       ("Skärbrädan diskas för hand"), the wrong rack ("Tallrikar i underkorgen", "Glas i överkorgen", "Bestick i
                       bestickkorgen"), food / a drink left (refused: "Skrapa av … först", "Häll ut … först"); taking needs the door
                       down and the rack out ("Öppna diskmaskinen först", "Dra ut … först"). Coffee cups (src/cups.js, #455)
                       can also be parked in the upper rack ('dwUpper', upside down) and come out clean after a programme.
                       `DishProgramme` (#385, __app.dishProg): E on the panel (a pick box on the door's top band, `door.panelAt`)
                       "Starta diskmaskinen" (door shut, something used / dirty in it) → running for DISHWASHER.seconds of game
                       time: sfx.dishwasher (hum + swishes), a red spot on the floor, an LED; the door opened = paused, shut = on
                       with the time left (the panel's row shows "Diskar – 0:42 kvar"); done: sfx.pling + "Disken är klar", stats
                       dishwasher; only what was in it at the start and still is becomes clean; nothing added while it runs /
                       is paused (refused); kept with the life sim (`x.dishwasher`: state, time left, the ids); a running one
                       holds back the auto-update (main.js); F stops it (nothing washed)
src/actions.js         what you can do with a life-sim thing (#367): `ActionSet.define({ id, label, applies, check, run, consumes,
                       result, duration, interrupt, order, quiet })`, `list(ctx)` = the rows with a Swedish `reason` when blocked
                       ("Öppna kylen först", "Tallriken är full", "För långt bort"); life.js `baseActions`: putOn, take, open, close.
                       main.js: a life target (kind 'life', `options()`) with one row = the usual prompt / button; several = #choices
                       (mouse & keyboard: a list under the crosshair, E = the marked row, 1–4 pick, the wheel moves the mark; touch:
                       a big button per row instead of #action); a life thing up to LIFE.tooFar past reach says "För långt bort"
                       Timed actions (#372, `Runner`, life.runner): an action with `duration` > 0 runs validate (check) → reserve (its
                       inputs `lock`ed, its output places promised in `items.reserved`) → animate (game time: step's dt) → commit at
                       `commitAt` (the check again, then consume + create in one step) → done; an interruption before the commit uses
                       nothing, after it the result stays. life.update interrupts on a hand change or walking LIFE.job.walk m off;
                       main.js on F and sitting down; locks / promises are never saved; the prompt shows "Skära en skiva … 40 %";
                       a running job holds the automatic update back
src/items.js           the life sim's things as data (#366, ITEMS in config), no three.js: instances with a stable id
                       ('cucumber#3'), exactly one place (world | hand | slot of a store | on a carrier), an amount in g / ml /
                       count never below 0, pkg / prep / clean / machine fields; `check(item, place)` = the Swedish reason it
                       can't go there (a shut store, too big, taken, a carrier on itself); `move`, `consume`, `remove`, `audit`
src/stores.js          the life sim's storage places (#369, LIFE.stores): slots with a size class registered with items.js (`addStore`)
                       + an anchor per slot (life.anchors) — the fridge's free glass shelves and door bins (on the door), the freezer
                       (on the frozen bags of its top basket), the pantry (the wall cabinet beyond the hob, interior.js stock
                       'pantry': boxes / jars at the back, slots in front) and the utensil drawer (on its towels). Anchors sit in the
                       front's contents group (contents.js: ride with a drawer, hidden while shut). A pick box per store is the target
                       "Lägga … i kylskåpet" (action putIn) while a life item is held; shut: "Öppna kylen först", full: "Fryslådan är
                       full" — nothing moves. putIn (items.js `freeSlot`) uses the held thing's own home slot in that store when it is free, else
                       the first free one (#1188: a taken-out pack returns to its shelf, not the first gap behind the beer). interior.js `stock()` leaves `o.stockFrame` (the contents box, `at(u, d, y)`, `yaw`)
                       Carriers (#370): an item type with `carrier` { slots, size, accepts, spots (per-spot accepts / size: the
                       board's spot 0 = what is being cut, 1–8 = slices), order, fullText } holds others ('on' places, models on its
                       anchors: they ride when it is carried, put down or put in the fridge — `carriers: true` stores only); never on
                       itself or on what lies on it; actions putOn (the held thing onto a carrier) and loadOnto (a plate in the hand,
                       E on a slice: onto the plate)
                       Saving (#371): `items.serialize()` / `load(rec)` — versioned (`ITEMS_VERSION`, `MIGRATIONS[v]`), tolerant: an
                       unknown type is skipped (logged with &debug), a thing whose store / carrier / slot is gone goes home, else onto
                       the free worktop (LIFE.save.lost), a record with nothing readable keeps what is there. It lives in two places:
                       keep.js's `life` part (page-made reloads: everything, the hand too) and the persistent `lunden.life` key
                       (life.js `flush`, LIFE.save.every s after a change and on pagehide; `restore()` at the start of a visit, empty-
                       handed — the home's stock is kept between visits, nothing is used up or goes bad while away). Never with &life
                       (`persist: null`); "Återställ" clears it (not in RESET_KEEP) and blocks the last write (`resetHome.going`)
src/lifemodels.js      the life sim's models (#366): plate, cutting board, cucumber, slice, cheese, butter, bread bag, bread slice,
                       knife, frozen peas (#373), butter knife, cheese slicer (#374), drinking glass (#382: `level(kind, ml)`) — own shapes, labels of our own (`label`); `show(item)` shows the amount / package; carriers have `anchors` (their spots)
src/mess.js            crumbs and dust (#388, LIFE-024, M3; LIFE_MESS): spots { kind crumb | dust | smear, level, x y z, surf worktop |
                       table | floor, room, amt 0…1 } drawn as one InstancedMesh per kind (flat canvas decals in life.group, a fuller
                       spot bigger; never a raycast target). Crumbs from the life sim's 'crumbs' event (`fromEvent`): a bite (on the
                       table / worktop under the food, else the floor at the eater's feet — the flat's floors only, where player.js
                       `isFree` with LIFE_MESS.margin says the visitor reaches, else `nearestFree`), a cut on the board (beside it on
                       the worktop), a slice out of the bread bag; dust now and then (`update`: one bit every dust.every s near a
                       wall, at most dust.perRoom spots a room). Dust candidates are rounded to the stored millimetre coordinates
                       before room/free-space/wall checks (#849), so admission validates the actual saved and drawn position.
                       Floor spots keep the level's floor height in their data, but are drawn on the visible floor (#3322,
                       `floorTop`): LIFE_MESS.floorLift (7 mm) above it, over the parquet plate 2 mm, tiles 4 mm, doorway
                       strips 5 mm and the floor AO overlay 7 mm, or a shown rug's top there (rugs.js `rugLift`); never lower
                       than the stored y. Test: `tools/messfloor3322test.mjs`.
                       A spot near another of its kind grows (merge); past `max` the
                       nearest grows instead: never unbounded, the draw calls fixed (perfcount's "mess cap" line). `take(x, z, r,
                       { level, y, rate, kinds, ok })` removes it (the vacuum, the cloth), events 'add' / 'take'. Saved by amount as
                       the life record's `x.mess` (keepPart). Off: LIFE.rules.mess = false or `&mess=0`; &life starts clean
tools/messplacementtest.html native component regression (#849): actual Mess/Player methods in a controlled one-wall domain,
                       with a real plan segment and explicit domain room, no main app/WebGL renderer. Fixed inputs to dust's
                       existing rng callback check stored reachability/wall bounds/floor/room/mesh count at two quantization
                       boundaries and an ordinary point; global randomness and random rotations are not replaced or asserted.
tools/watertest.html   headless test: aim at every tap/shower, turn it on and off; at every basin wash the hands (#437: the menu,
                       rubbing, wet), the tap off next, dry them on the nearest towel (it swings), counted once; drying by itself
tools/toilettest.html  headless test: flush both toilets (counted, not again until refilled), the lid still opens; mid-flush
                       the water has dropped, runs down the bowl and swirls, after it is back and still (#321)
tools/cooktest.html    headless test: the induction hob on/off (glow), F switches it off; the pan: drawer → hob → drawer, F; the chicken:
                       fry, smoke, the fridge shut stops it, it stops by itself, F; fish fingers fried, eaten, burnt (#214); raw/golden, no hood → the alarm, the hood
                       on → quiet, break a leg off and eat it, eat it all, F whole again (#194); the air fryer: turned 45°, the basket out diagonally on the worktop (#296), three in, start,
                       countdown, paused while out, golden + "End", one out and eaten, burnt in a third run (smoke, the alarm), F (#287);
                       Aviko fries (#301): the bag from the freezer, two portions poured (a third does not fit, no fish finger with
                       them), golden, "End", steam, a bunch and three bites, burnt + smoke + the alarm, F
tools/actiontest.html  headless test (#372): the plan's cutting action through the Runner — a double press consumes once (−10 g,
                       one 10 g slice), interrupted before the commit nothing is used, after it the slice stays, a save mid-action has
                       no locks, the last 4 g, a full board; in &life: the menu, F / walking off / the hand changing stop it, keepWorld
tools/storetest.html   headless test (#369, #560): actual chosen slot anchor/parent, not an assumed empty bottom shelf; the stores' slots; the shut fridge refuses ("Öppna kylen först"), open: in, taken out with E
                       and back in with "Lägga osten i kylskåpet", not through the shut door; a full freezer keeps the thing in the hand;
                       the knife rides with the drawer, hidden while shut; reopening never duplicates; F → its home slot; the pantry
tools/itemtest.html    headless test (#366): items.js with plain asserts (two instances, amounts never < 0, one place, carriers,
                       stores, events, carriers without cycles) and the view in the game (&life: take the cucumber, half used = half as long,
                       down, F; a plate loaded with bread + two slices: carried, put down turned, in and out of the fridge, one taken off)
tools/lifetest.html    headless test of the life sim's M1, the sandwich flow (#373 …): the stock in its places named in the prompt (a
                       freezer-drawer store behind the freezer door and its pulled-out drawer, #1989), the cucumber out and back,
                       used up → a fresh one on the next opening (never while the old one is out), a new visit keeps the amounts
                       (lunden.life, from a home with the earlier sections' lunden.playerWorld / session records cleared); each tool taken and put back with E, the board off its place and
                       back, the wrong tool's messages with nothing used (#374); no cut off a worktop, a full board, the board carrying
                       its slices, pushing them onto a plate (#375); one / three slices, the chop, the mass balance, fast presses,
                       slices taken one by one, the end, a reload (#376); the bread bag closed / opened, slices down to 0 and no
                       further, the empty bag stays, a slice on a plate, one eaten plain in four bites (#377); a dab and spreading
                       (exact grams, the layer, double presses), cheese slices on the board and the worktop, the last bits (#378); a
                       plate from the cabinet, toppings moved exactly once, names, the layer limit, carried to the table, a reload (#379);
                       seated at the dining table: taken in reach, bites, put back half eaten, the used plate, 'ate', points once (#380);
                       the bin (front first, it fills, full, no knife / plate) and the whole M1 flow in the visitor's own home with a
                       page-made reload in the middle (#381)
tools/life3test.html   headless test of the life sim's M3, clean the home: crumbs from bites on the floor at the feet (one spot that
                       grows, its room), over the table, beside the board after a cut, saved and loaded by amount, dust near the
                       walls where you reach (per room), the cap, the automatic mess off / &mess=0 (#388). `?only=388` runs sections
tools/life2test.html   headless test of the life sim's M2, reset the kitchen: the drinking glass from its cabinet, filled at the
                       running tap to the brim (half-way nothing, double presses), sips, used, milk from the carton up to the brim,
                       no mixing, the carton running out, thrown away and back full, poured out at the tap, the carton saved (#382);
                       used / dirty plates (crumbs, smear), refused in the cabinet, scraped into the bin, washed up by hand
                       (half-way nothing, walking off), the knife and board after a cut, free play, the glass's film, the coffee
                       cup's ring and its cabinet, a record (#383); the dishwasher's racks: door / rack blocking, the right rack,
                       scrape / pour out first, the board by hand, riding along, a full rack, a shut door blocks taking (#384);
                       the programme: refused empty / door down, the panel, the time left, paused, nothing added mid-run, a
                       glass taken out stays dirty, a record, done = clean, unloading, F (#385); three bins: the wrong one names
                       the right one, free sorting, tying the bag (moved, not copied), a new bag, an old single bin migrated (#386);
                       the drop-off: the whole cycle out through the front door, the wrong container, one emptying per bag, only
                       rubbish bags, again with a new bag, the containers collide (#387). `?only=383,385` runs sections
tools/inventorytest.html headless test (#365): the `&life` scenario's start state, the visitor's records untouched, the
                       integration points the inventory names; without &life the game starts at START
```

## Recent implementation notes

Carrying life things (#1961): items.js has a fifth place `{ at: 'pocket' }` for an instance carried in an inventory place (holdable.js knows which; `pocketable` admits every `lifeItem` that is in the hand, not `fixed` and not locked by a timed action). The domain counts it as in no hand, store, carrier or world spot: `held()` is only the hand's thing, the audit allows any number at `pocket`, and store/carrier/hand checks ignore it, so laundry in a place is neither hung nor washed and a bag must be swapped into the hand before it is dropped or a cucumber bitten. `Holdable.detach/attach` call `item.onPocket(true|false)` (LifeItem moves the instance between `hand` and `pocket`; `sync()` leaves the model to holdable.js). The 'take' action is no longer blocked by a held life thing that can be carried (`handBusy`), and `LifeItem.take()` passes the held one as `except` so the swap is atomic. `Life.dropView` forgets a removed carried instance (`forgetPocketed`); `Life.update` rehomes `pocket` instances nobody carries. The record keeps `pocket`; a new visit (`hand:false`) sends it home. Other actions that need an empty hand (dispense, tie bag) still say "Lägg ifrån dig …". Not carried: the fixed bins, cloths (`cloth.js`, not a life instance), the chicken is carried by its own class (#1983). Test: `node --test src/inventory.test.mjs`, `tools/inventorylifetest.cjs`.

Vacuum bin capacity (#485, #1096) is configured by `CLEANING.vacuum.dustCapacity`: 6.0 mess units (#485 tripled the former 1.0 to 3.0, #1096 doubled it to 6.0; gameplay choices). The HUD, full stop and suction limit all use this value. Browser checks: `tools/life3test.html?only=390,391,485`.

Uppdragslapp (#509): `TasksManager.build3DCard(cups.cabinet)` monterar ett enda blad på koppskåpets faktiska innerblad (`cabinet.innerFace`, från dess fronttjocklek och gångjärn). `TASK_NOTE` innehåller pappersmått och relativa höjd-/sidlägen, alla visuella antaganden. Kortet följer luckans transform, är spärrat när skåpet är stängt och använder befintlig rekursiv skåpraycast; ingen lapp på arbetsbänken. Luckans `userData.moving` uppdaterar DetailCuller under animation. `taskstest` täcker innerplacering, verklig rörelse och touchläsning utöver tidigare uppdragsflöden.


Portik bin orientation (#538/#684): LIFE_WASTE.dropoff derives the row centre from PORTIK.east (10 cm nominal body-to-wall gap) and the midpoint of the open bay wall, yaw −90° so fronts/labels face west into the passage. The three slightly tapered, assumed 370 L bins measure 68 × 85 × 107 cm (all dimensions are guesses), with separate hinged category lids, shared shell/fitting batches, rear grab rails, front foot bars and one shared printed-label atlas. No bin transform is saved: geometry, collision segments/polygon and targets rebuild together from this config on normal reload/reset. Existing lid targets, bag sorting/statistics and E lift/close behavior are unchanged. portiktest verifies all three bag/lid actions, clear passage both ways and actual reload/full reset; life2test ?only=387 derives aiming/collision checks from the row transform. The unlabelled Peab space does not establish bin type, capacity or dimensions; proportions and hardware measures are visual guesses.

Laundry loading (#550, part of #395): src/laundry.js registers laundryBasket/laundryWasher/laundryDryer with the existing Items slot rules and Life putIn/take actions, after buildStores and before restore/restock. Basket stock has three stable clothes instances with original basket homes, so moving them to a machine never replenishes duplicates. Machine anchors stay in the static carcass and are hidden while the round door is shut; the held-only invisible drum pick uses the physical leaf for focus. Closed/full stores retain every garment. src/laundrymodels.js builds crumpled shirts (#632: lumpy torso + sleeve lumps + a fold, sine-displaced, creases shaded with vertex colours, three shared variants by id, one merged mesh each) with per-id cloth colours and a dirt patch; the basket is 32 x 32 x 52 cm (*guess*, `LAUNDRY.basket`, east face unchanged) and its three slot anchors carry a heap pose (`LAUNDRY.basket.lay`: position, tilt, yaw), so garments lie at different angles and overlap; moisture independently darkens cloth. LAUNDRY dimensions, basket position and slot capacities are assumptions; its merged slatted basket has four collision segments against Tvätt's east wall. tools/laundrytest.html covers actual touch loading, drum bounds, door visibility/access, full capacity, independent state and a real page reload; itemtest/walktest/perfcount cover existing inventory, routes and draws. Programme and drying/folding are subsequent #551/#552 parts.

Laundry wash programme (#551): src/laundryprogramme.js adds one fixed control display/pick at the existing washer fascia and normal Life start/status actions. LAUNDRY.washSeconds=35 is assumed game time, not a product specification. Starting requires a fully closed front and a nonempty load with dirt; it captures original ids. Opening pauses with no time loss, closing fully resumes, new loading stays blocked while running/paused, and an original garment can be removed while paused. Only captured ids still inside at completion become clean, wet and unfolded; removed/new garments are unchanged. F cancels without changing item state. Existing generic pump sound runs only while washing, stops on pause/cancel/finish, and completion emits laundryWashed. One Basic canvas display draw, no extra light/pass; label/texture changes only on state or displayed second. laundrytest covers the actual panel touch action, pause/removal/replacement, a real saved-progress reload, exact wet result and F cancellation; life2test section 385 guards dishwasher independence.

Laundry drying/folding/storage (#552, completes #395): LaundryProgramme now shares start/id/pause/save logic between washer and dryer. The assumed dryer time is 25 game seconds; it requires clean wet contents, changes only moisture on captured clothes still inside, and uses the existing fan sound. Neither machine folds anything automatically. laundryFold uses the normal LifeItem use action (or an action at its model/wardrobe while held), requires clean/dry state and switches the same model to its folded geometry. World exposes both bedroom wardrobes' shelf frames/leaf references; wardrobeFill reserves a 34 cm quarter-shelf space, clear of its decorative stacks and reachable behind one leaf. Two vertically stacked slots per wardrobe accept only clean, dry, folded laundry. Access checks actual panel positions/widths at that shelf; static item anchors stay in the carcass, hidden/blocked when the covering leaf is shut. Full storage keeps the held item. laundrytest runs the entire original basket batch through both machines, actual panel/wardrobe touch actions, wet/dirty/fold restrictions, full capacity, static shelf visibility, real saved dryer/wardrobe reloads and actual reset. wardrobetest and walktest keep joinery, door travel and routes intact.

Watering (#553): `src/watering.js` / `wateringmodels.js` register one `wateringCan` Items instance at `wateringCanRack` on the laundry counter. The existing basin `fillWater`/`pourOut` rules accept the `fillable` tag; milk and drinking stay glass-only. Timed `waterPlant` reserves the held can, spends WATERING.dose only at commit and saves existing plant ids through keepPart. Cancellation hides the stream and restores the held pose without spending water. Full can, insufficient water, already watered and artificial plants explain blocked actions. The can body merges to one mesh plus its water surface; the short-lived water stream is one reused mesh. `tools/wateringtest.html` exercises saved care/amount, moved pots and normal reset; life2test only=382 verifies unchanged glasses.

Table setting (#554, part of #396): `src/tablesetting.js` registers tableSetting0–5 under the existing movable SKANSNÄS table, matching its six chairs. Each ordinary Items store has one plate-only m slot and one glass-only s slot, with carriers enabled so food remains on the original plate. Existing putIn/take rules, previews, save/load and reset carry all data; no new dish stock or saved counter. Invisible held-dish pick boxes and aim remapping of already-set dishes let touch reach a setting even when its plate/glass is present. Anchors follow table moves. TABLE_SETTING centralizes assumed spacing and pick dimensions. `tools/tablesettingtest.html` verifies three original pairs with actual touch, full/wrong-item retention, physical separation, filled plates/glasses, table movement, real reload/restock and reset.

Bed care (#555, part of #396): `src/bedcare.js` adds a timed makeBed action on rumpled existing rest targets, with the normal lie option still available. Rest.begin emits an onBegin callback; lying marks the corresponding stable movable-bed id/berth, while sitting does not. Six care units (double, daybed and four bunk berths) save rumpled ids in x.beds through keepPart, without inventory items. The timed preview restores the saved rumpled form on cancellation; hand occupancy/resting/already-made block the action. `tools/bedcaretest.html` checks actual touch lie/make choices, exact original positions/normals, unmarked parts, separate bunk states, cancellation/double press, repeated cycles, real reload and reset. Existing resttest and perfcount guard resting and draw count.

Hall tidying (#556, part of #396): `hallcare.js` registers ordinary single-item stores for the original-style jacket/shoe floor starts, wall hook, top wire shoe shelf and a reserved hall wardrobe rod space. `hallmodels.js` reuses furniture.js jacket/shoe builders; jacket show switches the same mesh between flat and hanging poses. One decorative wall jacket and sneaker pair are replaced, not duplicated. The wardrobe keeps its original frame/doors and reserves one decorative coat space; access follows actual covering leaf positions. Stock homes remain the floor stores so normal restock never creates copies while the items are tidied elsewhere. All place data is ordinary Items state; no extra save format/inventory. hallcaretest covers actual floor pickup and hook/rack/wardrobe touch, full/wrong/closed retention, static contents, real reload and reset. Clean hall on a first visit (#594): the floor stock entries carry a `when()` gate (life.restock's optional 4th element) that opens only once the tasks list has shown 'tidyHall', so a fresh visit or a reset has no jacket/shoes; reading the list restocks the floor once and existing items (pre-#594 saves, tidied pairs) are never copied — already-tidied ones count as done without a bonus. HALL_CARE.tidy maps the tidy stores to their item type. tools/halltasktest.html covers the fresh hall, the actual card read, re-reads, tidying, reloads and pre-#594 saves.

Toilet-roll replacement (#557, completes #396): ToiletPaper.initLife registers two closed-to-pickup holder slots and five ordinary toiletRollSpare slots at the original HAVBÄCK shelf positions. The decorative reserve cylinders are replaced by Items models, using holder materials/dimensions (paper plus merged cardboard/hole). Amount counts remaining sheets and machine.hang keeps an interrupted pull across real reloads. With a nonempty reserve in hand, aim at an empty holder offers replacement; untorn sheets/full installed rolls/empty cores refuse without changing data. Items.exchangeHand validates both directions before swapping slot/hand and homes, then emits events after both records are final. The original empty core ends in hand and can go back into HAVBÄCK; no roll is removed, so original stock homes never refill finite paper. F keeps sheet amounts; normal home reset starts seven full rolls. rollreplacetest covers actual shelf pickup/holder touch, atomic state, full/hanging/empty refusals, real mid-pull and fetched-spare reloads, restock and reset. papertest guards both existing pull/tear/flush flows.

Clean shortcut (#514): `src/cheatclean.js` cancels a pending life action/dishwasher job, clears saved Mess spots and temporary spill/shard decals (including the patio), empties all three sorting bins and the vacuum bin, rinses the cloth and removes leaf waste/empty packages/tied bags through Items. Loose toilet paper is cleared while installed roll quantities remain. Reusable dirty dishes lose stains/load markers; empty/part-used dirty glasses are emptied, washed and sent to a free original home when possible. Clean arranged objects and full beverages keep placement/content; a full dirty glass/cup is washed in place. Food still on a plate stays on it; intact food, clothes, hall care, furniture and personal settings are preserved. Original cups use available cabinet slots without refill/duplication; full cupboards retain valid cleaned placements. Legacy lounge glasses record actual sipping as used (kept through their normal keepState/loadKeep) and return only when used and not full. A dirty pan without food goes back to its drawer. Life.flush writes the completed cleanup immediately. No full-home reset/restock is invoked. tools/cheattest.html checks idempotence, inventory audit and actual normal reload alongside life2test's existing dish/programme/waste flows.

Clean-everything shortcut (#1564): the `städa` command (`cleanEverything` in `src/cheatclean.js`) runs the whole `clean` shortcut and then the chores `clean` deliberately preserves. Laundry programmes are cancelled; every garment becomes clean, dry and folded through Items and moves to a free laundry-wardrobe shelf slot (ignoring the leaf, like other shortcuts); without a free slot it stays folded where it lies, and garments already on a shelf stay. Every unmade BedCare unit is made, except the bed the visitor lies in. `HallCare.tidyAll` moves floor jacket/shoes to a free hook, rack or wardrobe rod. Homes are unchanged, so restock never copies anything. The shortcut emits no chore events (`bedMade`, `hallTidied` is suppressed while it runs), so it completes no task goal or bonus. The life record is flushed at the end; `tools/cheattest.html` covers idempotence, task neutrality and a real reload.

Daily tasks (#993, replacing #709 rotation): `TasksManager` randomly shuffles available definitions once per real
local calendar day (`getFullYear/getMonth/getDate`, YYYY-MM-DD). Three unique selected stable ids, including checked
completed tasks, stay fixed through the day. Real calendar rollover is checked by update/read/domain events, including
an open paused game; the simulated clock/played seconds never selects again. Reload after absence creates just the
current day's set, not rewards for absent days. Fewer available definitions remain fewer with an explicit count; saved
same-day selections do not expand when another task is discovered. Definitions can extend the pool without new day logic.

Reading still discovers hall work and lays its original pair out once; chicken still requires pan refusal or actual grill
placement to discover. Discovery persists but never displaces today's task. Already-tidied hall work is excluded on a
later selection, without undoing the visitor's home. A selected chicken challenge keeps an existing raw bird; a cooked/burnt
one renews through the existing `chickenTaskReady` event on the next ordinary update, after all parts restore. A failed
burnt attempt retries with a raw bird in the same daily slot and no task points. Renewed physical state flushes before the
pending daily flag clears; restored already-raw generations are preserved. Chicken identity/surface/cook-state guards remain.

Each task gives its unchanged `SCORE.tasks[id]` first/repeat reward once per local day; the lifetime scale is still a game
design guess. `stats.taskRewardDays` records paid day/id receipts; completed progress and count are saved atomically in the
same `lunden.stats` write. Initial selection and partial progress persist immediately there, so a fast reload cannot reroll
before the home save timer. v3 state also remains in `life.keepPart('tasks')`; old v1/v2 goals/discovery migrate silently,
keeping already-completed goals without retrospective reward. Ordinary home restore prefers the current daily score record.
Only explicit statistics/new-player reset clears that score/day state. The one-mesh 512×640 paper and existing touch/modal,
hints and ordered domain subgoals remain. Whole-set bonus (#994): when exactly three unique selected tasks all have their actual individual paid receipts for
the day, the third award includes `SCORE.taskDayBonus` (15, a game-design *guess* matching the first sandwich/bed reward).
The individual count/receipt, bonus amount/receipt and daily state share a single atomic statistics write. The panel, paper
and badge show “Alla uppdrag avklarade”. Paid day/amount and cumulative bonus points survive reload, stale home and
future config changes; a later real local day may earn its own bonus. A smaller pool and old already-complete v1/v2 tasks
without today’s individual receipts do not earn a retrospective whole-set bonus. A legitimate already-paid #993 v3 set
completed today reconciles its missing bonus once on load/update, without replaying any individual award.


Chicken discovery task (#710): `grillChicken`, titled “Gör något gott av kycklingen”, stays hidden when the note is read.
It appears after an actual refused pan attempt or when the player independently places the bird on the courtyard grill.
This permits discovery by experimentation without requiring a wrong attempt; the detailed route appears only with hints on.
The three goals light the grill, place the raw bird and take the golden bird **from the grill** (no indoor-delivery claim).
Actual `chickenPlaced`, `grilled` and `chickenTaken` events must match the same saved bird generation, grill surface and
cooked/not-burnt state. Raw placement on an already-lit grill also establishes the lighting goal. Pan/other-bird/burnt events
cannot complete it. `SCORE.tasks.grillChicken` gives 45 first / 8 repeat points (*guesses*, issue suggests 40–50 first).
Daily selection and renewal now follow #993 above; completion stays checked instead of refilling. Failed attempts
stay in the same selected task and retry without reward. Loading never awards; a completed task cannot repeat that day.
F preserves the current bird; explicit statistics reset still renews it alongside cleared points.
`tools/grilltaskchecks.js` is shared by `taskstest.html` and the small `grilltasktest.html` fixture. On base `6ff4236`,
34 targeted assertions passed using actual TasksManager, Chicken, Grill, Life and stats; console/page errors were empty.
Those historical #710 checks covered the former refill/cooldown contract. The #993 version retains actual discovery, hints,
pre-lit placement, identity/surface/state, first/repeat reward, partial/completed restoration and reset checks under fixed
daily selection, next-day renewal and same-slot failed-attempt retry. Hall reading no longer displaces any selected task.
The captured shared note CanvasTexture shows three tasks, +45 and checked partial goals. No full apartment startup or
repeat of the existing broad taskstest wrapper was run; its new block invokes these same tested checks.
Final rebase base `3ee6fd7` adds the unrelated bow; the tested task/chicken/grill/stats classes remain unchanged upstream. Main statistics-reset hooks passed syntax review after merging.

#994 validation: the focused zero-WebGL browser passed61/61 / CLI0 after the final rebase, including the single actual
third-task score write, actual bonus reload, stale home, small pool, legacy v1/v2, paid993-v3 upgrade/reload and next-day
award. Temporary config15→99→15 preserved already-earned amounts; nested compact-save39/39, real Chicken/Grill28/28
and statsreset17/17 remained green. The inspected actual panel/paper shows “Alla uppdrag avklarade · +15”. Runtime
`bdb35f745136fbfef4ab14abb1df267c5e9794b6` has changelog787; publication1401-path manifest differs from final native
only by a clarified comment and the new changelog row. Actual Pages38550819077/job115808050376 executed deploy-pages
and reported success2026-10-14T10:37:29.750Z; Worker38550819044/job115808050468 ran Wrangler deploy10:37:28.055Z,
uploaded10:37:31.832Z and deployed10:37:32.241Z, versiona77cc2a3-28c3-475b-bbaa-f3b0a554bb6f. Full raw logs, snapshots,
producers and ownership evidence remain in the orchestration ledger’s `worker-994-artifacts`. No World/GPU/phone run
is claimed. The pre-reconcile native1 passed54/54; native2/final added the legitimate993-upgrade case and passed61/61.
