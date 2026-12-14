"""#2489: the web's fixed wall/floor/ceiling contact AO (src/ao.js) for L1007 and the visitable flats.

Reads measurements.json site.surfaceAO (the actual built overlays; tools/unreal-engine/export-surface-ao.js) and packs
the wall quads (corner/floor/ceiling distances at their corners), an xz lookup grid and the floor/ceiling canvases
into the lossless float texture Generated/Interaction/SurfaceAO/T_SurfaceAOData (surface_ao.data_layout).
M_SurfaceAO is a post-process material after tone mapping (priority 11: after #2372's LivingWallAO at 10, before
ShadePools at 20), the place where the web's DstColor overlay multiplies the displayed frame: it multiplies the
display colour by the source v of the overlays in front of the pixel's surface (surface_ao.post_code), skipping pixels
with nearer cloth in CustomDepth like LivingWallAO. One unbound PostProcessVolume in Level_l1007_interaction holds it.

The Modulate-translucency variant of 2026-12-05 (docs/verification/2489/surface-ao) is retired: older actors
tagged lunden:surface-ao in the L1007 and Hus L interaction levels are removed. --check builds nothing;
--retire (or an export without the field) removes the volume and the assets. Ends with LUNDEN_SURFACE_AO_OK.
"""
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface_ao

DIR = '/Game/Lunden/Generated/Interaction/SurfaceAO'
MATERIAL = DIR + '/M_SurfaceAO'
TEXTURE = 'T_SurfaceAOData'
LEVEL = surface_ao.LEVELS['l1007']
TAG = 'lunden:surface-ao'
STAMP = 'Lunden.SurfaceAO'
PRIORITY = 11
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
NO_NOTIFY = u.PropertyAccessChangeNotifyMode.NEVER
DEBUG = False  # True shows v (red), |normal up| (green) and the distance (blue) instead of the picture
SETTINGS = {
    'material_domain': u.MaterialDomain.MD_POST_PROCESS,
    'blendable_location': u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING,
    'blendable_priority': PRIORITY,
    'disable_pre_exposure_scale': True,
    'is_blendable': True,
}


def _save(obj, stamp):
    if not obj.get_path_name().startswith(DIR + '/'):
        raise RuntimeError('Surface AO builder may only save its own Generated assets')
    ASSETS.set_metadata_tag(obj, STAMP, stamp)
    if not ASSETS.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + obj.get_path_name())


def _current(path, cls, stamp):
    if not ASSETS.does_asset_exist(path):
        return None
    obj = ASSETS.load_asset(path)
    return obj if isinstance(obj, cls) and ASSETS.get_metadata_tag(obj, STAMP) == stamp else None


def data_texture(layout, stamp, check):
    path = DIR + '/' + TEXTURE
    found = _current(path, u.Texture2D, stamp)
    if found:
        return found
    if check:
        raise RuntimeError('Stale generated surface AO data texture')
    from patio_glass_material import exr_rgba32f
    work = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_intermediate_dir())) / 'SurfaceAO'
    work.mkdir(parents=True, exist_ok=True)
    file = work / (TEXTURE + '.exr')
    file.write_bytes(exr_rgba32f(layout['raw'], layout['width'], layout['height']))
    task = u.AssetImportTask()
    task.filename, task.destination_path = str(file), DIR
    task.automated, task.replace_existing, task.save = True, True, False
    TOOLS.import_asset_tasks([task])
    tex = ASSETS.load_asset(path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError('Failed to import ' + path)
    for key, value in (('compression_settings', u.TextureCompressionSettings.TC_HDR_F32), ('srgb', False),
                       ('mip_gen_settings', u.TextureMipGenSettings.TMGS_NO_MIPMAPS), ('filter', u.TextureFilter.TF_NEAREST),
                       ('address_x', u.TextureAddress.TA_CLAMP), ('address_y', u.TextureAddress.TA_CLAMP),
                       ('never_stream', True)):
        tex.set_editor_property(key, value)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, 'Editor.AsyncTextureCompilationFinishAll')
    if (tex.blueprint_get_size_x(), tex.blueprint_get_size_y()) != (layout['width'], layout['height']):
        raise RuntimeError('Surface AO data texture has the wrong size after import')
    _save(tex, stamp)
    return tex


def material(code, tex, stamp, check):
    found = _current(MATERIAL, u.Material, stamp)
    if found:
        return found
    if check:
        raise RuntimeError('Stale generated surface AO material')
    if ASSETS.does_asset_exist(MATERIAL):
        mat = ASSETS.load_asset(MATERIAL)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(MATERIAL.rsplit('/', 1)[1], DIR, u.Material, u.MaterialFactoryNew())
    for key, value in SETTINGS.items():
        mat.set_editor_property(key, value)
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 0, 0)
    names = ('Scene', 'WPos', 'Cam', 'N', 'SceneDepth', 'ClothDepth', 'AoData')
    pins = []
    for name in names:
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    custom.set_editor_property('inputs', pins)
    custom.set_editor_property('code', code)
    custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property('description', 'Source wall/floor/ceiling AO (#2489)')
    scene_ids = {'Scene': u.SceneTextureId.PPI_POST_PROCESS_INPUT0, 'N': u.SceneTextureId.PPI_WORLD_NORMAL,
                 'SceneDepth': u.SceneTextureId.PPI_SCENE_DEPTH, 'ClothDepth': u.SceneTextureId.PPI_CUSTOM_DEPTH}
    for index, name in enumerate(names):
        if name in scene_ids:
            node = MEL.create_material_expression(mat, u.MaterialExpressionSceneTexture, -400, index * 150)
            node.set_editor_property('scene_texture_id', scene_ids[name])
            node.set_editor_property('filtered', False)
            pin = 'Color'
        elif name == 'WPos':
            node = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, -400, index * 150)
            pin = 'XYZ'
        elif name == 'Cam':
            node = MEL.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -400, index * 150)
            pin = ''
        else:
            node = MEL.create_material_expression(mat, u.MaterialExpressionTextureObject, -400, index * 150)
            node.set_editor_property('texture', tex)
            node.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
            pin = ''
        if not MEL.connect_material_expressions(node, pin, custom, name):
            raise RuntimeError('Could not connect surface AO input ' + name)
    if not MEL.connect_material_property(custom, '', u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError('Could not connect surface AO output')
    errors = list(MEL.recompile_material(mat))
    if errors:
        raise RuntimeError('SURFACE_AO_COMPILE_FAILED: ' + '; '.join(str(e) for e in errors))
    _save(mat, stamp)
    return mat


def install(mat, check):
    """One unbound volume in the L1007 interaction level; no other tagged actor anywhere (the retired mesh trial)."""
    levels = u.EditorLoadingAndSavingUtils
    actors_api = u.get_editor_subsystem(u.EditorActorSubsystem)
    for level in sorted(set(surface_ao.LEVELS.values()) | {surface_ao.VISIT_LEVEL}):
        world = levels.load_map(level)
        if not world:
            raise RuntimeError('Build the interaction level before its surface AO: ' + level)
        tagged = [a for a in actors_api.get_all_level_actors() if a.actor_has_tag(TAG)]
        want = mat is not None and level == LEVEL
        keep = [a for a in tagged if want and isinstance(a, u.PostProcessVolume)][:1]
        ok = True
        if keep:
            v = keep[0]
            blend = v.get_editor_property('settings').get_editor_property('weighted_blendables').array
            ok = (v.get_editor_property('unbound') and v.get_editor_property('enabled')
                  and v.get_editor_property('blend_weight') == 1.0 and len(blend) == 1 and blend[0].object == mat)
        changed = len(tagged) != len(keep) or (want and not keep) or not ok
        if not changed:
            continue
        if check:
            raise RuntimeError('Stale surface AO actors in ' + level)
        for actor in tagged:
            if actor not in keep and not actors_api.destroy_actor(actor):
                raise RuntimeError('Could not remove an old surface AO actor')
        if want:
            v = keep[0] if keep else actors_api.spawn_actor_from_class(u.PostProcessVolume, u.Vector())
            v.set_actor_label('Source wall/floor/ceiling AO')
            v.tags = [u.Name(TAG)]
            v.set_editor_property('unbound', True)
            v.set_editor_property('enabled', True)
            v.set_editor_property('blend_weight', 1.0)
            settings = v.get_editor_property('settings').copy()
            settings.set_editor_property('weighted_blendables', u.WeightedBlendables(
                array=[u.WeightedBlendable(weight=1.0, object=mat)]), NO_NOTIFY)
            v.set_editor_property('settings', settings, NO_NOTIFY)
        if not levels.save_map(world, level):
            raise RuntimeError('Could not save ' + level)


def main(argv):
    check = '--check' in argv
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    measurements = json.loads((project / 'Import/measurements.json').read_text(encoding='utf-8'))
    data = measurements['site'].get('surfaceAO')
    if data is None or '--retire' in argv:
        install(None, check)
        if not check and ASSETS.does_directory_exist(DIR):
            ASSETS.delete_directory(DIR)
        u.log('LUNDEN_SURFACE_AO_OK retired')
        return
    surface_ao.validate(data)
    layout = surface_ao.data_layout(data)
    code = surface_ao.post_code(data, layout, debug=DEBUG)
    stamp = hashlib.sha256(json.dumps(data, sort_keys=True).encode() + b''.join(
        Path(p).read_bytes().replace(b'\r\n', b'\n') for p in (__file__, surface_ao.__file__)) + (b'debug' if DEBUG else b'')).hexdigest()
    tex = data_texture(layout, stamp, check)
    mat = material(code, tex, stamp, check)
    install(mat, check)
    u.log(f'LUNDEN_SURFACE_AO_OK quads={layout["quads"]} planes={layout["planes"]} texels={len(layout["texels"])} '
          f'maxCell={layout["max_cell"]} check={check}')


if __name__ == '__main__':
    main(sys.argv[1:])
