"""Native captures from the active PIE game viewport, with no image resampling.

The opt-in Linux runner supplies LUNDEN_VIEWPORT_SIZE. HighResShot then redraws
that same live viewport at the explicit target size. It does not resize ongoing
PIE frames. Without that opt-in, the existing Windows shot command is preserved.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import struct


@contextmanager
def scripted_look(player_controller):
    """Keep physical look input out of a scripted view while allowing direct control rotation."""
    player_controller.set_ignore_look_input(True)
    try:
        yield
    finally:
        # Unreal stacks these calls. Release only this test's lock.
        player_controller.set_ignore_look_input(False)


def request(game, target, player_controller, size=None):
    import unreal as u
    target = Path(target).resolve()
    if '"' in str(target):
        raise ValueError('Screenshot path cannot contain a double quote')
    value = os.environ.get('LUNDEN_VIEWPORT_SIZE')
    if value:
        match = re.fullmatch(r'([1-9]\d*)x([1-9]\d*)', value)
        if not match:
            raise ValueError('Invalid LUNDEN_VIEWPORT_SIZE')
        size = tuple(size or map(int, match.groups()))
        if len(size) != 2 or any(not isinstance(n, int) or not 1 <= n <= 16384 for n in size):
            raise ValueError('Screenshot dimensions must each be between 1 and 16384')
        u.log('LUNDEN_VIEWPORT_TARGET ' + json.dumps({'path': str(target), 'size': list(size)}))
        command = f'HighResShot {size[0]}x{size[1]} filename="{target.as_posix()}"'
    else:
        size = None
        command = f'shot filename="{target.as_posix()}" -nosuffix'
    u.SystemLibrary.execute_console_command(game, command, player_controller)
    return size


def verify(target, expected):
    """Read the original PNG header; never resize or overwrite evidence."""
    with Path(target).open('rb') as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:8] != b'\x89PNG\r\n\x1a\n' or header[12:16] != b'IHDR':
        raise RuntimeError(f'{target}: missing PNG IHDR')
    actual = struct.unpack('>II', header[16:24])
    if expected and actual != tuple(expected):
        raise RuntimeError(f'{target}: expected {expected[0]}x{expected[1]}, actual PNG {actual[0]}x{actual[1]}')
    return actual
