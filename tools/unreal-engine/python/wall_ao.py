"""#2372: exact exported web wall-AO triangles; no Unreal import or fitted light."""
import math


def _vector(value, size):
    if not isinstance(value, (list, tuple)) or len(value) != size or any(
            isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) for n in value):
        raise ValueError('Wall AO requires finite source vectors')


def validate(data):
    if data.get('version') != 1 or data.get('blendSpace') != 'display-srgb-multiply' \
            or data.get('runtimeCoverage') != 'static-built-geometry' \
            or data.get('coordinates') != {'units': 'metres', 'axes': 'x east, y up, z south'}:
        raise ValueError('Changed wall AO coordinate/display contract')
    for name in ('floor', 'ceil', 'corner'):
        pair = data['coefficients'][name]
        _vector(pair, 2)
        if not 0 <= pair[0] <= 1 or pair[1] <= 0:
            raise ValueError('Invalid wall AO source coefficient')
    expected = {'depthTest': True, 'depthWrite': False, 'frontSide': True, 'polygonOffset': True,
                'polygonOffsetFactor': -2, 'polygonOffsetUnits': -2, 'renderOrder': 1,
                'toneMapped': False, 'blend': 'DstColor * source + Zero * destination'}
    if data.get('depth') != expected or not data.get('triangles'):
        raise ValueError('Changed wall AO source depth contract')
    for triangle in data['triangles']:
        if len(triangle['aDist']) != 3:
            raise ValueError('Wall AO requires source triangles')
        for row in triangle['aDist']:
            _vector(row, 4)
        if any(v < 0 for row in triangle['aDist'] for v in row):
            raise ValueError('Negative source wall AO distance')
    _validate_geometry(data, -1)
    return data


def _validate_geometry(data, direction):
    _vector(data['wall'], 5)
    x, z0, y0, z1, y1 = data['wall']
    bottom = data['bandBottom']
    _vector([bottom], 1)
    if not z0 < z1 or not y0 <= bottom < y1 or not data['triangles']:
        raise ValueError('Invalid bounded wall AO ceiling band')
    plane = data['triangles'][0]['positions'][0][0]
    for triangle in data['triangles']:
        if len(triangle['positions']) != 3:
            raise ValueError('Wall AO requires source triangles')
        for row in triangle['positions']:
            _vector(row, 3)
        if any(not 0 < (p[0]-x)*direction < .01 or not z0-1e-5 <= p[2] <= z1+1e-5
               or not bottom-1e-5 <= p[1] <= y1+1e-5 for p in triangle['positions']):
            raise ValueError('Wall AO triangle escaped its actual target band')
        if any(abs(p[0]-plane) > 1e-6 for p in triangle['positions']):
            raise ValueError('Wall AO must retain its one actual source plane')
        a, b, c = triangle['positions']
        n = _cross(_minus(b, a), _minus(c, a))
        if _dot(n, n) < 1e-12 or n[0]*direction <= 0 or abs(n[1])+abs(n[2]) > 1e-8:
            raise ValueError('Wall AO must retain the actual wall front face')
    for index, triangle in enumerate(data['triangles']):
        for other in data['triangles'][:index]:
            if _overlap_area(triangle['positions'], other['positions']) > 1e-9:
                raise ValueError('Overlapping wall AO triangles would multiply twice on web')


def validate_west(data):
    if data.get('version') != 1:
        raise ValueError('Unsupported west wall AO source')
    _validate_geometry(data, 1)
    _vector(data['coefficient'], 2)
    strength, radius = data['coefficient']
    if not 0 <= strength <= 1 or radius <= 0:
        raise ValueError('Invalid west wall AO source coefficient')
    ceiling = data['wall'][4]
    for triangle in data['triangles']:
        _vector(triangle['distance'], 3)
        if any(distance < 0 or not math.isclose(ceiling-p[1], distance, abs_tol=1e-5)
               for p, distance in zip(triangle['positions'], triangle['distance'])):
            raise ValueError('West wall AO must retain its actual distance to the ceiling')
    return data


def _minus(a, b):
    return [x-y for x, y in zip(a, b)]


def _dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def _cross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def _overlap_area(first, second):
    """Convex clipping in the actual wall's YZ plane; shared edges have zero area."""
    polygon = [[p[1], p[2]] for p in first]
    clip = [[p[1], p[2]] for p in second]
    def side(a, b, p):
        return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    orientation = 1 if side(clip[0], clip[1], clip[2]) > 0 else -1
    for a, b in zip(clip, clip[1:]+clip[:1]):
        output = []
        for previous, current in zip(polygon[-1:]+polygon[:-1], polygon):
            sp, sc = side(a, b, previous)*orientation, side(a, b, current)*orientation
            if (sp >= 0) != (sc >= 0):
                t = sp/(sp-sc)
                output.append([p+(c-p)*t for p, c in zip(previous, current)])
            if sc >= 0:
                output.append(current)
        polygon = output
        if not polygon:
            return 0
    return abs(sum(a[0]*b[1]-a[1]*b[0] for a, b in zip(polygon, polygon[1:]+polygon[:1])))/2


def factor(data, point, camera, foreground=None):
    """Source display multiplier at a visible web-world point; includes front/depth clipping."""
    validate(data)
    ray = _minus(point, camera)
    # Optional nearest source-depth-writing transparent foreground point on this ray.
    max_t = 1.0 if foreground is None else min(1.0, _dot(_minus(foreground, camera), ray)/_dot(ray, ray))
    for triangle in data['triangles']:
        a, b, c = triangle['positions']
        e, f = _minus(b, a), _minus(c, a)
        n = _cross(e, f)
        den = _dot(ray, n)
        if den >= -1e-12:
            continue
        t = _dot(_minus(a, camera), n)/den
        if not 0 < t <= max_t:
            continue
        q = [o+r*t-v for o, r, v in zip(camera, ray, a)]
        ee, ef, ff = _dot(e, e), _dot(e, f), _dot(f, f)
        determinant = ee*ff-ef*ef
        u = (_dot(q, e)*ff-_dot(q, f)*ef)/determinant
        v = (_dot(q, f)*ee-_dot(q, e)*ef)/determinant
        if min(u, v, 1-u-v) < 0:
            continue
        distances = [sum(weight*row[k] for weight, row in zip((1-u-v, u, v), triangle['aDist'])) for k in range(4)]
        result = 1
        for name, distance in zip(('floor', 'ceil', 'corner', 'corner'), distances):
            strength, radius = data['coefficients'][name]
            result *= 1-strength*math.exp(-max(distance, 0)/radius)
        return result  # shared triangle edges are rasterized only once on web
    return 1.0


def _number(value):
    s = format(float(value), '.17g')
    return s if '.' in s or 'e' in s.lower() else s+'.0'


def _vec(values):
    return 'float'+str(len(values))+'('+','.join(_number(v) for v in values)+')'


def _wall_code(data, west=False):
    out = []
    for triangle in data['triangles']:
        a, b, c = triangle['positions']
        e, f = _minus(b, a), _minus(c, a)
        n = _cross(e, f)
        ee, ef, ff = _dot(e, e), _dot(e, f), _dot(f, f)
        determinant = ee*ff-ef*ef
        out.extend(['{', 'float den=dot(ray,'+_vec(n)+');', 'if(den < -1e-12) {',
                    'float t=dot('+_vec(a)+'-camera,'+_vec(n)+')/den;',
                    'if(t>0.0 && t<=1.0 && t*SceneDepth.r<=ClothDepth.r) {',
                    'float3 q=camera+ray*t-'+_vec(a)+';',
                    'float u=(dot(q,'+_vec(e)+')*'+_number(ff)+'-dot(q,'+_vec(f)+')*'+_number(ef)+')/'+_number(determinant)+';',
                    'float v=(dot(q,'+_vec(f)+')*'+_number(ee)+'-dot(q,'+_vec(e)+')*'+_number(ef)+')/'+_number(determinant)+';',
                    'if(u>=0.0 && v>=0.0 && u+v<=1.0) {'])
        if west:
            a, b, c = map(_number, triangle['distance'])
            strength, radius = map(_number, data['coefficient'])
            out.extend([f'float distanceToCeiling=(1.0-u-v)*{a}+u*{b}+v*{c};',
                        f'float multiplier=1.0-{strength}*exp(-max(distanceToCeiling,0.0)/{radius});'])
        else:
            a, b, c = map(_vec, triangle['aDist'])
            out.extend([f'float4 distances=(1.0-u-v)*{a}+u*{b}+v*{c};', 'float multiplier=1.0;'])
            for name, channel in zip(('floor', 'ceil', 'corner', 'corner'), 'xyzw'):
                strength, radius = data['coefficients'][name]
                out.append('multiplier*=1.0-'+_number(strength)+'*exp(-max(distances.'+channel+',0.0)/'+_number(radius)+');')
        out.extend(['return Scene.rgb*multiplier;', '}', '}', '}', '}'])
    return out


def code(data, west=None):
    """Scene/WPos/Cam plus linear scene/custom depths; output stays display encoded."""
    validate(data)
    out = ['float3 p=float3(WPos.x,WPos.z,WPos.y)*0.01;',
           'float3 camera=float3(Cam.x,Cam.z,Cam.y)*0.01;', 'float3 ray=p-camera;']
    out.extend(_wall_code(data))
    if west is not None:
        validate_west(west)
        plane = _number(west['wall'][0])
        out.append(f'if(abs(p.x-{plane})<=0.008) {{')
        out.extend(_wall_code(west, west=True))
        out.append('}')
    out.append('return Scene.rgb;')
    return '\n'.join(out)+'\n'
