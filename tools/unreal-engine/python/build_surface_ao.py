"""#2489: the web's fixed wall/floor/ceiling contact AO (src/ao.js) for L1007 and the visitable flats.

Reads measurements.json site.surfaceAO (the actual built overlays; tools/unreal-engine/export-surface-ao.js) and
draws each storey's wall-ao triangles and floor/ceiling canvases as unlit, depth-tested Modulate translucency 1-7 mm
in front of the real surfaces, like the web's overlay meshes. Walls carry the web's corner distances in TexCoord0 and
take the floor/ceiling distances from the height and the storey's heights (MIC Y0/YC; surface_ao.wall_vertices), and
the material evaluates the source product per pixel; floor/ceiling planes sample the web's own canvas as an sRGB texture.
Both turn the web's display-space multiplier into the linear factor that gives it after the Neutral tone mapper, from
the scene colour behind the overlay and the exposure (surface_ao.display_factor). Triangles already reproduced by the #2372
and #2484 post-processes are left out by the export. Ends with LUNDEN_SURFACE_AO_OK; --check builds nothing;
--retire (or an export without the field) removes the actors and assets.

DIAGNOSTIC, not in sync-import.ps1: in the Before-DOF translucency pass the window-light compositor and the
after-tonemap pools/halos add most of the interior light after this multiply, so the bands stayed far weaker than the
web; docs/verification/2489/surface-ao/README.md.
"""
import base64
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import surface_ao
from prepare_nanite_materials import static_mesh_editor

DIR = '/Game/Lunden/Generated/Interaction/SurfaceAO'
TEMPLATE = '/Engine/BasicShapes/Plane'
WALL_MATERIAL = DIR + '/M_SurfaceAOWall'
PLANE_MATERIAL = DIR + '/M_SurfaceAOPlane'
TAG = 'lunden:surface-ao'
STAMP = 'Lunden.SurfaceAO'
SORT_PRIORITY = -50  # drawn before every other translucent surface, so curtains and glass stay on top of it
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MATERIAL_SETTINGS = {
    'blend_mode': u.BlendMode.BLEND_MODULATE,
    'shading_model': u.MaterialShadingModel.MSM_UNLIT,
    'two_sided': True,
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


def _material_base(path, check):
    if ASSETS.does_asset_exist(path):
        mat = ASSETS.load_asset(path)
    elif check:
        raise RuntimeError('Missing generated surface AO material ' + path)
    else:
        folder, name = path.rsplit('/', 1)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    for key, value in MATERIAL_SETTINGS.items():
        mat.set_editor_property(key, value)
    mat.set_editor_property('translucency_pass', u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    mat.set_editor_property('use_translucency_vertex_fog', False)
    return mat


def _compile(mat, stamp):
    errors = list(MEL.recompile_material(mat))
    if errors:
        raise RuntimeError('SURFACE_AO_COMPILE_FAILED: ' + '; '.join(str(e) for e in errors))
    _save(mat, stamp)
    return mat


def _display_input(mat, name, index):
    """S: the opaque scene colour behind the overlay (linear, without pre-exposure); E: the exposure the tone mapper uses."""
    cls = u.MaterialExpressionSceneColor if name == 'S' else u.MaterialExpressionEyeAdaptation
    return MEL.create_material_expression(mat, cls, -500, index * 150)


def wall_material(data, stamp, check):
    mat = _current(WALL_MATERIAL, u.Material, stamp)
    if mat:
        return mat
    if check:
        raise RuntimeError('Stale generated surface AO wall material')
    mat = _material_base(WALL_MATERIAL, check)
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -200, 0)
    names = ('D0', 'WPos', 'Y0', 'YC', 'S', 'E')
    pins = []
    for name in names:
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    custom.set_editor_property('inputs', pins)
    custom.set_editor_property('code', surface_ao.wall_code(data))
    custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    for index, name in enumerate(names):
        if name == 'D0':
            node = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -500, index * 150)
        elif name == 'WPos':
            node = MEL.create_material_expression(mat, u.MaterialExpressionWorldPosition, -500, index * 150)
        elif name in ('S', 'E'):
            node = _display_input(mat, name, index)
        else:
            node = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -500, index * 150)
            node.set_editor_property('parameter_name', name)
        if not MEL.connect_material_expressions(node, '', custom, name):
            raise RuntimeError('Could not connect surface AO input ' + name)
    if not MEL.connect_material_property(custom, '', u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError('Could not connect surface AO wall output')
    return _compile(mat, stamp)


def plane_material(stamp, check):
    mat = _current(PLANE_MATERIAL, u.Material, stamp)
    if mat:
        return mat
    if check:
        raise RuntimeError('Stale generated surface AO plane material')
    mat = _material_base(PLANE_MATERIAL, check)
    sample = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -500, 0)
    sample.set_editor_property('parameter_name', 'AO')
    sample.set_editor_property('sampler_type', u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    sample.set_editor_property('texture', ASSETS.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    custom = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -200, 0)
    pins = []
    for name in ('A', 'S', 'E'):
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    custom.set_editor_property('inputs', pins)
    custom.set_editor_property('code', surface_ao.plane_code())
    custom.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    if not MEL.connect_material_expressions(sample, 'RGB', custom, 'A'):
        raise RuntimeError('Could not connect surface AO plane canvas')
    for index, name in ((1, 'S'), (2, 'E')):
        if not MEL.connect_material_expressions(_display_input(mat, name, index), '', custom, name):
            raise RuntimeError('Could not connect surface AO plane input ' + name)
    if not MEL.connect_material_property(custom, '', u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError('Could not connect surface AO plane output')
    return _compile(mat, stamp)


def texture(name, png, stamp, check):
    path = DIR + '/' + name
    found = _current(path, u.Texture2D, stamp)
    if found:
        return found
    if check:
        raise RuntimeError('Stale generated surface AO texture ' + path)
    work = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_intermediate_dir())) / 'SurfaceAO'
    work.mkdir(parents=True, exist_ok=True)
    file = work / (name + '.png')
    file.write_bytes(base64.b64decode(png, validate=True))
    task = u.AssetImportTask()
    task.filename, task.destination_path = str(file), DIR
    task.automated, task.replace_existing, task.save = True, True, False
    TOOLS.import_asset_tasks([task])
    tex = ASSETS.load_asset(path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError('Failed to import ' + path)
    # Uncompressed 8-bit sRGB: a canvas value of 255 stays exactly 1 (no block compression around the white field).
    for key, value in (('compression_settings', u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP),
                       ('srgb', True), ('filter', u.TextureFilter.TF_TRILINEAR),
                       ('address_x', u.TextureAddress.TA_CLAMP), ('address_y', u.TextureAddress.TA_CLAMP)):
        tex.set_editor_property(key, value)
    _save(tex, stamp)
    return tex


def instance(name, parent, stamp, check, tex=None, scalars=None):
    path = DIR + '/' + name
    found = _current(path, u.MaterialInstanceConstant, stamp)
    if found:
        return found
    if check:
        raise RuntimeError('Stale generated surface AO instance ' + path)
    mi = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else \
        TOOLS.create_asset(name, DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent)
    if tex is not None:
        MEL.set_material_instance_texture_parameter_value(mi, 'AO', tex)
    for key, value in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, key, float(value))
    MEL.update_material_instance(mi)
    _save(mi, stamp)
    return mi


def mesh(name, corners, stamp, check):
    """corners: [(unreal xyz, uv0)] three per triangle, in source order."""
    path = DIR + '/' + name
    found = _current(path, u.StaticMesh, stamp)
    if found:
        return found
    if check:
        raise RuntimeError('Stale generated surface AO mesh ' + path)
    if ASSETS.does_asset_exist(path):
        sm = ASSETS.load_asset(path)
    else:
        sm = TOOLS.duplicate_asset(name, DIR, ASSETS.load_asset(TEMPLATE))
    editor = static_mesh_editor()
    settings = editor.get_lod_build_settings(sm, 0)
    for key, value in (('bUseFullPrecisionUVs', True), ('bGenerateLightmapUVs', False),
                       ('bRecomputeNormals', False), ('bRecomputeTangents', False), ('bRemoveDegenerates', False)):
        settings.set_editor_property(key, value)
    editor.set_lod_build_settings(sm, 0, settings)
    desc = u.StaticMesh.create_static_mesh_description(sm)
    group = desc.create_polygon_group()
    slot = sm.get_editor_property('static_materials')[0].get_editor_property('material_slot_name')
    desc.set_polygon_group_material_slot_name(group, slot)
    for start in range(0, len(corners), 3):
        instances = []
        for xyz, uv0 in corners[start:start+3]:
            vertex = desc.create_vertex()
            desc.set_vertex_position(vertex, u.Vector(*xyz))
            instance = desc.create_vertex_instance(vertex)
            desc.set_vertex_instance_uv(instance, u.Vector2D(*uv0), 0)
            instances.append(instance)
        desc.create_triangle(group, instances)
    sm.build_from_static_mesh_descriptions([desc], False, False)
    if editor.get_num_uv_channels(sm, 0) < 1:
        raise RuntimeError('Surface AO mesh lost its distance channels: ' + path)
    _save(sm, stamp)
    return sm


def _plane_corners(plane):
    rows = plane['vertices']
    return [(surface_ao.to_unreal(rows[i][:3]), (rows[i][3], rows[i][4])) for i in plane['indices']]


def build_assets(data, stamp, check):
    wall_mat, plane_mat = wall_material(data, stamp, check), plane_material(stamp, check)
    placed = []  # (unit id, label, mesh, material)
    for unit in data['units']:
        uid = unit['id'].replace('-', '_')
        for k, wall in enumerate(unit['walls']):
            y0, yc = surface_ao.storey(wall)
            mi = instance(f'MI_SurfaceAO_{uid}_Wall{k}', wall_mat, stamp, check, scalars={'Y0': y0, 'YC': yc})
            placed.append((unit['id'], f'SM_SurfaceAO_{uid}_Wall{k}',
                           mesh(f'SM_SurfaceAO_{uid}_Wall{k}', surface_ao.wall_vertices(wall), stamp, check), mi))
        for k, plane in enumerate(unit['planes']):
            name = f'{uid}_{plane["kind"].capitalize()}{k}'
            tex = texture('T_SurfaceAO_' + name, plane['png'], stamp, check)
            mi = instance('MI_SurfaceAO_' + name, plane_mat, stamp, check, tex=tex)
            placed.append((unit['id'], 'SM_SurfaceAO_' + name, mesh('SM_SurfaceAO_' + name, _plane_corners(plane), stamp, check), mi))
    return placed


def install(placed, stamp, check):
    levels = u.EditorLoadingAndSavingUtils
    actors_api = u.get_editor_subsystem(u.EditorActorSubsystem)
    by_level = {}
    for row in placed:
        by_level.setdefault(surface_ao.level_for(row[0]), []).append(row)
    for level in sorted(set(by_level) | set(surface_ao.LEVELS.values()) | {surface_ao.VISIT_LEVEL}):
        world = levels.load_map(level)
        if not world:
            raise RuntimeError('Build the interaction level before its surface AO: ' + level)
        rows = by_level.get(level, [])
        old = [a for a in actors_api.get_all_level_actors() if a.actor_has_tag(TAG)]
        stamp_tag = 'stamp:' + stamp[:16]
        current = len(old) == len(rows) and (not rows or all(a.actor_has_tag(stamp_tag) for a in old))
        if current:
            continue
        if check:
            raise RuntimeError('Stale surface AO actors in ' + level)
        for actor in old:
            if not actors_api.destroy_actor(actor):
                raise RuntimeError('Could not retire an old surface AO actor')
        for unit, label, sm, material in rows:
            actor = actors_api.spawn_actor_from_class(u.StaticMeshActor, u.Vector())
            actor.set_actor_label('Surface AO ' + label[len('SM_SurfaceAO_'):])
            actor.tags = [u.Name(TAG), u.Name('unit:' + unit), u.Name(stamp_tag)]
            comp = actor.get_component_by_class(u.StaticMeshComponent)
            comp.set_static_mesh(sm)
            comp.set_material(0, material)
            comp.set_editor_property('cast_shadow', False)
            comp.set_collision_profile_name('NoCollision')
            comp.set_editor_property('translucency_sort_priority', SORT_PRIORITY)
            comp.set_editor_property('receives_decals', False)
            comp.set_editor_property('visible_in_ray_tracing', False)
            comp.set_editor_property('affect_distance_field_lighting', False)
        if not levels.save_map(world, level):
            raise RuntimeError('Could not save ' + level)


def main(check):
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    measurements = json.loads((project / 'Import/measurements.json').read_text(encoding='utf-8'))
    data = measurements['site'].get('surfaceAO')
    if data is None or '--retire' in sys.argv[1:]:
        # an export without the field (or an explicit retire) must not keep actors from an earlier build
        install([], 'retired', check)
        if not check and ASSETS.does_directory_exist(DIR):
            ASSETS.delete_directory(DIR)
        u.log('LUNDEN_SURFACE_AO_OK retired')
        return
    surface_ao.validate(data)
    stamp = hashlib.sha256(json.dumps(data, sort_keys=True).encode() + b''.join(
        Path(p).read_bytes().replace(b'\r\n', b'\n') for p in (__file__, surface_ao.__file__))).hexdigest()
    placed = build_assets(data, stamp, check)
    install(placed, stamp, check)
    triangles = sum(w['triangles'] for unit in data['units'] for w in unit['walls'])
    u.log(f'LUNDEN_SURFACE_AO_OK units={len(data["units"])} meshes={len(placed)} wallTriangles={triangles} check={check}')


if __name__ == '__main__':
    main('--check' in sys.argv[1:])
