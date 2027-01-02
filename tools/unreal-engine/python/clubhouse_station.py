"""#3096: SPEL's racing chairs, desk parts, LED lines and game emblems as the web builds them (build_clubhouse.py calls `install`).

tools/unreal-engine/spel-furniture.json (spel-furniture.mjs) holds two meshes: a gaming station in its own frame, placed
four times, and the wall decor of the whole room. Each triangle's UV points at its colour in a small palette picture
(clubhouse-textures/<model>_<place>.png, alpha = glows), so a station is one draw call in M_LundenClubPalette. The meshes
have no collision: the chair's plain boxes stay as hidden rows (`hidden` in export-clubhouse.js) and stop the player.
"""
import base64
import hashlib
import json
from pathlib import Path
import struct

import unreal as u

import asset_reuse
import clubhouse_panels as panels

ASSETS = u.EditorAssetLibrary
SOURCE = Path(__file__).resolve().parents[1] / "spel-furniture.json"
FOLDER = "/Game/Lunden/Generated/Clubhouse/Stations"
MATERIAL = panels.FOLDER + "/M_LundenClubPalette"
FLAG = "Lunden.ClubhouseStation"
VERSION = "1"
TAG = "clubhouse:station"


def load():
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def places(data):
    """[(model, place)] of every actor."""
    return [(model, place) for model in data["models"] for place in model["places"]]


def unpack(model):
    """(positions in cm, normals, triangles, each triangle's colour column) from the packed numbers."""
    def numbers(key, code):
        raw = base64.b64decode(model[key], validate=True)
        return struct.unpack(f"<{len(raw) // struct.calcsize(code)}{code}", raw)

    def threes(values, scale):
        return [tuple(v * scale for v in values[i:i + 3]) for i in range(0, len(values), 3)]

    index = numbers("index", "H")
    columns = [column for column, slot in enumerate(model["slots"]) for _ in range(slot["triangles"])]
    triangles = [index[i:i + 3] for i in range(0, len(index), 3)]
    points, normals = threes(numbers("position", "h"), model["step"]), threes(numbers("normal", "b"), 1 / 127)
    if not len(points) == len(normals) == model["vertices"] or not len(triangles) == len(columns) == model["triangles"]:
        raise RuntimeError("spel-furniture.json is damaged: run spel-furniture.mjs")
    return points, normals, triangles, columns


def mesh(model, columns):
    path = f"{FOLDER}/SM_Club{model['name']}"
    stamp = hashlib.sha256((VERSION + str(columns) + json.dumps(model, sort_keys=True)).encode()).hexdigest()
    old = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if isinstance(old, u.StaticMesh) and ASSETS.get_metadata_tag(old, FLAG) == stamp:
        return old
    points, normals, triangles, column = unpack(model)
    sm = asset_reuse.fresh_mesh(path)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_slot_name=u.Name("surface"))])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, u.Name("surface"))
    corners = {}

    def corner(i, c):  # (a vertex belongs to one colour: the generator never shares one between two)
        if i not in corners:
            vertex = desc.create_vertex()
            desc.set_vertex_position(vertex, u.Vector(*points[i]))
            made = desc.create_vertex_instance(vertex)
            if hasattr(desc, "set_vertex_instance_normal"):
                desc.set_vertex_instance_normal(made, u.Vector(*normals[i]))
            desc.set_vertex_instance_uv(made, u.Vector2D((c + 0.5) / columns, 0.5))
            corners[i] = made
        return corners[i]

    for triangle, c in zip(triangles, column):
        desc.create_triangle(group, [corner(i, c) for i in triangle])
    sm.build_from_static_mesh_descriptions([desc], False, False)
    ASSETS.set_metadata_tag(sm, FLAG, stamp)
    panels.save(sm)
    return sm


def install(actors, mark):
    data = load()
    made = places(data)
    pictures = [panels.texture(f"{model['name']}_{place['name']}", palette=True) for model, place in made]
    parent = panels.master(MATERIAL, True, pictures[0], glow=True, mesh_uv=True)
    meshes = {model["name"]: mesh(model, data["columns"]) for model in data["models"]}
    for (model, place), picture in zip(made, pictures):
        name = f"{model['name']}_{place['name']}"
        actor = mark(actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*place["at"]), u.Rotator(pitch=0, yaw=place["yaw"], roll=0)),
                     f"Clubhouse {name}", TAG)
        component = actor.static_mesh_component
        component.set_static_mesh(meshes[model["name"]])
        component.set_material(0, panels.instance(parent, name, picture))
        component.set_collision_profile_name("NoCollision")
    return len(made)


def check(available):
    """--check: every place has its actor with the mesh and a palette."""
    found = {a.get_actor_label(): a for a in available if a.actor_has_tag(TAG)}
    wanted = {f"Clubhouse {model['name']}_{place['name']}" for model, place in places(load())}
    if set(found) != wanted:
        raise RuntimeError(f"Expected the clubhouse stations {sorted(wanted)}, found {sorted(found)}")
    for label, actor in found.items():
        component = actor.static_mesh_component
        picture = component.get_material(0)
        if not component.static_mesh or not picture or not picture.get_name().startswith("MI_Club_Spel"):
            raise RuntimeError(f"{label} lacks its mesh or palette")
