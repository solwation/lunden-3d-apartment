"""Build the shared layout viewer and editor for the movable L1007 furnishings (#2339, #2647).

One BP_LundenFurnitureLayout receiver per bound piece. Which pieces hang on a wall, can change storey or stand on a
support is read from the web's own source (src/furniture.js `picture`, src/rearrange.js `crossesLevels`, `usesSupport`
and `NAMES`), so the same rules drive both versions. PORTED (and WAITING, what starts in Förrådet) lists the pieces whose dependants (lamps, seats, stored
things, hand surfaces) are known to follow or not to exist; the rest stay where the export put them (#2647 follow-up)."""

import hashlib
import json
import math
from pathlib import Path
import re
import sys

import unreal as u

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_network as network
from build_network_peers import split, string_eq
import furniture_desk as desk
import furniture_loft as loft
import furniture_edit_graph as edits
import furniture_fabric_assets as fabric_assets
import furniture_fabric_late as fabric_late
import furniture_fabric_graph as fabric
import asset_reuse
import furniture_preview as preview
import furniture_seats as seats
import furniture_configure as configure
import furniture_shape as shape
import furniture_showcase as showcase
import furniture_store as store
import player_parts as pp

DIR = "/Game/Lunden/Furniture"
ACTOR = DIR + "/BP_LundenFurnitureLayout"
TABLE = DIR + "/ST_LundenFurnitureLayout"
GHOST_MATERIAL = "/Game/Lunden/Generated/Interaction/Furniture/M_LundenFurniturePreview"
GHOST_BODY, GHOST_EDGE, GHOST_EXPONENT = .35, .95, 2.0  # the preview's opacity face on and at the silhouette (*guess*: judge the picture)
ME = pp.class_path(ACTOR) + ":"
NET = pp.class_path(network.COMPONENT) + ":"
S, K, T = network.S, network.K, network.T
ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
REVISION = BP.get_basic_type_by_name("int64")
OBJECT_REF = BP.get_object_reference_type(u.Object.static_class())
ACTOR_REF = BP.get_object_reference_type(u.Actor.static_class())
FUNCTIONS = ("ApplyLayoutRow", "ApplyLayoutPacket", "RestoreLayoutCache", "CacheFabricPacket", "SyncFurnitureLayout") + edits.FUNCTIONS + preview.FUNCTIONS + fabric.FUNCTIONS + seats.FUNCTIONS + showcase.FUNCTIONS + desk.FUNCTIONS + loft.FUNCTIONS + shape.FUNCTIONS + configure.FUNCTIONS + store.FUNCTIONS
REPO = Path(__file__).resolve().parents[3]
SPEC_TAG = "Lunden.FurnitureLayout"
# #2885: the last accepted snapshot, kept like the web's lunden.furniture.layout (src/rearrange.js CACHE: written with every
# applied state, applied at start before the first server answer, replaced by the next one). It lives in the save's
# shared settings (BFL_LundenSave GetSetting/SetSetting), so a game started without the launcher's bridge shows it.
LAYOUT_CACHE = "FurnitureLayoutCache"
# #2339's plant, #2647's wall pieces without lamps (winerack, string shelf, painting, pineapple mirror) and the TV bench
# with the TV on it, #2845's seats, beds, tables, lamps, chests of drawers, the display cabinet, the wardrobe and the vanity with their mirrors,
# desks, plants, hooks, racks, the smart speakers, the bedrooms' wall TVs, the laptop, the SYMFONISK speakers and the basketball holder (their places to sit and lie, tops, the things on and in
# them and lights follow, furniture_seats.py) and the rugs (the hand's rug places follow; the web's replayed poses carry the
# lifts of the pieces on them, an Unreal move does not yet reconcile them).
PORTED = ("f-zzplant-0-0.37-11.4-0-0", "f-winerack-0-0.202-9.52-0-0", "f-stringshelf-0-2.15-1.06-0-0",
          "f-painting-0-5.5-11.35-0-0", "f-pineapple-1-0.202-3.645-0-0", "f-byas-0-4.25-8.01-0-0", "f-tv-0-4.25-8-0-0",
          "f-armchair-0-0.78-8.38-0-0", "f-ottoman-0-1.33-8.93-0-0", "f-skansnasChair-0-2.995-1.035-0-0", "f-skansnasChair-0-2.995-1.785-0-0",
          "f-skansnasChair-0-4.005-1.035-0-0", "f-skansnasChair-0-4.005-1.785-0-0", "f-kidchair-1-1.9299999999999997-1.375-0-0",
          "f-ragrund-1-2.9200000000000004-0.9199999999999999-0-0", "f-gamingchair-1-3.72-11.450000000000001-0-0",
          "f-vanitystool-1-1.9520000000000002-11.55-0-0", "f-batmanchair-1-1.38-9.2-0-0",
          "f-sofa-0-4.09-11.615-0-0", "f-bed-1-4.35-2.55-0-0", "f-bunk-1-0.7-1.52-0-0", "f-bunk-1-5.05-11.1-0-0",
          "f-daybed-1-0.66-11.078700000000001-0-0", "f-coffeetable-0-3.64-10.559999999999999-0-0", "f-randerstable-0-1.52-8.12-0-0",
          "f-skansnasTable-0-3.5-1.41-0-0", "f-floorlamp-0-0.36-8.86-0-0", "f-tubelamp-0-5.391-7.964-0-0", "f-dani-1-3.655-6.885-0-0",
          "f-walllamp-1-0.2-0.94-0-0", "f-walllamp-1-0.2-0.94-1-0", "f-walllamp-1-5.55-11.76-0-0",
          "f-walllamp-1-5.55-11.76-1-0", "f-xmastree-0-0.82-8.45-0-0", "f-nordkisa-1-5.319999999999999-1.38-0-0",
          "f-nordkisa-1-5.319999999999999-3.7199999999999998-0-0", "f-worklamp-1-5.3-1.38-0-0", "f-worklamp-1-5.3-3.7199999999999998-0-0",
          "f-malm-1-0.7-2.83-0-0", "f-kullen-1-2.4027-3.1-0-0", "f-malm-1-5.05-9.79-0-0", "f-alex-1-1.9299999999999997-0.835-0-0",
          "f-nordli-1-4.5009999999999994-5.245-0-0", "f-smastad-1-0.6060000000000001-8.093-0-0", "f-huego-1-3.1370000000000005-0.33-0-0",
          "f-besta-0-0.202-10.55-0-0", "f-klk-1-4.725-4.88-0-0", "f-klk-1-4.725-4.88-0-mirror-0", "f-vanity-1-2.3880000000000003-11.45-0-0",
          "f-vanity-1-2.3880000000000003-11.45-0-mirror-0", "f-tillydesk-1-2.292-9.43-0-0", "f-gamingdesk-1-3.1-11.450000000000001-0-0",
          "f-secretary-0-5.5-9.35-0-0", "f-nesthub-0-3.82-0.35-0-0", "f-nestmini-0-0.2018-11.6-0-0", "f-nestmini-1-1.5418-6.014-0-0",
          "f-photoframe-1-3.5-0.43-0-0", "f-palm-0-0.47-11.96-0-0", "f-coatrack-0-0.34-1.315-0-0", "f-shoerack-0-0.36-1.315-0-0",
          "f-hookrail-1-1.506-4.57-0-0", "f-hookrail-1-3.797-4.51-0-0", "f-hookrail-1-3.849-8.15-0-0", "f-towelhooks-0-0.75-5.140000000000001-0-0",
          "f-towelhooks-0-0.78-4.845-0-0", "f-towelhooks-1-0.395-7.048-0-0", "f-cleaning-0-4.5-6.15-0-0", "f-tv-1-2.61-1.75-0-0",
          "f-tv-1-2.752-2.55-0-0", "f-laptop-1-2.3680000000000003-11.739999999999998-0-0", "f-symfonisk-0-4.48-0.33-0-0",
          "f-symfonisk-0-4.55-12.3-0-0", "f-symfonisk-1-4.5665000000000004-0.33-0-0", "f-basketholder-1-0.2-0-0",
          "f-rug-0-1.4-7.13-0-0", "f-rug-0-3.9-10.6-0-0", "f-rug-1-1-6.33-0-0", "f-rug-1-1.65-2.25-0-0", "f-rug-1-4.34-2.44-0-0",
          "f-rug-1-4.401-4.66-0-0")
# #3543, #3564: what waits in Förrådet from the start (config.js `stored`): the launcher's first rows park it (StoragePile.WithFirstStored)
WAITING = tuple(piece["id"] for piece in json.loads(store.PILE.read_text(encoding="utf-8"))["pieces"] if piece.get("stored"))
FLOOR, WALL, CARRIED = 0, 1, 2
SUPPORT_GAP = 6.0  # src/config.js REARRANGE.supportGap 0.06 m, in centimetres
WALL_GAP = 0.8  # src/rearrange.js update: a picture stands 0.008 m out from the wall
FOOTPRINT_MARGIN = 1.0  # cm off the footprint on each side, so a piece may stand against a wall (*guess*)


def web_rules():
    """The web's own lists: wall pieces, pieces that may change storey, support-placed pieces and display names."""
    furniture = (REPO / "src/furniture.js").read_text(encoding="utf-8")
    rearrange = (REPO / "src/rearrange.js").read_text(encoding="utf-8")
    words = lambda text: re.findall(r"'([A-Za-z]+)'", text)
    wall = re.search(r"picture: \[([^\]]+)\]\.includes\(item\.type\)", furniture)
    cross = re.search(r"const crossesLevels = \(piece\) => \[([^\]]+)\]", rearrange)
    support = re.search(r"const usesSupport = \(piece\) => (.+);", rearrange)
    names = re.search(r"const NAMES = \{(.+?)\};", rearrange)
    if not (wall and cross and support and names and "mount !== 'wall'" in support.group(1)):
        raise RuntimeError("Could not read the web's rearrangement rules from src/furniture.js and src/rearrange.js")
    # #2845: usesSupport leaves out a wall-mounted TV (src/config.js FURNITURE `mount: 'wall'`): it moves as a floor piece, at its height
    config = (REPO / "src/config.js").read_text(encoding="utf-8")
    mounted = {(int(level), float(x)) for line in config.splitlines() if "type: 'tv'" in line and "mount: 'wall'" in line
               for level, x in re.findall(r"level: (\d+), (?:room: '[^']*', )?x: ([\d.]+)", line)}
    return {"wall": set(words(wall.group(1))), "cross": set(words(cross.group(1))),
            "support": set(re.findall(r"type === '([A-Za-z]+)'", support.group(1))),
            "names": dict(re.findall(r"(\w+): '([^']+)'", names.group(1))), "mounted": mounted}


def rug_under(model, half, offset, measurements, level, floor, slack=2.0):
    """The same as BP RugLift at the export pose (furniture_preview.rug_lift), from the export's rugs."""
    best = 0.0
    corners = [model.get_actor_transform().transform_location(u.Vector(offset.x + a * half.x, offset.y + b * half.y, 0))
               for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for rug in measurements["interaction"]["carry"]["rugs"]:
        cx, cy, cz = rug["centre"]["unreal"]
        rise = cz - floor
        if rug["level"] != level or not -1 <= rise <= 10 or rise <= best:
            continue
        c, s = math.cos(math.radians(rug["yaw"])), math.sin(math.radians(rug["yaw"]))
        def on(p):
            dx, dy = p.x - cx, p.y - cy
            if rug["round"]:
                return math.hypot(dx, dy) < rug["half"][0] + slack
            return abs(c * dx - s * dy) < rug["half"][0] + slack and abs(s * dx + c * dy) < rug["half"][1] + slack
        if all(on(p) for p in corners):
            best = rise
    return best


def anchor_of(web_id, rules):
    kind = web_id.split("-")[1]
    if kind in rules["wall"] or "-mirror-" in web_id:
        return WALL
    level, x = web_id.split("-")[2:4]
    if kind == "tv" and (int(level), float(x)) in rules.get("mounted", ()):
        return FLOOR
    return CARRIED if kind in rules["support"] else FLOOR


def build_graphs(bp):
    me = BP.get_object_reference_type(bp.generated_class())
    pp.variables(bp, {"Receivers": pp.array(me), "Hub": me, "Members": pp.array(me)})
    pp.variables(bp, {
        "FurnitureId": pp.STRING, "FurnitureActor": ACTOR_REF, "LayoutAsset": OBJECT_REF,
        "LayoutTable": pp.NAME, "LastPacket": pp.STRING, "PieceRevision": REVISION,
        "LayoutCacheRead": pp.BOOL, "RestoringLayout": pp.BOOL, "LastFabricCache": pp.STRING,
        **edits.VARIABLES, **preview.VARIABLES, **fabric.VARIABLES, **seats.VARIABLES,
        **desk.VARIABLES, **loft.VARIABLES, **shape.VARIABLES, **configure.VARIABLES, **store.VARIABLES,
        **showcase.VARIABLES, "ShowCabinets": pp.array(me),
    })
    for field in ("FurnitureId", "FurnitureActor", "FurnitureParts", "PreviewRoot", "PreviewParts",
                  "FloorZ", "FloorLift", "PlanMax", "Footprint", "FootprintOffset", "Reach", "Grid", "TurnStep",
                  "Receivers", "Hub", *preview.INSTANCE_FIELDS, *fabric.INSTANCE_FIELDS, *seats.INSTANCE_FIELDS,
                  *desk.INSTANCE_FIELDS, *loft.INSTANCE_FIELDS, *shape.INSTANCE_FIELDS, *configure.INSTANCE_FIELDS, *showcase.INSTANCE_FIELDS):
        BP.set_blueprint_variable_instance_editable(bp, field, True)
    edits.build_access(bp)
    showcase.graphs(bp, seats.HAND)
    seats.build(bp)
    desk.build(bp)
    store.park(bp)
    g, p = pp.function(bp, "ApplyLayoutRow", [("Row", pp.STRING), ("FromCache", pp.BOOL)])
    fields = split(g, p["Row"], "\t")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=fields)
    # #3485: a tenth field "1" is the web's `stored: true`
    g.branch(g.op("BooleanOR", A=g.op("EqualEqual_IntInt", A=count, B=9), B=g.op("EqualEqual_IntInt", A=count, B=10)))
    g.branch(string_eq(g, g.item(fields, 0), g.get("FurnitureId")))
    revision = g.pure(S + "Conv_StringToInt64", InString=g.item(fields, 1))
    g.branch(g.op("Greater_Int64Int64", A=revision, B=g.get("PieceRevision")))
    target = g.get("FurnitureActor")
    g.branch(g.pure(K + "IsValid", Object=target))
    g.set("Returning", g.get("Stored"))
    back = g.g.add_branch_node()
    g.step(back)
    pp.feed(back, "Condition", g.get("Stored"))
    g.run(ME + "ParkPiece", Away=False)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(pp.out(back, "else"), pp.inp(merge, "execute"))
    numbers = [g.pure(S + "Conv_StringToDouble", InString=g.item(fields, index)) for index in range(2, 9)]
    location = g.op("MakeVector", **dict(zip(("X", "Y", "Z"), numbers[:3])))
    quat = g.op("MakeQuat", **dict(zip(("X", "Y", "Z", "W"), numbers[3:])))
    rotation = g.op("Quat_Rotator", Q=quat)
    change = g.run("Actor:K2_SetActorLocationAndRotation", target=target, NewLocation=location,
                   NewRotation=rotation, bSweep=False, bTeleport=True)
    g.branch(pp.out(change, "ReturnValue"))
    g.set("PieceRevision", revision)
    g.run(ME + "FollowCat")  # #2845
    g.set("RestoringLayout", p["FromCache"])
    g.run(ME + "FollowTops")
    g.run(ME + "FollowLoftDesk")
    g.set("RestoringLayout", False)
    g.run(ME + "FollowLamps")
    g.run(ME + "FollowSeats")
    g.set("Returning", False)
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=fields), B=9))
    g.run(ME + "ParkPiece", Away=True)

    store.heap(bp)
    g, p = pp.function(bp, "ApplyLayoutPacket", [("Packet", pp.STRING), ("FromCache", pp.BOOL)])
    row, _, applied = g.loop(split(g, p["Packet"], "\n"))
    # The hub reads the launcher's snapshot once and offers every row to every piece (#2647).
    receiver, _, _ = g.loop(g.get("Receivers"))
    g.run(ME + "ApplyLayoutRow", target=receiver, Row=row, FromCache=p["FromCache"])
    g.fork(applied, 500).run(ME + "HeapPacket", Packet=p["Packet"])

    # #2885: once, before the bridge's snapshot, the cached one; each row still applies only when its revision is newer.
    g, _ = pp.function(bp, "RestoreLayoutCache")
    g.branch(g.op("Not_PreBool", A=g.get("LayoutCacheRead")))
    g.set("LayoutCacheRead", True)
    cached = g.node_of(fabric.SAVE_LIBRARY + "GetSetting", Key=LAYOUT_CACHE)
    g.branch(pp.out(cached, "Found"))
    g.set("LastPacket", pp.out(cached, "Value"))
    g.run(ME + "ApplyLayoutPacket", Packet=pp.out(cached, "Value"), FromCache=True)

    # #2885: the hub also keeps the launcher's accepted material packet (the receivers apply it, SyncFabric).
    g, p = pp.function(bp, "CacheFabricPacket", [("Folder", pp.STRING)])
    path = network.join(g, [p["Folder"], "/furniture-materials.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.branch(g.op("Not_PreBool", A=string_eq(g, packet, g.get("LastFabricCache"))))
    g.set("LastFabricCache", packet)
    g.run(fabric.SAVE_LIBRARY + "SetSetting", Key=fabric.CACHE_KEY, Value=packet)

    g, _ = pp.function(bp, "SyncFurnitureLayout")
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    # #3422: CacheStores measures riding slots against their fronts in the exported pose.
    # Wait before moving the fronts, not just before FollowTops. The timer retries without
    # consuming either the offline cache or the latest room packet.
    hand = network.component(g, pawn, seats.HAND)
    g.branch(g.get("HomeReady", pp.class_path(seats.HAND), hand))
    g.run(ME + "RestoreLayoutCache")
    connection = network.component(g, pawn, network.COMPONENT)
    folder = g.get("SessionPath", pp.class_path(network.COMPONENT), connection)
    g.branch(g.op("Not_PreBool", A=network.empty(g, folder)))
    g.run(NET + "WritePacket", target=connection, Packet="furniture")
    g.run(ME + "CacheFabricPacket", Folder=folder)
    path = network.join(g, [folder, "/furniture.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    g.branch(g.op("Not_PreBool", A=string_eq(g, packet, g.get("LastPacket"))))
    g.set("LastPacket", packet)
    g.run(fabric.SAVE_LIBRARY + "SetSetting", Key=LAYOUT_CACHE, Value=packet)
    g.run(ME + "ApplyLayoutPacket", Packet=packet, FromCache=False)

    edits.build_request(bp)
    preview.visibility(bp)
    preview.aim(bp)
    preview.rug_lift(bp)
    preview.rug_rows(bp)
    preview.rects_fit(bp)
    preview.floor_spot(bp)
    preview.wall_spot(bp)
    preview.aimed_spot(bp)
    preview.tint_preview(bp)
    preview.destination(bp)
    loft.build(bp)
    shape.build(bp)
    configure.accept(bp)
    fabric.build(bp)
    preview.use(bp)
    store.build(bp)
    edits.build_results(bp)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="PollEdit", Time=0.15, bLooping=True, bMaxOncePerFrame=True)
    g.branch(g.get("IsHub"))
    g.run(K + "K2_SetTimer", FunctionName="SyncFurnitureLayout", Time=3.0, bLooping=True)
    # Apply cached poses before publishing loft desk surfaces. Both timers start together.
    g.run(K + "K2_SetTimer", FunctionName="SyncFabric", Time=3.0, bLooping=True)
    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 560)
    g.run(ME + "RefreshPreview")
    g.branch(g.get("IsHub"))  # #3485
    g.run(ME + "ConfigTick")
    g.run(ME + "StoreStep")
    g.run(ME + "StoreKeys")


def spec_hash():
    sources = (Path(__file__), Path(edits.__file__), Path(preview.__file__), Path(fabric.__file__), Path(seats.__file__),
               Path(showcase.__file__), Path(desk.__file__), Path(loft.__file__), Path(store.__file__), Path(store.storage_view.__file__), store.PILE, Path(loft.meshes.__file__), seats.LOFT_SPEC,
               Path(shape.__file__), shape.SPEC, shape.MESHES, shape.CORNER,
               Path(configure.__file__), Path(configure.view.__file__))
    return hashlib.sha256(b"".join(source.read_bytes() for source in sources).replace(b"\r\n", b"\n")).hexdigest()


def check():
    """--check: the receiver carries this build's hash and its graphs compile without errors (#2885)."""
    bp = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    if not bp:
        return [ACTOR + " is missing"]
    problems = []
    if ASSETS.get_metadata_tag(bp, SPEC_TAG) != spec_hash():
        problems.append(f"{ACTOR}: spec {ASSETS.get_metadata_tag(bp, SPEC_TAG)} != {spec_hash()}")
    BP.compile_blueprint(bp)
    for name in ("EventGraph", *FUNCTIONS):
        ed = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, name)
        if not ed:
            problems.append(f"{ACTOR} has no graph {name}")
            continue
        if ed.list_nodes_with_errors():
            problems.append(f"{ACTOR} {name} has errors")
    return problems


def build():
    spec = spec_hash()
    existing = ASSETS.load_asset(ACTOR) if ASSETS.does_asset_exist(ACTOR) else None
    string_table = ASSETS.load_asset(TABLE) if ASSETS.does_asset_exist(TABLE) else None
    if existing and string_table and ASSETS.get_metadata_tag(existing, SPEC_TAG) == spec:
        return existing.generated_class()
    tools = u.AssetToolsHelpers.get_asset_tools()
    if not string_table:
        string_table = tools.create_asset(TABLE.rsplit("/", 1)[1], DIR, u.StringTable, u.StringTableFactory())
        if not string_table or not ASSETS.save_loaded_asset(string_table, only_if_is_dirty=False):
            raise RuntimeError(f"Could not save {TABLE}")
    if existing:
        bp = pp.fresh_component(ACTOR, FUNCTIONS)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        bp = tools.create_asset(ACTOR.rsplit("/", 1)[1], DIR, u.Blueprint, factory)
        if not bp:
            raise RuntimeError(f"Could not create {ACTOR}")
    store.storage_view.build()
    configure.view.build()
    build_graphs(bp)
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("LayoutAsset", string_table)
    default.set_editor_property("LayoutTable", u.StringTableLibrary.get_table_id(string_table))
    ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {ACTOR}")
    return bp.generated_class()


def ghost_material():
    """The piece in hand: unlit and translucent in `Colour`, which furniture_preview.tint_preview makes white where the piece can
    stand and red where it cannot (#3521). The web draws the model's edges as lines; a translucent material has no edges, so
    the opacity rises towards the silhouette instead, as in hand_place.ghost_material."""
    material = asset_reuse.fresh_material(GHOST_MATERIAL)  # (emptied in place: the level's previews keep their reference)
    material.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    material.set_editor_property("two_sided", True)
    material.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    edit = u.MaterialEditingLibrary

    def node(kind, y, **values):
        made = edit.create_material_expression(material, getattr(u, "MaterialExpression" + kind), -500, y)
        for name, value in values.items():
            made.set_editor_property(name, value)
        return made
    colour = node("VectorParameter", 0, parameter_name="Colour", default_value=u.LinearColor(*preview.tint(preview.GOOD), 1))
    body, edge = node("Constant", 200, r=GHOST_BODY), node("Constant", 300, r=GHOST_EDGE)
    rim = node("Fresnel", 400, exponent=GHOST_EXPONENT, base_reflect_fraction=0.0)
    alpha = node("LinearInterpolate", 550)
    if not (edit.connect_material_expressions(body, "", alpha, "A") and edit.connect_material_expressions(edge, "", alpha, "B")
            and edit.connect_material_expressions(rim, "", alpha, "Alpha")
            and edit.connect_material_property(colour, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            and edit.connect_material_property(alpha, "", u.MaterialProperty.MP_OPACITY)):
        raise RuntimeError("Could not build the shared furniture preview material")
    edit.recompile_material(material)
    if not ASSETS.save_loaded_asset(material, only_if_is_dirty=False):
        raise RuntimeError("Could not save the shared furniture preview material")
    return material


def preview_parts(actors, model, originals, material):
    root = actors.spawn_actor_from_class(u.StaticMeshActor, model.get_actor_location(), model.get_actor_rotation())
    root.set_actor_label("Furniture preview " + model.get_actor_label())
    root.tags = [u.Name("layout:preview")]
    root.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    # A named profile is re-applied when the level loads, so the profile itself must be NoCollision (#2647: the hidden
    # copy of a wall piece otherwise caught the complex selection ray in front of the original).
    root.static_mesh_component.set_collision_profile_name("NoCollision")
    root.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    root.set_actor_transform(model.get_actor_transform(), False, True)
    copies = []
    for actor in originals:
        source = actor.get_component_by_class(u.StaticMeshComponent)
        if not source or not source.static_mesh:
            continue
        copy = actors.spawn_actor_from_class(u.StaticMeshActor, actor.get_actor_location(), actor.get_actor_rotation())
        copy.set_actor_label("Furniture preview " + actor.get_actor_label())
        copy.tags = [u.Name("layout:preview")]
        component = copy.static_mesh_component
        component.set_mobility(u.ComponentMobility.MOVABLE)
        component.set_static_mesh(source.static_mesh)
        copy.set_actor_transform(source.get_world_transform(), False, True)
        component.set_collision_profile_name("NoCollision")
        component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        component.set_editor_property("cast_shadow", False)
        component.set_editor_property("disallow_nanite", True)  # The preview uses a translucent material.
        for index in range(component.get_num_materials()):
            component.set_material(index, material)
        copy.set_actor_hidden_in_game(True)
        keep = u.AttachmentRule.KEEP_WORLD
        copy.attach_to_actor(root, "", keep, keep, keep, False)
        copies.append(copy)
    if not copies:
        raise RuntimeError("No visible parts for the shared furniture preview")
    return root, copies


def local_box(model, parts):
    """The parts' mesh bounds in the model's local frame (centimetres before scale), as (min, max) vectors."""
    inverse = model.get_actor_transform()
    low, high = [float("inf")] * 3, [float("-inf")] * 3
    for actor in parts:
        for mesh in actor.get_components_by_class(u.StaticMeshComponent):
            if not mesh.static_mesh:
                continue
            origin, extent, _ = u.SystemLibrary.get_component_bounds(mesh)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        corner = u.Vector(origin.x + sx * extent.x, origin.y + sy * extent.y, origin.z + sz * extent.z)
                        local = u.MathLibrary.inverse_transform_location(inverse, corner)
                        for axis, v in enumerate((local.x, local.y, local.z)):
                            low[axis], high[axis] = min(low[axis], v), max(high[axis], v)
    if low[0] == float("inf"):
        raise RuntimeError("No visible parts for " + model.get_actor_label())
    return u.Vector(*low), u.Vector(*high)


def base_box(low, high, drop):
    """#3121: the piece's own footprint in its local frame as (half size, offset from its origin): a shallow box over the
    floor, `drop` under the origin. The model is an empty parent, so its actor bounds say nothing about the piece."""
    half = [max((b - a) / 2 - FOOTPRINT_MARGIN, 4) for a, b in ((low.x, high.x), (low.y, high.y))]
    return u.Vector(*half, 4), u.Vector((low.x + high.x) / 2, (low.y + high.y) / 2, 8 - drop)


def rug_foot(row, footprint, offset):
    """#3182: what a rug must hold under a piece (src/rearrange.js rugFor, src/furniture.js rugLiftFor: every corner of
    its footprint rectangles) as (half size, offset) in its local frame: the box round the web's rectangles from the
    export (furnishing.items[].footprint). The visible box (base_box) reaches past them (the double bed's headboard 5 cm
    past its footprint and past the bedroom rug), which kept the bed off the rug. The box round several rectangles is
    the web's test for a rug square to the piece; for a turned or round rug it can be stricter (no piece of the layout
    has an L-shaped footprint on one). Without exported rectangles: the visible box."""
    rects = row.get("footprint") or []
    if not rects:
        return footprint, offset
    x0, x1 = min(r["x"][0] for r in rects), max(r["x"][1] for r in rects)
    y0, y1 = min(r["y"][0] for r in rects), max(r["y"][1] for r in rects)
    return u.Vector((x1 - x0) / 2, (y1 - y0) / 2, footprint.z), u.Vector((x0 + x1) / 2, (y0 + y1) / 2, offset.z)


def lowest(parts):
    return min(origin.z - extent.z for actor in parts for mesh in actor.get_components_by_class(u.StaticMeshComponent)
               if mesh.static_mesh for origin, extent, _ in [u.SystemLibrary.get_component_bounds(mesh)])


def bind(actors, by_id, measurements, piles=None):
    furniture = {row["webId"]: row for row in measurements["furnishing"]["items"] if row["kind"] == "furniture"}
    rules = web_rules()
    cls = build()
    material = ghost_material()
    carry = measurements["interaction"]["carry"]
    plan = measurements["plan"]["size"]
    storeys = measurements["plan"]["levels"]
    floors = [level["unreal"]["floorZ"] for level in storeys]
    ceilings = [level["unreal"]["ceilingZ"] - level["unreal"]["floorZ"] for level in storeys]
    receivers = []
    boxes = []
    waiting = [web_id for web_id in WAITING if web_id in furniture]
    if len(waiting) < len(WAITING):
        u.log_warning(f"LUNDEN_FURNITURE_LAYOUT: export and import the scene again: {sorted(set(WAITING) - set(waiting))} are missing")
    wanted = (*PORTED, *waiting)
    for web_id in wanted:
        row = furniture.get(web_id)
        if row and row["id"] in by_id:
            model = by_id[row["id"]]
            boxes.append((row["id"], model, *local_box(model, [model, *model.get_attached_actors(recursively_include_attached_actors=True)])))
    owners = seats.top_owners(boxes, measurements)
    item_owners = seats.item_owners(boxes, measurements, by_id)
    for web_id in wanted:
        row = furniture.get(web_id)
        if not row or row["zone"] != "l1007" or row["id"] not in by_id:
            raise RuntimeError(f"Could not find imported layout furniture {web_id}")
        kind, anchor, level = web_id.split("-")[1], anchor_of(web_id, rules), row["level"]
        model = by_id[row["id"]]
        originals = [model, *model.get_attached_actors(recursively_include_attached_actors=True)]
        for actor in originals:
            for component in actor.get_components_by_class(u.SceneComponent):
                component.set_mobility(u.ComponentMobility.MOVABLE)
        receiver = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
        receiver.set_actor_label("Shared furniture layout " + web_id)
        receiver.set_editor_property("FurnitureId", web_id)
        receiver.set_editor_property("FurnitureActor", model)
        root, copies = preview_parts(actors, model, originals, material)
        floor = floors[level]
        origin = model.get_actor_location()
        low, high = local_box(model, originals)
        footprint, footprint_offset = base_box(low, high, origin.z - floor)
        rug_half, rug_offset = rug_foot(row, footprint, footprint_offset)
        props = {
            "FurnitureParts": originals, "PreviewRoot": root, "PreviewParts": copies,
            "FloorZ": floor, "FloorLift": origin.z - floor,
            "PlanMax": u.Vector(100 * plan["x"], 100 * plan["z"], 0),
            "Footprint": footprint, "FootprintOffset": footprint_offset, "RugFoot": rug_half, "RugFootOffset": rug_offset,
            "Reach": 600.0,  # src/config.js REARRANGE.reach, converted to centimetres
            "Grid": carry["floorGrid"],
            "TurnStep": -carry["turn"],  # the exported Unreal basis reflects the web's positive Y rotation
            "Anchor": anchor, "Level": level, "CrossLevels": kind in rules["cross"],
            "Floors": floors, "Ceilings": ceilings, "WallGap": WALL_GAP,
            "HomeLocation": origin, "HomeRotation": model.get_actor_rotation(),
            # The carrier's top within supportGap (src/furnituregroups.js onTop); wall pieces carry nothing.
            # (a rug carries nothing: src/furnituregroups.js supports() is empty for it, the pieces on it keep their place)
            "SupportMin": u.Vector(low.x, low.y, high.z - SUPPORT_GAP) if anchor == FLOOR and kind != "rug" else u.Vector(1, 1, 1),
            "SupportMax": u.Vector(high.x, high.y, high.z + SUPPORT_GAP) if anchor == FLOOR and kind != "rug" else u.Vector(-1, -1, -1),
            "BaseDrop": origin.z - lowest(originals),
            "PieceName": rules["names"].get(kind, row["name"] or "möbeln"),
            **seats.props(row, model, measurements, low, high, by_id, owners, item_owners),
        }
        # #2845: the base's own rest over the floor without the rug it stands on (src/rearrange.js floorRest), so a move adds
        # the rug at its new place (RugLift) instead of carrying this one along
        props["OnRugs"] = anchor == FLOOR and kind != "rug"
        props["FloorRest"] = props["FloorLift"] - (rug_under(model, rug_half, rug_offset, measurements, level, floor)
                                                   if props["OnRugs"] else 0.0)
        if props["TopAt"] and anchor == FLOOR and kind != "rug":
            # #2845: the support is its highest own top (src/furnituregroups.js supports: the piece's surfaces), not its highest
            # point (the gaming desk's screen, a dresser's lamp)
            top = max(at.z for at in props["TopAt"])
            props["SupportMin"], props["SupportMax"] = u.Vector(low.x, low.y, top - SUPPORT_GAP), u.Vector(high.x, high.y, top + SUPPORT_GAP)
        for key, value in props.items():
            receiver.set_editor_property(key, value)
        receivers.append(receiver)
        u.log(f"LUNDEN_FURNITURE_LAYOUT {web_id}: bound {row['id']} anchor {anchor} level {level}")
    hub = receivers[0]
    for receiver in receivers:
        receiver.set_editor_property("Receivers", receivers)
        receiver.set_editor_property("Hub", hub)
        receiver.set_editor_property("IsHub", receiver == hub)
    showcase.bind({str(receiver.get_editor_property("FurnitureId")): receiver for receiver in receivers}, measurements, by_id)  # #3579
    if material_spec := measurements["interaction"].get("furnitureMaterials"):
        own, late = fabric_late.split(material_spec)  # #2860: the patio's surfaces are bound at run time
        fabric_assets.bind(hub, by_id, own, piles)  # (#2860: piles, the long-pile meshes of the zone l1007-rug-pile)
        fabric_late.bind(hub, material_spec.get("upholstery"), late)
        named, sets = configure.names(material_spec, measurements["furnishing"]["items"], rules["names"])  # #3496
        hub.set_editor_property("FabricNames", named)
        hub.set_editor_property("FabricSets", sets)
        loft.bind(actors, receivers, measurements, material)
        shape.bind(actors, receivers, by_id, measurements, material)  # (#3496: after the loft's BlockHalf)


def build_player_input():
    # Build the receiver first, so rebuilding the ordinary controller can resolve TryFurniture.
    build()
    from build_pilot_doors import DOOR, controller_class
    door = u.load_class(None, DOOR)
    if not door:
        raise RuntimeError("The ordinary player door controller is required")
    controller_class(door, "/Game/Lunden/Player/BP_LundenPlayerController")
    u.log("LUNDEN_FURNITURE_INPUT_OK")


if __name__ == "__main__":
    if "--check" in sys.argv:  # builds nothing (#2885)
        if problems := check():
            raise RuntimeError("LUNDEN_FURNITURE_LAYOUT_CHECK failed: " + "; ".join(problems))
        u.log(f"LUNDEN_FURNITURE_LAYOUT_CHECK_OK spec {spec_hash()[:12]}")
    else:
        build_player_input()
