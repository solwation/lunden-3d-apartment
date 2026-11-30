"""Private #2544 release water acceptance; canonical source assertions retained verbatim."""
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
OUT = Path('/home/devcontainers/.local/state/lunden-codex-20261130/2544/rendered-2/water-result.json')
TAPS = M['interaction']['taps']
levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
editor = u.get_editor_subsystem(u.UnrealEditorSubsystem)
world = u.EditorLoadingAndSavingUtils.load_map(MAP)
assert world
world.get_world_settings().set_editor_property('default_game_mode', u.load_class(None, '/Game/Lunden/Player/BP_LundenGameMode.BP_LundenGameMode_C'))
listener_class = u.load_class(None, '/Game/Lunden/Interaction/BP_LundenInteractionListener.BP_LundenInteractionListener_C')
subscriber = u.get_editor_subsystem(u.EditorActorSubsystem).spawn_actor_from_class(listener_class, u.Vector(0, 0, -1000))
subscriber.tags = [u.Name('release-water-listener')]
evidence = {'source': 'ea071ffcc6458f2d77b6500f7547918eb6075144', 'map': MAP, 'engine': u.SystemLibrary.get_engine_version(), 'passed': False, 'problems': []}
problems = evidence['problems']
saved_slot = save_isolation.isolate()
levels.editor_request_begin_play()

def xyz(v):
    return [v.x, v.y, v.z]

def quat_angle(a, b):
    dot = abs(a.x * b.x + a.y * b.y + a.z * b.z + a.w * b.w)
    return math.degrees(2 * math.acos(min(1.0, dot)))

@u.AutomationScheduler.add_latent_command
def run():
    try:
        stop = time.monotonic() + 240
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
        def count(actor):
            return actor.get_editor_property('ChangeCount')
        yield from seconds(.3)
        act = {row['id']: tagged('interact:' + row['id']) for row in TAPS}
        listener = tagged('release-water-listener')
        tap = TAPS[0]
        water, = u.GameplayStatics.get_all_actors_with_tag(game, "water:" + tap["id"])
        hidden0 = water.get_editor_property("hidden")
        act[tap["id"]].call_method("OpenDoor")
        act[tap["id"]].call_method("OpenDoor")  # already on: no change, no event
        yield from seconds(0.1)
        hidden1 = water.get_editor_property("hidden")
        act[tap["id"]].call_method("CloseDoor")
        yield from seconds(0.1)
        hidden2 = water.get_editor_property("hidden")
        evidence["tap"] = {"id": tap["id"], "hiddenBefore": hidden0, "hiddenOn": hidden1, "hiddenOff": hidden2}
        if not (hidden0 and not hidden1 and hidden2):
            problems.append(f"tap {tap['id']}: hidden {hidden0} -> {hidden1} -> {hidden2}")
        evidence["showerSprays"] = {}
        showers = {t["id"]: t for t in TAPS if t["shower"] and t.get("stream")}
        sprays = {i: u.GameplayStatics.get_all_actors_with_tag(game, "water:" + i)[0] for i in showers}
        hidden_states = lambda: {i: a.get_editor_property("hidden") for i, a in sprays.items()}
        for ident, row in showers.items():
            spray = sprays[ident]
            comp = spray.static_mesh_component
            mesh = comp.static_mesh
            material = comp.get_material(0)
            centre, extent = spray.get_actor_bounds(False)
            bounds_z = (centre.z - extent.z, centre.z + extent.z)
            material_blend = material.get_blend_mode() if material else None
            blocks = spray.get_actor_enable_collision()
            collision = comp.get_collision_enabled()
            casts_shadow = comp.get_editor_property("cast_shadow")
            mesh_path = mesh.get_path_name() if mesh else ""
            if ("/l1007-showers/" not in mesh_path or material_blend != u.BlendMode.BLEND_TRANSLUCENT or
                    casts_shadow or blocks or collision != u.CollisionEnabled.NO_COLLISION or
                    abs(bounds_z[0] - row["landing"]["unreal"][2]) > 1 or
                    abs(bounds_z[1] - row["outlet"]["unreal"][2]) > 2):
                problems.append(f"{ident}: mesh {mesh_path}, blend {material_blend}, actor collision {blocks}, "
                                f"component collision {collision}, shadow {casts_shadow}, Z bounds {bounds_z}")
            before = hidden_states()
            act[ident].call_method("ToggleDoor")
            after_on = hidden_states()
            act[ident].call_method("ToggleDoor")
            after_off = hidden_states()
            if not all(before.values()) or after_on != {i: i != ident for i in showers} or not all(after_off.values()):
                problems.append(f"{ident}: spray visibility {before} -> {after_on} -> {after_off}")
            evidence["showerSprays"][ident] = {"mesh": mesh_path, "boundsZCm": bounds_z,
                                               "blend": str(material_blend), "collision": str(collision),
                                               "actorCollision": blocks, "castShadow": casts_shadow,
                                               "hidden": [before, after_on, after_off]}

        evidence["tapAudio"] = {}
        for row in TAPS:
            ident = row["id"]
            voice = act[ident].get_editor_property("WaterVoice")
            if not voice:
                problems.append(f"{ident}: missing tap audio component")
                continue
            source = voice.get_owner()
            sound = voice.get_editor_property("sound")
            expected = "SW_LundenShower" if row.get("shower") else "SW_LundenTap"
            if (("water-audio:" + ident) not in {str(tag) for tag in source.tags} or
                    math.dist(xyz(source.get_actor_location()), row["outlet"]["unreal"]) > 0.1 or
                    voice.get_editor_property("auto_activate") or not voice.get_editor_property("override_attenuation") or
                    not sound or sound.get_name() != expected or not sound.get_editor_property("looping")):
                problems.append(f"{ident}: incomplete spatial setup for {expected}")
            evidence["tapAudio"][ident] = {"sound": sound.get_name() if sound else None,
                                            "locationCm": xyz(source.get_actor_location())}
        splash_rows = {t["id"]: t for t in TAPS if t.get("splash")}
        evidence["tapVisuals"] = {}
        rings = {}
        for ident in splash_rows:
            found = u.GameplayStatics.get_all_actors_with_tag(game, "splash:" + ident)
            if len(found) != 1 or act[ident].get_editor_property("WaterSplash") != found[0]:
                problems.append(f"{ident}: missing or unassigned splash ring")
                continue
            rings[ident] = found[0]
        for ident, ring in rings.items():
            row = splash_rows[ident]
            water, = u.GameplayStatics.get_all_actors_with_tag(game, "water:" + ident)
            comp = ring.static_mesh_component
            landing = row["splashCentre"]["unreal"]
            at = xyz(ring.get_actor_location())
            material = comp.get_material(0)
            stream_material = water.static_mesh_component.get_material(0)
            collision = comp.get_collision_enabled()
            if (math.dist(at, landing) > 1 or ring.get_actor_enable_collision() or
                    collision != u.CollisionEnabled.NO_COLLISION or comp.get_editor_property("cast_shadow") or
                    not material or material.get_name() != "M_LundenTapSplash" or
                    material.get_blend_mode() != u.BlendMode.BLEND_TRANSLUCENT or
                    (not row["shower"] and (not stream_material or stream_material.get_name() != "M_LundenTapStream"
                     or stream_material.get_blend_mode() != u.BlendMode.BLEND_TRANSLUCENT))):
                problems.append(f"{ident}: splash location, collision, shadow or material failed at {at}")
            def showing():
                return ([i for i, actor in rings.items() if not actor.get_editor_property("hidden")],
                        not water.get_editor_property("hidden"))
            before = showing()
            act[ident].call_method("ToggleDoor")
            opened = showing()
            act[ident].call_method("ToggleDoor")
            closed = showing()
            if (before, opened, closed) != (([], False), ([ident], True), ([], False)):
                problems.append(f"{ident}: stream and ring visibility {before} -> {opened} -> {closed}")
            evidence["tapVisuals"][ident] = {"landingCm": at, "collision": str(collision),
                                             "streamMaterial": stream_material.get_name() if stream_material else None,
                                             "splashMaterial": material.get_name() if material else None,
                                             "visibility": (before, opened, closed)}

        lever_rows = {t["id"]: t for t in TAPS if t.get("lever")}
        evidence["tapLevers"] = {}
        if lever_rows:
            yield from seconds(.3)  # the earlier water sample closes before we measure its lever's rest pose
            rests = {}
            for ident, row in lever_rows.items():
                lever, = u.GameplayStatics.get_all_actors_with_tag(game, "tap-lever:" + ident)
                water, = u.GameplayStatics.get_all_actors_with_tag(game, "water:" + ident)
                at = xyz(lever.get_actor_location())
                if (math.dist(at, row["pick"]["unreal"]) > 1 or lever.get_actor_enable_collision() or
                        act[ident].get_editor_property("TapLever") != lever):
                    problems.append(f"{ident}: incorrect mixer pivot, collision or interactable reference")
                rests[ident] = (lever, water, at, lever.get_actor_rotation().quaternion(), count(act[ident]))
                act[ident].call_method("OpenDoor")
            yield from seconds(.09)
            mid = {i: quat_angle(rest, lever.get_actor_rotation().quaternion())
                   for i, (lever, _, _, rest, _) in rests.items()}
            yield from seconds(.3)
            for ident, row in lever_rows.items():
                lever, water, _, rest, _ = rests[ident]
                delta = u.Quat(*row["lever"]["openRotationDelta"])
                up = u.Vector(0, 0, 1)
                opened = lever.get_actor_rotation().quaternion()
                aim = delta.rotate_vector(rest.rotate_vector(up))
                error = math.dist(xyz(aim), xyz(opened.rotate_vector(up)))
                turned = quat_angle(rest, opened)
                expected_angle = quat_angle(u.Quat(0, 0, 0, 1), delta)
                if (water.get_editor_property("hidden") or error > .02 or abs(turned - expected_angle) > 1 or
                        not 0 < mid[ident] < turned):
                    problems.append(f"{ident}: intermediate {mid[ident]:.2f}, open {turned:.2f}, direction error {error:.4f}")
                evidence["tapLevers"][ident] = {"pivotCm": xyz(lever.get_actor_location()),
                                               "midAngleDeg": mid[ident], "openAngleDeg": turned}
                act[ident].call_method("CloseDoor")
            yield from seconds(.3)
            for ident, (lever, water, at, rest, before) in rests.items():
                returned = quat_angle(rest, lever.get_actor_rotation().quaternion())
                if (not water.get_editor_property("hidden") or returned > 1 or
                        math.dist(at, xyz(lever.get_actor_location())) > .1 or count(act[ident]) != before + 2):
                    problems.append(f"{ident}: mixer failed to return after exactly two changes")
                evidence["tapLevers"][ident]["returnErrorDeg"] = returned

        # Additional release checks for all six sources; canonical assertions above are unchanged.
        assert len(TAPS) == 6 and len(evidence['showerSprays']) == 2 and len(evidence['tapLevers']) == 4 and len(evidence['tapVisuals']) == 6
        evidence['sixSourceTransitions'] = {}
        for row in TAPS:
            ident = row['id']
            control, water, splash = act[ident], tagged('water:' + ident), tagged('splash:' + ident)
            voice = control.get_editor_property('WaterVoice')
            assert control.get_editor_property('Water') == water and control.get_editor_property('WaterSplash') == splash
            control.call_method('CloseDoor')
            yield from seconds(.3)
            count0 = count(control)
            before_events = len(listener.get_editor_property('Received'))
            states = []
            for method, opened, delta in ((None, False, 0), ('OpenDoor', True, 1), ('OpenDoor', True, 1), ('CloseDoor', False, 2)):
                if method:
                    control.call_method(method)
                    yield from seconds(.3)
                state = {'method': method or 'initialOff', 'waterHidden': water.get_editor_property('hidden'), 'splashHidden': splash.get_editor_property('hidden'), 'targetOpen': control.get_editor_property('TargetOpen'), 'changeDelta': count(control) - count0, 'audioIsPlaying': voice.is_playing(), 'audioVolumeMultiplier': voice.get_editor_property('volume_multiplier')}
                states.append(state)
                if state['waterHidden'] != (not opened) or state['splashHidden'] != (not opened) or state['targetOpen'] != opened or state['changeDelta'] != delta:
                    problems.append(f'{ident}: invalid {method} transition {state}')
            events = [state == 'true' for got_id, state in (str(r).rsplit('=', 1) for r in list(listener.get_editor_property('Received'))[before_events:]) if got_id == ident]
            evidence['sixSourceTransitions'][ident] = {'states': states, 'events': events}
            if events != [True, False]:
                problems.append(f'{ident}: events {events} expected [True, False]')
        evidence['passed'] = not problems
        OUT.write_text(json.dumps(evidence, indent=2) + '\n')
        if problems:
            raise RuntimeError('Release water probe failed: ' + str(problems))
        u.log('LUNDEN_RELEASE_WATER_OK 2 sprays, 4 levers, 6 streams/splashes/audio bindings, 6 exact transition and event paths')
    except Exception as error:
        evidence['exception'] = repr(error)
        OUT.write_text(json.dumps(evidence, indent=2) + '\n')
        raise
    finally:
        levels.editor_request_end_play()
        yield from save_isolation.restore_after_play(saved_slot, editor)
