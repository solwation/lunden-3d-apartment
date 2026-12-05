"""Read the current composed world with paired physical-sun shadows."""
import inspect
import json
import os
from pathlib import Path
import sys

import unreal as u

root = Path(os.environ["LUNDEN_SOLAR_ROOT"])
control = Path(os.environ["LUNDEN_SOLAR_INPUT"])
out = control / "native"
out.mkdir()
sys.path.insert(0, str(root / "tools/unreal-engine/python"))
import screenshot_level

virtual = "r.Shadow.Virtual.Enable"
ray_count = "r.Shadow.Virtual.SMRT.RayCountDirectional"
aa = "r.AntiAliasingMethod"
readbacks = []
console = (
    "r.AntiAliasingMethod", "r.ShadowQuality", "r.Shadow.CSM.MaxCascades",
    "r.Shadow.MaxCSMResolution", "r.Shadow.Virtual.SMRT.RayCountDirectional",
    "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional",
)


def replace_once(source, before, after):
    assert source.count(before) == 1, before
    return source.replace(before, after, 1)


def set_profile(world, value):
    u.SystemLibrary.execute_console_command(world, f"{virtual} {value}")
    assert u.SystemLibrary.get_console_variable_int_value(virtual) == value


def checked_capture(world, sky, skylight, sun, name, render):
    _, mode, state = name.split("-")
    saved_profile = u.SystemLibrary.get_console_variable_int_value(virtual)
    original_shadow = sun.get_editor_property("cast_shadows")
    original_angle = sun.get_editor_property("light_source_angle")
    original_ray_count = u.SystemLibrary.get_console_variable_int_value(ray_count)
    original_aa = u.SystemLibrary.get_console_variable_int_value(aa)
    original_lod = u.SystemLibrary.get_console_variable_float_value("r.Shadow.Virtual.ResolutionLodBiasDirectional")
    original_factor = sun.get_editor_property("shadow_source_angle_factor")
    assert abs(original_angle) < 1e-6, ("built Sun light_source_angle", original_angle)  # #2423 product value
    angle = float(state.removeprefix("angle").removesuffix("off")) if state.startswith("angle") else original_angle
    factor = float(state.removeprefix("factor")) if state.startswith("factor") else original_factor
    shadows = not state.endswith("off")
    assert original_shadow and sun.intensity > 18 and sky.get_editor_property("Hour") == 14
    assert abs(sun.get_editor_property("specular_scale") - 0.50) < 1e-6
    settings = sky.get_editor_property("Weather").get_editor_property("settings")
    assert settings.get_editor_property("override_dynamic_global_illumination_method")
    assert settings.get_editor_property("dynamic_global_illumination_method") == u.DynamicGlobalIlluminationMethod.NONE
    assert settings.get_editor_property("override_reflection_method")
    assert settings.get_editor_property("reflection_method") == u.ReflectionMethod.NONE
    assert skylight.intensity == 0.0
    collection = u.load_asset("/Game/Lunden/Lighting/MPC_LundenWeather")
    try:
        use_virtual = int(mode == "vsm")
        set_profile(world, use_virtual)
        sun.set_light_source_angle(angle)
        assert abs(sun.get_editor_property("light_source_angle") - angle) < 1e-6
        if state.startswith("factor"):
            sun.set_shadow_source_angle_factor(factor)
            assert abs(sun.get_editor_property("shadow_source_angle_factor") - factor) < 1e-6
        if state == "lodbias":
            u.SystemLibrary.execute_console_command(world, "r.Shadow.Virtual.ResolutionLodBiasDirectional -1.5")
        if state == "hard":
            u.SystemLibrary.execute_console_command(world, f"{ray_count} 0")
            assert u.SystemLibrary.get_console_variable_int_value(ray_count) == 0
        if state.startswith("fxaa"):
            u.SystemLibrary.execute_console_command(world, f"{aa} 1")
            assert u.SystemLibrary.get_console_variable_int_value(aa) == 1
        sun.set_cast_shadows(shadows)
        casters = [c.get_name() for c in sky.get_components_by_class(u.DirectionalLightComponent)
                   if c.intensity > 0 and c.get_editor_property("cast_shadows")]
        assert casters == (["Sun"] if shadows else []), casters
        row = dict(lodBias=u.SystemLibrary.get_console_variable_float_value("r.Shadow.Virtual.ResolutionLodBiasDirectional"), name=name, virtual=use_virtual, casters=casters,
                   renderProfile={key: u.SystemLibrary.get_console_variable_int_value(key) for key in console},
                   sunLux=sun.intensity, sourceAngle=sun.get_editor_property("light_source_angle"),
                   shadowBias=sun.get_editor_property("shadow_bias"),
                   shadowSourceAngleFactor=sun.get_editor_property("shadow_source_angle_factor"),
                   sunDirection=list(sky.get_editor_property("SunDirection").to_tuple()),
                   sunSpecular=sun.get_editor_property("specular_scale"),
                   nativeDaylight=u.MaterialLibrary.get_scalar_parameter_value(world, collection, "Daylight"),
                   windowAmbient=u.MaterialLibrary.get_scalar_parameter_value(world, collection, "WindowAmbientFill"))
        observed = render()
        readbacks.append(row)
        (out / "shadow-readbacks.json").write_text(json.dumps(readbacks, indent=2) + "\n", encoding="utf-8")
        return observed
    finally:
        sun.set_cast_shadows(original_shadow)
        sun.set_light_source_angle(original_angle)
        if state.startswith("factor"):
            sun.set_shadow_source_angle_factor(original_factor)
        if state == "lodbias":
            u.SystemLibrary.execute_console_command(world, f"r.Shadow.Virtual.ResolutionLodBiasDirectional {original_lod}")
        if state == "hard":
            u.SystemLibrary.execute_console_command(world, f"{ray_count} {original_ray_count}")
        if state.startswith("fxaa"):
            u.SystemLibrary.execute_console_command(world, f"{aa} {original_aa}")
        assert u.SystemLibrary.get_console_variable_int_value(ray_count) == original_ray_count
        assert u.SystemLibrary.get_console_variable_int_value(aa) == original_aa
        set_profile(world, saved_profile)


render_source = inspect.getsource(screenshot_level.render_view)
start = render_source.index("    for _ in range(")
end = render_source.index("    observed =", start)
render_source = render_source[:start] + """    actual = comp.get_editor_property("post_process_settings")
    assert lumen is None and not actual.get_editor_property("override_dynamic_global_illumination_method")
    assert not actual.get_editor_property("override_reflection_method")
    for frame in range(1, 193):
        comp.capture_scene()
        if frame in (24, 192):
            filename = name if frame == 192 else f"{name}-f024"
            export_png(unreal.RenderingLibrary.export_render_target, world, rt, out_dir, filename, width, height)
            unreal.log(f"LUNDEN_SCREENSHOT {filename}")
""" + render_source[end:]
exec(compile(render_source, screenshot_level.__file__, "exec"), vars(screenshot_level))

script = root / "tools/unreal-engine/tests/capture_lighting.py"
source = script.read_text(encoding="utf-8")
source = replace_once(source, '    u.SystemLibrary.execute_console_command(world, "r.Shadow.Virtual.Enable 0")',
                      '    assert u.SystemLibrary.get_console_variable_int_value("r.Shadow.Virtual.Enable") == 1')
anchor = '            bias = game_bias(sky) + bias_offset\n            obs = render_view(world, out_dir, name, *where, bias, shot_excluded, lumen=None)'
source = replace_once(source, anchor, '''            bias = game_bias(sky) + bias_offset
            obs = checked_capture(world, sky, skylight, sun, name,
                                  lambda: render_view(world, out_dir, name, *where, bias, shot_excluded, lumen=None))''')
sys.argv = [str(script), str(control / "scene.json"), str(out)]
exec(compile(source, str(script), "exec"), {"__file__": str(script), "__name__": "__main__",
                                          "checked_capture": checked_capture})
assert len(readbacks) == 5
u.log("LUNDEN_SAVED_LIGHT_CAPTURE_OK 5 shadow views")
