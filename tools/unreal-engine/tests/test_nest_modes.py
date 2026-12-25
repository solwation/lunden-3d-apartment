"""#2354: the smart speakers' choice menu, light modes and disco (src/lightmodes.js) in the ordinary game map.

    run-tests.ps1 -WithRhi -FixedFps 20 -Filter Editor.Python.Lunden.test_nest_modes
Play In Editor on L_Lunden, the player's save slots moved aside (save_isolation), noon on a clear day:
1. the menu: aimed at the smart display its line is the web's desktop choice list; real 2 opens Ljuslägen …, real 1 turns
   on "allt på": every room switch and small lamp on, the lamps held against the dusk, the display says the web's line,
   the first page then has "Avsluta ljusläget";
2. another mode on top keeps the snapshot from before the first; at night the held lamps do not follow the dusk; the
   wheel (real MouseScrollDown) marks Avsluta and real E ends: what the player switched stays, the rest goes back, a
   small lamp that followed the dusk takes the dusk's state (Lights.restore);
3. the disco from Myslägen … (real 3, 3): the music starts on the disco channel, the small lamps change colour on the
   beat through the web's palette; real 4 (Avsluta) puts the colours, the music's pause and its channel back; with music
   already playing the disco leaves it alone;
4. a power cut releases a mode: the lamps stay, the dusk takes over again;
5. Återställ hemmet (the pause menu's button, then Återställ) with a mode holding the lamps at night: the map restarts
   (the web's reload) with no mode, every small lamp follows the dusk again (`Auto` as before) and the dusk lights them.
Writes Saved/NestModes2354/result.json and pictures; logs LUNDEN_NEST_MODES_TEST_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import save_isolation  # noqa: E402

C = json.loads((TESTS.parent / "nest-contract.json").read_text(encoding="utf-8"))
LM = C["lightModes"]
OUT = PROJECT / "Saved/NestModes2354"
MAP = "/Game/Lunden/Maps/L_Lunden"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
RESET = u.load_class(None, "/Game/Lunden/Save/WBP_LundenReset.WBP_LundenReset_C")
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
WORLDS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)
result, problems = {"engine": u.SystemLibrary.get_engine_version()}, []
MODE = {m["id"]: i for i, m in enumerate(LM["modes"])}


def check(ok, what):
    if not ok:
        problems.append(what)
        u.log_error("LUNDEN_NEST_MODES_PROBLEM " + what)
    return ok


def until(get, wait, name):
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        value = get()
        if value:
            return value
        yield
    raise RuntimeError(f"Timed out: {name}")


def at_time(world, seconds):
    deadline = u.GameplayStatics.get_time_seconds(world) + seconds
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= deadline, seconds + 60, "game time")


def press(world, pc, key):
    bound = u.Key()
    bound.import_text(key)
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield from until(lambda: pc.is_input_key_down(bound), 2, key + " down")
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from until(lambda: not pc.is_input_key_down(bound), 2, key + " up")
    yield
    yield


def stand(world, pawn, x, y, level):
    half = pawn.capsule_component.get_scaled_capsule_half_height()
    target = u.Vector(x, y, (325 if level else 0) + half + 3)
    for _ in range(3):
        pawn.set_actor_location(target, False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from at_time(world, .5)
        if abs(pawn.get_actor_location().z - target.z) < 40 and pawn.character_movement.is_moving_on_ground():
            return
    raise RuntimeError(f"could not stand at {target}: at {pawn.get_actor_location()}")


def shot(world, pc, name):
    picture = OUT / (name + ".png")
    picture.unlink(missing_ok=True)
    u.SystemLibrary.execute_console_command(world, f'shot showui filename="{picture.as_posix()}" -nosuffix', pc)
    yield from until(lambda: picture.is_file() and picture.stat().st_size > 32, 30, name)


def look(pc, at):
    pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), at))


def get(actor, name):
    return actor.get_editor_property(name)


def line_of(actor):
    widget = get(actor, "AimLine")
    if not widget or not get(actor, "Aimed"):
        return ""
    box = next(w for w in u.ObjectIterator(u.TextBlock) if w.get_outer() and w.get_outer().get_outer() == widget)
    return str(box.get_text())


def menu(rows, sel=0):
    lines = [f"{i + 1}  {r}{'  ◀ E' if i == sel else ''}" for i, r in enumerate(rows)]
    return "\n".join(lines) + f"\nE {LM['hint'][0]}{len(rows)}{LM['hint'][1]}"


def cap(text):
    return text[:1].upper() + text[1:]


TOP = [cap(LM["menu"][k]) for k in ("talk", "light", "cozy")]
END = cap(LM["menu"]["end"])


def page(name, active=None):
    return [cap(m["label"]) + (LM["menu"]["on"] if m["id"] == active else "") for m in LM["modes"] if m["page"] == name] \
        + [cap(LM["menu"]["back"])]


def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


PALETTE = [(srgb(c >> 16 & 255), srgb(c >> 8 & 255), srgb(c & 255)) for c in LM["disco"]["colors"]]


def rgb(v):
    return (round(v.x, 4), round(v.y, 4), round(v.z, 4))


def near(a, b):
    return all(abs(x - y) < 1e-3 for x, y in zip(a, b))


@u.AutomationScheduler.add_latent_command
def run():
    OUT.mkdir(parents=True, exist_ok=True)
    slots = save_isolation.isolate()
    map_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    sky, = u.GameplayStatics.get_all_actors_of_class(map_world, u.load_class(None, SKY))
    sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Year": 2026, "Month": 12, "Day": 20, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    LEVELS.editor_request_begin_play()
    try:
        world = yield from until(WORLDS.get_game_world, 40, "game world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), 20, "player")
        pc = pawn.get_controller()
        live_sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))

        def speakers():
            found = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:nest")
            if len(found) == 3 and all(get(a, "Ready") for a in found):
                return sorted(found, key=lambda a: str(get(a, "BodyTag")))
        hub, living, hall = yield from until(speakers, 40, "three speakers ready")
        yield from until(lambda: get(hub, "ModesReady"), 30, "the lamps and switches found")
        check(all(get(a, "Keeper") == hub for a in (hub, living, hall)), "the display is not every speaker's keeper")
        lamps, switches = list(get(hub, "Lamps")), list(get(hub, "Switches"))
        tags = [str(t) for t in get(hub, "SmallTags")]
        result["counts"] = {"lamps": len(lamps), "switches": len(switches)}
        check(len(lamps) == len(tags) and len(switches) == 13, f"found {len(lamps)} lamps, {len(switches)} switches")
        masks = [str(m) for m in get(hub, "ModeMasks")]
        window = [tags[j] for j, ch in enumerate(masks[MODE["window"]]) if ch == "1"]
        result["windowLamps"] = window
        check(sorted(window) == ["lamp:furn_huego_l1_x314_z30", "lamp:furn_symfonisk_l0_x455_z1230"],
              f"window lamps: {window}")  # (LIGHT_MODES' comment: the SYMFONISK lamp and Sovrum 1's Hue Go)
        hood = tags.index("lamp:int_koksflakten_l0_x537_z371")
        check(masks[MODE["extra"]][hood] == "0" and masks[MODE["all"]][hood] == "1", "the hood's lamp in extra / all")
        yield from at_time(world, 1.5)
        rooms = lambda: [get(s, "TargetOpen") for s in switches]  # noqa: E731
        ons = lambda: [get(l, "IsOn") for l in lamps]  # noqa: E731
        autos0 = [get(l, "Auto") for l in lamps]
        colours0 = [rgb(get(l, "LampColour")) for l in lamps]
        # a room switched on before the modes
        hub.call_method("SetRoom", args=(0, True))
        rooms0, ons0 = rooms(), ons()
        result["before"] = {"rooms": rooms0, "lamps": ons0}

        # 1. the menu at the smart display
        spec = C["speakers"][0]
        face = u.Vector(100 * spec["face"][0], 100 * spec["face"][2], 100 * spec["face"][1])
        yield from stand(world, pawn, face.x + 100 * spec["normal"][0] * .55, face.y + 100 * spec["normal"][2] * .55, 0)
        look(pc, face)
        yield from at_time(world, .5)
        result["menuTop"] = line_of(hub)
        check(result["menuTop"] == menu(TOP), f"menu: {result['menuTop']!r}")
        yield from shot(world, pc, "unreal-menu")
        yield from press(world, pc, "Two")
        yield from at_time(world, .2)
        result["menuLight"] = line_of(hub)
        check(result["menuLight"] == menu(page("light")), f"light page: {result['menuLight']!r}")
        yield from press(world, pc, "One")
        yield from at_time(world, .3)
        check(get(hub, "Active") == MODE["all"], f"allt på: active {get(hub, 'Active')}")
        check(all(rooms()), f"allt på: rooms {rooms()}")
        check(all(ons()), f"allt på: lamps {ons()}")
        check(not any(get(l, "Auto") for l in lamps), "allt på: a lamp still follows the dusk")
        check(str(get(hub, "Answer")) == LM["modes"][MODE["all"]]["say"], f"answer {get(hub, 'Answer')!r}")
        result["menuOn"] = line_of(hub)
        check(result["menuOn"] == menu(TOP + [END]), f"menu with a mode: {result['menuOn']!r}")

        # 2. another mode on top, the dusk held, the player's own switches kept
        hub.call_method("StartMode", args=(MODE["window"],))
        yield from at_time(world, .3)
        check(not any(rooms()), f"fönsterlampor: rooms {rooms()}")
        check([get(l, "IsOn") for l in lamps] == [c == "1" for c in masks[MODE["window"]]], "fönsterlampor: lamps")
        floor = tags.index("lamp:furn_floorlamp_l0_x39_z882")
        sym = tags.index("lamp:furn_symfonisk_l0_x455_z1230")
        lamps[floor].call_method("TurnOn")  # the player's own: kept on
        hub.call_method("SetRoom", args=(5, True))  # the player's own room switch: kept on
        live_sky.set_editor_property("Hour", 22.0)  # dusk: the held lamps stay as they are
        yield from at_time(world, 2.0)
        dusk = [get(l, "Dusk") for l in lamps]
        result["duskWhileHeld"] = dusk
        check(all(d > .5 for d, a in zip(dusk, autos0) if a), f"no dusk at 22: {dusk}")
        check([get(l, "IsOn") for l in lamps] == [c == "1" or j == floor for j, c in enumerate(masks[MODE["window"]])],
              "a held lamp followed the dusk")
        for _ in range(3):
            yield from press(world, pc, "MouseScrollDown")
        yield from at_time(world, .2)
        check(get(hub, "Sel") == 3, f"the wheel marks row {get(hub, 'Sel')}")
        yield from press(world, pc, "E")
        yield from at_time(world, .3)
        check(get(hub, "Active") == -1, f"not ended: {get(hub, 'Active')}")
        check(str(get(hub, "Answer")) == LM["ended"], f"end answer {get(hub, 'Answer')!r}")
        want_rooms = [True if i == 5 else r for i, r in enumerate(rooms0)]
        check(rooms() == want_rooms, f"rooms after: {rooms()} wanted {want_rooms}")
        # every auto lamp still as the mode set it takes the dusk (dark); the player's floor lamp stays on; the rest as before
        want = [True if j == floor else (True if autos0[j] else ons0[j]) for j in range(len(lamps))]
        result["lampsAfter"] = ons()
        check(ons() == want, f"lamps after: {ons()} wanted {want}")
        check([get(l, "Auto") for l in lamps] == autos0, "Auto not given back")
        check(ons()[sym], "the SYMFONISK lamp should follow the dark")

        # 3. the disco: Myslägen … disco, from the first page
        sonos, = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sonos")
        sonos.call_method("Pause")
        sonos.set_editor_property("Channel", 0)
        sonos.set_editor_property("Volume", 4)
        yield from at_time(world, .2)
        yield from press(world, pc, "Three")
        yield from at_time(world, .2)
        result["menuCozy"] = line_of(hub)
        check(result["menuCozy"] == menu(page("cozy")), f"cozy page: {result['menuCozy']!r}")
        yield from press(world, pc, "Three")
        yield from at_time(world, .3)
        check(get(hub, "Active") == MODE["disco"] and get(hub, "Disco"), "no disco")
        check(get(sonos, "Playing") and get(sonos, "Channel") == LM["disco"]["channelIndex"],
              f"music: {get(sonos, 'Playing')} channel {get(sonos, 'Channel')}")
        step = get(hub, "DiscoStep")
        n, spread = len(PALETTE), LM["disco"]["spread"]
        got = [rgb(get(l, "LampColour")) for l in lamps]
        check(all(near(got[j], PALETTE[(step + j * spread) % n]) for j in range(len(lamps))), f"beat {step}: {got}")
        light = lamps[floor].get_component_by_class(u.PointLightComponent)
        result["floorLightColour"] = str(light.get_editor_property("light_color"))
        yield from at_time(world, LM["disco"]["beat"] + .1)
        check(get(hub, "DiscoStep") > step, "the colours do not move on the beat")
        spec = C["speakers"][1]
        living_face = u.Vector(100 * spec["face"][0], 100 * spec["face"][2], 100 * spec["face"][1])
        yield from stand(world, pawn, 330, 900, 0)
        look(pc, u.Vector(300, 1150, 80))
        yield from at_time(world, 1.0)
        yield from shot(world, pc, "unreal-disco")
        yield from stand(world, pawn, face.x + 100 * C["speakers"][0]["normal"][0] * .55,
                         face.y + 100 * C["speakers"][0]["normal"][2] * .55, 0)
        look(pc, face)
        yield from at_time(world, .5)
        check(line_of(hub) == menu(TOP + [END]), f"menu in the disco: {line_of(hub)!r}")
        yield from press(world, pc, "Four")
        yield from at_time(world, .5)
        check(get(hub, "Active") == -1 and not get(hub, "Disco"), "the disco did not end")
        check([rgb(get(l, "LampColour")) for l in lamps] == colours0, "colours not back")
        check(not get(sonos, "Playing") and get(sonos, "Channel") == 0, f"music not back: {get(sonos, 'Playing')} {get(sonos, 'Channel')}")
        # with music already playing the disco leaves it alone
        sonos.set_editor_property("Channel", 1)
        sonos.call_method("Play", args=(True,))
        hub.call_method("StartMode", args=(MODE["disco"],))
        yield from at_time(world, .3)
        check(get(sonos, "Playing") and get(sonos, "Channel") == 1, "the disco changed music already playing")
        hub.call_method("EndMode")
        yield from at_time(world, .3)
        check(get(sonos, "Playing") and get(sonos, "Channel") == 1, "the disco's end stopped music it did not start")
        sonos.call_method("Pause")
        del living_face

        # 4. a power cut lets go
        hub.call_method("StartMode", args=(MODE["extra"],))
        yield from at_time(world, .3)
        held = ons()
        mpc = u.load_asset(MPC)
        u.MaterialLibrary.set_scalar_parameter_value(world, mpc, "PowerAvailable", 0.0)
        yield from at_time(world, .5)
        check(get(hub, "Active") == -1, "a power cut did not release the mode")
        check(ons() == held and [get(l, "Auto") for l in lamps] == autos0, "the power cut changed the lamps or Auto")
        u.MaterialLibrary.set_scalar_parameter_value(world, mpc, "PowerAvailable", 1.0)
        yield from at_time(world, .5)

        # 5. Återställ hemmet lets go too (the web's resetHome reloads the page): a mode that holds the lamps dark at 22
        hub.call_method("StartMode", args=(MODE["window"],))
        yield from at_time(world, .3)
        check(not any(get(l, "Auto") for l in lamps), "fönsterlampor before the reset: a lamp follows the dusk")
        held_dark = [j for j in range(len(lamps)) if autos0[j] and masks[MODE["window"]][j] == "0"]
        check(held_dark and not any(ons()[j] for j in held_dark), "fönsterlampor did not hold the lamps dark at 22")
        ui = next(x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenUI_C")
        ui.get_editor_property("Menu").call_method("Open", (False,))
        yield
        ui.get_editor_property("Menu").get_editor_property("ExtResetHome").get_editor_property("on_clicked").broadcast()
        for _ in range(3):
            yield
        dialog = [w for w in u.ObjectIterator(RESET) if w.get_world() == world and w.is_in_viewport()]
        check(len(dialog) == 1, f"Återställ hemmet made {len(dialog)} dialogs")
        dialog[0].call_method("Confirm")
        old = world
        world = yield from until(lambda: (w := WORLDS.get_game_world()) and w != old and u.GameplayStatics.get_player_character(w, 0) and w,
                                 60, "the restarted map")
        hub, living, hall = yield from until(speakers, 40, "three speakers after the reset")
        yield from until(lambda: get(hub, "ModesReady"), 30, "the lamps found after the reset")
        lamps = list(get(hub, "Lamps"))
        live_sky, = u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, SKY))
        live_sky.set_editor_properties({"UseClock": False, "TimeScale": 0.0, "Hour": 22.0})
        yield from at_time(world, 2.0)
        after = {"active": get(hub, "Active"), "auto": [get(l, "Auto") for l in lamps], "on": ons(),
                 "dusk": [get(l, "Dusk") for l in lamps]}
        result["afterReset"] = after
        check(after["active"] == -1, f"a mode after the reset: {after['active']}")
        check(after["auto"] == autos0, f"Auto after the reset: {after['auto']} wanted {autos0}")
        check(all(after["on"][j] for j in held_dark), f"the dusk does not light the lamps after the reset: {after['on']}")
        result["problems"] = problems
        (OUT / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if not problems:
            u.log("LUNDEN_NEST_MODES_TEST_OK")
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(slots, WORLDS)
    if problems:
        raise RuntimeError("; ".join(problems))
