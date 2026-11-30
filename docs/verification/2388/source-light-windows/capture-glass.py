"""Render a fixed scene with a temporary unlit glass material and restored bindings."""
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

source = json.loads((source_dir / 'glass-source.json').read_text())
material_lib = ue.MaterialEditingLibrary
material_property = ue.MaterialProperty
atlas_path = '/Game/Lunden/Generated/Private2388Environment/T_SourceGlassAtlas'
glass_path = '/Game/Lunden/Materials/MI_LundenWindowGlass'
original_render = screenshot_level.render_view
measurements = []
keep = []

def graph(atlas, parent, original_opacity):
    asset_tools = ue.AssetToolsHelpers.get_asset_tools()
    material = asset_tools.create_asset(
        'M_GlassSourceReplacement', '/Game/Lunden/Generated/Private2388Environment',
        ue.Material, ue.MaterialFactoryNew())
    if not isinstance(material, ue.Material):
        raise RuntimeError('Missing temporary glass graph')
    keep.append(material)
    material.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    material.set_editor_property('blend_mode', parent.get_editor_property('blend_mode'))
    material.set_editor_property('two_sided', parent.get_editor_property('two_sided'))
    material.set_editor_property('translucency_pass', parent.get_editor_property('translucency_pass'))

    def expression(kind):
        node = material_lib.create_material_expression(material, getattr(ue, 'MaterialExpression' + kind), 0, 0)
        if node is None:
            raise RuntimeError('Missing expression ' + kind)
        keep.append(node)
        return node

    def number(name, value):
        node = expression('ScalarParameter')
        node.set_editor_property('parameter_name', name)
        node.set_editor_property('default_value', value)
        return node

    def vector(values):
        node = expression('Constant3Vector')
        node.set_editor_property('constant', ue.LinearColor(*values, 1.0))
        return node

    def scale(rgb, amount):
        return tuple(channel * amount for channel in rgb)

    hemi, ambient, fill, sun = source['lights']
    material_values = source['material']
    tex = expression('TextureObject')
    tex.set_editor_property('texture', atlas)
    tex.set_editor_property('sampler_type', ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    shader = expression('Custom')
    shader.set_editor_property('output_type', ue.CustomMaterialOutputType.CMOT_FLOAT3)
    shader.set_editor_property('code', (source_dir / 'source-glass.hlsl').read_text())
    bindings = {
        'Atlas': tex, 'Camera': expression('CameraVectorWS'), 'Normal': expression('PixelNormalWS'),
        'Base': vector(material_values['base']), 'EnvironmentIntensity': number('EnvironmentIntensity', material_values['intensity']),
        'HemiGround': vector(scale(hemi['ground'], hemi['amount'])),
        'HemiSky': vector(scale(hemi['rgb'], hemi['amount'])),
        'Ambient': vector(scale(ambient['rgb'], ambient['amount'])),
        'FillDir': vector(fill['position']), 'FillColor': vector(scale(fill['rgb'], fill['amount'])),
        'SunDir': vector(source['sunDirection']), 'SunColor': vector(scale(sun['rgb'], sun['amount'])),
        'ExposureGain': number('ExposureGain', 1.0),
    }
    inputs = []
    for name in bindings:
        argument = ue.CustomInput()
        argument.set_editor_property('input_name', name)
        inputs.append(argument)
    shader.set_editor_property('inputs', inputs)
    for name, value in bindings.items():
        if not material_lib.connect_material_expressions(value, '', shader, name):
            raise RuntimeError('Failed to connect ' + name)
    for node, member in ((shader, material_property.MP_EMISSIVE_COLOR),
                         (number('Opacity', original_opacity), material_property.MP_OPACITY)):
        if not material_lib.connect_material_property(node, '', member):
            raise RuntimeError('Failed to connect material property ' + str(member))
    failures = list(material_lib.recompile_material(material))
    if failures:
        raise RuntimeError('Shader compilation failed: ' + str(failures))
    return material

def capture(world, output_dir, name, *camera, **profile):
    original = ue.load_asset(glass_path)
    if not isinstance(original, ue.MaterialInstanceConstant):
        raise RuntimeError('Missing original glass material')
    opacity = material_lib.get_material_instance_scalar_parameter_value(original, 'Opacity')
    if abs(opacity - 0.1) > 1e-6:
        raise RuntimeError('Unexpected authored glass opacity')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    slots = [(component, slot)
             for actor in actors
             for component in actor.get_components_by_class(ue.StaticMeshComponent)
             for slot in range(component.get_num_materials())
             if component.get_material(slot) == original]
    if not slots:
        raise RuntimeError('No composed-world components use authored glass')
    ue.SystemLibrary.execute_console_command(world, 'r.DeferUpdateRenderStates 0')
    gain = source['webExposure'] / 2.0 ** source['nativeGameEV'] if 'exposure' in name else 1.0
    applied_opacity = 1.0 if name.endswith('opaque') else opacity
    replace = 'original' not in name
    try:
        if replace:
            if not keep:
                atlas = ue.load_asset(atlas_path)
                if not isinstance(atlas, ue.Texture2D):
                    raise RuntimeError('Missing verified atlas')
                graph(atlas, original.get_editor_property('parent'), opacity)
            material = keep[0]
            probe = ue.MaterialLibrary.create_dynamic_material_instance(world, material)
            keep.append(probe)
            probe.set_scalar_parameter_value('ExposureGain', gain)
            probe.set_scalar_parameter_value('Opacity', applied_opacity)
            if abs(probe.get_scalar_parameter_value('ExposureGain') - gain) > 1e-5:
                raise RuntimeError('Exposure gain did not bind')
            for component, slot in slots:
                component.set_material(slot, probe)
            if any(component.get_material(slot) != probe for component, slot in slots):
                raise RuntimeError('Temporary glass failed to bind to every original slot')
        frame = original_render(world, output_dir, name, *camera, **profile)
    finally:
        for component, slot in slots:
            if component.get_material(slot) != original:
                component.set_material(slot, original)
        if any(component.get_material(slot) != original for component, slot in slots):
            raise RuntimeError('Failed to restore authored glass')
    measurements.append(dict(name=name, originalSlots=len(slots), replacement=replace,
                             exposureGain=gain, opacity=applied_opacity, restored=True, frame=frame))
    return frame

screenshot_level.render_view = capture
sys.argv = ['capture_lighting.py', str(source_dir / 'scene.json'), str(output), '--set=FlashT:9,FlashK:0']
runpy.run_path(str(tools / 'tests/capture_lighting.py'), run_name='__main__')
if len(measurements) != 5 or len({row['originalSlots'] for row in measurements}) != 1:
    raise RuntimeError('Comparison did not cover the fixed material slots')
(output / 'glass-probe.json').write_text(json.dumps(measurements, indent=2) + '\n')
ue.log('LUNDEN_GLASS_CAPTURE_OK')
