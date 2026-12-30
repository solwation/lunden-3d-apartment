"""Generate and bind the local painted-room reflection on Silvia and the kitchen's copper shades."""

import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import patio_glass_material as patio
import player_parts as pp
from river_material import display_gain

FOLDER = '/Game/Lunden/Generated/Silvia'
LEVEL = '/Game/Lunden/Generated/Interaction/Level_l1007_interaction'
CONTROLLER = FOLDER + '/BP_LundenSilviaReflection'
CONTROLLER_TAG = 'reflection:silvia'
KITCHEN_TAG = 'reflection:kitchen-copper'
LAMP = '/Game/Lunden/Lighting/BP_LundenLamp'
WEATHER = '/Game/Lunden/Lighting/MPC_LundenWeather'
LAMP_ON = 'SilviaRoomOn'
STAMP = 'Lunden.SilviaReflection'
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
FILES = Path(__file__).resolve().parent


def load(path):
    return ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + asset.get_path_name())


def painted_atlas(environment):
    width, height = environment['width'], environment['height']
    if (environment['format'], width, height) != ('rgba16f-le-bottom-up', 336, 256):
        raise RuntimeError('Incompatible painted-room CubeUV atlas')
    raw = base64.b64decode(environment['data'], validate=True)
    return patio.texture('T_PaintedCubeUV', patio.exr_rgba16f(raw, width, height), hdr=True, check_only=True)


def shader():
    shared = (FILES / 'patio_glass.hlsl').read_text(encoding='utf-8')
    sampling = shared[shared.index('struct SourceEnvironment'):]
    return sampling + (FILES / 'silvia_reflection.hlsl').read_text(encoding='utf-8')


def material_graph(master, atlas, gain):
    if master.get_editor_property('use_material_attributes') or master.get_editor_property('two_sided'):
        raise RuntimeError('Silvia copper no longer uses separate, front-facing material inputs')

    def node(klass, y, **values):
        result = MEL.create_material_expression(master, klass, -950, y)
        result.set_editor_properties(values)
        return result

    def prop(pin):
        result = MEL.get_material_property_input_node(master, pin)
        return result, MEL.get_material_property_input_node_output_name(master, pin) if result else ''

    def wire(value, target, name):
        origin, output = value
        if origin is None or not MEL.connect_material_expressions(origin, output, target, name):
            raise RuntimeError('Could not bind Silvia reflection input ' + name)

    texture = node(u.MaterialExpressionTextureObject, 110, texture=atlas,
                   sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    normal = node(u.MaterialExpressionPixelNormalWS, 230)
    camera = node(u.MaterialExpressionCameraVectorWS, 350)
    view_normal = node(u.MaterialExpressionTransform, 280,
                       transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                       transform_type=u.MaterialVectorCoordTransform.TRANSFORM_VIEW)
    wire((normal, ''), view_normal, '')
    weather = ASSETS.load_asset(WEATHER)
    if not weather:
        raise RuntimeError('Build MPC_LundenWeather before Silvia reflection')

    def live(name, y):
        result = node(u.MaterialExpressionCollectionParameter, y, collection=weather, parameter_name=name)
        if str(result.get_editor_property('parameter_name')) != name:
            raise RuntimeError('Unresolved Silvia weather input ' + name)
        return result, ''

    exposure = node(u.MaterialExpressionConstant, 720, r=display_gain() * gain)
    switched = node(u.MaterialExpressionScalarParameter, 825, parameter_name=LAMP_ON, default_value=0.)
    em = u.MaterialProperty.MP_EMISSIVE_COLOR
    existing = prop(em)
    if existing[0] is None:
        existing = node(u.MaterialExpressionConstant, 990, r=0.), ''
    inputs = {
        'Base': prop(u.MaterialProperty.MP_BASE_COLOR), 'Metal': prop(u.MaterialProperty.MP_METALLIC),
        'Roughness': prop(u.MaterialProperty.MP_ROUGHNESS), 'Atlas': (texture, ''),
        'NormalWorld': (normal, ''), 'CameraWorld': (camera, ''), 'ViewNormal': (view_normal, ''),
        'DuskLight': live('DuskLight', 466), 'PowerAvailable': live('PowerAvailable', 592),
        'DisplayGain': (exposure, ''), 'LampOn': (switched, ''), 'Existing': existing,
    }
    pins = []
    for name in inputs:
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    custom = MEL.create_material_expression(master, u.MaterialExpressionCustom, -150, 700)
    custom.set_editor_properties({'description': 'Silvia painted-room reflection', 'output_type':
                                  u.CustomMaterialOutputType.CMOT_FLOAT3, 'code': shader(), 'inputs': pins})
    for name, value in inputs.items():
        wire(value, custom, name)
    if not MEL.connect_material_property(custom, '', em):
        raise RuntimeError('Could not connect Silvia reflection')
    MEL.set_base_material_usage(master, u.MaterialUsage.MATUSAGE_NANITE, True)
    errors = list(MEL.recompile_material(master))
    if errors:
        raise RuntimeError('Silvia reflection shader errors: ' + str(errors))


def source_materials(original):
    chain = [original]
    while isinstance(chain[-1], u.MaterialInstanceConstant):
        parent = chain[-1].get_editor_property('parent')
        if not parent or parent in chain:
            raise RuntimeError('Broken Silvia base-material ancestry')
        chain.append(parent)
    if not isinstance(chain[-1], u.Material) or len(chain) < 2 or original.get_blend_mode() != u.BlendMode.BLEND_OPAQUE:
        raise RuntimeError('Silvia copper no longer has the expected opaque source material')
    return list(reversed(chain))


def package_digest(assets, digest):
    # The same material key can have different imported inputs. Follow the actual packages and collection identities.
    for asset in assets:
        path = asset.get_path_name().split('.')[0]
        filename = u.PackageTools.package_name_to_filename(path, '.uasset')
        file = Path(u.Paths.convert_relative_path_to_full(filename)) if filename else None
        if file is None or not file.is_file():
            raise RuntimeError('Missing source package ' + path)
        digest.update(path.encode())
        for suffix in ('.uasset', '.uexp', '.ubulk'):
            part = file.with_suffix(suffix)
            if part.is_file():
                digest.update(suffix.encode())
                digest.update(part.read_bytes())
    return digest.hexdigest()


def checked_material(original, inputs, atlas, check, gain):
    chain = source_materials(original)
    digest = sha256((inputs + shader() + str(display_gain())).encode())
    weather = ASSETS.load_asset(WEATHER)
    stamp = package_digest([*chain, atlas, weather], digest)
    folder = FOLDER + '/Material_' + stamp[:12]
    leaf = folder + '/' + original.get_name()
    result = load(leaf)
    if result is None:
        if check:
            raise RuntimeError('Missing generated Silvia material: run sync-import first')
        ASSETS.make_directory(folder)
        parent = None
        for index, stock in enumerate(chain):
            name = original.get_name() if stock == original else f'SilviaSource{index}'
            duplicate = load(folder + '/' + name) or TOOLS.duplicate_asset(name, folder, stock)
            if not duplicate:
                raise RuntimeError('Could not duplicate Silvia source ' + stock.get_name())
            if ASSETS.get_metadata_tag(duplicate, STAMP) != stamp:
                if parent is None:
                    material_graph(duplicate, atlas, gain)
                else:
                    MEL.set_material_instance_parent(duplicate, parent)
                    MEL.update_material_instance(duplicate)
                save(duplicate, stamp)
            parent = duplicate
        result = parent
    changed = ASSETS.get_metadata_tag(result, STAMP) != stamp or result.get_blend_mode() != original.get_blend_mode()
    current = result
    for _ in chain:
        changed = changed or ASSETS.get_metadata_tag(current, STAMP) != stamp
        if isinstance(current, u.MaterialInstanceConstant):
            current = current.get_editor_property('parent')
    reflection = MEL.get_material_property_input_node(current, u.MaterialProperty.MP_EMISSIVE_COLOR)
    changed = changed or not isinstance(reflection, u.MaterialExpressionCustom) or reflection.get_editor_property('code') != shader()
    for kind in ('scalar', 'vector', 'texture', 'static_switch'):
        read = getattr(MEL, f'get_material_instance_{kind}_parameter_value')
        changed = changed or any(read(original, name) != read(result, name)
                                 for name in getattr(MEL, f'get_{kind}_parameter_names')(original))
    if changed:
        raise RuntimeError('Silvia material is stale or no longer preserves the imported inputs')
    return result


def found(graph, tag):
    actors = pp.out(graph.run('GameplayStatics:GetAllActorsWithTag', Tag=tag), 'OutActors')
    graph.branch(graph.op('EqualEqual_IntInt', A=graph.pure('KismetArrayLibrary:Array_Length', TargetArray=actors), B=1))
    return graph.item(actors, 0)


def controller(stamp, check):
    bp = load(CONTROLLER)
    if bp and ASSETS.get_metadata_tag(bp, STAMP) == stamp:
        return bp.generated_class()
    if check:
        raise RuntimeError('Silvia reflection Blueprint is missing or stale')
    if bp is None:
        factory = u.BlueprintFactory()
        factory.set_editor_property('parent_class', u.Actor)
        bp = TOOLS.create_asset(CONTROLLER.rsplit('/', 1)[-1], FOLDER, u.Blueprint, factory)
    else:
        events = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'EventGraph')
        events.remove_nodes(list(events.list_all_nodes()))
        graphs = [str(name) for name in BP.list_graph_names(bp)]
        for name in ('FindReceiver', 'UpdateReflection'):
            if name in graphs:
                BP.remove_function_graph(bp, name)
    source_lamp = ASSETS.load_asset(LAMP).generated_class()
    mids = BP.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
    pp.variables(bp, {'RoomLamp': BP.get_object_reference_type(source_lamp), 'CopperMID': mids,
                      'CopperMaterial': BP.get_object_reference_type(u.MaterialInterface.static_class()),
                      'RoomWasOn': pp.BOOL, 'LampTag': pp.NAME, 'ShadeTag': pp.NAME})
    for field in ('CopperMaterial', 'LampTag', 'ShadeTag'):
        BP.set_blueprint_variable_instance_editable(bp, field, True)
    base = pp.class_path(CONTROLLER) + ':'
    g, _ = pp.function(bp, 'FindReceiver')
    bind_lamp = g.fork(g.branch(g.pure('KismetSystemLibrary:IsValid', Object=g.get('RoomLamp'))), 550)
    light = found(bind_lamp, bind_lamp.get('LampTag'))
    bind_lamp.set('RoomLamp', bind_lamp.cast(light, ['CastToActor', 'Cast To Actor'], u.Actor.static_class(), source_lamp))
    bind_copper = g.fork(g.branch(g.pure('KismetSystemLibrary:IsValid', Object=g.get('CopperMID'))), 950)
    target = found(bind_copper, bind_copper.get('ShadeTag'))
    mesh = bind_copper.pure('Actor:GetComponentByClass', target=target, ComponentClass='/Script/Engine.StaticMeshComponent')
    bind_copper.branch(bind_copper.pure('KismetSystemLibrary:IsValid', Object=mesh))
    mid = bind_copper.pure('PrimitiveComponent:CreateDynamicMaterialInstance', target=mesh, ElementIndex=0,
                           SourceMaterial=bind_copper.get('CopperMaterial'))
    bind_copper.set('CopperMID', mid)
    # A newly streamed receiver starts with the material's zero default.
    bind_copper.set('RoomWasOn', False)
    g, _ = pp.function(bp, 'UpdateReflection')
    g.run(base + 'FindReceiver')
    mid = g.get('CopperMID')
    g.branch(g.pure('KismetSystemLibrary:IsValid', Object=mid))
    lamp = g.get('RoomLamp')
    missing = g.branch(g.pure('KismetSystemLibrary:IsValid', Object=lamp))
    lit = g.get('IsOn', source_lamp.get_path_name(), lamp)
    g.branch(g.op('NotEqual_BoolBool', A=lit, B=g.get('RoomWasOn')))
    g.set('RoomWasOn', lit)
    flag = g.op('SelectFloat', A=1, B=0, bPickA=g.get('RoomWasOn'))
    g.run('MaterialInstanceDynamic:SetScalarParameterValue', target=mid, ParameterName=LAMP_ON, Value=flag)
    reset = g.fork(missing, 700)
    reset.branch(reset.get('RoomWasOn'))
    reset.set('RoomWasOn', False)
    reset.run('MaterialInstanceDynamic:SetScalarParameterValue', target=mid, ParameterName=LAMP_ON, Value=0)
    g = pp.events(bp)
    pp.event(g, bp, 'AddEvent|EventBeginPlay', 'ReceiveBeginPlay', 0)
    g.run('Actor:SetActorTickInterval', TickInterval='.1')
    g.run(base + 'UpdateReflection')
    pp.event(g, bp, 'AddEvent|EventTick', 'ReceiveTick', 500)
    g.run(base + 'UpdateReflection')
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


def bind(world, cls, tag, spec, material, check):
    instances = u.GameplayStatics.get_all_actors_with_tag(world, tag)
    if len(instances) > 1:
        raise RuntimeError(f'Duplicated {tag} reflection controller')
    instance = instances[0] if instances else None
    if instance and instance.get_class() != cls:
        raise RuntimeError(f'Unexpected class on controller tag {tag}')
    fields = {'CopperMaterial': material, 'LampTag': u.Name('lamp:' + spec['lamp']), 'ShadeTag': u.Name(spec['node'])}
    if instance and all(instance.get_editor_property(key) == value for key, value in fields.items()):
        return False
    if check:
        raise RuntimeError(f'Saved L1007 {tag} reflection binding is stale')
    if instance is None:
        instance = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(cls, u.Vector())
        instance.tags = [u.Name(tag)]
        instance.set_actor_label('Silvia copper reflection' if tag == CONTROLLER_TAG else 'Kitchen copper reflection')
    instance.set_editor_properties(fields)
    return True


def main(check):
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    site = json.loads((project / 'Import/measurements.json').read_text(encoding='utf-8'))['site']
    if not site.get('silviaReflection'):
        u.log('LUNDEN_SILVIA_REFLECTION: no Silvia scope in this export')
        return
    if not site.get('kitchenReflection'):
        raise RuntimeError('Refresh the L1007 export for the kitchen copper reflection (#2758)')
    specs = {CONTROLLER_TAG: site['silviaReflection'], KITCHEN_TAG: site['kitchenReflection']}
    atlas = painted_atlas(site['patioGlass']['environment'])
    source = Path(__file__).read_text(encoding='utf-8')
    materials = {}
    for tag, spec in specs.items():
        original = ASSETS.load_asset('/Game/Lunden/Generated/l1007/Materials/' + spec['materialKey'])
        if not isinstance(original, u.MaterialInstanceConstant):
            raise RuntimeError(f'Original imported copper material for {tag} is missing')
        inputs = json.dumps(spec, sort_keys=True) + source
        # The kitchen already receives direct window light. Match the July shade median
        # without washing out the copper (see docs/verification/3096/copper-rack).
        gain = .35 if tag == KITCHEN_TAG else 1.
        materials[tag] = checked_material(original, inputs, atlas, check, gain)
    cls = controller(sha256(source.encode()).hexdigest(), check)
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError('Build L1007 interaction before Silvia reflection')
    changed = False
    for tag, spec in specs.items():
        changed |= bind(world, cls, tag, spec, materials[tag], check)
        u.log(f'LUNDEN_COPPER {tag} {spec["node"]} {spec["lamp"]}')
    if changed and not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError('Could not save the copper reflection bindings')
    u.log('LUNDEN_SILVIA_REFLECTION_OK ' + ('bound' if changed else 'unchanged'))


if __name__ == '__main__':
    main('--check' in sys.argv)
