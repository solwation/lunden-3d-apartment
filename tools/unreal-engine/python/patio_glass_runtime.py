"""Persistent bindings to the actual L1007 glazing, door/sash poses, and TV."""

from hashlib import sha256
from itertools import chain
import json
from pathlib import Path

import unreal as u

import patio_glass_material as material
from patio_glass_geometry import closed_box, number
import player_parts as pp

LEVEL = '/Game/Lunden/Generated/Interaction/Level_l1007_interaction'
CONTROLLER = material.FOLDER + '/BP_PatioGlass'
TAG = 'lunden:patio-glass'
UPDATE = 'UpdatePanePoses'
GLASS = '/Game/Lunden/Materials/MI_LundenWindowGlass'
SCREEN_TAG = 'furn_tv_l0_x425_z798__1'
SCREEN_MATERIAL = 'std_07080a_r12_m40'
GLASS_COPY = material.FOLDER + '/MI_PatioGlass'
SCREEN_COPY = material.FOLDER + '/MI_PatioScreen'
ASSETS = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary


def movable_ids(measurements):
    sashes = (sash['id'] for window in measurements['windows'] for sash in window.get('sashes', []))
    hinges = (door['id'] for door in measurements['doors'] if door['zone'] == 'l1007')
    sources = tuple(src for src in chain(sashes, hinges) if src)
    return {pane['id'] for pane in measurements['site']['patioGlass']['panes']
            if any(pane['id'] == src or pane['id'].startswith(src + '__') for src in sources)}


def asset(path, cls, factory):
    obj = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if obj is None:
        folder, name = path.rsplit('/', 1)
        obj = material.TOOL.create_asset(name, folder, cls, factory)
    if not isinstance(obj, cls):
        raise RuntimeError('Wrong patio-glass asset type: ' + path)
    return obj


def save(obj, stamp):
    ASSETS.set_metadata_tag(obj, material.STAMP, stamp)
    material.save(obj)


def glass_material(original, collection, depth):
    """Preserve source translucency when the exterior compositor is inactive."""
    import collection_ids
    from neutral_tonemap import _custom

    master = original.get_editor_property('parent')
    if not isinstance(master, u.Material):
        raise RuntimeError('Unexpected source glass parent')
    path = material.FOLDER + '/M_PatioGlass'
    package = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
    source_files = [package / (item.get_path_name().removeprefix('/Game/').split('.')[0] + '.uasset')
                    for item in (master, original)]
    payload = str(depth).encode() + Path(__file__).read_bytes().replace(b'\r\n', b'\n') + b''.join(p.read_bytes() for p in source_files)
    payload += json.dumps(collection_ids.ids({material.COLLECTION: [material.ENABLED]})).encode()
    stamp = sha256(payload).hexdigest()
    copy = ASSETS.load_asset(path) if ASSETS.does_asset_exist(path) else None
    if not copy or ASSETS.get_metadata_tag(copy, material.STAMP) != stamp:
        if copy:
            from build_materials import glass_graph

            if not isinstance(copy, u.Material):
                raise RuntimeError('Wrong generated patio glass master type')
            collection_ids.clear_graph(copy)
            glass_graph(copy, {})
            copy.set_editor_property('two_sided', master.get_editor_property('two_sided'))
        else:
            copy = material.TOOL.duplicate_asset('M_PatioGlass', material.FOLDER, master)
        opacity = MEL.get_material_property_input_node(copy, u.MaterialProperty.MP_OPACITY)
        if (not isinstance(opacity, u.MaterialExpressionScalarParameter)
                or str(opacity.get_editor_property('parameter_name')) != 'Opacity'):
            raise RuntimeError('Changed source glass opacity graph')
        cam = MEL.create_material_expression(copy, u.MaterialExpressionCameraPositionWS, -700, 500)
        point = MEL.create_material_expression(copy, u.MaterialExpressionWorldPosition, -700, 660)
        enabled = MEL.create_material_expression(copy, u.MaterialExpressionCollectionParameter, -700, 820)
        enabled.set_editor_property('collection', collection)
        enabled.set_editor_property('parameter_name', material.ENABLED)
        gate = _custom(copy, -350, 500,
                       f'return Enabled >= 0.5 && Cam.y > {number(depth*100)} && WPos.y < Cam.y ? 0.0 : Original;',
                       ['Enabled', 'Cam', 'WPos', 'Original'], 'Exterior compositor owns these panes')
        gate.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT1)
        for entrance, plug, name in ((enabled, '', 'Enabled'), (cam, '', 'Cam'), (point, 'XYZ', 'WPos'),
                                     (opacity, '', 'Original')):
            if not MEL.connect_material_expressions(entrance, plug, gate, name):
                raise RuntimeError('Could not bind patio translucency input ' + name)
        if not MEL.connect_material_property(gate, '', u.MaterialProperty.MP_OPACITY):
            raise RuntimeError('Could not bind patio translucency output')
        if list(MEL.recompile_material(copy)):
            raise RuntimeError('Could not compile the patio glass master')
        save(copy, stamp)
    mi = asset(GLASS_COPY, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if ASSETS.get_metadata_tag(mi, material.STAMP) != stamp or mi.get_editor_property('parent') != copy:
        MEL.set_material_instance_parent(mi, copy)
        for field in ('scalar_parameter_values', 'vector_parameter_values', 'texture_parameter_values'):
            mi.set_editor_property(field, original.get_editor_property(field))
        MEL.update_material_instance(mi)
        save(mi, stamp)
    return mi


def screen_material(original):
    """The static screen substitutes for the web's currently dark screen."""
    mi = asset(SCREEN_COPY, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if (mi.get_editor_property('parent') != original
            or MEL.get_material_instance_scalar_parameter_value(mi, 'SpecularFactor') != 0):
        MEL.set_material_instance_parent(mi, original)
        MEL.set_material_instance_scalar_parameter_value(mi, 'SpecularFactor', 0)
        MEL.update_material_instance(mi)
        material.save(mi)
    if MEL.get_material_instance_scalar_parameter_value(mi, 'SpecularFactor') != 0:
        raise RuntimeError('Could not suppress imported TV ambient reflection')
    return mi


def native(point):
    return u.Vector(point[0]*100, point[2]*100, point[1]*100)


def bp_vector(vec):
    return f'(X={vec.x:.12f},Y={vec.y:.12f},Z={vec.z:.12f})'


def point_in_web(graph, native_point):
    split = graph.node_of('KismetMathLibrary:BreakVector', InVec=native_point)
    fields = {axis: graph.op('Multiply_DoubleDouble', A=pp.out(split, axes), B=0.01)
              for axis, axes in zip('XYZ', 'XZY', strict=True)}
    result = graph.op('MakeVector', **fields)
    return graph.op('Conv_VectorToLinearColor', InVec=result)


def update_pose(graph, i, local_points, coll):
    source = graph.get(f'Pane{i}')
    ready = graph.pure('KismetSystemLibrary:IsValid', Object=source)
    graph.branch(ready)
    component = graph.get('StaticMeshComponent', '/Script/Engine.StaticMeshActor', source)
    transform = graph.pure('SceneComponent:K2_GetComponentToWorld', target=component)
    unchanged = graph.op('EqualEqual_TransformTransform', A=transform, B=graph.get(f'Previous{i}'))
    dirty = graph.op('BooleanOR', A=graph.op('Not_PreBool', A=unchanged),
                     B=graph.op('Not_PreBool', A=graph.get(f'Initialized{i}')))
    graph.branch(dirty)
    graph.set(f'Previous{i}', transform)
    graph.set(f'Initialized{i}', True)

    def transform_local(point):
        return graph.op('TransformLocation', T=graph.get(f'Previous{i}'), Location=bp_vector(point))

    center, *tips = [transform_local(point) for point in local_points]
    vectors = [center] + [graph.op('Subtract_VectorVector', A=tip, B=center) for tip in tips]
    for name, vec in zip(material.BOX_FIELDS, vectors, strict=True):
        graph.run('KismetMaterialLibrary:SetVectorParameterValue', Collection=coll.get_path_name(),
                  ParameterName=f'Pane{i}{name}', ParameterValue=point_in_web(graph, vec))


def controller(panes, coll):
    factory = u.BlueprintFactory()
    factory.set_editor_property('parent_class', u.Actor)
    bp = asset(CONTROLLER, u.Blueprint, factory)
    payload = [(i, [[p.x, p.y, p.z] for p in points]) for i, _, points in panes]
    stamp = sha256(json.dumps(payload).encode() + Path(__file__).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    if ASSETS.get_metadata_tag(bp, material.STAMP) == stamp:
        return bp.generated_class()
    bp_editor = u.BlueprintEditorLibrary
    graph_names = [str(name) for name in bp_editor.list_graph_names(bp)]
    event_graph = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, 'EventGraph')
    event_graph.remove_nodes(list(event_graph.list_all_nodes()))
    if UPDATE in graph_names:
        bp_editor.remove_function_graph(bp, UPDATE)
    for name in graph_names:
        if name.startswith('UpdatePane') and name != UPDATE:
            bp_editor.remove_function_graph(bp, name)
    actor_type = bp_editor.get_object_reference_type(u.StaticMeshActor.static_class())
    transform_type = bp_editor.get_struct_type(u.Transform.static_struct())
    cls = pp.class_path(CONTROLLER)
    for i, _, points in panes:
        pp.variables(bp, {f'Pane{i}': actor_type, f'Previous{i}': transform_type, f'Initialized{i}': pp.BOOL})
        bp_editor.set_blueprint_variable_instance_editable(bp, f'Pane{i}', True)
        g, _ = pp.function(bp, f'UpdatePane{i}')
        update_pose(g, i, points, coll)
    g, _ = pp.function(bp, UPDATE)
    enabled = True
    for i, _, _ in panes:
        available = g.pure('KismetSystemLibrary:IsValid', Object=g.get(f'Pane{i}'))
        enabled = g.op('BooleanAND', A=enabled, B=available)
        g.run(f'{cls}:UpdatePane{i}')
    amount = g.op('SelectFloat', A=1, B=0, bPickA=enabled)
    g.run('KismetMaterialLibrary:SetScalarParameterValue', Collection=coll.get_path_name(),
          ParameterName=material.ENABLED, ParameterValue=amount)
    events = pp.events(bp)
    pp.event(events, bp, 'AddEvent|EventBeginPlay', 'ReceiveBeginPlay', 0)
    for i, _, _ in panes:
        source = events.get(f'Pane{i}')
        pivot = events.pure('Actor:GetAttachParentActor', target=source)
        events.run('Actor:AddTickPrerequisiteActor', PrerequisiteActor=pivot)
    events.run(f'{cls}:{UPDATE}')
    pp.event(events, bp, 'AddEvent|EventTick', 'ReceiveTick', 550)
    events.run(f'{cls}:{UPDATE}')
    pp.event(events, bp, 'AddEvent|EventEndPlay', 'ReceiveEndPlay', 1100)
    events.run('KismetMaterialLibrary:SetScalarParameterValue', Collection=coll.get_path_name(),
               ParameterName=material.ENABLED, ParameterValue=0)
    pp.compiled(bp)
    save(bp, stamp)
    return bp.generated_class()


def binding_source(component, slot):
    return component.static_mesh.static_materials[slot].material_interface


def sync_capture(world):
    """Update editor-only captures using the same function as the runtime actor."""
    for actor in u.GameplayStatics.get_all_actors_with_tag(world, TAG):
        actor.call_method(UPDATE)


def build(measurements):
    data = measurements['site'].get('patioGlass')
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError('Missing the actual L1007 interaction level')
    subsystem = u.get_editor_subsystem(u.EditorActorSubsystem)
    actors = list(subsystem.get_all_level_actors())
    instances = [actor for actor in actors if TAG in map(str, actor.tags)]
    if len(instances) > 1:
        raise RuntimeError('Duplicated patio-glass controller')
    if not data:
        changed = False
        for actor in actors:
            if not isinstance(actor, u.StaticMeshActor):
                continue
            comp = actor.static_mesh_component
            for slot in range(comp.get_num_materials()):
                current = comp.get_material(slot)
                if not current:
                    continue
                path = current.get_path_name().split('.')[0]
                if path == GLASS_COPY:
                    comp.set_material(slot, ASSETS.load_asset(GLASS))
                    changed = True
                elif path == SCREEN_COPY:
                    comp.set_material(slot, current.get_editor_property('parent'))
                    changed = True
        for actor in instances:
            if not subsystem.destroy_actor(actor):
                raise RuntimeError('Could not retire patio-glass controller')
            changed = True
        if changed and not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
            raise RuntimeError('Could not save patio-glass retirement')
        return

    original = ASSETS.load_asset(GLASS)
    movable = movable_ids(measurements)
    coll = material.collection(data['panes'], movable)
    depth = max(p['max'][2] for p in data['panes'])
    glazed = glass_material(original, coll, depth)
    panes = []
    changed = False
    for i, pane in enumerate(data['panes']):
        actor, = [a for a in actors if pane['id'] in map(str, a.tags)]
        comp = actor.static_mesh_component
        slot, = [s for s in range(comp.get_num_materials()) if binding_source(comp, s) == original
                 or comp.get_material(s) in (original, glazed)]
        if pane['id'] in movable:
            transform = comp.get_world_transform()
            center, *axes = closed_box(pane)
            points = [center] + [[a+b for a, b in zip(center, half, strict=True)] for half in axes]
            points = [u.MathLibrary.inverse_transform_location(transform, native(point)) for point in points]
            panes.append((i, actor, points))
        if comp.get_material(slot) != glazed:
            comp.set_material(slot, glazed)
            changed = True
    screen, = [a for a in actors if SCREEN_TAG in map(str, a.tags)]
    comp = screen.static_mesh_component
    slot, = [i for i in range(comp.get_num_materials()) if binding_source(comp, i).get_name() == SCREEN_MATERIAL]
    screen_copy = screen_material(binding_source(comp, slot))
    if comp.get_material(slot) != screen_copy:
        comp.set_material(slot, screen_copy)
        changed = True
    cls = controller(panes, coll)
    if instances:
        instance, = instances
        if instance.get_class() != cls:
            # Blueprint recompilation may reinstance the level actor.
            instance, = u.GameplayStatics.get_all_actors_with_tag(world, TAG)
        if instance.get_class() != cls:
            raise RuntimeError('Unexpected existing patio-glass controller class')
    else:
        instance = subsystem.spawn_actor_from_class(cls, u.Vector())
        instance.tags = [u.Name(TAG)]
        instance.set_actor_label('L1007 patio glass poses')
        changed = True
    for i, actor, _ in panes:
        if instance.get_editor_property(f'Pane{i}') != actor:
            instance.set_editor_property(f'Pane{i}', actor)
            changed = True
    if changed and not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError('Could not save L1007 patio-glass bindings')
    u.log(f'LUNDEN_PATIO_GLASS_OK {len(data["panes"])} panes, {len(panes)} moving, changed={changed}')
