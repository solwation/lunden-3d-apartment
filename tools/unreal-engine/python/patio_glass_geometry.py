"""Generate the patio compositor's finite source planes and oriented panes."""

from collections import defaultdict
from hashlib import sha256
from itertools import chain
import json
from math import isclose
from pathlib import Path
import struct

from patio_glass_lighting import _number as number, code as lighting_code

AO_DATA_WIDTH = 256
AO_DATA_MASK = AO_DATA_WIDTH - 1
AO_DATA_SHIFT = 8


def vector(values):
    return f"float{len(values)}({', '.join(map(number, values))})"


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


def _wall_layout(wall):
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
    plane_texels, tri_texels = [], []
    tri_count = 0
    for (axis, facing, coord), rows in sorted(groups.items()):
        points = [p for triangle, *_ in rows for p in triangle]
        lo, hi = ([fn(values) for values in zip(*points, strict=True)] for fn in (min, max))
        plane_texels.append((float(axis), float(facing), float(coord), float(tri_count)))
        plane_texels.append((float(lo[0]), float(lo[1]), float(hi[0]), float(hi[1])))
        for triangle, u, v, (da, db, dc) in rows:
            tri_texels.append((float(triangle[0][0]), float(triangle[0][1]), float(u[0]), float(u[1])))
            tri_texels.append((float(v[0]), float(v[1]), 0.0, 0.0))
            tri_texels.append(tuple(float(k) for k in da))
            tri_texels.append(tuple(float(k) for k in db))
            tri_texels.append(tuple(float(k) for k in dc))
            tri_count += 1
    return len(plane_texels) // 2, tri_count, plane_texels, tri_texels


def _contact_layout(rows):
    texels = []
    for row in rows:
        world = row['world']
        x, z = (world[0], world[2]), (world[8], world[10])
        if (abs(world[1]) + abs(world[9]) > 1e-6
                or abs(sum(a*b for a, b in zip(x, z, strict=True))) > 1e-6):
            raise ValueError('Source furniture AO footprint must be horizontal and rectangular')
        ox, oy, oz = world[12:15]
        xx, xz = (v / sum(p*p for p in x) for v in x)
        zx, zz = (v / sum(p*p for p in z) for v in z)
        hx, hz = row['half']
        soft, radius, strength = (row[k] for k in ('soft', 'radius', 'strength'))
        texels.append((float(ox), float(oy), float(oz), float(soft)))
        texels.append((float(xx), float(xz), float(zx), float(zz)))
        texels.append((float(hx), float(hz), float(radius), float(strength)))
    return len(rows), texels


def ao_data_layout(data):
    """Pack wall and contact AO tables into float4 texels for lossless RGBA32F GPU lookup.

    Storing the ~5,768 float4 records in a float32 Texture2D avoids FXC's 4,096
    indexable-literal limit on PCD3D_SM5 (#2555, #2585) while keeping exact
    float32 parity with SM6.
    """
    texels = []
    walls = []
    for wall in data.get('walls', ()):
        plane_count, tri_count, plane_texels, tri_texels = _wall_layout(wall)
        plane_base = len(texels)
        texels.extend(plane_texels)
        tri_base = len(texels)
        texels.extend(tri_texels)
        walls.append((plane_base, plane_count, tri_base, tri_count, wall['coefficients']))
    contact_base = len(texels)
    contact_count, contact_texels = _contact_layout(data.get('contacts', ()))
    texels.extend(contact_texels)
    width = AO_DATA_WIDTH
    height = max(1, (len(texels) + width - 1) // width)
    padded = list(texels) + [(0.0, 0.0, 0.0, 0.0)] * (width * height - len(texels))
    raw = b''.join(struct.pack('<4f', *row) for row in padded)
    return {
        'width': width,
        'height': height,
        'raw': raw,
        'texels': texels,
        'walls': walls,
        'contact_base': contact_base,
        'contact_count': contact_count,
    }


def wall_code(plane_base, plane_count, tri_base, tri_count, coeff):
    if plane_count == 0:
        return ''
    coeffs = [coeff[tag] for tag in ('floor', 'ceil', 'corner', 'corner')]
    strengths, radii = map(vector, zip(*coeffs, strict=True))
    return f"""{{
[loop] for (int i = 0; i < {plane_count}; ++i)
{{
    int pIdx = {plane_base} + i * 2;
    float4 wall = AoData.Load(int3(pIdx & {AO_DATA_MASK}, pIdx >> {AO_DATA_SHIFT}, 0));
    int axis = int(wall.x);
    float direction = axis == 0 ? ray.x : (axis == 1 ? ray.y : ray.z);
    if (direction * wall.y >= -1.0e-8) continue;
    float originAxis = axis == 0 ? camera.x : (axis == 1 ? camera.y : camera.z);
    float t = (wall.z - originAxis) / direction;
    if (t <= 0.0 || t > endT) continue;
    float3 hit = camera + ray * t;
    float2 p = axis == 0 ? hit.yz : (axis == 1 ? hit.xz : hit.xy);
    int bIdx = pIdx + 1;
    float4 bnd = AoData.Load(int3(bIdx & {AO_DATA_MASK}, bIdx >> {AO_DATA_SHIFT}, 0));
    if (any(p < bnd.xy) || any(p > bnd.zw)) continue;
    int nIdx = pIdx + 2;
    int end = i + 1 < {plane_count} ? int(AoData.Load(int3(nIdx & {AO_DATA_MASK}, nIdx >> {AO_DATA_SHIFT}, 0)).w) : {tri_count};
    [loop] for (int j = int(wall.w); j < end; ++j)
    {{
        int tb = {tri_base} + j * 5;
        float4 os = AoData.Load(int3(tb & {AO_DATA_MASK}, tb >> {AO_DATA_SHIFT}, 0));
        float2 q = p - os.xy;
        float u = dot(q, os.zw);
        int t1 = tb + 1;
        float2 sv = AoData.Load(int3(t1 & {AO_DATA_MASK}, t1 >> {AO_DATA_SHIFT}, 0)).xy;
        float v = dot(q, sv);
        if (u < 0.0 || v < 0.0 || u + v > 1.0) continue;
        int t2 = tb + 2;
        int t3 = tb + 3;
        int t4 = tb + 4;
        float4 da = AoData.Load(int3(t2 & {AO_DATA_MASK}, t2 >> {AO_DATA_SHIFT}, 0));
        float4 db = AoData.Load(int3(t3 & {AO_DATA_MASK}, t3 >> {AO_DATA_SHIFT}, 0));
        float4 dc = AoData.Load(int3(t4 & {AO_DATA_MASK}, t4 >> {AO_DATA_SHIFT}, 0));
        float4 d = da * (1.0 - u - v) + db * u + dc * v;
        float4 w = 1.0 - {strengths} * exp(-max(d, 0.0) / {radii});
        throughput *= w.x * w.y * w.z * w.w;
        break;
    }}
}}
}}
"""


def contacts_code(contact_base, contact_count):
    if contact_count == 0:
        return ''
    return f"""
if (ray.y < -1e-8)
{{
    [loop] for (int j = 0; j < {contact_count}; ++j)
    {{
        int cb = {contact_base} + j * 3;
        float4 c0 = AoData.Load(int3(cb & {AO_DATA_MASK}, cb >> {AO_DATA_SHIFT}, 0));
        float t = (c0.y - camera.y) / ray.y;
        if (t <= 0.0 || t > endT) continue;
        float2 delta = camera.xz + ray.xz * t - c0.xz;
        int c1Idx = cb + 1;
        float4 c1 = AoData.Load(int3(c1Idx & {AO_DATA_MASK}, c1Idx >> {AO_DATA_SHIFT}, 0));
        float2 uv = float2(dot(c1.xy, delta), dot(c1.zw, delta));
        if (any(abs(uv) > 0.5)) continue;
        int c2Idx = cb + 2;
        float4 c2 = AoData.Load(int3(c2Idx & {AO_DATA_MASK}, c2Idx >> {AO_DATA_SHIFT}, 0));
        float2 halfSize = c2.xy;
        float2 p = uv * 2.0 * (halfSize + c0.w);
        float radius = min(c2.z, min(halfSize.x, halfSize.y));
        float2 q = abs(p) - halfSize + radius;
        float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - radius;
        throughput *= 1.0 - c2.w * (1.0 - smoothstep(-c0.w, c0.w, d));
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
    layout = ao_data_layout(data)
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
""" + ''.join(wall_code(*w) for w in layout['walls']) + planars_code(data['planar']) + contacts_code(layout['contact_base'], layout['contact_count']) + f"""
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
