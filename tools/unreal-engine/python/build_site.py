"""#2280: build the ground's derived collision sub-level for the world map from the #2245 import.

    run-python.ps1 tools/unreal-engine/python/build_site.py [<export dir>] [--force]

The ground round Kv. Lunden is imported as the zones l1007-entre (#2279: the street in front of L1007 incl. START),
gard (the courtyard) and omgivning (the terrain, streets and the Höje å valley); their levels belong to
import_world.py and are never edited here. The terrain is the web's own triangle mesh (`site-terrain-*`, cut by zone),
not an Unreal Landscape, so the ground is the web's ground vertex for vertex.

The imported meshes cannot carry the player: their BodySetup has no simple shape (their complex collision was also
single-sided until importer version 6, #2299, and the simplified Nanite fallback until version 5, #2298). This builder
therefore writes /Game/Lunden/Generated/SiteWorld/Level_site_collision, which compose_world.py streams next to the
zones: for every walkable node that the export lists in measurements.json `ground.collision` (terrain, asphalt,
paving, park paths, the road bridge's asphalt, the timber bridge, the bus platform) a copy of its imported mesh with
Nanite off (the full mesh), complex-as-simple and double-sided collision, placed with the imported actor's transform
and hidden in game. #2604 adds simple blockers around courtyard seating, the swing frame and the two bus shelters
from `spawn.rest.outdoorBlockers`. The water surface, kerbs and parked cars get no collision here. #2789: the lift
shafts are cut out of these copies (lift_shafts.py), so a car rising from the basement does not meet the ground.

The folder is SiteWorld, next to L1007World: Generated/<zone>/ belongs to the importer. Nothing here is versioned
(Content/Lunden/Generated/ is ignored). The build is skipped when the zones' import fingerprints, the collision list,
this script and every output package are unchanged. The optional mallards (#2345) load with this level and
add their independent skeletal assets plus their sampled local route to the build inputs. The local boule court
(#2350) adds a generated game actor and a scoreboard over the imported courtyard lectern.
The local river swim actor (#2358) uses the exported reach in the same streamed world. The paddock's two ponies
(#2658, paddock_ponies.py) follow their sampled web day here too, with their own skeletal zones as build inputs; #2659
adds their hearts and the versioned BP_LundenPaddockPony that the hand pets.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_world import clear_zone, glb_json, node_extras  # noqa: E402
import lift_shafts  # noqa: E402  #2789
from prepare_nanite_materials import static_mesh_editor  # noqa: E402  set_editor_property leaves the fallback (#2297)
import river_ducks  # noqa: E402
import paddock_ponies  # noqa: E402
import hedgehogs  # noqa: E402
import squirrels  # noqa: E402
import small_birds  # noqa: E402
import river_fish  # noqa: E402
import river_habitat  # noqa: E402
import river_swim  # noqa: E402
import river_dive  # noqa: E402
import slide_ride  # noqa: E402
import slope_slide  # noqa: E402
import courtyard_boule  # noqa: E402
import pad_input  # noqa: E402
import boule_physics  # noqa: E402
import boule_rules  # noqa: E402
import boule_shared  # noqa: E402

FOLDER = "/Game/Lunden/Generated/SiteWorld"
EDGE_THICK, EDGE_BOTTOM, EDGE_TOP = 100.0, -5000.0, 50000.0  # cm: half thickness and height span (*guess*: over the jetpack)
TARGET = FOLDER + "/Level_site_collision"
ZONES = ("l1007-entre", "gard", "omgivning")
TAGS = ["kind:collision", "derived:site-collision"]

content = Path(u.Paths.project_content_dir())
out_dir = content / "Lunden/Generated/SiteWorld"
stamp_path = out_dir / "build-stamp.json"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_sha(path):
    # line endings normalised, so a CRLF (autocrlf) checkout hashes the script like LF (#2309)
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def birdcalls_sha():
    """#2345: the calls' part of audio-params.json (bird_calls.py's ranges, kinds and rates)."""
    params = json.loads((Path(__file__).resolve().parents[1] / "audio-params.json").read_text(encoding="utf-8"))
    return hashlib.sha256(json.dumps(params.get("birdCalls"), sort_keys=True).encode()).hexdigest()


def package_files():
    return sorted(p for p in out_dir.rglob("*") if p.suffix in (".umap", ".uasset"))


def level(zone):
    return f"/Game/Lunden/Generated/{zone}/Level_{zone}"


def collision_rows(export_dir):
    measurements = json.loads((Path(export_dir) / "measurements.json").read_text(encoding="utf-8"))
    ground = measurements.get("ground")
    if not ground or not ground.get("collision"):
        raise RuntimeError("measurements.json has no `ground.collision`: export with the zones gard and omgivning (#2280)")
    return (ground["collision"], measurements["spawn"].get("rest", {}).get("outdoorBlockers", []),
            measurements["site"].get("riverDucks"), measurements["site"].get("riverSwim"),
            measurements["site"].get("paddockPonies"), measurements["site"].get("squirrels"), measurements["site"].get("riverFish"),
            measurements["site"].get("riverHabitat"), measurements["vegetation"]["trunkCollision"]["walk"],
            measurements["site"].get("smallBirds"), measurements["site"].get("hedgehogs"))


def inputs(collision, blockers, ducks, swim, ponies=None, animals=None, fish=None, habitat=None, edge=None, birds=None, spiny=None):
    stamps = {}
    for zone in ZONES:
        path = content / f"Lunden/Generated/{zone}/import-stamp.json"
        if not path.exists():
            raise RuntimeError(f"Zone {zone} is not imported: run import_world.py --zones {','.join(ZONES)}")
        stamp = json.loads(path.read_text(encoding="utf-8"))
        stamps[zone] = {"fingerprint": stamp["contentFingerprint"], "glb": stamp["export"]["sha256"]}
    listed = hashlib.sha256(json.dumps([collision, blockers], sort_keys=True).encode()).hexdigest()
    wanted = {"zones": stamps, "collision": listed, "builder": text_sha(__file__), "engine": u.SystemLibrary.get_engine_version()}
    wanted["walkEdge"] = edge
    wanted["courtyardBoule"] = {Path(module.__file__).stem: text_sha(module.__file__)
                                for module in (courtyard_boule, boule_physics, boule_rules, boule_shared, pad_input)}
    wanted["courtyardBoule"]["contract"] = text_sha(courtyard_boule.CONTRACT_FILE)
    if ducks:
        wanted["riverDucks"] = {
            "route": hashlib.sha256(json.dumps(ducks, sort_keys=True).encode()).hexdigest(),
            "builder": text_sha(river_ducks.__file__),
            "feed": {Path(m.__file__).stem: text_sha(m.__file__) for m in (river_ducks.duck_audio, river_ducks.say_hud, river_ducks.duck_wake, river_ducks.paddock_ponies, river_ducks.duck_lure, river_ducks.clip_fade)},  # #2939, #2940, #2943, #3179, #3194
            "models": {zone: sha(content / f"Lunden/Generated/{zone}/import-stamp.json") for zone in river_ducks.ZONES},
        }
    if animals:
        wanted["squirrels"] = {
            "day": hashlib.sha256(json.dumps(animals, sort_keys=True).encode()).hexdigest(),
            "builder": text_sha(squirrels.__file__),
            "share": text_sha(squirrels.squirrel_share.__file__),  # #2946
            "scare": text_sha(squirrels.squirrel_scare.__file__),  # #2947
            "feed": text_sha(squirrels.squirrel_feed.__file__),  # #2947: the lure and the feeding
            "motion": text_sha(squirrels.squirrel_motion.__file__),  # #2954
            "carry": text_sha(squirrels.squirrel_carry.__file__),  # #2947: the carried nut
            "models": {zone: sha(content / f"Lunden/Generated/{zone}/import-stamp.json") for zone in squirrels.zones(animals)},
        }
    if spiny:  # #3581
        wanted["hedgehogs"] = {
            "rows": hashlib.sha256(json.dumps(spiny, sort_keys=True).encode()).hexdigest(),
            "builder": [text_sha(hedgehogs.__file__), text_sha(hedgehogs.clip_fade.__file__)],
            "models": sha(content / f"Lunden/Generated/{spiny['zone']}/import-stamp.json"),
        }
    if birds:  # #2945
        wanted["smallBirds"] = {
            "loops": hashlib.sha256(json.dumps(birds, sort_keys=True).encode()).hexdigest(),
            "builder": text_sha(small_birds.__file__),
            "gulls": text_sha(small_birds.gulls.__file__),
            "calls": [text_sha(small_birds.bird_calls.__file__), birdcalls_sha()],  # #2345
            "models": sha(content / f"Lunden/Generated/{small_birds.ZONE}/import-stamp.json"),
        }
    if fish:
        wanted["riverFish"] = {
            "loop": hashlib.sha256(json.dumps(fish, sort_keys=True).encode()).hexdigest(),
            "builder": text_sha(river_fish.__file__),
            "catch": text_sha(river_fish.river_fish_catch.__file__),  # #2965
            "shark": text_sha(river_fish.river_shark.__file__),  # #2965
            "feed": [text_sha(river_fish.river_fish_feed.__file__), text_sha(river_fish.river_fish_feed.CONTRACT_FILE)],  # #2969
            "models": sha(content / f"Lunden/Generated/{river_fish.ZONE}/import-stamp.json"),
        }
    if habitat:
        wanted["riverHabitat"] = {
            "rows": hashlib.sha256(json.dumps(habitat, sort_keys=True).encode()).hexdigest(),
            "builder": text_sha(river_habitat.__file__),
            "models": sha(content / f"Lunden/Generated/{river_habitat.ZONE}/import-stamp.json"),
        }
    if swim:
        wanted["riverSwim"] = {"reach": swim, "builder": text_sha(river_swim.__file__), "frame": text_sha(river_swim.river_frame.__file__),  # #3335
                               "dive": [text_sha(river_dive.__file__), text_sha(river_dive.CONTRACT_FILE),
                                        text_sha(river_dive.dive_audio.__file__), text_sha(river_dive.say_hud.__file__)],
                               "sharkBite": [text_sha(river_swim.river_shark_bite.__file__), text_sha(river_swim.river_shark_bite.CONTRACT_FILE),
                                             text_sha(river_swim.river_shark_attack.__file__)],
                               "feed": text_sha(river_swim.river_fish_feed.__file__),
                               "drift": [text_sha(river_swim.river_drift_under.__file__), text_sha(river_swim.river_drift_under.CONTRACT_FILE)]}  # #2706, #3035, #2965, #2969
    wanted["slideRide"] = [text_sha(slide_ride.__file__), text_sha(slide_ride.CONTRACT_FILE)]  # #2708
    wanted["slopeSlide"] = [text_sha(slope_slide.__file__), text_sha(slope_slide.CONTRACT_FILE)]  # #3043
    if ponies:
        wanted["paddockPonies"] = {
            "route": hashlib.sha256(json.dumps(ponies, sort_keys=True).encode()).hexdigest(),
            "builder": [text_sha(source) for source in paddock_ponies.SOURCES],  # #2659: and the whinny's baker
            "models": {zone: sha(content / f"Lunden/Generated/{zone}/import-stamp.json") for zone in paddock_ponies.zones(ponies)},
        }
    return wanted


def unchanged(wanted):
    if not stamp_path.exists():
        return False
    old = json.loads(stamp_path.read_text(encoding="utf-8"))
    files = {p.relative_to(out_dir).as_posix(): sha(p) for p in package_files()}
    return old.get("inputs") == wanted and old.get("files") == files and files


def collect(collision):
    """The walkable actors' transforms and meshes, read from each imported zone level as plain values."""
    found = []
    for zone in ZONES:
        ids = [c["id"] for c in collision if c["zone"] == zone]
        if not ids:
            continue
        if not u.EditorLoadingAndSavingUtils.load_map(level(zone)):
            raise RuntimeError(f"Missing {level(zone)}: run import_world.py --zones {zone} first")
        actors = {a.get_name(): a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()}
        for node in ids:
            a = actors.get(node)
            if not a or not isinstance(a, u.StaticMeshActor):
                raise RuntimeError(f"Missing imported ground actor {node} in {level(zone)}")
            found.append((zone, node, a.get_actor_transform(), a.static_mesh_component.static_mesh.get_path_name()))
    return found


def walk_edge(box):
    """#2927: the web's outer wall (src/config.js WALK, web metres) as four unseen boxes (centre, extent in cm) that only
    stop pawns. Without it the player walks off the drawn terrain, whose far surroundings have no ground collision."""
    x0, x1, y0, y1 = (100.0 * box[k] for k in ("x0", "x1", "z0", "z1"))
    t, cx, cy = EDGE_THICK, (x0 + x1) / 2, (y0 + y1) / 2
    long_x, long_y = (x1 - x0) / 2 + 2 * t, (y1 - y0) / 2 + 2 * t
    z, height = (EDGE_TOP + EDGE_BOTTOM) / 2, (EDGE_TOP - EDGE_BOTTOM) / 2
    return {"west": ((x0 - t, cy, z), (t, long_y, height)), "east": ((x1 + t, cy, z), (t, long_y, height)),
            "north": ((cx, y0 - t, z), (long_x, t, height)), "south": ((cx, y1 + t, z), (long_x, t, height))}


def build(found, blockers, ducks, scoreboard, swim, ponies=None, animals=None, fish=None, habitat=None, edge=None, birds=None,
          shafts=None, spiny=None):
    tools = u.AssetToolsHelpers.get_asset_tools()
    assets = u.EditorAssetLibrary
    clear_zone("SiteWorld")
    world = u.EditorLoadingAndSavingUtils.new_blank_map(False)
    if not world:
        raise RuntimeError("Cannot create a blank map")
    spawner = u.get_editor_subsystem(u.EditorActorSubsystem)
    triangles = 0
    for zone, node, transform, mesh_path in found:
        target = "Collision_" + node
        mesh = tools.duplicate_asset(target, FOLDER, assets.load_asset(mesh_path))
        if not mesh:
            raise RuntimeError(f"Cannot copy {mesh_path}")
        nanite = mesh.get_editor_property("nanite_settings")
        if nanite.get_editor_property("enabled"):  # the full mesh, not the Nanite fallback (#2298)
            nanite.set_editor_property("enabled", False)
            static_mesh_editor().set_nanite_settings(mesh, nanite, True)  # rebuilds the render data now
        cut = lift_shafts.carve(mesh, transform, shafts)  # #2789
        if cut:
            u.log(f"LUNDEN_SITE_SHAFT {node}: {cut} triangles clipped")
        body = mesh.get_editor_property("body_setup")
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        body.set_editor_property("double_sided_geometry", True)  # not dependent on the import's winding (#2299)
        try:
            triangles += mesh.get_num_triangles(0)
        except Exception:  # (not exposed in every engine build; the count is only reported)
            pass
        if not assets.save_loaded_asset(mesh, only_if_is_dirty=False):
            raise RuntimeError(f"Cannot save {FOLDER}/{target}")
        actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0))
        actor.set_actor_label("Site collision " + node)
        comp = actor.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_collision_profile_name("BlockAll")
        actor.set_actor_hidden_in_game(True)
        actor.tags = [u.Name(t) for t in TAGS + ["zone:" + zone, "source:" + node]]
        actor.set_actor_transform(transform, False, False)
    if blockers:
        cube = assets.load_asset("/Engine/BasicShapes/Cube.Cube")  # simple 100 cm cube
        for box in blockers:
            actor = spawner.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*box["centre"]["unreal"]),
                                                   u.Rotator(yaw=box["yaw"]))
            actor.set_actor_label("Outdoor seat collision " + box["id"])
            comp = actor.static_mesh_component
            comp.set_static_mesh(cube)
            comp.set_collision_profile_name("BlockAll")
            actor.set_actor_scale3d(u.Vector(*(v / 50 for v in box["extentCm"])))
            actor.set_actor_hidden_in_game(True)
            actor.tags = [u.Name(t) for t in ("kind:collision", "derived:outdoor-rest-collision", "source:" + box["id"])]
    for side, (centre, extent) in walk_edge(edge).items():
        actor = spawner.spawn_actor_from_class(u.TriggerBox, u.Vector(*centre))
        actor.set_actor_label("Walk edge " + side)
        comp = actor.get_component_by_class(u.BoxComponent)
        comp.set_box_extent(u.Vector(*extent))
        comp.set_collision_profile_name("InvisibleWall")  # static; Visibility and Camera pass
        comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        comp.set_collision_response_to_channel(u.CollisionChannel.ECC_PAWN, u.CollisionResponseType.ECR_BLOCK)
        comp.set_editor_property("generate_overlap_events", False)
        actor.tags = [u.Name(t) for t in ("kind:collision", "derived:walk-edge", "walk-edge:" + side)]
    river_ducks.build(ducks, FOLDER, spawner)
    paddock_ponies.build(ponies, FOLDER, spawner)
    squirrels.build(animals, FOLDER, spawner)
    hedgehogs.build(spiny, FOLDER, spawner)
    small_birds.build(birds, FOLDER, spawner)
    river_fish.build(fish, FOLDER, spawner)
    river_habitat.build(habitat, FOLDER, spawner)
    courtyard_boule.build(FOLDER, spawner, scoreboard)
    if swim:
        river_swim.build(swim, spawner, fish)
    slide_ride.build(spawner)  # #2708
    slope_slide.build(spawner)  # #3043
    if not u.EditorLoadingAndSavingUtils.save_map(world, TARGET):
        raise RuntimeError("Cannot save " + TARGET)
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    return triangles


def main(argv):
    args = [a for a in argv if a and a != "--force"]
    export_dir = args[0] if args else os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()), "Import")
    collision, blockers, ducks, swim, ponies, animals, fish, habitat, edge, birds, spiny = collision_rows(export_dir)
    wanted = inputs(collision, blockers, ducks, swim, ponies, animals, fish, habitat, edge, birds, spiny)
    lifts = json.loads((Path(export_dir) / "measurements.json").read_text(encoding="utf-8")).get("interaction", {}).get("lifts")
    shafts = lift_shafts.shafts(lifts, lambda zone: glb_json(Path(export_dir) / f"{zone}.glb"))  # #2789
    wanted["liftShafts"] = {"boxes": shafts, "builder": text_sha(lift_shafts.__file__)}
    if "--force" not in argv and unchanged(wanted):
        u.log(f"LUNDEN_SITE_BUILD skipped, unchanged since the imports of {', '.join(ZONES)}")
    else:
        found = collect(collision)
        scoreboard = [ident for ident, extras in node_extras(Path(export_dir) / "gard.glb").items()
                      if extras.get("name") == "boule-scoreboard"]
        if len(scoreboard) != 1:
            raise RuntimeError(f"Expected one courtyard boule scoreboard, found {len(scoreboard)}")
        triangles = build(found, blockers, ducks, scoreboard[0], swim, ponies, animals, fish, habitat, edge, birds, shafts, spiny)
        files = {p.relative_to(out_dir).as_posix(): sha(p) for p in package_files()}
        stamp_path.write_text(json.dumps({"inputs": wanted, "files": files}, indent=1, sort_keys=True) + "\n",
                              encoding="utf-8")
        u.log(f"LUNDEN_SITE_BUILD {TARGET}: {len(found)} walkable meshes with complex collision ({triangles} triangles) "
              f"from {', '.join(ZONES)}, {len(blockers)} outdoor seat blockers, {len(files)} packages")
    courtyard_boule.check_board_material(FOLDER)
    u.log("LUNDEN_SITE_BUILD_OK")


main([a for a in sys.argv[1:] if a])
