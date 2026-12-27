"""Place the vehicle models another player rides (#2704, src/ghostprops.js ghostBike / ghostScooter) in the interaction level.

    run-python.ps1 tools/unreal-engine/python/build_peer_rides.py [--check]

Input: measurements.json interaction.peerRides (export-peer-rides.js: the bicycle's zone ghost-bike and the e-scooter's zone
scooter-model with their nodes), both zones imported (import_world.py --zones ghost-bike scooter-model). Generated: in
Level_kvarteret_interaction (tag peer-ride:2704) one hidden StaticMeshActor per vehicle, tagged peer-ride:bike and
peer-ride:scooter. BP_LundenPeer (build_network_peers.py, peer_ride.py) copies its mesh and material from them when a
remote player rides, so the tracked Blueprint needs no reference to the generated models. Ends with LUNDEN_PEER_RIDES_OK.

#3045: the bicycle turns its wheels, crank and pedals under its rider (ghostprops.js ghostBike's bikeshader.js parts), so
its model is cut as the parked bikes' are (bicycle_parts.py, #3033) into the fixed frame (tag peer-ride:bike) and one
template per turning part (peer-ride:bike:rear, :front, :crank, :pedal-up, :pedal-down; meshes in
/Game/Lunden/Generated/PeerRides). The ghost's two orange rim reflectors sit off the hub, so a small piece wholly inside a
wheel's rim and in the wheel's plane goes with that wheel (the web's 'spokes' kind turns them by x alone).
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_scooters as sc  # noqa: E402
import bicycle_parts as cut  # noqa: E402

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
LEVEL = sc.LEVEL
LOADER = sc.LOADER
TAG = "peer-ride:2704"
ROLES = (("bike", "peer-ride:bike"), ("scooter", "peer-ride:scooter"))
HIDDEN_AT = (0.0, 0.0, -10000.0)  # out of sight under the world; hidden in game anyway
PARTS = "/Game/Lunden/Generated/PeerRides"
TURNING = ("rear", "front", "crank", "pedal-up", "pedal-down")
RIM_CM = 36.0  # a reflector piece lies within the tyre's 35 cm (bikeVertexParts: within 0.36 m of a hub)
SMALL_CM = 6.0  # … and is small (the reflector is a 4 x 5 x 1.6 cm block)


def classify(mesh):
    """{class: [triangle index]} of the ghost bike's mesh in its own frame (cm: X forward, Y right, Z up)."""
    desc = mesh.get_static_mesh_description(0)
    positions = [(p.x, p.z, p.y) for p in (desc.get_vertex_position(u.VertexID(i)) for i in range(desc.get_vertex_count()))]
    groups, triangles, points = cut.pieces(desc, positions)
    out = {}
    for tris in groups.values():
        corners = [points[c] for c in {c for t in tris for c in triangles[t]}]
        kind = cut.classify_piece(corners)
        if kind == "fixed":
            xs, ys, zs = zip(*corners)
            small = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) < SMALL_CM
            for name, hx in cut.HUBS.items():
                if small and max(abs(z) for z in zs) < cut.WHEEL_HALF_WIDTH and all(
                        math.hypot(x - hx, y - cut.HUB_Y) < RIM_CM for x, y in zip(xs, ys)):
                    kind = name
        out.setdefault(kind, []).extend(tris)
    return out


def bike_parts(mesh, check):
    """[(role, tag, mesh)]: the fixed frame and the five turning parts of the ghost bike, each its own mesh."""
    classes = classify(mesh)
    missing = [k for k in TURNING if k not in classes]
    if missing:
        raise RuntimeError(f"The ghost bike has no {missing} piece: {sorted(classes)}")
    u.log(f"LUNDEN_PEER_RIDES cut {', '.join(f'{k} {len(v)}' for k, v in sorted(classes.items()))}")
    return [(kind, "peer-ride:bike" if kind == "fixed" else "peer-ride:bike:" + kind,
             cut.build_mesh(mesh, f"{PARTS}/SM_LundenPeerBike_{kind.replace('-', '_')}", sorted(classes[kind]), check))
            for kind in ("fixed",) + TURNING]


def build(check=False):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"]["peerRides"]
    models = {role: sc.model(spec[role]) for role, _ in ROLES}
    stamp = hashlib.sha256(json.dumps(spec, sort_keys=True).encode() + Path(__file__).read_bytes().replace(b"\r\n", b"\n")
                           + Path(cut.__file__).read_bytes().replace(b"\r\n", b"\n"))
    stamp.update(json.dumps({role: [mesh.get_path_name(), [m.get_path_name() if m else None for m in mats]]
                             for role, (mesh, mats) in models.items()}, sort_keys=True).encode())
    digest = stamp.hexdigest()
    world = LOADER.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the stock world interaction level before adding the peer ride models")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    current = [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]
    exact = len(current) == len(ROLES) + len(TURNING) and all(a.actor_has_tag(digest) for a in current)
    if not exact:
        if check:
            raise RuntimeError("The interaction level must hold the current peer ride models: run build_peer_rides.py")
        bike_mesh, bike_materials = models["bike"]
        templates = [(f"Annan spelares cykel{'' if kind == 'fixed' else ' ' + kind} (mall)", tag, part, bike_materials)
                     for kind, tag, part in bike_parts(bike_mesh, check)]
        templates.append(("Annan spelares elsparkcykel (mall)", "peer-ride:scooter", *models["scooter"]))
        for actor in [a for a in actors.get_all_level_actors() if a.actor_has_tag(TAG)]:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the old peer ride models")
        for label, tag, mesh, materials in templates:
            actor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*HIDDEN_AT), u.Rotator(0, 0, 0))
            if not actor:
                raise RuntimeError("Could not place the peer ride model " + label)
            actor.set_actor_label(label)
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
