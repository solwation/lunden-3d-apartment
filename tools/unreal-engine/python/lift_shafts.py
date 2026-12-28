"""#2789: the lift shafts cut out of the ground's derived collision (build_site.py).

The web's ground meshes run on under the houses (Hus L's lawn plane and the courtyard terrain under Hus C, 1 cm below
the ground floor), which the web never notices: its player walks on floor levels, not on meshes. Their complex
collision copies in Level_site_collision (#2280) did block, so a player riding Hus L's or C's car up from the basement
stop hit the ground with the head, stayed there while the car rose through the capsule, and fell out of the world.

Each lift's shaft is the plan footprint of its car (the union of the car's nodes in the zone GLB, measurements.json
`interaction.lifts[].car`) from its lowest stop to above its highest; any collision triangle crossing it is clipped,
keeping the parts outside. Only the hidden collision copies change, never the imported ground that is drawn.
"""
import math

import unreal as u

MARGIN = 2.0          # cm round the car's outer walls (the car's own blocking boxes keep the player inside)
BELOW, ABOVE = 50.0, 400.0   # cm below the lowest stop and above the highest stop that the cut reaches
TINY = 1e-4           # cm², slivers left by the clip are dropped


def _quat_rotate(q, v):
    x, y, z, w = q
    vx, vy, vz = v
    # v + 2w(q × v) + 2 q × (q × v)
    cx, cy, cz = y * vz - z * vy, z * vx - x * vz, x * vy - y * vx
    cx2, cy2, cz2 = y * cz - z * cy, z * cx - x * cz, x * cy - y * cx
    return (vx + 2 * (w * cx + cx2), vy + 2 * (w * cy + cy2), vz + 2 * (w * cz + cz2))


def _node_point(nodes, parents, i, p):
    """A point of node i's local space in the GLB's world (web metres)."""
    while i is not None:
        n = nodes[i]
        if "matrix" in n:
            m = n["matrix"]  # column-major
            p = (m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
                 m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14])
        else:
            s = n.get("scale", (1, 1, 1))
            p = _quat_rotate(n.get("rotation", (0, 0, 0, 1)), (p[0] * s[0], p[1] * s[1], p[2] * s[2]))
            t = n.get("translation", (0, 0, 0))
            p = (p[0] + t[0], p[1] + t[1], p[2] + t[2])
        i = parents.get(i)
    return p


def shafts(lifts, glb_json):
    """[{house, x0, x1, y0, y1, z0, z1}] in Unreal cm, from the lift rows and `glb_json(zone) -> GLB JSON`."""
    out = []
    for row in lifts or []:
        g = glb_json(row["zone"])
        nodes = g["nodes"]
        parents = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
        index = {n.get("name"): i for i, n in enumerate(nodes)}
        xs, ys = [], []
        for ident in row["car"]:
            i = index.get(ident)
            if i is None or "mesh" not in nodes[i]:
                raise RuntimeError(f"Lift {row['house']}: car node {ident} is not a mesh in {row['zone']}.glb")
            for prim in g["meshes"][nodes[i]["mesh"]]["primitives"]:
                acc = g["accessors"][prim["attributes"]["POSITION"]]
                lo, hi = acc["min"], acc["max"]
                for cx in (lo[0], hi[0]):
                    for cy in (lo[1], hi[1]):
                        for cz in (lo[2], hi[2]):
                            wx, _wy, wz = _node_point(nodes, parents, i, (cx, cy, cz))
                            xs.append(wx * 100)  # web x → Unreal x, web z → Unreal y (cm)
                            ys.append(wz * 100)
        stops = [s["unreal"][2] for s in row["stops"]]
        out.append({"house": row["house"], "x0": round(min(xs) - MARGIN, 2), "x1": round(max(xs) + MARGIN, 2),
                    "y0": round(min(ys) - MARGIN, 2), "y1": round(max(ys) + MARGIN, 2),
                    "z0": min(stops) - BELOW, "z1": max(stops) + ABOVE})
    return out


def _clip(poly, axis, value, keep_below):
    """Sutherland–Hodgman: the part of a convex polygon (3D points) on one side of the plane `axis` = value."""
    out = []
    inside = (lambda p: p[axis] <= value) if keep_below else (lambda p: p[axis] >= value)
    for k, a in enumerate(poly):
        b = poly[(k + 1) % len(poly)]
        ia, ib = inside(a), inside(b)
        if ia:
            out.append(a)
        if ia != ib:
            t = (value - a[axis]) / (b[axis] - a[axis])
            out.append(tuple(a[j] + t * (b[j] - a[j]) for j in range(3)))
    return out


def outside(tri, box):
    """The convex pieces of a triangle outside the box's plan rectangle (empty when wholly inside)."""
    pieces, rest = [], list(tri)
    for axis, value, below in ((0, box["x0"], True), (0, box["x1"], False), (1, box["y0"], True), (1, box["y1"], False)):
        if len(rest) < 3:
            break
        part = _clip(rest, axis, value, below)
        if len(part) >= 3:
            pieces.append(part)
        rest = _clip(rest, axis, value, not below)
    return pieces


def _area(poly):
    a = (0.0, 0.0, 0.0)
    for k in range(1, len(poly) - 1):
        p, q, r = poly[0], poly[k], poly[k + 1]
        e1 = (q[0] - p[0], q[1] - p[1], q[2] - p[2])
        e2 = (r[0] - p[0], r[1] - p[1], r[2] - p[2])
        a = (a[0] + e1[1] * e2[2] - e1[2] * e2[1], a[1] + e1[2] * e2[0] - e1[0] * e2[2], a[2] + e1[0] * e2[1] - e1[1] * e2[0])
    return 0.5 * math.sqrt(a[0] ** 2 + a[1] ** 2 + a[2] ** 2)


def _crosses(tri, box):
    xs, ys, zs = [p[0] for p in tri], [p[1] for p in tri], [p[2] for p in tri]
    return (max(xs) > box["x0"] and min(xs) < box["x1"] and max(ys) > box["y0"] and min(ys) < box["y1"]
            and max(zs) > box["z0"] and min(zs) < box["z1"])


def carve(mesh, transform, boxes):
    """Clip the shafts out of a static mesh placed with `transform` (its own mesh description, before it is built).
    Returns {house: triangles changed}; the mesh is rebuilt only when something changed."""
    if not boxes:
        return {}
    desc = mesh.get_static_mesh_description(0)
    count = desc.get_vertex_count()
    world = [transform.transform_location(desc.get_vertex_position(u.VertexID(i))) for i in range(count)]
    world = [(p.x, p.y, p.z) for p in world]
    hits, changed = {}, []
    for t in range(desc.get_triangle_count()):
        # (the binding returns the three corners last, after three uninitialised slots; see bicycle_parts.py)
        corners = [v.id_value for v in list(desc.get_triangle_vertices(u.TriangleID(t)))[-3:]]
        tri = [world[c] for c in corners]
        crossing = [b for b in boxes if _crosses(tri, b)]
        if not crossing:
            continue
        pieces = [tri]
        for b in crossing:
            pieces = [q for p in pieces for q in outside(p, b)]
            hits[b["house"]] = hits.get(b["house"], 0) + 1
        changed.append((t, pieces))
    if not changed:
        return {}
    group = desc.get_triangle_polygon_group(u.TriangleID(changed[0][0]))
    for t, pieces in changed:
        desc.delete_polygon(desc.get_triangle_polygon(u.TriangleID(t)))
        for poly in pieces:
            if _area(poly) < TINY:
                continue
            ids = []
            for p in poly:
                vertex = desc.create_vertex()
                desc.set_vertex_position(vertex, transform.inverse_transform_location(u.Vector(*p)))
                ids.append(desc.create_vertex_instance(vertex))
            for k in range(1, len(ids) - 1):
                desc.create_triangle(group, [ids[0], ids[k], ids[k + 1]])
    mesh.build_from_static_mesh_descriptions([desc], False, False)
    return hits
