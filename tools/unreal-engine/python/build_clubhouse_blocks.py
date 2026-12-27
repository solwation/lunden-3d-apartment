"""Install the playable Lime monitor next to the stock clubhouse (#2353)."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bestiary_store
import clubhouse_blocks_rules as rules
import clubhouse_blocks_screen as screen
import build_stats
import lime_catalogue
import lime_clips
import lime_lights
import lime_meteors
import lime_screens
import lime_shared
import lime_youtube
import pad_input
import player_parts as pp
from build_clubhouse import LEVEL, PROJECT, rgb_linear, solid
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, qmul, visibility_pick, yaw
from build_network_peers import string_eq

FOLDER = "/Game/Lunden/Generated/ClubhouseBlocks"
ACTOR = FOLDER + "/BP_LundenLime"
SAVE = FOLDER + "/SG_LundenKlossar"
MATERIAL = FOLDER + "/M_LundenClubScreen"  # #2693: with the readable Glow gain (clubhouse_blocks_screen.GLOW)
FLAG = "Lunden.ClubhouseBlocks"
TAG = "clubhouse-blocks:2353"
PORTAL = "lime-blocks-local"  # #2693: the other stations' are "<station>-blocks-local"
USE_INTERVAL_SECONDS = .18
PC = "/Script/Engine.PlayerController"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
# #2818: each control also has its pad key (pad_input.PAD): A plays and drops, the left stick moves and turns
# #2691: then the shared computer's start page, Klossar and power off (lime_shared.KEYS) on 1 / 2 / 0 and the D-pad
CONTROLS = tuple(keys + (pad_input.PAD[keys[0]],)
                 for keys in (("SpaceBar",), ("Down", "S"), ("Up", "W"), ("Left", "A"), ("Right", "D"))) + (
    ("One", "Gamepad_DPad_Left"), ("Two", "Gamepad_DPad_Right"), ("Zero", "Gamepad_DPad_Up"),
    ("Three", "Gamepad_DPad_Down"),  # #2694: Meteoriter (lime_catalogue)
    ("Four", lime_youtube.PAD_KEY))  # #3221: YouTube (lime_youtube)
REPEATS = (False, True, False, True, True, False, False, False, False, False)
ARCADE = FOLDER + "/SG_LundenArcade"  # #2694: the profile's finished rounds per top list (lime_catalogue)
CATALOGUE = PROJECT.parents[1] / "tools/unreal-engine/game-catalogue.json"
CLIPS = PROJECT.parents[1] / "tools/unreal-engine/laptop-clips"  # #3221: the laptop's baked Klipp feed (lime_clips)


def objects(cls):
    return BP.get_object_reference_type(cls)


def blueprint(path, parent):
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    made = BP.create_blueprint_asset_with_parent(path, parent)
    if not made:
        raise RuntimeError(f"Could not create {path}")
    return made


def save(bp):
    pp.compiled(bp)
    persist(bp)


def persist(bp):
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + bp.get_path_name())


def record_graphs(bp, save_class):
    game = "GameplayStatics:"
    kind = save_class.get_path_name()

    def slot(g, profile):
        return g.pure("KismetStringLibrary:Concat_StrStr", A="LundenKlossar-", B=profile)

    g, _ = pp.function(bp, "ReadBest")
    g.set("BestScore", 0)
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    ident = slot(g, profile)
    g.branch(g.pure(game + "DoesSaveGameExist", SlotName=ident, UserIndex=0))
    loaded = g.pure(game + "LoadGameFromSlot", SlotName=ident, UserIndex=0)
    record = g.cast(loaded, ("CastToSaveGame",), u.SaveGame.static_class(), save_class)
    g.set("BestScore", g.get("BestScore", kind, record))

    g, _ = pp.function(bp, "UpdateBest")
    g.branch(rules.arithmetic(g, "Greater", g.get("Score"), g.get("BestScore")))
    g.set("BestScore", g.get("Score"))
    profile, valid = bestiary_store.active_profile(g)
    g.branch(valid)
    made = g.pure(game + "CreateSaveGameObject", SaveGameClass=kind)
    record = g.cast(made, ("CastToSaveGame",), u.SaveGame.static_class(), save_class)
    g.set("BestScore", g.get("BestScore"), kind, record)
    g.run(game + "SaveGameToSlot", SaveGameObject=record, SlotName=slot(g, profile), UserIndex=0)


def session_graphs(bp, method):
    g, _ = pp.function(bp, "EndSession")
    g.branch(g.get("Session"))
    g.run(method + "UpdateBest")
    g.run(method + "SubmitRunning")  # #2694: a running round is kept (ComputerHub.arcadeEnd)
    g.set("Session", False)
    g.set("Running", False)
    g.set("Piece", -1)
    g.run(method + "DrawMonitor")
    user = g.get("Player")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=user))
    movement = g.get("MoveComponent")
    restore = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=movement)), 900)
    restore.run("Controller:SetIgnoreMoveInput", user, bNewMoveInput=False)
    restore.ret()
    g.set("JumpZVelocity", g.get("SavedJump"), "/Script/Engine.CharacterMovementComponent", movement)
    g.run("Controller:SetIgnoreMoveInput", user, bNewMoveInput=False)

    g, _ = pp.function(bp, "BeginSession")
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=player))
    pawn = g.pure("Controller:K2_GetPawn", player)
    char = g.cast(pawn, ("CastToCharacter",), u.Character.static_class())
    movement = g.get("CharacterMovement", "/Script/Engine.Character", char)
    g.branch(g.pure("NavMovementComponent:IsMovingOnGround", movement))
    g.run(method + "ReadBest")
    g.run(method + "ReadRounds")  # #2694
    g.run(method + "AskTops")  # #2695: the shared lists (lime_screens)
    g.set("Player", player)
    g.set("MoveComponent", movement)
    g.set("SavedJump", g.get("JumpZVelocity", "/Script/Engine.CharacterMovementComponent", movement))
    g.run("MovementComponent:StopMovementImmediately", movement)
    g.run("Controller:SetIgnoreMoveInput", player, bNewMoveInput=True)
    g.set("JumpZVelocity", 0, "/Script/Engine.CharacterMovementComponent", movement)
    g.run(method + "ReadControls", DeltaSeconds=0)
    g.set("Session", True)
    g.run(method + "DrawMonitor")


def write_control(g, field, index, value):
    g.run(rules.ARR + "Array_Set", TargetArray=g.get(field), Index=index, Item=value, bSizeToFit=True)


def input_graphs(bp, method):
    g, p = pp.function(bp, "ControlPulse", [("Index", pp.INT), ("DownNow", pp.BOOL),
                                         ("Repeats", pp.BOOL), ("DeltaSeconds", pp.REAL)], [("Pulse", pp.BOOL)])
    index = p["Index"]
    released = g.fork(g.branch(p["DownNow"]), 800)
    write_control(released, "HeldControls", index, False)
    released.ret(Pulse=False)

    held = g.item(g.get("HeldControls"), index)
    repeated = g.fork(g.branch(g.op("Not_PreBool", A=held)), 1600)
    write_control(g, "HeldControls", index, True)
    write_control(g, "NextRepeat", index, .32)
    g.ret(Pulse=True)
    repeated.fork(repeated.branch(p["Repeats"]), 2400).ret(Pulse=False)
    remaining = repeated.op("Subtract_DoubleDouble", A=repeated.item(repeated.get("NextRepeat"), index), B=p["DeltaSeconds"])
    write_control(repeated, "NextRepeat", index, remaining)
    due = repeated.op("LessEqual_DoubleDouble", A=repeated.item(repeated.get("NextRepeat"), index), B=0)
    repeated.fork(repeated.branch(due), 3000).ret(Pulse=False)
    write_control(repeated, "NextRepeat", index, .075)
    repeated.ret(Pulse=True)

    pulse_fields = [(f"Button{i}", pp.BOOL) for i in range(len(CONTROLS))]
    g, p = pp.function(bp, "ReadControls", [("DeltaSeconds", pp.REAL)], pulse_fields)
    player = g.get("Player")
    invalid = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=player)), 850)
    invalid.ret(**{name: False for name, _ in pulse_fields})
    pulses = {}
    for i, keys in enumerate(CONTROLS):
        primary = g.pure(PC + ":IsInputKeyDown", player, Key=keys[0])
        for other in keys[1:]:
            alternate = g.pure(PC + ":IsInputKeyDown", player, Key=other)
            primary = g.op("BooleanOR", A=primary, B=alternate)
        pulses[f"Button{i}"] = g.pure(method + "ControlPulse", result="Pulse", Index=i, DownNow=primary,
                                      Repeats=REPEATS[i], DeltaSeconds=p["DeltaSeconds"])
    g.ret(**pulses)

    g, p = pp.function(bp, "PlayInput", [("DeltaSeconds", pp.REAL)])
    values = g.node_of(method + "ReadControls", DeltaSeconds=p["DeltaSeconds"])
    # #2691: the shared computer's app and power keys ask the room (lime_shared)
    for i, (action, args) in ((5, ("ChooseApp", {"App": "menu"})), (6, ("PickApp", {"App": "blocks"})), (7, ("PowerOff", {})),
                              (8, ("PickApp", {"App": "meteors"})),  # #2694: 2 / 3 choose the game, also off the room
                              (9, ("PickTube", {}))):  # #3221: 4 YouTube (lime_youtube)
        side = lime_shared._side(g)
        side.branch(pp.out(values, f"Button{i}"))
        side.run(method + action, **args)
    # #2694: Meteoriter has its own keys (lime_catalogue.MeteorsInput)
    klossar = g.branch(string_eq(g, g.pure(method + "ActiveApp", result="App"), "meteors"))
    g.run(method + "MeteorsInput", Start=pp.out(values, "Button0"))
    g.ret()
    g = g.fork(klossar, 900)
    default = g.branch(g.get("Running"))
    standby = g.fork(default, 1200)
    standby.branch(pp.out(values, "Button0"))
    # (on the shared computer a round starts only while it runs Klossar)
    standby.branch(standby.op("Not_PreBool", A=standby.op("BooleanAND", A=standby.get("Shared"),
                   B=standby.pure("KismetStringLibrary:NotEqual_StrStr", A=standby.get("RoomApp"), B="blocks"))))
    standby.run(method + "StartRound")
    standby.run(method + "DrawMonitor")
    standby.ret()
    actions = (
        ("HardDrop", {}),
        ("Down", {"Player": True}),
        ("RotatePiece", {}),
        ("MovePiece", {"Dx": -1, "Dy": 0}),
        ("MovePiece", {"Dx": 1, "Dy": 0}),
    )
    for i, (action, args) in enumerate(actions):
        off = g.branch(pp.out(values, f"Button{i}"))
        g.run(method + action, **args)
        g.run(method + "DrawMonitor")
        g.ret()
        g = g.fork(off, (i + 3) * 800)


def follow_device(bp, method):
    """#2818: redraw the monitor when the player switches between the pad and the keyboard (its help names keys)."""
    g, _ = pp.function(bp, "FollowDevice")
    pad = pad_input.pad_active(g, method)
    g.branch(g.op("NotEqual_BoolBool", A=pad, B=g.get("ShownPad")))
    g.set("ShownPad", pad)
    g.run(method + "DrawMonitor")


def use_release(bp):
    """#2693: UseReleased(): E (and the pad's X) let go since the last use; the next press may use the station again."""
    g, _ = pp.function(bp, "UseReleased")
    g.branch(g.get("UseHeld"))
    player = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=player))
    down = g.op("BooleanOR", A=g.pure(PC + ":IsInputKeyDown", player, Key="E"),
                B=g.pure(PC + ":IsInputKeyDown", player, Key=pad_input.PAD["E"]))
    g.branch(g.op("Not_PreBool", A=down))
    g.set("UseHeld", False)


def event_graphs(bp, method):
    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(name) for name in BP.list_graph_names(bp)]:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
        graph.remove_nodes([node for node in graph.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(node for node in graph.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    source = pp.out(entry, "Source")
    # #2693: this station's own button; #3221: or Laptopen's keyboard (lime_clips KeysPortal)
    keys = g.op("BooleanAND", A=string_eq(g, pp.out(entry, "Id"), g.get("KeysPortal")),
                B=g.op("Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=g.get("KeysPortal"))))
    g.branch(g.op("BooleanOR", A=string_eq(g, pp.out(entry, "Id"), g.get("Portal")), B=keys))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    # Keep one Lime toggle when the ordinary controller dispatches a rapid series of presses.
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextUseAt")))
    g.set("NextUseAt", g.op("Add_DoubleDouble", A=now, B=USE_INTERVAL_SECONDS))
    # #2693: and one per press: a long frame (the furnished clubhouse) let one held E pass the time guard twice
    g.branch(g.op("Not_PreBool", A=g.get("UseHeld")))
    g.set("UseHeld", True)
    screen = g.branch(g.op("Not_PreBool", A=keys))
    g.run(method + "Use") # #2691: the local game, or the shared computer through the room
    g.fork(screen, g.y + 300).run(method + "KeysUse")  # #3221

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.run(method + "InitMonitor")
    lime_youtube.begin_play(events, method)  # #3221
    events.run(method + "DrawMonitor")
    tick = pp.event(events, bp, "Event Tick", "ReceiveTick", 600)
    events.run(method + "ReadRoom") # #2691: the room's computer, every tick
    events.run(method + "ShowLights") # #3221
    events.run(method + "UseReleased") # #2693
    events.run(method + "NoticeTick")
    for name in ("FilmPoll", "SearchPoll", "Relay", "ChooserFilm", "TubeTick"):  # #3221: YouTube (lime_youtube)
        events.run(method + name)
    events.run(method + "FeedTick", DeltaSeconds=pp.out(tick, "DeltaSeconds"))  # #3221: Laptopen's Klipp (lime_clips)
    events.branch(events.get("Session"))
    events.run(method + "FollowDevice")
    events.run(method + "ShareFrame")
    events.run(method + "ShareMeteors")  # #2695
    delta = pp.out(tick, "DeltaSeconds")
    events.run(method + "PlayInput", DeltaSeconds=delta)
    events.run(method + "ArcadeFrame", DeltaSeconds=delta)  # #2694: a Meteoriter round
    events.branch(events.get("Running"))
    events.branch(events.pure(method + "Gravity", result="Advanced", DeltaSeconds=delta))
    events.run(method + "DrawMonitor")
    pp.event(events, bp, "Event EndPlay", "ReceiveEndPlay", 3700)
    events.run(method + "EndSession")

def make_receiver(spec):
    storage = blueprint(SAVE, u.SaveGame.static_class())
    pp.variables(storage, {"BestScore": pp.INT})
    save(storage)
    parent = u.load_class(None, pp.class_path(LISTENER))
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    for module in (Path(__file__), Path(rules.__file__), Path(screen.__file__), Path(pad_input.__file__), Path(lime_shared.__file__),
                   Path(lime_catalogue.__file__), Path(lime_meteors.__file__), Path(lime_screens.__file__), Path(lime_lights.__file__), CATALOGUE,
                   *(Path(m.__file__) for m in (lime_youtube, lime_youtube.tv_chooser, lime_youtube.tv_shared, lime_youtube.tv_chooser.widget,
                                                lime_clips)), CLIPS / "clips.json"):
        digest.update(module.read_bytes().replace(b"\r\n", b"\n"))
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest.hexdigest():
        return existing.generated_class()
    if existing:
        graph_names = [str(name) for name in BP.list_graph_names(existing)]
        for name in ("EventGraph", "OnInteractableChanged"):
            if name in graph_names:
                editor = pp.GRAPH.get_graph_editor_by_name(existing, name)
                editor.remove_nodes([node for node in editor.list_all_nodes() if node.get_class().get_name() != "K2Node_FunctionEntry"])
        for graph in graph_names:
            if graph not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(existing, graph)
    bp = blueprint(ACTOR, parent)
    method = pp.class_path(ACTOR) + ":"
    pp.variables(bp, {
        **rules.variables(), "Session": pp.BOOL, "BestScore": pp.INT, "SavedJump": pp.REAL, "NextUseAt": pp.REAL, "UseHeld": pp.BOOL, "ShownPad": pp.BOOL,
        "Player": objects(u.PlayerController), "MoveComponent": objects(u.CharacterMovementComponent),
        "HeldControls": pp.array(pp.BOOL), "NextRepeat": pp.array(pp.REAL),
        "Surface": objects(u.Actor), "Font": objects(u.Font), "RenderTarget": objects(u.TextureRenderTarget2D),
        "Palette": pp.array(BP.get_struct_type(u.LinearColor.static_struct())), **lime_shared.variables(),
        "Portal": pp.STRING, "Label": pp.STRING, "Accent": BP.get_struct_type(u.LinearColor.static_struct()),
        **lime_catalogue.variables(), **lime_meteors.variables(), **lime_screens.variables(),
        **lime_lights.variables(), **lime_youtube.variables(), **lime_clips.variables(),
    })
    for name in ("Surface", "Font", "Palette", *rules.defaults(spec["rules"]), *lime_shared.EDITABLE, "Portal", "Label", "Accent",
                 *lime_catalogue.EDITABLE, *lime_meteors.EDITABLE, *lime_screens.EDITABLE, *lime_lights.EDITABLE,
                 *lime_youtube.EDITABLE, *lime_clips.EDITABLE):
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    record_graphs(bp, storage.generated_class())
    catalogue = json.loads(CATALOGUE.read_text(encoding="utf-8"))
    lime_screens.install_lists(bp, catalogue, method)  # #2695: the shared lists (SubmitRound posts the round)
    lime_catalogue.install(bp, catalogue, method, lime_catalogue.save_class(ARCADE))  # #2694 (before the rules: EndRound keeps the round)
    rules.install(bp, spec["rules"], method)
    pad_input.add_pad_active(bp)
    lime_meteors.install(bp, catalogue, method)
    w, h = spec["canvas"]
    lime_catalogue.draw_rounds(bp, catalogue, method, screen.text, screen.rectangle, screen.color)
    lime_meteors.draw(bp, catalogue, method, w, h, screen.text, screen.rectangle, screen.color,
                      lambda g, canvas, x, y, bw, bh: g.run(method + "DrawRounds", Canvas=canvas, Board="meteoriter", X=x, Y=y, W=bw, H=bh))
    lime_youtube.draw_graphs(bp, w, h, screen.text, screen.rectangle, screen.color)  # #3221 (DrawMonitor draws the film)
    lime_clips.draw_graphs(bp, PROJECT.parents[1], w, h, screen.text, screen.rectangle, screen.color)  # #3221 (and the feed)
    screen.install(bp, spec, method)
    lime_shared.basic_graphs(bp, method)
    lime_youtube.install(bp, method)  # #3221: the film check, the dialog and FilmApply (Apply calls it)
    lime_youtube.input_graphs(bp, method)
    lime_clips.install(bp, PROJECT.parents[1], method, lambda b: build_stats.thing_function(b))  # #3221: Laptopen's Klipp
    lime_catalogue.play_graphs(bp, method)
    lime_screens.install(bp, catalogue, method)  # #2695: Meteoriter for the onlookers
    input_graphs(bp, method)
    session_graphs(bp, method)
    lime_youtube.tick_graphs(bp, method)  # #3221 (TubeBegin ends the session)
    for install_shared in (lime_shared.apply_graph, lime_shared.read_graph, lime_shared.frame_graph, lime_shared.use_graph,
                           lime_shared.notice_graph):
        install_shared(bp, method)
    follow_device(bp, method)
    lime_lights.install(bp, method)  # #3221
    use_release(bp)
    event_graphs(bp, method)
    pp.compiled(bp)
    defaults = u.get_default_object(bp.generated_class())
    tick = defaults.get_editor_property("primary_actor_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    defaults.set_editor_property("primary_actor_tick", tick)
    for key, value in lime_clips.defaults(PROJECT.parents[1], FOLDER + "/LaptopClips").items():  # #3221
        defaults.set_editor_property(key, value)
    film_table = lime_youtube.table(FOLDER)  # #3221: the launcher's film check and search
    defaults.set_editor_property("TableAsset", film_table)
    defaults.set_editor_property("TableId", u.StringTableLibrary.get_table_id(film_table))
    ASSETS.set_metadata_tag(bp, FLAG, digest.hexdigest())
    persist(bp)
    return bp.generated_class()


def install(world, actors, spec, cls, door):
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace the old Lime station")
    cube = ASSETS.load_asset("/Engine/BasicShapes/Cube")
    shared_mats = {}
    for i, piece in enumerate(spec["boxes"]):
        actor = solid(actors, cube, piece, i, shared_mats)
        actor.tags = [u.Name(TAG), u.Name("clubhouse-blocks:furniture")]
    font = ASSETS.load_asset("/Engine/EngineFonts/Roboto")
    if not font:
        raise RuntimeError("The engine font must be available to the monitor")
    material = screen.create_material(MATERIAL)
    # #2693: every clubhouse computer (Lime first, with the tags the older tests know it by); the others' desks and
    # monitors come from the clubhouse export, their screens stand in front of its off-glass
    stations = spec.get("stations") or [{"station": spec["station"], "label": spec["label"], "accent": 0x94E76B,
                                         "screen": spec["screen"]}]
    for station in stations:
        lime = station["station"] == spec["station"]
        ident = station["station"]
        role = "clubhouse-blocks:" if lime else f"clubhouse-blocks:{ident}:"
        portal = PORTAL if lime else f"{ident}-blocks-local"
        monitor = station["screen"]
        xyz = monitor["centre"]
        centre = u.Vector(*xyz)
        bearing = monitor["yaw"]
        width, height = monitor["sizeCm"]
        # The engine plane's U runs along local X. Turn it to screen-right before making the plane vertical.
        upright = u.Rotator(pitch=-90, yaw=bearing).quaternion()
        turned = yaw(-90).quaternion()
        rotation = u.Quat(*qmul((upright.x, upright.y, upright.z, upright.w),
                                 (turned.x, turned.y, turned.z, turned.w))).rotator()
        face = actors.spawn_actor_from_class(u.StaticMeshActor, centre, rotation)
        name = station["label"].split("·")[-1].strip()
        face.set_actor_label(f"Dator {name} · Klossar")
        face.tags = [u.Name(TAG), u.Name(role + "surface"), u.Name("computer:" + ident)]
        component = face.static_mesh_component
        component.set_static_mesh(ASSETS.load_asset("/Engine/BasicShapes/Plane"))
        component.set_material(0, material)
        component.set_collision_profile_name("NoCollision")
        face.set_actor_scale3d(u.Vector(width / 100, height / 100, 1))

        button = interactable(actors, door, portal, KIND_BUTTON, xyz, yaw(0), TargetOpen=False,
                              OpenLocation=centre, ClosedLocation=centre, OpenRotation=yaw(0), ClosedRotation=yaw(0))
        button.tags = [u.Name(TAG), u.Name("computer:" + ident)]
        pick = visibility_pick(actors, button, f"Dator {name} use", role + "pick", xyz, (0.25, width / 2, height / 2), yaw(bearing))
        pick.tags = [*pick.tags, u.Name(TAG), u.Name("computer:" + ident)]
        receiver = actors.spawn_actor_from_class(cls, centre)
        receiver.set_actor_label(f"{name} Klossar controller")
        receiver.tags = [u.Name(TAG), u.Name(role + "receiver"), u.Name("computer:" + ident)]
        receiver.set_editor_properties({"Surface": face, "Font": font, **rules.defaults(spec["rules"]), **lime_catalogue.DEFAULTS,
                                        "Palette": [rgb_linear(piece["colour"]) for piece in spec["rules"]["pieces"]],
                                        "Station": ident, "Portal": portal, "Label": station["label"],
                                        "Accent": rgb_linear(station["accent"])})
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save Lime in the normal Interaction level")


def build(check):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"].get("clubhouseBlocks")
    if not spec:
        u.log("LUNDEN_CLUBHOUSE_BLOCKS skipped, not part of this export")
        return
    cls = u.load_class(None, pp.class_path(ACTOR)) if check else make_receiver(spec)
    door = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world or not cls or not door:
        raise RuntimeError("The clubhouse's normal interaction level is required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        install(world, actors, spec, cls, door)
    live = actors.get_all_level_actors()
    for tag in ("clubhouse-blocks:pick", "clubhouse-blocks:surface", "clubhouse-blocks:receiver",
                "clubhouse:listener", "world-time:shared", "courtyard-cat:Kanel"):
        if sum(actor.actor_has_tag(tag) for actor in live) != 1:
            raise RuntimeError("Expected one " + tag)
    stations = [s["station"] for s in spec.get("stations", [])] or [spec["station"]]
    for ident in stations:
        if sum(actor.actor_has_tag("computer:" + ident) for actor in live) != 4:  # (surface, button, pick, receiver)
            raise RuntimeError("Expected the four parts of " + ident)
    u.log(f"LUNDEN_CLUBHOUSE_BLOCKS_OK Lime=1 stations={len(stations)} clubhouse=1 clock=1 Kanel=1")


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
