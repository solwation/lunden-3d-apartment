"""IndoorHalos source binding and after-tonemap shader for the desktop L1007 port."""

from math import isfinite


def finite(value):
    return type(value) in (float, int) and isfinite(value)


def triple(value):
    return isinstance(value, list) and len(value) == 3 and all(finite(v) for v in value)


def linear_rgb(value):
    rgb = [int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in rgb]


def read(measurement):
    row = measurement.get('furnishing', {}).get('indoorHalos')
    if row is None:
        return None
    by_id = {lamp['id']: lamp for lamp in measurement['lights']}
    items = sorted(row['anchors'], key=lambda anchor: anchor['lamp'])
    if not items or len({anchor['lamp'] for anchor in items}) != len(items):
        raise ValueError('Indoor halos require unique source lamps')
    for item in items:
        light = by_id.get(item['lamp'])
        if (light is None or light['kind'] != 'room' or light.get('unit')
                or not triple(item['center']) or light['position']['unreal'] != item['center']
                or not triple(item['colour'])
                or any(abs(actual - expected) > 1e-8 for actual, expected in
                       zip(item['colour'], linear_rgb(light['color']), strict=True))):
            raise ValueError('Indoor halo does not match an original L1007 room lamp: ' + item['lamp'])
    source = row['profile']
    lo, hi = source['day']
    if (not all(finite(source[name]) for name in ('radius', 'toward', 'peak', 'exposureMin', 'exposureOvercast',
                                                'exposureClear', 'windowExposure'))
            or not finite(lo) or not finite(hi) or not 0 <= lo < hi <= 1 or source['radius'] <= 0 or source['toward'] < 0
            or source['minPx'] != 0 or source['above'] != 1
            or min(source[name] for name in ('exposureMin', 'exposureOvercast', 'exposureClear')) <= 0
            or not 0 <= source['peak'] <= 1 or source['windowExposure'] < 0):
        raise ValueError('Unsupported source indoor halo profile')
    daylight = measurement['site']['windowDaylight']
    box = daylight['box']
    lower = [100 * box[key] for key in ('x0', 'z0', 'y0')]
    upper = [100 * box[key] for key in ('x1', 'z1', 'y1')]
    if not triple(lower) or not triple(upper) or not all(lo < hi for lo, hi in zip(lower, upper, strict=True)):
        raise ValueError('Invalid native L1007 window exposure box')
    return {'anchors': items, 'profile': source, 'windowMin': lower, 'windowMax': upper}


def number(n):
    value = format(float(n), '.12g')
    return value if '.' in value or 'e' in value else value + '.0'


def vec(v):
    return 'float3(' + ','.join(map(number, v)) + ')'


def code(spec):
    """Match the web's additive fragment in display space at the real camera-facing plane."""
    p = spec['profile']
    window_min = vec(spec['windowMin'])
    window_max = vec(spec['windowMax'])
    low, high = map(number, p['day'])
    radius = number(p['radius'])
    offset = number(p['toward'])
    peak, floor = map(number, (p['peak'], p['exposureMin']))
    dark, clear, gain = map(number, (p['exposureOvercast'], p['exposureClear'], p['windowExposure']))
    no_glow = ' && '.join(f'Glow{i} <= 0.001' for i in range(len(spec['anchors'])))
    start = f"""
// The closed room's stable daytime exposure. Underground and room transition views are outside this source scope.
if (Daylight < 0.0 || Daylight >= {high} || ({no_glow})) return Scene.rgb;
float day = saturate(Daylight);
float daylightExposure = lerp({dark}, {clear}, day * (1.0 - saturate(Overcast)));
if (day > 0.001 && all(Cam >= {window_min}) && all(Cam <= {window_max}))
    daylightExposure *= 1.0 + {gain} * day;
float dusk = saturate(({high} - day) / ({high} - {low}));
float opacity = {peak} * dusk * dusk * (3.0 - 2.0 * dusk) / max({floor}, daylightExposure);
float3 ray = WPos - Cam;
float depthForward = dot(ray, ResolvedView.ViewForward);
if (depthForward <= 0.0) return Scene.rgb;
float3 added = 0.0;
"""
    parts = [start]
    for i, row in enumerate(spec['anchors']):
        parts.append(f"""
if (Glow{i} > 0.001) {{
    float3 anchor = {vec(row['center'])} - Cam;
    float distanceCm = max(length(anchor), 10.0);
    float3 center = anchor * (1.0 - min({offset}, distanceCm * 0.5) / distanceCm);
    float t = dot(center, ResolvedView.ViewForward) / depthForward;
    if (t > 0.0 && t <= 1.0) {{
        float3 delta = ray * t - center;
        float2 uv = 0.5 + float2(dot(delta, ResolvedView.ViewRight), -dot(delta, ResolvedView.ViewUp)) / (2.0 * {radius});
        if (all(uv >= 0.0) && all(uv <= 1.0)) {{
            float mask = Texture2DSampleLevel(Mask, MaskSampler, uv, 0).r;
            float3 linearRgb = mask * mask * mask * {vec(row['colour'])} * saturate(Glow{i});
            added += lerp(pow(linearRgb, 1.0 / 2.4) * 1.055 - 0.055, linearRgb * 12.92,
                          float3(linearRgb <= 0.0031308)) * opacity;
        }}
    }}
}}
""")
    parts.append('return any(added > 0.0) ? saturate(Scene.rgb + added) : Scene.rgb;\n')
    return ''.join(parts)
