import { Conversation } from './conversation.js';
import {PicnicClient} from './picnicclient.js';
import {RoofPicnic} from './roofpicnic.js';
import { BouleClient } from './bouleclient.js';

import {Football} from './football.js';
import { RIDE_CRASH } from './config.js';
import {FOOTBALL, ACCOUNT} from './config.js';
import {recordFootball} from './stats.js';
import { OUTDOOR, WALK } from './config.js';
import { GroundPlacement } from './groundplacement.js';
import { finishStartupCaches } from './startupcache.js';
import { DanceTime } from './dancescore.js';
import { stepInfo, stepSurface } from './stepsurface.js';
import { inSandbox } from './sandbox.js'; // #3572
import { pickStep } from './footsteps.js';
import { OutdoorGym } from './outdoorgym.js';
import { GymEffortHUD } from './gymefforthud.js';
import { welcomeSettings, finishWelcome } from './welcome.js';
import { renderPlayingNow } from './playerportraits.js';
import { growGymPump } from './stats.js';
import { pumpSampler } from './gympump.js';
import { saveStats } from './stats.js';
import { recordMovement } from './stats.js';
import { playerLocalStorage as localStorage, playerSessionStorage as sessionStorage } from './playerprofiles.js';
import { KISS, HUG, REACT, SCORE, SQUIRRELS, REACH } from './config.js';
import { crashlog } from './crashlog.js'; // first: its heartbeat and error hooks start before the rest loads (#629; inert without the cloud)
import { CinemaPlayer } from './cinemaplayer.js';
import { CinemaSurface } from './cinemasurface.js';
import { ComputerHub } from './computerhub.js';
import { GameBoards } from './gameboards.js';
import { TVMedia } from './tvmedia.js';
import { Santa } from './santa.js';
import { ChristmasGifts } from './santagifts.js';
import { SantaTV } from './santatv.js';
import { SANTA, tvViewer, computerViewer } from './config.js';
import { cloudUrl } from './cloud.js';
import { AdminReports } from './adminreports.js';
import { ReportCapture } from './reportcapture.js';
import { bindGameViewport, gameView } from './viewport.js';
import { PlantWind, windShadow } from './plantwind.js';
import { CurtainWind } from './curtainwind.js'; // #2198
import { SiteWind } from './sitewind.js';
import { installTightFrustum } from './tightfrustum.js';
import { installSiteInstanceBatch } from './siteinstancebatch.js';
import { installEntrancePlantBatch } from './entranceplantbatch.js';
import { runCheat, cheatList, isCommand } from './cheats.js';
import { cleanHome, cleanEverything } from './cheatclean.js';
import { buildCheatNote } from './cheatnote.js';
import { STAIR_DAYLIGHT, REPORTS, CHEAT_NOTE, LOW_MEMORY, QUALITY, CLOUD_SHADOW, WINDOW_LIGHT, STANDARD, SHADOW_BOX, STARTUP, KITCHEN_TOWEL_MATERIAL, LIGHTING, VIEW_LOD, VIEW_NEAR, BIRDS, WET_GROUND, LEAF_LITTER } from './config.js';
import { fetchStartupJSON } from './startuprecovery.js';
import { lowMemory, appleTouch, recentGraphicsReload, reloadOnContextRestore, freeSceneGeometryCopies, packSceneShaderData, countBufferBytes } from './lowmemory.js';
import { IdleGpu } from './idlegpu.js';
import { decideResourceProfile, resourceProfile, resourceProfileInfo } from './resourceprofile.js';
import { addSceneShadowTiles, installShadowTiles } from './shadowtiles.js';
import { addSceneCarLods, updateCarLods, carLodState } from './viewlod.js';
import { loadBeerShelf } from './beershelfdata.js';
import { BeerShelf } from './beershelf.js';
import { initHudIcons, fitChoiceLabels, setIcon, setPressed, setMenuSwitch, setWeatherIcon, formatTemp } from './hudicons.js';
import {SharedFish} from './sharedfishclient.js';
import * as THREE from 'three';
import { sessionStartLook, keepOlofFace, fixedLookFields, resetLook, nameGetsOlofLook } from './olofname.js';
import { SITE_TREES, POPCORN, FRIES, FISH, THING_SYNC, UNIT_TOP, SITE, COURTYARD, COLORS, LEVELS, DAY, START, PLAYER, JETPACK, DRAWING, STAIR, HOLD, LIFE, REMOTE, REST, DOOR_HEIGHT, TURBO, WEATHER, BREAK, CAR, KITCHEN, LAPTOP, NEST, AUTO_RELOAD, MIELE, CUPS, GARAGE, OLOF, CORE_A, CORE_B, CORE_C, PLAYROOM, BOULE, encodeAvatarLook, encodeAvatarWireLook, decodeAvatarLook, avatarBody, isChildLook } from './config.js';
import { wetEnv } from './avatarweather.js';
import { lampHeight } from './lamplit.js';
import { lampLight } from './avatarlight.js'; // #2039: the street lamps on the avatars
import { AVATAR_LIGHT, HEDGEHOGS, SCOOTER } from './config.js';
import { setupAvatarCustomizer, openAvatarCustomizer, closeAvatarCustomizer, isAvatarCustomizerOpen } from './customizer.js';
import { MieleHeld, HeartFireworks } from './miele.js';
import * as showFireworks from './fireworks.js';
const DRAWING_COLORS = DRAWING.colors;
initHudIcons();
import { buildWorldSliced } from './world.js';
import { installLoft, fitsDesk } from './loftbed.js';
import { installShape } from './pieceshape.js';
import { CONFIG_IDS } from './piececonfig.js';
import { ConfigureView } from './configureview.js';
import { photoGlow } from './furniture.js';
import { InteractionOutline } from './interactionoutline.js';
import { Laundry } from './laundry.js';
import { Watering } from './watering.js';
import { TableSetting } from './tablesetting.js';
import { BedCare } from './bedcare.js';
import { HallCare } from './hallcare.js';
import { CrashClock, crashView } from './ridecrash.js';
import { Rearrange } from './rearrange.js';
import { Copies } from './copies.js';
import { plantPieces } from './plantpieces.js';
import { StorageView } from './storageview.js';
import { StoragePile } from './storagepile.js';
import { Player, inPoly, crosses } from './player.js';
import { waterYAt, riverAt, riverPath, deckAt } from './riverbridge.js';
import { Fall } from './fall.js';
import { StatsPanel } from './statspanel.js';
import { respawnOutdoors } from './respawn.js';
import { SharkHunt } from './sharkhunt.js';
import { FALL } from './config.js';
import { setupTouch } from './touch.js';
import { setupTouchLayout } from './touchlayout.js';
import { watchForUpdates, BUILD } from './version.js';
import { CatSpawner, VARIANTS, BREEDS, kittenName, MieleDaily } from './cat.js';
import { figureHooks as catFigures, setPhone } from './catfigure.js';
import { metalNearness } from './rainsurface.js'; // #2200
import { riverBabbleParams, cityHumParams, distToPolyline } from './ambientbed.js'; // #2190
import { initAudio, sfx, toggleMuted, isMuted, updateListener, setRoomZone, setAcousticWorld, updateOcclusion, setWindPower, audioParts } from './audio.js';
import { windSoundParams, gustAt, windStrength, treeNearness } from './windsound.js'; // #2177: the wind's sound
import { WIND_SOUND, SEASON, BIRD_SONG, AMBIENT_BED } from './config.js';
import { BirdSong } from './birdsong.js'; // #2178: bird song and gull calls by time of day, season and weather
import { sunTimes } from './daycycle.js';
import { reverbZone } from './roomreverb.js';
let roomZoneClock = 0;
import { stairHeight, stairUnderside } from './stairs.js';
import { rugLift } from './rugs.js';
import { loadChangelog, retryChangelog, renderChangelog, buildNote, scrollNote } from './changelog.js';
import { loadTodo, buildTodoNotes } from './todo.js';
import { recordBest } from './stats.js';
import { setScoreElement, totalScore, ownScore, stats, keepMieleDay, awardTarget, bump, awardLove, badge, catFound, keepCatCounts, secretFound, renderStats, resetStats, visitRoom, setRoomTotal, setBadgeElement, penalize, recordFishCaught, keepStatsNow, foundOutdoorCat } from './stats.js';
import { huntText } from './outdoorcathunt.js';
import { MAX_LEVEL as MEDAL_MAX_LEVEL } from './medalcatalog.js';
import { FishQuest } from './fishquest.js'; // #1754: the hidden fishing quest
import { Compass } from './compass.js';
import { Measure } from './measure.js';
import { cloudTexture, groundY, renderedTerrainY, parkGround, lampGroundY, treeFeet, southTreeFeet, aoTrees, treeForms } from './surroundings.js';
import { Squirrels } from './squirrels.js';
import { Mussels } from './mussels.js';
import { Hearts } from './pingping.js'; // #1946: the hearts of a fed fish
import { Ducks } from './ducks.js';
import { Digging } from './digging.js'; // #3572
import { Hedgehogs } from './hedgehogs.js';
import { OutdoorCats } from './outdoorcats.js';
import { catHabitatFree, createCatGround } from './cathabitat.js';
import { skirtTop as catSkirtTop } from './edgebackdrop.js';
import { EDGE_BACKDROP as CAT_EDGE, OUTDOOR_CATS } from './config.js';
import { Footprints } from './footprints.js';
import { SHOE, PAW } from './footprinttrail.js';
import { RiverFish } from './riverfish.js';
import { Fishing } from './fishing.js'; // #1753: the rod under the road bridge, bites and caught fish
import { onRoad, onWalk, onVehicle, samples as roadSamples } from './roads.js';
import { onParkPath } from './riverpark.js';
import { bindGroundAOShadow } from './groundao.js';
import { Jetpack } from './jetpack.js';
import { DeathScene, fallHeading } from './deathscene.js'; // #3476
import { FlightCamera } from './flightcamera.js'; // #3475: the flight in the third person
import { SpiderSuit } from './spidersuit.js';
import { DayCycle } from './daycycle.js';
import { Flare } from './flare.js';
import { Birds } from './birds.js';
import { Balloon } from './balloon.js';
import { makeBalloonBeers } from './balloonbeer.js';
import { Paddock } from './paddock.js';
import { WallClock, ClockPanel } from './wallclock.js';
import { TimeSync } from './timesync.js'; // #1774
import { Patio, buildStringLights } from './patio.js';
import { updateReflections, reflectors, mirrorTarget } from './reflections.js';
import { RoomProbe, probeZone, daylightBand, windowReflect } from './roomprobe.js';
import { ROOM_PROBE } from './config.js';
import { WarmUp } from './warmup.js';
import { loadingStep, loadingYield } from './loadingstep.js';
import { Quality } from './quality.js';
import { stairDayUniforms, dayBlend } from './stairdaylight.js'; // #2183
import { QualitySetting } from './qualitysetting.js';
import { HitchLog } from './hitchlog.js';
import { applySeason, registerSeasonal, registeredTrees } from './seasons.js';
import { SnowCover, snowState, calendarCover } from './snowcover.js';
import { FrostCover } from './frost.js'; // #2195
import { buildSnowShelter } from './snowground.js';
import { snowCapUniform, snowCapOn } from './snowcap.js';
import { updateInstanceLods } from './lod.js';
import { siteTrees } from './sitetrees.js'; // #3585
import { houseScreens, screensFrom } from './occlusion.js';
import { husLLayout } from './exterior.js';
import { ChristmasSeason } from './christmas.js';
import { NewYear, glassesOut } from './newyear.js';
import { saveResume, saveSession, takeResume } from './resume.js';
import { saveWorld, loadWorld, hasRestoredBicycleHand } from './keep.js';
import { lifeDev, devScenario, Life } from './life.js';
import { LifeShare, LifeParts, MessShare } from './lifeshare.js';
import { DishProgramme } from './dishwasher.js';
import { buildDropoff } from './waste.js';
import { shownRows } from './actions.js';
import { buildStores } from './stores.js';
import { clearLocalHome, takeResetDone, takeResetHideMenu, RESET_HIDE_MENU } from './reset.js';
import { Rest, chooseSpot } from './rest.js';
import { SlideRide } from './slidemovement.js';
import { restState, closedSeatFitLook } from './remote-pose.js';
import { Saber } from './saber.js';
import { buildToys } from './toys.js';
import { Remote } from './remote.js';
import { Book } from './book.js';
import { Eggs } from './eggs.js';
import { Pan } from './pan.js';
import { OvenTray } from './oventray.js'; // #1887: oven food lies on a tray you take out and slide back in
import { Toaster } from './toaster.js';
import { buildSillPots } from './plants.js';
import { Chicken } from './chicken.js';
import { SmokeAlarm } from './hood.js';
import { Grill } from './grill.js';
import { Sausages } from './sausages.js';
import { Microwave, nameHeated } from './microwave.js';
import { Power } from './power.js';
import { buildScooters, Screwdriver } from './scooters.js'; // #2229: the e-scooters and the screwdriver that tunes them
import { VehicleSync, bicycleVehicle, jetpackVehicle } from './vehiclesync.js'; // #3593: left and ridden vehicles, the same for everybody
import { ScooterTuning } from './scootertuning.js'; // #3473: tuned for everybody, for half an hour
import { newJump, trackJump, jumpCm, newSlowMo, slowMoStep, chaseCamera, kmh } from './scootermotion.js';
import { Sonos } from './sonos.js';
import { DetailCuller } from './detail.js';
import { BlindPanel } from './blinds.js';
import { Turbo } from './turbo.js';
import { Beer } from './beer.js';
import { buildThings, toastHandler, Glass } from './things.js';
import { buildSecret } from './secret.js';
import { Hand, handLook } from './hand.js';
import { HandWash } from './handwash.js';
import { Milk } from './milk.js';
import { BeerCan } from './beercan.js';
import { buildCups } from './cups.js';
import { buildFish, FishFinger } from './fishfingers.js';
import { ToiletPaper } from './toiletpaper.js';
import { AirFryer } from './airfryer.js';
import { CookStores } from './cookstores.js'; // #1881: sausages in the air fryer and on the oven tray
import { cookRefusal } from './cookrules.js'; // #1881 / #1887: one cooking rule, each food where it sensibly cooks
import { buildFries, FriesBunch } from './fries.js';
import { Vacuum } from './vacuum.js';
import { Cloth } from './cloth.js';
import { TasksManager } from './tasks.js';
import { buildCoffeeJar } from './coffeejar.js';
import { FruitBowl } from './fruit.js';
import { Drawing } from './drawing.js';
import { CatCalendar, CalendarPanel } from './calendar.js';
import { heldItem, handBusy, setHeld, isStowed, selectSlot, cycleSlot, inventoryTick, inventorySlots } from './holdable.js';
import { InventoryHUD, INVENTORY_KEYS } from './inventoryhud.js'; // #1954: the five places and their row in the HUD
import { heldCategory } from './heldcategory.js';
import { Tap, animateWater } from './water.js';
import { ShowerMoisture } from './showermoisture.js'; // #2189: steam, a misted mirror and wet tiles after a shower
import { snapshot } from './catphoto.js';
import { BinderPanel } from './catbinder.js';
import { registry, catEntryId } from './bestiary.js';
import { BestiaryCollection } from './bestiarystore.js';
import { BestiaryPhotoQueue } from './bestiaryphotos.js';
import { BestiaryImages } from './bestiaryimages.js';
import { connectBestiary, discoverCreature } from './bestiaryevents.js';
import { BESTIARY, REARRANGE } from './config.js';
import { BestiaryObserver, observable } from './bestiaryworld.js';
import { withStore as idbWithStore } from './idb.js';
import { Lights } from './lights.js';
import { VisitLights } from './visitlights.js';
import { WindowLight, homeRegion, visitRegion } from './windowlight.js';
import { SunDust } from './sundust.js'; // #2152: the windows' sky light indoors (patches three's lights chunks at import)
import { setupInstall } from './install.js';
import { Marks } from './marks.js';
import { Breaker } from './breaking.js';
import { Target } from './target.js';
import { Car } from './car.js';
import { Garage } from './garage.js';
import { DJInput } from './djinput.js';
import { Playroom } from './playroom.js';
import { Core } from './core.js';
import { CoreHouse } from './corehouse.js';
import { OlofDriver } from './olof.js';
import { Greetings } from './greet.js';
import { Nests } from './nest.js';
import { LightModes } from './lightmodes.js';
import { Weather } from './weather.js';
import { RoofSteam } from './roofsteam.js'; // #2204: shared cold roof condensation
import { paintDetail } from './paintsurface.js';
import { GroundWetness, bindWetSky } from './wetground.js';
import { LeafLitter, litterRoads } from './leaflitter.js';
import { createRealWeather } from './realweather.js';
import { Posters, HeldDrawing, paperOnly } from './posters.js';
import { PaperBalls } from './paperball.js';
import { Cloud } from './cloud.js';
import { Boards } from './boards.js';
import { Medals } from './medals.js'; // #1711
import { Leaderboard } from './leaderboard.js';
import { account, accountReady } from './account.js';
import { Presence } from './presence.js';
import { heldCatState } from './ghostcat.js';
import { FrameRate } from './fps.js';
let resetFrameRate = () => {}; // safe before the HUD is initialized during startup
import { Ghosts, Ghost } from './ghosts.js';
import { Combat } from './combat.js';
import { Bow, Arrows } from './bow.js';
import { Harpoon } from './harpoon.js'; // #1953: the harpoon gun in the box by Höje å
import { buildMailbox, mailboxGround } from './mailbox.js'; // #1706: the yellow letterbox and the binoculars
import { buildElCabinet } from './elcabinet.js'; // #1707: the electrical cabinet with the spray cans
import { Graffiti, collisionHit } from './graffiti.js'; // #1707: the spray paint (72 h, local)
import { DoorSync } from './doorsync.js';
import { ThingShare } from './thingshare.js'; // #1975: loose things the players share
import { drinkData, readDrink, cupData, readCup } from './thingcontents.js'; // #1976: what a shared vessel carries
import { helperKey, newHelperKey, cleanGoal } from './choresync.js'; // #1976: the day's chores shared between the players // #1775: doors opened / shut, seen by the other players
import { GraffitiSync } from './graffitisync.js'; // #1724: … shared with the other players
import { farWalls, swimWater, swimBedY } from './farwalk.js'; // (#1707: the paint's surfaces on phones; #1943: who swims)
import { current as riverCurrent } from './swim.js';
import { DiveLook } from './divelook.js'; // #1944: the view under the surface
import { RiverFlora } from './riverfloraview.js'; // #1956: stones, ribbon weed and water lilies in Höje å
import { ValleyVeils } from './valleymist.js'; // #2187: low mist veils over Höje å
import { RiverDriftSurface, RiverDriftUnder, driftRiver } from './riverdriftview.js'; // #1952: flecks drifting downstream on Höje å, specks under its surface
import { DiveAir } from './diveair.js'; // #1949: the air while diving: meter, warning, drowning
import { Chat } from './chat.js';
import { COMBAT, CHAT, GHOSTS, TOUCH, NEW_YEAR, TOAST, TOAST_LINES, SOUNDS } from './config.js';
import { Basketball, Hoop } from './basket.js';
import { Mess } from './mess.js';
import { readTestMode, makeTestController } from './testmode.js';

const overlay = document.getElementById('overlay');
const menuSettings = welcomeSettings();
// Start the bounded shelf read while the renderer and plan are prepared; dev scenarios use only the prepared snapshot.
const beerParams = new URLSearchParams(location.search);
const beerShelfData = loadBeerShelf({ endpoint: beerParams.get('beers') || undefined, refresh: !beerParams.has('life') || beerParams.has('beers'), persist: !beerParams.has('life') });
const loadingEl = document.getElementById('loading');
const skipWarmUp = (/HeadlessChrome/.test(navigator.userAgent) || readTestMode() !== null) && !new URLSearchParams(location.search).has('warm'); // `&test` (#703) skips it too
let startupSceneReady = skipWarmUp; // the loading cover stays until a complete visible render: phones (#697) and desktops (#3386: #3314 compiles in slices, nothing but the sky is drawn meanwhile)
function hideLoading() {
  if (!startupSceneReady) return;
  finishWelcome();
  if (!loadingEl || loadingEl.hidden) return;
  loadingEl.classList.add('done');
  setTimeout(() => { loadingEl.hidden = true; }, 400);
}
const hud = document.getElementById('hud');
const levelEl = document.createElement('div'); levelEl.id = 'level'; // the clock (the room name is gone, #674; it stays in data-place for tests), inside the #score badge (#660)
const weatherEl = document.createElement('span'); weatherEl.id = 'weather'; // the weather symbol, leftmost in it
const tempEl = document.createElement('span'); tempEl.id = 'temp'; // the outdoor temperature beside it (#674)
const promptEl = document.getElementById('prompt');
const actionBtn = document.getElementById('action');
const pauseBtn = document.getElementById('pause');
// iPhone: "add to home screen" first (&install shows the sheet anywhere, for screenshots)
setupInstall({ force: new URLSearchParams(location.search).has('install') });

const TEST = readTestMode(); // `&test` (#703, src/testmode.js): cheap drawing for headless tests, the game itself unchanged
loadingStep('Startar 3D-grafiken', 0.1); // names a failed WebGL context in the startup error view (#1132)
const recoverGraphics = appleTouch && recentGraphicsReload();
const shadowLimit = recoverGraphics ? 512 : (lowMemory ? LOW_MEMORY.shadowMapSize : 2048);
const renderer = new THREE.WebGLRenderer({ antialias: !TEST && !appleTouch, alpha: true });
// Phones and tablets get a smaller memory footprint (LOW_MEMORY, src/lowmemory.js): iOS otherwise kills the tab.
if (lowMemory) renderer.capabilities.maxTextureSize = Math.min(renderer.capabilities.maxTextureSize, LOW_MEMORY.maxTextureSize);
// #1511: the startup resource profile is fixed here, before the house's first fetch/build (src/resourceprofile.js).
decideResourceProfile(renderer.capabilities.maxTextureSize);
const MAX_PIXEL_RATIO = Math.min(window.devicePixelRatio, 1.5, recoverGraphics ? 1 : lowMemory ? LOW_MEMORY.maxPixelRatio : Infinity);
const bufferBytes = countBufferBytes(renderer.getContext()); // for the crash report (#3404)
const idleGpu = new IdleGpu(renderer, bufferBytes, new URLSearchParams(location.search).has('noidlegpu') ? { on: false } : {}); // #3418 (phones); innermost, before the culling wraps render
renderer.setPixelRatio(MAX_PIXEL_RATIO);
renderer.shadowMap.enabled = !TEST;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 1.0;
renderer.domElement.id = 'game-canvas';
document.body.prepend(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(COLORS.sky); // replaced by the day-cycle sky
scene.fog = new THREE.Fog(COLORS.sky, SITE.south.view.fogNear, SITE.south.view.fogFar);

const camera = new THREE.PerspectiveCamera(PLAYER.fov, 1, 0.05, SITE.south.view.cameraFar);
camera.rotation.order = 'YXZ';
// Safe during construction, before the warm-up and phone-cover policy exist.
let deferViewportResize = () => false;
const viewportBinding = bindGameViewport(renderer, camera, { deferResize: () => deferViewportResize() });
const compass = new Compass(camera, document.getElementById('compass'));

// Daylight: sky, ambient and a shadowless north-east fill; DayCycle sets their intensities (LIGHTING.sky, #1073)
const SKY = LIGHTING.sky;
const hemi = new THREE.HemisphereLight(SKY.hemi.sky, SKY.hemi.ground, SKY.overcast.hemi);
const ambient = new THREE.AmbientLight(0xffffff, SKY.overcast.ambient);
scene.add(hemi, ambient);
const fill = new THREE.DirectionalLight(SKY.fill.color, SKY.overcast.fill);
fill.position.set(...SKY.fill.pos);
scene.add(fill);

const params0 = new URLSearchParams(location.search);
const noSelfBody = params0.has('noselfbody'); // #2145: no own body while standing/walking (debug / if it disturbs)
// The quality level and its pixel ratio are settled before the house is built (#1160): a later setPixelRatio
// reallocates the drawing buffer after the house is built: one ~12 s block on phones.
const shotMode = new URLSearchParams(location.search).has('shot'); // screenshots: always full resolution
const pinned = params0.has('quality') ? +params0.get('quality') : (TEST ? 0 : shotMode ? QUALITY.levels - 1 : null);
// #1512: Ultra (QUALITY index `levels`) only where its resources may be allocated: never on phones or the light profile.
const ultraAllowed = !lowMemory && !TEST && resourceProfile() === 'full';
const quality = new Quality({ start: pinned ?? (lowMemory ? QUALITY.startLowMemory : QUALITY.levels - 1), top: ultraAllowed ? QUALITY.levels : QUALITY.levels - 1, remember: pinned === null });
new QualitySetting(quality, { level: document.getElementById('quality-level'), fps: document.getElementById('quality-fps'), note: document.getElementById('quality-note') }, { pinned: pinned !== null });
quality.register('resolution', { // the canvas's pixel ratio (a step reallocates the drawing buffer once)
  apply: (l) => { const r = Math.max(QUALITY.minPixelRatio, MAX_PIXEL_RATIO * QUALITY.pixelRatio[l]); if (Math.abs(renderer.getPixelRatio() - r) > 1e-3) renderer.setPixelRatio(r); },
  state: () => `px ${renderer.getPixelRatio().toFixed(2)}`, cost: 'fill rate: every pixel of every pass', kind: 'gpu' }); // #1510: held on a CPU-bound step
loadingStep('Hämtar planritningen', 0.15); // loading steps on the card (#1130)
const plan = await fetchStartupJSON('data/plan.json', { timeout: STARTUP.planTimeout });
// Finish network/cache callbacks before CPU-heavy construction can starve them past their existing deadlines.
await beerShelfData;
await loadingStep('Bygger huset', 0.25); // each awaited step paints once before the long synchronous block (#1130)
const world = await buildWorldSliced(plan, (share) => loadingYield(0.25 + 0.17 * share)); // in parts, the heartbeat painted between them (#1133)
scene.add(world.object);
const paddock = params0.has('nopaddock') ? null : new Paddock({ scene, camera, ground: parkGround, trees: treeFeet, lowMemory }); // #1280: the fenced pony paddock and its two ponies (southbackdrop.js's far ground level)
if (paddock) paddock.onPet = () => bump('ponyPets'); // #1320: a pat of a pony is worth a point
await loadingYield(0.43);
const garage = world.garage = new Garage(); // the garage and the förråd under the courtyard (#357)
await loadingYield(0.46);
if (garage.bicycles) world.bicycles.push(...garage.bicycles);
if (garage.storageBicycles) world.bicycles.push(...garage.storageBicycles);
// #2229: the e-scooters on the pavements (one instanced draw call; fewer on phones), ridden through the bicycle's Player path
const scooters = buildScooters({ scene, ground: (x, z) => Math.max(groundY(x, z), renderedTerrainY(x, z)), ok: (x, z) => onWalk(x, z, -0.35) && !onVehicle(x, z, 0.6),
  roads: SITE.roads, samples: roadSamples, lowMemory });
world.bicycles.push(...scooters.scooters);
scooters.tuning = new ScooterTuning({ scooters: scooters.scooters }); // (its `send` comes with the players' room, below)
scooters.tuner.onDone = (sc) => { bump('scooterTunes'); scooters.tuning.use(sc); }; // (its badge says it is tuned)
const cheatNote = await buildCheatNote(garage, () => showCheatNote(true));
scene.add(garage.object, garage.blackout, garage.door.object, garage.parkObject); // (+ its door, #358)
const playroom = world.playroom = new Playroom(); // #1319: the playhouse's secret children's room, hidden (and undrawn) until you go in
playroom.billiards.onEvent = (text) => badge(text, false); // #1354: the rules' verdict after each stroke
world.boule.onEvent = (text) => badge(text, false); // #1370: the pétanque rules' verdict when a throw comes to rest
scene.add(playroom.object);
await loadingYield(0.47);
const core = world.core = new Core(); // Hus L's stairwell and lift by the portik (#415)
const coreA = core.attach(new CoreHouse(CORE_A)); // … and Hus A's, from its courtyard entrance down to the basement (#637)
const coreB = core.attach(new CoreHouse(CORE_B)), coreC = core.attach(new CoreHouse(CORE_C)); // … and Hus B's, Hus C's (#638, #639; the order is the saved lifts' order, keep.js)
scene.add(core.object);

// Sun from the south-west (north = the entrance side, −z). Shadows cover the house + patio.
const sun = new THREE.DirectionalLight(0xfff1dc, SKY.overcast.sun);
const cx = world.size.x / 2, cz = world.size.z / 2;
sun.position.set(cx - 10, 16, cz + 18);
sun.target.position.set(cx, 0, cz);
sun.castShadow = true;
sun.shadow.mapSize.setScalar(shadowLimit);
Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, near: 1, far: 60 });
sun.shadow.bias = -0.0005;
sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);
bindGroundAOShadow(sun.shadow.matrix); // the distant ground shadows fade out where the shadow map covers (#1079)
// The shadow map is only redrawn when it can have changed (#48): the sun moved > 0.2°, something
// was just opened/closed (doors, lids … swing for ~1 s), or at least twice a second.
renderer.shadowMap.autoUpdate = false;
// #1100: on phones a hold (every "Använd") redrew the whole shadow map in EVERY frame for 1.5 s (~1 → 30-60 shadow passes
// per second, each ~600-850 draw calls); the iPhone reports lose the WebGL context within seconds of such a tap. There a
// held shadow is redrawn at most every LOW_MEMORY.shadowHoldEvery s, plus once after the hold so the final pose is drawn.
const shadowState = { dir: new THREE.Vector3(), hold: 0, age: Infinity, pending: false };
const shadowHoldEvery = lowMemory ? LOW_MEMORY.shadowHoldEvery : 0; // 0 = every frame (desktop, unchanged)
function updateShadows(dt) {
  const dir = new THREE.Vector3().subVectors(sun.position, sun.target.position).normalize();
  shadowState.hold -= dt;
  shadowState.age += dt;
  const maxAge = QUALITY.shadowInterval[quality.level];
  const held = shadowState.hold > 0;
  if (shadowHoldEvery && held) shadowState.pending = true;
  const holdDue = shadowHoldEvery ? shadowState.pending && shadowState.age >= shadowHoldEvery : held;
  // #1192: spooling the wall clock (1.5 h/s) moves the sun > 0.2° every frame; on phones that redrew the shadow map every
  // frame too (iPhone report: 18–20 passes / 2 s, then a lost context). There the sun's redraws share the hold's pace.
  const sunDue = dir.angleTo(shadowState.dir) > 0.0035 && shadowState.age >= shadowHoldEvery; // desktop: 0 = every frame
  if (holdDue || shadowState.age > maxAge || sunDue) {
    if (hitch.enabled) hitch.frameInfo.shadowWhy = holdDue ? 'hold' : shadowState.age > maxAge ? 'age' : 'sun';
    renderer.shadowMap.needsUpdate = true;
    frameDiag.passes++; frameDiag.held += holdDue ? 1 : 0; // shadow redraws since the last crash heartbeat (#1100)
    shadowState.dir.copy(dir);
    shadowState.age = 0;
    shadowState.pending = shadowHoldEvery > 0 && held; // still moving: one more redraw after it stops
  }
}

// Changelog: only on the note on the freezer (the visitor finds it there, #40)
const changelog = await loadChangelog();
const note = buildNote(changelog);
scene.add(note.object);
// the note sits on the freezer door and swings with it (#161); E on it still reads it (it is nearer than the door)
const freezer = world.lids.find((l) => l.kind === 'fridge' && l.freezer);
if (freezer) { freezer.door.updateWorldMatrix(true, false); freezer.door.attach(note.object); }
const noteEl = document.getElementById('note');
renderChangelog(document.getElementById('note-list'), changelog);
if (!changelog.fresh) retryChangelog((list) => { note.refresh(list); renderChangelog(document.getElementById('note-list'), list); }); // #655
// the open issues as post-its on the fridge door (#340); only a teaser, nothing to read up close (#431)
const todo = buildTodoNotes(await loadTodo(), world.lids.find((l) => l.kind === 'fridge' && !l.freezer));
const binderEl = document.getElementById('binder-view');
let reading = false;
let football = null; // #1853 gameplay attaches to the independently built static world feature

let sharedFish = null; // #1855 discrete caught-fish handovers, attached after Ghosts exists
let onEditPointerUnlock = null;
let binderPanel = null, binderFreed = false; // the animal binder's panel (#1848, previously the cat binder) frees the mouse to click its buttons
function showBinder(show, byKey = 'E') {
  reading = show;
  binderPanel.show(show);
  player.keys.clear();
  if (show && locked) { binderFreed = true; document.exitPointerLock(); }
  if (!show && binderFreed) {
    binderFreed = false;
    if (byKey === 'Escape') { overlay.hidden = true; armEl.hidden = false; } // Esc can't grab the mouse: click to go on
    else canvas.requestPointerLock();
  }
}
document.getElementById('binder-close').addEventListener('click', () => showBinder(false, 'button'));
document.addEventListener('keydown', (e) => { // the binder panel's keys, with or without pointer lock
  if (!binderPanel?.open) return;
  if (e.code === 'KeyE' || e.code === 'Escape') { e.preventDefault(); if (!binderPanel.back()) showBinder(false, e.code); } // the photo / question layers close first (#1257)
  else if (binderPanel.key(e.code)) e.preventDefault();
  e.stopImmediatePropagation();
}, true);
function showTaskNote(show, byKey = 'E') {
  reading = show;
  tasks.showUI(show);
  player.keys.clear();
  touch.analog.x = touch.analog.y = 0;
  if (show) {
    sfx.paper(taskCard.object.getWorldPosition(new THREE.Vector3()));
    if (locked) { binderFreed = true; document.exitPointerLock(); }
    tasks.closeBtn.focus();
  } else if (binderFreed) {
    binderFreed = false;
    if (byKey === 'Escape') { overlay.hidden = true; armEl.hidden = false; }
    else canvas.requestPointerLock()?.catch(() => { armEl.hidden = false; });
  }
}
document.addEventListener('keydown', (e) => {
  if (document.getElementById('task-note').hidden) return;
  if (e.code === 'KeyE' || e.code === 'Escape') { e.preventDefault(); showTaskNote(false, e.code); }
  else if (scrollNote(document.querySelector('#task-note .paper'), e.code, e.shiftKey)) e.preventDefault();
  e.stopImmediatePropagation();
}, true);
function showNote(show) {
  if (!show && cinema.open) { cinema.close(); return; }
  if (!show && computerHub.open) { computerHub.close(); return; }
  if (!show && tvMedia.open) { tvMedia.close(); return; }
  if (!show && !tasks.modalEl.hidden) { showTaskNote(false); return; }
  if (!show && !binderEl.hidden) { showBinder(false); return; }
  if (!show && clockPanel.open) { showClock(false); return; }
  if (!show && sonos.open) { showSonos(false); return; }
  if (!show && calPanel.open) { showCalendar(false); return; }
  if (!show && blindPanel.open) { showBlind(null); return; }
  if (!show && book.reading) { showBook(false); return; }
  if (!show && viewing) { showPoster(null); return; }
  if (!show && isAvatarCustomizerOpen()) { closeAvatarCustomizer(); return; }
  reading = show;
  if (show) notePaper.scrollTop = 0;
  noteEl.hidden = !show;
  player.keys.clear();
  if (show) sfx.paper(note.object.getWorldPosition(new THREE.Vector3()));
}
document.getElementById('note-close').addEventListener('click', () => showNote(false));
const notePaper = noteEl.querySelector('.paper');
// under pointer lock the wheel goes to the canvas: pass it on to the open note (#275)
document.addEventListener('wheel', (e) => { if (locked && !noteEl.hidden) notePaper.scrollTop += e.deltaY * (e.deltaMode === 1 ? 40 : 1); }, { passive: true });

const lights = new Lights(scene, world, { quality, lowMemory });
const visitLights = new VisitLights(scene, world.units); // the visitable flats' ceiling lamps and switches (#620)
for (const u of world.units) u.buildMid(); // #1965: their merged mid level (after the lamps and switches are in them)
const windowLight = new WindowLight([homeRegion(world), ...world.units.map(visitRegion)]); // #2152: each window a soft sky source indoors
const sunDust = new SunDust({ scene, windows: windowLight, roomAt: (level, x, z) => world.roomMaps[level]?.at(x, z), lowMemory }); // #2206
const lookDir = new THREE.Vector3(); // (the light pool prefers lamps in front, #276)
// every visit starts at the browser's own time and date (#95), or ?time=HH (e.g. ?time=21.5) / ?month=1–12 /
// ?day=1–31 (with ?month alone the date is the 15th)
const now = new Date();
const newYearDebug = params0.has('newyear'); // ?newyear: 23:59:45 on 31 December, just before the TV countdown (#1199)
const startHour = params0.has('time') ? Number(params0.get('time')) : newYearDebug ? NEW_YEAR.debugHour : now.getHours() + now.getMinutes() / 60 + now.getSeconds() / 3600; // (with the seconds: without them every visit ran up to a minute behind the real clock, so the New Year countdown (#1239) started late and out of step with other players)
const month = params0.has('month') ? Number(params0.get('month')) : newYearDebug ? 12 : now.getMonth() + 1;
const date = params0.has('day') ? Number(params0.get('day')) : newYearDebug ? 31 : params0.has('month') ? 15 : now.getDate();
const day = new DayCycle({ scene, camera, renderer, lights: { sun, hemi, ambient, fill }, clouds: cloudTexture(), startHour, month, date, year: params0.has('year') ? Number(params0.get('year')) : now.getFullYear() }); // (&year= with &month= &day=: a date in another year, #674)
siteTrees.setMonth(month); // #3585: the month's leaves grow beside the page while the rest is built
const weather = new Weather(scene, camera, day, params0.get('weather')); // rain in spring and autumn, thunder in late summer (#248)
const roofSteam = new RoofSteam({ scene, camera, weather, day, phone: lowMemory });
const groundWet = new GroundWetness(weather, day); // #2099: wet ground in and after rain (shared uniform of the ground materials)
bindWetSky(day.uniforms.uHorizon.value, day.uniforms.uZenith.value);
const leafLitter = new LeafLitter({ trees: () => aoTrees, roads: () => litterRoads(SITE.roads, roadSamples) }).register(); // #2105: fallen autumn leaves on the ground (month-driven shared uniforms)
const balloon = new Balloon({ scene, camera, forced: params0.has('balloon') }); world.balloon = balloon; // #1646: the hot-air balloon above the cloud deck (hidden / no work outside its scheduled window)
// #2129: where the birds may land — only surfaces the world already has (src/birdflock.js checks each spot on them)
function birdSources() {
  const C = COURTYARD, inR = (r, x, z, m = 0) => x > r.x0 - m && x < r.x1 + m && z > r.z0 - m && z < r.z1 + m;
  const sw = C.swing, sl = C.slide, busy = [...C.paths, ...C.sandboxes, ...C.pergolas, ...C.beds, C.playhouse, C.boule,
    { x0: sw.x - sw.len / 2 - 0.3, x1: sw.x + sw.len / 2 + 0.3, z0: sw.z - sw.spread - 0.3, z1: sw.z + sw.spread + 0.3 }, { x0: sl.x - 0.6, x1: sl.x + sl.len + 0.6, z0: sl.z - 0.6, z1: sl.z + 0.6 },
    ...C.benches.map((b) => ({ x0: b.x - 1, x1: b.x + 1, z0: b.z - 1, z1: b.z + 1 }))];
  const rails = [];
  for (const p of C.pergolas) for (const x of [p.x0, p.x1]) rails.push([x, parkGround(x, p.z0) + 2.85, p.z0 - 0.3, x, parkGround(x, p.z1) + 2.85, p.z1 + 0.3]); // the long side beams (courtyard.js)
  const wb = SITE.riverPark.woodBridge, [[ax, az], [bx, bz]] = wb.ends, l = Math.hypot(bx - ax, bz - az), nx = -(bz - az) / l, nz = (bx - ax) / l, ry = wb.deckY + wb.rail + wb.railSize / 2;
  for (const s of [-1, 1]) rails.push([ax + nx * s * wb.width / 2, ry, az + nz * s * wb.width / 2, bx + nx * s * wb.width / 2, ry, bz + nz * s * wb.width / 2]); // the park bridge's handrails (riverpark.js)
  const bank = [];
  for (let i = 1; i < riverPath.length; i++) { // gulls on the river's banks: every 9 m along, both sides, on dry ground
    const [x0, z0] = riverPath[i - 1], [x1, z1] = riverPath[i], n = Math.ceil(Math.hypot(x1 - x0, z1 - z0) / 9);
    for (let k = 0; k < n; k++) {
      const cx = x0 + (x1 - x0) * k / n, cz = z0 + (z1 - z0) * k / n, r = riverAt(cx, cz);
      for (const side of [-1, 1]) {
        const x = cx + r.nx * side * (r.width / 2 + 1.2), z = cz + r.nz * side * (r.width / 2 + 1.2), y = parkGround(x, z);
        if (y > waterYAt(x, z) + 0.2 && deckAt(x, z) === null && !onRoad(x, z, 1)) bank.push({ x, y, z });
      }
    }
  }
  const houses = SITE.blocks; // Hus A–C…: no perch inside or within 0.6 m of their walls (their roofs are not walkable surfaces)
  return { crowns: aoTrees, roofs: world.roofs, rails, bank, groundY: parkGround, topAt: (x, z) => world.roofs.topAt(x, z),
    clear: (x, z) => !houses.some((h) => inR(h, x, z, 0.6)),
    groundOk: (x, z) => !busy.some((r) => inR(r, x, z, 0.15)) && !onParkPath(x, z, 0.3) && !onRoad(x, z, 0.5) && squirrelWalkOk(x, z),
    patches: (f) => [...(f.gravel ? C.gravel.map((g) => ({ kind: 'gravel', ...g })) : []), ...(f.lawns ?? []).map((g) => ({ kind: 'grass', ...g })),
      ...(f.glades ? SITE.riverPark.glades.map((g) => ({ kind: 'grass', poly: g.polygon })) : [])] };
}
function squirrelWalkOk(x, z) { const r = riverAt(x, z); return r.distance > r.width / 2 + 1 || parkGround(x, z) > waterYAt(x, z, r) + 0.3; } // dry land
const birdCatPool = [];
function birdThreats(out) { // the eye and every outdoor cat that is out (#2129: they flush the birds); pooled, no allocation per frame
  out.length = 0; out.push(camera.position);
  let k = 0;
  for (const c of outdoorCats?.cats ?? []) if (c.st !== 'away' && outdoorCats.isOut(c)) { const p = birdCatPool[k++] ??= {}; if (p.x !== c.x || p.z !== c.z || p.y === undefined) p.y = parkGround(c.x, c.z); p.x = c.x; p.z = c.z; /* #2220: ground height only when the cat moved (groundY allocates ~10 KB per call; this runs twice per frame) */ p.k = c.st === 'prey' && c.prey?.kind === 'bird' ? OUTDOOR_CATS.brain.hunt.stalkFlush : c.walking || c.st === 'leap' ? 1 : OUTDOOR_CATS.brain.hunt.restFlush; out.push(p); } // (#2182: a low, slow or sitting cat startles birds later)
  return out;
}
const birds = params0.has('nobirds') ? null : new Birds({ scene, camera, day, center: BIRDS.center, lowMemory, count: params0.has('birds') ? Number(params0.get('birds')) : null, // #1252: gulls circling by day
  sources: birdSources, threats: birdThreats, small: !params0.has('nosmallbirds') }); // #2129: small-bird flocks and landing gulls (perches read on the first shown frame)
weather.real = createRealWeather(params0); // real weather for the date, fetched after the first frames; the draw stays the fallback (#674)
if (params0.has('temp')) weather.forceTemp = Number(params0.get('temp')); // &temp=°C forces the temperature (#674)
const snowCover = new SnowCover(weather, day); // #2176: snow depth from the real snowfall and thaw (calendar months without real data)
const frostCover = new FrostCover(weather, day, snowState); // #2195: hoar frost on cold, clear, calm mornings
if (params0.has('frost')) frostCover.force = Math.min(1, Math.max(0, Number(params0.get('frost')) || 0)); // &frost=0…1 pins it (debug)
if (params0.has('snow')) snowCover.force = Math.min(1, Math.max(0, Number(params0.get('snow')) || 0)); // &snow=0…1 pins the cover (debug)
buildSnowShelter({ trees: registeredTrees(), boxes: weather.boxes }); // #2176: crowns and north facades keep snow longest; the road edges carry the plough ridges
weather.surfaceAt = (x, z) => world.roofs.topAt(x, z); // the rain falls on the roofs you can stand on, and on you up there (#360)
const lastWeatherPos = new THREE.Vector3();
// out in it (#249): walking about outdoors in rain / snow / hail / a thunderstorm counts once per shower
const WEATHER_WALKS = { rain: ['walkRain', '🌧 Ute i regnet'], snow: ['walkSnow', '❄️ Ute i snön'], hail: ['walkHail', '🌨 Ute i haglet'], storm: ['walkStorm', '⛈ Ute i åskvädret'] };
weather.onExperience = (kind) => { const [key, text] = WEATHER_WALKS[kind]; bump(key); badge(text, false); };
day.paused = params0.has('freeze');
// the kitchen wall clock: shows the time; E opens the strip to spool / pause it (the date: the calendar)
const wallClock = new WallClock();
scene.add(wallClock.object);
const clockPanel = new ClockPanel(day, document.getElementById('clock-panel'));
// patio seasons: parasol up on summer days, beers in summer, a snowman in winter
const patio = new Patio();
scene.add(patio.object);
function showClock(show) {
  reading = show;
  clockPanel.show(show);
  player.keys.clear();
}
document.getElementById('clock-close').addEventListener('click', () => showClock(false));
// music in the SYMFONISK speakers (#187): E on one plays in all of them, #sonos-panel steers it (reading mode)
const sonos = new Sonos(world.furnitureTargets.filter((t) => t.kind === 'speaker'), document.getElementById('sonos-panel'));
function showSonos(show) {
  reading = show;
  sonos.show(show);
  player.keys.clear();
}
document.getElementById('sonos-close').addEventListener('click', () => showSonos(false));
// the cat calendar under the clock: E opens a strip to pick the date (#95)
const calendar = new CatCalendar(day);
scene.add(calendar.object);
const calPanel = new CalendarPanel(calendar, document.getElementById('cal-panel'));
function showCalendar(show) {
  reading = show;
  calPanel.show(show);
  player.keys.clear();
}
document.getElementById('cal-close').addEventListener('click', () => showCalendar(false));
// the pleated blinds (#273): E on one opens #blind-panel (reading mode): W / S, ↑ / ↓ or ▲ ▼ held draw it up / down
const blinds = world.blinds;
const blindPanel = new BlindPanel(blinds, document.getElementById('blind-panel'));
function showBlind(b) {
  reading = !!b;
  blindPanel.show(b);
  player.keys.clear();
}
document.getElementById('blind-close').addEventListener('click', () => showBlind(null));
{ // a finger on the cloth draws it (#3549)
  const at = new THREE.Vector2(), ray = new THREE.Raycaster(), plane = new THREE.Plane(new THREE.Vector3(0, 0, 1)), hit = new THREE.Vector3();
  blindPanel.drawByHand((e, z) => {
    const r = renderer.domElement.getBoundingClientRect(); plane.constant = -z;
    ray.setFromCamera(at.set((e.clientX - r.left) / r.width * 2 - 1, 1 - (e.clientY - r.top) / r.height * 2), camera);
    return ray.ray.intersectPlane(plane, hit);
  });
}
// its shadow moves too; a phone draws it when the cloth has stopped (#3549: a redraw of the whole map several times a second made the pull stutter)
blinds.onRest = () => { shadowState.hold = Math.max(shadowState.hold, 0.1); };
blinds.onMove = (b, first) => { if (!lowMemory) shadowState.hold = Math.max(shadowState.hold, 0.3); if (first) bump(b.kind === 'curtain' ? 'curtains' : 'blinds', 1, b.id); }; // the first pull each time scores
if (params0.has('blinds')) for (const b of blinds.list) b.set(Number(params0.get('blinds')) || 0); // &blinds=0…1 (screenshots; not saved)
if (params0.has('curtains')) for (const c of blinds.curtains) c.set(Number(params0.get('curtains')) || 0); // &curtains=0…1 drawn shut (#342; not saved)
// the small lamps switch themselves with the dusk, the ceiling lamps are by hand only (#234); &lights: everything on
lights.forced = params0.has('lights');
if (lights.forced) { lights.setAll(true); visitLights.setAll(true); }
lights.updateAuto(day.daylight, 0);
// LED string lights on the patio's screen walls (#81): switched by daylight, borrow pool lights
{
  const site = plan.floors[0].site;
  if (site.fences?.length) {
    const sl = buildStringLights(site.fences, site.patio ? (site.patio.x0 + site.patio.x1) / 2 : world.size.x / 2);
    sl.forced = params0.has('lights');
    world.looseItems.push(sl.object); // decoration: hidden with F
    scene.add(sl.object);
    lights.extra.push(...sl.lamps);
    patio.setStringLights(sl, sl.forced);
  }
}
const taps = world.taps.map((spec) => new Tap(spec));
let inShower = false, shriekAt = 0;
for (const t of taps) scene.add(t.object);
const showerMoisture = new ShowerMoisture({ taps, doors: world.doors, camera, particles: () => weather.particleScale });

await loadingStep('Möblerar', 0.5);
const player = new Player(world, camera);
// Harmful free falls request shared lives; only confirmed death blacks out and wakes outdoors.
const fall = new Fall({ el: document.getElementById('fall'), player, camera, onHurt: () => { bump('falls'); penalize('fall'); } });
player.onLand = (drop, gap) => (performance.now() < (player.safeUntil ?? 0) ? null : fall.land(drop, gap)); // (no fall damage right after a splash back to the bank, #1281)
const splashEl = document.createElement('div'); // #1281: a cheap blue wash that fades (one DOM element, no texture / draw call)
splashEl.style.cssText = 'position:fixed;inset:0;z-index:9;pointer-events:none;background:rgba(40,110,150,.55);opacity:0;transition:opacity 1.2s ease-out';
document.body.appendChild(splashEl);
player.onWaterRescue = (what, at) => { // #1236, #1281: put back after the river / a closed courtyard
  if (what !== 'water') { badge('Du flyttades ut på gatan', false); return; }
  sfx.splash(at ? new THREE.Vector3(at.x, waterYAt(at.x, at.z), at.z) : undefined);
  splashEl.style.transition = 'none'; splashEl.style.opacity = '1'; void splashEl.offsetWidth; splashEl.style.transition = 'opacity 1.2s ease-out'; splashEl.style.opacity = '0';
  badge('Plask! Du ramlade i ån', false);
};
const diveLook = new DiveLook({ scene, camera, player, water: waterYAt }); // #1944: fog + a wash while the eye is under the river's surface
const riverFlora = params0.has('noflora') ? null : new RiverFlora({ scene, bedY: swimBedY, open: swimWater }); // #1956: stones, weed and water lilies in Höje å (at most four draw calls, only at the river)
const valleyVeils = new ValleyVeils({ scene, river: driftRiver(), lowMemory }); // #2187: ONE draw call, only near the river and while there is mist
const riverDrift = params0.has('nodrift') ? null : { surface: new RiverDriftSurface({ scene }), under: new RiverDriftUnder({ scene }) }; // #1952: one draw call each, only at the river / under its surface
player.onSwim = (into, at) => { // #1943: into the river on foot: a splash, then swimming (no rescue)
  if (!into) return;
  sfx.splash(new THREE.Vector3(at.x, waterYAt(at.x, at.z), at.z));
  splashEl.style.transition = 'none'; splashEl.style.opacity = '0.6'; void splashEl.offsetWidth; splashEl.style.transition = 'opacity 0.8s ease-out'; splashEl.style.opacity = '0';
  badge('Plask! Du simmar i ån', false);
};
player.onSwimKick = (under) => sfx.swimStroke(under); // #1951: a swim stroke with the jump button: a soft swish
// #2230: aggregate numeric progress only; Player supplies its collision-approved own movement.
player.onCycleTravel = (metres, dt) => recordMovement('cycle', metres, dt);
player.onSwimTravel = (metres, dt, under) => recordMovement('swim', metres, dt, under);
player.onEdge = () => badge('Här slutar promenadområdet', false); // #1236: the outer wall
// the jetpack on its hook by the garage door (#359): worn on the back, flies; home again after a bad fall
const jetpack = new Jetpack({ scene, camera, player, groundY, hud: { el: document.getElementById('jetpack'), glow: document.getElementById('jet-glow'),
  up: document.getElementById('jet-up'), down: document.getElementById('jet-down') } });
jetpack.onFlight = () => bump('flights', 1, 'jetpack'); // each take-off; the first one scores (SCORE.first.flights)
player.onJetRise = metres => bump('jetpackMetres', metres); // #1857: fractional actual ascent, ordinary stats/save cadence
jetpack.onIndoors = () => badge('🚀 Här inne går det inte att flyga', false); // up indoors, once per entry (#1783, *guess*)
jetpack.onRoofed = () => badge('🚀 Inte inomhus', false); // Space under the garage's ceiling (#441)
fall.onWake.push(() => { if (jetpack.worn) jetpack.goHome(); }); // (#3593: one that stands somewhere is everybody's)
fall.onWake.push(() => binoculars.setZoom(false)); // #1706
// the Spider-Man suit in Kian & Tuva's MALM drawer (#597): E on / off like the jetpack; climbs façades, shoots webs
const suit = new SpiderSuit({ scene, camera, player, drawer: scene.getObjectByName('spidersuit-drawer'), button: document.getElementById('web-btn') });
suit.onWear = () => badge(touch.enabled ? '🕷 Dräkten på: klättra på ytterväggar, 🕸 skjuter nät, hoppknappen hoppar' : '🕷 Dräkten på: klättra på ytterväggar, klicka för nät, Mellanslag hoppar och släpper', false);
const flare = params0.has('noflare') ? null : new Flare({ scene, camera, day, player, weather, lowMemory }); // lens flare looking towards the sun (#1283)
const rest = new Rest(camera); // sitting / lying down (#71/#72)
// #1414: slide-only transient movement; swings use their separate rest flow.
const slideRide = new SlideRide({ player, camera, ground: (x,z)=>player.groundAt(x,z,0),
  free: (x,z,ignored)=>player.isFree(x,z,0,.02,ignored),
  allowed: ()=>!heldItem()&&!rest.active&&!player.riding&&!player.flying&&!fall.active&&!player.climb&&!player.swing&&!player.glide&&!jetpack.worn&&!suit.worn&&!roomMoving });
const saber = new Saber(scene, camera); // the lightsaber in Sovrum 2 (#78)
const toys = buildToys(scene, camera); // Nerf blasters, magic wands, the flashlight (#86, #87, #89)
// the TV remote (#101): works on the TV in the look direction, within reach, not through a wall
const tvRay = new THREE.Raycaster();
const remote = new Remote(scene, camera, () => {
  camera.updateMatrixWorld();
  tvRay.setFromCamera(new THREE.Vector2(0, 0), camera);
  tvRay.far = REMOTE.reach;
  const tvs = world.furnitureTargets.filter((t) => t.kind === 'tv');
  const hit = tvRay.intersectObjects(tvs.map((t) => t.pickable), true)[0];
  if (!hit || behindWall(hit.point)) return null;
  return tvs.find((t) => { let o = hit.object; while (o && o !== t.pickable) o = o.parent; return !!o; }) ?? null;
});
// the book on the side table by the armchair (#140): a click opens it in #book-panel (reading mode)
const book = new Book(scene, camera, document.getElementById('book-panel'), (show) => showBook(show));
function showBook(show) {
  reading = show;
  book.show(show);
  if (show) bump('read'); // statistics and points (#197)
  player.keys.clear();
}
const beer = new Beer(scene, camera, world); // a big beer on the lounge table when you sit down in the lounge sofa (#117)
beer.onGulp = () => bump('beer');
const things = buildThings(scene, camera, world.things); // bottles and glasses in the living room (#152)
const secret = buildSecret(things, { first: params0.has('secret') ? Number(params0.get('secret')) : null, onFind: (t, rare) => secretFound(t.secret, t.name, rare) }); // a new surprise in the secretary's secret drawer each time (#183)
for (const t of things) t.onSip = (drink) => { if (drink) bump(drink); }; // a sip from a glass: wine, whisky … (#167)
const pingping = things.find((t) => t.kind === 'pingping') ?? null; // the penguin cushion in Sarah and Olof's bed (#269)
if (pingping) pingping.onHug = () => bump('pingpingHugs');
const sillPots = buildSillPots(scene, camera, world.sillPlants); // the pots on the window boards can be lifted (#185)
const holdables = [saber, ...toys.items, remote, book, beer, ...things, ...sillPots]; // things you can take and hold, one at a time (holdable.js)
const screwdriver = new Screwdriver(scene, camera, SCOOTER.screwdriver); // #2229: in the hall's EL/C cabinet, tunes an e-scooter at its hatch
screwdriver.onHint = (t) => badge(t, false);
holdables.push(screwdriver);
// #1672: squirrels in the trees by the river and the paddock; the nuts they look for are holdables (E takes one; crouch still with it to feed)
const squirrelWalk = (x, z) => { const r = riverAt(x, z); if (r.distance > r.width / 2 + SQUIRRELS.dry) return true; const w = waterYAt(x, z, r) + 0.3; return parkGround(x, z) > w && renderedTerrainY(x, z) > w; }; // (#1764: far from the river it is land, without the costly terrain lookup; #1780: near it the terrain itself is above the water too, so the road bridge's deck over Höje å is no place to forage nor a way across)
await siteTrees.bones; // #3585: the limbs the squirrels climb on, grown beside the page since the site was built
const squirrels = params0.has('nosquirrels') ? null : new Squirrels({ scene, camera, player, feet: treeFeet, southFeet: southTreeFeet, road: onVehicle, crowns: aoTrees, ground: parkGround, walkable: squirrelWalk, // (#1780: southFeet / road: the home areas' own groves)
  nutWalls: farWalls, // #1831: pathside nuts have a clear short approach, including trunks/fences
  forms: treeForms, // #2132: the trees' skeletons to climb on
  nutOk: (x, z) => squirrelWalk(x, z) && !onRoad(x, z, 0.5) && !onWalk(x, z, 0.5) && !onParkPath(x, z, 0.4), onFeed: () => bump('squirrelFeeds') });
if (squirrels) holdables.push(...squirrels.nutItems);
const mussels = new Mussels({ scene, camera, player, say: (text) => badge(text, false) }); holdables.push(...mussels.items); // #1945: blue mussels on the bed of Höje å, taken like the nuts while diving
// #1752: fish in Höje å and the rings they leave on the water, the same for every player (src/riverfish.js, src/riverfishsync.js, cloudflare/riverfish.js)
const riverFish = params0.has('nofish') ? null : new RiverFish({ scene, camera });
if (riverFish && riverFlora) riverFish.flora = riverFlora; // #2130: the stones and lily pads a fish may stand still behind
// #1753: the fishing rod under the road bridge (a holdable, saved like any loose thing) and the fish caught with it (keep.js `fishing`)
const fishing = new Fishing({ scene, camera, riverFish, player, groundY: (x, z) => player.groundAt(x, z, -4), onMessage: (t) => badge(t, false), touch: () => touch.enabled,
  onItem: (f) => { holdables.push(f);sharedFish?.attach(f); f.model.userData.keepHidden = () => f.broken; } });
holdables.push(fishing.rod);
// #1946: a river fish takes a cracked mussel from a still swimmer's hand (the local layer of src/riverfishfeed.js; a hooked fish is not lured)
const fishHearts = riverFish && new Hearts(scene, riverFish.feed.C.hearts, riverFish.feed.C.heartScale);
if (riverFish) riverFish.bait = { player, mussels, busy: (id) => fishing.bite?.id === id || fishing.pending?.id === id,
  onFeed: (f, at) => { fishHearts.burst(at); sfx.chew?.(at, 0.6); sfx.bubbles?.(3, 0.6); if (f) discoverCreature(`fish:${f.f.spec.name}`, 'feed'); bump('fishFeeds'); } };
// #1686: the squirrels and nuts shared with the players near them (src/squirrelsync.js, cloudflare/squirrels.js); the ghosts give the leader the others' lures
// (set after the ghosts exist, below)
const cups = buildCups(scene, camera, world, world.cupCabinet); // coffee cups in the wall cabinet (#90)
const hand = new Hand(camera, scene); // the visitor's arm and hand: holding things, reaching for doors (#195)
suit.hand = hand; // the Spider-Man suit's arms: climbing, shooting webs, swinging (#636)
const petAt = new THREE.Vector3();
holdables.push(cups.jug);
const coffeeJar = buildCoffeeJar(scene, camera, world); // the coffee jar + scoop beside the Moccamaster: water and coffee before a pot (#334)
if (coffeeJar) { holdables.push(coffeeJar.scoop); world.looseItems.push(coffeeJar.object); }
const fish = buildFish(scene, camera, world); // fish fingers in the freezer, one at a time (#162)
if (fish) fish.onEaten = () => bump('fish');
const toiletPaper = new ToiletPaper(scene, camera, world); // a holder with a roll by each toilet (#426)
Object.assign(toiletPaper, { onFlush: (f) => bump('flushes', 1, idOf(f)), onThrown: () => bump('toiletPaper') });
// washing the hands at a running basin tap and drying them on a towel (#437)
const handWash = new HandWash({ hand, held: () => heldItem(), bump });
for (const t of taps) if (!t.spec.shower) t.options = () => handWash.tapRows(t);
for (const t of world.furnitureTargets) if (t.kind === 'towel') handWash.addTowel(t);
const ovenDoor = world.lids.find((l) => l.name === 'ugnen');
if (ovenDoor?.handle) world.looseItems.push(handWash.kitchenTowel(ovenDoor).object);
const pan = world.panDrawer ? new Pan(scene, camera, world.panDrawer, world.hob) : null; // the frying pan in the drawer under the hob (#159)
if (pan) holdables.push(pan);
const ovenTray = ovenDoor?.rack ? new OvenTray(scene, camera, ovenDoor) : null; // #1887: the oven tray, the oven food's vessel
if (ovenTray) holdables.push(ovenTray);
const toaster = world.toasterDrawer ? new Toaster(scene, camera, world.toasterDrawer) : null; // the toaster in the drawer by the corner (#401)
if (toaster) { holdables.push(toaster); toaster.onToast = () => bump('toaster', 1, 'toaster'); }
if (fish) Object.assign(fish, { pan, hob: world.hob, busy: (a, k) => vesselBusy(a, k), onFried: () => bump('fried'), onBurnt: () => { bump('burnt'); penalize('burnt'); } }); // fish fingers fry in the pan too (#214); burnt: a deduction (#288)
// the air fryer on the worktop in the corner left of the freezer (#287): a loose thing (F hides it)
const airFryer = new AirFryer(KITCHEN.baseTop + KITCHEN.worktop);
scene.add(airFryer.object);
world.looseItems.push(airFryer.object);
if (fish) fish.fryer = airFryer;
// Aviko fries in the freezer, poured into the air fryer (#301): golden → points the first time, burnt → a deduction
const fries = buildFries(scene, camera, world, airFryer);
if (fries) Object.assign(fries, { fishIn: () => !!fish?.inFryer.length, busy: (a, k) => vesselBusy(a, k), onGolden: () => bump('friesCooked', 1, 'fries'),
  onBurnt: () => { bump('friesBurnt'); penalize('burnt'); }, onEaten: () => bump('fries') });
// #1881 / #1887: fish fingers and fries on the oven tray too (src/cookrules.js; fries never in the pan)
if (fish) fish.oven = ovenTray;
if (fries && ovenTray) fries.vessels.oven = { parent: ovenTray.model, at: ovenTray.spot.clone().add(new THREE.Vector3(0, 0.003 - airFryer.plateY, -fries.cz)),
  open: () => ovenTray.open, cooking: () => ovenTray.cooking, vent: () => null,
  get shut() { return ovenTray.held ? 'Ställ ner ugnsplåten först' : 'Öppna ugnen först'; }, start: 'sätt in plåten och stäng ugnsluckan' };
const vacuum = new Vacuum(scene, camera, world, world.klkDoor); // the stick vacuum in its dock under the stair (#389)
holdables.push(vacuum);
world.looseItems.push(vacuum.led);
const fruit = new FruitBowl(scene, camera); // the copper fruit bowl on the coffee table (#326)
// the life simulator's things (#364, #366): item instances (items.js) shown as Holdables (life.js); a refusal pops up as a badge
await loadingYield(0.6); // Möblerar in two parts (#1160); nothing above registers listeners or timers yet
const life = new Life({ scene, camera, say: (t) => badge(t, false), feet: () => ({ at: 'world', pos: [player.pos.x, player.pos.y, player.pos.z], yaw: camera.rotation.y }),
  floorY: p => player.outdoors ? player.groundAt(p.x,p.z,Math.max(player.pos.y,p.y))-LIFE.place.supportTolerance : (player.level >= 0 ? LEVELS[player.level].floor : -Infinity), // (nothing goes down under the floor, #368)
  persist: lifeDev() ? null : { key: LIFE.save.key, canSave: () => { try { return !resetHome.going; } catch { return false; } } }, debug: params0.has('debug') }); // the home's stock kept between visits (#371; never with &life)
const roofPicnic=new RoofPicnic({scene,camera,world,life});
for(const glass of [...roofPicnic.glasses,roofPicnic.bottle]){glass.onSip=drink=>{if(drink)bump(drink);};things.push(glass);holdables.push(glass);}
fruit.initLife(life); // completed peels/cores survive visits and normal reloads (#1056)
const lifeStores = buildStores(life, world); // the fridge, the freezer, the pantry, the utensil drawer as slots (#369)
const laundry = new Laundry(life,world);
const watering = new Watering(life,world,{sillPots,things,lights});
// #3572: the sandboxes' toys as things to take, the spade that digs for worms
const digging = new Digging({ scene, camera, life, world, ground: renderedTerrainY, month: () => day.month, rain: () => (weather.kind === 'snow' ? 0 : weather.rain), say: (t) => badge(t, false), onWorm: () => bump('wormsDug') });
digging.indoors = (p) => !player.outdoors || Math.abs(p.y - renderedTerrainY(p.x, p.z)) > 0.15;
const plantWind=new PlantWind(world,weather);scene.traverse(windShadow);
const curtainWind=new CurtainWind(blinds.curtains,world,LEVELS); // #2198
const [windForce, windTime] = (params0.get('wind') ?? '').split(',').map((v) => (v === '' ? NaN : Number(v)));
let windSoundT = 0, windBed = null, ambientBed = null; // #2177, #2190
let birdSongT = 0; const birdSong = new BirdSong((c, p, l) => sfx.birdCall(c, p, l)), birdEye = { x: 0, y: 0, z: 0 }, gullTmp = new THREE.Vector3(), birdCorvids = { n: 0, at: (i, o) => birds.corvidAt(i, o) }, birdGulls = { n: 0, at: (i, o) => { birds.gullPoint(i, gullTmp); o.x = gullTmp.x; o.y = gullTmp.y; o.z = gullTmp.z; } }; // #2178
const siteWind = new SiteWind(weather, { force: windForce, time: windTime }); // #2101: trees, shrubs and reeds sway; &wind=power[,seconds] pins it
const tableSetting = new TableSetting(life,world);
const hallCare = new HallCare(life,world);
toiletPaper.initLife(life,world,door=>{door.toggle();if(door.isOpen)bump('cabinets',1,idOf(door));});
const bedCare = new BedCare(life,world,rest,target=>use(target));
if (toaster) toaster.initLife(life);
const eggs = pan ? new Eggs(life, pan) : null;
const cookStores = new CookStores(life, { fryer: airFryer, tray: ovenTray, busy: (a, k) => vesselBusy(a, k) }); // #1881 / #1887 (before restore())
const grill = new Grill(); // the courtyard's kettle grill: E lights it (#204)
scene.add(grill.object);
// #1124: sausages grill on the courtyard grill and L1007's patio kettle (#1121); their grates are life stores, so before restore()
const patioKettle = world.furnitureTargets.find((t) => t.kind === 'kettle') ?? null;
const sausages = new Sausages(life, [{ grill, id: 'grillGrate' }, ...(patioKettle ? [{ grill: patioKettle, id: 'kettleGrate' }] : [])],
  { chickenOn: (g) => g === chicken?.grill && !!chicken?.inGrill });
const microDoor = world.lids.find((l) => l.name === 'mikron' && l.cav);
const microwave = microDoor ? new Microwave(life, microDoor) : null; // #1210: warming a plate of food; its panel is an E target (in world.lids)
if (microwave) { world.lids.push(...microwave.targets); nameHeated(life); }
const chickenGrills = [grill, ...(patioKettle ? [patioKettle] : [])]; // #1157: the bird cooks on either kettle
for (const g of chickenGrills) g.hasSausage = () => sausages.on(g);
const dwDoor = world.lids.find((l) => l.name === 'diskmaskinen' && l.panelAt);
const dropoff = buildDropoff(life); // the rubbish bags' drop-off by the car park (#387, a game spot)
scene.add(dropoff.object);
(life.storeTargets ??= []).push(...dropoff.targets);
for (const l of [world.levels[0].segments, world.levels[0].fixedSegments]) if (l && !l.includes(dropoff.segments[0])) l.push(...dropoff.segments);
const dishProg = dwDoor ? new DishProgramme(life, dwDoor, { sfx, say: (t) => badge(t, false) }) : null; // the dishwasher's programme (#385)
life.bump = (key, n, id) => bump(key, n, id); // the life sim's counts (#376 …)
{ // a worktop under a world point (#375: the cutting board is a station only there)
  const tops = world.cupSurfaces.filter((m) => m.userData.worktop).map((m) => ({ box: new THREE.Box3().setFromObject(m), y: m.userData.surface }));
  life.worktopAt = (p) => tops.some((t) => p[0] >= t.box.min.x - 0.01 && p[0] <= t.box.max.x + 0.01 && p[2] >= t.box.min.z - 0.01 && p[2] <= t.box.max.z + 0.01 && Math.abs(p[1] - t.y) < 0.03);
}
for (const t of taps) if (t.options) { const own = t.options; t.options = () => [...life.options(t), ...own()]; } // a glass in the hand at a basin tap: fill it, pour it out (#382)
// crumbs and dust (#388): spots on the worktops, tables and the flat's floors, saved with the life sim's things
const inFlatPlay = () => !player.below && !player.inCore && !player.aloft;
const mess = life.mess = new Mess({ group: life.group, surfaces: world.cupSurfaces, roomAt: world.roomAt, walls: (l) => world.levels[l]?.wallSegments ?? [],
  isFree: (x, z, l, m) => inFlatPlay() && player.isFree(x, z, l, m), nearestFree: (x, z, l) => (inFlatPlay() ? player.nearestFree(x, z, l) : null) });
vacuum.mess = mess; vacuum.player = player; vacuum.sonos = sonos; vacuum.life = life;
const cloth = new Cloth(scene, camera, world, taps); // the dishcloth by the kitchen sink (#391)
cloth.mess = mess; cloth.life = life;
holdables.push(cloth);
world.looseItems.push(cloth.model);
const tasks = new TasksManager({ life, scene });
const taskCard = tasks.build3DCard(cups.cabinet);
world.looseItems.push(taskCard.object);
tasks.bindUI({
  modalEl: document.getElementById('task-note'),
  listEl: document.getElementById('task-list'),
  hintsBtn: document.getElementById('task-hints-btn'),
  closeBtn: document.getElementById('task-close'),
  onClose: () => showTaskNote(false, 'button'),
});
if (params0.get('mess') === '0') LIFE.rules.mess = false; // free play: no automatic mess
life.onEvent((kind, d) => { if (kind === 'crumbs') mess.fromEvent(d); });
life.keepPart('mess', { save: () => mess.save(), load: (v) => mess.load(v) });
life.restore(); // a new visit: the stock as it was left, empty-handed (#371; a page-made reload's `life` part replaces it below)
life.restock(); // whatever the kitchen always has and is missing (#373): a fresh home, or something used up and thrown away
fruit.onEaten = (f) => bump('fruit', 1, f.kind);
airFryer.onDone = () => { if (vesselContents('airfryer').length) bump('airfried', 1, 'airfryer'); }; // a batch done (#287; #1881: whatever food is in it)
/** #1881: what lies in the pan / on the oven tray ('oven', #1887) / in the air fryer now: [[kind, name]] (one kind of food per vessel). */
function vesselContents(a) {
  const out = [], n = !fish ? 0 : a === 'pan' ? fish.inPan.length : a === 'oven' ? fish.inOven.length : a === 'airfryer' ? fish.inFryer.length : 0;
  if (n) out.push(['fishFinger', 'fiskpinnar']);
  if (fries?.count && fries.where === a) out.push(['fries', 'pommes frites']);
  const lifeIn = a === 'pan' ? (pan?.egg ? [pan.egg] : []) : cookStores.items(a);
  if (lifeIn.length) out.push(['life', life.items.name(lifeIn[0])]);
  if (a === 'pan' ? fishing.inPan(pan) : fishing.cookingIn(a)) out.push(['caughtFish', 'en fisk']);
  if (chicken && (a === 'pan' ? chicken.inPan : a === 'oven' && chicken.inOven)) out.push(['chicken', 'kycklingen']);
  return out;
}
/** #1881: why food of `kind` cannot go into vessel `a` because something else lies there, or null. */
function vesselBusy(a, kind) {
  const other = vesselContents(a).find(([k]) => k !== kind);
  if (!other) return null;
  return a === 'pan' ? 'Stekpannan är upptagen' : a === 'airfryer' ? `Korgen har ${other[1]}` : `Det ligger redan ${other[1]} på ugnsplåten`;
}
const fridge = world.lids.find((l) => l.kind === 'fridge' && !l.freezer);
const beerShelf = fridge ? new BeerShelf(fridge, await beerShelfData) : null;
const chicken = fridge ? new Chicken(scene, camera, fridge, pan, world.hob) : null; // the whole chicken: cook it on the courtyard grill (#708)
if (pan) pan.occupied = () => !!chicken?.inPan || !!fish?.inPan.length;
if (chicken) holdables.push(chicken);
// Kitchen alarm sources require active cooking; finished grill food keeps visual smoke only (#1179).
const smokeAlarm = new SmokeAlarm();
for (const g of chickenGrills) g.onLit = () => life.emit('grillLit', { surface: 'grill' });
lights.extra.push(grill.lamp);
for (const t of world.furnitureTargets) if (t.kind === 'kettle') lights.extra.push(t.lamp); // L1007's patio kettle (#1121)
lights.extra.push(...garage.lamps); // the garage's tubes light the cars down there (#357)
scene.add(smokeAlarm.object);
smokeAlarm.onRing = () => penalize('smokeAlarm'); // a deduction (#288)
// the fridge and freezer beep when left open too long: a deduction when it starts, a little more while it goes on (#288)
for (const l of world.lids) if (l.kind === 'fridge') l.onAlarm = (longer) => penalize(`${l.freezer ? 'freezer' : 'fridge'}${longer ? 'Longer' : 'Open'}`);
if (chicken) {
  chicken.initLife(life, chickenGrills); // (+ sausages, #1124)
  for (const g of chickenGrills) { const food = g.occupied; g.occupied = () => (chicken.inGrill && chicken.grill === g) || !!food?.(); }
  chicken.oven = ovenTray; // #1219: the kitchen oven roasts it too (#1887: on the oven tray)
  chicken.hood = world.hood; chicken.onEaten = () => { bump('chicken'); chicken.event('chickenEaten'); };
  chicken.onCooked = () => bump('grilledChicken'); chicken.onBurnt = () => penalize('burnt');
}
// #1754: the caught fish cooks on either kettle grill or in the pan on the hob; the hidden quest (src/fishquest.js) and its one-time reward
fishing.cookers = { grills: chickenGrills, pan, oven: ovenTray, fryer: airFryer }; // (#1881: the oven tray (#1887) and the air fryer too)
for (const g of chickenGrills) { const food = g.occupied; g.occupied = () => !!fishing.onGrill(g) || !!food?.(); } // the lid stays open over the fish
if (pan) { const food = pan.occupied; pan.occupied = () => !!fishing.inPan(pan) || !!food?.(); }
const fishQuest = new FishQuest({ stats, save: keepStatsNow, pay: () => bump('fishQuest'),
  onDone: () => { badge(`🎣 Hemligt uppdrag klart: Fiskelycka! +${SCORE.first.fishQuest}`, false); sfx.pling?.(null, 1.4); tasks.renderUI(); } });
tasks.secretQuests = () => [fishQuest.view()].filter(Boolean).map((v) => ({ ...v, points: SCORE.first.fishQuest }));
Object.assign(fishing, {
  onRod: () => fishQuest.step('rod'),
  onCatch: (f) => { recordFishCaught(f.species); discoverCreature(`fish:${f.species}`,'catch',{cm:f.cm}); fishQuest.step('rod'); fishQuest.step('catch'); },
  onCooked: () => bump('fishCooked'),
  onBurnt: () => { penalize('burnt'); badge('🔥 Fisken blev bränd', false); },
  onTakenCooked: () => fishQuest.step('cook'),
  onEaten: (f, state) => { bump('fishEaten'); if (state === 'cooked' && fishQuest.has('cook')) fishQuest.step('eat'); },
  onSharkCatch: () => { discoverCreature('fish:shark','catch'); bump('sharkFin'); sfx.pling?.(null, 0.8); }, // #1769: once, a big bonus (SCORE.first.sharkFin) with its badge
});
const turbo = new Turbo({ el: document.getElementById('turbo'), edge: document.getElementById('turbo-edge') }); // three cups of coffee: Kaffeturbo! (#217)
turbo.onStart = () => bump('turbo');
for (const c of cups.cups) c.onSip = (drink, coffee) => { bump(drink ?? 'coffee'); turbo.drink(coffee); }; // drink from a cup (#117); the coffee counts towards Kaffeturbo (#217) // the Moccamaster's jug: take it, pour, put it back (#141)
let placeTarget = null; // while something is held: the table top / floor spot it would go down on (#102)
// a faint ring where the held thing would land
const placeGhost = new THREE.Mesh(new THREE.RingGeometry(0.035, 0.05, 24).rotateX(-Math.PI / 2),
  new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.45, depthWrite: false }));
placeGhost.visible = false;
placeGhost.userData.ghost = true; // (not a thing standing there, furniture.js standingOn, #447)
scene.add(placeGhost);
const floorPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), 0), floorHit = new THREE.Vector3();
/** #1287: a held cat goes down anywhere the visitor can stand outside: the ground, a roof, a terrace, a bridge (`groundAt`).
 * The look ray meets the plane of the feet within reach; that spot must be level with them (no stepping off an edge) with no wall between. */
function outdoorSpot(item) {
  if (player.swim && item?.isMussel) return mussels.bedSpot(raycaster.ray); // #1945: a swimmer puts a mussel down on the bed (it slopes: no level-ground rule)
  if (player.unit || player.inCore || player.flying || player.fall || !player.outdoors) return null;
  const fy = player.pos.y;
  if (Math.abs(fy - player.groundAt(player.pos.x, player.pos.z, fy)) > 0.05) return null;
  floorPlane.constant = -fy;
  const ray = raycaster.ray, d = ray.intersectPlane(floorPlane, floorHit) ? floorHit.distanceTo(camera.position) : Infinity;
  const dir = new THREE.Vector3(ray.direction.x, 0, ray.direction.z);
  if (dir.lengthSq() < 1e-6) return null;
  dir.normalize();
  const h = Math.min(Number.isFinite(d) ? Math.hypot(floorHit.x - camera.position.x, floorHit.z - camera.position.z) : 0.8, HOLD.reach - 0.2);
  const x = camera.position.x + dir.x * h, z = camera.position.z + dir.z * h, gy = player.groundAt(x, z, fy + 0.1);
  if (!Number.isFinite(gy) || Math.abs(gy - fy) > 0.12) return null;
  const [stat, dyn] = player.segments();
  if ([...stat, ...dyn].some((s) => crosses(player.pos.x, player.pos.z, x, z, s))) return null;
  return { point: new THREE.Vector3(x, gy, z), distance: Math.max(0.3, h), outdoor: true }; // (the wall check is done above: the flat's roof slab must not count)
}
let groundPlacement;
function groundPlaceSpot() {
  // #3592: defer the outdoor mesh scan until a downward look outside can use it.
  if (!player.outdoors || raycaster.ray.direction.y >= 0) return null;
  groundPlacement ??= new GroundPlacement({roots:[world.object,roofPicnic.object],camera,player,reach:HOLD.reach,grid:LIFE.place.floorGrid,tolerance:LIFE.place.supportTolerance,maxSlope:WALK.maxSlope,
    allowed:p=>p.x>WALK.x0&&p.x<WALK.x1&&p.z>WALK.z0&&p.z<WALK.z1,
    blocked:p=>player.segments().some(list=>list.some(s=>crosses(player.pos.x,player.pos.z,p.x,p.z,s))),
    dry:p=>{const r=riverAt(p.x,p.z);return r.distance>r.width/2||p.y>waterYAt(p.x,p.z,r)+LIFE.place.waterClearance;}});
  return groundPlacement.spot(raycaster.ray);
}
/** Where the look ray meets the floor the visitor stands on, within reach — or null (stairs, the stair opening). */
function floorSpot() {
  if (player.outdoors) return null; // #1862: no invisible apartment plane outdoors
  if (player.unit) return null; // nothing of ours is left in a visited flat: it stays empty (#574)
  const lv = player.level, y = LEVELS[Math.max(0, lv)]?.floor ?? 0;
  if (lv < 0 || Math.abs(player.pos.y - y) > 0.05) return null;
  floorPlane.constant = -y;
  if (!raycaster.ray.intersectPlane(floorPlane, floorHit)) return null;
  const d = floorHit.distanceTo(camera.position);
  const h = STAIR.hole;
  if (d > HOLD.reach || (lv === 1 && floorHit.x > h.x0 && floorHit.x < h.x1 && floorHit.z > h.z0 && floorHit.z < h.z1)) return null;
  return { point: floorHit.clone().setY(y + rugLift(lv, floorHit.x, floorHit.z)), distance: d }; // on a rug: on top of it (#310)
}
// Putting things down (#368): the spot snaps to a grid (LIFE.place: a table top / worktop clamped inside its edges, the
// floor coarser), the thing turns in steps (R / the ⟳ button) from the way you look, and a faint ghost of the thing itself
// stands where it will land (`poseAt` of its class; without one the ring as before). E puts it down exactly like that.
let placeTurn = 0, ghostOf = null, ghostItem = null, ghostGeometry = [];
const ghostMat = new THREE.MeshBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.35, depthWrite: false });
const ghostOutlineMat = new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: LIFE.place.outlineOpacity, depthTest: true, depthWrite: false });
// Bias depth by one millimetre without moving the promised placement.
ghostOutlineMat.onBeforeCompile = shader => { shader.vertexShader = shader.vertexShader.replace('#include <project_vertex>', `#include <project_vertex>
  gl_Position = projectionMatrix * vec4(mvPosition.xyz * max(0.0, 1.0 - .001 / max(length(mvPosition.xyz), .001)), mvPosition.w);`); };
const itemGhost = new THREE.Group();
itemGhost.visible = false;
itemGhost.userData.ghost = true;
scene.add(itemGhost);
const snapBox = new THREE.Box3(), snapQ = new THREE.Quaternion();
/** Snap `spot.point` to the grid; on a surface (a cupSurfaces box) inside its edges. */
function snapSpot(spot, surface) {
  const P = LIFE.place, g = surface ? P.grid : P.floorGrid, p = spot.point;
  p.x = Math.round(p.x / g) * g; p.z = Math.round(p.z / g) * g;
  if (surface) {
    snapBox.setFromObject(surface);
    const mx = Math.min(P.margin, (snapBox.max.x - snapBox.min.x) / 2), mz = Math.min(P.margin, (snapBox.max.z - snapBox.min.z) / 2);
    p.x = THREE.MathUtils.clamp(p.x, snapBox.min.x + mx, snapBox.max.x - mx);
    p.z = THREE.MathUtils.clamp(p.z, snapBox.min.z + mz, snapBox.max.z - mz);
  }
  return spot;
}
/** The turn a thing goes down with: the view's direction in steps of LIFE.place.turn°, plus the R turns. */
function placeYaw() {
  const st = THREE.MathUtils.degToRad(LIFE.place.turn);
  return Math.round(camera.rotation.y / st) * st + placeTurn * st;
}
/** R / ⟳: turn what is about to be put down one step. */
function turnPlacement() { if (rearrange.enabled) { rearrange.rotate(); return; } placeTurn = (placeTurn + 1) % Math.round(360 / LIFE.place.turn); if (focused?.kind === 'place') focused.yaw = placeYaw(); }
/** A see-through copy of the held thing's meshes (lights, particles left out), rebuilt when the hand changes. */
function buildGhost(item) {
  for (const o of itemGhost.children) if (o.isLineSegments) o.geometry.dispose();
  itemGhost.clear(); ghostGeometry = [];
  const m = item.model;
  m.updateMatrixWorld(true);
  const inv = m.matrixWorld.clone().invert();
  m.traverse((o) => {
    if (!o.isMesh || o.isInstancedMesh || o.isSkinnedMesh || !o.visible || !o.geometry || o.material.visible === false) return; // (#3572: nor what is only there to aim at)
    ghostGeometry.push({ object: o, geometry: o.geometry });
    const g = new THREE.Mesh(o.geometry, ghostMat);
    g.matrixAutoUpdate = false;
    g.matrix.multiplyMatrices(inv, o.matrixWorld);
    g.raycast = () => {};
    const line = new THREE.LineSegments(new THREE.EdgesGeometry(o.geometry, 30), ghostOutlineMat);
    line.matrixAutoUpdate = false; line.matrix.copy(g.matrix); line.raycast = () => {};
    itemGhost.add(g, line);
  });
}
function showItemGhost(item) {
  if (item !== ghostItem) { ghostItem = item; placeTurn = 0; ghostOf = null; }
  const t = focused?.kind === 'place' && !focused.blocked && focused.item === item && placeGhost.visible ? focused : null;
  let home = null;
  if (!reading && item?.held && focused && !focused.blocked && !focused.tooFar) {
    if (focused === item.backTarget) home = item.homeMatrix?.();
    else if (focused.previewReturn) home = focused.previewReturn(item);
    else if (focused.options && item.lifeItem) {
      const row = choices.rows?.[choices.sel] ?? focused.options().find(a => !a.reason);
      if (row && !row.reason && row.def?.preview) {
        const anchor = row.def.preview(life.context(focused));
        if (anchor) { anchor.updateWorldMatrix(true, false); home = anchor.matrixWorld.clone(); }
      }
    }
  }
  if ((!t || !item?.poseAt || reading) && !home) { itemGhost.visible = false; return; }
  if (ghostOf !== item || ghostGeometry.some(p => p.object.geometry !== p.geometry)) { buildGhost(item); ghostOf = item; }
  itemGhost.scale.copy(item.model.scale);
  if (home) { home.decompose(itemGhost.position, itemGhost.quaternion, itemGhost.scale); if (item.lifeItem) itemGhost.scale.multiply(item.model.scale); }
  else item.poseAt(itemGhost, t.point, t.yaw ?? placeYaw());
  itemGhost.visible = itemGhost.children.length > 0;
  if (itemGhost.visible) placeGhost.visible = false; // (the ring only for things without a ghost)
}
const drawing = new Drawing(scene, camera); // crayons on the paper on the desk in Sovrum 3 (#93)
const drawingDesk = world.furniture.movable.find((p) => p.item.type === 'alex' && p.level === DRAWING.level);
if (drawingDesk) drawing.lieOn(drawingDesk.object); // #3503: it goes where the desk goes
const measure = new Measure(scene, camera, [world.object, core.object, garage.object, garage.door.object, garage.parkObject], document.getElementById('measure'));
const measureBtn = document.getElementById('measure-btn');
const measureHelp = document.getElementById('measure-help');
function setMeasure(value = !measure.active) {
  if (value && reading) return;
  measureDown = null;
  measure.setActive(value);
  measureBtn.setAttribute('aria-pressed', String(value));
  measureHelp.hidden = !value;
  if (value) { heldItem()?.trigger?.(false); power.release(); scooters.tuner.release(); }
}
measureBtn.addEventListener('click', () => setMeasure());
const cat = new CatSpawner(world);
setPhone(lowMemory);
if (!lowMemory) cat.closeDetail = 'full'; // #3552: the finer body up close
scene.add(cat.object);
vacuum.cat = cat;
const target = new Target(); // the Nerf target on the lawn (#99)
const car = new Car(); // our Renault, called by the key in the hall (#173)
scene.add(car.object);
try { localStorage.removeItem('lunden.bygge'); } catch { /* the removed building-site mode's setting (#209) */ }
// speech bubbles (#247): Olof's lines and your own (the neighbours outside were removed in #670)
const greet = new Greetings(camera, document.getElementById('speech'));
// Olof exists only at the wheel of our car (#900); apartment seats stay free.
const olofDriver = new OlofDriver(car, day.month);
registerSeasonal(month => olofDriver.setSeason(month));
olofDriver.onSay = (line, secs) => greet.say({ head: olofDriver.fig.head, s: 1 }, line, { pitch: 0.85, rate: 1, voice: 3 }, secs, olofDriver.avatar); // (his mouth moves with it, #1156)
car.driverTaken = () => olofDriver.visible; // he drives (#663): you sit beside him
car.garage = garage; // it lives in the garage, its door opens for it (#358)
// #1541: in its stall it is drawn only while the garage draws anything (garage.update: near it, or a bicycle out); otherwise
// the garage itself is not drawn at all and the car under the patio was ~36 draw calls hidden by the ground (detail.js).
car.object.userData.drawnHidden = () => car.state === 'garage' && !garage.object.visible;
car.ground = (x, z) => (garage.inside(x, z) ? GARAGE.floor : groundY(x, z)); // the drive and Karpvägen slope, the garage's floor
if (params0.has('car')) car.park(); // &car: parked out front (screenshots)
else car.toGarage(); // in its stall (#358)
if (params0.has('olofcar')) olofDriver.show(); // &olofcar: Olof at the wheel (#599 screenshots, with &car)
garage.extra = () => car.segments('garage'); // in its stall it is in the way down there
garage.extraPolys = () => (car.state === 'garage' ? [car.poly()] : []);
weather.extraBoxes = () => car.box(); // no rain inside our parked car (#250)
{ const moving = world.movingSegments; world.movingSegments = (lvl) => [...moving(lvl), ...(lvl === 0 ? [...car.segments(), ...garage.door.segments(), ...garage.parkDoorSegments(player.pos.y), ...core.dynamic(0)] : [])]; } // parked: in the way; the garage door while shut (#358)
scene.add(target.object); // up only while something that can hit it is in the hand (#144, #179, step)
const marks = new Marks(scene, camera, [world.object, patio.object, target.object], cat); // burn marks, stars, splashes on surfaces (#96)
// glasses, bottles, cups, the jug and the beer can be shot to pieces (#263): more points from further away
const breaker = new Breaker(scene, marks, cat);
marks.breaker = breaker;
for (const t of things) if (!t.isSharedPicnic && (t.kind === 'glass' || t.drink)) breaker.add(t, t.kind);
for (const c of cups.cups) breaker.add(c, 'cup');
breaker.add(cups.jug, 'jug');
breaker.add(beer, 'beer');
breaker.onBreak = (item, kind, d, weapon) => {
  bump('shattered', 1, kind);
  const pts = Breaker.points(d, weapon);
  if (pts > 0) bump('shatterRange', pts);
  badge(`💥 ${BREAK.kinds[kind].name[0].toUpperCase()}${BREAK.kinds[kind].name.slice(1)} krossad · ${d.toFixed(1).replace('.', ',')} m`, false);
};
const rifle = things.find((t) => t.isRifle) ?? null; // the AK-47 in the NORDLI chest (#196): bullet holes, the target, the cat
if (rifle) Object.assign(rifle, { marks, cat, onShot: () => bump('shots') });
saber.onBurn = () => bump('cuts'); // the lightsaber's marks (#96)
toys.darts.onSplash = () => bump('splashes'); // a Nerf dart's paint splash (#98)
drawing.onDrawn = () => bump('drawn'); // a drawing changed and kept (#93)
{ const mocca = world.lids.find((l) => l.kind === 'coffee'); if (mocca) mocca.onBrewed = () => { bump('brews'); bump('handBrew'); }; } // a full jug brewed; handBrew: the first pot by hand (#334)
// Sovrum 4's basketball over the daybed; the hoop out front rises while it is out of its holder (basket.js)
const hoop = new Hoop();
scene.add(hoop.object);
if (params0.has('hoop')) hoop.update(10, true); // &hoop: up from the start (screenshots)
const ball = new Basketball(scene, camera, { marks, hoop, world });
ball.onBasket = (ptsOrThree, kind) => {
  const isThree = ptsOrThree === 3 || ptsOrThree === true;
  const isFree = ptsOrThree === 1 || kind === 'freethrow';
  const pts = typeof ptsOrThree === 'number' ? ptsOrThree : (isThree ? 3 : 2);
  bump('baskets');
  if (isThree) bump('threes');
  if (isFree) bump('freeThrows');
  else if (!isThree) bump('twoPointers');
  bump('basketPoints', pts);
};
ball.onDribble = () => bump('dribbles');
holdables.push(ball);
// the bow in the cushion box at the foot of the NW stair (#690, src/bow.js): its arrows (also the other players', #667)
let bowBox = null;
scene.traverse((o) => { if (o.userData.box?.item?.inside === 'bow') bowBox = o; });
const arrows = new Arrows(scene, { camera });
const bow = bowBox ? new Bow(scene, camera, bowBox, arrows) : null;
if (bow) holdables.push(bow);
// #1953: the harpoon gun in the cushion box on the south shore of Höje å (src/harpoon.js): only fish and the shark can be hit
let harpoonBox = null;
scene.traverse((o) => { if (o.userData.box?.item?.inside === 'harpoon') harpoonBox = o; });
const harpoon = harpoonBox ? new Harpoon(scene, camera, harpoonBox, { riverFish, fishing, player, say: (t) => badge(t, false) }) : null;
if (harpoon) holdables.push(harpoon);
const mailbox = buildMailbox(scene, camera, mailboxGround(renderedTerrainY)); // #1706: the hatch (a world.lids cabinet door: E, saved, &open) and the binoculars in it (a holdable: saved like any loose thing)
const binoculars = mailbox.binoculars;
world.lids.push(mailbox.lid);
holdables.push(binoculars);
binoculars.onHint = (t) => badge(t, false); // #1747: the one-line how-to when they are taken
document.addEventListener('wheel', (e) => { if (binoculars.zoomed) { e.preventDefault(); e.stopImmediatePropagation(); binoculars.stepZoom(e.deltaY < 0 ? 1 : -1); } }, { passive: false, capture: true }); // #1747: the wheel changes the magnification while looking (and nothing else)
// #1707: the spray paint (one instanced mesh, kept 72 h in this browser) and the cabinet by Sankt Lars väg with the cans
const graffiti = new Graffiti(scene, { segment: (from, to, list) => marks.segment(from, to, list), exclude: [camera],
  fallback: lowMemory && !new URLSearchParams(location.search).has('keepgeo') ? collisionHit({ walls: (x, z, y) => [...player.segments()[0], ...farWalls(x, z, y)], // phones: walls, trunks and the ground from the walking data
    ground: (x, z, y) => Math.max(player.groundAt(x, z, y + 0.3), player.inFootprint(x, z) ? -Infinity : renderedTerrainY(x, z) + 0.02) }) : null });
const sprayHooks = { score: () => totalScore(), pay: () => penalize('spray'), say: (() => { let at = -1e9; return (t) => { if (performance.now() - at > 1500) { at = performance.now(); badge(t, false); } }; })() };
const elCabinet = buildElCabinet(scene, camera, lampGroundY, graffiti, sprayHooks); // its body is in street.js's pole batch
world.lids.push(elCabinet.lid);
holdables.push(...elCabinet.cans);
{ const moving = world.movingSegments; world.movingSegments = (lvl) => [...moving(lvl), ...(lvl === 0 ? hoop.segments() : [])]; } // its base is in the way
// the parked car and the hoop's base as closed boxes: one that appears round the visitor pushes them out (#314)
world.movingPolys = (lvl) => lvl === 0 ? [car.segments(), hoop.segments()].filter((sg) => sg.length).map((sg) => sg.map(([x, z]) => [x, z])).concat([dropoff.poly]) : []; // + the rubbish containers (#387)
// #1811: fixed outdoor exercise fittings, independent of household furnishings and their visibility switch.
const outdoorGym = new OutdoorGym({scene,ground:parkGround,allowed:()=>!heldItem()&&!rest.active&&!player.riding&&!player.flying&&!fall.active&&!player.climb&&!player.swing&&!player.glide&&!jetpack.worn&&!suit.worn&&!roomMoving});
outdoorGym.onRep = n => { bump('gymReps', n); growGymPump(n); }; // #1828: completed cycles only; ordinary Rest entry still grants nothing
{const segments=world.movingSegments,polys=world.movingPolys;
 world.movingSegments=lvl=>[...segments(lvl),...(lvl===0?outdoorGym.segments:[])];
 world.movingPolys=lvl=>[...polys(lvl),...(lvl===0?outdoorGym.polys:[])];}

player.debug = new URLSearchParams(location.search).has('debug'); // log every unstick (#314)
// drawings taped up on walls and the fridge (#176); the one in the hand
const posters = new Posters(scene, world, marks, note);
if (todo) posters.reserved.push(todo); // no drawing taped over the post-its (#340)
const postersLoaded = posters.load();
const heldDrawing = new HeldDrawing(scene, camera, drawing);
heldDrawing.posters = posters;
drawing.holding = () => heldItem() === heldDrawing;
heldDrawing.rehang = (rec) => posters.rehang(rec);
const balls = new PaperBalls(scene, camera, world, (x, z, y) => player.groundAt(x, z, y)); // thrown-away drawings (#177)
// E on a taped-up drawing: it fills #poster-panel (reading mode) — Släng / Ta ner / Stäng (#177)
const posterPanel = document.getElementById('poster-panel');
const MONTHS = ['jan', 'feb', 'mar', 'apr', 'maj', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'dec'];
const drawnAt = (t) => { const d = new Date(t); return `${d.getDate()} ${MONTHS[d.getMonth()]} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
let viewing = null; // the poster in the panel
function showPoster(p) {
  viewing = p;
  reading = !!p;
  posterPanel.hidden = !p;
  player.keys.clear();
  if (!p) return;
  posterPanel.querySelector('img').src = p.rec.image;
  posterPanel.querySelector('.when').textContent = `Ritad ${drawnAt(p.rec.time)}`;
  sfx.paper(p.mesh.getWorldPosition(new THREE.Vector3()));
}
/** Släng: off the wall, out of storage, crumpled and thrown. */
function throwPoster() {
  const p = viewing;
  if (!p) return;
  showPoster(null);
  const tex = p.mesh.material.map;
  posters.remove(p, true);
  balls.throwAway(tex, paperOnly(tex));
  bump('thrown');
}
/** Ta ner: off the wall and into the hand, to be taped up somewhere else. */
function takeDownPoster() {
  const p = viewing;
  if (!p) return;
  showPoster(null);
  posters.remove(p, false, true); // moving: keep the shared record until it is placed again
  heldDrawing.take(p.rec.image, { id: p.rec.id, time: p.rec.time, rec: p.rec });
}
posterPanel.querySelector('[data-act=throw]').addEventListener('click', throwPoster);
posterPanel.querySelector('[data-act=down]').addEventListener('click', takeDownPoster);
posterPanel.querySelector('[data-act=close]').addEventListener('click', () => showPoster(null));
target.onSink = () => marks.dropUnder(target.object); // its marks don't hang in the air as it sinks (#179)
for (const h of [saber, ...toys.wands, toys.darts]) Object.assign(h, { marks, cat });
for (const wd of toys.wands) wd.onMagic = () => bump('magic'); // statistics and points (#197)
target.onHit = (pts) => awardTarget(pts); // #1708: statistic in full, game score low + daily cap
car.radio.onPlay = (ch) => bump('carMusic', 1, ch); // each song in the car once (#268)
core.lift.onArrive = (k) => bump('liftFloors', 1, `v${k}`); // each storey reached by lift once (#415)
coreA.lift.onArrive = (k) => bump('liftFloors', 1, `a${k}`); // Hus A's (#637)
coreB.lift.onArrive = (k) => bump('liftFloors', 1, `b${k}`); coreC.lift.onArrive = (k) => bump('liftFloors', 1, `c${k}`); // Hus B's, C's (#638, #639)
sonos.onPlay = (ch) => bump('songs', 1, ch); // each song (channel) once // the saber burns, the wands do magic (#97), darts splash (#98)
// the cat goes for a fish finger lying on the floor near it and eats it (#163)
if (fish) {
  cat.fishSource = () => [...fish.placed, ...fishing.feedable.filter((f) => !f.outdoorCat)]; // + #1766: a raw caught fish, lying or held out (#1782: not one an outdoor cat is going for)
  cat.onFishEaten = (f) => { discoverCreature(catEntryId(cat.breed,cat.variant,cat.kitten),'feed'); return f.isCaughtFish ? fishing.eatenByCat(f) : fish.eatenByCat(f); };
  fish.onCatEaten = () => bump('catFish');
  fishing.onCatFed = () => bump('catFishFeeds');
  cat.watchPoint = () => camera.position;
}
cat.comfortSource = () => ({ sunDir: day.sunDir, overcast: weather.overcast, hour: day.hour }); // #2192: where a cat that turns up chooses to sleep (sun patch, bed, radiator)
cat.onFound = (label, rare, breed, kitten) => { catFound(label, rare, breed); if (kitten) bump('kittens', 1, 'kattunge'); }; // a kitten (#363): more points
// a kitten bats a cup standing on its floor over (#363): it falls away from the kitten, what it held splashes out (the
// kitten's fault: no deduction); put down again, it may be knocked over again
const tippedCups = new Map(); // cup → its placedAt when it was knocked over
cat.toySource = () => cups.cups.filter((c) => c.state === 'placed' && tippedCups.get(c) !== c.placedAt).map((c) => ({ thing: c, at: c.model.position }));
cat.onTip = (c) => {
  tippedCups.set(c, c.placedAt);
  const at = c.model.position, k = cat.object.position, yaw = Math.atan2(at.x - k.x, at.z - k.z);
  if (c.fill > 0.01) {
    const col = c.contents.color(new THREE.Color()), ahead = new THREE.Vector3(Math.sin(yaw), 0, Math.cos(yaw)).multiplyScalar(0.12).add(at);
    const h = marks.hit(ahead.clone().setY(at.y + 0.12), ahead.clone().setY(at.y - 0.3));
    if (h?.object) marks.add('splash', h, { color: col.getHex(), force: true, size: 0.09 });
  }
  c.contents.clear(); c.heat = 0; c.show();
  c.model.quaternion.setFromEuler(new THREE.Euler(Math.PI / 2, yaw, 0, 'YXZ')); // on its side, the rim away from the kitten
  c.model.position.y += CUPS.r;
  sfx.click(at);
};
// The animal collection replaces the old rotating breed slots. Historical stores remain untouched.
const bestiary = new BestiaryCollection({registry, storage:localStorage, store:idbWithStore,maxPhotos:BESTIARY.maxPhotos});
connectBestiary(bestiary);
const bestiaryImages = new BestiaryImages({registry,renderer,store:idbWithStore,maxMemory:BESTIARY.imageMemory});
binderPanel = new BinderPanel({registry,collection:bestiary,images:bestiaryImages},binderEl);
const catCardsLoaded = bestiary.load(); // compatibility for existing startup/test readiness
// Keep the old per-breed statistics and their points; the new collection adds no score bonus.
const catCards = {recordPet(breed){stats.petsByBreed ??= {};stats.petsByBreed[breed]=(stats.petsByBreed[breed]??0)+1;keepCatCounts();},
 recordHug(breed){stats.hugsByBreed ??= {};stats.hugsByBreed[breed]=(stats.hugsByBreed[breed]??0)+1;keepCatCounts();}};
const currentCatId = () => catEntryId(cat.breed,cat.variant,cat.kitten);
const bestiaryEnabled = () => active()&&overlay.hidden&&!otherOverlay()&&!reading&&!drawing.active&&!book.reading&&!document.hidden;
const bestiaryObserver = new BestiaryObserver({collection:bestiary,camera,enabled:bestiaryEnabled,blocked:(p,id)=>marks.sightBlocked(camera.position,p,{ignore:id===currentCatId()&&cat.object.position.distanceTo(p)<1.5?cat.object:null}),
 actors:()=>({cat,ghosts,hedgehogs,fishing,outdoorCats,squirrels,ducks,birds,riverFish,paddock,pingping,santa,olofDriver,marks})});
// At most one event photograph per global interval, rechecking current visibility before rendering.
const bestiaryPhotos = new BestiaryPhotoQueue({ every:BESTIARY.photoGlobalEvery,maxPending:BESTIARY.photoQueue,perEntry:BESTIARY.photoEveryMs/1000,
 candidate:id=>bestiaryObserver.candidates().find(c=>c.id===id&&observable(c.point,camera,c.maxDistance??BESTIARY.seenDistance)&&!bestiaryObserver.blocked(c.point,c.id))?.point,
 capture:point=>snapshot(renderer,scene,camera,point),save:(id,data)=>bestiary.addPhoto(id,data) });
bestiary.onRecord = (id, action, first) => { if (first || action !== 'seen') bestiaryPhotos.request(id); };
// the shared world (#178, #119): inert unless CLOUD_URL (or &cloud=) is set — then drawings, the desk sheet and
// shared drawings sync silently with the Cloudflare Worker; the animal collection stays personal and local
const cloud = new Cloud({ posters, drawing, holding: () => heldItem() === heldDrawing,
  heldId: () => heldDrawing.held ? heldDrawing.meta?.id : null });
heldDrawing.onDesk = (id) => posters.onDelete?.(id);
// the global leaderboard (#198): the name in a modal dialog before start (optional), the badge and top list on the start screen
await accountReady(); // #3477: asked for when the page loaded; the look and the place below may be the account's
const leaderboard = new Leaderboard(cloud.url, ownScore, {
  dialog: document.getElementById('player-dialog'),
  badge: document.getElementById('player-badge'),
  display: document.getElementById('player-display'),
  nameRow: document.getElementById('lb-name'),
  input: document.getElementById('player-name'),
  list: document.getElementById('lb-start'),
  ok: document.getElementById('player-ok'),
  skip: document.getElementById('player-skip'),
  newPlayer: document.getElementById('player-new'),
  lbDialog: document.getElementById('leaderboard-dialog'),
  dialogList: document.getElementById('lb-dialog-list'),
  onNewPlayer: async (select, { discard = false } = {}) => {
    if (!discard) {
      account.tick(played ? placeNow(false) : null, true); // #3477
      savePlayerWorld();
      life.flush();
      saveStats();
    }
    resetHome.going = true;
    reloading = true;
    try { await select(); }
    catch (error) { resetHome.going = false; reloading = false; throw error; }
    resetHome.go(location.href);
  }
});
leaderboard.boards = new Boards(leaderboard, stats, { select: document.getElementById('lb-board'), list: document.getElementById('lb-dialog-list'), hint: document.getElementById('lb-board-hint') }); // #1710
document.getElementById('menu-leaderboard')?.addEventListener('click', () => leaderboard.openLeaderboardDialog());
document.getElementById('leaderboard-dialog-close')?.addEventListener('click', () => leaderboard.closeLeaderboardDialog());
cloud.gate = postersLoaded.catch(() => {}); // no send before the saved drawings are up (#1308)
cloud.ready = cloud.on ? Promise.all([postersLoaded, catCardsLoaded]).then(() => cloud.sync()) : Promise.resolve(); // (tests wait on it)
cat.onPet = () => { bump('petted'); if (cat.kitten) bump('kittenPets'); catCards.recordPet(cat.breed.name); discoverCreature(currentCatId(),'pet',{name:cat.catName}); }; // a kitten's pat is worth more (#363)
cat.onHurt = (weapon) => penalize(cat.kitten ? 'kittenShot' : 'catShot', weapon); // a kitten: extra bad (#363) // shot, cut or hit: it hisses and flees (#288)
cat.onPhoto = () => { // 0.7 s into the pat (cat.js), before it walks off (#206)
  bump('catPhotos');
  return bestiaryPhotos.request(currentCatId()); // uses the same global photo budget as other creatures
};

// a cat's bum (the X) seen from behind with its tail up (#262): once per tail-up, the first time per cat counts the most
const buttFrustum = new THREE.Frustum(), buttMat = new THREE.Matrix4(), buttAt = new THREE.Vector3();
let buttCounted = null;
function checkCatButt() {
  const key = `${cat.catName}|${cat.breed.name}|${cat.variant.name}`;
  if (buttCounted === `${key}#${cat.tailPeriod}` || !cat.buttFacing(camera.position)) return;
  camera.updateMatrixWorld();
  buttFrustum.setFromProjectionMatrix(buttMat.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  if (!buttFrustum.containsPoint(cat.buttPoint(buttAt)) || behindWall(buttAt)) return;
  buttCounted = `${key}#${cat.tailPeriod}`;
  bump('catButts', 1, key);
}

// Miele (#328): the family's cat, super-rare. Seen (on screen, within MIELE.see, no wall between) she counts once per
// time she turns up: heart fireworks, a trill and a pling, a big score; E takes her into your arms (miele.js)
const miele = new MieleHeld(scene, camera, cat);
const fireworks = new HeartFireworks(scene);
showFireworks.init({ scene, camera, lights: { hemi, ambient }, outdoors: () => player.outdoors }); // the midnight show (#1200, src/fireworks.js)
if (params0.has('fireworks')) setTimeout(() => showFireworks.start(), 4000); // &fireworks: debug start (add &time=0 for night); #1199's midnight trigger calls showFireworks.start()
cat.canHold = () => !handBusy(miele);
// Keep petting directly available; carrying is an explicit second action (#1066).
cat.interact.options = () => {
  const pet = { id: 'pet', label: `klappa ${cat.interact.name}`, run: () => cat.pet(player.pos) };
  const take = { id: 'take', label: `ta upp ${cat.interact.name}`, run: () => { if (cat.canHold()) miele.take(); } };
  return cat.canHold() ? (cat.isMiele ? [take, pet] : [pet, take]) : [pet];
};
cat.watchPoint ??= () => camera.position;
// #1287: a cat put down outside the flat (the ground, a roof, a terrace) stays there sitting (cat.js `outdoor`, CAT_OUTDOOR)
// #2018: wet hair / clothes and snow on the shoulders: the weather's falling strength and temperature, and who stands in the open (the visitor: player.outdoors; the others by position)
wetEnv.outdoorAt = (g) => g.self ? player.outdoors && !player.below && !player.inCore : !player.inCore && (!player.inFootprint(g.root.position.x, g.root.position.z) || g.root.position.y > UNIT_TOP - 0.3) && !world.garage?.inside(g.root.position.x, g.root.position.z);
cat.outdoorAt = (p) => !player.unit && !player.inCore && (!player.inFootprint(p.x, p.z) || p.y > UNIT_TOP - 0.3);
miele.dropSpot = () => { // at your feet, a little in front
  const f = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion).setY(0).normalize().multiplyScalar(0.45);
  const x = player.pos.x + f.x, z = player.pos.z + f.z;
  if (cat.outdoorAt({ x, z, y: player.pos.y })) { // F in the air (jetpack): down to what is below, not hanging there
    const gy = player.groundAt(x, z, player.pos.y);
    if (Number.isFinite(gy) && gy <= player.pos.y + 0.05) return new THREE.Vector3(x, gy, z);
    return new THREE.Vector3(player.pos.x, player.groundAt(player.pos.x, player.pos.z, player.pos.y), player.pos.z);
  }
  return new THREE.Vector3(x, player.pos.y + rugLift(Math.max(0, player.level), x, z), z);
};
// #1400: pickup alone never photographs; pet and hug share CatSpawner.photoOnce().
miele.onHug = () => {
  catCards.recordHug(cat.breed.name); discoverCreature(currentCatId(),'hug',{name:cat.catName});
  if (cat.isMiele) bump('mieleHugs'); else cat.onPet?.();
  cat.photoOnce();
};
if (params0.has('kitten')) cat.forceKitten = true; // &kitten: the next cat to turn up is a kitten (#363)
cat.mieleDaily = new MieleDaily({ load: () => stats.mieleDay, keep: keepMieleDay }); // at least once a play day (#1134)
if (params0.has('miele')) cat.forceMiele = true; // &miele: the next cat to turn up is her (tests, screenshots)
// #1767: outdoor cats roaming the courtyard and the river park; near, one becomes the ordinary cat (pet, carry); &nooutdoorcats disables them
// #1815: local ducks use the existing held Life bread portions.
const ducks = new Ducks({scene,camera,life,ground:renderedTerrainY,say:t=>badge(t,false),hour:()=>day.hour});
// #3572: hedgehogs on the lawns at night; they mind the visitor and the other players, and run up to a worm on the grass
const hedgehogs = new Hedgehogs({ scene, camera, ground: renderedTerrainY, trees: treeFeet, worms: digging, lowMemory, month: () => day.month, daylight: () => day.daylight,
  walkable: (x, z) => !inSandbox(x, z) && stepSurface(world, { x, y: renderedTerrainY(x, z), z }) === 'grass',
  people: () => [{ id: 'me', x: player.pos.x, z: player.pos.z, low: player.crouched || rest.active }, ...[...(ghosts?.others.values() ?? [])].filter((g) => g.snaps.length > 0).map((g) => ({ id: g.id, x: g.feet.x, z: g.feet.z }))],
  onFed: () => bump('hedgehogFeeds') });
ducks.onFeed = () => bump('duckFeeds'); // #1827: successful finite bread consumption only
// #1772: each has a brain (outdoorcatbrain.js): outings round its rest stops (trees from treeFeet/aoTrees like the squirrels', no wall
// in the way while the visitor is out on the street level), butterflies by the game's day, squirrels on the ground to stalk
const catPrey = [], catBirdTmp = [], catBirdPool = [], catPerched = []; // #2182: the cats' prey lists (birds is defined further down, read per frame)
const outdoorCatGround = createCatGround(parkGround,renderedTerrainY,catSkirtTop,OUTDOOR,CAT_EDGE.level); // #1844: existing deck, drawn triangles and northern skirt/parking surfaces
const outdoorCats = params0.has('nooutdoorcats') ? null : new OutdoorCats({ scene, camera, cat, ground: outdoorCatGround, lowMemory,
  walkable: (x, z) => outdoorCatGround(x, z) > waterYAt(x, z) + 0.3 && !onRoad(x, z, 0.8) && !onVehicle(x,z,OUTDOOR_CATS.exploration.roadMargin), feet: treeFeet, crowns: aoTrees,
  free: (x, z) => catHabitatFree(x,z) && (player.below || player.inCore || player.inPlayroom || player.unit || player.isFree(x, z, 0, OUTDOOR_CATS.exploration.footRadius - PLAYER.radius)),
  hour: () => day.hour, month: () => day.month,
  food: () => fishing.feedable, onFed: (f) => fishing.eatenByCat(f), // #1782: a raw caught fish nearby, eaten as the ordinary cat's (#1766)
  onSeen: (name) => { const r = foundOutdoorCat(name); if (r) badge(huntText(r, MEDAL_MAX_LEVEL), false); }, // #1885: "Hitta alla utekatter"
  prey: () => { // squirrels on the ground, and (#2182) small birds sitting on the ground (pooled wrappers: no allocation per frame)
    const out = catPrey; out.length = 0;
    for (const a of squirrels?.animals ?? []) if (a.group.visible && Math.abs(a.brain.y - parkGround(a.brain.x, a.brain.z)) < 0.15) out.push(a.brain);
    if (birds) { let k = 0; for (const b of birds.groundBirds(catBirdTmp)) { const p = catBirdPool[k++] ??= { kind: 'bird', x: 0, z: 0 }; p.x = b.x; p.z = b.z; out.push(p); } }
    return out;
  },
  perched: () => (birds ? birds.perchedBirds(catPerched) : catPerched) }); // #2182: birds in trees / on roofs, for chattering
const mieleFrustum = new THREE.Frustum(), mieleAt = new THREE.Vector3();
function checkMiele() {
  if (!cat.visible || !cat.isMiele || cat.seen || cat.held || cat.leaving?.hurt) return;
  const head = cat.head.getWorldPosition(mieleAt);
  if (head.distanceTo(camera.position) > MIELE.see) return;
  camera.updateMatrixWorld();
  mieleFrustum.setFromProjectionMatrix(buttMat.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  if (!mieleFrustum.containsPoint(head) || behindWall(head)) return;
  cat.seen = true;
  cat.mieleDaily?.seen();
  const again = !!stats.seen?.miele?.Miele;
  bump('miele', 1, 'Miele');
  badge(again ? '💖 Miele igen!' : '💖 Du hittade Miele!', false);
  fireworks.burst(head.clone());
  sfx.meow(head, cat.variant.pitch * (cat.breed.pitch ?? 1), cat.voice);
  sfx.pling(head, 1.2);
}

/** A stable name for a thing you use (its name and where it is), for the points that come once per thing (#197). */
function idOf(t) {
  const o = t.pickable ?? t.object;
  if (!o?.getWorldPosition) return t.name ?? t.kind;
  const p = o.getWorldPosition(new THREE.Vector3());
  return `${t.name ?? t.kind}@${p.x.toFixed(1)},${p.y.toFixed(1)},${p.z.toFixed(1)}`;
}
/** Open/close a door (with sound); the cat may turn up (or leave) behind doors you open. */
function useDoor(door) {
  const opening = !door.isOpen;
  door.toggle();
  if (opening) bump('doors', 1, idOf(door));
  const [x, z] = door.opening().center;
  const pos = { x, y: player.pos.y + 1.1, z };
  if (door.kind === 'swing') {
    if (opening) sfx.doorOpen(pos);
    else sfx.doorClose(pos, 0.5);
  } else {
    sfx.slide(pos, { dur: 0.45, wardrobe: door.kind === 'wardrobe' });
  }
  if (opening && world.furnitureOn) cat.onOpen(door, player.pos);
  else cat.onClose(door);
}

/** E on a visited flat's door, window, letter box or toilet lid (#574): it opens and shuts like ours, but nothing counts
 * (no score, no cat) and nothing is kept: the flat is empty and shut on every visit. */
function visitUse(thing) {
  shadowState.hold = 1.5;
  if (focusPoint && thing === focused && !heldItem()) hand.reach(focusPoint);
  const opening = !thing.isOpen;
  thing.toggle();
  if (thing.kind === 'swing' || thing.kind === 'sliding' || thing.kind === 'wardrobe') {
    const [x, z] = thing.opening().center, pos = { x, y: player.pos.y + 1.1, z };
    if (thing.kind === 'swing') { if (opening) sfx.doorOpen(pos); else sfx.doorClose(pos, 0.5); }
    else sfx.slide(pos, { dur: 0.45, wardrobe: thing.kind === 'wardrobe' });
  } else if (thing.kind === 'lid') sfx.lid(thing.object.getWorldPosition(new THREE.Vector3()), thing.isOpen);
}

// #2193: the profile of a step (snow crunch, wet splash, hollow stair, leaf rustle) from the ground class and the weather state that
// already exists (snow cover, ground wetness, temperature, month); `groundWet` / `snowState` are read once per audible step.
const stepProfile = (pos) => pickStep(stepInfo(world, pos), { snow: snowState.driven ? snowState.cover : calendarCover(day.month),
  wet: groundWet.wet, temp: weather.temp ?? 10, month: day.month });
// footsteps every stride while walking on the ground
let stride = 0;
const lastPos = new THREE.Vector3();
function footsteps() {
  const d = Math.hypot(player.pos.x - lastPos.x, player.pos.z - lastPos.z);
  lastPos.copy(player.pos);
  if (d > 0.5 || player.vy !== 0 || player.flying || player.swim) return; // teleport / falling / flying (#359) / swimming (#1943: no footsteps or step count)
  bump('metres', d);
  stride += d;
  if (stride < (player.sprinting ? PLAYER.strideRun : PLAYER.strideWalk)) return;
  stride = 0;
  bump('steps');
  sfx.step(stepProfile(player.pos));
}
function spawnAtStart() {
  slideRide.cancel(false); // a reset owns the new position, never return to an old ride start
  player.spawn(START.x, START.z, THREE.MathUtils.degToRad(START.yawDeg));
  camera.rotation.x = THREE.MathUtils.degToRad(START.pitchDeg);
}
spawnAtStart();
// after the "Ladda om" button: back where the visitor was (resume.js), unless that spot is no longer
// walkable (the plan changed) — then the usual start. The start screen offers "Börja från start".
let savedPlayerWorld = null;
try { if (!lifeDev()) savedPlayerWorld = JSON.parse(localStorage.getItem('lunden.playerWorld')); } catch { /* unavailable */ }
if (!savedPlayerWorld?.playerSnapshot || ![savedPlayerWorld.x, savedPlayerWorld.z, savedPlayerWorld.feetY, savedPlayerWorld.yaw, savedPlayerWorld.pitch].every(Number.isFinite)) savedPlayerWorld = null;
const resumed = takeResume() ?? (account.place && !lifeDev() ? { ...savedPlayerWorld, ...account.place } : savedPlayerWorld); // #3477: a new visit starts where the player's last one was, on any device
if (resumed && !resumed.world && savedPlayerWorld?.world) {
  resumed.world = savedPlayerWorld.world; resumed.playerSnapshot = true;
}
function resumeAt(r) {
  if (r.room) playroom.setInside(true); // the children's room (#1572): the same entry the door uses, drawn before the checks
  player.spawn(r.x, r.z, r.yaw);
  player.pos.y = r.feetY;
  player.eyeY = r.feetY + PLAYER.eye;
  camera.position.y = player.eyeY;
  camera.rotation.x = r.pitch;
  player.unstick(0, true); // a record inside a piece of furniture / the car: the nearest free floor (#314)
  // reject spots inside a wall: one standing step must not push the visitor away
  const before = player.pos.clone();
  player.update(1 / 60);
  if (player.pos.distanceTo(before) > 0.05 || Math.abs(player.groundAt(r.x, r.z, r.feetY) - r.feetY) > 0.3) { playroom.setInside(false); spawnAtStart(); return false; }
  return true;
}

// Debug/screenshot helper: ?at=x,z,yawDeg[,pitchDeg[,feetY]] places the camera (plan metres).
const at = new URLSearchParams(location.search).get('at');
if (at) {
  const [x, z, yaw = 180, pitch = 0, feet] = at.split(',').map(Number);
  player.spawn(x, z, THREE.MathUtils.degToRad(yaw));
  if (feet !== undefined) { player.pos.y = feet; player.eyeY = feet + 1.62; }
  camera.position.y = player.eyeY;
  camera.rotation.x = THREE.MathUtils.degToRad(pitch);
}
// &fall=h (#361): drop from h m above the ground here (a test of falling until the jetpack / roofs can give one)
if (params0.has('fall')) player.pos.y += Number(params0.get('fall') || 5);
if (params0.has('jetpack')) jetpack.putOn(); // &jetpack (#359): on your back from the start (outdoors only)
// the resumed place (not with ?at=): back to the same spot and view (the clock is real, #143); the start screen then
// says so and offers "Börja från start" instead
const resumeEl = document.getElementById('resume');
const resumeOk = !!resumed && !at && resumeAt(resumed); // the place; the clock is the real one (#143) unless a mid-visit record keeps the world (#277, below)
// reloaded mid-visit (#181): no start screen, straight back in (see `continueAfterReload` below); a record made
// on the start screen (no mode) shows it with "Du fortsätter där du var" as before
if (resumeOk && !resumed.mode) resumeEl.hidden = false;
if (!(resumeOk && resumed.mode)) document.documentElement.classList.remove('resuming'); // no (good) record after all: the start screen (#222)
/** Back to the real time and date (#143): the wall clock and the cat calendar show now, not what was spooled or picked. */
function realNow() { clockPanel.toNow(); } // explicit Nu only; server chooses Lund now
const toStartDone = document.getElementById('to-start-done');
document.getElementById('restart')?.addEventListener('click', () => {
  spawnAtStart();
  resumeEl.hidden = true; // #1865: restarting the place never overwrites the shared clock
});
/** "Gå till startplatsen" in the menu (#665): only the place changes — out of a seat / bed / the car the usual way, off a
 * wall or strand, out of the lift or the air, to START. The clock, the weather, what you hold, the suit / jetpack and
 * everything else carry on as they were. */
function goToStart(spawn = spawnAtStart) {
  slideRide.cancel(false);
  if (rest.active) standUp(); // (the TV / the film monitor as on getting up)
  const sh = suit.shot;
  if (sh && !sh.stuck) { sh.stuck = true; sh.at = sh.t; } // a web still on its way sticks to nothing (no swing from afar)
  spawn(); // (spawn: no fall, flight, climb, swing or glide; the feet on the ground there)
  player.unstick(0, true); // (our car parked right there, #314)
}
document.getElementById('to-start')?.addEventListener('click', () => {
  goToStart();
  resumeEl.hidden = true;
  if (toStartDone) {
    toStartDone.hidden = false;
    setTimeout(() => { toStartDone.hidden = true; }, 3000);
  }
  resumeFromMenu();
});
const params = new URLSearchParams(location.search);
if (params.has('shot')) { overlay.hidden = true; if (loadingEl && startupSceneReady) loadingEl.hidden = true; }
if (params.has('tv')) for (const t of world.furnitureTargets) if (t.kind === 'tv') t.toggle();
// Sovrum 4's laptop (#283): every clip kind seen counts once (stats `clips`); &laptop switches it on (screenshots)
const laptops = [...new Set(world.furnitureTargets.filter((t) => t.kind === 'laptop').map((t) => t.laptop))];
for (const l of laptops) l.onClip = (key) => bump('clips', 1, key);
if (params.has('laptop')) for (const l of laptops) l.set(true);
// the smart speakers (#325): E wakes one, it answers (the time, the weather, the coffee, jokes …)
const nests = new Nests(world.furnitureTargets.filter((t) => t.kind === 'nest'), { day, weather, coffee: world.lids.find((l) => l.kind === 'coffee'), camera, layer: document.getElementById('speech') });
// light modes from the smart speakers (#1176): their E opens a menu — Prata (the answer above), Ljuslägen …, Myslägen …
const lightModes = new LightModes(lights, undefined, sonos); // (the disco plays the SYMFONISK music, #1177)
for (const sp of nests.speakers) sp.target.options = () => lightModes.rows(
  () => { sp.target.toggle(); bump('nest', 1, idOf(sp.target)); },
  (text, key) => nests.reply(sp, { key, text }));
// the power cut (#604, power.js): the fuse box in the hall's EL/C cabinet; Kv. Lunden dark until it is mended (never saved)
const power = new Power(scene, world.lids.find((l) => l.fuse));
const scooterHatchAt = new THREE.Vector3(); // #2229 (scratch: a scooter's hatch in the world)
const POWERED = new Set(['tv', 'pc', 'laptop', 'speaker', 'nest', 'hob', 'hood', 'coffee', 'liftcall', 'liftbtn', 'garagebutton', 'microwave']); // E targets that need the mains
power.onCut = () => { // screens, music and the cooker go off and stay off (only the lamps come back as they were)
  for (const t of world.furnitureTargets) { if ((t.kind === 'tv' || t.kind === 'pc') && t.isOpen) t.toggle(); t.mains?.(false); }
  for (const l of laptops) l.set(false);
  if (sonos.playing) sonos.pause();
  world.hob?.set(false); world.hood?.set(false);
  nests.powered = false; window.speechSynthesis?.cancel(); core.setPower(false); garage.powerOff = true;
  lightModes.release(); // (#1176: the lamps stay as they are; the mode is over)
  mainsAppliances(false);
};
// #612: fridge/freezer/oven/microwave lamps dark, a brew, the dishwasher and the laundry programmes pause and go on afterwards
const mainsAppliances = (on) => { for (const l of world.lids) l.mains?.(on); dishProg?.mains(on); laundry.washer?.mains(on); laundry.dryer?.mains(on); };
power.onRestore = () => { for (const t of world.furnitureTargets) t.mains?.(true); nests.powered = true; core.setPower(true); garage.powerOff = false; mainsAppliances(true); };
{ const findTv = remote.findTv; remote.findTv = () => (power.on ? findTv() : null); } // the remote does nothing in a power cut
if (params.has('turbo')) turbo.start(); // Kaffeturbo at once (screenshots, #217)
// ?open opens every door (screenshots of open doors/wardrobes)
// &water turns every tap on (screenshots)
// &tv switches the TV on (screenshots)
if (params.has('water')) for (const t of taps) t.toggle();
if (params.has('open')) for (const d of [...world.doors, ...world.lids, ...world.furnitureTargets.filter((t) => t.kind === 'appliance' || t.kind === 'cabinet')]) { d.toggle(); for (let i = 0; i < 30; i++) d.update(0.1); } // + cabinet doors / drawers in the furniture
if (params.has('open')) { airFryer.setOpen(true); airFryer.update(1); } // the air fryer's basket out too (#296 screenshots)
if (params.has('toaster') && toaster) { toaster.take(); toaster.placeAt(new THREE.Vector3(5.24, KITCHEN.baseTop + KITCHEN.worktop, 4.62)); toaster.model.rotation.set(0, Math.PI / 2, 0); toaster.setPlugged(true, true); toaster.press(); toaster.left = 600; toaster.update(2); } // &toaster: out on the worktop, plugged in, toasting (for a long while) (#401 screenshots)
if (params.has('fries') && fries) { airFryer.setOpen(true); airFryer.update(1); fries.cooked(); } // &fries: golden, steaming fries in the open basket (#301 screenshots)
// ?cat=x,z[,yaw[,feetY]] puts the cat somewhere (screenshots)
if (params.has('cat')) {
  const [x, z, yaw = 0, y = 0] = params.get('cat').split(',').map(Number);
  cat.object.position.set(x, y, z);
  cat.object.rotation.y = THREE.MathUtils.degToRad(yaw);
  cat.object.visible = true;
  // &catb=i breed, &catv=i coat (of that breed, or of all coats for a huskatt)
  const ordinary = BREEDS.filter((b) => !b.superRare); // Miele only with &miele (#328)
  const breed = params.has('miele') ? BREEDS.find((b) => b.superRare) : ordinary[Number(params.get('catb') ?? 0) % ordinary.length];
  const coats = breed.name === 'huskatt' ? VARIANTS : breed.coats;
  cat.setCat(breed, coats[Number(params.get('catv') ?? 0) % coats.length], params.has('kitten')); // &kitten: a kitten (#363)
  if (cat.kitten) { cat.catName = kittenName(); cat.forceKitten = false; }
  if (breed.superRare) cat.forceMiele = false; // she is here already
  cat.t = Number(params.get('catt') ?? 1.5);
  cat.nextMeow = 1e9;
  // &catwalk: up on all four, walking on the spot (#224; &catt = the moment in the gait)
  if (params.has('catwalk')) cat.walkOnTheSpot();
  // &cattail: the tail always up, the X showing (#262)
  if (params.has('cattail')) { cat.forceTail = true; cat.updateTail(0); cat.tailU = 1; }
  if (params.has('catsleep')) { cat.rest = { kind: params.get('catsleep') || 'sun', wake: null }; cat.ignored = -1e9; } // &catsleep[=sun|warm|bed]: asleep curled up there (#2192 screenshots)
  cat.update(0);
  // &pet: the cat is being petted (screenshots)
  if (params.has('pet')) { cat.pet(player.pos); cat.petT = 1e9; cat.update(1.1); }
}
// ?note opens the changelog note (screenshots)
if (params.has('note')) showNote(true);
// ?clock opens the wall clock's strip (screenshots)
if (params.has('clock')) showClock(true);
// ?clip=y cuts away everything above height y (plan check from above)
if (params.has('clip')) renderer.clippingPlanes = [new THREE.Plane(new THREE.Vector3(0, -1, 0), Number(params.get('clip')))];

// --- input ---------------------------------------------------------------
// Mouse/keyboard uses pointer lock; touch (phone, tablet, Surface screen) uses an
// on-screen joystick + drag to look. The start screen lets the visitor pick.
const canvas = renderer.domElement;
const stickEl = document.getElementById('stick');
let locked = false;
let statsOpen = false, statsFreed = false;
export const isPhoneDevice = () => document.body?.classList?.contains('phone')
  || (window.matchMedia?.('(pointer: coarse) and (hover: none)').matches ?? false)
  || /Mobi|Android.*Mobile|iPhone|iPod/i.test(navigator.userAgent)
  || (typeof location !== 'undefined' && /[?&]phone\b/.test(location.search));
let activeMode = isPhoneDevice() ? 'touch' : null;
let lastPointerType = 'mouse';
window.addEventListener('pointerdown', (e) => {
  lastPointerType = e.pointerType;
  if (e.pointerType === 'touch' && isPhoneDevice() && !touch.enabled && !locked && overlay.hidden) {
    activeMode = 'touch';
    touch.enabled = true;
    document.body.classList.add('touch');
    if (armEl) armEl.hidden = true;
  }
}, { capture: true, passive: true });
const touch = setupTouch({ onLook: (dx, dy) => look(dx * TOUCH.look.sens, dy * TOUCH.look.sens), blocked: () => outdoorGym.isActive(rest) }); // eased per frame by touch.update (#1088)
if (params0.has('spidersuit')) suit.putOn(); // &spidersuit (#597): the suit on from the start; after `touch`, which its badge reads (#601)
function gymInputAllowed(){return outdoorGym.isActive(rest)&&rest.t>=1&&active()&&overlay.hidden&&!otherOverlay()&&!document.hidden&&!reading&&!drawing.active&&!fall.active;}
const gymHUD=new GymEffortHUD({gym:outdoorGym,rest,allowed:gymInputAllowed,touch:()=>touch.enabled});
const touchLayout = setupTouchLayout(); // own button layout (#1090): opened from the pause menu, applied in play
const active = () => !statsOpen && (locked || touch.enabled);

// Selecting the cinema screen frees the pointer for film discovery and playback.
const closeVideoControls = reason => {
  reading = false; player.keys.clear(); touch.analog.x = touch.analog.y = 0;
  if (binderFreed) {
    binderFreed = false;
    if (reason === 'button'||reason==='selected') canvas.requestPointerLock()?.catch(() => { armEl.hidden = false; });
    else if (reason === 'Escape') { overlay.hidden = true; armEl.hidden = false; }
  }
};
const cinema = new CinemaPlayer(document.getElementById('cinema-player'),closeVideoControls,cloudUrl() ? `${cloudUrl()}/youtube-search` : '');
const openVideoControls=()=>{reading=true;player.keys.clear();touch.analog.x=touch.analog.y=0;if(locked){binderFreed=true;document.exitPointerLock();}};
const tvMedia=new TVMedia({canvas,targets:world.furnitureTargets,template:document.getElementById('cinema-player'),onClose:closeVideoControls,onOpen:openVideoControls,endpoint:cloudUrl()?`${cloudUrl()}/youtube-search`:'',onNotice:t=>badge(t,false)});
remote.onVideo=tv=>santaTV.active&&tv===santaTV.tv&&santaTV.activate()||tvMedia.show(tv);remote.onPower=tv=>tvMedia.power(tv);remote.onTvSwitch=(tv,kind)=>tvMedia.switchTv(tv,kind);
remote.onSeek=(tv,delta)=>{const ok=tvMedia.seek(tv,delta);if(!ok)badge('Någon annan styr TV:n just nu. Försök igen om en stund.',false);return ok;};
const computerHub=new ComputerHub({lowMemory,onNotice:text=>badge(text,false),canvas,targets:[...world.furnitureTargets,...playroom.devices.computers.map(s=>s.target)],template:document.getElementById('cinema-player'),onClose:closeVideoControls,onOpen:openVideoControls,endpoint:cloudUrl()?`${cloudUrl()}/youtube-search`:'',boards:new GameBoards({url:cloudUrl(),id:()=>leaderboard.id,name:()=>leaderboard.name,look:()=>leaderboard.lookCode})}); // #1577: game top lists
playroom.devices.onComputerRequest=target=>computerHub.show(target);
cinema.surface = new CinemaSurface(canvas, playroom.devices.tv.mesh);
cinema.soundSource = playroom.devices.tv.mesh; cinema.soundSpeakers = playroom.cinemaSpeakers; // #1641
playroom.devices.onVideoRequest = () => {
  if (!playroom.inside) return;
  if(cinema.activate())return;
  reading = true; player.keys.clear(); touch.analog.x = touch.analog.y = 0;
  if (locked) { binderFreed = true; document.exitPointerLock(); }
  cinema.show();
};
playroom.devices.onLeave = () => cinema.leave('exit');
playroom.posters.endpoint = cloudUrl() ? `${cloudUrl()}/cinema/posters` : ''; // #1575: the BIO's daily film posters (fetched on entering)
playroom.roomPhotos.endpoint = cloudUrl() ? `${cloudUrl()}/playroom/posters` : ''; // #1670: real posters for the hall, SPEL and BILJARD (fetched on entering)
cinema.onNotice = text => badge(text, false); // #1575: a poster's start/refusal, shown without the dialog

// Native mouse lock picks the crosshair on mousedown. Free touch/pen picks the
// tapped canvas coordinate on release; drags, cancelled and secondary touches do not pick.
let measureDown = null;
canvas.addEventListener('pointerdown', (e) => {
  if (!measure.active || !active() || !overlay.hidden || locked || !e.isPrimary || e.button !== 0) return;
  measureDown = { id: e.pointerId, x: e.clientX, y: e.clientY, moved: false };
});
canvas.addEventListener('pointermove', (e) => {
  if (measureDown?.id === e.pointerId && Math.hypot(e.clientX - measureDown.x, e.clientY - measureDown.y) >= 10) measureDown.moved = true;
});
canvas.addEventListener('pointercancel', () => { measureDown = null; });
canvas.addEventListener('pointerup', (e) => {
  const down = measureDown; measureDown = null;
  if (!measure.active || !active() || !overlay.hidden || locked || down?.id !== e.pointerId || down.moved || Math.hypot(e.clientX - down.x, e.clientY - down.y) >= 10) return;
  const rect = canvas.getBoundingClientRect();
  measure.press(new THREE.Vector2((e.clientX - rect.left) / rect.width * 2 - 1, 1 - (e.clientY - rect.top) / rect.height * 2));
});

// #1664: DJ taps use the physical control coordinate; drags keep ordinary touch look.
const djInput = new DJInput({canvas,room:playroom,camera,touch:()=>touch.enabled,
  ready:()=>active() && overlay.hidden && !reading && !measure.active,
  blocked:p=>behindWall(p),use:t=>use(t)});

function look(dyaw, dpitch) {
  if (reactionCam.active && Math.hypot(dyaw, dpitch) > 0.05) stopReactionCam(true);
  const k = binoculars.lookScale(); dyaw *= k; dpitch *= k; // #1706: slower while the binoculars are raised
  camera.rotation.y -= dyaw;
  camera.rotation.x = THREE.MathUtils.clamp(camera.rotation.x - dpitch, -PLAYER.pitchLimit, PLAYER.pitchLimit);
  rest.clampLook(camera); // sitting / lying: only so far
}

let played = false; // left the start screen at least once this visit (an F5 then carries on, #203)
function updateAppMenu() {
  const quit = document.getElementById('quit');
  quit.hidden = isPhoneDevice() || activeMode === 'touch';
  if (quit.hidden) document.getElementById('quit-help').hidden = true;
  document.getElementById('app-section-title').hidden = quit.hidden && document.getElementById('install-btn').hidden;
}
function showOverlay(show) {
  updateAppMenu();
  if (overlay.hidden === !show) return;
  if (!show) menuSettings.close(false);
  resetFrameRate('overlay-' + (show ? 'show' : 'hide'));
  if (!show) { played = true; document.getElementById('reset-done').hidden = true; if (loadingEl && startupSceneReady) loadingEl.hidden = true; } // "Hemmet är återställt" only until the visit starts (#303)
  overlay.hidden = !show;
  hud.hidden = show;
  const cornerQr = document.getElementById('corner-qr');
  if (cornerQr) cornerQr.hidden = !show;
  if (show && typeof presence !== 'undefined') {
    presence.beat();
    renderMenuPresence(presence);
  }
  document.body.classList.toggle('touch', touch.enabled);
  const layoutBtn = document.getElementById('menu-touch-layout'); // touch play only (#1090)
  if (layoutBtn) layoutBtn.hidden = !(activeMode === 'touch' || isPhoneDevice());
  const kicker = document.getElementById('menu-kicker');
  const title = document.getElementById('menu-title');
  const desc = document.getElementById('menu-desc');
  const mouseBtn = document.getElementById('start-mouse');
  const touchBtn = document.getElementById('start-touch');
  const goBtn = document.getElementById('start-go');
  if (show) document.getElementById('welcome-more').open = played;
  if (show && played) {
    if (kicker) kicker.textContent = 'KV. LUNDEN / L1007 · PAUS';
    if (title) title.textContent = 'Pausmeny';
    if (desc) desc.textContent = 'Spelet är pausat. Välj Fortsätt för att återgå till lägenheten, eller välj en åtgärd nedan.';
    if (mouseBtn) mouseBtn.textContent = 'Fortsätt (Mus & tangentbord)';
    if (touchBtn) touchBtn.textContent = 'Fortsätt (Touch)';
    if (goBtn) goBtn.textContent = 'Fortsätt';
  } else if (show) {
    if (kicker) kicker.textContent = 'KV. LUNDEN / L1007';
    if (title) title.textContent = 'Välkommen till Lunden.';
    if (desc) desc.textContent = 'Kliv in i L1007, upptäck kvarteret och gör dig hemmastadd. Det finns alltid något nytt att hitta.';
    if (mouseBtn) mouseBtn.textContent = 'Mus & tangentbord';
    if (touchBtn) touchBtn.textContent = 'Touch';
    if (goBtn) goBtn.textContent = 'Börja';
  }
}

// Explicit choice on the start screen — a Surface has both a touchscreen and a keyboard.
let startClickAt = -1e9, lockRetried = false;
function startMouse() {
  activeMode = 'mouse';
  updateAppMenu();
  initAudio();
  startClickAt = performance.now(); lockRetried = false;
  canvas.requestPointerLock()?.catch?.(() => {}); // a refusal also fires pointerlockerror (handled below)
}
document.getElementById('start-mouse').addEventListener('click', startMouse);
// Esc on the start screen = "Mus & tangentbord". Browsers don't count Esc as a user gesture, so
// it can't grab the mouse or start the sound itself: it closes the start screen and the next
// click (anywhere) does exactly what the button does — #arm is a see-through click catcher with a small
// line at the bottom, no box (#190). Esc in the game still just frees the mouse.
const armEl = document.getElementById('arm');
function resumeFromMenu() {
  const useTouch = isPhoneDevice() || activeMode === 'touch' || lastPointerType === 'touch';
  if (useTouch) {
    activeMode = 'touch';
    initAudio();
    touch.enabled = true;
    if (armEl) armEl.hidden = true;
    showOverlay(false);
  } else {
    activeMode = 'mouse';
    initAudio();
    showOverlay(false);
    if (armEl) armEl.hidden = locked;
    canvas.requestPointerLock()?.catch?.(() => {});
  }
}
let unlockedAt = -1e9;
const otherOverlay = () => ['settings-dialog', 'loading', 'install', 'reset-confirm', 'player-dialog', 'leaderboard-dialog', 'medal-dialog', 'privacy-dialog', 'note', 'task-note', 'terminal', 'cheat-note', 'binder-view', 'poster-panel'].some((id) => {
  const el = document.getElementById(id);
  return el && !el.hidden && !el.classList.contains('done');
})
  || getComputedStyle(document.getElementById('rotate')).display !== 'none';
// #1711: medals (the grid in the menu, the spinning medal on a new level, bonus through the ordinary score)
const medals = new Medals({ stats, boards: leaderboard.boards, pay: (n) => bump('medalPoints', n), save: () => keepCatCounts(), sound: () => sfx.medal(), badge: (t) => badge(t, false),
  canShow: () => overlay.hidden && !otherOverlay() && !tvMedia.open && rest.spot?.pc !== 'film' && !document.hidden,
  pop: document.getElementById('medal-pop'), dialog: document.getElementById('medal-dialog'), grid: document.getElementById('medal-grid'), count: document.getElementById('medal-count') });
leaderboard.boards.onMedals = account.onMedals = (m) => medals.take(m);
if (account.medals) medals.take(account.medals);
document.getElementById('menu-medals')?.addEventListener('click', () => medals.open());
document.getElementById('medal-dialog-close')?.addEventListener('click', () => medals.close());
document.addEventListener('keydown', (e) => { if (e.code === 'Escape' && !medals.dialog.hidden) { e.preventDefault(); medals.close(); } });
document.addEventListener('keydown', (e) => {
  if (e.code !== 'Escape' || locked || overlay.hidden || otherOverlay()) return;
  if (performance.now() - unlockedAt < 700) return; // the Esc that just freed the mouse
  e.preventDefault();
  overlay.hidden = true;
  armEl.hidden = false;
});
armEl.addEventListener('keydown', e => {
  if (e.target === armEl && (e.code === 'Enter' || e.code === 'Space')) { e.preventDefault(); armEl.hidden = true; startMouse(); }
});
armEl.addEventListener('click', (e) => {
  if (isPhoneDevice() || lastPointerType === 'touch' || e.pointerType === 'touch') {
    armEl.hidden = true;
    document.getElementById('start-touch')?.click();
    return;
  }
  armEl.hidden = true;
  startMouse();
});
const armTouchBtn = document.getElementById('arm-touch');
if (armTouchBtn) {
  armTouchBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    armEl.hidden = true;
    document.getElementById('start-touch')?.click();
  });
}
// refused (Chrome wants ~1 s between freeing the mouse and taking it again): try once more while the click
// still counts as a gesture, else the game shows and the next click takes the mouse — never back to the start
// screen, never a box to click (#190)
document.addEventListener('pointerlockerror', () => {
  if (isPhoneDevice()) {
    armEl.hidden = true;
    document.getElementById('start-touch')?.click();
    return;
  }
  if (!lockRetried && performance.now() - startClickAt < 4000) { lockRetried = true; setTimeout(() => canvas.requestPointerLock()?.catch?.(() => {}), 1100); }
  showOverlay(false); armEl.hidden = false;
});
document.getElementById('start-touch').addEventListener('click', () => {
  activeMode = 'touch';
  initAudio();
  touch.enabled = true;
  armEl.hidden = true;
  // fullscreen first: orientation.lock only works there (Android); iOS gets the rotate hint
  document.documentElement.requestFullscreen?.()
    .then(() => screen.orientation?.lock?.('landscape'))
    .catch(() => {});
  showOverlay(false);
});
document.getElementById('start-go').addEventListener('click', () => document.getElementById('start-touch').click());
document.getElementById('menu-touch-layout')?.addEventListener('click', () => {
  // the editor shows the HUD over the paused game (CSS body.touch-editing); the menu returns when it closes (#1090)
  menuSettings.close(false);
  touchLayout.open(() => { menuSettings.open(); document.getElementById('menu-touch-layout')?.focus({ preventScroll: true }); });
});
pauseBtn.addEventListener('click', () => {
  touch.enabled = false;
  player.analog.x = player.analog.y = 0;
  showOverlay(true);
});
/** Are all the object's parents visible? (Its own flag is ignored: invisible pick helpers on taps and
 * mirrors are meant to be hit; what F hides is a parent group.) */
function shown(o) {
  if (o === taskCard.object && !o.visible) return false; // the sheet itself is the pick target on the fixed cupboard door (#3415)
  if (o.userData.seasonHidden) return false; // a loose thing on furniture the Christmas tree hides (#571)
  for (let p = o.parent; p; p = p.parent) if (!p.visible) return false;
  return true;
}
/** Sit down / lie down on the furniture you look at (the seat or side nearest the look ray). */
function sitOrLie(target) {
  life.interrupt('satte sig'); // (#372)
  raycaster.setFromCamera(center, camera);
  const spot = chooseSpot(target, raycaster.ray, cat.visible ? cat.object.position : null);
  if (!spot) return;
  if(target===roofPicnic.seat){roofPicnic.sync?.sit(spot,()=>{sitAt(target,spot,{x:player.pos.x,z:player.pos.z,y:player.pos.y,yaw:camera.rotation.y});bump('sat',1,`${target.name}@${spot.pos.x.toFixed(1)},${spot.pos.y.toFixed(1)},${spot.pos.z.toFixed(1)}`);sfx.rustle(spot.pos);});return;}
  sitAt(target, spot, { x: player.pos.x, z: player.pos.z, y: player.pos.y, yaw: camera.rotation.y });
  if (!target.swing && target.kind !== 'outdoorGym') bump(spot.kind === 'lie' ? 'lay' : 'sat', 1, `${target.name}@${spot.pos.x.toFixed(1)},${spot.pos.y.toFixed(1)},${spot.pos.z.toFixed(1)}`); // each ordinary seat / side of a bed once; playground swings add no reward (#1413)
  sfx.rustle(spot.pos);
  if (target.name === 'loungesoffan') beer.serve(spot); // a big beer on the table (#117, #472)
}
/** Down on `spot` of `target`; `stand` = where to get up again. `now`: already there (a reload putting you back, #277). */
function sitAt(target, spot, stand, now = false) {
  player.crouch = false;
  rest.begin(target, spot, stand);
  target.swing?.begin(); // #1413: restart the shared gentle swing phase from its current seat angle
  if (now) { rest.t = 1; camera.position.copy(rest.eyeAt(spot)); rest.clampLook(camera); }
  if (target.name === 'loungesoffan' && now && beer.out) beer.serve(spot);
  if (spot.pc) usePc(spot);
  if (spot.tv) { // sitting up in bed puts the room's TV on (#213), and getting up puts it off again
    const tv = world.furnitureTargets.find((t) => t.kind === 'tv' && t.room === spot.tv);
    if (tv && (!tv.isOpen || now)) { if (!tv.isOpen) { tv.toggle(); sfx.tvClick(tv.pickable.getWorldPosition(new THREE.Vector3()), true); } rest.tvOn = tv; }
  }
}
/** Seats position the monitor; registered computers require an explicit power-on (#1492). */
function usePc(spot) {
  let pc = null, best = 3; // the nearest PC: Olof's desk (#1566) is within 3 m of the gaming chair too
  for (const t of world.furnitureTargets) if (t.kind === 'pc') { const d = t.pickable.getWorldPosition(new THREE.Vector3()).distanceTo(spot.pos); if (d < best) { best = d; pc = t; } }
  if (!pc) return;
  pc.watch(spot.pc === 'film' ? spot.pos : null);
  if (!pc.isOpen&&!computerHub.sessions.has(pc.mediaId)) { pc.toggle(); sfx.tvClick(pc.pickable.getWorldPosition(new THREE.Vector3()), true); }
}
/** Drawing mode (#93): the view over the paper, the pointer free (mouse) / touch looking off, the palette. */
const drawPanel = document.getElementById('draw-panel');
const drawColors = drawPanel.querySelector('.colors');
DRAWING_COLORS.forEach((c, i) => {
  const b = document.createElement('button');
  b.style.background = c;
  b.title = `${i + 1}`;
  b.addEventListener('click', () => pickColor(i));
  drawColors.append(b);
});
function pickColor(i) {
  drawing.color = DRAWING_COLORS[i];
  [...drawColors.children].forEach((b, k) => b.classList.toggle('on', k === i));
}
pickColor(4);
let drawTouch = false;
function beginDraw() {
  drawing.begin();
  takeBtn.disabled = drawing.blank;
  drawPanel.hidden = false;
  promptEl.hidden = true;
  actionBtn.hidden = true;
  drawTouch = touch.enabled;
  touch.enabled = false; // the finger draws now, it doesn't look around
  if (locked) document.exitPointerLock();
}
function endDraw(byKey = 'E') {
  drawing.end();
  drawPanel.hidden = true;
  if (drawTouch) touch.enabled = true;
  else if (byKey === 'Escape') { overlay.hidden = true; armEl.hidden = false; } // Esc can't grab the mouse: click to go on
  else canvas.requestPointerLock();
}
drawPanel.querySelector('[data-act=clear]').addEventListener('click', () => { drawing.clear(); takeBtn.disabled = true; });
drawPanel.querySelector('[data-act=done]').addEventListener('click', () => endDraw('button'));
/** "Ta teckningen" (#176): out of drawing mode with the sheet in the hand; a fresh one on the desk. */
const takeBtn = drawPanel.querySelector('[data-act=take]');
function takeDrawing(byKey = 'button') {
  if (drawing.blank) return;
  endDraw(byKey);
  heldDrawing.take(drawing.take());
}
takeBtn.addEventListener('click', () => takeDrawing());
canvas.addEventListener('pointerdown', (e) => { if (drawing.active) { drawing.pointerDown(e.clientX, e.clientY, canvas); takeBtn.disabled = drawing.blank; e.preventDefault(); } });
canvas.addEventListener('pointermove', (e) => { if (drawing.active) drawing.pointerMove(e.clientX, e.clientY, canvas); });
window.addEventListener('pointerup', () => { if (drawing.active) drawing.pointerUp(); });
document.addEventListener('keydown', (e) => {
  if (!drawing.active) return;
  if (e.code === 'KeyE' || e.code === 'Escape') { e.preventDefault(); endDraw(e.code); }
  else if (e.code === 'KeyT') takeDrawing('E'); // T: take the drawing (#176)
  else if (/^Digit[1-9]$/.test(e.code)) pickColor(Number(e.code.slice(5)) - 1);
  e.stopImmediatePropagation();
}, true);

/** Stand up again where you stood before sitting / lying down. */
/**
 * Where to get up (#202, #302): where you stood before, unless that is behind you as you look now; then a free spot
 * in front of the seat, as straight ahead as there is room. Free = clear of walls and furniture, not inside a piece's
 * footprint (a table's middle is far from its edges) and reached from the seat without crossing furniture (not over the
 * dining table to its far side), not through a wall. None in front (a chair pushed in under the table): the old spot if
 * it is still free, else the nearest free spot all round (behind the chair), else the nearest free floor (#314). Out of a
 * bed (`bed`): the old spot whenever it is free (#314).
 */
function standSpot(seat, yaw, old, bed = false) {
  if (bed && standFree(seat, old.x, old.z, false)) return old; // out of a bed: where you got in (lying, "in front" means nothing, #314)
  const ahead = (old.x - seat.x) * -Math.sin(yaw) + (old.z - seat.z) * -Math.cos(yaw) >= 0;
  if (ahead && standFree(seat, old.x, old.z, false)) return old;
  const ring = (turns) => {
    for (const turn of turns) for (const d of [0.55, 0.7, 0.85, 1.0, 1.2, 1.4]) {
      const x = seat.x - Math.sin(yaw + turn) * d, z = seat.z - Math.cos(yaw + turn) * d;
      if (standFree(seat, x, z, true)) return { x, z };
    }
    return null;
  };
  const front = ring([0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9]); // straight ahead first
  if (front) return front;
  if (standFree(seat, old.x, old.z, false)) return old;
  // all round, nearest first, finer (a bunk between the wall and the desk leaves little floor)
  const turns = Array.from({ length: 41 }, (_, i) => (i % 2 ? 1 : -1) * Math.ceil(i / 2) * (Math.PI / 20));
  for (let d = 0.5; d < 2.05; d += 0.1) for (const turn of turns) {
    const x = seat.x - Math.sin(yaw + turn) * d, z = seat.z - Math.cos(yaw + turn) * d;
    if (standFree(seat, x, z, true)) return { x, z };
  }
  return player.nearestFree(seat.x, seat.z) ?? old; // never into a blocked spot (#314)
}
/** Can the visitor stand at (x, z) after getting up from `seat` (#302)? `path`: also the way there from the seat. */
function standFree(seat, x, z, path) {
  if (!player.isFree(x, z)) return false; // clear of walls and furniture, inside no footprint (#314)
  if (behindWall({ x, z })) return false; // (the camera is still at the seat)
  if (path) { // through no wall or window (#302: behindWall knows no windows), and out of the seat's own piece(s) and
    // never into another one: not over the table to its far side
    const [, dyn] = player.segments(), feet = player.obstacles();
    if ([...(world.levels[player.level]?.fixedSegments ?? []), ...dyn].some((sg) => crosses(seat.x, seat.z, x, z, sg))) return false;
    const own = feet.filter((q) => inPoly(q, seat.x, seat.z)), n = Math.ceil(Math.hypot(x - seat.x, z - seat.z) / 0.05);
    let out = false;
    for (let i = 1; i < n; i++) {
      const px = seat.x + (x - seat.x) * i / n, pz = seat.z + (z - seat.z) * i / n;
      const hit = feet.filter((q) => inPoly(q, px, pz));
      if (hit.length === 0) out = true;
      else if (out || hit.some((q) => !own.includes(q))) return false;
    }
  }
  return true;
}
function standUp() {
  if (reactionCam.active) stopReactionCam(false);
  if (slideRide.active) { slideRide.cancel(); return; }
  if (player.riding) { if (!player.dismountBicycle()) greet.sayMine('Här finns ingen säker plats att kliva av.'); return; }
  const film = rest.spot?.pc === 'film';
  const returnToEntry = rest.target?.returnToEntry; // #1818: fixed outdoor seats/swings return to their known safe approach point
  const bed = rest.target?.rest === 'lie'; // lying or sitting up in a bed (#213)
  const seat = rest.spot?.pos.clone(), lying = rest.kind === 'lie', inCar = rest.spot?.car; // out of the car: back where you stood, by the door (#250)
  // you keep looking the way you looked while seated (#202); lying you were facing the ceiling: level
  const yaw = camera.rotation.y, pitch = lying ? 0 : camera.rotation.x;
  const gymStand = outdoorGym.standAt(rest,player);
  if(rest.target===roofPicnic.seat)roofPicnic.sync?.releaseSeat();
  const s = rest.end();
  outdoorGym.update(0,rest);
  if (!s) return;
  if (rest.tvOn) { if (rest.tvOn.isOpen) { rest.tvOn.toggle(); sfx.tvClick(rest.tvOn.pickable.getWorldPosition(new THREE.Vector3()), false); } rest.tvOn = null; } // (#213)
  // getting up from the film: the monitor goes back to the desk (and the game) — the PC stays on
  if (film) for (const t of world.furnitureTargets) if (t.kind === 'pc') t.watch(null);
  const at = gymStand ?? (seat && !inCar && !returnToEntry ? standSpot(seat, yaw, s, bed) : s);
  player.spawn(at.x, at.z, yaw);
  camera.rotation.x = pitch;
  player.pos.y = s.y; // spawn() finds the ground floor; upstairs we stood on Övre plan
  player.eyeY = s.y + PLAYER.eye;
  camera.position.y = player.eyeY;
  sfx.rustle(camera.position);
}
/** A drink run over (#288, `o` = { at, color } from a glass / cup's overflow): a splash on the surface beside it, a deduction. */
function spill(o) {
  const side = new THREE.Vector3(camera.position.x - o.at.x, 0, camera.position.z - o.at.z).normalize().multiplyScalar(0.07);
  const from = o.at.clone().add(side), h = marks.hit(from.clone().setY(o.at.y + 0.12), from.clone().setY(o.at.y - 0.4));
  if (h?.object) marks.add('splash', h, { color: o.color, force: true, size: 0.08 });
  penalize('spill');
}
// --- a choice of actions (#367): a life-sim thing with several things to do. Mouse & keyboard: a list under the
// crosshair, E = the marked row, 1–4 pick, the wheel moves the mark; touch: a big button per row by the action button
// (buttons: touch.js never takes them for looking). Blocked rows say why in words.
const choicesEl = document.getElementById('choices');
const choices = { rows: null, target: null, sel: 0, key: '' };
function showChoices(rows, target) {
  const key = rows ? rows.map((r) => `${r.id}:${r.label}:${r.reason ?? ''}`).join('|') : '';
  if (target !== choices.target || key !== choices.key) {
    const keepSel = target === choices.target && rows && choices.rows && rows.length === choices.rows.length;
    Object.assign(choices, { rows, target, key, sel: keepSel ? choices.sel : Math.max(0, rows?.findIndex((r) => !r.reason) ?? 0) });
    renderChoices();
    choicesEl.hidden = !rows;
    if (rows && touch.enabled) fitChoiceLabels(choicesEl); // (#1116: measured once laid out)
  } else choices.rows = rows; // (fresh closures for run)
  choicesEl.hidden = !rows;
}
addEventListener('resize', () => { if (!choicesEl.hidden && touch.enabled) fitChoiceLabels(choicesEl); }); // (columns follow the short side)
// Short touch labels only when the aimed-at object unambiguously owns the action (#502).
// Item names and destinations remain in package/tool/transfer actions and blocked reasons.
function shortButtonLabel(target, label) {
  if(target?.kind==='outdoorGym')return `Träna – ${target.label}`;
  const text = label.trim(), name = target?.name;
  const structural = ['swing', 'sliding', 'cabinet', 'appliance', 'fridge', 'cardoor'].includes(target?.kind);
  const verbs = structural ? { öppna: 'Öppna', stänga: 'Stäng', 'dra ut': 'Dra ut', 'skjuta in': 'Skjut in' }
    : target?.kind === 'rest' ? { 'sätta dig i': 'Sitt ner', 'sätta dig på': 'Sitt ner', 'sätta dig upp i': 'Sitt upp', 'lägga dig i': 'Ligg ner' }
    : target?.kind === 'wipe' ? { torka: 'Torka' }
    : target?.kind === 'tap' ? { 'sätta på': 'Sätt på', 'stänga av': 'Stäng av' }
    : target?.kind === 'speaker' ? { 'spela musik på': 'Spela musik', 'styra musiken på': 'Styr musiken' }
    : target?.kind === 'ghost' ? { 'prata med': 'Prata', 'hälsa på': 'Hälsa', krama: 'Krama', pussa: 'Pussa' } // another player (#1405)
    : null;
  if (target?.kind === 'playroomBilliards') {
    if (!playroom.billiards.hasCue()) return 'Hämta en kö i stället först';
    const w = playroom.billiards.chargePower; return w === null ? 'Ladda stöt' : `Stöt ${Math.round(w * 100)} %`;
  } // #1637, #1661
  if (target?.kind === 'playroomCueRack') return heldItem()?.isBilliardCue ? 'Ställ tillbaka kö' : 'Ta biljardkö';
  if (verbs && name) for (const [verb, short] of Object.entries(verbs)) {
    if (text === `${verb} ${name}`) return short;
  }
  // Generic placement already shows the held item and its ghost. A specific destination stays named.
  if (target?.kind === 'place' && name === `${target.item?.name} här`) {
    if (text === `lägga ner ${name}`) return 'Lägg ner';
    if (text === `ställa ner ${name}`) return 'Ställ ner';
  }
  return text ? text[0].toUpperCase() + text.slice(1) : '';
}
function renderChoices() {
  choicesEl.replaceChildren();
  if (!choices.rows) return;
  choices.rows.forEach((r, i) => {
    const b = document.createElement('button');
    const text = touch.enabled ? shortButtonLabel(choices.target, r.label) : `${r.label[0].toUpperCase()}${r.label.slice(1)}`;
    b.textContent = touch.enabled ? (r.reason ? `${text} – ${r.reason}` : text) : `${i + 1}  ${text}${r.reason ? ` – ${r.reason}` : ''}${i === choices.sel ? '  ◀ E' : ''}`;
    b.className = `${i === choices.sel ? 'sel' : ''} ${r.reason ? 'no' : ''}`;
    b.dataset.i = i;
    b.addEventListener('click', (e) => { e.stopPropagation(); runChoice(i); });
    choicesEl.append(b);
  });
  if (!touch.enabled) { const h = document.createElement('div'); h.className = 'hint'; h.textContent = `${heldItem()?.clickIsUse ? 'E' : 'Klicka'} eller 1–${choices.rows.length} väljer · hjulet flyttar`; choicesEl.append(h); }
}
/** Do row `i` of the menu (a blocked one only clicks: its reason is on screen). */
function runChoice(i) {
  if (player.riding) return false; // stale menu rows cannot consume or take the reserved item
  const r = choices.rows?.[i];
  if (!r) return false;
  if (r.reason) { sfx.click(camera.position); return false; }
  if (!heldItem() && focusPoint && !r.noReach) hand.reach(focusPoint); // (#1405: a hug/kiss row waits for the room instead)
  shadowState.hold = 1.5;
  r.run();
  choices.key = ''; // (re-render with the new state)
  return true;
}
function moveChoice(d) {
  if (!choices.rows) return false;
  choices.sel = (choices.sel + d + choices.rows.length) % choices.rows.length;
  renderChoices();
  return true;
}
document.addEventListener('wheel', (e) => { if (locked && !statsOpen && !reading && choices.rows && moveChoice(Math.sign(e.deltaY))) e.preventDefault(); }, { passive: false });

// The playhouse door opens the hidden clubhouse for every avatar height (#1489).
// A short fade hides the teleport; the room's exit returns to the courtyard.
const roomFadeEl = document.createElement('div');
roomFadeEl.style.cssText = 'position:fixed;inset:0;z-index:9;pointer-events:none;background:#14232d;opacity:0;transition:opacity 0.2s linear';
document.body.appendChild(roomFadeEl);
let roomMoving = false;
function roomMove(go) { // fade to black, do `go` (the teleport), fade back in
  if (roomMoving) return;
  roomMoving = true;
  const [out, back] = PLAYROOM.fadeMs;
  roomFadeEl.style.transition = `opacity ${out}ms linear`; roomFadeEl.style.opacity = '1';
  setTimeout(() => {
    try { go(); } finally {
      camera.updateMatrixWorld();
      roomFadeEl.style.transition = `opacity ${back}ms linear`; roomFadeEl.style.opacity = '0';
      setTimeout(() => { roomMoving = false; }, back);
    }
  }, out + 30);
}
function enterPlayroom() {
  if (roomMoving || rest.active || player.riding || player.flying || player.fall || player.climb || player.swing) return;
  roomMove(() => {
    playroom.setInside(true);
    const a = playroom.arrival;
    player.spawn(a.x, a.z, a.yaw);
  });
}
function leavePlayroom() {
  if (roomMoving || rest.active || player.riding || player.flying || player.fall) return;
  roomMove(() => {
    const o = Playroom.outsideSpot;
    player.spawn(o.x, o.z, o.yaw);
    playroom.setInside(false);
  });
}

/** E / the action button on what you look at: doors toggle, the note opens. */
function use(thing) {
  if (thing === taskCard && !taskCard.object.visible) return; // focus can predate the furniture switch
  if (slideRide.active) { slideRide.cancel(); return; }
  if (thing.kind === 'football') { thing.toggle(); return; }
  if (thing.kind === 'outdoorGym') {if(!thing.blocked){sitOrLie(thing);}return;}
  if (thing.kind === 'courtyardSlide') { if (slideRide.begin(thing)) life.interrupt('åker rutschkana'); else badge('Gå till stegen med tomma händer och utan annan utrustning',false); return; }
  if (player.riding && thing.kind !== 'bicycle') return; // both hands are reserved for the actual handlebars
  if (thing.kind === 'bicycle') { if (player.riding) { standUp(); return; } if (rest.active) return; if (!player.mountBicycle(thing.bicycle)) greet.sayMine(thing.bicycle.isScooter ? 'Här går det inte att köra iväg elsparkcykeln säkert.' : 'Här går det inte att ta ut cykeln säkert.'); return; }
  if (thing.kind === 'scooterTune') { if (!thing.blocked) scooters.tuner.start(thing.scooter); return; } // #2229: held, like mending the fuse box
  if (thing.kind === 'santa') {
    if (!santa.visible || santaDelivery) return;
    if (handBusy()) { badge('Lägg ifrån dig det du håller först', false); return; }
    santaTV.activate(); santa.greet(); return;
  }
  if (thing.kind === 'playhouse') { enterPlayroom(); return; }
  if (thing.kind === 'playroomExit') { leavePlayroom(); return; }
  if (thing.kind === 'playroomBilliards') {
    if (heldItem() && !heldItem()?.isBilliardCue) { badge('Lägg ifrån dig det du håller först', false); return; }
    if (!playroom.billiards.hasCue()) { badge('Hämta en kö i stället först', false); return; }
    if (!playroom.billiards.shoot(camera)) badge(playroom.billiards.blockReason || 'Vänta tills bollarna ligger still', false);
    return;
  }
  if (thing.kind === 'playroomCueRack') { thing.toggle?.(); return; } // #1661: wall cue rack
  if (thing.kind === 'boule') { // #1370: throw the jack / the next boule at the aimed spot
    if (heldItem()) { badge('Lägg ifrån dig det du håller först', false); return; }
    badge(world.boule.throw(camera, focusPoint), false); return;
  }
  if (thing.kind === 'bouleMene') { badge(world.boule.newMene(), false); return; }
  if (thing.kind === 'bouleGame') { badge(world.boule.newGame(), false); return; }
  if (thing.kind === 'playroomDisco') { badge(playroom.toggleDisco(), false); return; } // #1365: the disco light on/off
  if (thing.kind === 'playroomPopcorn') { const text = thing.use(); if (text) badge(text, false); return; } // #1567: the popcorn cart
  if (thing.kind === 'playroomPoster') { if (thing.video) badge(cinema.playPoster(thing.video), false); return; } // #1575: a BIO poster starts its film on the screen
  if (thing.kind === 'playroomDevice') { badge(thing.use(), false); return; } // #1365: local TV and computer, E/touch
  if (thing.kind === 'playroomBilliardsMode') { const text = playroom.billiards.toggleMode(); if (text) badge(text, false); return; } // #1495: the shared wall screen
  if (thing.kind === 'playroomBilliardsRack') { const text = playroom.billiards.requestRack(); if (text) badge(text, false); return; }
  if (thing.kind === 'ghost' && weaponKey()) { // focus may predate a weapon change (#872)
    const held = heldItem();
    if (!held && suit.worn) suit.shoot();
    else held?.use(); // E/touch click is one use; pointer listeners own automatic trigger/release
    return;
  }
  if (thing.kind === 'rearrange') {
    if (thing.piece?.materialOnly) showConfigure(true, thing.piece);
    else rearrange.act(thing);
    return;
  }
  if (thing.kind === 'fusebox') { thing.power.use(); return; } // the power cut (#604): trip it, or mend it while held
  if (thing.visit && thing.kind !== 'mirror') { visitUse(thing); return; } // a visited flat's door, window or lid (#574; its mirrors: the avatar editor below, #1110)
  if (!['note', 'blind', 'curtain'].includes(thing.kind)) shadowState.hold = 1.5; // reading the DOM note moves no shadow caster (#669), nor does taking hold of a curtain (#3549)
  if (!heldItem() && thing.kind !== 'ghost' && !['rest', 'place', 'note', 'taskNote', 'clock', 'calendar', 'binder', 'poster', 'paper', 'mirror'].includes(thing.kind) && focusPoint && thing === focused) hand.reach(focusPoint); // the arm reaches out (#195)
  if (thing.options && thing.kind !== 'life' && choices.rows && choices.target === thing) { // a lamp with a choice (#428): the marked row
    runChoice(choices.sel);
    if (thing.kind === 'lamp' && thing.isOpen) bump('lights', 1, idOf(thing));
  } else if (thing.blocked && (thing.kind === 'appliance' || thing.kind === 'cabinet')) sfx.click(camera.position); // something stands on the secretary's flap / the cushion box's lid (#447)
  else if (thing.kind === 'djControl') thing.toggle();
  else if (thing.kind === 'note') showNote(true);
  else if (thing.kind === 'mirror') openAvatarCustomizer();
  else if (thing.kind === 'taskNote') showTaskNote(true);
  else if (thing.kind === 'clock') { showClock(true); bump('clock'); }
  else if (thing.kind === 'calendar') { showCalendar(true); bump('calendar'); }
  else if (thing.kind === 'blind' || thing.kind === 'curtain') showBlind(thing); // a pleated blind (#273), the curtains (#342)
  else if (thing.kind === 'binder') showBinder(true);
  else if (thing.kind === 'poster') showPoster(thing); // a taped-up drawing (#177)
  else if (thing.kind === 'switch' || thing.kind === 'lamp') { thing.toggle(); if (thing.isOpen && !thing.unit) bump('lights', 1, idOf(thing)); }
  else if (thing.kind === 'fridge') { thing.toggle(); if (thing.isOpen) bump('fridge', 1, idOf(thing)); }
  else if (thing.kind === 'keybox') { thing.toggle(); if (thing.isOpen) bump('cabinets', 1, idOf(thing)); }
  else if (thing.kind === 'appliance') { thing.toggle(); if (thing.isOpen) bump('appliances', 1, idOf(thing)); } // oven, microwave (#82)
  else if (thing.kind === 'coffee') thing.toggle();
  else if (thing.kind === 'microwave') thing.toggle(); // the microwave's panel / time button (#1210)
  else if (thing.kind === 'speaker') { if (!sonos.playing) sonos.play(); showSonos(true); } // music in all the speakers (#187)
  else if (thing.kind === 'grill' || thing.kind === 'kettle') { thing.toggle(); if (thing.on) bump('grill'); } // light / put out the courtyard's grill (#204) or the patio's kettle (#1121, #1194)
  else if (thing.kind === 'hood') { thing.toggle(); if (thing.on) bump('hood'); } // the cooker hood's fan (#194)
  else if (thing.kind === 'hob') { thing.toggle(); if (thing.on) bump('appliances', 1, 'hob'); } // the induction hob (#158)
  else if (thing.kind === 'cabinet') { thing.toggle(); if (thing.isOpen) bump('cabinets', 1, idOf(thing)); } // wall cabinets that open (#138)
  else if (thing.kind === 'cheat-note') thing.toggle();
  else if (thing.kind === 'target') thing.toggle(); // clear the score (#99)
  else if (thing.kind === 'rest') sitOrLie(thing);
  else if (thing.kind === 'life' && !thing.tooFar) { // a life-sim thing (#367): the chosen row of the menu, else its first allowed action
    const row = choices.rows && choices.target === thing ? choices.rows[choices.sel] : null;
    if (row) runChoice(choices.sel); else life.run(thing);
  }
  else if (thing.blocked) { const o = thing.overflow?.(); if (o) spill(o); else sfx.click(camera.position); } // put down what you hold first (#102); E on a full glass/cup anyway: it runs over (#288)
  else if (thing.kind === 'airfryer') { thing.toggle(); if (thing.isOpen) bump('appliances', 1, thing.id); } // the air fryer's basket / panel (#287)
  else if (thing.kind === 'airfry') thing.item.airfryHeld(); // a fish finger into the air fryer's basket (#287)
  else if (thing.kind === 'pourfries') thing.toggle(); // fries from the bag into the air fryer's basket (#301)
  else if (thing.kind === 'coffeejar' || thing.kind === 'mocca') thing.toggle(); // the coffee jar's scoop, the jug's water, the filter (#334)
  else if (thing.kind === 'wipe') thing.cloth.wipe(thing.point);
  else if (thing.kind === 'saber' || thing.kind === 'holdable' || thing.kind === 'cup') thing.toggle();
  else if (thing.kind === 'place') thing.item.placeAt(thing.point, thing.yaw); // (as the ghost showed it, #368)
  else if (thing.kind === 'fry') thing.item.intoPan(); // #708: clear refusal, keep the bird in hand
  else if (thing.kind === 'grillChicken') thing.item.intoGrill(thing.grill);
  else if (thing.kind === 'grillCatch') thing.item.intoGrill(thing.grill); // #1754: the caught fish onto the grill
  else if (thing.kind === 'fryCatch') thing.item.intoPan(pan); // #1754: … or into the pan
  else if (thing.kind === 'ovenChicken') thing.item.intoOven(); // #1219: onto the oven tray (#1887)
  else if (thing.kind === 'fryfish') thing.item.fryHeld(); // a fish finger into the pan (#214)
  else if (thing.kind === 'ovenfish') thing.item.ovenHeld(); // #1881: a fish finger onto the oven tray (#1887)
  else if (thing.kind === 'fryChicken') thing.item.intoFryer(); // #1881: clear refusal (too big), keep the bird in hand
  else if (thing.kind === 'ovenCatch') thing.item.intoOven(ovenTray); // #1881: the caught fish onto the oven tray (#1887)
  else if (thing.kind === 'fryerCatch') thing.item.intoFryer(airFryer); // #1881: … or the air fryer's basket
  else if (thing.kind === 'paper') { if (heldItem() === heldDrawing) heldDrawing.putBack(); else beginDraw(); } // holding the drawing: back on the desk (#176)
  else if (thing.kind === 'tape') { posters.tape(heldDrawing.image, thing.spot, heldDrawing.meta ?? {}); heldDrawing.release(); drawing.save(); bump('posted'); } // tape the drawing up (#176)
  else if (thing.kind === 'pc') { if(computerHub.show(thing))return;const on = thing.toggle(); if (on) bump('pc', 1, idOf(thing)); sfx.tvClick(thing.pickable.getWorldPosition(new THREE.Vector3()), on); }
  else if (thing.kind === 'nest') { thing.toggle(); bump('nest', 1, idOf(thing)); } // a smart speaker answers (#325)
  else if (thing.kind === 'laptop') { if(thing.part==='screen'&&computerHub.show(thing))return;if(thing.part==='power'&&computerHub.power(thing))return; // the screen: on, then the next clip; the keyboard: on / off (#283)
    const was = thing.isOpen;
    thing.toggle();
    if (thing.isOpen !== was) sfx.tvClick(thing.pickable.getWorldPosition(new THREE.Vector3()), thing.isOpen);
    else sfx.beat(thing.pickable.getWorldPosition(new THREE.Vector3()), 'hat', 0.2); // a soft swipe
  } else if (thing.kind === 'tv') {
    if (thing === santaTV.tv && santaTV.activate()) return;
    if(tvMedia.show(thing))return;
    const shared = tvMedia.switchTv(thing, 'toggle');
    const on = shared ? !thing.isOpen : thing.toggle();
    if (on) bump('tv', 1, idOf(thing));
    sfx.tvClick(thing.pickable.getWorldPosition(new THREE.Vector3()), on);
  } else if (thing.kind === 'parasol') {
    const opening = thing.toggle();
    bump('parasol');
    sfx.parasol(thing.pickable.getWorldPosition(new THREE.Vector3()).setY(2), opening);
  }
  else if (thing.kind === 'cardoor') thing.toggle(); // open / shut a door of our car (#250)
  else if (thing.kind === 'carmusic') thing.toggle(); // music in the car: on / off, ⏮ ⏭ (#268)
  else if (thing.kind === 'jetpack' || thing.kind === 'spidersuit') thing.toggle(); // put the jetpack / the suit on, stand it down (#359, #597)
  else if (thing.kind === 'liftcall' || thing.kind === 'liftbtn') thing.press(); // the lift (#415)
  else if (thing.kind === 'garagebutton') { thing.press(); bump('garageDoor'); } // the garage door's buttons (#358)
  else if (thing.kind === 'carkey') { thing.press(); car.call(); bump('car'); if (car.state === 'arriving') olofDriver.show(); } // beep beep: the car comes, or leaves (#173), Olof at the wheel (#599)
  else if (thing.kind === 'flush') { if (thing.toggle()) bump('flushes', 1, idOf(thing)); } // the toilet's flush button (#155)
  else if (thing.kind === 'lid') {
    thing.toggle();
    if (thing.isOpen) bump('lids', 1, idOf(thing));
    sfx.lid(thing.object.position, thing.isOpen);
  } else if (thing.kind === 'cat') { if (cat.isMiele && cat.canHold()) miele.take(); else cat.pet(player.pos); } // Single-action fallback; choices also offer carrying (#1066)
  else if (thing.kind === 'pony') thing.pet(); // pat a paddock pony (#1293)
  else if (thing.kind === 'olofcar') { if (olofDriver.greet()) { greet.sayMine(OLOF.car.hello[Math.floor(Math.random() * OLOF.car.hello.length)]); if (olofDriver.claimScore()) bump('olof', 1, 'car'); } } // a dad joke, he sits on; points once per arrival (#599, #658)
  else if (thing.kind === 'ghost') greetPlayer(thing.ghost); // another player (#673): a greeting, their avatar sees ours wave
  else if (thing.kind === 'towel') handWash.dry(thing, focusPoint); // dry the hands (#437)
  else if (thing.kind === 'tap') {
    thing.toggle();
    if (thing.isOpen) bump('taps', 1, idOf(thing));
  }
  else if (typeof thing.opening === 'function') useDoor(thing); // a real door: sound at its opening, the cat (#1194)
  else thing.toggle?.(); // anything else with a plain toggle (e.g. the free-throw line) never reaches the door path (#1194)
}
/** #3575: nothing in the hand or the crosshair: one out of a package in the inventory (not while seated, where E gets you up). */
const carriedControl = () => (rest.active || player.riding ? null : life.carriedControl());
actionBtn.addEventListener('click', () => { if (slideRide.active) { slideRide.cancel(); return; } if (measure.active) return; if (reading) showNote(false); else if ((focused?.kind === 'fusebox' && !power.on) || focused?.kind === 'scooterTune') return; /* held, not clicked (#604, #2229) */ else if (focused) use(focused); else if (heldItem()?.useLabel) heldItem().use(); else if (football?.controlled) football.kick(1); else if (rest.active || player.riding) standUp(); else carriedControl()?.use(); });
const standBtn = document.getElementById('stand-btn'); // touch, sitting with something in reach or in the hand: get up (#184)
standBtn.addEventListener('click', () => { if (rest.active || player.riding) standUp(); });
const muteBtn = document.getElementById('mute');
function updateMute(m = isMuted()) {
  setMenuSwitch(muteBtn, 'Ljud', !m);
}
muteBtn.addEventListener('click', () => updateMute(toggleMuted()));
updateMute();
document.addEventListener('pointerlockchange', () => {
  const wasLocked = locked;
  locked = document.pointerLockElement === canvas;
  if (!locked) unlockedAt = performance.now();
  if (wasLocked && !locked && !binderFreed && !reading && !statsFreed) onEditPointerUnlock?.();
  armEl.hidden = locked || !statsFreed || statsOpen;
  if (locked) { touch.enabled = false; statsFreed = false; }
  if (wasLocked !== locked && !drawing.active && !binderFreed && !statsFreed && !touch.enabled) showOverlay(!locked); // drawing and the binder panel free the mouse on purpose: no start screen
  if (!locked) { player.keys.clear(); if (!statsFreed) holdStats(false); if (!touch.enabled) player.crouch = false; }
  if (!locked && reading && !binderFreed) showNote(false);
  if (!locked) playroom.billiards.cancelCharge(); // #1637: Esc (it frees the mouse) cancels a charging billiard stroke
});
document.addEventListener('mousemove', (e) => {
  if (locked && !statsOpen) look(e.movementX * PLAYER.mouseSens, e.movementY * PLAYER.mouseSens);
});
/**
 * A mouse click (#443), the one rule for mouse & keyboard (touch has its own buttons):
 *  - left, reading the book: the next page; in another panel / strip: nothing (they have their own keys and buttons)
 *  - left, holding a weapon or the ball (`clickIsUse`): always fire / throw (automatic while held: the rifle, #196)
 *  - left, something in focus: E on it (open, take, put down where the ghost shows, pour, sit, pet, greet, a menu row …);
 *    a blocked target ("Lägg ifrån dig …", "Glaset är fullt"): nothing — spilling is E's only (#288)
 *  - left, nothing in focus: use what you hold (eat, drink, hug, read, light …); empty-handed, seated or not: nothing
 *  - right: the held thing's own alternative (`useAlt`: the remote's power, the ball's dribble), else its use (eat …)
 * Returns what it did (tools/clicktest.html).
 */
function click(button) {
  if (statsOpen || crash.active || fall.active) return 'none';
  if (measure.active) { if (button === 0) measure.press(); return 'measure'; }
  if (player.riding) return 'none';
  const held = heldItem(), focused = clickTarget();
  if(!held&&!reading&&!book.reading&&football?.controlled&&(!focused||focused.kind==='football')){football.kick(button===2?0:1);return 'use';}
  if (button === 2) {
    if (reading) return 'none';
    if (held?.useAlt) { held.useAlt(); return 'alt'; }
    if (held) { held.use(); return 'use'; }
    return 'none';
  }
  if (book.reading) { book.turn(1); return 'page'; }
  if (reading) return 'none';
  if (held?.clickIsUse || !focused) {
    if (!held && suit.worn) { suit.shoot(); return 'web'; } // empty hands in the suit: a web (#597)
    if (held?.trigger) held.trigger(true); else held?.use();
    return held ? 'use' : 'none';
  }
  if (focused.blocked) return 'blocked';
  use(focused);
  return 'e';
}
/** What a left click may do E on: the focus, but not the jetpack's "stand it down" (E's fallback with nothing in focus). */
const clickTarget = () => (focused === jetpack.dropTarget || focused === suit.dropTarget || (focused?.kind === 'ghost' && weaponKey()) ? null : focused);
/** Does a left click do E on what is in focus now? */
const clickIsE = () => !!clickTarget() && !focused.blocked && !heldItem()?.clickIsUse && !(football?.controlled&&focused.kind==='football');
document.addEventListener('mousedown', (e) => { if (locked && !statsOpen && (e.button === 0 || e.button === 2)) click(e.button); });
document.addEventListener('contextmenu', (e) => { if (locked) e.preventDefault(); });
document.addEventListener('mouseup', (e) => { if (e.button === 0) { heldItem()?.trigger?.(false); power.release(); scooters.tuner.release(); } });
// touch: holding the action button keeps the rifle firing (#196)
actionBtn.addEventListener('pointerdown', () => { if (measure.active) return; if ((!focused || (focused.kind === 'ghost' && weaponKey())) && heldItem()?.trigger) heldItem().trigger(true); if (focused?.kind === 'fusebox' && !power.on) power.use(); if (focused?.kind === 'scooterTune' && !focused.blocked) scooters.tuner.start(focused.scooter); }); // … and mending the fuse box (#604), tuning a scooter (#2229)
for (const ev of ['pointerup', 'pointercancel', 'pointerleave']) actionBtn.addEventListener(ev, () => { heldItem()?.trigger?.(false); power.release(); scooters.tuner.release(); });
// touch: the remote's power button beside the action button while it is held
const powerBtn = document.getElementById('power-btn');
const turnBtn = document.getElementById('turn-btn');
const remoteSeekControls=document.getElementById('remote-seek');
for(const b of remoteSeekControls.querySelectorAll('[data-remote-seek]'))b.addEventListener('click',()=>remote.seek(Number(b.dataset.remoteSeek)));
remoteSeekControls.addEventListener('pointerdown',e=>e.stopPropagation());
turnBtn.addEventListener('click', () => turnPlacement());
powerBtn.addEventListener('click', () => {if(heldItem()?.useAlt)heldItem().useAlt();else football?.kick(0);});
// #1707: the spray can's touch button sprays while it is held down
powerBtn.addEventListener('pointerdown', () => { if (heldItem()?.isSprayCan) heldItem().trigger(true); });
for (const ev of ['pointerup', 'pointercancel', 'pointerleave']) powerBtn.addEventListener(ev, () => { if (heldItem()?.isSprayCan) heldItem().trigger(false); });
// touch: the jump button (#600, #636) = Space's press, suit or not (the suit's high jump, wall / strand let-go: player.js)
document.getElementById('jump-btn').addEventListener('pointerdown', (e) => { e.preventDefault(); if (slideRide.active) slideRide.cancel(); else if (active()) player.jumpPress = true; });
const stripKeys = new Set(); // keys pressed while a strip / the note is open
const isCtrl = (code) => code === 'ControlLeft' || code === 'ControlRight';
document.addEventListener('keydown', (e) => {
  if (reactionCam.active && (['KeyW', 'KeyA', 'KeyS', 'KeyD', 'Space'].includes(e.code) || e.code.startsWith('Arrow'))) stopReactionCam(true);
  if (!locked || statsOpen) return;
  if (reading) {
    // WASD drive the strips (#120): auto-repeat of a key already held while walking up to them is ignored
    if (!e.repeat) stripKeys.add(e.code);
    else if (!stripKeys.has(e.code)) return;
    if (clockPanel.open && clockPanel.key(e.code, true, e.repeat)) e.preventDefault();
    else if (sonos.open && sonos.key(e.code)) e.preventDefault();
    else if (calPanel.open && calPanel.key(e.code, true)) e.preventDefault();
    else if (blindPanel.open && blindPanel.key(e.code, true)) e.preventDefault();
    else if (book.reading && book.key(e.code)) e.preventDefault();
    else if (viewing && e.code === 'KeyS') throwPoster(); // the drawing's panel (#177)
    else if (viewing && e.code === 'KeyT') takeDownPoster();
    else if (e.code === 'KeyE') showNote(false);
    else if (!noteEl.hidden && scrollNote(notePaper, e.code, e.shiftKey)) e.preventDefault(); // #275
    return;
  }
  if (INVENTORY_KEYS.includes(e.code) && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); if (!e.repeat) pickSlot(INVENTORY_KEYS.indexOf(e.code)); return; } // #1954: F1–F4, F6 choose a place
  if(heldItem()===remote&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&['KeyJ','KeyL','BracketLeft','BracketRight'].includes(e.code)){e.preventDefault();if(!e.repeat)remote.seek(['KeyJ','BracketLeft'].includes(e.code)?-1:1);return;}
  if(outdoorGym.isActive(rest)&&e.code==='KeyF'&&!e.ctrlKey&&!e.metaKey&&!e.altKey){e.preventDefault();if(!e.repeat&&gymInputAllowed())outdoorGym.exert(rest);return;}
  if (e.code === 'Backspace' && focused?.kind === 'ghost' && conversation.back()) { e.preventDefault(); choices.key = ''; return; }
  if (djInput.key(e,focused)) return;
  player.keys.add(e.code);
  if (e.code === 'Space') e.preventDefault(); // jump (#636), thrust (#359), let go of a wall (#597): never scrolls or presses a focused button
  // crouch while held (#70): C, so crouching and walking is never Ctrl+W = close the tab (#274); Ctrl still works,
  // and while it is held the browser's other Ctrl shortcuts (save, print, bookmark …) are kept from opening
  if (isCtrl(e.code)) player.crouch = true;
  else if (e.ctrlKey) e.preventDefault();
  if (measure.active && (e.code === 'KeyE' || /^Digit[1-9]$/.test(e.code))) return;
  if (choices.rows && /^Digit[1-9]$/.test(e.code) && runChoice(Number(e.code.slice(5)) - 1)) e.preventDefault(); // a menu row (#367)
  if (e.code === 'KeyE' && slideRide.active) { if (!e.repeat) slideRide.cancel(); }
  else if (e.code === 'KeyE' && (player.riding || focused?.kind === 'bicycle')) { if (!e.repeat) { if (player.riding) standUp(); else use(focused); } }
  else if (e.code === 'KeyE' && focused) { if (focused.kind === 'playroomDevice') e.preventDefault(); if (!(e.repeat && (focused.kind === 'fusebox' || focused.kind === 'scooterTune' || focused.kind === 'playroomBilliards'))) use(focused); } // (#1637: a held E must not strike the stroke it just started charging) // also while sitting: what is within reach (#184); the fuse box: a fresh press (#604)
  else if (e.code === 'KeyE' && football?.controlled && football.canPlay()) {if(!e.repeat)football.release();}
  else if (e.code === 'KeyE' && heldItem()?.useLabel) heldItem().use();
  else if (e.code === 'KeyE' && rest.active) standUp();
  else if (e.code === 'KeyE' && !e.repeat) carriedControl()?.use(); // #3575
  else if ((e.code === 'Space' || e.code === 'KeyC') && (rest.active || player.riding || slideRide.active)) { e.preventDefault(); player.keys.delete(e.code); standUp(); } // seated, C gets you up (the Space that does it is no jump, #636)
  else if (e.code === 'KeyC' && !e.repeat) player.crouch = true; // (the repeats of the C that just stood you up do not crouch)
  if (e.code === SOUNDS.bellKey && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) ringBell();
  if (e.code === 'Escape') playroom.billiards.cancelCharge(); // #1637 (without pointer lock: touch, the binder's free mouse)
  if (e.code === 'KeyG' && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey && !drawing.active && !rearrange.enabled) toggleDance(); // dance in the disco room (#1636)
  if (!e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) { const rk = REACT.kinds.findIndex(k => k.key === e.code); if (rk >= 0) doReact(rk); } // #1639 (in the BIO)
  if (e.code === 'KeyM') updateMute(toggleMuted());
  if (e.code === 'KeyT') toggleStats();
  if (e.code === 'Tab') { e.preventDefault(); if (!e.repeat) holdStats(true); }
  if (e.code === 'KeyQ' && !e.repeat) setMeasure();
  if (e.code === 'KeyR' && !e.ctrlKey && !e.metaKey && focused?.kind === 'place') turnPlacement(); // turn what you put down (#368)
  if (e.code === 'KeyF') toggleFurniture();
  if (e.code.startsWith('Arrow')) e.preventDefault();
});
document.addEventListener('keyup', (e) => {
  player.keys.delete(e.code);
  stripKeys.delete(e.code);
  if (isCtrl(e.code) || e.code === 'KeyC') player.crouch = ['KeyC', 'ControlLeft', 'ControlRight'].some((k) => player.keys.has(k));
  if (clockPanel.open && clockPanel.key(e.code, false)) e.preventDefault(); // no button click on Space
  if (blindPanel.open) blindPanel.key(e.code, false);
  if (e.code === 'Tab') holdStats(false);
  if (e.code === 'KeyE') { power.release(); scooters.tuner.release(); } // mending the fuse box needs E held (#604)
});
window.addEventListener('blur', () => { if (!touch.enabled) player.crouch = false; heldItem()?.trigger?.(false); power.release(); scooters.tuner.release(); }); // no stuck crouch, no stuck trigger
// touch: a crouch toggle beside the action button
const crouchBtn = document.getElementById('crouch-btn');
crouchBtn.addEventListener('click', () => {
  player.crouch = !player.crouch;
  setPressed(crouchBtn,player.crouch);
});

// --- door interaction: look at a door within reach, press E ----------------
const raycaster = new THREE.Raycaster();
raycaster.far = 2.2;
const pickables = [...garage.targets.map((t) => t.pickable), ...core.targets.map((t) => t.pickable), airFryer.basketTarget.pickable, airFryer.panelTarget.pickable, ...world.doors.map((d) => d.pickable), ...world.lids.map((l) => l.pickable), ...taps.map((t) => t.pickable), note.pickable, ...(coffeeJar ? [coffeeJar.target.pickable] : []), wallClock.pickable, calendar.pickable, ...lights.targets.map((t) => t.pickable), grill.pickable, blinds.object,
  ...world.units.flatMap((u) => u.targets.map((t) => t.pickable)), ...visitLights.targets.map((t) => t.pickable)]; // a visited flat's doors, windows, lids (#574) and light switches (#620)
const center = new THREE.Vector2(0, 0);
const keyCabinet = world.lids.find((l) => l.kind === 'keybox');
let focused = null, focusPoint = null;
const interactionOutline = new InteractionOutline(scene,camera);

/** Does the line a → b pass through one of the flat's slabs (a level's ceiling .. the next floor, the roof too) inside
 * its footprint, other than through the stair hole (#446)? Both faces of the slab are tested; a line grazing the hole's
 * edge by up to 5 cm still passes (the rattan lamp at the edge, seen from the stair). */
function throughSlab(a, b) {
  for (let i = 0; i < LEVELS.length; i++) {
    const L = LEVELS[i];
    for (const y of [L.floor + L.ceiling, L.top]) {
      if ((a.y - y) * (b.y - y) >= 0) continue; // both on one side of this face
      const t = (y - a.y) / (b.y - a.y), x = a.x + (b.x - a.x) * t, z = a.z + (b.z - a.z) * t;
      if (x <= 0 || x >= world.size.x || z <= 0 || z >= world.size.z) continue; // outside the flat
      const h = i === 0 ? STAIR.hole : null; // only the slab between our two levels has an opening
      if (h && x > h.x0 - 0.05 && x < h.x1 + 0.05 && z > h.z0 - 0.05 && z < h.z1 + 0.05) continue;
      return true;
    }
  }
  return false;
}

/** Is there a wall between the eye and `p` (plan view)? Pickables aren't occluded by walls in the
 * raycast (it only tests pickables), so check the line against the level's wall outlines. */
function behindWall(p) {
  if (player.aloft && p.y < UNIT_TOP && p.x > 0 && p.x < world.size.x && p.z > 0 && p.z < world.size.z) return true; // up on the roof: the flat is under it (#360)
  const u = player.unit, pu = !u && player.aloft && p.y !== undefined ? world.unitAt(p.x, p.z, p.y) : null; // a visited flat (#574): its slabs, its walls (from its loftgång / terrace too, #573)
  if (u && p.y !== undefined && u.throughSlab(camera.position, p)) return true;
  // a floor / ceiling between (#446: the bed upstairs through the kitchen ceiling); a plan point without y (standFree's
  // floor spot on the visitor's own level) has no slab between: NaN would read as "through" (#454)
  if (p.y !== undefined && throughSlab(camera.position, p)) return true;
  const segs = u ? u.walls[player.unitLevel] : pu ? pu.walls[pu.levelAt(p.y)] : world.levels[Math.max(0, player.level)]?.wallSegments ?? [];
  const ax = camera.position.x, az = camera.position.z, bx = p.x, bz = p.z;
  return segs.some(([cx, cz, dx, dz]) => {
    const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
    if (Math.abs(d) < 1e-9) return false;
    const t = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d;
    const u = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
    return t > 0 && t < 0.98 && u > 0 && u < 1;
  });
}

const bicyclePickables = () => world.bicycles.filter(b => !b.ridden).map(b => b.pick);
function updateBicycleControls() {
  const scooter = !!player.riding?.bike.isScooter; // #2229
  const label = player.riding ? (scooter ? 'Kliv av elsparkcykeln' : 'Kliv av cykeln') : 'Res dig';
  const shortLabel = player.riding ? 'Kliv av' : 'Res dig';
  if (standBtn.textContent !== shortLabel) standBtn.textContent = shortLabel;
  bellBtn.hidden = !(player.riding && touch.enabled && !reading); // (#1302: the bell button, touch only)
  standBtn.setAttribute('aria-label', label); standBtn.title = label;
  if (player.riding && !reading) {
    if ((!focused || focused.kind === 'bicycle') && !heldItem()?.useLabel) actionBtn.textContent = label;
    promptEl.hidden = false;
    promptEl.textContent = scooter ? (touch.enabled ? 'Elsparkcykel' : 'Elsparkcykel · WASD · B ringer klockan · E / mellanslag för att kliva av')
      : touch.enabled ? 'Cyklar' : 'Cyklar · WASD · B ringer klockan · E / mellanslag för att kliva av';
  }
}

function updateFocus() {
  remoteSeekControls.hidden=true;
  if (crash.active || fall.active) { // #3474, #3476: nothing to use on the way down
    focused = null; focusPoint = null; showChoices(null, null); placeGhost.visible = itemGhost.visible = false;
    actionBtn.hidden = powerBtn.hidden = turnBtn.hidden = standBtn.hidden = promptEl.hidden = true; interactionOutline.update(null); return;
  }
  if (slideRide.active) {
    focused=null;focusPoint=null;showChoices(null,null);placeGhost.visible=itemGhost.visible=false;
    powerBtn.hidden=turnBtn.hidden=true;actionBtn.hidden=!touch.enabled;actionBtn.textContent='Avbryt åket';
    promptEl.hidden=false;promptEl.textContent=touch.enabled?'Åker rutschkana':'Åker rutschkana · E / mellanslag avbryter';standBtn.hidden=true;interactionOutline.update(null);return;
  }
  if(outdoorGym.isActive(rest)){
    focused=null;focusPoint=null;showChoices(null,null);placeGhost.visible=itemGhost.visible=false;
    powerBtn.hidden=turnBtn.hidden=standBtn.hidden=true;actionBtn.hidden=!touch.enabled;actionBtn.textContent='Avsluta träningen';
    promptEl.hidden=true;interactionOutline.update(null);return;
  }
  setMenuSwitch(document.getElementById('furniture-btn'), 'Möbler och prylar', world.furnitureOn);
  setPressed(document.getElementById('measure-btn'),measure.active);
  setPressed(document.getElementById('crouch-btn'),player.crouch);
  if (measure.active) {
    focused = null; focusPoint = null;
    showChoices(null, null); placeGhost.visible = itemGhost.visible = false;
    actionBtn.hidden = powerBtn.hidden = turnBtn.hidden = true; promptEl.hidden = true;
    interactionOutline.update(null); return;
  }
  if (rearrange.enabled && !reading) {
    rearrange.update(); focused = rearrange.target; focusPoint = null;
    renderRearrangeHUD();
    showChoices(null, null); placeGhost.visible = itemGhost.visible = false;
    const text = focused ? (focused.blocked && focused.blockedText || `${focused.verb === 'konfigurera' ? 'Konfigurera' : focused.verb === 'flytta' ? 'Flytta' : 'Placera'} ${focused.name}`) : 'Sikta på en möbel, tavla eller spegel';
    actionBtn.textContent = text; actionBtn.hidden = !touch.enabled || !focused;
    promptEl.textContent = `${text} · E / klick${rearrange.configurable(focused?.piece) && !focused.piece.materialOnly ? ' · K: konfigurera' : ''} · R: vrid · X: avbryt`;
    promptEl.hidden = touch.enabled; powerBtn.hidden = true;
    turnBtn.hidden = true; // the edit panel owns its visible rotate control (#501)
    // #1586: phones skip the brightness highlight here. Rearrangement targets are not part of the
    // warm-up's first-focus variants, so a newly aimed piece could compile new shader programs mid-game, the work iOS
    // kills the page for (#669). The action button and prompt already name the target.
    // (a piece in hand is marked by its own lines, #3521)
    interactionOutline.update(!lowMemory && focused && !focused.blocked && !rearrange.selected ? {...focused,outlineRoot:focused.piece?.object} : null); return;
  }
  // sitting / lying (#184): what is within arm's reach can be used as usual (not the seat itself, nothing to sit on);
  // E with nothing in reach, Space / C or the "Res dig" button get you up
  const reach = rest.active ? REST.reach[rest.spot.kind === 'lie' ? 'lie' : 'sit'] : HOLD.reach;
  camera.updateMatrixWorld(); // the player just moved it; render hasn't run yet
  raycaster.setFromCamera(center, camera);
  raycaster.far = reach;
  // (the raycaster ignores visibility, so the cat is only a target while it is there)
  // the car key only while its cabinet is open
  const extra = [...(santa.visible ? [santa.pickable] : []), ...(cat.visible && !cat.held ? [cat.object] : []), ...(olofDriver.greetable(rest.active && rest.target?.car === car) ? [olofDriver.fig.pick] : []), ...(keyCabinet?.keyReachable ? [world.carKey.pickable] : []), ...car.targets(rest.target).map((t) => t.pickable), // our car's doors and front seats (#250)
    ...roofPicnic.targets().map(t=>t.pickable), // #1858 explicit roof picnic is independent of indoor furniture visibility
    ...ducks.targets(), ...mussels.targets(), // (#1945: the bed's mussels, for a swimmer)
    ...(football?.targets ?? []).map(t=>t.pickable), // exactly two moving ball targets, never cached as static Marks geometry
    ...(paddock?.targets() ?? []), // the paddock's ponies: Klappa (#1293)
    ...jetpack.targets(), // the jetpack on its hook / where it was stood down (#359)
    ...(!weaponKey() ? ghosts.targets() : []), // only unarmed visitors greet other players (#872)
    ...suit.targets(), // the Spider-Man suit in its drawer / where it was laid (#597)
    ...outdoorGym.targets.map(t=>t.pickable),
    ...world.courtyardTargets.map((t) => t.pickable),
    ...(world.outdoorTargets ?? []).map((t) => t.pickable), // #1818: explicit school, shelter, patio and terrace seats
    ...(world.boule.active ? world.boule.controlPickables : []), // #1370: the scoreboard's two buttons
    ...(playroom.inside ? [playroom.exitTarget.pickable, playroom.billiards.target.pickable, ...playroom.targets.map((t) => t.pickable), ...playroom.billiards.controlPickables, ...playroom.controlPickables] : []), // the way out of the children's room (#1319), the billiard table (#1328), the sofa and stool (#1327)
    ...bicyclePickables(), // the courtyard's benches (#438): F keeps them
    ...(power.reachable ? [power.target.pickable] : []), // the fuse box while its cabinet is open (#604)
    ...(world.furnitureOn ? [...(target.object.visible ? [target.target] : []), ...(hoop.object.visible && hoop.freeThrowTarget ? [hoop.freeThrowTarget] : []), ...patio.targets, ...world.furnitureTargets, ...holdables.map((h) => h.target), drawing.target, ...posters.targets].map((t) => t.pickable) : [])]; // parasol, TV, seats, beds, toys — unless F hid the furniture
  // the nearest hit on something actually shown (F hides the loose items, the raycaster doesn't care)
  const cupTargets = cups.cups.filter((c) => !c.held && c.state !== 'spare').map((c) => c.target.pickable);
  if (fish && world.furnitureOn) cupTargets.push(fish.target.pickable, ...fish.placed.map((f) => f.target.pickable), ...fish.inPan.map((f) => f.target.pickable)); // the carton + fish fingers lying out (#162) or in the pan (#214)
  if (fish && world.furnitureOn && airFryer.open) cupTargets.push(...fish.inFryer.map((f) => f.target.pickable)); // in the open air fryer basket (#287)
  if (fries && world.furnitureOn) cupTargets.push(...fries.placed.map((b) => b.target.pickable)); // bunches of fries put down (#301)
  if (fries?.count && fries.where !== 'airfryer' && world.furnitureOn) cupTargets.push(fries.heap); // #1881: fries on the oven tray (#1887)
  if (fish && world.furnitureOn && fish.oven?.open) cupTargets.push(...fish.inOven.map((f) => f.target.pickable)); // #1881: on the reachable oven tray (#1887)
  if (world.furnitureOn) cupTargets.push(...fruit.targets()); // the fruit in the bowl / lying out, the bowl with something in the hand (#326)
  cupTargets.push(...life.targets().map((t) => t.pickable));
  cupTargets.push(...toiletPaper.targets()); // the toilet-paper rolls and the strips hanging (#426) // the life sim's things (#366; F hides the ones lying out: `shown`)
  let hit = raycaster.intersectObjects([...pickables, ...extra, ...cupTargets], true)
    .find((h) => shown(h.object) && !(rest.active && (h.object.userData.door === rest.target || h.object.userData.door?.kind === 'rest' || h.object.userData.door?.seat === rest.target.pickable))); // (not the lid you sit on, #445)
  // The screen can be selected from both seat rows, but never through the BIO
  // partitions from the hall/billiards room. Other targets keep normal arm reach.
  // #1567: seated with something to eat / drink (a popcorn tub), looking at the screen means eating, not choosing a film.
  if (!hit && playroom.inside && !(rest.active && heldItem()?.useLabel) && camera.position.x < PLAYROOM.x - PLAYROOM.clubhouse.side - PLAYROOM.clubhouse.wall / 2
      && camera.position.z < PLAYROOM.z + PLAYROOM.clubhouse.front - PLAYROOM.clubhouse.wall / 2) {
    raycaster.far = PLAYROOM.furniture.cinema.reach;
    hit = raycaster.intersectObject(playroom.devices.cinemaTarget.pickable)[0];
    raycaster.far = reach;
  }
  if (!hit && !playroom.inside && world.boule.active && world.boule.near(camera.position)) { // #1370: the gravel can be aimed at across the court
    raycaster.far = BOULE.reach;
    hit = raycaster.intersectObject(world.boule.target.pickable)[0];
    raycaster.far = reach;
  }
  focused = hit && !behindWall(hit.point) ? hit.object.userData.door : null;
  focusPoint = focused ? hit.point.clone() : null; // where the hand reaches on E (#195)
  if (focused?.occluded?.(camera.position, focusPoint)) { focused = null; focusPoint = null; } // the binder under the coffee table, seen through its top (#1255)
  focused?.aimAt?.(focusPoint); // the car's screen: which of its buttons (#268)
  if (!power.on && focused && POWERED.has(focused.kind)) focused = { name: '', kind: 'unpowered', blocked: true, blockedText: 'Strömmen är borta' }; // a power cut (#604)
  // #2229: the screwdriver in the hand, aimed at (near) the hatch on the front of a scooter's stem: hold to tune it
  if (focused?.kind === 'bicycle' && focused.bicycle.isScooter && heldItem() === screwdriver && focusPoint
    && focused.bicycle.hatchWorld(scooterHatchAt).distanceTo(focusPoint) < SCOOTER.hatch.aim) focused = focused.bicycle.tuneTarget;
  if (!focused) { // a life-sim thing just out of reach (#367): say so instead of nothing
    raycaster.far = reach + LIFE.tooFar;
    const far = raycaster.intersectObjects(life.targets().map((t) => t.pickable), true).find((h) => shown(h.object));
    raycaster.far = reach;
    if (far && far.distance > reach && !behindWall(far.point)) { focused = { name: '', kind: 'life', blocked: true, blockedText: 'För långt bort', tooFar: true }; focusPoint = far.point.clone(); }
  }
  // holding something: a table top / worktop in front of you, or else the floor (nearer than anything
  // else you look at), is where it goes down (#102)
  const item = heldItem();
  placeGhost.visible = false;
  // holding a drawing: a wall or the fridge/freezer door in front of you is where it can be taped up (#176)
  let posterSpot = null;
  if (item === heldDrawing) {
    posterSpot = posters.spot(raycaster.ray, player.level, behindWall, reach, new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion)); // + under a top bunk, lying in the lower one (#199)
    if (posterSpot && hit && posterSpot.distance > hit.distance + 0.05 && hit.object.userData.door?.kind !== 'fridge' && hit.object.userData.door?.kind !== 'freezer') posterSpot = null;
    if (posterSpot) {
      posterSpot.level = Math.max(0, player.level);
      focused = posterSpot.full ? { name: '', kind: 'tape', blocked: true, blockedText: 'Det får inte plats fler teckningar – släng en först' }
        : { name: 'teckningen', kind: 'tape', verb: 'tejpa upp', spot: posterSpot };
    }
  }
  posters.showGhost(posterSpot, heldDrawing.tex);
  if (item?.placeAt) {
    const ordinaryTop = !item.floorOnly && raycaster.intersectObjects(world.cupSurfaces, false).find((h) => shown(h.object) && h.point.y >= h.object.userData.surface - 0.02 && (item.soft || !h.object.userData.soft)); // a bed / a sofa only for a plush toy (#269)
    const stackTop = christmasGifts.stackHit(raycaster, item);
    const top = stackTop && (!ordinaryTop || stackTop.distance < ordinaryTop.distance) ? stackTop : ordinaryTop;
    let spot = top && top.distance < reach && !behindWall(top.point) ? { point: top.point.clone().setY(top.object.userData.surface), distance: top.distance } : null;
    if (spot && !item.softOnly && top.object.userData.loftDesk) {
      if (fitsDesk(top.object, spot.point, item, placeYaw(), cups.cups)) spot.snapped = true;
      else spot = null;
    } else if (spot && item.softOnly && !top.object.userData.soft) { // Cats: not on a table or a worktop (#1061)
      if (!hit || spot.distance <= hit.distance + 0.05) focused = { name: '', kind: 'place', blocked: true, blockedText: `${item.name === 'Miele' ? 'Miele' : item.name === 'kattungen' ? 'Kattungen' : 'Katten'} får inte vara på bordet` };
      spot = null;
    } else if (!spot) { const f = floorSpot() ?? (item.softOnly || (item.outdoorPlace && !item.noPlace) ? outdoorSpot(item) : !item.noPlace ? groundPlaceSpot() : null); if (f && f.distance < reach && (f.outdoor || !behindWall(f.point))) spot = f; } // a table top is always above (before) the floor
    if (spot && item.isVacuum && stairUnderside(spot.point.x, spot.point.z) !== null && stairUnderside(spot.point.x, spot.point.z) < spot.point.y + 0.3) {
      spot = null; // low headroom under the stair winders / soffit (#389)
    }
    if (spot && item.isVacuum && (!player.crouch || item.running)) {
      spot = null; // in vacuum mode, walking cleans the floor; crouch to place down (#390)
    }
    const lifeAim = (focused?.kind === 'life' || (focused?.kind === 'tap' && (life.items.held() || heldItem()?.isCup || heldItem()?.isDishThing || heldItem()?.isCloth))) && (!!focused.options?.().some((a) => !a.reason) || !!focused.store); // (#382: a glass at the tap, #391: rinse cloth) // a plate it can go on (#367): that, not the table under it
    const atBack = !!item.backTarget && (focused === item.backTarget || hit?.object?.userData?.door === item.backTarget);
    if (item?.isCloth && top && spot && !lifeAim && !atBack) {
      focused = {
        name: top.object.userData.counter ? 'köksbänken' : (top.object.userData.name ?? 'bordet'),
        kind: 'wipe',
        verb: 'torka',
        cloth,
        point: spot.point,
        blocked: cloth.dirty,
        blockedText: 'Disktrasan är smutsig – skölj den vid kranen först',
      };
      placeGhost.visible = false;
    } else if (spot && !lifeAim && !atBack && (!hit || spot.distance <= hit.distance + 0.05)) {
      if (!spot.snapped && !top?.stackSupport) snapSpot(spot, top && spot.point.y > LEVELS[Math.max(0, player.level)].floor + 0.05 ? top.object : null); // on a grid (#368)
      placeTarget = { name: `${item.name} här`, kind: 'place', verb: item.placeVerb ?? 'lägga ner', item, point: spot.point, yaw: top?.stackYaw ?? placeYaw() };
      focused = mussels.strikeTarget(item, spot) ?? digging.aim(item, placeTarget) ?? placeTarget; // (#1950: a diver knocks a closed mussel against the bed instead of putting it down)
      placeGhost.position.copy(spot.point).y += 0.003;
      placeGhost.visible = true;
    }
  }
  // the pan in the hand, aimed at the hob (or a spot on it): stand it on the big front zone (#159)
  if (item === pan && world.hob && (focused?.kind === 'hob' || (focused?.kind === 'place' && focused.point.distanceTo(world.hob.zone) < 0.35))) {
    focused = { name: 'stekpannan på hällen', kind: 'place', verb: 'ställa', item: pan, point: world.hob.zone.clone() };
    placeGhost.position.copy(world.hob.zone).y += 0.003;
    placeGhost.visible = true;
  }
  // #708: a kettle grill is the only cooking surface for the bird; an unlit grill gives a clear hint.
  // #1157: either kettle (the courtyard's or L1007's patio kettle), aimed at it or a spot near its grate.
  const chickenGrill = item === chicken && (chickenGrills.find((g) => focused === g)
    ?? (focused?.kind === 'place' ? chickenGrills.find((g) => g.object.parent?.parent?.visible !== false && focused.point.distanceTo(g.grateWorld()) < 0.4) : null));
  if (chickenGrill) {
    focused = { name: 'kycklingen på grillen', kind: 'grillChicken', verb: 'lägga', item: chicken, grill: chickenGrill,
      ...(fishing.onGrill(chickenGrill) ? { blocked: true, blockedText: 'Ta av fisken först – kycklingen behöver hela grillen' } : {}) }; // (#1754)
    placeGhost.visible = false;
  }
  // #1754: a caught fish (not bitten into) onto a kettle grill's grate (aimed at the grill or a spot near its grate), or into the pan on the hob
  if (item?.isCaughtFish && !item.bites) {
    const g = chickenGrills.find((x) => focused === x)
      ?? (focused?.kind === 'place' ? chickenGrills.find((x) => x.object.parent?.parent?.visible !== false && focused.point.distanceTo(x.grateWorld()) < 0.4) : null);
    if (g) {
      const busy = chicken?.inGrill && chicken.grill === g ? 'Kycklingen tar hela grillen' : fishing.onGrill(g) ? 'Det ligger redan en fisk på grillen' : null;
      focused = { name: 'fisken på grillen', kind: 'grillCatch', verb: 'lägga', item, grill: g, blocked: !!busy, blockedText: busy };
      placeGhost.visible = false;
    } else if (pan?.onHob && (focused === pan.takeTarget || focused?.kind === 'hob' || (focused?.kind === 'place' && focused.point.distanceTo(world.hob.zone) < 0.35))) {
      const busy = chicken?.inPan || fish?.inPan.length || pan.egg || fishing.inPan(pan) || vesselBusy('pan', 'caughtFish') ? 'Stekpannan är upptagen' : null;
      focused = { name: 'fisken i stekpannan', kind: 'fryCatch', verb: 'lägga', item, blocked: !!busy, blockedText: busy };
      placeGhost.visible = false;
    }
  }
  // #1219: the open oven's cavity (the ray meets its box within reach; its insides are no pick targets). #1887: the oven food
  // goes on the oven tray, so this only tells the tray's home (in the food rule below) from an empty oven.
  const aimsIntoOven = (o) => !!o && (focused === o || (() => {
    const ray = raycaster.ray.clone().applyMatrix4(o.parts.matrixWorld.clone().invert()), at = ray.intersectBox(o.cavity, new THREE.Vector3());
    return !!at && o.parts.localToWorld(at).distanceTo(camera.position) < HOLD.reach + 0.3;
  })());
  // The pan still offers an explicit attempt so its refusal explains where the chicken belongs.
  if (item === chicken && pan?.onHob && !chicken.inPan && !fish?.inPan.length && !pan.egg && (focused === pan.takeTarget || focused?.kind === 'hob'
    || (focused?.kind === 'place' && focused.point.distanceTo(world.hob.zone) < 0.35))) {
    focused = { name: 'kycklingen i pannan', kind: 'fry', verb: 'lägga', item: chicken };
    placeGhost.visible = false;
  }
  // a fish finger in the hand, aimed at the pan on the hob (or a fish finger in it, or the hob): into the pan (#214)
  if (item?.isFish && fish?.canFry(chicken?.inPan || !!fishing.inPan(pan)) && (focused === pan.takeTarget || focused?.kind === 'hob' || fish.inPan.some((f) => f.target === focused)
    || (focused?.kind === 'place' && focused.point.distanceTo(world.hob.zone) < 0.35))) {
    focused = { name: 'fiskpinnen i pannan', kind: 'fryfish', verb: 'lägga', item: fish };
    placeGhost.visible = false;
  }
  // looking into the open air fryer basket with a free hand: the fish finger in it nearest the look (#287)
  if (focused === airFryer.trayTarget && airFryer.open && !item && fish?.inFryer.length) {
    const near = fish.inFryer.map((f) => [f, f.middle(new THREE.Vector3()).distanceTo(focusPoint)]).sort((a, b) => a[1] - b[1])[0][0];
    focused = near.target;
  }
  // fries (#301): with a free hand, a look into the open basket takes a bunch; the bag in the hand pours a portion in;
  // a fish finger does not go in with them (one kind at a time)
  const atBasket = airFryer.open && (focused === airFryer.basketTarget || focused === airFryer.trayTarget || focused === airFryer.panelTarget
    || focused === fries?.takeTarget || !!fish?.inFryer.some((f) => f.target === focused));
  if (fries?.count && !item && focused === airFryer.trayTarget && airFryer.open) focused = fries.takeTarget;
  if (fries && item === fries.bag && atBasket) { focused = fries.pourTarget; placeGhost.visible = false; }
  if (fries?.count && item?.isFish && atBasket) { focused = { name: '', kind: 'airfry', blocked: true, blockedText: 'Korgen har pommes frites' }; placeGhost.visible = false; }
  // a fish finger in the hand, aimed at the open air fryer basket (or a fish finger in it): into the basket (#287)
  if (item?.isFish && !fries?.count && fish?.canAirfry() && (focused === airFryer.basketTarget || focused === airFryer.trayTarget || focused === airFryer.panelTarget || fish.inFryer.some((f) => f.target === focused))) {
    focused = { name: 'fiskpinnen i airfryern', kind: 'airfry', verb: 'lägga', item: fish };
    placeGhost.visible = false;
  }
  // #1881 / #1887: one cooking rule, each food where it sensibly cooks (src/cookrules.js): the food in the hand aimed at an
  // appliance that takes it goes in; one that does not says where it goes ("Pommes gör man i ugnen eller airfryern"). Oven
  // food goes on the oven tray (put down, or in the open oven); aimed into the open oven without it: "Lägg maten på ugnsplåten".
  {
    const lifeHeld = life.items.held(), lifeCook = lifeHeld ? life.items.def(lifeHeld)?.cook ?? null : null;
    const food = item?.isFish ? 'fishFinger' : fries && item === fries.bag ? 'fries' : item && item === chicken ? 'chicken' : item?.isCaughtFish && !item.bites ? 'caughtFish' : lifeCook;
    if (food) {
      const ovenOpen = ovenDoor?.rack && ovenDoor.isOpen && ovenDoor.t > 0.9 ? ovenDoor : null, intoOven = !!ovenOpen && aimsIntoOven(ovenOpen);
      const atTray = !!ovenTray?.open && (focused === ovenTray.takeTarget || ovenTray.holds(hit?.object) || (ovenTray.inOven && intoOven));
      const atBareOven = !atTray && intoOven && !ovenTray?.inOven;
      const atFryer = airFryer.open && (focused === airFryer.basketTarget || focused === airFryer.trayTarget || focused === airFryer.panelTarget || focused === fries?.takeTarget);
      const atPan = !!pan?.onHob && (focused === pan.takeTarget || focused?.kind === 'hob' || focused?.store === 'fryingPan' || (focused?.kind === 'place' && focused.point.distanceTo(world.hob.zone) < 0.35));
      const atGrill = chickenGrills.find((g) => focused === g || focused?.store === (g === grill ? 'grillGrate' : 'kettleGrate'))
        ?? (focused?.kind === 'place' ? chickenGrills.find((g) => g.object.parent?.parent?.visible !== false && focused.point.distanceTo(g.grateWorld()) < 0.4) : null);
      const a = atGrill ? 'grill' : atTray || atBareOven ? 'oven' : atFryer ? 'airfryer' : atPan ? 'pan' : null;
      const bigChicken = food === 'chicken' && (a === 'pan' || a === 'airfryer'); // (#708 / #1881: its own attempt below / above explains it and keeps it in hand)
      let to = null;
      if (a && !bigChicken && cookRefusal(food, a)) to = { name: '', kind: 'cookRefused', blocked: true, blockedText: cookRefusal(food, a) };
      else if (atBareOven) to = { name: '', kind: 'cookRefused', blocked: true, blockedText: 'Lägg maten på ugnsplåten' };
      else if (food === 'fries' && atTray) to = fries.pourTargetFor('oven');
      else if (food === 'fishFinger' && atTray) to = fish.canOven() ? { name: 'fiskpinnen på ugnsplåten', kind: 'ovenfish', verb: 'lägga', item: fish }
        : { name: '', kind: 'ovenfish', blocked: true, blockedText: vesselBusy('oven', 'fishFinger') ?? 'Det får inte plats fler fiskpinnar på ugnsplåten' };
      else if (food === 'fishFinger' && atFryer) to = { name: '', kind: 'airfry', blocked: true, blockedText: vesselBusy('airfryer', 'fishFinger') ?? 'Korgen är full' };
      else if (food === 'chicken' && atTray) { const why = vesselBusy('oven', 'chicken'); to = { name: 'kycklingen på ugnsplåten', kind: 'ovenChicken', verb: 'lägga', item: chicken, blocked: !!why, blockedText: why }; }
      else if (food === 'chicken' && atFryer) to = { name: 'kycklingen i airfryern', kind: 'fryChicken', verb: 'lägga', item: chicken };
      else if (food === 'caughtFish' && (atTray || atFryer)) {
        const why = vesselBusy(atTray ? 'oven' : 'airfryer', 'caughtFish');
        to = { name: atTray ? 'fisken på ugnsplåten' : 'fisken i airfryern', kind: atTray ? 'ovenCatch' : 'fryerCatch', verb: 'lägga', item, blocked: !!why, blockedText: why };
      } else if (lifeCook && (atTray || atFryer)) to = cookStores.of(atTray ? 'oven' : 'airfryer')?.target ?? null;
      if (to) { focused = to; placeGhost.visible = false; }
    }
  }
  // the torn-off paper in the hand, aimed at a toilet: in it goes, flushed (#426)
  const paperAim = toiletPaper.aim(focused);
  if (paperAim) focused = paperAim;
  // the coffee ritual (#334): the jug at a running tap / with water at the Moccamaster, the full scoop at its filter
  const coffeeAim = coffeeJar && hit && focused === hit.object.userData.door ? coffeeJar.aim(item, focused) : null;
  if (coffeeAim) { focused = coffeeAim; placeGhost.visible = false; }
  const bedAim=bedCare.aim(focused,raycaster.ray);if(bedAim){focused=bedAim;placeGhost.visible=false;}
  const settingAim=tableSetting.aim(focused);if(settingAim){focused=settingAim;placeGhost.visible=false;}
  const careAim=watering.aim(focused);if(careAim){focused=careAim;placeGhost.visible=false;}
  // the jetpack (#359): no sitting down in the air; with nothing else to do, E / the action button stands it down
  if (player.flying && focused?.kind === 'rest') focused = null;
  if (!focused && !rest.active && jetpack.canTakeOff) focused = jetpack.dropTarget;
  else if (!focused && !rest.active && suit.canTakeOff) focused = suit.dropTarget; // (#597)
  // the remote in the hand, aimed at a TV: the click / the touch button are the remote's (#101)
  const remoteAim = heldItem() === remote && !!remote.findTv();
  if (remoteAim) { focused = null; focusPoint = null; placeGhost.visible = false; }
  // a bed with a seat in it: the verb of the spot the look ray picks
  const spot = focused?.kind === 'rest' ? chooseSpot(focused, raycaster.ray, null) : null;
  let verb = !focused ? '' : spot?.verb ?? focused.verb ?? (focused.isOpen ? 'stänga' : 'öppna');
  // a life-sim thing (#367): its actions; one = the usual prompt, several = the choice menu
  const rows = focused?.options ? shownRows(focused.options()) : null;
  showChoices(rows && rows.length > 1 && !reading ? rows : null, focused);
  if (focused?.kind !== 'ghost') conversation.closeMenu();
  if (focused?.kind !== 'nest' && lightModes.page !== 'top') lightModes.page = 'top'; // a speaker's menu starts at its first page (#1176)
  const outlineRow=choices.rows?.[choices.sel] ?? (rows?.length===1?rows[0]:null);
  interactionOutline.update(!reading && !life.runner.job && !outlineRow?.reason ? focused : null);
  showItemGhost(item); // actual placement or the selected allowed return action (#368, #487)
  const one = rows?.length === 1 ? rows[0] : null;
  if (one && !one.reason) verb = one.label;
  const named = one ? '' : ` ${focused?.name ?? ''}`; // (an action's label names its thing)
  // #3154: a single ordinary action needs no banner. Keep the label, and show it when the controls differ.
  let simpleAction = false;
  if (choices.rows) { promptEl.textContent = ''; }
  else if (one?.reason) {
    actionBtn.textContent = promptEl.textContent = one.reason;
  } else if (focused?.blocked) {
    actionBtn.textContent = promptEl.textContent = focused.blockedText ?? 'Lägg ifrån dig det du håller först'; // or: the glass / cup is full (#167)
  } else if (focused && touch.enabled) {
    actionBtn.textContent = shortButtonLabel(focused, `${verb}${named}`);
  } else if (focused) {
    const own = heldItem()?.useLabel && !heldItem().useAlt && !heldItem().clickIsUse ? ` · högerklick: ${heldItem().useLabel.toLowerCase()}` : ''; // (#443)
    const same = clickIsE();
    simpleAction = same && !own;
    promptEl.textContent = simpleAction ? verb + named : same ? `Klicka för att ${verb}${named}${own}` : `E: ${verb}${named}`;
  }
  const seated = (rest.active || player.riding) && !reading; // sitting / lying: E with nothing in reach gets you up; Space / C always do
  const holding = !focused ? (heldItem()?.useLabel ? heldItem() : football?.controlled&&football.canPlay() ? football.control : carriedControl()) : null; // touch: the button uses what you hold (fire, wave, light); a cup or the jug has no use of its own
  if (holding && touch.enabled) actionBtn.textContent = holding.useLabel;
  if (holding && !touch.enabled && !reading && !focused && !seated) {
    promptEl.textContent = holding.useLabel;
    simpleAction = true;
  }
  if (seated && !focused && !holding) actionBtn.textContent = player.riding ? (player.riding.bike.isScooter ? 'Kliv av elsparkcykeln' : 'Kliv av cykeln') : 'Res dig';
  if (seated && !touch.enabled && !choices.rows && !focused?.blocked) {
    // When seated, standing up is an alternative to the focused action.
    const extra = focused ? `${promptEl.textContent} · ` : '';
    promptEl.textContent = `${extra}Mellanslag – res dig`;
  }
  const bicycleFocused = focused?.kind === 'bicycle';
  standBtn.hidden = !touch.enabled || !seated || ((!focused || bicycleFocused) && !holding);
  if (reading && touch.enabled) actionBtn.textContent = 'Stäng';
  promptEl.hidden = touch.enabled || reading || !!choices.rows || (!seated && (simpleAction || (!focused && !holding)));
  updateBicycleControls();
  const job = life.runner.job; // a timed life action going on (#372): what and how far
  if (job && !reading) { promptEl.textContent = `${job.label[0].toUpperCase()}${job.label.slice(1)} … ${Math.round(Math.min(1, job.t / Math.max(job.duration, 1e-6)) * 100)} %`; promptEl.hidden = false; }
  if (remoteAim && !touch.enabled && !reading) { promptEl.textContent = 'Klicka för att välja film · J / L: spola 10 s · högerklick: av/på'; promptEl.hidden = false; }
  if(!reading&&((focused?.kind==='tv'&&tvMedia.seekable(focused))||(focused===playroom.devices.cinemaTarget&&cinema.state?.video)||(focused?.mediaId&&computerHub.sessions.get(focused.mediaId)?.player.state?.video)||(remoteAim&&tvMedia.seekable(remote.findTv()))))promptEl.hidden=true;
  const mending = focused === power.target && power.state === 'off' && !reading; // the fuse box in a power cut (#604): hold to mend, with progress
  if (mending) {
    const pct = Math.round(power.fraction * 100);
    actionBtn.textContent = `Håll in: laga elcentralen ${pct} %`;
    promptEl.textContent = touch.enabled ? `Lagar elcentralen … ${pct} %` : `Håll inne E eller musknappen för att laga elcentralen · ${pct} %`;
    promptEl.hidden = touch.enabled && !power.holding;
    promptEl.style.backgroundImage = `linear-gradient(90deg, rgba(70,170,100,.85) ${pct}%, transparent ${pct}%)`;
  } else if (focused?.kind === 'scooterTune' && !focused.blocked && !reading) { // #2229: the hatch, hold to tune, with progress (as the fuse box)
    const pct = Math.round(scooters.tuner.fraction(focused.scooter) * 100), on = scooters.tuner.holding && scooters.tuner.scooter === focused.scooter;
    actionBtn.textContent = `Håll in: trimma ${pct} %`;
    promptEl.textContent = touch.enabled ? `Trimmar elsparkcykeln … ${pct} %` : `Håll inne E eller musknappen för att trimma elsparkcykeln · ${pct} %`;
    promptEl.hidden = touch.enabled && !on;
    promptEl.style.backgroundImage = `linear-gradient(90deg, rgba(22,168,143,.9) ${pct}%, transparent ${pct}%)`;
  } else if (promptEl.style.backgroundImage) promptEl.style.backgroundImage = '';
  if (heldItem() === binoculars && !focused && !touch.enabled && !reading) { promptEl.textContent = binoculars.zoomed ? 'Högerklick: sänk kikaren' : 'Högerklick: kika'; promptEl.hidden = false; } // #1706
  if (heldItem() === fishing.rod && !focused && !touch.enabled && !reading) { promptEl.textContent = { idle: fishing.aim() ? 'Klicka för att kasta' : 'Sikta mot vattnet i ån för att kasta', flight: 'Kastar …', wait: 'Väntar på napp · klicka för att veva in', bite: 'Napp! Klicka nu!', reel: 'Vevar in …' }[fishing.state]; promptEl.hidden = false; } // #1753
  if(!focused&&football?.controlled&&!touch.enabled&&!reading){promptEl.textContent='Klicka: sparka · högerklick: passa · E: släpp bollen';promptEl.hidden=false;}
  if (heldItem() === ball && !focused && !touch.enabled && !reading) { promptEl.textContent = 'Klicka för att skjuta · högerklick: studsa bollen'; promptEl.hidden = false; }
  actionBtn.hidden = !(focused || reading || holding || seated) || !touch.enabled || (!!choices.rows && !reading) || clockPanel.open || calPanel.open || blindPanel.open || sonos.open || !!viewing || isAvatarCustomizerOpen(); // the strips have their own ×
  remoteSeekControls.hidden=!touch.enabled||reading||!remoteAim||!tvMedia.seekable(remote.findTv());
  powerBtn.hidden = !touch.enabled || !(heldItem()?.useAlt || (football?.controlled&&football.canPlay())) || reading;
  turnBtn.hidden = !touch.enabled || reading || focused?.kind !== 'place' || !!focused.blocked || !itemGhost.visible; // ⟳ (#368)
  if(!powerBtn.hidden&&!heldItem()&&football?.controlled)setIcon(powerBtn,'football','Passa fotbollen');
  else if (!powerBtn.hidden) setIcon(powerBtn,heldItem().altIcon==='🏀'?'basketball':heldItem().altIcon==='🥂'?'cheers':heldItem().altIcon==='🔭'?'binoculars':heldItem().altIcon==='🎨'?'spray':'power',heldItem().altLabel??'Stäng av / slå på TV:n');
}

// --- furniture on/off (F / 🛋) ---------------------------------------------
function toggleFurniture(on = !world.furnitureOn) {
  if (player.riding && !player.dismountBicycle()) return; // reset only after safe exit restores the same item
  life.interrupt('F'); // a timed life action stops (#372): nothing used before its commit
  laundry.cancel();
  dishProg?.cancel(); // the dishwasher stops, nothing washed (#385)
  if (rest.active) standUp(); // the seat is about to vanish
  if (!on) breaker.reset(); // whatever was shot to pieces is whole and home again (#263)
  world.setFurniture(on);
  setMenuSwitch(document.getElementById('furniture-btn'), 'Möbler och prylar', on);
  if (!on) beer.show(false); else beer.show(beer.out); // the beer only once served (setFurniture showed it)
  if (!on) { // whatever is in the hand, or put down somewhere, goes home first (#102)
    heldItem()?.putBack(); toys.darts.hide();
    toiletPaper.reset(); // clear loose paper, keep saved roll amounts (#557)
    handWash.reset(); // (the kitchen towel goes with the loose items)
    fish?.reset(); // the fish fingers lying around are cleared away, the carton is full again (#162)
    microwave?.reset(); // #1210
    airFryer.reset(); // off, the basket in and empty (#287)
    fries?.reset(); // the fries out of the basket and the hand, a full bag (#301)
    fruit.reset(); // every piece of fruit back in the bowl, whole (#326)
    for (const l of world.lids.filter(l => l.coldDrawer)) { l.isOpen = false; l.t = 0; l.pose(0); } // close before their doors (#504)
    for (const l of world.lids) if (l.kind === 'fridge' && l.isOpen) l.toggle(); // the fridge and freezer doors shut: no alarm (#288)
    rifle?.reset(); // the dropped magazines go, a full one in (#196)
    for (const h of holdables) if (h.placed && !h.isCaughtFish && !h.isSharkFin && !(h === pan && (pan.egg || pan.dirty || fishing.inPan(pan)))) h.goHome(); // (#1753: a caught fish has no home: it stays where it lies) // life-sim food and dirty cookware stay where left
    jetpack.goHome(); // back on its hook by the garage (#359)
    suit.goHome(); // back in its drawer (#597)
    cups.reset(); // the cups standing out go, the cabinet is full again (#215)
    coffeeJar?.reset(); // the scoop in its loop, the Moccamaster's tank and filter empty (#334)
  }
  if (!on && cat.visible && !(cat.released || cat.leaving)) cat.hide(); // (Any cat just put down walks off, #1061) // the cat goes too (and stops purring); none turn up until F is back
  if (!on) for (const t of world.furnitureTargets) if ((t.kind === 'tv' || t.kind === 'pc') && t.isOpen) t.toggle(); // screens off
  if (!on) for (const l of laptops) l.set(false); // Sovrum 4's laptop too (#283)
  if (!on) { nests.hush(); lightModes.release(); } // the smart speakers stop talking (#325), their light mode lets go (#1176)
  if (!on) world.hob?.set(false); // the hob stays (Peab's kitchen), but off
  if (!on) chicken?.reset(); // home to the fridge, no smoke
  if (!on) { world.hood?.set(false); smokeAlarm.reset(); } // the fan off, the alarm quiet (#194)
  if (!on) { if (sonos.open) showSonos(false); sonos.stop(); } // the speakers go: the music stops
  if (!on) car.radio.stop(); // and the car's (#268)
  try { localStorage.setItem('lunden.furniture', on ? '1' : '0'); } catch { /* ignore */ }
}
for (const h of holdables) h.model.userData.keepHidden = () => h.broken; // #1726: F's show-all must not bring shot-to-pieces things back
world.looseItems.push(...holdables.filter((h) => h !== beer && !h.isSquirrelNut && !h.isMussel).flatMap((h) => (h.homeParent ? [h.holder] : [h.holder, h.model])), ...toys.deco); // (the secretary's things go home into it with F, and the secret drawer shows one at a time, #183)
// #1720: not the squirrels' nuts: they are outdoors and squirrels.js owns their visibility; F's show-all drew all 18 (even those not lying out) at the origin
const milk = fridge?.milkAt ? new Milk(scene, camera, fridge) : null; // the milk carton in the fridge (#168): not hidden with F, only sent home
if (milk) { holdables.push(milk); life.keepPart('milk', { save: () => milk.keepState(), load: (v) => milk.loadKeep(v) }); } // what is left in it is kept with the life sim's things (#382)
const beerCans = beerShelf ? beerShelf.packages.map((p, i) => new BeerCan(scene, camera, beerShelf, p, i)) : []; // the beers on the fridge shelf, taken and drunk from (#587): like the milk, sent home with F
for (const c of beerCans) { c.onGulp = () => bump('beer'); holdables.push(c); } // (kept with the other things, keep.js)
for (const b of makeBalloonBeers(scene, camera, balloon)) { b.onGulp = () => { bump('beer'); if (!balloon.toasted) { balloon.toasted = true; badge('🎈 Skål över molnen!', false); } }; holdables.push(b); } // #1770: the beers in the balloon's basket (not saved, keep.js)
const popcornTubs = playroom.popcorn.makeTubs(scene, camera); holdables.push(...popcornTubs); // #1567: the playroom's popcorn tubs, kept with the other things
life.keepPart('popcorn', { save: () => playroom.popcorn.keepState(), load: (v) => playroom.popcorn.loadKeep(v) }); // the cart's glass case and stack
const billiardCues = playroom.cueRack.makeCues(scene, camera, playroom.billiards); holdables.push(...billiardCues); // #1661: wall-rack billiard cues
playroom.billiards.hasCue = () => !!heldItem()?.isBilliardCue;
holdables.push(miele); // Miele in your arms (#328): not a loose item (she is the cat)
if (fries) holdables.push(fries.bag); // the bag of fries in the freezer (#301): like the milk, not hidden with F, only sent home
world.looseItems.push(life.group, fruit.group, ...cups.cups.map((c) => c.model), ...(drawingDesk ? [] : [drawing.paper]), calendar.object, ...posters.groups, ...(fish ? [fish.object] : [])); // the cups and the paper go with F too // the toys go with the furniture (F; the cat binder is part of the coffee table)
try { if (localStorage.getItem('lunden.furniture') === '0') toggleFurniture(false); } catch { /* ignore */ }
document.getElementById('furniture-btn').addEventListener('click', () => toggleFurniture());

// #997: fixed cloth targets have stable material IDs, never furniture poses.
const curtainMaterialTargets = blinds.curtains.map(c => ({ id: c.spec.materialId, object: c.object,
  item: { type: 'curtain', level: c.level }, level: c.level, name: `${c.name} (${c.spec.room})`, materialOnly: true }));
// #1029: NEW material-only identity; the existing towel remains the oven door's child.
const towelMaterialTargets = handWash.kitchen ? [{ id: KITCHEN_TOWEL_MATERIAL.id, object: handWash.kitchen.object,
  item: { type: 'kitchen-towel', level: KITCHEN_TOWEL_MATERIAL.level }, level: KITCHEN_TOWEL_MATERIAL.level,
  name: KITCHEN_TOWEL_MATERIAL.name, materialOnly: true }] : [];
// #995: new rug variants join both existing light washes before their first render.
for (const piece of [...world.furniture.movable, ...curtainMaterialTargets, ...towelMaterialTargets]) for (const surface of piece.object.userData.materialSurfaces ?? []) {
  surface.prepare = mesh => { lights.wash?.patch(mesh); visitLights.wash?.patch(mesh); };
}
world.furniture.movable.push(...lights.pendants); // the pendants move too (#1106)
// #1568: Sovrum 4's basketball holder is a wall piece like the posters; the ball's home is local to it, so it follows
world.furniture.movable.push(ball.holderMovable());
world.furniture.movable.push(...plantPieces(sillPots, things, world.furniture.movable)); // #3492: every pot plant
for (const piece of world.furniture.movable) {
  if (piece.item.type === 'bunk') installLoft(piece, world, lowMemory ? 'low' : 'high');
  else if (CONFIG_IDS.includes(piece.id) && !piece.object.userData.variant) installShape(piece, world, (made) => { lights.wash?.patch(made); visitLights.wash?.patch(made); }); // #3484
}
let storageView = null; // Förrådet's view, below
let detail = null; // small-detail culling (#189), set up once everything is built (below)
// #3545: what a copy of a piece of furniture is connected to, like the originals when the page was built
const copies = new Copies({ scene, camera, world, life, lights, visitLights, sonos, nests, handWash, watering, bedCare, holdables, detail: () => detail, loftDetail: lowMemory ? 'low' : 'high',
  addLaptop: (l) => { if (laptops.includes(l)) return; l.onClip = (key) => bump('clips', 1, key); laptops.push(l); },
  dropLaptop: (l) => { const i = laptops.indexOf(l); if (i !== -1) laptops.splice(i, 1); } });
const rearrange = new Rearrange({ scene, copies, camera, world, player, life, marks, materialOnly: [...curtainMaterialTargets, ...towelMaterialTargets],
  carryables: () => [...holdables, ...cups.cups, ...life.views.values(), fruit.carryable, ...fruit.placed],
  // #1601: the reason (truthy) Möblera om cannot start or act now, shown to the player instead of a silent no
  busy: () => (heldItem() ? 'Lägg ifrån dig det du håller först.' : rest.active ? 'Res dig först.' : drawing.active ? 'Avsluta teckningen först.' : !world.furnitureOn ? 'Visa möblerna med F först.' : ''),
  changed: (changes) => {
    if (rest.active && changes.some(({ p }) => p.object === rest.target?.pickable)) standUp();
    if (drawing.active && !shown(drawing.paper)) endDraw('Escape'); // #3503: someone put the desk away
    quietStored(); storageView?.refresh();
    shadowState.hold = 1.5;
    lights.wash.relocate(new Set(world.lamps.flatMap((s) => s.lamp?.room.lamps ?? [])));
    document.dispatchEvent(new Event('furniture-moved'));
  },
  status: (text) => { document.getElementById('rearrange-status').textContent = text; },
});
/** #3481: nothing in Förrådet plays, talks or glows on. */
function quietStored() {
  const away = (o) => { for (; o; o = o.parent) if (world.furniture.movable.some((p) => p.stored && p.object === o)) return true; return false; };
  for (const t of world.furnitureTargets) {
    const gone = away(t.pickable);
    if (t.kind === 'speaker') sonos.setAway(t, gone);
    if (!gone) continue;
    if ((t.kind === 'tv' || t.kind === 'pc') && t.isOpen) t.toggle();
    if (t.kind === 'laptop') t.laptop.set(false);
    if (t.kind === 'nest') nests.hush();
  }
}
// the Christmas tree (#571): up 1 Dec – 6 Jan by the game's date; what it stands on is hidden for the time being
const christmas = new ChristmasSeason({ rearrange, lights,
  changed: (gone) => {
    const seat = rest.active ? rest.target?.pickable : null;
    if (seat && gone.some(({ object }) => { for (let o = seat; o; o = o.parent) if (o === object) return true; return false; })) standUp();
    shadowState.hold = 1.5;
    document.dispatchEvent(new Event('furniture-moved'));
  },
});
christmas.update(day, 0);
// New Year's Eve (#1199): the TVs count down the last seconds to midnight, champagne flutes on the coffee table
const newYear = new NewYear({ scene, camera, day, tvs: world.furnitureTargets.filter((t) => t.kind === 'tv'), allowed: () => power.on && world.furnitureOn !== false,
  shown: () => world.furnitureOn !== false, onMidnight: () => showFireworks.start(), table: rearrange.pieces.find((p) => p.item.type === 'coffeetable') });
for (const f of newYear.flutes) { f.onSip = (drink) => { if (drink) bump(drink); }; breaker.add(f, 'glass'); holdables.push(f); } // real glasses (#1222): F and their visibility are newYear's
// Christmas Eve: derived from the same editable calendar/clock as the tree and New Year.
const christmasGifts = new ChristmasGifts(scene, camera, {
  floorY: () => player.pos.y,
  onChange: () => { ghostOf = null; detail?.refresh(); },
  onMessage: text => badge(text, false),
  onItem: item => {
    holdables.push(item);
    item.model.userData.keepHidden = () => item.broken; // #1726
    world.looseItems.push(item.holder, item.model);
    item.model.visible = world.furnitureOn !== false;
    detail?.refresh();
  },
});
const santa = new Santa({ scene, day, rest, sofa: world.furnitureTargets.find(t => t.kind === 'rest' && t.name === 'soffan') });
const santaTV = new SantaTV({ canvas, day, tv: world.furnitureTargets.find(t => t.mediaId === 'lounge'), tvMedia,
  watching: () => santa.visible && power.on,
  available: () => power.on && world.furnitureOn !== false && !document.hidden,
  muted: () => isMuted() || !tvViewer('lounge', [player.pos.x, player.pos.y, player.pos.z]) });
document.addEventListener('pointerdown', () => santaTV.activate(), { passive: true });
document.addEventListener('keydown', () => santaTV.activate(), { passive: true });
// #2171: he watches the lit living-room screen and turns his head to the visitor while greeted.
const santaGaze = new THREE.Vector3(), santaTvTarget = santaTV.tv;
santa.tv = () => santaTvTarget?.mesh && power.on && santaTvTarget.isOpen ? santaTvTarget.mesh.getWorldPosition(santaGaze) : null;
santa.viewer = () => camera.position;
let santaDelivery = null;
santa.onInteract = () => {
  greet.say({ head: santa.head, s: 1 }, Math.random() < 0.5 ? 'HO HO HO' : 'God jul', { pitch: 0.65, rate: 0.85, voice: 3 }, SANTA.greetingSeconds);
  santaDelivery = { left: SANTA.greetingSeconds, laughed: false };
};

const terminal = document.getElementById('terminal'), terminalInput = document.getElementById('terminal-code');
const reportCapture = new ReportCapture(renderer);
const adminReports = new AdminReports({ help: () => chat?.help ?? '', form: document.getElementById('terminal-form'), input: terminalInput,
  capture: () => reportCapture.capture(), playerName: () => leaderboard.name,
  menu: document.getElementById('terminal-admin-menu'), reportPanel: document.getElementById('admin-report'), reportInput: document.getElementById('admin-report-text'), reportStatus: document.getElementById('admin-report-status'),
  message: document.getElementById('terminal-message'), panel: document.getElementById('admin-login'),
  password: document.getElementById('admin-password'), login: document.getElementById('admin-signin'), cancel: document.getElementById('admin-cancel'),
  changed: on => { rearrange.unlocked = on; if (!on) rearrange.enable(false); editUI(); },
});
// Förrådet (#3481): the view over what is put away, and the heap in the basement
storageView = new StorageView({ el: document.getElementById('storage-view'), renderer, rearrange, close: () => showStorage(false),
  pick: (piece) => { if (rearrange.take(piece)) showStorage(false); else storageView.tell(rearrange.message); editUI(); },
  copy: (piece) => { if (rearrange.duplicate(piece)) showStorage(false); else storageView.tell(rearrange.message); editUI(); }, // #3545
  discard: async (piece) => { await rearrange.discard(piece); storageView.refresh(); storageView.tell(rearrange.message); editUI(); } });
garage.pile = new StoragePile({ garage, renderer, lowMemory, pieces: () => rearrange.storedPieces() });
function showStorage(show, byKey = 'button') {
  if (show === storageView.open || (show && (!rearrange.enabled || reading || drawing.active || rearrange.saving))) return;
  if (show) rearrange.cancel();
  reading = show; player.keys.clear(); touch.analog.x = touch.analog.y = 0;
  if (show && locked) { binderFreed = true; document.exitPointerLock(); }
  storageView.show(show);
  if (!show && binderFreed) { binderFreed = false; if (byKey === 'Escape') { overlay.hidden = true; armEl.hidden = false; } else canvas.requestPointerLock()?.catch(() => { armEl.hidden = false; }); }
  renderRearrangeHUD();
}
// Konfigurera (#3484): one piece's shape and materials over the whole screen
const configureView = new ConfigureView({ el: document.getElementById('configure-view'), renderer, rearrange, close: () => showConfigure(false),
  move: () => { if (rearrange.moveConfigured()) showConfigure(false); editUI(); } });
function showConfigure(show, piece = rearrange.selected?.piece ?? rearrange.target?.piece, byKey = 'button') {
  if (show === configureView.open || (show && (reading || drawing.active || !rearrange.beginConfig(piece)))) return;
  if (!show && rearrange.config) rearrange.cancel();
  reading = show; player.keys.clear(); touch.analog.x = touch.analog.y = 0;
  if (show && locked) { binderFreed = true; document.exitPointerLock(); }
  configureView.show(show ? piece : null);
  if (!show && binderFreed) { binderFreed = false; if (byKey === 'Escape') { overlay.hidden = true; armEl.hidden = false; } else canvas.requestPointerLock()?.catch(() => { armEl.hidden = false; }); }
  editUI();
}
function copyPiece() { if (rearrange.duplicate()) editUI(); } // #3545
async function storePiece(piece = rearrange.selected?.piece ?? rearrange.target?.piece) { const saved = rearrange.store(piece); editUI(); await saved; editUI(); }
const editHelp = document.getElementById('rearrange-help'), editToggle = document.getElementById('rearrange-toggle');
let editMenuPiece = null, resetFurnitureRequest = null, editHUDKey = '';
let chat = null; // the console as a chat (#675, src/chat.js), set up with the ghosts below
function renderRearrangeHUD() {
  const p=rearrange.selected?.piece,aimed=p??rearrange.target?.piece,can=rearrange.configurable(aimed)&&!aimed.materialOnly,key=`${rearrange.enabled}|${rearrange.saving}|${p?.id??''}|${can?aimed.id:''}|${!!rearrange.selected?.copy||rearrange.copyable(aimed)}|${reading}|${rearrange.storedPieces().length}`;
  if(key===editHUDKey)return;editHUDKey=key;
  editHelp.hidden=!rearrange.enabled||reading;
  document.getElementById('rearrange-step').textContent=rearrange.saving?'Sparar möbleringen…':p?`2. Placera ${p.name}`:'1. Välj ett föremål';
  for(const id of ['rearrange-rotate','rearrange-cancel']){const b=document.getElementById(id);b.hidden=!p;b.disabled=rearrange.saving;}
  const configure=document.getElementById('rearrange-configure');configure.hidden=!can||!!rearrange.selected?.config;configure.disabled=rearrange.saving;if(can)configure.textContent=`Konfigurera ${aimed.name}`; // #3484
  for(const id of ['rearrange-raise','rearrange-lower']){const b=document.getElementById(id);b.hidden=!p?.pendant;b.disabled=rearrange.saving;} // a pendant's height (#1106)
  const store=document.getElementById('rearrange-store'),storage=document.getElementById('rearrange-storage'),stored=rearrange.storedPieces().length; // #3481
  const copy=document.getElementById('rearrange-copy');copy.hidden=!rearrange.copyable(aimed)||!!rearrange.selected?.copy;copy.disabled=rearrange.saving; // #3545
  store.hidden=!p||!!p.stored;store.disabled=rearrange.saving;storage.hidden=!!p;storage.disabled=rearrange.saving;storage.textContent=stored?`Förrådet (${stored})`:'Förrådet';
  document.getElementById('rearrange-menu').disabled=rearrange.saving;
}
function editUI() {
  renderRearrangeHUD(); editToggle.hidden = !rearrange.unlocked || !!resetFurnitureRequest;
  editToggle.textContent = 'Möblera';
  editToggle.disabled = rearrange.saving;
  document.getElementById('terminal-unlock').hidden = !!resetFurnitureRequest;
  document.getElementById('terminal-admin-menu').hidden = !adminReports.active || !!resetFurnitureRequest;
  document.getElementById('terminal-edit').hidden = !rearrange.enabled || !!resetFurnitureRequest;
  document.getElementById('terminal-confirm').hidden = !resetFurnitureRequest;
  document.getElementById('terminal-close').hidden = !!resetFurnitureRequest;
  document.getElementById('terminal-restore-all').disabled = rearrange.saving;
  document.getElementById('terminal-title').textContent = adminReports.active || rearrange.enabled ? 'Adminläge' : chat?.available ? 'Chatt' : 'Konsol';
  document.getElementById('terminal-restore').disabled = !editMenuPiece || editMenuPiece.materialOnly || rearrange.saving;
  const cancelMove = document.getElementById('terminal-cancel-move');
  if (cancelMove) { cancelMove.hidden = !rearrange.selected; cancelMove.disabled = rearrange.saving; cancelMove.textContent = 'Avbryt flytt'; }
  const piece = editMenuPiece, configure = document.getElementById('terminal-configure');
  document.getElementById('terminal-edit-status').textContent = piece ? `Valt föremål: ${piece.name}` : 'Ingen möbel vald. Sikta på ett föremål och öppna menyn igen.';
  configure.hidden = !rearrange.configurable(piece); configure.disabled = rearrange.saving; if (piece) configure.textContent = `Konfigurera ${piece.name}`;
}
document.getElementById('terminal-configure').addEventListener('click', () => { const piece = editMenuPiece; showTerminal(false); showConfigure(true, piece); });
document.getElementById('rearrange-configure').addEventListener('click', () => showConfigure(true));
function exitRearranging() {
  if (!rearrange.enabled) return;
  rearrange.enable(false); editMenuPiece = null; editUI();
}
onEditPointerUnlock = exitRearranging; // Esc can be consumed by the browser; pointer unlock is the fallback.
function showTerminal(show, byKey = 'button') {
  if (show && (reading || drawing.active)) return;
  resetFurnitureRequest = null;
  if (!show) adminReports.closeLogin();
  terminal.hidden = !show; reading = show; player.keys.clear(); touch.analog.x = touch.analog.y = 0;
  chatMode(show);
  if (show) { editMenuPiece = rearrange.selected?.piece ?? rearrange.target?.piece ?? null; if (locked) { binderFreed = true; document.exitPointerLock(); } editUI(); (rearrange.enabled ? document.getElementById('terminal-close') : terminalInput).focus(); }
  else if (binderFreed) { binderFreed = false; if (byKey === 'Escape') { overlay.hidden = true; armEl.hidden = false; } else canvas.requestPointerLock()?.catch(() => { armEl.hidden = false; }); }
  renderRearrangeHUD();
}
/** #675: while the players' room is on (and not rearranging) the console is a slim chat bar at the top over the game. */
function chatMode(show) {
  const on = show && !!chat?.available && !rearrange.enabled;
  terminal.classList.toggle('chat', on); chat?.opened(on);
  document.getElementById('terminal-run').textContent = on ? 'Skicka' : 'Kör';
  document.querySelector('label[for="terminal-code"]').textContent = on ? 'Meddelande eller /kommando' : 'Kommando';
  terminalInput.placeholder = on ? 'Skriv till de andra…' : '';
  if (on) terminalInput.maxLength = CHAT.max;
  else terminalInput.removeAttribute('maxlength');
}
terminal.addEventListener('click', (e) => { if (e.target === terminal && terminal.classList.contains('chat')) showTerminal(false); }); // a tap beside the bar closes it
document.getElementById('terminal-btn').addEventListener('click', () => showTerminal(true));
document.getElementById('terminal-close').addEventListener('click', () => showTerminal(false));
const cheats = {
  clean: () => cleanHome({life,cups,pan,vacuum,cloth,marks,breaker,holdables,dishProg,toiletPaper}),
  'städa': () => cleanEverything({life,cups,pan,vacuum,cloth,marks,breaker,holdables,dishProg,toiletPaper,laundry,bedCare,hallCare,rest}),
  jetpack: () => {
    if (jetpack.worn) return 'Jetpacken är redan på.';
    if (jetpack.state === 'taken') return 'En annan spelare har jetpacken.';
    if (!player.outdoors) return 'Gå ut först. Jetpacken tas på utomhus.';
    jetpack.putOn(); return player.below || player.inCore ? 'Jetpacken på. Ingen flygning under tak.' : 'Jetpacken på. Mellanslag eller pil upp ger lyft.';
  },
  spiderman: () => {
    if (suit.worn) return 'Spindelmannendräkten är redan på.';
    suit.putOn(); return 'Spindelmannendräkten på. Gå in i en yttervägg utomhus för att klättra; klick eller 🕸 skjuter nät.';
  },
  day: () => {day.hour=CHEAT_NOTE.dayHour;day.update(0);wallClock.update(day.hour);timeSync.local();return 'Dagsljus.';},
  night: () => {day.hour=CHEAT_NOTE.nightHour;day.update(0);wallClock.update(day.hour);timeSync.local();return 'Natt.';},
  'lights on': () => {lights.setAll(true);return 'Hemmets lampor tända.';},
  'lights off': () => {lights.setAll(false);return 'Hemmets lampor släckta.';},
  handsfree: () => {
    life.interrupt('handsfree'); const item=heldItem();if(!item)return 'Händerna är redan fria.';
    const feet = {...life.feet(),pos:[player.pos.x,player.groundAt(player.pos.x,player.pos.z,player.pos.y),player.pos.z]};
    if(item===toiletPaper.wad){
      const nearest=[...toiletPaper.holders].sort((a,b)=>a.toilet.object.position.distanceTo(player.pos)-b.toilet.object.position.distanceTo(player.pos))[0].toilet;
      if(!nearest.isOpen)nearest.toggle();item.drop(nearest);
    } else if(!item.lifeItem&&item.placeAt)item.placeAt(new THREE.Vector3(...feet.pos));
    else item.putBack({feet});
    return heldItem()?'Det gick inte att ställa undan föremålet. Du håller det kvar.':'Föremålet undanlagt. Händerna fria.';
  },
  unlock: code => {
    adminReports.signIn(code);return 'Loggar in som admin…';
  },
};
document.getElementById('terminal-form').addEventListener('submit', e => {
  e.preventDefault();
  const chatting = terminal.classList.contains('chat'), own = chatting ? chat.command(terminalInput.value) : null; // /tysta, /prata (#719)
  if (own !== null) { document.getElementById('terminal-message').textContent = own; terminalInput.value = ''; return; }
  if (chatting && /^\s*\/?help\s*$/i.test(terminalInput.value)) { document.getElementById('terminal-message').textContent = chat.help; terminalInput.value = ''; return; }
  if (chatting && !isCommand(terminalInput.value)) { // a chat line (#675); a code stays local, never sent
    const said = chat.send(terminalInput.value); // '' = sent (or nothing written): close; else why not, the text stays
    document.getElementById('terminal-message').textContent = said; if (!said) { terminalInput.value = ''; showTerminal(false); } return;
  }
  const message=runCheat(terminalInput.value,cheats);
  document.getElementById('terminal-message').textContent=message;terminalInput.value='';life.flush();
});
function showCheatNote(show, byKey='button') {
  const panel=document.getElementById('cheat-note');panel.hidden=!show;reading=show;
  player.keys.clear();touch.analog.x=touch.analog.y=0;
  if(show){document.getElementById('cheat-note-text').textContent=cheatList();if(locked){binderFreed=true;document.exitPointerLock();}document.getElementById('cheat-note-close').focus();}
  else if(binderFreed){binderFreed=false;if(byKey==='Escape'){overlay.hidden=true;armEl.hidden=false;}else canvas.requestPointerLock()?.catch(()=>{armEl.hidden=false;});}
}
document.getElementById('cheat-note-close').addEventListener('click',()=>showCheatNote(false));
document.addEventListener('keydown', e => {
  if(document.getElementById('cheat-note').hidden)return;
  if(['Escape','KeyE'].includes(e.code)){e.preventDefault();showCheatNote(false,e.code);}e.stopImmediatePropagation();
},true);
// #1601: the button stands you up and shows hidden furniture first; if the mode still cannot start (something held, a drawing),
// the console stays open with the reason, because the mode's own status line is hidden while the mode is off.
editToggle.addEventListener('click', () => { if (rest.active) standUp(); if (!world.furnitureOn) toggleFurniture(true); if (rearrange.enable(true)) { editUI(); showTerminal(false); } else { editUI(); document.getElementById('terminal-message').textContent = rearrange.message; } });
function requestFurnitureReset(all = false, piece = editMenuPiece) {
  if (rearrange.saving || (!all && (!piece || piece.materialOnly))) return;
  if (terminal.hidden) showTerminal(true);
  resetFurnitureRequest = { all, piece, revision: rearrange.state.revision, base: piece?.revision };
  document.getElementById('terminal-confirm-text').textContent = all
    ? 'Vill du verkligen återställa? Detta kommer att återställa alla möbler i alla rum till deras ursprungliga plats.'
    : `Vill du verkligen återställa ${piece.name} till sin ursprungliga plats? Medföljande föremål följer med.`;
  editUI(); document.getElementById('terminal-confirm-no').focus();
}
document.getElementById('terminal-restore').addEventListener('click', () => requestFurnitureReset());
document.getElementById('terminal-restore-all').addEventListener('click', () => requestFurnitureReset(true));
document.getElementById('terminal-confirm-no').addEventListener('click', () => { resetFurnitureRequest = null; editUI(); });
document.getElementById('terminal-confirm-yes').addEventListener('click', async () => {
  const request = resetFurnitureRequest; if (!request || rearrange.saving) return;
  resetFurnitureRequest = null;
  if (!request.all && request.piece.revision !== request.base) { rearrange.say('Föremålet flyttades medan frågan var öppen. Försök igen.'); editUI(); return; }
  const saved = request.all ? rearrange.restoreAll(request.revision) : rearrange.restoreOriginal(request.piece);
  editUI(); await saved; editUI();
});
document.getElementById('terminal-cancel-move').addEventListener('click', () => { rearrange.cancel(); rearrange.say('Flytten avbröts.'); editUI(); });
document.getElementById('rearrange-cancel').addEventListener('click', () => { rearrange.cancel(); rearrange.say('Flytten avbröts. Välj ett föremål.'); editUI(); });
document.getElementById('rearrange-store').addEventListener('click', () => storePiece());
document.getElementById('rearrange-storage').addEventListener('click', () => showStorage(true));
document.getElementById('rearrange-copy').addEventListener('click', copyPiece);
{ // a tap turns a step, holding it down turns freely (#3494)
  const b = document.getElementById('rearrange-rotate'); let spun = false;
  b.addEventListener('pointerdown', (e) => { if (e.button) return; spun = false; b.setPointerCapture?.(e.pointerId); rearrange.holdTurn(true); });
  for (const type of ['pointerup', 'pointercancel', 'lostpointercapture']) b.addEventListener(type, () => { spun = rearrange.holdTurn(false) || spun; });
  b.addEventListener('contextmenu', (e) => e.preventDefault());
  b.addEventListener('click', () => { if (!spun) rearrange.rotate(); spun = false; });
}
document.getElementById('rearrange-raise').addEventListener('click', () => rearrange.raise(1));
document.getElementById('rearrange-lower').addEventListener('click', () => rearrange.raise(-1));
// a pendant's height with the wheel (#1106): up = higher
// #1954: the inventory. F1–F4 / F6 choose a place, the wheel steps to the next / previous place with something in it (not while it
// zooms the binoculars, moves a choice, scrolls a note or a rearranged pendant: those listeners come first or are checked here), a
// click / tap on the row's boxes chooses too. A held thing that cannot be carried (a cup, food …) must be put down first.
function pickSlot(i) {
  const r = selectSlot(i);
  if (r === 'busy') badge('Lägg ned det du håller först', false);
  else if (r === 'riding') badge('Inte på cykeln', false);
  return r;
}
const inventoryHud = new InventoryHUD({ row: document.getElementById('inventory'), button: document.getElementById('inventory-btn'), touch: () => touch.enabled, onSelect: pickSlot });
let wheelSlotAt = 0;
document.addEventListener('wheel', (e) => {
  if (!locked || statsOpen || reading || choices.rows || rearrange.enabled || measure.active || !noteEl.hidden || !e.deltaY || e.defaultPrevented) return;
  if (performance.now() - wheelSlotAt < 140) return; // (a trackpad sends a burst)
  if (cycleSlot(e.deltaY > 0 ? 1 : -1)) { wheelSlotAt = performance.now(); e.preventDefault(); }
}, { passive: false });
// While a piece is being placed the wheel turns it freely (#3494); for a pendant it is the height (#1106), and Shift + wheel turns.
document.addEventListener('wheel', (e) => {
  if (!rearrange.enabled || !rearrange.selected || !terminal.hidden || configureView.open || storageView.open) return;
  const deltaY = e.deltaY || (e.shiftKey ? e.deltaX : 0); if (!deltaY) return; // (Shift can make it a sideways scroll)
  e.preventDefault();
  if (rearrange.selected.piece.pendant && !e.shiftKey) rearrange.raise(deltaY < 0 ? 1 : -1); else rearrange.wheel({ deltaY, deltaMode: e.deltaMode });
}, { passive: false });
document.getElementById('rearrange-menu').addEventListener('click', () => showTerminal(true));
document.getElementById('rearrange-finish').addEventListener('click', exitRearranging);
document.addEventListener('keydown', (e) => {
  if (adminReports.reportPanel?.open) return; // Native modal owns typing, focus and Escape.
  // Let the masked login's own Enter handler submit, before blocking gameplay keys.
  if (!terminal.hidden && e.target === adminReports.password && e.key === 'Enter') return;
  if (configureView.open) { if (e.code === 'Escape') { e.preventDefault(); if (!rearrange.saving) showConfigure(false, null, 'Escape'); } else configureView.key(e); e.stopImmediatePropagation(); return; } // #3484
  if (storageView.open) { if (e.code === 'Escape' || (e.code === 'KeyB' && !e.repeat)) { e.preventDefault(); showStorage(false, e.code === 'Escape' ? 'Escape' : 'button'); } e.stopImmediatePropagation(); return; } // #3481
  if (!terminal.hidden) { if (e.code === 'Escape') { e.preventDefault(); exitRearranging(); showTerminal(false, 'Escape'); } e.stopImmediatePropagation(); return; }
  if (e.code === 'Escape' && rearrange.enabled && !reading) { e.preventDefault(); e.stopImmediatePropagation(); exitRearranging(); if (locked) document.exitPointerLock(); return; }
  // § opens the console everywhere in play (in rearrange mode: its menu); Enter too (#596), but only in plain play, never
  // from a focused text field, select or (with a free cursor) a focused button or link, and never in rearrange mode
  const enterKey = (e.code === 'Enter' || e.code === 'NumpadEnter' || e.key === 'Enter') && !e.isComposing && !rearrange.enabled
    && !e.target?.closest?.('input, textarea, select, [contenteditable=""], [contenteditable="true"]') && (locked || !e.target?.closest?.('button, a[href], summary'));
  if ((e.code === 'Backquote'||e.key === '§'||enterKey) && active() && !reading && !drawing.active && !e.repeat && !e.ctrlKey && !e.metaKey && !e.altKey) { e.preventDefault(); e.stopImmediatePropagation(); showTerminal(true); return; }
  if (rearrange.enabled && !reading && ['KeyR', 'KeyX', 'KeyF', 'KeyL', 'KeyB', 'KeyK', 'KeyN', 'Home', 'PageUp', 'PageDown'].includes(e.code)) {
    e.preventDefault(); e.stopImmediatePropagation();
    if (!e.repeat && e.code === 'KeyL') storePiece();
    if (!e.repeat && e.code === 'KeyB') showStorage(true);
    if (!e.repeat && e.code === 'KeyN') copyPiece();
    if (!e.repeat && e.code === 'KeyK') showConfigure(true);
    if (e.code === 'PageUp' || e.code === 'PageDown') rearrange.raise(e.code === 'PageUp' ? 1 : -1); // a pendant's height (#1106)
    if (!e.repeat && e.code === 'KeyR') rearrange.rotate();
    if (!e.repeat && e.code === 'Home') requestFurnitureReset(false, rearrange.selected?.piece ?? rearrange.target?.piece);
    if (!e.repeat && e.code === 'KeyX') { if (rearrange.selected) rearrange.cancel(); else rearrange.enable(false); editUI(); }
  }
}, true);

// --- statistics panel: hidden; Tab held (like a scoreboard), T / 📊 toggle -------
// Counted events pop up as small badges instead.
const statsEl = document.getElementById('stats'), statsBody = document.getElementById('stats-body');
setBadgeElement(document.getElementById('badges'));
setScoreElement(document.getElementById('score')); // points, top left (#197)
document.getElementById('score').prepend(weatherEl, tempEl, levelEl);
document.getElementById('score').append(document.getElementById('terminal-btn')); // preserve its listener inside the touch score badge (#501)

const menuPresenceEl = document.getElementById('menu-presence');
let presenceAvatar = '';
try { presenceAvatar = encodeAvatarWireLook(sessionStartLook(leaderboard.name, localStorage.getItem('lunden.avatar'), leaderboard.name, day.month)); } catch { /* storage blocked */ }
const renderMenuPresence = p => renderPlayingNow(menuPresenceEl, p);

const presence = new Presence(cloud.url, document.getElementById('presence'), {
  getName: () => leaderboard.name,
  getScore: () => totalScore(),
  getAvatar: () => presenceAvatar,
  onUpdate: (p) => renderMenuPresence(p)
});
leaderboard.activePlayers = () => presence.names;
const frameRate = new FrameRate(), fpsEl = presence.el.querySelector('.fps-value');
const fpsDiagEvents = []; // #1660: rolling ring of state transitions and resets for diagnosis
const debugFps = new URLSearchParams(location.search).has('debugfps');
const pushFpsDiag = (ev) => {
  fpsDiagEvents.push({ t: Math.round(performance.now()), ...ev });
  if (fpsDiagEvents.length > 50) fpsDiagEvents.shift();
  if (debugFps) console.debug('[fps]', ev);
};
resetFrameRate = (reason = 'manual') => {
  pushFpsDiag({ type: 'reset', reason });
  frameRate.reset();
  fpsEl.textContent = '—';
};
document.addEventListener('visibilitychange', () => resetFrameRate('visibility-' + document.visibilityState));
let lastFpsActiveState = null, lastFpsActiveReason = '';
function showFrameRate(now, drawn, active, activeDetail) {
  if (active !== lastFpsActiveState) {
    lastFpsActiveState = active;
    lastFpsActiveReason = activeDetail?.whyNot || (active ? 'active' : 'inactive');
    pushFpsDiag({ type: 'active', active, why: lastFpsActiveReason, detail: activeDetail });
  }
  const previous = frameRate.value;
  const value = frameRate.sample(now, drawn, active);
  if (value !== previous) fpsEl.textContent = value === null ? '—' : String(value);
}

// other players as ghosts with a name tag (#666, src/ghosts.js): a WebSocket to the Worker's players' room, only while playing
// fights between two armed players (#667, src/combat.js): which weapon we hold (COMBAT.weapons, in that order)
const weaponIs = { saber: (h) => h === saber, nerf: (h) => toys.blasters.includes(h), wand: (h) => toys.wands.includes(h),
  rifle: (h) => !!h?.isRifle, ball: (h) => h === ball, bow: (h) => !!bow && h === bow, web: (h) => !h && suit.worn }; // (the jetpack is no weapon, #1705)
const weaponKey = () => { if (player.riding || fall.active) return ''; const h = heldItem(); return COMBAT.weapons.find((k) => weaponIs[k]?.(h)) ?? ''; };
const gymPumpState = pumpSampler(() => stats.gymPump);
const smoothStep = (t) => { const c = Math.min(1, Math.max(0, t)); return c * c * (3 - 2 * c); };
// #3594: opt in only while on the ground and able to fall. The room also
// checks the measured path. A legacy peer sends no rc and cannot be hit.
function roadState() {
  if (!player.outdoors || player.fall || player.flying || player.swim || player.riding?.airborne ||
      rest.active || crash.active || death.scene || fall.active || performance.now() < player.crashFree) return 0;
  return player.riding?.speed >= RIDE_CRASH.speed ? 2 : 1;
}
const crash = { active: false, clock: null, dead: null, view: null }; // #3474 (player.onCrash below)
const death = { scene: null, yaw: 0, lie: 0, ghost: null }; // #3476 (fall.onDeath below)
let reactionCam = { active: false, start: 0, camFrom: null, camTo: null, kind: -1 };
const ghosts = new Ghosts({ scene, camera, month: day.month, url: cloud.url, name: () => leaderboard.name, active: () => overlay.hidden, weapon: weaponKey,
  ground: (x, z, y) => player.groundAt(x, z, y), // #2010: the contact shadows rest on the real ground (stairs, grass, floors)
  seatFloor: (x, z, y) => car.cabinFloorAt(x, z, y), // #2158: a seated figure's feet on our car's cabin floor (the walkable ground does not know it)
  // #1943: a figure whose feet are under the river's surface swims (the bed is far below every other walkable level, so the cheap height test rejects everyone else)
  swim: (p) => { if (p.y > SITE.bridges.waterY + 1 || p.y >= waterYAt(p.x, p.z) - WALK.waterDepth || !swimWater(p.x, p.z)) return null; const c = riverCurrent(riverAt(p.x, p.z)); return { water: waterYAt(p.x, p.z), cx: c.x, cz: c.z }; },
  state: () => ({ rc: roadState(), bp: gymPumpState(), p: [player.pos.x, player.pos.y, player.pos.z], r: death.scene ? death.yaw : crash.active ? crash.yaw : reactionCam.active && reactionCam.camFrom ? reactionCam.camFrom.yaw : camera.rotation.y, cr: death.scene ? death.lie : crash.active && crash.clock.up < 0 ? crash.lie : null /* #3474, #3476 */, look: [0, crash.active || death.scene ? 0 : reactionCam.active && reactionCam.camFrom ? reactionCam.camFrom.pitch : camera.rotation.x], c: player.crouched || !!player.swim?.dive /* #1944: crouched in the water = diving */, dn: playroom.music.danceCode ?? 0, sp: suit.worn, bk: player.riding && !player.riding.bike.isScooter ? Math.atan2(-Math.cos(player.riding.yaw), Math.sin(player.riding.yaw)) : null, sc: player.riding?.bike.isScooter ? Math.atan2(-Math.cos(player.riding.yaw), Math.sin(player.riding.yaw)) : null /* #2229 / #2235: the e-scooter's heading (as bk): the mirror stands the figure on the deck, peers draw the scooter */, jp: jetpack.worn ? (jetpack.k > 0.3 && player.outdoors ? 2 : 1) : 0, am: player.climb ? 3 : player.swing ? 2 : player.flying || player.fling ? 1 : 0, hi: player.riding ? '' : heldCategory(heldItem()), cat: heldCatState(miele, cat), cq: playroom.inside ? playroom.billiards.cueState : null, fb: fishing.wire, ...restState(rest, ghosts.avatarCode, ghosts.me) }) });
// #2017: the avatars' light follows the local light level: the zone a figure stands in (src/avatarlight.js; no light, no extra draw call)
ghosts.light.lights = { hemi, ambient, fill, sun };
// #2039: the outdoor lamp sets (street.js, courtyard.js) with their strength: the bollards are low and small
const avatarLamps = [[world.outdoorLamps?.street, 1], [world.outdoorLamps?.bollards, AVATAR_LIGHT.lamp.bollard]].filter(([l]) => l).map(([l, gain]) => ({ at: l.at, get glow() { return l.glow; }, gain }));
// #3572: the same light on a hedgehog and a worm, with a little left between the lamps
hedgehogs.lamp = digging.lamp = (x, y, z) => (player.outdoors ? Math.max(HEDGEHOGS.nightFloor * (1 - day.daylight), lampLight(avatarLamps, x, lampHeight(y), z)) : 0);
ghosts.light.env = () => ({ day: day.daylight, overcast: weather.overcast });
ghosts.light.zone = (x, y, z) => {
  const p = world.playroom;
  if (p?.inside && p.contains(x, z)) return { kind: 'playroom', lit: Math.min(1, playroom.lit / PLAYROOM.lit) };
  if (world.core?.contains(x, z, y + 0.05)) return { kind: 'core' };
  if (y < GARAGE.floor + 1.5 && world.garage?.inside(x, z)) return { kind: 'garage' };
  const unit = world.unitAt?.(x, z, y), { x: W, z: D } = world.size;
  if (unit || (x > 0 && x < W && z > 0 && z < D && y < UNIT_TOP - 0.3)) {
    const lv = unit ? unit.levelAt(y) : y > LEVELS[0].floor + 1.6 ? 1 : 0, room = unit ? null : world.roomAt(lv, x, z);
    return { kind: 'room', lit: unit ? 0.5 : room && lights.roomLit(lv, room) ? 1 : 0 };
  }
  return { kind: 'outdoors', shade: (world.roofs?.above(x, z, y + 0.3) ?? Infinity) < y + 6, // under a roof / canopy / deck: no direct sun
    lamp: lampLight(avatarLamps, x, y, z) }; // #2039: the lit street lamps / courtyard bollards nearby
};
football=new Football({site:world.football,camera,ghosts,life,
  canPlay:()=>overlay.hidden&&!reading&&!heldItem()&&!rest.active&&!player.riding&&!player.flying&&!player.climb&&!player.swing&&Math.abs(player.pos.y-world.football.ground(player.pos.x,player.pos.z))<FOOTBALL.playHeightSlack,
  spectating:()=>rest.active&&rest.target?.id?.startsWith('football-bench-'),onRecord:recordFootball,say:t=>badge(t,false)});

const picnicSync=new PicnicClient({picnic:roofPicnic,ghosts,rest,say:t=>badge(t,false),stand:standUp,
  enterSeat:i=>sitAt(roofPicnic.seat,roofPicnic.seat.spots[i],{x:player.pos.x,z:player.pos.z,y:player.pos.y,yaw:camera.rotation.y})});
sharedFish=new SharedFish({fishing,ghosts,persist:()=>{saveStats();if(!savePlayerWorld())return false;try{saveCurrentResume({world:keepWorld()});}catch{/* canonical playerWorld already contains the ownership intent */}return true;},removeItem:f=>{const i=holdables.indexOf(f);if(i>=0)holdables.splice(i,1);},say:t=>badge(t,false)});
for(const f of fishing.fish)sharedFish.attach(f);
const combat = new Combat({ ghosts, camera, scene, weapon: weaponKey, feet: () => player.pos, jetpack, basket: ball, sfx, darts: toys.darts, sparkles: toys.sparkles, arrows, life, fruit, fish, chicken, fries, beer, beerCans,
  onHit: () => bump('pvpHits'), onHurt: () => penalize('pvpHurt'),
  onDie: (m, by) => { // only the place changes (#665), in the dark after the scene (#3476)
    binoculars.setZoom(false); if (fall.active) return;
    const cause = { from: by?.root?.position, html: 'Slut på liv …<small>du vaknar på en säker plats utomhus</small>', sound: () => {}, wake: () => goToStart(() => respawnOutdoors(player)), onWake: () => badge('💀 Du lever igen', false) };
    fall.pending = null; fall.hurt(0, true, cause);
  } });
// #1007: terminal IDs come from actual Glass/Contents consumption, never pouring or restore.
combat.hookBeer({ beerCans: balloon.beers }); // #1770: a balloon beer drunk up gives its life portion like a shelf beer
for (const thing of things) if (thing.kind === 'glass') thing.onConsume = (_, id) => { combat.consume(id).catch(() => {}); };
// Fall owns injury/death timing; Combat owns the same authoritative or offline health as shots.
// #1947: a shark that reaches a swimmer bites. That is a death like a fatal fall: the same cover (red, black, awake on a checked outdoor
// spot through respawnOutdoors) and the same life request (the room's, or the offline holder's: every life gone, full again).
const sharkHunt = riverFish && new SharkHunt({ shark: riverFish.shark, player, test: params0.get('shark') === 'attack', // (`&shark=attack`: an attack seconds into every swim)
  onWarn: () => badge('🦈 En haj! Simma i land!', false),
  onGone: () => badge('Hajen gav upp – du klarade dig', false),
  onBite: (at) => {
    if (fall.active) return;
    sfx.splash(new THREE.Vector3(at.x, at.y, at.z));
    fall.hurt(0, true, { html: 'Hajen bet dig …<small>du vaknar på en säker plats utomhus</small>', sound: () => sfx.chew(null, 1.6),
      onWake: () => badge('🦈 Hajen tog dig – du lever igen', false) });
    combat.fall(FALL.maxReport, FALL.maxReport).catch(() => {});
  } });
if (harpoon) harpoon.sharkHunt = sharkHunt; // #1953: the attacking shark can be harpooned
// #1949: a diver's air (src/diveair.js). Out of air = a death like the shark's bite: the same cover, wake and life request.
// (`&air=<s>`: that many seconds of still air instead of SWIM.air.seconds, for checks.)
const diveAir = new DiveAir({ player, camera, el: document.getElementById('air'), seconds: Number(params0.get('air')) || 0,
  onDrown: () => {
    if (fall.active) return;
    fall.hurt(0, true, { html: 'Luften tog slut …<small>du vaknar på en säker plats utomhus</small>', sound: () => sfx.drown(),
      onWake: () => badge('🫧 Luften tog slut – du lever igen', false) });
    combat.fall(FALL.maxReport, FALL.maxReport).catch(() => {});
  } });
// #3474: ridden into a wall (src/ridecrash.js): thrown off, down in the own slow motion and third person, a few seconds on the ground, up again.
const calmMotion = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)');
ghosts.onImpact = (impact) => {
  if (death.scene || fall.active) return;
  if (impact.dead) combat.deaths++;
  if (crash.active) { crash.dead ||= impact.dead; return; }
  player.landCrash(impact.driver ? impact.yaw : impact.yaw + Math.PI, 0, impact);
};
player.onCrash = ({ from, lie, yaw, impact }) => {
  const p = player.pos, open = (x, z) => player.bikeClear(new THREE.Vector3(x, p.y, z), 0.2);
  stopReactionCam(false);
  const clock = new CrashClock({ calm: !!calmMotion?.matches }), at = crashView(p.x, p.z, yaw, open);
  Object.assign(crash, { active: true, clock, dead: null, yaw: yaw - Math.PI / 2, lie, view: at, start: { pos: camera.position.clone(), yaw: camera.rotation.y, pitch: camera.rotation.x } });
  const mine = ghosts.selfGhost(); mine.crash({ from: from.toArray(), to: p.toArray(), yaw: crash.yaw, lie, clock }); crash.ghost = mine;
  sfx.landing(1); sfx.ouch(); player.keys.clear(); player.crashFree = performance.now() + 1e9;
  crash.reason = impact ? (impact.driver ? 'Du körde på en annan spelare' : 'Du blev påkörd') : 'Du körde in i en vägg';
  if (impact) {
    crash.dead = impact.dead; // the room sent life first, no second fall charge
    if (!impact.dead) badge(crash.reason + ' och förlorade ett liv', false);
  } else combat.crash().catch(() => null).then((r) => {
    if (crash.clock !== clock || crash.dead !== null) return;
    crash.dead = !!r?.dead;
    if (r && !r.dead) badge(crash.reason + ' och förlorade ett liv', false);
  });
};
function crashStep(dt) {
  const c = crash, V = RIDE_CRASH.view, p = player.pos;
  player.keys.clear(); player.jumpPress = false;
  c.clock.update(dt, c.dead ?? c.clock.real < 8); // (down until the room has answered, at most 8 s)
  if (c.dead && c.clock.lying) { // the last life: the turn round the body that lies there (#3476), black, awake outdoors
    crash.active = false; player.crashFree = performance.now() + RIDE_CRASH.rest * 1000;
    fall.hurt(0, true, { lie: c.lie, yaw: c.yaw, html: c.reason + ' …<small>du vaknar på en säker plats utomhus</small>', onWake: () => badge('Du lever igen', false) });
    return;
  }
  const back = c.clock.calm ? (c.clock.up > RIDE_CRASH.rise - 0.05 ? 1 : 0) : smoothStep((c.clock.up - (RIDE_CRASH.rise - V.out)) / V.out), into = c.clock.calm ? 1 : smoothStep(c.clock.real / V.ease);
  const x = c.view.x, z = c.view.z, y = p.y + V.up, look = Math.atan2(-(p.x - x), -(p.z - z)), pitch = Math.atan2(V.look - V.up, Math.hypot(p.x - x, p.z - z));
  const mix = (k, a, b) => a + (b - a) * k, turn = (k, a, b) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * k, s = c.start, eye = p.y + PLAYER.eye;
  camera.position.set(mix(back, mix(into, s.pos.x, x), p.x), mix(back, mix(into, s.pos.y, y), eye), mix(back, mix(into, s.pos.z, z), p.z));
  camera.rotation.set(mix(back, mix(into, s.pitch, pitch), 0), turn(back, turn(into, s.yaw, look), c.yaw), 0, 'YXZ');
  player.eyeY = eye;
  if (c.clock.done) { endCrash(); camera.position.set(p.x, eye, p.z); camera.rotation.set(0, c.yaw, 0, 'YXZ'); }
}
function endCrash() {
  crash.active = false; player.crashFree = performance.now() + RIDE_CRASH.rest * 1000;
  if (crash.ghost) { crash.ghost.knock = null; crash.ghost.avatar.object.position.set(0, 0, 0); }
}
// #3476: dead: the figure falls where it stands, the camera goes one turn round it, black, and awake at the start (fall.js wake). Not in the water.
const deathCamAt = new THREE.Vector3();
fall.onDeath = (cause) => {
  if (player.swim) return 0;
  const p = player.pos, lying = Number.isFinite(cause?.lie), view = camera.rotation.y;
  const open = (x, z) => player.bikeClear(deathCamAt.set(x, ground, z), 0.2), eye = { x: camera.position.x, y: camera.position.y, z: camera.position.z, yaw: view, pitch: camera.rotation.x };
  stopReactionCam(false); slideRide.cancel(false); if (rest.active) standUp();
  Object.assign(player, { climb: null, swing: null, fling: null, fall: null, flying: false, vy: 0 }); player.jv.x = player.jv.z = 0; player.keys.clear();
  const floor = player.groundAt(p.x, p.z, p.y), ground = Number.isFinite(floor) ? floor : p.y;
  // away from the shooter, else the way we look
  const f = cause?.from, away = f && Math.hypot(p.x - f.x, p.z - f.z) > 0.2 ? Math.atan2(f.z - p.z, p.x - f.x) : view + Math.PI / 2;
  const lie = lying ? cause.lie : fallHeading(p.x, p.z, away, open), roof = (x, y, z) => (player.ceilingAt(x, z, ground) ?? Infinity) > y + 0.15;
  const scene = new DeathScene({ at: p, ground, lie, eye, lying, calm: !!calmMotion?.matches, open: (x, y, z) => roof(x, y, z) && open(x, z) });
  Object.assign(death, { scene, lie, yaw: lying ? cause.yaw : view, ghost: ghosts.selfGhost() });
  if (!lying) death.ghost.die({ yaw: death.yaw, lie, scene });
  return scene.lead;
};
function deathStep(dt) {
  const s = death.scene; if (!s) return;
  player.keys.clear(); player.jumpPress = false;
  const c = s.update(dt).cam; player.pos.y = s.y;
  camera.position.set(c.x, c.y, c.z); camera.rotation.set(c.pitch, c.yaw, 0, 'YXZ');
}
{ const wake = fall.wake; fall.wake = function () { // (in the dark: the figure is itself again before the start is seen)
  if (death.ghost) { death.ghost.knock = null; death.ghost.avatar.object.position.set(0, 0, 0); }
  death.scene = death.ghost = null; wake.call(this);
}; }
fall.onDamage = async (drop, gap) => {
  try { fall.resolve(await combat.fall(drop, gap)); }
  catch (error) { console.error('Fall damage failed', error); fall.resolve(null); }
};
// #1773: footprints in the snow (src/footprints.js): us, the other players (from their synced positions) and the outdoor cats out on a
// snow day; the room's recent paths come with the welcome (cloudflare/trails.js). &nofootprints disables them.
const footprints = params0.has('nofootprints') ? null : new Footprints({ scene, lowMemory, snowY: (x, y, z) => {
  if (x > 0 && x < world.size.x && z > 0 && z < world.size.z) return null; // our flat
  const g = parkGround(x, z);
  if (!Number.isFinite(g) || Math.abs(y - g) > 0.45) return null; // in the air, up on a roof / a deck / a bridge, down in the garage
  if (onRoad(x, z, 0.2) || world.core?.covers(x, z) || world.unitAt?.(x, z, y)) return null; // a ploughed road, a stairwell, a visited flat
  const r = riverAt(x, z);
  if (r.distance < r.width / 2 + 1 && g < waterYAt(x, z, r) + 0.05) return null; // the river
  if ((world.roofs?.above(x, z, g + 0.2) ?? Infinity) < g + 9) return null; // under a roof, a canopy or a balcony
  return g;
} });
if (footprints) {
  { const w = ghosts.onWelcome; ghosts.onWelcome = (m) => { w?.(m); footprints.welcome(m.trails); }; } // (after combat's own)
  const fpCatAt = (c, t) => c.scheduled(t); // (the loop; an outing at a rest stop is drawn live only)
  footprints.catHistory = (t0, t1) => { // the cats' outings of the last FOOTPRINTS.life s, from their clock-driven loops (per outing a path)
    const out = [], skew = footprints.skew;
    for (const c of outdoorCats?.cats ?? []) {
      let path = null;
      for (let t = t0; t <= t1; t += 1) {
        if (!outdoorCats.snowOut(c, t - skew)) { path = null; continue; }
        const s = fpCatAt(c, t - skew);
        if (!path) out.push(path = []);
        path.push({ x: s.x, y: parkGround(s.x, s.z), z: s.z, t });
      }
    }
    return out;
  };
  const list = [];
  footprints.sources = () => {
    list.length = 0;
    const p = player.pos;
    list.push({ key: 'me', kind: SHOE, x: p.x, y: p.y, z: p.z, ok: !player.riding && !car.occupied && !rest.active && !player.flying });
    for (const g of ghosts.others.values()) { const f = g.feet; list.push({ key: `g${g.id}`, kind: SHOE, x: f.x, y: f.y, z: f.z, ok: g.snaps.length > 0 && g.bikeWire === null && g.jp !== 2 && !g.pose }); }
    for (const c of outdoorCats?.cats ?? []) {
      if (c.st === 'bound') { const o = cat.object.position; if (cat.visible && cat.outdoor && !cat.held) list.push({ key: `c${c.name}`, kind: PAW, x: o.x, y: o.y, z: o.z, ok: true }); continue; }
      if (c.st !== 'away' && outdoorCats.isOut(c)) list.push({ key: `c${c.name}`, kind: PAW, x: c.x, y: parkGround(c.x, c.z), z: c.z, ok: true });
    }
    return list;
  };
}
// each weapon's use is one shot message (hit or miss) for the others in the fight; the room decides a hit. Things that fly
// on an arc send where they started and their velocity (a dart: the last one of the blasters' pool; the ball)
const flight = (from, v) => ({ o: from.clone(), d: v.clone().normalize(), s: v.length() });
const shotOf = { nerf: () => { const L = toys.darts.list, d = L[(toys.darts.next - 1) % L.length]; return flight(d.from, d.v); },
  ball: () => (ball.flying ? flight(ball.shotFrom, ball.v) : null) };
for (const [key, items] of [['saber', [saber]], ['nerf', toys.blasters], ['wand', toys.wands], ['ball', [ball]]]) {
  for (const it of items) { const use = it.onUse; it.onUse = function (...a) { const was = weaponKey(), r = use.apply(this, a); if (was === key) { combat.fire(key, shotOf[key]?.() ?? null, true); if (key === 'saber') ghosts.swingSelf(); } return r; }; } // (the ball has left the hand by then)
}
if (bow) bow.onShot = (o, v) => combat.fire('bow', flight(o, v), true); // (#690: an arrow on its arc)
if (rifle) { const shot = rifle.onShot; rifle.onShot = () => { shot?.(); combat.fire('rifle'); }; }
{ const web = suit.onShot; suit.onShot = () => { web?.(); combat.fire('web'); }; }
// greeting other players (#673): our line at the bottom (greet.js), one small message; the greeted and everyone else see
// our avatar wave, with the line in a bubble over it. Points: SCORE.first.greets per player, once a session.
const conversation = new Conversation({
  net: { ready: () => ghosts.connected, id: () => ghosts.me, send: m => { if (!ghosts.connected) return false; ghosts.lastMove = performance.now(); ghosts.outbox.push(m); ghosts.trimOutbox(); ghosts.sendShot(); return true; } },
  peer: id => { const g = ghosts.others.get(id); return g && { position: g.root.position.toArray(), armed: !!g.h }; }, position: () => ghosts.state().p,
  child: id => { const look = id === ghosts.me ? ghosts.myLook : ghosts.others.get(id)?.avatar?.look; return !!look && isChildLook(look); }, // #3472
  allowed: id => { const g = ghosts.others.get(id), reach = rest.active ? REST.reach[rest.spot.kind === 'lie' ? 'lie' : 'sit'] : HOLD.reach; return !weaponKey() && focused?.ghost === g && !!focusPoint && camera.position.distanceTo(focusPoint) <= reach + .01 && !behindWall(focusPoint); },
  notice: text => badge(text, false),
  onLine: (m, line) => { if (m.i === ghosts.me) greet.sayMine(line); else { const g = ghosts.others.get(m.i); if (g && !behindWall(g.head)) greet.say({ head: g.head, s: 1 }, line, { pitch: 1.1, rate: 1.05, voice: 1 }, undefined, g.avatar); } }
});
ghosts.conversation = conversation;
{ const welcome = ghosts.onWelcome; ghosts.onWelcome = m => { welcome?.(m); conversation.welcome(m.conversation); }; }
ghosts.onConversation = m => conversation.receive(m);
const greetedPlayers = new Set();
// #1405: the player picks greet / hug / (Sarah↔Olof) kiss from the choice menu (Ghosts.choices); nothing is upgraded automatically.
function greetPlayer(g, kind = 'greet') {
  if (weaponKey()) return; // guard the current hand, including calls with an old target (#872)
  const line = ghosts.greet(g, kind);
  if (!line) return;
  if (kind !== 'greet') return; // a hug/kiss: effects (and the kiss's reward) follow the room's accepted event, never optimistic; no greeting points
  greet.sayMine(line);
  if (!greetedPlayers.has(g.name)) { greetedPlayers.add(g.name); bump('greets', 1, `player:${g.name}`); }
}
ghosts.onChoose = (g, kind) => greetPlayer(g, kind);
ghosts.onHug = (m, a, b) => { // an accepted hug (#1405): the hugger's line, as their bubble (ours at the bottom); no points
  const line = HUG.line.replace('{n}', b.name || 'Anonym');
  if (m.i === ghosts.me) greet.sayMine(line); else greet.say({ head: a.head, s: 1 }, line, { pitch: 1.1, rate: 1.05, voice: 1 }, undefined, a.avatar);
};
ghosts.onLove = awardLove;
ghosts.onKiss = (m, at) => sfx.kiss(at);
ghosts.onGreet = (m, g, other) => greet.say({ head: g.head, s: 1 }, (m.k === KISS.phrase ? KISS.line : GHOSTS.hello[m.k])?.replace('{n}', other ? other.name : (leaderboard.name || 'Anonym')) ?? 'Hej!', { pitch: 1.1, rate: 1.05, voice: 1 }, undefined, g.avatar);
// someone else comes into / leaves the players' room (#1333, src/joinnotice.js): a short notice at the top, no sound
ghosts.onNotice = (text) => badge(text, false);
// #1774: the game time / date shared with the room (src/timesync.js, cloudflare/roomtime.js); a test URL that sets the date or time keeps its own
const timeSync = new TimeSync({ day, net: { ready: () => ghosts.connected, send: (m) => ghosts.time(m), id: () => ghosts.me }, notice: (text) => badge(text, false), disabled: ['time', 'month', 'day', 'year', 'freeze', 'newyear', 'notimesync'].some((k) => params0.has(k)), onApply: () => { clockPanel.render(); wallClock.update(day.hour); } });
{ const welcome = ghosts.onWelcome; ghosts.onWelcome = m => { welcome?.(m); timeSync.welcome(); }; } // capability resets on each server connection; preserve sibling welcome hooks
ghosts.onTime = (m, who) => timeSync.receive(m, who);
clockPanel.onChange = (kind) => timeSync.local(kind);
calPanel.onChange = () => timeSync.local();
calPanel.onToday = realNow; // #3471
const bouleSync = new BouleClient(world.boule, ghosts); // #1854: capability/ACK before shared actions
playroom.billiards.net = { ready: () => ghosts.connected, send: (m) => ghosts.pool(m), id: () => ghosts.me, name: id => id===ghosts.me?ghosts.name():ghosts.others.get(id)?.name }; // #1355/#1495: shared table, wall-screen names
ghosts.onPool = (m) => playroom.billiards.onNet(m);
const graffitiSync = new GraffitiSync(graffiti, { ready: () => ghosts.connected, send: (m) => ghosts.graffiti(m), me: () => ghosts.me }); // #1724: the spray paint shared by gossip
ghosts.onGraffiti = (m) => graffitiSync.receive(m);
fishing.peers = () => ghosts.others.values(); // #1753: the others' floats and lines
playroom.billiards.peers = () => ghosts.others.values(); // #1637: the others' cues while they aim at the table
playroom.music.net = { ready: () => ghosts.connected, send: (m) => ghosts.music(m) }; // #1624: the room's shared music
ghosts.onMusic = (m) => playroom.music.sync(m);
playroom.music.peers = () => ghosts.others.values(); // #1667: existing dn poses also light the shared DJ dance-activity button
scooters.tuning.send = (m) => ghosts.scooters(m); ghosts.onScooters = (m) => scooters.tuning.receive(m); // #3473
const vehicleSync = new VehicleSync({ vehicles: [...world.bicycles.map((b) => bicycleVehicle(b, player, THREE.Vector3)), jetpackVehicle(jetpack)], // #3593
  mine: () => ({ bike: player.riding?.bike.id ?? null, pack: jetpack.worn ? 'jetpack' : null }),
  send: (m) => ghosts.vehicles(m), unsend: (id) => ghosts.unsendVehicle(id), others: (i) => ghosts.others.get(i) ?? null,
  ground: (x, z, y, yaw, slot) => { const g = player.groundAt(x, z, y), at = Number.isFinite(g) ? g : y; return { y: at, pitch: slot === 'bike' ? player.bikeSupport(new THREE.Vector3(x, at, z), yaw)?.pitch ?? 0 : 0 }; } });
vehicleSync.onLost = (id) => badge(id === 'jetpack' ? '🚀 En annan spelare hann före till jetpacken' : '🚲 En annan spelare hann före', false);
ghosts.onVehicles = (m) => vehicleSync.receive(m);
{ // #1775: doors the others can see (the flat's and portik's, the stair cores of Hus L / A / B / C, the förråd cages, the garage gate; wardrobe fronts and cupboards stay local)
  const doorSync = window.__doorSync = new DoorSync({ ready: () => ghosts.connected, send: (m) => ghosts.doors(m) });
  const heard = (door, open) => { // a remote swing / sliding door: the same sound as useDoor at its opening (the others make their own)
    const [x, z] = door.opening().center, pos = { x, y: player.pos.y + 1.1, z };
    if (door.kind === 'swing') { if (open) sfx.doorOpen(pos); else sfx.doorClose(pos, 0.5); } else sfx.slide(pos, { dur: 0.45 });
  };
  world.doors.forEach((d, i) => { if (d.kind === 'swing' || d.kind === 'sliding') doorSync.register(`w${i}`, d, { sound: (o) => heard(d, o) }); else if (d.kind === 'cabinet') doorSync.register(`w${i}`, d); });
  for (const [g, c] of [['L', core], ['A', coreA], ['B', coreB], ['C', coreC]]) c.doors.forEach((d, i) => doorSync.register(`${g}${i}`, d));
  garage.targets.filter((t) => t.kind === 'cabinet' && t.door).forEach((t, i) => doorSync.register(`g${i}`, t));
  if (garage.door) doorSync.register('q0', garage.door, { isOpen: () => garage.door.target > 0 });
  doorSync.onRemote = (by, at) => { const g = ghosts.others.get(by); if (g && at) g.startReach([at[0], g.root.position.y + REACH.handle, at[2]]); }; // #2161: their figure reaches for the handle
  ghosts.onDoors = (m) => doorSync.receive(m);
}
// #1975 (part of #1964): the weapons and tools one player puts down are seen and can be taken by the others (src/thingshare.js; the
// room: cloudflare/things.js). The ids follow THING_SYNC.max's groups and each list's own order, the same in every client.
const thingShare = window.__thingShare = new ThingShare({ scene, connected: () => ghosts.connected, send: (m) => ghosts.things(m), me: () => ghosts.me ?? '',
  hand: { held: () => heldItem(), drop: () => setHeld(null), stowed: (it) => isStowed(it) }, say: (t) => badge(t, false) });
// #3491: told after the others have fetched the new layout (every REARRANGE.poll ms) and carried it along themselves
rearrange.onCarried = (it) => setTimeout(() => thingShare.again(it), REARRANGE.poll * 1.5);
for (const [g, list] of [['s', [saber]], ['b', toys.blasters], ['w', toys.wands], ['f', [toys.flashlight]], ['a', [bow]], ['h', [harpoon]], ['k', [binoculars]], ['c', elCabinet.cans]])
  list.forEach((it, i) => { if (it) thingShare.register(`${g}${i}`, it); });
// #1976: the book, the TV remote and the loose things of the rooms (ornaments, photos, potted plants, the rifle, bottles, glasses) by
// their index in `things`
thingShare.register('p0', book); thingShare.register('e0', remote);
// (#1976, contents) the bottles carry nothing (they pour without end) and the glasses their drink and whether they were drunk from:
// what is in a glass follows it to whoever takes it. Beer travels as an amount only (its source ledger, #1007, stays local).
const glassShare = { save: (g, was) => (g.contents.pouring ? was : drinkData(g.contents.a, g.used)),
  load: (g, d) => { const r = readDrink(d); g.contents.clear(); g.contents.a = r.a; g.used = r.used; g.show(); } };
things.forEach((it, i) => { if (it.constructor.name === 'Glass') thingShare.register(`t${i}`, it, glassShare); else thingShare.register(`t${i}`, it); });
// the coffee cups (cups.js: a pool, each player's cups wear random patterns): a cup another player holds is out of our pool until it
// comes back; where one stands it carries its pattern, drink, heat and dirt; back in the cabinet it is just a clean cup again
const cupShare = {
  mode: (c) => (c.held || c.state === 'held' ? 'held' : c.state === 'placed' || c.state === 'dishwasher' ? 'world' : 'home'),
  away: (c) => { c.shatter(); c.sharedAway = true; },
  lie: (c) => { c.sharedAway = false; delete c.placed; c.state = 'placed'; c.slot = null; c.placedAt = performance.now(); },
  home: (c) => { c.sharedAway = false; },
  plainHome: () => true,
  save: (c, was) => (c.contents.pouring ? was : cupData(c.contents.a, c.dirty, c.heat, c.design)),
  load: (c, d) => { const r = readCup(d, CUPS.designs); if (r.design) c.setDesign(r.design); c.contents.clear(); c.contents.a = r.a; c.heat = r.heat; c.coffeeWas = r.a.coffee ?? 0; c.milkWas = r.a.milk ?? 0; c.dirty = r.used; c.show(); },
};
cups.cups.forEach((c, i) => thingShare.register(`u${i}`, c, cupShare));
// the fruit in the bowl (fruit.js; no Holdable): a piece carries its bites (where they were taken), and eaten up it is gone for all
const fruitShare = {
  mode: (f) => (f.held ? 'held' : f.state === 'placed' ? 'world' : 'home'),
  goHome: (f) => { f.held = false; f.home(); },
  lie: (f) => { delete f.placed; f.state = 'placed'; },
  save: (f) => f.shareData(),
  load: (f, d) => f.loadShare(d),
};
fruit.fruit.forEach((f, i) => thingShare.register(`q${i}`, f, fruitShare));
// the coffee jug: on the machine's plate its level is the machine's own (each player brews their own); standing anywhere else it
// carries how much coffee is in it (in tenths, so pouring a cup is one message)
thingShare.register('j0', cups.jug, { plainHome: () => true,
  save: (j) => (j.fill > 0.05 ? JSON.stringify({ f: Math.round(j.fill * 10) / 10 }) : null),
  load: (j, d) => { if (!d) return; try { const f = JSON.parse(d)?.f; if (Number.isFinite(f)) j.mocca.setFill(Math.max(0, Math.min(1, f))); } catch { /* malformed: the level stays */ } } });
// the frying pan: where it stands (on the hob or not) and whether it needs washing up; the food in it is not shared yet
if (pan) thingShare.register('n0', pan, { lie: (p) => { p.onHob = !!p.hob && p.model.getWorldPosition(new THREE.Vector3()).distanceTo(p.hob.zone) < 0.05; },
  save: (p) => (p.dirty ? '{"u":1}' : null), load: (p, d) => p.setDirty(d === '{"u":1}') });
// #1980, the fish fingers (fishfingers.js: made on demand out of the carton, so registered as they appear: ours through `onNew`, the
// others' through `resolve`). One out of the carton by somebody else's doing counts down our carton too and is skipped when we take
// one; eaten it is gone (not back in the carton); lying anywhere (the pan, the fryer and the oven tray too) it carries its bites and
// how far it is cooked (in eighths of the frying time, so a frying stick is a handful of messages).
const fishShare = {
  mode: (f) => { f.wasOut = f.state !== 'box'; if (f.state === 'held') { f.usedUp = f.sharedOut = false; return 'held'; } return f.state === 'box' ? 'home' : 'world'; }, // (`wasOut`: out of OUR carton already, as of the last look)
  goHome: (f) => f.hide(),
  out: (f) => { if (!f.sharedOut) { f.sharedOut = true; if (!f.wasOut) fish.left = Math.max(0, fish.left - 1); } }, // (one we had taken out ourselves is already counted)
  away: (f) => fishShare.out(f),
  lie: (f) => { fishShare.out(f); delete f.placed; f.state = 'placed'; },
  home: (f, used) => { if (f.sharedOut && !used) fish.left = Math.min(FISH.n, fish.left + 1); f.sharedOut = false; f.model.visible = false; }, // (in the carton, or eaten: not seen)
  usedUp: (f) => !!f.usedUp,
  plainHome: () => true,
  save: (f) => (f.state === 'box' ? null : JSON.stringify({ b: f.bites, c: Math.round(f.cook / FISH.fry.seconds * 8) / 8 })),
  load: (f, d) => { let o = null; try { o = JSON.parse(d); } catch { /* malformed: raw and whole */ }
    f.setBites(Number.isInteger(o?.b) ? Math.max(0, Math.min(FISH.bites - 1, o.b)) : 0); f.cook = Number.isFinite(o?.c) ? Math.max(0, Math.min(4, o.c)) * FISH.fry.seconds : 0; f.paint(); },
};
const shareFish = (f) => thingShare.register(`x${fish.fingers.indexOf(f)}`, f, fishShare);
if (fish) { fish.fingers.forEach(shareFish); fish.onNew = shareFish; }
thingShare.resolvers.push((id) => { if (!fish) return null; const g = /^x(\d+)$/.exec(id); if (!g || +g[1] >= THING_SYNC.max.x) return null;
  while (fish.fingers.length <= +g[1]) { const f = new FishFinger(fish); fish.fingers.push(f); shareFish(f); }
  return thingShare.items.get(id) ?? null; });
// #1980, the fries: the bag carries how many portions are left; a bunch taken out of the basket (made on demand, as the fish
// fingers) carries how many fries are left of it and how far they are cooked; eaten or cleared away it is gone. The heap in the
// basket / on the oven tray is each player's own.
if (fries) {
  thingShare.register('g0', fries.bag, { save: (b) => (b.left < FRIES.portions ? JSON.stringify({ l: b.left }) : null),
    load: (b, d) => { let l = FRIES.portions; try { const v = JSON.parse(d)?.l; if (Number.isInteger(v)) l = Math.max(0, Math.min(FRIES.portions, v)); } catch { /* malformed / none: a full bag */ } b.left = l; b.shape(); } });
  const bunchShare = {
    mode: (b) => { if (b.state === 'held') { b.sharedOut = false; return 'held'; } return b.state === 'pool' ? 'home' : 'world'; },
    goHome: (b) => b.hide(),
    away: (b) => { b.sharedOut = true; },
    lie: (b) => { b.sharedOut = true; delete b.placed; b.state = 'placed'; },
    home: (b) => { b.sharedOut = false; b.model.visible = false; },
    usedUp: () => true, plainHome: () => true, // (a bunch never goes back in the basket: out of play is eaten or cleared away)
    save: (b) => (b.state === 'pool' ? null : JSON.stringify({ n: b.n, c: Math.round(b.cook / FRIES.golden * 8) / 8 })),
    load: (b, d) => { let o = null; try { o = JSON.parse(d); } catch { /* malformed: a full raw bunch */ }
      b.shareLoad(Number.isInteger(o?.n) ? Math.max(1, Math.min(FRIES.bunch, o.n)) : FRIES.bunch, Number.isFinite(o?.c) ? Math.max(0, Math.min(6, o.c)) * FRIES.golden : 0); },
  };
  const shareBunch = (b) => thingShare.register(`y${fries.bunches.indexOf(b)}`, b, bunchShare);
  fries.bunches.forEach(shareBunch); fries.onNew = shareBunch;
  thingShare.resolvers.push((id) => { const g = /^y(\d+)$/.exec(id); if (!g || +g[1] >= THING_SYNC.max.y) return null;
    while (fries.bunches.length <= +g[1]) { const b = new FriesBunch(fries); fries.bunches.push(b); shareBunch(b); }
    return thingShare.items.get(id) ?? null; });
}
// #1980, the whole chicken (chicken.js): where it lies (a table, the grill, the oven tray: all `world` to the room), how far it
// is cooked and which pieces are gone. It cooks only for the player whose grill / oven it is on; the others see it lying there,
// coloured as cooked. A piece broken off is in its eater's hand only. Nothing is rewarded or reported for a bird somebody else cooked.
if (chicken) thingShare.register('i0', chicken, {
  goHome: (c) => { if (heldItem()?.isChickenPiece && heldItem().bird === c) heldItem().putBack(); c.goHome({ silent: true }); },
  lie: (c) => { c.inPan = c.inGrill = c.inOven = false; c.plate.visible = true; c.retarget(); },
  save: (c) => c.shareData(), load: (c, d) => c.shareLoad(d) });
// #1980, the popcorn tubs (popcorn.js: a fixed pool; home = back in the stack, hidden): a tub carries how much popcorn is left
popcornTubs.forEach((t, i) => thingShare.register(`m${i}`, t, { plainHome: () => true,
  lie: (x) => { x.away = false; }, home: (x) => { x.model.visible = false; },
  save: (x) => (x.bites > 0 ? JSON.stringify({ b: x.bites }) : null),
  load: (x, d) => { let b = 0; try { const v = JSON.parse(d)?.b; if (Number.isInteger(v)) b = Math.max(0, Math.min(POPCORN.tub.bites, v)); } catch { /* none / malformed: an empty tub */ } x.bites = b; x.nibble = 0; x.show(); } }));
// the pots on the window boards: at home they are part of the merged sill meshes, so anywhere else their own model must show
sillPots.forEach((it, i) => thingShare.register(`l${i}`, it, { away: (p) => p.setAway(true), lie: (p) => p.setAway(true) }));
// the basketball: in the air it is still its thrower's; it lies where it came to rest (the room allows that far from the thrower)
thingShare.register('o0', ball, { mode: (b, usual) => (b.flying ? 'held' : usual), lie: (b) => { b.flying = false; b.returning = false; b.v?.set(0, 0, 0); } });
// #1982, the billiard cues (playroomcues.js; `d<i>` = the cue's index): home = a slot of the rack. Its own slot is plain 'home'; in
// another slot it is 'put' there carrying the slot's number, so everybody has it in the same slot. Lying anywhere it is an ordinary
// put-down thing. The rack never fetches back a cue another player holds or left outside the playroom (`away`).
billiardCues.forEach((c, i) => thingShare.register(`d${i}`, c, {
  goHome: (x) => { if (!x.rack.settle(x)) x.goHome(); },
  away: (x) => x.leaveRack(), lie: (x) => x.rack.laid(x),
  save: (x) => (x.inRack && x.slotIndex !== null && x.slotIndex !== x.cueIndex ? String(x.slotIndex) : null),
  load: (x, d) => { const n = d === null ? NaN : Number(d); if (Number.isInteger(n) && n >= 0 && n < x.rack.slots.length) x.rack.settle(x, n); } }));
playroom.cueRack.away = (c) => { if (!thingShare.live) return false; const s = thingShare.ledger.get(`d${c.cueIndex}`), me = ghosts.me ?? '';
  return thingShare.mode(c) === 'held' || (s.m === 'held' && s.by !== me) || (s.m === 'world' && s.by !== me && c.placed); };
// the fishing rod: its own "back under the bridge" timer (#1781) is left to whoever put it down
thingShare.register('r0', fishing.rod);
fishing.rodKept = () => { const s = thingShare.ledger.get('r0'); return thingShare.live && s.m === 'world' && s.by !== (ghosts.me ?? ''); };
thingShare.onOther = (by, at) => { const g = ghosts.others.get(by); if (g && at) g.startReach(at); }; // #2161: their figure reaches for the thing
ghosts.onThings = (m) => (m.welcome ? thingShare.welcome(m.welcome) : thingShare.receive(m));
// #1981 (part of #1964): the life simulator's things (food, dishes, laundry, rubbish) are ONE kitchen for the room (src/lifeshare.js;
// the room: cloudflare/life.js). Never in the `&life` developer scenario (it rebuilds the kitchen for itself).
const lifeShare = window.__lifeShare = lifeDev() ? null : new LifeShare({ items: life.items, connected: () => ghosts.connected, send: (m) => ghosts.life(m), me: () => ghosts.me ?? '', say: (t) => badge(t, false) });
if (lifeShare) ghosts.onKitchen = (m) => lifeShare.receive(m); // (not onLife: that is the player's lives, combat.js)
// the home's state that is no instance: programmes (their countdown is each client's own), made beds, watered plants, the milk
const lifeParts = window.__lifeParts = lifeShare ? new LifeParts({ connected: () => ghosts.connected, send: (m) => ghosts.parts(m) }) : null;
if (lifeParts) {
  const prog = (v) => (v?.s ? `${v.s}|${(v.ids ?? []).join()}` : 'idle'), loaded = (p) => ({ save: () => p.save(), load: (v) => { p.load(v); life.dirty = true; } });
  if (life.extras.has('dishwasher')) lifeParts.add('dishwasher', { ...loaded(life.extras.get('dishwasher')), sig: prog });
  if (life.extras.has('laundry')) lifeParts.add('laundry', { ...loaded(life.extras.get('laundry')), sig: (v) => `${prog(v?.washer)}/${prog(v?.dryer)}` });
  for (const k of ['beds', 'watering']) if (life.extras.has(k)) lifeParts.add(k, { ...loaded(life.extras.get(k)), sig: (v) => JSON.stringify([...(v ?? [])].sort()) });
  if (milk) lifeParts.add('milk', { save: () => milk.keepState(), load: (v) => { if (!v || (milk.away && !v.away)) milk.refill(); if (v) milk.loadKeep(v); life.dirty = true; } });
  ghosts.onParts = (m) => lifeParts.receive(m);
}
// #1990: crumbs and dust are the room's too; only the first player in the room makes the dust
const messShare = window.__messShare = lifeShare ? new MessShare({ mess, connected: () => ghosts.connected, send: (m) => ghosts.messy(m), changed: () => { life.dirty = true; } }) : null;
if (messShare) { ghosts.onMess = (m) => messShare.receive(m); mess.quiet = () => ghosts.connected && !ghosts.first; }
// #1976 (the user, 2026-11-15): everybody who helped with a chore gets its points. A goal of the day's chores we complete is told
// to the room and counts for the others' same chore; theirs count for ours (tasks.js `completeGoal(…, by)`: paid only with a goal of
// our own). The room remembers who helped by a random key kept in this player's storage, so help given before leaving is paid at the
// next visit while the room exists (src/choresync.js, cloudflare/chores.js).
const choreKey = (() => { try { let k = helperKey(localStorage.getItem('lunden.helperKey')); if (!k) { k = newHelperKey(); localStorage.setItem('lunden.helperKey', k); } return k; } catch { return newHelperKey(); } })();
tasks.onGoal = (i, g, d) => { ghosts.chores({ t: 'ch', k: 'g', u: choreKey, d, i, g }); };
tasks.onDoneByOthers = (t) => badge(`"${t.title}" blev klart av de andra – inga poäng den här gången`, false);
ghosts.onChores = (m) => {
  if (m.welcome) { // who we are, and what we did today (the room may be a new one)
    ghosts.chores({ t: 'ch', k: 'hi', u: choreKey });
    for (const t of tasks.tasks) if (t.active) for (const g of t.own) ghosts.chores({ t: 'ch', k: 'g', u: choreKey, d: tasks.day, i: t.id, g });
    return;
  }
  const rows = m.k === 'L' && Array.isArray(m.rows) ? m.rows.slice(0, 600).map((r) => (Array.isArray(r) ? cleanGoal(...r) : null)) : m.k === 'g' ? [cleanGoal(m.d, m.i, m.g, 0, m.n)] : [];
  for (const r of rows) {
    if (!r || r.d !== tasks.day) continue;
    if (tasks.completeGoal(r.i, r.g, r.mine ? true : r.name || 'en annan spelare') && !r.mine) badge(`${r.name || 'En annan spelare'} hjälpte till med ett uppdrag`, false);
  }
};
target.sync.net = { ready: () => ghosts.connected, send: m => ghosts.target(m) };
ghosts.onTarget = (m, welcome) => target.sync.receive(m, welcome);
if (riverFish) { // #1752
  riverFish.net = { ready: () => ghosts.connected, send: (m) => ghosts.riverFish(m) };
  ghosts.onRiverFish = (m) => riverFish.sync.receive(m);
}
if (squirrels) { // #1686
  squirrels.net = { on:ghosts.on,notice:t=>badge(t,false),ready: () => ghosts.connected, send: (m) => ghosts.squirrels(m), me: () => ghosts.me ?? '', remotes: () => [...ghosts.others.values()].map((g) => ({ id: g.id, x: g.root.position.x, z: g.root.position.z, yaw: g.root.rotation.y, crouch: g.crouch ?? 0, hi: g.hi, vh: g.vh ?? 0 })) };
  ghosts.onSquirrels = (m) => squirrels.sync.receive(m);
}
if (paddock) { paddock.net = { ready: () => ghosts.connected, send: (m) => ghosts.paddock(m) }; ghosts.onPaddock = (m) => paddock.onNet(m); } // #1644: the ponies and the grass shared with the players near the paddock
cinema.net = { ready: () => ghosts.connected, send: m => ghosts.cinema(m), id: () => ghosts.me };
tvMedia.connect(cinema.net);
computerHub.connect({...cinema.net,screen:m=>ghosts.screen(m),watchers:id=>ghosts.near(p=>computerViewer(id,p))}); // #2241: screen pictures only while someone else is in the computer's room
ghosts.onScreen=m=>computerHub.receiveScreen(m);
ghosts.onCinema = m => m.screen?(computerHub.receive(m)||tvMedia.receive(m)):cinema.receive(m);
ghosts.keepConnected = () => (player.inPlayroom && !!cinema.state?.video)||tvMedia.watching||computerHub.watching||fishing.state !== 'idle'||clockPanel.open||calPanel.open||bouleSync.interest||!!football?.interest||!!sharedFish?.interest||!!picnicSync.interest||!!(heldItem()?.isSquirrelNut&&squirrels?.sync.dropVersion===2); // (#1753: an angler waiting for a bite stands still for minutes; the others keep seeing the float)
// toasting (#1222): "Skåla" with a glass in the hand (right click / 🥂): a clink, the glass raised (things.js), a line and one small
// message; a player near us who holds a glass hears it and toasts back once (flagged, so no ping-pong); Olof answers from his car.
toastHandler.fn = (glass, back = false) => {
  const pool = back ? TOAST.answer : glassesOut(day) ? TOAST.newYear : TOAST.lines;
  const line = pool[Math.floor(Math.random() * pool.length)];
  if (ghosts.connected && !ghosts.toast(TOAST_LINES.indexOf(line), back)) return false; // (too soon after the last: the room allows the same)
  sfx.clink(glass.where());
  greet.sayMine(line);
  const olofHead = olofDriver.greetable(rest.active && rest.target?.car === car) ? olofDriver.fig.head.getWorldPosition(new THREE.Vector3()) : null;
  if (!back && olofHead && olofHead.distanceTo(camera.position) < TOAST.olof) setTimeout(() => { // Olof toasts back (nice-to-have)
    greet.say({ head: olofDriver.fig.head, s: 1 }, TOAST.back.replace('{n}', leaderboard.name || 'Anonym'), { pitch: 0.85, rate: 1, voice: 3 }, undefined, olofDriver.avatar);
    sfx.clink(olofHead);
  }, 900);
  return true;
};
ghosts.onToast = (m, g) => {
  greet.say({ head: g.head, s: 1 }, TOAST_LINES[m.k] ?? 'Skål!', { pitch: 1.1, rate: 1.05, voice: 1 }, undefined, g.avatar);
  sfx.clink(g.head);
  const mine = heldItem();
  if (!m.b && mine instanceof Glass) mine.useAlt(true); // answer once with our own glass
  else if (mine instanceof Glass && mine.toastT <= 0) mine.toastT = 1; // … and raise it for an answered toast too
};
// sounds from other players (#1302): the bicycle bell is a sound event (the room passes it to the players nearby, never echoed);
// their footsteps and jetpack roar are derived here from their state (ghosts.js soundTick), all through sfx.playAt (fade, direction, voice cap)
sfx.onMouth = (kind) => { ghosts.sound(kind); }; // #2160: our sip / bite goes to the room (others see the arm go to the mouth); their toast / sip / bite is posed in ghosts.js
ghosts.onPlayerSound = (m, g) => { if (m.k === 'bell') sfx.playAt(g.head, 'bell'); };
ghosts.onStep = (g) => sfx.playAt(g.feet, 'step', 1, stepProfile(g.feet));
ghosts.onJet = (g) => sfx.playAt(g.head, 'jet');
const bellBtn = document.getElementById('bell-btn');
// #1637: the charged billiard stroke's power meter (desktop and touch), only while charging
const cuePowerEl = document.getElementById('cue-power'), cuePowerBar = cuePowerEl.querySelector('i'), cuePowerText = cuePowerEl.querySelector('b');
let cuePowerShown = -1;
function updateCuePower() {
  const w = playroom.inside && !reading ? playroom.billiards.chargePower : null, pct = w === null ? -1 : Math.round(w * 100);
  if (pct === cuePowerShown) return;
  cuePowerShown = pct; cuePowerEl.hidden = pct < 0;
  if (pct >= 0) { cuePowerBar.style.width = `${pct}%`; cuePowerText.textContent = `${pct} %`; }
}
// #1636: everybody in the disco room gets a dance button / the G key while the music plays (no aiming at the booth or speaker)
const danceBtn = document.getElementById('dance-btn');
let danceShown = '';
function updateDanceButton() {
  const show = playroom.inside && playroom.music.canDance && !reading && !measure.active && !isAvatarCustomizerOpen();
  const code = playroom.music.danceCode, key = show ? (code === 2 ? 'Sluta dansa' : code === 1 ? 'Gangnam Style' : 'Dansa floss') : ''; // #1757: the next step of floss → Gangnam → stop
  if (key !== danceShown) { danceShown = key; danceBtn.hidden = !show; if (show) { danceBtn.innerHTML = `${key}<kbd>G</kbd>`; danceBtn.title = code === 1 ? 'Byt till Gangnam Style' : key; } }
}
const toggleDance = () => { if (!reading && playroom.inside) playroom.music.cycleDance(); updateDanceButton(); };
danceBtn.addEventListener('click', toggleDance);
// #1639: cry / laugh / scream in the BIO (the clubhouse's film room, seated or standing): three buttons (touch) / keys Y U I; our
// mirror image plays it and the others in range see it (ghosts.react, a one-shot 'rx' message).
const reactBtns = [...document.querySelectorAll('.react-btn[data-react]')];
const bioHere = () => playroom.inside && camera.position.x < PLAYROOM.x - PLAYROOM.clubhouse.side - PLAYROOM.clubhouse.wall / 2 && camera.position.z < PLAYROOM.z + PLAYROOM.clubhouse.front - PLAYROOM.clubhouse.wall / 2;
const reactToggle = document.getElementById('react-toggle');
// #1683: on touch the three pills stay folded behind one "Känslor" button (they covered the view on a phone); a tap on a
// reaction or on the button folds them again. Keys and the desktop buttons are unchanged (the toggle is touch-only).
let reactShown = false, reactOpen = false, reactFold = 0;
function applyReactButtons() {
  clearTimeout(reactFold); if (reactOpen) reactFold = setTimeout(() => { reactOpen = false; applyReactButtons(); }, 6000); // folds itself again
  const touch = document.body.classList.contains('touch');
  reactToggle.hidden = !(reactShown && touch);
  reactToggle.setAttribute('aria-expanded', String(reactOpen && touch));
  for (const b of reactBtns) b.hidden = !reactShown || (touch && !reactOpen);
}
function updateReactBar() {
  const show = bioHere() && !reading && !measure.active && !isAvatarCustomizerOpen() && !cinema.open && !computerHub.open && !tvMedia.open && !drawing.active && !rearrange.enabled;
  if (show !== reactShown) { reactShown = show; reactOpen = false; applyReactButtons(); }
}
reactToggle.addEventListener('click', () => { reactOpen = !reactOpen; applyReactButtons(); });
const doReact = (k) => { updateReactBar(); const ok = reactShown && ghosts.react(k); if (ok && typeof onSelfReact === 'function') onSelfReact(k); return ok; };
for (const b of reactBtns) b.addEventListener('click', () => { doReact(Number(b.dataset.react)); if (reactOpen) { reactOpen = false; applyReactButtons(); } });
/** Ring the bicycle bell (#1302, B / the 🔔 button while riding): we hear it right away, the players nearby hear it from us. */
function ringBell() {
  if (!player.riding || reading || bellAt > performance.now() - SOUNDS.every * 1000) return false;
  bellAt = performance.now();
  sfx.bell(null);
  ghosts.sound('bell');
  return true;
}
let bellAt = -1e9;
bellBtn.addEventListener('click', ringBell);
greet.mineAvatar = () => ghosts.selfGhost().avatar; // (#1122: your spoken lines move your mirror image's mouth)

function startReactionCam(k) {
  const seated = rest.active;
  const yaw = seated ? (rest.spot?.yaw ?? camera.rotation.y) : camera.rotation.y;
  const basePos = seated && rest.spot ? rest.spot.pos.clone().setY(rest.spot.pos.y - REST.sitEye) : player.pos.clone();
  const targetY = basePos.y + (seated ? 0.95 : 1.35);
  const target = new THREE.Vector3(basePos.x, targetY, basePos.z);
  const fwdX = -Math.sin(yaw), fwdZ = -Math.cos(yaw);
  const rightX = Math.cos(yaw), rightZ = -Math.sin(yaw);
  const dist = 1.3, side = 0.25;
  const camPos = new THREE.Vector3(target.x + fwdX * dist + rightX * side, target.y + 0.06, target.z + fwdZ * dist + rightZ * side);
  const dx = target.x - camPos.x, dy = target.y - camPos.y, dz = target.z - camPos.z;
  const distXZ = Math.hypot(dx, dz);
  const toYaw = Math.atan2(-dx, -dz);
  const toPitch = Math.atan2(dy, distXZ);

  reactionCam = {
    active: true,
    start: performance.now(),
    kind: k,
    camFrom: { pos: camera.position.clone(), yaw: camera.rotation.y, pitch: camera.rotation.x },
    camTo: { pos: camPos, yaw: toYaw, pitch: toPitch },
  };
  armEl.hidden = true;
  const dotEl = document.getElementById('dot');
  if (dotEl) dotEl.hidden = true;
}

function stopReactionCam(restore = true) {
  if (!reactionCam.active) return;
  const from = reactionCam.camFrom;
  reactionCam.active = false;
  ghosts.showSelf(false);
  armEl.hidden = locked || !statsFreed || statsOpen;
  const dotEl = document.getElementById('dot');
  if (dotEl) dotEl.hidden = false;
  if (restore && from) {
    camera.position.copy(from.pos);
    camera.rotation.y = from.yaw;
    camera.rotation.x = from.pitch;
  }
}

// #2229: the e-scooter's frame: the speed display, the statistics (metres, jumps, top speed), the local slow motion of a big jump and its
// chase camera. Only the own physics dt is scaled (scootermotion.js slowMoStep); the network, the world and other players keep their time.
const scooterSlow = { ...newSlowMo(), scale: 1 }, scooterJump = newJump(), scooterCamAt = {}, scooterLast = { x: 0, z: 0, ok: false };
let scooterMetres = 0;
function scooterFrame(dt) {
  const r = player.riding?.bike.isScooter ? player.riding : null;
  scooterSlow.scale = slowMoStep(scooterSlow, dt, !!r, !!r?.airborne, r?.clear ?? 0);
  scooters.speedo.show(r && !reading && overlay.hidden ? r.speed : null, !!r?.bike.tuned);
  if (!r) { scooterJump.air = false; scooterJump.top = 0; scooterLast.ok = false; return; }
  const p = player.pos, d = scooterLast.ok ? Math.hypot(p.x - scooterLast.x, p.z - scooterLast.z) : 0;
  if (d < 5) scooterMetres += d; // (a bigger step is a respawn / splash, not riding)
  scooterLast.x = p.x; scooterLast.z = p.z; scooterLast.ok = true;
  if (scooterMetres >= 1) { bump('scooterMetres', scooterMetres); scooterMetres = 0; }
  recordBest('scooterTopKmh', kmh(r.speed));
  const j = trackJump(scooterJump, !!r.airborne, r.clear ?? 0);
  if (j) { const cm = jumpCm(j.height); bump('scooterJumps'); if (recordBest('scooterJumpCm', cm) && cm >= 50) badge(`🛴 Nytt rekordhopp: ${cm} cm`, false); }
}
/** The chase camera while the slow motion is on (eased in and out with it); true when it moved the camera. */
function scooterChase() {
  const r = player.riding, k = smoothStep(scooterSlow.k);
  if (!(k > 0) || !r?.bike.isScooter || reactionCam.active) return false;
  const c = chaseCamera(player.pos.x, player.pos.y, player.pos.z, r.yaw, scooterCamAt), dy = Math.atan2(Math.sin(c.yaw - camera.rotation.y), Math.cos(c.yaw - camera.rotation.y));
  camera.position.set(camera.position.x + (c.x - camera.position.x) * k, camera.position.y + (c.y - camera.position.y) * k, camera.position.z + (c.z - camera.position.z) * k);
  camera.rotation.set(camera.rotation.x + (c.pitch - camera.rotation.x) * k, camera.rotation.y + dy * k, camera.rotation.z * (1 - k), 'YXZ');
  return true;
}
let scooterChaseOn = false;

// #3475: the jetpack's flight is seen from behind; the camera is only moved while the picture is drawn. No wall, roof, ground or tree crown in it.
const flightCamAt = new THREE.Vector3(), flightCamera = new FlightCamera((x, y, z) => {
  const r = JETPACK.view.clear, g = player.groundAt(x, z, y);
  if (!(g < y - r) || (world.roofs?.above(x, z, y - r) ?? Infinity) < y + r) return false;
  for (const t of aoTrees) if (Math.abs(t.x - x) < t.r && Math.abs(t.z - z) < t.r && Math.hypot(t.x - x, t.y - y, t.z - z) < t.r * 0.9) return false;
  return player.bikeClear(flightCamAt.set(x, y - PLAYER.stepUp - r, z), r);
});
function flightView(dt) {
  const p = player.pos;
  flightCamera.update(dt, camera.position, camera.rotation.y, camera.rotation.x, { flying: jetpack.flying, height: jetpack.flying ? p.y - player.groundAt(p.x, p.z, p.y) : 0,
    calm: !!calmMotion?.matches, off: reactionCam.active || crash.active || fall.active || drawing.active || player.inPlayroom });
  jetpack.seen = flightCamera.apply(camera) && flightCamera.figure; // (its own flames and glow belong to the first-person view)
}

function updateReactionCam(now) {
  if (!reactionCam.active) return;
  const age = (now - reactionCam.start) / 1000;
  if (age >= REACT.duration || !bioHere() || drawing.active || rearrange.enabled) {
    stopReactionCam(true);
    return;
  }
  const ease = 0.35;
  let pos = reactionCam.camTo.pos, yaw = reactionCam.camTo.yaw, pitch = reactionCam.camTo.pitch;
  if (age < ease) {
    const k = smoothStep(age / ease);
    pos = new THREE.Vector3().lerpVectors(reactionCam.camFrom.pos, reactionCam.camTo.pos, k);
    const dy = Math.atan2(Math.sin(reactionCam.camTo.yaw - reactionCam.camFrom.yaw), Math.cos(reactionCam.camTo.yaw - reactionCam.camFrom.yaw));
    yaw = reactionCam.camFrom.yaw + dy * k;
    pitch = THREE.MathUtils.lerp(reactionCam.camFrom.pitch, reactionCam.camTo.pitch, k);
  } else if (age > REACT.duration - ease) {
    const k = smoothStep((REACT.duration - age) / ease);
    pos = new THREE.Vector3().lerpVectors(reactionCam.camFrom.pos, reactionCam.camTo.pos, k);
    const dy = Math.atan2(Math.sin(reactionCam.camTo.yaw - reactionCam.camFrom.yaw), Math.cos(reactionCam.camTo.yaw - reactionCam.camFrom.yaw));
    yaw = reactionCam.camFrom.yaw + dy * k;
    pitch = THREE.MathUtils.lerp(reactionCam.camFrom.pitch, reactionCam.camTo.pitch, k);
  }
  camera.position.copy(pos);
  camera.rotation.y = yaw;
  camera.rotation.x = pitch;
  ghosts.showSelf(true);
}

function onSelfReact(k) {
  const K = REACT.kinds[k];
  if (K) {
    greet.say({ get head() { return ghosts.selfGhost().head; }, s: 1 }, K.line, { pitch: K.id === 'scream' ? 1.4 : K.id === 'laugh' ? 1.2 : 0.9, rate: 1.05, voice: 0 }, REACT.duration, ghosts.selfGhost().avatar);
    startReactionCam(k);
  }
}

ghosts.onReact = (m, g) => {
  const K = REACT.kinds[m.k];
  if (K && !behindWall(g.head)) {
    greet.say({ head: g.head, s: 1 }, K.line, { pitch: K.id === 'scream' ? 1.4 : K.id === 'laugh' ? 1.2 : 0.9, rate: 1.05, voice: 1 }, REACT.duration, g.avatar);
  }
};
window.__binoculars = binoculars; window.__mailbox = mailbox; window.__graffiti = graffiti; window.__graffitiSync = graffitiSync; window.__elCabinet = elCabinet; window.__ghosts = ghosts; window.__combat = combat; window.__inventory = { selectSlot, cycleSlot, inventorySlots, pickSlot, hud: inventoryHud }; window.__bow = bow; window.__harpoon = harpoon; window.__arrows = arrows; window.__presence = presence;
chat = new Chat({ ghosts, log: document.getElementById('chat-log'), setting: document.getElementById('menu-chat-setting'), name: () => leaderboard.name, // #675
  camera, layer: document.getElementById('speech'), hidden: (p) => behindWall(p) }); // bubbles over the ghosts (#676)
terminalInput.addEventListener('input', () => {
  terminalInput.maxLength = /^\s*\/rapport\b/i.test(terminalInput.value) ? REPORTS.maxChars + 10 : terminal.classList.contains('chat') ? CHAT.max : 524288;
  chat.keyed();
}); // "skriver…" (#676): only in chat mode, only the flag
window.__chat = chat;
// #1136/#1137: the standing eye height and the body (crouch eye, headroom, radius) follow the chosen avatar height
// (settleEye eases the camera there; Rest lowers a seated eye by the same share)
const applyBody = (lk) => { const { scale, ...body } = avatarBody(lk); Object.assign(PLAYER, body); rest.scale = scale; rest.closedFit = closedSeatFitLook(lk); }; // #2269: the car seat set for the height
const setMyLook = (lk) => { ghosts.setMyLook(lk); applyBody(lk); handLook(lk); presenceAvatar = ghosts.avatarCode; leaderboard.renderAvatar(presenceAvatar); };
presenceAvatar = ghosts.avatarCode;
leaderboard.renderAvatar(presenceAvatar);
applyBody(ghosts.myLook); handLook(ghosts.myLook);
leaderboard.onNamed = (name) => {
  let saved;
  try { saved = localStorage.getItem('lunden.avatar'); } catch { /* storage blocked */ }
  if (!saved || nameGetsOlofLook(name) || ghosts.myLook.olofPortrait || ghosts.myLook.faceChoice != null) {
    const look = saved ? sessionStartLook(name, saved, name, day.month) : resetLook(name, day.month);
    setMyLook(look);
    if (!saved) { try { localStorage.setItem('lunden.avatar', encodeAvatarLook(look)); } catch { /* visit-only */ } }
  }
  account.login(name).then(({ look, place }) => { // #3477: the name's own look and place, if it has been here before
    if (look) setMyLook(sessionStartLook(name, look, name, day.month));
    if (place && !played && !at && resumeAt(place)) resumeEl.hidden = false;
  });
};
setupAvatarCustomizer({
  getLook: () => ghosts.myLook,
  getDefaultLook: () => resetLook(leaderboard.name, day.month),
  keepLook: (lk) => keepOlofFace(leaderboard.name, lk), // #3401
  getName: () => leaderboard.name,
  fixedFields: (lk) => fixedLookFields(leaderboard.name, lk),
  setLook: setMyLook,
  onOpen: () => {
    reading = true;
    player.keys.clear();
    if (locked) {
      binderFreed = true;
      document.exitPointerLock();
    }
  },
  onClose: (byKey) => {
    reading = false;
    player.keys.clear();
    if (binderFreed) {
      binderFreed = false;
      if (byKey === 'Escape') {
        overlay.hidden = true;
        armEl.hidden = false;
      } else {
        canvas.requestPointerLock()?.catch(() => { armEl.hidden = false; });
      }
    }
  }
});
const statsPanel = new StatsPanel({ el: statsEl, body: statsBody, render: () => renderStats(statsBody),
  opened: () => {
    statsOpen = true;
    player.keys.clear(); player.analog.x = player.analog.y = 0;
    const wasTouch = touch.enabled; touch.enabled = false; touch.enabled = wasTouch; // cancel an already-held joystick/look
    heldItem()?.trigger?.(false); power.release(); scooters.tuner.release();
    if (!wasTouch) player.crouch = false;
    if (locked) { statsFreed = true; document.exitPointerLock(); }
  },
  closed: () => {
    statsOpen = false;
    if (!document.getElementById('settings-dialog').hidden) { document.getElementById('stats-btn').focus({ preventScroll: true }); return; } // #3407: opened from the settings: back to its row
    if (statsFreed && !touch.enabled) { armEl.hidden = false; armEl.focus({ preventScroll: true }); }
  },
});
function showStats(show) { if (show) statsPanel.show(true); else statsPanel.close(); }
function toggleStats() { statsPanel.toggle(); }
const holdStats = down => statsPanel.hold(down);
document.getElementById('stats-btn').addEventListener('click', () => toggleStats());
document.getElementById('stats-reset').addEventListener('click', () => {
  if (confirm('Nollställa statistiken?')) { resetStats(); tasks.reset({ newChicken: true }); renderStats(statsBody); }
});
renderStats(statsBody);
setInterval(() => { if (!statsEl.hidden) renderStats(statsBody); }, 250);

// --- loop ----------------------------------------------------------------
const clock = new THREE.Clock();
let lastLevel = -1, lastRoom = null, lastRoof = null, roofName = null;
setRoomTotal(world.roomMaps.reduce((n, m) => n + new Set(m.rooms.map((r) => r.name)).size, 0) + garage.roomNames.length + 2); // + the garage's (#357), Trapphus and Hiss (#415)
let lastHeld = null;
const tmpV = new THREE.Vector3();
const nearFixed = params0.has('near') ? Number(params0.get('near')) : null; // &near=m (#1276): pin the near plane (comparison shots)
/** Near plane by altitude (#1276, VIEW_NEAR): more depth precision at distance while flying high; walking keeps 0.05 m. */
function updateCameraNear() {
  let near = VIEW_NEAR.min;
  if (nearFixed) near = nearFixed;
  else if (player.flying || player.aloft) {
    const h = player.eyeY - (player.groundAt(player.pos.x, player.pos.z, player.pos.y) ?? 0);
    near = Math.min(VIEW_NEAR.max, Math.max(VIEW_NEAR.min, VIEW_NEAR.min + (h - VIEW_NEAR.free) * VIEW_NEAR.perMetre));
  } else if (!player.inFootprint() && !player.unit && !player.inCore && !player.riding && !car.occupied && !world.garage?.inside(player.pos.x, player.pos.z)) near = VIEW_NEAR.outdoor;
  if (Math.abs(camera.near - near) > near * 0.02) { camera.near = near; camera.updateProjectionMatrix(); }
}
const danceTime = new DanceTime(seconds => bump('danceSeconds', seconds));
function step(dt) {
  autoReload.update(dt);
  // Kaffeturbo (#217): faster feet, a wider view, the speakers turned down under the tune
  turbo.update(dt);
  player.boost = turbo.speed;
  // #1706: the binoculars' scope always goes down when they leave the hand, on the menu, in a fall / death, riding or reading
  if (binoculars.zoomed && (heldItem() !== binoculars || !overlay.hidden || fall.active || player.riding || reading || statsOpen)) binoculars.setZoom(false);
  if (heldItem()?.firing && heldItem().isSprayCan && (!overlay.hidden || fall.active || player.riding || reading || statsOpen)) heldItem().trigger(false); // #1707: no spraying from the menu, a fall or the saddle
  graffitiSync.tick(dt); graffiti.update(dt);
  const fov = binoculars.fov(PLAYER.fov + TURBO.fov * turbo.k);
  if (Math.abs(camera.fov - fov) > 0.01) { camera.fov = fov; camera.updateProjectionMatrix(); }
  updateCameraNear();
  const clipsNear = laptops.some((l) => l.on && l.screen.getWorldPosition(tmpV).distanceTo(camera.position) < LAPTOP.near); // its clips playing near (#283)
  sonos.setDuck(turbo.active ? 0.3 : car.radio.playing && car.occupied ? CAR.music.duckHouse : clipsNear ? LAPTOP.duck : nests.talkingNear(camera.position) ? NEST.duck : (vacuum.running && vacuum.nearSonos(sonos)) ? 0.45 : 1); // (sitting in the car with its music on, #268; vacuum motor nearby, #390)
  car.radio.setDuck(turbo.active ? 0.3 : 1);
  for (const d of world.doors) d.update(dt);
  for (const l of world.lids) l.update(dt);
  for (const u of world.units) u.update(dt); // a visited flat's doors and windows (#574)
  beerShelf?.update();
  for (const t of taps) t.update(dt);
  showerMoisture.update(dt);
  // stepping into a running (cold!) shower: "iiiih!" once per visit
  const wet = taps.some((t) => t.hits(player.pos.x, player.pos.y, player.pos.z));
  if (wet && !inShower && performance.now() > shriekAt) { sfx.shriek(); shriekAt = performance.now() + 1500; }
  inShower = wet;
  animateWater(dt);
  lightModes.update(dt); // the disco's colours (#1177)
  roofPicnic.update(day.daylight,camera.position);
  lights.updateAuto(day.daylight * (1 - 0.6 * weather.overcast), dt); // under rain clouds the small lamps come on earlier (#248)
  lights.update(player.aloft ? -1 : Math.max(0, player.level), player.pos, dt, camera.getWorldDirection(lookDir)); // (looking towards a lamp keeps its pool light, #276)
  visitLights.update(lights.supply); // the visited flats' lamps: shader light only, out in a power cut (#620)
  day.dim = blinds.update(dt, { level: Math.max(0, player.level), room: player.outdoors ? null : world.roomAt(Math.max(0, player.level), player.pos.x, player.pos.z),
    outdoors: player.outdoors, daylight: day.daylight, sunDir: day.sunDir, overcast: weather.overcast, lit: (lv, name) => lights.roomLit(lv, name) }); // blinds drawn up: less daylight in the room (#273)
  if (blindPanel.open) blindPanel.render();
  photoGlow(day.daylight * (1 - 0.5 * weather.overcast), lights.roomLit(1, 'Sovrum 1')); // Miele's photo reads like a lit print (#327)
  stairDayUniforms.uDay.value = dayBlend(day.daylight, weather.overcast, !params0.has('nostairday')); // #2183: daylight through the stairwells' panes
  core.update(dt, player, camera); // the stairwell's doors, the lift, drawn only near (#415)
  garage.pile.update(camera); // #3481
  garage.update(dt, player, camera, car); // its door (#358), the förråd doors, the tubes' motion sensor, drawn only near (#357)
  if (playroom.inside && !playroom.contains(player.pos.x, player.pos.z)) playroom.setInside(false); // (respawned / resumed elsewhere: the room is undrawn again)
  playroom.setFilm(!!cinema.state?.video, cinema.surface?.aspect); // #1570: the BIO's sconces dim while a film runs; #1619: the curtains follow its picture ratio
  playroom.update(dt, camera, focused?.kind === 'playroomBilliards');
  danceTime.update(dt, { active: active() && overlay.hidden && !otherOverlay() && !document.hidden && !reading && !measure.active && !isAvatarCustomizerOpen(),
    inside: playroom.inside && player.inPlayroom, dancing: playroom.music.dancing, music: playroom.music.state, pos: player.pos });
  day.under = player.inPlayroom ? 1 : garage.under; // down there no daylight (nor in the children's room, #1319)
  day.lit = player.inPlayroom ? playroom.lit : garage.lit; // … but the tubes' light on the cars (#440), the room's own lamp
  { // the sun's shadow box (±14 m round its target) follows the visitor to a visited flat (#574): centred on it within
    // STANDARD.near m of its footprint, else on ours — without it the sun would shine through its roof and walls
    const p = player.pos, n = STANDARD.near, near = world.units.find((u) => p.x > u.box.x0 - n && p.x < u.box.x1 + n && p.z > u.box.z0 - n && p.z < u.box.z1 + n && p.y > u.bottom - n);
    let fx = near ? near.centre.x : cx, fz = cz;
    // #1144: outdoors away from our flat (not in a stairwell or under the courtyard; by a visited flat too, the box then
    // still holds its rooms seen through the windows) it follows the visitor instead, a little ahead along the view and
    // on a grid, so the box's rim does not cross the lawn in front of us
    const B = SHADOW_BOX, W = world.size.x, D = world.size.z;
    if (player.outdoors && !player.inCore && !player.below
      && Math.max(-B.home - p.x, p.x - W - B.home, -B.home - p.z, p.z - D - B.home) > 0) {
      camera.getWorldDirection(lookDir);
      const h = Math.hypot(lookDir.x, lookDir.z) || 1;
      const lead = lowMemory ? B.lowMemoryLead : B.lead; // #1192: turning moved a leading box → ~5 shadow passes/s on phones
      fx = Math.round((p.x + lookDir.x / h * lead) / B.snap) * B.snap;
      fz = Math.round((p.z + lookDir.z / h * lead) / B.snap) * B.snap;
    }
    if (sun.target.position.x !== fx || sun.target.position.z !== fz) { sun.target.position.x = fx; sun.target.position.z = fz; sun.target.updateMatrixWorld(); shadowState.hold = Math.max(shadowState.hold, 0.1); }
  }
  day.indoor = !player.outdoors || player.inCore || player.below; // #2102: no cloud shadows indoors (same test as the rain's)
  day.update(dt);
  windowLight.update(dt, { eye: camera.position, sky: hemi.color, skyLight: day.skyLight, day: day.dayShare, fill, blinds: blinds.list, curtains: blinds.curtains, sunLight: sun, sunDir: day.sunDir });
  sunDust.update(dt, { sun: day.sunDir, intensity: sun.intensity, eye: camera.position, spots: life.mess?.spots, blinds: blinds.list, curtains: blinds.curtains, inside: !player.outdoors && !player.inCore && !player.below }); // #2206
  day.windowExposure = windowLight.active ? WINDOW_LIGHT.exposure : 0; // (applied with the next day.update)
  const eyeUnderWater = diveLook.update(); // #1944 (after the day cycle: it sets the fog anew each frame)
  riverFlora?.update(dt, camera.position, player.below, eyeUnderWater, day.month); // #1956
  valleyVeils.update(dt, day.mist * (1 - (day.above ?? 0)), scene.fog.color, camera.position, eyeUnderWater || player.below); // #2187
  if (riverDrift) { riverDrift.surface.update(dt, camera.position, eyeUnderWater || player.below); riverDrift.under.update(dt, camera.position, eyeUnderWater, day.daylight); } // #1952
  wallClock.update(day.hour);
  calendar.update(); // redraws only when the page or the date changed
  patio.update(day, dt);
  applySeason(day.month); // tree colours, snow (only does work when the month changes)
  christmas.update(day, dt); // the Christmas tree: up or not by the date, its lights shimmer (#571)
  santa.update(dt);
  if (santaDelivery) {
    if (!santa.visible) santaDelivery = null;
    else {
      santaDelivery.left -= dt;
      if (!santaDelivery.laughed && santaDelivery.left <= SANTA.laugh.seconds) { santaDelivery.laughed = true; sfx.santaLaugh(santa.head); }
      if (santaDelivery.left <= 0) { santaDelivery = null; christmasGifts.give(); }
    }
  }
  newYear.update(); // before the TVs draw: their countdown overlay (#1199)
  for (const t of world.furnitureTargets) t.update?.(dt);
  nests.update(dt); // the smart speakers: talk, wake lights, the display (#325)
  for (const h of holdables) h.update(dt);
  fishing.update(dt); // #1753: the float, the line, bites and the others' floats
  grill.update(dt);
  world.boule.update(dt, player.pos); // #1370: drawn and simulated only near the court
  sausages.update(dt); // #1124
  cookStores.update(dt); // #1881: sausages and eggs in the air fryer and the oven
  microwave?.update(dt); // #1210
  airFryer.update(dt);
  if (fish) fish.freezer.paused = !noteEl.hidden; // reading the note on the freezer door counts as using it (#288)
  smokeAlarm.update(dt, !!chicken?.freeSmoke || !!fish?.fryerSmoke || !!fries?.smoke); // smoke the hood does not draw away (#194); a burning air fryer (#287)
  cat.ownHand = !!heldItem(); // petting with a thing in the hand: the cat shows a free hand of its own (#242)
  const petting = cat.ownHand ? null : cat.petHand(petAt);
  player.kneel = !!petting && petting.y < player.pos.y + 0.7; // down on your knees to stroke a cat on the floor (#242)
  handWash.update(dt); // washing / drying the hands, wet hands drying by themselves (#437)
  hand.update(dt, heldItem(), petting, player.riding?.bike.isScooter ? null : player.riding?.bike); // (#2229: a standing scooter rider's handlebar is below the view: no hands floating at the bottom edge) the arm: holding something, petting the cat, or reaching for what E was used on (#195)
  cups.update(dt);
  fish?.update(dt);
  toiletPaper.update(dt);
  fries?.update(dt);
  fruit.update(dt);
  life.update(dt);
  tasks.update(active() ? dt : 0); // played-time task cooldowns (#709)
  mess.update(dt); // dust now and then (#388)
  laundry.update(dt);
  dishProg?.update(dt); // (#385)
  dropoff.update(dt); // a lid (#387)
  toys.update(dt);
  arrows.update(dt);
  inventoryTick(); inventoryHud.update(overlay.hidden && !reading && !statsOpen); // #1954
  lifeShare?.update(); lifeParts?.update(); messShare?.update(); // #1981, #1990: our changes to the shared kitchen, in batches; the home's other state
  thingShare.update(); // #1975: what we took / put down goes to the room
  harpoon?.step(dt); // #1953: the spear on its line
  marks.update(dt);
  breaker.update(dt);
  balls.update(dt);
  target.update(dt, world.furnitureOn); // the target is always visible on its stand (#1017, #1018)
  hoop.update(dt, world.furnitureOn); // the hoop is always visible on the car park (#1018)
  compass.update();
  if (clockPanel.open) clockPanel.render();
  sonos.update(player.aloft ? -1 : player.level, (p) => behindWall(p)); // (up on the roof: muffled as from outside, #360) // music: schedule ahead, walls muffle (#187)
  world.windowLights.update(day.hour, 1 - day.daylight, power.on);
  car.occupied = !!rest.target?.car; // sitting in it: the screens stay awake (#250)
  car.update(dt, day.daylight < 0.35, player);
  const moved = Math.hypot(player.pos.x - lastWeatherPos.x, player.pos.z - lastWeatherPos.z); // on foot (not a jump / spawn)
  lastWeatherPos.copy(player.pos);
  weather.update(dt, !player.outdoors || player.below || player.inCore, moved < 1 ? moved : 0, car.occupied ? car.openness : null, player.inPlayroom); // enclosed off-map clubhouse (#1485); (the garage: dry and muffled, #357) // after the day: it sets the overcast / flash the next day.update applies (#248)
  roofSteam.update(dt); // #2204: reads the same temperature/downwind vector as Weather
  snowCover.update(dt); snowCapUniform.value = snowCapOn(day.month); // #2176: before the wet film, which gives way to snow
  frostCover.update(dt); // #2195: after the snow cover (no frost under snow) and the weather
  groundWet.update(dt); // #2099: after the weather: the ground's film and puddles on the game clock (#2119: dt runs the rain rings)
  riverFish?.update(dt, player.below, day.daylight); // #1752: drawn only within RIVER_FISH.drawDist m of the river
  fishHearts?.update(dt);
  ducks.update(dt, player.below || player.inCore || player.inPlayroom);
  digging.update(dt); hedgehogs.update(dt, player.below || player.inCore || player.inPlayroom); // #3572
  mussels.update(dt); // #1945: drawn only for a swimmer
  squirrels?.update(dt, player.below, day.daylight, day.hour); // #1672: asleep (no AI, nothing drawn) in the snow months, far away and underground
  paddock?.update(dt, player.below, weather.kind === 'snow' ? 0 : weather.rain); // #1280: the ponies move only while the paddock is within view distance
  balloon.update(player, player.below); // #1646: before player.update, which stands on / is walled in by the basket
  birds?.update(dt, day.above > 0.5 ? 0 : weather.rain, player.below); // #1252: after the weather's rain; none at night, in rain or in the whiteout
  flare?.update(dt); // #1283: lens flare towards the sun
  plantWind.update(dt);
  siteWind.update(dt); // #2101: three uniforms, no per-instance work
  curtainWind.update(dt, siteWind); // #2198: after the site wind; one uniform per curtain
  windSoundT += dt; // #2177: the wind bed and the open windows follow the weather's wind a few times a second
  if (windSoundT >= WIND_SOUND.every && audioParts()) {
    windSoundT = 0;
    const w = weather.wind, speed = w ? Math.hypot(w.x, w.z) : 0, t = performance.now() / 1000, pw = windStrength(speed, 0.5), gust = gustAt(t, pw);
    windBed ??= sfx.windBed();
    const indoors = !player.outdoors || player.below || player.inCore || player.inPlayroom;
    windBed?.set(windSoundParams({ speed, gust, leaves: SEASON.trees[day.month]?.[3] ?? 1, near: treeNearness(treeFeet, player.pos.x, player.pos.z), indoors }), WIND_SOUND.ease);
    setWindPower(windStrength(speed, gust));
    const rd = distToPolyline(riverPath, player.pos.x, player.pos.z), cb = car.box?.()?.[0]; // #2200: what the rain falls on around us
    weather.surround = { trees: treeNearness(treeFeet, player.pos.x, player.pos.z), leaves: SEASON.trees[day.month]?.[3] ?? 1, riverDist: rd,
      metal: car.occupied ? 1 : cb ? metalNearness(Math.hypot(Math.max(cb.x0 - player.pos.x, 0, player.pos.x - cb.x1), Math.max(cb.z0 - player.pos.z, 0, player.pos.z - cb.z1))) : 0,
      grass: onRoad(player.pos.x, player.pos.z, 0) || onWalk(player.pos.x, player.pos.z) ? 0 : 1 };
    ambientBed ??= sfx.ambientBed(); // #2190: Höje å babble by distance to the river, far city hum by the hour; the wind's own indoors test
    ambientBed?.set({ river: riverBabbleParams({ dist: distToPolyline(riverPath, player.pos.x, player.pos.z), indoors }), city: cityHumParams({ hour: day.hour, indoors }) }, AMBIENT_BED.ease);
  }
  birdSongT += dt; // #2178: song and gull calls, scheduled a few times a second (a Poisson draw each; playing needs the audio started)
  if (birdSongT >= BIRD_SONG.every && audioParts() && !player.below) {
    const step = birdSongT; birdSongT = 0;
    const st = sunTimes(day.doy), eye = camera.position; birdEye.x = eye.x; birdEye.y = eye.y; birdEye.z = eye.z;
    birdGulls.n = birds?.count ?? 0;
    birdCorvids.n = birds?.corvidTotal() ?? 0; // #2196
    birdSong.update(step, { month: day.month, hour: day.hour, rise: st?.[0] ?? 6, set: st?.[1] ?? 18, rain: weather.rain, indoors: !player.outdoors || player.inCore || player.inPlayroom,
      eye: birdEye, crowns: aoTrees, gulls: birds && birds.fade > 0.5 ? birdGulls : null, corvids: birds && birdCorvids.n ? birdCorvids : null, flushed: birds?.gullFlushes ?? 0, flushAt: birds?.gullFlushAt ?? null });
  }
  greet.update(dt); conversation.update(); // speech bubbles (#247)
  if (cat.visible && !cat.held && !cat.released) cat.followRug(); // #1009: idle floor support also follows material previews.
  outdoorCats?.update(dt, player.below || player.inCore || player.inPlayroom, weather.kind === 'snow' ? 0 : weather.rain); // #1767: before the cat, which one of them may have just become
  footprints?.update(dt, footprints.sources, camera.position); // #1773: after the cats and the player have moved
  cat.update(dt);
  bestiaryObserver.update(dt);
  if(bestiaryEnabled())bestiaryPhotos.update(dt);
  olofDriver.update(dt, camera.position); // #2146: he looks at the visitor
  checkCatButt();
  checkMiele();
  fireworks.update(dt);
  showFireworks.update(dt); // the midnight show (#1200): after day.update, it adds its flash to the lights
  measure.update(dt, gameView.w, gameView.h);
  if (touch.enabled) touch.update(dt); // the eased drag-to-look (#1088)
  outdoorGym.update(active()&&overlay.hidden&&!otherOverlay()&&!document.hidden&&!reading&&!drawing.active&&!fall.active?dt:0,rest);
  gymHUD.update(outdoorGym.isActive(rest)&&active()&&overlay.hidden&&!otherOverlay()&&!reading&&!drawing.active&&!fall.active);
  world.updateSwings(active() && !reading && !drawing.active && !fall.active ? dt : 0, rest.target); // #1413: move before the seated camera/pose, freeze with its other paused paths
  if (active() && reading) updateFocus();
  else if (drawing.active) drawing.update(dt); // drawing: the camera over the paper, nothing else moves you
  else if (active() && slideRide.active) { slideRide.update(dt); updateFocus(); }
  else if (active() && crash.active) { fall.update(dt); crashStep(dt); updateFocus(); } // #3474
  else if (active() && rest.active) { rest.update(dt); updateFocus(); } // sitting / lying: look, no walking
  else if (fall.active) { deathStep(dt); fall.update(dt); updateFocus(); } // hurt by a fall (#361): no walking until awake outside the door
  else if (active()) {
    fall.update(dt); // (the fade back in)
    player.analog.x = touch.analog.x;
    player.analog.y = touch.analog.y;
    player.update(player.riding?.bike.isScooter ? dt * scooterSlow.scale : dt); // #2229: a big scooter jump's slow motion slows only the own physics
    sharkHunt?.update(dt); // #1947
    stickEl.classList.toggle('sprint', touch.enabled && player.sprinting); // joystick knob turns green
    if (!player.riding) footsteps();
    updateFocus();
  }
  diveAir.update(active() && !fall.active ? dt : 0, fall.active); // #1949 (after the player's update: the warning shakes the camera it placed)
  updateDanceButton();
  updateReactBar();
  updateReactionCam(performance.now());
  scooterFrame(dt); scooterChaseOn = scooterChase(); // #2229 (after the focus: the chase camera only changes the view)
  updateCuePower();
  power.update(dt, focused === power.target); // the power cut (#604): flicker, bang, mending (after the focus: mending needs it)
  if (!ghosts.connected) vehicleSync.offline(); vehicleSync.update(); // #3593
  scooters.tuning.update(player.riding?.bike.isScooter ? player.riding.bike : null); // #3473
  scooters.tuner.update(dt, focused?.kind === 'scooterTune' ? focused.scooter : null); // #2229: the screwdriver at a scooter's hatch
  lights.setSupply(power.supply);
  patio.supply = power.supply;
  jetpack.update(dt); // flames, smoke, the roar, the heat bar; stood down at the door (#359)
  suit.update(dt); // the web strand and splats (#597)
  const outside = player.outdoors; // (the loftgång and the terraces over the flat too, #360)
  // up on a roof (#360): the first time on each one counts; the HUD names it
  const roof = outside && player.aloft && !player.fall ? world.roofs.standingOn(player.pos.x, player.pos.z, player.pos.y) : null;
  if (roof && roof.visit !== false && roof.id !== lastRoof && active()) bump('roofs', 1, roof.id);
  if (roof || !player.fall) lastRoof = roof?.id ?? null;
  if (roof) roofName = roof.name; else if (!player.aloft) roofName = null;
  const under = player.inCore ? `${core.houseAt(player.pos.x, player.pos.z, player.pos.y)} · ${core.roomAt(player.pos.x, player.pos.z, player.pos.y)}` // the stairwell, the lift (#415)
    : player.below ? `Under gården · ${garage.roomAt(player.pos.x, player.pos.z)}` : player.inPlayroom ? 'Lekstugan · Klubbhuset' : null; // the garage, the förråd, the lobby (#357)
  const visit = outside || under ? null : player.unit; // in a visited flat (#574): its own name, level and room
  const lvl = outside || under || visit ? -1 : player.level; // basement/core take precedence over the apartment x/z footprint (#549)
  const room = lvl < 0 ? null : world.roomAt(lvl, player.pos.x, player.pos.z);
  if (room && active()) visitRoom(`${lvl}:${room}`);
  if (under && !player.inPlayroom && active()) visitRoom(`g:${under.split(' · ')[1]}`);
  if (room !== lastRoom && room) lastRoom = room; // keep the last name while inside a doorway
  if (active() && !outside && !visit) bump('seconds', dt); // (time at home: not in a visited flat, #574)
  if (lvl !== lastLevel && lvl >= 0 && lastLevel >= 0) bump('stairs');
  if (lvl < 0) lastRoom = null;
  const place = visit ? visit.label(player.unitLevel, player.pos.x, player.pos.z) : lvl < 0 ? under ? under : `Utomhus${roofName ? ` · ${roofName}` : ''}` : `${LEVELS[lvl].name}${lastRoom ? ` · ${lastRoom}` : ''}`;
  if (lvl !== lastLevel || place !== levelEl.dataset.place) { levelEl.dataset.place = place; lastLevel = lvl; } // (not shown, #674: tests read where you are from here)
  if (day.clock !== levelEl.textContent) levelEl.textContent = day.clock;
  const [wKind, wName] = nests.weatherNow(); // the symbol stays in every room, indoors too (#660)
  setWeatherIcon(weatherEl, wKind, wName);
  const tempText = formatTemp(weather.temp); // the outdoor temperature, indoors too (#674)
  if (tempText !== tempEl.textContent) { tempEl.textContent = tempText; tempEl.title = tempText ? `Utetemperatur ${tempText}C` : ''; tempEl.setAttribute('aria-label', tempEl.title); }
  const held = heldItem();
  if (held !== lastHeld) { lastHeld = held; detail?.refresh(); } // a thing taken from afar is drawn in the hand at once
  const away = (player.inFootprint() && !player.aloft) || player.below; // (in our flat, in the garage: no visited flat in sight)
  for (const u of world.units) u.cull(camera.position, away); // a visited flat: its shell from afar, nothing from there (#574)
  detail?.update(camera); // far-away small things are not drawn (#189)
  updateCarLods(camera); // phones: far parked cars coarse (#1213; no sets on desktop)
  updateInstanceLods(camera); // #1958: trees (and later others) beyond the dither zone use their far level
  renderer.info.render.frame++; // #3585: three.js uploads instances once per frame number, and the last frame's shadow pass has already used this one: what was sorted just now would be drawn a frame late
  // Media projection must use the final camera pose, just like the following WebGL frame.
  cinema.update(player.inPlayroom, camera, renderer);
  tvMedia.update(player,camera,renderer,power.on&&world.furnitureOn!==false&&!document.hidden);
  santaTV.update(dt,camera,renderer);
  computerHub.update(player,camera,renderer,power.on&&!document.hidden,world.furnitureOn!==false);
}
// &perf: fps + what the renderer did last frame (draw calls, triangles, geometries, textures)
const perfEl = new URLSearchParams(location.search).has('perf') ? document.createElement('pre') : null;
if (perfEl) {
  perfEl.id = 'perf';
  Object.assign(perfEl.style, { position: 'fixed', right: '8px', top: '8px', margin: 0, padding: '6px 8px', zIndex: 30,
    background: 'rgba(0,0,0,.6)', color: '#bdf', font: '12px/1.3 monospace', pointerEvents: 'none' });
  document.body.append(perfEl);
}
let perfFrames = 0, perfT = performance.now();
// Hitch log (#592): with &perf every frame over PERF.hitch.ms is logged with what changed in it (src/hitchlog.js)
const hitch = new HitchLog(renderer, { enabled: !!perfEl });
for (const m of reflectors()) hitch.timeMethod(m.r, 'onBeforeRender', 'mirror');
// Adaptive graphics level (#592, src/quality.js, QUALITY in config; replaces #48 / #460's tiers): one level 0–3 from the
// frame time, with hysteresis; every heavy feature registers a knob that sets its cost for a level. `&quality=n` pins a
// level (no adapting, not remembered); `&shot` keeps the highest.
// (`quality` and its resolution knob are set up before the house is built, below `params0`: #1160)
quality.register('shadows', { // the sun's shadow map: size (reallocated on a change) and how often it is redrawn
  apply: (l) => {
    const size = Math.min(QUALITY.shadowSize[l], lowMemory ? shadowLimit : Infinity);
    if (sun.shadow.mapSize.x !== size) { sun.shadow.mapSize.setScalar(size); sun.shadow.map?.dispose(); sun.shadow.map = null; renderer.shadowMap.needsUpdate = true; }
  },
  state: (l) => `${sun.shadow.mapSize.x}² every ${QUALITY.shadowInterval[l]} s`, cost: 'a second pass over every shadow caster' });
quality.register('mirrors', { // the one mirror image (#50): the cap on its resolution (#3138: on-screen size × pixel ratio), off at the lowest level
  // #1359: an off phone mirror keeps a 1px warm-up target, not unused 512² MSAA buffers.
  apply: (l) => { const n = Math.min(QUALITY.mirror[l], recoverGraphics ? 128 : Infinity) || (lowMemory ? 1 : 0); if (n && mirrorTarget().width !== n) mirrorTarget().setSize(n, n); },
  state: (l) => (QUALITY.mirror[l] ? `≤ ${mirrorTarget().width}² every ${QUALITY.mirrorEvery[l]} frame(s)` : 'off'), cost: 'a third pass over the room in a mirror' });
quality.register('cloudShadows', { // #2102: the drifting cloud shadows' noise per lit fragment (off at the lowest level and on phones)
  apply: (l) => { day.cloudShadows = !lowMemory && l >= CLOUD_SHADOW.minLevel; }, state: () => (day.cloudShadows ? 'on' : 'off'), cost: 'two value-noise octaves per lit fragment under a partly cloudy sky' });
quality.register('stairDetail', { // #2183: the stairwells' world-space detail texture (paint grain, wear band, polished treads); the daylight blend is always on
  apply: (l) => { stairDayUniforms.uDetail.value = !lowMemory && l >= STAIR_DAYLIGHT.minLevel && !params0.has('nostairday') ? 1 : 0; }, state: () => (stairDayUniforms.uDetail.value ? 'on' : 'off'), cost: 'two texture reads and a derivative per fragment of the stairwell near the visitor' });
quality.register('skyClouds', { // #2154: the sky's procedural clouds (the old cloud texture at the lowest level and on phones)
  apply: (l) => { day.skyClouds = !lowMemory && l >= CLOUD_SHADOW.sky.minLevel; }, state: () => (day.skyClouds ? 'noise' : 'texture'), cost: 'four value-noise octaves per sky pixel' });
quality.register('windowLight', { // #2152: the windows' sky light indoors (below `minLevel` and on phones: the even global light)
  apply: (l) => { windowLight.enabled = !lowMemory && l >= WINDOW_LIGHT.minLevel; }, state: () => (windowLight.enabled ? 'on' : 'off'), cost: `up to ${WINDOW_LIGHT.max} window terms per lit indoor fragment` });
quality.register('valleyVeils', { // #2187: the mist veils over the river (none at level 0, fewer on phones)
  apply: (l) => valleyVeils.setLevel(l), state: () => `${valleyVeils.cards.length} cards`, cost: 'a few large soft transparent cards over the river (one draw call, overdraw)' });
quality.register('roofSteam', { apply: (l) => roofSteam.setLevel(l), state: () => `${roofSteam.count} puffs`, cost: 'one shared point batch near cold roof outlets' }); // #2204
quality.register('paintSurface', { apply: (level) => { paintDetail.value = level > 0 ? 1 : 0; }, cost: 'one shared near-only paint height/roughness sample' }); // #2205
quality.register('sunDust', { apply: (l) => sunDust.setLevel(l, QUALITY.sunDust[l]), cost: 'up to 200 small dust/streak quads, one draw, off at level 0' }); // #2206
quality.register('weather', { // rain streaks / snowflakes / hail drawn (#248)
  apply: (l) => { weather.particleScale = QUALITY.particles[l]; }, state: (l) => `particles ×${QUALITY.particles[l]}`, cost: 'particle updates + overdraw' });
quality.register('puddles', { // #2099: the wet ground's puddles (the darker, glossier film stays at every level); never on phones
  apply: (l) => { groundWet.puddles = !lowMemory && l >= WET_GROUND.puddleMinLevel; }, state: () => (groundWet.puddles ? 'on' : 'off'), cost: 'two value-noise lookups per wet ground pixel' });
quality.register('leafLitter', { // #2105: the fallen leaves' shapes (the mean autumn tint stays at every level); never on phones
  apply: (l) => { leafLitter.detail = !lowMemory && l >= LEAF_LITTER.minLevel; }, state: () => (leafLitter.detail ? 'leaves' : 'tint'), cost: 'two leaf-grid lookups per near ground pixel in autumn' });
/** Feed a frame time to the level (tests drive it directly). */
function adaptResolution(dt) { return quality.update(dt); }
function showPerf() {
  perfFrames++;
  const now = performance.now();
  if (now - perfT < 500) return;
  const i = renderer.info;
  perfEl.textContent = `${(perfFrames * 1000 / (now - perfT)).toFixed(0)} fps · quality ${quality.level}\n${quality.describe()}\ncalls ${i.render.calls}\ntris  ${i.render.triangles}\ngeoms ${i.memory.geometries}\ntex   ${i.memory.textures}`;
  perfFrames = 0; perfT = now;
}
// #1838: static construction is complete; no memo table survives into warm-up or ordinary play.
const startupBuildCache = finishStartupCaches();
if (globalThis.__lundenLoading) globalThis.__lundenLoading.buildCache = startupBuildCache;
await Promise.race([siteTrees.ready, new Promise((go) => setTimeout(go, SITE_TREES.wait * 1000))]); // #3585: as a rule grown long ago
await loadingStep('Förbereder grafiken', 0.75);
const frontDoor = world.doors.find((d) => d.name === 'ytterdörren' && Math.abs(d.object.getWorldPosition(new THREE.Vector3()).z) < 0.5);
detail = new DetailCuller(scene, { W: world.size.x, D: world.size.z, roof: world.openings.roof, floor1: LEVELS[1].floor, doorHeight: DOOR_HEIGHT }, world.openings, () => frontDoor.t > 0.02, garage); // everything is built by now (the holdables too); the open front door shows the hall (#210)
if (lowMemory) installEntrancePlantBatch(renderer, scene.getObjectByName('entrance-plants'), {foliage: true});
document.addEventListener('furniture-moved', () => detail?.last.set(1e9, 0, 0));
quality.register('detail', { // DetailCuller's distances (#189, #460): small things vanish sooner at lower levels
  apply: (l) => detail.setQuality(QUALITY.detail[l]), state: (l) => `distance ×${QUALITY.detail[l]}`, cost: 'draw calls of small far things' });
loadingStep('Värmer upp vyn', 0.9); // the first frames compile and upload; phones stay covered until warm-up is done (#697)
// #1195 (phones): site-wide instanced batches (trees, parked cars) cast their shadows through squares the shadow box can cull
if (lowMemory && !params0.has('noshadowtiles')) { const st = addSceneShadowTiles(scene); installShadowTiles(renderer); if (perfEl) console.log(`shadow tiles: ${st.batches} batches, ${st.tiles} squares`); }
// #1213 (phones): parked cars beyond VIEW_LOD.carNear are drawn as one coarse batch in the view (src/viewlod.js)
// #1246: desktop too, from the larger VIEW_LOD.carNearDesktop (the 42 parked cars were ~215 k triangles in every view)
if (!params0.has('nocarlod')) { const n = addSceneCarLods(scene, lowMemory ? VIEW_LOD.carNear : VIEW_LOD.carNearDesktop); updateCarLods(camera); if (perfEl) console.log(`car lod: ${n} sets`); }
// Warm-up (#432, #592, src/warmup.js): prepare shaders and the starting view. Hidden textures wait for first use.
// #1498: phones use the same Detail occluders as desktop (#1459) for the steep patio corner; the site-instance packing
// stays desktop-only (it cost ~15 ms CPU per render in the phone profile for ~15 calls).
const colorFrustum = installTightFrustum(renderer, () => detail.occluders);
const phoneFrustum = lowMemory ? colorFrustum : null;
// Install outside the frustum hook so original source masks are restored before every shadow pass.
const treeScreens = houseScreens(SITE.blocks, SITE.storey, husLLayout(world.size.x), { depth: world.size.z, top: world.openings.roof });
siteTrees.sun = sun;
siteTrees.occluders = (eye) => [...detail.occluders, ...screensFrom(treeScreens, eye)]; // #3585: trees behind a house are not drawn
const siteInstances = lowMemory ? null : installSiteInstanceBatch(renderer, scene, () => detail.occluders);
const warm = new WarmUp({ renderer, scene, camera, mirrorTarget,
  compileExtras: skipWarmUp ? null : interactionOutline.warmCompiler(renderer, scene), // #1508: first-focus variants share the existing compile/readiness budget
  prepare: (root = scene) => { lights.wash?.patch(root); visitLights.wash?.patch(root); }, // (#668: both lamp washes' periodic patch, now; #1514: one late object)
  skip: skipWarmUp, lazyHidden: true, compileActiveOnly: true, rest: !appleTouch, sliced: lowMemory, log: perfEl ? (t) => console.log(t) : null,
  onSlowFrame: () => clock.getDelta() }); // (a slow warm-up frame is no reason to lower the resolution)
catFigures.onBuilt = (body) => warm.add(body); // #3552: a cat is made when it is needed
digging.onBuilt = hedgehogs.onBuilt = (made) => warm.add(made); // #3572
ducks.onBuilt = (duck) => warm.add(duck); // #3554: made when somebody comes near the river
siteTrees.onBuilt = (mesh) => warm.add(mesh); // #3585: a slow device's trees come while it is already running
posters.onBuilt = (p) => warm.add(p.mesh); // #1514: saved drawings arrive from IndexedDB during/after the compile stages
freeSceneGeometryCopies(scene, renderer); // normals / uv / colours leave the CPU after the first upload (#628 phones, #3320 desktops)
detail.buildProxies(scene, things, blinds.curtains); // phone (#1540, #1545): whole furnishings, the bottles / glasses at home and each curtain seen from outside, merged; before the first upload
packSceneShaderData(scene, renderer); // phone (#3404): colours, uv and plant wind in fewer bytes per vertex; after the merging above, before the first upload
idleGpu.watch(scene); // phone (#3418): what is not drawn for a while leaves the GPU; after the packing, before the first upload
// #2151: glossy surfaces indoors reflect the room — a small cube-map probe per room zone, drawn at load (after the warm-up),
// on entering a zone without a fresh map and when the light changes; never every frame (src/roomprobe.js, ROOM_PROBE).
// The tagged materials get their env map now, before the warm-up compiles them. `&noprobe`: none at all (the old look).
const probeHome = { roomMaps: world.roomMaps, floorOf: (l) => LEVELS[l].floor };
const roomProbe = new RoomProbe(renderer, scene, camera, { lowMemory, off: params0.has('noprobe'), hide: () => reflectors().map((m) => m.r) });
roomProbe.collect();
quality.register('roomProbe', { apply: (l) => roomProbe.setLevel(l), state: () => `${roomProbe.mode} ${roomProbe.plan.current ?? ''} (${roomProbe.stats.captures} captures)`,
  cost: 'six small views of the room per capture (load, a new room, a light change)' });
const probeLight = { band: null, sig: '', t: 0 }; // the light's signature, re-read every ROOM_PROBE.check s
function probeSignature(daylight, dt) {
  if ((probeLight.t -= dt) > 0 && probeLight.band !== null) return probeLight.sig;
  probeLight.t = ROOM_PROBE.check;
  probeLight.band = daylightBand(daylight, probeLight.band);
  let lit = lights.supply > 0.5 ? 'P' : 'p';
  for (const R of lights.rooms.values()) lit += R.on ? '1' : '0';
  for (const f of lights.floorLamps) lit += f.room.on ? '1' : '0';
  for (const r of visitLights.rooms) lit += r.on ? '1' : '0';
  lit += windowLight.enabled ? 'W' : 'w'; // #2152: the windows' sky light switched by the quality level: the probes see the room's new light
  return (probeLight.sig = `${probeLight.band}|${lit}`);
}
let mirrorFrame = 0;
// The slowest frame since the crash heartbeat last looked (#669): its CPU time, the new programs it compiled, whether it redrew the shadow map and the warm-up state
const frameDiag = { ms: 0, progs: 0, shadow: 0, warm: '', passes: 0, held: 0, lastShadow: 0 };
// The portrait instruction covers the entire game surface; use the same media query as #rotate in index.html.
const portraitCover = window.matchMedia('(orientation: portrait) and (pointer: coarse) and (max-width: 1100px)');
deferViewportResize = () => lowMemory && !shotMode && warm.done && startupSceneReady
  && (document.hidden || portraitCover.matches);
let lastViewDraw = -Infinity, shadowElapsed = 0, lastFrameMs = null;
/** One frame of the game loop; `raw` = seconds since the last one (tools/turntest.html calls it with the loop stopped). */
function frame(raw) {
  const dt = Math.min(raw, 0.05), f0 = performance.now(), p0 = renderer.info.programs?.length ?? 0;
  hitch.begin();
  viewportBinding.flush(); // catch up before the first uncovered frame; include resize work in its CPU diagnostics
  // only while playing, after the warm-up, and not with a pinned level
  // #1510: explicit holds; an active frame feeds its interval and the previous frame's main-thread work (lastFrameMs)
  const hold = document.hidden ? 'hidden' : !overlay.hidden ? 'menu' : pinned !== null ? 'pinned' : !warm.done || (!lowMemory && warm.late.length) ? 'warmup' // (#3547: preparing the rest is no reason to lower the quality)
    : lowMemory && (reading || portraitCover.matches) ? 'covered' : null;
  if (hold) quality.pause(hold);
  else quality.update(raw, lastFrameMs);
  if (!startupSceneReady && warm.blocksView) window.__lundenLoading?.advance?.(0.9 + 0.1 * warm.progress); // #3386: the bar moves and the start's time limits count from the last progress
  if (!warm.done && warm.tick()) hitch.frameInfo.warm = true;
  else if (warm.done) warm.lateSlice(!overlay.hidden); // #1514: late drawings' programs, a few per frame; #3547: and the rest of the site's
  hitch.phase('adapt');
  step(dt);
  wetEnv.rain = weather.rain; wetEnv.kind = weather.kind; wetEnv.temp = weather.temp ?? 10; // #2018
  Ghost.outerPreview = isAvatarCustomizerOpen(); // #2147: the mirror image shows the chosen layer while choosing it
  ghosts.update(dt);
  sharedFish?.update();picnicSync.update();
  football?.update(active()&&overlay.hidden&&!reading&&!document.hidden);
  outdoorGym.observe(ghosts.others);
  combat.update(dt);
  chat.update(dt); // the chat column fades (#675)
  hitch.phase('step');
  // Keep simulation/network/DOM running, but give the GPU a rest while a phone visitor reads or pauses.
  // Warm-up and the first full view must finish normally, and screenshot mode keeps its normal drawing.
  const coveredPhone = lowMemory && !shotMode && warm.done && startupSceneReady;
  const viewHidden = coveredPhone && (document.hidden || portraitCover.matches);
  const viewDue = !viewHidden && !configureView.open && (!coveredPhone || (!reading && overlay.hidden)
    || f0 - lastViewDraw >= LOW_MEMORY.coveredFrameMs);
  shadowElapsed += dt;
  flightView(dt); // #3475: from here to the drawing the camera may be behind the figure
  if (viewDue) { updateShadows(shadowElapsed); shadowElapsed = 0; }
  // one mirror image at a time, none at the lower quality levels. Heavy passes are spread over frames (#592): the
  // mirror keeps last frame's image in a frame that redraws the shadow map, and at level 2 draws every other frame.
  const mirrorSkip = renderer.shadowMap.needsUpdate || ++mirrorFrame % QUALITY.mirrorEvery[quality.level] !== 0;
  const mirrorUnit = player.unit;
  const mirrorLevel = mirrorUnit ? mirrorUnit.levelAt(player.pos.y) : player.aloft ? -1 : Math.max(0, player.level);
  const mirror = viewDue && updateReflections(camera, mirrorLevel, QUALITY.mirror[quality.level] > 0 && !warm.blocksView, mirrorSkip, mirrorUnit?.object);
  updateListener(camera);
  setAcousticWorld(world); updateOcclusion(); // #2181: the world for the estimates; running loops re-estimate every OCCLUSION.loopEvery s
  if ((roomZoneClock += dt) > 0.25) { roomZoneClock = 0; if (warm.done && ghosts.active()) ghosts.readySelf(); setRoomZone(reverbZone(world, player.pos)); } // #2153: room acoustics follow the listener
  if (viewDue && !warm.blocksView && roomProbe.mode !== 'off') { // #2151: the room probe (at most a cube face, rarely)
    const sky = day.daylight * (1 - 0.6 * weather.overcast), u = player.outdoors || player.inCore || player.below || player.inPlayroom ? undefined : player.unit;
    const zone = u === undefined ? null : u ? probeZone(player.pos, player.unitLevel, null, u) : probeZone(player.pos, player.aloft ? -1 : player.level, probeHome);
    roomProbe.update(dt, zone, probeSignature(sky, dt), sky, warm.done && !renderer.shadowMap.needsUpdate);
    // #2179: the window glass mirrors the lit room in the evening: more body and env-map strength, no extra pass
    const [, wl, wn] = zone?.key.match(/^L:(-?\d+):(.*)$/) ?? [];
    const wr = windowReflect(sky, !zone ? null : wl === undefined ? true : lights.roomLit(+wl, wn));
    for (const m of roomProbe.mats.keys()) if (m.userData.roomProbe === 'window') { m.opacity = wr.opacity; roomProbe.setBoost(m, wr.scale); }
  }
  hitch.phase('update');
  if (hitch.enabled) Object.assign(hitch.frameInfo, { shadow: renderer.shadowMap.needsUpdate, mirror: mirror ? (reflectors().find((m) => m.r.visible)?.name || 'yes') + (mirrorSkip ? ' (held)' : '') : '', quality: quality.level,
    yaw: Math.round(camera.rotation.y * 180 / Math.PI), at: `${camera.position.x.toFixed(1)},${camera.position.z.toFixed(1)}` });
  let drewView = false;
  if (!warm.blocksView) {
    if (viewDue && (testMode?.wantsFrame() ?? true)) {
      frameDiag.lastShadow = renderer.shadowMap.needsUpdate ? 1 : 0; // #1628: this frame's renderer.info totals include the shadow pass (crash heartbeat `gl3.sf`)
      const third = scooterChaseOn || crash.active || !!death.scene || jetpack.seen, camKids = third || flightCamera.saved ? camera.children.filter((o) => o.visible) : null; // #2229: the chase view: no first-person hands / held things
      camKids?.forEach((o) => { o.visible = false; });
      if (reactionCam.active || third) ghosts.showSelf(true);
      else ghosts.showRestBody(rest, noSelfBody || flightCamera.saved ? null : { reaction: false, swim: !!player.swim, riding: !!player.riding, flying: player.flying, climbing: !!player.climb, swinging: !!(player.swing || player.fling), falling: fall.active, gym: false });
      try { renderer.render(scene, camera); }
      finally { if (!reactionCam.active) ghosts.showSelf(false); camKids?.forEach((o) => { o.visible = true; }); } // #2080: no stale body in picking/menu/next view
      reportCapture.afterRender();
      idleGpu.update();
      drewView = true;
      lastViewDraw = f0;
    } else {
      scene.updateMatrixWorld(); // (#703: `&test=lazy` draws only on request)
      if (configureView.open && !viewHidden) configureView.draw(); // #3484: the piece alone
    }
    if (!startupSceneReady) {
      startupSceneReady = true;
      if (window.__lundenLoading) { // #3547: where a slow start spends its time: the console, and the crash report's `start`
        window.__lundenLoading.viewAt = performance.now();
        console.info(`Starten tog ${(performance.now() / 1000).toFixed(1)} s: ${window.__lundenLoading.steps.map((x) => `${x.name} ${(x.at / 1000).toFixed(1)}`).join(', ')}; ${renderer.info.programs?.length ?? 0} program`);
      }
      document.documentElement.classList.remove('resuming');
      hideLoading(); // the full scene is now on the canvas; sliced uploads never show through the cover
    }
  }
  flightCamera.restore(camera);
  const warmDone = warm.done, sceneReady = startupSceneReady, overlayHidden = overlay.hidden, docVisible = !document.hidden, portraitClear = !portraitCover.matches;
  const fpsActive = warmDone && sceneReady && overlayHidden && docVisible && portraitClear;
  const fpsWhyNot = !warmDone ? 'warmup' : !sceneReady ? 'startup' : !overlayHidden ? 'overlay' : !docVisible ? 'hidden' : !portraitClear ? 'portrait' : '';
  showFrameRate(performance.now(), drewView, fpsActive, { warmDone, sceneReady, overlayHidden, docVisible, portraitClear, whyNot: fpsWhyNot });
  hitch.phase('render');
  hitch.intervals.complete(hitch.end());
  const fMs = lastFrameMs = performance.now() - f0;
  if (fMs > frameDiag.ms) Object.assign(frameDiag, { ms: fMs, progs: (renderer.info.programs?.length ?? 0) - p0, shadow: renderer.shadowMap.needsUpdate ? 1 : 0, warm: warm.detail });
  if (perfEl) showPerf();
}
const testMode = makeTestController(TEST, { renderer, quality, levels: QUALITY.levels, render: () => renderer.render(scene, camera) }); // null outside `&test`
// Capture callback entry before Clock/warm-up/quality can reset or clamp elapsed time.
const intervalState = () => ({ startup: !startupSceneReady, warmup: !warm.done,
  paused: !overlay.hidden, background: document.hidden,
  covered: lowMemory && portraitCover.matches });
hitch.intervals.metadata = () => {
  const gl = renderer.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info');
  return { build: BUILD, source: 'animation-callback-entry/performance.now',
    gpu: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    contextLost: gl.isContextLost(), acceleration: 'Check chrome://gpu; renderer string alone is not proof',
    viewport: { width: innerWidth, height: innerHeight, dpr: devicePixelRatio,
      renderWidth: renderer.domElement.width, renderHeight: renderer.domElement.height },
    quality: quality.level, auto: quality.diagnostics(), pinned, lowMemory, resources: resourceProfileInfo(), test: TEST, warmup: warm.detail,
    scenario: Object.fromEntries(['time', 'month', 'day', 'freeze', 'weather', 'mess', 'life']
      .filter(k => params0.has(k)).map(k => [k, params0.get(k)])) };
};
if (perfEl) hitch.intervals.start();
document.addEventListener('visibilitychange', () => hitch.intervals.note({ background: true }));
// Menu changes can occur between callbacks (including a complete pause/resume).
if (perfEl) new MutationObserver(records => {
  if (!overlay.hidden || records.some(r => r.oldValue === null)) hitch.intervals.note({ paused: true });
}).observe(overlay, { attributes: true, attributeFilter: ['hidden'], attributeOldValue: true });
renderer.setAnimationLoop(() => {
  if (hitch.intervals.running) hitch.intervals.callback(performance.now(), intervalState());
  frame(clock.getDelta());
});

// --- "new version published" notice ------------------------------------
const updateEl = document.getElementById('update');
const updateHint = document.getElementById('update-hint');
let latestVersion = null;
function showUpdate(version = latestVersion) {
  latestVersion = version;
  updateHint.textContent = locked
    ? 'Tryck Esc för att släppa musen och ladda sedan om sidan.'
    : 'Ladda om sidan för att se den.';
  updateEl.hidden = false;
}
/** Verify whether the target HTML is published before reloading, avoiding stale shells (#1878). */
async function checkPublishedHtml(targetVersion, url = location.href, fetcher = globalThis.fetch) {
  if (BUILD === 'dev' || !targetVersion) return true;
  try {
    const next = new URL(url);
    next.searchParams.set('v', targetVersion);
    const r = await fetcher(next.href, { cache: 'no-store' });
    if (!r.ok) return false;
    const html = await r.text();
    const stamp = html.match(/src="src\/(?:bootstrap|main)\.js\?v=([^"&]+)"/)?.[1];
    return stamp === targetVersion;
  } catch {
    return false;
  }
}
/** Construct cache-busted update URL that preserves existing parameters (#1878). */
function prepareUpdateUrl(targetVersion, url = location.href) {
  const next = new URL(url);
  next.searchParams.set('v', targetVersion ?? Date.now());
  next.searchParams.set('_update', Date.now());
  return next.href;
}
/** Button that also reacts to the touch being lifted (some phones never send the click to these
 * fixed buttons over the canvas, #41); runs once per press. */
function onTap(el, fn) {
  let done = false;
  el.addEventListener('pointerdown', () => { done = false; });
  el.addEventListener('pointerup', (e) => { if (e.pointerType !== 'mouse' && !done) { done = true; fn(); } });
  el.addEventListener('click', () => { if (!done) fn(); done = false; });
}
// reload to a fresh URL, so neither the browser's nor GitHub Pages' cache hands back the old page
/** Where the visitor is, for a reload: place, view, mute, mode (none = still on the first start screen), the build. */
const placeNow = (keepRoom = true) => {
  if (player.inPlayroom && keepRoom) { // a reload of the same tab (#1572): back inside the room, same spot and view; resumeAt re-enters it
    return { x: player.pos.x, z: player.pos.z, feetY: player.pos.y, yaw: camera.rotation.y, pitch: camera.rotation.x, room: true, hour: day.hour, month: day.month, muted: isMuted(), fullscreen: !!document.fullscreenElement, build: BUILD, mode: isPhoneDevice() ? 'touch' : (activeMode ?? (touch.enabled ? 'touch' : locked ? 'mouse' : (!armEl.hidden || played) ? 'mouse' : undefined)) };
  }
  if (player.inPlayroom) { const o = Playroom.outsideSpot; return { x: o.x, z: o.z, feetY: groundY(o.x, o.z), yaw: o.yaw, pitch: 0, hour: day.hour, month: day.month, muted: isMuted(), fullscreen: !!document.fullscreenElement, build: BUILD, mode: isPhoneDevice() ? 'touch' : (activeMode ?? (touch.enabled ? 'touch' : locked ? 'mouse' : (!armEl.hidden || played) ? 'mouse' : undefined)) }; } // a reload inside the children's room (#1319): back out at the playhouse door
  const slideStanding = slideRide.savePlace();
  const p = slideStanding ?? (player.riding ? player.bicycleSavePlace() : player.pos);
  if (!p) return null; // no safe standing save: retain the earlier session/default start, never saddle feet
  return { x: p.x, z: p.z, feetY: slideStanding ? slideStanding.y : player.riding ? p.y : player.restY(), yaw: camera.rotation.y, pitch: camera.rotation.x,
    hour: day.hour, month: day.month, muted: isMuted(), fullscreen: !!document.fullscreenElement, build: BUILD,
    mode: isPhoneDevice() ? 'touch' : (activeMode ?? (touch.enabled ? 'touch' : locked ? 'mouse' : (!armEl.hidden || played) ? 'mouse' : undefined)) };
};
function saveCurrentResume(extra) { const p = placeNow(); if (p) saveResume({ ...p, ...extra }); }
// F5 carries on (#203): the place goes to this tab's sessionStorage every 2 s and when the page goes away
const keepSession = () => { const p = played && !resetHome.going && placeNow(); if (p) saveSession(player.riding || hasRestoredBicycleHand() ? { ...p, world: keepWorld() } : p); };
setInterval(keepSession, 2000);
window.addEventListener('pagehide', keepSession);
// #3477: the look and the place go to the account (src/account.js)
const keepAccount = (leaving = false) => account.tick(played && !resetHome.going && !lifeDev() && !at ? placeNow(false) : null, leaving === true);
setInterval(keepAccount, ACCOUNT.tick);
window.addEventListener('pagehide', () => keepAccount(true));
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') keepAccount(true); });
function savePlayerWorld() {
  if (resetHome.going || lifeDev()) return false;
  const p = placeNow(false); // a later new visit starts outside the playhouse door, never inside the room (#1572)
  if(!p)return false;localStorage.setItem('lunden.playerWorld', JSON.stringify({ ...p, mode: undefined, playerSnapshot: true, world: keepWorld() }));return true;
}
const persistPlayerWorld = () => { try { savePlayerWorld(); } catch { /* keep earlier record if storage is full */ } };
window.addEventListener('pagehide', persistPlayerWorld);
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') persistPlayerWorld(); });
window.addEventListener('pagehide', () => { if (life.dirty) life.flush(); }); // the life sim's stock (#371)
document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') keepSession(); });
// Ctrl+W by mistake (#274): the browser keeps Ctrl+W to itself, so while a visit runs (not on the start screen) leaving
// the page asks first; the page's own reloads (a new version, "Ladda om") set `reloading` and go through
let reloading = false;
// F5 / Ctrl+R mid-visit is a reload that carries on (#203), not leaving: no question for it (the browser's own reload
// button cannot be told from closing the tab, so that one still asks)
window.addEventListener('keydown', (e) => {
  if (e.code === 'F5' || (e.code === 'KeyR' && (e.ctrlKey || e.metaKey))) reloading = true;
}, true);
window.addEventListener('beforeunload', (e) => {
  if (reloading || !played || !overlay.hidden) return;
  e.preventDefault();
  e.returnValue = '';
});
// In fullscreen made by the page (Touch start, a resumed fullscreen visit) Chromium lets it take the game keys, Ctrl+W too
const GAME_KEYS = ['KeyW', 'KeyA', 'KeyS', 'KeyD', 'KeyC', 'KeyE', 'KeyQ', 'KeyF', 'KeyT', 'KeyM', 'Space', 'Tab',
  'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'];
document.addEventListener('fullscreenchange', () => {
  if (document.fullscreenElement) navigator.keyboard?.lock?.(GAME_KEYS).catch(() => {});
  else navigator.keyboard?.unlock?.();
});
// "Återställ" (#303): asks first, then every local 'lunden.*' key but the whitelist goes (reset.js, RESET_KEEP: never
// the cloud's queue, drawings, the score, the name or the character's look, #1148) and the page reloads clean — no resume or F5 record, so it is a
// fresh first visit: START, the real time, everything shut, off and at home. The new page says "Hemmet är återställt".
const resetEl = document.getElementById('reset-confirm');
const resetHome = {
  going: false,
  go(url) { location.replace(url); }, // (tests replace this)
  ask() { resetEl.hidden = false; },
  cancel() { resetEl.hidden = true; },
  confirm() {
    if (this.going) return;
    this.going = true; // no F5 record on the way out (keepSession)
    reloading = true; // no "leave the page?" question
    resetEl.hidden = true;
    showOverlay(false);
    tasks.forgetHome(); // kept with the score (RESET_KEEP), but the new home has a clean hall (#3540)
    clearLocalHome();
    const mode = activeMode || (isPhoneDevice() || lastPointerType === 'touch' ? 'touch' : 'mouse');
    try { sessionStorage.setItem(RESET_HIDE_MENU, mode); } catch {}
    this.go(location.href);
  },
};
// Call close directly in the user gesture. Ordinary browser tabs may refuse it;
// keep the menu usable and explain how to close manually in that case.
// Desktop, including an installed app, keeps Quit; mobile and the chosen touch
// mode hide it. Touch capability alone must not hide a hybrid computer's mouse menu.
updateAppMenu();
new MutationObserver(updateAppMenu).observe(document.getElementById('install-btn'), { attributes: true, attributeFilter: ['hidden'] });
onTap(document.getElementById('quit'), () => {
  keepSession();
  if (life.dirty) life.flush();
  window.close();
  setTimeout(() => { if (!window.closed) document.getElementById('quit-help').hidden = false; }, 300);
});
onTap(document.getElementById('reset-home'), () => resetHome.ask());
onTap(document.getElementById('reset-no'), () => resetHome.cancel());
onTap(document.getElementById('reset-yes'), () => resetHome.confirm());
document.addEventListener('keydown', (e) => {
  if (e.code === 'Escape' && !resetEl.hidden) { e.preventDefault(); resetHome.cancel(); }
  else if (e.code === 'Escape' && leaderboard?.lbDialog && !leaderboard.lbDialog.hidden) { e.preventDefault(); leaderboard.closeLeaderboardDialog(); }
  else if (e.code === 'Escape' && leaderboard?.dialog && !leaderboard.dialog.hidden) { e.preventDefault(); leaderboard.handleSkip(); }
  else if (e.code === 'Escape' && !statsEl.hidden) { e.preventDefault(); showStats(false); }
});
const resetDone = takeResetDone();
const resetHideMode = takeResetHideMenu();
if (resetDone) {
  document.getElementById('reset-done').hidden = false;
  if (resetHideMode) {
    showOverlay(false);
    const useTouch = isPhoneDevice() || resetHideMode === 'touch';
    if (useTouch) {
      activeMode = 'touch';
      touch.enabled = true;
      if (armEl) armEl.hidden = true;
    } else {
      activeMode = 'mouse';
      if (armEl) armEl.hidden = false;
    }
  }
}
let updateBusy = false;
onTap(document.getElementById('update-reload'), async () => {
  if (updateBusy) return;
  const target = latestVersion ?? BUILD;
  updateBusy = true;
  updateHint.textContent = 'Hämtar uppdateringen…';
  const ready = await checkPublishedHtml(target);
  if (!ready) {
    updateBusy = false;
    updateHint.textContent = 'Uppdateringen förbereds fortfarande på servern. Försöker igen om en stund…';
    return;
  }
  reloading = true;
  saveCurrentResume({ build: null, world: keepWorld() }); // a new version for sure; the world as it is (#277)
  location.replace(prepareUpdateUrl(target));
});
onTap(document.getElementById('update-close'), () => { updateEl.hidden = true; updateBusy = false; });
document.addEventListener('pointerlockchange', () => { if (!updateEl.hidden) showUpdate(); });
// A new version (#192): no button to press — once the visitor has been still for a moment (no keys, stick, mouse
// or touch, not walking, no panel open, no music playing, nothing time-bound going on) "Uppdateras om 5 … 1" counts
// down at the top (#277); any input or movement cancels it ("Uppdatering avbruten") and the stillness starts over.
// Then the picture fades out, the place and the world's state (keep.js: the car on its way, what you hold, doors,
// lamps, sitting, the clock …) are saved and the new version loads; it fades back in where they were with "Ny version
// laddad". Never still for AUTO_RELOAD.fallback s: the old notice with its "Ladda om" button.
const fadeEl = document.getElementById('fade');
const countEl = document.getElementById('countdown');
const autoReload = {
  version: null, still: 0, since: 0, going: false, count: null, cancelT: 0, last: new THREE.Vector3(),
  go(url) { location.replace(url); }, // (tests replace this)
  poke() { this.still = 0; if (this.count !== null) this.cancel(); },
  /** Input or movement during the countdown: called off, said so briefly. */
  cancel() {
    this.count = null; this.still = 0;
    countEl.textContent = 'Uppdatering avbruten';
    countEl.hidden = false;
    clearTimeout(this.cancelT);
    this.cancelT = setTimeout(() => { if (this.count === null) countEl.hidden = true; }, AUTO_RELOAD.cancelled * 1000);
  },
  /** Something time-bound that a reload would cut short (and keep.js does not keep): wait for it to end. */
  get waiting() {
    return !!(jetpack.flying || player.climb || world.lids.find((l) => l.kind === 'coffee')?.isOpen || microwave?.running || chicken?.smoking || (world.hob?.on && pan?.onHob)
      || airFryer.running || toaster?.toasting || life.runner.busy || dishProg?.running || grill.on || turbo.active || car.radio.playing || ball.flying || nests.talking);
  },
  update(dt) {
    if (!this.version || this.going) return;
    const moved = player.pos.distanceTo(this.last) > 0.01;
    this.last.copy(player.pos);
    const busy = rearrange.selected || rearrange.saving || moved || player.keys.size || touch.analog.x || touch.analog.y || reading || drawing.active || sonos.playing || this.waiting;
    if (busy) { if (this.count !== null) this.cancel(); this.still = 0; } else this.still += dt;
    if ((performance.now() - this.since) / 1000 > AUTO_RELOAD.fallback && updateEl.hidden) showUpdate(this.version);
    if (this.count === null) {
      if (this.still < AUTO_RELOAD.still) return;
      this.count = AUTO_RELOAD.countdown;
      clearTimeout(this.cancelT);
      countEl.hidden = false;
    }
    this.count -= dt;
    if (this.count > 0) { countEl.textContent = `Uppdateras om ${Math.ceil(this.count)}`; return; }
    this.count = null;
    countEl.hidden = true;
    this.going = true;
    fadeEl.style.transition = `opacity ${AUTO_RELOAD.fade}s`;
    fadeEl.hidden = false;
    void fadeEl.offsetWidth; // (a reflow, so the change of opacity is animated)
    fadeEl.style.opacity = '1';
    setTimeout(async () => {
      const ready = await checkPublishedHtml(this.version);
      if (!ready) {
        this.going = false;
        fadeEl.style.opacity = '0';
        setTimeout(() => { fadeEl.hidden = true; }, AUTO_RELOAD.fade * 1000);
        this.cancel();
        return;
      }
      saveCurrentResume({ build: null, world: keepWorld() }); // a new version for sure; the world as it is (#277)
      reloading = true;
      this.go(prepareUpdateUrl(this.version));
    }, AUTO_RELOAD.fade * 1000 + 50);
  },
};
for (const ev of ['keydown', 'mousedown', 'pointerdown', 'wheel']) window.addEventListener(ev, () => autoReload.poke(), { capture: true, passive: true });
window.addEventListener('mousemove', (e) => { if (Math.abs(e.movementX) + Math.abs(e.movementY) > 2) autoReload.poke(); }, { passive: true });
watchForUpdates((v) => { autoReload.version = v; autoReload.since = performance.now(); autoReload.still = 0; });

// After "Ladda om" mid-visit (#181): no start screen. Touch plays at once (sound and fullscreen wait for the
// first touch: they need a gesture); mouse & keyboard gets the "Klicka för att fortsätta" cover (pointer lock
// needs a click). A short "Ny version laddad" fades out at the top. F5 carries on the same way from the tab's running
// record (#203), with the note only when the build changed; a new visit finds no record.
const reloadedEl = document.getElementById('reloaded');
const RELOAD_NOTE_S = 3; // seconds the "Ny version laddad" note stays before it fades
function continueAfterReload(r) {
  played = true;
  if (r.build !== BUILD) { // fade back in from the dark the page left in (#192)
    fadeEl.style.transition = 'none'; fadeEl.style.opacity = '1'; fadeEl.hidden = false;
    void fadeEl.offsetWidth;
    fadeEl.style.transition = 'opacity 0.6s'; fadeEl.style.opacity = '0';
    setTimeout(() => { fadeEl.hidden = true; }, 900);
  }
  if (r.muted && !isMuted()) updateMute(toggleMuted());
  const useTouch = isPhoneDevice() || r.mode === 'touch';
  if (useTouch) {
    armEl.hidden = true;
    activeMode = 'touch';
    touch.enabled = true;
    showOverlay(false);
    window.addEventListener('pointerdown', () => {
      initAudio();
      if (r.fullscreen) document.documentElement.requestFullscreen?.().then(() => screen.orientation?.lock?.('landscape')).catch(() => {});
    }, { once: true, capture: true });
  } else {
    activeMode = 'mouse';
    overlay.hidden = true;
    armEl.hidden = false; // the next click takes the mouse (pointer lock needs a gesture)
  }
  if (r.build === BUILD) return; // F5 on the same version: straight back in, no note (#203)
  reloadedEl.hidden = false;
  reloadedEl.classList.remove('gone');
  setTimeout(() => reloadedEl.classList.add('gone'), RELOAD_NOTE_S * 1000);
  setTimeout(() => { reloadedEl.hidden = true; }, RELOAD_NOTE_S * 1000 + 700);
}
// the world's state for a reload made by the page (#277, keep.js): what each part needs
const keepApp = { fishing, squirrels, santa, christmasGifts, bicycleStow: { fruit, fish, fries, chicken }, life, jetpack, suit, car, world, lights, day, grill, sonos, patio, holdables, cups, beer, chicken, scene, rest, cat, BREEDS, VARIANTS,
  sitAt: (target, spot, stand) => sitAt(target, spot, stand, true) };
Object.assign(keepApp.bicycleStow, { miele, heldDrawing, drawing: heldDrawing, toiletPaper, paper: toiletPaper });
function keepWorld() { try { return saveWorld(keepApp); } catch (e) { console.warn('keep', e); return null; } }
// Phone: a restored WebGL context reloads the page, because textures freed after upload (#628) would re-upload blank. Same
// build, so no "Ny version" note; the place and the world come back as after "Ladda om".
const glReload = () => {
  reloading = true;
  saveCurrentResume({ world: keepWorld() });
  location.reload();
};
// A second loss within 60 s is not reloaded automatically (loop guard); the scene is then broken (walls as see-through
// edges, #1128), so ask the visitor to reload with one tap instead of leaving it like that.
const glLostEl = document.getElementById('gl-lost');
onTap(document.getElementById('gl-lost-reload'), glReload);
reloadOnContextRestore(renderer.domElement, glReload, () => { glLostEl.hidden = false; });
if (resumeOk && (resumed.mode || resumed.playerSnapshot) && resumed.world) loadWorld(keepApp, resumed.world); // mid-visit only: the game's clock too (a new visit: real time, #143)
quietStored(); // (a TV that was on before the reload, now in Förrådet)
if (resumeOk && resumed.mode) continueAfterReload(resumed);
// &life (#365): the life simulator's developer scenario — a cleared worktop, a few test things, never saved (life.js)
if (lifeDev()) devScenario({ life, world, holdables, cups, things, milk, fish, fries, fruit, airFryer, beer, cat, day, player, camera, at: !!at, timeGiven: params0.has('time'), keepOpen: params0.has('open') });
if (startupSceneReady) document.documentElement.classList.remove('resuming'); // the page is ready: off with the "Laddar…" cover (#222)
hideLoading();

// #1626: which panel covers the game, so a report's 10 fps (LOW_MEMORY.coveredFrameMs) names its cause; null while playing
const openPanel = () => !overlay.hidden ? 'menu' : !reading ? (lowMemory && portraitCover.matches ? 'portrait' : null)
  : !noteEl.hidden ? 'note' : !terminal.hidden ? 'terminal' : !tasks.modalEl.hidden ? 'tasks' : !binderEl.hidden ? 'binder'
  : storageView.open ? 'storage' : configureView.open ? 'configure' : clockPanel.open ? 'clock' : sonos.open ? 'sonos' : calPanel.open ? 'calendar' : blindPanel.open ? 'blind' : book.reading ? 'book'
  : viewing ? 'poster' : isAvatarCustomizerOpen() ? 'avatar' : cinema.open || computerHub.open || tvMedia.open ? 'video' : 'other';
crashlog.attach({ renderer, bufferBytes, camera, quality, player, world, sun, scene, mirrorTarget, frameDiag, viewportBinding, panel: openPanel }); // what the crash heartbeat shows (#629)
// handle for tests/debugging (tools/touchtest.html, tools/perfcount.html)
window.__app = { vehicleSync, digging, hedgehogs, showBlind, flightCamera, death, crash, idleGpu, scooters, screwdriver, scooterFx: { get slow() { return scooterSlow; }, get chase() { return scooterChaseOn; } }, sunDust, roofSteam, curtainWind, valleyVeils, showerMoisture, roomProbe, riverFlora, riverDrift, mussels, diveAir, sharkHunt, picnicSync, roofPicnic, football, sharedFish, ghosts, outdoorGym, ducks, medals, squirrels, outdoorCats, footprints, riverFish, fishing, fishQuest, balloon, billiardCues, cueRack: playroom.cueRack, popcornTubs, santa, santaTV, christmasGifts, colorFrustum, siteInstances, computerHub, tvMedia, phoneFrustum, slideRide, cinema, flare, outdoorSpot, paddock, birds, microwave, carLodState, showFireworks, newYear, sausages, frameRate, fpsDiag: { events: fpsDiagEvents, get active() { return lastFpsActiveState; }, get whyNot() { return lastFpsActiveReason; } }, testMode, visitLights, power, olofDriver, beerCans, frame, hitch, warm, christmas, plantWind, cheats, cheatNote, showCheatNote, beerShelf, hallCare, bedCare, tableSetting, watering, laundry, compass, showOverlay, resumeFromMenu, interactionOutline, eggs, cookStores, vesselBusy, configureView, showConfigure, isPhoneDevice, get activeMode() { return activeMode; }, set activeMode(v) { activeMode = v; }, rearrange, showTerminal, quality, adaptResolution, loadingEl, hideLoading, dropoff, dishProg, handWash, click, clickIsE, toiletPaper, lifeStores, placement: { ghost: itemGhost, ring: placeGhost, turn: turnPlacement, target: () => (focused?.kind === 'place' ? focused : null) }, jetpack, suit, toaster, life, combat, choices, runChoice, moveChoice, focus: () => ({ focused, focusPoint, raycaster }), fall, todo, tasks, showTaskNote, coffeeJar, miele, fireworks, nests, lightModes, fruit, resetHome, bump, fries, keepWorld, countEl, airFryer, blinds, blindPanel, showBlind, pingping, breaker, weather, snowCover, snowState, frostCover, greet, ball, hoop, hand, totalScore, leaderboard, turbo, grill, autoReload, smokeAlarm, cloud, detail: () => detail, secret, sillPots, takeDownPoster, throwPoster, showPoster, balls, car, sonos, showSonos, milk, fridge, fish, posters, heldDrawing, takeDrawing, chicken, pan, reloadedEl, things, realNow, timeSync, goToStart, beer, book, showBook, reflectors, updateReflections, target, marks, remote, toggleFurniture, calendar, calPanel, showCalendar, drawing, beginDraw, endDraw, cups, toys, heldItem, stairHeight, stairUnderside, stats, saber, rest, standUp, renderer, scene, player, world, camera, touch, step, showUpdate, cat, useDoor, use, note, showNote, measure, taps, bestiary, bestiaryPhotos, bestiaryImages, bestiaryRegistry:registry, catCards, catCardsLoaded, binderPanel, showBinder, lights, day, windowLight, wallClock, clockPanel, showClock, patio, vacuum, cloth, BREEDS, VARIANTS, avatarCustomizer: { open: openAvatarCustomizer, close: closeAvatarCustomizer, isOpen: isAvatarCustomizerOpen, getLook: () => ghosts.myLook, setLook: setMyLook }, openAvatarCustomizer, closeAvatarCustomizer, isAvatarCustomizerOpen, checkPublishedHtml, prepareUpdateUrl };
