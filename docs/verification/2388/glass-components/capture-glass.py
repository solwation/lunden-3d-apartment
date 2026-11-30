"""Capture the fixed patio view with the original glass, Opacity=0, and restored glass."""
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
    override = {'patio-opacity-zero': 0.0, 'patio-opacity-one': 1.0}.get(name)
    probe = None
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
        frame = original_render(world, output_dir, name, *camera, **profile)
    finally:
        if probe is not None:
            for component, slot in bindings:
                component.set_material(slot, original)
        if any(component.get_material(slot) != original for component, slot in bindings):
            raise RuntimeError('Original glass bindings were not restored')
    measurements.append({
        'name': name, 'glassSlots': len(bindings), 'originalMaterial': original.get_path_name(),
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
if len(measurements) != 4 or len({x['glassSlots'] for x in measurements}) != 1:
    raise RuntimeError('Four matched passes must use the same glass slots')
(output / 'glass-probe.json').write_text(json.dumps(measurements, indent=2) + '\n')
ue.log('LUNDEN_GLASS_CAPTURE_OK')
