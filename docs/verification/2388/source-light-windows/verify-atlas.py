"""Verify the painted web environment's actual native SM6 sampler input."""
from pathlib import Path
import os
import sys
import unreal as ue

input_dir = Path(os.environ['LUNDEN_GLASS_INPUT'])
sys.path.insert(0, str(input_dir))
import readback

class FrozenEnvironment:
    @staticmethod
    def half_atlas(_):
        return (input_dir / 'painted-environment.rgba16f').read_bytes()

    @staticmethod
    def half_exr(_):
        return (input_dir / 'painted-environment.exr').read_bytes()

world = ue.EditorLoadingAndSavingUtils.new_blank_map(False)
if not world:
    raise RuntimeError('Missing isolated empty editor world')
_, report = readback.run(world, FrozenEnvironment(), None,
                         '/Game/Lunden/Generated/Private2388Environment', input_dir / 'native-atlas')
if not report['nativeRGBA16FTexelsExact']:
    raise RuntimeError('Atlas import differs from source WebGL readback')
ue.log('LUNDEN_GLASS_ATLAS_OK')
