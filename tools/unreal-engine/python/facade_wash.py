"""Generate the display-space wall overlay from the exported, clipped wash triangles."""
from collections import defaultdict

from facade_scene import SHADERS, linear_colour

WALL_WASHES = frozenset(("doorLampWash", "loggiaLampWash"))


def _vector(values):
    values = tuple(values)
    return f"float{len(values)}(" + ", ".join(f"{value:.9f}" for value in values) + ")"


def _planes(surface):
    groups = defaultdict(list)
    vertices, indices = surface["vertices"], surface["indices"]
    for start in range(0, len(indices), 3):
        triangle = [vertices[index] for index in indices[start:start+3]]
        a, b, c = (vertex[:3] for vertex in triangle)
        e = [end - origin for origin, end in zip(a, b)]
        f = [end - origin for origin, end in zip(a, c)]
        normal = (e[1]*f[2] - e[2]*f[1], e[2]*f[0] - e[0]*f[2], e[0]*f[1] - e[1]*f[0])
        axes = [i for i, component in enumerate(normal) if abs(component) > 1e-12]
        if len(axes) != 1 or axes[0] == 2:
            raise ValueError(f"{surface['name']} must contain vertical planar wall triangles")
        axis = axes[0]
        groups[axis, a[axis], 1 if normal[axis] > 0 else -1].append(triangle)
    return groups


def _plane_shader(axis, coordinate, sign, triangles, colour, peak):
    axes = [i for i in range(3) if i != axis]
    vertices = [[([point[i] * .01 for i in axes], point[3:]) for point in triangle]
                for triangle in triangles]
    coords = [xy for triangle in vertices for xy, _ in triangle]
    low = _vector(min(point[i] for point in coords) for i in range(2))
    high = _vector(max(point[i] for point in coords) for i in range(2))
    axis_name = "xyz"[axis]
    swizzle = "".join("xyz"[i] for i in axes)
    # The export swaps Y and Z from the source winding. A positive signed
    # direction sees the same front faces. The first opaque surface clips the ray.
    samples = []
    for vertices_with_uv in vertices:
        xy, uv = zip(*vertices_with_uv)
        args = ", ".join(_vector(value) for value in (*xy, *uv, colour))
        samples.append(f"            glow = max(glow, wash.sampleMask(p, {args}));")
    return f"""
if ({sign}.0 * ray.{axis_name} > 1e-6)
{{
    float t = ({coordinate * .01:.9f} - camera.{axis_name}) / ray.{axis_name};
    if (t >= 0.0 && t <= 1.0)
    {{
        float2 p = camera.{swizzle} + ray.{swizzle} * t;
        if (all(p >= {low}) && all(p <= {high}))
        {{
            float3 glow = 0.0;
{chr(10).join(samples)}
            additive += glow * {peak:.9f};
        }}
    }}
}}
"""


def shader(surfaces):
    code = [(SHADERS / "display_wash.hlsl").read_text(encoding="utf-8")]
    for surface in surfaces:
        if surface["name"] in WALL_WASHES:
            colour = linear_colour(surface["colour"])
            code.extend(_plane_shader(*plane, triangles, colour, surface["peak"])
                        for plane, triangles in _planes(surface).items())
    code.append("return saturate(Scene.rgb + additive * WallLevel);\n")
    return "".join(code)
