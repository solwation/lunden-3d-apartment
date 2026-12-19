"""Add the L1007 curtain and blind poses and their stepless movement to its existing interaction map.

#2332 exported both end poses. #2529 moves one mesh per part through the web's sampled Blind.set / Curtain.set
boxes: every pose is an axis scale of an end pose, so a per-covering controller interpolates the part's location
and scale. A tap of E (or a call without a player) runs to the other end; holding E moves while it is held
(the web's #blind-panel holds W/S). The position is saved in the player's KitchenValues map under
l1007.window-covering.<web id>, the web's lunden.blinds key, and restored at BeginPlay. Curtains play the
web's runner rattle (sfx.slide, wardrobe) every runnerSeconds while they move; blinds are silent as on the web.
"""
import hashlib
import math
from pathlib import Path
import random
import struct
import wave

import unreal as u
import build_stats
import player_parts as pp
import room_audio

ZONE = "/Game/Lunden/Generated/l1007-window-coverings/Level_l1007-window-coverings"
LISTENER = "/Game/Lunden/Interaction/BP_LundenInteractionListener"
CONTROLLER = "/Game/Lunden/Generated/Interaction/BP_LundenWindowCoveringListener"
DOOR = "/Game/Lunden/Blueprints/PilotDoors/BP_LundenSwingDoor"
EVENT = "OnInteractableChanged"
TARGET = "lunden:window-covering"
LISTENS = TARGET + "-listener"
DRAWN = TARGET + ":drawn"
PICK = TARGET + ":use"
ALTERNATE = TARGET + ":alternate-of:"
MOTION = TARGET + ":motion"
SAVE_PREFIX = "l1007.window-covering."  # + the web id, as src/blinds.js keys lunden.blinds
TAP_SECONDS = 0.3  # assumption: a press released sooner runs to the other end
REPEAT_SECONDS = 0.1  # assumption: change events this close together come from one held press
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
SAVE_MAP = "KitchenValues"  # additive real map in the player save, shared with coffee and watering (no migration)
MAP = "/Script/Engine.BlueprintMapLibrary:"
AUDIO = "/Game/Lunden/Generated/Interaction/CoveringAudio"
RUNNER = AUDIO + "/SW_LundenCurtainRunner"
STORAGE_ATTENUATION = "/Game/Lunden/Generated/Interaction/StorageAudio/ATT_LundenStorage"
EFFECTS = "/Game/Lunden/Audio/SC_LundenEffects"
SAMPLE_RATE = 48000
FUNCTIONS = ("CountStat", "CountMovement", "Place", "SetPosition", "UseHeld", "SavePosition", "Restore", "RunnerTick", "Stop", "Advance")


def tags(actor):
    return {str(t) for t in actor.tags}


def signature():
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def runner_samples(duration=0.4):
    """src/audio.js slide(pos, { dur: 0.4, wardrobe: true }), as storage_audio.py bakes the drawer's slide."""
    samples = [0.0] * round(SAMPLE_RATE * (duration + 0.06))
    rng = random.Random(2529)

    def envelope(t, length, gain, attack):
        if t < attack:
            return gain * t / attack
        return gain * (0.0001 / gain) ** ((t - attack) / (length - attack))

    def noise(start, length, frequency, gain, *, attack=0.005, high_pass=False, quality=1.0, end_hz=None):
        x1 = x2 = y1 = y2 = 0.0
        offset = round(SAMPLE_RATE * start)
        for index in range(round(SAMPLE_RATE * length)):
            t = index / SAMPLE_RATE
            hz = frequency if end_hz is None else frequency + (end_hz - frequency) * t / length
            angle = math.tau * hz / SAMPLE_RATE
            cosine, alpha = math.cos(angle), math.sin(angle) / (2 * quality)
            if high_pass:
                b0 = b2 = (1 + cosine) / 2
                b1 = -2 * b0
            else:
                b0, b1, b2 = alpha, 0, -alpha
            source = rng.uniform(-1, 1)
            filtered = (b0 * source + b1 * x1 + b2 * x2 + 2 * cosine * y1 - (1 - alpha) * y2) / (1 + alpha)
            x2, x1, y2, y1 = x1, source, y1, filtered
            samples[offset + index] += filtered * envelope(t, length, gain, attack)

    def tone(start, length, from_hz, to_hz, gain):
        phase, offset = 0.0, round(SAMPLE_RATE * start)
        for index in range(round(SAMPLE_RATE * length)):
            t = index / SAMPLE_RATE
            samples[offset + index] += math.sin(phase) * envelope(t, length, gain, 0.005)
            phase += math.tau * from_hz * (to_hz / from_hz) ** (t / length) / SAMPLE_RATE

    noise(0, duration, 1500, 0.18, attack=0.08, quality=0.9, end_hz=1100)
    noise(duration - 0.03, 0.06, 1800, 0.25, high_pass=True)
    tone(duration - 0.03, 0.08, 260, 90, 0.25)
    return [round(32767 * max(-1.0, min(1.0, v))) for v in samples]


def runner_sound():
    assets = pp.ASSETS
    spec = signature()
    sound = assets.load_asset(RUNNER) if assets.does_asset_exist(RUNNER) else None
    if sound and assets.get_metadata_tag(sound, "Lunden.SpecHash") == spec:
        return sound
    effects, attenuation = assets.load_asset(EFFECTS), assets.load_asset(STORAGE_ATTENUATION)
    if not effects or not attenuation:
        raise RuntimeError("Build the interaction level (storage audio) before the window coverings")
    project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
    staging = project / "Saved" / "LundenCoveringAudio"
    staging.mkdir(parents=True, exist_ok=True)
    path = staging / "SW_LundenCurtainRunner.wav"
    samples = runner_samples()
    with wave.open(str(path), "wb") as output:
        output.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        output.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    task = u.AssetImportTask()
    for key, value in {"filename": str(path), "destination_path": AUDIO, "destination_name": "SW_LundenCurtainRunner",
                       "automated": True, "replace_existing": True}.items():
        task.set_editor_property(key, value)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = assets.load_asset(RUNNER)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError("Could not import " + str(path))
    sound.set_editor_property("looping", False)
    sound.set_editor_property("sound_class_object", effects)
    sound.set_editor_property("attenuation_settings", attenuation)
    assets.set_metadata_tag(sound, "Lunden.SpecHash", spec)
    if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + RUNNER)
    return sound


def controller():
    """One actor per covering: OnInteractableChanged starts a run, Tick moves it, BeginPlay restores the save."""
    spec = signature()
    assets, bp_lib = pp.ASSETS, pp.BP
    door = assets.load_blueprint_class(DOOR)
    if not door:
        raise RuntimeError("Build the regular interactable before the window coverings")
    if assets.does_asset_exist(CONTROLLER):
        bp = assets.load_asset(CONTROLLER)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == spec:
            return bp.generated_class()
        pp.events(bp)
        for name in (EVENT, *reversed(FUNCTIONS)):
            if bp_lib.find_graph(bp, name):
                bp_lib.remove_function_graph(bp, name)
    else:
        listener = assets.load_blueprint_class(LISTENER)
        if not listener:
            raise RuntimeError("Build the regular interaction listener before the window coverings")
        bp = bp_lib.create_blueprint_asset_with_parent(CONTROLLER, listener)
    obj = bp_lib.get_object_reference_type
    config = {"Covering": obj(door), "Followers": pp.array(obj(u.Actor.static_class())),
              "Locations": pp.array(pp.VEC), "Scales": pp.array(pp.VEC), "Covers": pp.array(pp.REAL),
              "SoundAt": pp.array(pp.VEC), "Samples": pp.INT, "Rate": pp.REAL, "Initial": pp.REAL,
              "SaveKey": pp.STRING, "Runner": obj(u.SoundBase.static_class()), "RunnerSeconds": pp.REAL}
    state = {"T": pp.REAL, "Cover": pp.REAL, "Dir": pp.REAL, "Moving": pp.BOOL, "FullRun": pp.BOOL,
             "Pressed": pp.REAL, "SoundTimer": pp.REAL, "SoundLocation": pp.VEC, "Sounds": pp.INT,
             "Restored": pp.BOOL, "Latched": pp.BOOL, "Repeats": pp.INT, "LastEvent": pp.REAL, "CountedMovement": pp.BOOL}
    pp.variables(bp, {**config, **state})
    for name in config:
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    me = bp.generated_class().get_path_name() + ":"

    build_stats.count_function(bp)
    # src/blinds.js: the first actual movement of this interaction, excluding pose changes and repeat events.
    g, pins = pp.function(bp, "CountMovement", [("Previous", pp.REAL)])
    g.branch(g.op("Not_PreBool", A=g.get("CountedMovement")))
    g.branch(g.op("NotEqual_DoubleDouble", A=pins["Previous"], B=g.get("T")))
    g.set("CountedMovement", True)
    curtain = g.pure("KismetStringLibrary:StartsWith", SourceString=g.get("SaveKey"), InPrefix=SAVE_PREFIX + "curtain")
    g.run(me + "CountStat", Key=g.op("SelectString", A="curtains", B="blinds", bPickA=curtain), Amount=1)

    # Place(Position): the sampled boxes, linear between neighbouring samples
    g, pins = pp.function(bp, "Place", [("Position", pp.REAL)])
    g.set("T", g.op("FClamp", Value=pins["Position"], Min=0, Max=1))
    last = g.op("Subtract_IntInt", A=g.get("Samples"), B=1)
    s = g.op("Multiply_DoubleDouble", A=g.get("T"), B=g.op("Conv_IntToDouble", InInt=last))
    i = g.op("Min", A=g.op("FFloor", A=s), B=g.op("Subtract_IntInt", A=last, B=1))
    f = g.op("Subtract_DoubleDouble", A=s, B=g.op("Conv_IntToDouble", InInt=i))
    g.set("Cover", g.op("Lerp", A=g.item(g.get("Covers"), i), B=g.item(g.get("Covers"), g.op("Add_IntInt", A=i, B=1)), Alpha=f))
    g.set("SoundLocation", g.op("VLerp", A=g.item(g.get("SoundAt"), i),
                                B=g.item(g.get("SoundAt"), g.op("Add_IntInt", A=i, B=1)), Alpha=f))
    follower, j, _ = g.loop(g.get("Followers"))
    base = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=j, B=g.get("Samples")), B=i)
    after = g.op("Add_IntInt", A=base, B=1)

    def lerp(name):
        return g.op("VLerp", A=g.item(g.get(name), base), B=g.item(g.get(name), after), Alpha=f)
    g.run("Actor:K2_SetActorLocation", target=follower, NewLocation=lerp("Locations"), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorScale3D", target=follower, NewScale3D=lerp("Scales"))

    # SetPosition(Position): place without a run; the next E moves towards the far end
    g, pins = pp.function(bp, "SetPosition", [("Position", pp.REAL)])
    g.run(me + "Place", Position=pins["Position"])
    g.set("TargetOpen", g.op("Greater_DoubleDouble", A=g.get("T"), B=0.5), owner=door.get_path_name(), target=g.get("Covering"))

    # UseHeld: the controller's use keys (E, left mouse, the pad's X), as power_control.py
    g, _ = pp.function(bp, "UseHeld", outputs=[("Held", pp.BOOL)], pure=True)
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    keys = [g.pure("PlayerController:IsInputKeyDown", target=player, Key=k)
            for k in ("E", "LeftMouseButton", "Gamepad_FaceButton_Left")]
    g.ret(Held=g.op("BooleanOR", A=g.op("BooleanOR", A=keys[0], B=keys[1]), B=keys[2]))

    g, _ = pp.function(bp, "SavePosition")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.run(MAP + "Map_Add", TargetMap=g.get(SAVE_MAP, SAVE, saved), Key=g.get("SaveKey"), Value=g.get("T"))
    g.run(LIBRARY + ":WriteSave", Save=saved)

    g, _ = pp.function(bp, "Restore")
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get(SAVE_MAP, SAVE, saved), Key=g.get("SaveKey"))
    position = g.op("SelectFloat", A=pp.out(found, "Value"), B=g.get("Initial"), bPickA=pp.out(found, "ReturnValue"))
    g.run(me + "SetPosition", Position=position)
    g.set("Restored", True)

    # RunnerTick(Delta): Curtain.step, one rattle at once and then every RunnerSeconds while it moves
    g, pins = pp.function(bp, "RunnerTick", [("Delta", pp.REAL)])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Runner")))
    g.set("SoundTimer", g.op("Subtract_DoubleDouble", A=g.get("SoundTimer"), B=pins["Delta"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("SoundTimer"), B=0))
    g.set("SoundTimer", g.get("RunnerSeconds"))
    g.set("Sounds", g.op("Add_IntInt", A=g.get("Sounds"), B=1))
    g.run(room_audio.PLAY, Sound=g.get("Runner"), Location=g.get("SoundLocation"))

    g, _ = pp.function(bp, "Stop")
    g.set("Moving", False)
    g.set("FullRun", False)
    g.run(me + "SavePosition")
    g.branch(g.op("Not_PreBool", A=g.get("Latched")))  # keep ticking until the held key is let go
    g.run("Actor:SetActorTickEnabled", bEnabled=False)

    # Advance(Delta): Blinds.update's held movement at Rate per second
    g, pins = pp.function(bp, "Advance", [("Delta", pp.REAL)])
    build_stats.local(g, "Previous", pp.REAL)
    held = g.pure(me + "UseHeld", result="Held")
    g.set("Latched", g.op("BooleanAND", A=g.get("Latched"), B=held))
    idle = g.branch(g.get("Moving"))
    still = g.fork(idle, 900)
    still.branch(still.op("Not_PreBool", A=still.get("Latched")))
    still.run("Actor:SetActorTickEnabled", bEnabled=False)
    elapsed = g.op("Subtract_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("Pressed"))
    # up to the previous frame: one long frame right after a tap is not a hold (it stopped the run before it began, #2850)
    before = g.op("Subtract_DoubleDouble", A=elapsed, B=pins["Delta"])
    tapped = g.op("BooleanAND", A=g.op("Not_PreBool", A=held), B=g.op("Less_DoubleDouble", A=before, B=TAP_SECONDS))
    g.set("FullRun", g.op("BooleanOR", A=g.get("FullRun"), B=tapped))
    released = g.branch(g.op("BooleanOR", A=g.get("FullRun"), B=held))
    step = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.get("Dir"), B=g.get("Rate")), B=pins["Delta"])
    build_stats.lset(g, "Previous", g.get("T"))
    g.run(me + "Place", Position=g.op("Add_DoubleDouble", A=build_stats.lget(g, "Previous"), B=step))
    g.run(me + "CountMovement", Previous=build_stats.lget(g, "Previous"))
    g.run(me + "RunnerTick", Delta=pins["Delta"])
    up = g.op("BooleanAND", A=g.op("Greater_DoubleDouble", A=g.get("Dir"), B=0),
              B=g.op("GreaterEqual_DoubleDouble", A=g.get("T"), B=1))
    down = g.op("BooleanAND", A=g.op("Less_DoubleDouble", A=g.get("Dir"), B=0),
                B=g.op("LessEqual_DoubleDouble", A=g.get("T"), B=0))
    g.branch(g.op("BooleanOR", A=up, B=down))
    g.run(me + "Stop")
    g.fork(released, 700).run(me + "Stop")

    # OnInteractableChanged: a change of this covering's state starts a run towards that end
    editor = pp.GRAPH.get_graph_editor(bp_lib.add_function_override(bp, EVENT))
    entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
    g = pp.Graph(editor, pp.out(entry, "then"), bp)
    g.branch(g.op("EqualEqual_ObjectObject", A=pp.out(entry, "Source"), B=g.get("Covering")))
    # The use key repeats while it is held. A repeat keeps the run and puts the toggled state back.
    # The production use fires every frame while it is held and once more on release: an event while the
    # latch holds, or within REPEAT_SECONDS of the previous one, is the same press.
    held = g.pure(me + "UseHeld", result="Held")
    now = g.pure("GameplayStatics:GetTimeSeconds")
    recent = g.op("Less_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("LastEvent")), B=REPEAT_SECONDS)
    repeat = g.branch(g.op("Not_PreBool", A=g.op("BooleanOR", A=g.op("BooleanAND", A=g.get("Latched"), B=held), B=recent)))
    again = g.fork(repeat, 700)
    again.set("LastEvent", again.pure("GameplayStatics:GetTimeSeconds"))
    again.set("Repeats", again.op("Add_IntInt", A=again.get("Repeats"), B=1))
    again.set("TargetOpen", again.op("Greater_DoubleDouble", A=again.get("Dir"), B=0),
              owner=door.get_path_name(), target=again.get("Covering"))
    g.set("LastEvent", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("Latched", held)
    g.set("Dir", g.op("SelectFloat", A=1, B=-1, bPickA=pp.out(entry, "IsOpen")))
    g.set("Moving", True)
    g.set("FullRun", False)
    g.set("Pressed", g.pure("GameplayStatics:GetTimeSeconds"))
    g.set("SoundTimer", 0)
    g.set("CountedMovement", False)
    g.run("Actor:SetActorTickEnabled", bEnabled=True)

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickEnabled", bEnabled=False)
    g.run(me + "Restore")
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(me + "Advance", Delta=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", spec)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + CONTROLLER)
    return bp.generated_class()


def alternate_meshes(rows):
    if not rows:
        return {}
    if not u.EditorLoadingAndSavingUtils.load_map(ZONE):
        raise RuntimeError("Import the generated window covering pose zone first")
    edits = u.get_editor_subsystem(u.EditorActorSubsystem)
    imported = {str(a.tags[0]): a for a in edits.get_all_level_actors() if isinstance(a, u.StaticMeshActor) and a.tags}
    alternates = {}
    for row in rows:
        for part in row["parts"]:
            source = imported[part["alternate"]]
            comp = source.static_mesh_component
            alternates[part["alternate"]] = (comp.static_mesh, source.get_actor_transform(),
                                              comp.get_editor_property("cast_shadow"))
    return alternates


def attach(child, parent):
    rule = u.AttachmentRule.KEEP_WORLD
    child.attach_to_actor(parent, "", rule, rule, rule, False)
    if child.get_attach_parent_actor() != parent:
        raise RuntimeError("Could not attach " + child.get_name() + " to " + parent.get_name())


def pick_box(edits, actor, part, bounds, drawn, active):
    pick = edits.spawn_actor_from_class(u.TriggerBox, u.Vector(*bounds["centre"]))
    pick.set_actor_label(part + " use")
    pick.tags = [u.Name("window-covering-use:" + part), u.Name(PICK)] + ([u.Name(DRAWN)] if drawn else [])
    box = pick.get_component_by_class(u.BoxComponent)
    box.set_mobility(u.ComponentMobility.MOVABLE)
    # A nearly flat sheet must have depth to be picked.
    box.set_box_extent(u.Vector(*(max(0.5, v) for v in bounds["half"])))
    box.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    box.set_editor_property("generate_overlap_events", False)
    response = u.CollisionResponseType
    box.set_collision_response_to_all_channels(response.ECR_IGNORE)
    box.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, response.ECR_BLOCK)
    pick.set_actor_hidden_in_game(True)
    pick.set_actor_enable_collision(active)
    attach(pick, actor)


def match_raster_path(original, alternate):
    source = original.static_mesh_component
    target = alternate.static_mesh_component
    # The companion GLB uses an opaque placeholder. After the real L1007 material
    # is assigned, keep the original's raster path for translucent or tagged meshes.
    raster = (source.get_editor_property("disallow_nanite")
              or not source.static_mesh.get_editor_property("nanite_settings").enabled)
    if target.get_editor_property("disallow_nanite") == raster:
        return False
    target.set_editor_property("disallow_nanite", raster)
    return True


def build(rows, edits, by_id, alternates, controller_class):
    """Return the extra printed panels for the original material controller and whether the map changed."""
    if not rows:
        return {}, False
    existing = {str(a.tags[0]): a for a in by_id.values() if TARGET in tags(a)}
    expected = {"interact:" + row["id"] for row in rows}
    if existing:
        if existing.keys() != expected:
            raise RuntimeError("Rebuild the base interaction level after changing the source coverage")
        mixed = {part["original"]: by_id[part["alternate"]] for row in rows for part in row["parts"]}
        updated = [match_raster_path(by_id[ident], alternate) for ident, alternate in mixed.items()]
        return mixed, motion(rows, edits, alternates, controller_class) or any(updated)
    door = pp.ASSETS.load_blueprint_class(DOOR)
    mixed = {}
    for row in rows:
        centre = u.Vector(*row["parts"][0]["rest"]["centre"])
        actor = edits.spawn_actor_from_class(door, centre)
        actor.set_actor_label(row["id"] + " interact")
        actor.tags = [u.Name("interact:" + row["id"]), u.Name(TARGET), u.Name("kind:" + row["kind"])]
        actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        for name, value in {"Id": row["id"], "Kind": 3, "TargetOpen": row["drawn"], "Seconds": 0,
                            "ClosedLocation": centre, "OpenLocation": centre,
                            "ClosedRotation": u.Rotator(), "OpenRotation": u.Rotator()}.items():
            actor.set_editor_property(name, value)
        for part in row["parts"]:
            original = by_id[part["original"]]
            mesh, transform, shadow = alternates[part["alternate"]]
            variant = edits.spawn_actor_from_class(u.StaticMeshActor, transform.translation, transform.rotation.rotator())
            variant.set_actor_scale3d(transform.scale3d)
            variant.set_actor_label(part["alternate"])
            variant.tags = [u.Name(part["alternate"]), u.Name(ALTERNATE + part["original"])]
            comp = variant.static_mesh_component
            match_raster_path(original, variant)
            comp.set_static_mesh(mesh)
            comp.set_editor_property("cast_shadow", shadow)
            for index, material in enumerate(original.static_mesh_component.get_materials()):
                comp.set_material(index, material)
            mixed[part["original"]] = variant
            for panel, pose, initial, drawn in ((original, "rest", True, row["drawn"]),
                                                 (variant, "change", False, not row["drawn"])):
                comp = panel.static_mesh_component
                comp.set_mobility(u.ComponentMobility.MOVABLE)
                panel.set_actor_hidden_in_game(not initial)
                panel.set_actor_enable_collision(False)
                if drawn:
                    panel.tags = list(panel.tags) + [u.Name(DRAWN)]
                attach(panel, actor)
                pick_box(edits, actor, str(panel.tags[0]), part.get(pose + "Pick", part[pose]), drawn, initial)
    motion(rows, edits, alternates, controller_class)
    u.log(f"LUNDEN_WINDOW_COVERINGS_OK {len(rows)} controls, {len(mixed)} alternate meshes")
    return mixed, True


def reference(part):
    """The end pose whose mesh moves: the rest pose, unless it is a folded pack (a blind's fabric at 0)."""
    return "change" if part["change"]["half"][2] > 4 * part["rest"]["half"][2] else "rest"


def axis_frame(rotator):
    m = u.MathLibrary
    return [[v.x, v.y, v.z] for v in (m.get_forward_vector(rotator), m.get_right_vector(rotator), m.get_up_vector(rotator))]


def follow(location, rotator, scale, ref, boxes):
    """World locations and scales that carry a follower from box `ref` to each box (scale about the box)."""
    axes = axis_frame(rotator)
    locations, scales = [], []
    for box in boxes:
        k = []
        for a in range(3):
            if ref["half"][a] > 1e-3:
                k.append(box["half"][a] / ref["half"][a])
            elif abs(box["half"][a] - ref["half"][a]) > 0.05:
                raise RuntimeError("A flat reference pose cannot grow along an axis")
            else:
                k.append(1.0)
        for j in range(3):
            for i in range(j + 1, 3):
                if abs(sum(axes[j][a] * axes[i][a] * k[a] for a in range(3))) > 1e-4 * max(k):
                    raise RuntimeError("A covering part is rotated off the world axes it scales along")
        scales.append(u.Vector(*(scale[j] * sum(axes[j][a] ** 2 * k[a] for a in range(3)) for j in range(3))))
        locations.append(u.Vector(*(box["centre"][a] + k[a] * (location[a] - ref["centre"][a]) for a in range(3))))
    return locations, scales


def xyz(v):
    return [v.x, v.y, v.z]


def motion(rows, edits, alternates, controller_class):
    """Show one mesh and pick per part and give each covering its stepless controller. Returns whether it changed."""
    actors = list(edits.get_all_level_actors())
    by_id = {str(a.tags[0]): a for a in actors if a.tags}
    changed = False
    old = by_id.pop(LISTENS, None)  # #2332's single end-pose listener
    if old:
        if not edits.destroy_actor(old):
            raise RuntimeError("Could not remove the end-pose window covering listener")
        changed = True
    existing = {str(a.tags[1]): a for a in actors if len(a.tags) == 2 and str(a.tags[0]) == MOTION}
    runner = runner_sound()
    for row in rows:
        samples = row["motion"]["samples"]
        last = len(samples) - 1
        initial = 1.0 if row["drawn"] else 0.0
        start = last if row["drawn"] else 0
        followers, locations, scales = [], [], []
        for index, part in enumerate(row["parts"]):
            ref = reference(part)
            key = "original" if ref == "rest" else "alternate"
            ref_box = samples[start if ref == "rest" else last - start]["parts"][index]
            boxes = [sample["parts"][index] for sample in samples]
            mesh = by_id[part[key]]
            if ref == "rest":
                base = mesh.get_actor_transform()
            else:
                base = alternates[part["alternate"]][1]
            pick_bounds = part.get(ref + "Pick", part[ref])
            for actor, location, rotator, scale in (
                    (mesh, base.translation, base.rotation.rotator(), base.scale3d),
                    (by_id["window-covering-use:" + part[key]], u.Vector(*pick_bounds["centre"]), u.Rotator(), u.Vector(1, 1, 1))):
                at, size = follow(xyz(location), rotator, xyz(scale), ref_box, boxes)
                followers.append(actor)
                locations += at
                scales += size
                if math.dist(xyz(actor.get_actor_location()), xyz(at[start])) > 1e-3 or \
                        math.dist(xyz(actor.get_actor_scale3d()), xyz(size[start])) > 1e-6:
                    actor.set_actor_location(at[start], False, True)
                    actor.set_actor_scale3d(size[start])
                    changed = True
            for other, active in ((part["original"], ref == "rest"), (part["alternate"], ref != "rest")):
                panel, pick = by_id[other], by_id["window-covering-use:" + other]
                if panel.get_editor_property("hidden") == active or pick.get_actor_enable_collision() != active:
                    panel.set_actor_hidden_in_game(not active)
                    pick.set_actor_enable_collision(active)
                    changed = True
        actor = existing.pop(row["id"], None)
        if not actor:
            actor = edits.spawn_actor_from_class(controller_class, u.Vector(*row["parts"][0]["rest"]["centre"]))
            actor.set_actor_label(row["id"] + " motion")
            actor.tags = [u.Name(MOTION), u.Name(row["id"])]
            changed = True
        curtain = row["kind"] == "curtain"
        values = {"Covering": by_id["interact:" + row["id"]], "Followers": followers, "Locations": locations,
                  "Scales": scales, "Covers": [float(v["cover"]) for v in samples],
                  "SoundAt": [u.Vector(*(v["sound"] if curtain else v["parts"][0]["centre"])) for v in samples],
                  "Samples": len(samples), "Rate": float(row["motion"]["rate"]), "Initial": initial,
                  "SaveKey": SAVE_PREFIX + row["webId"], "Runner": runner if curtain else None,
                  "RunnerSeconds": float(row.get("runnerSeconds", 0.42))}
        for name, value in values.items():
            actual = actor.get_editor_property(name)
            if (list(actual) if isinstance(value, list) else actual) != value:
                actor.set_editor_property(name, value)
                changed = True
    for actor in existing.values():
        if not edits.destroy_actor(actor):
            raise RuntimeError("Could not remove a retired window covering controller")
        changed = True
    u.log(f"LUNDEN_WINDOW_COVERINGS_MOTION {len(rows)} controllers, changed={changed}")
    return changed
