"""Verify the other outdoor cats' baked days in the composed game world (#2654).

For each scene in outdoor-cats-scenes.json (shared with the web capture, tools/unreal-engine/tests/outdoor-cats-web.cjs) the
sky's hour and month are set, the cat must stand where its baked day has it with that key's clip and a live pose, and a
picture is taken from the scene's offset. A hunting scene runs the clock and must show the creep, the pounce and the look
after it in order. Rain above the limit and lying snow hide the cats; a spring month loads the spring day.
#2926: each cat's butterfly is shown exactly while its baked flight has it about, at the flight's place, and hidden in rain;
at least one scene must show one.
#2928: the scenes play variant 0 of the season's days (the sky's date picks day of the year mod `variants`); another date
loads another baked day; on a snow day a cat is out exactly in its snow windows; a social cat walks up to a visitor standing
in its seek range and notices them, walks home once they leave and is back on its day; a shy cat flees a visitor who comes
close and notices them once they stand still.
#2928: the noticing social cat within `take` becomes the ordinary cat (BP_LundenIndoorCat: its breed and coat, sitting
where it stood, outdoors, the outdoor cat hidden), is petted, taken up and put down outdoors, and once the visitor walks
past `release` it takes over again there, follows them a little, then walks home onto its day.
#2928: becoming the ordinary cat shows the found badge once and the cat counts in the hunt ("Hitta alla utekatter"); a raw
caught fish laid on the ground near a resting cat: it goes for it, eats it (the Eat clip, chews), the catch is gone and fed.
#2928: two cats of one area (src/catnuzzle.js), the second held resting 2.6 m from the first, both seen by a visitor standing
still beyond take: they walk to meet, touch noses, the hearts burst, and both walk home onto their days with a cooldown. A
resting cat with a small bird perched 2.5 m up 3 m away turns to it and chatters (bursts of clicks); the bird flying off ends it.
#2928: the hunt (outdoorcatbrain.js 'prey' / 'leap'): a calm cat in the look after its baked day's stalk (Creep, Pounce), a
squirrel of the site set on the ground 3.8 m away on a clear way: it creeps up to 1.8 m, crouches and watches for the web's
25 s, then walks home onto its day; one of the site's small birds set sitting there instead: it creeps to the web's `stop`,
crouches for `wait` s, leaps (the Pounce clip) and the bird's flock flies off; after the look it walks home with huntCool.
"""

import datetime
import os

import json
import math
from pathlib import Path
import sys
import time

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
TESTS = PROJECT.parents[1] / "tools/unreal-engine/tests"
sys.path.insert(0, str(TESTS))
import player_view  # noqa: E402
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
REAL_WEATHER = "/Game/Lunden/Generated/RealWeather/BP_LundenRealWeather.BP_LundenRealWeather_C"
COLLECTION = "/Game/Lunden/Seasons/MPC_LundenVegetation"
WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/OutdoorCats2654"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
SOCIAL_ONLY = os.environ.get("LUNDEN_OUTDOOR_CATS_ONLY") == "social"  # (#2928: only the nuzzle and chatter steps, for iterating)
PREY_ONLY = os.environ.get("LUNDEN_OUTDOOR_CATS_ONLY") == "prey"  # (#2928: only the hunt's steps)
BIRDS_ONLY = os.environ.get("LUNDEN_OUTDOOR_CATS_ONLY") == "birds"  # (#2344: only the birds a cat scares)
STATE_NAMES = {0: "route", 1: "notice", 2: "seek", 3: "flee", 4: "home", 5: "away", 6: "follow", 7: "bound", 8: "food", 9: "eat",
               10: "social", 11: "chatter", 12: "prey", 13: "leap"}  # BP_LundenOutdoorCat STATES
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(600)


def xyz(p):
    return [round(p.x, 2), round(p.y, 2), round(p.z, 2)]


def expected(day, second):
    """The pose the controller must show at `second` (the same interpolation as BP_LundenOutdoorCat AdvanceDay)."""
    times = day["times"]
    key = max(i for i, t in enumerate(times) if t <= second)
    after = min(key + 1, len(times) - 1)
    span = max(times[after] - times[key], 0.001)
    k = min(1.0, max(0.0, (second - times[key]) / span))
    cm = [a + (b - a) * k for a, b in zip(day["cm"][key], day["cm"][after], strict=True)]
    return key, cm, day["clip"][key]


def variant_date(year, month, variant, variants):
    """A day of `month` whose day of the year mod `variants` is `variant` (BP_LundenOutdoorCat UpdateWeather)."""
    for day in range(1, 29):
        if datetime.date(year, month, day).timetuple().tm_yday % variants == variant:
            return day
    raise RuntimeError("no such day")


def walk_cell(walk, x, y):
    """export-outdoor-cats.js walkGrid: the ground in (x, y)'s cell (cm), None where a cat may not walk."""
    i, j = round((x - walk["x0"]) / walk["cellCm"]), round((y - walk["y0"]) / walk["cellCm"])
    if not 0 <= i < walk["nx"] or not 0 <= j - walk["j0"][i] < walk["len"][i]:
        return None
    v = walk["cm"][walk["start"][i] + j - walk["j0"][i]]
    return None if v == walk.get("blocked", -1000000) else v


def clear_way(walk, a, b, max_step):
    """outdoorcats.js clearWay on the walk grid (BP_LundenOutdoorCat Clear)."""
    n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / walk["cellCm"]))
    z = walk_cell(walk, *a)
    for k in range(1, n + 1):
        g = walk_cell(walk, a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
        if g is None or z is None or abs(g - z) > max_step:
            return False
        z = g
    return True


def resting(day, clip_names, at_least, after=0):
    """The first stretch after `after` s where the cat sits still (Look or Wash) for `at_least` s: (start, end, cm)."""
    for i in range(len(day["times"]) - 1):
        t0, t1 = day["times"][i], day["times"][i + 1]
        if t0 >= after and clip_names[day["clip"][i]] in ("Look", "Wash") and t1 - t0 >= at_least and day["cm"][i] == day["cm"][i + 1]:
            return t0, t1, day["cm"][i]
    raise RuntimeError("No long enough rest in the baked day")


def flight_at(chases, flight, second):
    """(shown, cm) of the butterfly at `second`: export-outdoor-cats.js flightAt in Unreal cm (BP_LundenOutdoorCat
    AdvanceButterfly)."""
    about = [c for c in chases if c["start"] <= second <= c["end"]]
    if not about:
        return False, None
    c = about[-1]
    t = min(max(second, c["t0"]), c["t1"]) - c["t0"]
    x = c["centre"][0] + c["amp"][0] * math.sin(c["rate"][0] * t)
    y = c["centre"][1] + c["amp"][1] * math.sin(c["rate"][1] * t)
    z = c["centre"][2] + 100 * (flight["base"] + flight["lift"] * math.sin(t * flight["rate"] + c["rate"][2])
                                + flight["wobble"] * math.sin(t * flight["wobbleRate"]) + flight["riseIn"] * max(0, c["t0"] - second)
                                + flight["riseOut"] * max(0, second - c["t1"]))
    return True, [x, y, z]


@u.AutomationScheduler.add_latent_command
def outdoor_cats():
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["outdoorCats"]
    scenes = json.loads((TESTS / "outdoor-cats-scenes.json").read_text(encoding="utf-8"))
    cats = {cat["name"]: cat for cat in spec["cats"]}
    clip_names = spec["clipNames"]
    result = {"engine": u.SystemLibrary.get_engine_version(), "cats": len(cats), "scenes": {}}
    start_world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not start_world:
        raise RuntimeError("The composed world is required")
    authored_sky, = u.GameplayStatics.get_all_actors_of_class(start_world, u.load_class(None, SKY))
    authored_sky.set_editor_properties({"UseClock": False, "Hour": 12.0, "Month": 7, "Day": 15, "TimeScale": 0.0,
                                       "Rain": 0.0, "Snow": 0.0, "Wet": 0.0})
    saved = save_isolation.isolate()
    until = time.monotonic() + 540

    def wait():
        if time.monotonic() > until:
            raise RuntimeError("Timed out in the outdoor cat game test")
        yield

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and len([a for a in u.GameplayStatics.get_all_actors_of_class(game, u.SkeletalMeshActor)
                             if any(str(t).startswith("outdoor-cat:") for t in a.tags)]) >= len(cats):
                break
            yield from wait()
        sky, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, SKY))
        control = pawn.get_controller()

        def one(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            if len(found) != 1:
                raise RuntimeError(f"Expected one actor tagged {tag}, found {len(found)}")
            return found[0]

        actors = {name: (one(f"outdoor-cat:{name}"), one(f"outdoor-cat-day:{name}")) for name in cats}
        # #2344: Kanel is one of them (its butterflies and nuzzles), and the one actor Djurboken and the world clock find
        if "Kanel" not in cats or one("courtyard-cat:Kanel") != actors["Kanel"][0] \
                or u.GameplayStatics.get_all_actors_with_tag(game, "cat-patrol:Kanel"):
            raise RuntimeError("Kanel must be an outdoor cat, with no patrol of its own left")
        for _, day in actors.values():  # (#2928: the baked days first, with no visitor layer)
            day.set_editor_property("React", False)
        year, variants = sky.get_editor_property("Year"), spec["variants"]
        flies = {name: one(f"outdoor-cat-butterfly:{name}") for name in cats}  # #2926
        for name, fly in flies.items():
            mesh = fly.static_mesh_component.static_mesh
            flat = lambda text: "".join(ch for ch in text.lower() if ch.isalnum())
            if not mesh or not flat(mesh.get_name()).endswith(flat(cats[name]["butterfly"]["node"])):
                raise RuntimeError(f"{name}'s butterfly must be the exported {cats[name]['butterfly']['node']}")
        # (the coat is read from the figure's slots: let the start's fade in end first, it swaps them for the dithered fade)
        end = u.GameplayStatics.get_time_seconds(game) + 4
        while u.GameplayStatics.get_time_seconds(game) < end and any(d.get_editor_property("FadeOn") for _, d in actors.values()):
            yield from wait()
        for name, (cat, day) in actors.items():
            if not (cat.actor_has_tag(f"cat-breed:{cats[name]['breed']}") and cat.actor_has_tag(f"cat-coat:{cats[name]['coat']}")):
                raise RuntimeError(f"{name} must keep its catalogue breed and coat")
            figure = cat.skeletal_mesh_component
            # (#2928: while it fades in at the start its own coat waits in FadeKept, the slots wearing the dithered fade)
            coat = list(day.get_editor_property("FadeKept")) if day.get_editor_property("FadeOn") else \
                [figure.get_material(i) for i in range(figure.get_num_materials())]
            if not coat or not all(m.get_base_material().get_name() == "M_OutdoorCatCoat" for m in coat):
                raise RuntimeError(f"{name}'s mesh must draw the exported coat colours")
            if len(day.get_editor_property("Clips")) != len(clip_names):
                raise RuntimeError(f"{name} lacks some of its activity clips")

        def game_time():
            return u.GameplayStatics.get_time_seconds(game)

        def frames(seconds):
            end = game_time() + seconds
            while game_time() < end:
                yield from wait()

        def set_clock(month, second, scale=0.0, variant=0):
            sky.set_editor_properties({"Month": month, "Day": variant_date(year, month, variant, variants), "Hour": second / 3600.0,
                                       "TimeScale": scale, "Rain": 0.0})

        def pose(cat):
            figure = cat.skeletal_mesh_component
            names = [str(n) for n in figure.get_all_socket_names()][:40]
            here = cat.get_actor_location()
            return [figure.get_socket_location(n) - here for n in names]

        def place(x, y, z):
            half = pawn.capsule_component.get_scaled_capsule_half_height()
            pawn.set_actor_location(u.Vector(x, y, z + half + 30), False, True)
            pawn.character_movement.stop_movement_immediately()

        def photograph(name, cat, offset_m, aim_cm=15, move=True):
            target = cat.get_actor_location()
            if move:
                feet = target + u.Vector(offset_m[0] * 100, offset_m[1] * 100, 0)
                place(feet.x, feet.y, target.z)
                yield from frames(0.5)
            camera = control.player_camera_manager
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(camera.get_camera_location(), target + u.Vector(0, 0, aim_cm)))
            yield from frames(0.3)
            if not RHI:
                return None
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected_shot = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait()
            view = camera.get_camera_rotation()
            size = viewport_capture.verify(path, expected_shot)
            return {"size": size, "eyeCm": xyz(camera.get_camera_location()), "yaw": view.yaw, "pitch": view.pitch,
                    "horizontalFov": player_view.horizontal_fov(camera, *size[:2]), "catCm": xyz(cat.get_actor_location())}

        def visit(name, distance_m, at_least=120, lead=20):
            """A rest of `name` with a clear spot `distance_m` from it: (start second, rest cm, spot cm)."""
            walk = cats[name]["walk"]
            after = 6 * 3600
            for _ in range(400):
                t0, t1, at = resting(cats[name]["days"]["summer"][0], clip_names, at_least, after)
                for k in range(16):
                    a = k * math.pi / 8
                    spot = (at[0] + distance_m * 100 * math.cos(a), at[1] + distance_m * 100 * math.sin(a))
                    ground_cm = walk_cell(walk, *spot)
                    if ground_cm is not None and walk_cell(walk, at[0], at[1]) is not None and abs(walk_cell(walk, at[0], at[1]) - at[2]) < 10 \
                            and clear_way(walk, at[:2], spot, vis["maxStepCm"]):
                        return t0 + lead, at, (spot[0], spot[1], ground_cm)
                after = t1
            raise RuntimeError(f"No rest of {name} with a clear spot {distance_m} m away")

        def watch(day, seconds, until=None):
            seen, end = [], game_time() + seconds
            while game_time() < end:
                st = state_names[day.get_editor_property("State")]
                if not seen or seen[-1] != st:
                    seen.append(st)
                if until and until(st):
                    break
                yield from frames(0.05)
            return seen

        def flat(a, b):
            return math.hypot(a.x - b.x, a.y - b.y)

        def leave(day, **extra):
            """A step's end: the cat back on its day without the visitor layer. A cat that became the ordinary cat meanwhile
            (a visitor within take while it walked home) gives it back first: with React off nothing else would (#2928: the
            grey ordinary Findus left sitting by the fish step)."""
            if STATE_NAMES[day.get_editor_property("State")] == "bound":
                u.log("LUNDEN_OUTDOOR_CATS_RELEASED " + day.get_editor_property("CatName"))
                one("indoor-cat").call_method("Release")
            day.set_editor_properties({"React": False, "State": 0, **extra})

        def social_steps():
            """#2928: the nuzzle and the chatter (see the module docstring). Returns the result row."""
            row = {}
            vis = spec["visitor"]
            lead_name, peer_name = next((a["name"], b["name"]) for i, a in enumerate(spec["cats"]) for b in spec["cats"][i + 1:]
                                        if a["area"] == b["area"])
            if {lead_name, peer_name} != {"Sotis", "Kanel"}:  # (#2344: Kanel greets Sotis, as on the web)
                raise RuntimeError(f"The courtyard's nuzzling pair must be Sotis and Kanel, not {lead_name} and {peer_name}")
            lead_cat, lead_day = actors[lead_name]
            peer_cat, peer_day = actors[peer_name]
            lw, pw = cats[lead_name]["walk"], cats[peer_name]["walk"]
            day0 = cats[lead_name]["days"]["summer"][0]

            def pick():
                after = 6 * 3600
                for _ in range(400):
                    t0, t1, at = resting(day0, clip_names, 60, after)
                    for k in range(16):
                        a = k * math.pi / 8
                        spot = (at[0] + 260 * math.cos(a), at[1] + 260 * math.sin(a))
                        gl, gp = walk_cell(lw, *spot), walk_cell(pw, *spot)
                        if gl is None or gp is None or abs(gl - gp) > 10 or walk_cell(lw, at[0], at[1]) is None \
                                or walk_cell(pw, at[0], at[1]) is None or not clear_way(lw, at[:2], spot, vis["maxStepCm"]) \
                                or not clear_way(pw, spot, at[:2], vis["maxStepCm"]):
                            continue
                        mid = ((at[0] + spot[0]) / 2, (at[1] + spot[1]) / 2)
                        for side in (1, -1):
                            for r in (630, 600, 660):
                                eye = (mid[0] - side * r * math.sin(a), mid[1] + side * r * math.cos(a))
                                ge = walk_cell(lw, *eye)
                                if ge is not None:
                                    return t0 + 3, at, (spot[0], spot[1], gp), (eye[0], eye[1], ge), a
                    after = t1
                raise RuntimeError(f"No rest of {lead_name} with a clear spot for {peer_name} beside it")

            second, at, spot, eye, a = pick()
            set_clock(7, second)
            yield from frames(1.3)
            look = clip_names.index("Look")
            yaw = math.degrees(math.atan2(at[1] - spot[1], at[0] - spot[0]))
            peer_day.set_editor_properties({"Times": [0.0, 86400.0], "Positions": [u.Vector(*spot), u.Vector(*spot)],
                                            "Rotations": [u.Rotator(roll=0.0, pitch=0.0, yaw=yaw)] * 2, "ClipIds": [look, look],
                                            "State": 0})
            place(*eye)
            mid = u.Vector((at[0] + spot[0]) / 2, (at[1] + spot[1]) / 2, (at[2] + spot[2]) / 2)
            yield from frames(1.0)
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(control.player_camera_manager.get_camera_location(),
                                                                             mid + u.Vector(0, 0, 15)))
            yield from frames(4.5)  # (the visitor has stood still: a shy cat calms)
            for d in (lead_day, peer_day):
                d.set_editor_properties({"NzCoolUntil": 0.0, "NzScanT": 0.0, "Nuzzles": 0, "React": True})
            lead_day.set_editor_property("NzChance", 2.0)  # (the web's chance x (0.6 + 0.4 social), here certain: 1.0 left it ~0.68)
            states = {lead_name: [], peer_name: []}
            names = STATE_NAMES

            def note():
                for n, d in ((lead_name, lead_day), (peer_name, peer_day)):
                    st = names[d.get_editor_property("State")]
                    if not states[n] or states[n][-1] != st:
                        states[n].append(st)

            end = game_time() + 8
            while game_time() < end and lead_day.get_editor_property("State") != 10:
                note()
                yield from frames(0.05)
            note()
            if states[lead_name][-1] != "social" or states[peer_name][-1] != "social":
                diag = {n: {k: (xyz(v) if isinstance(v, u.Vector) else v) for k, v in
                            ((k, d.get_editor_property(k)) for k in ("NzOk", "SeenNow", "Alpha", "Out", "SchedClip", "NzScanT", "Here",
                                                                      "Eye", "NzD", "ClearOk", "State", "NzCoolUntil", "Dist", "React", "NzGoal", "NzU", "NzRa"))}
                        for n, d in ((lead_name, lead_day), (peer_name, peer_day))}
                diag["noses"] = [xyz(c.skeletal_mesh_component.get_socket_location(d.get_editor_property("NoseBone")))
                                 for c, d in ((lead_cat, lead_day), (peer_cat, peer_day))]
                diag["at"], diag["spot"], diag["eye"] = at, spot, eye
                raise RuntimeError(f"{lead_name} and {peer_name} resting near each other in view must start a nuzzle: {states} {diag}")
            start = {n: c.get_actor_location() for n, c in ((lead_name, lead_cat), (peer_name, peer_cat))}
            end = game_time() + 25
            while game_time() < end and lead_day.get_editor_property("Nuzzles") < 1:
                note()
                yield from frames(0.05)
            note()

            def nose_of(cat, day):
                return cat.skeletal_mesh_component.get_socket_location(day.get_editor_property("NoseBone"))

            gap = (nose_of(lead_cat, lead_day) - nose_of(peer_cat, peer_day)).length()
            hearts = lead_day.get_editor_property("NzHearts")
            walked = {n: round(flat(start[n], c.get_actor_location())) for n, c in ((lead_name, lead_cat), (peer_name, peer_cat))}
            if lead_day.get_editor_property("Nuzzles") != 1 or gap > 8 or not hearts or not hearts.get_editor_property("HeartsLive") \
                    or abs(hearts.get_editor_property("HeartScale") - lead_day.get_editor_property("NzHeartScale")) > 1e-3 \
                    or peer_day.get_editor_property("ActiveClip") != clip_names.index("Nuzzle") or min(walked.values()) < 20:
                raise RuntimeError(f"The pair must meet nose to nose (within 8 cm) with the Nuzzle clip and the hearts: {states}, nose gap "
                                   f"{gap:.1f} cm, walked {walked}, hearts {bool(hearts)}")
            shot = None
            if RHI:
                RESULTS.mkdir(parents=True, exist_ok=True)
                path = RESULTS / "nuzzle-kanel-sotis.png"
                path.unlink(missing_ok=True)
                expected_shot = viewport_capture.request(game, path, control)
                while not path.is_file() or path.stat().st_size < 32:
                    yield from wait()
                shot = {"size": viewport_capture.verify(path, expected_shot), "eyeCm": xyz(control.player_camera_manager.get_camera_location()),
                        "midCm": xyz(mid)}
            near = [{"label": a.get_actor_label(), "tags": [str(t) for t in a.tags][:3], "cm": xyz(a.get_actor_location())}
                    for a in u.GameplayStatics.get_all_actors_of_class(game, u.SkeletalMeshActor)
                    if not a.get_editor_property("hidden") and flat(a.get_actor_location(), mid) < 600 and a not in (lead_cat, peer_cat)]
            if any(t.startswith("indoor-cat-model:") for a in near for t in a["tags"]):
                raise RuntimeError(f"An ordinary cat an earlier step adopted must not be left sitting by the nuzzle: {near}")
            row["nuzzle"] = {"cats": [lead_name, peer_name], "second": second, "noseGapCm": round(gap, 2), "near": near,
                             "noseGapAtBurstCm": round(lead_day.get_editor_property("NzNoseGap"), 2), "walkedCm": walked,
                             "heartScale": hearts.get_editor_property("HeartScale"), "shot": shot}
            end = game_time() + 40
            while game_time() < end and not all(s_[-1] == "route" and "home" in s_ for s_ in states.values()):
                note()
                yield from frames(0.05)
            note()
            yield from frames(0.3)
            _, cm, _ = expected(day0, sky.get_editor_property("Hour") * 3600.0)
            miss_lead = max(abs(p_ - q_) for p_, q_ in zip(xyz(lead_cat.get_actor_location()), cm, strict=True))
            miss_peer = max(abs(p_ - q_) for p_, q_ in zip(xyz(peer_cat.get_actor_location()), spot, strict=True))
            now_ = game_time()
            cool = [d.get_editor_property("NzCoolUntil") - now_ for d in (lead_day, peer_day)]
            if not all(s_[-1] == "route" and "home" in s_ for s_ in states.values()) or miss_lead > 5 or miss_peer > 5 or min(cool) < 100:
                raise RuntimeError(f"After the nuzzle both must walk home onto their days with the cooldown: {states}, "
                                   f"{miss_lead:.1f} / {miss_peer:.1f} cm off, cooldown {cool}")
            row["nuzzle"].update({"states": states, "homeMissCm": [round(miss_lead, 2), round(miss_peer, 2)],
                                  "cooldownLeft": [round(c_) for c_ in cool]})
            for d in (lead_day, peer_day):
                leave(d)
            peer_day.set_editor_property("DayLoaded", False)  # (UpdateWeather loads its own day again)
            lead_day.set_editor_property("NzChance", 0.65)
            # chatter: a calm cat resting; a small bird perched 2.5 m up, 3 m from it; the visitor 7 m off, looking at both
            name = min((c for c in cats.values() if c["shy"] <= 0.5), key=lambda c: c["social"] + (0 if c["area"] != cats[lead_name]["area"] else 9))["name"]
            cat, day = actors[name]
            second, at, perch = visit(name, 3.0, 60, 3)
            set_clock(7, second)
            yield from frames(1.3)
            walk = cats[name]["walk"]
            stand = next(((x, y, walk_cell(walk, x, y)) for k in range(32) for x, y in
                          [(at[0] + 700 * math.cos(k * math.pi / 16), at[1] + 700 * math.sin(k * math.pi / 16))]
                          if walk_cell(walk, x, y) is not None), None)
            if not stand:
                raise RuntimeError(f"No place 7 m from {name}")
            place(*stand)
            bird_at = u.Vector(perch[0], perch[1], at[2] + 250)
            # (one of the site's small birds, its loop paused, set on a perch: small_birds.py BP_LundenSmallBird)
            existing = u.GameplayStatics.get_all_actors_with_tag(game, "small-birds:bird")
            if not existing:
                raise RuntimeError("The site's small birds (small-birds:bird) are needed for the chatter step")
            bird = existing[0]
            mark = next(str(t) for t in bird.tags if str(t).startswith("small-bird:"))
            loop = one("small-bird-loop:" + mark.split(":", 1)[1])
            loop.set_actor_tick_enabled(False)
            kept = (bird.get_actor_location(), bird.get_editor_property("hidden"))
            bird.set_actor_location(bird_at, False, True)
            bird.set_actor_hidden_in_game(False)
            mesh = bird.static_mesh_component.static_mesh
            yield from frames(0.5)
            control.set_control_rotation(u.MathLibrary.find_look_at_rotation(control.player_camera_manager.get_camera_location(),
                                                                             (cat.get_actor_location() + bird_at) * 0.5))
            day.set_editor_properties({"ChatWant": True, "ChatCool": 0.0, "BirdsT": 0.0, "Chatters": 0, "React": True})
            seen = yield from watch(day, 6, lambda st: st == "chatter")
            if seen[-1] != "chatter" or day.get_editor_property("ChatBird") != bird:
                raise RuntimeError(f"{name} must chatter at a bird perched above it: {seen}, clip {day.get_editor_property('SchedClip')}")
            yield from frames(3.0)
            here = cat.get_actor_location()
            want = -math.degrees(math.atan2(bird_at.x - here.x, bird_at.y - here.y))
            off = abs((cat.get_actor_rotation().yaw - want + 180) % 360 - 180)
            chatters = day.get_editor_property("Chatters")
            if off > 15 or chatters < 2 or day.get_editor_property("ActiveClip") != clip_names.index("Chatter") \
                    or names[day.get_editor_property("State")] != "chatter":
                raise RuntimeError(f"{name} must stand low, turned to the bird, and chatter in bursts: {off:.0f} deg off, {chatters} bursts")
            shot = yield from photograph("chatter", cat, None, move=False)
            bird.set_actor_location(bird_at + u.Vector(400, 0, 300), False, True)  # (it flies off)
            seen += yield from watch(day, 30, lambda st: st == "route")
            if "home" not in seen or seen[-1] != "route" or day.get_editor_property("ChatCool") < 20:
                raise RuntimeError(f"{name} must stop chattering once the bird flies, then walk back onto its day: {seen}")
            row["chatter"] = {"cat": name, "second": second, "states": seen, "yawOffDeg": round(off, 1), "bursts": chatters,
                              "birdMesh": mesh.get_name(), "shot": shot}
            bird.set_actor_location(kept[0], False, True)
            bird.set_actor_hidden_in_game(kept[1])
            loop.set_actor_tick_enabled(True)
            leave(day)
            return row

        def prey_steps():
            """#2928: the hunt on a squirrel, then on a small bird (see the module docstring). Returns the result row."""
            row = {}
            vis = spec["visitor"]
            pounce, look = clip_names.index("Pounce"), clip_names.index("Look")

            def stalk(name):
                """The look after a baked stalk (a Pounce key, then 40 s or more of Look on the spot, on the cat's grid), a spot
                3.8 m off on a clear way for the prey and a place 8 m off for the visitor: (pounce s, look s, at, spot, eye)."""
                d0, walk = cats[name]["days"]["summer"][0], cats[name]["walk"]
                T, C, P = d0["times"], d0["clip"], d0["cm"]
                for i in range(len(T) - 1):
                    if not 7 * 3600 <= T[i] <= 18 * 3600 or C[i] != pounce or (i and C[i - 1] == pounce):  # (daylight: birds about)
                        continue
                    j = i
                    while j < len(T) - 1 and C[j] == pounce:
                        j += 1
                    if j >= len(T) - 1 or C[j] != look or T[j + 1] - T[j] < 40 or P[j] != P[j + 1]:
                        continue
                    at = P[j]
                    g0 = walk_cell(walk, at[0], at[1])
                    if g0 is None or abs(g0 - at[2]) > 10:
                        continue
                    for k in range(16):
                        a = k * math.pi / 8
                        spot = (at[0] + 380 * math.cos(a), at[1] + 380 * math.sin(a))
                        gs = walk_cell(walk, *spot)
                        if gs is None or not clear_way(walk, at[:2], spot, vis["maxStepCm"]):
                            continue
                        for m in range(32):
                            b = m * math.pi / 16
                            eye = (at[0] + 800 * math.cos(b), at[1] + 800 * math.sin(b))
                            ge = walk_cell(walk, *eye)
                            if ge is not None and math.hypot(eye[0] - spot[0], eye[1] - spot[1]) > 700:
                                return T[i], T[j], at, (spot[0], spot[1], gs), (eye[0], eye[1], ge)
                return None

            name, found = next((c["name"], f) for c in sorted(cats.values(), key=lambda c: c["social"])
                               if c["shy"] <= 0.5 and (f := stalk(c["name"])))
            t_pounce, t_look, at, spot, eye = found
            cat, day = actors[name]
            place(*eye)
            set_clock(7, t_pounce + 0.2)
            yield from frames(1.3)
            day.set_editor_properties({"React": True, "PreyCool": 999.0, "Hunts": 0, "Leaps": 0, "PreyFlushes": 0, "State": 0})
            yield from frames(0.5)
            stalking = day.get_editor_property("Stalking")
            set_clock(7, t_look + 3)
            yield from frames(1.0)
            if not stalking or not day.get_editor_property("Stalking") or STATE_NAMES[day.get_editor_property("State")] != "route" \
                    or day.get_editor_property("ActiveClip") != look:
                raise RuntimeError(f"{name}'s baked stalk must count as stalking through the look after it: {stalking}, "
                                   f"{day.get_editor_property('Stalking')}, {STATE_NAMES[day.get_editor_property('State')]}")
            here = cat.get_actor_location()
            toward = math.degrees(math.atan2(here.y - spot[1], here.x - spot[0]))

            def look_at(p):
                control.set_control_rotation(u.MathLibrary.find_look_at_rotation(control.player_camera_manager.get_camera_location(), p))

            def shot(file):
                if not RHI:
                    return None
                RESULTS.mkdir(parents=True, exist_ok=True)
                path = RESULTS / (file + ".png")
                path.unlink(missing_ok=True)
                expected_shot = viewport_capture.request(game, path, control)
                while not path.is_file() or path.stat().st_size < 32:
                    yield from wait()
                return {"size": viewport_capture.verify(path, expected_shot), "eyeCm": xyz(control.player_camera_manager.get_camera_location())}

            # a squirrel of the site, its day paused, on the ground at the spot
            squirrel = sorted(u.GameplayStatics.get_all_actors_with_tag(game, "lunden:squirrel"), key=lambda a: a.get_actor_label())[0]
            sq_name = next(str(t) for t in squirrel.tags if str(t).startswith("squirrel:")).split(":", 1)[1]
            sq_day = one("squirrel-day:" + sq_name)
            kept = (squirrel.get_actor_location(), squirrel.get_actor_rotation(), squirrel.get_editor_property("hidden"))
            sq_day.set_actor_tick_enabled(False)
            sq_at = u.Vector(spot[0], spot[1], spot[2] + 3)
            squirrel.set_actor_location_and_rotation(sq_at, u.Rotator(roll=0.0, pitch=0.0, yaw=toward + 90), False, True)
            squirrel.set_actor_hidden_in_game(False)
            look_at((here + sq_at) * 0.5)
            yield from frames(0.3)
            day.set_editor_property("PreyCool", 0.0)
            began = game_time()
            seen = yield from watch(day, 3, lambda st: st == "prey")
            if seen[-1] != "prey" or day.get_editor_property("PreyActor") != squirrel or day.get_editor_property("PreyKind") != 0:
                raise RuntimeError(f"{name} stalking must go for a squirrel on the ground 3.8 m off: {seen}, "
                                   f"{day.get_editor_property('PreyActor')}")
            began, clips, gap = game_time(), [], None
            end = began + 20
            while game_time() < end:
                c = clip_names[day.get_editor_property("ActiveClip")]
                if not clips or clips[-1] != c:
                    clips.append(c)
                gap = flat(cat.get_actor_location(), squirrel.get_actor_location())
                if c == "Crouch" and gap < 200 and not day.get_editor_property("Walking"):
                    break
                yield from frames(0.05)
            yield from frames(0.5)
            gap = flat(cat.get_actor_location(), squirrel.get_actor_location())
            rate = cat.skeletal_mesh_component.get_play_rate()
            if clips[-2:] != ["Creep", "Crouch"] or "Pounce" in clips or day.get_editor_property("Walking") or rate != 1.0 or abs(gap - 180) > 15 \
                    or STATE_NAMES[day.get_editor_property("State")] != "prey":
                raise RuntimeError(f"{name} must creep up to 1.8 m of the squirrel and crouch there (the Crouch clip): {clips}, "
                                   f"{gap:.0f} cm, rate {rate}")
            crept = round(game_time() - began, 2)
            # the picture: from the side, both in view
            mid = (cat.get_actor_location() + squirrel.get_actor_location()) * 0.5
            side = math.radians(toward + 90)
            stand = (mid.x + 260 * math.cos(side), mid.y + 260 * math.sin(side))
            ground_cm = walk_cell(cats[name]["walk"], *stand)
            place(stand[0], stand[1], ground_cm if ground_cm is not None else mid.z)
            yield from frames(0.4)
            look_at(mid + u.Vector(0, 0, 10))
            yield from frames(0.4)
            picture = yield from shot("prey-squirrel")
            place(*eye)
            seen += yield from watch(day, 30, lambda st: st == "home")
            watched = round(game_time() - began, 1)
            squirrel.set_actor_location_and_rotation(kept[0], kept[1], False, True)  # (back to its day: no new hunt)
            squirrel.set_actor_hidden_in_game(kept[2])
            sq_day.set_actor_tick_enabled(True)
            seen += yield from watch(day, 20, lambda st: st == "route")
            yield from frames(0.3)
            _, cm, _ = expected(cats[name]["days"]["summer"][0], sky.get_editor_property("Hour") * 3600.0)
            miss = max(abs(p_ - q_) for p_, q_ in zip(xyz(cat.get_actor_location()), cm, strict=True))
            if "home" not in seen or seen[-1] != "route" or not 24 <= watched <= 27 or miss > 5:
                raise RuntimeError(f"{name} must watch the squirrel for the web's 25 s, then walk home onto its day: {seen}, "
                                   f"{watched} s, {miss:.1f} cm off")
            row["squirrel"] = {"cat": name, "second": t_look + 3, "squirrel": sq_name, "states": seen, "clips": clips, "creptS": crept,
                               "watchGapCm": round(gap, 1), "watchedS": watched, "homeMissCm": round(miss, 2), "shot": picture}
            # a small bird of the site, its flock's loop set to sit at the spot (small_birds.py BP_LundenBirdFlock / BP_LundenSmallBird)
            day.set_editor_property("PreyCool", 999.0)
            loop = sorted(u.GameplayStatics.get_all_actors_with_tag(game, "small-birds:loop"), key=lambda a: a.get_actor_label())[0]
            bird, flock = loop.get_editor_property("Bird"), loop.get_editor_property("Flock")
            loop_keys, flock_keys = ("Times", "Positions", "Rotations", "Flaps", "Folds", "BlendStart", "SeenFlushes"), \
                ("Times", "Untils", "Centres", "Reaches", "Ups", "LoopLength", "Offset", "Home", "Reach", "CalmUntil")
            kept_loop = {k: loop.get_editor_property(k) for k in loop_keys}
            kept_flock = {k: flock.get_editor_property(k) for k in flock_keys}
            now_s = sky.get_editor_property("Hour") * 3600.0
            until = now_s + 900.0
            b_at = u.Vector(spot[0], spot[1], spot[2] + 2)
            away = u.Vector(spot[0] - 300 * math.cos(math.radians(toward)), spot[1] - 300 * math.sin(math.radians(toward)), spot[2] + 450)
            turn = u.Rotator(roll=0.0, pitch=0.0, yaw=toward + 90)
            flock.set_editor_properties({"Times": [0.0], "Untils": [until], "Centres": [b_at], "Reaches": [60.0], "Ups": [100.0],
                                         "LoopLength": 86400.0, "Offset": 0.0, "Home": b_at, "Reach": 5000.0, "CalmUntil": 0.0})
            loop.set_editor_properties({"Times": [0.0, until, until + 4.0], "Positions": [b_at, b_at, away], "Rotations": [turn] * 3,
                                        "Flaps": [0.0, 0.0, 1.0], "Folds": [1.0, 1.0, 0.0], "BlendStart": -100.0,
                                        "SeenFlushes": flock.get_editor_property("Flushes")})
            flushes = flock.get_editor_property("Flushes")
            yield from frames(0.5)
            here = cat.get_actor_location()
            if flat(bird.get_actor_location(), b_at) > 5 or not loop.get_editor_property("Visible"):
                diag = {k: str(o.get_editor_property(k)) for o, ks in ((flock, ("Shown", "Updates", "Clock", "Key", "Offset", "CalmUntil")),
                                                                      (loop, ("Visible", "Updates", "Clock", "Key"))) for k in ks}
                raise RuntimeError(f"The small bird must sit at the spot: {xyz(bird.get_actor_location())} vs {xyz(b_at)}, {diag}, "
                                   f"hour {sky.get_editor_property('Hour'):.3f}, tick {loop.is_actor_tick_enabled()} {flock.is_actor_tick_enabled()}")
            look_at((here + b_at) * 0.5)
            day.set_editor_properties({"PreyCool": 0.0, "PreyFlushes": 0})
            seen = yield from watch(day, 3, lambda st: st == "prey")
            if seen[-1] != "prey" or day.get_editor_property("PreyActor") != bird or day.get_editor_property("PreyKind") != 1:
                raise RuntimeError(f"{name} stalking must go for a small bird sitting on the ground: {seen}, {day.get_editor_property('PreyActor')}")
            began, clips, crouched, gap = game_time(), [], None, None
            end = began + 20
            while game_time() < end and STATE_NAMES[day.get_editor_property("State")] == "prey":
                c = clip_names[day.get_editor_property("ActiveClip")]
                if not clips or clips[-1] != c:
                    clips.append(c)
                if c == "Crouch" and crouched is None:
                    crouched = game_time()
                gap = flat(cat.get_actor_location(), b_at)
                yield from frames(0.02)
            leapt = game_time()
            seen.append(STATE_NAMES[day.get_editor_property("State")])
            stop = day.get_editor_property("PreyStopCm")
            start = day.get_editor_property("LeapFrom")
            if seen[-1] != "leap" or clips[-2:] != ["Creep", "Crouch"] or "Pounce" in clips or crouched is None or not stop - 10 <= gap <= stop + 15 \
                    or day.get_editor_property("PreyWait") < day.get_editor_property("PreyWaitSecs") \
                    or not 0.25 <= leapt - crouched <= day.get_editor_property("PreyWaitSecs") + 0.3:  # (the wait starts 12 cm out)
                raise RuntimeError(f"{name} must creep to {stop:.0f} cm of the bird, crouch for `wait` s and leap: {seen}, {clips}, "
                                   f"{gap:.0f} cm, crouched {None if crouched is None else round(leapt - crouched, 2)} s")
            leap_clip = clip_names[day.get_editor_property("ActiveClip")]
            sky.set_editor_property("TimeScale", 1.0)  # (the flock's flight runs on the sky's clock)
            yield from frames(1.6)
            jump = flat(cat.get_actor_location(), start)
            want = min(day.get_editor_property("LeapLenCm"), 0.85 * flat(start, b_at))
            rose = bird.get_actor_location().z - b_at.z
            after_clip = clip_names[day.get_editor_property("ActiveClip")]  # (#3097: 0.9 s after it landed: the head up after the bird)
            if day.get_editor_property("PreyFlushes") != 1 or flock.get_editor_property("Flushes") != flushes + 1 or rose < 50 \
                    or abs(jump - want) > 10 or day.get_editor_property("Leaps") < 1 \
                    or (leap_clip, after_clip) != ("Pounce", "LookUp"):
                raise RuntimeError(f"{name}'s leap must land {want:.0f} cm on and the bird's flock fly off: leapt {jump:.0f} cm, "
                                   f"the bird {rose:.0f} cm up, flushes {day.get_editor_property('PreyFlushes')}, clips {leap_clip}, {after_clip}")
            seen += yield from watch(day, 20, lambda st: st == "route")
            cool = day.get_editor_property("PreyCool")
            sky.set_editor_property("TimeScale", 0.0)
            yield from frames(0.3)
            _, cm, _ = expected(cats[name]["days"]["summer"][0], sky.get_editor_property("Hour") * 3600.0)
            miss = max(abs(p_ - q_) for p_, q_ in zip(xyz(cat.get_actor_location()), cm, strict=True))
            if "home" not in seen or seen[-1] != "route" or cool < day.get_editor_property("PreyCoolSecs") - 15 or miss > 5:
                raise RuntimeError(f"After the leap {name} must look, then walk home onto its day with huntCool: {seen}, "
                                   f"cool {cool:.1f}, {miss:.1f} cm off")
            row["bird"] = {"cat": name, "bird": bird.get_actor_label(), "states": seen, "clips": clips, "gapAtLeapCm": round(gap, 1),
                           "crouchedS": round(leapt - crouched, 2), "waitedS": round(day.get_editor_property("PreyWait"), 2), "leapClip": leap_clip, "leapCm": round(jump, 1), "leapWantCm": round(want, 1),
                           "birdRoseCm": round(rose), "coolLeft": round(cool, 1), "homeMissCm": round(miss, 2)}
            loop.set_editor_properties(kept_loop)
            flock.set_editor_properties(kept_flock)
            leave(day, PreyCool=0.0)
            return row

        def bird_threat_steps():
            """#2344 (main.js birdThreats): a cat that is out scares the birds, not only the one it leaps at. A sparrow flock's loop
            is set to sit beside a resting cat, the visitor out of its reach: 4.5 m off it stays (a resting cat comes 0.6 x the
            flush distance near: 3.9 m), 3 m off it flies up."""
            for name in cats:
                try:
                    second, _, _ = visit(name, 8, 200)
                    break
                except Exception:  # (no rest with a clear spot: the next cat)
                    continue
            cat, day = actors[name]
            day.set_editor_properties({"React": False, "State": 0})
            set_clock(7, second, 1.0)  # (the flocks' clock runs with the sky's)
            yield from frames(1.3)
            here = cat.get_actor_location()
            place(here.x - 450, here.y, here.z)
            flock = sorted(u.GameplayStatics.get_all_actors_with_tag(game, "small-birds:sparrow"), key=lambda a: a.get_actor_label())
            flock = next(a for a in flock if a.actor_has_tag("small-birds:flock"))
            loops = [a for a in u.GameplayStatics.get_all_actors_with_tag(game, "small-birds:loop") if a.get_editor_property("Flock") == flock]
            loop_keys, flock_keys = ("Times", "Positions", "Rotations", "Flaps", "Folds", "BlendStart", "SeenFlushes"), \
                ("Times", "Untils", "Centres", "Reaches", "FlushCms", "Ups", "LoopLength", "Offset", "Home", "Reach", "CalmUntil")
            kept = [(a, {k: a.get_editor_property(k) for k in loop_keys}) for a in loops] + \
                [(flock, {k: flock.get_editor_property(k) for k in flock_keys})]
            until = sky.get_editor_property("Hour") * 3600.0 + 900.0
            turn = u.Rotator(roll=0.0, pitch=0.0, yaw=90.0)

            def sit(off_cm):
                centre = here + u.Vector(off_cm, 0, 2)
                flock.set_editor_properties({"Times": [0.0], "Untils": [until], "Centres": [centre], "Reaches": [610.0],
                                             "FlushCms": [550.0], "Ups": [500.0], "LoopLength": 86400.0, "Offset": 0.0, "Home": centre,
                                             "Reach": 5000.0, "CalmUntil": 0.0})
                for i, loop in enumerate(loops):
                    at = centre + u.Vector((i % 3 - 1) * 25, (i // 3 - 1) * 35, 0)
                    loop.set_editor_properties({"Times": [0.0, until, until + 6.0], "Positions": [at, at, at + u.Vector(200, 0, 300)],
                                                "Rotations": [turn] * 3, "Flaps": [0.0, 0.0, 1.0], "Folds": [1.0, 1.0, 0.0],
                                                "BlendStart": -100.0, "SeenFlushes": flock.get_editor_property("Flushes")})
                return centre

            sit(450)
            flushes = flock.get_editor_property("Flushes")
            yield from frames(1.5)
            need_ok = flock.get_editor_property("Shown") and len(loops) > 0
            if not need_ok or flock.get_editor_property("Flushes") != flushes:
                raise RuntimeError(f"A resting cat 4.5 m off must leave the birds sitting: shown {flock.get_editor_property('Shown')}, "
                                   f"{len(loops)} birds, {flock.get_editor_property('Flushes') - flushes} flushes")
            height = loops[0].get_editor_property("Bird").get_actor_location().z
            sit(300)
            end = game_time() + 2
            while flock.get_editor_property("Flushes") == flushes and game_time() < end:
                yield from frames(0.02)
            yield from frames(1.3)
            rose = loops[0].get_editor_property("Bird").get_actor_location().z - height
            stood = flat(pawn.get_actor_location(), here)
            # (the picture from beside the cat: the flock is up, so the visitor no longer scares it)
            bird = loops[4].get_editor_property("Bird")
            mid = here + u.Vector(150, 0, 0)

            def seen_from(at):
                eye = at + u.Vector(0, 0, 160)
                return all(u.SystemLibrary.line_trace_single(game, eye, to, u.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [pawn, cat, bird],
                                                             u.DrawDebugTrace.NONE, True) is None
                           for to in (here + u.Vector(0, 0, 25), bird.get_actor_location(), here + u.Vector(300, 0, 60)))
            spots = [mid + u.Vector(math.cos(k * math.pi / 8), math.sin(k * math.pi / 8), 0) * r  # (from the side first)
                     for r in (320, 420) for k in (12, 4, 11, 13, 3, 5, 10, 14)]
            at = next((p_ for p_ in spots if walk_cell(cats[name]["walk"], p_.x, p_.y) is not None and seen_from(p_)), spots[0])
            place(at.x, at.y, here.z)
            yield from frames(0.5)  # (the camera follows the player before the picture aims it)
            aim = here + u.Vector(230, 0, 40)  # (between the cat and the birds in the air)
            shot = yield from photograph("birds-scared", type("Aim", (), {"get_actor_location": lambda self: aim})(), None,
                                         aim_cm=0, move=False)
            if flock.get_editor_property("Flushes") != flushes + 1 or rose < 20 or stood < 400:
                raise RuntimeError(f"{name} 3 m off must scare the birds up: {flock.get_editor_property('Flushes') - flushes} flushes, "
                                   f"rose {rose:.0f} cm")
            for actor, values in kept:
                actor.set_editor_properties(values)
            leave(day)
            return {"cat": name, "second": second, "birds": len(loops), "roseCm": round(rose), "shot": shot}

        if BIRDS_ONLY:
            vis = spec["visitor"]
            state_names = STATE_NAMES
            result["birds"] = yield from bird_threat_steps()
            RESULTS.mkdir(parents=True, exist_ok=True)
            (RESULTS / "result-birds.json").write_text(json.dumps(result["birds"], indent=2) + "\n", encoding="utf-8")
            u.log("LUNDEN_OUTDOOR_CATS_BIRDS_OK " + json.dumps({k: v for k, v in result["birds"].items() if k != "shot"}))
            return

        if PREY_ONLY:
            vis = spec["visitor"]
            state_names = STATE_NAMES
            result["prey"] = yield from prey_steps()
            RESULTS.mkdir(parents=True, exist_ok=True)
            (RESULTS / "result-prey.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            u.log("LUNDEN_OUTDOOR_CATS_PREY_OK " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shot"}
                                                                for k, v in result["prey"].items()}, ensure_ascii=False))
            return

        if SOCIAL_ONLY:
            vis = spec["visitor"]
            state_names = STATE_NAMES
            for _, d in actors.values():
                d.set_editor_property("React", False)
            result["social"] = yield from social_steps()
            RESULTS.mkdir(parents=True, exist_ok=True)
            (RESULTS / "result-social.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            u.log("LUNDEN_OUTDOOR_CATS_SOCIAL_OK " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shot"}
                                                                  for k, v in result["social"].items()}, ensure_ascii=False))
            return
        for scene in scenes["scenes"]:
            name, season = scene["cat"], scene["season"]
            cat, day = actors[name]
            variant = scene.get("variant", 0)
            baked = cats[name]["days"][season][variant]
            month = 7 if season == "summer" else 4
            set_clock(month, scene["second"], variant=variant)
            yield from frames(1.3)  # (UpdateWeather loads the season's day once a second)
            key, cm, clip = expected(baked, scene["second"])
            got = cat.get_actor_location()
            miss = max(abs(a - b) for a, b in zip(xyz(got), cm, strict=True))
            active = day.get_editor_property("ActiveClip")
            if miss > 5 or active != clip or cat.get_editor_property("hidden"):
                raise RuntimeError(f"{scene['label']}: {name} at {xyz(got)} with clip {active}, baked {cm} with {clip} (key {key})")
            row = {"cat": name, "season": season, "second": scene["second"], "clip": clip_names[clip], "missCm": round(miss, 2),
                   "atCm": xyz(got)}
            shown, fly_cm = flight_at(cats[name]["butterfly"]["days"][season][variant], spec["butterflies"]["flight"],
                                      scene["second"])
            fly = flies[name]
            if fly.get_editor_property("hidden") == shown:
                raise RuntimeError(f"{scene['label']}: {name}'s butterfly is {'hidden' if shown else 'shown'} against its flight")
            if shown:
                fly_miss = max(abs(a - b) for a, b in zip(xyz(fly.get_actor_location()), fly_cm, strict=True))
                if fly_miss > 5:
                    raise RuntimeError(f"{scene['label']}: {name}'s butterfly at {xyz(fly.get_actor_location())}, baked {fly_cm}")
                row["butterflyMissCm"] = round(fly_miss, 2)
            row["butterfly"] = shown
            if scene.get("watch"):
                set_clock(month, scene["second"], 1.0, variant)
                seen, end = [], game_time() + scene["watch"]
                while game_time() < end:
                    now = clip_names[day.get_editor_property("ActiveClip")]
                    if not seen or seen[-1] != now:
                        seen.append(now)
                    yield from frames(0.05)
                row["sequence"] = seen
                want = scene["sequence"]
                at = 0
                for clip_name in seen:
                    if at < len(want) and clip_name == want[at]:
                        at += 1
                if at < len(want):
                    raise RuntimeError(f"{scene['label']}: expected {want} in order, saw {seen}")
                set_clock(month, scene["second"], variant=variant)
                yield from frames(0.3)
            shot = yield from photograph(scene["file"], cat, scene["offset"])
            if shot:
                row["shot"] = shot
            if shown:  # #2926: a close look at the butterfly (wings, colour, heading)
                close = yield from photograph(scene["file"] + "-butterfly", fly, (0.7, 0.5), 0)
                if close:
                    row["butterflyShot"] = close
            # a live pose while in view (a skeletal mesh actor ticks its pose only while it is drawn)
            before = pose(cat)
            yield from frames(0.5)
            row["boneMotionCm"] = round(max((a - b).length() for a, b in zip(before, pose(cat), strict=True)), 3)
            if RHI and row["boneMotionCm"] < 0.05 and clip_names[clip] != "Sleep":
                raise RuntimeError(f"{scene['label']}: {name}'s {clip_names[clip]} clip does not move its bones")
            result["scenes"][scene["file"]] = row
        if not any(r.get("butterfly") for r in result["scenes"].values()):
            raise RuntimeError("No scene shows a cat's butterfly: pick a chase second in outdoor-cats-scenes.json")
        # weather: rain above the limit hides every cat, dry weather shows them again; lying snow hides them
        first = scenes["scenes"][0]
        cat, _ = actors[first["cat"]]
        set_clock(7 if first["season"] == "summer" else 4, first["second"])
        # #2928: they fade out and in over OUTDOOR_CATS.fade (outdoorcats.js c.alpha), on the dithered coat while fading
        _, first_day = actors[first["cat"]]

        def watch_fade(going, limit=4.0):
            """Samples (alpha, hidden, fading) until the fade ends; returns the first sample strictly inside (0, 1) and the end."""
            mid, end = None, game_time() + limit
            while game_time() < end:
                a_, h_, f_ = first_day.get_editor_property("Alpha"), cat.get_editor_property("hidden"), first_day.get_editor_property("FadeOn")
                if mid is None and 0.0 < a_ < 1.0:
                    mid = {"alpha": round(a_, 3), "hidden": h_, "fadeOn": f_}
                if (a_ <= 0.0 and h_) if going == "out" else (a_ >= 1.0 and not h_):
                    return mid, {"alpha": a_, "hidden": h_, "fadeOn": f_, "at": round(game_time(), 2)}
                yield from frames(0.05)
            return mid, None

        fades = first_day.get_editor_property("Fades")
        sky.set_editor_property("Rain", 0.8)
        mid_out, done_out = yield from watch_fade("out")
        if not all(c.get_editor_property("hidden") for c, _ in actors.values()):
            raise RuntimeError("The outdoor cats must shelter in rain above the web's limit")
        if not all(f.get_editor_property("hidden") for f in flies.values()):
            raise RuntimeError("The butterflies must not be about in rain without their cats")
        sky.set_editor_property("Rain", 0.0)
        mid_in, done_in = yield from watch_fade("in")
        if cat.get_editor_property("hidden"):
            raise RuntimeError("The outdoor cats must come out again in dry weather")
        result["fade"] = {"seconds": first_day.get_editor_property("FadeSeconds"), "out": [mid_out, done_out], "in": [mid_in, done_in],
                          "fades": first_day.get_editor_property("Fades") - fades}
        if not mid_out or mid_out["hidden"] or not mid_out["fadeOn"] or not mid_in or mid_in["hidden"] or not mid_in["fadeOn"] \
                or not done_out or not done_in or done_in["fadeOn"] or result["fade"]["fades"] < 1:
            raise RuntimeError(f"The outdoor cats must fade out in rain and in again on the dithered coat, then wear their own: {result['fade']}")
        # lying snow: BP_LundenRealWeather publishes the web's snowLies (MPC_LundenVegetation SnowLies); a forced full cover
        # (without the real weather actor on this level, the collection value it would write is set directly)
        weathers = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, REAL_WEATHER)) if u.load_class(None, REAL_WEATHER) else []
        collection = u.load_asset(COLLECTION)

        def snow(cover):
            if weathers:
                weathers[0].set_editor_property("ForceCover", cover)
            else:
                u.MaterialLibrary.set_scalar_parameter_value(game, collection, "SnowLies", 1.0 if cover >= 0.3 else 0.0)

        snow(1.0)
        # #2928: a snow day: in, except in the cat's snow windows (variant 0, the scene's second)
        snow_windows = cats[first["cat"]]["snow"][0]
        outside = any(a <= first["second"] < b for a, b in snow_windows)
        hidden_at = None
        end = game_time() + 20
        while game_time() < end and hidden_at is None:
            if cat.get_editor_property("hidden") != outside:
                hidden_at = game_time()
            yield from frames(0.25)
        if hidden_at is None:
            raise RuntimeError(f"The outdoor cats must stay in while snow lies, out only in their snow windows ({outside})")
        # a snow-day outing: out in a window, on the spring day's pose there
        a, b = next((a, b) for a, b in snow_windows if b - a > 120)
        month = 1
        sky.set_editor_properties({"Month": month, "Day": variant_date(year, month, 0, variants), "Hour": (a + 60) / 3600.0})
        yield from frames(2.6)  # (UpdateWeather once a second, then the fade, #2928)
        if cat.get_editor_property("hidden"):
            raise RuntimeError(f"{first['cat']} must be out in its snow window {a}-{b} s")
        _, cm, _ = expected(cats[first["cat"]]["days"]["spring"][0], a + 60)
        miss = max(abs(p - q) for p, q in zip(xyz(cat.get_actor_location()), cm, strict=True))
        if miss > 5:
            raise RuntimeError(f"On its snow-day outing {first['cat']} must walk the spring day: {xyz(cat.get_actor_location())} vs {cm}")
        result["snowOuting"] = {"window": [a, b], "second": a + 60, "missCm": round(miss, 2), "windows": len(snow_windows)}
        inside = next(t for t in range(int(a), 86400, 30) if not any(p <= t < q for p, q in snow_windows))
        sky.set_editor_property("Hour", inside / 3600.0)
        yield from frames(2.6)
        if not cat.get_editor_property("hidden"):
            raise RuntimeError(f"{first['cat']} must be in between its snow windows ({inside} s)")
        set_clock(7 if first["season"] == "summer" else 4, first["second"])
        snow(0.0)
        end = game_time() + 20
        while game_time() < end and cat.get_editor_property("hidden"):
            yield from frames(0.25)
        if cat.get_editor_property("hidden"):
            raise RuntimeError("The outdoor cats must come out again once the snow is gone")
        if weathers:
            weathers[0].set_editor_property("ForceCover", -1.0)
        _, day = actors[first["cat"]]
        set_clock(4, first["second"])
        yield from frames(1.3)
        if len(day.get_editor_property("Times")) != len(cats[first["cat"]]["days"]["spring"][0]["times"]):
            raise RuntimeError("A spring month must load the spring day")
        result["weather"] = {"rainLimit": spec["dryWeatherMax"], "snowHidden": True, "snowSource": "BP_LundenRealWeather ForceCover" if weathers else "MPC_LundenVegetation SnowLies set by the test", "springKeys": len(day.get_editor_property("Times"))}
        # #2928: other dates, other days: every variant loads its own baked day and the cat stands where that day has it
        varied = {}
        for v in range(variants):
            set_clock(7, first["second"], variant=v)
            yield from frames(1.3)
            baked = cats[first["cat"]]["days"]["summer"][v]
            _, cm, clip = expected(baked, first["second"])
            miss = max(abs(p - q) for p, q in zip(xyz(cat.get_actor_location()), cm, strict=True))
            if len(day.get_editor_property("Times")) != len(baked["times"]) or day.get_editor_property("Variant") != v or miss > 5:
                raise RuntimeError(f"Variant {v} must play its own day: {len(day.get_editor_property('Times'))} keys, {miss} cm off")
            varied[v] = {"keys": len(baked["times"]), "atCm": xyz(cat.get_actor_location()), "clip": clip_names[clip]}
        if len({tuple(r["atCm"]) for r in varied.values()}) < 2:
            raise RuntimeError("The varied days all put the cat in the same place at the same second")
        result["variants"] = varied
        # #2928: the visitor layer. A social cat at rest: the visitor stands in its seek range on a clear way.
        vis = spec["visitor"]
        state_names = STATE_NAMES

        spec_linger = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["indoorCats"]["carry"]["lingerSeconds"]

        def to_segment(p, a, b):
            """The flat distance from p to the segment a-b."""
            dx, dy = b[0] - a[0], b[1] - a[1]
            k = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / max(dx * dx + dy * dy, 1e-6)))
            return math.hypot(p[0] - a[0] - k * dx, p[1] - a[1] - k * dy)

        def carry_shot(name):
            """A picture along the current view (the cat in the arms)."""
            yield from frames(0.3)
            if not RHI:
                return None
            RESULTS.mkdir(parents=True, exist_ok=True)
            path = RESULTS / (name + ".png")
            path.unlink(missing_ok=True)
            expected_shot = viewport_capture.request(game, path, control)
            while not path.is_file() or path.stat().st_size < 32:
                yield from wait()
            return {"size": viewport_capture.verify(path, expected_shot), "eyeCm": xyz(control.player_camera_manager.get_camera_location())}

        visitors = {}
        social = max((c for c in cats.values()), key=lambda c: c["social"])
        name = social["name"]
        cat, day = actors[name]
        second, at, spot = visit(name, 5.2)
        set_clock(7, second)
        place(*spot)
        yield from frames(1.3)
        day.set_editor_property("React", True)
        seen = yield from watch(day, 15, lambda st: st in ("notice", "bound"))  # (#2928: within take it is bound in the same frame)
        gap = flat(cat.get_actor_location(), pawn.get_actor_location())
        if seen[-1] not in ("notice", "bound") or "seek" not in seen or gap > vis["seekStopCm"] + 40:
            raise RuntimeError(f"{name} must walk up to a visitor in its seek range and notice them: {seen}, {gap:.0f} cm")
        shot = yield from photograph("visitor-seek", cat, None, move=False)
        visitors["seek"] = {"cat": name, "second": second, "states": seen, "gapCm": round(gap), "shot": shot}
        # #2928: within `take` it becomes the ordinary cat, of its breed and coat, where it stood
        took = yield from watch(day, 3, lambda st: st == "bound")
        ordinary = one("indoor-cat")
        figure_index = ordinary.get_editor_property("Figure")
        kitty = ordinary.get_editor_property("FigureActors")[figure_index] if figure_index >= 0 else None
        if took[-1] != "bound" or not ordinary.get_editor_property("Visible") or not kitty \
                or ordinary.get_editor_property("OutdoorCat") != name or ordinary.get_editor_property("CatName") != name \
                or not ordinary.get_editor_property("Outdoor") or not cat.get_editor_property("hidden") or kitty.get_editor_property("hidden") \
                or not (kitty.actor_has_tag(f"cat-breed:{cats[name]['breed']}") and kitty.actor_has_tag(f"cat-coat:{cats[name]['coat']}")) \
                or not kitty.actor_has_tag("cat-age:adult") or flat(kitty.get_actor_location(), cat.get_actor_location()) > 5:
            raise RuntimeError(f"{name} within take must become the ordinary cat of its breed and coat where it sits: {took}, "
                               f"figure {figure_index}, {ordinary.get_editor_property('OutdoorCat')!r}")
        taken_at = kitty.get_actor_location()
        shot = yield from photograph("visitor-take", kitty, None, move=False)
        # #2928: the found badge once, and the cat counted in the hunt (seen up close or taken)
        if day.get_editor_property("FoundBadges") != 1 or day.get_editor_property("Sightings") < 1 or not day.get_editor_property("HuntSeen"):
            raise RuntimeError(f"{name} taken must show the found badge once and count in the hunt: "
                               f"{day.get_editor_property('FoundBadges')} badges, {day.get_editor_property('Sightings')} sightings")
        visitors["take"] = {"states": took, "figure": figure_index, "shot": shot, "said": day.get_editor_property("LastSaid"),
                            "huntValue": day.get_editor_property("HuntValue"), "huntMask": day.get_editor_property("HuntMask")}
        # petted, taken up and put down outdoors it stays the ordinary cat; the outdoor cat waits hidden
        ordinary.call_method("Pet")
        yield from frames(0.5)
        ordinary.call_method("PickUp")
        yield from frames(0.5)
        if not ordinary.get_editor_property("Carried") or state_names[day.get_editor_property("State")] != "bound":
            raise RuntimeError(f"{name} as the ordinary cat must be taken up and stay bound")
        view = control.get_control_rotation()
        control.set_control_rotation(u.Rotator(roll=0.0, pitch=-20.0, yaw=view.yaw))
        shot = yield from carry_shot("visitor-carry")
        ordinary.call_method("PutDown", (taken_at, False, True))
        yield from frames(0.3)
        if ordinary.get_editor_property("Carried") or state_names[day.get_editor_property("State")] != "bound":
            raise RuntimeError(f"{name} put down outdoors must stay the ordinary cat while the visitor is near")
        visitors["carry"] = {"pets": ordinary.get_editor_property("Pets"), "pickUps": ordinary.get_editor_property("PickUps"), "shot": shot}
        yield from frames(spec_linger + 0.5)
        walk = cats[name]["walk"]
        now = kitty.get_actor_location()
        far = next((x, y, walk_cell(walk, x, y)) for k in range(32) for x, y in
                   [(now.x + 900 * math.cos(k * math.pi / 16), now.y + 900 * math.sin(k * math.pi / 16))]
                   if walk_cell(walk, x, y) is not None and clear_way(walk, (now.x, now.y), (x, y), vis["maxStepCm"]))
        place(*far)  # (9 m from the cat: past release)
        seen = yield from watch(day, 4, lambda st: st == "follow")
        if seen[-1] != "follow" or ordinary.get_editor_property("Visible") or cat.get_editor_property("hidden") \
                or flat(cat.get_actor_location(), now) > 30:
            raise RuntimeError(f"{name} left past release must take over again where it sat and follow (social): {seen}")
        start = flat(cat.get_actor_location(), pawn.get_actor_location())
        yield from frames(3.0)
        closer = start - flat(cat.get_actor_location(), pawn.get_actor_location())
        if closer < 50:
            raise RuntimeError(f"{name} must walk after the visitor while it follows: {closer:.0f} cm closer")
        shot = yield from photograph("visitor-follow", cat, None, move=False)
        visitors["follow"] = {"states": seen, "closerCm": round(closer), "shot": shot}
        seen += yield from watch(day, vis["followTime"] + 2, lambda st: st == "home")
        # (it followed the visitor to 2 m: they walk off out of its notice range, away from its way home too)
        _, cm, _ = expected(cats[name]["days"]["summer"][0], sky.get_editor_property("Hour") * 3600.0)
        now = cat.get_actor_location()
        off = next((x, y, walk_cell(walk, x, y)) for r in (1200, 1000, 1400, 900) for k in range(32) for x, y in
                   [(now.x + r * math.cos(k * math.pi / 16), now.y + r * math.sin(k * math.pi / 16))]
                   if walk_cell(walk, x, y) is not None and to_segment((x, y), (now.x, now.y), cm) > vis["noticeCm"] + 400)
        place(*off)
        seen += yield from watch(day, 40, lambda st: st == "route")
        _, cm, _ = expected(cats[name]["days"]["summer"][0], sky.get_editor_property("Hour") * 3600.0)
        yield from frames(0.3)
        miss = max(abs(p - q) for p, q in zip(xyz(cat.get_actor_location()), cm, strict=True))
        if seen[-1] != "route" or "home" not in seen or miss > 5:
            raise RuntimeError(f"{name} must walk home and back onto its day once the visitor leaves: {seen}, {miss} cm off")
        visitors["home"] = {"states": seen, "missCm": round(miss, 2)}
        day.set_editor_property("React", False)
        # a shy cat: the visitor comes close and keeps moving a little, then stands still
        shy = max((c for c in cats.values()), key=lambda c: c["shy"])
        name = shy["name"]
        cat, day = actors[name]
        second, at, spot = visit(name, 3.0, 45, 3)
        set_clock(7, second)
        place(*spot)
        yield from frames(1.3)
        day.set_editor_property("React", True)
        place(spot[0] + 10, spot[1], spot[2])  # (a step: the visitor is moving)
        start = cat.get_actor_location()
        seen = yield from watch(day, 3, lambda st: st == "flee")
        yield from frames(2.0)
        moved = flat(cat.get_actor_location(), start)
        away = flat(cat.get_actor_location(), pawn.get_actor_location()) - flat(start, pawn.get_actor_location())
        if "flee" not in seen or away < 50:
            raise RuntimeError(f"{name} must flee a visitor who comes close: {seen}, {away:.0f} cm further away")
        shot = yield from photograph("visitor-flee", cat, None, move=False)
        seen += yield from watch(day, vis["shyCalm"] + 4, lambda st: st in ("notice", "bound"))
        if seen[-1] not in ("notice", "bound"):
            raise RuntimeError(f"{name} must notice a visitor who stands still: {seen}")
        visitors["flee"] = {"cat": name, "second": second, "states": seen, "movedCm": round(moved), "furtherCm": round(away), "shot": shot}
        leave(day)
        # #2928: a raw caught fish (a catch BP_LundenRiverFishing keeps, as one landed) put down by the hand 2.5 m from a
        # resting cat that does not seek the visitor 8 m off: it goes for it, eats it and the catch is gone
        name = min((c for c in cats.values() if c["shy"] <= 0.5), key=lambda c: c["social"])["name"]
        cat, day = actors[name]
        second, at, spot = visit(name, 2.5, 60, 3)
        set_clock(7, second)
        walk = cats[name]["walk"]
        out = (spot[0] - at[0], spot[1] - at[1])
        out = (out[0] / math.hypot(*out), out[1] / math.hypot(*out))
        place(spot[0] + 120 * out[0], spot[1] + 120 * out[1], spot[2])  # (just beyond the fish, away from the cat)
        yield from frames(0.5)
        fishing, = u.GameplayStatics.get_all_actors_of_class(game, u.load_class(None, "/Game/Lunden/Generated/RiverFishing/BP_LundenRiverFishing.BP_LundenRiverFishing_C"))
        hand = pawn.get_component_by_class(u.load_class(None, "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"))
        fishing.call_method("Keep", (0,))
        yield from frames(0.8)
        catch = hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None
        kept = list(fishing.get_editor_property("Kept"))
        if catch not in kept:
            raise RuntimeError("A kept catch must come into the hand")
        index = kept.index(catch)
        control.set_control_rotation(u.MathLibrary.find_look_at_rotation(control.player_camera_manager.get_camera_location(),
                                                                         u.Vector(spot[0], spot[1], spot[2])))
        yield from frames(0.2)
        u.SystemLibrary.execute_console_command(game, "Input.+key E 1", control)
        yield from frames(0.05)
        u.SystemLibrary.execute_console_command(game, "Input.-key E", control)
        yield from frames(0.5)
        lying = catch.get_actor_location()
        if hand.get_editor_property("Held") >= 0 or catch.get_editor_property("hidden") or walk_cell(walk, lying.x, lying.y) is None \
                or not clear_way(walk, at[:2], (lying.x, lying.y), vis["maxStepCm"]):
            raise RuntimeError(f"The catch must lie on the cat's ground: held {hand.get_editor_property('Held')}, at {xyz(lying)}")
        stand = next(((x, y, walk_cell(walk, x, y)) for k in range(32) for x, y in
                      [(at[0] + 800 * math.cos(k * math.pi / 16), at[1] + 800 * math.sin(k * math.pi / 16))]
                      if walk_cell(walk, x, y) is not None), (at[0] + 800, at[1], at[2]))
        place(*stand)
        size = catch.get_actor_scale3d()
        yield from frames(1.3)
        day.set_editor_property("React", True)
        seen = yield from watch(day, 30, lambda st: st == "eat")
        if seen[-1] != "eat" or "food" not in seen or day.get_editor_property("FishIndex") != index:
            raise RuntimeError(f"{name} must go for a raw fish lying near it and eat it: {seen}, fish {day.get_editor_property('FishIndex')}")
        gap = flat(cat.get_actor_location(), catch.get_actor_location())
        place(spot[0] + (stand[0] - spot[0]) * 0.3, spot[1] + (stand[1] - spot[1]) * 0.3, spot[2])  # (closer for the picture)
        yield from frames(0.6)
        shrunk = catch.get_actor_scale3d().x / max(size.x, 1e-6)
        shot = yield from photograph("visitor-fish", cat, None, aim_cm=5, move=False)
        clip = day.get_editor_property("ActiveClip")
        seen += yield from watch(day, 6, lambda st: st == "home")
        yield from frames(0.5)
        if seen[-1] != "home" or day.get_editor_property("Fed") != 1 or fishing.get_editor_property("KeptUsed")[index] \
                or not catch.get_editor_property("hidden") or day.get_editor_property("Chews") < 3 or clip != clip_names.index("Eat") \
                or not 0.05 <= shrunk < 0.95 or gap > 40:
            raise RuntimeError(f"{name} must eat the fish up (Eat clip, chews, shrinking) and the catch be gone: {seen}, fed "
                               f"{day.get_editor_property('Fed')}, used {fishing.get_editor_property('KeptUsed')[index]}, clip {clip}, "
                               f"chews {day.get_editor_property('Chews')}, shrunk {shrunk:.2f}, {gap:.0f} cm from it")
        visitors["fish"] = {"cat": name, "second": second, "states": seen, "gapCm": round(gap), "shrunk": round(shrunk, 2),
                            "chews": day.get_editor_property("Chews"), "meows": day.get_editor_property("Meows"),
                            "wait": round(day.get_editor_property("FishWait"), 2), "shot": shot}
        catch.set_actor_scale3d(size)
        leave(day)
        # #2344 (#1782): another catch held out in the hand: the cat comes to it and eats it there
        set_clock(7, second)
        place(spot[0] + 40 * out[0], spot[1] + 40 * out[1], spot[2])
        control.set_control_rotation(u.Rotator(roll=0.0, pitch=-25.0, yaw=math.degrees(math.atan2(-out[1], -out[0]))))
        yield from frames(0.5)
        fed = day.get_editor_property("Fed")
        fishing.call_method("Keep", (0,))
        yield from frames(0.3)
        catch = hand.get_editor_property("HeldActor") if hand.get_editor_property("Held") >= 0 else None
        if catch not in kept:
            raise RuntimeError("A second catch must come into the hand")
        index, size = kept.index(catch), catch.get_actor_scale3d()
        day.set_editor_property("React", True)
        seen = yield from watch(day, 30, lambda st: st == "eat")
        if seen[-1] != "eat" or "food" not in seen or day.get_editor_property("FishIndex") != index or hand.get_editor_property("Held") < 0:
            raise RuntimeError(f"{name} must come to a raw fish held out and eat it: {seen}, fish {day.get_editor_property('FishIndex')}, "
                               f"at {xyz(catch.get_actor_location())}, cat {xyz(cat.get_actor_location())}")
        gap = flat(cat.get_actor_location(), catch.get_actor_location())
        yield from frames(0.8)
        shrunk = catch.get_actor_scale3d().x / max(size.x, 1e-6)
        shot = yield from photograph("held-fish", cat, None, aim_cm=5, move=False)
        seen += yield from watch(day, 6, lambda st: st == "home")
        yield from frames(0.5)
        if seen[-1] != "home" or day.get_editor_property("Fed") != fed + 1 or fishing.get_editor_property("KeptUsed")[index] \
                or hand.get_editor_property("Held") >= 0 or not 0.05 <= shrunk < 0.95 or gap > 40:
            raise RuntimeError(f"The held fish must be eaten out of the hand: {seen}, fed {day.get_editor_property('Fed') - fed}, held "
                               f"{hand.get_editor_property('Held')}, shrunk {shrunk:.2f}, {gap:.0f} cm")
        visitors["heldFish"] = {"cat": name, "states": seen, "gapCm": round(gap), "shrunk": round(shrunk, 2), "shot": shot}
        leave(day)
        result["visitor"] = visitors
        result["social"] = yield from social_steps()  # #2928
        result["prey"] = yield from prey_steps()  # #2928
        result["birds"] = yield from bird_threat_steps()  # #2344
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_OUTDOOR_CATS_PIE_OK " + json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "shot"}
                                                          for k, v in result["scenes"].items()}, ensure_ascii=False))
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
