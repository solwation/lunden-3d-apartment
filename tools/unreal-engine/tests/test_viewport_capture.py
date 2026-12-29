"""Windows screenshot command and native image dimensions (#2469, #3420)."""
import importlib.util
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch


class ViewportCaptureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def test_capture_helper_keeps_windows_command_and_checks_original(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        spec = importlib.util.spec_from_file_location("viewport_capture", Path(__file__).with_name("viewport_capture.py"))
        capture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(capture)
        fake = SimpleNamespace(log=MagicMock(), SystemLibrary=SimpleNamespace(execute_console_command=MagicMock()))
        target = self.root / "native.png"
        with patch.dict(sys.modules, {"unreal": fake}), patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(capture.request("game", target, "pc"))
            self.assertEqual(fake.SystemLibrary.execute_console_command.call_args.args,
                             ("game", f'shot filename="{target.as_posix()}" -nosuffix', "pc"))
        with patch.dict(sys.modules, {"unreal": fake}), patch.dict(os.environ, {"LUNDEN_VIEWPORT_SIZE": "640x360"}):
            self.assertEqual(capture.request("game", target, "pc"), (640, 360))
            self.assertEqual(fake.SystemLibrary.execute_console_command.call_args.args,
                             ("game", f'HighResShot 640x360 filename="{target.as_posix()}"', "pc"))
        original = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 1526, 910)
        target.write_bytes(original)
        with self.assertRaisesRegex(RuntimeError, "expected 640x360, actual PNG 1526x910"):
            capture.verify(target, (640, 360))
        self.assertEqual(target.read_bytes(), original)
