"""Ordinary use of the clubhouse in Unreal (#2676): the disco light and the BIO and computer chairs.

The web's rules (src/playroom.js, measurements interaction.clubhouseUse from export-clubhouse-use.js):
  - the disco light starts on; E on the wall switch by the door or on the ball toggles it (toggleDisco). While it is on,
    BILJARD's ceiling lamp and its diffuser run at the zone's dimmed terms (PLAYROOM.disco lampDim/panelDim against
    PLAYROOM.zones), and the ball shines (unlit); switched off the lamp and diffuser are normal and the ball is dull
    (colour x offTint, setDisco). Nothing is saved or shared, as on the web.
  - the chairs (src/clubhouseseats.js, src/rest.js restTarget) are ordinary rest spots: BP_LundenClubhouseUse appends
    them to the player's BPC_LundenRest spot arrays at play (and the network component's rest anchors when those are
    aligned), so E sits down and E, Space or Ctrl get up exactly as on every other seat (#2300, #2363). The player
    Blueprint itself is not rebuilt.
Builds after build_clubhouse.py (whose lamp, diffuser and ball actors it refers to) in the Interaction level.
--check validates the receiver, its references and the two picks against the export.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import asset_reuse  # #3161
from build_clubhouse import LEVEL, PROJECT, master_material, rgb_linear, TAG as HOUSE_TAG
from build_interaction import DOOR, LISTENER, KIND_BUTTON, interactable, visibility_pick, yaw
from build_network_peers import string_eq

FOLDER = "/Game/Lunden/Generated/ClubhouseUse"
ACTOR = FOLDER + "/BP_LundenClubhouseUse"
FLAG = "Lunden.ClubhouseUse"
TAG = "clubhouse-use:2676"
REST = "/Game/Lunden/Player/BPC_LundenRest"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
USE_INTERVAL_SECONDS = .18  # as the Lime monitor: one toggle per press when the controller repeats a dispatch (assumption)
ASSETS, BP, MEL = u.EditorAssetLibrary, u.BlueprintEditorLibrary, u.MaterialEditingLibrary
K = "KismetSystemLibrary:"
A = "KismetArrayLibrary:"
SEAT_ARRAYS = (("SpotEye", "SeatEye", pp.VEC), ("SpotAim", "SeatAim", pp.VEC), ("SpotYaw", "SeatYaw", pp.REAL),
               ("SpotStartYaw", "SeatStartYaw", pp.REAL), ("SpotStartPitch", "SeatStartPitch", pp.REAL),
               ("SpotLie", "SeatLie", pp.BOOL), ("SpotItem", "SeatItem", pp.STRING), ("SpotName", "SeatName", pp.STRING))
NET_ARRAYS = (("RootBases", "SeatBase"), ("RootOffsets", "SeatOffset"))


def objects(cls):
    return BP.get_object_reference_type(cls)


def instance(name, parent, scalars=None, vectors=None):
    """A material instance in the ClubhouseUse folder (rebuilt each run: #3161 in place, its overrides cleared)."""
    path = FOLDER + "/" + name
    mi = asset_reuse.fresh_instance(path, parent)
    for key, value in (scalars or {}).items():
        MEL.set_material_instance_scalar_parameter_value(mi, key, value)
    for key, value in (vectors or {}).items():
        MEL.set_material_instance_vector_parameter_value(mi, key, value)
    MEL.update_material_instance(mi)
    if not ASSETS.save_loaded_asset(mi, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return mi


def graphs(bp, method):
    g, _ = pp.function(bp, "Apply")
    on = g.get("DiscoOn")
    lamp = g.get("Lamp")
    scale = g.op("SelectFloat", A=g.get("LampScaleOn"), B=1.0, bPickA=on)
    light = g.get("PointLightComponent", "/Script/Engine.PointLight", lamp)
    g.run("LightComponent:SetIntensity", light, NewIntensity=g.op("Multiply_DoubleDouble", A=g.get("LampLumens"), B=scale))
    off = g.fork(g.branch(g.get("DiscoOn")), 400)
    for chain, choice in ((g, 0), (off, 1)):
        for actor, *materials in (("Panel", "PanelDim", "PanelNormal"), ("Ball", "BallOn", "BallOff")):
            mesh = chain.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", chain.get(actor))
            chain.run("PrimitiveComponent:SetMaterial", mesh, ElementIndex=0, Material=chain.get(materials[choice]))
        # #2988: the disco spots (clubhouse_panels.py BP_LundenDiscoSpots) shine only while the disco light is on
        chain.branch(chain.pure(K + "IsValid", Object=chain.get("Spots")))
        chain.run("Actor:SetActorHiddenInGame", chain.get("Spots"), bNewHidden=choice == 1)

    g, _ = pp.function(bp, "Toggle")
    g.set("DiscoOn", g.op("Not_PreBool", A=g.get("DiscoOn")))
    g.set("Toggles", g.op("Add_IntInt", A=g.get("Toggles"), B=1))
    g.run(method + "Apply")

    # The chairs join the player's ordinary rest spots once per pawn (a new pawn gets them again).
    g, _ = pp.function(bp, "Inject")
    controller = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=controller))
    pawn = g.pure("Controller:K2_GetPawn", controller)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    g.branch(g.op("NotEqual_ObjectObject", A=pawn, B=g.get("InjectedPawn")))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(REST))
    rest = pp.cast_component(g, found, REST)
    g.set("FirstSeat", g.pure(A + "Array_Length", TargetArray=g.get("SpotEye", pp.class_path(REST), rest)))
    for target, source, _ in SEAT_ARRAYS:
        g.run(A + "Array_Append", TargetArray=g.get(target, pp.class_path(REST), rest), SourceArray=g.get(source))
    g.set("InjectedPawn", pawn)
    net_found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(NETWORK))
    g.branch(g.pure(K + "IsValid", Object=net_found))
    net = pp.cast_component(g, net_found, NETWORK)
    # Only when the anchors line up with the spots: else the network keeps its own fallback (feet) for these seats.
    bases = g.get("RootBases", pp.class_path(NETWORK), net)
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(A + "Array_Length", TargetArray=bases), B=g.get("FirstSeat")))
    for target, source in NET_ARRAYS:
        g.run(A + "Array_Append", TargetArray=g.get(target, pp.class_path(NETWORK), net), SourceArray=g.get(source))

    BP.compile_blueprint(bp)
    event = "OnInteractableChanged"
    if event in [str(name) for name in BP.list_graph_names(bp)]:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, event)
        graph.remove_nodes([n for n in graph.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
    else:
        graph = pp.GRAPH.get_graph_editor(BP.add_function_override(bp, event))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    ident, source = pp.out(entry, "Id"), pp.out(entry, "Source")
    g.branch(g.op("BooleanOR", A=string_eq(g, ident, g.get("SwitchId")), B=string_eq(g, ident, g.get("BallId"))))
    g.branch(g.pure(K + "IsValid", Object=source))
    g.branch(g.pure("Actor:ActorHasTag", source, Tag=TAG))
    now = g.pure("GameplayStatics:GetTimeSeconds")
    g.branch(g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("NextUseAt")))
    g.set("NextUseAt", g.op("Add_DoubleDouble", A=now, B=USE_INTERVAL_SECONDS))
    g.run(method + "Toggle")

    events = pp.events(bp)
    pp.event(events, bp, "Event BeginPlay", "ReceiveBeginPlay", 0)
    events.set("DiscoOn", events.get("InitiallyOn"))
    events.run(method + "Apply")
    events.run(method + "Inject")
    events.run(K + "K2_SetTimer", FunctionName="Inject", Time=0.5, bLooping=True)


def make_receiver(spec):
    parent = u.load_class(None, pp.class_path(LISTENER))
    if not parent or not u.load_class(None, pp.class_path(REST)):
        raise RuntimeError("The stock interaction listener and BPC_LundenRest are required")
    digest = hashlib.sha256(json.dumps(spec, sort_keys=True).encode())
    digest.update(Path(__file__).read_bytes().replace(b"\r\n", b"\n"))
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if existing and ASSETS.get_metadata_tag(existing, FLAG) == digest.hexdigest():
        return existing.generated_class()
    if existing:
        # Rebuild in place: deleting a Blueprint whose instances the saved Interaction level holds crashes the editor.
        names = [str(name) for name in BP.list_graph_names(existing)]
        for name in ("EventGraph", "OnInteractableChanged"):
            if name in names:
                editor = pp.GRAPH.get_graph_editor_by_name(existing, name)
                editor.remove_nodes([n for n in editor.list_all_nodes() if n.get_class().get_name() != "K2Node_FunctionEntry"])
        for name in names:
            if name not in ("EventGraph", "OnInteractableChanged", "UserConstructionScript"):
                BP.remove_function_graph(existing, name)
    bp = existing or BP.create_blueprint_asset_with_parent(ACTOR, parent)
    if not bp:
        raise RuntimeError("Could not create " + ACTOR)
    material = objects(u.MaterialInterface)
    wanted = {"DiscoOn": pp.BOOL, "InitiallyOn": pp.BOOL, "Toggles": pp.INT, "NextUseAt": pp.REAL, "FirstSeat": pp.INT,
              "SwitchId": pp.STRING, "BallId": pp.STRING, "LampLumens": pp.REAL, "LampScaleOn": pp.REAL,
              "Lamp": objects(u.PointLight), "Panel": objects(u.StaticMeshActor), "Ball": objects(u.StaticMeshActor),
              "Spots": objects(u.Actor),
              "PanelNormal": material, "PanelDim": material, "BallOn": material, "BallOff": material,
              "InjectedPawn": objects(u.Pawn), "SeatBase": pp.array(pp.VEC), "SeatOffset": pp.array(pp.VEC)}
    wanted.update({source: pp.array(kind) for _, source, kind in SEAT_ARRAYS})
    pp.variables(bp, wanted)
    for name in wanted:
        if name not in ("DiscoOn", "Toggles", "NextUseAt", "FirstSeat", "InjectedPawn"):
            BP.set_blueprint_variable_instance_editable(bp, name, True)
    graphs(bp, pp.class_path(ACTOR) + ":")
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, FLAG, digest.hexdigest())
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + ACTOR)
    return bp.generated_class()


def near(actor, xyz, tolerance):
    p = actor.get_actor_location()
    return ((p.x - xyz[0]) ** 2 + (p.y - xyz[1]) ** 2 + (p.z - xyz[2]) ** 2) ** .5 <= tolerance


def house_parts(actors, disco):
    """The lamp, diffuser and ball build_clubhouse.py placed for BILJARD (found by the exported positions)."""
    house = [a for a in actors.get_all_level_actors() if a.actor_has_tag(HOUSE_TAG)]
    at = disco["biljardLamp"]
    lamps = [a for a in house if isinstance(a, u.PointLight) and near(a, (at[0], at[1], at[2] - 10), 2)]
    panels = [a for a in house if isinstance(a, u.StaticMeshActor) and a.get_actor_label().startswith("Clubhouse lamp diffuser")
              and near(a, at, 2)]
    balls = [a for a in house if a.actor_has_tag("clubhouse:discoBall")]
    if len(lamps) != 1 or len(panels) != 1 or len(balls) != 1:
        raise RuntimeError(f"Expected one BILJARD lamp, diffuser and disco ball, found {len(lamps)}, {len(panels)}, {len(balls)}")
    return lamps[0], panels[0], balls[0]


def spots_actor(actors):
    """#2988: build_clubhouse.py's disco spots (clubhouse_panels.py), or None in an export without them."""
    found = [a for a in actors.get_all_level_actors() if a.actor_has_tag("clubhouse:discoSpots")]
    if len(found) > 1:
        raise RuntimeError(f"Expected at most one clubhouse disco spots actor, found {len(found)}")
    return found[0] if found else None


def install(world, actors, spec, cls, door):
    for actor in actors.get_all_level_actors():
        if actor.actor_has_tag(TAG) and not actors.destroy_actor(actor):
            raise RuntimeError("Could not replace " + actor.get_actor_label())
    disco = spec["disco"]
    lamp, panel, ball = house_parts(actors, disco)
    normal = panel.static_mesh_component.get_material(0)
    if not isinstance(normal, u.MaterialInstanceConstant):
        raise RuntimeError("The BILJARD diffuser must use an emissive clubhouse material instance")
    boost = MEL.get_material_instance_scalar_parameter_value(normal, "Boost") or 2.0  # the emissive master's default
    dim = instance("MI_ClubhouseUse_BiljardPanelDim", normal, scalars={"Boost": boost * disco["panelScale"]["on"]})
    lit_ball = ball.static_mesh_component.get_material(0)
    tint = MEL.get_material_instance_vector_parameter_value(lit_ball, "Tint")
    ball_on = instance("MI_ClubhouseUse_BallOn", master_material(False), scalars={"Boost": 1.0}, vectors={"Tint": tint})
    k = disco["ball"]["offTint"]
    ball_off = instance("MI_ClubhouseUse_BallOff", master_material(True),
                        vectors={"Tint": u.LinearColor(tint.r * k, tint.g * k, tint.b * k, 1)})
    for pick in disco["picks"]:
        centre = u.Vector(*pick["center"])
        button = interactable(actors, door, pick["id"], KIND_BUTTON, pick["center"], yaw(0), TargetOpen=False,
                              OpenLocation=centre, ClosedLocation=centre, OpenRotation=yaw(0), ClosedRotation=yaw(0))
        button.tags = [*button.tags, u.Name(TAG)]
        proxy = visibility_pick(actors, button, pick["id"] + " use", "clubhouse-use:pick", pick["center"], pick["extent"], yaw(0))
        proxy.tags = [*proxy.tags, u.Name(TAG)]
    seats = spec["seats"]
    receiver = actors.spawn_actor_from_class(cls, u.Vector(*disco["picks"][0]["center"]))
    receiver.set_actor_label("Clubhouse use controller")
    receiver.tags = [u.Name(TAG), u.Name("clubhouse-use:receiver")]
    receiver.set_editor_properties({
        "InitiallyOn": bool(disco["initiallyOn"]), "SwitchId": disco["picks"][0]["id"], "BallId": disco["picks"][1]["id"],
        "LampLumens": float(lamp.get_component_by_class(u.PointLightComponent).get_editor_property("intensity")), "LampScaleOn": float(disco["lampScale"]["on"]),
        "Lamp": lamp, "Panel": panel, "Ball": ball, "Spots": spots_actor(actors), "PanelNormal": normal, "PanelDim": dim, "BallOn": ball_on, "BallOff": ball_off,
        "SeatEye": [u.Vector(*s["eye"]["unreal"]) for s in seats], "SeatAim": [u.Vector(*s["aim"]["unreal"]) for s in seats],
        "SeatYaw": [float(s["yaw"]) for s in seats], "SeatStartYaw": [float(s["startYaw"]) for s in seats],
        "SeatStartPitch": [float(s["startPitch"]) for s in seats], "SeatLie": [s["kind"] == "lie" for s in seats],
        "SeatItem": [s["item"] for s in seats], "SeatName": [s["name"] for s in seats],
        "SeatBase": [u.Vector(*s["networkRoot"]["baseCm"]) for s in seats],
        "SeatOffset": [u.Vector(*s["networkRoot"]["perBodyScaleCm"]) for s in seats],
    })
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the clubhouse's use in the Interaction level")


def validate(actors, spec, cls):
    live = actors.get_all_level_actors()
    receivers = [a for a in live if a.actor_has_tag("clubhouse-use:receiver")]
    picks = [a for a in live if a.actor_has_tag("clubhouse-use:pick")]
    if len(receivers) != 1 or receivers[0].get_class() != cls or len(picks) != 2:
        raise RuntimeError(f"Expected one clubhouse use controller and two disco picks, found {len(receivers)}, {len(picks)}")
    r = receivers[0]
    lamp, panel, ball = house_parts(actors, spec["disco"])
    if (r.get_editor_property("Lamp") != lamp or r.get_editor_property("Panel") != panel or r.get_editor_property("Ball") != ball
            or r.get_editor_property("Spots") != spots_actor(actors)):
        raise RuntimeError("The clubhouse use controller must refer to the current BILJARD lamp, diffuser and ball: rerun after build_clubhouse.py")
    if len(r.get_editor_property("SeatEye")) != len(spec["seats"]):
        raise RuntimeError("The clubhouse seats differ from the export")
    u.log(f"LUNDEN_CLUBHOUSE_USE_OK seats={len(spec['seats'])} picks=2 lamp={r.get_editor_property('LampLumens'):.0f}lm"
          f" scale={r.get_editor_property('LampScaleOn')}")


def build(check):
    spec = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["interaction"].get("clubhouseUse")
    if not spec:
        u.log("LUNDEN_CLUBHOUSE_USE skipped, not part of this export")
        return
    cls = u.load_class(None, pp.class_path(ACTOR)) if check else make_receiver(spec)
    door = u.load_class(None, pp.class_path(DOOR))
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world or not cls or not door:
        raise RuntimeError("The clubhouse's Interaction level and its receiver are required")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if not check:
        install(world, actors, spec, cls, door)
    validate(actors, spec, cls)


if __name__ == "__main__":
    build("--check" in sys.argv[1:])
