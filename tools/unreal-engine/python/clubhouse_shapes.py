"""#3209: the clubhouse rows' own shapes beside the engine's cube, cylinder and sphere (build_clubhouse.py `solid`).

- `hexagon`: SPEL's hexagon panels (src/clubhouseleds.js): a six-sided slab, pointy side up, its axis along Unreal Y
  (the north wall's normal), with flat sides.
- `frustum`: the shelf figures' cones and tapered cylinders (src/clubhouseshelves.js ITEMS, three's CylinderGeometry with
  two radii): 16 smooth sides round Unreal Z, the row's `radii` the bottom and top radius as shares of the larger.

Each mesh fills the 100 cm cube centred on its origin, as the engine's basic shapes do, so a row's min/max scale it.
"""
import hashlib
import math

import unreal as u

import asset_reuse

ASSETS = u.EditorAssetLibrary
FOLDER = "/Game/Lunden/Generated/Clubhouse/Shapes"
FLAG = "Lunden.ClubhouseShape"
VERSION = "1"
FRUSTUM_SIDES = 16


def _save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


def _prism(path, bottom, top, along, smooth):
    """A prism or frustum from two rings of (a, b) cross-section points (cm) at -50 and +50 along `along` ("y" or "z")."""
    stamp = hashlib.sha256(repr((VERSION, bottom, top, along, smooth)).encode()).hexdigest()
    if ASSETS.does_asset_exist(path):
        old = ASSETS.load_asset(path)
        if isinstance(old, u.StaticMesh) and ASSETS.get_metadata_tag(old, FLAG) == stamp:
            return old
    sm = asset_reuse.fresh_mesh(path)
    sm.set_editor_property("static_materials", [u.StaticMaterial(material_slot_name=u.Name("surface"))])
    sm.get_num_lods()  # (waits for the loaded mesh's own compile, which otherwise stops the engine when it is rebuilt, #3466)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    desc.set_polygon_group_material_slot_name(group, u.Name("surface"))

    def vec(a, b, h):  # cross-section (a, b) at height h along the axis
        return u.Vector(a, h, b) if along == "y" else u.Vector(a, b, h)

    def corner(p, normal):
        vertex = desc.create_vertex()
        desc.set_vertex_position(vertex, p)
        c = desc.create_vertex_instance(vertex)
        if hasattr(desc, "set_vertex_instance_normal"):
            desc.set_vertex_instance_normal(c, normal)
        desc.set_vertex_instance_uv(c, u.Vector2D(0, 0))
        return c, p

    def triangle(a, b, c, outward):
        # Unreal's front face: (c - a) x (b - a) along the outward normal (billiard_look.cue_mesh)
        (ia, pa), (ib, pb), (ic, pc) = a, b, c
        if (pc - pa).cross(pb - pa).dot(outward) < 0:
            ib, ic = ic, ib
        desc.create_triangle(group, [ia, ib, ic])

    n = len(bottom)
    for i in range(n):
        j = (i + 1) % n
        lo0, lo1, hi0, hi1 = vec(*bottom[i], -50), vec(*bottom[j], -50), vec(*top[i], 50), vec(*top[j], 50)
        mid = vec((bottom[i][0] + bottom[j][0] + top[i][0] + top[j][0]) / 4, (bottom[i][1] + bottom[j][1] + top[i][1] + top[j][1]) / 4, 0)
        outward = mid - vec(0, 0, mid.y if along == "y" else mid.z)
        outward = outward.normal()
        if smooth:
            nrm = [vec(*p, 0).normal() for p in (bottom[i], bottom[j])]
            ring = [corner(lo0, nrm[0]), corner(lo1, nrm[1]), corner(hi0, nrm[0]), corner(hi1, nrm[1])]
        else:
            ring = [corner(p, outward) for p in (lo0, lo1, hi0, hi1)]
        triangle(ring[0], ring[1], ring[2], outward)
        triangle(ring[2], ring[1], ring[3], outward)
    for ring_points, h in ((bottom, -50), (top, 50)):
        if all(abs(a) < 1e-6 and abs(b) < 1e-6 for a, b in ring_points):
            continue  # a cone's apex
        normal = vec(0, 0, 1 if h > 0 else -1)
        centre = corner(vec(0, 0, h), normal)
        for i in range(n):
            j = (i + 1) % n
            triangle(centre, corner(vec(*ring_points[i], h), normal), corner(vec(*ring_points[j], h), normal), normal)
    sm.build_from_static_mesh_descriptions([desc], False, False)
    ASSETS.set_metadata_tag(sm, FLAG, stamp)
    _save(sm)
    return sm


def hexagon():
    """src/clubhouseleds.js's cell: CircleGeometry(r, 6) turned pi/6, so a corner points up; scaled to fill 100 x 100."""
    ring = []
    for k in range(6):
        a = math.radians(90 + 60 * k)
        ring.append((round(50 * math.cos(a) / math.cos(math.radians(30)), 4), round(50 * math.sin(a), 4)))
    return _prism(FOLDER + "/SM_ClubHexagon", ring, ring, "y", smooth=False)


def frustum(radii):
    bottom, top = (round(float(r), 2) for r in radii)
    ring = [(math.cos(2 * math.pi * k / FRUSTUM_SIDES), math.sin(2 * math.pi * k / FRUSTUM_SIDES)) for k in range(FRUSTUM_SIDES)]
    name = f"SM_ClubFrustum_{round(bottom * 100):03d}_{round(top * 100):03d}"
    return _prism(f"{FOLDER}/{name}", [(round(50 * bottom * a, 4), round(50 * bottom * b, 4)) for a, b in ring],
                  [(round(50 * top * a, 4), round(50 * top * b, 4)) for a, b in ring], "z", smooth=True)


def mesh_for(row, cache):
    """The generated mesh of a `hexagon` or `frustum` row (cached per shape and radii), else None."""
    shape = row.get("shape", "box")
    if shape == "hexagon":
        key = "hexagon"
    elif shape == "frustum":
        key = ("frustum",) + tuple(round(float(r), 2) for r in row["radii"])
    else:
        return None
    if key not in cache:
        cache[key] = hexagon() if shape == "hexagon" else frustum(row["radii"])
    return cache[key]
