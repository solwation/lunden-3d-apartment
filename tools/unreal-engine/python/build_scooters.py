"""Install the web's rental e-scooters (#2703, src/scooters.js) on the pavements round the block, rideable with the
bicycle's ride (#2357, #2702: build_yard_bicycle.py, yard_bicycle_ride.py) and the scooter's own speed profile.

    run-python.ps1 tools/unreal-engine/python/build_scooters.py [--check]

Inputs: measurements.json interaction.scooters (export-scooters.js: the model zone, every scooter's home, yaw and pick by
the web's own placement, the untuned profile with the bicycle's hull), the imported model zone (import_world.py --zones
scooter-model), scooter-contract.json (scooter-contract.mjs: the speed fixtures and view) and bicycle-contract.json (the
wheel base and ground contact the web scooter shares with the bicycle). Generated: BP_LundenScooter
(/Game/Lunden/Generated/Scooters) and, in Level_kvarteret_interaction (tag scooter:2703), per scooter its parked model,
the ride copy, the pose, the parked body, the E pick and the controller. E with the view on a scooter mounts it where it
stands (no rack: the web's extraction starts at distance 0); W/S, A/D ride it at the scooter's motor, cap and brake; a
held thing is stowed and comes back after the dismount; E puts the rider down beside it and it stays there until the
level loads again. #3040 (scooter_ride.py): the scooter takes off over crests with its own launch speed and lift, a big
jump slows its ride down and shows the chase camera, the speedometer shows while riding, and the eye stands at
SCOOTER.eye. Ends with LUNDEN_SCOOTERS_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import yard_bicycle_ride as ride  # noqa: E402
import build_yard_bicycle as yb  # noqa: E402
import scooter_ride  # noqa: E402
from build_interaction import DOOR, KIND_BUTTON, attach, box, interactable, visibility_pick, yaw  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
BLUEPRINT = "/Game/Lunden/Generated/Scooters/BP_LundenScooter"
TAG = "scooter:2703"
ALL = "scooter:controller"
STAMP = "Lunden.Scooters"
CONTRACT = REPO / "tools/unreal-engine/scooter-contract.json"
LEVEL = yb.LEVEL
ASSETS, LOADER = u.EditorAssetLibrary, u.EditorLoadingAndSavingUtils
PICK_HALF = (40, 40, 40)  # cm (#3040: covers the hatch 30 cm ahead, 88 cm up, in any heading; the web's pick is 115 x 110 x 50 cm)


def model(spec):
    level = f"/Game/Lunden/Generated/{spec['zone']}/Level_{spec['zone']}"
    if not LOADER.load_map(level):
        raise RuntimeError("Import the scooter model zone first (import_world.py --zones scooter-model)")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    found = next((a for a in actors if a.get_name() == spec["node"] and isinstance(a, u.StaticMeshActor)), None)
    mesh = found.static_mesh_component if found else None
    if not mesh or not mesh.static_mesh:
        raise RuntimeError(f"No imported {spec['node']} in {level}")
    return mesh.static_mesh, [mesh.get_material(i) for i in range(mesh.get_num_materials())]


def place(actors, row, motion, cls, mesh, materials, digest):
    label = f"Elsparkcykel {row['id']}"
    tag = lambda role: f"scooter:{row['id']}:{role}"  # noqa: E731
    turn = yaw(row["yaw"])
    pose = yb.marked(actors.spawn_actor_from_class(u.TriggerBox, u.Vector(*row["home"]), turn), label + " pose", tag("pose"))
    pose.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    pose.set_actor_enable_collision(False)
    x, y, z = row["home"]
    half_length = max(-motion["rear"], motion["front"]) + motion["radius"]
    parking = box(actors, pose, label + " collision", tag("parking"), (x, y, z + 49), (half_length, motion["radius"], 47), turn)
    yb.marked(parking, label + " collision", tag("body"))
    shape = parking.get_component_by_class(u.BoxComponent)
    shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    shape.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
    parking.set_actor_enable_collision(True)  # (a parked scooter is solid to walk into, the web's footprint)
    made = []
    for role, hidden in (("parked", False), ("ride", True)):
        actor = yb.marked(actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*row["home"]), turn), f"{label} {role}", tag(role))
        component = actor.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(mesh)
        for slot, material in enumerate(materials):
            component.set_material(slot, material)
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        actor.set_actor_hidden_in_game(hidden)
        made.append(actor)
    parked, copy = made
    # the parked scooter stands on the pavement: the pawn walks round it (the web's parked footprint)
    parked.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    attach(copy, pose)
    button = u.load_class(None, pp.class_path(DOOR))
    use = interactable(actors, button, row["id"], KIND_BUTTON, row["pick"], yaw(0), TargetOpen=False, Seconds=.1)
    yb.marked(use, "Köra", tag("use"))
    # #3040: as wide as the web's pick round the stem and its hatch (hatch.forwardCm ahead at hatch.upCm), square so it
    # need not turn with the scooter (view_and_dismount moves it without turning it)
    pick = visibility_pick(actors, use, "Köra | E", tag("pick"), row["pick"], PICK_HALF, yaw(0))
    yb.marked(pick, "Köra | E", tag("pick-surface"))
    ctl = yb.marked(actors.spawn_actor_from_class(cls, u.Vector(*row["home"])), label, ALL)
    ctl.tags = [*ctl.tags, u.Name(f"scooter:{row['id']}"), u.Name(digest)]
    ctl.set_editor_properties({"Bike": pose, "Pick": pick, "Parking": parking, "RideParts": [copy], "PartTags": [tag("parked")],
                               "Feet": u.Vector(*row["home"]), "Heading": row["yaw"], "UseId": row["id"],
                               "Departure": u.Vector(*row["home"])})
    return 7


def build(check=False):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["scooters"]
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    mesh, materials = model(spec)
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    for path in (CONTRACT, yb.CONTRACT, Path(__file__), Path(yb.__file__), Path(ride.__file__), Path(scooter_ride.__file__), Path(ride.peer_bell.__file__)):
        stamp.update(path.read_bytes().replace(b"\r\n", b"\n"))
    stamp.update(yb.ride_crash.stamp_bytes())  # #3486
    stamp.update(scooter_ride.jump_view.stamp_bytes())  # #3537
    stamp.update(json.dumps([mesh.get_path_name(), [m.get_path_name() if m else None for m in materials]]).encode())
    digest = stamp.hexdigest()
    yb.use_blueprint(BLUEPRINT, TAG, STAMP, contract["view"]["pitchDeg"], contract)
    cls = yb.build_class({"motion": spec["motion"]}, digest, check)
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the stock world interaction level before adding the scooters")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    mounts = [a for a in current if a.actor_has_tag(ALL)]
    expected = 7 * len(spec["scooters"])
    exact = len(current) == expected and len(mounts) == len(spec["scooters"]) and all(m.actor_has_tag(digest) and m.get_class() == cls for m in mounts)
    if not exact:
        if check:
            raise RuntimeError("The ordinary world interaction level must hold the exact scooters: run build_scooters.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old scooters")
        placed = sum(place(actors, row, spec["motion"], cls, mesh, materials, digest) for row in spec["scooters"])
        if placed != expected:
            raise RuntimeError(f"Placed {placed} scooter actors, expected {expected}")
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the scooters")
    u.log(f"LUNDEN_SCOOTERS_OK scooters={len(spec['scooters'])} digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
