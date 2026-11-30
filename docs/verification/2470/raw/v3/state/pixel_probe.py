"""Read native RGB/RGBA PNG bytes; no image mutation or third party dependencies."""
from pathlib import Path
import hashlib
import struct
import zlib


def read_png(path):
    data = Path(path).read_bytes()
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        raise ValueError('Not a PNG')
    at, packed, ended = 8, [], False
    while at < len(data):
        if at + 12 > len(data):
            raise ValueError('Incomplete PNG chunk')
        size = struct.unpack('>I', data[at:at+4])[0]
        kind, body = data[at+4:at+8], data[at+8:at+8+size]
        if len(body) != size or at + 12 + size > len(data):
            raise ValueError('Incomplete PNG payload')
        expected = struct.unpack('>I', data[at+8+size:at+12+size])[0]
        if zlib.crc32(kind + body) & 0xffffffff != expected:
            raise ValueError('PNG CRC mismatch')
        if kind == b'IHDR':
            w,h,depth,color,compression,filters,interlace = struct.unpack('>IIBBBBB',body)
            if depth != 8 or color not in (2,6) or compression or filters or interlace:
                raise ValueError('Only native noninterlaced RGB/RGBA 8-bit PNG supported')
            bpp = 3 if color == 2 else 4
        elif kind == b'IDAT':
            packed.append(body)
        elif kind == b'IEND':
            ended = True
            break
        at += size + 12
    if not ended:
        raise ValueError('PNG not complete yet')
    raw=zlib.decompress(b''.join(packed));stride=w*bpp
    if len(raw) != h*(stride+1):
        raise ValueError('PNG decoded length mismatch')
    rows=[];previous=bytearray(stride)
    def paeth(a,b,c):
        v=a+b-c;pa,pb,pc=abs(v-a),abs(v-b),abs(v-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        start=y*(stride+1);kind=raw[start];row=bytearray(raw[start+1:start+1+stride])
        if kind not in range(5):raise ValueError('Unknown PNG filter')
        for x in range(stride):
            a=row[x-bpp] if x>=bpp else 0;b=previous[x];c=previous[x-bpp] if x>=bpp else 0
            row[x]=(row[x]+(0 if kind==0 else a if kind==1 else b if kind==2 else (a+b)//2 if kind==3 else paeth(a,b,c)))&255
        rows.append([tuple(row[x:x+3]) for x in range(0,stride,bpp)]);previous=row
    return w,h,rows


def measure(path):
    w,h,pixels=read_png(path);nonblack=[y for y,row in enumerate(pixels) if any(v!=(0,0,0) for v in row)]
    if not nonblack:raise ValueError('Completely black image')
    top,bottom=min(nonblack),max(nonblack);edges=[]
    for y in range(max(top,bottom-5),bottom+1):
        row=pixels[y];previous=pixels[max(0,y-1)]
        edges.append({'y':y,'g0':sum(v[1]==0 for v in row),'g255':sum(v[1]==255 for v in row),
                      'greenDeviationAbove40':sum(abs(v[1]-(v[0]+v[2])/2)>40 for v in row),
                      'channelJumpsAbove40':[sum(abs(a[c]-b[c])>40 for a,b in zip(row,previous)) for c in range(3)]})
    # Diagnostic trigger, not a general image quality or memory initialization oracle.
    nonblack_x=[x for x in range(w) if any(pixels[y][x]!=(0,0,0) for y in range(h))]
    left,right=min(nonblack_x),max(nonblack_x)
    boundaries={}
    positions={
        'top':[(x,y) for y in range(top,min(top+6,bottom+1)) for x in range(left,right+1)],
        'bottom':[(x,y) for y in range(max(top,bottom-5),bottom+1) for x in range(left,right+1)],
        'left':[(x,y) for x in range(left,min(left+6,right+1)) for y in range(top,bottom+1)],
        'right':[(x,y) for x in range(max(left,right-5),right+1) for y in range(top,bottom+1)]}
    for name,coords in positions.items():
        examples=[];zeros=[0,0,0]
        for x,y in coords:
            rgb=pixels[y][x]
            for channel in range(3):
                if rgb[channel]==0 and min(rgb[k] for k in range(3) if k!=channel)>40:
                    zeros[channel]+=1
                    if len(examples)<8:examples.append({'x':x,'y':y,'rgb':list(rgb),'zeroChannel':channel})
        boundaries[name]={'pixelsExamined':len(coords),'zeroChannelOtherTwoAbove40':zeros,
            'magentaDeviationAbove40':sum(min(pixels[y][x][0],pixels[y][x][2])-pixels[y][x][1]>40 for x,y in coords),
            'greenDeviationAbove40':sum(abs(pixels[y][x][1]-(pixels[y][x][0]+pixels[y][x][2])/2)>40 for x,y in coords),
            'examples':examples}
    suspect=any(r['greenDeviationAbove40']>=32 and r['channelJumpsAbove40'][1]-max(r['channelJumpsAbove40'][0],r['channelJumpsAbove40'][2])>=32 for r in edges)
    return {'sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest(),'size':[w,h],
            'nonBlackBoundsYInclusive':[top,bottom],'topAllBlackRows':top,'bottomAllBlackRows':h-bottom-1,
            'edgeRows':edges,'inferredNonBlackRectExclusive':[left,top,right+1,bottom+1],
            'allFourBoundaries':boundaries,'boundaryMetricLimitation':'Six original rows/columns per inferred boundary; metrics are diagnostic, not an automatic artifact classifier',
            'originalLikeGreenEdgeTrigger':suspect,
            'triggerMeaning':'At least 32 green-deviation pixels and 32 excess green row-jumps in a final scene row; diagnostic only'}
