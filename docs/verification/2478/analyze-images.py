"""Offline integrity and exact-pixel comparison. Never modifies original PNGs."""
from pathlib import Path
import hashlib,json,struct,zlib
from PIL import Image,ImageChops,ImageStat
STATE=Path(__file__).resolve().parent

def inspect(path):
    data=path.read_bytes();assert data[:8]==b'\x89PNG\r\n\x1a\n';offset=8;chunks=[]
    while offset<len(data):
        length=struct.unpack('>I',data[offset:offset+4])[0];kind=data[offset+4:offset+8];payload=data[offset+8:offset+8+length]
        assert offset+12+length<=len(data),'Truncated PNG'
        crc=struct.unpack('>I',data[offset+8+length:offset+12+length])[0];assert zlib.crc32(kind+payload)&0xffffffff==crc,'PNG CRC mismatch'
        chunks.append(kind.decode('ascii'));offset+=12+length
        if kind==b'IEND':break
    assert chunks[0]=='IHDR' and chunks[-1]=='IEND' and offset==len(data)
    with Image.open(path) as im:
        im.load();assert im.size==(640,360);pixels=im.convert('RGBA')
    return {'path':str(path),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest(),'size':[640,360],'crcAndIendPassed':True,'originalUnmodified':True},pixels

result={'passed':False,'criterion':'Exact decoded RGBA equality for each matched camera; no invented visual tolerance','images':[],'pairs':[],'error':None}
try:
    native=json.loads((STATE/'images/comparison-result.json').read_text())
    result['nativeComparisonCompleted']=native['completed'];assert native['completed'] and native['completedOriginalPNGs']==4 and native['componentsUnchanged']
    for name in ['fruit-bowl','start']:
        a,ap=inspect(STATE/'images'/('A-saved-fallback-'+name+'.png'));b,bp=inspect(STATE/'images'/('B-legacy-raster-'+name+'.png'))
        result['images'] += [a,b];delta=ImageChops.difference(ap,bp);raw=delta.tobytes();different=sum(any(raw[i:i+4]) for i in range(0,len(raw),4))
        result['pairs'].append({'camera':name,'exactRGBAEqual':ap.tobytes()==bp.tobytes(),'changedPixels':different,'maxAbsoluteChannelDelta':max(raw),'rmsByRGBA':ImageStat.Stat(delta).rms})
    result['passed']=all(p['exactRGBAEqual'] for p in result['pairs'])
except BaseException as failure:result['error']=repr(failure)
(STATE/'image-comparison.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
raise SystemExit(0 if result['passed'] else 1)
