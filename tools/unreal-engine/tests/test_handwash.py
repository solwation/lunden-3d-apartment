"""Wash the hands at a running basin tap and dry them on a bathroom towel in private PIE (#2653, src/handwash.js).

Normal E presses through the production hand (BPC_LundenHand.TryUse -> BPC_LundenHandWash.TryUse) and the controller's
tap toggle: a shut tap opens, a running one washes (the web's marked choice row), a just-washed press shuts it, a towel
dries wet hands and does nothing for dry ones; the statistics count handwash and handdry; the hands look wet.
#2908: the wash and the drying play their sounds, the towel dried on swings and settles, and the kitchen towel hangs on
the oven door (a part of the door's node) and dries wet hands too."""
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

M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
MEASURE = M["interaction"]
UWS = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
SOUND = "-nosound" not in u.SystemLibrary.get_command_line().lower()
OUT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "HandWash2653"
MAP = "/Game/Lunden/Maps/L_Lunden"
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
WASH = "/Game/Lunden/HandWash/BPC_LundenHandWash.BPC_LundenHandWash_C"
STATS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"
WASH_S, DRY_S, WET_FOR = 2.2, 1.6, 60  # src/config.js HANDWASH (build_handwash.py refuses to build when they differ)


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
    expiry = time.monotonic() + 30
    yield from until(lambda: u.GameplayStatics.get_time_seconds(world) >= end, expiry, "PIE clock stalled")


def press(world, pc, key="E", after=.3):
    """One E press, as the console's Input.+key for one tick. #3211: at a low frame rate such a press is sometimes never
    seen (the controller's use dispatcher, UseDoor, does not count it in HandUses); then it is pressed again. A press
    that was counted is never repeated, and holding the key longer would press twice (each frame outlasts the hand's
    REPEAT)."""
    before = pc.get_editor_property("HandUses")
    for _ in range(3):
        u.SystemLibrary.execute_console_command(world, f"Input.+key {key} 1", pc)
        yield
        u.SystemLibrary.execute_console_command(world, f"Input.-key {key}", pc)
        end = u.GameplayStatics.get_time_seconds(world) + 1.0
        while pc.get_editor_property("HandUses") == before and u.GameplayStatics.get_time_seconds(world) < end:
            yield
        if pc.get_editor_property("HandUses") != before:
            break
        u.log_warning(f"LUNDEN_HANDWASH_RETRY the {key} press did not reach the use dispatcher; pressed again")
    else:
        raise RuntimeError(f"Three {key} presses never reached the use dispatcher")
    yield from seconds(world, after)


POSES = {}


def photo(world, pc, name, keep=()):
    """What the player sees: the player's own hand meshes (`keep`, on the camera manager) without the avatar's body."""
    view = one(world, "test:2653-camera")
    camera = pc.player_camera_manager
    loc, rot = camera.get_camera_location(), camera.get_camera_rotation()
    POSES[name] = {"cm": [loc.x, loc.y, loc.z], "pitch": rot.pitch, "yaw": rot.yaw, "fov": camera.get_fov_angle()}
    view.set_actor_location_and_rotation(camera.get_camera_location(), camera.get_camera_rotation(), False, True)
    comp = view.capture_component2d
    target = u.RenderingLibrary.create_render_target2d(world, 960, 600, u.TextureRenderTargetFormat.RTF_RGBA8)
    target.set_editor_property("target_gamma", 2.2)
    comp.set_editor_properties({"texture_target": target, "always_persist_rendering_state": True,
                                "capture_source": u.SceneCaptureSource.SCS_FINAL_COLOR_LDR,
                                "hidden_actors": [view, *pawn_attached(pc)], "fov_angle": camera.get_fov_angle()})
    pawn = pc.get_controlled_pawn()
    for c in pawn.get_components_by_class(u.PrimitiveComponent):
        if c not in keep:
            comp.hide_component(c)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8):
        comp.capture_scene()
    (OUT / (name + ".png")).unlink(missing_ok=True)
    export_png(u.RenderingLibrary.export_render_target, world, target, OUT, name, 960, 600)


def pawn_attached(pc):
    """The pawn's attached actors and the avatars (the own figure is owner-no-see in the game; a capture shows it)."""
    pawn = pc.get_controlled_pawn()
    avatar = u.load_class(None, "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C")
    found = list(u.GameplayStatics.get_all_actors_of_class(pawn, avatar)) if avatar else []
    return (list(pawn.get_attached_actors(True)) if pawn else []) + found


u.AutomationScheduler.set_latent_command_timeout(240)


@u.AutomationScheduler.add_latent_command
def run():
    source_world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    need(source_world, "Compose L_Lunden first")
    hand_cls, wash_cls, stats_cls = u.load_class(None, HAND), u.load_class(None, WASH), u.load_class(None, STATS)
    need(hand_cls and wash_cls and stats_cls, "Build the hand, hand washing and statistics components first")
    OUT.mkdir(parents=True, exist_ok=True)
    sky = one(source_world, "lunden:sky")
    sky.set_editor_properties({"UseClock": False, "Hour": 13, "TimeScale": 0, "Rain": 0, "Snow": 0, "Wet": 0})
    if RHI:
        capture = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(u.SceneCapture2D, u.Vector())
        capture.tags = [u.Name("test:2653-camera")]
        capture.capture_component2d.set_editor_properties({"capture_every_frame": False, "capture_on_movement": False})
    isolation = save_isolation.isolate()
    checked = []

    def check(label, condition):
        need(condition, label)
        checked.append(label)

    try:
        LEVELS.editor_request_begin_play()
        deadline = time.monotonic() + 50
        world = yield from until(UWS.get_game_world, deadline, "No PIE world")
        pawn = yield from until(lambda: u.GameplayStatics.get_player_character(world, 0), deadline, "No production pawn")
        hand, wash = pawn.get_component_by_class(hand_cls), pawn.get_component_by_class(wash_cls)
        need(hand and wash, "The production character is missing the hand or the registered hand washing component")
        yield from until(lambda: hand.get_editor_property("HomeReady"), deadline, "The hand did not initialize")
        pc = pawn.get_controller()
        stats = pc.get_component_by_class(stats_cls)
        need(stats, "The controller has no statistics component")
        if RHI:
            one(world, "lunden:sky").call_method("UpdateSky")

        def keep_parts():
            return (list(wash.get_editor_property("RubParts")) + list(hand.get_editor_property("HandParts"))
                    + list(hand.get_editor_property("HandLeftParts")) + list(hand.get_editor_property("HandExtraParts")))

        def counter(key):
            return int(dict(stats.call_method("LoadStats").get_editor_property("Counters")).get(key, 0))

        def look(pos, point):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(pos[0], pos[1], 1.4 + half + 4), False, True)
            pawn.character_movement.stop_movement_immediately()
            yield from seconds(world, .4)
            camera = pc.player_camera_manager
            pc.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), point))
            yield from seconds(world, .3)

        def aim(target, accepts, offsets=((90, 0), (0, -95), (0, 95), (60, 40), (60, -40), (-60, 40), (-60, -40), (45, 0), (0, 50), (0, -50))):
            for dx, dy in offsets:
                yield from look((target.x + dx, target.y + dy), target)
                hand.call_method("Look")
                hit = hand.get_editor_property("HitActor")
                if accepts(hit):
                    return
                u.log(f"LUNDEN_HANDWASH_DEBUG aim {dx},{dy} hit={hit.get_name() if hit else None} "
                      f"tags={[str(t) for t in hit.tags] if hit else []} dist={hand.get_editor_property('HitDistance')}")
            raise RuntimeError(f"Could not aim a normal hand ray at {target}")

        tap_row = next(row for row in MEASURE["taps"] if row["id"] == "tap_blandaren_l0_x42_z468")
        tap = one(world, "interact:" + tap_row["id"])
        yield from aim(u.Vector(*tap_row["pick"]["unreal"]), lambda hit: hit and hit.get_attach_parent_actor() == tap)
        if tap.get_editor_property("TargetOpen"):
            tap.call_method("CloseDoor")
            yield from seconds(world, .5)
        washes = counter("handwash")
        shut_before = tap.get_editor_property("TargetOpen")
        yield from press(world, pc)
        u.log(f"LUNDEN_HANDWASH_DEBUG before={shut_before} open={tap.get_editor_property('TargetOpen')} job={wash.get_editor_property('Job')} "
              f"hit={hand.get_editor_property('HitActor')} washes={wash.get_editor_property('Washes')}")
        check("normal E at a shut basin tap turns it on and washes nothing",
              tap.get_editor_property("TargetOpen") and wash.get_editor_property("Job") == 0)
        yield from press(world, pc, after=.9)
        check("normal E at the running basin tap with a free hand washes the hands and leaves the tap running",
              wash.get_editor_property("Job") == 1 and tap.get_editor_property("TargetOpen"))
        parts = list(wash.get_editor_property("RubParts"))
        check("both hands rub in the view while washing", len(parts) == 2 and all(p.is_visible() for p in parts))
        voice = wash.get_editor_property("Voice")
        check("the wash plays its sound (sfx.handwash) at the hands",
              wash.get_editor_property("Sounds") == 1 and wash.get_editor_property("WashSound")
              and (not SOUND or (voice and voice.is_playing() and voice.get_editor_property("sound") == wash.get_editor_property("WashSound"))))
        if RHI:
            photo(world, pc, "unreal-wash", keep_parts())
        check("the wash takes the web's time", wash.get_editor_property("Job") == 1)
        yield from seconds(world, WASH_S)
        u.log(f"LUNDEN_HANDWASH_DEBUG job={wash.get_editor_property('Job')} wet={wash.get_editor_property('Wet')} "
              f"handwash={counter('handwash')} before={washes} left={wash.get_editor_property('JobLeft')}")
        check("after the wash the hands are wet for the web's time and the statistics count handwash",
              wash.get_editor_property("Job") == 0 and WET_FOR - 3 < wash.get_editor_property("Wet") <= WET_FOR
              and counter("handwash") == washes + 1)
        check("the rubbing hands are hidden again", not any(p.is_visible() for p in parts))
        check("the wet look is on (src/hand.js setWet)", wash.get_editor_property("HeldWet") and wash.get_editor_property("WetShown") > .9)
        wet_before = wash.get_editor_property("Wet")
        yield from press(world, pc)
        check("just washed, normal E shuts the tap (its only row) and starts no wash",
              not tap.get_editor_property("TargetOpen") and wash.get_editor_property("Job") == 0 and counter("handwash") == washes + 1)
        check("wet hands dry by themselves", wash.get_editor_property("Wet") < wet_before)

        towel_id = sorted(i["id"] for i in M["furnishing"]["items"] if i["name"] == "towelhooks" and "_l0_" in i["id"])[0]
        towel = one(world, towel_id + "__2")
        origin, _ = towel.get_actor_bounds(False)
        def at_towel(_hit):
            return wash.call_method("AimTowel", tuple(hand.get_editor_property(f) for f in ("Eye", "Ahead", "HitDistance")))[0]
        yield from aim(origin, at_towel)
        dries = counter("handdry")
        yield from press(world, pc, after=.6)
        check("normal E on a towel with wet hands dries them against it, rubbing both hands",
              wash.get_editor_property("Job") == 2 and all(p.is_visible() for p in parts))
        voice = wash.get_editor_property("Voice")
        check("the drying plays its sound (sfx.towelRub)", wash.get_editor_property("Sounds") == 2 and wash.get_editor_property("RubSound")
              and (not SOUND or (voice and voice.is_playing() and voice.get_editor_property("sound") == wash.get_editor_property("RubSound"))))
        swinging = wash.get_editor_property("SwingActor")
        rest = wash.get_editor_property("SwingRest")
        angles = []
        for _ in range(4):
            yield from seconds(world, .08)
            angles.append(abs(wash.get_editor_property("SwingAngle")))
        check("the towel dried on swings (HandWash.addTowel)", wash.get_editor_property("Swings") == 1 and swinging
              and max(angles) > .5)
        if RHI:
            photo(world, pc, "unreal-dry", keep_parts())
        yield from seconds(world, DRY_S)
        check("dried: the hands are dry, the wet look is off and the statistics count handdry",
              wash.get_editor_property("Job") == 0 and wash.get_editor_property("Wet") == 0
              and not wash.get_editor_property("HeldWet") and counter("handdry") == dries + 1)
        yield from press(world, pc)
        check("dry hands at a towel: nothing happens", wash.get_editor_property("Job") == 0 and counter("handdry") == dries + 1)
        yield from seconds(world, 1.0)
        now = swinging.get_actor_rotation()
        check("the swing settles back at the towel's rest", wash.get_editor_property("SwingLeft") == 0
              and max(abs(now.pitch - rest.pitch), abs(now.roll - rest.roll), abs(now.yaw - rest.yaw)) < .05)

        # #2908: the kitchen towel on the oven door
        kitchen = MEASURE["handWash"]["kitchenTowel"]
        k_meshes = [one(world, m) for m in kitchen["meshes"]]
        door = one(world, "interact:" + kitchen["door"])
        def under_door(a):
            while a:
                if a == door:
                    return True
                a = a.get_attach_parent_actor()
            return False
        u.log(f"LUNDEN_HANDWASH_DEBUG kitchen {[(under_door(m), m.get_actor_bounds(False)[1].z) for m in k_meshes]}")
        check("the kitchen towel hangs on the oven door (parts of the door's node, the cloth ~42 cm long)",
              all(under_door(m) for m in k_meshes) and max(m.get_actor_bounds(False)[1].z for m in k_meshes) > 15)
        k_origin, _ = k_meshes[0].get_actor_bounds(False)
        # wet hands again: a second wash at the tap (normal E: on, wash), then the kitchen towel
        yield from aim(u.Vector(*tap_row["pick"]["unreal"]), lambda hit: hit and hit.get_attach_parent_actor() == tap)
        yield from press(world, pc)
        yield from press(world, pc, after=.9)
        yield from seconds(world, WASH_S + .3)
        check("wet again after a second wash", wash.get_editor_property("Wet") > WET_FOR - 5)
        yield from aim(k_origin, at_towel)
        if RHI:
            photo(world, pc, "unreal-kitchen-towel")
        yield from press(world, pc, after=.6)
        check("normal E on the kitchen towel with wet hands dries them and swings it",
              wash.get_editor_property("Job") == 2 and wash.get_editor_property("Swings") == 2
              and wash.get_editor_property("SwingActor") in [m.get_attach_parent_actor() for m in k_meshes])
        yield from seconds(world, DRY_S + 1.0)
        check("dried on the kitchen towel: counted as handdry", wash.get_editor_property("Wet") == 0 and counter("handdry") == dries + 2)

        # A shower is no basin tap
        shower = next(row for row in MEASURE["taps"] if row["shower"])
        check("a shower is not a hand-washing tap", shower["id"] not in list(wash.get_editor_property("TapIds")))
        report = {"engine": u.SystemLibrary.get_engine_version(), "checks": checked, "tap": tap_row["id"], "towel": towel_id, "kitchenTowel": kitchen, "poses": POSES}
        (OUT / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        u.log("LUNDEN_HANDWASH_PIE_OK " + json.dumps(report))
    finally:
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(isolation, UWS)
