"""Generate the #2481 display-space room halo and its live source binding."""

import base64
import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))

import collection_ids
import indoor_halos
import player_parts as pp

DIR = '/Game/Lunden/Generated/Interaction/IndoorHalos'
LEVEL = '/Game/Lunden/Generated/Interaction/Level_l1007_interaction'
WEATHER = '/Game/Lunden/Lighting/MPC_LundenWeather'
LAMP = '/Game/Lunden/Lighting/BP_LundenLamp.BP_LundenLamp_C'
MASK = '/Game/Lunden/Generated/Interaction/RugPool/T_RugPoolMask'
MPC = DIR + '/MPC_IndoorHalos'
MATERIAL = DIR + '/M_IndoorHalos'
DRIVER = DIR + '/BP_IndoorHaloDriver'
TAG = 'lunden:indoor-halos'
DRIVER_TAG = 'lunden:indoor-halo-driver'
STAMP = 'Lunden.IndoorHalos'

ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
NO_NOTIFY = u.PropertyAccessChangeNotifyMode.NEVER
DISPLAY_SETTINGS = {
    'material_domain': u.MaterialDomain.MD_POST_PROCESS,
    'blendable_location': u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING,
    'blendable_priority': 30,  # After the source ShadePools (20).
    'disable_pre_exposure_scale': True,
    'is_blendable': True,
}


def asset(path, cls, factory, check):
    if not ASSETS.does_asset_exist(path):
        if check:
            raise RuntimeError('Missing generated indoor halo dependency: ' + path)
        folder, name = path.rsplit('/', 1)
        obj = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)
    else:
        obj = ASSETS.load_asset(path)
    if not isinstance(obj, cls):
        raise RuntimeError('Unexpected generated indoor halo asset type: ' + path)
    return obj


def save(obj, stamp):
    if not obj.get_path_name().startswith(DIR + '/'):
        raise RuntimeError('Indoor halo builder may only save its Generated assets')
    ASSETS.set_metadata_tag(obj, STAMP, stamp)
    if not ASSETS.save_loaded_asset(obj, only_if_is_dirty=False):
        raise RuntimeError('Could not save ' + obj.get_path_name())


def fades(count, check):
    collection = asset(MPC, u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew(), check)
    entries = list(collection.get_editor_property('scalar_parameters'))
    names = {str(entry.get_editor_property('parameter_name')) for entry in entries}
    missing = ['Glow' + str(i) for i in range(count) if 'Glow' + str(i) not in names]
    if missing and check:
        raise RuntimeError('Missing generated indoor halo fade parameters')
    for name in missing:
        row = u.CollectionScalarParameter()
        row.set_editor_property('parameter_name', name)
        row.set_editor_property('default_value', 0.0)
        entries.append(row)
    if missing:
        collection.set_editor_property('scalar_parameters', entries)
        save(collection, 'append-fades-preserving-existing-parameter-ids')
    return collection


def bindings(weather, collection, texture, count):
    result = {
        'Scene': (u.MaterialExpressionSceneTexture, 'Color', {'scene_texture_id': u.SceneTextureId.PPI_POST_PROCESS_INPUT0, 'filtered': False}),
        'WPos': (u.MaterialExpressionWorldPosition, 'XYZ', {}),
        'Cam': (u.MaterialExpressionCameraPositionWS, '', {}),
        'Mask': (u.MaterialExpressionTextureObject, '', {
            'texture': texture, 'sampler_type': u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR}),
    }
    for source, names in ((weather, ('Daylight', 'Overcast')), (collection, ('Glow' + str(i) for i in range(count)))):
        for name in names:
            result[name] = (u.MaterialExpressionCollectionParameter, '', {'collection': source, 'parameter_name': u.Name(name)})
    return result


def material_matches(obj, shader, sources):
    if any(obj.get_editor_property(name) != value for name, value in DISPLAY_SETTINGS.items()):
        return False
    expr = MEL.get_material_property_input_node(obj, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not isinstance(expr, u.MaterialExpressionCustom) or expr.get_editor_property('code') != shader:
        return False
    pins = list(MEL.get_material_expression_input_names(expr))
    nodes = list(MEL.get_inputs_for_material_expression(obj, expr))
    if pins != list(sources) or len(nodes) != len(pins):
        return False
    for name, node in zip(pins, nodes, strict=True):
        cls, _, props = sources[name]
        if not isinstance(node, cls):
            return False
        for key, value in props.items():
            found = node.get_editor_property(key)
            if (str(found) if key == 'parameter_name' else found) != (str(value) if key == 'parameter_name' else value):
                return False
    return len(MEL.get_material_expressions(obj)) == len(sources) + 1 and not collection_ids.unresolved(obj)


def material(spec, weather, collection, texture, stamp, check):
    mat = asset(MATERIAL, u.Material, u.MaterialFactoryNew(), check)
    shader = indoor_halos.code(spec)
    sources = bindings(weather, collection, texture, len(spec['anchors']))
    if ASSETS.get_metadata_tag(mat, STAMP) == stamp and material_matches(mat, shader, sources):
        return mat
    if check:
        raise RuntimeError('Stale or mismatched generated indoor halo material')
    collection_ids.clear_graph(mat)
    for name, value in DISPLAY_SETTINGS.items():
        mat.set_editor_property(name, value)
    expr = MEL.create_material_expression(mat, u.MaterialExpressionCustom, 0, 0)
    pins = []
    for name in sources:
        pin = u.CustomInput()
        pin.set_editor_property('input_name', name)
        pins.append(pin)
    expr.set_editor_property('inputs', pins)
    expr.set_editor_property('code', shader)
    expr.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
    for i, (name, (cls, output, props)) in enumerate(sources.items()):
        node = MEL.create_material_expression(mat, cls, -500, i * 95)
        for key, value in props.items():
            node.set_editor_property(key, value)
        if not MEL.connect_material_expressions(node, output, expr, name):
            raise RuntimeError('Could not connect indoor halo material input ' + name)
    if not MEL.connect_material_property(expr, '', u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError('Could not connect indoor halo material output')
    errors = list(MEL.recompile_material(mat))
    if errors or not material_matches(mat, shader, sources):
        raise RuntimeError(f'Could not compile the indoor halo material: {errors}')
    save(mat, stamp)
    return mat


def driver(weather, collection, stamp, check):
    factory = u.BlueprintFactory()
    factory.set_editor_property('parent_class', u.Actor)
    bp = asset(DRIVER, u.Blueprint, factory, check)
    if ASSETS.get_metadata_tag(bp, STAMP) == stamp:
        return bp.generated_class()
    if check:
        raise RuntimeError('Stale generated indoor halo driver')
    events = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'EventGraph')
    events.remove_nodes(list(events.list_all_nodes()))
    for name in ('FindLamp', 'UpdateHalo'):
        if u.BlueprintEditorLibrary.find_graph(bp, name):
            u.BlueprintEditorLibrary.remove_function_graph(bp, name)
    lamp = u.load_class(None, LAMP)
    if not lamp:
        raise RuntimeError('Build the stock room lamps before installing their halos')
    pp.variables(bp, {'LampTag': pp.NAME, 'Parameter': pp.NAME,
                      'SourceLamp': u.BlueprintEditorLibrary.get_object_reference_type(lamp), 'AppliedFade': pp.REAL})
    for name in ('LampTag', 'Parameter'):
        u.BlueprintEditorLibrary.set_blueprint_variable_instance_editable(bp, name, True)
    g, _ = pp.function(bp, 'FindLamp')
    g.branch(g.op('Not_PreBool', A=g.pure('KismetSystemLibrary:IsValid', Object=g.get('SourceLamp'))))
    actors = pp.out(g.run('GameplayStatics:GetAllActorsWithTag', Tag=g.get('LampTag')), 'OutActors')
    g.branch(g.op('EqualEqual_IntInt', A=g.pure('KismetArrayLibrary:Array_Length', TargetArray=actors), B=1))
    found = g.cast(g.item(actors, 0), ['CastToActor', 'Cast To Actor'], u.Actor.static_class(), lamp)
    g.set('SourceLamp', found)
    g, _ = pp.function(bp, 'UpdateHalo')
    g.run(pp.class_path(DRIVER) + ':FindLamp')
    source = g.get('SourceLamp')
    missing = g.branch(g.pure('KismetSystemLibrary:IsValid', Object=source))
    supply = g.pure('KismetMaterialLibrary:GetScalarParameterValue', Collection=weather.get_path_name(), ParameterName='PowerAvailable')
    fade = g.op('Multiply_DoubleDouble', A=g.get('K', lamp.get_path_name(), source), B=supply)
    for graph, value in ((g, fade), (g.fork(missing, 800), 0)):
        graph.set('AppliedFade', value)
        graph.run('KismetMaterialLibrary:SetScalarParameterValue', Collection=collection.get_path_name(),
                  ParameterName=graph.get('Parameter'), ParameterValue=graph.get('AppliedFade'))
    g = pp.events(bp)
    pp.event(g, bp, 'AddEvent|EventBeginPlay', 'ReceiveBeginPlay', 0)
    g.run('Actor:SetActorTickInterval', TickInterval='.05')
    g.run(pp.class_path(DRIVER) + ':UpdateHalo')
    pp.event(g, bp, 'AddEvent|EventTick', 'ReceiveTick', 550)
    g.run(pp.class_path(DRIVER) + ':UpdateHalo')
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


def install(spec, mat, cls, check):
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError('Build the L1007 interaction level before its halos')
    actor_subsystem = u.get_editor_subsystem(u.EditorActorSubsystem)
    available = actor_subsystem.get_all_level_actors()
    volumes = [actor for actor in available if actor.actor_has_tag(TAG)]
    active_drivers = [actor for actor in available if actor.actor_has_tag(DRIVER_TAG)]
    actors = {}
    for actor in active_drivers:
        if len(actor.tags) != 2 or str(actor.tags[1]) in actors or actor.get_class() != cls:
            raise RuntimeError('Duplicate or mismatched indoor halo driver')
        actors[str(actor.tags[1])] = actor
    if len(volumes) > 1 or (volumes and not isinstance(volumes[0], u.PostProcessVolume)):
        raise RuntimeError('Duplicate or mismatched indoor halo compositor')
    changed = False
    if not volumes:
        if check:
            raise RuntimeError('Missing generated indoor halo compositor')
        volume = actor_subsystem.spawn_actor_from_class(u.PostProcessVolume, u.Vector())
        volume.set_actor_label('L1007 indoor lamp halos')
        volume.tags = [u.Name(TAG)]
        changed = True
    else:
        volume = volumes[0]
    settings = volume.get_editor_property('settings').copy()
    blend = settings.get_editor_property('weighted_blendables').array
    if (not volume.get_editor_property('unbound') or not volume.get_editor_property('enabled')
            or volume.get_editor_property('blend_weight') != 1.0 or len(blend) != 1
            or blend[0].object != mat or blend[0].weight != 1.0):
        if check:
            raise RuntimeError('Incorrect saved indoor halo compositor')
        volume.set_editor_property('unbound', True)
        volume.set_editor_property('enabled', True)
        volume.set_editor_property('blend_weight', 1.0)
        settings.set_editor_property('weighted_blendables', u.WeightedBlendables(
            array=[u.WeightedBlendable(weight=1.0, object=mat)]), NO_NOTIFY)
        volume.set_editor_property('settings', settings, NO_NOTIFY)
        changed = True
    for index, anchor in enumerate(spec['anchors']):
        tag = anchor['lamp']
        actor = actors.pop(tag, None)
        if not actor:
            if check:
                raise RuntimeError('Missing generated halo driver for ' + tag)
            actor = actor_subsystem.spawn_actor_from_class(cls, u.Vector())
            actor.set_actor_label('Indoor halo fade: ' + tag)
            actor.tags = [u.Name(DRIVER_TAG), u.Name(tag)]
            changed = True
        for key, value in (('LampTag', u.Name('lamp:' + tag)), ('Parameter', u.Name('Glow' + str(index)))):
            if str(actor.get_editor_property(key)) != str(value):
                if check:
                    raise RuntimeError(f'Incorrect {key} on saved halo driver {tag}')
                actor.set_editor_property(key, value)
                changed = True
    if check and actors:
        raise RuntimeError('Obsolete indoor halo drivers left in the saved level')
    for old in actors.values():
        if not actor_subsystem.destroy_actor(old):
            raise RuntimeError('Could not retire the obsolete indoor halo driver')
        changed = True
    if changed and not levels.save_map(world, LEVEL):
        raise RuntimeError('Could not save the stock interaction level with its generated halos')


def main(check):
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    measurement = json.loads((project / 'Import/measurements.json').read_text(encoding='utf-8'))
    spec = indoor_halos.read(measurement)
    if spec is None:
        u.log('LUNDEN_INDOOR_HALOS: no room halos in this export')
        return
    weather = ASSETS.load_asset(WEATHER)
    mask = ASSETS.load_asset(MASK)
    pool_seed = measurement['furnishing']['displayPools']
    mask_hash = hashlib.sha256(base64.b64decode(pool_seed['maskPng'], validate=True)).hexdigest()
    if (not isinstance(weather, u.MaterialParameterCollection) or not isinstance(mask, u.Texture2D)
            or mask.get_editor_property('srgb') or ASSETS.get_metadata_tag(mask, 'Lunden.RugPoolHash') != mask_hash):
        raise RuntimeError('Build the original display pools and weather before the indoor halo')
    count = len(spec['anchors'])
    collection = fades(count, check)
    guids = collection_ids.ids({WEATHER: ['Daylight', 'Overcast'], MPC: ['Glow' + str(i) for i in range(count)]})
    inputs = [spec, mask_hash, guids, Path(__file__).read_text(encoding='utf-8'),
              Path(indoor_halos.__file__).read_text(encoding='utf-8')]
    signature = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    mat = material(spec, weather, collection, mask, signature, check)
    cls = driver(weather, collection, signature, check)
    install(spec, mat, cls, check)
    u.log(f'LUNDEN_INDOOR_HALOS_OK anchors={count} check={check}')


if __name__ == '__main__':
    main('--check' in sys.argv[1:])
