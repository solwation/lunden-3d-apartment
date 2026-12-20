"""#2912: the empty milk carton into Förpackningar and a full one back in the fridge, with the normal E, in PIE on L_Lunden.

1. A fresh profile: the carton full, not package waste. The carton (shortcut: MilkMl set to 30 ml, what is left after
   several glasses) is taken from the open fridge and poured into a drinking glass on the worktop until empty: it carries
   waste:package (src/milk.js wasteKind); another pour says "Mjölken är slut".
2. The sink's doors open. E at Matavfall with the empty carton is refused ("Den tomma mjölkkartongen → Förpackningar",
   strictSorting; its name since #2898) and it stays in the hand; E at Förpackningar throws it in: the hand free, the bin's amount up, the carton away (hidden, its
   grab box without collision), full again (Milk.discard), saved at once (l1007.drinks.away 1, milk full).
3. Restart: still away and hidden. The fridge shut and opened again with E: a full carton stands on its shelf
   (Milk.idle), no longer package waste, and E takes it; it goes back on its shelf.
Writes Saved/MilkWaste2912/result.json (+ PNGs with a GPU); logs LUNDEN_MILK_WASTE_TEST_OK.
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
from png_export import export_png  # noqa: E402
import save_isolation  # noqa: E402

MEASURE = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]
DRINKS, WASTE = MEASURE["drinks"], MEASURE["waste"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "MilkWaste2912"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
GLASS = DRINKS["glasses"][0]["id"]
GLASS_FRONT = next(i["store"]["front"] for i in MEASURE["carry"]["items"] if i["id"] == GLASS)
WORKTOP = u.Vector(*MEASURE["hob"]["pan"]["onHob"]["location"]) + u.Vector(0, 75, 0)  # test_drinks's worktop
FLOOR = 1.4  # cm: L1007's ground floor (test_coffee.py)
FOOD, PACKAGE = 0, 1
FULL = DRINKS["milk"]["ml"]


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
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, time.monotonic() + 30, "PIE clock stalled")


def press(world, pc, key="E"):
    u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
    yield
    u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
    yield from seconds(world, .35)


def hidden(actor):
    for name in ("hidden", "bHidden"):
        try:
            return bool(actor.get_editor_property(name))
        except Exception:
            continue
    return bool(actor.is_hidden_ed())


def photo(world, where, target, name):
    view = one(world, "test:2912-camera")
    view.set_actor_location_and_rotation(where, u.MathLibrary.find_look_at_rotation(where, target), False, True)
    comp = view.capture_component2d
    rt = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    rt.set_editor_property("target_gamma", 2.2)
    pawn = u.GameplayStatics.get_player_character(world, 0)
    comp.set_editor_properties({"texture_target": rt, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, pawn], "fov_angle": 60.0})
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(24):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, rt, OUT, name, 960, 600)


u.AutomationScheduler.set_latent_command_timeout(400)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls = u.load_class(None, HAND)
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2912-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []
    report = {"engine": u.SystemLibrary.get_engine_version(), "source": MEASURE.get("sourceCommit"), "checks": checked}
    s = {}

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
        drinks = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:drinks") or [None])[0],
                                  deadline, "No drinks actor")
        waste = yield from until(lambda: (u.GameplayStatics.get_all_actors_with_tag(world, "lunden:waste") or [None])[0],
                                 deadline, "No waste actor")
        yield from until(lambda: hand.get_editor_property("HomeReady") and drinks.get_editor_property("Loaded")
                         and waste.get_editor_property("Loaded"), deadline, "The hand, drinks or waste did not initialize")
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")
        s.update(world=world, pawn=pawn, pc=pawn.get_controller(), hand=hand, drinks=drinks, waste=waste)
        yield from seconds(world, .3)

    def stop():
        LEVELS.editor_request_end_play()
        yield from until(lambda: not UWS.get_game_world(), time.monotonic() + 35, "PIE did not exit")

    def d(name):
        return s["drinks"].get_editor_property(name)

    def held():
        hand = s["hand"]
        return hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None

    def look(pos, floor, point):
        pawn, pc = s["pawn"], s["pc"]
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        pawn.set_actor_location(u.Vector(pos[0], pos[1], floor + half + 4), False, True)
        pawn.character_movement.stop_movement_immediately()
        yield from seconds(s["world"], .4)
        pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(pc.player_camera_manager.get_camera_location(), point))
        yield from seconds(s["world"], .3)

    def use(target, where):
        s["drinks"].set_editor_property("LastRefusal", "")
        yield from look(where, FLOOR, target)
        yield from press(s["world"], s["pc"])

    def aim(target, front, floor, accepts):
        side = u.Vector(-front.y, front.x, 0)
        for out, across in ((75, 0), (60, 0), (90, 0), (70, -25), (70, 25), (55, -15), (55, 15), (100, 0)):
            spot = target + front * out + side * across
            yield from look((spot.x, spot.y), floor, target)
            s["hand"].call_method("Look")
            if accepts(s["hand"].get_editor_property("HitActor")):
                return
        raise RuntimeError(f"Could not aim at {target} (last hit {s['hand'].get_editor_property('HitActor')})")

    bins = WASTE["bins"]
    front_of = lambda row: u.Vector(row["axes"]["y"][0], row["axes"]["y"][1], 0).normal()  # noqa: E731
    bin_floor = bins[0]["base"][2] - 12

    def at_bin(k):
        box = list(s["waste"].get_editor_property("BinBoxes"))[k]
        for front in (front_of(bins[k]), front_of(bins[k]) * -1):
            try:
                yield from aim(box.get_actor_location(), front, bin_floor, lambda hit: hit == box)
                return
            except RuntimeError:
                continue
        raise RuntimeError(f"Could not aim at the {bins[k]['sort']} bin")

    def door(front):
        return one(s["world"], "interact:" + front)

    def toggle(front, where):
        """E at a door's use box (the normal input)."""
        yield from use(one(s["world"], "storage-use:" + front).get_actor_location(), where)
        yield from seconds(s["world"], .9)

    def opened(front, where, want=True):
        if bool(door(front).get_editor_property("TargetOpen")) != want:
            yield from toggle(front, where)
        check(f"{front} is {'open' if want else 'shut'}", bool(door(front).get_editor_property("TargetOpen")) == want)

    def saved_values():
        saved = u.GameplayStatics.load_game_from_slot(save_isolation.SLOT, 0)
        need(saved, "The profile slot was not written")
        return dict(saved.get_editor_property("KitchenValues"))

    def tags(actor):
        """The actor's and its root component's tags (the carton's waste:package sits on its root component)."""
        return [str(t) for t in actor.tags] + [str(t) for t in actor.root_component.component_tags]

    def carton_parts():
        box = one(s["world"], "carry:" + DRINKS["carton"]["id"])
        return [a for a in d("Carton").get_attached_actors() if a != box], box

    def fridge_photo(name):
        if RHI:
            home = s["home"]
            photo(s["world"], home + u.Vector(0, -75, 25), home + u.Vector(0, 0, 8), name)

    try:
        yield from play()
        carton = d("Carton")
        home = s["home"] = carton.get_actor_location()
        stand = (home.x, home.y - 110)
        fridge = DRINKS["fridgeDoor"]
        check("a fresh profile: the carton full, not package waste, not away",
              d("MilkMl") == FULL and "waste:package" not in tags(carton) and not d("Away"))
        # 1. pour the carton empty into a glass on the worktop
        yield from opened(GLASS_FRONT, (440, 214))
        glass_box = one(s["world"], "carry:" + GLASS)
        yield from use(glass_box.get_actor_location(), (440, glass_box.get_actor_location().y))
        check("a drinking glass is taken from the cabinet", held() == glass_box.get_attach_parent_actor())
        yield from use(WORKTOP, (430, WORKTOP.y))
        hit = s["hand"].get_editor_property("HitActor")
        # #3201/#3134: the worktop's plate over the drawer under it (build_interaction.py `top-cover:`) takes the view ray
        check("the glass is put down on the worktop", held() is None, handHit=hit.get_actor_label() if hit else None)
        s["drinks"].set_editor_property("MilkMl", 30.0)  # (shortcut: what several full glasses would leave)
        yield from opened(fridge, stand)
        yield from use(one(s["world"], "carry:" + DRINKS["carton"]["id"]).get_actor_location(), stand)
        check("the carton is taken from the open fridge", held() == carton)
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        yield from seconds(s["world"], 1.0)  # #2915: the pour runs LIFE.drink.pour s; the milk leaves at its end
        check("the last 30 ml pour into the glass and the carton is package waste",
              d("MilkMl") == 0 and "waste:package" in tags(carton) and held() == carton, milk=d("MilkMl"), tags=tags(carton))
        yield from use(glass_box.get_actor_location(), (430, WORKTOP.y))
        check("another pour: \"Mjölken är slut\"", d("LastRefusal") == DRINKS["texts"]["empty"])
        # 2. into the bins
        centre = u.Vector(*bins[PACKAGE]["base"])
        for actor in u.GameplayStatics.get_all_actors_of_class(s["world"], u.Actor):
            if any(str(t).startswith("interact:") for t in actor.tags) and actor.get_actor_location().distance(centre) < 70:
                try:
                    actor.call_method("OpenDoor")
                except Exception:
                    pass
        yield from seconds(s["world"], 1.2)
        before = list(s["waste"].get_editor_property("Amount"))
        yield from at_bin(FOOD)
        yield from press(s["world"], s["pc"])
        check("Matavfall refuses the carton (strict sorting) and it stays in the hand",
              held() == carton and s["waste"].get_editor_property("LastRefusal") == "Den tomma mjölkkartongen → Förpackningar"
              and list(s["waste"].get_editor_property("Amount")) == before, refusal=s["waste"].get_editor_property("LastRefusal"))
        yield from at_bin(PACKAGE)
        yield from press(s["world"], s["pc"])
        yield from seconds(s["world"], .2)
        after = list(s["waste"].get_editor_property("Amount"))
        parts, box = carton_parts()
        check("E at Förpackningar throws the carton in: the hand free, the bin's amount up",
              held() is None and after[PACKAGE] > before[PACKAGE] and after[FOOD] == before[FOOD], amount=after)
        check("the thrown carton is away: hidden, out of reach, full again, no longer tagged",
              d("Away") and d("Discards") == 1 and d("MilkMl") == FULL and all(hidden(p) for p in parts)
              and not box.get_actor_enable_collision() and "waste:package" not in tags(carton),
              tags=tags(carton), parts=len(parts))
        check("still away while the fridge stays open", d("Away") and bool(door(fridge).get_editor_property("TargetOpen")))
        fridge_photo("fridge-without-carton")
        if RHI:
            base = u.Vector(*bins[PACKAGE]["base"])
            photo(s["world"], base + front_of(bins[PACKAGE]) * 70 + u.Vector(0, 0, 75), base, "bin-with-carton")
        values = saved_values()
        check("saved at once: away, the carton full", values.get("l1007.drinks.away") == 1 and values.get("l1007.drinks.milk") == FULL,
              saved={k: v for k, v in values.items() if "drinks" in k})
        yield from stop()
        # 3. restart; the fridge shut and opened again
        yield from play()
        carton = d("Carton")
        parts, box = carton_parts()
        check("after a restart the carton is still away and hidden",
              d("Away") and d("MilkMl") == FULL and all(hidden(p) for p in parts) and not box.get_actor_enable_collision())
        yield from opened(fridge, stand, want=False)
        check("shut, the carton is not back yet", d("Away"))
        yield from opened(fridge, stand, want=True)
        yield from seconds(s["world"], .2)
        check("opened again, a full carton stands on its shelf",
              not d("Away") and d("Restocks") == 1 and d("MilkMl") == FULL and not any(hidden(p) for p in parts)
              and box.get_actor_enable_collision() and (carton.get_actor_location() - home).length() < 1
              and "waste:package" not in tags(carton))
        check("the return is saved", saved_values().get("l1007.drinks.away") == 0)
        yield from seconds(s["world"], .7)
        fridge_photo("fridge-new-carton")
        yield from use(box.get_actor_location(), stand)
        check("E takes the new carton", held() == carton)
        yield from use(home, stand)
        check("E puts it back on its shelf", held() is None and (carton.get_actor_location() - home).length() < 1)
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_MILK_WASTE_TEST " + json.dumps(report))
        u.log("LUNDEN_MILK_WASTE_TEST_OK")
    except Exception as error:
        report["failed"] = str(error)
        raise
    finally:
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
