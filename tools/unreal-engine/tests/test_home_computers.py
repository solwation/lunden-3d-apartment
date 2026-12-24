"""#3024: the home computers (Speldatorn on the gaming desk, Laptopen on the vanity) as shared stations, on the ordinary
L_Lunden (-WithRhi), from the ordinary game camera.

For each home station (home_computers.web_sizes):
1. Place: one BP_LundenLime of its own, its picture plane on the set's screen (the canvas's aspect within the web's
   screen size), facing the room; a picture from where one stands (`standing-<id>`).
2. Access, local: E opens this station's Klossar and no other computer; Space plays; E leaves.
3. Power, access and app choice through the room (the launcher's rows as SharedComputers.cs writes them, through the
   players bridge's peers.csv): off: E asks to switch it on; on and free: E claims it; in control: Klossar opens there,
   1 asks for the start page, E lets go; every request names this station only. Another player's Klossar picture (a
   `pcscr` row) is drawn on it (`watching-<id>`).
4. Furniture: moving the desk / laptop root moves the station's picture, button and pick along.
#3221: Olofs dator (`pc-olof`) stands behind the Berdi secretary's writing flap: shut, E aimed at its screen reaches the
flap (not the computer) and folds the flap down (`flap-open-pc-olof`); then the steps above as for the others.
Its lights (web deskPower: screens, LED strip, fan rings, mouse mark) are lit only while it is on: our own session
without the room; the room's power with it; dark in a power cut (`lights-*-pc-olof`, `case-*-pc-olof` behind the door).
The fixed devices behind its fronts move with the secretary.
Writes Saved/HomeComputers3024/result.json and pictures; logs LUNDEN_HOME_COMPUTERS_OK.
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
sys.path.insert(0, str(REPO / "tools/unreal-engine/python"))
import save_isolation
import viewport_capture

MAP = "/Game/Lunden/Maps/L_Lunden"
OUT = PROJECT / "Saved/HomeComputers3024"
BRIDGE = OUT / "bridge"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
FLOOR = 325.0  # the upper storey's floor (measurements plan.levels[1].unreal.floorZ)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(900)


def esc(text):
    for plain, escaped in (("\\", "\\\\"), ("\n", "\\n"), ("\r", "\\r"), ("\t", "\\t"), ("'", "\\'"), ('"', '\\"')):
        text = text.replace(plain, escaped)
    return text.replace('"', '""')


@u.AutomationScheduler.add_latent_command
def run():
    import home_computers
    measurements = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    w, h = measurements["interaction"]["clubhouseBlocks"]["canvas"]
    homes = home_computers.web_sizes()
    result = {"engine": u.SystemLibrary.get_engine_version(), "checks": [], "stations": {}}
    deadline = time.monotonic() + 840
    isolation = save_isolation.isolate()

    def check(name, passed, **details):
        result["checks"].append({"name": name, "pass": bool(passed), **details})
        if not passed:
            raise RuntimeError(f"{name}: {details}")

    def frames(count):
        for _ in range(count):
            if time.monotonic() > deadline:
                raise RuntimeError("The home computers PIE test timed out")
            yield

    def seconds(s):
        end = u.GameplayStatics.get_time_seconds(game) + s
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from frames(1)

    def press(key, hold=4):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {key} 1", pc)
        yield from frames(hold)
        u.SystemLibrary.execute_console_command(game, f"Input.-key {key}", pc)
        yield from seconds(.3)

    def capture(name):
        if not RHI:
            return
        yield from seconds(1.2)
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        expected = viewport_capture.request(game, target, pc, (1280, 720))
        while not target.exists():
            yield from frames(1)
        yield from frames(3)
        viewport_capture.verify(target, expected)

    def room(rows):
        shared = "\n".join(["1\tself\t10\t10\t0\t", *rows])
        target = BRIDGE / "peers.csv"
        tmp = target.with_suffix(".tmp")
        tmp.write_text("Key,SourceString\n" + "".join(f'"{k}","{esc(v)}"\n' for k, v in (("Packet", "1\tself"), ("Shared", shared))),
                       encoding="utf-8-sig")
        tmp.replace(target)
        network.call_method("ReadPeers")

    def packets():
        out = []
        for f in sorted(BRIDGE.glob("game-*.csv"), key=lambda f: f.stat().st_mtime_ns):
            text = f.read_text(encoding="utf-8-sig", errors="replace").replace("\\t", "\t")
            if "shared\tpc\t" in text:
                out.append(text[text.index("shared\tpc\t"):].split('"')[0])
        return out

    def ahead():
        camera = pc.player_camera_manager
        eye = camera.get_camera_location()
        end = eye + u.MathLibrary.get_forward_vector(camera.get_camera_rotation()) * 250
        hit = u.SystemLibrary.line_trace_single(game, eye, end, u.TraceTypeQuery.ECC_VISIBILITY, False, [pawn],
                                               u.DrawDebugTrace.NONE, True)
        if isinstance(hit, tuple):
            hit = hit[-1] if hit[0] else None
        fields = hit.to_tuple() if hit else None
        actor = fields[9] if fields and fields[0] else None
        return actor.get_actor_label() if actor else None

    def until(condition, reason, wait=4):
        end = u.GameplayStatics.get_time_seconds(game) + wait
        while not condition():
            if u.GameplayStatics.get_time_seconds(game) > end:
                raise RuntimeError(f"{reason}: packets={packets()[-4:]} ahead={ahead()} at={pawn.get_actor_location()}")
            yield from frames(1)

    def facing(surface):
        normal = surface.get_actor_up_vector()  # (the engine plane's face looks along its local +Z)
        return u.Vector(normal.x, normal.y, 0).normal(), normal

    def lights(lit, reason):
        """#3221: every part of Olof's computer wears its lit (or dark) material."""
        olof = parts["pc-olof"][0]
        want = olof.get_editor_property("LightOn" if lit else "LightOff")
        items = olof.get_editor_property("LightParts")
        yield from until(lambda: all(p.static_mesh_component.get_material(0) == m for p, m in zip(items, want)),
                         "lights not " + ("lit" if lit else "dark") + ": " + reason)
        check(f"pc-olof: {reason}: the lights are {'lit' if lit else 'dark'}",
              len(items) == 5 and len(want) == 5 and olof.get_editor_property("LightsLit") == lit, parts=len(items))

    def case_door(name):
        """The computer case behind the lower left door (its fan rings): E on the door, a picture, E again."""
        row = next(r for r in measurements["interaction"]["storage"] if r["name"] == "datorluckan")
        door, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + row["id"])
        root = parts["pc-olof"][1].get_attach_parent_actor()
        at = u.MathLibrary.transform_location(root.get_actor_transform(), u.Vector(-33, 8, 35))
        front = u.MathLibrary.transform_direction(root.get_actor_transform(), u.Vector(0, 1, 0))
        # eyes 62 cm up, under the open writing flap (the pawn floats there while looking)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_NONE)
        z = FLOOR + 62 - pawn.get_editor_property("base_eye_height")
        # off to the case's side: the desk chair stands right in front of it
        aside = u.MathLibrary.transform_direction(root.get_actor_transform(), u.Vector(-52, 0, 0))
        pawn.set_actor_location(u.Vector(at.x, at.y, z) + u.Vector(front.x, front.y, 0) * 110 + u.Vector(aside.x, aside.y, 0),
                                False, True)
        yield from seconds(.8)
        yield from look(at)
        if not door.get_editor_property("TargetOpen"):
            yield from press("E", hold=1)
            yield from until(lambda: door.get_editor_property("TargetOpen"), f"E did not open the case door: {ahead()}")
            yield from seconds(1.2)
            yield from look(at)
        yield from capture(name)
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)

    def stand(ident, back=None):
        back = back or (135 if ident == "pc-olof" else 110)  # (out past the open writing flap)
        surface = parts[ident][1]
        centre = surface.get_actor_location()
        front, _ = facing(surface)
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(centre.x, centre.y, FLOOR) + front * back + u.Vector(0, 0, half + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(.8)
        yield from look(centre)

    def look(centre):
        """Aim from the pawn's eyes (the camera manager's location lags a teleport), then check the camera agrees."""
        for _ in range(3):
            eye = pawn.get_actor_location() + u.Vector(0, 0, pawn.get_editor_property("base_eye_height"))
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(eye, centre))
            yield from frames(6)
            cam = pc.player_camera_manager.get_camera_location()
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(cam, centre))
            yield from frames(4)
        result.setdefault("eyes", []).append([round(eye.z, 1), round(cam.z, 1), round(pc.get_control_rotation().pitch, 1)])

    def aim(ident):
        """Look at the screen again before E (the view drifts up while seated at a game; recorded)."""
        centre = parts[ident][1].get_actor_location()
        result.setdefault("pitchBeforeE", []).append(round(pc.get_control_rotation().pitch, 1))
        yield from look(centre)
        pick = next(a for a in u.GameplayStatics.get_all_actors_with_tag(game, f"clubhouse-blocks:{ident}:pick"))
        box = pick.get_component_by_class(u.BoxComponent)
        result.setdefault("aimed", []).append({"ahead": ahead(), "pick": [round(v, 1) for v in (pick.get_actor_location().x, pick.get_actor_location().y, pick.get_actor_location().z)],
                                               "collision": str(box.get_collision_enabled()), "vis": str(box.get_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY))})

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
            if pawn and all(u.GameplayStatics.get_all_actors_with_tag(game, f"clubhouse-blocks:{i}:receiver") for i in homes):
                break
            yield from frames(1)
        pc = pawn.get_controller()
        network = pawn.get_component_by_class(u.load_class(None, NETWORK))
        sky, = u.GameplayStatics.get_all_actors_with_tag(game, "lunden:sky")
        sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Year": 2026, "Month": 6, "Day": 15,
                                   "Hour": 13.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
        sky.call_method("UpdateSky")
        everyone = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "clubhouse-blocks:2353")
                    if a.get_class().get_name().startswith("BP_LundenLime")]
        parts = {}
        for ident in homes:
            tagged = u.GameplayStatics.get_all_actors_with_tag(game, "computer:" + ident)
            receivers = [a for a in tagged if a.get_class().get_name().startswith("BP_LundenLime")]
            check(f"{ident}: one station of its own", len(receivers) == 1 and receivers[0].get_editor_property("Station") == ident,
                  found=len(receivers))
            parts[ident] = (receivers[0], receivers[0].get_editor_property("Surface"))

        # 0. #3221: Olof's computer is behind the writing flap; shut, E on its screen opens the flap, not the computer
        if "pc-olof" in homes:
            row = next(r for r in measurements["interaction"]["storage"] if r["name"] == "skrivklaffen")
            flap, = u.GameplayStatics.get_all_actors_with_tag(game, "interact:" + row["id"])
            olof = parts["pc-olof"][0]
            check("pc-olof: the writing flap starts shut", not flap.get_editor_property("TargetOpen"))
            yield from stand("pc-olof")
            result["flapAhead"] = ahead()
            check("pc-olof: shut, the flap is ahead of the screen", (result["flapAhead"] or "").endswith(" use")
                  and row["id"] in result["flapAhead"], ahead=result["flapAhead"])
            yield from press("E", hold=1)  # (a storage front turns on each frame E is held: one frame, as test_storage.py)
            yield from until(lambda: flap.get_editor_property("TargetOpen"), "E did not open the writing flap")
            yield from seconds(1.2)
            check("pc-olof: E on the shut flap opens the flap, not the computer", not olof.get_editor_property("Session"))
            yield from stand("pc-olof")
            result["openFlapAhead"] = ahead()
            yield from capture("flap-open-pc-olof")

        yield from lights(False, "switched off, no room")
        yield from case_door("case-off-pc-olof")
        yield from stand("pc-olof")
        yield from capture("lights-off-pc-olof")

        # 1. place and the first picture from where one stands
        aspect = w / h
        for ident, info in homes.items():
            receiver, surface = parts[ident]
            scale = surface.get_actor_scale3d()
            size = [round(100 * scale.x, 1), round(100 * scale.y, 1)]
            sw, sh = info["screen"]
            front, normal = facing(surface)
            lean = round(math.degrees(math.asin(max(-1, min(1, normal.z)))), 1)
            root = surface.get_attach_parent_actor()
            towards = root.get_actor_location() - surface.get_actor_location()
            if "local" in info:  # (the monitor stands off the secretary's middle: its front is the secretary's)
                towards = u.MathLibrary.transform_direction(root.get_actor_transform(), u.Vector(0, 1, 0))
            result["stations"][ident] = {"planeCm": size, "webScreenCm": [round(sw, 1), round(sh, 1)], "leanDeg": lean,
                                         "centre": [round(v, 1) for v in (surface.get_actor_location().x, surface.get_actor_location().y,
                                                                          surface.get_actor_location().z)],
                                         "furniture": root.get_actor_label() if root else None}
            check(f"{ident}: the canvas's aspect within the web's screen",
                  abs(size[0] / size[1] - aspect) < .02 and size[0] <= sw + .1 and size[1] <= sh + .1
                  and (abs(size[0] - sw) < .2 or abs(size[1] - sh) < .2), measured=result["stations"][ident])
            check(f"{ident}: faces the room and leans as the web's lid", root is not None
                  and front.dot(u.Vector(towards.x, towards.y, 0).normal()) > .9 and abs(lean - info["lean"]) < 1,
                  lean=lean, web=info["lean"])
            check(f"{ident}: its own canvas and words", receiver.get_editor_property("RenderTarget") is not None
                  and receiver.get_editor_property("Label") == info["label"])
            yield from stand(ident)
            yield from capture("standing-" + ident)

        # 2. local access: E opens this station alone
        for ident in homes:
            receiver, _ = parts[ident]
            yield from stand(ident)
            result.setdefault("standAhead", []).append(ahead())
            yield from press("E")
            yield from until(lambda: receiver.get_editor_property("Session"), f"E did not open {ident}")
            others = [o.get_editor_property("Station") for o in everyone if o != receiver and o.get_editor_property("Session")]
            check(f"{ident}: E opens this computer only", not others, others=others)
            result.setdefault("openAhead", []).append(ahead())
            yield from press("SpaceBar")
            yield from until(lambda: receiver.get_editor_property("Running"), f"Space did not play on {ident}")
            yield from capture("playing-" + ident)
            if ident == "pc-olof":
                yield from lights(True, "playing, no room")
            yield from aim(ident)
            yield from press("E")
            if receiver.get_editor_property("Session"):
                result.setdefault("leaveRetries", []).append(ident)
                yield from seconds(.4)
                yield from press("E")
            yield from until(lambda: not receiver.get_editor_property("Session"), f"E did not leave {ident}")
            if ident == "pc-olof":
                yield from lights(False, "left, no room")

        # 3. power, access and app choice through the room, one station at a time; then another player's picture
        network.call_method("ConfigureBridge", ("-LundenPlayersBridge=" + str(BRIDGE).replace(" ", "%20"),))
        idents = list(homes)
        for n, ident in enumerate(idents):
            receiver, _ = parts[ident]
            q = 10 * n
            others = [f"pc\t{s}\t3\t0\t0\tmenu\t" for s in idents if s != ident]
            yield from stand(ident)
            room([f"pc\t{ident}\t{q}\t0\t0\tmenu\t", *others])
            yield from until(lambda: receiver.get_editor_property("Shared") and not receiver.get_editor_property("RoomPower"), f"{ident} row")
            before = len(packets())
            yield from press("E")
            yield from until(lambda: packets()[before:] == [f"shared\tpc\t{ident}\tpower\t{q}\t1"], f"E must switch {ident} on")
            room([f"pc\t{ident}\t{q + 1}\t0\t1\tmenu\t", *others])
            yield from until(lambda: receiver.get_editor_property("RoomPower"), f"{ident} power")
            yield from seconds(1.1)
            yield from press("E")
            yield from until(lambda: packets()[before + 1:] == [f"shared\tpc\t{ident}\tclaim\t{q + 1}"], f"E must claim {ident}")
            room([f"pc\t{ident}\t{q + 2}\t1\t1\tmenu\tKlara", *others])
            yield from until(lambda: receiver.get_editor_property("Session"), f"in control of {ident}")
            yield from until(lambda: packets()[-1] == f"shared\tpc\t{ident}\tapp\t{q + 2}\tblocks", f"{ident} opens Klossar")
            room([f"pc\t{ident}\t{q + 3}\t1\t1\tblocks\tKlara", *others])
            yield from until(lambda: receiver.get_editor_property("RoomApp") == "blocks", f"{ident} Klossar")
            yield from press("One")
            yield from until(lambda: packets()[-1] == f"shared\tpc\t{ident}\tapp\t{q + 3}\tmenu", f"1 must ask {ident} for the start page")
            room([f"pc\t{ident}\t{q + 4}\t1\t1\tmenu\tKlara", *others])
            yield from until(lambda: receiver.get_editor_property("RoomApp") == "menu", f"{ident} start page")
            yield from capture("startsida-" + ident)
            yield from aim(ident)
            yield from press("E")
            yield from until(lambda: packets()[-1] == f"shared\tpc\t{ident}\trelease\t{q + 4}", f"E must leave {ident}")
            # another player (Sara) runs Klossar here: their picture on this computer
            board = "0" * 180 + "1111000000" + "0222000000"
            room([f"pc\t{ident}\t{q + 5}\t2\t1\tblocks\tSara",
                  f"pcscr\t{ident}\t7\t{board}\t2\t0\t4\t0\t3\t1200\t3\t1\tr", *others])
            yield from until(lambda: receiver.get_editor_property("RoomApp") == "blocks"
                             and receiver.get_editor_property("RoomName") == "Sara", f"{ident} shows Sara's Klossar")
            yield from capture("watching-" + ident)
            mine = [p for p in packets()[before:] if f"\t{ident}\t" not in p]
            check(f"{ident}: power, access and app choice name this station only", not mine, others=mine)
        # 3b. #3221: the room's power lights Olof's computer whoever sits at it; a power cut darkens it
        olof = parts["pc-olof"][0]
        weather = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
        room(["pc\tpc-olof\t90\t0\t0\tmenu\t"])
        yield from until(lambda: olof.get_editor_property("Shared") and not olof.get_editor_property("RoomPower"), "off row")
        yield from lights(False, "switched off in the room")
        room(["pc\tpc-olof\t91\t2\t1\tmenu\tSara"])
        yield from lights(True, "on in the room, another player's")
        yield from stand("pc-olof")
        yield from capture("lights-on-pc-olof")
        yield from case_door("case-on-pc-olof")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 0)
        yield from lights(False, "a power cut")
        yield from capture("case-powercut-pc-olof")
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, "PowerAvailable", 1)
        yield from lights(True, "the power back")
        room(["pc\tpc-olof\t92\t0\t0\tmenu\t"])
        yield from lights(False, "switched off again")
        room([])

        # 4. the station rides on its furniture
        for ident in homes:
            receiver, surface = parts[ident]
            root = surface.get_attach_parent_actor()
            button = next(a for a in u.GameplayStatics.get_all_actors_with_tag(game, "computer:" + ident) if a.actor_has_tag("interact:" + ident + "-blocks-local"))
            was = (root.get_actor_location(), surface.get_actor_location(), button.get_actor_location())
            stock = [a for a in root.get_attached_actors() if a.get_class().get_name() == "StaticMeshActor"
                     and a in parts[ident][0].get_editor_property("LightParts")]
            was_stock = [a.get_actor_location() for a in stock]
            if ident == "pc-olof":
                check("pc-olof: its screens and lights ride on the secretary", len(stock) == 5, found=len(stock))
            root.set_actor_location(was[0] + u.Vector(40, -30, 0), False, True)
            moved = [(surface.get_actor_location() - was[1]), (button.get_actor_location() - was[2]),
                     *(a.get_actor_location() - b for a, b in zip(stock, was_stock))]
            root.set_actor_location(was[0], False, True)
            check(f"{ident}: moving the furniture moves its computer", all((d - u.Vector(40, -30, 0)).length() < .5 for d in moved),
                  moved=[[round(d.x, 1), round(d.y, 1), round(d.z, 1)] for d in moved])
        result["packets"] = packets()
        u.log("LUNDEN_HOME_COMPUTERS_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, editor)
