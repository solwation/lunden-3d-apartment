"""Build and check the isolated local fishing sub-level from the stock river export."""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pad_input
import player_parts as pp
from build_stats import count_function
from build_drawings import save
from build_pilot_doors import blueprint
import river_fishing_input as inputs
import river_fishing_play as play
import river_fishing_keep as keeping
import river_fishing_species as species
import river_fishing_ui as ui
import river_fishing_wire as wire  # #2698
import river_fishing_quest as quest  # #2699
import river_fishing_shark as shark  # #2965
import river_fishing_fin as fins  # #2355
import river_mussels as mussels  # #2969
import river_fish_feed as feed  # #2969: the fish fed and scared by a swimmer (the coordinator)

ASSETS = u.EditorAssetLibrary
LEVELS = u.EditorLoadingAndSavingUtils
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
FOLDER, CONTROL, ME = inputs.FOLDER, inputs.CONTROL, inputs.ME
LEVEL = FOLDER + "/Level_RiverFishing"
DISK = PROJECT / "Content" / FOLDER.removeprefix("/Game/")
STAMP = DISK / "fishing-stamp.json"
TAG = "river-fishing:station"
PROP_TAGS = {"Rod": "river-fishing:rod", "Float": "river-fishing:float", "Line": "river-fishing:line"}
KEPT_TAG = "river-fishing:kept"
KEPT_DEPTH = 5000.0  # cm under the rod's home where the unused catches wait  # #2697: the kept catches (and `carry:<id>` on each one's grab box)
METHODS = inputs.METHODS + play.METHODS + species.METHODS + keeping.METHODS + wire.METHODS + quest.METHODS + shark.METHODS + fins.METHODS + mussels.METHODS + feed.STATION_METHODS + ("RefreshFishingPrompt", "SetFishingPrompt", "LeaveFishing", "TickFishing",
                                                 "FishingFrameAll",
                                                 pad_input.FUNCTION)


def leave_fishing(bp, spec):
    """Far from the rod lying about (the rod and a caught fish in the hand are never far): no prompt."""
    g, _ = pp.function(bp, "LeaveFishing")
    g.run(ME + "SetFishingPrompt", Show=g.op("Greater_DoubleDouble", A=g.get("NoticeUntil"), B=inputs.game_time(g)))  # (a word still shows)


def furniture_off(g):
    return g.pure("Actor:ActorHasTag", inputs.controller(g), Tag="lunden:furniture-off")


def frame(bp, spec):
    """One frame near the rod (or with the rod or a catch in the hand)."""
    g, _ = pp.function(bp, "FishingFrameAll")
    who = inputs.pawn(g)
    pos = inputs.location(g, who)
    held = g.op("InRange_FloatFloat", Value=g.op("Conv_IntToDouble", InInt=g.get("Phase")),
                Min=play.ROD, Max=play.FISH, InclusiveMin=True, InclusiveMax=True)
    rod_dist = g.op("Vector_Distance", V1=pos, V2=inputs.location(g, g.get("Rod")))
    # #2696: the rod goes along the whole river in the hand; lying about it is drawn within the web's drawDist of you
    in_range = g.op("BooleanOR", A=held, B=g.op("LessEqual_DoubleDouble", A=rod_dist, B=spec["drawDistanceCm"]))
    # #3409: the web rod is a loose holdable. Its own geometric E test
    # bypasses collision, so skip aiming, the prompt and the cast together.
    in_range = inputs.and_(g, in_range, inputs.not_(g, furniture_off(g)))
    g.run("Actor:SetActorHiddenInGame", g.get("Rod"), bNewHidden=inputs.not_(g, in_range))
    g.fork(g.branch(in_range), 380).run(ME + "LeaveFishing")
    g.run(ME + "DrawRod")
    g.run(ME + "FishingFrame")
    g.run(ME + "SharkFrame")  # #2965
    g.run(ME + "UseFishing")
    nearby = g.op("LessEqual_DoubleDouble", A=rod_dist, B=280)
    active = inputs.not_(g, play.at(g, play.HOME))
    notice = g.op("Greater_DoubleDouble", A=g.get("NoticeUntil"), B=inputs.game_time(g))
    g.run(ME + "SetFishingPrompt", Show=g.op("BooleanOR", A=g.op("BooleanOR", A=nearby, B=active), B=notice))


def tick(bp, spec):
    g, _ = pp.function(bp, "TickFishing")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.pure("Pawn:IsLocallyControlled", who))
    g.run(ME + "TickKeep")  # #2697: the kept catches (wherever the player is)
    g.run(ME + "TickFin")  # #2355: the shark fins
    g.run(ME + "TickMussels", Delta=g.pure("GameplayStatics:GetWorldDeltaSeconds"))  # #2969: the blue mussels
    g.run(ME + "TickFeed", Delta=g.pure("GameplayStatics:GetWorldDeltaSeconds"))  # #2969: the river fish's lure and scare
    g.run(ME + "SpearSharkFrame")  # #2355: the harpoon's shark
    g.run(ME + "ShareFloat")  # #2698: our rod and float on the presence wire
    # the web's rodWatch (#1781): the rod lying away from home, not in a hand, is back under the bridge after `respawn` s
    home = inputs.xyz(spec["homeCm"])
    now = inputs.game_time(g)
    # #3409: after ReturnRiverItems reels in and puts the rod down, send
    # it straight home, without interrupting the kept fish or the room tick.
    ordinary = g.branch(inputs.not_(g, furniture_off(g)))
    hidden = g.fork(ordinary, g.y + 1040)
    hidden.run(ME + "FishingFrameAll")
    hidden.branch(inputs.not_(hidden, hidden.op("EqualEqual_VectorVector", A=inputs.location(hidden, hidden.get("Rod")),
                                               B=home, ErrorTolerance=.01)))
    hidden.set("AwaySince", 0)
    hidden.run("Actor:K2_SetActorLocationAndRotation", hidden.get("Rod"), NewLocation=home,
               NewRotation=hidden.op("MakeRotator", Roll=0, Pitch=0, Yaw=spec["homeYaw"]), bSweep=False, bTeleport=True)
    away = inputs.and_(g, play.at(g, play.HOME),
                       g.op("Greater_DoubleDouble", A=g.op("Vector_Distance2D", V1=inputs.location(g, g.get("Rod")), V2=home), B=100))
    stays = g.fork(g.branch(away), g.y + 300)
    stays.set("AwaySince", 0)
    stays.run(ME + "FishingFrameAll")
    counting = g.fork(g.branch(g.op("Greater_DoubleDouble", A=g.get("AwaySince"), B=0)), g.y + 520)
    counting.set("AwaySince", now)
    counting.run(ME + "FishingFrameAll")
    waiting = g.fork(g.branch(g.op("GreaterEqual_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=now, B=g.get("AwaySince")),
                                   B=spec["respawnSeconds"])), g.y + 740)
    waiting.run(ME + "FishingFrameAll")
    g.set("AwaySince", 0)
    rotation = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=spec["homeYaw"])
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Rod"), NewLocation=home, NewRotation=rotation, bSweep=False, bTeleport=True)
    g.run(ME + "FishingFrameAll")


def controller_class(spec):
    board = ui.make_panel()
    bp, fresh = blueprint(CONTROL, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in METHODS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    pp.variables(bp, {**dict.fromkeys(PROP_TAGS, inputs.ACTOR), "Board": pp.BP.get_object_reference_type(board),
                      "LastPrompt": pp.STRING, "Phase": pp.INT, "UseLatched": pp.BOOL,
                      "Misses": pp.INT, "Catches": pp.INT,
                      "StateSince": pp.REAL, "CastTime": pp.REAL, "BiteAt": pp.REAL, "ShyUntil": pp.REAL,
                      "WaterPoint": pp.VEC, "FlightFrom": pp.VEC, **species.VARIABLES, **keeping.VARIABLES,
                      **shark.variables(), **fins.VARIABLES, **mussels.VARIABLES, **feed.STATION_VARIABLES})
    # (#2699: Hooked too, so a test can land a chosen fish through LandCatch, the struck bite's own function)
    for role in (*PROP_TAGS, *species.EDITABLE, *keeping.EDITABLE, *shark.EDITABLE, *fins.EDITABLE, *mussels.EDITABLE, *feed.STATION_EDITABLE, "Hooked", "Phase", "WaterPoint"):
        pp.BP.set_blueprint_variable_instance_editable(bp, role, True)
    pad_input.add_pad_active(bp)
    # (each function only calls ones made before it)
    inputs.build(bp, spec)
    species.river_project(bp)
    inputs.cast_target(bp, spec)
    play.set_phase(bp)
    species.build(bp, spec, {"HOME": play.HOME, "BITE": play.BITE})
    count_function(bp)  # #2876: CountStat(Key, Amount), main.js bump (before quest, catch, keep and shark use it)
    quest.build(bp)  # #2699 (after Say; before UseFishing, LandCatch and the kept catches)
    play.land_near_player(bp)
    fins.build(bp)  # #2355 (before UseCatch, which calls FinSwallow, and LandShark, which calls AddFin)
    mussels.build(bp)  # #2969 (after Say and RiverProject; before UseCatch, which calls MusselUse)
    keeping.build(bp, spec["kept"]["words"])
    play.build(bp, spec)
    feed.install_station(bp, ME)  # #2969 (after MusselVanish, SaveMussel, CountStat and the phases; before TickFishing)
    ui.refresh(bp, spec)
    ui.build(bp)
    wire.build(bp)
    leave_fishing(bp, spec)
    frame(bp, spec)
    tick(bp, spec)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    for role in PROP_TAGS:
        g.run("Actor:SetActorEnableCollision", g.get(role), bNewActorEnableCollision=False)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    g.run(ME + "TickFishing")
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1100)
    wire.clear(wire.side(g))
    g.branch(inputs.valid(g, g.get("Board")))
    g.run(ui.UMG + "Widget:RemoveFromParent", g.get("Board"))
    pp.compiled(bp)
    save(bp)
    return bp.generated_class()


def imported_props(spec):
    zone = spec["zone"]
    world = LEVELS.load_map(f"/Game/Lunden/Generated/{zone}/Level_{zone}")
    if not world:
        raise RuntimeError(f"Import the stock {zone} GLB first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    named = {actor.get_name(): actor for actor in actors if isinstance(actor, u.StaticMeshActor)}
    wanted = {role.capitalize(): named[id].static_mesh_component.static_mesh for role, id in spec["nodes"].items()}
    catches = [named[row["node"]].static_mesh_component.static_mesh for row in spec["species"]]  # #2696
    colour_master = "/Game/Lunden/Materials/M_LundenGltfVertexColor.M_LundenGltfVertexColor"
    for role, mesh in [*wanted.items(), *((row["name"], mesh) for row, mesh in zip(spec["species"], catches))]:
        slots = mesh.static_materials
        if len(slots) != 1 or slots[0].material_interface.get_base_material().get_path_name() != colour_master:
            raise RuntimeError(f"The fishing {role} should retain its web vertex colours")
    wanted["Line"] = ASSETS.load_asset("/Engine/BasicShapes/Cylinder.Cylinder")
    return wanted, catches


def species_properties(spec, catches):
    """#2696: the river line, the species and every river fish's species and caught length, as the controller's arrays."""
    return {
        "RiverPoints": [u.Vector(*p) for p in spec["river"]["pointsCm"]],
        "RiverHalf": [float(h) for h in spec["river"]["halfCm"]],
        "FishSpecies": [int(f["species"]) for f in spec["fish"]],
        "FishCm": [int(f["cm"]) for f in spec["fish"]],
        "SpeciesBite": [float(s["bite"]) for s in spec["species"]],
        "SpeciesLabel": [s["label"] for s in spec["species"]],
        "SpeciesWord": [s["name"] for s in spec["species"]],
        "SpeciesMeshes": catches,
        "RateScale": 1.0,
    }


def kept_catches(spawner, spec, home, mesh):
    """#2697: FISHING.keep catch actors, hidden and out of reach until a fish is kept in one, each with a grab box (a
    visibility-only TriggerBox tagged carry:<id>, attached so it scales with the catch's length)."""
    kept, boxes = [], []
    # (their level-start pose is the hand's home for them: far under the bank, so no look ever aims at it; the web's catch has
    # no home, and one sent there, eaten or released, waits hidden)
    home = home - u.Vector(0, 0, KEPT_DEPTH)
    for n, id_ in enumerate(spec["kept"]["ids"]):
        fish = spawner.spawn_actor_from_class(u.StaticMeshActor, home, u.Rotator())
        fish.set_actor_label(f"River fishing kept {n}")
        fish.tags = [u.Name(KEPT_TAG), u.Name(f"{KEPT_TAG}:{n}")]
        comp = fish.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        comp.set_collision_profile_name("NoCollision")
        fish.set_actor_hidden_in_game(True)
        box = spawner.spawn_actor_from_class(u.TriggerBox, home)
        box.set_actor_label(f"River fishing kept {n} grab")
        box.tags = [u.Name("carry:" + id_)]
        shape = box.get_component_by_class(u.BoxComponent)
        shape.set_mobility(u.ComponentMobility.MOVABLE)
        shape.set_box_extent(u.Vector(*spec["kept"]["boxLocalCm"]))
        shape.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
        shape.set_editor_property("generate_overlap_events", False)
        shape.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
        shape.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)
        box.attach_to_actor(fish, u.Name(), u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        box.set_actor_enable_collision(False)
        kept.append(fish)
        boxes.append(box)
    return kept, boxes


def appliance_properties(appliances):
    """#2341: the catch's spot on the oven tray and in the air fryer's basket: midway between the two sausage spots, which
    is src/fishing.js intoOven's tray.spot and intoFryer's (0, plateY, frontZ + 0.125)."""
    oven, fryer = appliances["oven"], appliances["airFryer"]
    middle = lambda rows: u.Vector(*[sum(row[i] for row in rows) / len(rows) + (keeping.SEAT_LIFT if i == 2 else 0) for i in range(3)])
    axes = oven["spots"][0]["axes"]
    turn = u.MathLibrary.compose_rotators(u.Rotator(yaw=keeping.TRAY_YAW), u.MathLibrary.make_rotation_from_axes(
        u.Vector(*axes["x"]), u.Vector(*axes["y"]), u.Vector(*axes["z"])))
    return {"TraySeat": middle([row["location"] for row in oven["spots"]]), "TraySeatRot": turn,
            "BasketSeat": middle(fryer["spots"]), "BasketYaw": float(fryer["yaw"]),  # (web yaw 0: the nose along the basket's web +Z, as the sausage's export turn)
            "OvenRate": keeping.grill_rate("oven"), "FryerRate": keeping.grill_rate("airfryer")}


def keep_properties(spec, catches, kept, boxes):
    """#2697: the catches, the web's cooking numbers and the material parameter the tint goes to."""
    names = [str(n) for n in u.MaterialEditingLibrary.get_vector_parameter_names(catches[0].get_material(0))]
    tint = next((n for n in names if "basecolor" in n.lower()), None)
    if not tint:
        raise RuntimeError(f"The catch material has no base colour parameter to tint ({names})")
    scalars = [str(n) for n in u.MaterialEditingLibrary.get_scalar_parameter_names(catches[0].get_material(0))]
    def only(word, other):
        found = [n for n in scalars if word in n.lower() and other not in n.lower() and "texture" not in n.lower()]
        return found[0] if len(found) == 1 else None
    rough, metal = only("rough", "metal"), only("metal", "rough")
    u.log(f"LUNDEN_RIVER_FISHING_CATCH_PARAMS {scalars} -> {rough}, {metal}")
    if not rough or not metal:
        raise RuntimeError(f"The catch material has no roughness / metallic parameter to set ({scalars})")
    c = spec["kept"]["cook"]
    return {"RoughParam": u.Name(rough), "MetalParam": u.Name(metal), "RoughRaw": float(c["roughRaw"]), "RoughCooked": float(c["roughCooked"]),
            "MetalRaw": float(c["metalRaw"]), "MetalCooked": float(c["metalCooked"]),"Kept": kept, "KeptBoxes": boxes, "Lums": [float(v) for v in c["lums"]], "Golden": u.Vector(*c["goldenLinear"]),
            "Char": u.Vector(*c["charLinear"]), "Skin": float(c["skin"]), "CookDone": float(c["done"]), "CookBurn": float(c["burn"]),
            "PanRate": float(c["panRate"]), "GrillRate": keeping.grill_rate(), "BiteCount": int(c["bites"]), "TintParam": u.Name(tint),
            # #3345: one entry per catch from the start: TickKeep and SendDrop read KeptUsed[n] for every catch from the first
            # tick, before RestoreKeep (after HomeReady) fills the rows (an empty array logged Script Msg warnings)
            "KeptUsed": [False] * len(kept), "KeptPan": [False] * len(kept), "KeptGrill": [0] * len(kept),
            "KeptOven": [0] * len(kept), "KeptPending": [0] * len(kept), "KeptCook": [0.0] * len(kept)}


def build_level(spec, appliances):
    meshes, catches = imported_props(spec)
    controller = controller_class(spec)
    spawner = u.get_editor_subsystem(u.EditorActorSubsystem)
    if ASSETS.does_asset_exist(LEVEL):
        world = LEVELS.load_map(LEVEL)
        for old in spawner.get_all_level_actors():
            stale = (TAG, *PROP_TAGS.values(), "river-fishing:catch", KEPT_TAG, *("carry:" + i for i in spec["kept"]["ids"]),
                     fins.TAG, *("carry:" + i for i in fins.contract()["ids"]),  # #2355
                     mussels.TAG, *("carry:" + i for i in mussels.contract()["carry"]["ids"]))  # #2969
            if any(old.actor_has_tag(tag) for tag in stale) and not spawner.destroy_actor(old):
                raise RuntimeError("Could not replace the previous generated fishing actors")
    else:
        world = LEVELS.new_blank_map(False)
    home = u.Vector(*spec["homeCm"])
    actor = spawner.spawn_actor_from_class(controller, home)
    actor.set_actor_label("Local river fishing")
    actor.tags = [u.Name(TAG)]
    props = {}
    for role, mesh in meshes.items():
        prop = spawner.spawn_actor_from_class(u.StaticMeshActor, home, u.Rotator(yaw=spec["homeYaw"]))
        prop.set_actor_label("River fishing " + role.lower())
        prop.tags = [u.Name(PROP_TAGS[role])]
        comp = prop.static_mesh_component
        comp.set_static_mesh(mesh)
        comp.set_editor_property("mobility", u.ComponentMobility.MOVABLE)
        comp.set_collision_profile_name("NoCollision")
        prop.set_actor_enable_collision(False)
        prop.set_actor_hidden_in_game(True)
        props[role] = prop
    kept, boxes = kept_catches(spawner, spec, home, catches[0])
    fin_actors, fin_boxes, _ = fins.place(spawner, home, KEPT_DEPTH)  # #2355
    n_fins = len(fin_actors)
    shells, shell_boxes, shell_parts = mussels.place(spawner, home, KEPT_DEPTH)  # #2969
    actor.set_editor_properties({**props, **species_properties(spec, catches), **keep_properties(spec, catches, kept, boxes),
                                 **appliance_properties(appliances),
                                 **shark.properties(shark.contract()),
                                 "Fins": fin_actors, "FinBoxes": fin_boxes, "FinUsed": [False] * n_fins, "FinId": [0] * n_fins,
                                 **fins.properties(), **mussels.properties(PROJECT, shells, shell_boxes, shell_parts),
                                 **feed.station_defaults()})
    if not world or not LEVELS.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated river fishing level")


def packages():
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(DISK.iterdir()) if path.suffix in (".uasset", ".umap")} if DISK.is_dir() else {}


def validate_level():
    if not LEVELS.load_map(LEVEL):
        raise RuntimeError("Could not reopen the river fishing level")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    station, = [a for a in actors if a.actor_has_tag(TAG)]
    dependencies = [(LEVEL, CONTROL), (CONTROL, ui.WIDGET)]
    for role, tag in PROP_TAGS.items():
        prop, = [a for a in actors if a.actor_has_tag(tag)]
        if station.get_editor_property(role) != prop or prop.get_actor_enable_collision():
            raise RuntimeError(f"Invalid placed fishing prop {role}")
        mesh = prop.static_mesh_component.static_mesh
        dependencies.append((LEVEL, mesh.get_path_name().split(".")[0]))
    meshes = station.get_editor_property("SpeciesMeshes")  # #2696: every species' catch model is cooked with the level
    if len(meshes) < 2 or not all(meshes) or len(station.get_editor_property("FishCm")) != len(station.get_editor_property("FishSpecies")):
        raise RuntimeError("The fishing station lacks its species")
    dependencies += [(LEVEL, mesh.get_path_name().split(".")[0]) for mesh in meshes]
    dependencies.append((LEVEL, shark.fishing_audio.FOLDER + "/" + shark.fishing_audio.NAME))  # #2355: the catch's pling
    registry = u.AssetRegistryHelpers.get_asset_registry()
    registry.scan_paths_synchronous([FOLDER], True)
    hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
    for package, dependency in dependencies:
        if dependency not in [str(item) for item in registry.get_dependencies(package, hard) or []]:
            raise RuntimeError(f"Missing fishing cook dependency {package} to {dependency}")


def main(argv):
    args = [arg for arg in argv if not arg.startswith("--")]
    path = Path(args[0]) if args else PROJECT / "Import/measurements.json"
    interaction = json.loads(path.read_text(encoding="utf-8"))["interaction"]
    spec = interaction["riverFishing"]
    appliances = {name: interaction[name]["sausage"] for name in ("oven", "airFryer")}  # #2341
    if spec["version"] != 2 or "kept" not in spec:
        raise RuntimeError("Invalid fishing measurement version")
    fingerprint = hashlib.sha256(json.dumps([spec, appliances], sort_keys=True).encode())
    fingerprint.update(path.with_name(spec["zone"] + ".glb").read_bytes())
    for module in (__file__, inputs.__file__, play.__file__, species.__file__, keeping.__file__, keeping.drop.__file__, keeping.grill_food_effects.__file__, wire.__file__, quest.__file__, quest.CONTRACT, shark.__file__, shark.fishing_audio.__file__, shark.CONTRACT_FILE, fins.__file__, mussels.__file__, mussels.CONTRACT_FILE, feed.__file__, feed.CONTRACT_FILE, ui.__file__, pp.__file__, pad_input.__file__):
        fingerprint.update(Path(module).read_text(encoding="utf-8").encode())
    signature = fingerprint.hexdigest()
    state = json.loads(STAMP.read_text(encoding="utf-8")) if STAMP.is_file() else {}
    exact = state.get("signature") == signature and state.get("files") == packages()
    if "--check" in argv:
        if not exact:
            # #3373: name what differs (the sources' signature or which package), so a sync log shows the cause
            files, kept = packages(), state.get("files") or {}
            changed = sorted(name for name in set(files) | set(kept) if files.get(name) != kept.get(name))
            raise RuntimeError(f"River fishing assets are missing or stale (stamp signature {str(state.get('signature'))[:16]}, "
                               f"sources {signature[:16]}; packages differing from the stamp: {changed or 'none'})")
        validate_level()
    elif "--force" in argv or not exact:
        build_level(spec, appliances)
        STAMP.write_text(json.dumps({"signature": signature, "files": packages()}, indent=2) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_RIVER_FISHING_OK {signature[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
