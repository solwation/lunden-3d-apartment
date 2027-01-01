"""#2288: the player's save file, /Game/Lunden/Save/, built headless from this script.

The web keeps the player's name, opaque id, look code, settings and place in browser storage (src/playerprofiles.js
lunden.name / lunden.playerId / lunden.avatar, src/resume.js and lunden.playerWorld for the place). The Windows game
keeps the same things in one versioned SaveGame slot in the user's save folder, which the launcher (#2249/#2250)
keeps outside the installation: `-UserDir=%LOCALAPPDATA%\\Lunden` makes it %LOCALAPPDATA%\\Lunden\\Saved\\SaveGames\\
LundenSave.sav (Lunden-Test for the test channel), untouched by updates and kept by a default uninstall.

Assets (one owner, #2288):
  Save/SG_LundenSave    SaveGame: SaveVersion, PlayerName, PlayerId, LookCode, PlaceMap, PlaceLocation (cm),
                        PlaceRotation (the control rotation), Settings (string -> string),
                        HomeTransforms (level and item id -> transform), HandItems (level -> item id),
                        InventorySlots (slot -> item id), ActiveInventorySlot (the slot index), and optional
                        KitchenValues (recipe quantities and process timers keyed by kitchen fixture).
  Save/BFL_LundenSave   Function library, the interface for other areas (#2286 settings, #2291 look code, #2292 name
                        and player id). Every call reads the slot, and every setter writes it back at once:
                          LoadSave() -> Save            the slot, migrated to CurrentVersion; created (with a new
                                                        PlayerId) and written when missing or unreadable
                          WriteSave(Save) -> Success
                          MigrateSave(Save) -> Changed  step by step up to CurrentVersion
                                                        (0 -> 1: PlayerId; 1 -> 2: home; 2 -> 3: inventory)
                          GetSetting(Key, Default) -> Value, Found;   SetSetting(Key, Value) -> Success
                          GetPlayerName / SetPlayerName, GetLookCode / SetLookCode, GetPlayerId
                          #2837: GetLookCode gives this session's start look where the web's start rule picks one
                          other than the saved (src/olofname.js sessionStartLook, decided at the first call and kept
                          on BPC_LundenSave); Only an explicit regular face overrides the seasonal portrait.
                          NewPlayerId() -> Id           a random id shaped like the web's crypto.randomUUID()
                          ResetHome() -> Success        #2625: the active player's home back to the start (RESET_KEEP)
                          AccountLook() / TakeAccountLook(Code, Chosen): #3483, the saved look and whether its face was
                          chosen, for and from the shared account (account_sync.py)
                          CurrentVersion(), SlotName()  pure constants
  Save/BPC_LundenSave   ActorComponent on BP_LundenPlayerController (tools/unreal-engine/player-extensions.json):
                        BeginPlay puts the possessed pawn back at the saved place and facing when the save was made on
                        the same map (TryRestore, retried every RetrySeconds until a pawn is possessed), then saves the
                        place every SaveIntervalSeconds and on EndPlay. RestorePlace / SavePlace are the test hooks.

Version rule: SaveVersion defaults to 0 on the class, so a file written before the field existed reads as 0 (a SaveGame
stores only the properties that differ from the class defaults). LoadSave stamps new saves with CurrentVersion and
MigrateSave brings an older file up to it and writes it back. A save from a newer build (after a launcher rollback) is
read as far as this build knows it; fields it does not know are dropped on its next write.

Run (Windows checkout; lock the assets first: git lfs lock unreal/Lunden/Content/Lunden/Save/<each>.uasset):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_save.py [--force | --check]
    ... build_save.py --v0-fixture <file.sav>   writes the frozen pre-version save used by tests/test_save.py
A run whose script is unchanged (metadata Lunden.SpecHash on BPC_LundenSave) saves nothing; --check fails when an
asset is missing or was built by another version of this script. Logs LUNDEN_SAVE_OK.
"""
import hashlib
import json
from pathlib import Path
import shutil
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))

DIR = "/Game/Lunden/Save"
SAVE = DIR + "/SG_LundenSave"
PLAYERS = DIR + "/SG_LundenPlayers"  # #2624: the player list, slot LundenPlayers
REGISTRY = "LundenPlayers"
LIBRARY = DIR + "/BFL_LundenSave"
COMPONENT = DIR + "/BPC_LundenSave"
SPEC_TAG = "Lunden.SpecHash"
SLOT = "LundenSave"
USER = 0
VERSION = 3  # 0: frozen fixture; 1: PlayerId; 2: home and hand; 3: inventory
SAVE_INTERVAL = 2.0  # seconds; src/main.js writes the F5 place record (src/resume.js saveSession) every ~2 s
FEET_CLEARANCE = 3.0  # cm between the capsule and the floor under the account's feet (build_player.py measured 1.9-2.4)
RETRY = 0.05  # seconds between attempts to find the possessed pawn at start

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
TOOLS = u.AssetToolsHelpers.get_asset_tools()
INT = BP.get_basic_type_by_name("int")
BOOL = BP.get_basic_type_by_name("bool")
REAL = BP.get_basic_type_by_name("real")
STRING = BP.get_basic_type_by_name("string")
NAME = BP.get_basic_type_by_name("name")
SAVE_VARIABLES = {
    "SaveVersion": INT, "PlayerName": STRING, "PlayerId": STRING, "LookCode": STRING, "PlaceMap": STRING,
    # #3421: per-player opt-out, empty on older saves. Neither field is part of the shared code.
    "FaceChoiceName": STRING, "FaceChoiceCode": STRING,
    "PlaceLocation": BP.get_struct_type(u.Vector.static_struct()),
    "PlaceRotation": BP.get_struct_type(u.Rotator.static_struct()),
    "Settings": BP.get_map_type(STRING, STRING),
    "HomeTransforms": BP.get_map_type(STRING, BP.get_struct_type(u.Transform.static_struct())),
    "HandItems": BP.get_map_type(STRING, NAME),
    "InventorySlots": BP.get_map_type(INT, NAME),
    "ActiveInventorySlot": INT,
    # Older recipes and saves start with an empty map. This additive field needs no migration.
    "KitchenValues": BP.get_map_type(STRING, REAL),
}
LIBRARY_FUNCTIONS = ("CurrentVersion", "SlotName", "NewPlayerId", "WriteSave", "MigrateSave", "LoadSave",
                     "GetSetting", "SetSetting", "GetPlayerName", "SetPlayerName", "GetLookCode", "SetLookCode", "WriteMirrorLook", "OlofDefault", "KeepOlofFace",
                     "LookNameHash", "NextLookSeed", "NewPlayerLook", "AccountLook", "TakeAccountLook",
                     "GetPlayerId", "SlotFor", "LoadPlayers", "WritePlayers", "ListPlayers", "SelectPlayer", "CreatePlayer",
                     "RemoveBestiary", "RemovePlayer", "RenameInRegistry", "ResetHome")
# #2625: what "Återställ hemmet" keeps of the active player's save (src/config.js RESET_KEEP: lunden.name, lunden.playerId,
# lunden.avatar; retain legacy settings except furniture). Everything else in SG_LundenSave is the home and starts again from the class
# defaults, so a field added later is reset unless it is listed here. The bestiary slot is kept (lunden.bestiary).
FURNITURE = "furniture"
MAP = "/Script/Engine.BlueprintMapLibrary:"
RESET_KEEP = ("SaveVersion", "PlayerName", "PlayerId", "LookCode", "FaceChoiceName", "FaceChoiceCode", "Settings")
# #2877: per-player slots RemovePlayer deletes with the player: the statistics (build_stats.py), the daily tasks
# (build_tasks.py; the web keeps them in lunden.stats, a PERSONAL key) and the clubhouse games' best rounds (Klossar,
# build_clubhouse_blocks.py; the Lime's top lists, lime_catalogue.py). The web keeps lunden.gameBest.* for the device, not
# the player; Unreal keeps them per player, so they go with the player.
REMOVE_SLOTS = ("LundenStats-", "LundenTasks-", "LundenKlossar-", "LundenArcade-")
RESET_SLOTS = ("LundenKlossar-",)  # per-player slots a reset deletes: Lime's best score (build_clubhouse_blocks.py; lunden.gameBest.*)
PLAYERS_VARIABLES = {"Active": STRING, "Legacy": STRING, "Ids": BP.get_array_type(STRING), "Names": BP.get_array_type(STRING),
                     "Settings": BP.get_map_type(STRING, STRING)}
COMPONENT_FUNCTIONS = ("RestorePlace", "RememberPlace", "WritePlace", "SavePlace", "TryRestore", "AutoSave", "TakePlace")
# #2837: the session's start look (GetLookCode/SetLookCode) lives on the controller's component, so it lasts one session
# (a player switch restarts the map, the web's reload): SessionLook is valid for SessionSeed once SessionLookSet.
COMPONENT_VARIABLES = (("SaveIntervalSeconds", REAL), ("RetrySeconds", REAL), ("Restored", BOOL),
                       ("PlaceOwner", STRING), ("LastMap", STRING), ("HasPlace", BOOL),
                       ("LastPosition", SAVE_VARIABLES["PlaceLocation"]), ("LastFacing", SAVE_VARIABLES["PlaceRotation"]),
                       ("SessionLook", STRING), ("SessionSeed", STRING), ("SessionLookSet", BOOL))
REPO = Path(__file__).resolve().parents[3]
START_LOOK = REPO / "tools/unreal-engine/olof-drive.json"  # the look code (and its summer code) the web's start rule gives
START_RULE = REPO / "src/olofname.js"


def pins(node, find):
    return [str(p.get_pin_name()) for p in find(node)]


def out(node, name):
    pin = BP.find_output_pin(node, name)
    if not pin.is_valid():
        raise RuntimeError(f"{node.get_name()} has no output {name}: {pins(node, BP.list_output_pins)}")
    return pin


def inp(node, name):
    pin = BP.find_input_pin(node, name)
    if not pin.is_valid():
        raise RuntimeError(f"{node.get_name()} has no input {name}: {pins(node, BP.list_input_pins)}")
    return pin


def link(a, b):
    if not a.try_create_connection(b):
        raise RuntimeError(f"Could not connect {a.get_pin_name()} to {b.get_pin_name()}")


def value(node, name, text):
    if not inp(node, name).set_pin_value(str(text)):
        raise RuntimeError(f"Could not set {node.get_name()}.{name} to {text}")


def cast_out(node):
    """The typed output of a Cast To node ("AsSG Lunden Save"; the display name depends on the class name)."""
    found = [p for p in BP.list_output_pins(node) if str(p.get_pin_name()).startswith("As")]
    if len(found) != 1:
        raise RuntimeError(f"{node.get_name()}: no single As output in {pins(node, BP.list_output_pins)}")
    return found[0]


def class_path(path):
    return f"{path}.{path.rsplit('/', 1)[1]}_C"


class Graph:
    """Places nodes left to right; `x` advances with each call that does not give a position."""

    def __init__(self, editor, owner=None):
        self.g = editor
        self.owner = owner
        self.x = 250

    def at(self, node, x=None, y=0):
        if not node:
            raise RuntimeError(f"Could not create a node at {x},{y}")
        if x is None:
            x, self.x = self.x, self.x + 280
        BP.set_node_pos(node, u.IntPoint(x, y))
        return node

    def call(self, path, x=None, y=0):
        full = path if path.startswith("/") else "/Script/Engine." + path
        return self.at(self.g.add_call_function_node(full), x, y)

    def get(self, name, owner, x=None, y=200):
        return self.at(self.g.add_get_member_variable_node(name, owner), x, y)

    def set(self, name, owner, x=None, y=0):
        return self.at(self.g.add_set_member_variable_node(name, owner), x, y)

    def branch(self, x=None, y=0):
        return self.at(self.g.add_branch_node(), x, y)

    def ret(self, x=None, y=0):
        return self.at(self.g.add_return_node(), x, y)

    def cast(self, cls, x=None, y=0):
        """A Cast To node for `cls`: Blueprint classes are made as Cast To SaveGame and retargeted."""
        if cls == u.PlayerController.static_class():
            return self.at(self.g.create_node_from_name("Utilities|Casting|CastToPlayerController", u.Vector2D(0, 0), []), x, y)
        node = self.g.create_node_from_name("Utilities|Casting|CastToSaveGame", u.Vector2D(0, 0), [])
        if not node or not self.g.retarget_node_class(node, u.SaveGame.static_class(), cls):
            raise RuntimeError(f"Could not make a cast to {cls.get_name()}")
        return self.at(node, x, y)


def function(bp, name, inputs, outputs, pure=False):
    """A new function graph with typed parameters; returns (Graph, entry pins by name, result node or None)."""
    editor = GRAPH.create_and_edit_function_graph(bp, name)
    if not editor:
        raise RuntimeError("Could not create the function " + name)
    params = {}
    for pname, ptype in inputs:
        pin = editor.add_graph_input_parameter(pname, ptype)
        if not pin or not pin.is_valid():
            raise RuntimeError(f"Could not add the input {name}.{pname}")
        params[pname] = pin
    result = None
    for pname, ptype in outputs:
        result = editor.add_graph_output_parameter(pname, ptype)
        if not result:
            raise RuntimeError(f"Could not add the output {name}.{pname}")
    if pure:
        editor.set_is_pure_function(True)
    return Graph(editor), params, result


def start(g):
    return g.g.find_graph_entry_pin()


def remove_functions(bp, names):
    if "EventGraph" in [str(n) for n in BP.list_graph_names(bp)]:  # a function library has none
        events = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
    for name in names:
        if BP.find_graph(bp, name):
            BP.remove_function_graph(bp, name)
    BP.compile_blueprint(bp)  # drop the old functions from the class before graphs of the same name come back
    left = [str(n) for n in BP.list_graph_names(bp) if str(n) in names]
    if left:
        raise RuntimeError(f"Could not remove the old functions {left} from {bp.get_path_name()}")


def compiled(bp, graphs):
    BP.compile_blueprint(bp)
    broken = [f"{name}: {n.get_name()}" for name in graphs
              for n in GRAPH.get_graph_editor_by_name(bp, name).list_nodes_with_errors()]
    if broken:
        raise RuntimeError(f"{bp.get_name()} failed to compile: " + ", ".join(broken))


def blueprint(path, parent=None, factory=None):
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    if factory is None:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", parent)
    folder, name = path.rsplit("/", 1)
    bp = TOOLS.create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + path)
    return bp


# SG_LundenSave ------------------------------------------------------------------------------------------------------

def save_class():
    bp = blueprint(SAVE, u.SaveGame)
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, kind in SAVE_VARIABLES.items():
        if name in have:
            if BP.get_member_variable_type(bp, name).export_text() != kind.export_text():
                BP.change_member_variable_type(bp, name, kind)
        elif not BP.add_member_variable(bp, name, kind):
            raise RuntimeError("Could not add the variable " + name)
        BP.set_blueprint_variable_instance_editable(bp, name, True)  # editor Python (fixture, tests) sets instances
    extra = sorted(have - SAVE_VARIABLES.keys())
    if extra:
        raise RuntimeError(f"{SAVE} has variables this script does not know: {extra}")
    BP.compile_blueprint(bp)
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("SaveVersion", 0)  # the version rule above: an unversioned file reads as 0
    return bp


def players_class():
    """#2624: SG_LundenPlayers, the list of players on this computer (src/playerprofiles.js lunden.players.v1): the active
    id, every id and name, the id of the first player whose save keeps the old slot name LundenSave (the web's legacy
    profile keeps its old keys) and shared settings such as sound."""
    bp = blueprint(PLAYERS, u.SaveGame)
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, kind in PLAYERS_VARIABLES.items():
        if name not in have and not BP.add_member_variable(bp, name, kind):
            raise RuntimeError("Could not add the variable " + name)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    BP.compile_blueprint(bp)
    return bp


# BFL_LundenSave -----------------------------------------------------------------------------------------------------

def library(save_bp, players_bp):
    bp = blueprint(LIBRARY, factory=u.BlueprintFunctionLibraryFactory())
    remove_functions(bp, LIBRARY_FUNCTIONS)
    sg = save_bp.generated_class()
    sg_path = sg.get_path_name()
    lib = class_path(LIBRARY)
    sg_ref = BP.get_object_reference_type(sg)

    for name, output, text, kind in (("CurrentVersion", "Version", VERSION, INT),):
        g, _, result = function(bp, name, [], [(output, kind)], pure=True)
        link(start(g), inp(result, "execute"))
        value(result, output, text)

    pl = players_bp.generated_class()
    pl_path = pl.get_path_name()
    registry_functions_head(bp, pl, lib)

    # NewPlayerId: a new GUID as lower-case 8-4-4-4-12 hex, the shape of the web's crypto.randomUUID() (lunden.playerId)
    g, _, result = function(bp, "NewPlayerId", [], [("Id", STRING)])
    guid = g.call("KismetGuidLibrary:NewGuid", 250, 200)
    text = g.call("KismetGuidLibrary:Conv_GuidToString", 500, 200)
    link(out(guid, "ReturnValue"), inp(text, "InGuid"))
    lower = g.call("KismetStringLibrary:ToLower", 750, 200)
    link(out(text, "ReturnValue"), inp(lower, "SourceString"))
    joined = None
    for i, (first, length) in enumerate(((0, 8), (8, 4), (12, 4), (16, 4), (20, 12))):
        part = g.call("KismetStringLibrary:GetSubstring", 1000 + i * 250, 300)
        link(out(lower, "ReturnValue"), inp(part, "SourceString"))
        value(part, "StartIndex", first)
        value(part, "Length", length)
        if joined is None:
            joined = out(part, "ReturnValue")
            continue
        dash = g.call("KismetStringLibrary:Concat_StrStr", 1000 + i * 250, 500)
        link(joined, inp(dash, "A"))
        value(dash, "B", "-")
        both = g.call("KismetStringLibrary:Concat_StrStr", 1100 + i * 250, 650)
        link(out(dash, "ReturnValue"), inp(both, "A"))
        link(out(part, "ReturnValue"), inp(both, "B"))
        joined = out(both, "ReturnValue")
    g.at(result, 2400, 0)
    link(start(g), inp(result, "execute"))
    link(joined, inp(result, "Id"))
    BP.compile_blueprint(bp)

    # WriteSave(Save) -> Success
    g, p, result = function(bp, "WriteSave", [("Save", sg_ref)], [("Success", BOOL)])
    write = g.call("GameplayStatics:SaveGameToSlot")
    link(start(g), inp(write, "execute"))
    link(p["Save"], inp(write, "SaveGameObject"))
    link(out(g.call(lib + ":SlotName", 250, 250), "Slot"), inp(write, "SlotName"))
    value(write, "UserIndex", USER)
    g.at(result)
    link(out(write, "then"), inp(result, "execute"))
    link(out(write, "ReturnValue"), inp(result, "Success"))

    # MigrateSave(Save) -> Changed. One step per version; each step ends by setting SaveVersion to its target.
    g, p, result = function(bp, "MigrateSave", [("Save", sg_ref)], [("Changed", BOOL)])
    version = g.get("SaveVersion", sg_path, 250, 200)
    link(p["Save"], inp(version, "self"))
    older = g.call("KismetMathLibrary:Less_IntInt", 500, 200)
    link(out(version, "SaveVersion"), inp(older, "A"))
    value(older, "B", 1)
    step = g.branch(750, 0)
    link(start(g), inp(step, "execute"))
    link(out(older, "ReturnValue"), inp(step, "Condition"))
    # 0 -> 1: the opaque player id (src/playerprofiles.js lunden.playerId) did not exist; keep one if present
    old_id = g.get("PlayerId", sg_path, 750, 350)
    link(p["Save"], inp(old_id, "self"))
    missing = g.call("KismetStringLibrary:IsEmpty", 1000, 350)
    link(out(old_id, "PlayerId"), inp(missing, "InString"))
    fresh = g.call(lib + ":NewPlayerId", 1000, 150)
    link(out(step, "then"), inp(fresh, "execute"))
    pick = g.call("KismetMathLibrary:SelectString", 1250, 300)
    link(out(fresh, "Id"), inp(pick, "A"))
    link(out(old_id, "PlayerId"), inp(pick, "B"))
    link(out(missing, "ReturnValue"), inp(pick, "bPickA"))
    set_id = g.set("PlayerId", sg_path, 1500, 0)
    link(out(fresh, "then"), inp(set_id, "execute"))
    link(p["Save"], inp(set_id, "self"))
    link(out(pick, "ReturnValue"), inp(set_id, "PlayerId"))
    set_version = g.set("SaveVersion", sg_path, 1800, 0)
    link(out(set_id, "then"), inp(set_version, "execute"))
    link(p["Save"], inp(set_version, "self"))
    value(set_version, "SaveVersion", 1)
    # 1 -> 2: older files have neither map, so both start at the empty class defaults.
    before_home = g.call("KismetMathLibrary:Less_IntInt", 2000, 300)
    link(out(version, "SaveVersion"), inp(before_home, "A"))
    value(before_home, "B", 2)
    home_step = g.branch(2150, 0)
    link(out(set_version, "then"), inp(home_step, "execute"))
    link(out(step, "else"), inp(home_step, "execute"))
    link(out(before_home, "ReturnValue"), inp(home_step, "Condition"))
    home_version = g.set("SaveVersion", sg_path, 2400, 0)
    link(out(home_step, "then"), inp(home_version, "execute"))
    link(p["Save"], inp(home_version, "self"))
    value(home_version, "SaveVersion", 2)
    # 2 -> 3: the hand used to be the only slot. Its existing item is slot 0.
    before_inventory = g.call("KismetMathLibrary:Less_IntInt", 2600, 400)
    link(out(version, "SaveVersion"), inp(before_inventory, "A"))
    value(before_inventory, "B", 3)
    inventory_step = g.branch(2700, 0)
    link(out(home_version, "then"), inp(inventory_step, "execute"))
    link(out(home_step, "else"), inp(inventory_step, "execute"))
    link(out(before_inventory, "ReturnValue"), inp(inventory_step, "Condition"))
    hand = g.get("HandItems", sg_path, 2800, 250)
    link(p["Save"], inp(hand, "self"))
    find = g.call("BlueprintMapLibrary:Map_Find", 3050, 250)
    link(out(hand, "HandItems"), inp(find, "TargetMap"))
    value(find, "Key", "L_Lunden")
    has_hand = g.branch(3300, 0)
    link(out(inventory_step, "then"), inp(has_hand, "execute"))
    link(out(find, "ReturnValue"), inp(has_hand, "Condition"))
    slots = g.get("InventorySlots", sg_path, 3350, 250)
    link(p["Save"], inp(slots, "self"))
    add = g.call("BlueprintMapLibrary:Map_Add", 3550, 0)
    link(out(has_hand, "then"), inp(add, "execute"))
    link(out(slots, "InventorySlots"), inp(add, "TargetMap"))
    value(add, "Key", 0)
    link(out(find, "Value"), inp(add, "Value"))
    new_version = g.set("SaveVersion", sg_path, 3800, 0)
    link(out(add, "then"), inp(new_version, "execute"))
    link(out(has_hand, "else"), inp(new_version, "execute"))
    link(p["Save"], inp(new_version, "self"))
    value(new_version, "SaveVersion", 3)
    g.at(result, 4100, 0)
    link(out(new_version, "then"), inp(result, "execute"))
    value(result, "Changed", "true")
    same = g.ret(3800, 420)
    link(out(inventory_step, "else"), inp(same, "execute"))
    value(same, "Changed", "false")
    BP.compile_blueprint(bp)

    # LoadSave() -> Save: the slot if it holds an SG_LundenSave (migrated and written back when older), else a new one
    g, _, result = function(bp, "LoadSave", [], [("Save", sg_ref)])
    exists = g.call("GameplayStatics:DoesSaveGameExist", 250, 200)
    link(out(g.call(lib + ":SlotName", 100, 350), "Slot"), inp(exists, "SlotName"))
    value(exists, "UserIndex", USER)
    link(start(g), inp(exists, "execute"))
    there = g.branch(500, 0)
    link(out(exists, "then"), inp(there, "execute"))
    link(out(exists, "ReturnValue"), inp(there, "Condition"))
    read = g.call("GameplayStatics:LoadGameFromSlot", 750, 0)
    link(out(there, "then"), inp(read, "execute"))
    link(out(g.call(lib + ":SlotName", 600, 250), "Slot"), inp(read, "SlotName"))
    value(read, "UserIndex", USER)
    loaded = g.cast(sg, 1000, 0)
    link(out(read, "then"), inp(loaded, "execute"))
    link(out(read, "ReturnValue"), inp(loaded, "Object"))
    as_save = cast_out(loaded)
    migrate = g.call(lib + ":MigrateSave", 1300, 0)
    link(out(loaded, "then"), inp(migrate, "execute"))
    link(as_save, inp(migrate, "Save"))
    changed = g.branch(1550, 0)
    link(out(migrate, "then"), inp(changed, "execute"))
    link(out(migrate, "Changed"), inp(changed, "Condition"))
    rewrite = g.call(lib + ":WriteSave", 1800, 0)
    link(out(changed, "then"), inp(rewrite, "execute"))
    link(as_save, inp(rewrite, "Save"))
    g.at(result, 2100, 0)
    link(out(rewrite, "then"), inp(result, "execute"))
    link(as_save, inp(result, "Save"))
    kept = g.ret(1800, 250)
    link(out(changed, "else"), inp(kept, "execute"))
    link(as_save, inp(kept, "Save"))
    # missing or unreadable: a new save at the current version with a new id, written at once so the id stays
    create = g.call("GameplayStatics:CreateSaveGameObject", 1000, 600)
    link(out(there, "else"), inp(create, "execute"))
    link(out(loaded, "CastFailed"), inp(create, "execute"))
    value(create, "SaveGameClass", sg.get_path_name())
    made = g.cast(sg, 1300, 600)
    link(out(create, "then"), inp(made, "execute"))
    link(out(create, "ReturnValue"), inp(made, "Object"))
    as_new = cast_out(made)
    new_id = g.call(lib + ":NewPlayerId", 1550, 600)
    link(out(made, "then"), inp(new_id, "execute"))
    set_new_id = g.set("PlayerId", sg_path, 1800, 600)
    link(out(new_id, "then"), inp(set_new_id, "execute"))
    link(as_new, inp(set_new_id, "self"))
    link(out(new_id, "Id"), inp(set_new_id, "PlayerId"))
    set_new_version = g.set("SaveVersion", sg_path, 2050, 600)
    link(out(set_new_id, "then"), inp(set_new_version, "execute"))
    link(as_new, inp(set_new_version, "self"))
    value(set_new_version, "SaveVersion", VERSION)
    first = g.call(lib + ":WriteSave", 2300, 600)
    link(out(set_new_version, "then"), inp(first, "execute"))
    link(as_new, inp(first, "Save"))
    fresh_out = g.ret(2550, 600)
    link(out(first, "then"), inp(fresh_out, "execute"))
    link(as_new, inp(fresh_out, "Save"))
    BP.compile_blueprint(bp)

    registry_functions(bp, save_bp, players_bp, lib)

    # Getters and setters over LoadSave/WriteSave
    def loaded_save(g):
        node = g.call(lib + ":LoadSave", 250, 0)
        link(start(g), inp(node, "execute"))
        return node

    for field in ("LookCode", "PlayerName", "PlayerId"):
        if field == "LookCode":
            session_look_functions(bp, sg_path, lib)
            BP.compile_blueprint(bp)
            continue
        g, _, result = function(bp, "Get" + field, [], [(field, STRING)])
        load = loaded_save(g)
        read = g.get(field, sg_path, 500, 200)
        link(out(load, "Save"), inp(read, "self"))
        g.at(result, 750, 0)
        link(out(load, "then"), inp(result, "execute"))
        link(out(read, field), inp(result, field))
        if field == "PlayerId":
            continue  # the id is made by LoadSave/MigrateSave, never set from outside
        g, p, result = function(bp, "Set" + field, [(field, STRING)], [("Success", BOOL)])
        load = loaded_save(g)
        put = g.set(field, sg_path, 500, 0)
        link(out(load, "then"), inp(put, "execute"))
        link(out(load, "Save"), inp(put, "self"))
        link(p[field], inp(put, field))
        write = g.call(lib + ":WriteSave", 800, 0)
        link(out(put, "then"), inp(write, "execute"))
        link(out(load, "Save"), inp(write, "Save"))
        g.at(result, 1300, 0)
        if field == "PlayerName":  # #2624: the player list shows the name too
            rename = g.call(lib + ":RenameInRegistry", 1050, 0)
            link(out(write, "then"), inp(rename, "execute"))
            ident = g.get("PlayerId", sg_path, 800, 300)
            link(out(load, "Save"), inp(ident, "self"))
            link(out(ident, "PlayerId"), inp(rename, "Id"))
            link(p[field], inp(rename, "Name"))
            # A newly named player may already have a mirror figure. Prime its session immediately.
            refresh = g.call(lib + ":GetLookCode", 1350, 0)
            link(out(rename, "then"), inp(refresh, "execute"))
            link(out(refresh, "then"), inp(result, "execute"))
        else:
            link(out(write, "then"), inp(result, "execute"))
        link(out(write, "Success"), inp(result, "Success"))

    settings_functions(bp, sg_path, pl_path, lib)
    reset_function(bp, save_bp, pl_path, lib)

    compiled(bp, LIBRARY_FUNCTIONS)
    return bp


def start_look():
    """(the name part, code, summer code, first and last summer month) of the web's start rule: src/olofname.js gives a
    player whose name holds the part (any case, a substring) src/olof.js seasonalOlofLook(month) for the session."""
    rule = START_RULE.read_text(encoding="utf-8")
    if "const OLOF_NAME = /olof/i;" not in rule or "return seasonalOlofLook(month);" not in rule:
        raise RuntimeError("src/olofname.js changed: update build_save.py start_look (#2837)")
    look = json.loads(START_LOOK.read_text(encoding="utf-8"))["look"]
    first, last = look["summer"]
    if look["code"][:12] != look["summerCode"][:12]:
        raise RuntimeError("Olof's digits differ between the seasons: update OlofDefault")
    return "olof", look["code"], look["summerCode"], int(first), int(last), look["born"]


ADULT_CM = 160  # config.js AVATAR_HEIGHT.adult (checked by tests/avatar_code_test.py)


def olof_years(g, born):
    """#3479: his age as the look code writes it ("s1" and two digits), whole years since `born` on the computer's date (src/olof.js)."""
    now, year, part = g.pure("KismetMathLibrary:Now"), born[0], born[1] * 100 + born[2]
    day = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=g.pure("KismetMathLibrary:GetMonth", A=now), B=100), B=g.pure("KismetMathLibrary:GetDay", A=now))
    years = g.op("Subtract_IntInt", A=g.op("Subtract_IntInt", A=g.pure("KismetMathLibrary:GetYear", A=now), B=year),
                 B=g.op("SelectInt", A=1, B=0, bPickA=g.op("Less_IntInt", A=day, B=part)))
    text = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("Add_IntInt", A=g.op("Clamp", Value=years, Min=18, Max=90), B=100))
    return g.pure("KismetStringLibrary:Concat_StrStr", A="s", B=text)


def fresh_look_functions(bp, pp, lib):
    """#3399: src/config.js hash, defaultAvatarLook and newPlayerLook. Keep unsigned JS values on int64 pins."""
    from wind_sim import Ops, imul

    integer = BP.get_basic_type_by_name("int64")
    string = "KismetStringLibrary:"
    g, p = pp.function(bp, "LookNameHash", [("Seed", STRING)], [("Hash", integer)])
    if not g.g.add_local_variable("State", integer, "2166136261"):
        raise RuntimeError("Could not add LookNameHash.State")
    state = pp.out(g.at(g.g.add_get_local_variable_node("State")), "State")
    last = g.op("Subtract_IntInt", A=g.pure(string + "Len", S=p["Seed"]), B=1)
    i, done = g.count(0, last)

    # FString on Windows is UTF-16. The web iterates code points, so combine pairs and skip their second unit.
    def unit(index):
        return g.pure(string + "GetCharacterAsNumber", SourceString=p["Seed"], Index=index)

    def within(value, start):
        return g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=value, B=start), B=g.op("Less_IntInt", A=value, B=start + 1024))

    prev = unit(g.op("Max", A=g.op("Subtract_IntInt", A=i, B=1), B=0))
    ch = unit(i)
    tail = unit(g.op("Min", A=g.op("Add_IntInt", A=i, B=1), B=last))
    g.branch(g.op("Not_PreBool", A=g.op("BooleanAND", A=within(prev, 0xD800), B=within(ch, 0xDC00))))
    pair = g.op("BooleanAND", A=within(ch, 0xD800), B=within(tail, 0xDC00))
    head = g.op("Multiply_IntInt", A=g.op("Subtract_IntInt", A=ch, B=0xD800), B=1024)
    point = g.op("Add_IntInt", A=head, B=g.op("Add_IntInt", A=tail, B=0x10000 - 0xDC00))
    code = g.op("Conv_IntToInt64", InInt=g.op("SelectInt", A=point, B=ch, bPickA=pair))
    o = Ops(g)
    hashed = o.mod(o.mul(o.xor(state, code), 16777619), 1 << 32)
    setter = g.g.add_set_local_variable_node("State")
    g.step(setter)
    pp.feed(setter, "State", hashed)
    g.exec = done
    g.ret(Hash=state)

    # Impure call boundaries keep each draw evaluated once, despite the shared inputs to imul.
    g, p = pp.function(bp, "NextLookSeed", [("Seed", integer)], [("Next", integer)])
    o = Ops(g)
    g.ret(Next=imul(o, o.xor(p["Seed"], o.div(p["Seed"], 32768)), 2246822519)["R"])

    g, p = pp.function(bp, "NewPlayerLook", [("Name", STRING)], [("Code", STRING)])
    o = Ops(g)
    seed = g.op("SelectString", A=p["Name"], B="anon", bPickA=g.op("Greater_IntInt", A=g.pure(string + "Len", S=p["Name"]), B=0))

    def append(a, b):
        return g.pure(string + "Concat_StrStr", A=a, B=b)

    def text(n):
        return g.pure(string + "Conv_Int64ToString", InInt=n)

    h = g.pure(lib + ":LookNameHash", result="Hash", Seed=seed)
    # The build and tall draws advance the seed but are wire-only.
    digits = []
    for index, count in enumerate((4, 2, 5, 8, 10, 6, 4, None, None, 2)):
        if index:
            h = g.pure(lib + ":NextLookSeed", result="Next", Seed=h)
        digits.append(text(o.mod(h, count)) if count else None)
    result = ""
    for index in (2, 4, 5, 6, 3, 0, 1, 9):
        result = append(result, digits[index])
    result = append(result, "0")
    h = g.pure(lib + ":LookNameHash", result="Hash", Seed=append("face:", seed))
    for tag, shift, count, offset, mult, base, absent in (
            ("c", 8, 8, 0, 1, 0, 0), ("w", 0, 8, 1, 10, 4, 4), ("n", 12, 4, 0, 10, 4, 4),
            ("r", 24, 5, 2, 1, 0, 4), ("y", 21, 5, 2, 1, 0, 4), ("q", 16, 11, 0, 10, 0, 0)):
        field = o.add(o.mod(o.div(h, 1 << shift), count), offset)
        packed = o.add(o.mul(field, mult), base)
        present = g.op("NotEqual_Int64Int64", A=packed, B=absent)
        result = append(result, g.op("SelectString", A=append(tag, text(packed)), B="", bPickA=present))
    g.ret(Code=result)


def session_look_functions(bp, sg_path, lib):
    """#2837: GetLookCode() -> LookCode and SetLookCode(LookCode) -> Success over the session's start look (src/olofname.js
    sessionStartLook, src/main.js presenceAvatar / ghosts.myLook): the first call in a session decides it from the saved
    name and this month (KismetMathLibrary Now, the web's day.month) and keeps it on the player controller's
    BPC_LundenSave; SetLookCode saves the editable look and keeps the full session code, including the portrait. Without a
    player controller (the editor) both are the saved look's plain getter and setter."""
    import player_parts as pp
    part, code, summer_code, first, last, born = start_look()
    me = class_path(COMPONENT)

    def session(g):
        """In the chain: the player controller's BPC_LundenSave; returns (it, the exec when there is none)."""
        pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
        no_pc = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
        found = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=me)
        none = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
        merged = g.g.add_branch_node()  # both "none" execs to one place (a Branch with a true Condition)
        pp.feed(merged, "Condition", True)
        link(no_pc, inp(merged, "execute"))
        link(none, inp(merged, "execute"))
        return pp.cast_component(g, found, COMPONENT), out(merged, "then")

    # #3401: the mirror reset and the session start use the same local calendar and substring rule.
    g, p = pp.function(bp, "OlofDefault", [("Name", STRING)], [("Code", STRING)])
    month = g.pure("KismetMathLibrary:GetMonth", A=g.pure("KismetMathLibrary:Now"))
    summer = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=month, B=first), B=g.op("LessEqual_IntInt", A=month, B=last))
    named = g.pure("KismetStringLibrary:Contains", SearchIn=p["Name"], Substring=part, bUseCase=False)
    aged = g.pure("KismetStringLibrary:Concat_StrStr", A=code[:12], B=olof_years(g, born))
    whole = g.pure("KismetStringLibrary:Concat_StrStr", A=aged, B=g.op("SelectString", A=summer_code[12:], B=code[12:], bPickA=summer))
    g.ret(Code=g.op("SelectString", A=whole, B="", bPickA=named))
    keep_olof_face(bp, pp, code, born)
    fresh_look_functions(bp, pp, lib)

    g, _ = pp.function(bp, "GetLookCode", [], [("LookCode", STRING)])
    save = g.pure(lib + ":LoadSave", result="Save")
    saved = g.get("LookCode", sg_path, save)
    comp, none = session(g)
    name = g.get("PlayerName", sg_path, save)
    look = g.pure(lib + ":OlofDefault", result="Code", Name=name)
    # #3421: keep the current mirror edit until the name changes. Re-evaluate the exact
    # name/code pair then, and on a new session. Never grant a portrait from a saved marker.
    renamed = g.pure("KismetStringLibrary:NotEqual_StrStr", A=name, B=g.get("SessionSeed", me, comp))
    known = g.branch(g.op("BooleanOR", A=renamed, B=g.op("Not_PreBool", A=g.get("SessionLookSet", me, comp))))
    g.fork(known, 600).ret(LookCode=g.get("SessionLook", me, comp))
    named = g.op("Greater_IntInt", A=g.pure("KismetStringLibrary:Len", S=look), B=0)
    empty = g.op("EqualEqual_IntInt", A=g.pure("KismetStringLibrary:Len", S=saved), B=0)
    g.set("SessionSeed", name, me, comp)
    g.set("SessionLookSet", True, me, comp)
    established = g.branch(g.op("BooleanAND", A=empty, B=g.op("Not_PreBool", A=named)))
    fresh = g.pure(lib + ":NewPlayerLook", result="Code", Name=name)
    g.set("SessionLook", fresh, me, comp)
    g.ret(LookCode=fresh)
    g.exec = established
    match = g.op("BooleanAND",
                 A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=name, B=g.get("FaceChoiceName", sg_path, save)),
                 B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=saved, B=g.get("FaceChoiceCode", sg_path, save)))
    default = g.op("BooleanAND", A=named, B=g.op("BooleanOR", A=empty, B=g.op("Not_PreBool", A=match)))
    plain = g.pure("KismetStringLibrary:Replace", SourceString=saved, From="s9", To="")
    g.set("SessionLook", g.op("SelectString", A=look, B=plain, bPickA=default), me, comp)
    g.ret(LookCode=g.get("SessionLook", me, comp))
    g.fork(none, 900).ret(LookCode=saved)

    # Only the face list, its shuffle and the reset can switch portrait mode.
    # A preset, pasted code or clothing edit keeps the player's current mode.
    g, p = pp.function(bp, "WriteMirrorLook", [("Code", STRING), ("FaceSelected", BOOL)], [("Success", BOOL)])
    save = g.pure(lib + ":LoadSave", result="Save")
    comp, none = session(g)
    plain = g.pure("KismetStringLibrary:Replace", SourceString=p["Code"], From="s9", To="")
    name = g.get("PlayerName", sg_path, save)
    named = g.pure("KismetStringLibrary:Contains", SearchIn=name, Substring=part, bUseCase=False)
    current = g.pure(lib + ":GetLookCode", result="LookCode")
    mode = g.op("SelectString", A=p["Code"], B=current, bPickA=p["FaceSelected"])
    portrait = g.op("BooleanAND", A=named, B=g.pure("KismetStringLibrary:Contains", SearchIn=mode, Substring="s9"))
    edited = g.pure(lib + ":KeepOlofFace", result="Kept", Code=plain, Named=portrait)
    g.set("SessionLook", edited, me, comp)
    stored = g.pure("KismetStringLibrary:Replace", SourceString=edited, From="s9", To="")
    regular = g.op("BooleanAND", A=named, B=g.op("Not_PreBool", A=portrait))
    g.set("FaceChoiceName", g.op("SelectString", A=name, B="", bPickA=regular), sg_path, save)
    g.set("FaceChoiceCode", g.op("SelectString", A=stored, B="", bPickA=regular), sg_path, save)
    g.set("LookCode", stored, sg_path, save)
    g.ret(Success=g.pure(lib + ":WriteSave", result="Success", Save=save))
    # No player controller in editor fixtures. A raw write invalidates any old opt-out.
    g.exec = none
    for field in ("FaceChoiceName", "FaceChoiceCode"):
        g.set(field, "", sg_path, save)
    g.set("LookCode", plain, sg_path, save)
    g.ret(Success=g.pure(lib + ":WriteSave", result="Success", Save=save))

    g, p = pp.function(bp, "SetLookCode", [("LookCode", STRING)], [("Success", BOOL)])
    g.ret(Success=g.pure(lib + ":WriteMirrorLook", result="Success", Code=p["LookCode"], FaceSelected=False))

    # #3483: src/account.js look() and chosen(): the saved look, and whether its face was picked in the mirror
    g, _ = pp.function(bp, "AccountLook", [], [("Code", STRING), ("Chosen", BOOL)])
    save = g.pure(lib + ":LoadSave", result="Save")
    saved = g.get("LookCode", sg_path, save)
    picked = g.op("BooleanAND",
                  A=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerName", sg_path, save), B=g.get("FaceChoiceName", sg_path, save)),
                  B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=saved, B=g.get("FaceChoiceCode", sg_path, save)))
    g.ret(Code=saved, Chosen=g.op("BooleanAND", A=picked, B=g.op("Greater_IntInt", A=g.pure("KismetStringLibrary:Len", S=saved), B=0)))

    # #3483: src/account.js take(): the account's look and its face choice; the session's look is decided again from them
    g, p = pp.function(bp, "TakeAccountLook", [("Code", STRING), ("Chosen", BOOL)], [("Success", BOOL)])
    save = g.pure(lib + ":LoadSave", result="Save")
    comp, none = session(g)
    plain = g.pure("KismetStringLibrary:Replace", SourceString=p["Code"], From="s9", To="")
    g.set("FaceChoiceName", g.op("SelectString", A=g.get("PlayerName", sg_path, save), B="", bPickA=p["Chosen"]), sg_path, save)
    g.set("FaceChoiceCode", g.op("SelectString", A=plain, B="", bPickA=p["Chosen"]), sg_path, save)
    g.set("LookCode", plain, sg_path, save)
    g.set("SessionLookSet", False, me, comp)
    g.ret(Success=g.pure(lib + ":WriteSave", result="Success", Save=save))
    g.fork(none, 900).ret(Success=False)


def keep_olof_face(bp, pp, winter, born):
    """#3401: merge a validated, canonical web code with the portrait, without linking Save to avatar assets.
    See avatar-looks.json fields. u packs top/skin, q hat/age, x necklace/beard, p legs/makeup.
    Read only editable parts and rebuild in encoder order so hidden choices cannot leak in from a preset."""
    if winter != "011000103186c1u10q30v49s9":
        raise RuntimeError("Update the portrait digits and shared tags to match olof-drive.json")
    g, p = pp.function(bp, "KeepOlofFace", [("Code", STRING), ("Named", BOOL)], [("Kept", STRING)])
    src = p["Code"]
    other = g.branch(p["Named"])
    g.fork(other, 600).ret(Kept=src)
    string = "KismetStringLibrary:"

    def part(start, length):
        return g.pure(string + "GetSubstring", SourceString=src, StartIndex=start, Length=length)

    def append(a, b):
        return g.pure(string + "Concat_StrStr", A=a, B=b)

    # Seven- and nine-digit codes may omit height. Tags begin with a letter, which converts to zero.
    height = part(9, 3)
    cm = g.pure(string + "Conv_StringToInt", InString=height)
    keep_height = g.op("SelectString", A=height, B="", bPickA=g.op("GreaterEqual_IntInt", A=cm, B=100))
    # #3479: his years, except on a child's figure (shorter than AVATAR_HEIGHT.adult), where the web writes none
    child = g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=cm, B=100), B=g.op("Less_IntInt", A=cm, B=ADULT_CM))
    keep_height = append(keep_height, g.op("SelectString", A="", B=olof_years(g, born), bPickA=child))
    result = append(append(append(append("0", part(1, 3)), "00"), part(6, 1)), append("03", append(keep_height, "c1")))
    for tag in "ukagqfxizpm":
        if tag == "p":  # #3469: his own grey hair and brows like the hair (src/olof.js `grey`), after `z` as the encoder writes it
            result = append(result, "v49")
        at = g.pure(string + "FindSubstring", SearchIn=src, Substring=tag, bUseCase=True, bSearchFromEnd=True, StartPosition=-1)
        # Conv_StringToInt reads up to the next tag. Body build and neck accept explicit zero.
        digits = part(g.op("Add_IntInt", A=at, B=1), 3)
        number = g.pure(string + "Conv_StringToInt", InString=digits)
        value = g.op("SelectInt", A=number, B=0, bPickA=g.op("GreaterEqual_IntInt", A=at, B=0))
        # #3399: packed g carries both g and x, packed i includes the brow colour (locked).
        # ParseLook has already validated and canonicalised the input before the menu saves it.
        # #3469: a long code carries the grey hair in `k` (with the build and the neck) or in `a` (with the neck)
        if tag == "k":
            packed_k, both = g.op("GreaterEqual_IntInt", A=value, B=100), g.op("Subtract_IntInt", A=value, B=100)
            value = g.op("SelectInt", A=g.op("Percent_IntInt", A=both, B=9), B=value, bPickA=packed_k)
        elif tag == "a":
            alone = g.op("SelectInt", A=g.op("Percent_IntInt", A=g.op("Subtract_IntInt", A=value, B=100), B=9), B=value,
                         bPickA=g.op("GreaterEqual_IntInt", A=value, B=100))
            value = g.op("SelectInt", A=g.op("Percent_IntInt", A=g.op("Divide_IntInt", A=both, B=9), B=9), B=alone, bPickA=packed_k)
        if tag == "g":
            packed_g = g.op("GreaterEqual_IntInt", A=value, B=100)
            group = g.op("Subtract_IntInt", A=value, B=100)
            necklace = g.op("Divide_IntInt", A=group, B=25)
            earrings = g.op("Percent_IntInt", A=g.op("Divide_IntInt", A=group, B=5), B=5)
            glasses = g.op("Add_IntInt", A=g.op("Percent_IntInt", A=group, B=5),
                           B=g.op("Multiply_IntInt", A=earrings, B=10))
            value = g.op("SelectInt", A=glasses, B=value, bPickA=packed_g)
        elif tag == "x":
            value = g.op("SelectInt", A=necklace, B=value, bPickA=packed_g)
        elif tag == "i":
            ring = g.op("Divide_IntInt", A=g.op("Subtract_IntInt", A=value, B=100), B=8)
            value = g.op("SelectInt", A=ring, B=value, bPickA=g.op("GreaterEqual_IntInt", A=value, B=108))
        if tag == "q":  # #3470: with a hairstyle above it the hat is packed in fives
            low = g.op("Percent_IntInt", A=g.op("Subtract_IntInt", A=value, B=100), B=55)
            value = g.op("SelectInt", A=g.op("Percent_IntInt", A=low, B=5), B=value, bPickA=g.op("GreaterEqual_IntInt", A=value, B=155))
        if tag in "uqxp":
            value = g.op("Percent_IntInt", A=value, B=16 if tag == "u" else 10)
        if tag == "q":
            value = g.op("Add_IntInt", A=value, B=30)
        text = append(tag, g.pure(string + "Conv_IntToString", InInt=value))
        found = g.op("GreaterEqual_IntInt", A=at, B=0)
        include = (found if tag == "k" else
                   # the middle neck (4) is no tag of its own
                   g.op("BooleanAND", A=g.op("BooleanOR", A=found, B=packed_k), B=g.op("NotEqual_IntInt", A=value, B=4)) if tag == "a" else
                   g.op("GreaterEqual_IntInt", A=value, B=10 if tag == "u" else 1))
        result = append(result, g.op("SelectString", A=text, B="", bPickA=include))
    g.ret(Kept=append(result, "s9"))


def component_shell():
    """BPC_LundenSave with its variables, before BFL_LundenSave's look functions refer to them (#2837)."""
    bp = blueprint(COMPONENT, u.ActorComponent)
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, kind in COMPONENT_VARIABLES:
        if name not in have and not BP.add_member_variable(bp, name, kind):
            raise RuntimeError("Could not add the variable " + name)
    BP.compile_blueprint(bp)
    return bp


# #2624: several players ----------------------------------------------------------------------------------------------

def pg(bp, name, inputs=(), outputs=(), pure=False):
    import player_parts as pp
    return pp.function(bp, name, inputs, outputs, pure)


def registry_functions_head(bp, pl, lib):
    """SlotFor(Id, Legacy) and SlotName(): the slot of a player and of the active one. The first player (and every save
    from before the list) keeps LundenSave; the others get LundenSave-<id>."""
    import player_parts as pp
    g, p = pg(bp, "SlotFor", [("Id", STRING), ("Legacy", STRING)], [("Slot", STRING)], pure=True)
    old = g.op("BooleanOR", A=g.pure("KismetStringLibrary:IsEmpty", InString=p["Id"]),
               B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=p["Id"], B=p["Legacy"]))
    g.ret(Slot=g.op("SelectString", A=SLOT, B=g.pure("KismetStringLibrary:Concat_StrStr", A=SLOT + "-", B=p["Id"]), bPickA=old))
    BP.compile_blueprint(bp)
    g, _ = pg(bp, "SlotName", [], [("Slot", STRING)], pure=True)
    none = g.branch(g.pure("GameplayStatics:DoesSaveGameExist", SlotName=REGISTRY, UserIndex=USER))
    list_ = g.cast(g.pure("GameplayStatics:LoadGameFromSlot", SlotName=REGISTRY, UserIndex=USER), ["CastToSaveGame"], u.SaveGame.static_class(), pl)
    g.ret(Slot=g.pure(lib + ":SlotFor", result="Slot", Id=g.get("Active", pl.get_path_name(), list_), Legacy=g.get("Legacy", pl.get_path_name(), list_)))
    pp.Graph(g.g, none).ret(Slot=SLOT)
    BP.compile_blueprint(bp)


def registry_functions(bp, save_bp, players_bp, lib):
    """LoadPlayers() -> Players (made from the old save on first use), WritePlayers(Players), ListPlayers() -> Ids, Names,
    Active, SelectPlayer(Id) -> Done, CreatePlayer(Name) -> Id (an existing name, any case, gives its id, as the web),
    RemovePlayer(Id) -> Done (never the active player) and RenameInRegistry(Id, Name)."""
    import player_parts as pp
    from bestiary_store import build_remove
    sg, pl = save_bp.generated_class(), players_bp.generated_class()
    sp, pp_path = sg.get_path_name(), pl.get_path_name()
    ref = BP.get_object_reference_type(pl)

    g, p = pg(bp, "WritePlayers", [("Players", ref)], [("Success", BOOL)])
    g.ret(Success=g.pure("GameplayStatics:SaveGameToSlot", SaveGameObject=p["Players"], SlotName=REGISTRY, UserIndex=USER))
    BP.compile_blueprint(bp)

    g, _ = pg(bp, "LoadPlayers", [], [("Players", ref)])
    none = g.branch(g.pure("GameplayStatics:DoesSaveGameExist", SlotName=REGISTRY, UserIndex=USER))
    node = g.call("GameplayStatics:LoadGameFromSlot")
    g.step(node)
    pp.feed(node, "SlotName", REGISTRY)
    pp.feed(node, "UserIndex", USER)
    cast = g.g.create_node_from_name("Utilities|Casting|CastToSaveGame", u.Vector2D(0, 0), [])
    g.g.retarget_node_class(cast, u.SaveGame.static_class(), pl)
    g.step(cast)
    pp.link(pp.out(node, "ReturnValue"), pp.inp(cast, "Object"))
    # #3416: a pre-profile preference in the registry belongs only to the player active at upgrade.
    # This runs even if SelectPlayer is the first call. LoadSave/WriteSave use SlotName directly.
    current = pp.cast_out(cast)
    shared = g.get("Settings", pp_path, current)
    old_pref = g.node_of(MAP + "Map_Find", TargetMap=shared, Key=FURNITURE)
    g.fork(g.branch(pp.out(old_pref, "ReturnValue")), -400).ret(Players=current)
    active = pp.out(g.node_of(lib + ":LoadSave"), "Save")
    personal = g.get("Settings", sp, active)
    already = g.branch(g.op("Not_PreBool", A=g.pure(MAP + "Map_Contains", TargetMap=personal, Key=FURNITURE)))
    g.run(MAP + "Map_Add", TargetMap=personal, Key=FURNITURE, Value=pp.out(old_pref, "Value"))
    written = g.pure(lib + ":WriteSave", result="Success", Save=active)
    g.fork(g.branch(written), -400).ret(Players=current)
    remove = g.run(MAP + "Map_Remove", TargetMap=shared, Key=FURNITURE)
    pp.link(already, pp.inp(remove, "execute"))
    cleared = g.pure(lib + ":WritePlayers", result="Success", Players=current)
    retry = g.fork(g.branch(cleared), -400)
    # Keep SelectPlayer and ResetHome from committing if the registry could not be cleared.
    pref = retry.pure(MAP + "Map_Find", result="Value", TargetMap=personal, Key=FURNITURE)
    retry.run(MAP + "Map_Add", TargetMap=shared, Key=FURNITURE, Value=pref)
    retry.ret(Players=current)
    g.ret(Players=current)
    h = pp.Graph(g.g, none)
    h.y = 600
    merge = h.named("Utilities|FlowControl|Sequence")
    h.step(merge, exec_out="then_0")
    pp.link(pp.out(cast, "CastFailed"), pp.inp(merge, "execute"))
    made = h.node_of("GameplayStatics:CreateSaveGameObject", SaveGameClass=pp_path)
    fresh = h.cast(pp.out(made, "ReturnValue"), ["CastToSaveGame"], u.SaveGame.static_class(), pl)
    old = h.node_of(lib + ":LoadSave")
    first = pp.out(old, "Save")
    ident = h.get("PlayerId", sp, first)
    for field, src in (("Active", ident), ("Legacy", ident), ("Settings", h.get("Settings", sp, first))):
        h.set(field, src, pp_path, fresh)
    # The single-player slot already owns any personal key. Copy only shared settings into the list.
    h.run(MAP + "Map_Remove", TargetMap=h.get("Settings", pp_path, fresh), Key=FURNITURE)
    h.run("KismetArrayLibrary:Array_Add", TargetArray=h.get("Ids", pp_path, fresh), NewItem=h.get("PlayerId", sp, first))
    h.run("KismetArrayLibrary:Array_Add", TargetArray=h.get("Names", pp_path, fresh), NewItem=h.get("PlayerName", sp, first))
    h.run(lib + ":WritePlayers", Players=fresh)
    h.ret(Players=fresh)
    BP.compile_blueprint(bp)

    def players(h):
        return pp.out(h.node_of(lib + ":LoadPlayers"), "Players")

    g, _ = pg(bp, "ListPlayers", [], [("Ids", BP.get_array_type(STRING)), ("Names", BP.get_array_type(STRING)), ("Active", STRING)])
    them = players(g)
    g.ret(Ids=g.get("Ids", pp_path, them), Names=g.get("Names", pp_path, them), Active=g.get("Active", pp_path, them))

    g, p = pg(bp, "SelectPlayer", [("Id", STRING)], [("Done", BOOL)])
    them = players(g)
    missing = g.branch(g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("Ids", pp_path, them), ItemToFind=p["Id"]))
    # If writing the old player's preference failed, keep that player active for the retry.
    pending = g.pure(MAP + "Map_Contains", TargetMap=g.get("Settings", pp_path, them), Key=FURNITURE)
    g.fork(g.branch(g.op("Not_PreBool", A=pending)), -400).ret(Done=False)
    g.set("Active", p["Id"], pp_path, them)
    g.ret(Done=g.pure(lib + ":WritePlayers", result="Success", Players=them))
    pp.Graph(g.g, missing).ret(Done=False)

    g, p = pg(bp, "RenameInRegistry", [("Id", STRING), ("Name", STRING)])
    them = players(g)
    at = g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("Ids", pp_path, them), ItemToFind=p["Id"])
    g.branch(g.op("GreaterEqual_IntInt", A=at, B=0))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("Names", pp_path, them), Index=at, Item=p["Name"], bSizeToFit=False)
    g.run(lib + ":WritePlayers", Players=them)
    BP.compile_blueprint(bp)

    build_remove(bp)
    g, p = pg(bp, "RemovePlayer", [("Id", STRING)], [("Done", BOOL)])
    them = players(g)
    at = g.pure("KismetArrayLibrary:Array_Find", TargetArray=g.get("Ids", pp_path, them), ItemToFind=p["Id"])
    other = g.pure("KismetStringLibrary:NotEqual_StrStr", A=p["Id"], B=g.get("Active", pp_path, them))
    no = g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=at, B=0), B=other))
    remove_book = pp.out(g.node_of(lib + ":RemoveBestiary", Id=p["Id"]), "Done")
    g.fork(g.branch(remove_book), 700).ret(Done=False)
    g.run("GameplayStatics:DeleteGameInSlot", SlotName=g.pure(lib + ":SlotFor", result="Slot", Id=p["Id"], Legacy=g.get("Legacy", pp_path, them)),
          UserIndex=USER)
    from bestiary_store import canonical_profile
    profile, _ = canonical_profile(g, p["Id"])  # a legacy id that is no GUID has no such slots: the zero GUID's is absent
    for prefix in REMOVE_SLOTS:
        g.run("GameplayStatics:DeleteGameInSlot", SlotName=g.pure("KismetStringLibrary:Concat_StrStr", A=prefix, B=profile), UserIndex=USER)
    for field in ("Names", "Ids"):  # Names first: `at` is a pure Find in Ids, evaluated again at each use
        g.run("KismetArrayLibrary:Array_Remove", TargetArray=g.get(field, pp_path, them), IndexToRemove=at)
    g.run(lib + ":WritePlayers", Players=them)
    g.ret(Done=True)
    pp.Graph(g.g, no).ret(Done=False)

    g, p = pg(bp, "CreatePlayer", [("Name", STRING)], [("Id", STRING)])
    them = players(g)
    element, index, done = g.loop(g.get("Names", pp_path, them))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.pure("KismetStringLibrary:ToLower", SourceString=element), B=g.pure("KismetStringLibrary:ToLower", SourceString=p["Name"])))
    g.ret(Id=g.item(g.get("Ids", pp_path, them), index))
    h = pp.Graph(g.g, done)
    h.y = 700
    made = h.node_of("GameplayStatics:CreateSaveGameObject", SaveGameClass=sp)
    fresh = h.cast(pp.out(made, "ReturnValue"), ["CastToSaveGame"], u.SaveGame.static_class(), sg)
    new_id = pp.out(h.node_of(lib + ":NewPlayerId"), "Id")
    h.set("PlayerId", new_id, sp, fresh)
    h.set("PlayerName", p["Name"], sp, fresh)
    h.set("SaveVersion", VERSION, sp, fresh)
    ident = h.get("PlayerId", sp, fresh)
    h.run("GameplayStatics:SaveGameToSlot", SaveGameObject=fresh, UserIndex=USER,
          SlotName=h.pure(lib + ":SlotFor", result="Slot", Id=ident, Legacy=h.get("Legacy", pp_path, them)))
    h.run("KismetArrayLibrary:Array_Add", TargetArray=h.get("Ids", pp_path, them), NewItem=h.get("PlayerId", sp, fresh))
    h.run("KismetArrayLibrary:Array_Add", TargetArray=h.get("Names", pp_path, them), NewItem=p["Name"])
    h.run(lib + ":WritePlayers", Players=them)
    h.ret(Id=h.get("PlayerId", sp, fresh))
    BP.compile_blueprint(bp)


def settings_functions(bp, sg_path, pl_path, lib):
    """Keep the settings API. Furniture is personal (src/playerprofiles.js), sound stays shared."""
    import player_parts as pp

    def stores(g, key):
        players = pp.out(g.node_of(lib + ":LoadPlayers"), "Players")
        shared = g.fork(g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=key, B=FURNITURE)), 600)
        save = pp.out(g.node_of(lib + ":LoadSave"), "Save")
        yield g, g.get("Settings", sg_path, save), "WriteSave", {"Save": save}
        yield shared, shared.get("Settings", pl_path, players), "WritePlayers", {"Players": players}

    g, p = pg(bp, "GetSetting", [("Key", STRING), ("Default", STRING)], [("Value", STRING), ("Found", BOOL)])
    for h, settings, _, _args in stores(g, p["Key"]):
        find = h.node_of(MAP + "Map_Find", TargetMap=settings, Key=p["Key"])
        h.ret(Value=h.op("SelectString", A=pp.out(find, "Value"), B=p["Default"], bPickA=pp.out(find, "ReturnValue")),
              Found=pp.out(find, "ReturnValue"))
    g, p = pg(bp, "SetSetting", [("Key", STRING), ("Value", STRING)], [("Success", BOOL)])
    for h, settings, writer, args in stores(g, p["Key"]):
        h.run(MAP + "Map_Add", TargetMap=settings, Key=p["Key"], Value=p["Value"])
        h.ret(Success=h.pure(lib + ":" + writer, result="Success", **args))


def reset_function(bp, save_bp, pl_path, lib):
    """ResetHome() -> Success (#2625, the web's src/reset.js clearLocalHome): the active player's slot becomes a new save
    with only the RESET_KEEP fields of the old one, and the player's RESET_SLOTS go. Other players' slots, the player
    list (shared settings) and the bestiary are not touched. The caller restarts the map (the web reloads)."""
    import player_parts as pp
    from bestiary_store import canonical_profile
    sg = save_bp.generated_class()
    sp = sg.get_path_name()
    g, _ = pg(bp, "ResetHome", [], [("Success", BOOL)])
    # Consume any registry preference before reset, even when the menu has not read it yet.
    players = pp.out(g.node_of(lib + ":LoadPlayers"), "Players")
    pending = g.pure(MAP + "Map_Contains", TargetMap=g.get("Settings", pl_path, players), Key=FURNITURE)
    g.fork(g.branch(g.op("Not_PreBool", A=pending)), -400).ret(Success=False)
    old = pp.out(g.node_of(lib + ":LoadSave"), "Save")
    made = g.node_of("GameplayStatics:CreateSaveGameObject", SaveGameClass=sp)
    fresh = g.cast(pp.out(made, "ReturnValue"), ["CastToSaveGame"], u.SaveGame.static_class(), sg)
    for field in RESET_KEEP:
        g.set(field, g.get(field, sp, old), sp, fresh)
    g.run(MAP + "Map_Remove", TargetMap=g.get("Settings", sp, fresh), Key=FURNITURE)
    written = pp.out(g.node_of(lib + ":WriteSave", Save=fresh), "Success")
    profile, valid = canonical_profile(g, g.get("PlayerId", sp, old))
    skip = g.branch(valid)  # a legacy id that is no GUID has no such slots
    for prefix in RESET_SLOTS:
        g.run("GameplayStatics:DeleteGameInSlot", SlotName=g.pure("KismetStringLibrary:Concat_StrStr", A=prefix, B=profile), UserIndex=USER)
    g.ret(Success=written)
    g.fork(skip, 700).ret(Success=written)
    BP.compile_blueprint(bp)


# BPC_LundenSave -----------------------------------------------------------------------------------------------------

def component(save_bp):
    bp = blueprint(COMPONENT, u.ActorComponent)
    remove_functions(bp, COMPONENT_FUNCTIONS)  # also clears the event graph, including a new Blueprint's ghost events
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, kind in COMPONENT_VARIABLES:
        if name not in have and not BP.add_member_variable(bp, name, kind):
            raise RuntimeError("Could not add the variable " + name)
    BP.compile_blueprint(bp)
    sg_path = save_bp.generated_class().get_path_name()
    lib = class_path(LIBRARY)
    me = bp.generated_class().get_path_name()
    controller_pin = "AsPlayer Controller"

    def owner_controller(g, after):
        owner = g.call("ActorComponent:GetOwner", 250, 200)
        cast = g.cast(u.PlayerController.static_class(), 500, 0)
        link(after, inp(cast, "execute"))
        link(out(owner, "ReturnValue"), inp(cast, "Object"))
        pawn = g.call("Controller:K2_GetPawn", 750, 250)
        link(out(cast, controller_pin), inp(pawn, "self"))
        valid = g.call("KismetSystemLibrary:IsValid", 1000, 250)
        link(out(pawn, "ReturnValue"), inp(valid, "Object"))
        branch = g.branch(1000, 0)
        link(out(cast, "then"), inp(branch, "execute"))
        link(out(valid, "ReturnValue"), inp(branch, "Condition"))
        return cast, pawn, branch

    def answer(g, pin, name, text, x, y):
        node = g.ret(x, y)
        link(pin, inp(node, "execute"))
        value(node, name, text)

    # RestorePlace() -> Restored: the saved place and facing, when the save was made on this map
    g, _, result = function(bp, "RestorePlace", [], [("Restored", BOOL)])
    cast, pawn, has_pawn = owner_controller(g, start(g))
    answer(g, out(cast, "CastFailed"), "Restored", "false", 750, -250)
    answer(g, out(has_pawn, "else"), "Restored", "false", 1250, 250)
    load = g.call(lib + ":LoadSave", 1250, 0)
    link(out(has_pawn, "then"), inp(load, "execute"))
    saved_map = g.get("PlaceMap", sg_path, 1250, 400)
    link(out(load, "Save"), inp(saved_map, "self"))
    here = g.call("GameplayStatics:GetCurrentLevelName", 1250, 550)
    same = g.call("KismetStringLibrary:EqualEqual_StrStr", 1500, 400)
    link(out(saved_map, "PlaceMap"), inp(same, "A"))
    link(out(here, "ReturnValue"), inp(same, "B"))
    known = g.call("KismetStringLibrary:IsEmpty", 1500, 600)
    link(out(saved_map, "PlaceMap"), inp(known, "InString"))
    unknown = g.call("KismetMathLibrary:Not_PreBool", 1700, 600)
    link(out(known, "ReturnValue"), inp(unknown, "A"))
    usable = g.call("KismetMathLibrary:BooleanAND", 1900, 450)
    link(out(same, "ReturnValue"), inp(usable, "A"))
    link(out(unknown, "ReturnValue"), inp(usable, "B"))
    link(out(load, "then"), inp(here, "execute"))
    here_branch = g.branch(1900, 0)
    link(out(here, "then"), inp(here_branch, "execute"))
    link(out(usable, "ReturnValue"), inp(here_branch, "Condition"))
    answer(g, out(here_branch, "else"), "Restored", "false", 2150, 300)
    where = g.get("PlaceLocation", sg_path, 1900, 750)
    link(out(load, "Save"), inp(where, "self"))
    facing = g.get("PlaceRotation", sg_path, 1900, 900)
    link(out(load, "Save"), inp(facing, "self"))
    split = g.call("KismetMathLibrary:BreakRotator", 2150, 900)
    link(out(facing, "PlaceRotation"), inp(split, "InRot"))
    body = g.call("KismetMathLibrary:MakeRotator", 2400, 900)  # the body turns with the yaw only; the view keeps pitch
    link(out(split, "Yaw"), inp(body, "Yaw"))
    # K2_TeleportTo checks the capsule there and moves it to the nearest free spot (or refuses) if something stands
    # where the player stood when the save was made
    move = g.call("Actor:K2_TeleportTo", 2150, 0)
    link(out(here_branch, "then"), inp(move, "execute"))
    link(out(pawn, "ReturnValue"), inp(move, "self"))
    link(out(where, "PlaceLocation"), inp(move, "DestLocation"))
    link(out(body, "ReturnValue"), inp(move, "DestRotation"))
    look = g.call("Controller:SetControlRotation", 2450, 0)
    link(out(move, "then"), inp(look, "execute"))
    link(out(cast, controller_pin), inp(look, "self"))
    link(out(facing, "PlaceRotation"), inp(look, "NewRotation"))
    g.at(result, 2750, 0)
    link(out(look, "then"), inp(result, "execute"))
    link(out(move, "ReturnValue"), inp(result, "Restored"))

    # #3446: UE can detach the pawn before the controller's components receive EndPlay.
    # Keep only values from the completed frame. No save object, file access or player lookup per tick.
    import player_parts as pp
    g, _ = pp.function(bp, "RememberPlace", [], [("Found", BOOL)])
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    pawn = g.pure("Controller:K2_GetPawn", pc)
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn)), 500).ret(Found=False)
    g.set("LastPosition", g.pure("Actor:K2_GetActorLocation", pawn))
    g.set("LastFacing", g.pure("Controller:GetControlRotation", pc))
    g.set("HasPlace", True)
    g.ret(Found=True)

    # Re-read the current slot, preserving changes made since the last timer. Selecting another
    # player changes the active slot before the old map closes. Never transfer its coordinates.
    g, _ = pp.function(bp, "WritePlace", [], [("Saved", BOOL)])
    g.fork(g.branch(g.get("HasPlace")), 500).ret(Saved=False)
    current = g.pure(lib + ":LoadSave", result="Save")
    same = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlaceOwner"), B=g.get("PlayerId", sg_path, current))
    g.fork(g.branch(same), 500).ret(Saved=False)
    for field, key in (("PlaceMap", "LastMap"), ("PlaceLocation", "LastPosition"), ("PlaceRotation", "LastFacing")):
        g.set(field, g.get(key), sg_path, current)
    g.ret(Saved=g.pure(lib + ":WriteSave", result="Success", Save=current))

    # Live autosaves and the public test hook still require a possessed pawn.
    g, _ = pp.function(bp, "SavePlace", [], [("Saved", BOOL)])
    g.fork(g.branch(g.pure(me + ":RememberPlace", result="Found")), 500).ret(Saved=False)
    g.ret(Saved=g.pure(me + ":WritePlace", result="Saved"))
    BP.compile_blueprint(bp)

    # AutoSave(): the timer target (a timer function takes no parameters and returns nothing)
    g, _, _ = function(bp, "AutoSave", [], [])
    saver = g.call(me + ":SavePlace", 250, 0)
    link(start(g), inp(saver, "execute"))

    # TryRestore(): once a pawn is possessed, apply the save and remember the resulting
    # position. The map and profile belong to this session, even during world teardown.
    g, _ = pp.function(bp, "TryRestore")
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.pure("Controller:K2_GetPawn", pc)))
    g.run(me + ":RestorePlace")
    g.set("PlaceOwner", g.pure(lib + ":GetPlayerId", result="PlayerId"))
    g.set("LastMap", g.pure("GameplayStatics:GetCurrentLevelName", bRemovePrefixString=True))
    g.run(me + ":RememberPlace")
    g.set("Restored", True)
    g.run("KismetSystemLibrary:K2_ClearTimer", FunctionName="TryRestore")
    g.run("KismetSystemLibrary:K2_SetTimer", FunctionName="AutoSave", Time=g.get("SaveIntervalSeconds"), bLooping=True)
    BP.compile_blueprint(bp)

    # #3483 TakePlace(Feet, View) -> Placed: the account's place, written into this player's slot and restored as any saved
    # place, so K2_TeleportTo finds the nearest free spot or refuses. Called after Restored (account_sync.py).
    g, p = pp.function(bp, "TakePlace", [("Feet", SAVE_VARIABLES["PlaceLocation"]), ("View", SAVE_VARIABLES["PlaceRotation"])], [("Placed", BOOL)])
    g.fork(g.branch(g.get("Restored")), 500).ret(Placed=False)
    pc = g.cast(g.pure("ActorComponent:GetOwner"), ["CastToPlayerController"], u.PlayerController.static_class())
    who = g.cast(g.pure("Controller:K2_GetPawn", pc), ["CastToCharacter"], u.Character.static_class())
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=g.get("CapsuleComponent", "/Script/Engine.Character", who))
    current = g.pure(lib + ":LoadSave", result="Save")
    same = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlaceOwner"), B=g.get("PlayerId", sg_path, current))
    g.fork(g.branch(same), 700).ret(Placed=False)
    g.set("PlaceMap", g.get("LastMap"), sg_path, current)
    g.set("PlaceLocation", g.op("Add_VectorVector", A=p["Feet"], B=g.op("MakeVector", X=0, Y=0,
          Z=g.op("Add_DoubleDouble", A=half, B=FEET_CLEARANCE))), sg_path, current)
    g.set("PlaceRotation", p["View"], sg_path, current)
    g.run(lib + ":WriteSave", Save=current)
    placed = g.node_of(me + ":RestorePlace")
    g.run(me + ":RememberPlace")
    g.ret(Placed=out(placed, "Restored"))

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":TryRestore")
    g.branch(g.op("Not_PreBool", A=g.get("Restored")))
    g.run("KismetSystemLibrary:K2_SetTimer", FunctionName="TryRestore", Time=g.get("RetrySeconds"), bLooping=True)

    pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    g.branch(g.get("Restored"))
    g.run(me + ":RememberPlace")

    # ResetHome clears Restored. Prefer a live pawn if still available, including a final turn before pause.
    pp.event(g, bp, "AddEvent|EventEndPlay", "ReceiveEndPlay", 1200)
    g.branch(g.get("Restored"))
    live = g.pure(me + ":RememberPlace", result="Found")
    saved = g.pure(me + ":WritePlace", result="Saved")
    # Development-only diagnostic for the real window-close path. No profile or position data.
    route = g.op("SelectString", A="live", B="last frame", bPickA=live)
    status = g.op("SelectString", A="saved", B="skipped or failed", bPickA=saved)
    text = g.pure("KismetStringLibrary:Concat_StrStr", A="LUNDEN_END_PLACE ", B=route)
    text = g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=" ")
    g.run("KismetSystemLibrary:PrintString", InString=g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=status),
          bPrintToScreen=False, bPrintToLog=True)

    compiled(bp, COMPONENT_FUNCTIONS + ("EventGraph",))
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("SaveIntervalSeconds", SAVE_INTERVAL)
    default.set_editor_property("RetrySeconds", RETRY)
    default.set_editor_property("Restored", False)
    tick = default.get_editor_property("primary_component_tick")
    tick.set_editor_property("start_with_tick_enabled", True)
    tick.set_editor_property("tick_group", u.TickingGroup.TG_POST_UPDATE_WORK)
    default.set_editor_property("primary_component_tick", tick)
    default.set_editor_property("SessionLook", "")
    default.set_editor_property("SessionSeed", "")
    default.set_editor_property("SessionLookSet", False)
    return bp


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()} (is its .uasset locked with git lfs lock?)")


def v0_fixture(target):
    """The frozen save of the layout before SaveVersion and PlayerId: written with the current class but only the
    fields version 0 had, which serializes exactly as a version-0 build would (defaults are not stored)."""
    sg = u.load_class(None, class_path(SAVE))
    save_obj = u.GameplayStatics.create_save_game_object(sg)
    save_obj.set_editor_properties({
        "PlayerName": "Gammal sparfil", "LookCode": "v0-look-2288", "PlaceMap": "L_Lunden",
        "PlaceLocation": u.Vector(123.4, -567.8, 92.5), "PlaceRotation": u.Rotator(roll=0.0, pitch=-12.5, yaw=37.25)})
    slot = "build-save-v0-fixture"
    if not u.GameplayStatics.save_game_to_slot(save_obj, slot, USER):
        raise RuntimeError("Could not write the v0 fixture")
    written = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SaveGames" / (slot + ".sav")
    data = written.read_bytes()
    for absent in (b"SaveVersion", b"PlayerId", b"Settings"):
        if absent in data:
            raise RuntimeError(f"The v0 fixture stores {absent.decode()}: its default must be the empty value")
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(written, target)
    written.unlink()
    u.log(f"LUNDEN_SAVE v0 fixture {target}: {len(data)} bytes, sha256 {hashlib.sha256(data).hexdigest()}")


def main(argv):
    if "--v0-fixture" in argv:
        v0_fixture(argv[argv.index("--v0-fixture") + 1])
        u.log("LUNDEN_SAVE_OK")
        return
    sources = (Path(__file__), Path(__file__).with_name("bestiary_store.py"),
               Path(__file__).with_name("wind_sim.py"), START_LOOK, START_RULE)
    spec = hashlib.sha256("".join(path.read_text(encoding="utf-8") for path in sources).encode()).hexdigest()
    present = all(ASSETS.does_asset_exist(p) for p in (SAVE, PLAYERS, LIBRARY, COMPONENT))
    stored = ASSETS.get_metadata_tag(ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
    if "--check" in argv:
        if stored != spec:
            raise RuntimeError(f"{DIR} is not built by this script (stored {stored[:16]}, want {spec[:16]})")
        u.log(f"LUNDEN_SAVE {DIR}: check passed, spec {spec[:16]}")
    elif stored == spec and "--force" not in argv:
        u.log(f"LUNDEN_SAVE {DIR}: unchanged, nothing saved; spec {spec[:16]}")
    else:
        save_bp = save_class()
        save(save_bp)
        players_bp = players_class()
        save(players_bp)
        component_shell()
        lib = library(save_bp, players_bp)
        save(lib)
        comp = component(save_bp)
        ASSETS.set_metadata_tag(comp, SPEC_TAG, spec)
        save(comp)
        u.log(f"LUNDEN_SAVE {DIR}: saved SG_LundenSave, BFL_LundenSave, BPC_LundenSave; version {VERSION}; spec {spec[:16]}")
    u.log("LUNDEN_SAVE_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
