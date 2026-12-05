"""#2489: pure helpers for the web's fixed wall/floor/ceiling contact AO (measurements site.surfaceAO).

No Unreal import, so tests/test_surface_ao.py runs anywhere. The web multiplies its display-encoded frame by
v = prod(1 - s*exp(-d/r)) (src/ao.js) after tone mapping. Unreal draws the same triangles as unlit, depth-tested
Modulate translucency before its tone mapper (M_LundenNeutralTonemap: three r170 Neutral + sRGB OETF), so the material
reads the opaque scene colour and the exposure, finds the displayed value of the pixel's brightest channel on that same
curve, and returns the linear factor that makes it display v times as bright (`display_factor`). A plain linear
multiply by sRGB^-1(v) was measured first: in the Neutral highlight shoulder (daylit white walls) it left the bands
almost invisible (Unreal/web AO effect 0.99 vs 0.80).
"""
import math

LEVELS = {'l1007': '/Game/Lunden/Generated/Interaction/Level_l1007_interaction'}
VISIT_LEVEL = '/Game/Lunden/Generated/Interaction/Level_hus-l_interaction'
TERMS = (('floor',), ('ceil',), ('corner',), ('corner',))


def level_for(unit_id):
    return LEVELS.get(unit_id, VISIT_LEVEL)


def _finite(values):
    return all(not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v) for v in values)


def validate(data):
    if data.get('version') != 1 or data.get('native') != 'modulate-srgb-decoded' \
            or data.get('blendSpace') != 'display-srgb-multiply' \
            or data.get('coordinates') != {'units': 'metres', 'axes': 'x east, y up, z south'}:
        raise ValueError('Changed surface AO contract')
    for name in ('floor', 'ceil', 'corner'):
        pair = data['coefficients'][name]
        if len(pair) != 2 or not _finite(pair) or not 0 <= pair[0] <= 1 or pair[1] <= 0:
            raise ValueError('Invalid surface AO coefficient ' + name)
    ids = [unit['id'] for unit in data['units']]
    if 'l1007' not in ids or len(set(ids)) != len(ids):
        raise ValueError('Surface AO needs L1007 and unique units')
    for unit in data['units']:
        if len(unit['walls']) * 2 != len(unit['planes']):
            raise ValueError('Surface AO storey count mismatch in ' + unit['id'])
        for wall in unit['walls']:
            n = wall['triangles']
            if len(wall['positions']) != 9 * n or len(wall['aDist']) != 12 * n or not n:
                raise ValueError('Surface AO wall arrays do not match their triangle count')
            if not _finite(wall['positions']) or not _finite(wall['aDist']) or min(wall['aDist']) < 0:
                raise ValueError('Invalid surface AO wall data')
        for plane in unit['planes']:
            if plane['kind'] not in ('floor', 'ceiling') or len(plane['indices']) % 3 \
                    or max(plane['indices']) >= len(plane['vertices']):
                raise ValueError('Invalid surface AO plane')
            if any(len(row) != 5 or not _finite(row) for row in plane['vertices']):
                raise ValueError('Invalid surface AO plane vertex')
    return data


def to_unreal(p):
    """Web metres [x, y, z] -> Unreal centimetres [X, Y, Z] (tools/unreal-engine/coordinates.mjs)."""
    return [p[0] * 100.0, p[2] * 100.0, p[1] * 100.0]


FAR = 100.0  # src/ao.js: a missing term's distance
FLAG = 1000.0  # added to a corner channel when the triangle has no floor (x) or no ceiling (y) term


def storey(wall, tolerance=1e-4):
    """(y0, yC): the source's floor and ceiling heights. aDist.x = y - y0 and aDist.y = yC - y wherever the term exists."""
    pos, dist = wall['positions'], wall['aDist']
    floors = [pos[3*i+1] - dist[4*i] for i in range(len(pos) // 3) if dist[4*i] < FAR - 1e-3]
    ceilings = [pos[3*i+1] + dist[4*i+1] for i in range(len(pos) // 3) if dist[4*i+1] < FAR - 1e-3]
    if not floors or not ceilings or max(floors) - min(floors) > tolerance or max(ceilings) - min(ceilings) > tolerance:
        raise ValueError('Surface AO floor/ceiling distances are not one storey\'s heights')
    return sum(floors) / len(floors), sum(ceilings) / len(ceilings)


def wall_vertices(wall):
    """[(unreal position, uv0)] per corner, three per triangle. UV0 = the two corner distances, each plus FLAG when the
    triangle has no floor (x) / no ceiling (y) term; the floor and ceiling distances come back from the height."""
    pos, dist = wall['positions'], wall['aDist']
    out = []
    for t in range(len(pos) // 9):
        rows = [dist[4*(3*t+k):4*(3*t+k)+4] for k in range(3)]
        no_floor = {row[0] >= FAR - 1e-3 for row in rows}
        no_ceil = {row[1] >= FAR - 1e-3 for row in rows}
        if len(no_floor) != 1 or len(no_ceil) != 1 or any(c > FLAG / 2 for row in rows for c in row[2:]):
            raise ValueError('Surface AO triangle mixes present and missing floor/ceiling terms')
        nf, nc = no_floor.pop(), no_ceil.pop()
        for k, row in enumerate(rows):
            i = 3*t + k
            out.append((to_unreal(pos[3*i:3*i+3]), (row[2] + FLAG*nf, row[3] + FLAG*nc)))
    return out


def decode(heights, corner):
    """What the wall shader reconstructs at one vertex: [floor, ceiling, corner0, corner1] (the source aDist)."""
    y0, yc = heights
    (_, _, z), (u0, u1) = corner
    h = z / 100.0
    nf, nc = u0 >= FLAG / 2, u1 >= FLAG / 2
    return [FAR if nf else h - y0, FAR if nc else yc - h, u0 - FLAG*nf, u1 - FLAG*nc]


def multiplier(data, distances):
    """The web's display multiplier v for aDist = [floor, ceiling, corner0, corner1]."""
    v = 1.0
    for (name,), d in zip(TERMS, distances):
        strength, radius = data['coefficients'][name]
        v *= 1.0 - strength * math.exp(-max(d, 0.0) / radius)
    return v


def srgb_decode(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


START = 0.8 - 0.04  # three r170 NeutralToneMapping StartCompression
SPAN = 1.0 - START


def neutral_grey(x):
    """three r170 NeutralToneMapping of a grey input (desaturation is a no-op on grey)."""
    y = x - (x - 6.25*x*x if x < 0.08 else 0.04)
    return y if y < START else 1.0 - SPAN*SPAN / (y + SPAN - START)


def neutral_grey_inverse(o):
    y = o if o < START else SPAN*SPAN / (1.0 - o) - SPAN + START
    return math.sqrt(max(y, 0.0) / 6.25) if y < 0.04 else y + 0.04


def srgb_encode(c):
    return c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1/2.4) - 0.055


def display_factor(v, exposed_peak):
    """Linear factor m so that OETF(Neutral(m*x)) = v*OETF(Neutral(x)) for the brightest channel x."""
    if v >= 1.0:
        return 1.0
    if exposed_peak <= 1e-6:
        return srgb_decode(v)
    shown = srgb_encode(neutral_grey(exposed_peak))
    target = neutral_grey_inverse(min(srgb_decode(v * shown), 0.999999))
    return min(max(target / exposed_peak, 0.0), 1.0)


# v = 1 (a white canvas texel, every term beyond its reach) must stay an exact identity: no rounding darkens it.
DISPLAY_HLSL = """if(v>=1.0) return float3(1.0,1.0,1.0);
float p=max(max(S.r,S.g),S.b)*E;
float m;
if(p<=1e-6){m=v<=0.04045?v/12.92:pow((v+0.055)/1.055,2.4);}
else{
float y=p-(p<0.08?p-6.25*p*p:0.04);
float o=y<0.76?y:1.0-0.24*0.24/(y+0.24-0.76);
float s=o<=0.0031308?o*12.92:1.055*pow(o,1.0/2.4)-0.055;
float t=v*s;
float l=min(t<=0.04045?t/12.92:pow((t+0.055)/1.055,2.4),0.999999);
float yi=l<0.76?l:0.24*0.24/(1.0-l)-0.24+0.76;
float xi=yi<0.04?sqrt(max(yi,0.0)/6.25):yi+0.04;
m=clamp(xi/p,0.0,1.0);}
return float3(m,m,m);
"""


def plane_code():
    """Custom node: A = the sampled sRGB canvas (decoded), S = scene colour, E = exposure -> linear modulate."""
    return 'float a=A.r;\nfloat v=a<=0.0031308?a*12.92:1.055*pow(a,1.0/2.4)-0.055;\n' + DISPLAY_HLSL


def _number(value):
    s = format(float(value), '.17g')
    return s if '.' in s or 'e' in s.lower() else s + '.0'


def wall_code(data):
    """Custom node: D0 = TexCoord0, WPos = world position (cm), Y0/YC = the storey's heights (m), S = scene colour,
    E = exposure -> linear modulate factor."""
    lines = ['float h=WPos.z*0.01;', 'bool nf=D0.x>=' + _number(FLAG/2) + ';', 'bool nc=D0.y>=' + _number(FLAG/2) + ';',
             'float4 d=float4(nf?' + _number(FAR) + ':h-Y0, nc?' + _number(FAR) + ':YC-h, D0.x-(nf?' + _number(FLAG)
             + ':0.0), D0.y-(nc?' + _number(FLAG) + ':0.0));', 'float v=1.0;']
    for (name,), channel in zip(TERMS, 'xyzw'):
        strength, radius = data['coefficients'][name]
        lines.append(f'v*=1.0-{_number(strength)}*exp(-max(d.{channel},0.0)/{_number(radius)});')
    return '\n'.join(lines) + '\n' + DISPLAY_HLSL
