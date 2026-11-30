"""Private #2527 covering inventory and six-source water acceptance; no assets saved."""
import json
import math
from pathlib import Path
import sys
import time
import unreal as u

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
sys.path.insert(0, str(PROJECT.parents[1] / 'tools/unreal-engine/tests'))
import save_isolation
M = json.loads((PROJECT / 'Import/measurements.json').read_text())
MAP = '/Game/Lunden/Maps/L_Lunden'
OUT = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2527/covering-water-diagnostic-result.json')
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
assert world
world.get_world_settings().set_editor_property('default_game_mode', u.load_class(None, '/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C'))
listener_class = u.load_class(None, '/Game/Lunden/Interaction/BP_LundenInteractionListener.BP_LundenInteractionListener_C')
subscriber = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(listener_class, u.Vector(0, 0, -1000))
subscriber.tags = [u.Name('release-water-listener')]
evidence = {'map': MAP, 'engine': u.SystemLibrary.get_engine_version(), 'coveringInventory': {}, 'water': {}, 'problems': [], 'waterPassed': False}
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()


def xyz(v):
    return [v.x, v.y, v.z]


def describe(actor):
    item = {'class': actor.get_class().get_name(), 'path': actor.get_path_name(), 'tags': [str(t) for t in actor.tags], 'hidden': actor.get_editor_property('hidden'), 'location': xyz(actor.get_actor_location())}
    if isinstance(actor, u.StaticMeshActor):
        mesh = actor.static_mesh_component.static_mesh
        item['mesh'] = mesh.get_path_name() if mesh else None
    parent = actor.get_attach_parent_actor()
    item['parent'] = parent.get_path_name() if parent else None
    return item


@u.AutomationScheduler.add_latent_command
def run():
    try:
        stop = time.monotonic() + 180
        pc = None
        while not pc or pc.get_class().get_name() != 'BP_LundenPlayerController_C':
            if time.monotonic() > stop:
                raise RuntimeError('PIE controller startup timeout')
            game = editor.get_game_world()
            pc = u.GameplayStatics.get_player_controller(game, 0) if game else None
            yield

        def seconds(amount):
            end = u.GameplayStatics.get_time_seconds(game) + amount
            while u.GameplayStatics.get_time_seconds(game) < end:
                if time.monotonic() > stop:
                    raise RuntimeError('PIE timeout')
                yield

        def tagged(tag):
            found = u.GameplayStatics.get_all_actors_with_tag(game, tag)
            if len(found) != 1:
                raise RuntimeError(f'{tag}: expected one actor, got {len(found)}')
            return found[0]

        yield from seconds(0.3)
        for row in M['interaction']['windowCoverings']:
            inventory = evidence['coveringInventory'][row['id']] = {}
            for part in row['parts']:
                for key in ('original', 'alternate'):
                    tag = part[key]
                    inventory[tag] = [describe(a) for a in u.GameplayStatics.get_all_actors_with_tag(game, tag)]
        OUT.write_text(json.dumps(evidence, indent=2) + '\n')
        listener = tagged('release-water-listener')
        for row in M['interaction']['taps']:
            ident = row['id']
            control, water = tagged('interact:' + ident), tagged('water:' + ident)
            voice = control.get_editor_property('WaterVoice')
            assert voice, ident + ': missing WaterVoice'
            source = voice.get_owner()
            sound = voice.get_editor_property('sound')
            expected = 'SW_LundenShower' if row.get('shower') else 'SW_LundenTap'
            item = evidence['water'][ident] = {'audio': {'sound': sound.get_name() if sound else None, 'tags': [str(t) for t in source.tags], 'locationCm': xyz(source.get_actor_location()), 'autoActivate': voice.get_editor_property('auto_activate'), 'overrideAttenuation': voice.get_editor_property('override_attenuation'), 'looping': sound.get_editor_property('looping') if sound else None}, 'states': []}
            audio = item['audio']
            if ('water-audio:' + ident not in audio['tags'] or math.dist(audio['locationCm'], row['outlet']['unreal']) > 0.1 or audio['autoActivate'] or not audio['overrideAttenuation'] or audio['sound'] != expected or not audio['looping']):
                evidence['problems'].append(ident + ': audio binding does not match exported outlet/loop')
            control.call_method('CloseDoor')
            yield from seconds(0.2)
            count0 = control.get_editor_property('ChangeCount')
            for method, opened, delta in ((None, False, 0), ('OpenDoor', True, 1), ('OpenDoor', True, 1), ('CloseDoor', False, 2)):
                if method:
                    control.call_method(method)
                    yield from seconds(0.2)
                state = {'method': method or 'initialOff', 'hidden': water.get_editor_property('hidden'), 'targetOpen': control.get_editor_property('TargetOpen'), 'changeDelta': control.get_editor_property('ChangeCount') - count0, 'audioIsPlaying': voice.is_playing(), 'audioVolumeMultiplier': voice.get_editor_property('volume_multiplier')}
                item['states'].append(state)
                if state['hidden'] != (not opened) or state['targetOpen'] != opened or state['changeDelta'] != delta:
                    evidence['problems'].append(f'{ident}: invalid {method} transition {state}')
            events = [state == 'true' for got_id, state in (str(r).rsplit('=', 1) for r in listener.get_editor_property('Received')) if got_id == ident]
            item['events'] = events
            if events != [True, False]:
                evidence['problems'].append(f'{ident}: events {events} expected [True, False]')
            OUT.write_text(json.dumps(evidence, indent=2) + '\n')
        evidence['waterPassed'] = not evidence['problems'] and len(evidence['water']) == 6
        OUT.write_text(json.dumps(evidence, indent=2) + '\n')
        if not evidence['waterPassed']:
            raise RuntimeError('Release water probe failed: ' + str(evidence['problems']))
        u.log('LUNDEN_RELEASE_WATER_DIAGNOSTIC_OK six sources, transitions, exact events, spatial looping bindings; covering inventory recorded')
    except Exception as error:
        evidence['exception'] = repr(error)
        OUT.write_text(json.dumps(evidence, indent=2) + '\n')
        raise
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
