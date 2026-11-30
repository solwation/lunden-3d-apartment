"""One offline derivation of already-rendered PNG streams; no rendering, recoding or suffix publication."""
import ast
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib
from PIL import Image

SOURCE=Path('/home/devcontainers/wt/codex-2551-linux')
sys.path.insert(0,str(SOURCE/'tools/unreal-engine/python'))
from png_export import write_png
P=Path(__file__).parent
RAW=P.parent/'2544/rendered-3/images'
OUT=P/'repaired-images'
OUT.mkdir(exist_ok=False)
sha=lambda raw:hashlib.sha256(raw).hexdigest()
old={Path(row['path']).name:row for row in json.loads((RAW.parent/'png-structure-diagnosis.json').read_text())['images']}
reader=P.parent/'2478/attempt-2/analyze-images.py'
reader_raw=reader.read_bytes()
assert sha(reader_raw)=='4182a97219bb224281024993aa783d56941cf885f25231cf8cb6ce34f4071130'
tree=ast.parse(reader_raw);tree.body=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='inspect']
assert len(tree.body)==1
namespace=dict(Path=Path,hashlib=hashlib,struct=struct,zlib=zlib,Image=Image)
exec(compile(tree,str(reader),'exec'),namespace)
result={'passed':False,'nativeExecuted':False,'reRendered':False,'reEncoded':False,'derivedFiles':True,
        'sourceHelper':str(SOURCE/'tools/unreal-engine/python/png_export.py'),
        'sourceHelperSHA256':sha((SOURCE/'tools/unreal-engine/python/png_export.py').read_bytes()),
        'strictReaderSHA256':sha(reader_raw),'strictReaderEntryPointExecuted':False,'images':[]}
try:
    for name in ['patio-winter','patio-summer','patio-winter-return']:
        raw_path=RAW/(name+'.png');before=raw_path.stat();raw=raw_path.read_bytes();target=OUT/raw_path.name
        report=write_png(raw,target,640,360)
        final=target.read_bytes();assert raw[:len(final)]==final
        expected=old[raw_path.name]
        assert report['rawSHA256']==expected['sha256'] and report['pngSHA256']==expected['validPngPrefixSha256']
        assert report['suffixBytes']==expected['trailingBytes'] and report['suffixSHA256']==expected['trailingSha256']
        chunks=[];offset=8
        while offset<len(final):
            length=struct.unpack('>I',final[offset:offset+4])[0];end=offset+12+length
            assert raw[offset:end]==final[offset:end]
            chunks.append({'kind':final[offset+4:offset+8].decode('ascii'),'offset':offset,'bytes':end-offset,
                           'sha256':sha(final[offset:end]),'everyChunkByteIdentical':True})
            offset=end
        assert offset==len(final) and chunks[-1]['kind']=='IEND'
        with Image.open(raw_path) as image:
            image.load();raw_rgba=image.convert('RGBA').tobytes()
        strict,pixels=namespace['inspect'](target)
        final_rgba=pixels.tobytes();pixels.close()
        assert raw_rgba==final_rgba and sha(final_rgba)==expected['decodedRGBAsha256']
        after=raw_path.stat()
        assert (before.st_ino,before.st_size,before.st_mtime_ns)==(after.st_ino,after.st_size,after.st_mtime_ns)
        assert sha(raw_path.read_bytes())==report['rawSHA256']
        # The old inspect() label means this input was unchanged by inspection.
        # These files ARE derived streams, never relabelled unchanged whole raw exports.
        strict['originalUnmodified']=False;strict['derivedStreamUnmodifiedByInspection']=True
        result['images'].append(dict(report,name=name,rawPath=str(raw_path),derivedPath=str(target),
              rawOriginalUnchanged=True,rawOriginalMtimeNs=before.st_mtime_ns,chunks=chunks,
              allChunkBytesIdentical=True,decodedRGBAIdentical=True,decodedRGBAsha256=sha(final_rgba),
              strictFinalFile=strict,limit='Original PNG prefix bytes only; allocation suffix excluded, no pixel or chunk rewrite. Black polygons remain unchanged.'))
    result['passed']=True
finally:
    (P/'derivation-result.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'passed':result['passed'],'images':[{'name':r['name'],'streamSHA256':r['pngSHA256'],'bytes':r['pngBytes'],'suffixBytes':r['suffixBytes'],'chunks':len(r['chunks'])} for r in result['images']]},indent=2))
