"""#2888: the daily tasks' note on the inside of L1007's cup cabinet door (src/tasks.js TasksManager.build3DCard).

build_tasks.py builds the note's actor Blueprint (BP_LundenTaskNote, a child of the interaction listener) and its card widget
(committed). This script puts the note into the generated coffee level, because the cup cabinet's door is that level's own
actor ("Coffee cupboard door", which BP_LundenCoffee swings); sync-import.ps1 runs it after build_coffee.py, which copies the
level afresh when its inputs change:
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_task_note.py [--check]
Logs LUNDEN_TASK_NOTE_OK. The note rides on the door like the web's mesh on cabinet.door:
TASK_NOTE.inset off the door's inner face, TASK_NOTE.height of the door's height above its foot and TASK_NOTE.across of its
width from the hinge, rolled TASK_NOTE.tilt about its normal. E reaches the note's pick box only while the cabinet is open
(closed, the door's own grip box stands in front of it, as the web's blocked "Öppna skåpet"); the use target answers through
OnInteractableChanged with the window (WBP_LundenTasks, FromNote), as build_todo_notes.py does for the fridge notes.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = "/Game/Lunden/Tasks"
ACTOR = ROOT + "/BP_LundenTaskNote"
CARD = ROOT + "/WBP_LundenTaskCard"
TAG = "task-note"
USE = "l1007.task-note"
LABEL = "Läs uppdragslappen"  # (the web's verb and name: 'läsa' 'uppdragslappen')
CARD_PX = (512, 626)  # the card's pixels (the web's canvas is 512 x 640, stretched over 0.18 x 0.22 m; 626 keeps the ratio)
CONTRACT = Path(__file__).resolve().parents[1] / "tasks-contract.json"


def spec():
    return json.loads(CONTRACT.read_text(encoding="utf-8"))["note"]


def fingerprint():
    """What the placement depends on (kept as a tag on the note in the level)."""
    digest = hashlib.sha256(json.dumps(spec(), sort_keys=True).encode())
    digest.update(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def placement(coffee):
    """(centre in cm, roll in degrees) of the note with the cabinet shut, from the export's coffee rows."""
    note = spec()
    door, body = coffee["cabinet"]["door"], coffee["cabinet"]["pick"]
    hinge = door["position"]
    centre, half = door["pick"]["centre"], door["pick"]["halfCm"]
    if body["centre"][0] <= centre[0] or centre[1] <= hinge[1]:
        raise RuntimeError("The cup cabinet no longer opens west with its hinge on the north: place the task note again")
    inner = centre[0] + half[0]  # the door's inner face (cupCabinet innerFace.x = P + FT from the hinge)
    width, height = 2 * body["halfCm"][1], 2 * body["halfCm"][2]  # innerFace.width / height: the cabinet's opening
    where = (inner + 100 * note["inset"], hinge[1] + note["across"] * width, hinge[2] + note["height"] * height)
    return where, math.degrees(note["tilt"])


def place(actors, door, coffee):
    """The note, its use target and its pick box, attached to the cabinet door (shut, as the builder places it)."""
    from build_interaction import DOOR, attach, interactable, visibility_pick  # (the editor's modules; build time only)
    import player_parts as pp
    note = spec()
    (x, y, z), roll = placement(coffee)
    w, h = 100 * note["w"], 100 * note["h"]
    turn = u.Rotator(roll=roll, pitch=0, yaw=0)
    holder = actors.spawn_actor_from_class(u.load_class(None, pp.class_path(ACTOR)), u.Vector(x, y, z), turn)
    holder.set_actor_label("Uppdragslappen")
    holder.tags = [u.Name(TAG), u.Name(TAG + ":note"), u.Name(fingerprint())]
    straight = u.Rotator(roll=0, pitch=0, yaw=0)
    target = interactable(actors, u.load_class(None, pp.class_path(DOOR)), USE, 3, (x + 1.2, y, z), straight,
                          TargetOpen=False, Seconds=.1)
    target.set_actor_label(LABEL)
    target.tags = [*target.tags, u.Name(TAG), u.Name(TAG + ":use")]
    pick = visibility_pick(actors, target, LABEL, TAG + ":pick", (x + .9, y, z), (.9, w / 2, h / 2), straight)
    pick.tags = [*pick.tags, u.Name(TAG)]
    for piece in (holder, target):
        for comp in piece.get_components_by_class(u.SceneComponent):
            comp.set_mobility(u.ComponentMobility.MOVABLE)
        attach(piece, door)
    return holder, target, pick


LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_coffee"
DOOR_LABEL = "Coffee cupboard door"  # build_coffee.py's root of the cabinet door's parts


def main(check):
    import player_parts as pp
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    coffee = json.loads((project / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["coffee"]
    if not pp.ASSETS.does_asset_exist(ACTOR):
        raise RuntimeError("Build the tasks first (build_tasks.py makes " + ACTOR + ")")
    loader = u.EditorLoadingAndSavingUtils
    if not loader.load_map(LEVEL):
        raise RuntimeError("Build the coffee level (build_coffee.py) before the task note")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    every = actors.get_all_level_actors()
    doors = [a for a in every if a.get_actor_label() == DOOR_LABEL]
    if len(doors) != 1:
        raise RuntimeError(f"{len(doors)} actors labelled {DOOR_LABEL} in {LEVEL}")
    stamp = fingerprint()
    existing = [a for a in every if a.actor_has_tag(TAG)]
    roles = ("note", "use", "pick")
    exact = len(existing) == len(roles) and all(sum(a.actor_has_tag(TAG + ":" + r) for a in existing) == 1 for r in roles)
    exact = exact and any(a.actor_has_tag(stamp) for a in existing)
    exact = exact and all(a.get_attach_parent_actor() in (doors[0], *existing) for a in existing)
    if not exact:
        if check:
            raise RuntimeError("The coffee level does not hold the current task note: run build_task_note.py")
        for actor in existing:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not remove the previous task note")
        rotation = doors[0].get_actor_rotation()
        if abs(rotation.yaw) > .01 or abs(rotation.pitch) > .01 or abs(rotation.roll) > .01:
            raise RuntimeError(f"The cup cabinet door is not shut in the level ({rotation}): the note is placed shut")
        place(actors, doors[0], coffee)
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        if not loader.save_map(world, LEVEL):
            raise RuntimeError("Could not save " + LEVEL)
        # build_coffee.py's stamp keeps the level's hash, so the next sync would copy the level afresh (without the note)
        # and this script would place it again, every time: the stamp learns the level with the note
        level = project / "Content" / (LEVEL.removeprefix("/Game/") + ".umap")
        coffee_stamp = level.with_name("build-stamp.json")
        if coffee_stamp.is_file():
            kept = json.loads(coffee_stamp.read_text(encoding="utf-8"))
            kept["level"] = hashlib.sha256(level.read_bytes()).hexdigest()
            coffee_stamp.write_text(json.dumps(kept, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    where, roll = placement(coffee)
    u.log(f"LUNDEN_TASK_NOTE at {[round(c, 2) for c in where]} cm, roll {roll:.2f} deg, placed={not exact}")
    u.log(f"LUNDEN_TASK_NOTE_OK check={check}")


if __name__ == "__main__":
    main("--check" in sys.argv[1:])
