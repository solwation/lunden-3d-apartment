"""The secretary's flap, its drawers and the trinkets in them (#3285, src/furniture.js secretary, src/things.js Trinket).

Copy to Content/Python and run run-tests.ps1 -WithRhi -Filter Editor.Python.Lunden.test_secretary.

PIE on L_Lunden, real input (E aimed with the view) where the web has one:
1. Everything is shut; every trinket lies in its drawer (attached to the drawer's pivot, at its exported home). A trinket in a
   shut drawer is out of reach: E aimed at it through the secretary's top does not take it.
2. The big drawer under the flap: E opens it (the web's out, its things riding along, the drawer's sound); E takes the toy
   car, E into the open drawer puts it back, E shuts the drawer with the car at home.
3. The flap: E folds it down into a desk (the cupboard's sound) and opens the cavity.
4. Every drawer behind it opens with E, each by the web's out, its trinkets riding out; E takes a trinket from an open
   drawer and puts it back; every drawer and the flap shut again with E.
5. #3352: the open flap stops the player (walking at it from the room ends at its edge) and is a put-down top only while
   it rests open (the hand's TopShown); the cactus is taken from the secretary's top, put down on the open desk, and E on
   the flap then says the web's refusal and leaves it open; the owl and the cactus go back onto the top with E.
Pictures under Saved/Secretary3285 when rendering.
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
import save_isolation  # noqa: E402
import viewport_capture  # noqa: E402

WORLD = "/Game/Lunden/Maps/L_Lunden"
RESULTS = PROJECT / "Saved/Secretary3285"
M = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
NAMES = ("sekretären", "lådan", "den lilla lådan", "den pyttelilla lådan")
CARRY = M["interaction"]["carry"]
ITEMS = [i for i in CARRY["items"] if i["id"].startswith("furn_secretary_trinket_")]
TOPS = {i["id"]: i for i in CARRY["items"] if i["id"] in ("furn_secretary_owl", "furn_secretary_cactus")}  # #3352
FRONTS = {i["store"]["front"] for i in ITEMS}
ROWS = {r["id"]: r for r in M["interaction"]["storage"] if r["id"] in FRONTS or (r["name"] == "sekretären" and r["id"].startswith("furn_secretary_"))}
FLAP = next(k for k, r in ROWS.items() if r["name"] == "sekretären")
BIG = next(k for k, r in ROWS.items() if r["name"] == "lådan")
INNER = [k for k, r in ROWS.items() if r["name"] in NAMES[2:]]
DESK = next((k for k, s in enumerate(CARRY["surfaces"]) if s.get("front") == FLAP), -1)  # #3352: the open flap's top
REFUSAL = "Ta bort det som står på skivan först"  # src/furniture.js secretary: flap.blockedText
HAND = "/Game/Lunden/Player/BPC_LundenHand.BPC_LundenHand_C"
RHI = "-nullrhi" not in u.SystemLibrary.get_command_line().lower()
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
u.AutomationScheduler.set_latent_command_timeout(500)


def xyz(v):
    return [round(v.x, 1), round(v.y, 1), round(v.z, 1)]


def angle(a, b):
    dot = abs(a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w)
    return math.degrees(2 * math.acos(min(1.0, dot)))


def vec(p):
    return u.Vector(*p["unreal"])


@u.AutomationScheduler.add_latent_command
def secretary():
    if len(ITEMS) != 11 or len(INNER) != 6 or len(ROWS) != 8:
        raise RuntimeError(f"The export must give the flap, seven drawers and eleven trinkets: {len(ROWS)} rows, {len(ITEMS)} items")
    if len(TOPS) != 2 or DESK < 0 or not ROWS[FLAP].get("blocks") or CARRY["surfaces"][DESK].get("blockedText") != REFUSAL:
        raise RuntimeError("Export again (#3352): the owl and the cactus as carry things, the flap's desk top and its block")
    world = u.EditorLoadingAndSavingUtils.load_map(WORLD)
    if not world:
        raise RuntimeError("The composed map is required")
    for sky in u.GameplayStatics.get_all_actors_of_class(world, u.load_class(None, "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C")):
        for name, value in {"UseClock": False, "Hour": 13, "TimeScale": 0}.items():
            sky.set_editor_property(name, value)
    saved = save_isolation.isolate()
    deadline = time.monotonic() + 480
    result = {"engine": u.SystemLibrary.get_engine_version(), "play": [], "shots": {}}
    RESULTS.mkdir(parents=True, exist_ok=True)

    def wait(reason):
        if time.monotonic() >= deadline:
            raise RuntimeError(f"Timed out while {reason}: {json.dumps(result, default=str)[:3000]}")
        yield

    def elapsed():
        return u.GameplayStatics.get_time_seconds(game)

    def frames(seconds):
        end = elapsed() + seconds
        while elapsed() < end:
            yield from wait("waiting for game frames")

    def key(name, settle=.25):
        u.SystemLibrary.execute_console_command(game, f"Input.+key {name} 1", player)
        yield
        u.SystemLibrary.execute_console_command(game, f"Input.-key {name}", player)
        yield from frames(settle)

    def photo(name):
        if not RHI:
            return
        target = RESULTS / (name + ".png")
        target.unlink(missing_ok=True)
        requested = viewport_capture.request(game, target, player, (1280, 720))
        while not target.is_file() or target.stat().st_size < 24:
            yield from wait(f"capturing {name}")
        cam = player.player_camera_manager
        eye, ahead = cam.get_camera_location(), cam.get_camera_rotation().get_forward_vector()
        result["shots"][name] = {"size": list(viewport_capture.verify(target, requested)), "eye": xyz(eye), "look": xyz(eye + ahead * 100)}

    def held():
        return hand.get_editor_property("Held")

    def look_at(point):
        player.set_control_rotation(u.MathLibrary.find_look_at_rotation(player.player_camera_manager.get_camera_location(), point))

    def tagged(tag):
        return u.GameplayStatics.get_all_actors_with_tag(game, tag)

    def stand(back, side=0.0):
        pawn.character_movement.set_movement_mode(u.MovementMode.MOVE_WALKING)
        spot = vec(ROWS[BIG]["closed"]) + outward * back + u.Vector(outward.y, -outward.x, 0) * side
        pawn.set_actor_location(u.Vector(spot.x, spot.y, half + 5), False, True)  # (L1007's floor at 0)
        pawn.character_movement.stop_movement_immediately()
        yield from frames(1.0)

    def hit_name():
        a = hand.get_editor_property("HitActor")
        return a and [a.get_actor_label(), [str(t) for t in a.tags], str(a.get_attach_parent_actor() and a.get_attach_parent_actor().get_actor_label())]

    def require(ok, message):
        if not ok:
            (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
            raise RuntimeError(f"{message}: {json.dumps(result['play'][-1:], default=str)}")

    def use_front(row_id, want_open):
        # (the big drawer's front ends where the shut flap begins: aim at its lower half, at the key, as a player does)
        look_at(uses[row_id].get_actor_location() - u.Vector(0, 0, 3 if row_id == BIG else 0))
        yield from frames(.3)
        yield from key("E", 1.0)
        pivot = pivots[row_id]
        row = ROWS[row_id]
        moved = (pivot.get_actor_location() - vec(row["closed"])).length()
        out = (vec(row["open"]) - vec(row["closed"])).length()
        step = {"step": ("open " if want_open else "shut ") + row["name"], "id": row_id, "open": pivot.get_editor_property("TargetOpen"),
                "moved": round(moved, 2), "out": round(out, 2), "sound": pivot.get_editor_property("OpenSound").get_name(),
                "hit": hit_name()}
        if step["open"] != want_open:
            fu = uses[FLAP]
            box = fu.get_component_by_class(u.BoxComponent)
            step["debug"] = {"eye": xyz(player.player_camera_manager.get_camera_location()), "aim": xyz(uses[row_id].get_actor_location()),
                             "flapUse": xyz(fu.get_actor_location()), "flapRot": str(fu.get_actor_rotation()),
                             "flapExtent": xyz(box.get_scaled_box_extent()) if box else None,
                             "flapOpen": pivots[FLAP].get_editor_property("TargetOpen"), "flapPivotRot": str(pivots[FLAP].get_actor_rotation()),
                             "flapClosedRot": str(pivots[FLAP].get_editor_property("ClosedRotation")),
                             "useExtent": xyz(uses[row_id].get_component_by_class(u.BoxComponent).get_scaled_box_extent())}
        result["play"].append(step)
        require(step["open"] == want_open and abs(moved - (out if want_open else 0)) < 0.5
                and step["sound"] == ("SW_LundenDrawer" if row["mode"] == "drawer" else "SW_LundenCupboardOpen"),
                f"E must {'open' if want_open else 'shut'} {row_id} by the web's out with its sound")

    def take_and_put_back(item):
        thing, home = things[item["id"]], homes[item["id"]]
        pivot = pivots[item["store"]["front"]]
        delta = pivot.get_actor_location() - vec(ROWS[item["store"]["front"]]["closed"])
        at_open = thing.get_actor_location()
        rode = (at_open - (home + delta)).length()
        # (a little into the drawer from the thing's middle: the tiny drawers' fronts are as tall as the shelf over them, so
        # a flat letter lying behind one shows only over its top)
        grab = u.MathLibrary.transform_location(thing.get_actor_transform(), u.Vector(*item["grab"]["centre"])) - outward * 2
        look_at(grab)
        yield from frames(.3)
        yield from key("E", .5)
        taken, aimed = held(), hit_name()
        look_at(grab)  # (its place in the open drawer, over the tiny drawers' tall fronts)
        yield from frames(.3)
        want = tags.index(item["id"])
        hs = list(hand.get_editor_property("ItemHomeSlots"))[want]
        try:
            pre = {"fits": hand.call_method("Fits", (want, hs)), "pose": str(hand.call_method("SlotPose", (hs,))),
                   "open": hand.call_method("FrontOpen", (hs,)), "front": str(list(hand.get_editor_property("StoreFrontActors"))[hs].get_actor_label()),
                   "grabRadius": list(hand.get_editor_property("GrabRadius"))[want], "atOpen": xyz(at_open)}
        except Exception as e:  # (diagnostics only)
            pre = {"error": str(e)}
        yield from key("E", .5)
        home_slot = list(hand.get_editor_property("ItemHomeSlots"))[want]
        dbg = {"aimed": hand.get_editor_property("AimedSlot"), "homeSlot": home_slot, "hitDistance": round(hand.get_editor_property("HitDistance"), 1),
               "occupant": list(hand.get_editor_property("StoreOccupant"))[home_slot], "place": list(hand.get_editor_property("ItemPlaces"))[want],
               "hitAfter": hit_name(), "pre": pre}
        step = {"step": "take and put back " + item["name"], "dbg": dbg, "rode": round(rode, 2), "taken": taken, "want": tags.index(item["id"]),
                "after": held(), "onDrawer": thing.get_attach_parent_actor() == pivot, "hit": aimed,
                "grabAt": xyz(u.MathLibrary.transform_location(thing.get_actor_transform(), u.Vector(*item["grab"]["centre"]))),
                "eye": xyz(player.player_camera_manager.get_camera_location()), "back": round((thing.get_actor_location() - at_open).length(), 2)}
        result["play"].append(step)
        require(step["rode"] < 1 and taken == step["want"] and held() == -1 and step["onDrawer"] and step["back"] < 1,
                f"{item['name']} must ride out with its drawer, be taken with E and go back into the open drawer")

    try:
        levels.editor_request_begin_play()
        while True:
            game = editor.get_game_world()
            pawn = u.GameplayStatics.get_player_character(game, 0) if game else None
            if pawn and tagged("interact:" + FLAP):
                break
            yield from wait("starting normal PIE")
        player = pawn.get_controller()
        hand = pawn.get_component_by_class(u.load_class(None, HAND))
        while not (hand.get_editor_property("HomeReady") and hand.get_editor_property("StoresReady")):
            yield from wait("the hand's homes and stores")
        yield from frames(1.0)
        tags = [str(t) for t in hand.get_editor_property("ItemTags")]
        pivots = {k: tagged("interact:" + k)[0] for k in ROWS}
        uses = {k: tagged("storage-use:" + k)[0] for k in ROWS}
        things = {i["id"]: tagged("carry:" + i["id"])[0].get_attach_parent_actor() for i in [*ITEMS, *TOPS.values()]}
        homes = {k: a.get_actor_location() for k, a in things.items()}
        half = pawn.capsule_component.get_scaled_capsule_half_height()
        radius = pawn.capsule_component.get_scaled_capsule_radius()
        outward = (vec(ROWS[BIG]["open"]) - vec(ROWS[BIG]["closed"])).normal()

        # 1. all shut, every trinket on its drawer; one in a shut drawer is out of reach through the top
        shut = {"step": "shut", "open": [k for k, p in pivots.items() if p.get_editor_property("TargetOpen")],
                "offDrawer": [i["name"] for i in ITEMS if things[i["id"]].get_attach_parent_actor() != pivots[i["store"]["front"]]]}
        result["play"].append(shut)
        require(not shut["open"] and not shut["offDrawer"], "Every front must start shut with its trinkets on their drawers")
        yield from stand(35)
        top = max((i for i in ITEMS if i["store"]["front"] in INNER), key=lambda i: homes[i["id"]].z)
        look_at(u.MathLibrary.transform_location(things[top["id"]].get_actor_transform(), u.Vector(*top["grab"]["centre"])))
        yield from frames(.3)
        yield from key("E", .5)
        reach = {"step": "out of reach in a shut drawer", "item": top["name"], "held": held(), "hit": hit_name(),
                 "flapOpen": pivots[FLAP].get_editor_property("TargetOpen")}
        result["play"].append(reach)
        if reach["flapOpen"]:  # (the ray met the flap first: shut it again, the check still holds for the trinket)
            yield from use_front(FLAP, False)
        require(reach["held"] == -1, "A trinket in a shut drawer must not be taken")

        # 2. the big drawer under the flap
        yield from stand(90)
        yield from use_front(BIG, True)
        yield from photo("big-drawer-open")
        for item in (i for i in ITEMS if i["store"]["front"] == BIG):
            yield from take_and_put_back(item)
        yield from use_front(BIG, False)

        # 3. the flap folds down
        yield from use_front(FLAP, True)
        flap = pivots[FLAP]
        now = flap.root_component.get_editor_property("relative_rotation").quaternion()
        opened, closed = (flap.get_editor_property(k).quaternion() for k in ("OpenRotation", "ClosedRotation"))
        result["play"][-1].update({"fromOpen": round(angle(now, opened), 1), "sweep": round(angle(closed, opened), 1)})
        require(result["play"][-1]["fromOpen"] < 1 and abs(result["play"][-1]["sweep"] - 103) < 2,
                "The flap must fold down by 90 degrees plus its 13 degree slope")

        # 4. every drawer behind it, one at a time (an open drawer above another would stand in the way of the view, as on
        # the web): open, take and put back its trinkets, shut; then all open at once, lowest first, for the picture
        # #3352: the open flap stops the player: walking at it from the room ends at its edge (the web's segments)
        block = tagged("storage-block:" + FLAP)
        require(len(block) == 1, "The flap needs its pawn block (build_interaction.py, storage row `blocks`)")
        box = block[0].get_component_by_class(u.BoxComponent)
        frame, half_box = box.get_world_transform(), box.get_unscaled_box_extent()
        base = vec(ROWS[BIG]["closed"])
        edge = max((u.MathLibrary.transform_location(frame, u.Vector(sx * half_box.x, sy * half_box.y, sz * half_box.z)) - base).dot(outward)
                   for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1))
        yield from stand(edge + radius + 40)
        start = (pawn.get_actor_location() - base).dot(outward)
        inward = u.Vector(-outward.x, -outward.y, -outward.z)  # (not -outward: unary minus negates the Vector in place here)
        player.set_control_rotation(u.Rotator(roll=0, pitch=0, yaw=u.MathLibrary.make_rot_from_x(inward).yaw))
        yield from frames(.3)
        u.SystemLibrary.execute_console_command(game, "Input.+key W 1", player)  # (the real walk key, about 2 s)
        yield from frames(2.0)
        u.SystemLibrary.execute_console_command(game, "Input.-key W", player)
        yield from frames(.5)
        stop = (pawn.get_actor_location() - base).dot(outward)
        cap = pawn.capsule_component
        result["play"].append({"step": "walk at the open flap", "start": round(start, 1), "stop": round(stop, 1), "edge": round(edge, 1),
                               "radius": round(radius, 1), "base": xyz(base), "at": xyz(pawn.get_actor_location()), "outward": xyz(outward),
                               "boxAt": xyz(box.get_world_transform().translation), "boxHalf": xyz(half_box),
                               "boxCollision": str(box.get_collision_enabled()), "boxType": str(box.get_collision_object_type()),
                               "boxPawn": str(box.get_collision_response_to_channel(u.CollisionChannel.ECC_PAWN)),
                               "capCollision": str(cap.get_collision_enabled()), "capType": str(cap.get_collision_object_type()),
                               "capProfile": str(cap.get_collision_profile_name()), "pawnCollides": pawn.get_actor_enable_collision(),
                               "blockCollides": block[0].get_actor_enable_collision(), "mode": str(pawn.character_movement.movement_mode)})
        require(edge + radius - 3 < stop < edge + radius + 20, "Walking at the open flap must stop at its edge")
        shown = {"open": hand.call_method("TopShown", (DESK,))}
        # (from in front the open flap now keeps the player too far out to see into the tiny drawers over their tall fronts,
        # on the web as here: each drawer is used from beside the flap, on its side, just clear of it)
        front = (vec(ROWS[FLAP]["closed"]) - base).dot(outward)
        lateral = u.Vector(outward.y, -outward.x, 0)

        right = (vec(ROWS[next(k for k in INNER if ROWS[k]["name"] == NAMES[2])]["closed"]) - base).dot(lateral) > 0

        def beside(row_id):  # (the right column's side for its drawers, the other side for the tiny ones under the shelf)
            column = ROWS[row_id]["name"] == NAMES[2]
            yield from stand(front + 3 + radius, (1 if column == right else -1) * (half_box.x + radius + 4))
        low_first = sorted(INNER, key=lambda k: vec(ROWS[k]["closed"]).z)
        for row_id in low_first:
            yield from beside(row_id)
            yield from use_front(row_id, True)
            for item in (i for i in ITEMS if i["store"]["front"] == row_id):
                yield from take_and_put_back(item)
            yield from use_front(row_id, False)
        yield from stand(edge + radius + 2)  # (at the open flap's edge, where the flap stops the player)
        for row_id in low_first:
            yield from use_front(row_id, True)
        yield from frames(.5)
        look_at(vec(ROWS[BIG]["closed"]) + u.Vector(0, 0, 30))
        yield from frames(.3)
        yield from photo("drawers-open")
        for row_id in reversed(low_first):
            yield from use_front(row_id, False)

        # 5. #3352: the cactus from the top onto the open desk; the flap then refuses to shut
        cactus = TOPS["furn_secretary_cactus"]
        top_home = {k: a.get_actor_location() for k, a in things.items() if k in TOPS}

        def grab_point(item):
            return u.MathLibrary.transform_location(things[item["id"]].get_actor_transform(), u.Vector(*item["grab"]["centre"]))
        look_at(grab_point(cactus))
        yield from frames(.3)
        yield from key("E", .5)
        taken = held()
        desk = CARRY["surfaces"][DESK]
        middle = (vec(desk["min"]) + vec(desk["max"])) * 0.5
        look_at(middle)
        yield from frames(.5)
        yield from key("E", .8)
        on_desk = things[cactus["id"]].get_actor_location()
        step = {"step": "cactus onto the open desk", "taken": taken, "want": tags.index(cactus["id"]), "after": held(),
                "at": xyz(on_desk), "deskZ": round(middle.z, 1), "shown": shown}
        result["play"].append(step)
        require(taken == step["want"] and held() == -1 and abs(on_desk.z - middle.z) < 3 and shown["open"],
                "The cactus must be taken from the top and put down on the open flap")
        yield from photo("cactus-on-desk")
        refusals = hand.get_editor_property("TopRefusals")
        look_at(uses[FLAP].get_actor_location() + u.Vector(outward.y, -outward.x, 0) * 20)  # (the flap's use box, beside the cactus)
        yield from frames(.3)
        yield from key("E", 1.0)
        step = {"step": "flap refuses while the cactus stands on it", "open": pivots[FLAP].get_editor_property("TargetOpen"),
                "said": hand.get_editor_property("TopSaid"), "refusals": hand.get_editor_property("TopRefusals") - refusals, "hit": hit_name()}
        result["play"].append(step)
        require(step["open"] and step["said"] == REFUSAL and step["refusals"] == 1, "E on the flap must say the refusal and leave it open")

        # the owl and the cactus go back onto the top with E (the cactus from the desk)
        for item in TOPS.values():
            look_at(grab_point(item))
            yield from frames(.3)
            yield from key("E", .5)
            taken = held()
            look_at(top_home[item["id"]] + u.Vector(0, 0, 5))
            yield from frames(.3)
            yield from key("E", .8)
            back = (things[item["id"]].get_actor_location() - top_home[item["id"]]).length()
            result["play"].append({"step": "take and put back " + item["name"], "taken": taken, "after": held(), "back": round(back, 2)})
            require(taken == tags.index(item["id"]) and held() == -1 and back < 1, f"{item['name']} must be taken and put back on the top")
        yield from use_front(FLAP, False)
        yield from frames(.5)
        result["play"].append({"step": "desk gone with the flap shut", "shown": hand.call_method("TopShown", (DESK,))})
        require(not result["play"][-1]["shown"], "The flap's top must be gone while it is shut")
        left = {i["name"]: round((things[i["id"]].get_actor_location() - homes[i["id"]]).length(), 2) for i in ITEMS}
        result["play"].append({"step": "all shut again", "fromHome": left})
        require(all(d < 1 for d in left.values()), "Every trinket must be back at home in its shut drawer")
        (RESULTS / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        u.log("LUNDEN_SECRETARY_PIE_OK " + json.dumps(result, ensure_ascii=False))
    finally:
        if editor.get_game_world():
            levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved, editor)
