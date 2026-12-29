"""Build L1007's crumbs and dust, the stick vacuum's suction (#2900; src/mess.js, src/vacuum.js) and the dishcloth's wipe
(#2901; src/cloth.js, src/dishes.js rinseCloth / wipeWorktop).

    run-python.ps1 tools/unreal-engine/python/build_mess.py [<measurements.json>] [--force | --check]

measurements.json interaction.mess (export-mess.js) carries LIFE_MESS (per kind max, size, the merge distance, the dust
rule), the dust candidates (the web's own dust rule sampled on a grid: reachable floor near a wall, with its room) and the
vacuum's floor head in its model's frame. The vacuum itself is a loose carry thing of the l1007 zone (`furn_vacuum_l1007`).
This builder makes Generated/Kitchen/Level_l1007_mess with one BP_LundenMess actor and a pool of flat spot planes per kind
(index 0 crumb, 1 dust; smears have no source in Unreal yet):
  AddMess(Kind, Location, Amount, Room, Surf) -> Spot
                 src/mess.js add: a spot of the kind within MergeCm on the same height (3 cm) grows, else a new one, else
                 (the kind full) the nearest one grows. Surf 0 floor, 1 worktop (a cut: shared beside the board), 2 table,
                 3 worktop (a bite: shared where it is). The hook for the eating flows.
  BiteCrumb(Held, Feet) -> Spot
                 #2900, src/mess.js fromEvent 'bite': a bite's crumb (LIFE_MESS.per.bite) on the highest hard top
                 (interaction.carry.surfaces, the web's !soft world.cupSurfaces) under the held food within 75 cm
                 (surfaceUnder(d.pos, 0.75)), a worktop when it lies in a cloth worktop box (userData.worktop), else a
                 table; with no top under it at the eater's feet (Feet, on the floor).
  TakeAt(Location, Radius, Tops, Limit, Walls) -> Amount
                 src/vacuum.js: every floor spot (Tops: every worktop or table spot) within Radius (horizontally, 30 cm in
                 height) is taken whole up to Limit (the vacuum's dust bin room: the last one only in part, #2900); with
                 Walls a spot across a wall of the level is left (Crosses: src/vacuum.js crosses, the level's
                 wallSegments from interaction.drawings.walls).
  Dust()         src/mess.js dust: one bit in a random candidate's room; a room with dust.perRoom spots grows one of them.
  ToggleHeld(Held, HasHeld) -> Used
                 BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, mess_hand.py): the vacuum in the hand starts or
                 stops (the web's use(): "Starta" / "Stäng av"); the dishcloth in the hand goes to ClothClick.
  ClothClick() -> Used
                 #2901, the dishcloth's use ("Torka"): aimed at a wash tap (LIFE.wash.taps) a closed tap is turned on and a
                 running one rinses the cloth (Wipes 0, src/dishes.js rinseCloth); aimed at a top (the hand's FindSpot) the
                 clean cloth wipes there (Cloth.wipe: Wipes + 1, TakeAt within the cloth's radius, Wiped, WipeCount) and a
                 wipe on a kitchen worktop (main.js life.worktopAt) completes resetKitchen.wipe; a dirty cloth (MaxWipes)
                 wipes nothing until rinsed.
                 #2900: in a shared room the wipe takes the room's top spots instead (SharedWipe: `shared lw` to the
                 Launcher, which takes them from the room view and sends the room their negative amounts, as the web's
                 MessShare does after Mess.take).
  CleanUp(Everything)
                 #2837: the chat's cleaning codes (src/cheatclean.js): every spot gone, the dust clock and the cloth's
                 wipes back to 0, saved. shared_commands.py calls it.
  Tick           dust every dust.every s of play; while running and held, the head (the vacuum's transform x HeadLocal)
                 sucks up spots, raises Vacuumed and completes snackClean.crumbs (src/tasks.js 'vacuumed').
  Dust bin       #2900 (src/vacuum.js dustAmount, in memory as the web's): what the vacuum takes fills DustBin up to
                 DustCapacity; a full bin takes nothing and says "Dammbehållaren är full" once (FullNote) until emptied at
                 a bin under the sink (BP_LundenWaste.EmptyVacuum). MeterTick shows WBP_LundenVacuumMeter (index.html
                 #vacuum-hud) at the top left while the vacuum is in the hand.
  Sounds         #2900 (mess_audio.py): the attached motor sweeps in pitch as it starts and stops; sfx.vacuumSlurp
                 at the head when it sucks something up; sfx.click when it is switched on or off.
  Look           #2900 (src/vacuum.js): the dock's blue charging LED lights while the vacuum stands in its dock (LedTick);
                 every suck-up bursts eight pale bits round the head that are drawn into it (Burst, BitTick: SlurpParticles);
                 a room whose floor spots the vacuum took is announced on the badge line when its last spot is gone
                 ("Rent i köket!", RoomCheck: cleanRoomName and hadMessRooms). A spot added without a room (the eating flows'
                 Room -1) takes the room of the nearest dust candidate on its level (*assumption*: Unreal has no roomAt).
Save: the active player's KitchenValues keep l1007.mess.n and l1007.mess.<i>.k / .x / .y / .z / .a / .o / .r / .s (kind,
place, amount, turn, room, surface) and l1007.cloth.wipes (#2901). Återställ hemmet clears KitchenValues. The hand's own save keeps the vacuum's place.
Build before build_hand.py.
"""

import hashlib
import inspect
import json
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
from build_network import join  # noqa: E402
import build_stats  # noqa: E402  #2900
import mess_audio  # noqa: E402  #2900
import say_hud  # noqa: E402  #2900: the clean-room badge
from build_network_peers import local_value, split as split_text, string_eq  # noqa: E402
import source_parts  # noqa: E402  #3334
import versioned_guard  # noqa: E402  #3273

PATH = "/Game/Lunden/Kitchen/BP_LundenMess"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_mess"
FOLDER = "/Game/Lunden/Kitchen/Mess"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
HAND_PATH = "/Game/Lunden/Player/BPC_LundenHand"
HAND = pp.class_path(HAND_PATH)
NET_PATH = "/Game/Lunden/Network/BPC_LundenNetwork"
NET = pp.class_path(NET_PATH)
ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"
ROOM = pp.class_path(ROOM_PATH)
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
CAT = pp.class_path("/Game/Lunden/Cats/BP_LundenIndoorCat")
TAP = pp.class_path("/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor")  # #2901: the kitchen tap (build_dishes.py)
CLOTH_KEY = "l1007.cloth.wipes"
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
KEY = "l1007.mess."
# #2900: src/mess.js fromEvent 'bite': this.surfaceUnder(d.pos, 0.75), a ray from 5 cm over the held food down 75 cm more
BITE_DOWN_CM, BITE_UP_CM = 75.0, 5.0
# #2900: src/mess.js TEXTURES.dust colours (sRGB 0-255): the puffs rgba(128,124,118, ...) and the threads rgba(110,106,100, ...)
DUST_PUFF, DUST_THREAD = (128, 124, 118), (110, 106, 100)
DUST_REACH = 0.75  # the tuft fades out at this share of the plane's half width (the web's puffs reach about 0.72; our pick)
FLOOR_LIFT_CM = 2.0  # a floor spot is drawn this far over the level's floor height: the imported floor finish is 1.7 cm (#2900 PIE trace)
REPO = PROJECT.parents[1]
# #2900: src/vacuum.js led.position.set(V.x, V.dock - 0.25, V.z - 0.101) with CLEANING.vacuum.dock 1.18, in the vacuum model's
# frame (x, -z, y in cm); its colour 0x2a6bff, emissive 0x3a8cff at 2.5, a 4 mm sphere. Guarded by web_guard().
LED_LOCAL_CM = (0.0, -10.1, 93.0)
LED_SOURCES = (("src/vacuum.js", "led.position.set(V.x, V.dock - 0.25, V.z - 0.101);"),
               ("src/vacuum.js", "new THREE.SphereGeometry(0.004, 8, 6)"),
               ("src/config.js", "vacuum: { x: 4.20, z: 6.609, dock: 1.18,"))
# src/vacuum.js SlurpParticles.burst: eight bits 5..23 cm round the head, 1 cm up, drawn to 6 cm over it in 0.20..0.32 s
BITS, BIT_CM = 8, 3.0  # (the web's points are 4.5 cm sprites with a soft edge; a 3 cm sphere here, shrinking as it fades)
CLEAN_ROOM_SHA = "0031c0a613a55e73f5ad98131be28e2187fcc51aa87694d1680c94a6ceab765d"  # src/vacuum.js cleanRoomName, ported below
SWEEP_SPEED_M_S = 3.0
SWEEP_WIDTH_M = 0.25
CAT_RANGE_CM, CAT_HEIGHT_CM = 320.0, 150.0
FIELDS = ("k", "x", "y", "z", "a", "o", "r", "s")
SHARED_SPOT = (("Kinds", pp.INT), ("Locs", pp.VEC), ("Amts", pp.REAL), ("Rots", pp.REAL), ("Surfs", pp.INT))
VARIABLES = {**{"Shared" + name: pp.array(kind) for name, kind in SHARED_SPOT},
             "SharedMessActive": pp.BOOL, "SharedMessFirst": pp.BOOL, "SharedMessSession": pp.STRING, "SharedMessPacket": pp.STRING,
             "SharedMessToken": pp.STRING, "SharedVacuumLocations": pp.array(pp.VEC),
             "SharedVacuumHandles": pp.array(pp.INT), "SharedVacuumId": pp.STRING, "SharedVacuumSyncAt": pp.REAL,
             "SharedVacuumToken": pp.STRING, "SharedVacuumLimit": pp.INT, "SharedVacuumPoint": pp.VEC,
             "SharedVacuumArea": pp.REAL, "SharedTravel": pp.REAL, "HadSharedHead": pp.BOOL,
             "SharedWipePacket": pp.STRING,
             "Kinds": pp.array(pp.INT), "Locs": pp.array(pp.VEC), "Amts": pp.array(pp.REAL), "Rots": pp.array(pp.REAL),
             "Rooms": pp.array(pp.INT), "Surfs": pp.array(pp.INT), "Pool": pp.array(ACTOR), "PoolStart": pp.array(pp.INT),
             "Max": pp.array(pp.INT), "SizeCm": pp.array(pp.REAL), "Used": pp.array(pp.INT), "Here": pp.array(pp.INT),
             "Candidates": pp.array(pp.VEC), "CandidateRooms": pp.array(pp.INT), "RoomNames": pp.array(pp.STRING),
             "Beside": pp.VEC, "BesideAt": pp.VEC, "NameRoom": pp.INT, "MergeCm": pp.REAL, "DustEvery": pp.REAL,
             "DustPerRoom": pp.INT, "DustAmount": pp.REAL, "DustT": pp.REAL, "Auto": pp.BOOL, "VacuumId": pp.NAME,
             "Vacuum": ACTOR, "HeadLocal": pp.VEC, "Head": pp.VEC, "RadiusCm": pp.REAL, "Running": pp.BOOL,
             "Vacuumed": pp.REAL, "LastHead": pp.VEC, "HadHead": pp.BOOL, "Takes": pp.INT, "Profile": pp.STRING, "Loaded": pp.BOOL, "Revision": pp.INT,
             "Near": pp.INT, "NearD": pp.REAL, "Any": pp.INT, "KindN": pp.INT, "Got": pp.REAL, "N": pp.INT, "At": pp.INT,
             "Pick": pp.INT, "FloorLiftCm": pp.REAL,
             # #2901: the dishcloth
             "ClothId": pp.NAME, "Cloth": ACTOR, "Wipes": pp.INT, "MaxWipes": pp.INT, "ClothRadiusCm": pp.REAL,
             "WorktopMin": pp.array(pp.VEC), "WorktopMax": pp.array(pp.VEC), "WashTaps": pp.array(pp.STRING),
             "Wiped": pp.REAL, "WipeCount": pp.INT, "Rinsed": pp.INT, "OnWorktop": pp.BOOL, "WipePoint": pp.VEC,
             # #2900: the vacuum's sounds (mess_audio.py): Humming the state, RunPlaying the current motor voice (None with -nosound)
             "RunSound": pp.BP.get_object_reference_type(u.SoundBase), "SlurpSound": pp.BP.get_object_reference_type(u.SoundBase),
             "ClickSound": pp.BP.get_object_reference_type(u.SoundBase),
             "RunPlaying": pp.BP.get_object_reference_type(u.AudioComponent), "Humming": pp.BOOL, "Slurps": pp.INT,
             "Clicks": pp.INT,
             # #2900: the charging LED, the slurp bits and the clean-room badge (src/vacuum.js)
             "Led": ACTOR, "LedOn": pp.BOOL, "DockLoc": pp.VEC, "Bits": pp.array(ACTOR), "BitFrom": pp.array(pp.VEC),
             "BitLife": pp.array(pp.REAL), "BitMax": pp.array(pp.REAL), "BitTo": pp.VEC, "BitT": pp.REAL, "BitA": pp.REAL,
             "BitR": pp.REAL, "BitCm": pp.REAL, "Bursts": pp.INT, "CleanTexts": pp.array(pp.STRING), "HadMess": pp.array(pp.INT),
             "HadN": pp.INT, "HadAt": pp.INT, "RoomN": pp.INT, "Room": pp.INT, "RoomD": pp.REAL, "Cleaned": pp.INT,
             "LastClean": pp.STRING,
             # #2900: the dust bin (src/vacuum.js dustAmount / dustCapacity, in memory as the web's), "Dammbehållaren är full"
             # once (FullSaid), the HUD meter (MeterShown / MeterPercent for the tests), the wall rule (each level's wall
             # segments, WallA / WallB with the level in Z; Level1Z the upper floor) and the take's room left (Left)
             "DustBin": pp.REAL, "DustCapacity": pp.REAL, "FullSaid": pp.BOOL, "FullText": pp.STRING, "FullSays": pp.INT,
             "MeterShown": pp.BOOL, "MeterPercent": pp.REAL, "WallA": pp.array(pp.VEC), "WallB": pp.array(pp.VEC),
             "Level1Z": pp.REAL, "Left": pp.REAL, "WallSkips": pp.INT,
             # #2900: the hard tops a bite's crumb lands on (BiteCrumb): each top's box (its height in both Z) and Surf
             "TopMin": pp.array(pp.VEC), "TopMax": pp.array(pp.VEC), "TopSurfs": pp.array(pp.INT), "TopZ": pp.REAL,
             "LooseTops": pp.array(pp.BOOL), "FurnitureOff": pp.BOOL,
             "TopSurf": pp.INT, "BiteAmount": pp.REAL, "Bites": pp.INT}
FUNCTIONS = ("Say", "LedTick", "Burst", "BitTick", "RoomCheck", "VacuumSound", "DrawSpot", "Redraw", "ApplySharedMess", "SyncSharedMess", "RoomNameAt", "BesideOnTop", "SendSharedCrumb",
             "SendSharedDust", "SaveMess", "AddMess", "BiteCrumb", "Crosses",
             "InReach", "TakeAt", "SendSharedVacuum", "ConfirmSharedVacuum", "SendSharedWipe", "SharedWipe", "SharedVacuumTick", "VacuumCredit",
             "SweepArea", "Dust", "DustTick", "FullNote", "MeterTick", "CountStat", "Sweep", "VacuumCat", "VacuumTick", "ClothClick", "ToggleHeld", "Setup", "CleanUp")
METER = "/Game/Lunden/Kitchen/Mess/WBP_LundenVacuumMeter"  # #2900: index.html #vacuum-hud
UMG = "/Script/UMG."


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def put(g, array, index, item):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=item, bSizeToFit=False)


def at(g, array, index):
    return g.item(g.get(array), index)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def length(g, array):
    return g.pure(A + "Array_Length", TargetArray=g.get(array))


def vz(g, vec):
    return pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=vec), "Z")


def split(g, vec):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vec)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def key(g, index, field):
    return g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=KEY, B=g.pure(S + "Conv_IntToString", InInt=index)),
                  B="." + field)


ARRAYS = ("Kinds", "Locs", "Amts", "Rots", "Rooms", "Surfs")


def sound_function(bp):
    """Start a new attached motor voice, or trigger release on the current voice."""
    g, _ = pp.function(bp, "VacuumSound")
    on = g.get("Running")
    quiet = g.branch(both(g, on, g.op("Not_PreBool", A=g.get("Humming")), valid(g, g.get("Vacuum"))))
    g.set("Humming", True)
    spawned = g.node_of(G + "SpawnSoundAttached", Sound=g.get("RunSound"),
                        AttachToComponent=g.pure("Actor:K2_GetRootComponent", target=g.get("Vacuum")),
                        LocationType="KeepRelativeOffset", bAutoDestroy=True)
    g.set("RunPlaying", pp.out(spawned, "ReturnValue"))
    stop = g.fork(quiet, 500)
    stop.branch(both(stop, stop.op("Not_PreBool", A=on), stop.get("Humming")))
    stop.set("Humming", False)
    stop.branch(valid(stop, stop.get("RunPlaying")))
    stop.run("AudioComponent:SetFloatParameter", target=stop.get("RunPlaying"), InName=mess_audio.STOP, InFloat=1.0)
    stop.set("RunPlaying", None)


def clean_room_name(room):
    """src/vacuum.js cleanRoomName (the badge when a room's last spot is vacuumed up); CLEAN_ROOM_SHA guards the port."""
    import re
    if not room:
        return "Rent i rummet!"
    for pattern, text in (("kök", "Rent i köket!"), ("vardagsrum", "Rent i vardagsrummet!"), ("hall", "Rent i hallen!"),
                          ("tvätt", "Rent i tvättstugan!"), ("badrum|wc", "Rent i badrummet!"), ("klk", "Rent i klädkammaren!")):
        if re.search(pattern, room, re.IGNORECASE):
            return text
    bedroom = re.search(r"sovrum\s*(\d)", room, re.IGNORECASE)
    return f"Rent i sovrum {bedroom.group(1)}!" if bedroom else f"Rent i {room.lower()}!"


def web_guard():
    """The web lines the LED and the room badge follow; fails when they change (port them again)."""
    for path, line in LED_SOURCES:
        if line not in (REPO / path).read_text(encoding="utf-8"):
            raise RuntimeError(f"{path} changed the vacuum's charging LED: {line}")
    text = (REPO / "src/vacuum.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("export function cleanRoomName")
    if hashlib.sha256(text[start:text.index("\n}\n", start) + 3].encode()).hexdigest() != CLEAN_ROOM_SHA:
        raise RuntimeError("src/vacuum.js cleanRoomName changed: port clean_room_name again and update CLEAN_ROOM_SHA")
    for rule in ("headPos.distanceTo(this.lastHeadPos)", f"Math.min(d, {SWEEP_SPEED_M_S:.1f} * dt) * {SWEEP_WIDTH_M}",
                 "if (swept > 0) bump('vacuumed', swept);", "this.mess.total({ room: rm, level: lvl }) === 0",
                 "bump('cleanRoom', 1, rk);"):
        if rule not in text:
            raise RuntimeError(f"src/vacuum.js changed the vacuum statistics: {rule}")
    for rule in ("this.cat.visible && !this.cat.leaving && !this.cat.held",
                 f"Math.abs(cp.y - headPos.y) < {CAT_HEIGHT_CM / 100:g} && dist < {CAT_RANGE_CM / 100:g}",
                 "!segs.some((sg) => crosses(headPos.x, headPos.z, cp.x, cp.z, sg))", "this.cat.scare(headPos)"):
        if rule not in text:
            raise RuntimeError(f"src/vacuum.js changed the cat reaction: {rule}")
    mess = (REPO / "src/mess.js").read_text(encoding="utf-8")
    for rule in ("const s = this.surfaceUnder(d.pos, 0.75); // a bite over a table / a worktop: there",
                 "this.ray.set(new THREE.Vector3(p[0], p[1] + 0.05, p[2]), new THREE.Vector3(0, -1, 0));",
                 "surf: hit.object.userData.worktop || hit.object.userData.counter ? 'worktop' : 'table'"):
        if rule not in mess:
            raise RuntimeError(f"src/mess.js changed where a bite's crumb lands: {rule}")
    cat = (REPO / "src/cat.js").read_text(encoding="utf-8")
    if "this.leaving.speed = CAT_LEAVE.speed * 1.5;" not in cat:
        raise RuntimeError("src/cat.js changed the scared cat's speed")


def furniture_off(g):
    # #3414: the local controller owns this preference, even in a shared room.
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    return g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")


def look_functions(bp, me):
    """#2900: the charging LED, the slurp bits and the clean-room badge (src/vacuum.js)."""
    # LedTick(): the LED lights while the vacuum stands in its dock (src/vacuum.js goHome / onTake / onPut: led.visible)
    g, _ = pp.function(bp, "LedTick")
    g.branch(valid(g, g.get("Led")))
    g.branch(valid(g, g.get("Vacuum")))
    docked = g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=g.get("Vacuum")),
                                                 V2=g.get("DockLoc")), B=5.0)
    g.set("LedOn", both(g, docked, g.op("Not_PreBool", A=furniture_off(g))))
    g.run("Actor:SetActorHiddenInGame", target=g.get("Led"), bNewHidden=g.op("Not_PreBool", A=g.get("LedOn")))

    # Burst(At): eight bits round the head, drawn into it (src/vacuum.js SlurpParticles.burst)
    g, p = pp.function(bp, "Burst", [("At", pp.VEC)])
    g.set("BitTo", g.op("Add_VectorVector", A=p["At"], B=g.op("MakeVector", X=0, Y=0, Z=6.0)))
    g.set("Bursts", g.op("Add_IntInt", A=g.get("Bursts"), B=1))
    _, i, _ = g.loop(g.get("Bits"))
    g.set("BitA", g.op("RandomFloatInRange", Min=0, Max=360))
    g.set("BitR", g.op("RandomFloatInRange", Min=5.0, Max=23.0))
    g.set("BitT", g.op("RandomFloatInRange", Min=0.2, Max=0.32))
    put(g, "BitFrom", i, g.op("Add_VectorVector", A=p["At"], B=g.op(
        "MakeVector", X=g.op("Multiply_DoubleDouble", A=g.get("BitR"), B=g.op("DegCos", A=g.get("BitA"))),
        Y=g.op("Multiply_DoubleDouble", A=g.get("BitR"), B=g.op("DegSin", A=g.get("BitA"))), Z=1.0)))
    put(g, "BitLife", i, g.get("BitT"))
    put(g, "BitMax", i, g.get("BitT"))

    # BitTick(Dt): each live bit moves 80 % of the way in and all the way up, shrinking as it fades (SlurpParticles.update)
    g, p = pp.function(bp, "BitTick", [("Dt", pp.REAL)])
    bit, i, _ = g.loop(g.get("Bits"))
    dead = g.branch(g.op("Greater_DoubleDouble", A=at(g, "BitLife", i), B=0))
    put(g, "BitLife", i, g.op("Subtract_DoubleDouble", A=at(g, "BitLife", i), B=p["Dt"]))
    g.set("BitT", g.op("FMax", A=0.0, B=g.op("Divide_DoubleDouble", A=at(g, "BitLife", i), B=at(g, "BitMax", i))))
    f = g.op("Subtract_DoubleDouble", A=1.0, B=g.get("BitT"))
    near = g.op("Multiply_DoubleDouble", A=f, B=0.8)
    start = at(g, "BitFrom", i)
    g.run("Actor:K2_SetActorLocation", target=bit, NewLocation=g.op("Add_VectorVector", A=start, B=g.op(
        "Multiply_VectorVector", A=g.op("Subtract_VectorVector", A=g.get("BitTo"), B=start), B=g.op("MakeVector", X=near, Y=near, Z=f))),
          bSweep=False, bTeleport=True)
    size = g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=g.get("BitCm"), B=100.0),
                B=g.op("Add_DoubleDouble", A=0.4, B=g.op("Multiply_DoubleDouble", A=0.6, B=g.get("BitT"))))
    g.run("Actor:SetActorScale3D", target=bit, NewScale3D=g.op("MakeVector", X=size, Y=size, Z=size))
    g.run("Actor:SetActorHiddenInGame", target=bit, bNewHidden=g.op(
        "BooleanOR", A=furniture_off(g), B=g.op("LessEqual_DoubleDouble", A=g.get("BitT"), B=0)))
    g.fork(dead, 500).run("Actor:SetActorHiddenInGame", target=bit, bNewHidden=True)

    # RoomCheck(): a room the vacuum took spots from, with no spot left, is announced once (src/vacuum.js hadMessRooms)
    g, _ = pp.function(bp, "RoomCheck")
    g.branch(g.get("HadHead"))  # VacuumTick clears it when the motor or holding stops.
    g.set("HadN", length(g, "HadMess"))
    j, done = g.count(0, g.op("Subtract_IntInt", A=g.get("HadN"), B=1))
    g.set("HadAt", g.op("Subtract_IntInt", A=g.op("Subtract_IntInt", A=g.get("HadN"), B=1), B=j))
    g.set("RoomN", 0)
    _, k, counted = g.loop(g.get("Rooms"))
    g.branch(g.op("EqualEqual_IntInt", A=at(g, "Rooms", k), B=at(g, "HadMess", g.get("HadAt"))))
    g.set("RoomN", g.op("Add_IntInt", A=g.get("RoomN"), B=1))
    g = g.fork(counted, 400)
    g.branch(g.op("EqualEqual_IntInt", A=g.get("RoomN"), B=0))
    g.set("Room", at(g, "HadMess", g.get("HadAt")))
    g.run(A + "Array_Remove", TargetArray=g.get("HadMess"), IndexToRemove=g.get("HadAt"))
    g.branch(g.pure(A + "Array_IsValidIndex", TargetArray=g.get("CleanTexts"), IndexToTest=g.get("Room")))
    g.set("LastClean", at(g, "CleanTexts", g.get("Room")))
    g.set("Cleaned", g.op("Add_IntInt", A=g.get("Cleaned"), B=1))
    g.run(me + "Say", Text=g.get("LastClean"))
    g.run(me + "CountStat", Key="cleanRoom", Amount=1)


def shared_mess_functions(bp, me, shared_crumb):
    # The Launcher publishes absolute room state. These arrays never enter the solo save.
    g, p = pp.function(bp, "ApplySharedMess", [("Packet", pp.STRING)])
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Packet"], B=g.get("SharedMessPacket")))
    g.set("SharedMessPacket", p["Packet"])
    g.set("SharedMessActive", g.pure(S + "NotEqual_StrStr", A=p["Packet"], B=""))
    g.set("SharedMessToken", "")
    g.set("SharedMessFirst", False)
    for name in ("SharedVacuumLocations", "SharedVacuumHandles"):
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    for name, _ in SHARED_SPOT:
        g.run(A + "Array_Clear", TargetArray=g.get("Shared" + name))
    rows = local_value(g, "Rows", pp.array(pp.STRING), split_text(g, p["Packet"], "\n"))
    row, _, done = g.loop(rows)
    fields = local_value(g, "Fields", pp.array(pp.STRING), split_text(g, row, "\t"))
    count = g.pure(A + "Array_Length", TargetArray=fields)
    not_token = g.branch(both(g, g.op("EqualEqual_IntInt", A=count, B=3),
                              string_eq(g, g.item(fields, 0), "mess-ready")))
    g.branch(string_eq(g, g.item(fields, 1), "1"))
    g.set("SharedMessToken", g.item(fields, 2))
    g = g.fork(not_token, 250)
    not_first = g.branch(both(g, g.op("EqualEqual_IntInt", A=count, B=2),
                              string_eq(g, g.item(fields, 0), "mess-first")))
    g.set("SharedMessFirst", True)
    g = g.fork(not_first, 350)
    not_receipt = g.branch(both(g, g.op("EqualEqual_IntInt", A=count, B=3),
                                string_eq(g, g.item(fields, 0), "mess-receipt")))
    g.run(me + "ConfirmSharedVacuum", Id=g.item(fields, 1),
          Removed=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 2)))
    g = g.fork(not_receipt, 500)
    not_floor = g.branch(both(g, g.op("EqualEqual_IntInt", A=count, B=6),
                              string_eq(g, g.item(fields, 0), "mess-floor")))
    floor = [g.pure(S + "Conv_StringToDouble", InString=g.item(fields, i)) for i in range(1, 4)]
    g.run(A + "Array_Add", TargetArray=g.get("SharedVacuumLocations"),
          NewItem=g.op("MakeVector", X=floor[0], Y=floor[1], Z=floor[2]))
    g.run(A + "Array_Add", TargetArray=g.get("SharedVacuumHandles"),
          NewItem=g.pure(S + "Conv_StringToInt", InString=g.item(fields, 5)))
    g = g.fork(not_floor, 680)
    g.branch(g.op("EqualEqual_IntInt", A=count, B=8))
    g.branch(string_eq(g, g.item(fields, 0), "mess"))
    kind = g.pure(S + "Conv_StringToInt", InString=g.item(fields, 1))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=kind, B=0), g.op("Less_IntInt", A=kind, B=length(g, "Max"))))
    x, y, z, yaw, amount = (g.pure(S + "Conv_StringToDouble", InString=g.item(fields, i)) for i in range(2, 7))
    values = (kind, g.op("MakeVector", X=x, Y=y, Z=z), amount, yaw,
              g.pure(S + "Conv_StringToInt", InString=g.item(fields, 7)))
    for (name, _), value in zip(SHARED_SPOT, values):
        g.run(A + "Array_Add", TargetArray=g.get("Shared" + name), NewItem=value)
    g = g.fork(done, 1050)
    old_room = g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SharedVacuumToken"), B=g.get("SharedMessToken")))
    g.set("SharedVacuumToken", g.get("SharedMessToken"))
    g.set("SharedVacuumId", "")
    g.set("SharedTravel", 0.0)
    g.set("HadSharedHead", False)
    merge(g, [g.exec, old_room], 1260).run(me + "Redraw")

    g, _ = pp.function(bp, "SyncSharedMess")
    g.branch(g.get("Loaded"))
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    no_pawn = g.branch(valid(g, pawn))
    network = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=NET)
    no_network = g.branch(valid(g, network))
    transport = pp.cast_component(g, network, NET_PATH)
    session = g.get("SessionPath", NET, transport)
    same_session = g.branch(g.pure(S + "NotEqual_StrStr", A=session, B=g.get("SharedMessSession")))
    g.set("SharedMessSession", session)
    g.run(me + "ApplySharedMess", Packet="")
    g = merge(g, [g.exec, same_session], 400)
    # A missing snapshot during a reconnect is distinct from a deliberate offline transition.
    peers_file = g.pure(S + "Concat_StrStr", A=session, B="/peers.csv")
    offline = g.branch(both(g, g.pure(S + "NotEqual_StrStr", A=session, B=""),
                            g.op("Not_PreBool", A=g.get("Away", NET, transport)),
                            g.pure("BlueprintPathsLibrary:FileExists", InPath=peers_file)))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=ROOM)
    no_component = g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    packet = g.get("Previous", ROOM, room)
    g.branch(both(g, g.get("Joined", ROOM, room),
                  g.pure(S + "Contains", SearchIn=packet, Substring="\nmess-ready\t1", bUseCase=True)))
    g.run(me + "ApplySharedMess", Packet=packet)

    # A lost local export or silent server refusal gets a fresh connection, never another copy of the delta.
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SharedVacuumId"), B=""))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SharedMessToken"), B=""))
    now = g.pure(K + "GetGameTimeInSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("SharedVacuumSyncAt")))
    g.set("SharedVacuumSyncAt", g.op("Add_DoubleDouble", A=now, B=8.0))
    packet = join(g, ["shared", "mv-sync", g.get("SharedMessToken"), g.get("SharedVacuumId")], "\t")
    g.run(ROOM + ":SendShared", target=room, Command=packet)
    merge(g, [no_pawn, no_network, offline, no_component], 900).run(me + "ApplySharedMess", Packet="")


    # RoomNameAt(Location) -> Name: the room of the nearest dust candidate on the level (*assumption*, as AddMess)
    g, p = pp.function(bp, "RoomNameAt", [("Location", pp.VEC)], [("Name", pp.STRING)])
    g.set("NameRoom", -1)
    g.set("RoomD", 1e9)
    cand, c, scanned = g.loop(g.get("Candidates"))
    gap = g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=cand, B=p["Location"]))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=vz(g, cand), B=vz(g, p["Location"]))), B=200.0))
    g.branch(g.op("Less_DoubleDouble", A=gap, B=g.get("RoomD")))
    g.set("RoomD", gap)
    g.set("NameRoom", at(g, "CandidateRooms", c))
    g = g.fork(scanned, 250)
    none = g.branch(g.op("GreaterEqual_IntInt", A=g.get("NameRoom"), B=0))
    g.ret(Name=at(g, "RoomNames", g.get("NameRoom")))
    g.fork(none, 450).ret(Name="")

    # BesideOnTop(Location) -> Found: Beside = a point 20-28 cm from Location on a worktop (src/mess.js fromEvent 'cut':
    # six tries, else no crumb)
    g, p = pp.function(bp, "BesideOnTop", [("Location", pp.VEC)], [("Found", pp.BOOL)])
    _, failed = g.count(0, 5)
    x, y, z = split(g, p["Location"])
    angle = g.op("RandomFloatInRange", Min=0, Max=360)
    reach = g.op("RandomFloatInRange", Min=20, Max=28)
    g.set("BesideAt", g.op("MakeVector", X=reach, Y=angle, Z=0))  # (drawn once: a random pure node redraws per use)
    r, turn, _ = split(g, g.get("BesideAt"))
    g.set("BesideAt", g.op("MakeVector", X=g.op("Add_DoubleDouble", A=x, B=g.op("Multiply_DoubleDouble", A=r, B=g.op("DegCos", A=turn))),
                           Y=g.op("Add_DoubleDouble", A=y, B=g.op("Multiply_DoubleDouble", A=r, B=g.op("DegSin", A=turn))), Z=z))
    low, k, _ = g.loop(g.get("WorktopMin"))
    lx, ly, lz = split(g, low)
    hx, hy, hz = split(g, at(g, "WorktopMax", k))
    px, py, pz = split(g, g.get("BesideAt"))
    within = lambda v, a, b: g.op("InRange_FloatFloat", Value=v, Min=a, Max=b, InclusiveMin=True, InclusiveMax=True)  # noqa: E731
    g.branch(both(g, within(px, lx, hx), within(py, ly, hy), within(pz, lz, hz)))
    g.set("Beside", g.op("MakeVector", X=px, Y=py, Z=g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=lz, B=hz), B=0.5)))
    g.ret(Found=True)
    g.fork(failed, 900).ret(Found=False)

    # The Windows crumbs that cross to the room. SendShared checks joined/away before writing a packet.
    g, p = pp.function(bp, "SendSharedCrumb", [("Location", pp.VEC), ("Surf", pp.INT)])
    room = shared_room(g)
    floor_case = g.branch(g.op("Greater_IntInt", A=p["Surf"], B=0))
    # On a top: a cut (Surf 1) falls beside the board, a bite over a table (Surf 2) or a worktop (Surf 3) where it is
    table = g.branch(g.op("EqualEqual_IntInt", A=p["Surf"], B=1))
    g.branch(g.pure(me + "BesideOnTop", result="Found", Location=p["Location"]))
    send_crumb(g, me, room, g.get("Beside"), str(shared_crumb["cut"]), "worktop")
    t = g.fork(table, 900)
    send_crumb(t, me, room, p["Location"], str(shared_crumb["bite"]),
               t.op("SelectString", A="worktop", B="table", bPickA=t.op("EqualEqual_IntInt", A=p["Surf"], B=3)))
    g = g.fork(floor_case, 1300)
    x, y, z = split(g, p["Location"])
    upper = g.op("Greater_DoubleDouble", A=z, B=g.op("Subtract_DoubleDouble", A=g.get("Level1Z"), B=40.0))
    floor = g.op("SelectFloat", A=g.get("Level1Z"), B=0.0, bPickA=upper)
    x0, x1, y0, y1 = shared_crumb["floorBoxCm"]
    above_floor = g.op("Abs", A=g.op("Subtract_DoubleDouble", A=z, B=floor))
    # A missed sandwich trace passes the zero vector. Strict lower bounds reject it.
    g.branch(both(g, g.op("Greater_DoubleDouble", A=x, B=x0), g.op("LessEqual_DoubleDouble", A=x, B=x1),
                  g.op("Greater_DoubleDouble", A=y, B=y0), g.op("LessEqual_DoubleDouble", A=y, B=y1),
                  g.op("LessEqual_DoubleDouble", A=above_floor, B=FLOOR_LIFT_CM)))
    send_crumb(g, me, room, g.op("MakeVector", X=x, Y=y, Z=floor), str(shared_crumb["bite"]), "floor")

    # SendSharedDust(): the dust Dust() picked, for the room (the Launcher grows a spot as src/mess.js dust does)
    g, _ = pp.function(bp, "SendSharedDust")
    room = shared_room(g)
    point = at(g, "Candidates", g.get("Pick"))
    send_delta(g, "ld", room, point, [g.pure(S + "Conv_DoubleToString", InDouble=g.get("DustAmount")),
                                      g.pure(S + "Conv_IntToString", InInt=g.get("DustPerRoom")),
                                      at(g, "RoomNames", at(g, "CandidateRooms", g.get("Pick")))])


def bite_crumb(bp, me):
    """#2900: BiteCrumb(Held, Feet) -> Spot, src/mess.js fromEvent 'bite' (see the module docstring)."""
    g, p = pp.function(bp, "BiteCrumb", [("Held", pp.VEC), ("Feet", pp.VEC)], [("Spot", pp.INT)])
    g.set("Bites", g.op("Add_IntInt", A=g.get("Bites"), B=1))
    g.set("TopZ", -1e9)
    g.set("TopSurf", 0)
    off = local_value(g, "SkipLoose", pp.BOOL, furniture_off(g))
    low, k, scanned = g.loop(g.get("TopMin"))
    # src/mess.js surfaceUnder filters hidden parents before choosing the highest hit.
    g.branch(g.op("Not_PreBool", A=both(g, off, at(g, "LooseTops", k))))
    hx, hy, hz = split(g, p["Held"])
    lx, ly, lz = split(g, low)
    ux, uy, _ = split(g, at(g, "TopMax", k))
    within = lambda v, a, b: g.op("InRange_FloatFloat", Value=v, Min=a, Max=b, InclusiveMin=True, InclusiveMax=True)  # noqa: E731
    g.branch(both(g, within(hx, lx, ux), within(hy, ly, uy),
                  within(lz, g.op("Subtract_DoubleDouble", A=hz, B=BITE_DOWN_CM), g.op("Add_DoubleDouble", A=hz, B=BITE_UP_CM)),
                  g.op("Greater_DoubleDouble", A=lz, B=g.get("TopZ"))))
    g.set("TopZ", lz)
    g.set("TopSurf", at(g, "TopSurfs", k))
    g = g.fork(scanned, 600)
    floor = g.branch(g.op("Greater_IntInt", A=g.get("TopSurf"), B=0))
    hx, hy, _ = split(g, p["Held"])
    top = g.run(me + "AddMess", Kind=0, Location=g.op("MakeVector", X=hx, Y=hy, Z=g.get("TopZ")), Amount=g.get("BiteAmount"),
                Room=-1, Surf=g.get("TopSurf"))
    g.ret(Spot=pp.out(top, "Spot"))
    f = g.fork(floor, 900)
    down = f.run(me + "AddMess", Kind=0, Location=p["Feet"], Amount=f.get("BiteAmount"), Room=-1, Surf=0)
    f.ret(Spot=pp.out(down, "Spot"))


def shared_room(g):
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SharedMessToken"), B=""))
    actor = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass=ROOM)
    g.branch(valid(g, found))
    return pp.cast_component(g, found, ROOM_PATH)


def send_delta(g, verb, room, point, rest):
    x, y, z = split(g, point)
    upper = g.op("Greater_DoubleDouble", A=z, B=g.op("Subtract_DoubleDouble", A=g.get("Level1Z"), B=40.0))
    level = g.op("SelectString", A="1", B="0", bPickA=upper)
    cm = [g.pure(S + "Conv_DoubleToString", InDouble=n) for n in (x, y, z)]
    packet = join(g, ["shared", verb, g.get("SharedMessToken"), level, *cm, *rest], "\t")
    g.run(ROOM + ":SendShared", target=room, Command=packet)


def send_crumb(g, me, room, point, amount, surface):
    send_delta(g, "lm", room, point, [amount, surface, g.pure(me + "RoomNameAt", result="Name", Location=point)])


def confirm_shared_vacuum(bp, me):
    g, p = pp.function(bp, "ConfirmSharedVacuum", [("Id", pp.STRING), ("Removed", pp.INT)])
    g.branch(both(g, g.pure(S + "NotEqual_StrStr", A=p["Id"], B=""),
                  string_eq(g, p["Id"], g.get("SharedVacuumId")),
                  string_eq(g, g.get("SharedVacuumToken"), g.get("SharedMessToken"))))
    g.set("SharedVacuumId", "")
    g.branch(both(g, g.op("Greater_IntInt", A=p["Removed"], B=0),
                  g.op("LessEqual_IntInt", A=p["Removed"], B=g.get("SharedVacuumLimit"))))
    amount = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=p["Removed"]), B=1000.0)
    g.run(me + "VacuumCredit", Amount=amount, Point=g.get("SharedVacuumPoint"))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("SharedVacuumArea"), B=0))
    g.run(build_stats.ME + "AddVacuumArea", build_stats.local_stats(g), Area=g.get("SharedVacuumArea"))


def shared_wipe_function(bp, me):
    """#2900: SharedWipe(Location) -> Amount, the dishcloth in a shared room: the room's top spots within the cloth's reach
    (as TakeAt with Tops) are summed, and the Launcher hears `shared lw` with the point and the radius. It takes them from
    the room view at once and tells the room (src/cloth.js wipe -> Mess.take, shared by the web's MessShare)."""
    # SendSharedWipe(Location): `shared lw token level x z y radius`; SharedWipePacket keeps the last one (for the tests)
    g, p = pp.function(bp, "SendSharedWipe", [("Location", pp.VEC)])
    x, y, z = split(g, p["Location"])
    upper = g.op("Greater_DoubleDouble", A=z, B=g.op("Subtract_DoubleDouble", A=g.get("Level1Z"), B=40.0))
    cm = [g.pure(S + "Conv_DoubleToString", InDouble=n) for n in (x, y, z, g.get("ClothRadiusCm"))]
    g.set("SharedWipePacket", join(g, ["shared", "lw", g.get("SharedMessToken"), g.op("SelectString", A="1", B="0", bPickA=upper), *cm], "\t"))
    room = shared_room(g)
    g.run(ROOM + ":SendShared", target=room, Command=g.get("SharedWipePacket"))

    g, p = pp.function(bp, "SharedWipe", [("Location", pp.VEC)], [("Amount", pp.REAL)])
    g.set("Got", 0.0)
    loc, i, done = g.loop(g.get("SharedLocs"))
    g.branch(both(g, g.op("Greater_IntInt", A=at(g, "SharedSurfs", i), B=0),
                  g.pure(me + "InReach", result="Yes", Origin=p["Location"], Spot=loc, Radius=g.get("ClothRadiusCm"))))
    g.set("Got", g.op("Add_DoubleDouble", A=g.get("Got"), B=at(g, "SharedAmts", i)))
    g = g.fork(done, 400)
    none = g.branch(g.op("Greater_DoubleDouble", A=g.get("Got"), B=0))
    g.run(me + "SendSharedWipe", Location=p["Location"])
    g.ret(Amount=g.get("Got"))
    g.fork(none, 900).ret(Amount=0.0)


def shared_vacuum_functions(bp, me):
    # A handle names a confirmed floor spot for this Launcher generation. A vanished handle is never reused.
    g, p = pp.function(bp, "SendSharedVacuum", [("Limit", pp.INT)])
    g.branch(string_eq(g, g.get("SharedVacuumId"), ""))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("SharedMessToken"), B=""))
    actor = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass=ROOM)
    g.branch(valid(g, found))
    room = pp.cast_component(g, found, ROOM_PATH)
    handles = local_value(g, "Handles", pp.STRING, "")
    count = local_value(g, "Count", pp.INT, 0)
    loc, i, done = g.loop(g.get("SharedVacuumLocations"))
    g.branch(g.op("Less_IntInt", A=count, B=24))
    g.branch(g.pure(me + "InReach", result="Yes", Origin=g.get("Head"), Spot=loc, Radius=g.get("RadiusCm")))
    g.branch(g.op("Not_PreBool", A=g.pure(me + "Crosses", result="Yes", A=g.get("Head"), B=loc)))
    handle = g.pure(S + "Conv_IntToString", InInt=at(g, "SharedVacuumHandles", i))
    setter = g.at(g.g.add_set_local_variable_node("Handles"))
    g.step(setter)
    pp.feed(setter, "Handles", join(g, [handles, "\t", handle]))
    setter = g.at(g.g.add_set_local_variable_node("Count"))
    g.step(setter)
    pp.feed(setter, "Count", g.op("Add_IntInt", A=count, B=1))
    g = g.fork(done, 650)
    g.branch(g.op("Greater_IntInt", A=count, B=0))
    guid = g.pure("KismetGuidLibrary:NewGuid")
    ident = local_value(g, "RequestId", pp.STRING, g.pure("KismetGuidLibrary:Conv_GuidToString", InGuid=guid))
    limit = g.pure(S + "Conv_IntToString", InInt=p["Limit"])
    packet = join(g, [join(g, ["shared", "mv", g.get("SharedMessToken"), ident, limit], "\t"), handles])
    g.branch(pp.out(g.run(ROOM + ":SendShared", target=room, Command=packet), "Sent"))
    g.set("SharedVacuumId", ident)
    g.set("SharedVacuumSyncAt", g.op("Add_DoubleDouble", A=g.pure(K + "GetGameTimeInSeconds"), B=8.0))
    g.set("SharedVacuumLimit", p["Limit"])
    g.set("SharedVacuumPoint", g.get("Head"))
    g.set("SharedVacuumArea", g.get("SharedTravel"))
    g.set("SharedTravel", 0.0)

    g, p = pp.function(bp, "SharedVacuumTick", [("Dt", pp.REAL)])
    first = g.branch(g.get("HadSharedHead"))
    area = g.pure(me + "SweepArea", result="Area", Dt=p["Dt"])
    g.set("SharedTravel", g.op("FMin", A=0.375, B=g.op("Add_DoubleDouble", A=g.get("SharedTravel"), B=area)))
    g = merge(g, [g.exec, first], 310)
    g.set("LastHead", g.get("Head"))
    g.set("HadSharedHead", True)
    room = g.op("Subtract_DoubleDouble", A=g.get("DustCapacity"), B=g.get("DustBin"))
    milli = g.op("FTrunc", A=g.op("Multiply_DoubleDouble", A=room, B=1000.0))
    limit = local_value(g, "Limit", pp.INT, g.op("Min", A=milli, B=24000))
    full = g.branch(g.op("Greater_IntInt", A=limit, B=0))
    g.run(me + "SendSharedVacuum", Limit=limit)
    g.fork(full, 670).run(me + "FullNote")


def build_functions(bp, me, shared_crumb):
    say_hud.build(bp)  # #2900: Say(Text), the clean-room badge
    look_functions(bp, me)
    sound_function(bp)
    # The same pool draws either the room view or solo spots (src/mess.js redraw).
    g, p = pp.function(bp, "DrawSpot", [("Kind", pp.INT), ("Location", pp.VEC), ("Amount", pp.REAL),
                                        ("Rotation", pp.REAL), ("Surface", pp.INT)])
    kind = p["Kind"]
    # Drawing must not overwrite AddMess.At. Its return index is independent of visibility and kind.
    slot = local_value(g, "PoolSlot", pp.INT, at(g, "Used", kind))
    g.branch(g.op("Less_IntInt", A=slot, B=at(g, "Max", kind)))
    plane = g.item(g.get("Pool"), g.op("Add_IntInt", A=at(g, "PoolStart", kind), B=slot))
    put(g, "Used", kind, g.op("Add_IntInt", A=slot, B=1))
    grow = g.op("Add_DoubleDouble", A=0.45, B=g.op("Multiply_DoubleDouble", A=0.55, B=g.op("Sqrt", A=p["Amount"])))
    w = g.op("Multiply_DoubleDouble", A=g.op("Divide_DoubleDouble", A=at(g, "SizeCm", kind), B=100.0), B=grow)
    lift = g.op("SelectFloat", A=g.get("FloorLiftCm"), B=0.15, bPickA=g.op("EqualEqual_IntInt", A=p["Surface"], B=0))
    g.run("Actor:K2_SetActorLocationAndRotation", target=plane,
          NewLocation=g.op("Add_VectorVector", A=p["Location"], B=g.op("MakeVector", X=0, Y=0, Z=lift)),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=p["Rotation"]), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", target=plane, NewScale3D=g.op("MakeVector", X=w, Y=w, Z=1.0))
    g.run("Actor:SetActorHiddenInGame", target=plane, bNewHidden=False)

    g, _ = pp.function(bp, "Redraw")
    thing, _, done = g.loop(g.get("Pool"))
    g.run("Actor:SetActorHiddenInGame", target=thing, bNewHidden=True)
    g = g.fork(done, 300)
    put(g, "Used", 0, 0)
    put(g, "Used", 1, 0)
    # #3414: keep accepting spots and room snapshots. Hide only their pooled planes.
    g.set("FurnitureOff", furniture_off(g))
    g.branch(g.op("Not_PreBool", A=g.get("FurnitureOff")))
    solo = g.branch(g.get("SharedMessActive"))
    for draw, prefix in ((g, "Shared"), (g.fork(solo, 650), "")):
        loc, i, _ = draw.loop(draw.get(prefix + "Locs"))
        draw.run(me + "DrawSpot", Kind=at(draw, prefix + "Kinds", i), Location=loc, Amount=at(draw, prefix + "Amts", i),
                 Rotation=at(draw, prefix + "Rots", i), Surface=at(draw, prefix + "Surfs", i))

    # FullNote(): "Dammbehållaren är full" on the badge line once per filling (src/vacuum.js fullNotified, #2900)
    g, _ = pp.function(bp, "FullNote")
    g.branch(g.op("Not_PreBool", A=g.get("FullSaid")))
    g.set("FullSaid", True)
    g.set("FullSays", g.op("Add_IntInt", A=g.get("FullSays"), B=1))
    g.run(me + "Say", Text=g.get("FullText"))

    # The solo take and the confirmed shared take get the same effects and task credit.
    g, p = pp.function(bp, "VacuumCredit", [("Amount", pp.REAL), ("Point", pp.VEC)])
    got = p["Amount"]
    g.set("DustBin", g.op("FMin", A=g.get("DustCapacity"), B=g.op("Add_DoubleDouble", A=g.get("DustBin"), B=got)))
    filling = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("DustBin"), B=g.get("DustCapacity")))
    g.run(me + "FullNote")
    g = merge(g, [g.exec, filling], 350)
    g.set("Vacuumed", g.op("Add_DoubleDouble", A=g.get("Vacuumed"), B=got))
    g.set("Takes", g.op("Add_IntInt", A=g.get("Takes"), B=1))
    g.set("Slurps", g.op("Add_IntInt", A=g.get("Slurps"), B=1))  # src/vacuum.js update: sfx.vacuumSlurp(headPos) (#2900)
    g.run(G + "PlaySoundAtLocation", Sound=g.get("SlurpSound"), Location=p["Point"])
    g.run(me + "Burst", At=p["Point"])  # src/vacuum.js update: slurpParticles.burst(headPos)
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    g.branch(valid(g, tasks))
    task_typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":CompleteGoal", target=task_typed, Task="snackClean", Goal="crumbs")

    confirm_shared_vacuum(bp, me)
    shared_mess_functions(bp, me, shared_crumb)

    # SaveMess(): read the profile right before writing, so its other keys survive
    g, _ = pp.function(bp, "SaveMess")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + "n", Value=g.op("Conv_IntToDouble", InInt=length(g, "Locs")))
    g.run(MAP + "Map_Add", TargetMap=values, Key=CLOTH_KEY, Value=g.op("Conv_IntToDouble", InInt=g.get("Wipes")))
    loc, i, done = g.loop(g.get("Locs"))
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=loc)
    for field, value in (("k", g.op("Conv_IntToDouble", InInt=at(g, "Kinds", i))), ("x", pp.out(parts, "X")),
                         ("y", pp.out(parts, "Y")), ("z", pp.out(parts, "Z")), ("a", at(g, "Amts", i)), ("o", at(g, "Rots", i)),
                         ("r", g.op("Conv_IntToDouble", InInt=at(g, "Rooms", i))),
                         ("s", g.op("Conv_IntToDouble", InInt=at(g, "Surfs", i)))):
        g.run(MAP + "Map_Add", TargetMap=values, Key=key(g, i, field), Value=value)
    g = g.fork(done, 400)
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # AddMess(Kind, Location, Amount, Room, Surf) -> Spot (src/mess.js add)
    g, p = pp.function(bp, "AddMess", [("Kind", pp.INT), ("Location", pp.VEC), ("Amount", pp.REAL), ("Room", pp.INT),
                                       ("Surf", pp.INT)], [("Spot", pp.INT)])
    bad = g.branch(both(g, g.op("Greater_DoubleDouble", A=p["Amount"], B=0),
                        g.op("GreaterEqual_IntInt", A=p["Kind"], B=0),
                        g.op("Less_IntInt", A=p["Kind"], B=length(g, "Max"))))
    g.run(me + "SyncSharedMess")
    solo = g.branch(g.get("SharedMessActive"))
    unsupported = g.branch(g.op("EqualEqual_IntInt", A=p["Kind"], B=0))
    g.run(me + "SendSharedCrumb", Location=p["Location"], Surf=p["Surf"])
    merge(g, [g.exec, unsupported, bad], 1300).ret(Spot=-1)
    g = g.fork(solo, 500)
    # #2900: a spot without a room (Room -1, the eating flows) takes the nearest dust candidate's room on its level
    g.set("Room", p["Room"])
    g.set("RoomD", 1e9)
    known = g.branch(g.op("Less_IntInt", A=p["Room"], B=0))
    cand, c, scanned = g.loop(g.get("Candidates"))
    gap = g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=cand, B=p["Location"]))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=vz(g, cand), B=vz(g, p["Location"]))), B=200.0))
    g.branch(g.op("Less_DoubleDouble", A=gap, B=g.get("RoomD")))
    g.set("RoomD", gap)
    g.set("Room", at(g, "CandidateRooms", c))
    g = merge(g, [scanned, known], 200)
    g.set("Near", -1)
    g.set("Any", -1)
    g.set("KindN", 0)
    g.set("NearD", 1e9)
    loc, i, done = g.loop(g.get("Locs"))
    g.branch(g.op("EqualEqual_IntInt", A=at(g, "Kinds", i), B=p["Kind"]))
    g.set("KindN", g.op("Add_IntInt", A=g.get("KindN"), B=1))
    g.set("Any", g.op("SelectInt", A=i, B=g.get("Any"), bPickA=g.op("Less_IntInt", A=g.get("Any"), B=0)))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=vz(g, loc), B=vz(g, p["Location"]))), B=3.0))
    d = g.op("VSizeXY", A=g.op("Subtract_VectorVector", A=loc, B=p["Location"]))
    g.branch(g.op("Less_DoubleDouble", A=d, B=g.get("NearD")))
    g.set("NearD", d)
    g.set("Near", i)
    g = g.fork(done, 400)
    close = both(g, g.op("GreaterEqual_IntInt", A=g.get("Near"), B=0), g.op("Less_DoubleDouble", A=g.get("NearD"), B=g.get("MergeCm")))
    full = g.op("GreaterEqual_IntInt", A=g.get("KindN"), B=at(g, "Max", p["Kind"]))
    fresh = g.branch(g.op("BooleanOR", A=close, B=full))
    g.set("At", g.op("SelectInt", A=g.get("Near"), B=g.get("Any"), bPickA=g.op("GreaterEqual_IntInt", A=g.get("Near"), B=0)))
    put(g, "Amts", g.get("At"), g.op("FMin", A=1.0, B=g.op("Add_DoubleDouble", A=at(g, "Amts", g.get("At")), B=p["Amount"])))
    g = merge(g, [g.exec], 600)
    n = g.fork(fresh, 800)
    n.set("At", n.pure(A + "Array_Add", TargetArray=n.get("Kinds"), NewItem=p["Kind"]))
    n.run(A + "Array_Add", TargetArray=n.get("Locs"), NewItem=p["Location"])
    n.run(A + "Array_Add", TargetArray=n.get("Amts"), NewItem=n.op("FMin", A=1.0, B=p["Amount"]))
    n.run(A + "Array_Add", TargetArray=n.get("Rots"), NewItem=n.op("RandomFloatInRange", Min=0, Max=360))
    n.run(A + "Array_Add", TargetArray=n.get("Rooms"), NewItem=n.get("Room"))
    n.run(A + "Array_Add", TargetArray=n.get("Surfs"), NewItem=p["Surf"])
    g = merge(g, [g.exec, n.exec], 1000)
    g.set("Revision", g.op("Add_IntInt", A=g.get("Revision"), B=1))
    g.run(me + "Redraw")
    g.run(me + "SaveMess")
    g.ret(Spot=g.get("At"))

    # Crosses(A, B) -> Yes: the line from A to B crosses a wall of A's level (src/vacuum.js crosses with the level's
    # wallSegments, #2900): t and u strictly inside (0.001, 0.999)
    g, p = pp.function(bp, "Crosses", [("A", pp.VEC), ("B", pp.VEC)], [("Yes", pp.BOOL)])
    ax, ay, az = split(g, p["A"])
    bx, by, _ = split(g, p["B"])
    level = g.op("SelectFloat", A=1.0, B=0.0, bPickA=g.op("Greater_DoubleDouble", A=az,
                                                         B=g.op("Subtract_DoubleDouble", A=g.get("Level1Z"), B=40.0)))
    c, i, done = g.loop(g.get("WallA"))
    cx, cy, cl = split(g, c)
    dx, dy, _ = split(g, at(g, "WallB", i))
    g.branch(g.op("EqualEqual_DoubleDouble", A=cl, B=level))
    sub = lambda m, n: g.op("Subtract_DoubleDouble", A=m, B=n)  # noqa: E731
    mul = lambda m, n: g.op("Multiply_DoubleDouble", A=m, B=n)  # noqa: E731
    d = sub(mul(sub(bx, ax), sub(dy, cy)), mul(sub(by, ay), sub(dx, cx)))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Abs", A=d), B=1e-9))
    t = g.op("Divide_DoubleDouble", A=sub(mul(sub(cx, ax), sub(dy, cy)), mul(sub(cy, ay), sub(dx, cx))), B=d)
    w = g.op("Divide_DoubleDouble", A=sub(mul(sub(cx, ax), sub(by, ay)), mul(sub(cy, ay), sub(bx, ax))), B=d)
    g.branch(both(g, g.op("InRange_FloatFloat", Value=t, Min=0.001, Max=0.999, InclusiveMin=False, InclusiveMax=False),
                  g.op("InRange_FloatFloat", Value=w, Min=0.001, Max=0.999, InclusiveMin=False, InclusiveMax=False)))
    g.ret(Yes=True)
    g.fork(done, 900).ret(Yes=False)

    g, p = pp.function(bp, "InReach", [("Origin", pp.VEC), ("Spot", pp.VEC), ("Radius", pp.REAL)], [("Yes", pp.BOOL)])
    diff = g.op("Subtract_VectorVector", A=p["Spot"], B=p["Origin"])
    g.ret(Yes=both(g, g.op("Less_DoubleDouble", A=g.op("Abs", A=vz(g, diff)), B=30.0),
                   g.op("LessEqual_DoubleDouble", A=g.op("VSizeXY", A=diff), B=p["Radius"])))

    # TakeAt(Location, Radius, Tops, Limit, Walls) -> Amount: the spots near the head (src/vacuum.js, Mess.take): a spot
    # is taken whole while the Limit allows (the vacuum's dust bin room, #2900), else that much of it is taken and the
    # rest stays; with Walls a spot behind a wall of the level is left (src/vacuum.js crosses)
    g, p = pp.function(bp, "TakeAt", [("Location", pp.VEC), ("Radius", pp.REAL), ("Tops", pp.BOOL), ("Limit", pp.REAL),
                                       ("Walls", pp.BOOL)], [("Amount", pp.REAL)])
    mirrored = g.branch(g.op("Not_PreBool", A=g.get("SharedMessActive")))
    g.fork(mirrored, 750).ret(Amount=0.0)
    g.set("Got", 0.0)
    g.set("N", length(g, "Locs"))
    j, done = g.count(0, g.op("Subtract_IntInt", A=g.get("N"), B=1))
    g.set("At", g.op("Subtract_IntInt", A=g.op("Subtract_IntInt", A=g.get("N"), B=1), B=j))
    loc = at(g, "Locs", g.get("At"))
    g.branch(both(g, g.op("EqualEqual_BoolBool", A=g.op("Greater_IntInt", A=at(g, "Surfs", g.get("At")), B=0), B=p["Tops"]),
                  g.pure(me + "InReach", result="Yes", Origin=p["Location"], Spot=loc, Radius=p["Radius"])))
    g.set("Left", g.op("Subtract_DoubleDouble", A=p["Limit"], B=g.get("Got")))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("Left"), B=1e-6))
    wall = g.branch(p["Walls"])  # (without Walls: straight to the take)
    behind = g.branch(g.op("Not_PreBool", A=g.pure(me + "Crosses", result="Yes", A=p["Location"], B=at(g, "Locs", g.get("At")))))
    walled = g.fork(behind, 250)
    walled.set("WallSkips", walled.op("Add_IntInt", A=walled.get("WallSkips"), B=1))
    g = merge(g, [g.exec, wall], 280)
    # #2900: the vacuum remembers the room of every floor spot it takes (src/vacuum.js hadMessRooms)
    roomless = g.branch(both(g, g.op("Not_PreBool", A=p["Tops"]), g.op("GreaterEqual_IntInt", A=at(g, "Rooms", g.get("At")), B=0)))
    g.run(A + "Array_AddUnique", TargetArray=g.get("HadMess"), NewItem=at(g, "Rooms", g.get("At")))
    g = merge(g, [g.exec, roomless], 300)
    some = g.branch(g.op("LessEqual_DoubleDouble", A=at(g, "Amts", g.get("At")), B=g.get("Left")))
    g.set("Got", g.op("Add_DoubleDouble", A=g.get("Got"), B=at(g, "Amts", g.get("At"))))
    for name in ARRAYS:
        g.run(A + "Array_Remove", TargetArray=g.get(name), IndexToRemove=g.get("At"))
    r = g.fork(some, 380)  # (the bin's room taken from a fuller spot: the rest of it stays)
    put(r, "Amts", r.get("At"), r.op("Subtract_DoubleDouble", A=at(r, "Amts", r.get("At")), B=r.get("Left")))
    r.set("Got", p["Limit"])
    g = g.fork(done, 400)
    none = g.branch(g.op("Greater_DoubleDouble", A=g.get("Got"), B=0))
    g.set("Revision", g.op("Add_IntInt", A=g.get("Revision"), B=1))
    g.run(me + "Redraw")
    g.run(me + "SaveMess")
    g = merge(g, [g.exec, none], 600)
    g.ret(Amount=g.get("Got"))

    # Dust(): one bit of dust at a random candidate (src/mess.js dust)
    g, _ = pp.function(bp, "Dust")
    g.branch(g.op("Greater_IntInt", A=length(g, "Candidates"), B=0))
    g.set("Pick", g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=length(g, "Candidates"), B=1)))
    room = at(g, "CandidateRooms", g.get("Pick"))
    solo = g.branch(g.get("SharedMessActive"))
    g.run(me + "SendSharedDust")
    g = g.fork(solo, 250)
    g.run(A + "Array_Clear", TargetArray=g.get("Here"))
    _, i, done = g.loop(g.get("Locs"))
    g.branch(both(g, g.op("EqualEqual_IntInt", A=at(g, "Kinds", i), B=1), g.op("EqualEqual_IntInt", A=at(g, "Rooms", i), B=room)))
    g.run(A + "Array_Add", TargetArray=g.get("Here"), NewItem=i)
    g = g.fork(done, 300)
    roomy = g.branch(g.op("GreaterEqual_IntInt", A=length(g, "Here"), B=g.get("DustPerRoom")))
    s = at(g, "Here", g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=length(g, "Here"), B=1)))
    g.run(me + "AddMess", Kind=1, Location=at(g, "Locs", s), Amount=g.op("Multiply_DoubleDouble", A=g.get("DustAmount"), B=0.5),
          Room=room, Surf=0)
    n = g.fork(roomy, 500)
    n.run(me + "AddMess", Kind=1, Location=at(n, "Candidates", n.get("Pick")), Amount=n.get("DustAmount"),
          Room=at(n, "CandidateRooms", n.get("Pick")), Surf=0)

    # DustTick(Dt): dust every DustEvery s of play while the automatic mess is on (src/mess.js update)
    g, p = pp.function(bp, "DustTick", [("Dt", pp.REAL)])
    # In a shared room only the first client makes dust (main.js mess.quiet)
    g.branch(both(g, g.get("Loaded"), g.get("Auto"),
                  g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("SharedMessActive")), B=g.get("SharedMessFirst"))))
    g.set("DustT", g.op("Add_DoubleDouble", A=g.get("DustT"), B=p["Dt"]))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("DustT"), B=g.get("DustEvery")))
    g.set("DustT", 0.0)
    g.run(me + "Dust")

    # MeterTick(): the HUD's dust-bin meter while the vacuum is in the hand (src/vacuum.js updateHud, index.html
    # #vacuum-hud: a bar of dustAmount / dustCapacity, red with "Full!" when full), made on first need
    g, _ = pp.function(bp, "MeterTick")
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    nohand = g.branch(valid(g, hand))
    typed = pp.cast_component(g, hand, HAND_PATH)
    g.set("MeterShown", both(g, g.get("Loaded"), g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, typed), B=0),
                             valid(g, g.get("Vacuum")), g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, typed),
                                                              B=g.get("Vacuum"))))
    g = merge(g, [g.exec, nohand], 300)
    g.set("MeterPercent", g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.get("DustBin"),
                                                      B=g.op("FMax", A=g.get("DustCapacity"), B=1e-6)), Min=0, Max=1))
    hidden = g.branch(g.op("BooleanOR", A=g.get("MeterShown"), B=valid(g, g.get("Meter"))))
    made = g.branch(g.op("Not_PreBool", A=valid(g, g.get("Meter"))))
    pc = g.pure(G + "GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    w = g.named("UserInterface|CreateWidget")
    pp.feed(w, "Class", pp.class_path(METER))
    pp.feed(w, "OwningPlayer", pc)
    g.step(w)
    g.set("Meter", pp.out(w, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("Meter"), ZOrder=4)
    g = merge(g, [g.exec, made], 600)
    g.branch(valid(g, g.get("Meter")))
    g.run(pp.class_path(METER) + ":ShowMeter", g.get("Meter"), Visible=g.get("MeterShown"), Percent=g.get("MeterPercent"),
          Full=g.op("GreaterEqual_DoubleDouble", A=g.get("DustBin"), B=g.get("DustCapacity")))
    del hidden  # (no meter yet and none wanted: nothing to do)

    # Sweep(Dt): src/vacuum.js counts the nozzle's 3D travel with a speed cap, even with no dirt or space in the bin.
    g, p = pp.function(bp, "SweepArea", [("Dt", pp.REAL)], [("Area", pp.REAL)])
    travel_cm = g.op("VSize", A=g.op("Subtract_VectorVector", A=g.get("Head"), B=g.get("LastHead")))
    travel_m = g.op("Divide_DoubleDouble", A=travel_cm, B=100)
    cap = g.op("Multiply_DoubleDouble", A=p["Dt"], B=SWEEP_SPEED_M_S)
    swept = g.op("Multiply_DoubleDouble", A=g.op("FMin", A=travel_m, B=cap), B=SWEEP_WIDTH_M)
    g.ret(Area=swept)

    g, p = pp.function(bp, "Sweep", [("Dt", pp.REAL)])
    g.branch(g.get("HadHead"))
    swept = g.pure(me + "SweepArea", result="Area", Dt=p["Dt"])
    g.branch(g.op("Greater_DoubleDouble", A=swept, B=0))
    g.run(build_stats.ME + "AddVacuumArea", build_stats.local_stats(g), Area=swept)
    shared_vacuum_functions(bp, me)
    shared_wipe_function(bp, me)  # (after InReach)

    # VacuumCat: a loose, visible cat on the same side of the walls reacts to the running nozzle (src/vacuum.js).
    g, _ = pp.function(bp, "VacuumCat")
    found = g.pure(G + "GetActorOfClass", ActorClass=CAT)
    cat = g.cast(found, ["CastToActor"], u.Actor.static_class(), u.load_class(None, CAT))
    g.branch(both(g, g.get("Visible", CAT, cat), g.op("Not_PreBool", A=g.get("Leaving", CAT, cat)),
                  g.op("Not_PreBool", A=g.get("Carried", CAT, cat)),
                  g.op("GreaterEqual_IntInt", A=g.get("Figure", CAT, cat), B=0)))
    figure = g.item(g.get("FigureActors", CAT, cat), g.get("Figure", CAT, cat))
    position = g.pure("Actor:K2_GetActorLocation", target=figure)
    gap = g.op("Subtract_VectorVector", A=position, B=g.get("Head"))
    g.branch(both(g, g.op("Less_DoubleDouble", A=g.op("Abs", A=vz(g, gap)), B=CAT_HEIGHT_CM),
                  g.op("Less_DoubleDouble", A=g.op("VSizeXY", A=gap), B=CAT_RANGE_CM)))
    wall = g.pure(me + "Crosses", result="Yes", A=g.get("Head"), B=position)
    g.branch(g.op("Not_PreBool", A=wall))
    g.run(CAT + ":Scare", target=cat, From=g.get("Head"))

    # VacuumTick(Dt): the running vacuum in the hand sucks up the floor spots under its head (src/vacuum.js update)
    g, p = pp.function(bp, "VacuumTick", [("Dt", pp.REAL)])
    idle = g.branch(both(g, g.get("Loaded"), g.get("Running")))
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    off = g.branch(valid(g, hand))
    typed = pp.cast_component(g, hand, HAND_PATH)
    holds = both(g, g.op("GreaterEqual_IntInt", A=g.get("Held", HAND, typed), B=0), valid(g, g.get("Vacuum")),
                 g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", HAND, typed), B=g.get("Vacuum")))
    off2 = g.branch(holds)
    g.set("Head", g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Vacuum")), Location=g.get("HeadLocal")))
    g.run(me + "VacuumCat")
    mirrored = g.branch(g.op("Not_PreBool", A=g.get("SharedMessActive")))
    g.run(me + "Sweep", Dt=p["Dt"])
    g.set("LastHead", g.get("Head"))
    g.set("HadHead", True)
    # #2900: a full dust bin takes nothing ("Dammbehållaren är full" once, src/vacuum.js update)
    room = g.branch(g.op("Less_DoubleDouble", A=g.get("DustBin"), B=g.get("DustCapacity")))
    got = pp.out(g.run(me + "TakeAt", Location=g.get("Head"), Radius=g.get("RadiusCm"), Tops=False,
                       Limit=g.op("Subtract_DoubleDouble", A=g.get("DustCapacity"), B=g.get("DustBin")), Walls=True), "Amount")
    g.branch(g.op("Greater_DoubleDouble", A=got, B=0))
    g.run(me + "VacuumCredit", Amount=got, Point=g.get("Head"))
    stopped = merge(g, [off, off2], 600)
    stopped.set("Running", False)
    stopped = merge(g, [idle, stopped.exec], 700)
    stopped.set("HadHead", False)
    stopped.set("HadSharedHead", False)
    stopped.set("SharedTravel", 0.0)
    shared = g.fork(mirrored, 900)
    shared.set("HadHead", False)
    shared.run(me + "SharedVacuumTick", Dt=p["Dt"])
    g.fork(room, 1100).run(me + "FullNote")

    # ClothClick() -> Used: the dishcloth in the hand rinses at the running wash tap or wipes the aimed top (#2901)
    g, _ = pp.function(bp, "ClothClick", outputs=[("Used", pp.BOOL)])
    hand = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=HAND)
    nohand = g.branch(valid(g, hand))
    typed = pp.cast_component(g, hand, HAND_PATH)
    g.run(HAND + ":Look", target=typed)
    hit = g.get("HitActor", HAND, typed)
    missed = g.branch(valid(g, hit))
    cast = g.at(g.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(), []))
    if not g.g.retarget_node_class(cast, u.Actor.static_class(), u.load_class(None, TAP)):
        raise RuntimeError("Could not cast to the kitchen tap")
    g.step(cast)
    pp.link(g.pure("Actor:GetAttachParentActor", target=hit), pp.inp(cast, "Object"))
    tap = pp.cast_out(cast)
    elsewhere = g.branch(g.pure(A + "Array_Contains", TargetArray=g.get("WashTaps"), ItemToFind=g.get("Id", TAP, tap)))
    closed = g.branch(g.get("TargetOpen", TAP, tap))
    g.set("Wipes", 0)  # src/cloth.js rinse
    g.set("Rinsed", g.op("Add_IntInt", A=g.get("Rinsed"), B=1))
    g.run(me + "SaveMess")
    g.ret(Used=True)
    on = g.fork(closed, 300)
    on.run(TAP + ":OpenDoor", target=tap)  # (the web refuses: "Sätt på kranen först"; here the click turns it on, as the dishes do)
    on.ret(Used=True)
    w = merge(g, [missed, pp.out(cast, "CastFailed"), elsewhere], 600)
    w.run(HAND + ":FindSpot", target=typed)
    nowhere = w.branch(w.op("GreaterEqual_IntInt", A=w.get("SpotTop", HAND, typed), B=0))
    dirty = w.branch(w.op("Less_IntInt", A=w.get("Wipes"), B=w.get("MaxWipes")))
    w.set("WipePoint", w.get("Spot", HAND, typed))
    w.set("Wipes", w.op("Add_IntInt", A=w.get("Wipes"), B=1))
    w.set("WipeCount", w.op("Add_IntInt", A=w.get("WipeCount"), B=1))
    # #2900: in a shared room the cloth wipes the room's spots (SharedWipe), alone the saved ones
    mirrored = w.branch(w.op("Not_PreBool", A=w.get("SharedMessActive")))
    got = pp.out(w.run(me + "TakeAt", Location=w.get("WipePoint"), Radius=w.get("ClothRadiusCm"), Tops=True, Limit=1e9,
                       Walls=False), "Amount")
    w.set("Wiped", w.op("Add_DoubleDouble", A=w.get("Wiped"), B=got))
    sh = w.fork(mirrored, 700)
    shared_got = pp.out(sh.run(me + "SharedWipe", Location=sh.get("WipePoint")), "Amount")
    sh.set("Wiped", sh.op("Add_DoubleDouble", A=sh.get("Wiped"), B=shared_got))
    w = merge(w, [w.exec, sh.exec], 800)
    w.run(me + "SaveMess")
    w.set("OnWorktop", False)
    lo, i, done = w.loop(w.get("WorktopMin"))
    hi = at(w, "WorktopMax", i)
    half = w.op("FMin", A=.5, B=1.0)  # (a float pin: a literal on the promotable vector product typed it as a vector)
    w.branch(w.op("IsPointInBox", Point=w.get("WipePoint"), BoxOrigin=w.op("Multiply_VectorFloat", A=w.op("Add_VectorVector", A=lo, B=hi), B=half),
                  BoxExtent=w.op("Multiply_VectorFloat", A=w.op("Subtract_VectorVector", A=hi, B=lo), B=half)))
    w.set("OnWorktop", True)
    w = w.fork(done, 900)
    plain = w.branch(w.get("OnWorktop"))
    tasks = w.pure("Actor:GetComponentByClass", target=w.pure(G + "GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    notasks = w.branch(valid(w, tasks))
    task_typed = pp.cast_component(w, tasks, TASKS.rsplit(".", 1)[0])
    w.run(TASKS + ":CompleteGoal", target=task_typed, Task="resetKitchen", Goal="wipe")  # src/tasks.js 'wipe' on a worktop
    merge(w, [w.exec, plain, notasks, nowhere, dirty], 1200).ret(Used=True)
    g.fork(nohand, 1400).ret(Used=False)

    # ToggleHeld(Held, HasHeld) -> Used: the vacuum in the hand starts or stops (src/vacuum.js use); the cloth wipes (#2901)
    g, p = pp.function(bp, "ToggleHeld", [("Held", ACTOR), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    other = g.branch(both(g, p["HasHeld"], valid(g, g.get("Vacuum")), g.op("EqualEqual_ObjectObject", A=p["Held"], B=g.get("Vacuum"))))
    g.set("Running", g.op("Not_PreBool", A=g.get("Running")))
    g.set("HadHead", False)
    g.set("Clicks", g.op("Add_IntInt", A=g.get("Clicks"), B=1))  # src/vacuum.js use: sfx.click (#2900)
    g.run(G + "PlaySoundAtLocation", Sound=g.get("ClickSound"), Location=g.pure("Actor:K2_GetActorLocation", target=g.get("Vacuum")))
    g.ret(Used=True)
    n = g.fork(other, 300)
    rag = n.branch(both(n, p["HasHeld"], valid(n, n.get("Cloth")), n.op("EqualEqual_ObjectObject", A=p["Held"], B=n.get("Cloth"))))
    n.ret(Used=pp.out(n.run(me + "ClothClick"), "Used"))
    n.fork(rag, 600).ret(Used=False)

    # Setup(): a looping timer until the active profile is known; the saved spots come back
    g, _ = pp.function(bp, "Setup")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Setup")
    found = g.pure(G + "GetAllActorsWithTag", Tag=g.get("VacuumId"), result="OutActors")
    lone = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
    g.set("Vacuum", g.item(found, 0))
    g = merge(g, [g.exec, lone], 200)
    rags = g.pure(G + "GetAllActorsWithTag", Tag=g.get("ClothId"), result="OutActors")
    norag = g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=rags), B=0))
    g.set("Cloth", g.item(rags, 0))
    g = merge(g, [g.exec, norag], 250)
    values = g.get("KitchenValues", SAVE, saved)
    g.set("Wipes", g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=CLOTH_KEY), "Value")))

    def read(index, field):
        return pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=key(g, index, field)), "Value")

    for name in ARRAYS:
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    count = g.op("Round", A=pp.out(g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + "n"), "Value"))
    j, done = g.count(0, g.op("Subtract_IntInt", A=count, B=1))
    kind = g.op("Round", A=read(j, "k"))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=kind, B=0), g.op("Less_IntInt", A=kind, B=length(g, "Max")),
                  g.op("Greater_DoubleDouble", A=read(j, "a"), B=0)))
    g.run(A + "Array_Add", TargetArray=g.get("Kinds"), NewItem=kind)
    g.run(A + "Array_Add", TargetArray=g.get("Locs"), NewItem=g.op("MakeVector", X=read(j, "x"), Y=read(j, "y"), Z=read(j, "z")))
    g.run(A + "Array_Add", TargetArray=g.get("Amts"), NewItem=g.op("FMin", A=1.0, B=read(j, "a")))
    g.run(A + "Array_Add", TargetArray=g.get("Rots"), NewItem=read(j, "o"))
    g.run(A + "Array_Add", TargetArray=g.get("Rooms"), NewItem=g.op("Round", A=read(j, "r")))
    g.run(A + "Array_Add", TargetArray=g.get("Surfs"), NewItem=g.op("Round", A=read(j, "s")))
    g = g.fork(done, 400)
    g.set("Loaded", True)
    g.run(me + "Redraw")


def clean_up(bp, me):
    """#2837: CleanUp(Everything): the chat's two cleaning codes (src/cheatclean.js cleanHome: life.mess.clear, dustT 0,
    cloth.wipes 0); both codes do the same here. Saved at once."""
    g, _ = pp.function(bp, "CleanUp", [("Everything", pp.BOOL)])
    g.branch(g.get("Loaded"))
    for name in ARRAYS:
        g.run(A + "Array_Clear", TargetArray=g.get(name))
    g.set("DustT", 0.0)
    g.set("Wipes", 0)
    g.set("DustBin", 0.0)
    g.set("FullSaid", False)
    g.run(me + "MeterTick")
    g.run(me + "Redraw")
    g.run(me + "SaveMess")


def srgb(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_meter():
    """#2900: WBP_LundenVacuumMeter, index.html #vacuum-hud: at the top left under the badges, a dark rounded box with
    the dust bin's bar (80 x 6 px, purple; red with "Full!" when full). ShowMeter(Visible, Percent, Full)."""
    from build_drawings import ensure_asset, save
    lookup, add = u.EditorUtilityLibrary.find_source_widget_by_name, u.EditorUtilityLibrary.add_source_widget
    bp = ensure_asset(METER, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    if not lookup(bp, "Box"):
        add(bp, u.CanvasPanel, "Root", "")
        box = add(bp, u.InvalidationBox, "Box", "Root")
        box.set_editor_property("can_cache", False)
        slot = box.get_editor_property("slot")
        slot.set_anchors(u.Anchors(minimum=u.Vector2D(0, 0), maximum=u.Vector2D(0, 0)))
        slot.set_position(u.Vector2D(16, 64))
        slot.set_auto_size(True)
        box.set_visibility(u.SlateVisibility.COLLAPSED)
        frame = add(bp, u.Border, "Panel", "Box")
        frame.set_padding(u.Margin(10, 4, 10, 4))
        frame.set_brush_color(u.LinearColor(srgb(20), srgb(35), srgb(45), 0.45))
        add(bp, u.HorizontalBox, "Row", "Panel")
        label = add(bp, u.TextBlock, "Label", "Row")
        label.set_text(u.Text("Damm"))
        for name in ("Bar", "Full"):
            wrap = add(bp, u.InvalidationBox, name, "Row")
            wrap.set_editor_property("can_cache", False)
            wrap.get_editor_property("slot").set_vertical_alignment(u.VerticalAlignment.V_ALIGN_CENTER)
            wrap.get_editor_property("slot").set_padding(u.Margin(6, 0, 0, 0))
            if name == "Bar":
                size = add(bp, u.SizeBox, "BarSize", "Bar")
                size.set_width_override(80)
                size.set_height_override(6)
                add(bp, u.ProgressBar, "BarFill", "BarSize")
            else:
                full = add(bp, u.TextBlock, "FullText", "Full")
                full.set_text(u.Text("Full!"))
                full.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, srgb(179), srgb(179), 1)))
        for name in ("Label", "FullText"):
            line = lookup(bp, name)
            font = line.get_editor_property("font")
            font.set_editor_property("size", 11)
            line.set_editor_property("font", font)
        lookup(bp, "Label").set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    bar = lookup(bp, "BarFill")
    style = bar.get_editor_property("widget_style")
    track = style.get_editor_property("background_image")
    track.set_editor_property("tint_color", u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 0.3)))
    style.set_editor_property("background_image", track)
    bar.set_editor_property("widget_style", style)
    pp.compiled(bp)
    inputs_ = (("Visible", pp.BOOL), ("Percent", pp.REAL), ("Full", pp.BOOL))
    if "ShowMeter" in map(str, pp.BP.list_graph_names(bp)):
        editor = pp.GRAPH.get_graph_editor_by_name(bp, "ShowMeter")
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {name: pp.out(entry, name) for name, _ in inputs_}
    else:
        g, p = pp.function(bp, "ShowMeter", inputs_)
    off = g.fork(g.branch(p["Visible"]), 300)  # (an enum pin: one visibility call per case)
    off.run(UMG + "Widget:SetVisibility", off.get("Box"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("Box"), InVisibility="SelfHitTestInvisible")
    bar = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Bar")), ["CastToSizeBox"], u.SizeBox.static_class())
    fill = g.cast(g.pure(UMG + "ContentWidget:GetContent", bar), ["CastToProgressBar"], u.ProgressBar.static_class())
    g.run(UMG + "ProgressBar:SetPercent", fill, InPercent=p["Percent"])
    # (#7a4fa0 .. #c080ff on the web: its middle; #e5484d when full)
    purple, red = (srgb(0x9d), srgb(0x68), srgb(0xd0)), (srgb(0xe5), srgb(0x48), srgb(0x4d))
    colour = g.op("SelectColor", A=g.op("MakeColor", R=red[0], G=red[1], B=red[2], A=1.0),
                  B=g.op("MakeColor", R=purple[0], G=purple[1], B=purple[2], A=1.0), bPickA=p["Full"])
    g.run(UMG + "ProgressBar:SetFillColorAndOpacity", fill, InColor=colour)
    empty = g.fork(g.branch(p["Full"]), 700)
    empty.run(UMG + "Widget:SetVisibility", empty.get("Full"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("Full"), InVisibility="SelfHitTestInvisible")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, hashlib.sha256(inspect.getsource(make_meter).encode()).hexdigest())
    save(bp)
    return bp.generated_class()


def build_blueprint(shared_crumb):
    # #3334: of the shared modules only the parts this builder uses
    signature = source_parts.signature((Path(__file__), Path(__file__).with_name("mess_audio.py")),
                                       (Path(__file__).with_name("build_network_peers.py"), Path(__file__).with_name("build_network.py"),
                                        Path(__file__).with_name("say_hud.py"), Path(pp.__file__)),
                                       json.dumps(shared_crumb, sort_keys=True).encode())
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and source_parts.matches(PATH, pp.ASSETS.get_metadata_tag(bp, STAMP), signature) and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder ({signature[:16]})")
    versioned_guard.require_writable(PATH, Path(__file__).name, bp and pp.ASSETS.get_metadata_tag(bp, STAMP), signature)
    if not u.load_class(None, HAND):
        raise RuntimeError("Build the hand first (build_hand.py): the vacuum is held by it")
    if not u.load_class(None, CAT):
        raise RuntimeError("Build the indoor cat first (build_indoor_cats.py): the vacuum can scare it")
    meter_asset = pp.ASSETS.load_asset(METER) if pp.ASSETS.does_asset_exist(METER) else None
    meter_signature = hashlib.sha256(inspect.getsource(make_meter).encode()).hexdigest()
    if meter_asset and pp.ASSETS.get_metadata_tag(meter_asset, STAMP) == meter_signature and "--force" not in sys.argv:
        meter = meter_asset.generated_class()
    else:
        meter = make_meter()
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    variables = dict(VARIABLES, Meter=pp.BP.get_object_reference_type(meter))  # #2900
    pp.variables(bp, variables)
    for name in variables:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    build_stats.count_function(bp)
    build_functions(bp, me, shared_crumb)
    bite_crumb(bp, me)  # #2900 (after AddMess)
    clean_up(bp, me)  # #2837
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Setup", Time=0.25, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncSharedMess", Time=0.2, bLooping=True)
    tick = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 400)
    g.run(me + "DustTick", Dt=pp.out(tick, "DeltaSeconds"))
    g.run(me + "VacuumTick", Dt=pp.out(tick, "DeltaSeconds"))
    g.run(me + "RoomCheck")  # as on the web, also checks remembered rooms on frames without suction
    g.run(me + "VacuumSound")  # #2900
    g.run(me + "LedTick")  # #2900: the charging LED
    g.run(me + "BitTick", Dt=pp.out(tick, "DeltaSeconds"))  # #2900: the slurp bits
    g.run(me + "MeterTick")  # #2900: the dust-bin meter
    g.branch(g.op("NotEqual_BoolBool", A=g.get("FurnitureOff"), B=furniture_off(g)))
    g.run(me + "Redraw")
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    for name, value in {"Near": -1, "Any": -1, "At": -1, "Auto": True, "Used": [0, 0]}.items():
        defaults.set_editor_property(name, value)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def spot_material(kind):
    """A flat spot's look, made once: crumbs speckled crust-brown and pale bits, dust a soft grey bunny of clumps and
    fibres (both masked); both fade out to a round edge (src/mess.js TEXTURES, drawn here from engine nodes)."""
    path = f"{FOLDER}/M_LundenMess{kind.title()}"
    signature = hashlib.sha256((inspect.getsource(spot_material) + kind + repr((DUST_PUFF, DUST_THREAD, DUST_REACH)))
                               .replace("\r\n", "\n").encode()).hexdigest()
    edit = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(path):
        # reuse the committed asset (#3147): deleting it and creating it again fails on a second run (CanCreateAsset)
        material = pp.ASSETS.load_asset(path)
        if pp.ASSETS.get_metadata_tag(material, STAMP) == signature and "--force" not in sys.argv:
            return material
        edit.delete_all_material_expressions(material)
    else:
        folder, asset = path.rsplit("/", 1)
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(asset, folder, u.Material, u.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not make " + path)
    # #2900: the dust is masked and lit as the crumbs (it was translucent: far too faint to find and vacuum on the floor)
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    material.set_editor_property("two_sided", True)

    def node(cls, x, y, **props):
        n = edit.create_material_expression(material, cls, x, y)
        for name, value in props.items():
            n.set_editor_property(name, value)
        return n

    uv = node(u.MaterialExpressionTextureCoordinate, -1200, 0)
    centre = node(u.MaterialExpressionConstant2Vector, -1200, 120, r=0.5, g=0.5)
    dist = node(u.MaterialExpressionDistance, -1000, 60)
    edit.connect_material_expressions(uv, "", dist, "A")
    edit.connect_material_expressions(centre, "", dist, "B")
    scaled = node(u.MaterialExpressionMultiply, -850, 60, const_b=2.0)
    edit.connect_material_expressions(dist, "", scaled, "A")
    edge = node(u.MaterialExpressionOneMinus, -700, 60)
    edit.connect_material_expressions(scaled, "", edge, "")
    clamp = node(u.MaterialExpressionSaturate, -560, 60)
    edit.connect_material_expressions(edge, "", clamp, "")
    rough = node(u.MaterialExpressionConstant, -320, 300, r=0.9)
    edit.connect_material_property(rough, "", u.MaterialProperty.MP_ROUGHNESS)
    if kind == "crumb":
        # speckles: a fine noise over the UVs, kept where it is high and inside the round edge
        uv3 = node(u.MaterialExpressionAppendVector, -1000, -200)
        many = node(u.MaterialExpressionMultiply, -1150, -200, const_b=14.0)
        edit.connect_material_expressions(uv, "", many, "A")
        zero = node(u.MaterialExpressionConstant, -1150, -100, r=0.0)
        edit.connect_material_expressions(many, "", uv3, "A")
        edit.connect_material_expressions(zero, "", uv3, "B")
        noise = node(u.MaterialExpressionNoise, -850, -200, scale=1.0, quality=1, levels=2, output_min=0.0, output_max=1.0)
        edit.connect_material_expressions(uv3, "", noise, "Position")
        mask = node(u.MaterialExpressionMultiply, -400, -100)
        edit.connect_material_expressions(noise, "", mask, "A")
        edit.connect_material_expressions(clamp, "", mask, "B")
        edit.connect_material_property(mask, "", u.MaterialProperty.MP_OPACITY_MASK)
        material.set_editor_property("opacity_mask_clip_value", 0.42)
        crust = node(u.MaterialExpressionConstant3Vector, -560, -400, constant=u.LinearColor(0.43, 0.19, 0.06, 1))
        pale = node(u.MaterialExpressionConstant3Vector, -560, -300, constant=u.LinearColor(0.87, 0.74, 0.45, 1))
        mix = node(u.MaterialExpressionLinearInterpolate, -320, -350)
        edit.connect_material_expressions(crust, "", mix, "A")
        edit.connect_material_expressions(pale, "", mix, "B")
        edit.connect_material_expressions(noise, "", mix, "Alpha")
        edit.connect_material_property(mix, "", u.MaterialProperty.MP_BASE_COLOR)
    else:
        # #2900, src/mess.js TEXTURES.dust: a soft grey bunny (rgba(128,124,118) puffs round the middle, out to about 70 %
        # of the plane's half width) with fluffy darker threads (rgba(110,106,100)). Here: a core fading out at DUST_REACH
        # of the half width, broken up by coarse clumps and fine fibres, clipped (masked: lit, depth-tested like the crumbs).
        core = node(u.MaterialExpressionMultiply, -700, 200, const_b=1.0 / DUST_REACH)
        edit.connect_material_expressions(scaled, "", core, "A")
        fade = node(u.MaterialExpressionOneMinus, -560, 200)
        edit.connect_material_expressions(core, "", fade, "")
        body = node(u.MaterialExpressionSaturate, -420, 200)
        edit.connect_material_expressions(fade, "", body, "")
        zero = node(u.MaterialExpressionConstant, -1150, -100, r=0.0)

        def noise(scale, x, y):
            many = node(u.MaterialExpressionMultiply, -1150, y, const_b=scale)
            edit.connect_material_expressions(uv, "", many, "A")
            uv3 = node(u.MaterialExpressionAppendVector, -1000, y)
            edit.connect_material_expressions(many, "", uv3, "A")
            edit.connect_material_expressions(zero, "", uv3, "B")
            n = node(u.MaterialExpressionNoise, x, y, scale=1.0, quality=1, levels=2, output_min=0.0, output_max=1.0)
            edit.connect_material_expressions(uv3, "", n, "Position")
            return n
        clumps, fibres = noise(9.0, -850, -300), noise(40.0, -850, -150)
        tuft = node(u.MaterialExpressionMultiply, -560, -300, const_b=0.6)
        edit.connect_material_expressions(clumps, "", tuft, "A")
        hair = node(u.MaterialExpressionMultiply, -560, -150, const_b=0.5)
        edit.connect_material_expressions(fibres, "", hair, "A")
        fluff = node(u.MaterialExpressionAdd, -420, -250)
        edit.connect_material_expressions(tuft, "", fluff, "A")
        edit.connect_material_expressions(hair, "", fluff, "B")
        base = node(u.MaterialExpressionAdd, -300, -250, const_b=0.4)
        edit.connect_material_expressions(fluff, "", base, "A")
        mask = node(u.MaterialExpressionMultiply, -200, 0)
        edit.connect_material_expressions(base, "", mask, "A")
        edit.connect_material_expressions(body, "", mask, "B")
        edit.connect_material_property(mask, "", u.MaterialProperty.MP_OPACITY_MASK)
        material.set_editor_property("opacity_mask_clip_value", 0.33)
        threads = node(u.MaterialExpressionConstant3Vector, -420, -500, constant=u.LinearColor(*(srgb(c) for c in DUST_THREAD), 1))
        puff = node(u.MaterialExpressionConstant3Vector, -420, -420, constant=u.LinearColor(*(srgb(c) for c in DUST_PUFF), 1))
        mix = node(u.MaterialExpressionLinearInterpolate, -250, -450)
        edit.connect_material_expressions(threads, "", mix, "A")
        edit.connect_material_expressions(puff, "", mix, "B")
        edit.connect_material_expressions(clumps, "", mix, "Alpha")
        edit.connect_material_property(mix, "", u.MaterialProperty.MP_BASE_COLOR)
    edit.recompile_material(material)
    pp.ASSETS.set_metadata_tag(material, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def glow_material(name, base, emissive, opacity=None):
    """#2900: a plain look for the vacuum's LED (lit, glowing) and its slurp bits (unlit, translucent), made once."""
    path = f"{FOLDER}/{name}"
    signature = hashlib.sha256((inspect.getsource(glow_material) + repr((name, base, emissive, opacity))).encode()).hexdigest()
    edit = u.MaterialEditingLibrary
    if pp.ASSETS.does_asset_exist(path):
        material = pp.ASSETS.load_asset(path)
        if pp.ASSETS.get_metadata_tag(material, STAMP) == signature and "--force" not in sys.argv:
            return material
        edit.delete_all_material_expressions(material)
    else:
        folder, asset = path.rsplit("/", 1)
        material = u.AssetToolsHelpers.get_asset_tools().create_asset(asset, folder, u.Material, u.MaterialFactoryNew())
    if not material:
        raise RuntimeError("Could not make " + path)
    if opacity is not None:
        material.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
        material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
        alpha = edit.create_material_expression(material, u.MaterialExpressionConstant, -400, 200)
        alpha.set_editor_property("r", opacity)
        edit.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)
    else:
        colour = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -400, -100)
        colour.set_editor_property("constant", u.LinearColor(*base, 1))
        edit.connect_material_property(colour, "", u.MaterialProperty.MP_BASE_COLOR)
    glow = edit.create_material_expression(material, u.MaterialExpressionConstant3Vector, -400, 50)
    glow.set_editor_property("constant", u.LinearColor(*emissive, 1))
    edit.connect_material_property(glow, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    edit.recompile_material(material)
    pp.ASSETS.set_metadata_tag(material, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return material


def build_level(cls, spec):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    world = maps.new_blank_map(False)
    if not world or not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not make " + LEVEL)
    world = maps.load_map(LEVEL)
    mess = actors.spawn_actor_from_class(cls, u.Vector(*spec["candidates"][0]["at"]))
    mess.set_actor_label("L1007 mess")
    mess.tags = [u.Name("lunden:mess")]
    plane = u.load_asset("/Engine/BasicShapes/Plane.Plane")
    pool, starts = [], []
    for k, kind in enumerate(spec["kinds"]):
        starts.append(len(pool))
        material = spot_material(kind)
        for i in range(spec["max"][k]):
            obj = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*spec["candidates"][0]["at"]))
            obj.set_actor_label(f"Mess {kind} {i}")
            comp = obj.static_mesh_component
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            comp.set_static_mesh(plane)
            comp.set_material(0, material)
            comp.set_collision_profile_name("NoCollision")
            comp.set_editor_property("cast_shadow", False)
            obj.set_actor_hidden_in_game(True)
            pool.append(obj)
    # #2900: the dock's charging LED (src/vacuum.js: 0x2a6bff, emissive 0x3a8cff x 2.5, linear here) and the slurp bits
    # (SlurpParticles: rgba(0.9, 0.85, 0.75) fading out)
    sphere = u.load_asset("/Engine/BasicShapes/Sphere.Sphere")
    dock = u.Vector(*spec["dockCm"])

    def ball(label, at, cm, material):
        obj = actors.spawn_actor_from_class(u.StaticMeshActor, at)
        obj.set_actor_label(label)
        comp = obj.static_mesh_component
        comp.set_mobility(u.ComponentMobility.MOVABLE)
        comp.set_static_mesh(sphere)
        comp.set_material(0, material)
        comp.set_collision_profile_name("NoCollision")
        comp.set_editor_property("cast_shadow", False)
        obj.set_actor_scale3d(u.Vector(cm / 100, cm / 100, cm / 100))
        return obj

    led = ball("Vacuum charging LED", dock + u.Vector(*LED_LOCAL_CM), 0.8,
               glow_material("M_LundenVacuumLed", (0.023, 0.147, 1.0), (0.042 * 2.5, 0.262 * 2.5, 2.5)))
    slurp = glow_material("M_LundenVacuumSlurp", None, (0.79, 0.69, 0.52), opacity=0.6)
    bits = [ball(f"Vacuum slurp {i}", dock, BIT_CM, slurp) for i in range(BITS)]
    for obj in bits:
        obj.set_actor_hidden_in_game(True)
    v, c = spec["vacuum"], spec["cloth"]
    values = {
        "Led": led, "DockLoc": dock, "Bits": bits, "BitFrom": [dock] * BITS, "BitLife": [0.0] * BITS, "BitMax": [1.0] * BITS,
        "BitCm": BIT_CM, "CleanTexts": [clean_room_name(room) for room in spec["rooms"]],
        "Pool": pool, "PoolStart": starts, "Max": [int(n) for n in spec["max"]], "SizeCm": [float(n) for n in spec["sizeCm"]],
        "Candidates": [u.Vector(*c["at"]) for c in spec["candidates"]], "CandidateRooms": [int(c["room"]) for c in spec["candidates"]],
        "RoomNames": list(spec["rooms"]),
        "MergeCm": float(spec["mergeCm"]), "DustEvery": float(spec["dust"]["every"]), "DustPerRoom": int(spec["dust"]["perRoom"]),
        "DustAmount": float(spec["dust"]["amount"]), "VacuumId": u.Name(v["id"]), "HeadLocal": u.Vector(*v["headCm"]),
        "RadiusCm": float(v["radiusCm"]), "FloorLiftCm": FLOOR_LIFT_CM, "Used": [0] * len(spec["kinds"]),
        "ClothId": u.Name(c["id"]), "MaxWipes": int(c["maxWipes"]), "ClothRadiusCm": float(c["radiusCm"]),
        "WorktopMin": [u.Vector(*t["min"]) for t in c["worktops"]], "WorktopMax": [u.Vector(*t["max"]) for t in c["worktops"]],
        "WashTaps": spec["washTapIds"],
        # #2900: the dust bin and the walls (interaction.drawings.walls: web x, z in cm = Unreal x, y; the level in Z)
        "DustCapacity": float(v["capacity"]), "FullText": spec["texts"]["full"], "Level1Z": float(spec["level1Z"]),
        "WallA": [u.Vector(s[0], s[1], level) for level, segs in enumerate(spec["walls"]) for s in segs],
        "WallB": [u.Vector(s[2], s[3], level) for level, segs in enumerate(spec["walls"]) for s in segs],
        # #2900: the hard tops under a bite (BiteCrumb)
        "TopMin": [u.Vector(*t["min"]) for t in spec["tops"]], "TopMax": [u.Vector(*t["max"]) for t in spec["tops"]],
        "LooseTops": spec["looseTops"],
        "TopSurfs": [int(t["surf"]) for t in spec["tops"]], "BiteAmount": float(spec["per"]["bite"]),
        **{e + "Sound": sound for e, sound in mess_audio.build(PROJECT).items()},  # #2900
    }
    for name, value in values.items():
        mess.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def tops(surfaces, worktops):
    """#2900: the hard tops a bite's crumb can land on (interaction.carry.surfaces: world.cupSurfaces without the soft
    ones, as src/mess.js surfaceUnder), Surf 3 for a top inside a cloth worktop box (export-mess.js: the cupSurfaces with
    userData.worktop, which includes the counter), else 2 (a table)."""
    def inside(lo, hi, box):
        return all(box["min"][i] - 0.5 <= lo[i] and hi[i] <= box["max"][i] + 0.5 for i in range(3))
    rows = [{"min": s["min"]["unreal"], "max": s["max"]["unreal"],
             "surf": 3 if any(inside(s["min"]["unreal"], s["max"]["unreal"], w) for w in worktops) else 2} for s in surfaces]
    if not any(r["surf"] == 3 for r in rows) or not any(r["surf"] == 2 for r in rows):
        raise RuntimeError("interaction.carry.surfaces has no kitchen worktop or no table: export again")
    return rows


def read_spec(path):
    interaction = json.loads(path.read_text(encoding="utf-8"))["interaction"]
    spec = interaction["mess"]
    if spec["kinds"] != ["crumb", "dust"]:
        raise RuntimeError("interaction.mess must list the kinds crumb, dust")
    cloth = spec.get("cloth")
    if not cloth or not cloth["worktops"]:
        raise RuntimeError("interaction.mess.cloth (#2901) is missing or has no worktops: export again")
    # #2900: the vacuum's dock, where it stands in the export (the charging LED's frame)
    whole = json.loads(path.read_text(encoding="utf-8"))
    docked = [i for i in whole["furnishing"]["items"] if i["id"] == spec["vacuum"]["id"]]
    if len(docked) != 1 or docked[0]["unreal"]["axes"]["x"] != [1, 0, 0]:
        raise RuntimeError(f"The export has no single upright {spec['vacuum']['id']} in its dock")
    spec["dockCm"] = docked[0]["unreal"]["location"]
    # #2900: the suction stops at walls (src/vacuum.js crosses with world.levels[level].wallSegments, the same outlines
    # the posters use) and the head's level is the upper one above its floor less 40 cm (LEVELS[1].floor - 0.4)
    spec["walls"] = interaction["drawings"]["walls"]
    spec["level1Z"] = whole["plan"]["levels"][1]["unreal"]["floorZ"]
    spec["washTapIds"] = [t["id"] for t in interaction["taps"] if t["name"] in cloth["taps"] and not t["shower"]]
    spec["tops"] = tops(interaction["carry"]["surfaces"], cloth["worktops"])
    # The hand appends soft tops after the hard tops. Only stamp the part used here.
    mask = json.loads((REPO / "tools/unreal-engine/furniture-visibility.json").read_text(encoding="utf-8"))["topMask"]
    n = len(spec["tops"])
    if len(mask) != n + len(interaction["indoorCats"]["carry"]["soft"]) or not all(isinstance(v, bool) for v in mask):
        raise RuntimeError("Re-export furniture-visibility.json and the matching hard and soft tops")
    spec["looseTops"] = mask[:n]
    if not spec["washTapIds"]:
        raise RuntimeError(f"The export has no wash tap {cloth['taps']}")
    return spec


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    web_guard()  # #2900
    mess_audio.web_guard(REPO)
    spec = read_spec(Path(paths[0]) if paths else PROJECT / "Import/measurements.json")
    # src/mess.js has the canonical apartment rectangle. Unreal uses centimetres and maps web Z to Y.
    floor_box = re.search(r"box: \{ x0: ([\d.]+), x1: ([\d.]+), z0: ([\d.]+), z1: ([\d.]+) \}",
                          (REPO / "src/mess.js").read_text(encoding="utf-8"))
    if not floor_box:
        raise RuntimeError("src/mess.js floorSpot box changed: update the shared crumb floor bounds")
    shared_crumb = {"floorBoxCm": [float(x) * 100 for x in floor_box.groups()], "bite": float(spec["per"]["bite"]),
                    "cut": float(spec["per"]["cut"])}
    cls = build_blueprint(shared_crumb)
    level = PROJECT / "Content/Lunden/Generated/Kitchen/Level_l1007_mess.umap"
    stamp = level.with_name("build-stamp-mess.json")
    inputs = {"blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    current = stamp.is_file() and level.is_file() and json.loads(stamp.read_text(encoding="utf-8")).get("inputs") == inputs \
        and json.loads(stamp.read_text(encoding="utf-8")).get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not current:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_MESS_CHECK_OK")
        return
    if current and "--force" not in argv:
        u.log("LUNDEN_MESS_BUILD_OK (unchanged)")
        return
    build_level(cls, spec)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_MESS_BUILD_OK spots={sum(spec['max'])} candidates={len(spec['candidates'])}")


if __name__ == "__main__":
    main(sys.argv[1:])
