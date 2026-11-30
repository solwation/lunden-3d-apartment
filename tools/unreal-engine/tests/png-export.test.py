"""Three focused CPU contracts for PNG file boundaries; no Unreal/native imports."""
import hashlib
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'python'))
from png_export import SIGNATURE, export_png, png_stream, write_png


def chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)


def fixture(width=2, height=2, filter_value=0):
    # Tiny synthetic scanlines exercise the serializer, not rendering/appearance.
    return (SIGNATURE+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))
            +chunk(b'IDAT',zlib.compress((bytes([filter_value])+bytes(range(width*4)))*height))+chunk(b'IEND',b''))


class PNGExportContracts(unittest.TestCase):
    def test_exact_stream_and_capacity_suffix(self):
        stream=fixture()
        for suffix in (b'',b'private synthetic capacity\x00\xff'*7):
            with self.subTest(suffixBytes=len(suffix)),tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(png_stream(stream+suffix,2,2),stream)
                path=Path(tmp)/'final.png'
                report=write_png(stream+suffix,path,2,2)
                self.assertEqual(path.read_bytes(),stream)
                self.assertEqual(report['pngSHA256'],hashlib.sha256(stream).hexdigest())
                self.assertEqual(report['suffixSHA256'],hashlib.sha256(suffix).hexdigest())
                self.assertEqual(report['suffixBytes'],len(suffix))
                self.assertEqual(list(Path(tmp).iterdir()),[path])

    def test_corruption_missing_iend_order_and_dimensions_fail(self):
        stream=fixture()
        bad_crc=bytearray(stream);bad_crc[29]^=1
        cases={'crc':bytes(bad_crc),'truncated':stream[:-2],'missing-IEND':stream[:-12],
               'dimensions':fixture(3,2),'filter':fixture(filter_value=5),
               'duplicate-IHDR':stream[:33]+stream[8:33]+stream[33:],
               'IDAT-zlib':SIGNATURE+stream[8:33]+chunk(b'IDAT',b'not compressed')+chunk(b'IEND',b''),
               'IEND-payload':stream[:-12]+chunk(b'IEND',b'bad')}
        for name,data in cases.items():
            with self.subTest(case=name),tempfile.TemporaryDirectory() as tmp:
                with self.assertRaises((ValueError,zlib.error)):write_png(data,Path(tmp)/'final.png',2,2)
                self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_owned_temporary_export_cleanup_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);unrelated=out/'unrelated';unrelated.mkdir();(unrelated/'keep').write_bytes(b'keep')
            world,target=object(),object();seen=[]
            def exporter(w,rt,directory,name):
                self.assertIs(w,world);self.assertIs(rt,target)
                private=Path(directory);seen.append(private)
                self.assertEqual(private.parent,out);self.assertEqual(private.stat().st_mode&0o777,0o700)
                self.assertEqual(name,'capture.png')
                (private/name).write_bytes(fixture()+b'private synthetic slack')
            export_png(exporter,world,target,tmp,'owned',2,2)
            self.assertTrue(all(not path.exists() for path in seen))
            with self.assertRaises(FileExistsError):export_png(exporter,world,target,tmp,'owned',2,2)
            self.assertEqual(len(seen),1)
            (out/'dangling.png').symlink_to(out/'absent')
            with self.assertRaises(FileExistsError):export_png(exporter,world,target,tmp,'dangling',2,2)
            def invalid(w,rt,directory,name):
                seen.append(Path(directory));(Path(directory)/name).write_bytes(b'bad PNG')
            with self.assertRaises(ValueError):export_png(invalid,world,target,tmp,'invalid',2,2)
            self.assertTrue(all(not path.exists() for path in seen));self.assertFalse((out/'invalid.png').exists())
            actual_link=os.link
            def raced(source,destination):
                Path(destination).write_bytes(b'other owner')
                return actual_link(source,destination)
            with patch('png_export.os.link',side_effect=raced),self.assertRaises(FileExistsError):
                write_png(fixture(),out/'raced.png',2,2)
            self.assertEqual((out/'raced.png').read_bytes(),b'other owner')
            self.assertEqual((unrelated/'keep').read_bytes(),b'keep')
            self.assertFalse(any(path.name.startswith('.lunden-') for path in out.iterdir()))


if __name__=='__main__':unittest.main(verbosity=2)
