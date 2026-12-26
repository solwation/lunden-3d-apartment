"""The toaster with ordinary E presses and clicks, with a PIE restart (#2341, build_toaster.py BP_LundenToaster; src/toaster.js).

Copy to Content/Python and run run-tests.ps1 -WithRhi with filter Editor.Python.Lunden.test_toaster on the composed map. The
test owns a temporary save profile and puts the previous local save files back even on failure.

1. The cutting board and a slice of bread on it (as test_sandwich: the bag on the worktop, E gives a slice, E at the board).
2. The toaster out of the open drawer and put down on the worktop south of the hob; the lever refuses: not plugged in.
3. E on the plug: in to the nearest socket, the cord drawn; the loose cord hidden.
4. The slice taken (E) and put in the slot (E); the lever down (E): glow, hum; after the toast time it pops and the
   bread is toasted. The slice back on the board with two E (#2341: the sandwich's E, BP_LundenSandwich.Use).
5. A restart keeps it plugged in and the slice toasted; taking the toaster unplugs it.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOLS = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOLS / "tests"))
sys.path.insert(0, str(TOOLS / "python"))
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
CONTRACT = json.loads((TOOLS / "sandwich-contract.json").read_text(encoding="utf-8"))
ITEMS = MEASURE["carry"]["items"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "Toaster2341"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
TASKS = "/Game/Lunden/Tasks/BPC_LundenTasks.BPC_LundenTasks_C"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
COFFEE_WATER = "l1007.coffee.Water"
PICK = ["makeSandwich", "washDish", "makeBed"]
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
KEY = "l1007.sandwich."


def stat_counters(world):
    """#2876: the local player's statistics counters (BPC_LundenStats on the controller, its slot's Counters)."""
    pc = u.GameplayStatics.get_player_controller(world, 0)
    stats = next((x for x in pc.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C"), None)
    return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()} if stats else {}


def by_type(kind):
    if kind == "board":
        return next(i for i in ITEMS if i["id"].startswith("furn_life_boardRack_"))
    return next(i for i in ITEMS if (i.get("store") or {}).get("type") == kind)


IDS = {role: by_type(kind)["id"] for role, kind in CONTRACT["types"].items()}
FRONTS = {role: (by_type(kind).get("store") or {}).get("front") for role, kind in CONTRACT["types"].items()}


IDS["toaster"] = MEASURE["toaster"]["id"]
FRONTS["toaster"] = MEASURE["toaster"]["drawer"]


def worktop(role):
    """The two counters immediately north and south of the hob, in FindSpot's export order."""
    hx, hy, hz = MEASURE["hob"]["pan"]["onHob"]["location"]
    if role == "toaster":  # south of the hob, within the cord's reach of the socket at y 531
        for index, surface in enumerate(MEASURE["carry"]["surfaces"]):
            (x0, y0, z), (x1, y1, _) = surface["min"]["unreal"], surface["max"]["unreal"]
            if x0 < hx < x1 and abs(z - hz) < 2 and y0 > hy:
                return index, u.Vector(522, y1 - 28, z)
    for index, surface in enumerate(MEASURE["carry"]["surfaces"]):
        x0, y0, z = surface["min"]["unreal"]
        x1, y1, _ = surface["max"]["unreal"]
        if not (x0 < hx < x1 and abs(z - hz) < 2):
            continue
        if role in ("board", "bag") and y1 < hy:
            # Free space between sink and hob (LIFE.dev). Leave 40 cm to the hob end; the bread bag further (#2341).
            return index, u.Vector((x0 + x1) / 2, y1 - (40 if role == "board" else 180), z)
        if role != "board" and y0 > hy:
            # Separate the three tools along and across the counter, clear of the board.
            fx, fy = {"butterKnife": (.7, .25), "slicer": (.3, .5), "knife": (.7, .75)}[role]
            return index, u.Vector(x0 + fx * (x1 - x0), y0 + fy * (y1 - y0), z)
    raise RuntimeError(f"No exported kitchen worktop for {role}")


def one(world, tag):
    found = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(found) != 1:
        raise RuntimeError(f"Expected a single {tag}: {len(found)}")
    return found[0]


def need(condition, label):
    if not condition:
        raise RuntimeError(label)


def until(get, deadline, label):
    while time.monotonic() < deadline:
        outcome = get()
        if outcome:
            return outcome
        yield
    raise RuntimeError(label)


def seconds(world, duration):
    end = u.GameplayStatics.get_time_seconds(world) + duration
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 60, "PIE clock stalled")


u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls, tasks_cls = u.load_class(None, HAND), u.load_class(None, TASKS)
    need(hand_cls and tasks_cls, "Build the hand and the tasks first")
    library = u.get_default_object(u.load_class(None, SAVE_LIBRARY))
    OUT.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "ids": IDS, "checks": checked}
    st = {}

    def check(label, condition, **more):
        need(condition, f"{label} {more}")
        checked.append(label)

    def play():
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 90
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand = pawn.get_component_by_class(hand_cls)
        need(hand, "The production character is missing the hand")
        sw = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sandwich") or [None])[0],
                              deadline, "No sandwich actor (compose L_Lunden with Level_l1007_sandwich)")
        yield from until(lambda: hand.get_editor_property("HomeReady") and sw.get_editor_property("Loaded"),
                         deadline, "The hand or the sandwich did not initialize")
        pc = pawn.get_controller()
        if RHI:
            u.SystemLibrary.execute_console_command(world, "viewmode lit", pc)
            skies = u.GameplayStatics.get_all_actors_with_tag(world, "lunden:sky")
            if skies:
                skies[0].set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 21, "Hour": 14,
                                                "TimeScale": 0.0, "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
                skies[0].call_method("UpdateSky")
        st.update(world=world, pawn=pawn, hand=hand, pc=pc, sw=sw, tasks=pc.get_component_by_class(tasks_cls))
        yield from seconds(world, .3)

    def sw(name):
        return st["sw"].get_editor_property(name)

    def profile_call(method, *args):
        return library.call_method(method, (*args, UWS.get_game_world() or source_world))

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(profile_call("SlotName"), 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def goals():
        return [str(x) for x in st["tasks"].call_method("LoadTasks").get_editor_property("Goals")]

    def press(key="E"):
        world, pc = st["world"], st["pc"]
        u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
        yield from seconds(world, .35)

    def look(pos, point):
        world, pawn, pc = st["world"], st["pawn"], st["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], FLOOR + half + 2), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(world, .3)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(world, .25)

    def aim(target, accepts, label):
        hand = st["hand"]
        for out in (70, 55, 90, 110):
            for front in (u.Vector(0, -1, 0), u.Vector(-1, 0, 0), u.Vector(1, 0, 0), u.Vector(0, 1, 0),
                          u.Vector(-.7, -.7, 0), u.Vector(.7, -.7, 0), u.Vector(-.7, .7, 0), u.Vector(.7, .7, 0)):
                spot = target + front * out
                yield from look((spot.x, spot.y), target)
                hand.call_method("Look")
                if accepts(hand.get_editor_property("HitActor")):
                    st["last"] = ((spot.x, spot.y), target)
                    return
        hit = hand.get_editor_property("HitActor")
        raise RuntimeError(f"Could not aim at {label} {target} (last hit {hit.get_actor_label() if hit else None})")

    def held():
        hand = st["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def grab(role):
        return one(st["world"], "carry:" + IDS[role])

    def is_(hit, role):
        return bool(hit) and (hit.actor_has_tag(IDS[role]) or (hit.get_attach_parent_actor() is not None
                                                               and hit.get_attach_parent_actor().actor_has_tag(IDS[role])))

    def open_front(role):
        front = FRONTS[role]
        if not front:
            return
        door = one(st["world"], "interact:" + front)
        if door.get_editor_property("TargetOpen"):
            return
        use = one(st["world"], "storage-use:" + front)
        yield from aim(use.get_actor_location(), lambda h: h == use or (h and h.get_attach_parent_actor() == door) or h == door,
                       "the front of " + role)
        yield from press()
        yield from seconds(st["world"], .9)
        check(f"E opens the front of {role}", door.get_editor_property("TargetOpen"))

    def take(role):
        yield from open_front(role)
        box = grab(role)
        yield from aim(box.get_actor_location(), lambda h: h == box, role)
        yield from press()
        check(f"normal E takes {role}", held() == box.get_attach_parent_actor(), held=str(held()))

    def put_down(role):
        """Use E from the aisle and verify the actual placement, including the height (#3153).
        #3167: E puts a held thing back home when the view ray passes its home (BPC_LundenHand.AimsHome: within the grab
        radius + 6 cm across the ray and at most that far beyond the hit). The board's rack stands against the splashback
        right behind the counter target, so a target whose ray passes the home is skipped for one further along the counter."""
        item = grab(role).get_attach_parent_actor()
        check(f"holding {role} before putting it down", held() == item)
        top, base = worktop(role)
        surface = MEASURE["carry"]["surfaces"][top]
        y0, y1 = surface["min"]["unreal"][1] + 15, surface["max"]["unreal"][1] - 15
        hand = st["hand"]
        target = base
        for shift in (0, -45, -90, 45):
            target = u.Vector(base.x, min(y1, max(y0, base.y + shift)), base.z)
            # A drawer under the counter can take the first E (#3134). Once open, its box moves
            # out of the way. Aim again from further back without disabling collision.
            for back in (95, 120):
                yield from look((target.x - back, target.y), target)
                hand.call_method("Look")
                hand.call_method("PlaceSpot")
                hit = hand.get_editor_property("HitActor")
                home = hand.call_method("AimsHome")
                report.setdefault("placements", []).append({"role": role, "target": list(target.to_tuple()),
                    "top": hand.get_editor_property("SpotTop"), "hit": hit.get_actor_label() if hit else None, "home": home})
                if home or hand.get_editor_property("SpotTop") != top or not hand.get_editor_property("PlaceValid"):
                    continue
                yield from press()
                if held() != item:
                    break
                yield from seconds(st["world"], .6)
            if held() != item:
                break
        at = item.get_actor_location()
        report["placements"][-1]["at"] = list(at.to_tuple())
        check(f"E puts {role} on the worktop", held() is None and abs(at.z - target.z) < 1
              and (at - target).length() <= MEASURE["carry"]["grid"], placement=report["placements"][-1])

    def click_at(role, label):
        target = grab(role) if role else st["sw"].get_editor_property("Pick")
        if role:
            yield from open_front(role)
        yield from aim(target.get_actor_location(), lambda h: h == target or (role and is_(h, role)), label)
        if not role:
            st["pickView"] = st["last"]  # (the view that hit the sandwich: reused for the picture)
        st["sw"].set_editor_property("LastRefusal", "")
        yield from press()  # (#2341: the sandwich's actions are the E)
        report.setdefault("clicks", []).append({label: sw("LastRefusal")})

    def dirt(role):
        return saved_values().get("l1007.dishes." + IDS[role], 0)

    def picture(name):
        if not RHI:
            return
        target = OUT / (name + ".png")
        target.unlink(missing_ok=True)
        size = viewport_capture.request(st["world"], target, st["pc"])
        yield from until(target.is_file, time.monotonic() + 30, "No picture " + name)
        report.setdefault("pictures", {})[target.name] = viewport_capture.verify(target, size)

    try:
        prior = profile_call("LoadSave")
        prior.set_editor_property("KitchenValues", {COFFEE_WATER: .25})
        need(profile_call("WriteSave", prior), "Could not seed the profile")
        yield from play()

        def toaster():
            found = u.GameplayStatics.get_all_actors_with_tag(st["world"], "lunden:toaster")
            need(found, "No toaster actor (compose L_Lunden with Level_l1007_toaster)")
            return found[0]

        def tv(name):
            return st["t"].get_editor_property(name)

        def seen(name):
            return tv(name).static_mesh_component.is_visible()

        def segments():
            return [not s.get_editor_property("hidden") for s in tv("Segs")]

        st["t"] = toaster()
        yield from until(lambda: tv("Loaded") and tv("Sandwich"), time.monotonic() + 30, "The toaster did not start")
        check("the toaster waits in its drawer", not seen("Glow") and not tv("Plugged") and not any(segments()))
        yield from take("board")
        yield from put_down("board")
        yield from take("bag")
        yield from put_down("bag")
        yield from click_at("bag", "the bag on the worktop")
        check("E at the bag gives a slice of bread into the hand", sw("Exists") and sw("InHand"), refusal=sw("LastRefusal"))
        yield from click_at("board", "the board with the slice")
        check("a slice of bread on the board", sw("Exists") and not sw("InHand") and not sw("Toasted"), refusal=sw("LastRefusal"))
        # the toaster out of its drawer
        yield from take("toaster")
        yield from put_down("toaster")
        anchor = tv("Anchor")

        def press_box(name, label):
            box = tv(name)
            yield from aim(box.get_actor_location(), lambda h: h == box, label)
            st["t"].set_editor_property("LastRefusal", "")
            yield from press()

        yield from press_box("LeverBox", "the lever")
        check("unplugged the lever refuses", tv("LastRefusal") == "Brödrosten är inte inkopplad" and not tv("Toasting"),
              refusal=tv("LastRefusal"))
        yield from press_box("PlugBox", "the plug")
        check("E on the plug plugs it in: the cord to the wall", tv("Plugged") and all(segments()) and not seen("LooseCord"),
              refusal=tv("LastRefusal"), segments=segments())
        ends = []
        for seg in tv("Segs"):
            mid, up, half = seg.get_actor_location(), seg.get_actor_up_vector(), seg.get_actor_scale3d().z * 50
            ends.append((mid - up * half, mid + up * half))
        report["cord"] = [[list(a.to_tuple()), list(b.to_tuple())] for a, b in ends]
        report["toaster"] = list(anchor.get_actor_location().to_tuple())
        report["mouth"] = list(tv("Mouth").to_tuple())
        check("the cord runs unbroken from the toaster's back to the socket", all((ends[i][1] - ends[i + 1][0]).length() < .5
              for i in range(5)) and (ends[0][0] - anchor.get_actor_location()).length() < 15
              and (ends[5][1] - tv("Mouth")).length() < 4, cord=report["cord"])
        at = anchor.get_actor_location()
        yield from look((455, at.y - 25), u.Vector(540, at.y + 45, 108))
        yield from picture("plugged-in")
        yield from click_at(None, "the slice on the board")
        check("E takes the slice into the hand", sw("InHand"))
        yield from press_box("LabelBox", "the toaster with the slice")
        check("E on the toaster puts the slice in its slot", sw("InToaster") and not sw("InHand"), refusal=tv("LastRefusal"))
        bread = tv("Sandwich")
        up = bread.get_actor_location().z
        lever = tv("Lever").get_actor_location().z
        yield from press_box("LeverBox", "the lever")
        yield from seconds(st["world"], 1.2)
        check("E on the lever: it toasts, the lever and the slice down, the slots glow", tv("Toasting") and seen("Glow")
              and tv("Lever").get_actor_location().z < lever - 6 and bread.get_actor_location().z < up - 6,
              lever=[lever, tv("Lever").get_actor_location().z], bread=[up, bread.get_actor_location().z])
        eye = u.Vector(445, anchor.get_actor_location().y + 30, 0)
        yield from look((eye.x, eye.y), anchor.get_actor_location() + u.Vector(0, 0, 14))
        yield from picture("toasting")
        yield from seconds(st["world"], float(tv("Seconds")))
        check("it pops up and the bread is toasted", not tv("Toasting") and tv("Pops") == 1 and sw("Toasted")
              and not seen("Glow") and abs(bread.get_actor_location().z - up) < .5, toasting=tv("Toasting"), pops=tv("Pops"))
        yield from seconds(st["world"], .5)
        yield from picture("popped")
        check("the statistics count the toast", stat_counters(st["world"]).get("toaster") == 1,
              counters=stat_counters(st["world"]).get("toaster"))
        yield from click_at(None, "the toast in the slot")
        check("E takes the toast", sw("InHand") and not sw("InToaster"))
        board = grab("board")
        yield from aim(board.get_actor_location(), lambda h: h == board, "the board with the toast")
        yield from press()
        check("E at the board lays the toast on it", not sw("InHand") and sw("Exists") and sw("Bites") > 0,
              bites=sw("Bites"))
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")
        yield from play()
        st["t"] = toaster()
        yield from seconds(st["world"], 3.0)
        check("after a restart: plugged in again and the toast kept", tv("Plugged") and all(segments()) and sw("Toasted")
              and sw("Exists"), plugged=tv("Plugged"), want=tv("WantPlug"))
        yield from take("toaster")
        yield from seconds(st["world"], .3)
        check("taken up it is unplugged", not tv("Plugged") and not any(segments()) and seen("LooseCord"))
        report["result"] = "ok"
        u.log("LUNDEN_TOASTER_PIE_OK")
    finally:
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
