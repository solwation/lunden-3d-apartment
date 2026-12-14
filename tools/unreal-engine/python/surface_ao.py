"""#2489: pure helpers for the web's fixed wall/floor/ceiling contact AO (measurements site.surfaceAO).

No Unreal import, so tests/test_surface_ao.py runs anywhere. The web multiplies its display-encoded frame by
v = prod(1 - s*exp(-d/r)) (src/ao.js) after tone mapping; build_surface_ao.py does the same in an after-tonemap
post-process fed by `data_layout`. A first trial drew the overlays as Modulate translucency through the Neutral curve
and was dropped: most interior light is composited after that pass (docs/verification/2489/surface-ao).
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


def multiplier(data, distances):
    """The web's display multiplier v for aDist = [floor, ceiling, corner0, corner1]."""
    v = 1.0
    for (name,), d in zip(TERMS, distances):
        strength, radius = data['coefficients'][name]
        v *= 1.0 - strength * math.exp(-max(d, 0.0) / radius)
    return v


def _number(value):
    s = format(float(value), '.17g')
    return s if '.' in s or 'e' in s.lower() else s + '.0'


# ---- #2489 step 2: after-tonemap display multiply from a float data texture -------------------------------------
# The Modulate-translucency trial above multiplied before the window-light compositor and the after-tonemap pools,
# so it could not reach the web's look. The post-process below runs where #2372's LivingWallAO runs (after tone
# mapping, before ShadePools) and multiplies the displayed colour by the source v, like the web's DstColor blend.
# A pixel gets a plane's canvas or a wall quad's terms only where its own surface is that overlay's surface: the
# same height window as the overlay's depth test for floors/ceilings (anything standing above the 7 mm overlay hides
# it), and the wall plane +/- a few mm with a facing normal for walls.

DATA_WIDTH = 256
CELL = 0.5  # m, xz grid cell for wall-quad lookup
EDGE_PIXELS = 1.5  # #2833: how far (pixels) outside an overlay's own edge a pixel still takes its value (*guess*)
EDGE_MAX = 0.018  # m: at most this far; below the 2 cm the lookup cells reach round each quad (data_layout)
SLACK_MAX = 0.006  # m: at most this much wider in depth on walls and floors, less than a skirting board or a rug is thick (*guess*)
WALL_NEAR = (-0.008, 0.004)  # m, signed distance of the visible wall surface from the overlay plane (overlay 1 mm in front)


def decode_png(b64):
    """(width, height, [v 0..1 of the red channel]) of an 8-bit non-interlaced PNG (the web canvas' toDataURL)."""
    import base64, struct, zlib
    raw = base64.b64decode(b64, validate=True)
    if raw[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Surface AO canvas is not a PNG')
    pos, idat, w = 8, b'', None
    while pos < len(raw):
        n, kind = struct.unpack('>I4s', raw[pos:pos+8])
        body = raw[pos+8:pos+8+n]
        if kind == b'IHDR':
            w, h, depth, ctype, _, _, interlace = struct.unpack('>IIBBBBB', body)
            if depth != 8 or interlace or ctype not in (0, 2, 4, 6):
                raise ValueError('Unsupported surface AO canvas PNG')
            bpp = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
        elif kind == b'IDAT':
            idat += body
        pos += 12 + n
    data, stride = zlib.decompress(idat), w * bpp
    out, prev = [], bytearray(stride)
    for y in range(h):
        f, line = data[y*(stride+1)], bytearray(data[y*(stride+1)+1:(y+1)*(stride+1)])
        for i in range(stride):
            a = line[i-bpp] if i >= bpp else 0
            b, c = prev[i], prev[i-bpp] if i >= bpp else 0
            if f == 1: line[i] = (line[i] + a) & 255
            elif f == 2: line[i] = (line[i] + b) & 255
            elif f == 3: line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p-a), abs(p-b), abs(p-c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out.extend(line[x*bpp] / 255.0 for x in range(w))
        prev = line
    return w, h, out


def fill_walls(w, h, values, passes=2):
    """The canvas is white in the cells under walls and cabinets. The blend at a wall's foot or top mixed that white in and
    drew a light line along the edge (#2833), so white cells beside a shaded one take the mean of their shaded neighbours."""
    for _ in range(passes):
        out = list(values)
        for i, v in enumerate(values):
            if v < 1.0:
                continue
            x, y = i % w, i // w
            near = [values[k*w + j] for k in range(max(0, y-1), min(h, y+2)) for j in range(max(0, x-1), min(w, x+2))]
            near = [n for n in near if n < 0.95]
            if near:
                out[i] = sum(near) / len(near)
        values = out
    return values


def wall_quads(wall):
    """buildWallAO writes each overlay quad as two consecutive triangles. Returns quads in the overlay's plane:
    a (xz at s=0), u (unit along the wall, oriented so the room-side normal is (-u.z, u.x)), s0, s1, ya, yb and the
    source distances at the corners: corner0/corner1 at s0 and s1, floor/ceiling at ya and yb (all affine)."""
    pos, dist = wall['positions'], wall['aDist']
    out = []
    for q in range(len(pos) // 18):
        verts = [(tuple(pos[3*i:3*i+3]), dist[4*i:4*i+4]) for i in range(6*q, 6*q+6)]
        p0, p1, p2 = (verts[k][0] for k in range(3))
        e, f = [p1[k]-p0[k] for k in range(3)], [p2[k]-p0[k] for k in range(3)]
        n = (e[1]*f[2]-e[2]*f[1], e[2]*f[0]-e[0]*f[2], e[0]*f[1]-e[1]*f[0])  # front face normal (three CCW)
        ln = math.hypot(n[0], n[2])
        if ln < 1e-12 or abs(n[1]) > 1e-6 * max(1.0, ln):
            raise ValueError('Surface AO wall triangle is not vertical')
        nx, nz = n[0]/ln, n[2]/ln
        ux, uz = nz, -nx  # so that (-uz, ux) = (nx, nz)
        ax, az = p0[0], p0[2]
        rows = {}
        for p, d in verts:
            if abs((p[0]-ax)*nx + (p[2]-az)*nz) > 1e-4:
                raise ValueError('Surface AO quad is not planar')
            s = (p[0]-ax)*ux + (p[2]-az)*uz
            rows[(round(s, 5), round(p[1], 5))] = d
        ss, ys = sorted({k[0] for k in rows}), sorted({k[1] for k in rows})
        if len(ss) != 2 or len(ys) != 2 or len(rows) != 4:
            raise ValueError('Surface AO triangles do not pair into rectangles')
        (s0, s1), (ya, yb) = ss, ys
        lo, hi = rows[(s0, ya)], rows[(s1, yb)]
        out.append({'a': (ax, az), 'u': (ux, uz), 's': (s0, s1), 'y': (ya, yb),
                    'corner': (rows[(s0, ya)][2], rows[(s1, ya)][2], rows[(s0, ya)][3], rows[(s1, ya)][3]),
                    'floorCeil': (lo[0], rows[(s0, yb)][0], lo[1], rows[(s0, yb)][1]), 'check': (lo, hi)})
    return out


def quad_factor(data, quad, x, y, z):
    """CPU reference of the shader's wall term at a point on the quad (for tests)."""
    (ax, az), (ux, uz) = quad['a'], quad['u']
    s = (x-ax)*ux + (z-az)*uz
    ts = (s - quad['s'][0]) / (quad['s'][1] - quad['s'][0])
    ty = (y - quad['y'][0]) / (quad['y'][1] - quad['y'][0])
    c = quad['corner']
    fc = quad['floorCeil']
    d = [fc[0] + (fc[1]-fc[0])*ty, fc[2] + (fc[3]-fc[2])*ty, c[0] + (c[1]-c[0])*ts, c[2] + (c[3]-c[2])*ts]
    return multiplier(data, d)


def plane_rect(plane):
    """(x0, z0, width, depth) of the canvas mapping u = (x-x0)/width, v = (z-z0)/depth, and the covered xz box."""
    rows = plane['vertices']
    a = min(rows, key=lambda r: r[3]); b = max(rows, key=lambda r: r[3])
    c = min(rows, key=lambda r: r[4]); d = max(rows, key=lambda r: r[4])
    width = (b[0]-a[0]) / (b[3]-a[3]); depth = (d[2]-c[2]) / (d[4]-c[4])
    x0, z0 = a[0] - a[3]*width, c[2] - c[4]*depth
    box = (min(r[0] for r in rows), min(r[2] for r in rows), max(r[0] for r in rows), max(r[2] for r in rows))
    return (x0, z0, width, depth), box


def plane_rects(plane):
    """The overlay's own rectangles (the stair opening is cut out of the source plane), as xz boxes."""
    rows, idx = plane['vertices'], plane['indices']
    if len(idx) % 6:
        raise ValueError('Surface AO plane is not made of quads')
    out = []
    for q in range(0, len(idx), 6):
        pts = [rows[i] for i in idx[q:q+6]]
        out.append((min(r[0] for r in pts), min(r[2] for r in pts), max(r[0] for r in pts), max(r[2] for r in pts)))
    if len(out) > 4:
        raise ValueError('Surface AO plane has more than four rectangles')
    return out + [(1.0, 1.0, -1.0, -1.0)] * (4 - len(out))  # empty boxes


def data_layout(data):
    """Float4 texels: [planes 3 each][quads 4 each][grid headers][grid indices 4 per texel][canvas scalars 4 per texel]."""
    import struct
    planes, canvases = [], []
    for unit in data['units']:
        for plane in unit['planes']:
            w, h, values = decode_png(plane['png'])
            if (w, h) != (plane['width'], plane['height']):
                raise ValueError('Surface AO canvas size differs from its record')
            planes.append((plane, plane_rect(plane), w, h))
            canvases.append(fill_walls(w, h, values))
    quads = [q for unit in data['units'] for wall in unit['walls'] for q in wall_quads(wall)]
    xs = [v for q in quads for v in (q['a'][0] + q['u'][0]*q['s'][0], q['a'][0] + q['u'][0]*q['s'][1])]
    zs = [v for q in quads for v in (q['a'][1] + q['u'][1]*q['s'][0], q['a'][1] + q['u'][1]*q['s'][1])]
    gx0, gz0 = math.floor(min(xs)) - 1.0, math.floor(min(zs)) - 1.0
    nx, nz = int(math.ceil((max(xs) + 1.0 - gx0) / CELL)), int(math.ceil((max(zs) + 1.0 - gz0) / CELL))
    cells = [[] for _ in range(nx*nz)]
    for i, q in enumerate(quads):
        ends = [(q['a'][0] + q['u'][0]*s, q['a'][1] + q['u'][1]*s) for s in q['s']]
        i0, i1 = (int((min(e[0] for e in ends) - 0.02 - gx0) // CELL), int((max(e[0] for e in ends) + 0.02 - gx0) // CELL))
        k0, k1 = (int((min(e[1] for e in ends) - 0.02 - gz0) // CELL), int((max(e[1] for e in ends) + 0.02 - gz0) // CELL))
        for k in range(k0, k1+1):
            for j in range(i0, i1+1):
                cells[k*nx + j].append(i)
    texels = []
    plane_base = 0
    scalar_cursor = 0
    canvas_offsets = []
    for values in canvases:
        canvas_offsets.append(scalar_cursor); scalar_cursor += len(values)
    for (plane, ((x0, z0, width, depth), box), w, h), offset in zip(planes, canvas_offsets):
        texels.append((x0, z0, width, depth))
        texels.append((plane['y'], 1.0 if plane['kind'] == 'floor' else -1.0, float(offset), float(w)))
        texels.extend(plane_rects(plane))
        texels.append((float(h), 0.0, 0.0, 0.0))
    quad_base = len(texels)
    for q in quads:
        texels.append((q['a'][0], q['a'][1], q['u'][0], q['u'][1]))
        texels.append((q['s'][0], q['s'][1], q['y'][0], q['y'][1]))
        texels.append(q['corner'])
        texels.append(q['floorCeil'])
    header_base = len(texels)
    index_base = header_base + len(cells)
    flat = []
    for cell in cells:
        texels.append((float(len(flat)), float(len(cell)), 0.0, 0.0))
        flat.extend(cell)
    flat += [0] * (-len(flat) % 4)
    texels.extend(tuple(float(v) for v in flat[i:i+4]) for i in range(0, len(flat), 4))
    canvas_base = len(texels)
    scalars = [v for values in canvases for v in values]
    scalars += [1.0] * (-len(scalars) % 4)
    texels.extend(tuple(scalars[i:i+4]) for i in range(0, len(scalars), 4))
    height = (len(texels) + DATA_WIDTH - 1) // DATA_WIDTH
    padded = texels + [(0.0, 0.0, 0.0, 0.0)] * (DATA_WIDTH*height - len(texels))
    raw = b''.join(struct.pack('<4f', *row) for row in padded)
    return {'width': DATA_WIDTH, 'height': height, 'raw': raw, 'texels': texels, 'planes': len(planes), 'plane_base': plane_base,
            'quads': len(quads), 'quad_base': quad_base, 'header_base': header_base, 'index_base': index_base,
            'canvas_base': canvas_base, 'grid': (gx0, gz0, nx, nz), 'max_cell': max(len(c) for c in cells)}


# The depth and normal belong to the frame's jittered sample, the displayed colour to the pixel's centre, so along an
# inside corner a wall pixel could take the ceiling's value and the other way round (#2833, thin dashes). The centre's ray
# meets the nearest of the planes that the pixel and its four neighbours lie on, as long as those form an inside corner.
CENTRE = """{
 float zc=SceneDepth.r*0.01;
 float3 right=View.ViewRight.xzy,up=View.ViewUp.xzy;
 float2 proj=float2(View.ViewToClip[0][0],View.ViewToClip[1][1]);
 float3 dir=(p-cam)/zc;
 float3 mid=dir+right*(View.ViewToClip[2][0]/proj.x)+up*(View.ViewToClip[2][1]/proj.y);
 float2 uv=GetDefaultSceneTextureUV(Parameters,1);
 float pix=2.0*zc*View.ViewSizeAndInvSize.z/proj.x;
 float facing=dot(mid,n);
 float best=abs(facing)>0.001?dot(p-cam,n)/facing:zc;
 float3 bn=n;
 [unroll] for(int i=0;i<4;++i){
  float2 o=i==0?float2(1,0):(i==1?float2(-1,0):(i==2?float2(0,1):float2(0,-1)));
  float2 at=uv+o*View.BufferSizeAndInvSize.zw;
  float z=SceneTextureLookup(at,1,false).r*0.01;
  float3 m=normalize(SceneTextureLookup(at,8,false).xzy);
  float3 q=cam+(dir+right*(o.x*2.0*View.ViewSizeAndInvSize.z/proj.x)-up*(o.y*2.0*View.ViewSizeAndInvSize.w/proj.y))*z;
  if(dot(m,n)>0.9 || length(q-p)>0.03+20.0*pix || dot(p-q,m)<-0.002 || dot(q-p,n)<-0.002) continue;
  float down=dot(mid,m);
  if(down>-0.001) continue;
  float t=dot(q-cam,m)/down;
  if(t>0.0 && t<best){best=t; bn=m;}
 }
 if(abs(best-zc)<0.03+20.0*pix){p=cam+mid*best; n=bn;}
}
"""


def post_code(data, layout, debug=False):
    """Custom node (after tonemapping): Scene, WPos and Cam (cm), N (world normal), SceneDepth, ClothDepth, AoData.
    Floor/ceiling overlays use the web's own depth test: the camera ray crosses the front of the overlay plane, inside
    its rectangles, before reaching the visible surface. They shade only surfaces that face up or down: the top 7 mm of
    a wall is also behind the ceiling's overlay, and taking both values drew dark dashes along the edge (#2833). Wall
    pixels use the overlay plane +/- mm and a facing normal.
    The depth is the jittered sample's, so a pixel in a corner can lie up to a pixel outside every overlay; it stayed
    unshaded and showed as a light dot (#2833). Within `edge` of an overlay's border the nearest border value holds, unless
    the pixel lies inside another quad."""
    def f(v):
        return _number(v)
    gx0, gz0, nx, nz = layout['grid']
    coeff = data['coefficients']
    strength = 'float4(' + ','.join(f(coeff[k][0]) for k in ('floor', 'ceil', 'corner', 'corner')) + ')'
    radius = 'float4(' + ','.join(f(coeff[k][1]) for k in ('floor', 'ceil', 'corner', 'corner')) + ')'
    L = lambda idx: f'AoData.Load(int3(({idx}) & 255, ({idx}) >> 8, 0))'
    return f"""float3 p=float3(WPos.x,WPos.z,WPos.y)*0.01;
float3 n=normalize(float3(N.x,N.z,N.y));
if(ClothDepth.r<SceneDepth.r-1.0) return Scene.rgb;
float v=1.0;
float3 cam=float3(Cam.x,Cam.z,Cam.y)*0.01;
{CENTRE}float3 ray=p-cam;
float edge=min({f(EDGE_PIXELS)}*2.0*length(ray)/(View.ViewToClip[1][1]*View.ViewSizeAndInvSize.y),{f(EDGE_MAX)});
float slack=min(edge,{f(SLACK_MAX)});
float rim=edge;
if(abs(n.y)>=0.3) [loop] for(int i=0;i<{layout['planes']};++i){{
 int b={layout['plane_base']}+i*7;
 float4 k={L('b+1')};
 if(abs(ray.y)<1e-6 || k.y*(cam.y-k.x)<=0.0) continue;
 float t=(k.x-cam.y)/ray.y;
 if(t>1.0 && n.y*k.y>0.3 && abs(p.y-k.x)<(k.y<0.0?edge:slack)) t=1.0;
 if(t<=0.0 || t>1.0) continue;
 float2 q=cam.xz+ray.xz*t;
 bool inside=false;
 [unroll] for(int r=0;r<4;++r){{
  float4 box={L('b+2+r')};
  inside=inside || (box.z>box.x && q.x>=box.x-rim && q.y>=box.y-rim && q.x<=box.z+rim && q.y<=box.w+rim);
 }}
 if(!inside) continue;
 float4 m={L('b')};
 float h={L('b+6')}.x;
 float fx=clamp((q.x-m.x)/m.z,0.0,1.0)*k.w-0.5;
 float fz=clamp((q.y-m.y)/m.w,0.0,1.0)*h-0.5;
 int ix=(int)floor(fx);
 int iz=(int)floor(fz);
 float tx=fx-ix;
 float tz=fz-iz;
 int w=(int)k.w;
 int hh=(int)h;
 float s[4];
 [unroll] for(int c=0;c<4;++c){{
  int cx=clamp(ix+(c&1),0,w-1);
  int cz=clamp(iz+(c>>1),0,hh-1);
  int si=(int)k.z+cz*w+cx;
  int ti={layout['canvas_base']}+(si>>2);
  float4 tt={L('ti')};
  int lane=si&3;
  s[c]=lane==0?tt.x:(lane==1?tt.y:(lane==2?tt.z:tt.w));
 }}
 v*=lerp(lerp(s[0],s[1],tx),lerp(s[2],s[3],tx),tz);
 break;
}}
if(abs(n.y)<0.3){{
 int gx=(int)floor((p.x-({f(gx0)}))/{f(CELL)});
 int gz=(int)floor((p.z-({f(gz0)}))/{f(CELL)});
 if(gx>=0 && gz>=0 && gx<{nx} && gz<{nz}){{
  float4 hd={L(f"{layout['header_base']}+gz*{nx}+gx")};
  int first=(int)hd.x;
  int count=(int)hd.y;
  float outer=1.0;
  [loop] for(int j=0;j<count;++j){{
   int li=first+j;
   float4 lt={L(f"{layout['index_base']}+(li>>2)")};
   int lane=li&3;
   int qi=(int)(lane==0?lt.x:(lane==1?lt.y:(lane==2?lt.z:lt.w)));
   int b={layout['quad_base']}+qi*4;
   float4 au={L('b')};
   float2 rel=p.xz-au.xy;
   float2 nn=float2(-au.w,au.z);
   float d=dot(rel,nn);
   if(d<{f(WALL_NEAR[0])}-slack || d>{f(WALL_NEAR[1])}+slack || dot(n.xz,nn)<0.7) continue;
   float4 sy={L('b+1')};
   float s=dot(rel,au.zw);
   if(s<sy.x-edge || s>sy.y+edge || p.y<sy.z-edge || p.y>sy.w+edge) continue;
   float ts=saturate((s-sy.x)/(sy.y-sy.x));
   float ty=saturate((p.y-sy.z)/(sy.w-sy.z));
   float4 cc={L('b+2')};
   float4 fc={L('b+3')};
   float4 dd=float4(lerp(fc.x,fc.y,ty),lerp(fc.z,fc.w,ty),lerp(cc.x,cc.y,ts),lerp(cc.z,cc.w,ts));
   if((d<{f(WALL_NEAR[0])} || d>{f(WALL_NEAR[1])}) && min(min(dd.x,dd.y),min(dd.z,dd.w))>2.0*edge) continue;
   float4 w4=1.0-{strength}*exp(-max(dd,0.0)/{radius});
   outer=w4.x*w4.y*w4.z*w4.w;
   if(s>=sy.x && s<=sy.y && p.y>=sy.z && p.y<=sy.w) break;
  }}
  v*=outer;
 }}
}}
""" + ('return float3(v, abs(n.y), saturate(SceneDepth.r/2000.0));\n' if debug else 'return Scene.rgb*v;\n')
