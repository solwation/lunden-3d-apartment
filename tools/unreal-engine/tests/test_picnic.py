"""#2700: the roof picnic on Karpvägen 6–8, on the ordinary L_Lunden (-WithRhi), from the ordinary game camera.

The room's rows reach the game the way the launcher writes them (unreal/Launcher/SharedPicnic.cs, checked live against the
local Worker and the web's own PicnicClient by SharedPicnicTests): the players bridge's peers.csv that BPC_LundenNetwork
imports and BP_LundenPicnic reads. What the game asks is read back from the bridge's game-*.csv packets.
1. Without the room: the site as laid; E on a glass says the web's "Picknicken väntar på rummet" and asks nothing.
2. The room's picnic: E on a glass asks to take it; the room's answer puts it in front of the camera; E on the blanket
   asks to put it there (the point the view meets, turned as one looks); the room's answer stands it there.
3. The bottle taken, E on the other glass pours; that glass's wine follows the room's ml; the left button sips from a held
   glass; E on the board's cheese eats a portion and the room's count hides it; a refusal is shown under the board; a
   glass another player holds is hidden.
4. #3029: E on the blanket asks `sit i` for the cushion nearest the view; the room's yes seats us there. Seated, E on the
   cheese eats (after the web's biteSeconds) and keeps us seated, the bite's answer chews; a held glass's sip answer
   gulps and lifts it to the mouth; E with nothing to use gets up and sends `stand`. Both cushions taken: "Upptaget" and
   nothing asked; a seat the room gives us back is taken again, and one it takes away stands us up without a request.
5. At dusk the lanterns are lit (MPC Daylight under nightAt).
#2355: with a picnic glass in the hand the right button toasts through BP_LundenNewYear.ToastAt (a line of TOAST.lines,
   the glass out and up and back); another player's toast is answered once (an answer line, Back), their answer only
   raises the glass; F asks to put the glass back at its home (`put i` at picnicHome, yaw 0); F with empty hands asks nothing.
#2355: the presence frame's held row (BPC_LundenNetwork.LocalFrame row 14, the web's `hi`) is 'cup' with a picnic glass in
   the hand and 'bottle' with the bottle (src/heldcategory.js PicnicGlass / PicnicBottle), empty once put down.
Writes Saved/Picnic2700/result.json and pictures; logs LUNDEN_PICNIC_PIE_OK.
"""

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / "tools/unreal-engine/tests"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/Picnic2700"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
REST = "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"  # #2355: the wine sip's count
NEW_YEAR = "/Game/Lunden/Generated/NewYear/BP_LundenNewYear.BP_LundenNewYear_C"  # #2355: the toast
TOAST_LINES, ANSWER_LINES = ("Skål!",), ("Skål!", "Skål på dig!")  # src/config.js TOAST.lines / TOAST.answer
C = json.loads((REPO / "tools/unreal-engine/picnic-contract.json").read_text(encoding="utf-8"))
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(480)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


@u.AutomationScheduler.add_latent_command
def run():
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "packets": []}
    deadline = time.monotonic() + 440
    isolation = save_isolation.isolate()
    seq = [100]
    homes = [h["location"] for h in C["homes"]]
    state = {"r": 0, "food": [6, 6], "items": [[*homes[i], 0.0, [112.5, 112.5, 750][i], 0, 0, 0] for i in range(3)],
             "seats": [[0, 0], [0, 0]]}

    def wine_count():
        stats = pc.get_component_by_class(u.load_class(None, STATS))
        return int({str(k): v for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}.get("wine", 0))

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The picnic PIE test timed out")
            yield

    def seconds(s):
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(1)

    def press(key, hold=4):
        # Editor frames can outrun PIE. Wait for BP_LundenPicnic.Edge to sample both transitions.
        index = ("E", "LeftMouseButton", "F", "RightMouseButton").index(key)
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        try:
            yield from frames(hold)
            yield from until(lambda: prop("Keys")[index], f"the picnic missed {key} down")
        finally:
            u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.3)
        yield from until(lambda: not prop("Keys")[index], f"the picnic missed {key} up")

    def capture(name):
        if not RHI:
            return
        yield from seconds(1.0)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc, (1280, 720))
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    def room(event=None):
        """The launcher's rows (SharedPicnic.Rows) for `state`, and an answer event when given."""
        rows = [f"1\tself\t10\t10\t0\t", f"pk\t1\t{state['r']}\t{state['food'][0]}\t{state['food'][1]}"]
        for i, (x, y, z, yaw, ml, used, held, mine) in enumerate(state["items"]):
            rows.append("\t".join(["pko", str(i)] + [f"{v:g}" for v in (x, y, z, 0, yaw, 0, ml)] + [str(used), str(held), str(mine)]))
        rows += [f"pks\t{i}\t{held}\t{mine}" for i, (held, mine) in enumerate(state["seats"])]
        if event:
            seq[0] += 1
            rows.append(f"{seq[0]}\t{event}")
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text("Key,SourceString\n" + "".join(f'"{k}","{esc(v)}"\n' for k, v in (("Packet", "1\tself"), ("Shared", "\n".join(rows)))),
                       encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")
        state["r"] += 1

    def packets():
        out = []
        # PlayerBridge.ExchangeFiles reads by sequence, even if file timestamps tie.
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: int(f.stem[5:])):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\tpk\t" in text:
                out.append(text[text.index("shared\tpk\t"):].split('"')[0])
        return out

    def prop(name):
        return picnic.get_editor_property(name)

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                # Said retains even the initial offline message after it leaves the board.
                raise RuntimeError(f"{reason}: lastSaid={prop('Said')!r} until={prop('SaidUntil')} now={u.GameplayStatics.get_time_seconds(game)} "
                                   f"hint={prop('Hint')!r} held={prop('HeldNow')} ready={prop('Ready')} pending={prop('Pending')} "
                                   f"seq={prop('LastSeq')}/{seq[0]} asked={prop('Asked')} packets={packets()[-3:]}")
            yield from frames(1)

    def held_row():
        f = network.call_method("LocalFrame").split("\n")
        return f[14] if len(f) > 14 else None

    def look(at):
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))
        yield from frames(6)

    centre = C["site"]["centre"]
    board = next(b for b in C["boxes"] if b["role"] == "board")["centre"]
    away = [centre[0] - board[0], centre[1] - board[1]]
    norm = math.hypot(*away)
    away = [away[0] / norm, away[1] / norm]          # from the board towards the cushions
    across = [-away[1], away[0]]

    def local(x, z, up=0.0):
        """A point of the site in Unreal cm: x metres across, z metres from the centre away from the board, up metres."""
        return u.Vector(centre[0] + (across[0] * x + away[0] * z) * 100, centre[1] + (across[1] * x + away[1] * z) * 100, centre[2] + up * 100)

    def sky_hour(hour):
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": hour, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")

    try:
        BRIDGE.mkdir(parents=True, exist_ok=True)
        for old in BRIDGE.glob("*.csv"):
            old.unlink()
        if not u.EditorLoadingAndSavingUtils.load_map(MAP):
            raise RuntimeError("Could not load L_Lunden")
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len(u.GameplayStatics.get_all_actors_with_tag(game, "picnic:controller")) == 1:
                break
            yield from frames(1)
        pc = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        picnic, = u.GameplayStatics.get_all_actors_with_tag(game, "picnic:controller")
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky_hour(13.0)
        items = list(prop("Items"))
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        stand = local(0, .7)  # (on the blanket by the cushions: every item within HOLD.reach of the eye)
        pawn.set_actor_location(u.Vector(stand.x, stand.y, stand.z + half + 15), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(1.0)
        result["standing"] = [round(v, 1) for v in (pawn.get_actor_location().x, pawn.get_actor_location().y, pawn.get_actor_location().z)]
        check("standing on the roof by the blanket", pawn.character_movement.is_moving_on_ground()
              and abs(pawn.get_actor_location().z - half - C["site"]["roofCm"]) < 20, at=result["standing"])
        yield from look(local(0, 0))
        yield from capture("unreal-picnic-day")
        check("the site as laid: the glasses and the bottle at home", all(
            (items[i].get_actor_location() - u.Vector(*homes[i])).length() < prop("ItemHalf")[i] + 1 for i in range(3)))

        # 1. without the room
        yield from look(items[0].get_actor_location())
        yield from press("E")
        yield from until(lambda: prop("Said") == C["texts"]["waiting"], "E without the room must say the room is missing")
        check("without the room: nothing asked", packets() == [])

        # 2. the room's picnic: take glass 0, put it on the blanket
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        room()
        yield from until(lambda: prop("Ready"), "the room's picnic row was not taken")
        yield from look(items[0].get_actor_location())
        yield from until(lambda: prop("Hint").startswith("E · ta"), "aiming at the glass gives no hint")
        yield from press("E")
        yield from until(lambda: packets() == ["shared\tpk\ttake\t0"], "E on the glass must ask to take it")
        check("asking changes nothing before the answer", prop("HeldNow") == -1 and prop("Pending"))
        state["items"][0][6:8] = [1, 1]
        room("pkok\ttake")
        yield from until(lambda: prop("HeldNow") == 0, "the room's answer must put the glass in the hand")
        yield from seconds(.3)
        check("#2355: others see a cup in the hand (`hi`)", held_row() == "cup", row=held_row())
        eye = pc.player_camera_manager.get_camera_location()
        held_at = items[0].get_actor_location()
        rot = pc.player_camera_manager.get_camera_rotation()
        result["held_view"] = {"item": [round(v, 1) for v in (held_at.x, held_at.y, held_at.z)], "eye": [round(v, 1) for v in (eye.x, eye.y, eye.z)],
                               "view": [round(rot.pitch, 1), round(rot.yaw, 1)], "hidden": items[0].get_editor_property("hidden")}
        projected = u.GameplayStatics.project_world_to_screen(pc, held_at)
        on, screen = (projected is not None), (projected if projected is not None else u.Vector2D(-1, -1))
        width, height = pc.get_viewport_size() or (0, 0)
        check("held in front of the camera, in the lower right of the view", (items[0].get_actor_location() - eye).length() < 80
              and not prop("Pending") and on and width / 2 < screen.x < width and height / 2 < screen.y < height,
              screen=[round(screen.x), round(screen.y)], view=[width, height], hidden=items[0].get_editor_property("hidden"))
        yield from capture("unreal-picnic-holding")
        spot = local(.55, .35, C["site"]["liftCm"] / 100)
        yield from look(spot)
        yield from until(lambda: prop("Hint").startswith("E · ställa ner"), "aiming at the blanket while holding gives no put hint")
        yield from press("E")
        yield from until(lambda: len(packets()) == 2, "E on the blanket must ask to put the glass there")
        put = packets()[-1].split("\t")
        at = u.Vector(float(put[4]), float(put[5]), float(put[6]))
        check("the put: glass 0 at the point the view meets on the blanket", put[2:4] == ["put", "0"] and (at - spot).length() < 15
              and abs(at.z - (C["site"]["roofCm"] + C["site"]["liftCm"])) < 2, put=put)
        state["items"][0] = [at.x, at.y, at.z, float(put[7]), 112.5, 0, 0, 0]
        room("pkok\tput")
        yield from until(lambda: prop("HeldNow") == -1, "the room's answer must stand the glass down")
        yield from frames(3)
        check("#2355: put down, nothing in the hand (`hi`)", held_row() == "", row=held_row())
        check("standing where it was put", (items[0].get_actor_location() - (at + u.Vector(0, 0, prop("ItemHalf")[0]))).length() < 1)

        # 3. the bottle poured into glass 1; a sip; a bite; a refusal; another player's glass
        yield from look(items[2].get_actor_location())
        yield from press("E")
        yield from until(lambda: packets()[-1] == "shared\tpk\ttake\t2", "E on the bottle must ask to take it")
        state["items"][2][6:8] = [1, 1]
        room("pkok\ttake")
        yield from until(lambda: prop("HeldNow") == 2, "the bottle in the hand")
        yield from frames(2)
        check("#2355: others see a bottle in the hand (`hi`)", held_row() == "bottle", row=held_row())
        state["items"][1][4:6] = [37.5, 1]  # (sipped twice by the web player meanwhile)
        room()
        yield from seconds(.2)
        low = items[1].get_actor_location()
        wine = list(prop("Liquids"))[1]
        low_scale = wine.get_actor_relative_scale3d().z
        yield from look(low)
        yield from until(lambda: prop("Hint") == "E · hälla vin i glaset", "aiming at a glass with the bottle gives no pour hint")
        yield from press("E")
        yield from until(lambda: packets()[-1] == "shared\tpk\tpour\t1", "E on the glass must ask to pour")
        state["items"][1][4] = 112.5
        state["items"][2][4] = 675
        room("pkok\tpour")
        yield from until(lambda: wine.get_actor_relative_scale3d().z > low_scale * 2.5, "the glass's wine must follow the room's ml")
        check("the wine level: 37.5 then 112.5 of 250 ml", abs(low_scale * 3 - wine.get_actor_relative_scale3d().z) < .002,
              low=low_scale, full=wine.get_actor_relative_scale3d().z)
        yield from capture("unreal-picnic-poured")
        yield from look(local(-.6, .3, C["site"]["liftCm"] / 100))
        yield from press("E")
        yield from until(lambda: packets()[-1].startswith("shared\tpk\tput\t2\t"), "E on the blanket must put the bottle down")
        put = packets()[-1].split("\t")
        state["items"][2] = [float(put[4]), float(put[5]), float(put[6]), float(put[7]), 675, 0, 0, 0]
        room("pkok\tput")
        yield from until(lambda: prop("HeldNow") == -1, "the bottle stood down")
        yield from look(items[1].get_actor_location())
        yield from press("E")
        yield from until(lambda: packets()[-1] == "shared\tpk\ttake\t1", "E on glass 1 must ask to take it")
        state["items"][1][6:8] = [1, 1]
        room("pkok\ttake")
        yield from until(lambda: prop("HeldNow") == 1, "glass 1 in the hand")
        yield from press("LeftMouseButton")
        yield from until(lambda: packets()[-1] == "shared\tpk\tsip\t1", "the left button must ask to sip")
        state["items"][1][4] = 75.0
        room("pkok\tsip")
        yield from look(local(.3, .45, C["site"]["liftCm"] / 100))
        yield from press("E")
        yield from until(lambda: packets()[-1].startswith("shared\tpk\tput\t1\t"), "glass 1 put down")
        put = packets()[-1].split("\t")
        state["items"][1] = [float(put[4]), float(put[5]), float(put[6]), float(put[7]), 75.0, 1, 0, 0]
        room("pkok\tput")
        yield from until(lambda: prop("HeldNow") == -1, "glass 1 stood down")
        pick = list(prop("FoodPicks"))[0]
        yield from look(pick.get_actor_location())
        yield from until(lambda: prop("Hint") == "E · " + C["texts"]["cheese"], "aiming at the cheese gives no hint")
        check("glass 1 put acknowledged before the bite", prop("Ready") and not prop("Pending") and prop("LastSeq") == seq[0],
              ready=prop("Ready"), pending=prop("Pending"), received=prop("LastSeq"), expected=seq[0])
        yield from press("E")
        yield from until(lambda: packets()[-1] == "shared\tpk\tbite\t0", "E on the cheese must ask for a bite")
        state["food"] = [5, 6]
        room("pkok\tbite")
        cheese = list(prop("Cheese"))
        yield from until(lambda: cheese[5].get_editor_property("hidden") and not cheese[4].get_editor_property("hidden"), "the room's count must hide the eaten portion")
        room("pkno\ttake\tNågon håller redan föremålet")
        yield from until(lambda: prop("Said") == "Någon håller redan föremålet", "the room's refusal must show")
        yield from capture("unreal-picnic-laid")
        state["items"][0][6:8] = [1, 0]
        room()
        yield from until(lambda: items[0].get_editor_property("hidden"), "a glass another player holds must be hidden")
        check("with its foot, stem and wine", all(p.get_editor_property("hidden") for p in items[0].get_attached_actors())
              and len(items[0].get_attached_actors()) == 2 and list(prop("Liquids"))[0].get_editor_property("hidden"))
        check("only the requests the game made", all(p.split("\t")[2] in ("take", "put", "pour", "sip", "bite", "sit", "stand") for p in packets()))

        # #2355: the toast with a picnic glass, another player's toast, F back home
        state["items"][0][6:8] = [0, 0]
        room()
        year = u.GameplayStatics.get_actor_of_class(game, u.load_class(None, NEW_YEAR))
        check("BP_LundenNewYear is there for the toast", year is not None)
        yield from look(items[1].get_actor_location())
        yield from press("E")
        yield from until(lambda: packets()[-1] == "shared\tpk\ttake\t1", "E on glass 1 must ask to take it (toast)")
        state["items"][1][6:8] = [1, 1]
        room("pkok\ttake")
        yield from until(lambda: prop("HeldNow") == 1, "glass 1 in the hand for the toast")
        ahead = local(0, -3)  # (level: the toast's rise is then straight up the screen)
        yield from look(u.Vector(ahead.x, ahead.y, pc.player_camera_manager.get_camera_location().z))
        yield from seconds(.5)
        glass = items[1]
        eye0 = pc.player_camera_manager.get_camera_location()
        rest_at = glass.get_actor_location() - eye0
        toasts, year_toasts, sent = prop("Toasts"), year.get_editor_property("Toasts"), len(packets())
        u.SystemLibrary.execute_console_command(game, "Input.+key RightMouseButton 1", pc)
        top, roll, shot = 0.0, 0.0, False
        try:
            yield from until(lambda: prop("Toasts") == toasts + 1, "the right button must toast with the picnic glass")
        finally:
            u.SystemLibrary.execute_console_command(game, "Input.-key RightMouseButton", pc)
        end = u.GameplayStatics.get_time_seconds(game) + 1.2
        while u.GameplayStatics.get_time_seconds(game) < end:
            lift = (glass.get_actor_location() - eye0 - rest_at).z
            top = max(top, lift)
            roll = max(roll, abs(glass.get_actor_rotation().roll))
            if not shot and RHI and lift > 8:
                shot = True
                target = OUT / "unreal-picnic-toast.png"
                target.unlink(missing_ok=True)
                expected = viewport_capture.request(game, target, pc, (1280, 720))
            yield from frames(1)
        if shot:
            while not target.exists():
                yield from frames(1)
            viewport_capture.verify(target, expected)
        result["toast"] = {"liftCm": round(top, 1), "rollDeg": round(roll, 1), "line": year.get_editor_property("LastToast")}
        check("the toast: a TOAST.lines line through BP_LundenNewYear, the glass up and leaning, then back",
              year.get_editor_property("Toasts") == year_toasts + 1 and year.get_editor_property("LastToast") in TOAST_LINES
              and not year.get_editor_property("LastToastBack") and 8 < top < 14 and 10 < roll < 18 and prop("ToastT") == 0
              and (glass.get_actor_location() - pc.player_camera_manager.get_camera_location() - rest_at).length() < 1
              and len(packets()) == sent, **result["toast"])
        yield from seconds(1.2)  # (the room allows one toast every TOAST.every = 2 s)
        where = glass.get_actor_location() + u.Vector(200, 0, 0)
        year.call_method("ReceivePeerToast", (where, "Anna", "Skål!", False))
        yield from until(lambda: prop("PeerToastReplies") == 1, "another player's toast must be answered with the picnic glass")
        check("the answer: an answer line, Back", year.get_editor_property("LastToastBack")
              and year.get_editor_property("LastToast") in ANSWER_LINES and prop("Toasts") == toasts + 2,
              line=year.get_editor_property("LastToast"))
        yield from until(lambda: prop("ToastT") == 0, "the answer's raise must end", wait=3)
        year.call_method("ReceivePeerToast", (where, "Anna", "Skål på dig!", True))
        yield from until(lambda: prop("ToastT") > 0, "their answer must raise the glass")
        yield from seconds(1.2)
        check("their answer: raised, not answered", prop("Toasts") == toasts + 2 and prop("PeerToastReplies") == 1)
        before = len(packets())
        yield from press("F")
        yield from until(lambda: len(packets()) > before, "F must ask to put the glass back")
        put = packets()[-1].split("\t")
        home1 = u.Vector(*homes[1])
        at = u.Vector(float(put[4]), float(put[5]), float(put[6]))
        check("F: glass 1 back at its home, as laid", put[2:4] == ["put", "1"] and (at - home1).length() < .1 and float(put[7]) == 0
              and prop("PutBacks") == 1, put=put)
        state["items"][1] = [*homes[1], 0.0, 75.0, 1, 0, 0]
        room("pkok\tput")
        yield from until(lambda: prop("HeldNow") == -1, "the room's answer must stand the glass at home")
        yield from frames(3)
        check("standing at home", (glass.get_actor_location() - (home1 + u.Vector(0, 0, prop("ItemHalf")[1]))).length() < 1)
        before = len(packets())
        yield from press("F")
        yield from seconds(.5)
        check("F with empty hands asks nothing", len(packets()) == before and prop("PutBacks") == 1)

        # 4. #3029: sitting on the cushions, eating and drinking seated, getting up; the room's seats
        rest = pawn.get_component_by_class(u.load_class(None, REST))
        first = prop("FirstSeat")
        check("the cushions joined the player's rest spots, their aims parked", first >= 0
              and list(rest.get_editor_property("SpotItem"))[first:first + 2] == [C["seatItem"]] * 2
              and all(rest.get_editor_property("SpotAim")[first + i].z > 50000 for i in (0, 1)), first=first)
        cushions = [b["centre"] for b in C["boxes"] if b["role"] == "cushion"]
        yield from look(u.Vector(*cushions[1]))
        sit_hint = "E · " + C["texts"]["sit"] + " " + C["seatName"]
        yield from until(lambda: prop("Hint") == sit_hint and prop("Claim"), "aiming at the blanket gives no sit hint")
        eye = pc.player_camera_manager.get_camera_location()
        ray = pc.player_camera_manager.get_camera_rotation().get_forward_vector()

        def ray_distance(p):
            d = u.Vector(*p) - eye
            return (d - ray * d.dot(ray)).length()
        nearest = min((0, 1), key=lambda i: ray_distance(C["seats"][i]["eye"]))
        before = len(packets())
        yield from press("E")
        yield from until(lambda: len(packets()) > before, "E on the blanket must ask to sit")
        check("the sit request: the cushion nearest the view", packets()[-1] == f"shared\tpk\tsit\t{nearest}"
              and rest.get_editor_property("Spot") == -1, packet=packets()[-1], nearest=nearest)
        state["seats"][nearest] = [1, 1]
        room("pkok\tsit")
        yield from until(lambda: rest.get_editor_property("Spot") == first + nearest, "the room's yes must seat us")
        yield from seconds(1.0)
        seated_eye = pc.player_camera_manager.get_camera_location()
        check("seated at the cushion's eye", (seated_eye - u.Vector(*C["seats"][nearest]["eye"])).length() < 15 and prop("Sits") == 1,
              eye=[round(v, 1) for v in seated_eye.to_tuple()], want=C["seats"][nearest]["eye"])
        result["seated"] = {"seat": nearest, "eye": [round(v, 1) for v in seated_eye.to_tuple()]}
        yield from look(list(prop("FoodPicks"))[1].get_actor_location())
        yield from capture("unreal-picnic-seated")
        yield from until(lambda: prop("Hint") == "E · " + C["texts"]["charcuterie"] and prop("Claim"), "seated, the charcuterie gives no hint")
        before = len(packets())
        yield from press("E")
        yield from seconds(.3)
        check("seated, E on the food starts the bite and keeps us seated", rest.get_editor_property("Spot") == first + nearest
              and prop("BiteIndex") == 1 and len(packets()) == before, spot=rest.get_editor_property("Spot"))
        yield from until(lambda: len(packets()) > before, "the timed bite must ask the room", wait=3)
        check("after biteSeconds: bite 1", packets()[-1] == "shared\tpk\tbite\t1")
        chews = prop("Chews")
        state["food"] = [5, 5]
        room("pkok\tbite")
        yield from until(lambda: prop("Chews") == chews + 1, "the bite's answer must chew")
        glass = items[1]
        yield from look(glass.get_actor_location())
        yield from until(lambda: prop("Hint").startswith("E · ta"), "seated, glass 1 gives no take hint")
        yield from press("E")
        yield from until(lambda: packets()[-1] == "shared\tpk\ttake\t1", "seated, E on glass 1 must ask to take it")
        state["items"][1][6:8] = [1, 1]
        room("pkok\ttake")
        yield from until(lambda: prop("HeldNow") == 1, "glass 1 in the hand, seated")
        yield from look(list(prop("FoodPicks"))[0].get_actor_location())
        yield from seconds(.5)
        rest_z = glass.get_actor_location().z
        yield from press("LeftMouseButton")
        yield from until(lambda: packets()[-1] == "shared\tpk\tsip\t1", "seated, the left button must ask to sip")
        gulps = prop("Gulps")
        wine = wine_count()
        state["items"][1][4] = 37.5
        room("pkok\tsip")
        yield from until(lambda: prop("Gulps") == gulps + 1, "the sip's answer must gulp")
        check("#2355: the sip's answer counts the stats' wine (main.js glass.onSip: bump(drink))", wine_count() == wine + 1,
              before=wine, after=wine_count())
        top, tip = 0.0, 0.0
        end = u.GameplayStatics.get_time_seconds(game) + .8
        shot = False
        while u.GameplayStatics.get_time_seconds(game) < end:
            top = max(top, glass.get_actor_location().z - rest_z)
            tip = max(tip, glass.get_actor_rotation().pitch - pc.player_camera_manager.get_camera_rotation().pitch)
            if not shot and RHI and top > 12:  # (the frame near the top of the lift)
                shot = True
                target = OUT / "unreal-picnic-sip.png"
                target.unlink(missing_ok=True)
                expected = viewport_capture.request(game, target, pc, (1280, 720))
            yield from frames(1)
        if shot:
            while not target.exists():
                yield from frames(1)
            viewport_capture.verify(target, expected)
        result["sip"] = {"liftCm": round(top, 1), "tipDeg": round(tip, 1)}
        check("the sip lifts the glass to the mouth and tips it, then back", 10 < top < 30 and 45 < tip < 70
              and prop("SipT") == 0 and abs(glass.get_actor_location().z - rest_z) < 1, **result["sip"])
        yield from look(local(.3, .45, C["site"]["liftCm"] / 100))
        yield from press("E")
        yield from until(lambda: packets()[-1].startswith("shared\tpk\tput\t1\t"), "seated, glass 1 put down")
        put = packets()[-1].split("\t")
        state["items"][1] = [float(put[4]), float(put[5]), float(put[6]), float(put[7]), 37.5, 1, 0, 0]
        room("pkok\tput")
        yield from until(lambda: prop("HeldNow") == -1, "glass 1 stood down, seated")
        check("still seated after taking, sipping and putting", rest.get_editor_property("Spot") == first + nearest)
        # E with nothing to use here gets up, and the room hears `stand`
        yield from look(u.Vector(*cushions[nearest]))
        yield from until(lambda: prop("Hint") == "" and not prop("Claim"), "seated, the blanket must leave E to the rest")
        yield from press("E")
        yield from until(lambda: rest.get_editor_property("Spot") == -1, "E with nothing to use must get up")
        yield from until(lambda: packets()[-1] == "shared\tpk\tstand", "getting up must tell the room")
        state["seats"][nearest] = [0, 0]
        room("pkok\tstand")
        yield from until(lambda: not prop("Releasing"), "the room's yes ends the release")
        # both cushions taken by others: the web's blockedText, nothing asked
        state["seats"] = [[1, 0], [1, 0]]
        room()
        yield from look(u.Vector(*cushions[0]))
        yield from until(lambda: prop("Hint") == C["texts"]["taken"], "taken cushions must say so")
        before = len(packets())
        yield from press("E")
        yield from until(lambda: prop("Said") == C["texts"]["taken"], "E on taken cushions must say so")
        check("taken: nothing asked, not seated", len(packets()) == before and rest.get_editor_property("Spot") == -1)
        # a seat the room keeps for us (a reconnect) is taken again; one it takes away stands us up, unasked
        state["seats"] = [[1, 0], [1, 1]]
        room()
        yield from until(lambda: rest.get_editor_property("Spot") == first + 1, "a seat the room gives us must seat us")
        yield from seconds(.5)
        state["seats"] = [[1, 0], [0, 0]]
        room()
        yield from until(lambda: rest.get_editor_property("Spot") == -1, "a seat the room takes away must stand us up", wait=5)
        yield from seconds(.5)
        check("taken away: no stand asked", len(packets()) == before and not prop("Releasing"), packets=packets()[-2:])
        state["seats"] = [[0, 0], [0, 0]]
        room()

        # 5. dusk: the lanterns
        lanterns = list(prop("Lanterns"))
        check("daytime: no lanterns", all(l.get_editor_property("hidden") for l in lanterns))
        sky_hour(22.5)
        yield from until(lambda: not lanterns[0].get_editor_property("hidden"), "the lanterns must light at dusk", wait=6)
        yield from look(local(0, 0))
        yield from capture("unreal-picnic-night")
        result["packets"] = packets()
        u.log("LUNDEN_PICNIC_PIE_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
