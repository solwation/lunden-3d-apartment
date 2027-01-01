"""#3229: Olof at the wheel of our car (build_olof.py) on the ordinary L_Lunden (-WithRhi), beside olof-drive.json's web poses.

Nobody sits in the car in its stall; called, he is at the wheel. With the steering wheel straight, and turned both ways,
his wrists are where the web's driver holds it (within 3 cm, in the car's frame); he leans on braking and starting
(#3097); backing out he looks over his shoulder;
parked, his head turns to the visitor beside the car, and E greets him (hello, wave, joke, points once per arrival). Writes Saved/Olof3229/result.json and pictures; logs
LUNDEN_OLOF_PIE_OK.
"""
import json
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TOOL = PROJECT.parents[1] / "tools/unreal-engine"
sys.path.insert(0, str(TOOL / "tests"))
import save_isolation  # noqa: E402
from pie_input import press_counted  # noqa: E402
import viewport_capture  # noqa: E402

RESULTS = PROJECT / "Saved/Olof3229"
DATA = json.loads((TOOL / "olof-drive.json").read_text(encoding="utf-8"))
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
GLASSES = [p["name"][-3:] for p in json.loads((TOOL / "avatar-parts.json").read_text(encoding="utf-8"))["pieces"]
           if any(4 in box.get("glasses", []) and not (set(box) - {"glasses"}) for box in p["any"])]
GARAGE, ARRIVING, PARKED, LEAVING = 0, 1, 2, 3
u.AutomationScheduler.set_latent_command_timeout(600)


@u.AutomationScheduler.add_latent_command
def olof_test():
    source = u.EditorLoadingAndSavingUtils.load_map("/Game/Lunden/Maps/L_Lunden")
    sky, = u.GameplayStatics.get_all_actors_with_tag(source, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Year": 2026, "Month": 6, "Day": 15, "Hour": 14.0, "TimeScale": 0.0,
                               "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    RESULTS.mkdir(parents=True, exist_ok=True)
    isolation = save_isolation.isolate()
    deadline = time.monotonic() + 560
    result, game, car, driver, avatar = {"poses": {}, "shots": {}}, None, None, None, None

    def wait(reason):
        if time.monotonic() > deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result)[:1500]}")
        yield

    def seconds(n):
        end = u.GameplayStatics.get_time_seconds(game) + n
        while u.GameplayStatics.get_time_seconds(game) < end:
            yield from wait("waiting for game time")

    def until(done, reason, limit=30):
        end = u.GameplayStatics.get_time_seconds(game) + limit
        while not done():
            require(u.GameplayStatics.get_time_seconds(game) < end, f"Not in {limit} s: {reason}")
            yield from wait(reason)

    def require(ok, message):
        if not ok:
            raise RuntimeError(f"{message}: {json.dumps(result)[:1800]}")

    def prop(name):
        return car.get_editor_property(name)

    def bones():
        """His wrists and head in the car's frame (cm)."""
        figure = driver.get_editor_property("Figure")
        out = {}
        for bone in ("handL", "handR", "head"):
            p = u.MathLibrary.inverse_transform_location(car.get_actor_transform(), figure.get_socket_location(bone))
            out[bone] = [round(p.x, 1), round(p.y, 1), round(p.z, 1)]
        return out

    def compare(name, limit):
        here, want = bones(), DATA["poses"][name]
        off = {b: round(sum((a - w) ** 2 for a, w in zip(here[b], want[b])) ** .5, 1) for b in here}
        result["poses"][name] = {"unreal": here, "web": {b: want[b] for b in here}, "offCm": off}
        return max(off["handL"], off["handR"]) < limit

    def look(eye, target):
        """The player's own view from `eye` towards `target` (car frame)."""
        t = car.get_actor_transform()
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        at = t.transform_location(u.Vector(*eye))
        pawn.set_actor_location(u.Vector(at.x, at.y, car.get_actor_location().z + half + 3), False, True)
        yield from seconds(.3)
        cam = controller.player_camera_manager.get_camera_location()
        controller.set_control_rotation(u.MathLibrary.find_look_at_rotation(cam, t.transform_location(u.Vector(*target))))
        yield from seconds(.2)

    def shot(name):
        if not RHI:
            return
        path = RESULTS / (name + ".png")
        path.unlink(missing_ok=True)
        requested = viewport_capture.request(game, path, controller, (1280, 720))
        while not path.is_file() or path.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        result["shots"][name] = viewport_capture.verify(path, requested)

    def skip_to(d):
        car.set_editor_property("D", d)
        for _ in range(40):
            car.call_method("Place")
    try:
        # A partial world rebuild can leave the car mesh without its driver.
        # Avoid waiting through the full driving-test timeout for an absent actor.
        LEVELS.editor_request_begin_play()
        start_limit = time.monotonic() + 90
        while True:
            game = EDITOR.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and u.GameplayStatics.get_all_actors_with_tag(game, "car:olof-driver"):
                break
            if pawn and time.monotonic() > start_limit:
                raise RuntimeError("Missing car:olof-driver on L_Lunden. Run build_car.py after build_interaction.py")
            yield from wait("starting the ordinary map")
        controller = pawn.get_controller()
        car, = u.GameplayStatics.get_all_actors_with_tag(game, "car:controller")
        driver, = u.GameplayStatics.get_all_actors_with_tag(game, "car:olof-driver")
        avatar, = u.GameplayStatics.get_all_actors_with_tag(game, "car:olof")
        yield from until(lambda: driver.get_editor_property("Dressed"), "dressing Olof")
        yield from seconds(1)
        result["hiddenInStall"] = avatar.is_hidden_ed() or avatar.get_editor_property("hidden")
        require(result["hiddenInStall"] and not driver.get_editor_property("Shown"), "Nobody sits in the car in its stall")

        require(driver.get_editor_property("Summer"), "15 June: his summer look")
        worn = [c.get_skeletal_mesh_asset() for c in avatar.get_editor_property("Look").get_editor_property("PieceComps")]
        result["pieces"] = sorted(m.get_name()[-3:] for m in worn if m)
        # called: he is at the wheel, looking over his shoulder while it backs out
        car.call_method("Call")
        yield from until(lambda: driver.get_editor_property("Shown"), "Olof at the wheel", 5)
        yield from until(lambda: driver.get_editor_property("ShoulderK") > .8, "the look over the shoulder", 10)
        portrait = avatar.get_editor_property("Look").get_editor_property("PortraitMesh")
        mesh = portrait.get_skeletal_mesh_asset() if portrait else None
        result["portrait"] = mesh.get_name() if mesh else None
        require(result["portrait"] == "SKM_LundenOlofPortrait" and portrait.is_visible(), "The driver wears Olof's portrait")
        yaw = driver.get_editor_property("Figure").get_socket_rotation("head").yaw - car.get_actor_rotation().yaw
        result["reversing"] = {"shoulderK": round(driver.get_editor_property("ShoulderK"), 2), "bones": bones(), "headYaw": round(yaw, 1)}

        # parked at our door: the hands on the wheel straight and turned both ways, against the web's
        skip_to(prop("Length") - 200)
        sways = {"back": 0.0, "forward": 0.0, "right": 0.0, "left": 0.0}  # #3097: the most of each, as shares of bodyMotion's caps

        def swaying():
            lean, roll = driver.get_editor_property("Lean"), driver.get_editor_property("Roll")
            sways.update(back=max(sways["back"], lean), forward=min(sways["forward"], lean), right=max(sways["right"], roll), left=min(sways["left"], roll))
            result["sways"] = {k: round(v, 2) for k, v in sways.items()}
            return prop("State") == PARKED
        yield from until(swaying, "the car stopping at our door")
        require(sways["forward"] < -.15, "Braking must lean him forward")
        yield from look((700, -400, 0), (0, 0, 90))  # (out of his range: he glances, the hands stay)
        yield from seconds(2.5)
        ok = compare("straight", 3)
        yield from look((190, -200, 0), (0, -37, 105))
        yield from seconds(1.5)
        result["parked"] = {"sees": driver.get_editor_property("SeesVisitor"), "look": round(driver.get_editor_property("Look"), 1)}
        yield from shot("olof-visitor")
        head = driver.get_editor_property("Figure").get_socket_rotation("head").yaw
        yield from look((190, 200, 0), (0, -37, 105))
        yield from seconds(1.5)
        result["parked"].update(otherLook=round(driver.get_editor_property("Look"), 1),
                                headTurned=round(u.MathLibrary.normalized_delta_rotator(u.Rotator(0, 0, driver.get_editor_property("Figure").get_socket_rotation("head").yaw), u.Rotator(0, 0, head)).yaw, 1))
        yield from shot("olof-front-right")
        yield from look((-20, -165, 0), (20, -37, 105))
        yield from shot("olof-window")
        require(ok, "The hands must hold the wheel where the web's driver does")
        require(result["parked"]["sees"] and result["parked"]["look"] < -20 and result["parked"]["otherLook"] > 20
                and result["parked"]["headTurned"] > 40, "His head must turn to the visitor on either side")

        # greeting him (E): our hello, the wave, the joke in its bubble with his mouth moving; points once per arrival
        def olofs():
            stats = next(x for x in controller.get_components_by_class(u.ActorComponent) if x.get_class().get_name() == "BPC_LundenStats_C")
            return {str(k): int(v) for k, v in stats.call_method("LoadStats").get_editor_property("Counters").items()}.get("olof", 0)
        yield from look((40, -190, 0), (5, -45, 112))
        require(driver.get_editor_property("Greetable"), "Parked, he can be greeted")
        # #3183: looked at, he is seen in the Djurbok; the greeting finds him and counts it
        book = controller.get_component_by_class(u.load_class(None, "/Game/Lunden/Bestiary/BPC_LundenBestiary.BPC_LundenBestiary_C"))

        def booked(field):
            return [str(i) for i in book.get_editor_property("Book").get_editor_property(field)]

        yield from seconds(2.0)
        require("figure:olof" in booked("SeenIds"), f"The Djurbok must see Olof: {booked('SeenIds')}")
        yield from press_counted(game, controller)
        yield from seconds(1.5)
        here = bones()
        look_part = avatar.get_editor_property("Look")
        result["greeting"] = {"greets": driver.get_editor_property("Greets"), "hello": driver.get_editor_property("Hello"),
                              "words": str(driver.get_editor_property("Words").get_editor_property("text")), "bones": here,
                              "bubble": not driver.get_editor_property("Bubble").get_editor_property("hidden"),
                              "talking": look_part.get_editor_property("Talking"), "count": olofs()}
        yield from shot("olof-joke")
        require(result["greeting"]["greets"] == 1 and result["greeting"]["hello"] in DATA["greeting"]["hello"] and result["greeting"]["bubble"]
                and result["greeting"]["words"].replace("<br>", " ") in DATA["greeting"]["jokes"] and here["handL"][2] > 110 and result["greeting"]["talking"],
                "E must greet him: hello, his wave and a joke")
        yield from until(lambda: not driver.get_editor_property("Joking"), "the joke ending", 8)
        require(driver.get_editor_property("Bubble").get_editor_property("hidden"), "The bubble goes with the joke")
        yield from seconds(.8)
        require(compare("straight", 3), "His hand must go back to the wheel")
        yield from press_counted(game, controller)
        yield from seconds(1)
        button = driver.get_editor_property("Button")
        result["again"] = {"greets": driver.get_editor_property("Greets"), "count": olofs(), "changes": button.get_editor_property("ChangeCount"),
                           "seen": driver.get_editor_property("Seen"), "open": button.get_editor_property("TargetOpen"),
                           "greetable": driver.get_editor_property("Greetable")}
        require("figure:olof" in booked("FoundIds") and "figure:olof|greet" in booked("ActionKeys"),
                f"The greetings must be on Olof's card: {booked('FoundIds')} {booked('ActionKeys')}")
        require(result["again"]["greets"] == 2 and result["greeting"]["count"] == 1 and result["again"]["count"] == 1, "A new joke, but points once per arrival")
        yield from until(lambda: not driver.get_editor_property("Joking"), "the second joke ending", 8)
        yield from seconds(.8)

        require(any(s in result["pieces"] for s in GLASSES), "The summer look must wear the sunglasses")

        # driving off, the wheel turned: the hands go round with it
        car.call_method("Call")
        limit = 1.9 * 57.29578
        seen = {}
        while len(seen) < 2:
            swaying()
            steer = prop("SteerAngle")
            side = "left" if steer > 25 else "right" if steer < -25 else None
            if side and side not in seen:
                time_ = driver.get_editor_property("DriveTime")
                here = bones()
                seen[side] = {"steer": round(steer, 1), "driveTime": round(time_, 3), "want": round(1 + steer / limit, 3), "bones": here,
                              "lowerHand": "L" if here["handL"][2] < here["handR"][2] else "R"}
                result["turned"] = seen
            require(prop("State") == LEAVING, "The wheel must turn both ways on the way back")
            yield from wait("the wheel turning")
        require(seen["left"]["lowerHand"] == "L" and seen["right"]["lowerHand"] == "R", "A left turn takes the left hand down")
        require(sways["back"] > .3, "Starting must press him back into the seat")
        u.log("LUNDEN_OLOF_PIE_OK " + json.dumps(result)[:1500])
    finally:
        (RESULTS / "result.json").write_text(json.dumps(result, indent=1, default=str) + "\n", encoding="utf-8")
        if EDITOR.get_game_world():
            LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, EDITOR)
