"""Add the source's planar and furniture contact AO to the Windows glass probe."""
import argparse
import json
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent
sys.path.insert(0, str(folder))
ns = __import__('runpy').run_path(str(folder.parent/'layer-orders/add-wall-ao-to-composition.py'))
number, vector = ns['hlsl_number'], ns['hlsl_vector']
IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def planar_code(plane):
    i=plane['index']
    points=plane['points']
    triangles=plane['triangles']
    if plane['world'] != IDENTITY or plane['side'] != 0 or not plane['depthTest'] or not plane['polygonOffset']:
        raise ValueError(f'Unexpected source plane setup {i}')
    if len(points) % 4 or len(triangles) != len(points)*3//2:
        raise ValueError(f'Unexpected source plane topology {i}')
    y = points[0][1]
    if any(abs(p[1]-y)>1e-6 for p in points):
        raise ValueError(f'Planar AO vertices do not share their source height {i}')
    a, b, c = (points[j] for j in triangles[:3])
    ny = (b[2]-a[2])*(c[0]-a[0]) - (b[0]-a[0])*(c[2]-a[2])
    facing = '>' if ny < 0 else '<'
    edge_x = sorted(points, key=lambda p:p[0])
    edge_z = sorted(points, key=lambda p:p[2])
    sx = (edge_x[-1][3]-edge_x[0][3])/(edge_x[-1][0]-edge_x[0][0])
    sz = (edge_z[-1][4]-edge_z[0][4])/(edge_z[-1][2]-edge_z[0][2])
    tx = edge_x[0][3]-edge_x[0][0]*sx
    tz = edge_z[0][4]-edge_z[0][2]*sz
    if not all(abs(p[3]-p[0]*sx-tx)<1e-7 and abs(p[4]-p[2]*sz-tz)<1e-7 for p in points):
        raise ValueError(f'Unexpected non-affine source UVs {i}')
    rects=[]
    for start in range(0,len(points),4):
        rect=points[start:start+4]
        left,right=sorted(set(p[0] for p in rect))
        near,far=sorted(set(p[2] for p in rect))
        rects.append(f'(p.x >= {number(left)} && p.x <= {number(right)} && '
                     f'p.y >= {number(near)} && p.y <= {number(far)})')
    uv=f'(p * {vector((sx,sz))} + {vector((tx,tz))})'
    return f'''
    // Source AO plane {i}. Affine UVs are taken from its authored mesh.
    if (ray.y {facing} 1e-8 * {1 if facing == '>' else -1})
    {{
        float t = ({number(y)} - camera.y) / ray.y;
        float2 p = camera.xz + ray.xz * t;
        if (t>0.0 && t<=endT && ({' || '.join(rects)}))
        {{
            float maskLinear = saturate(SourceAo{i}.SampleLevel(SourceAo{i}Sampler, {uv}, 0).r);
            surfaceThroughput *= maskLinear <= 0.0031308 ? 12.92 * maskLinear : 1.055 * pow(maskLinear, 1.0/2.4) - 0.055;
        }}
    }}
'''


def contact_code(contact):
    positions=[]; bases_x=[]; bases_z=[]; halves=[]
    for row in contact['footprints']:
        values=row['world']; h=row['half']
        if abs(values[1])+abs(values[9])>1e-6:
            raise ValueError('Contact footprint left ground plane')
        x,z=(values[0],values[2]),(values[8],values[10])
        ll=lambda q:q[0]**2+q[1]**2
        if abs(sum(a*b for a,b in zip(x,z,strict=True)))>1e-6:
            raise ValueError('Contact footprint is sheared')
        positions.append(values[12:15])
        bases_x.append([a/ll(x) for a in x])
        bases_z.append([a/ll(z) for a in z])
        halves.append(h)
    count=len(positions)
    if not 0<count<1000:
        raise ValueError('Unexpected number of source contact footprints')
    arrays=[('Origin',3,positions),('AxisX',2,bases_x),('AxisZ',2,bases_z),('Half',2,halves)]
    serialized='\n'.join(
        f'static const float{size} Contact{name}[{count}] = {{\n    ' +
        ',\n    '.join(map(vector, vals))+'\n};'
        for name,size,vals in arrays)
    soft,radius,strength=(number(contact['constants'][key]) for key in ('uSoft','uRadius','uStrength'))
    return f'''
    // Source instanced furniture footprints. The captured instance transforms
    // and dimensions come from the existing contact-shadow mesh.
    {serialized}
    if (ray.y < -1e-8)
    {{
        [loop] for (int j=0; j<{count}; ++j)
        {{
            float3 origin = ContactOrigin[j];
            float t = (origin.y - camera.y) / ray.y;
            if (t > 0.0 && t <= endT)
            {{
                float2 delta = camera.xz + ray.xz*t - origin.xz;
                float2 uv = float2(dot(ContactAxisX[j],delta),dot(ContactAxisZ[j],delta));
                if (all(abs(uv) <= 0.5))
                {{
                    float2 halfSize = ContactHalf[j];
                    float2 p = uv*2.0*(halfSize + {soft});
                    float radius = min({radius}, min(halfSize.x,halfSize.y));
                    float2 q = abs(p)-halfSize+radius;
                    float d = length(max(q,0.0)) + min(max(q.x,q.y),0.0) - radius;
                    surfaceThroughput *= 1.0 - {strength} * (1.0 - smoothstep(-{soft},{soft},d));
                }}
            }}
        }}
    }}
'''


def build(shader, shot):
    after='if (ApplyWallAO > 1.5) return lerp(Background, glass, CompositionAlpha) * throughput;'
    if shader.count(after)!=1:
        raise ValueError('Unexpected original wall compositor')
    code='\n'.join(planar_code(plane) for plane in shot['overlayGeometry']) + contact_code(shot['contactShadow'])
    return shader.replace(after,
        'if (ApplyWallAO > 2.5) {\nfloat surfaceThroughput = 1.0;\n' + code +
        '\nif (ApplyWallAO > 5.5) return surfaceThroughput.xxx;'
        '\nif (ApplyWallAO > 4.5) return lerp(Background, glass * surfaceThroughput, CompositionAlpha) * throughput;'
        '\nif (ApplyWallAO > 3.5) return lerp(Background, glass, CompositionAlpha) * (surfaceThroughput * throughput);'
        '\nreturn lerp(Background, glass * (surfaceThroughput * throughput), CompositionAlpha);\n}\n' + after)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base_shader',type=Path)
    parser.add_argument('source_json',type=Path)
    args=parser.parse_args()
    [shot]=json.loads(args.source_json.read_text())['shots']
    print(build(args.base_shader.read_text(),shot),end='')
