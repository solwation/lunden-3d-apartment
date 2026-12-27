"""#2460: source-driven FloorLamp emissive in the real composed PIE world.

Execute in an Editor Python automation session, copy as test_emissive.py
under Content/Python and run Editor.Python.Lunden.test_emissive. This needs the
composed map, candidate Import/*.glb/measurements.json and built BP_LundenLamp.
A NullRHI commandlet that merely calls methods does NOT prove this PIE test ran.

Late identifier test: one real geometry actor has its exported identifier withheld
before PIE, then restored in PIE. This proves first late resolution at stationary K;
it does NOT exercise actual level unload/reload or prove streaming cache invalidation.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import time
import traceback

import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
sys.path.insert(0, str(REPO / 'tools/unreal-engine/tests'))
sys.path.insert(0, str(REPO / 'tools/unreal-engine/python'))
import save_isolation
import lamp_emissive

MAP = '/Game/Lunden/Maps/L_Lunden'
MPC = '/Game/Lunden/Lighting/MPC_LundenWeather'
LATE_TAG = 'test:2460-delayed-shade'
APPLY = lamp_emissive.APPLY
NEVER = u.PropertyAccessChangeNotifyMode.NEVER
OUT = Path(os.environ.get('LUNDEN_2460_RUNTIME_RESULT', str(PROJECT / 'Saved/2460-runtime-probe-result.json')))
MEASUREMENTS_PATH = PROJECT / 'Import/measurements.json'
DATA = json.loads(MEASUREMENTS_PATH.read_text(encoding='utf-8'))
ROWS = [row for row in DATA['lights'] if row.get('sourceEmissive')]
assert ROWS, 'NO_SOURCE_EMISSIVE: candidate export has no FloorLamp bindings'
for row in ROWS:
    lamp_emissive.validate(row['sourceEmissive'])
RESULT = {'status': 'preflight', 'engine': u.SystemLibrary.get_engine_version(), 'map': MAP,
          'measurementsSha256': hashlib.sha256(MEASUREMENTS_PATH.read_bytes()).hexdigest(),
          'sourceCommit': DATA.get('sourceCommit'), 'bindings': [], 'phases': [],
          'lateIdentifierLimitation': 'Withheld/restored actor identifier only; not real streaming/unload/reload.',
          'glbSha256': {}}
EDITOR = u.get_editor_subsystem(u.UnrealEditorSubsystem)
LEVELS = u.get_editor_subsystem(u.LevelEditorSubsystem)
ACTORS = u.get_editor_subsystem(u.EditorActorSubsystem)


def require(ok, message):
    if not ok:
        RESULT['status'] = 'failed'
        RESULT['error'] = message
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(RESULT, indent=2) + '\n', encoding='utf-8')
        raise AssertionError(message)


def rgb(value):
    return [float(value.r), float(value.g), float(value.b)]


def close(a, b, label, tol=2e-5):
    require(len(a) == len(b) and all(math.isclose(float(x), float(y), rel_tol=tol, abs_tol=tol)
                                   for x, y in zip(a, b)), f'{label}: actual={a}, expected={b}')


def actor_map(world):
    out = {}
    for actor in u.GameplayStatics.get_all_actors_of_class(world, u.Actor):
        for tag in map(str, actor.tags):
            out.setdefault(tag, []).append(actor)
    return out


def one(by_tag, tag):
    found = by_tag.get(tag, [])
    require(len(found) == 1, f'ACTOR_ID: {tag}: expected1, found{len(found)}')
    return found[0]


def glb_nodes():
    out = {}
    wanted = {node for row in ROWS for node in row['sourceEmissive']['nodes']}
    for file in sorted((PROJECT / 'Import').glob('*.glb')):
        with file.open('rb') as stream:
            magic, version, total = struct.unpack('<III', stream.read(12))
            length, kind = struct.unpack('<I4s', stream.read(8))
            require(magic == 0x46546C67 and version == 2 and kind == b'JSON', 'Invalid GLB: ' + str(file))
            require(length + 20 <= total, 'Truncated GLB: ' + str(file))
            document = json.loads(stream.read(length))
        found_here = False
        for node in document['nodes']:
            node_id = node.get('extras', {}).get('id')
            if node_id not in wanted:
                continue
            require(node_id not in out, 'DUPLICATE_GLB_NODE: ' + node_id)
            require('mesh' in node, 'SHADE_NODE_HAS_NO_MESH: ' + node_id)
            keys = [document['materials'][p['material']]['name']
                    for p in document['meshes'][node['mesh']]['primitives']]
            out[node_id] = keys
            found_here = True
        if found_here:
            RESULT['glbSha256'][file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
    require(set(out) == wanted, 'MISSING_GLB_SHADE_NODES: ' + str(sorted(wanted - set(out))))
    return out


def material_parameters(original):
    edit = u.MaterialEditingLibrary
    out = {}
    for kind in ('scalar', 'vector', 'texture'):
        values = {}
        for name in getattr(edit, 'get_' + kind + '_parameter_names')(original):
            text = str(name)
            if text in ('EmissiveFactor', 'EmissiveStrength'):
                continue
            value = getattr(edit, 'get_material_instance_' + kind + '_parameter_value')(original, name)
            values[text] = rgb(value) + [float(value.a)] if kind == 'vector' else value
        out[kind] = values
    # Dynamic instances cannot override static switches; an exact original parent
    # preserves these. Record them so a reviewer sees what was inherited.
    out['static_switch'] = {str(name): bool(edit.get_material_instance_static_switch_parameter_value(original, name))
                            for name in edit.get_static_switch_parameter_names(original)}
    return out


def preserved(mid, original, parameters, label):
    require(mid.get_editor_property('parent') == original, label + ': MID does not directly parent original instance')
    require(not isinstance(original, u.MaterialInstanceDynamic), label + ': nested MID baseline')
    require(mid.get_blend_mode() == original.get_blend_mode(), label + ': blend mode changed')
    for kind in ('scalar', 'vector', 'texture'):
        for name, expected in parameters[kind].items():
            actual = getattr(mid, 'get_' + kind + '_parameter_value')(name)
            if kind == 'scalar':
                close([actual], [expected], label + ':' + name)
            elif kind == 'vector':
                close(rgb(actual) + [float(actual.a)], expected, label + ':' + name)
            else:
                require(actual == expected, label + ': texture changed: ' + name)


# Editor preflight takes the GLB and actual saved slots as independent evidence.
# No TurnOn/Apply calls happen before PIE: BeginPlay/Tick must perform first binding.
require(bool(u.EditorLoadingAndSavingUtils.load_map(MAP)), 'Cannot load composed map')
editor_world = EDITOR.get_editor_world()
editor_by_tag = actor_map(editor_world)
GLB_KEYS = glb_nodes()
SLOTS = {}
UNTOUCHED = []
all_nodes = {node for row in ROWS for node in row['sourceEmissive']['nodes']}
for row in ROWS:
    source = row['sourceEmissive']
    one(editor_by_tag, 'lamp:' + row['id'])
    record = {'id': row['id'], 'nodes': {}}
    for node in source['nodes']:
        actor = one(editor_by_tag, node)
        tags = set(map(str, actor.tags))
        require(source['node'] in tags or 'parent:' + source['node'] in tags, 'WRONG_SHADE_PARENT: ' + node)
        comp = actor.get_component_by_class(u.StaticMeshComponent)
        require(bool(comp) and bool(comp.static_mesh), 'NO_SHADE_STATIC_MESH: ' + node)
        materials = list(comp.get_materials())
        names = [material.get_name() if material else None for material in materials]
        # Fail with both inventories, never quietly accept an unknown Interchange suffix.
        expected = set(GLB_KEYS[node])
        require(set(names) == expected, f'GLB_NATIVE_KEYS_DIFFER: {node}: GLB={GLB_KEYS[node]}, native={names}')
        slots = []
        for index, material in enumerate(materials):
            require(not isinstance(material, u.MaterialInstanceDynamic), 'DIRTY_BASELINE_MID: ' + node)
            if material.get_name() not in source['keys']:
                continue
            require(isinstance(material, u.MaterialInstanceConstant), f'NOT_IMPORTED_INSTANCE: {node}:{index}')
            slots.append({'slot': index, 'original': material, 'parameters': material_parameters(material)})
        require(bool(slots), f'ZERO_MATCHING_SHADE_SLOTS: {node}: expected={source["keys"]}, actual={names}')
        require(node not in SLOTS, 'TWO_DRIVERS_SHARE_SHADE_NODE: ' + node)
        SLOTS[node] = slots
        record['nodes'][node] = {'glbMaterialKeys': GLB_KEYS[node], 'nativeMaterialKeys': names,
                                  'slots': [slot['slot'] for slot in slots],
                                  'originals': [slot['original'].get_path_name() for slot in slots],
                                  'preservedParameterNames': [{kind: sorted(values) for kind, values in slot['parameters'].items()}
                                                              for slot in slots],
                                  'inheritedStaticSwitches': [slot['parameters']['static_switch'] for slot in slots]}
    RESULT['bindings'].append(record)
# Every other slot under these same lamp roots must retain its exact material.
roots = {row['sourceEmissive']['node'] for row in ROWS}
for actor in u.GameplayStatics.get_all_actors_of_class(editor_world, u.StaticMeshActor):
    tags = set(map(str, actor.tags))
    if not any(root in tags or 'parent:' + root in tags for root in roots):
        continue
    # Imported identifiers are the first tag by contract, unlike room/source/parent tags.
    node = str(actor.tags[0]) if actor.tags else None
    if not node:
        continue
    component = actor.get_component_by_class(u.StaticMeshComponent)
    driven = {slot['slot'] for slot in SLOTS.get(node, [])}
    for index, material in enumerate(component.get_materials()):
        if index not in driven:
            UNTOUCHED.append((node, index, material))

LATE_NODE = sorted(all_nodes)[0]
late_editor = one(editor_by_tag, LATE_NODE)
late_editor_tags = list(late_editor.tags)
late_editor.tags = [tag for tag in late_editor_tags if str(tag) != LATE_NODE] + [u.Name(LATE_TAG)]
RESULT['lateNode'] = LATE_NODE
RESULT['untouchedSlotCount'] = len(UNTOUCHED)
SAVED_SLOT = None
try:
    SAVED_SLOT = save_isolation.isolate()
    LEVELS.editor_request_begin_play()
except Exception:
    late_editor.tags = late_editor_tags
    if SAVED_SLOT is not None:
        SAVED_SLOT.restore()
    raise


def check(world, by_tag, drivers, phase, exclude_late=False):
    row_result = {'phase': phase, 'lamps': {}, 'nodeCount': 0, 'slotCount': 0}
    for row in ROWS:
        lamp = drivers[row['id']]
        source = row['sourceEmissive']
        k, supply = (float(lamp.get_editor_property(name)) for name in ('K', 'Supply'))
        expected = lamp_emissive.factor(source, k, supply)
        actual_mids = []
        for node in source['nodes']:
            if exclude_late and node == LATE_NODE:
                require(node not in map(str, lamp.get_editor_property('ShadeBoundNodes')), 'MISSING_NODE_MARKED_BOUND')
                continue
            actor = one(by_tag, node)
            component = actor.get_component_by_class(u.StaticMeshComponent)
            for slot in SLOTS[node]:
                material = component.get_material(slot['slot'])
                label = f'{phase}/{row["id"]}/{node}:{slot["slot"]}'
                require(isinstance(material, u.MaterialInstanceDynamic), 'SHADE_SLOT_NOT_MID: ' + label)
                preserved(material, slot['original'], slot['parameters'], label)
                close(rgb(material.get_vector_parameter_value('EmissiveFactor')), expected, label + ': factor')
                close([material.get_scalar_parameter_value('EmissiveStrength')], [1], label + ': strength')
                actual_mids.append(material)
                row_result['slotCount'] += 1
            row_result['nodeCount'] += 1
        cached = list(lamp.get_editor_property('ShadeMaterials'))
        require(len(cached) == len(actual_mids) and set(cached) == set(actual_mids),
                f'MID_CACHE_SLOT_MISMATCH: {row["id"]}: cache={len(cached)}, slots={len(actual_mids)}')
        require(len(set(cached)) == len(cached), 'DUPLICATE_CACHED_MID: ' + row['id'])
        bound = set(map(str, lamp.get_editor_property('ShadeBoundNodes')))
        expected_nodes = set(source['nodes']) - ({LATE_NODE} if exclude_late else set())
        require(bound == expected_nodes, f'BOUND_NODES_DIFFER: {row["id"]}: {bound} != {expected_nodes}')
        light = lamp.get_component_by_class(u.PointLightComponent)
        close([light.intensity], [float(lamp.get_editor_property('Candela')) * k * supply], row['id'] + ': point intensity', 1e-4)
        row_result['lamps'][row['id']] = {'k': k, 'supply': supply, 'factor': list(expected),
                                          'mids': [mid.get_path_name() for mid in cached]}
    for node, index, original in UNTOUCHED:
        actor = one(by_tag, LATE_TAG if exclude_late and node == LATE_NODE else node)
        material = actor.get_component_by_class(u.StaticMeshComponent).get_material(index)
        if material != original:
            # The cabinet washes (build_cabinet_washes.py) recolour BESTÅ's veneer doors with a MID of the same
            # instance, under the same lamp root. Anything else, and any emissive change, is a leak from a shade.
            require(isinstance(material, u.MaterialInstanceDynamic) and material.get_editor_property('parent') == original,
                    f'UNRELATED_SLOT_CHANGED: {node}:{index}')
            for name in ('EmissiveFactor', 'EmissiveStrength'):
                kind = 'vector' if name == 'EmissiveFactor' else 'scalar'
                base = getattr(u.MaterialEditingLibrary, 'get_material_instance_' + kind + '_parameter_value')(original, name)
                live = getattr(material, 'get_' + kind + '_parameter_value')(name)
                values = lambda v: rgb(v) if kind == 'vector' else [float(v)]
                close(values(live), values(base), f'UNRELATED_EMISSIVE_CHANGED: {node}:{index}:{name}')
            RESULT.setdefault('foreignMids', {})[f'{node}:{index}'] = original.get_path_name()
    RESULT['phases'].append(row_result)
    return row_result


@u.AutomationScheduler.add_latent_command
def emissive_runtime_probe():
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            game = EDITOR.get_game_world()
            if game:
                by_tag = actor_map(game)
                required = {'lamp:' + row['id'] for row in ROWS} | (all_nodes - {LATE_NODE}) | {LATE_TAG, 'lunden:sky'}
                if all(len(by_tag.get(tag, [])) == 1 for tag in required):
                    break
            yield
        else:
            raise AssertionError('PIE_WORLD_OR_SHADE_NODES_DID_NOT_LOAD')
        drivers = {row['id']: one(by_tag, 'lamp:' + row['id']) for row in ROWS}
        sky = one(by_tag, 'lunden:sky')
        sky.set_editor_property('UseClock', False, NEVER)
        sky.set_editor_property('TimeScale', 0.0, NEVER)
        for driver in drivers.values():
            driver.set_editor_property('Auto', False, NEVER)
        for _ in range(3):
            yield
        by_tag = actor_map(game)
        check(game, by_tag, drivers, 'actual-beginplay-and-tick-with-delayed-identifier', True)
        # Restore the editor's transient tag as soon as its PIE copy exists; no save.
        late_editor.tags = late_editor_tags
        weather = u.load_asset(MPC)
        require(bool(weather), 'NO_WEATHER_MPC')
        u.MaterialLibrary.set_scalar_parameter_value(game, weather, 'PowerAvailable', 1.0)
        for driver in drivers.values():
            driver.call_method('TurnOff')
        for _ in range(3):
            yield
        check(game, by_tag, drivers, 'off-before-late-identifier', True)
        # Restore only the real node identifier. No explicit Apply call, no K/Supply
        # change: ordinary stationary Tick must discover it.
        late_game = one(by_tag, LATE_TAG)
        late_game.tags = [tag for tag in late_game.tags if str(tag) != LATE_TAG] + [u.Name(LATE_NODE)]
        # #3318: unresolved nodes are looked up at most once a game second, so the late node binds within about a second.
        owners = [driver for driver in drivers.values() if LATE_NODE in map(str, driver.get_editor_property('ShadeNodes'))]
        started, deadline = u.GameplayStatics.get_time_seconds(game), time.monotonic() + 30
        while not all(LATE_NODE in map(str, driver.get_editor_property('ShadeBoundNodes')) for driver in owners):
            require(time.monotonic() < deadline, 'LATE_IDENTIFIER_NOT_RESOLVED')
            yield
        RESULT['lateBindGameSeconds'] = round(u.GameplayStatics.get_time_seconds(game) - started, 3)
        require(RESULT['lateBindGameSeconds'] <= 1.5, 'LATE_IDENTIFIER_RETRY_SLOWER_THAN_A_SECOND')
        for _ in range(3):
            yield
        by_tag = actor_map(game)
        require(all(float(driver.get_editor_property('K')) == 0 for driver in drivers.values()), 'LATE_TEST_K_NOT_STATIONARY')
        check(game, by_tag, drivers, 'stationary-tick-resolves-late-identifier')
        for event in ('TurnOn', 'TurnOff', 'TurnOn'):
            for driver in drivers.values():
                driver.call_method(event)
            check(game, by_tag, drivers, event)
        # Real game Tick fade. Setting variables with NEVER avoids construction resets.
        for driver in drivers.values():
            driver.set_editor_property('IsOn', True, NEVER)
            driver.set_editor_property('K', 0.0, NEVER)
        saw_partial = set()
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            yield
            phase = check(game, by_tag, drivers, 'live-fade')
            for lamp_id, state in phase['lamps'].items():
                if 0 < state['k'] < 1:
                    saw_partial.add(lamp_id)
            if all(state['k'] >= 1 - 1e-5 for state in phase['lamps'].values()):
                break
        else:
            raise AssertionError('LIVE_FADE_DID_NOT_COMPLETE')
        require(saw_partial == set(drivers), 'NO_OBSERVED_PARTIAL_LIVE_FADE: ' + str(set(drivers) - saw_partial))
        for supply in (.4, 0.0, 1.0):
            u.MaterialLibrary.set_scalar_parameter_value(game, weather, 'PowerAvailable', supply)
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                yield
                if all(abs(float(driver.get_editor_property('Supply')) - supply) < 1e-5 for driver in drivers.values()):
                    break
            else:
                raise AssertionError('POWER_SUPPLY_DID_NOT_REACH_LAMPS: ' + str(supply))
            check(game, by_tag, drivers, 'supply-' + str(supply))
            require(all(driver.get_editor_property('IsOn') for driver in drivers.values()), 'SUPPLY_CHANGED_LOGICAL_ON_STATE')
        stable = {lamp_id: [mid.get_path_name() for mid in driver.get_editor_property('ShadeMaterials')]
                  for lamp_id, driver in drivers.items()}
        for index in range(20):
            yield
            check(game, by_tag, drivers, 'stable-tick-' + str(index + 1))
            for lamp_id, driver in drivers.items():
                require([mid.get_path_name() for mid in driver.get_editor_property('ShadeMaterials')] == stable[lamp_id],
                        'MID_RECREATED_PER_TICK: ' + lamp_id)
        RESULT['status'] = 'passed'
        RESULT['limitations'] = ['Late identifier is not actual streaming/unload/reload.',
                                  'Numeric runtime/PBR evidence only; rendered source/native image match is separate.']
        u.log('LUNDEN_2460_RUNTIME_PROBE_OK ' + str(OUT))
    except Exception:
        RESULT['status'] = 'failed'
        RESULT['error'] = traceback.format_exc()
        u.log_error('LUNDEN_2460_RUNTIME_PROBE_FAILED ' + RESULT['error'])
        raise
    finally:
        late_editor.tags = late_editor_tags
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(RESULT, indent=2) + '\n', encoding='utf-8')
        LEVELS.editor_request_end_play()
        yield from save_isolation.restore_after_play(SAVED_SLOT, EDITOR)
