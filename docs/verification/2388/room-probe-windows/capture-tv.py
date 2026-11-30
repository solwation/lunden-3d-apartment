"""Isolate the original downstairs TV surface with the authored window glass cleared."""
from pathlib import Path
import json
import os
import runpy
import sys

import unreal as ue

root = Path(os.environ['LUNDEN_GLASS_ROOT'])
input_dir = Path(os.environ['LUNDEN_GLASS_INPUT'])
output = input_dir / 'native'
output.mkdir(exist_ok=False)
tools = root / 'tools/unreal-engine'
sys.path.insert(0, str(tools / 'python'))
import screenshot_level

original_render = screenshot_level.render_view
glass_path = '/Game/Lunden/Materials/MI_LundenWindowGlass'
measurements = []
keep = []

def unlit_base_color(base):
    asset_tools = ue.AssetToolsHelpers.get_asset_tools()
    material = asset_tools.create_asset('M_TVBaseColorOnly', '/Game/Lunden/Generated/Private2388Environment',
                                       ue.Material, ue.MaterialFactoryNew())
    material.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    value = ue.MaterialEditingLibrary.create_material_expression(material, ue.MaterialExpressionConstant3Vector, 0, 0)
    value.set_editor_property('constant', base)
    if not ue.MaterialEditingLibrary.connect_material_property(value, '', ue.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError('Missing emissive connection on the diagnostic base color graph')
    failures = list(ue.MaterialEditingLibrary.recompile_material(material))
    if failures:
        raise RuntimeError('TV diagnostic shader compilation failed: ' + str(failures))
    keep.extend([material, value])
    return material

def capture(world, output_dir, name, *camera, **profile):
    original = ue.load_asset(glass_path)
    if not isinstance(original, ue.MaterialInstanceConstant):
        raise RuntimeError('Missing original window glass material instance')
    material_lib = ue.MaterialEditingLibrary
    opacity = material_lib.get_material_instance_scalar_parameter_value(original, 'Opacity')
    if abs(opacity - 0.1) > 1e-6:
        raise RuntimeError(f'Unexpected authored glass opacity {opacity}')
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem).get_all_level_actors()
    bindings = [
        (component, slot)
        for actor in actors
        for component in actor.get_components_by_class(ue.StaticMeshComponent)
        for slot in range(component.get_num_materials())
        if component.get_material(slot) == original
    ]
    if not bindings:
        raise RuntimeError('No composed-world components use the original material')
    ue.SystemLibrary.execute_console_command(world, 'r.DeferUpdateRenderStates 0')
    override = 0.0
    probe = None
    tv_actor, = [actor for actor in actors if 'furn_tv_l0_x425_z798__1' in map(str, actor.tags)]
    tv = tv_actor.get_component_by_class(ue.StaticMeshComponent)
    if tv is None or tv.get_num_materials() != 1:
        raise RuntimeError('The original downstairs screen must have one material slot')
    tv_material = tv.get_material(0)
    if tv_material.get_name() != 'std_07080a_r12_m40':
        raise RuntimeError('Unexpected original downstairs screen material: ' + tv_material.get_path_name())
    source_base = material_lib.get_material_instance_vector_parameter_value(tv_material, 'BaseColorFactor')
    original_visibility = bool(tv.get_editor_property('visible'))
    if not original_visibility:
        raise RuntimeError('The original downstairs screen is hidden')
    tv_probe = None
    try:
        if override is not None:
            first, slot = bindings[0]
            probe = first.create_dynamic_material_instance(slot, original)
            if not isinstance(probe, ue.MaterialInstanceDynamic) or probe.get_editor_property('parent') != original:
                raise RuntimeError('The diagnostic material must inherit the actual glass')
            probe.set_scalar_parameter_value('Opacity', override)
            if probe.get_scalar_parameter_value('Opacity') != override:
                raise RuntimeError('The diagnostic opacity failed to apply')
            for component, slot in bindings:
                component.set_material(slot, probe)
            if any(component.get_material(slot) != probe for component, slot in bindings):
                raise RuntimeError('The opacity diagnostic was not bound to every glass slot')
        if name == 'patio-clear-tv-hidden':
            tv.set_visibility(False)
            if bool(tv.get_editor_property('visible')):
                raise RuntimeError('The diagnostic screen hide did not bind')
        elif name == 'patio-clear-tv-no-dielectric-specular':
            tv_probe = tv.create_dynamic_material_instance(0, tv_material)
            tv_probe.set_scalar_parameter_value('SpecularFactor', 0.0)
            if tv.get_material(0) != tv_probe or tv_probe.get_scalar_parameter_value('SpecularFactor') != 0:
                raise RuntimeError('The specular-only change did not bind to the original screen')
        elif name == 'patio-clear-tv-basecolor-unlit':
            tv_probe = unlit_base_color(source_base)
            tv.set_material(0, tv_probe)
            if tv.get_material(0) != tv_probe:
                raise RuntimeError('The source base-color diagnostic did not bind to the original screen')
        frame = original_render(world, output_dir, name, *camera, **profile)
    finally:
        if tv.get_material(0) != tv_material:
            tv.set_material(0, tv_material)
        if bool(tv.get_editor_property('visible')) != original_visibility:
            tv.set_visibility(original_visibility)
        if tv.get_material(0) != tv_material or bool(tv.get_editor_property('visible')) != original_visibility:
            raise RuntimeError('Failed to restore the original TV screen')
        if probe is not None:
            for component, slot in bindings:
                component.set_material(slot, original)
        if any(component.get_material(slot) != original for component, slot in bindings):
            raise RuntimeError('Original glass bindings were not restored')
    measurements.append({
        'name': name, 'glassSlots': len(bindings), 'originalMaterial': original.get_path_name(),
        'screen': {'actor': tv_actor.get_path_name(), 'material': tv_material.get_path_name(),
                   'baseColorFactor': list(source_base.to_tuple()), 'restored': True},
        'originalOpacity': opacity, 'captureOpacity': override if override is not None else opacity, 'restored': True,
        'sameMaterialParent': override is None or probe.get_editor_property('parent') == original,
        'renderCVars': {key: ue.SystemLibrary.get_console_variable_int_value(key) for key in (
            'r.DeferUpdateRenderStates', 'sg.GlobalIlluminationQuality', 'sg.ReflectionQuality',
            'r.ReflectionMethod', 'r.SSR.Quality')},
        'frame': frame,
    })
    return frame

screenshot_level.render_view = capture
sys.argv = ['capture_lighting.py', str(input_dir / 'scene.json'), str(output), '--set=FlashT:9,FlashK:0']
runpy.run_path(str(tools / 'tests/capture_lighting.py'), run_name='__main__')
if len(measurements) != 5 or len({x['glassSlots'] for x in measurements}) != 1:
    raise RuntimeError('Five matched passes must use the same glass slots')
(output / 'glass-probe.json').write_text(json.dumps(measurements, indent=2) + '\n')
ue.log('LUNDEN_GLASS_CAPTURE_OK')
