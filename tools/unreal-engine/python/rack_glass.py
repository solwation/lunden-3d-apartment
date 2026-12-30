"""#2574: compensate only the eight glass bodies, preserving the original #2459 forward master and RGB."""
from hashlib import sha256
from pathlib import Path

import unreal as u

# The web blends the dark glass over the brighter wine in display space. Windows blends in
# linear light before exposure. See docs/verification/3096/copper-rack for the matched alpha sweep.
OPACITY = {'wine': .94, 'champagne': .985}
BODY = 'BaseColorFactor'


def signature():
    return sha256(Path(__file__).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def apply(by_id, root, *, check_only=False):
    edit = u.MaterialEditingLibrary
    folder = root + '/l1007/Materials/RackGlass'
    copies = {}
    if not check_only:
        u.EditorAssetLibrary.make_directory(folder)
    count = 0
    for actor_id, actor in by_id.items():
        if not actor_id.startswith(('furn_living_wine_', 'furn_living_champagne_')) or not actor_id.endswith('__1'):
            continue
        opacity = OPACITY[actor_id.split('_')[2]]
        component = actor.get_component_by_class(u.StaticMeshComponent)
        original = component.static_mesh.get_material(0)
        key = original.get_name()
        if not key.endswith('_r8_m12_a90') or original.get_base_material().get_name() != 'M_LundenGltfSurfaceForward':
            raise RuntimeError(f'{actor_id}: unexpected rack glass {key}')
        colour = edit.get_material_instance_vector_parameter_value(original, BODY)
        if abs(colour.a - .9) > .001:
            raise RuntimeError(f'{actor_id}: unexpected source alpha {colour.a}')
        path = f'{folder}/{key}'
        if not check_only:
            if key not in copies:
                copy = u.AssetToolsHelpers.get_asset_tools().duplicate_asset(key, folder, original)
                if not copy:
                    raise RuntimeError(f'{actor_id}: could not copy {key}')
                edit.set_material_instance_vector_parameter_value(copy, BODY, u.LinearColor(colour.r, colour.g, colour.b, opacity))
                edit.update_material_instance(copy)
                copies[key] = copy
            component.set_material(0, copies[key])
        actual = component.get_material(0)
        if actual.get_path_name() != f'{path}.{key}' or actual.get_base_material() != original.get_base_material() or \
                actual.get_blend_mode() != u.BlendMode.BLEND_TRANSLUCENT:
            raise RuntimeError(f'{actor_id}: wrong glass binding')
        tint = edit.get_material_instance_vector_parameter_value(actual, BODY)
        if (tint.r, tint.g, tint.b) != (colour.r, colour.g, colour.b) or abs(tint.a - opacity) > .0001:
            raise RuntimeError(f'{actor_id}: wrong glass tint {tint}')
        u.log(f'LUNDEN_RACK_GLASS {actor_id} {key} {tint.a}')
        count += 1
    if count != 8:
        raise RuntimeError(f'Expected eight dark glass bodies in the L1007 rack, found {count}')
