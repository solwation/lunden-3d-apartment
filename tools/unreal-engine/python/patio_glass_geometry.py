"""Generate the patio compositor's finite source planes and oriented panes."""

from collections import defaultdict
from hashlib import sha256
from itertools import chain
import json
from math import isclose
from pathlib import Path

from patio_glass_lighting import _number as number, code as lighting_code


def vector(values):
    return f"float{len(values)}({', '.join(map(number, values))})"


def array(name, rows):
    return (f"static const float{len(rows[0])} {name}[{len(rows)}] = {{\n    "
            + ",\n    ".join(map(vector, rows)) + "\n};\n")


def planars_code(rows):
    blocks = []
    for i, plane in enumerate(rows):
        points = plane['vertices']
        uvs = plane['uv']
        indices = plane['indices']
        height = points[0][1]
        if len(points) % 4 or len(indices) != len(points) * 3 // 2:
            raise ValueError('Unexpected source patio AO quad count')
        if any(not isclose(p[1], height, abs_tol=1e-6) for p in points):
            raise ValueError('Source patio AO is no longer horizontal')
        a, b, c = (points[j] for j in indices[:3])
        normal = (b[2]-a[2])*(c[0]-a[0]) - (b[0]-a[0])*(c[2]-a[2])
        directions = []
        for axis, uv in ((0, 0), (2, 1)):
            left = min(range(len(points)), key=lambda j: points[j][axis])
            right = max(range(len(points)), key=lambda j: points[j][axis])
            scale = (uvs[right][uv] - uvs[left][uv]) / (points[right][axis] - points[left][axis])
            bias = uvs[left][uv] - points[left][axis] * scale
            if any(abs(t[uv] - p[axis] * scale - bias) > 1e-7 for p, t in zip(points, uvs, strict=True)):
                raise ValueError('Source patio AO no longer uses affine UVs')
            directions.append((scale, bias))
        scales, biases = map(vector, zip(*directions, strict=True))
        rects = []
        for start in range(0, len(points), 4):
            rect = points[start:start+4]
            lo = vector([min(p[axis] for p in rect) for axis in (0, 2)])
            hi = vector([max(p[axis] for p in rect) for axis in (0, 2)])
            rects.append(f'(all(p >= {lo}) && all(p <= {hi}))')
        blocks.append(f"""
if (ray.y * {1 if normal < 0 else -1}.0 > 1e-8)
{{
    float t = ({number(height)} - camera.y) / ray.y;
    float2 p = camera.xz + ray.xz * t;
    if (t > 0.0 && t <= endT && ({' || '.join(rects)}))
    {{
        float mask = saturate(SourceAo{i}.SampleLevel(SourceAo{i}Sampler, p * {scales} + {biases}, 0).r);
        throughput *= mask <= 0.0031308 ? 12.92 * mask : 1.055 * pow(mask, 1.0/2.4) - 0.055;
    }}
}}
""")
    return ''.join(blocks)


def wall_code(wall):
    vertices, distances = wall['vertices'], wall['distances']
    groups = defaultdict(list)
    if len(vertices) % 3 or len(distances) != len(vertices):
        raise ValueError('Incomplete source patio wall triangles')
    for j in range(0, len(vertices), 3):
        a, b, c = vertices[j:j+3]
        axes = [axis for axis in range(3) if a[axis] == b[axis] == c[axis]]
        if len(axes) != 1:
            raise ValueError('Source patio AO wall must be an axis-aligned triangle')
        axis, = axes
        x, y = [d for d in range(3) if d != axis]
        e, f = (b[x]-a[x], b[y]-a[y]), (c[x]-a[x], c[y]-a[y])
        det = e[0]*f[1] - e[1]*f[0]
        if abs(det) <= 1e-10:
            raise ValueError('Degenerate source patio AO wall triangle')
        facing = 1 if det * (-1 if axis == 1 else 1) > 0 else -1
        groups[axis, facing, a[axis]].append((
            ((a[x], a[y]), (b[x], b[y]), (c[x], c[y])),
            (f[1]/det, -f[0]/det), (-e[1]/det, e[0]/det), distances[j:j+3]))
    planes, bounds, origin, slope_u, slope_v, dist_a, dist_b, dist_c = ([] for _ in range(8))
    for (axis, facing, coord), rows in sorted(groups.items()):
        points = [p for triangle, *_ in rows for p in triangle]
        lo, hi = ([fn(values) for values in zip(*points, strict=True)] for fn in (min, max))
        start = len(origin)
        planes.append((axis, facing, coord, start))
        bounds.append((*lo, *hi))
        for triangle, u, v, (da, db, dc) in rows:
            origin.append(triangle[0])
            slope_u.append(u)
            slope_v.append(v)
            dist_a.append(da)
            dist_b.append(db)
            dist_c.append(dc)
    plane_count = len(planes)
    coeff = wall['coefficients']
    coeffs = [coeff[tag] for tag in ('floor', 'ceil', 'corner', 'corner')]
    strengths, radii = map(vector, zip(*coeffs, strict=True))
    return "{\n" + ''.join(array(name, values) for name, values in (
        ('Walls', planes), ('Bounds', bounds), ('Origins', origin),
        ('SlopeU', slope_u), ('SlopeV', slope_v), ('DistanceA', dist_a),
        ('DistanceB', dist_b), ('DistanceC', dist_c),
    )) + f"""
[loop] for (int i = 0; i < {plane_count}; ++i)
{{
    int axis = int(Walls[i].x);
    float direction = ray[axis];
    if (direction * Walls[i].y >= -1.0e-8) continue;
    float t = (Walls[i].z - camera[axis]) / direction;
    if (t <= 0.0 || t > endT) continue;
    float3 hit = camera + ray * t;
    float2 p = axis == 0 ? hit.yz : (axis == 1 ? hit.xz : hit.xy);
    if (any(p < Bounds[i].xy) || any(p > Bounds[i].zw)) continue;
    int end = i + 1 < {plane_count} ? int(Walls[min(i+1, {plane_count-1})].w) : {len(origin)};
    [loop] for (int j = int(Walls[i].w); j < end; ++j)
    {{
        float2 q = p - Origins[j];
        float u = dot(q, SlopeU[j]);
        float v = dot(q, SlopeV[j]);
        if (u < 0.0 || v < 0.0 || u + v > 1.0) continue;
        float4 d = DistanceA[j] * (1.0-u-v) + DistanceB[j] * u + DistanceC[j] * v;
        float4 w = 1.0 - {strengths} * exp(-max(d, 0.0) / {radii});
        throughput *= w.x * w.y * w.z * w.w;
        break;
    }}
}}
}}
"""


def contacts_code(rows):
    locations, x_axes, z_axes, halves, settings = ([] for _ in range(5))
    for row in rows:
        world = row['world']
        x, z = (world[0], world[2]), (world[8], world[10])
        if (abs(world[1]) + abs(world[9]) > 1e-6
                or abs(sum(a*b for a, b in zip(x, z, strict=True))) > 1e-6):
            raise ValueError('Source furniture AO footprint must be horizontal and rectangular')
        locations.append(world[12:15])
        x_axes.append([v / sum(p*p for p in x) for v in x])
        z_axes.append([v / sum(p*p for p in z) for v in z])
        halves.append(row['half'])
        settings.append([row[k] for k in ('soft', 'radius', 'strength')])
    return ''.join(array(name, values) for name, values in (
        ('ContactOrigin', locations), ('ContactX', x_axes), ('ContactZ', z_axes),
        ('ContactHalf', halves), ('ContactSettings', settings),
    )) + f"""
if (ray.y < -1e-8)
{{
    [loop] for (int j = 0; j < {len(rows)}; ++j)
    {{
        float3 origin = ContactOrigin[j];
        float t = (origin.y - camera.y) / ray.y;
        if (t <= 0.0 || t > endT) continue;
        float2 delta = camera.xz + ray.xz * t - origin.xz;
        float2 uv = float2(dot(ContactX[j], delta), dot(ContactZ[j], delta));
        if (any(abs(uv) > 0.5)) continue;
        float3 params = ContactSettings[j];
        float2 halfSize = ContactHalf[j];
        float2 p = uv * 2.0 * (halfSize + params.x);
        float radius = min(params.y, min(halfSize.x, halfSize.y));
        float2 q = abs(p) - halfSize + radius;
        float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
        throughput *= 1.0 - params.z * (1.0 - smoothstep(-params.x, params.x, d));
    }}
}}
"""


def closed_box(pane):
    bounds = list(zip(pane['min'], pane['max'], strict=True))
    center = [(lo+hi)/2 for lo, hi in bounds]
    axes = [[(hi-lo)/2 if i == axis else 0 for i in range(3)]
            for axis, (lo, hi) in enumerate(bounds)]
    return [center, *axes]


def pane_code(index, pane, movable):
    pins = [f'Pane{index}{tag}.rgb' for tag in ('Center', 'X', 'Y', 'Z')] if movable else list(map(vector, closed_box(pane)))
    center, *axes = pins
    return f"""
{{
    float3 halfAxes[3] = {{{', '.join(axes)}}};
    float3 w = camera - {center};
    float front = 0.0;
    float back = 1.0;
    float3 faceNormal = float3(0, 0, 1);
    [unroll] for (int d = 0; d < 3; ++d)
    {{
        float extent = length(halfAxes[d]);
        float3 axis = halfAxes[d] / max(extent, 1e-10);
        float origin = dot(w, axis);
        float dir = dot(ray, axis);
        if (abs(dir) <= 1e-7)
        {{
            if (abs(origin) > extent) front = 2.0;
        }}
        else
        {{
            float q0 = (-extent - origin) / dir;
            float q1 = (extent - origin) / dir;
            if (min(q0, q1) > front)
            {{
                front = min(q0, q1);
                faceNormal = dir > 0.0 ? -axis : axis;
            }}
            back = min(back, max(q0, q1));
        }}
    }}
    if (front > 0.0 && front <= back && front < nearest)
    {{
        nearest = front;
        n = faceNormal;
    }}
}}
"""


def shader(site, movable):
    data = site['patioGlass']
    surface = data['surface']
    if data['version'] != 1 or surface['roughness'] > 0.0525:
        raise ValueError('Unsupported source patio glazing material')
    depth = max(p['max'][2] for p in data['panes'])
    library = Path(__file__).with_name('patio_glass.hlsl').read_text(encoding='utf-8')
    return library + f"""
if (Enabled < 0.5) return Background;
float3 camera = Cam.xzy * 0.01;
float3 ray = WPos.xzy * 0.01 - camera;
if (camera.z <= {number(depth)} || ray.z >= -1e-5) return Background;
float nearest = 2.0;
float3 n = float3(0.0, 0.0, 1.0);
""" + ''.join(pane_code(i, pane, pane['id'] in movable) for i, pane in enumerate(data['panes'])) + f"""
if (nearest > 1.0 || (ForegroundDepth.r > 0.0 && ForegroundDepth.r < nearest * SceneDepth.r))
    return Background;
float3 Base = {vector(surface['base'])};
float3 view = -normalize(ray);
float nv = saturate(dot(n, view));
float roughness = 0.0525;
SourceEnvironment source;
float3 reflected = normalize(lerp(reflect(-view, n), n, roughness * roughness));
float3 radiance = source.sampleCube(Atlas, AtlasSampler, reflected, 6);
float3 irradiance = source.sampleCube(Atlas, AtlasSampler, n, -2);
float4 r = roughness * float4(-1.0, -0.0275, -0.572, 0.022) + float4(1.0, 0.0425, 1.04, -0.04);
float a = min(r.x * r.x, exp2(-9.28 * nv)) * r.x + r.y;
float2 fab = float2(-1.04, 1.04) * a + r.zw;
float singleScatter = 0.04 * fab.x + fab.y;
float missing = 1.0 - (fab.x + fab.y);
float average = 0.04 + 0.96 / 21.0;
float multiScatter = singleScatter * average / (1.0 - missing * average) * missing;
""" + lighting_code(site, data['environment']['paintedNight'], data['environment']['intensity']) + """
float endT = 1.0 + 0.002 / max(length(ray), 1e-6);
float throughput = 1.0;
""" + ''.join(map(wall_code, data['walls'])) + planars_code(data['planar']) + contacts_code(data['contacts']) + f"""
return lerp(Background, glass, {number(surface['opacity'])}) * throughput;
"""


def movable_ids(measurements):
    sashes = (sash['id'] for window in measurements['windows'] for sash in window.get('sashes', []))
    hinges = (door['id'] for door in measurements['doors'] if door['zone'] == 'l1007')
    sources = tuple(src for src in chain(sashes, hinges) if src)
    return {pane['id'] for pane in measurements['site']['patioGlass']['panes']
            if any(pane['id'] == src or pane['id'].startswith(src + '__') for src in sources)}


def lighting_signature(measurements):
    """The shared native and offline signature of inputs to the patio compositor."""
    site = measurements['site']
    if 'patioGlass' not in site:
        return None
    source = (site['patioGlass'], site['sourceAmbient'], site['sky']['light'],
              site['windowDaylight']['runtimeColors'], sorted(movable_ids(measurements)))
    folder = Path(__file__).resolve().parent
    files = ('patio_glass_material.py', 'patio_glass_geometry.py', 'patio_glass_lighting.py', 'patio_glass.hlsl')
    inputs = [json.dumps(source, sort_keys=True).encode()]
    inputs.extend((folder/name).read_bytes().replace(b'\r\n', b'\n') for name in files)
    return sha256(b'\0'.join(inputs)).hexdigest()
