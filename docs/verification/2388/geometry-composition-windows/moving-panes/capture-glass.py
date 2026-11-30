"""Fixed-scene source glass blending after display encoding with original opaque scene color."""
import json
import os
from pathlib import Path
import runpy
import sys

import unreal as ue

root = Path(os.environ['LUNDEN_GLASS_ROOT'])
source_dir = Path(os.environ['LUNDEN_GLASS_INPUT'])
output = source_dir / 'native'
output.mkdir(exist_ok=False)
tools = root / 'tools/unreal-engine'
sys.path.insert(0, str(tools / 'python'))
import screenshot_level

atlas_path = '/Game/Lunden/Generated/Private2388Environment/T_SourceGlassAtlas'
glass_path = '/Game/Lunden/Materials/MI_LundenWindowGlass'
tone_path = '/Game/Lunden/Lighting/M_LundenNeutralTonemap'
material_lib = ue.MaterialEditingLibrary
emissive = ue.MaterialProperty.MP_EMISSIVE_COLOR
original_render = screenshot_level.render_view
measurements = []


def load_ao_textures():
    textures = {}
    for index in (0, 1, 3, 4):
        source = source_dir / f'web-glass-source-AO-{index}.png'
        if not source.is_file():
            raise RuntimeError('Missing original Web AO plane texture ' + str(source))
        task = ue.AssetImportTask()
        for key, value in (
            ('filename', str(source)),
            ('destination_path', '/Game/Lunden/Generated/Private2388Surface'),
            ('destination_name', f'T_SourcePlane{index}'),
            ('automated', True),
            ('replace_existing', False),
            ('save', False)
        ):
            task.set_editor_property(key, value)
        ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
        [texture] = task.get_objects()
        if not isinstance(texture, ue.Texture2D) or min(texture.blueprint_get_size_x(), texture.blueprint_get_size_y()) < 32:
            raise RuntimeError('Invalid loaded source AO texture')
        for key, value in (
            ('compression_settings', ue.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP),
            ('srgb', True),
            ('mip_gen_settings', ue.TextureMipGenSettings.TMGS_NO_MIPMAPS),
            ('filter', ue.TextureFilter.TF_BILINEAR),
            ('address_x', ue.TextureAddress.TA_CLAMP),
            ('address_y', ue.TextureAddress.TA_CLAMP)
        ):
            texture.set_editor_property(key, value)
        textures[index] = texture
    return textures


ao_textures = load_ao_textures()
poses = runpy.run_path(str(source_dir / 'read-current-panes.py'))
pane_records = json.loads((source_dir / 'glass-panes.json').read_text())['panes']
composition_mode = int((source_dir / 'composition-mode.txt').read_text())
pane_binding = None


def graph(material, alpha, wall_ao, geometry):
    shader = source_dir / 'glass-post.hlsl'
    if material.get_editor_property('blendable_location') != ue.BlendableLocation.BL_REPLACING_TONEMAPPER:
        raise RuntimeError('Unexpected original tonemapper location')
    original = material_lib.get_material_property_input_node(material, emissive)
    original_pin = str(material_lib.get_material_property_input_node_output_name(material, emissive))

    temporary = []
    def expression(kind):
        node = material_lib.create_material_expression(material, getattr(ue, 'MaterialExpression' + kind), 0, 0)
        temporary.append(node)
        return node

    atlas = ue.load_asset(atlas_path)
    if not isinstance(atlas, ue.Texture2D):
        raise RuntimeError('Cannot load verified native source environment')
    texture = expression('TextureObject')
    texture.set_editor_property('texture', atlas)
    texture.set_editor_property('sampler_type', ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    parameter = expression('Constant')
    parameter.set_editor_property('r', alpha)
    overlay = expression('Constant')
    overlay.set_editor_property('r',float(wall_ao))
    custom = expression('Custom')
    custom.set_editor_property('output_type', ue.CustomMaterialOutputType.CMOT_FLOAT3)
    code = poses['replace_coverage'](shader.read_text(), geometry)
    code = code.replace('if (ApplyWallAO <= 0.0)', 'if (ApplyWallAO > 6.5) return float3(0,1,0);\nif (ApplyWallAO <= 0.0)')
    custom.set_editor_property('code', code)
    position = expression('WorldPosition')
    position.set_editor_property('world_position_shader_offset', ue.WorldPositionIncludedOffsets.WPT_DEFAULT)
    bindings = {'Background': (original, original_pin), 'WPos': (position,'XYZ'),
                'Cam': (expression('CameraPositionWS'),''), 'Atlas': (texture,''),
                'CompositionAlpha': (parameter,''), 'ApplyWallAO': (overlay,'')}
    for index, planar_texture in ao_textures.items():
        plane = expression('TextureObject')
        plane.set_editor_property('texture', planar_texture)
        plane.set_editor_property('sampler_type', ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
        bindings[f'SourceAo{index}'] = plane, ''
    for name, enum in (
        ('SceneDepth', ue.SceneTextureId.PPI_SCENE_DEPTH),
        ('ForegroundDepth', ue.SceneTextureId.PPI_CUSTOM_DEPTH)
    ):
        node = expression('SceneTexture')
        node.set_editor_property('scene_texture_id', enum)
        node.set_editor_property('filtered', False)
        bindings[name] = node, 'Color'
    inputs = []
    for name in bindings:
        argument = ue.CustomInput()
        argument.set_editor_property('input_name',name)
        inputs.append(argument)
    custom.set_editor_property('inputs',inputs)
    for name, (node,pin) in bindings.items():
        if not material_lib.connect_material_expressions(node,pin,custom,name):
            raise RuntimeError('Failed to bind post data ' + name)
    if not material_lib.connect_material_property(custom,'',emissive):
        raise RuntimeError('Failed to bind post emissive output')
    failures = list(material_lib.recompile_material(material))
    if failures:
        raise RuntimeError('The fixed probe graph failed to compile: ' + str(failures))
    return original,original_pin,temporary

def restore_graph(material, state):
    original,pin,temporary = state
    if not material_lib.connect_material_property(original,pin,emissive):
        raise RuntimeError('Could not restore the authored graph connection')
    for node in reversed(temporary):
        material_lib.delete_material_expression(material,node)
    failures = list(material_lib.recompile_material(material))
    if failures or material_lib.get_material_property_input_node(material,emissive) != original:
        raise RuntimeError('Could not restore the original tonemapper graph')


def blend_rows(process):
    return process.get_editor_property('settings').get_editor_property('weighted_blendables').array



def capture(world, output_dir, name, *camera, **profile):
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    sky, = [actor for actor in actors if 'lunden:sky' in map(str,actor.tags)]
    weather, = [c for c in sky.get_components_by_class(ue.PostProcessComponent) if c.get_name() == 'Weather']
    original_blends = blend_rows(weather)
    tone = ue.load_asset(tone_path)
    matches = [row for row in original_blends if row.object == tone]
    if len(matches) != 1 or matches[0].weight != 1:
        raise RuntimeError('Cannot uniquely identify the active original tone mapper')

    original = ue.load_asset(glass_path)
    opacity = material_lib.get_material_instance_scalar_parameter_value(original,'Opacity')
    slots = [(component, slot)
             for actor in actors for component in actor.get_components_by_class(ue.StaticMeshComponent)
             for slot in range(component.get_num_materials()) if component.get_material(slot) == original]
    if abs(opacity - 0.1) > 1e-6 or len(slots) != 35:
        raise RuntimeError('Unexpected original glass')
    global pane_binding
    if pane_binding is None:
        pane_binding = poses['read_closed_boxes'](actors, pane_records, original)
    components, corners = pane_binding
    scoped_slots = list(components.values())
    if any(c.get_material(slot) != original for c, slot in scoped_slots):
        raise RuntimeError('Geometry pane binding changed')
    hinge = poses['actor_with_tag'](actors, 'interact:door_l0_x95_z1270')
    hinge_original = hinge.get_actor_transform()
    ue.SystemLibrary.execute_console_command(world, 'r.DeferUpdateRenderStates 0')
    alpha = 0.0 if name == 'patio-post-identity' else (0.1 if 'post-composite' in name else None)
    clear = not name.startswith('patio-original')
    open_pose = name.endswith('-open')
    tv = tv_material = None
    saved_graph = None
    try:
        if open_pose:
            hinge.set_actor_location_and_rotation(hinge.get_editor_property('OpenLocation'),
                                                  hinge.get_editor_property('OpenRotation'), False, True)
        geometry = poses['runtime_boxes'](components, corners)
        wall_mode = None if alpha is None else (7 if 'coverage' in name else composition_mode)
        if alpha is not None:
            saved_graph = graph(tone, alpha, wall_mode, geometry)
        if clear:
            first, slot = scoped_slots[0]
            transparent = first.create_dynamic_material_instance(slot,original)
            transparent.set_scalar_parameter_value('Opacity',0.0)
            for component,slot in scoped_slots:
                component.set_material(slot,transparent)
            if any(component.get_material(slot)!=transparent for component,slot in scoped_slots):
                raise RuntimeError('Failed to clear original glass')
        if 'composite-tv' in name:
            tv_actor, = [actor for actor in actors if 'furn_tv_l0_x425_z798__1' in map(str,actor.tags)]
            tv = tv_actor.get_component_by_class(ue.StaticMeshComponent)
            tv_material = tv.get_material(0)
            if tv_material.get_name()!='std_07080a_r12_m40':
                raise RuntimeError('Unexpected source TV screen material')
            screen = tv.create_dynamic_material_instance(0,tv_material)
            screen.set_scalar_parameter_value('SpecularFactor',0.0)
            if tv.get_material(0) != screen or screen.get_scalar_parameter_value('SpecularFactor') != 0:
                raise RuntimeError('The diagnostic screen specular override did not bind')
        frame = original_render(world,output_dir,name,*camera,**profile)
    finally:
        if open_pose:
            hinge.set_actor_transform(hinge_original, False, True)
        if tv is not None:
            tv.set_material(0,tv_material)
            if tv.get_material(0)!=tv_material:
                raise RuntimeError('The original screen failed to restore')
        for component,slot in slots:
            if component.get_material(slot)!=original:
                component.set_material(slot,original)
        if any(component.get_material(slot)!=original for component,slot in slots):
            raise RuntimeError('The original glass failed to restore')
        if saved_graph is not None:
            restore_graph(tone,saved_graph)
        if [(row.object,row.weight) for row in original_blends] != [(row.object,row.weight) for row in blend_rows(weather)]:
            raise RuntimeError('Original weather blendables failed to restore')
    measurements.append(dict(name=name,displayAlpha=alpha,clearOriginalGlass=clear,sourceCompositionMode=wall_mode, openPose=open_pose, nativeGeometry=geometry,
                             restored=True,glassSlots=len(slots),frame=frame))
    return frame


screenshot_level.render_view = capture
sys.argv = ['capture_lighting.py', str(source_dir/'scene.json'), str(output),'--set=FlashT:9,FlashK:0']
runpy.run_path(str(tools/'tests/capture_lighting.py'), run_name='__main__')
if len(measurements)!=8:
    raise RuntimeError('Missing diagnostic captures')
(output/'glass-probe.json').write_text(json.dumps(measurements,indent=2)+'\n')
ue.log('LUNDEN_GLASS_CAPTURE_OK')
