"""#2644: the player's own statistics and medal levels (build_stats.py), with two isolated local players.

Play In Editor on L_Lunden, every Lunden slot moved aside first (save_isolation):
1. Player A: the controller has BPC_LundenStats and its listener. A door opened with ToggleDoor (what the E use calls)
   counts once in doors; asking it to open again, and closing it, count nothing; opening it again counts 2. A room
   switch turned on counts in lights, the fridge in fridge, a window sash in cabinets (no row, as on the web).
   #2878: the first opening happens while A is in a shared room, joined through the players bridge's file exchange
   (-LundenPlayersBridge on a temporary folder, peers.csv as test_network_shared writes it). Before A's own uses the
   room's snapshot opens DOOR_B and then closes it (another player's doing: BPC_LundenSharedRoom.ApplyDoorState with
   ApplyingDoors), which counts nothing; A's own first DOOR opening in the room counts and is sent to it (`shared dr`),
   and the room's answer (a new revision with that door open, re-applied every 2 s) adds nothing. A then leaves the
   room (an offline header) and the rest runs offline.
   #2876: moved into the flat's Entréplan (a teleport counts no metres), A walks forward with movement input: the steps
   are the metres over the walking stride (footsteps()), and the time in the flat grows while time outdoors does not.
   The distance is read after the pawn has stopped (the metres count the last slide too).
   Moving to Övre plan and back counts two stair trips (a rest that glides over a level counts its trips too). A rest begun on the sofa counts `sat`, on a bed's lie spot
   `lay`, on a playground swing nothing. The window "Statistik" from the pause menu shows the rows (Steg with its
   metres, Trappturer, Tid i lägenheten, Satt ner, Lagt sig; no Tvättat händerna or Vardagsuppdrag klara at zero)
   and "0 av 40 medaljer". #2876: the living room and an upper room count once each in `visited`, then the garage's
   hall ("g:Garage") and Hus L's lift car ("g:Hiss"); a roof from the export's spawn.roofs counts once in `things.roofs`
   and twice in `roofs` (on it, on it again, down to the street and back up); the rows "Tak besökta" and
   "Rum besökta N av 33" show in the web's places.
2. Byt spelare → B (the map restarts as B): B starts at zero, a tap counts in taps; B's doors stand at 499 (seeded
   through Bump) and one real door opening reaches 500 = Dörrvakt level 1 with today's day; the window shows it.
   #2876: Mackor and Diskat för hand at 0, no Soppåsar utburna; BP_LundenDishwasher.Finish counts dishwasher, a cheese
   sandwich's last bite sandwiches (a butter-only one nothing), and the rows show the subs and bags in the web's order.
   The oven's door opening, the hob switched on (UseHob on its box; off counts nothing), a finished jug (TickBrew) and
   StartTurbo count appliances, brews and turbo; with seeded duckFeeds the kitchen rows show in the web's order.
   The hood's fan switched on and off with UseHood counts hood once; with seeded fruit, toaster and chicken their rows
   show in the web's order.
3. Byt spelare → A: A's counters are what A did (doors 2, lights 1, no taps), each player has its own slot file.
4. #2877, with -LundenBoardsBridge=<dir> (the test plays the launcher there): RequestSync writes sync-<guid>.csv with A's
   id, name and board counters only; a result with higher levels (and an unknown medal) raises A's levels and days, a
   lower one changes nothing, and the window shows it. Removing B (not active) deletes B's LundenStats slot.
Run: copy this file to unreal/Lunden/Content/Python/ (untracked) and
    run-tests.ps1 -Filter Editor.Python.Lunden.test_stats [-WithRhi for pictures] [-ExtraArgs "-LundenBoardsBridge=<empty dir>"]
Writes Saved/Stats2644/result.json (+ stats-a.png, stats-b.png, medals-a.png, medals-b.png with a GPU); logs LUNDEN_STATS_TEST_OK.
"""
import codecs
import csv
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
import traceback

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

NETWORK = u.load_class(None, "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C")
SHARED = u.load_class(None, "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom.BPC_LundenSharedRoom_C")

OUT = PROJECT / "Saved/Stats2644"
OUT.mkdir(parents=True, exist_ok=True)
FOLDER = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SaveGames"
LIBRARY = u.get_default_object(u.load_class(None, "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"))
PLAYERS = u.load_class(None, "/Game/Lunden/Save/WBP_LundenPlayers.WBP_LundenPlayers_C")
STATS = u.load_class(None, "/Game/Lunden/Stats/WBP_LundenStats.WBP_LundenStats_C")
MEDALS = u.load_class(None, "/Game/Lunden/Stats/WBP_LundenMedals.WBP_LundenMedals_C")
HALL = (2.4, 9.6)  # m (web x, z): open floor in the living room, Entréplan (assumption: no furniture in 1.5 m east)
UPPER = (1.4, 2.2)  # m: open floor on Övre plan (assumption)
STRIDE_WALK = 0.62  # src/config.js PLAYER.strideWalk
DOOR = "door_l0_x85_z305"  # an L1007 room door, closed at start
DOOR_B = "door_l0_x215_z525"
SWITCH = "light_fixture_l0_x189_z316"
FRIDGE = "int_kylskapet_l0_x375_z513__15"
SASH = "window_l0_x318_z1263"
TAP = "tap_koksblandaren_l0_x531_z208"
OVEN = "int_ugnen_l0_x494_z78"  # #2876: the oven's door, an appliance on the web (src/ovens.js)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []


# #2876: the counters of other features and their rows in the web's order (src/stats.js statRows)
COUNTED = (("ponyPets", 1), ("squirrelFeeds", 2), ("love", 2), ("greets", 3), ("jetpackMetres", 12), ("flights", 2), ("gymReps", 5), ("catFishFeeds", 1), ("magic", 4),
           ("car", 2), ("target", 30), ("danceSeconds", 7), ("splashes", 4), ("cuts", 3), ("shattered", 2), ("shatterRange", 5), ("falls", 1), ("nest", 2),
           ("fruit", 2), ("toaster", 1), ("chicken", 3),  # #2876: build_fruit.py, build_toaster.py, build_chicken_pieces.py
           ("clips", 3),  # #3221: Laptopen's Klipp feed (lime_clips.py)
           ("lids", 2), ("flushes", 3), ("toiletPaper", 1),  # #3346: the toilets (build_toilet.py)
           ("read", 2),  # #3347: the book's reading panel (build_book.py)
           ("pingpingHugs", 3))  # #3348: Pingping's hugs (build_pingping.py)
FOOD = {"fried": 1, "burnt": 1, "airfried": 3, "friesBurnt": 1, "fish": 1, "catFish": 1, "fries": 1, "petted": 2, "mieleHugs": 1}
FOOD_ROWS = ("Klappade katter   2", "Miele hittad   1  ·  1 kramar", "Ute i vädret   4  ·  regn 1, snö 1, hagel 1, åska 1", "Fiskpinnar uppätna   1", "Fiskpinnar stekta   1  ·  1 brända",
             "Omgångar i airfryern   3", "Pommes frites uppätna   1  ·  1 brända omgångar", "Fiskpinnar katten ätit   1",
             "Fiskar fångade   3  ·  mört 2, gädda 1", "Fångade fiskar uppätna   1", "Avdrag   −6  ·  bränt 2")
COUNTED_ROWS = ("Klappade hästar   1", "Matade ekorrar   2", "Toalettlock   2", "Spolningar   3", "Toapapper slängt   1", "Kärlek   2 pussar  ·  200 poäng", "Hälsat   3", "Jetpack uppåt   12 höjdmeter", "Jetpackturer   2",
                "Danstid   7 sekunder", "Repetitioner på utegymmet   5", "Råa fiskar katten ätit   1", "Boken läst   2", "Kramar till Pingping   3", "Bilen kallad   2",
                "Trollstavsträffar   4", "Måltavlepoäng   30", "Nerf-pilar som träffat   4", "Lightsaber-hugg   3", "Saker sönderskjutna   2  ·  5 avståndspoäng",
                "Klipp sedda på laptopen   3", "Frågat de smarta högtalarna   2", "Fall   1")


def call(name, *args):
    world = editor.get_game_world() or editor.get_editor_world()
    return LIBRARY.call_method(name, (*args, world))


def check(label, ok, **more):
    result.setdefault("checks", []).append({"check": label, "ok": bool(ok), **more})
    if not ok:
        problems.append(f"{label}: {more}")


def snapshot(path, data, welcome=""):
    """The launcher's peers.csv with the room's packet (as test_network_shared writes it)."""
    escapes = [("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["Key", "SourceString"])
        for key, text in [("Packet", "1\tlocal"), ("Events", welcome), ("Shared", data)]:
            for char, encoded in escapes:
                text = text.replace(char, encoded)
            writer.writerow([key, text])


def sent(folder):
    """Every packet the game wrote to the bridge."""
    rows = []
    for file in folder.glob("game-*.csv"):
        data = file.read_bytes()
        text = data.decode("utf-16" if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)) else "utf-8-sig")
        rows.append(next(csv.DictReader(io.StringIO(text)))["SourceString"].replace("\\t", "\t"))
    return rows


slots = save_isolation.isolate()
first = call("ListPlayers")[2]
call("SetPlayerName", "Spelare A")
second = call("CreatePlayer", "Spelare B")
call("SelectPlayer", first)
result["players"] = {"A": first, "B": second}

world = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
world.get_world_settings().set_editor_property(
    "default_game_mode", u.load_class(None, "/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C"))
u.AutomationScheduler.set_latent_command_timeout(900)
levels.editor_request_begin_play()


@u.AutomationScheduler.add_latent_command
def run():
    try:
        deadline = time.monotonic() + 780

        def wait(frames):
            for _ in range(frames):
                yield

        def pawn_in(old=None):
            while True:
                if time.monotonic() > deadline:
                    raise RuntimeError("no pawn")
                game = editor.get_game_world()
                pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
                pawn = pc.get_controlled_pawn() if pc else None
                if pawn and game != old:
                    yield from wait(10)
                    return game, pc
                yield

        def component(actor, name):
            return next((x for x in actor.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == name), None)

        def thing(game, ident):
            """The interactable for an export id; waits until its streamed level is in."""
            while True:
                found = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + ident)
                if found:
                    return found[0]
                if time.monotonic() > deadline:
                    raise RuntimeError("no interactable " + ident)
                yield

        def use(game, ident, method="ToggleDoor"):
            actor = yield from thing(game, ident)
            actor.call_method(method)
            yield from wait(5)

        def counters(stats):
            saved = stats.call_method("LoadStats")
            return {str(k): int(v) for k, v in saved.get_editor_property("Counters").items()}, \
                {str(k): int(v) for k, v in saved.get_editor_property("MedalLevels").items()}, \
                {str(k): str(v) for k, v in saved.get_editor_property("MedalDates").items()}

        def menu_button(pc, name):
            ui = component(pc, "BPC_LundenUI_C")
            menu = ui.get_editor_property("Menu")
            menu.call_method("Open", (False,))
            yield
            menu.get_editor_property("Ext" + name).get_editor_property("on_clicked").broadcast()
            yield from wait(3)

        def window(game, pc, cls, name):
            yield from menu_button(pc, name)
            made = [w for w in u.ObjectIterator(cls) if w.get_world() == game and w.is_in_viewport()]
            if len(made) != 1:
                raise RuntimeError(f"{name} made {len(made)} windows")
            return made[0]

        def text(w, key):
            return str(w.get_editor_property(key).get_content().get_text())

        def grid(w, holder):
            """The cells of a window's list, past the hidden plain text `holder` (stats_window.py)."""
            return w.get_editor_property(holder).get_parent().get_child_at(0).get_all_children()

        def shown_rows(w):
            """(label, value + small line) of each row on the Statistik page, as Describe's text has them."""
            out = []
            for cell in grid(w, "Rows"):
                if cell.get_visibility() == u.SlateVisibility.COLLAPSED:
                    continue
                line, small = cell.get_child_at(0).get_child_at(0).get_all_children()
                _, label, value = (c for c in line.get_all_children())
                under = str(small.get_text())
                out.append((str(label.get_text()), str(value.get_text()) + (f"  ·  {under}" if under else "")))
            return out

        def top_medal(w):
            _, name, state, _, progress = grid(w, "Medals")[0].get_child_at(0).get_child_at(0).get_all_children()
            return [str(block.get_text()) for block in (name, state, progress)]

        def picture(game, name, settle=30, each=None):
            if "-nullrhi" in u.SystemLibrary.get_command_line().lower():
                return
            yield from wait(settle)
            shots = PROJECT / "Saved/Screenshots/WindowsEditor"
            before = {f.name for f in shots.glob("*.png")} if shots.exists() else set()
            u.SystemLibrary.execute_console_command(game, "shot showui")
            for _ in range(60):
                if each:
                    each()
                yield
            new = [f for f in shots.glob("*.png") if f.name not in before] if shots.exists() else []
            if new:
                (OUT / name).write_bytes(max(new, key=lambda f: f.stat().st_mtime).read_bytes())

        def switch_to(game, pc, index):
            w = yield from window(game, pc, PLAYERS, "Players")
            w.call_method("Pick", (index,))
            return (yield from pawn_in(game))

        # 1. player A
        game, pc = yield from pawn_in()
        stats = component(pc, "BPC_LundenStats_C")
        check("controller has the stats component", stats is not None)
        listener = stats.get_editor_property("Listener")
        check("listener spawned", listener is not None and listener.get_class().get_name() == "BP_LundenStatsListener_C")
        check("player A active", call("GetPlayerId") == first)
        # #2878: A joins a shared room through the players bridge; the room opens and closes DOOR_B
        pawn = pc.get_controlled_pawn()
        room, net = pawn.get_component_by_class(SHARED), pawn.get_component_by_class(NETWORK)
        check("pawn has the shared room and network", room is not None and net is not None)
        while not room.get_editor_property("DoorListener"):
            if time.monotonic() > deadline:
                raise RuntimeError("the shared room did not start its door listener")
            yield
        bridge = Path(tempfile.mkdtemp(dir=PROJECT / "Saved"))
        peers = bridge / "peers.csv"
        net.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(bridge).replace("%", "%25").replace(" ", "%20")
                                           .replace(",", "%2C").replace(")", "%29"),))

        def room_says(header, welcome=""):
            snapshot(peers, header, welcome)
            net.call_method("ReadPeers")
            room.call_method("RefreshShared")
            yield from wait(5)

        try:
            other = yield from thing(game, DOOR_B)
            ids = dict(room.get_editor_property("DoorIds"))
            wire = ids.get(str(other.get_editor_property("Id")))
            check("DOOR_B has a shared-room id", wire is not None, id=str(other.get_editor_property("Id")))
            closed_before = not other.get_editor_property("TargetOpen")
            yield from room_says(f"1\tlocal\t10\t10\t1\t{wire}", '1\tw\tlocal\t{"t":"w","i":"local"}')
            c, _, _ = counters(stats)
            opened = other.get_editor_property("TargetOpen")
            result["sharedRoom"] = {"wire": wire, "joined": room.get_editor_property("Joined"), "openedByRoom": opened,
                                    "doorsAfterRoomOpen": c.get("doors", 0)}
            check("the room's snapshot opened DOOR_B", closed_before and room.get_editor_property("Joined") and opened)
            check("a door another player opens counts nothing", c.get("doors", 0) == 0, counters=c)
            check("ApplyingDoors is cleared after the room's doors", not room.get_editor_property("ApplyingDoors"))
            check("the room's door is not echoed to the room", not any(r.startswith("shared\tdr\t") for r in sent(bridge)))
            yield from room_says("1\tlocal\t10\t10\t2\t")
            check("the room's snapshot closed DOOR_B", not other.get_editor_property("TargetOpen"))

            # A's own opening, in the room. The room re-applies its snapshot every 2 s (ApplyDoorState's timer), so the
            # fixture answers at once, in the same frame, as the real room does: a new revision with A's door open.
            mine = yield from thing(game, DOOR)
            own = ids.get(str(mine.get_editor_property("Id")))
            mine.call_method("ToggleDoor")
            snapshot(peers, f"1\tlocal\t10\t10\t3\t{own}")
            net.call_method("ReadPeers")
            room.call_method("RefreshShared")
            yield from wait(5)
            c, _, _ = counters(stats)
            result["sharedRoom"]["ownDoorSent"] = bool(own) and f"shared\tdr\t{own}\t1" in sent(bridge)
            check("A's own door opening is sent to the room", result["sharedRoom"]["ownDoorSent"], wire=own)
            check("door opening counts once", c.get("doors") == 1 and mine.get_editor_property("TargetOpen"), counters=c)
            until = time.monotonic() + 2.5  # past the 2 s re-apply: the room's echo of A's door changes and counts nothing
            while time.monotonic() < until:
                yield
            c, _, _ = counters(stats)
            check("the room's echo of A's door counts nothing", c.get("doors") == 1 and mine.get_editor_property("TargetOpen"),
                  counters=c)
            yield from room_says("1\t\t-1\t-1\t4\t")
            check("A left the room", not room.get_editor_property("Joined"))
        finally:
            net.call_method("ConfigureBridge", ("",))
            shutil.rmtree(bridge, ignore_errors=True)

        yield from use(game, DOOR, "OpenDoor")
        yield from use(game, DOOR, "CloseDoor")
        c, _, _ = counters(stats)
        check("open again and closing count nothing", c.get("doors") == 1, counters=c)
        yield from use(game, DOOR)
        yield from use(game, SWITCH)
        yield from use(game, FRIDGE)
        yield from use(game, SASH)
        c, _, _ = counters(stats)
        check("A: doors 2, lights 1, fridge 1, cabinets 1", (c.get("doors"), c.get("lights"), c.get("fridge"), c.get("cabinets"))
              == (2, 1, 1, 1), counters=c)

        # #2876: walking, stairs, time at home, sitting and lying
        half = pawn.capsule_component.get_scaled_capsule_half_height() + 3

        def place(x, z, floor):
            pawn.set_actor_location(u.Vector(x * 100, z * 100, floor * 100 + half), False, True)
            yield from wait(30)

        def flush():
            stats.call_method("Flush")
            yield from wait(3)
            return counters(stats)[0]

        c0 = yield from flush()
        yield from place(*HALL, 0)
        c1 = yield from flush()
        check("a teleport into the flat counts no metres or steps", (c1.get("metres", 0), c1.get("steps", 0))
              == (c0.get("metres", 0), c0.get("steps", 0)), before=c0, after=c1)
        start = u.GameplayStatics.get_time_seconds(game)  # (#3355: game time; -FixedFps runs it slower than the wall clock)
        for _ in range(150):
            pawn.add_movement_input(u.Vector(1, 0, 0), 1.0)
            yield
        yield from wait(20)
        walked = pawn.get_actor_location().x / 100 - HALL[0]  # after it has stopped (the metres count the last slide too)
        pending = stats.get_editor_property("PendingMetres")
        c2 = yield from flush()
        metres = c2.get("metres", 0) - c1.get("metres", 0) + pending
        steps = c2.get("steps", 0) - c1.get("steps", 0)
        result["walk"] = {"walked": walked, "metres": metres, "steps": steps, "seconds": c2.get("seconds", 0)}
        check("walking counts metres", abs(metres - walked) < 0.2 and metres > 0.8, walk=result["walk"])
        check("a step every stride", abs(steps - metres // STRIDE_WALK) <= 1 and steps >= 1, walk=result["walk"])
        check("time in the flat", c2.get("seconds", 0) >= int(u.GameplayStatics.get_time_seconds(game) - start) - 1, walk=result["walk"])
        yield from wait(20)
        yield from place(*UPPER, 3.25)
        yield from place(*HALL, 0)
        c3 = yield from flush()
        check("up and down count two stair trips", c3.get("stairs", 0) - c2.get("stairs", 0) == 2, counters=c3)
        # #2876: rooms visited (src/main.js visitRoom) and roofs (bump('roofs', 1, roof.id)), place_visits.py
        flat = [k for k in c3 if k.startswith("seen.visited.")]
        check("#2876: the living room and the upper room count once each", "seen.visited.0:Vardagsrum" in c3
              and any(k.startswith("seen.visited.1:") for k in c3) and c3.get("things.visited") == len(flat)
              and c3.get("visited") == len(flat), rooms=flat)
        yield from place(-30.0, 23.0, -3.0)  # the garage's west hall (GARAGE.rects hallW)
        yield from place(-18.2, 11.0, 0.0)  # Hus L's lift car at the entrance floor (CORE.lift)
        yield from place(*HALL, 0)
        c4 = yield from flush()  # (#3355: the visits are saved at the next Flush, not at once)
        places = sorted(k[len("seen.visited."):] for k in c4 if k.startswith("seen.visited."))
        result["rooms"] = places
        check("#2876: the garage and the lift count as rooms, the living room not again", "g:Garage" in places and "g:Hiss" in places
              and c4.get("things.visited") == len(places) == c4.get("visited") and len(places) == len(flat) + 2, rooms=places)
        ids, low, high = (list(stats.get_editor_property(k)) for k in ("RoofIds", "RoofMin", "RoofMax"))
        roof = next(i for i in range(len(ids)) if high[i].z - low[i].z < 25 and min(high[i].x - low[i].x, high[i].y - low[i].y) > 200)
        on_roof = u.Vector((low[roof].x + high[roof].x) / 2, (low[roof].y + high[roof].y) / 2, (low[roof].z + high[roof].z) / 2 + half)
        r0 = counters(stats)[0]
        for _ in range(2):  # on it twice in a row: one visit; off (on the ground) and on again: a second visit, still one roof
            pawn.set_actor_location(on_roof, False, True)
            yield from wait(40)
        pawn.set_actor_location(u.Vector(287.5, -1200, half), False, True)
        yield from wait(30)
        pawn.set_actor_location(on_roof, False, True)
        yield from wait(40)
        r1 = counters(stats)[0]
        result["roof"] = {"id": ids[roof], "at": [on_roof.x, on_roof.y, on_roof.z], "before": r0.get("roofs", 0), "after": r1.get("roofs", 0)}
        check("#2876: standing on a roof counts it once as a roof, each new stand as a visit", f"seen.roofs.{ids[roof]}" in r1
              and r1.get("things.roofs", 0) - r0.get("things.roofs", 0) == (0 if f"seen.roofs.{ids[roof]}" in r0 else 1)
              and r1.get("roofs", 0) - r0.get("roofs", 0) == 2, roof=result["roof"], counters=r1)
        yield from place(*HALL, 0)
        def at_home():  # the slot's seconds and the ones the next Flush writes (its 2 s timer runs meanwhile)
            return counters(stats)[0].get("seconds", 0) + stats.get_editor_property("PendingSeconds")

        outside = at_home()
        pawn.set_actor_location(u.Vector(287.5, -1200, half), False, True)  # START, out on the street
        yield from wait(90)
        check("no time counted outdoors", abs(at_home() - outside) < 0.05, before=outside, after=at_home())
        check("leaving the flat is no stair trip", counters(stats)[0].get("stairs", 0) == c3.get("stairs", 0))
        rest = component(pawn, "BPC_LundenRest_C")
        names, lies = list(rest.get_editor_property("SpotName")), list(rest.get_editor_property("SpotLie"))
        picks = {"sofa": next(i for i, n in enumerate(names) if n == "soffan" and not lies[i]),
                 "bed": next(i for i, n in enumerate(names) if n == "sängen" and lies[i]),
                 "swing": next(i for i, n in enumerate(names) if n in ("gungan", "skolgungan"))}
        seen = {}
        for what, index in picks.items():
            rest.call_method("BeginRest", (index,))
            yield from wait(40)
            rest.call_method("StandUp")
            yield from wait(20)
            seen[what] = dict(counters(stats)[0])
        result["rest"] = {k: (v.get("sat", 0), v.get("lay", 0)) for k, v in seen.items()}
        check("sofa sat, bed lay, swing nothing", result["rest"] == {"sofa": (1, 0), "bed": (1, 1), "swing": (1, 1)}, rest=result["rest"])
        yield from place(*HALL, 0)
        c = yield from flush()

        w = yield from window(game, pc, STATS, "Stats")
        rows = text(w, "Rows")
        check("A's rows are in the page's own columns (#3122)", shown_rows(w) == [line.partition("   ")[0::2] for line in rows.splitlines()], shown=shown_rows(w)[:5])
        yield from picture(game, "stats-a.png")
        w.remove_from_parent()
        w = yield from window(game, pc, MEDALS, "Medals")
        count, medals = text(w, "Count"), text(w, "Medals")
        result["A"] = {"rows": rows, "count": count, "medals": medals.splitlines()[:6]}
        check("A's window rows", "Dörrar öppnade   2" in rows and "Lampor tända   1" in rows and "Kranar påslagna   0" in rows, rows=rows)
        seconds = c.get("seconds", 0)
        clock = f"{seconds // 60}:{seconds % 60:02d}"
        check("A's window: the #2876 rows", f"Steg   {c.get('steps', 0)}  ·  {c.get('metres', 0)} m" in rows
              and f"Trappturer   {c.get('stairs', 0)}" in rows and "Satt ner   1" in rows and "Lagt sig   1" in rows
              and f"Tid i lägenheten   {clock}" in rows and "Tvättat händerna" not in rows
              and "Toalettlock   0" in rows and "Spolningar   0" in rows and "Toapapper slängt" not in rows  # #3346
              and "Boken läst   0" in rows and "Kramar till Pingping   0" in rows  # #3347, #3348
              and "Vardagsuppdrag klara" not in rows, rows=rows, clock=clock)
        visit_rows = [f"Tak besökta   {c.get('things.roofs', 0)}", f"Rum besökta   {c.get('things.visited', 0)} av 33"]
        check("#2876: A's window shows the roofs and rooms visited in the web's places", all(line + "\n" in rows for line in visit_rows)
              and rows.index(visit_rows[0]) < rows.index("Cyklat") and rows.index("Fall") < rows.index(visit_rows[1]) < rows.index("Tid i lägenheten"),
              rows=rows, want=visit_rows)
        check("A's window medals", count == "0 av 40 medaljer" and "Dörrvakt  ·  Låst" in medals
              and "2 / 500 dörrar öppnade" in medals and medals.rstrip().endswith("Hemlig medalj"), count=count)
        yield from picture(game, "medals-a.png")
        w.remove_from_parent()

        # 2. player B
        game, pc = yield from switch_to(game, pc, 1)
        stats = component(pc, "BPC_LundenStats_C")
        check("player B active", call("GetPlayerId") == second)
        c, _, _ = counters(stats)
        check("B starts at zero", c == {}, counters=c)
        yield from use(game, TAP)
        stats.call_method("Bump", ("doors", 499))
        # (slow motion while the medal shows: at the test's frame rate its 2.6 s pass while the door is used)
        u.SystemLibrary.execute_console_command(game, "slomo 0.05")
        yield from use(game, DOOR)
        c, m, d = counters(stats)
        today = stats.call_method("Today")
        check("B: taps 1, doors 500, Dörrvakt level 1 today", c.get("taps") == 1 and c.get("doors") == 500
              and m.get("doors") == 1 and d.get("doors") == today, counters=c, levels=m, dates=d)
        # #2877: the level reached while playing spins its medal in the middle of the screen (src/medals.js show)
        yield from wait(5)
        pop = stats.get_editor_property("Pop")
        shown = {"pops": stats.get_editor_property("Pops"),
                 "name": text(pop, "Name") if pop else None,
                 "level": text(pop, "Level") if pop else None,
                 "sound": stats.get_editor_property("MedalSound").get_name()}
        result["medalPop"] = shown
        check("the live level spins its medal with sfx.medal (#2877)", shown == {"pops": 1, "name": "Dörrvakt", "level": "NIVÅ 1",
                                                                       "sound": "SW_LundenMedal"}, shown=shown)
        for _ in range(200):  # (mid-spin, fully shown: the box is in after 20 % of the 2.6 s)
            if stats.get_editor_property("PopT") >= 0.6 or not stats.get_editor_property("Pop"):
                break
            yield
        pop = stats.get_editor_property("Pop")
        posed = {"opacity": pop.get_editor_property("Pop").get_render_opacity() if pop else None,
                 "turn": pop.get_editor_property("Turn").get_editor_property("render_transform").scale.x if pop else None}
        posed["t"] = stats.get_editor_property("PopT")
        if pop:
            pop.call_method("Animate", (0.6,))
            posed["at06"] = [pop.get_editor_property("Pop").get_render_opacity(),
                             pop.get_editor_property("Turn").get_editor_property("render_transform").scale.x,
                             pop.get_editor_property("Pop").get_editor_property("render_transform").scale.x]
        result["medalPopPose"] = posed
        check("it is shown in the viewport; 0.6 s in it is fully shown and turned (#2877)", pop is not None and pop.is_in_viewport()
              and posed["at06"][0] > 0.99 and abs(posed["at06"][1] - 0.4296) < 0.02 and abs(posed["at06"][2] - 1) < 0.01, posed=posed)

        yield from picture(game, "stats-medal-pop.png", settle=0)
        u.SystemLibrary.execute_console_command(game, "slomo 1")
        for _ in range(900):
            if not stats.get_editor_property("Pop"):
                break
            yield
        check("and is gone after its 2.6 s", not stats.get_editor_property("Pop") and stats.get_editor_property("Pops") == 1)
        w = yield from window(game, pc, STATS, "Stats")
        rows = text(w, "Rows")
        w.remove_from_parent()
        w = yield from window(game, pc, MEDALS, "Medals")
        count, medals = text(w, "Count"), text(w, "Medals")
        card = top_medal(w)
        check("B's first medal card (#3122)", card == ["Dörrvakt", f"Nivå 1 · {today}", "500 / 1 250 dörrar öppnade"], card=card)
        yield from picture(game, "medals-b.png")
        result["B"] = {"rows": rows, "count": count, "medals": medals.splitlines()[:6]}
        check("B's window", count == "1 av 40 medaljer" and medals.startswith(f"Dörrvakt  ·  Nivå 1  ·  {today}")
              and "500 / 1 250 dörrar öppnade" in medals and "Kranar påslagna   1" in rows, medals=medals[:200], rows=rows)
        check("#2876: B's rows of what other features count, at zero", "Jetpack uppåt   0 höjdmeter\n" in rows
              and all(f"{name}   0\n" in rows for name in ("Jetpackturer", "Trollstavsträffar", "Måltavlepoäng", "Fall"))
              and not any(name in rows for name in ("Kärlek", "Hälsat", "Repetitioner", "Råa fiskar")), rows=rows)
        check("#2876: B's household rows at zero", "Mackor   0\n" in rows and "Diskat för hand   0\n" in rows
              and "Soppåsar utburna" not in rows and "gurkskivor" not in rows and "diskmaskinen" not in rows, rows=rows)
        w.remove_from_parent()
        # #2876: a finished dishwasher programme (DishProgramme.finish) and an eaten-up sandwich with cheese on it
        # (cooking.js eat) count through their own Blueprints; a bag out and cucumber slices are counted in test_waste
        # and test_sandwich, here only their rows
        washer = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Dishwasher/BP_LundenDishwasher.BP_LundenDishwasher_C"))
        washer.call_method("Finish")
        sandwich = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenSandwich.BP_LundenSandwich_C"))
        for key, value in (("Exists", True), ("InHand", True), ("Bites", 1), ("CheeseN", 1), ("CucN", 0), ("HasButter", True)):
            sandwich.set_editor_property(key, value)
        sandwich.call_method("Bite")
        for key, value in (("Exists", True), ("InHand", True), ("Bites", 1), ("CheeseN", 0)):  # butter only: no sandwich
            sandwich.set_editor_property(key, value)
        sandwich.call_method("Bite")
        yield from wait(3)
        stats.call_method("Bump", ("rubbishOut", 1))
        stats.call_method("Bump", ("cucumberSlices", 3))
        stats.call_method("Bump", ("washed", 2))
        c, _, _ = counters(stats)
        check("#2876: the dishwasher and the sandwich count", (c.get("dishwasher"), c.get("sandwiches")) == (1, 1), counters=c)
        # #2876, third group: the oven's door opening (and shutting, which counts nothing), the hob switched on and off, a
        # finished jug of coffee and a coffee turbo count as on the web; duckFeeds (counted by the ducks, #2939) is seeded
        yield from use(game, OVEN)
        yield from use(game, OVEN)
        hob = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenHob.BP_LundenHob_C"))
        for _ in range(2):
            hob.call_method("UseHob", (hob.get_editor_property("HobBox"), None, False))
        coffee = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenCoffee.BP_LundenCoffee_C"))
        # a whole jug through the brew's own steps (Brewing is not editable on an instance): water from the tap into the
        # jug and the tank, a scoop of grounds, the switch, then one tick past BrewSeconds finishes it
        coffee.call_method("FillJug", (True,))
        coffee.call_method("PourWater")
        coffee.call_method("FillScoop")
        coffee.call_method("AddGrounds")
        coffee.call_method("ToggleBrew", (True, True))
        brewing = coffee.get_editor_property("Brewing")
        coffee.call_method("TickBrew", (coffee.get_editor_property("BrewSeconds") + 0.1, True, True))
        check("#2876: the jug brews and finishes", brewing and not coffee.get_editor_property("Brewing"))
        turbo = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Generated/Turbo/BP_LundenTurbo.BP_LundenTurbo_C"))
        turbo.call_method("StartTurbo")
        turbo.call_method("StopTurbo")
        stats.call_method("Bump", ("duckFeeds", 2))
        # #2876: the cooker hood's fan through E's UseHood: on counts `hood`, off counts nothing
        kitchen_oven = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenOven.BP_LundenOven_C"))
        hood_box = kitchen_oven.get_editor_property("HoodBox")
        hood_on = []  # (UseHood's Used is False when the fan's sound did not spawn, as without an audio device)
        for _ in range(2):
            kitchen_oven.call_method("UseHood", (hood_box,))
            hood_on.append(kitchen_oven.get_editor_property("HoodOn"))
        check("#2876: the hood's fan switches on and off", hood_on == [True, False], on=hood_on)
        # #2876: counted by their own features (the jetpack, the gym, the wand, the Nerf board, a kiss, a wave, a fall)
        for key, n in COUNTED:
            stats.call_method("Bump", (key, n))
        yield from wait(3)
        c, _, _ = counters(stats)
        kitchen = {k: c.get(k) for k in ("appliances", "brews", "turbo", "duckFeeds", "cabinets", "hood")}
        result["B"]["kitchen"] = kitchen
        check("#2876: oven door and hob on count appliances, a jug brews, a turbo turbo", kitchen == {
            "appliances": 2, "brews": 1, "turbo": 1, "duckFeeds": 2, "cabinets": None, "hood": 1}, kitchen=kitchen)
        for _ in range(1200):  # (the levels stream in after the restart as B: the light's and the cat's figures)
            sky = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"))
            cat = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Cats/BP_LundenIndoorCat.BP_LundenIndoorCat_C"))
            if sky and cat and all(len(cat.get_editor_property(n)) and all(cat.get_editor_property(n)) for n in ("FigureActors", "Figures")):
                break
            yield
        # #2876: a fish finger and fries in the running air fryer turn golden and burn, are eaten, and a cat is patted and hugged
        oven = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Kitchen/BP_LundenOven.BP_LundenOven_C"))
        hob = oven.get_editor_property("Hob")

        # (the statistics windows above were removed without their Stäng button, which leaves the game paused: the
        # fryer's step does nothing in a paused game)
        u.GameplayStatics.set_game_paused(game, False)

        def fry(**state):
            for name, value in {**state, "FryerOpen": False, "FryerTravel": 0.0, "FryerDone": False, "FryerLeft": 0.2, "FryerRunning": True}.items():
                oven.set_editor_property(name, value)
            hob.set_editor_property("FishOut", True)
            for name in ("FishFriedBefore", "FishBurntBefore"):  # (TickOven's, before each step)
                oven.set_editor_property(name, oven.get_editor_property("FishCook") >= oven.get_editor_property(
                    {"FishFriedBefore": "FishSeconds", "FishBurntBefore": "FishBurnAt"}[name]))
            for _ in range(3):  # the fryer's own step, as the jug's TickBrew above
                oven.call_method("TickFryer", (0.1,))
            yield
            check("#2876: the batch is done", oven.get_editor_property("FryerDone"), left=oven.get_editor_property("FryerLeft"),
                  paused=u.GameplayStatics.is_game_paused(game), powered=oven.call_method("Powered"))
        yield from fry(FishInFryer=True, FriesCount=0, FishCook=oven.get_editor_property("FishSeconds") - 0.05)
        golden = dict(counters(stats)[0])
        yield from fry(FishInFryer=True, FishCook=oven.get_editor_property("FishBurnAt") - 0.05)
        yield from fry(FishInFryer=False, FriesCount=6, FriesCook=oven.get_editor_property("FriesBurnAt") - 0.05)
        yield from fry(FishInFryer=False, FriesCount=0)  # an empty run counts nothing
        fish = hob.get_editor_property("Fish")
        for in_hand in (True, False):
            hob.set_editor_property("FishOut", True)
            oven.set_editor_property("FishBitten", oven.get_editor_property("FishBites") - 1)
            if in_hand:
                fish.attach_to_actor(u.GameplayStatics.get_player_pawn(game, 0), "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD,
                                     u.AttachmentRule.KEEP_WORLD, False)
            else:
                fish.detach_from_actor()
            oven.call_method("EatOven", (fish,))
        oven.set_editor_property("FriesServings", [3] + [0] * 8)
        oven.call_method("EatOven", (oven.get_editor_property("FriesBunches")[0],))
        for name, value in (("Figure", 0), ("Visible", True), ("Carried", False), ("Leaving", False), ("PetT", 0.0), ("IsMiele", False)):
            cat.set_editor_property(name, value)
        cat.call_method("Pet")
        cat.call_method("Pet")  # still being patted: not a new pat
        cat.set_editor_property("Carried", True)
        for miele in (False, True):
            cat.set_editor_property("IsMiele", miele)
            cat.set_editor_property("LastHug", -100.0)
            cat.call_method("Hug")
        for name, value in (("Carried", False), ("IsMiele", False), ("Visible", False), ("PetT", 0.0)):
            cat.set_editor_property(name, value)
        stats.call_method("Bump", ("miele", 1))
        # #2876: 20 m outdoors in a shower count once, as the kind it is at the end; a new shower counts anew
        weather = {name: sky.get_editor_property(name) for name in ("Rain", "Snow", "Hail", "Storm")}
        pawn = u.GameplayStatics.get_player_pawn(game, 0)
        home = pawn.get_actor_location()

        def shower(metres, **sets):
            for name, value in {"Rain": 0.0, "Snow": 0.0, "Hail": False, "Storm": False, **sets}.items():
                sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
            for _ in range(metres // 5):  # (no change notice: the editor would build the component anew)
                stats.set_editor_property("Moved", 5.0, u.PropertyAccessChangeNotifyMode.NEVER)
                stats.call_method("Shower", (0.5,))
        pawn.set_actor_location(u.Vector(287.5, -1200.0, 95.8), False, True)  # (the start in the street)
        stats.call_method("Locate")
        shower(5)
        shower(15, Rain=0.6)
        early = counters(stats)[0].get("walkRain", 0)
        shower(40, Rain=0.6)
        shower(5)
        shower(40, Rain=0.2)  # (a drizzle under `min` counts nothing)
        shower(5)
        shower(20, Snow=0.6)
        shower(5)
        shower(20, Rain=0.6, Hail=True)
        shower(5)
        shower(20, Rain=0.6, Storm=True)
        shower(5)
        pawn.set_actor_location(u.Vector(500.0, 300.0, 100.0), False, True)  # (inside the flat)
        stats.call_method("Locate")
        shower(40, Rain=0.6)
        shower(5)
        pawn.set_actor_location(home, False, True)
        stats.call_method("Locate")
        for name, value in weather.items():
            sky.set_editor_property(name, value, u.PropertyAccessChangeNotifyMode.NEVER)
        c = counters(stats)[0]
        walks = {k: c.get(k, 0) for k in ("walkRain", "walkSnow", "walkHail", "walkStorm")}
        check("#2876: showers count once each, outdoors, from 20 m", early == 0 and walks == dict.fromkeys(walks, 1), early=early, walks=walks)
        for key, n in (("fishCaught", 3), ("fishBySpecies.gädda", 1), ("fishBySpecies.mört", 2), ("fishEaten", 1)):
            stats.call_method("Bump", (key, n))
        c, _, _ = counters(stats)
        food = {k: c.get(k, 0) for k in FOOD}
        result["B"]["food"] = food
        check("#2876: golden before burnt", golden.get("fried") == 1 and golden.get("airfried") == 1 and "burnt" not in golden, golden=golden)
        check("#2876: fish fingers, fries, pats and hugs count", food == FOOD, food=food, want=FOOD)
        # Exercise the same UseGrill entry point as E. Setting an existing fire when restoring the save skips the counter.
        for which in ("courtyard", "patio"):
            grill, = u.GameplayStatics.get_all_actors_with_tag(game, "grill:" + which)
            pick = grill.get_editor_property("Pick")
            grill.call_method("SetOn", (True,))
            before, _, _ = counters(stats)
            check(f"#2876: restoring a {which} fire does not count", before.get("grill", 0) == (0 if which == "courtyard" else 1))
            grill.call_method("UseGrill", (pick, False))
            grill.call_method("UseGrill", (pick, False))
            after, _, _ = counters(stats)
            check(f"#2876: putting out and lighting the {which} counts once",
                  grill.get_editor_property("On") and after.get("grill", 0) == before.get("grill", 0) + 1)
            grill.call_method("UseGrill", (pick, False))
        w = yield from window(game, pc, STATS, "Stats")
        rows = text(w, "Rows")
        result["B"]["household"] = rows
        check("#2876: B's household rows", "Mackor   1  ·  3 gurkskivor\n" in rows
              and "Diskat för hand   2  ·  1 omgångar i diskmaskinen\n" in rows and "Soppåsar utburna   1\n" in rows
              and rows.index("Kylskåpet öppnat") < rows.index("Mackor") < rows.index("Diskat för hand")
              < rows.index("Soppåsar utburna") < rows.index("Lampor tända"), rows=rows)
        check("#2876: B's kitchen rows", "Ugn/mikro öppnad   2\n" in rows and "Kaffeturbo   1\n" in rows
              and "Kannor kaffe bryggda   1\n" in rows and "Matade ankor   2\n" in rows
              and rows.index("Matade ankor") < rows.index("Dörrar öppnade") < rows.index("Kylskåpet öppnat")
              < rows.index("Ugn/mikro öppnad") < rows.index("Kaffeturbo") < rows.index("Mackor")
              and rows.index("Lampor tända") < rows.index("Kannor kaffe bryggda") < rows.index("Steg"), rows=rows)
        check("#2876: B's rows of what other features count", all(line + "\n" in rows for line in COUNTED_ROWS)
              and [rows.index(line) for line in COUNTED_ROWS] == sorted(rows.index(line) for line in COUNTED_ROWS), rows=rows)
        check("#2876: B's rows of the food and the cats", all(line + "\n" in rows for line in FOOD_ROWS)
              and [rows.index(line) for line in FOOD_ROWS] == sorted(rows.index(line) for line in FOOD_ROWS), rows=rows)
        check("#2876: B's grill row", "Grillen tänd   2\n" in rows
              and rows.index("Lampor tända") < rows.index("Grillen tänd") < rows.index("Kannor kaffe bryggda"), rows=rows)
        # #2876: fruit, toasts, chicken pieces and the hood's fan, in the web's order (src/stats.js statRows)
        KITCHEN_ROWS = ("Fiskpinnar uppätna   1", "Frukt uppäten   2", "Kaffeturbo   1", "Omgångar i airfryern   3", "Rostningar i brödrosten   1",
                        "Pommes frites uppätna", "Fiskpinnar katten ätit   1", "Kycklingbitar uppätna   3", "Lampor tända",
                        "Grillen tänd   2", "Köksfläkten på   1", "Musik spelad")
        check("#2876: B's rows of fruit, toasts, chicken pieces and the hood", all(line in rows for line in KITCHEN_ROWS)
              and [rows.index(line) for line in KITCHEN_ROWS] == sorted(rows.index(line) for line in KITCHEN_ROWS), rows=rows)
        yield from picture(game, "stats-b.png")
        w.remove_from_parent()

        # #2876: cats found (src/stats.js catFound): an ordinary, a rare and a kitten turning up in the flat, an outdoor cat
        # once per visit, a kitten's pat and the one photograph of a pat (cat.js photoOnce)
        CAT_KEYS = ("cats", "rare", "kittens", "kittenPets", "catPhotos", "petted", "coats", "things.coats", "things.kittens")
        cat = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Cats/BP_LundenIndoorCat.BP_LundenIndoorCat_C"))
        breeds, labels = list(cat.get_editor_property("Breeds")), list(cat.get_editor_property("Labels"))
        rares, young = list(cat.get_editor_property("Rares")), list(cat.get_editor_property("FigureKitten"))
        miele = cat.get_editor_property("MieleIndex")
        picks = (next(i for i in range(len(breeds)) if breeds[i] == "huskatt" and not young[i]),
                 next(i for i in range(len(breeds)) if rares[i] and not young[i] and i != miele),
                 next(i for i in range(len(breeds)) if young[i] and not rares[i]))
        before = counters(stats)[0]
        for figure in picks:
            for name, value in (("Visible", False), ("KittenNext", False), ("ForceMiele", False), ("ForceFigure", figure)):
                cat.set_editor_property(name, value)
            cat.call_method("MaybeNewCat")
        for name, value in (("Visible", True), ("Carried", False), ("Leaving", False), ("PetT", 0.0)):
            cat.set_editor_property(name, value)
        cat.call_method("Pet")
        cat.call_method("Pet")
        cat.call_method("PhotoDue")  # a pat just begun: no photograph yet
        early = counters(stats)[0].get("catPhotos", 0) - before.get("catPhotos", 0)
        cat.set_editor_property("PetT", cat.get_editor_property("PetSeconds") - 0.75)
        cat.call_method("PhotoDue")
        cat.call_method("PhotoDue")
        for name, value in (("Visible", False), ("PetT", 0.0), ("ForceFigure", -1)):
            cat.set_editor_property(name, value)
        outdoor = next(a for a in u.GameplayStatics.get_all_actors_of_class(game, u.load_class(
            None, "/Game/Lunden/Generated/OutdoorCats/BP_LundenOutdoorCat.BP_LundenOutdoorCat_C"))
            if not a.get_editor_property("Found"))
        outdoor.call_method("FoundBadge")
        outdoor.call_method("FoundBadge")
        yield from wait(3)
        c = counters(stats)[0]
        delta = {k: c.get(k, 0) - before.get(k, 0) for k in CAT_KEYS}
        found = [(breeds[i], labels[i]) for i in picks] + [(outdoor.get_editor_property("Breed"), outdoor.get_editor_property("CoatLabel"))]
        rare = 1 + int(bool(outdoor.get_editor_property("Rare")))
        by_breed = {name: sum(f[0] == name for f in found) for name, _ in found}
        by_label = {name: sum(f[1] == name for f in found) for _, name in found}
        breed_delta = {name: c.get("byBreed." + name, 0) - before.get("byBreed." + name, 0) for name in by_breed}
        label_delta = {name: c.get("byVariant." + name, 0) - before.get("byVariant." + name, 0) for name in by_label}
        result["B"]["cats"] = {"delta": delta, "found": found, "early": early}
        check("#2876: cats found, a kitten's pat and one photograph count", early == 0 and delta == {
            "cats": 4, "rare": rare, "kittens": 1, "kittenPets": 1, "catPhotos": 1, "petted": 1, "coats": 4,
            "things.coats": delta["things.coats"], "things.kittens": delta["things.kittens"]}
            and breed_delta == by_breed and label_delta == by_label and delta["things.coats"] >= 1,
            delta=delta, early=early, breeds=breed_delta, labels=label_delta)
        # #2876: a cat's behind seen with its tail up counts once per tail-up, from behind only (main.js checkCatButt);
        # a confirmed hit that takes the last life is a kill (stats.js recordPlayerKill); `cooked` is the web's row that
        # only an old save fills (seeded here)
        u.GameplayStatics.set_game_paused(game, False)  # (the combat component counts on its tick)
        pawn = u.GameplayStatics.get_player_pawn(game, 0)
        pc.set_control_rotation(u.Rotator(pitch=-25.0, yaw=pawn.get_actor_rotation().yaw))
        yield from wait(10)
        manager = u.GameplayStatics.get_player_camera_manager(game, 0)
        eye, yaw = manager.get_camera_location(), manager.get_camera_rotation().yaw
        ahead = u.MathLibrary.get_forward_vector(u.Rotator(yaw=yaw))
        floor = pawn.get_actor_location().z - pawn.capsule_component.get_scaled_capsule_half_height()
        figure = cat.get_editor_property("FigureActors")[picks[0]]
        for name, value in (("Figure", picks[0]), ("Visible", True), ("Carried", False), ("Leaving", False)):
            cat.set_editor_property(name, value)
        figure.set_actor_location(u.Vector(eye.x + ahead.x * 250, eye.y + ahead.y * 250, floor), False, True)
        before = counters(stats)[0]
        seen = []

        def look(turn, clip, raised):
            figure.set_actor_rotation(u.Rotator(yaw=yaw + turn), True)
            for name, value in (("Clip", clip), ("TailT", 1.0), ("TailRaises", raised)):
                cat.set_editor_property(name, value)
            cat.call_method("CheckCatButt")
            seen.append(counters(stats)[0].get("catButts", 0) - before.get("catButts", 0))
        look(-90, 12, 101)  # heading away (yaw + 90), StandTail: seen
        look(-90, 12, 101)  # the same tail-up
        look(-90, 11, 102)  # the next one, walking off
        look(90, 12, 103)  # facing us
        look(-90, 0, 104)  # the tail down
        c = counters(stats)[0]
        check("#2876: a cat's behind counts once per tail-up, seen from behind", seen == [1, 1, 2, 2, 2]
              and c.get("things.catButts", 0) - before.get("things.catButts", 0) <= 1 and c.get("things.catButts", 0) >= 1,
              seen=seen, eye=str(eye), floor=floor)
        cat.set_editor_property("Visible", False)
        cat.set_editor_property("Clip", -1)
        nerf = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, "/Game/Lunden/Nerf/BP_LundenNerf.BP_LundenNerf_C"))
        before = counters(stats)[0]
        nerf.call_method("OnHit", (["1", "hit", "nobody", "3", "0", "0", "0"],))
        nerf.call_method("OnHit", (["2", "hit", "nobody", "0", "1", "0", "0"],))
        yield from wait(10)
        c = counters(stats)[0]
        fought = {k: c.get(k, 0) - before.get(k, 0) for k in ("pvpHits", "pvpKills")}
        check("#2876: two hits, one of them the last life, are one kill", fought == {"pvpHits": 2, "pvpKills": 1}, fought=fought)
        stats.call_method("Bump", ("cooked", 2))
        c = counters(stats)[0]
        kinds = [(k[len("byVariant."):], v) for k, v in c.items() if k.startswith("byVariant.") and v > 0]
        kinds.sort(key=lambda kv: -kv[1])  # (stable: ties stay as found, as the web's sort)
        breed_kinds = [(k[len("byBreed."):], v) for k, v in c.items() if k.startswith("byBreed.") and v > 0]
        cat_rows = (f"Katter hittade   {c['cats']}  ·  " + ", ".join(f"{k} {v}" for k, v in kinds),
                    f"Ovanliga katter   {c['rare']}",
                    f"Kattraser   {len(breed_kinds)} av 7  ·  " + ", ".join(f"{k} {v}" for k, v in breed_kinds),
                    f"Kattrumpor sedda   {c['catButts']}",
                    f"Kattungar hittade   {c['kittens']}  ·  {c['kittenPets']} klappade",
                    f"Kattfoton   {c['catPhotos']}",
                    "Hela kycklingar stekta   2",
                    f"Frågat de smarta högtalarna   {c['nest']}",
                    f"Dödade spelare   {c['pvpKills']}")

        def rows_have_cats(rows):
            return all(line + "\n" in rows for line in cat_rows) \
                and [rows.index(line) for line in cat_rows] == sorted(rows.index(line) for line in cat_rows)
        w = yield from window(game, pc, STATS, "Stats")
        rows = text(w, "Rows")
        result["B"]["catRows"] = rows
        check("#2876: B's cat rows", rows_have_cats(rows), rows=rows, want=cat_rows)
        w.remove_from_parent()
        # the rows persist across a PIE restart
        old = game
        levels.editor_request_end_play()
        while editor.get_game_world() is not None:
            yield
        yield from wait(30)
        levels.editor_request_begin_play()
        game, pc = yield from pawn_in()
        stats = component(pc, "BPC_LundenStats_C")
        yield from wait(30)
        kept = {k: counters(stats)[0].get(k, 0) for k in c}
        check("#2876: after a PIE restart B keeps the cat counters", call("GetPlayerId") == second and all(
            kept[k] == c[k] for k in c if k.startswith(("cats", "rare", "kitten", "catPhotos", "catButts", "cooked", "pvpKills", "byBreed.", "byVariant."))),
            kept=kept)
        w = yield from window(game, pc, STATS, "Stats")
        rows = text(w, "Rows")
        check("#2876: after a PIE restart the cat rows show", rows_have_cats(rows), rows=rows, want=cat_rows)
        yield from picture(game, "stats-cats.png")
        scroll = next(s for s in u.ObjectIterator(u.ScrollBox) if s.get_name() == "RowScroll" and s.get_outer().get_outer() == w)
        scroll.set_scroll_offset(scroll.get_scroll_offset_of_end() * 0.55)
        yield from picture(game, "stats-cats-photos.png")
        scroll.scroll_to_end()  # (Hela kycklingar stekta and Dödade spelare are near the end)
        yield from picture(game, "stats-cats-end.png")
        w.remove_from_parent()

        # 3. back to A
        game, pc = yield from switch_to(game, pc, 0)
        stats = component(pc, "BPC_LundenStats_C")
        c, m, _ = counters(stats)
        check("A kept its own statistics", call("GetPlayerId") == first and c.get("doors") == 2 and c.get("lights") == 1
              and "taps" not in c and m == {}, counters=c)
        files = sorted(f.name for f in FOLDER.glob("LundenStats-*.sav"))
        guids = sorted(f"LundenStats-{x.replace('-', '').upper()}.sav" for x in (first, second))  # Conv_GuidToString digits
        check("one slot per player", files == guids, files=files, want=guids)
        for f in files:
            shutil.copy(FOLDER / f, OUT / f)
        result["files"] = files

        # 4. #2877: /boards over the launcher's bridge (this test plays the launcher in the folder it was given)
        bridge = next((a.split("=", 1)[1] for a in u.SystemLibrary.get_command_line().split()
                       if a.startswith("-LundenBoardsBridge=")), None)
        if bridge:
            folder = Path(bridge.replace("%20", " ").replace("%25", "%"))
            for old in folder.glob("sync-*.csv"):
                old.unlink()
            stats.call_method("RequestSync")
            for _ in range(200):
                asked = list(folder.glob("sync-*.csv"))
                if asked:
                    break
                yield
            check("a sync request is written", len(asked) == 1, folder=str(folder))
            rows = list(csv.reader(asked[0].read_text(encoding="utf-8-sig").splitlines()))
            packet = next(r[1] for r in rows if r and r[0] == "Packet").replace("\\t", "\t").split("\t")
            counts = dict(x.split("=") for x in packet[4].split(";") if x) if len(packet) == 5 else {}
            result["sync"] = {"packet": packet}
            check("the request: id, name and the board counters only", packet[:3] == ["sync", first.replace("-", "").upper(), "Spelare A"]
                  and counts.get("doors") == "2" and counts.get("sat") == "1" and "lights" not in counts
                  and "cabinets" not in counts and "fridge" not in counts, packet=packet)
            ident = asked[0].stem[len("sync-"):]
            (folder / f"result-{ident}.csv").write_text('Key,SourceString\n"Packet","ok\\tdoors:3:1 jan. 2026;bogus:4:x;sat:1:2 feb. 2026"\n',
                                                        encoding="utf-8")
            for _ in range(200):
                if not stats.get_editor_property("BoardsPending"):
                    break
                yield
            yield from wait(3)
            _, m, d = counters(stats)
            result["sync"]["levels"], result["sync"]["dates"] = m, d
            check("the Worker's levels are taken", m.get("doors") == 3 and d.get("doors") == "1 jan. 2026" and m.get("sat") == 1
                  and d.get("sat") == "2 feb. 2026" and "bogus" not in m, levels=m, dates=d)
            yield from wait(10)
            check("levels from the server never spin (#2877)", not stats.get_editor_property("Pop")
                  and not stats.get_editor_property("PopNames"), pops=stats.get_editor_property("Pops"))
            added = stats.call_method("TakeMedals", ("ok\tdoors:1:9 mars 2026",))
            _, m, d = counters(stats)
            check("a lower server level changes nothing", added == 0 and m.get("doors") == 3 and d.get("doors") == "1 jan. 2026",
                  added=added, levels=m)
            w = yield from window(game, pc, MEDALS, "Medals")
            medals = text(w, "Medals")
            check("the window shows the restored level", medals.startswith("Dörrvakt  ·  Nivå 3  ·  1 jan. 2026"), medals=medals[:120])
            w.remove_from_parent()
        else:
            result["sync"] = "no -LundenBoardsBridge: not checked"

        # #2877: removing a player removes their statistics slot
        b_slot = f"LundenStats-{second.replace('-', '').upper()}.sav"
        b_id = second.replace('-', '').upper()
        others = [f"{prefix}{b_id}.sav" for prefix in ("LundenTasks-", "LundenKlossar-", "LundenArcade-")]
        for name in others:  # (B's other per-player slots, made here when B has not used them)
            if not (FOLDER / name).is_file():
                (FOLDER / name).write_bytes((FOLDER / b_slot).read_bytes())
        removed = call("RemovePlayer", second)
        left = sorted(f.name for f in FOLDER.glob("LundenStats-*.sav"))
        check("removing B deletes B's statistics slot only", removed and b_slot not in left and len(left) == 1,
              removed=removed, left=left)
        check("and B's tasks, Klossar and arcade slots (#2877)", not any((FOLDER / name).is_file() for name in others),
              left=[name for name in others if (FOLDER / name).is_file()])
    except Exception as e:
        problems.append("PIE part: " + repr(e) + " at line " + str(traceback.extract_tb(e.__traceback__)[0].lineno))
    finally:
        quit_folder = next((Path(a.split("=", 1)[1].replace("%20", " ").replace("%25", "%"))
                            for a in u.SystemLibrary.get_command_line().split() if a.startswith("-LundenBoardsBridge=")), None)
        if quit_folder:
            for old in quit_folder.glob("sync-*.csv"):
                old.unlink()
        levels.editor_request_end_play()
        if quit_folder:  # #2877: the quitting game's last sync (src/boards.js sendBeacon on pagehide)
            for _ in range(120):
                last = list(quit_folder.glob("sync-*.csv"))
                if last:
                    break
                yield
            packet = last[0].read_text(encoding="utf-8-sig") if last else ""
            result["quitSync"] = packet[:300]
            if not (len(last) == 1 and "sync\\t" in packet and "doors=" in packet):
                problems.append("the game's last sync as it quits is written (#2877): " + repr(packet[:200]))
        yield from save_isolation.restore_after_play(slots, editor)
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_STATS_TEST " + json.dumps(result, ensure_ascii=False))
        if problems:
            raise RuntimeError("LUNDEN_STATS_TEST failed: " + "; ".join(problems))
        u.log("LUNDEN_STATS_TEST_OK")
