"""Place the vehicle models another player rides (#2704, src/ghostprops.js ghostBike / ghostScooter) in the interaction level.

    run-python.ps1 tools/unreal-engine/python/build_peer_rides.py [--check]

Input: measurements.json interaction.peerRides (export-peer-rides.js: the bicycle's zone ghost-bike and the e-scooter's zone
scooter-model with their nodes), both zones imported (import_world.py --zones ghost-bike scooter-model). Generated: in
Level_kvarteret_interaction (tag peer-ride:2704) one hidden StaticMeshActor per vehicle, tagged peer-ride:bike and
peer-ride:scooter. BP_LundenPeer (build_network_peers.py, peer_ride.py) copies its mesh and material from them when a
remote player rides, so the tracked Blueprint needs no reference to the generated models. Ends with LUNDEN_PEER_RIDES_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_scooters as sc  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = sc.LEVEL
LOADER = sc.LOADER
TAG = "peer-ride:2704"
ROLES = (("bike", "peer-ride:bike"), ("scooter", "peer-ride:scooter"))
HIDDEN_AT = (0.0, 0.0, -10000.0)  # out of sight under the world; hidden in game anyway


def build(check=False):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["peerRides"]
    models = {role: sc.model(spec[role]) for role, _ in ROLES}
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode() + Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
    stamp.update(json.dumps({role: [mesh.get_path_name(), [m.get_path_name() if m else None for m in mats]]
                             for role, (mesh, mats) in models.items()}, sort_keys=True).encode())
    digest = stamp.hexdigest()
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the stock world interaction level before adding the peer ride models")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    exact = len(current) == len(ROLES) and all(a.actor_has_tag(digest) for a in current)
    if not exact:
        if check:
            raise RuntimeError("The interaction level must hold the current peer ride models: run build_peer_rides.py")
        for actor in current:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old peer ride models")
        for role, tag in ROLES:
            mesh, materials = models[role]
            actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*HIDDEN_AT), u.Rotator(0, 0, 0))
            if not actor:
                raise RuntimeError("Could not place the peer ride model " + role)
            actor.set_actor_label(f"Annan spelares {'cykel' if role == 'bike' else 'elsparkcykel'} (mall)")
            actor.tags = [u.Name(TAG), u.Name(tag), u.Name(digest)]
            component = actor.static_mesh_component
            component.set_static_mesh(mesh)
            for slot, material in enumerate(materials):
                component.set_material(slot, material)
            component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            component.set_editor_property("cast_shadow", False)
            actor.set_actor_hidden_in_game(True)
        if not LOADER.save_map(world, LEVEL):
            raise RuntimeError("Could not save the peer ride models")
    u.log(f"LUNDEN_PEER_RIDES_OK digest={digest[:16]} check={check}")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
