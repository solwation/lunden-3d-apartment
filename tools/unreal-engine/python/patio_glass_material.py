"""Build the saved inputs to the native patio-glass compositor."""

import base64
from hashlib import sha256
from pathlib import Path
import struct

import unreal as u

from patio_glass_geometry import ao_data_layout, closed_box, shader
from patio_glass_lighting import WEATHER_PARAMETERS


FOLDER = '/Game/Lunden/Generated/PatioGlass'
# The versioned tonemap serializes collection parameter GUIDs. This collection
# must travel with that material, rather than acquire new IDs in every fresh cache.
COLLECTION = '/Game/Lunden/Lighting/MPC_LundenPatioGlass'
WEATHER = '/Game/Lunden/Lighting/MPC_LundenWeather'
ENABLED = 'Enabled'
BOX_FIELDS = ('Center', 'X', 'Y', 'Z')
STAMP = 'Lunden.PatioGlass'
ASSETS = u.EditorAssetLibrary
TOOL = u.AssetToolsHelpers.get_asset_tools()


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError('Could not save patio-glass asset ' + asset.get_path_name())


def _exr_rgba(raw, width, height, *, pixel_type, channel_bytes):
    """Lossless scanline OpenEXR wrapper (pixel_type 1 = HALF, 2 = FLOAT)."""
    pixel_bytes = channel_bytes * 4
    if len(raw) != width * height * pixel_bytes:
        raise ValueError('Incorrect source patio EXR byte count')
    channels = (('A', 3), ('B', 2), ('G', 1), ('R', 0))

    def field(name, kind, data):
        return name.encode('ascii') + b'\0' + kind.encode('ascii') + b'\0' + struct.pack('<I', len(data)) + data

    layout = b''.join(name.encode('ascii') + b'\0' + struct.pack('<iB3xii', pixel_type, 0, 1, 1)
                      for name, _ in channels) + b'\0'
    window = struct.pack('<4i', 0, 0, width - 1, height - 1)
    header = b''.join((
        struct.pack('<2I', 20000630, 2),
        field('channels', 'chlist', layout),
        field('compression', 'compression', b'\0'),
        field('dataWindow', 'box2i', window),
        field('displayWindow', 'box2i', window),
        field('lineOrder', 'lineOrder', b'\0'),
        field('pixelAspectRatio', 'float', struct.pack('<f', 1)),
        field('screenWindowCenter', 'v2f', struct.pack('<2f', 0, 0)),
        field('screenWindowWidth', 'float', struct.pack('<f', 1)),
        b'\0',
    ))
    stride = width * pixel_bytes
    first = len(header) + height * 8
    offsets = b''.join(struct.pack('<Q', first + y * (8 + stride)) for y in range(height))
    lines = bytearray()
    for y in range(height):
        row = raw[y*stride:(y+1)*stride]
        lines.extend(struct.pack('<2i', y, stride))
        for _, index in channels:
            start = index * channel_bytes
            plane = bytearray(width * channel_bytes)
            for b in range(channel_bytes):
                plane[b::channel_bytes] = row[start+b::pixel_bytes]
            lines.extend(plane)
    return header + offsets + lines


def exr_rgba16f(raw, width, height):
    """A lossless scanline OpenEXR wrapper for the bottom-up source CubeUV pixels."""
    return _exr_rgba(raw, width, height, pixel_type=1, channel_bytes=2)


def exr_rgba32f(raw, width, height):
    """A lossless scanline float32 OpenEXR wrapper for exact patio AO geometry tables."""
    return _exr_rgba(raw, width, height, pixel_type=2, channel_bytes=4)


def texture(name, data, hdr=False, *, f32=False, dimensions=None, check_only=False):
    path = FOLDER + '/' + name
    stamp = sha256(data).hexdigest()
    if f32:
        properties = {
            'compression_settings': u.TextureCompressionSettings.TC_HDR_F32,
            'srgb': False, 'mip_gen_settings': u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
            'filter': u.TextureFilter.TF_NEAREST, 'address_x': u.TextureAddress.TA_CLAMP,
            'address_y': u.TextureAddress.TA_CLAMP, 'never_stream': True,
        }
    else:
        properties = {
            'compression_settings': (u.TextureCompressionSettings.TC_HDR if hdr
                                     else u.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP),
            'srgb': not hdr, 'mip_gen_settings': u.TextureMipGenSettings.TMGS_NO_MIPMAPS,
            'filter': u.TextureFilter.TF_BILINEAR, 'address_x': u.TextureAddress.TA_CLAMP,
            'address_y': u.TextureAddress.TA_CLAMP,
        }
    result = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if (isinstance(result, u.Texture2D) and ASSETS.get_metadata_tag(result, STAMP) == stamp
            and all(result.get_editor_property(key) == value for key, value in properties.items())):
        return result
    if check_only:
        raise RuntimeError('Missing or stale generated patio texture: ' + path + '; run the normal import first')
    work = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_intermediate_dir())) / 'PatioGlass'
    work.mkdir(parents=True, exist_ok=True)
    file = work / (name + ('.exr' if (hdr or f32) else '.png'))
    file.write_bytes(data)
    task = u.AssetImportTask()
    task.filename, task.destination_path = str(file), FOLDER
    task.automated, task.replace_existing, task.save = True, True, False
    TOOL.import_asset_tasks([task])
    result = ASSETS.load_asset(path)
    if not isinstance(result, u.Texture2D):
        raise RuntimeError('Failed to import ' + path)
    for key, value in properties.items():
        result.set_editor_property(key, value)
    expected_dims = dimensions if dimensions is not None else ((336, 256) if hdr else None)
    if expected_dims is not None:
        world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        u.SystemLibrary.execute_console_command(world, 'Editor.AsyncTextureCompilationFinishAll')
        actual_dims = (result.blueprint_get_size_x(), result.blueprint_get_size_y())
        if actual_dims != expected_dims:
            raise RuntimeError(f'Incorrect {name} dimensions after import: {actual_dims} != {expected_dims}')
    ASSETS.set_metadata_tag(result, STAMP, stamp)
    save(result)
    return result


def prepare_textures(site, *, check_only=False):
    """Materialize only Generated inputs before any versioned tonemap is loaded.

    No authored collection/material is created or modified by this bootstrap.
    --check validates the same source stamps/settings without importing or saving.
    """
    if not site or 'patioGlass' not in site:
        return {}
    data = site['patioGlass']
    env = data['environment']
    if (env['format'], env['width'], env['height']) != ('rgba16f-le-bottom-up', 336, 256):
        raise ValueError('Unsupported painted source patio environment')
    atlas = exr_rgba16f(base64.b64decode(env['data'], validate=True), env['width'], env['height'])
    layout = ao_data_layout(data)
    ao_data = exr_rgba32f(layout['raw'], layout['width'], layout['height'])
    textures = {
        'Atlas': texture('T_PaintedCubeUV', atlas, hdr=True, check_only=check_only),
        'AoData': texture('T_PatioAOData', ao_data, f32=True,
                          dimensions=(layout['width'], layout['height']), check_only=check_only),
    }
    for i, plane in enumerate(data['planar']):
        textures[f'SourceAo{i}'] = texture(f'T_PatioAO{i}', base64.b64decode(plane['png'], validate=True),
                                         check_only=check_only)
    return textures


def collection(panes, movable):
    result = (ASSETS.load_asset(COLLECTION) if ASSETS.does_asset_exist(COLLECTION) else
              TOOL.create_asset(COLLECTION.rsplit('/', 1)[1], COLLECTION.rsplit('/', 1)[0], u.MaterialParameterCollection,
                                u.MaterialParameterCollectionFactoryNew()))
    vectors = {}
    for i, pane in enumerate(panes):
        if pane['id'] in movable:
            for name, coords in zip(BOX_FIELDS, closed_box(pane), strict=True):
                vectors[f'Pane{i}{name}'] = u.LinearColor(*coords, 1)
    changed = False
    for field, kind, values in (
        ('scalar_parameters', u.CollectionScalarParameter, {ENABLED: 0.0}),
        ('vector_parameters', u.CollectionVectorParameter, vectors),
    ):
        old = {str(p.get_editor_property('parameter_name')): p for p in result.get_editor_property(field)}
        if list(values) == list(old) and all(old[key].get_editor_property('default_value') == value for key, value in values.items()):
            continue
        rows = []
        for key, value in values.items():
            parameter = old.get(key) or kind()
            parameter.set_editor_property('parameter_name', key)
            parameter.set_editor_property('default_value', value)
            rows.append(parameter)
        result.set_editor_property(field, rows)
        changed = True
    if changed:
        save(result)
    return result


def compose(mat, previous, site, movable):
    """Append display-space glass after the ordinary Neutral + sRGB output."""
    from neutral_tonemap import _custom

    data = site['patioGlass']
    textures = prepare_textures(site)
    mpc = collection(data['panes'], movable)
    weather = ASSETS.load_asset(WEATHER)
    if not weather:
        raise RuntimeError('The real weather collection must exist before building patio glass')
    mel = u.MaterialEditingLibrary
    bindings = {'Background': (previous, '')}

    def expression(kind):
        return mel.create_material_expression(mat, getattr(u, 'MaterialExpression' + kind), -380, 150 * len(bindings))

    bindings['Cam'] = expression('CameraPositionWS'), ''
    bindings['WPos'] = expression('WorldPosition'), 'XYZ'
    for key, enum in (
        ('SceneDepth', u.SceneTextureId.PPI_SCENE_DEPTH),
        ('ForegroundDepth', u.SceneTextureId.PPI_CUSTOM_DEPTH),
    ):
        node = expression('SceneTexture')
        node.set_editor_property('scene_texture_id', enum)
        node.set_editor_property('filtered', False)
        bindings[key] = node, 'Color'
    for key, asset in textures.items():
        node = expression('TextureObject')
        node.set_editor_property('texture', asset)
        sampler = (u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR if key in ('Atlas', 'AoData')
                   else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        node.set_editor_property('sampler_type', sampler)
        bindings[key] = node, ''
    names = [ENABLED] + [f'Pane{i}{field}' for i, pane in enumerate(data['panes']) if pane['id'] in movable
                         for field in BOX_FIELDS]
    for coll, fields in ((mpc, names), (weather, WEATHER_PARAMETERS)):
        for key in fields:
            node = expression('CollectionParameter')
            node.set_editor_property('collection', coll)
            node.set_editor_property('parameter_name', key)
            if str(node.get_editor_property('parameter_name')) != key:
                raise RuntimeError('Unresolved patio-glass collection binding ' + key)
            bindings[key] = node, ''
    result = _custom(mat, 80, 0, shader(site, movable), bindings, 'L1007 exterior patio glass and source AO')
    for key, (node, pin) in bindings.items():
        if not mel.connect_material_expressions(node, pin, result, key):
            raise RuntimeError('Could not wire patio-glass input ' + key)
    return result


def matches(tone, site, movable):
    import collection_ids

    if not isinstance(tone, u.Material):
        return False
    mel = u.MaterialEditingLibrary
    node = mel.get_material_property_input_node(tone, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(node, u.MaterialExpressionCustom):
        return False
    if site is None:
        return str(node.get_editor_property('description')) == 'three.js r170 sRGBTransferOETF'
    if str(node.get_editor_property('code')) != shader(site, movable) or collection_ids.unresolved(tone):
        return False
    bindings = list(mel.get_inputs_for_material_expression(tone, node))
    expected_collections = {
        COLLECTION: {ENABLED} | {f'Pane{i}{field}' for i, pane in enumerate(site['patioGlass']['panes'])
                                if pane['id'] in movable for field in BOX_FIELDS},
        WEATHER: set(WEATHER_PARAMETERS),
    }
    actual_collections = {}
    for binding in bindings:
        if isinstance(binding, u.MaterialExpressionCollectionParameter):
            coll = binding.get_editor_property('collection')
            if coll is None:
                return False
            actual_collections.setdefault(coll.get_path_name().split('.')[0], set()).add(
                str(binding.get_editor_property('parameter_name')))
    if actual_collections != expected_collections:
        return False
    texture_names = {binding.get_editor_property('texture').get_name()
                     for binding in bindings if isinstance(binding, u.MaterialExpressionTextureObject)
                     and binding.get_editor_property('texture')}
    expected = {'T_PaintedCubeUV', 'T_PatioAOData'} | {f'T_PatioAO{i}' for i, _ in enumerate(site['patioGlass']['planar'])}
    return texture_names == expected
