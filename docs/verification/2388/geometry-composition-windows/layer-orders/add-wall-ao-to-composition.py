"""Insert the browser's actual ground-floor wall overlay geometry into the fixed proof shader."""
import argparse
import json
import math
from pathlib import Path


def hlsl_number(value):
    if not math.isfinite(value):
        raise ValueError('The source overlay has a non-finite component')
    rendered = format(value, '.12g')
    return rendered if '.' in rendered or 'e' in rendered.lower() else rendered + '.0'


def hlsl_vector(values):
    return f'float{len(values)}(' + ','.join(map(hlsl_number,values)) + ')'


def generate(shader, data):
    triangles = data['triangles']
    if not 0 < len(triangles) <= 514 or data['order'] != 1 or data['depthWrite'] or not data['depthTest']:
        raise ValueError('Unexpected wall source overlay topology or depth setup')
    vertex_columns = [
        ('WallA',3,[r['positions'][0] for r in triangles]),
        ('WallB',3,[r['positions'][1] for r in triangles]),
        ('WallC',3,[r['positions'][2] for r in triangles]),
        ('WallDistA',4,[r['distances'][0] for r in triangles]),
        ('WallDistB',4,[r['distances'][1] for r in triangles]),
        ('WallDistC',4,[r['distances'][2] for r in triangles]),
    ]
    arrays = '\n'.join(
        f'static const float{size} {name}[{len(triangles)}] = {{\n    ' +
        ',\n    '.join(map(hlsl_vector,rows)) + '\n};'
        for name,size,rows in vertex_columns
    )
    strengths = hlsl_vector([data['coefficients'][kind][0] for kind in ('floor','ceil','corner','corner')])
    radii = hlsl_vector([data['coefficients'][kind][1] for kind in ('floor','ceil','corner','corner')])
    code = f'''
// Browser wall-AO surfaces, in glTF metres. Use the existing opaque depth to
// clip the actual overlay triangles. Allow a 2 mm geometric bias for the
// source material's polygon offset and depth reconstructions at wall contacts.
{arrays}
if (ApplyWallAO <= 0.0) return lerp(Background, glass, CompositionAlpha);
float4 wallStrength = {strengths};
float4 wallRadius = {radii};
float throughput = 1.0;
float lastT = -1.0;
float endT = 1.0 + 0.002 / max(length(ray), 1.0e-6);
[loop] for (int i = 0; i < {len(triangles)}; ++i)
{{
    float3 a = WallA[i];
    float3 e0 = WallB[i] - a;
    float3 e1 = WallC[i] - a;
    float3 normal = cross(e0,e1);
    float denom = dot(ray,normal);
    if (denom < -1.0e-10)
    {{
        float t = dot(a-camera,normal) / denom;
        if (t > 0.0 && t <= endT && abs(t-lastT) > 1.0e-6)
        {{
            float3 q = camera + ray*t - a;
            float ee = dot(e0,e0);
            float ff = dot(e1,e1);
            float ef = dot(e0,e1);
            float determinant = ee*ff - ef*ef;
            float u = (dot(q,e0)*ff - dot(q,e1)*ef) / determinant;
            float v = (dot(q,e1)*ee - dot(q,e0)*ef) / determinant;
            if (u >= 0.0 && v >= 0.0 && u+v <= 1.0)
            {{
                float4 d = WallDistA[i]*(1-u-v) + WallDistB[i]*u + WallDistC[i]*v;
                float4 weight = 1.0 - wallStrength * exp(-max(d, 0.0) / wallRadius);
                throughput *= weight.x * weight.y * weight.z * weight.w;
                lastT = t;
            }}
        }}
    }}
}}
return lerp(Background, glass * throughput, CompositionAlpha);
'''
    final_line = 'return lerp(Background, glass, CompositionAlpha);'
    if shader.count(final_line) != 1:
        raise ValueError('Wrong baseline shader for browser wall overlay')
    return shader.replace(final_line, code)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base_shader', type=Path)
    parser.add_argument('capture_json', type=Path)
    args = parser.parse_args()
    [shot] = json.loads(args.capture_json.read_text())['shots']
    print(generate(args.base_shader.read_text(), shot['wallAO']))
