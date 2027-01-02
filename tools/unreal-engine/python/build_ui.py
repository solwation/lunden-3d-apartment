"""#2286: the start and pause menu, the settings, the compass and the frame-rate display, /Game/Lunden/UI/, built
headless from this script.

Web sources: index.html #overlay (start menu) and #settings-dialog, src/menusettings.js, src/qualitysetting.js
(QUALITY.names), src/compass.js (bearing = DAY.planNorth - yaw), src/fps.js (HUD_FPS.everyMs windows).

Assets (one owner, #2286):
  UI/BFL_LundenSettings  Function library: reads the settings from the #2288 save slot (BFL_LundenSave.GetSetting) and
                         applies them: ApplyGraphics (scalability level, window mode, resolution, VSync #3317), ApplyMouse(Controller) (look
                         speed on BP_LundenPlayer, inverted pitch through IMC_LundenInvertY), ApplyVolumes (sound-mix
                         overrides from ui-extensions.json `volumes`); ReadNumber, ReadFlag, QualityName,
                         ResolutionOptions, BaseLookDegrees (the export's spawn.player.mouseSens in degrees).
  UI/WBP_LundenHud       Aim dot, compass, frame rate, online visitors, interaction prompt, and measuring.
                        Bearing = PlanNorth + 90 + control yaw: the
                         web's planNorth - yaw with the web yaw = -90 - Unreal yaw (tools/unreal-engine/coordinates.mjs).
                         PlanNorth is the export's site.planNorthDeg.
  UI/WBP_LundenMenu      Start and pause menu with the web's look (#3122, menu_look.py: the widgets; here: the graphs), and
                         its dialogs: settings (graphics level or Auto, frame target, resolution, frame rate, mouse speed,
                         inverted mouse, one slider per volume row), privacy and controls. Open(Start) pauses the game and gives the menu the mouse and
                         keyboard; Close() saves the name and gives control back. Esc (OnKeyDown) goes back one step.
  UI/BPC_LundenUI        ActorComponent on BP_LundenPlayerController (player-extensions.json row UI): creates both
                         widgets, applies the saved settings, opens the start menu (not under automation, see
                         StartMenuWanted), opens the pause menu on IA_LundenMenu (Esc), and wires the gameplay keys.
  UI/SM_LundenVolumes    SoundMix that carries the volume overrides.
  UI/Input/IA_LundenMenu, IMC_LundenUI (Esc, Q), IMC_LundenInvertY (MouseY -> #2284's IA_LundenLookY,
                         negated, priority 1)

Settings keys in the save slot (strings, BFL_LundenSave.SetSetting writes at once):
  graphics.mode auto/manual (#2525; absent: manual when graphics.quality is saved, else auto), graphics.quality 0..4
  (the manual level: Lägsta, Låg, Medel, Hög, Ultra = Unreal scalability Low..Cinematic), graphics.auto 0..3 (the level
  Auto chose last; written by Auto only), graphics.fps 30/60 (Auto's frame target, default 60), graphics.resolution "WxH",
  graphics.window fullscreen/windowed (#3136 Skärm: Helskärm/Fönster; F11 and Alt+Enter update it),
  hud.fps true/false (default true), mouse.sensitivity (factor of the web's look speed,
  default 1), mouse.invertY true/false, and one key per ui-extensions.json `volumes` row (0..1, default 1).

Extension lists (tools/unreal-engine/ui-extensions.json, format owned by #2286): `menuButtons` rows add a button to the
menu (`place`: start, player, more or settings) that opens their widget class over it (#2291 appearance); `volumes` rows add a slider and, when the
row names a soundClass, a SoundMix override for it (#2287 audio). A changed list rebuilds the UI.

Build build_network.py before this UI so the pawn supplies OnlineVisitors, and build_menu_fonts.py (whole editor) for the fonts.
Run (Windows checkout; lock every UI/*.uasset that exists first: git lfs lock unreal/Lunden/Content/Lunden/UI/...):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_ui.py [<measurements.json>] [--force | --check]
A run whose inputs (this script, menu_look.py and ui-art/, ui-extensions.json, the privacy text, the export values) match UI/build-stamp.json (and Lunden.SpecHash on
BPC_LundenUI) saves nothing; --check fails when an asset is missing or was built from other inputs. A widget tree cannot
be cleared from Python and an asset deleted in a session cannot be created again in it, so a rebuild takes two runs: the
first removes the four Blueprint files and logs LUNDEN_UI_RUN_AGAIN, the second builds them from nothing. Input assets
and the sound mix are only created when missing; a run that creates an input action also ends with LUNDEN_UI_RUN_AGAIN,
because Unreal lists a new input action's event node only after an editor restart.
Logs LUNDEN_UI_OK.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import boards_bridge  # noqa: E402
import menu_look  # noqa: E402
import furniture_visibility  # noqa: E402
import menu_portraits  # noqa: E402
from build_pilot_doors import DOOR, interaction_target  # noqa: E402
from privacy_content import windows_privacy  # noqa: E402

REPO = Path(__file__).resolve().parents[3]
DIR = "/Game/Lunden/UI"
INPUT = DIR + "/Input"
LIBRARY = DIR + "/BFL_LundenSettings"
HUD = DIR + "/WBP_LundenHud"
MENU = DIR + "/WBP_LundenMenu"
COMPONENT = DIR + "/BPC_LundenUI"
MIX = DIR + "/SM_LundenVolumes"
IA_MENU = INPUT + "/IA_LundenMenu"
IA_MEASURE = INPUT + "/IA_LundenMeasure"
IA_MEASURE_PICK = INPUT + "/IA_LundenMeasurePick"
IA_MEASURE_SUPPRESS_USE = INPUT + "/IA_LundenMeasureSuppressUse"
IMC_UI = INPUT + "/IMC_LundenUI"
IMC_MEASURE = INPUT + "/IMC_LundenMeasure"
IMC_INVERT = INPUT + "/IMC_LundenInvertY"
LOOK_Y = "/Game/Lunden/Player/Input/IA_LundenLookY"
PLAYER = "/Game/Lunden/Player/BP_LundenPlayer"
NETWORK = "/Game/Lunden/Network/BPC_LundenNetwork"
SAVE_LIBRARY = "/Game/Lunden/Save/BFL_LundenSave"
GAMEPAD = "/Game/Lunden/Player/BPC_LundenGamepad"
REST = "/Game/Lunden/Player/BPC_LundenRest"
BED_CARE = "/Game/Lunden/BedCare/BPC_LundenBedCare"  # #2652, build_bedcare.py
DRAWINGS = "/Game/Lunden/Drawings/BPC_LundenDrawings"  # #3135: the desk sheet, before the desk chair
HAND = "/Game/Lunden/Player/BPC_LundenHand"
PEER = "/Game/Lunden/Network/BP_LundenPeer"
CAT = "/Game/Lunden/Cats/BP_LundenIndoorCat"
CAT_LIFT, CAT_RADIUS = 18.0, 24.0  # cm: build_indoor_cats.py AIM_LIFT, AIM_RADIUS
PAD_TAG = "Lunden.Pad"  # #2816: build_gamepad.py PAD_TAG, on the pawn's gamepad component while the pad was used last
SPEC_TAG = "Lunden.SpecHash"
BLUEPRINTS = (LIBRARY, HUD, MENU, COMPONENT)
STAMP = REPO / "unreal/Lunden/Content/Lunden/UI/build-stamp.json"  # the inputs' hash, readable without loading assets

QUALITY_NAMES = ["Lägsta", "Låg", "Medel", "Hög", "Ultra"]  # src/config.js QUALITY.names, index = Unreal scalability
AUTO_TOP = 3  # #2525: Auto stays within Lägsta..Hög; Ultra (Cinematic) is a manual choice only (src/quality.js `max`, #1512)
FPS_TARGETS = (60, 30)  # #2525: the saved frame target, default first (src/quality.js `target`)
# #2525: Auto's regulator, src/config.js QUALITY.auto (all *guess* there too; relative to the target's budget 1/fps s).
# Unreal differences: the window is judged by its MEAN frame time with single frames over IGNORE_OVER left out (Blueprint
# has no float sort for the web's median), and there is one knob (overall scalability), so the web's CPU/GPU step kinds
# and its response check are not ported. A failed trial blocks the next step up for BACKOFF s, doubling to BACKOFF_MAX.
AUTO = {"window": 1.0, "over": 1.3, "hitch": 3.0, "hitchShare": 0.2, "downAfter": 2, "headroom": 1.1, "upAfter": 5,
        "blocked": 20.0, "settle": 0.6, "trialWindows": 3, "backoff": 60.0, "backoffMax": 600.0}
IGNORE_OVER = 0.25  # s: a longer frame is a stall (loading, a pause), not a frame rate: src/config.js QUALITY.ignoreOver
PROMPT_EVERY = 0.1  # seconds between interaction traces while playing
FPS_EVERY = 0.5  # seconds per frame-rate window: src/config.js HUD_FPS.everyMs
SENSITIVITY = (0.25, 3.0, 0.05)  # mouse speed factor slider min, max, step (assumption: the web has no such setting)
INVERT_PRIORITY = 1  # above IMC_LundenPlayer (0): the higher context consumes MouseY for IA_LundenLookY
UI_PRIORITY = 2
MEASURE_PRIORITY = 3
MEASURE_REACH_CM = 10000.0  # src/measure.js, Raycaster.far in metres
WATCH_SECONDS = 0.25  # how often BPC_LundenUI checks for a new pawn to give the mouse settings to
SUPPRESS = ("-run=", "Automation RunTests", "-LundenNoStartMenu")  # command lines that get no start menu (see below)

# Colours of the HUD (the menu's are in menu_look.py)
INK = (0.012, 0.03, 0.045, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)
RED = (0.75, 0.05, 0.04, 1.0)
RING, RING_GAP = 3, 3  # px, the focus ring (#2817) as the web's .welcome :focus-visible: outline 3px solid #ac7840, a gap to the widget
LINKS = {"BtnMusic": "https://solwation.github.io/lunden-3d-apartment/music/", "BtnWeather": "https://open-meteo.com/"}  # .welcome-foot
# WBP_LundenMenu.Pages: 0 the start / pause page itself, 1 settings, 2 privacy, 3 controls

ASSETS = u.EditorAssetLibrary
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
WIDGETS = u.EditorUtilityLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
INT = BP.get_basic_type_by_name("int")
BOOL = BP.get_basic_type_by_name("bool")
REAL = BP.get_basic_type_by_name("real")
STRING = BP.get_basic_type_by_name("string")


def class_path(path):
    return f"{path}.{path.rsplit('/', 1)[1]}_C"


# Graph helpers (as build_save.py) ------------------------------------------------------------------------------------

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
    found = [p for p in BP.list_output_pins(node) if str(p.get_pin_name()).startswith("As")]
    if len(found) != 1:
        raise RuntimeError(f"{node.get_name()}: no single As output in {pins(node, BP.list_output_pins)}")
    return found[0]


class Graph:
    """Places nodes left to right and chains exec pins: `step(node)` links the last exec output to the node."""

    def __init__(self, editor, entry=None):
        self.g = editor
        self.x = 250
        self.y = 0
        self.exec = entry  # the exec output the next step() continues from

    def at(self, node, x=None, y=None):
        if not node:
            raise RuntimeError("Could not create a node")
        if x is None:
            x, self.x = self.x, self.x + 300
        BP.set_node_pos(node, u.IntPoint(x, self.y + 220 if y is None else y))
        return node

    def call(self, path, *, x=None, y=None):
        full = path if path.startswith("/") else "/Script/Engine." + path
        node = self.g.add_call_function_node(full)
        if not node:
            raise RuntimeError("Could not create a call to " + full)
        return self.at(node, x, y)

    def named(self, name, *, x=None, y=None):
        return self.at(self.g.create_node_from_name(name, u.Vector2D(0, 0), []), x, y)

    def get(self, name, owner=None):
        node = self.g.add_get_member_variable_node(name, owner) if owner else self.g.add_get_member_variable_node(name)
        return out(self.at(node), name)

    def step(self, node, exec_in="execute", exec_out="then"):
        if self.exec is not None:
            link(self.exec, inp(node, exec_in))
        self.exec = out(node, exec_out) if exec_out else None
        BP.set_node_pos(node, u.IntPoint(self.x, self.y))
        self.x += 300
        return node

    def set(self, name, source, owner=None, target=None):
        node = self.g.add_set_member_variable_node(name, owner) if owner else self.g.add_set_member_variable_node(name)
        self.step(node)
        feed(node, name, source)
        if target is not None:
            link(target, inp(node, "self"))
        return node

    def run(self, path, target=None, **args):
        """An exec call in the chain with inputs (a pin or a literal each)."""
        node = self.call(path)
        self.step(node)
        if target is not None:
            link(target, inp(node, "self"))
        feed_all(node, args)
        return node

    def pure(self, path, target=None, result="ReturnValue", **args):
        """A call used for its value; an impure one (with an exec input) is stepped into the chain right here."""
        node = self.call(path)
        if "execute" in pins(node, BP.list_input_pins):
            self.step(node)
        if target is not None:
            link(target, inp(node, "self"))
        feed_all(node, args)
        return out(node, result)

    def cast(self, start_name, native, cls=None):
        """An exec Cast To node: `start_name` is the native cast ("CastToCharacter"), retargeted to `cls` if given."""
        node = self.g.create_node_from_name("Utilities|Casting|" + start_name, u.Vector2D(0, 0), [])
        if not node:
            raise RuntimeError("Could not create " + start_name)
        if cls is not None and not self.g.retarget_node_class(node, native, cls):
            raise RuntimeError(f"Could not retarget {start_name} to {cls.get_name()}")
        return node

    def branch(self, condition):
        """A Branch in the chain; continues on True and returns the False exec output."""
        node = self.g.add_branch_node()
        self.step(node)
        feed(node, "Condition", condition)
        return out(node, "else")

    def ret(self, result, **values):
        self.step(result, exec_out=None)
        for name, source in values.items():
            feed(result, name, source)


def either(node, names, find):
    for name in names:
        pin = find(node, name)
        if pin.is_valid():
            return pin
    raise RuntimeError(f"{node.get_name()} has none of the pins {names}: in {pins(node, BP.list_input_pins)}, "
                       f"out {pins(node, BP.list_output_pins)}")


def feed_all(node, args):
    """Links first, literals after: a promotable operator (Add, Subtract ...) types its pins from the links."""
    for name, source in sorted(args.items(), key=lambda item: not isinstance(item[1], u.BlueprintGraphPin)):
        feed(node, name, source)


def feed(node, name, source):
    if isinstance(source, u.BlueprintGraphPin):
        link(source, inp(node, name))
    elif isinstance(source, bool):
        value(node, name, "true" if source else "false")
    else:
        value(node, name, source)


def function(bp, name, inputs=(), outputs=(), pure=False):
    """A new function graph; returns (Graph chained from the entry, entry pins by name, result node or None).
    Compiles first, so the functions made so far can be called from the new one."""
    BP.compile_blueprint(bp)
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
    return Graph(editor, editor.find_graph_entry_pin()), params, result


def events(bp):
    BP.compile_blueprint(bp)
    return Graph(GRAPH.get_graph_editor_by_name(bp, "EventGraph"))


def event(g, bp, name, override, y):
    node = g.g.create_node_from_name(name, u.Vector2D(0, y), []) or BP.add_event_override(bp, override, u.IntPoint(0, y))
    if not node:
        raise RuntimeError("Could not create the event " + name)
    BP.set_node_pos(node, u.IntPoint(0, y))
    g.x, g.y, g.exec = 300, y, out(node, "then")
    return node


def text(g, source):
    """A Text pin from a string pin or literal."""
    return g.pure("KismetTextLibrary:Conv_StringToText", InString=source)


def concat(g, *parts):
    joined = parts[0]
    for part in parts[1:]:
        joined = g.pure("KismetStringLibrary:Concat_StrStr", A=joined, B=part)
    return joined


def number_text(g, source, digits):
    """A real as a string with `digits` decimals in the player's culture (Swedish: a decimal comma)."""
    t = g.pure("KismetTextLibrary:Conv_DoubleToText", Value=source, RoundingMode="HalfToEven", bAlwaysSign=False,
               bUseGrouping=False, MinimumIntegralDigits=1, MaximumIntegralDigits=324,
               MinimumFractionalDigits=digits, MaximumFractionalDigits=digits)
    return g.pure("KismetTextLibrary:Conv_TextToString", InText=t)


def select_string(g, condition, yes, no):
    return g.pure("KismetMathLibrary:SelectString", A=yes, B=no, bPickA=condition)


def compiled(bp):
    BP.compile_blueprint(bp)
    broken = []
    for name in BP.list_graph_names(bp):
        editor = GRAPH.get_graph_editor_by_name(bp, str(name))
        if editor:
            broken += [f"{name}: {n.get_name()} ({BP.get_node_title(n)})" for n in editor.list_nodes_with_errors()]
    if broken:
        raise RuntimeError(f"{bp.get_name()} failed to compile: " + ", ".join(broken))


def save(asset):
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"Could not save {asset.get_path_name()} (is its .uasset locked with git lfs lock?)")


def create(path, kind, factory):
    folder, name = path.rsplit("/", 1)
    asset = TOOLS.create_asset(name, folder, kind, factory)
    if not asset:
        raise RuntimeError("Could not create " + path)
    return asset


def blueprint(path, parent):
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    return create(path, u.Blueprint, factory)


def widget_blueprint(path):
    factory = u.WidgetBlueprintFactory()
    factory.set_editor_property("parent_class", u.UserWidget)
    return create(path, u.WidgetBlueprint, factory)


def variables(bp, spec):
    for name, kind in spec.items():
        if not BP.add_member_variable(bp, name, kind):
            raise RuntimeError(f"Could not add the variable {bp.get_name()}.{name}")
    BP.compile_blueprint(bp)


def linear(rgba):
    return u.LinearColor(*rgba)


def slate(rgba):
    color = u.SlateColor()
    color.set_editor_property("specified_color", linear(rgba))
    return color


# Inputs and data ------------------------------------------------------------------------------------------------------

def load_extensions(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("formatVersion") != 1:
        raise RuntimeError(f"{path}: formatVersion {data.get('formatVersion')} is not 1")
    names = set()
    for row in data["menuButtons"]:
        missing = {"name", "label", "owner", "what"} - row.keys()
        if bool(row.get("widget")) == ("page" in row) or ("page" in row and row["page"] != "Privacy"):
            raise RuntimeError(f"{path}: menu row needs one widget class or the built-in Privacy page: {row}")
        if missing or not row["name"].isidentifier() or row["name"] in names:
            raise RuntimeError(f"{path}: bad menuButtons row {row} (missing {sorted(missing)}, or a repeated/invalid name)")
        if row.get("place", "more") not in ("start", "player", "more", "settings") or (
                row.get("place", "more") in ("more", "settings") and (row.get("icon") not in menu_look.ICONS or not row.get("desc"))):
            raise RuntimeError(f"{path}: menu row needs a known place, and in a list an icon and a description: {row}")
        if "section" in row and (row.get("place") != "settings" or row["section"] != "play"):
            raise RuntimeError(f"{path}: unknown settings section: {row}")
        names.add(row["name"])
    keys = set()
    for row in data["volumes"]:
        missing = {"key", "label", "soundClass", "owner", "what"} - row.keys()
        if missing or row["key"] in keys:
            raise RuntimeError(f"{path}: bad volumes row {row} (missing {sorted(missing)} or a repeated key)")
        keys.add(row["key"])
    return data


def export_values(measurements):
    site, player = measurements["site"], measurements["spawn"]["player"]
    if site.get("planNorthDeg") is None or player.get("mouseSens") is None:
        raise RuntimeError("measurements.json lacks site.planNorthDeg or spawn.player.mouseSens: re-export")
    # #2829: what E does at each of BPC_LundenRest's spots, the web's `${verb} ${name}` (src/main.js, src/rest.js)
    rest_words = [f'{spot["verb"]} {spot["name"]}' for spot in measurements["spawn"]["rest"]["spots"]]
    return {"restWords": rest_words, "planNorth": float(site["planNorthDeg"]), "lookDegrees": math.degrees(player["mouseSens"])}


def key(name):
    k = u.Key()
    k.import_text(name)
    if k.export_text() != name:
        raise RuntimeError(f"Unreal did not recognize the key {name}")
    return k


def input_assets():
    """Create missing UI input actions and mapping contexts.
    Returns True when an input action was created in this run (its event node needs a fresh editor)."""
    created = False
    if not ASSETS.does_asset_exist(IA_MENU):
        action = create(IA_MENU, u.InputAction, u.InputAction_Factory())
        action.set_editor_property("value_type", u.InputActionValueType.BOOLEAN)
        action.set_editor_property("trigger_when_paused", True)
        save(action)
        created = True
    for path in (IA_MEASURE, IA_MEASURE_PICK, IA_MEASURE_SUPPRESS_USE):
        if ASSETS.does_asset_exist(path):
            continue
        action = create(path, u.InputAction, u.InputAction_Factory())
        action.set_editor_property("value_type", u.InputActionValueType.BOOLEAN)
        if path in (IA_MEASURE_PICK, IA_MEASURE_SUPPRESS_USE):
            action.set_editor_property("consumes_action_and_axis_mappings", True)
            # Consume the existing legacy left-click and E interactions while the measuring context is active.
            action.set_editor_property("trigger_events_that_consume_legacy_keys", 31)
        save(action)
        created = True
    if not ASSETS.does_asset_exist(IMC_UI):
        mapping = create(IMC_UI, u.InputMappingContext, u.InputMappingContext_Factory())
        mapping.map_key(ASSETS.load_asset(IA_MENU), key("Escape"))
        save(mapping)
    mapping = ASSETS.load_asset(IMC_UI)
    rows = mapping.get_editor_property("default_key_mappings").get_editor_property("mappings")
    # Upgrade existing UI contexts before retiring the old input asset. Menu navigation
    # handles controller directions separately and must keep receiving D-pad up.
    kept = [row for row in rows if row.get_editor_property("key").export_text() not in ("K", "Gamepad_DPad_Up")]
    if len(kept) != len(rows):
        holder = mapping.get_editor_property("default_key_mappings")
        holder.set_editor_property("mappings", kept)
        mapping.set_editor_property("default_key_mappings", holder)
        save(mapping)
        rows = kept
    mapped = {row.get_editor_property("key").export_text() for row in rows}
    missing = [(ASSETS.load_asset(path), name) for path, name in (
        (IA_MEASURE, "Q"), (IA_MENU, "Gamepad_Special_Right"),
        (IA_MEASURE, "Gamepad_DPad_Right"))]  # the pad keys: #2334
    missing = [(action, name) for action, name in missing if name not in mapped]
    if missing:
        for action, name in missing:
            mapping.map_key(action, key(name))
        save(mapping)
    if not ASSETS.does_asset_exist(IMC_MEASURE):
        mapping = create(IMC_MEASURE, u.InputMappingContext, u.InputMappingContext_Factory())
        mapping.map_key(ASSETS.load_asset(IA_MEASURE_PICK), key("LeftMouseButton"))
        mapping.map_key(ASSETS.load_asset(IA_MEASURE_SUPPRESS_USE), key("E"))
        save(mapping)
    measuring = ASSETS.load_asset(IMC_MEASURE)
    rows = measuring.get_editor_property("default_key_mappings").get_editor_property("mappings")
    if "Gamepad_RightTrigger" not in {row.get_editor_property("key").export_text() for row in rows}:  # #2334
        measuring.map_key(ASSETS.load_asset(IA_MEASURE_PICK), key("Gamepad_RightTrigger"))
        save(measuring)
    if not ASSETS.does_asset_exist(IMC_INVERT):
        look_y = ASSETS.load_asset(LOOK_Y)
        if not look_y:
            raise RuntimeError(f"{LOOK_Y} is missing: build the player first (build_player.py)")
        mapping = create(IMC_INVERT, u.InputMappingContext, u.InputMappingContext_Factory())
        mapping.map_key(look_y, key("MouseY"))
        holder = mapping.get_editor_property("default_key_mappings")  # 5.8: the mappings live in this struct
        rows = holder.get_editor_property("mappings")
        row = rows[0]
        row.set_editor_property("modifiers", [u.new_object(u.InputModifierNegate, outer=mapping)])
        rows[0] = row
        holder.set_editor_property("mappings", rows)
        mapping.set_editor_property("default_key_mappings", holder)
        stored = mapping.get_editor_property("default_key_mappings").get_editor_property("mappings")[0]
        if len(stored.get_editor_property("modifiers")) != 1:
            raise RuntimeError("Could not give IMC_LundenInvertY its Negate modifier")
        save(mapping)
    if not ASSETS.does_asset_exist(MIX):
        save(create(MIX, u.SoundMix, u.SoundMixFactory()))
    return created


# BFL_LundenSettings -----------------------------------------------------------------------------------------------------

def resolution_options(bp, lib, point):
    """#3430. Keep native order within each group. Never turn a list refresh into a mode switch."""
    mathlib = "KismetMathLibrary:"
    arrays = "KismetArrayLibrary:"
    sizes = BP.get_array_type(point)
    strings = BP.get_array_type(STRING)
    g, p, result = function(bp, "ResolutionOptions", [("Current", point), ("Desktop", point), ("Windowed", BOOL),
                                                      ("Full", sizes), ("Window", sizes)], [("Options", strings)])

    def local(name, kind):
        if not g.g.add_local_variable(name, kind, ""):
            raise RuntimeError(f"Could not create {name}")
        return out(g.at(g.g.add_get_local_variable_node(name)), name)

    modes = local("Modes", sizes)
    preferred = local("Preferred", strings)
    other = local("Other", strings)
    index = local("Index", INT)
    empty = g.pure(mathlib + "EqualEqual_IntInt", A=g.pure(arrays + "Array_Length", TargetArray=p["Full"]), B=0)
    window = g.branch(p["Windowed"])
    h = Graph(g.g, window)
    h.y = 600
    h.run(arrays + "Array_Add", TargetArray=modes, NewItem=p["Desktop"])
    full = h.branch(empty)
    link(h.exec, inp(g.run(arrays + "Array_Append", TargetArray=modes, SourceArray=p["Window"]), "execute"))
    h.exec = full
    h.run(arrays + "Array_Append", TargetArray=modes, SourceArray=p["Full"])
    link(h.exec, inp(g.run(arrays + "Array_AddUnique", TargetArray=modes, NewItem=p["Current"]), "execute"))

    def xy(size):
        split = g.named("Utilities|Struct|BreakIntPoint")
        link(size, either(split, ("IntPoint", "InIntPoint"), BP.find_input_pin))
        return out(split, "X"), out(split, "Y")

    dx, dy = xy(p["Desktop"])
    desktop = g.pure(lib + ":ResolutionText", Resolution=p["Desktop"], result="Text")
    desktop_in_list = g.pure(mathlib + "GreaterEqual_IntInt",
                             A=g.pure(arrays + "Array_Find", TargetArray=modes, ItemToFind=p["Desktop"]), B=0)
    def valid(x, y):
        return g.pure(mathlib + "BooleanAND", A=g.pure(mathlib + "Greater_IntInt", A=x, B=0),
                      B=g.pure(mathlib + "Greater_IntInt", A=y, B=0))

    skip = g.branch(g.pure(mathlib + "BooleanAND", A=valid(dx, dy), B=desktop_in_list))
    g.run(arrays + "Array_Add", TargetArray=preferred, NewItem=concat(g, desktop, "  (rekommenderad)"))
    loop = g.step(g.g.add_branch_node())
    link(skip, inp(loop, "execute"))
    feed(loop, "Condition", g.pure(mathlib + "Less_IntInt", A=index, B=g.pure(arrays + "Array_Length", TargetArray=modes)))
    mode = g.pure(arrays + "Array_Get", TargetArray=modes, Index=index, result="Item")
    x, y = xy(mode)
    words = g.pure(lib + ":ResolutionText", Resolution=mode, result="Text")
    invalid = g.branch(valid(x, y))
    # ApplyWindowMode falls back to borderless for larger sizes. Hide those choices, keeping
    # the current value for display and leaving windowed sizes to the platform.
    current = g.pure(lib + ":ResolutionText", Resolution=p["Current"], result="Text")
    fits = g.pure(mathlib + "BooleanAND", A=g.pure(mathlib + "LessEqual_IntInt", A=x, B=dx),
                  B=g.pure(mathlib + "LessEqual_IntInt", A=y, B=dy))
    exempt = g.pure(mathlib + "BooleanOR", A=p["Windowed"], B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=words, B=current))
    large = g.branch(g.pure(mathlib + "BooleanOR", A=fits, B=exempt))
    native = g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=words, B=desktop))
    # Integer cross products distinguish e.g. 16:9 and 16:10 without rounding.
    same = g.pure(mathlib + "EqualEqual_IntInt", A=g.pure(mathlib + "Multiply_IntInt", A=x, B=dy),
                  B=g.pure(mathlib + "Multiply_IntInt", A=y, B=dx))
    different = g.branch(g.pure(mathlib + "BooleanAND", A=valid(dx, dy), B=same))
    g.run(arrays + "Array_AddUnique", TargetArray=preferred, NewItem=concat(g, words, "  (samma format)"))
    h = Graph(g.g, different)
    h.y = 600
    h.run(arrays + "Array_AddUnique", TargetArray=other, NewItem=words)
    advance = g.step(g.g.add_set_local_variable_node("Index"))
    feed(advance, "Index", g.pure(mathlib + "Add_IntInt", A=index, B=1))
    for pin in (invalid, large, native, h.exec):
        link(pin, inp(advance, "execute"))
    link(g.exec, inp(loop, "execute"))
    g.exec = out(loop, "else")
    g.run(arrays + "Array_Append", TargetArray=preferred, SourceArray=other)
    g.ret(result, Options=preferred)


def library(values, extensions):
    bp = create(LIBRARY, u.Blueprint, u.BlueprintFunctionLibraryFactory())
    lib = class_path(LIBRARY)
    save_lib = class_path(SAVE_LIBRARY)
    pc_ref = BP.get_object_reference_type(u.PlayerController.static_class())
    point = BP.get_struct_type(u.IntPoint.static_struct())

    g, _, result = function(bp, "BaseLookDegrees", outputs=[("Degrees", REAL)], pure=True)
    g.ret(result, Degrees=repr(values["lookDegrees"]))

    g, p, result = function(bp, "ReadNumber", [("Key", STRING), ("Default", REAL)], [("Value", REAL)], pure=True)
    fallback = g.pure("KismetStringLibrary:Conv_DoubleToString", InDouble=p["Default"])
    read = g.call(save_lib + ":GetSetting")
    g.step(read)
    feed(read, "Key", p["Key"])
    feed(read, "Default", fallback)
    g.ret(result, Value=g.pure("KismetStringLibrary:Conv_StringToDouble", InString=out(read, "Value")))

    g, p, result = function(bp, "ReadFlag", [("Key", STRING), ("Default", BOOL)], [("Value", BOOL)], pure=True)
    read = g.call(save_lib + ":GetSetting")
    g.step(read)
    feed(read, "Key", p["Key"])
    feed(read, "Default", select_string(g, p["Default"], "true", "false"))
    g.ret(result, Value=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=out(read, "Value"), B="true"))

    g, p, result = function(bp, "QualityName", [("Level", INT)], [("Name", STRING)], pure=True)
    name = "?"
    for level, label in enumerate(QUALITY_NAMES):
        same = g.pure("KismetMathLibrary:EqualEqual_IntInt", A=p["Level"], B=level)
        name = select_string(g, same, label, name)
    g.ret(result, Name=name)

    # #2525 Automated() -> Quiet: the command lines that get no start menu (SUPPRESS) also get no running Auto regulator
    # and no Auto clamp, so other areas' PIE tests and captures keep the scalability level they set themselves.
    g, _, result = function(bp, "Automated", outputs=[("Quiet", BOOL)], pure=True)
    line = g.pure("KismetSystemLibrary:GetCommandLine")
    quiet = None
    for word in SUPPRESS:
        hit = g.pure("KismetStringLibrary:Contains", SearchIn=line, Substring=word, bUseCase=False, bSearchFromEnd=False)
        quiet = hit if quiet is None else g.pure("KismetMathLibrary:BooleanOR", A=quiet, B=hit)
    g.ret(result, Quiet=quiet)

    # #2525 AutoGraphics() -> Auto: graphics.mode "auto", or no mode and no saved manual level (an older save with a
    # graphics.quality keeps its manual level; a new player starts in Auto like the web)
    g, _, result = function(bp, "AutoGraphics", outputs=[("Auto", BOOL)], pure=True)
    mode = g.call(save_lib + ":GetSetting")
    g.step(mode)
    feed(mode, "Key", "graphics.mode")
    feed(mode, "Default", "")
    manual = g.call(save_lib + ":GetSetting")
    g.step(manual)
    feed(manual, "Key", "graphics.quality")
    feed(manual, "Default", "")
    unset = g.pure("KismetMathLibrary:BooleanAND",
                   A=g.pure("KismetStringLibrary:NotEqual_StrStr", A=out(mode, "Value"), B="manual"),
                   B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=out(manual, "Value"), B=""))
    g.ret(result, Auto=g.pure("KismetMathLibrary:BooleanOR", A=unset,
                              B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=out(mode, "Value"), B="auto")))

    # #2525 TargetFps() -> Fps: the saved frame target, 30 or else 60
    g, _, result = function(bp, "TargetFps", outputs=[("Fps", INT)], pure=True)
    fps = g.call(lib + ":ReadNumber")
    feed(fps, "Key", "graphics.fps")
    feed(fps, "Default", str(float(FPS_TARGETS[0])))
    thirty = g.pure("KismetMathLibrary:EqualEqual_IntInt", A=g.pure("KismetMathLibrary:Round", A=out(fps, "Value")),
                    B=FPS_TARGETS[1])
    g.ret(result, Fps=g.pure("KismetMathLibrary:SelectInt", A=FPS_TARGETS[1], B=FPS_TARGETS[0], bPickA=thirty))

    # #2525 ApplyQualityLevel(Level): one Auto step, the engine's own overall scalability level, without touching the
    # resolution or the window
    g, p, _ = function(bp, "ApplyQualityLevel", [("Level", INT)])
    gus = g.pure("GameUserSettings:GetGameUserSettings")
    g.run("GameUserSettings:SetOverallScalabilityLevel", target=gus,
          Value=g.pure("KismetMathLibrary:Clamp", Value=p["Level"], Min=0, Max=len(QUALITY_NAMES) - 1))
    g.run("GameUserSettings:ApplyNonResolutionSettings", target=gus)

    g, p, result = function(bp, "ResolutionText", [("Resolution", point)], [("Text", STRING)], pure=True)
    split = g.named("Utilities|Struct|BreakIntPoint")
    link(p["Resolution"], either(split, ("IntPoint", "InIntPoint"), BP.find_input_pin))
    width = g.pure("KismetStringLibrary:Conv_IntToString", InInt=out(split, "X"))
    height = g.pure("KismetStringLibrary:Conv_IntToString", InInt=out(split, "Y"))
    g.ret(result, Text=concat(g, width, "x", height))

    resolution_options(bp, lib, point)

    # Borderless Windows uses the desktop-sized viewport. Choose a real window for a smaller pixel size.
    g, p, _ = function(bp, "ApplyWindowsResolutionMode", [("Width", INT), ("Height", INT)])
    gus = g.pure("GameUserSettings:GetGameUserSettings")
    platform = g.pure("GameplayStatics:GetPlatformName")
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=platform, B="Windows"))
    mode = g.pure("GameUserSettings:GetFullscreenMode", target=gus)
    # EWindowMode::Fullscreen is 0. Keep exclusive mode when it was chosen outside this menu.
    g.branch(g.pure("KismetMathLibrary:NotEqual_ByteByte", A=mode, B=0))
    desktop = g.named("Utilities|Struct|BreakIntPoint")
    link(g.pure("GameUserSettings:GetDesktopResolution", target=gus),
         either(desktop, ("IntPoint", "InIntPoint"), BP.find_input_pin))
    desktop_width, desktop_height = out(desktop, "X"), out(desktop, "Y")
    width_fits = g.pure("KismetMathLibrary:LessEqual_IntInt", A=p["Width"], B=desktop_width)
    height_fits = g.pure("KismetMathLibrary:LessEqual_IntInt", A=p["Height"], B=desktop_height)
    g.branch(g.pure("KismetMathLibrary:BooleanAND", A=width_fits, B=height_fits))
    matches_width = g.pure("KismetMathLibrary:EqualEqual_IntInt", A=p["Width"], B=desktop_width)
    matches_height = g.pure("KismetMathLibrary:EqualEqual_IntInt", A=p["Height"], B=desktop_height)
    smaller = g.branch(g.pure("KismetMathLibrary:BooleanAND", A=matches_width, B=matches_height))
    g.run("GameUserSettings:SetFullscreenMode", target=gus, InFullscreenMode="WindowedFullscreen")
    windowed = Graph(g.g, smaller)
    windowed.x, windowed.y = g.x, 550
    windowed.run("GameUserSettings:SetFullscreenMode", target=gus, InFullscreenMode="Windowed")

    # #3136 Skärm: graphics.window "fullscreen" (Helskärm) or "windowed" (Fönster). Absent (older saves, the first start):
    # ApplyWindowsResolutionMode's guess from the resolution above. WindowChoice() -> Windowed, Saved: the saved choice.
    g, _, result = function(bp, "WindowChoice", outputs=[("Windowed", BOOL), ("Saved", BOOL)], pure=True)
    read = g.call(save_lib + ":GetSetting")
    g.step(read)
    feed(read, "Key", "graphics.window")
    feed(read, "Default", "")
    g.ret(result, Windowed=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=out(read, "Value"), B="windowed"),
          Saved=g.pure("KismetMathLibrary:Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=out(read, "Value"))))

    # IsWindowed() -> Windowed: the window as it is now (EWindowMode::Windowed is 2); F11 and Alt+Enter change it too
    g, _, result = function(bp, "IsWindowed", outputs=[("Windowed", BOOL)], pure=True)
    g.ret(result, Windowed=g.pure("KismetMathLibrary:EqualEqual_ByteByte",
                                  A=g.pure("GameUserSettings:GetFullscreenMode", target=g.pure("GameUserSettings:GetGameUserSettings")), B=2))

    # WindowSize(Current) -> Size: Current when it is one of the convenient window sizes, else the largest of them
    # (Unreal lists them from the smallest scale of the desktop up)
    g, p, result = function(bp, "WindowSize", [("Current", point)], [("Size", point)])
    sizes = out(g.run("KismetSystemLibrary:GetConvenientWindowedResolutions"), "Resolutions")
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=sizes)
    known = g.pure("KismetMathLibrary:GreaterEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Find", TargetArray=sizes,
                                                                      ItemToFind=p["Current"]), B=0)
    other = g.branch(g.pure("KismetMathLibrary:BooleanOR", A=known, B=g.pure("KismetMathLibrary:EqualEqual_IntInt", A=count, B=0)))
    g.ret(result, Size=p["Current"])
    h = Graph(g.g, other)
    h.x, h.y = g.x, 500
    largest = h.call("KismetArrayLibrary:Array_Get")
    feed(largest, "TargetArray", sizes)
    feed(largest, "Index", h.pure("KismetMathLibrary:Subtract_IntInt", A=count, B=1))
    h.ret(h.g.add_return_node(), Size=out(largest, "Item"))

    # ApplyWindowMode(Width, Height, Guess, Desktop): sets (does not apply) the window for the saved choice. Fönster: a window of
    # that size when it is a convenient one, else the largest convenient one. Helskärm: borderless at the desktop size;
    # a smaller full-screen mode from Upplösning is exclusive full screen at that mode (borderless always covers the
    # desktop at its own size). Nothing saved: the old guess when Guess, else nothing.
    g, p, _ = function(bp, "ApplyWindowMode", [("Width", INT), ("Height", INT), ("Guess", BOOL), ("Desktop", point)])
    gus = g.pure("GameUserSettings:GetGameUserSettings")
    choice = g.call(lib + ":WindowChoice")
    legacy = g.branch(out(choice, "Saved"))
    old = Graph(g.g, legacy)
    old.x, old.y = g.x, 1400
    old.branch(p["Guess"])
    old.run(lib + ":ApplyWindowsResolutionMode", Width=p["Width"], Height=p["Height"])
    size = g.named("Utilities|Struct|MakeIntPoint")
    feed(size, "X", p["Width"])
    feed(size, "Y", p["Height"])
    size = either(size, ("IntPoint", "ReturnValue"), BP.find_output_pin)
    full = g.branch(out(choice, "Windowed"))
    g.run("GameUserSettings:SetFullscreenMode", target=gus, InFullscreenMode="Windowed")
    fitted = g.run(lib + ":WindowSize", Current=size)
    g.run("GameUserSettings:SetScreenResolution", target=gus, Resolution=out(fitted, "Size"))
    f = Graph(g.g, full)
    f.x, f.y = g.x, 600
    desktop_point = p["Desktop"]
    desktop = f.named("Utilities|Struct|BreakIntPoint")
    link(desktop_point, either(desktop, ("IntPoint", "InIntPoint"), BP.find_input_pin))
    m = "KismetMathLibrary:"
    fits = f.pure(m + "BooleanAND", A=f.pure(m + "BooleanAND", A=f.pure(m + "LessEqual_IntInt", A=p["Width"], B=out(desktop, "X")),
                                              B=f.pure(m + "LessEqual_IntInt", A=p["Height"], B=out(desktop, "Y"))),
                  B=f.pure(m + "BooleanAND", A=f.pure(m + "Greater_IntInt", A=p["Width"], B=0), B=f.pure(m + "Greater_IntInt", A=p["Height"], B=0)))
    native = f.pure(m + "BooleanAND", A=f.pure(m + "EqualEqual_IntInt", A=p["Width"], B=out(desktop, "X")),
                    B=f.pure(m + "EqualEqual_IntInt", A=p["Height"], B=out(desktop, "Y")))
    borderless = f.branch(f.pure(m + "BooleanAND", A=fits, B=f.pure(m + "Not_PreBool", A=native)))
    f.run("GameUserSettings:SetFullscreenMode", target=gus, InFullscreenMode="Fullscreen")
    f.run("GameUserSettings:SetScreenResolution", target=gus, Resolution=size)
    b = Graph(g.g, borderless)
    b.x, b.y = f.x, 1000
    b.run("GameUserSettings:SetFullscreenMode", target=gus, InFullscreenMode="WindowedFullscreen")
    b.run("GameUserSettings:SetScreenResolution", target=gus, Resolution=desktop_point)

    # SyncWindowChoice(Watch) -> Changed: saves the window as it is now when the saved choice differs (F11, Alt+Enter and
    # the first start), with its resolution. Watch (the timer and the menu's Tick) stays idle under automation.
    g, p, result = function(bp, "SyncWindowChoice", [("Watch", BOOL)], [("Changed", BOOL)])
    quiet = g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=g.pure(
        "KismetMathLibrary:BooleanAND", A=p["Watch"], B=g.pure(lib + ":Automated", result="Quiet"))))
    wanted = select_string(g, g.pure(lib + ":IsWindowed", result="Windowed"), "windowed", "fullscreen")
    read = g.call(save_lib + ":GetSetting")
    g.step(read)
    feed(read, "Key", "graphics.window")
    feed(read, "Default", "")
    same = g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=out(read, "Value"), B=wanted))
    for key_name, words in (("graphics.window", wanted), ("graphics.resolution", None)):
        if words is None:
            text = g.call(lib + ":ResolutionText")
            feed(text, "Resolution", g.pure("GameUserSettings:GetScreenResolution", target=g.pure("GameUserSettings:GetGameUserSettings")))
            words = out(text, "Text")
        put = g.call(save_lib + ":SetSetting")
        g.step(put)
        feed(put, "Key", key_name)
        feed(put, "Value", words)
    g.ret(result, Changed=True)
    for y, pin in ((500, quiet), (800, same)):
        idle = g.g.add_return_node()
        g.at(idle, g.x, y)
        link(pin, inp(idle, "execute"))
        feed(idle, "Changed", False)

    # ApplyGraphics(): the saved scalability level (else the current one) and the saved resolution, applied at once.
    # #2525: in Auto the level is the one Auto chose last (graphics.auto), at most AUTO_TOP outside automation; in manual
    # mode the saved manual level (graphics.quality).
    g, screen, _ = function(bp, "ApplyGraphicsForDisplay", [("Desktop", point)])
    gus = g.pure("GameUserSettings:GetGameUserSettings")
    current = g.pure("GameUserSettings:GetOverallScalabilityLevel", target=gus)
    auto = g.call(lib + ":AutoGraphics")
    level = g.call(lib + ":ReadNumber")
    feed(level, "Key", select_string(g, out(auto, "Auto"), "graphics.auto", "graphics.quality"))
    feed(level, "Default", g.pure("KismetMathLibrary:Conv_IntToDouble", InInt=current))
    capped = g.pure("KismetMathLibrary:BooleanAND", A=out(auto, "Auto"),
                    B=g.pure("KismetMathLibrary:Not_PreBool", A=g.pure(lib + ":Automated", result="Quiet")))
    top = g.pure("KismetMathLibrary:SelectInt", A=AUTO_TOP, B=len(QUALITY_NAMES) - 1, bPickA=capped)
    clamped = g.pure("KismetMathLibrary:Clamp", Value=g.pure("KismetMathLibrary:Round", A=out(level, "Value")), Min=0,
                     Max=top)
    g.run("GameUserSettings:SetOverallScalabilityLevel", target=gus, Value=clamped)
    # #3317: frames follow the display like the web's requestAnimationFrame; uncapped, menus and pause ran hundreds of FPS
    # (heat and throttling on laptops). Both ApplySettings calls below apply it.
    g.run("GameUserSettings:SetVSyncEnabled", target=gus, bEnable=True)
    stored = g.call(save_lib + ":GetSetting")
    g.step(stored)
    feed(stored, "Key", "graphics.resolution")
    feed(stored, "Default", "")
    split = g.call("KismetStringLibrary:Split")
    feed(split, "SourceString", out(stored, "Value"))
    feed(split, "InStr", "x")
    width = g.pure("KismetStringLibrary:Conv_StringToInt", InString=out(split, "LeftS"))
    height = g.pure("KismetStringLibrary:Conv_StringToInt", InString=out(split, "RightS"))
    sane = g.pure("KismetMathLibrary:BooleanAND", A=out(split, "ReturnValue"),
                  B=g.pure("KismetMathLibrary:BooleanAND", A=g.pure("KismetMathLibrary:Greater_IntInt", A=width, B=0),
                           B=g.pure("KismetMathLibrary:Greater_IntInt", A=height, B=0)))
    no_resolution = g.branch(sane)
    make = g.named("Utilities|Struct|MakeIntPoint")
    feed(make, "X", width)
    feed(make, "Y", height)
    g.run("GameUserSettings:SetScreenResolution", target=gus, Resolution=either(make, ("IntPoint", "ReturnValue"), BP.find_output_pin))
    g.run(lib + ":ApplyWindowMode", Width=width, Height=height, Guess=True, Desktop=screen["Desktop"])  # #3136: the saved Skärm choice first
    g.run("GameUserSettings:ApplySettings", target=gus, bCheckForCommandLineOverrides=False)
    skip = Graph(g.g, no_resolution)
    skip.x, skip.y = g.x - 300, 500
    now = skip.named("Utilities|Struct|BreakIntPoint")
    link(skip.pure("GameUserSettings:GetScreenResolution", target=gus), either(now, ("IntPoint", "InIntPoint"), BP.find_input_pin))
    skip.run(lib + ":ApplyWindowMode", Width=out(now, "X"), Height=out(now, "Y"), Guess=False, Desktop=screen["Desktop"])
    skip.run("GameUserSettings:ApplySettings", target=gus, bCheckForCommandLineOverrides=False)

    g, _, _ = function(bp, "ApplyGraphics")
    g.run(lib + ":ApplyGraphicsForDisplay", Desktop=g.pure("GameUserSettings:GetDesktopResolution",
                                                          target=g.pure("GameUserSettings:GetGameUserSettings")))

    # Menu and controller graphs call this signature. Its typed player cast is added once the UI exists,
    # because loading the player also loads the shared room and its references to BPC_LundenUI.Hud.Fps.
    g, _, result = function(bp, "ApplyMouse", [("Controller", pc_ref)], [("Applied", BOOL)])
    g.ret(result, Applied=False)

    # ApplyVolumes(): every volumes row with a sound class becomes a SoundMix override; the mix is (re)pushed
    g, _, _ = function(bp, "ApplyVolumes")
    mix = MIX + "." + MIX.rsplit("/", 1)[1]
    muted = g.pure(lib + ":ReadFlag", result="Value", Key="audio.muted", Default=False)
    for row in extensions["volumes"]:
        if not row["soundClass"]:
            continue
        if not u.load_object(None, row["soundClass"]):
            raise RuntimeError(f"ui-extensions.json: cannot load the sound class {row['soundClass']} ({row['owner']})")
        level = g.call(lib + ":ReadNumber")
        feed(level, "Key", row["key"])
        feed(level, "Default", "1.0")
        volume = g.pure("KismetMathLibrary:FClamp", Value=out(level, "Value"), Min=0, Max=1)
        if row["key"] == "audio.master":  # #3408: mute the parent and its children without changing the saved gains
            volume = g.pure("KismetMathLibrary:SelectFloat", A="0.0", B=volume, bPickA=muted)
        g.run("GameplayStatics:SetSoundMixClassOverride", InSoundMixModifier=mix, InSoundClass=row["soundClass"],
              Volume=volume, Pitch="1.0",
              FadeInTime="0.0", bApplyToChildren=True)
    g.run("GameplayStatics:PopSoundMixModifier", InSoundMixModifier=mix)
    g.run("GameplayStatics:PushSoundMixModifier", InSoundMixModifier=mix)

    compiled(bp)
    return bp


def finish_mouse_settings(bp):
    editor = GRAPH.get_graph_editor_by_name(bp, "ApplyMouse")
    nodes = {node.get_class().get_name(): node for node in editor.list_all_nodes()}
    entry, result = nodes["K2Node_FunctionEntry"], nodes["K2Node_FunctionResult"]
    g = Graph(editor, out(entry, "then"))
    if not g.exec.break_single_pin_link(inp(result, "execute")):
        raise RuntimeError("Could not replace the initial ApplyMouse return")
    controller = out(entry, "Controller")
    lib = class_path(LIBRARY)
    player = u.load_class(None, class_path(PLAYER))
    if not player:
        raise RuntimeError(f"{PLAYER} is missing: build the player first (build_player.py)")

    subsystem = g.named("PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem")
    link(controller, inp(subsystem, "PlayerController"))
    has_input = g.pure("KismetSystemLibrary:IsValid", Object=out(subsystem, "ReturnValue"))
    no_input = g.branch(has_input)
    invert = g.call(lib + ":ReadFlag")
    feed(invert, "Key", "mouse.invertY")
    feed(invert, "Default", False)
    remove = Graph(g.g, g.branch(out(invert, "Value")))
    remove.x, remove.y = g.x, 400
    g.run("/Script/EnhancedInput.EnhancedInputSubsystemInterface:AddMappingContext", target=out(subsystem, "ReturnValue"),
          MappingContext=IMC_INVERT + "." + IMC_INVERT.rsplit("/", 1)[1], Priority=INVERT_PRIORITY)
    remove.run("/Script/EnhancedInput.EnhancedInputSubsystemInterface:RemoveMappingContext",
               target=out(subsystem, "ReturnValue"), MappingContext=IMC_INVERT + "." + IMC_INVERT.rsplit("/", 1)[1])
    seq = g.named("Utilities|FlowControl|Sequence")  # both branches join here
    g.step(seq, exec_out="then_0")
    link(remove.exec, inp(seq, "execute"))
    link(no_input, inp(seq, "execute"))
    pawn = g.pure("Controller:K2_GetPawn", target=controller)
    cast = g.cast("CastToCharacter", u.Character.static_class(), player)
    g.step(cast)
    link(pawn, inp(cast, "Object"))
    failed = out(cast, "CastFailed")
    speed = g.call(lib + ":ReadNumber")
    feed(speed, "Key", "mouse.sensitivity")
    feed(speed, "Default", "1.0")
    factor = g.pure("KismetMathLibrary:FClamp", Value=out(speed, "Value"), Min=SENSITIVITY[0], Max=SENSITIVITY[1])
    base = g.call(lib + ":BaseLookDegrees")
    g.set("LookDegrees", g.pure("KismetMathLibrary:Multiply_DoubleDouble", A=out(base, "Degrees"), B=factor),
          owner=class_path(PLAYER), target=cast_out(cast))
    g.ret(result, Applied=True)
    no = g.g.add_return_node()
    g.at(no, g.x, 500)
    link(failed, inp(no, "execute"))
    feed(no, "Applied", False)

    compiled(bp)


# Widget trees -------------------------------------------------------------------------------------------------------

class Tree:
    """Adds source widgets to a widget blueprint. Text blocks and boxes are not Blueprint variables by default and Python
    cannot change that, so every widget the graphs touch is a variable class (Button, Slider, EditableTextBox,
    WidgetSwitcher, Image, InvalidationBox); a text the graphs rewrite sits in an InvalidationBox named after it and is
    reached with GetContent."""

    def __init__(self, wbp):
        self.wbp = wbp

    def add(self, cls, name, parent):
        widget = WIDGETS.add_source_widget(self.wbp, cls, name, parent or "")
        if not widget:
            raise RuntimeError(f"Could not add {name} to {self.wbp.get_name()}")
        return widget

    def find(self, name):
        widget = WIDGETS.find_source_widget_by_name(self.wbp, name)
        if not widget:
            raise RuntimeError(f"{self.wbp.get_name()} has no widget {name}")
        return widget

    def stretch(self, widget):
        canvas_slot(widget, (0, 0, 1, 1), (0, 0))

    def label(self, name, parent, words, size=14, color=INK, bold=False, wrap=False, center=False, box=False):
        """A TextBlock; with box=True inside an InvalidationBox `name` (the text block is `name`Text)."""
        if box:
            holder = self.add(u.InvalidationBox, name, parent)
            holder.set_editor_property("can_cache", False)
            parent, name = name, name + "Text"
        block = self.add(u.TextBlock, name, parent)
        block.set_text(u.Text(words))
        font = block.get_editor_property("font")
        font.set_editor_property("size", size)
        font.set_editor_property("typeface_font_name", "Bold" if bold else "Regular")
        block.set_editor_property("font", font)
        block.set_editor_property("color_and_opacity", slate(color))
        if wrap:
            block.set_editor_property("auto_wrap_text", True)
        if center:
            block.set_editor_property("justification", u.TextJustify.CENTER)
        return holder if box else block


def canvas_slot(widget, anchor, alignment, position=(0, 0), size=None):
    slot = widget.get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(*anchor[:2]), maximum=u.Vector2D(*anchor[2:])))
    slot.set_alignment(u.Vector2D(*alignment))
    if anchor == (0, 0, 1, 1):  # stretched over the parent
        slot.set_auto_size(False)
        slot.set_offsets(u.Margin(0, 0, 0, 0))
        return slot
    slot.set_position(u.Vector2D(*position))
    if size is None:
        slot.set_auto_size(True)
    else:
        slot.set_size(u.Vector2D(*size))
    return slot


def pad(widget, left, top, right, bottom):
    widget.get_editor_property("slot").set_padding(u.Margin(left, top, right, bottom))


def round_brush(image, rgba, radius=None):
    brush = image.get_editor_property("brush")
    brush.set_editor_property("draw_as", u.SlateBrushDrawType.ROUNDED_BOX)
    outline = brush.get_editor_property("outline_settings")
    if radius is None:
        outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.HALF_HEIGHT_RADIUS)
    else:
        outline.set_editor_property("rounding_type", u.SlateBrushRoundingType.FIXED_RADIUS)
        outline.set_editor_property("corner_radii", u.Vector4(radius, radius, radius, radius))
    brush.set_editor_property("outline_settings", outline)
    brush.set_editor_property("tint_color", slate(rgba))
    image.set_editor_property("brush", brush)


def focus_ring(wbp, tree, names):
    """#2817: a frame round the widget with the keyboard's or the gamepad's focus (Slate's own mark is a thin dashed line), in
    the web's :focus-visible colour (#3122) and, as there, only once a key or the pad has been used (KeyNav). UpdateFocusRing()
    runs on Tick while the menu is open and looks through `names`, the page's focusable widgets."""
    ring = tree.add(u.Image, "FocusRing", "RingPanel")
    canvas_slot(ring, (0, 0, 0, 0), (0, 0), size=(1, 1))
    round_brush(ring, (0, 0, 0, 0), 9)
    brush = ring.get_editor_property("brush")
    outline = brush.get_editor_property("outline_settings")
    outline.set_editor_property("color", menu_look.slate(menu_look.css("#ac7840")))
    outline.set_editor_property("width", RING)
    brush.set_editor_property("outline_settings", outline)
    ring.set_editor_property("brush", brush)
    ring.set_visibility(u.SlateVisibility.COLLAPSED)

    geometry = "/Script/UMG.SlateBlueprintLibrary:"
    g, p, _ = function(wbp, "ShowFocusRing", [("Target", BP.get_object_reference_type(u.Widget.static_class()))])
    shape = g.pure("/Script/UMG.Widget:GetCachedGeometry", target=p["Target"])
    size = g.pure(geometry + "GetLocalSize", Geometry=shape)
    corner = g.pure(geometry + "AbsoluteToLocal",  # (Veil fills the scaled stage: the ring's own space)
                    Geometry=g.pure("/Script/UMG.Widget:GetCachedGeometry", target=g.get("Veil")),
                    AbsoluteCoordinate=g.pure(geometry + "LocalToAbsolute", Geometry=shape))
    slot = g.pure("/Script/UMG.WidgetLayoutLibrary:SlotAsCanvasSlot", Widget=g.get("FocusRing"))
    edge = lambda px: g.pure("KismetMathLibrary:MakeVector2D", X=px, Y=px)  # noqa: E731
    g.run("/Script/UMG.CanvasPanelSlot:SetPosition", target=slot,
          InPosition=g.pure("KismetMathLibrary:Subtract_Vector2DVector2D", A=corner, B=edge(RING + RING_GAP)))
    g.run("/Script/UMG.CanvasPanelSlot:SetSize", target=slot,
          InSize=g.pure("KismetMathLibrary:Add_Vector2DVector2D", A=size, B=edge(2 * (RING + RING_GAP))))
    g.run("/Script/UMG.Widget:SetVisibility", target=g.get("FocusRing"), InVisibility="HitTestInvisible")
    g.set("LastFocus", p["Target"])  # #3125: where the keys go back to when a view opened from here closes

    g, _, _ = function(wbp, "UpdateFocusRing")
    g.branch(g.get("IsOpen"))
    by_mouse = g.branch(g.get("KeyNav"))
    off = Graph(g.g, by_mouse)
    off.x, off.y = 900, -450
    off.run("/Script/UMG.Widget:SetVisibility", target=off.get("FocusRing"), InVisibility="Collapsed")
    for i, name in enumerate(names):
        other = g.branch(g.pure("/Script/UMG.Widget:HasKeyboardFocus", target=g.get(name)))
        g.run(class_path(MENU) + ":ShowFocusRing", Target=g.get(name))
        g = Graph(g.g, other)
        g.x, g.y = 900, 450 * (i + 1)
    g.run("/Script/UMG.Widget:SetVisibility", target=g.get("FocusRing"), InVisibility="Collapsed")


def rest_prompt(wbp):
    """#2829: RestPrompt() -> Words, the web's prompt at a seat, a sofa or a bed (src/main.js): what E does there, how to get
    up while resting, else empty. A rumpled bed is made instead of lain in (BPC_LundenBedCare.TryMake). #3154: the HUD
    shows only the resting words (Resting); E's simple actions leave the crosshair clear. #3116: a seat, a sofa or a bed
    whose every spot someone else has (BPC_LundenRest.PickBlocked) gives its BlockedText ("Upptaget") with Blocked, which
    the HUD shows as the web shows a refusal."""
    array = "KismetArrayLibrary:"
    g, params, result = function(wbp, "RestPrompt", [("Aimed", BP.get_object_reference_type(u.Actor.static_class())), ("Distance", REAL)],
                                 [("Words", STRING), ("Resting", BOOL), ("Blocked", BOOL)])
    misses = []
    none = g.g.add_return_node()
    g.at(none, 5200, 1500)

    def need(ok):
        misses.append(g.branch(ok))

    def part(pawn, path):
        found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=class_path(path))
        need(g.pure("KismetSystemLibrary:IsValid", Object=found))
        cast = g.cast("CastToActorComponent", u.ActorComponent.static_class(), u.load_class(None, class_path(path)))
        g.step(cast)
        link(found, inp(cast, "Object"))
        misses.append(out(cast, "CastFailed"))
        return cast_out(cast)

    def own(owner_path, name, target):
        node = g.at(g.g.add_get_member_variable_node(name, owner_path if owner_path.startswith("/Script/") else class_path(owner_path)))
        link(target, inp(node, "self"))
        return out(node, name)

    def item(values, index):
        return g.pure(array + "Array_Get", result="Item", TargetArray=values, Index=index)

    def at_least(value, low):
        return g.pure("KismetMathLibrary:GreaterEqual_IntInt", A=value, B=low)

    pc = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    need(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    pawn = g.pure("Controller:K2_GetPawn", target=pc)
    need(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    rest = part(pawn, REST)
    key = pad_text(g, "Tryck E för att ", "Tryck X för att ")
    if u.load_class(None, class_path(CAT)):
        # #3097: the cat in the arms, aimed at a table or a worktop (cat_care.py ChooseDown): the web's refusal (src/main.js
        # blockedText) stays by the crosshair while it is aimed at; anything else goes on below
        held = g.pure("GameplayStatics:GetActorOfClass", ActorClass=class_path(CAT))
        onward = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=held))]
        cast = g.cast("CastToActor", u.Actor.static_class(), u.load_class(None, class_path(CAT)))
        g.step(cast)
        link(held, inp(cast, "Object"))
        onward.append(out(cast, "CastFailed"))
        cat = cast_out(cast)
        onward.append(g.branch(g.pure("KismetMathLibrary:BooleanAND", A=own(CAT, "Carried", cat),
                                      B=g.pure("KismetMathLibrary:EqualEqual_IntInt", A=own(CAT, "AimOn", cat), B=-1))))
        g.ret(g.g.add_return_node(), Words=g.pure(class_path(CAT) + ":RefusalText", target=cat, result="Text"), Resting=False, Blocked=True)
        joined = g.at(g.g.add_branch_node())
        feed(joined, "Condition", True)
        for way in onward:
            link(way, inp(joined, "execute"))
        g = Graph(g.g, out(joined, "then"))
        g.x, g.y = 1400, 600
    standing = g.branch(at_least(own(REST, "Spot", rest), 0))
    # #3154: resting with nothing to use, the web's prompt names only the way up (src/main.js updateFocus)
    g.ret(result, Words=pad_text(g, "Mellanslag – res dig", "A – res dig"), Resting=True)

    g = Graph(g.g, standing)
    g.x, g.y = 2600, 600
    # #3117: E goes to the hand first (build_hand.py TryUse), so the seat comes after a thing in the hand (put down), a
    # figure in view (greeted: its own menu says so), a thing to take up and the cat
    hand = part(pawn, HAND)
    need(g.pure("KismetMathLibrary:Less_IntInt", A=own(HAND, "Held", hand), B=0))
    use = g.g.add_return_node()
    g.at(use, 2600, 1500)
    feed(use, "Words", pad_text(g, "E · Använd", "X · Använd"))
    feed(use, "Resting", False)

    def merge(ways):
        node = g.at(g.g.add_branch_node())
        feed(node, "Condition", True)
        for way in ways:
            link(way, inp(node, "execute"))
        joined = Graph(g.g, out(node, "then"))
        joined.x, joined.y = g.x, g.y
        return joined

    aimed = params["Aimed"]
    clear = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=aimed))]
    other = g.branch(g.pure("KismetMathLibrary:ClassIsChildOf", TestClass=g.pure("GameplayStatics:GetObjectClass", Object=aimed),
                            ParentClass=class_path(PEER)))
    link(g.exec, inp(none, "execute"))
    g = merge([other])
    tags = own("/Script/Engine.Actor", "Tags", aimed)
    clear.append(g.branch(at_least(g.pure(array + "Array_Length", TargetArray=tags), 1)))
    clear.append(g.branch(g.pure("KismetStringLibrary:StartsWith", InPrefix="carry:", SearchCase="IgnoreCase",
                                 SourceString=g.pure("KismetStringLibrary:Conv_NameToString", InName=item(tags, 0)))))
    link(g.exec, inp(use, "execute"))
    g = merge(clear)
    if u.load_class(None, class_path(CAT)):  # build_indoor_cats.py UseCat's aim
        found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=class_path(CAT))
        away = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))]
        cast = g.cast("CastToActor", u.Actor.static_class(), u.load_class(None, class_path(CAT)))
        g.step(cast)
        link(found, inp(cast, "Object"))
        away.append(out(cast, "CastFailed"))
        cat = cast_out(cast)
        away.append(g.branch(own(CAT, "Visible", cat)))
        away.append(g.branch(at_least(own(CAT, "Figure", cat), 0)))
        camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
        eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
        ahead = g.pure("KismetMathLibrary:GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
        middle = g.pure("KismetMathLibrary:Add_VectorVector", B=g.pure("KismetMathLibrary:MakeVector", X="0.0", Y="0.0", Z=str(CAT_LIFT)),
                        A=g.pure("Actor:K2_GetActorLocation", target=item(own(CAT, "FigureActors", cat), own(CAT, "Figure", cat))))
        along = g.pure("KismetMathLibrary:Dot_VectorVector", B=ahead, A=g.pure("KismetMathLibrary:Subtract_VectorVector", A=middle, B=eye))
        near = g.pure("KismetMathLibrary:Add_VectorVector", A=eye, B=g.pure("KismetMathLibrary:Multiply_VectorFloat", A=ahead, B=along))
        away.append(g.branch(g.pure("KismetMathLibrary:InRange_FloatFloat", Value=along, Min="0.0", InclusiveMin=True, InclusiveMax=True,
                                    Max=g.pure("KismetMathLibrary:Add_DoubleDouble", A=params["Distance"], B=str(CAT_RADIUS)))))
        away.append(g.branch(g.pure("KismetMathLibrary:LessEqual_DoubleDouble", B=str(CAT_RADIUS),
                                    A=g.pure("KismetMathLibrary:Vector_Distance", V1=middle, V2=near))))
        link(g.exec, inp(use, "execute"))
        g = merge(away)
    if u.load_class(None, class_path(DRAWINGS)):
        # #3135: aimed at the desk sheet, E is the drawing's (src/drawing.js target: "rita på" / "lägga tillbaka teckningen
        # på" pappret), not the desk chair's
        drawings = part(pc, DRAWINGS)
        g.run(class_path(DRAWINGS) + ":Look", target=drawings)
        chair = g.branch(g.pure(class_path(DRAWINGS) + ":AimedDesk", target=drawings, result="Aims"))
        verb = g.pure("KismetMathLibrary:SelectString", A="lägga tillbaka teckningen på pappret", B="rita på pappret",
                      bPickA=own(DRAWINGS, "Holding", drawings))
        g.ret(g.g.add_return_node(), Words=concat(g, key, verb), Resting=False)  # (its own return node: `result` is resting's)
        g = Graph(g.g, chair)
        g.x, g.y = 4000, 600
    picked = g.run(class_path(REST) + ":PickSpot", target=rest)
    index = out(picked, "Index")
    # #3116: no free spot in view: a piece whose every spot is taken says so (src/rest.js restTarget blocked / blockedText)
    full = Graph(g.g, g.branch(at_least(index, 0)))
    full.x, full.y = g.x, g.y + 900
    taken = full.run(class_path(REST) + ":PickBlocked", target=rest)
    misses.append(full.branch(at_least(out(taken, "Index"), 0)))
    full.ret(full.g.add_return_node(), Words=own(REST, "BlockedText", rest), Resting=False, Blocked=True)
    need(g.pure("KismetMathLibrary:Less_IntInt", A=index, B=g.pure(array + "Array_Length", TargetArray=g.get("RestWords"))))
    plain = []
    if u.load_class(None, class_path(BED_CARE)):
        care = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=class_path(BED_CARE))
        plain.append(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=care)))
        cast = g.cast("CastToActorComponent", u.ActorComponent.static_class(), u.load_class(None, class_path(BED_CARE)))
        g.step(cast)
        link(care, inp(cast, "Object"))
        plain.append(out(cast, "CastFailed"))
        part_of = cast_out(cast)
        units = own(BED_CARE, "SpotUnit", part_of)
        plain.append(g.branch(g.pure("KismetMathLibrary:Less_IntInt", A=index, B=g.pure(array + "Array_Length", TargetArray=units))))
        unit = item(units, index)
        plain.append(g.branch(at_least(unit, 0)))
        rumpled = g.pure(array + "Array_Contains", TargetArray=own(BED_CARE, "Rumpled", part_of),
                         ItemToFind=item(own(BED_CARE, "UnitIds", part_of), unit))
        plain.append(g.branch(rumpled))
        make = g.g.add_return_node()
        g.ret(make, Words=concat(g, key, "bädda ", item(own(BED_CARE, "UnitNames", part_of), unit)), Resting=False)
    seat = g.g.add_return_node()
    if not plain:
        plain.append(g.exec)
    g.at(seat, g.x, 1100)
    for way in plain:
        link(way, inp(seat, "execute"))
    feed(seat, "Words", concat(g, key, item(g.get("RestWords"), index)))
    feed(seat, "Resting", False)
    for miss in misses:
        link(miss, inp(none, "execute"))
    feed(none, "Words", "")
    feed(none, "Resting", False)


def content_text(g, box_name):
    """The TextBlock inside the InvalidationBox variable `box_name` (exec cast in the chain)."""
    content = g.pure("/Script/UMG.ContentWidget:GetContent", target=g.get(box_name))
    cast = g.cast("CastToTextBlock", None)
    g.step(cast)
    link(content, inp(cast, "Object"))
    return cast_out(cast)


def set_label(g, box_name, words):
    block = content_text(g, box_name)
    g.run("/Script/UMG.TextBlock:SetText", target=block, InText=text(g, words))


def visibility(g, widget_pin, visible, hidden="Collapsed", shown="SelfHitTestInvisible"):
    """SetVisibility(shown) when `visible` (a bool pin) else hidden; continues after both."""
    otherwise = g.branch(visible)
    g.run("/Script/UMG.Widget:SetVisibility", target=widget_pin, InVisibility=shown)
    side = Graph(g.g, otherwise)
    side.x, side.y = g.x - 300, g.y + 400
    side.run("/Script/UMG.Widget:SetVisibility", target=widget_pin, InVisibility=hidden)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    link(side.exec, inp(seq, "execute"))


def pad_active(wbp):
    """#2816: PadActive() -> Pad, true while the owning player's last input came from the gamepad (the tag that
    build_gamepad.py's Device puts on the pawn's BPC_LundenGamepad). False without a player, pawn or component."""
    g, _, result = function(wbp, "PadActive", outputs=[("Pad", BOOL)], pure=True)
    pc = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    misses = [g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))]
    pawn = g.pure("Controller:K2_GetPawn", target=pc)
    misses.append(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn)))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=class_path(GAMEPAD))
    misses.append(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found)))
    g.ret(result, Pad=g.pure("ActorComponent:ComponentHasTag", target=found, Tag=PAD_TAG))
    no = g.g.add_return_node()
    g.at(no, g.x, 500)
    for miss in misses:
        link(miss, inp(no, "execute"))
    feed(no, "Pad", False)


def pad_text(g, keyboard, pad):
    """The prompt words for the last input device (#2816): `pad` while PadActive, else `keyboard`."""
    return select_string(g, g.pure(class_path(HUD) + ":PadActive", result="Pad"), pad, keyboard)


def measure_hud(wbp, tree):
    """Track two native surface hits and project their marks onto the HUD."""
    label = tree.label("MeasureLabel", "Root", "", size=16, color=WHITE, bold=True, box=True)
    canvas_slot(label, (0.5, 0.5, 0.5, 0.5), (0.5, 0), (0, 40))
    label.set_visibility(u.SlateVisibility.COLLAPSED)
    ruler = tree.add(u.Image, "MeasureLine", "Root")
    canvas_slot(ruler, (0, 0, 0, 0), (0, 0.5), size=(1, 2))
    ruler.set_editor_property("render_transform_pivot", u.Vector2D(0, 0.5))
    round_brush(ruler, RED)
    ruler.set_visibility(u.SlateVisibility.COLLAPSED)
    markers = ("MeasureFirstMark", "MeasureSecondMark")
    for name in markers:
        mark = tree.add(u.Image, name, "Root")
        canvas_slot(mark, (0, 0, 0, 0), (0.5, 0.5), size=(10, 10))
        round_brush(mark, RED)
        mark.set_visibility(u.SlateVisibility.COLLAPSED)

    vector = BP.get_struct_type(u.Vector.static_struct())
    actors = BP.get_array_type(BP.get_object_reference_type(u.Actor.static_class()))
    variables(wbp, {"MeasureIgnored": actors, "MeasureActive": BOOL, "MeasurePoints": INT, "MeasureFirst": vector, "MeasureSecond": vector,
                    "MeasureMetres": REAL})
    # UpdateMeasureLabel(): the readout for the points so far, with the keys of the last input device (#2816: the pad
    # picks with RT and ends with the D-pad's right, build_ui input_assets)
    g, _, _ = function(wbp, "UpdateMeasureLabel")
    g.branch(g.get("MeasureActive"))
    points = g.get("MeasurePoints")
    first = pad_text(g, "Klicka på första mätpunkten", "Tryck RT på första mätpunkten")
    second = pad_text(g, "Klicka på andra mätpunkten", "Tryck RT på andra mätpunkten")
    metres = concat(g, number_text(g, g.get("MeasureMetres"), 2), " m")
    lead = select_string(g, g.pure("KismetMathLibrary:EqualEqual_IntInt", A=points, B=1), second,
                         select_string(g, g.pure("KismetMathLibrary:GreaterEqual_IntInt", A=points, B=2), metres, first))
    set_label(g, "MeasureLabel", concat(g, lead, pad_text(g, " · Q avslutar", " · Styrkors höger avslutar")))

    g, p, _ = function(wbp, "SetMeasureMode", [("Active", BOOL)])
    g.set("MeasureActive", p["Active"])
    g.set("MeasurePoints", 0)
    g.set("MeasureMetres", "0.0")
    g.run(class_path(HUD) + ":UpdateMeasureLabel")
    visibility(g, g.get("MeasureLabel"), p["Active"])
    for name in (*markers, "MeasureLine"):
        g.run("/Script/UMG.Widget:SetVisibility", target=g.get(name), InVisibility="Collapsed")

    g, ray, _ = function(wbp, "MeasureAlongView", [("Start", vector), ("End", vector)])
    g.branch(g.get("MeasureActive"))
    pc = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    ignore = g.named("Utilities|Array|MakeArray")
    g.set("MeasureIgnored", out(ignore, "Array"))
    link(g.pure("Controller:K2_GetPawn", target=pc), inp(ignore, "[0]"))
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=ray["Start"], End=ray["End"], bTraceComplex=True,
                  ActorsToIgnore=g.get("MeasureIgnored"))
    g.branch(out(trace, "ReturnValue"))
    hit = g.call("GameplayStatics:BreakHitResult")
    link(out(trace, "OutHit"), inp(hit, "Hit"))
    actor = out(hit, "HitActor")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=actor))
    hidden = g.at(g.g.add_get_member_variable_node("bHidden", "/Script/Engine.Actor"))
    link(actor, inp(hidden, "self"))
    through = g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=out(hidden, "bHidden")))
    # Imported collision proxies are hidden actors. A new trace past each proxy finds the visible face.
    retry = Graph(g.g, through)
    retry.x, retry.y = g.x, 370
    retry.run("KismetArrayLibrary:Array_AddUnique", TargetArray=retry.get("MeasureIgnored"), NewItem=actor)
    length = retry.pure("KismetArrayLibrary:Array_Length", TargetArray=retry.get("MeasureIgnored"))
    retry.branch(retry.pure("KismetMathLibrary:Less_IntInt", A=length, B=16))
    link(retry.exec, inp(trace, "execute"))
    surface = out(hit, "ImpactPoint")
    first = g.branch(g.pure("KismetMathLibrary:EqualEqual_IntInt", A=g.get("MeasurePoints"), B=1))
    g.set("MeasureSecond", surface)
    g.set("MeasurePoints", 2)
    delta = g.pure("KismetMathLibrary:Subtract_VectorVector", A=g.get("MeasureSecond"), B=g.get("MeasureFirst"))
    g.set("MeasureMetres", g.pure("KismetMathLibrary:Divide_DoubleDouble",
                                  A=g.pure("KismetMathLibrary:VSize", A=delta), B="100.0"))
    g.run(class_path(HUD) + ":UpdateMeasureLabel")
    side = Graph(g.g, first)
    side.x, side.y = g.x, 600
    side.set("MeasureFirst", surface)
    side.set("MeasurePoints", 1)
    side.set("MeasureMetres", "0.0")
    side.run(class_path(HUD) + ":UpdateMeasureLabel")

    g, _, _ = function(wbp, "PickMeasurePoint")
    g.branch(g.get("MeasureActive"))
    pc = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    camera = g.at(g.g.add_get_member_variable_node("PlayerCameraManager", "/Script/Engine.PlayerController"))
    link(pc, inp(camera, "self"))
    cam = out(camera, "PlayerCameraManager")
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=cam)
    rotation = g.pure("PlayerCameraManager:GetCameraRotation", target=cam)
    view = g.pure("KismetMathLibrary:MakeTransform", Location=eye, Rotation=rotation)
    end = g.pure("KismetMathLibrary:TransformLocation", T=view, Location=f"(X={MEASURE_REACH_CM},Y=0,Z=0)")
    g.run(class_path(HUD) + ":MeasureAlongView", Start=eye, End=end)

    g, _, _ = function(wbp, "UpdateMeasureMarks")
    g.branch(g.get("MeasureActive"))
    pc = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    positions, visible = [], []
    for index, name in enumerate(markers, 1):
        marker = g.get(name)
        point = g.get("MeasureFirst" if index == 1 else "MeasureSecond")
        projection = g.call("/Script/UMG.WidgetLayoutLibrary:ProjectWorldLocationToWidgetPosition")
        # The HUD covers the whole viewport, including any black bars in the camera view.
        feed_all(projection, {"PlayerController": pc, "WorldLocation": point, "bPlayerViewportRelative": False})
        valid = g.pure("KismetMathLibrary:GreaterEqual_IntInt", A=g.get("MeasurePoints"), B=index)
        shown = g.pure("KismetMathLibrary:BooleanAND", A=valid, B=out(projection, "ReturnValue"))
        screen = out(projection, "ScreenPosition")
        visibility(g, marker, shown)
        g.run("/Script/UMG.Widget:SetRenderTranslation", target=marker, Translation=screen)
        positions.append(screen)
        visible.append(shown)
    line = g.get("MeasureLine")
    visibility(g, line, g.pure("KismetMathLibrary:BooleanAND", A=visible[0], B=visible[1]))
    delta = g.pure("KismetMathLibrary:Subtract_Vector2DVector2D", A=positions[1], B=positions[0])
    components = g.call("KismetMathLibrary:BreakVector2D")
    link(delta, inp(components, "InVec"))
    angle = g.pure("KismetMathLibrary:DegAtan2", Y=out(components, "Y"), X=out(components, "X"))
    scale = g.pure("KismetMathLibrary:MakeVector2D", X=g.pure("KismetMathLibrary:VSize2D", A=delta), Y="1.0")
    g.run("/Script/UMG.Widget:SetRenderTranslation", target=line, Translation=positions[0])
    g.run("/Script/UMG.Widget:SetRenderTransformAngle", target=line, Angle=angle)
    g.run("/Script/UMG.Widget:SetRenderScale", target=line, Scale=scale)


# WBP_LundenHud ------------------------------------------------------------------------------------------------------

LETTERS = (("LetterN", "N", 0, RED), ("LetterE", "Ö", 90, WHITE), ("LetterS", "S", 180, WHITE), ("LetterW", "V", 270, WHITE))
COMPASS = 64  # px, the web's --badge-height-ish compass disc (index.html #compass, interactions.md #767)
LETTER_RADIUS = 24


def visitor_count(wbp):
    g, p, _ = function(wbp, "SetVisitors", [("Count", INT)])
    g.branch(g.pure("KismetMathLibrary:NotEqual_IntInt", A=g.get("VisitorsCount"), B=p["Count"]))
    g.set("VisitorsCount", p["Count"])
    shown = g.pure("KismetMathLibrary:Greater_IntInt", A=p["Count"], B=0)
    visibility(g, g.get("Visitors"), shown)
    number = g.pure("KismetStringLibrary:Conv_IntToString", InInt=p["Count"])
    set_label(g, "Visitors", concat(g, "Spelare online: ", number))

    g, p, _ = function(wbp, "UpdateVisitors", [("Delta", REAL)])
    elapsed = g.pure("KismetMathLibrary:Add_DoubleDouble", A=g.get("VisitorsElapsed"), B=p["Delta"])
    g.set("VisitorsElapsed", elapsed)
    g.branch(g.pure("KismetMathLibrary:GreaterEqual_DoubleDouble", A=g.get("VisitorsElapsed"), B=WATCH_SECONDS))
    g.set("VisitorsElapsed", "0.0")
    pawn = g.pure("/Script/UMG.UserWidget:GetOwningPlayerPawn")
    network = u.load_class(None, class_path(NETWORK))
    active = g.pure("KismetMathLibrary:Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused"))
    inactive = g.branch(g.pure("KismetMathLibrary:BooleanAND", A=active,
                               B=g.pure("KismetSystemLibrary:IsValid", Object=pawn)))
    component = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=class_path(NETWORK))
    cast = g.cast("CastToActorComponent", u.ActorComponent.static_class(), network)
    g.step(cast)
    link(component, inp(cast, "Object"))
    member = g.at(g.g.add_get_member_variable_node("OnlineVisitors", class_path(NETWORK)))
    link(cast_out(cast), inp(member, "self"))

    me = class_path(HUD)
    g.run(me + ":SetVisitors", Count=out(member, "OnlineVisitors"))
    missing = Graph(g.g, out(cast, "CastFailed"))
    missing.x, missing.y = g.x - 300, 450
    clear = missing.run(me + ":SetVisitors", Count=0)
    link(inactive, inp(clear, "execute"))



def auto_quality(wbp):
    """#2525: Auto's regulator on the HUD (it ticks with the game; src/quality.js `update`/`judge`, simplified as AUTO
    says). AutoOn = Auto mode; AutoLive = not under automation (tests set it to feed their own frames). The level moves
    only through AutoStep, which saves it as graphics.auto and applies the engine's scalability level."""
    variables(wbp, {"AutoOn": BOOL, "AutoLive": BOOL, "AutoBudget": REAL, "AutoLevel": INT, "AutoWindow": REAL,
                    "AutoFrames": INT, "AutoSum": REAL, "AutoHitches": INT, "AutoOver": INT, "AutoRoom": INT,
                    "AutoSettle": REAL, "AutoBlocked": REAL, "AutoBackoff": REAL, "AutoBackoffNext": REAL,
                    "AutoTrial": INT, "AutoTrialFrom": INT, "AutoLastMs": REAL, "AutoLastOver": BOOL,
                    "AutoLastRoom": BOOL, "AutoSteps": INT})
    me = class_path(HUD)
    lib = class_path(LIBRARY)
    save_lib = class_path(SAVE_LIBRARY)
    M = "KismetMathLibrary:"

    def add(g, a, b, kind="DoubleDouble"):
        return g.pure(M + "Add_" + kind, A=a, B=b)

    # ClearAutoWindow(): forget the window in progress; the next `settle` s are not judged (after a step or a pause)
    g, _, _ = function(wbp, "ClearAutoWindow")
    for name, zero in (("AutoWindow", "0.0"), ("AutoFrames", 0), ("AutoSum", "0.0"), ("AutoHitches", 0)):
        g.set(name, zero)
    g.set("AutoSettle", AUTO["settle"])

    # ResetAuto(): mode, target and level from the save and the engine (at start, after a mode or target change)
    g, _, _ = function(wbp, "ResetAuto")
    g.set("AutoOn", g.pure(lib + ":AutoGraphics", result="Auto"))
    g.set("AutoLive", g.pure(M + "Not_PreBool", A=g.pure(lib + ":Automated", result="Quiet")))
    fps = g.pure(M + "Conv_IntToDouble", InInt=g.pure(lib + ":TargetFps", result="Fps"))
    g.set("AutoBudget", g.pure(M + "Divide_DoubleDouble", A="1.0", B=fps))
    level = g.pure("GameUserSettings:GetOverallScalabilityLevel", target=g.pure("GameUserSettings:GetGameUserSettings"))
    g.set("AutoLevel", g.pure(M + "Clamp", Value=level, Min=0, Max=AUTO_TOP))
    for name, zero in (("AutoOver", 0), ("AutoRoom", 0), ("AutoTrial", 0), ("AutoBlocked", "0.0"), ("AutoBackoff", "0.0")):
        g.set(name, zero)
    g.set("AutoBackoffNext", AUTO["backoff"])
    g.run(me + ":ClearAutoWindow")

    # SetAutoLive(Live): lets a test run the regulator under automation (Python cannot set a widget variable)
    g, p, _ = function(wbp, "SetAutoLive", [("Live", BOOL)])
    g.set("AutoLive", p["Live"])

    # AutoStep(Level): move to a level, save it as Auto's own and apply it
    g, p, _ = function(wbp, "AutoStep", [("Level", INT)])
    g.set("AutoLevel", g.pure(M + "Clamp", Value=p["Level"], Min=0, Max=AUTO_TOP))
    put = g.call(save_lib + ":SetSetting")
    g.step(put)
    feed(put, "Key", "graphics.auto")
    feed(put, "Value", g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("AutoLevel")))
    g.run(lib + ":ApplyQualityLevel", Level=g.get("AutoLevel"))
    g.set("AutoSteps", add(g, g.get("AutoSteps"), 1, "IntInt"))
    g.set("AutoOver", 0)
    g.set("AutoRoom", 0)
    g.run(me + ":ClearAutoWindow")

    # JudgeTrial(): a step up is kept only when `trialWindows` windows in a row have headroom; else back, and no new
    # trial for AutoBackoff s (doubling)
    g, _, _ = function(wbp, "JudgeTrial")
    failed = g.pure(M + "BooleanOR", A=g.get("AutoLastOver"), B=g.pure(M + "Not_PreBool", A=g.get("AutoLastRoom")))
    passed = g.branch(failed)
    g.set("AutoTrial", 0)
    g.set("AutoBackoff", g.get("AutoBackoffNext"))
    g.set("AutoBackoffNext", g.pure(M + "FMin", A=g.pure(M + "Multiply_DoubleDouble", A=g.get("AutoBackoffNext"), B="2.0"),
                                    B=AUTO["backoffMax"]))
    g.run(me + ":AutoStep", Level=g.get("AutoTrialFrom"))
    side = Graph(g.g, passed)
    side.x, side.y = g.x, 500
    side.set("AutoTrial", side.pure(M + "Subtract_IntInt", A=side.get("AutoTrial"), B=1))

    # JudgeSteady(): `downAfter` over windows in a row step down (and block steps up for `blocked` s); `upAfter`
    # headroom windows in a row start a trial one level up
    g, _, _ = function(wbp, "JudgeSteady")
    g.set("AutoOver", g.pure(M + "SelectInt", A=add(g, g.get("AutoOver"), 1, "IntInt"), B=0, bPickA=g.get("AutoLastOver")))
    g.set("AutoRoom", g.pure(M + "SelectInt", A=add(g, g.get("AutoRoom"), 1, "IntInt"), B=0, bPickA=g.get("AutoLastRoom")))
    down = g.pure(M + "BooleanAND", A=g.pure(M + "GreaterEqual_IntInt", A=g.get("AutoOver"), B=AUTO["downAfter"]),
                  B=g.pure(M + "Greater_IntInt", A=g.get("AutoLevel"), B=0))
    no_down = g.branch(down)
    g.run(me + ":AutoStep", Level=g.pure(M + "Subtract_IntInt", A=g.get("AutoLevel"), B=1))
    g.set("AutoBlocked", AUTO["blocked"])
    up = Graph(g.g, no_down)
    up.x, up.y = g.x, 600
    ready = up.pure(M + "BooleanAND",
                    A=up.pure(M + "BooleanAND", A=up.pure(M + "GreaterEqual_IntInt", A=up.get("AutoRoom"), B=AUTO["upAfter"]),
                              B=up.pure(M + "Less_IntInt", A=up.get("AutoLevel"), B=AUTO_TOP)),
                    B=up.pure(M + "BooleanAND", A=up.pure(M + "LessEqual_DoubleDouble", A=up.get("AutoBlocked"), B="0.0"),
                              B=up.pure(M + "LessEqual_DoubleDouble", A=up.get("AutoBackoff"), B="0.0")))
    up.branch(ready)
    up.set("AutoTrialFrom", up.get("AutoLevel"))
    up.run(me + ":AutoStep", Level=add(up, up.get("AutoLevel"), 1, "IntInt"))
    up.set("AutoTrial", AUTO["trialWindows"])

    # JudgeAuto(): one finished window: its mean frame time and hitch share against the target's budget
    g, _, _ = function(wbp, "JudgeAuto")
    frames = g.pure(M + "Conv_IntToDouble", InInt=g.get("AutoFrames"))
    mean = g.pure(M + "Divide_DoubleDouble", A=g.get("AutoSum"), B=frames)
    share = g.pure(M + "Divide_DoubleDouble", A=g.pure(M + "Conv_IntToDouble", InInt=g.get("AutoHitches")), B=frames)
    budget = g.get("AutoBudget")
    g.set("AutoLastMs", g.pure(M + "Multiply_DoubleDouble", A=mean, B="1000.0"))
    over = g.pure(M + "BooleanOR",
                  A=g.pure(M + "Greater_DoubleDouble", A=mean, B=g.pure(M + "Multiply_DoubleDouble", A=budget, B=AUTO["over"])),
                  B=g.pure(M + "GreaterEqual_DoubleDouble", A=share, B=AUTO["hitchShare"]))
    g.set("AutoLastOver", over)
    room = g.pure(M + "BooleanAND",
                  A=g.pure(M + "LessEqual_DoubleDouble", A=mean, B=g.pure(M + "Multiply_DoubleDouble", A=budget, B=AUTO["headroom"])),
                  B=g.pure(M + "EqualEqual_IntInt", A=g.get("AutoHitches"), B=0))
    g.set("AutoLastRoom", room)
    for name, zero in (("AutoWindow", "0.0"), ("AutoFrames", 0), ("AutoSum", "0.0"), ("AutoHitches", 0)):
        g.set(name, zero)
    steady = g.branch(g.pure(M + "Greater_IntInt", A=g.get("AutoTrial"), B=0))
    g.run(me + ":JudgeTrial")
    side = Graph(g.g, steady)
    side.x, side.y = g.x, 500
    side.run(me + ":JudgeSteady")

    # UpdateAutoQuality(Delta): every frame while Auto runs and the game is not paused (the menu pauses it)
    g, p, _ = function(wbp, "UpdateAutoQuality", [("Delta", REAL)])
    g.branch(g.pure(M + "BooleanAND", A=g.get("AutoOn"), B=g.get("AutoLive")))
    for name in ("AutoBlocked", "AutoBackoff"):
        g.set(name, g.pure(M + "FMax", A=g.pure(M + "Subtract_DoubleDouble", A=g.get(name), B=p["Delta"]), B="0.0"))
    paused = g.branch(g.pure(M + "Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")))
    stall = g.branch(g.pure(M + "LessEqual_DoubleDouble", A=p["Delta"], B=IGNORE_OVER))
    clear = Graph(g.g, paused)
    clear.x, clear.y = g.x, 500
    clear_call = clear.run(me + ":ClearAutoWindow")
    link(stall, inp(clear_call, "execute"))
    settling = g.branch(g.pure(M + "LessEqual_DoubleDouble", A=g.get("AutoSettle"), B="0.0"))
    wait = Graph(g.g, settling)
    wait.x, wait.y = g.x, 800
    wait.set("AutoSettle", wait.pure(M + "Subtract_DoubleDouble", A=wait.get("AutoSettle"), B=p["Delta"]))
    g.set("AutoFrames", add(g, g.get("AutoFrames"), 1, "IntInt"))
    g.set("AutoSum", add(g, g.get("AutoSum"), p["Delta"]))
    hitch = g.pure(M + "GreaterEqual_DoubleDouble", A=p["Delta"],
                   B=g.pure(M + "Multiply_DoubleDouble", A=g.get("AutoBudget"), B=AUTO["hitch"]))
    g.set("AutoHitches", add(g, g.get("AutoHitches"), g.pure(M + "Conv_BoolToInt", InBool=hitch), "IntInt"))
    g.set("AutoWindow", add(g, g.get("AutoWindow"), p["Delta"]))
    g.branch(g.pure(M + "GreaterEqual_DoubleDouble", A=g.get("AutoWindow"), B=AUTO["window"]))
    g.run(me + ":JudgeAuto")


def hud(values):
    wbp = widget_blueprint(HUD)
    tree = Tree(wbp)
    root = tree.add(u.CanvasPanel, "Root", None)
    root.set_visibility(u.SlateVisibility.SELF_HIT_TEST_INVISIBLE)
    # #3408: leave the compass in place. Two rounded bars avoid a font-dependent pause glyph.
    pause = tree.add(u.Button, "BtnPause", "Root")
    canvas_slot(pause, (1, 0, 1, 0), (1, 0.5), (-16 - COMPASS - 12, 16 + COMPASS / 2), (44, 44))
    pause.set_editor_property("is_focusable", False)
    pause.set_tool_tip_text(u.Text("Pausmeny (Esc)"))
    pause.set_cursor(u.MouseCursor.HAND)
    pause.set_editor_property("widget_style", menu_look.button_style(
        menu_look.box_brush(linear((0.01, 0.02, 0.03, 0.65)), 22, linear((1, 1, 1, 0.55)), 1),
        menu_look.box_brush(menu_look.ACCENT, 22, menu_look.WHITE, 1),
        menu_look.box_brush(menu_look.INK, 22, menu_look.WHITE, 1)))
    icon = tree.add(u.CanvasPanel, "PauseIcon", "BtnPause")
    icon.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
    slot = icon.get_editor_property("slot")
    slot.set_padding(u.Margin(0, 0, 0, 0))
    slot.set_horizontal_alignment(u.HorizontalAlignment.H_ALIGN_FILL)
    slot.set_vertical_alignment(u.VerticalAlignment.V_ALIGN_FILL)
    for side, offset in (("Left", -5), ("Right", 5)):
        bar = tree.add(u.Image, "Pause" + side, "PauseIcon")
        canvas_slot(bar, (0.5, 0.5, 0.5, 0.5), (0.5, 0.5), (offset, 0), (5, 18))
        round_brush(bar, WHITE, 2)
    compass = tree.add(u.CanvasPanel, "Compass", "Root")
    canvas_slot(compass, (1, 0, 1, 0), (1, 0), (-16, 16), (COMPASS, COMPASS))
    disc = tree.add(u.Image, "Disc", "Compass")
    canvas_slot(disc, (0, 0, 1, 1), (0, 0))
    round_brush(disc, (0.01, 0.02, 0.03, 0.55))
    rose = tree.add(u.InvalidationBox, "Rose", "Compass")
    rose.set_editor_property("can_cache", False)
    canvas_slot(rose, (0, 0, 1, 1), (0, 0))
    needle = tree.add(u.CanvasPanel, "Needle", "Rose")
    for name, rgba, top in (("NorthArrow", RED, 14), ("SouthArrow", (0.7, 0.72, 0.74, 1), 32)):
        arrow = tree.add(u.Image, name, "Needle")
        canvas_slot(arrow, (0, 0, 0, 0), (0, 0), (COMPASS / 2 - 2, top), (4, 18))
        arrow.set_editor_property("color_and_opacity", linear(rgba))
    dot = tree.add(u.Image, "Hub", "Needle")
    canvas_slot(dot, (0, 0, 0, 0), (0.5, 0.5), (COMPASS / 2, COMPASS / 2), (4, 4))
    round_brush(dot, WHITE)
    for name, letter, _, rgba in LETTERS:
        holder = tree.label(name, "Compass", letter, size=10, color=rgba, bold=True, box=True)
        canvas_slot(holder, (0, 0, 0, 0), (0.5, 0.5), (COMPASS / 2, COMPASS / 2))
    fps = tree.label("Fps", "Root", "— FPS", size=14, color=WHITE, bold=True, box=True)
    canvas_slot(fps, (0, 0, 0, 0), (0, 0), (16, 16))
    fps_text = WIDGETS.find_source_widget_by_name(wbp, "FpsText")
    fps_text.set_editor_property("shadow_offset", u.Vector2D(1, 1))
    fps_text.set_editor_property("shadow_color_and_opacity", linear((0, 0, 0, 0.8)))

    visitors = tree.label("Visitors", "Root", "", size=14, color=WHITE, bold=True, box=True)
    canvas_slot(visitors, (0, 0, 0, 0), (0, 0), (16, 38))
    visitors.set_visibility(u.SlateVisibility.COLLAPSED)
    visitor_text = WIDGETS.find_source_widget_by_name(wbp, "VisitorsText")
    visitor_text.set_editor_property("shadow_offset", u.Vector2D(1, 1))
    visitor_text.set_editor_property("shadow_color_and_opacity", linear((0, 0, 0, 0.8)))

    prompt = tree.add(u.InvalidationBox, "UsePrompt", "Root")
    prompt.set_editor_property("can_cache", False)
    canvas_slot(prompt, (0.5, 0.5, 0.5, 0.5), (0.5, 0), (0, 24))
    background = tree.add(u.Border, "UsePromptBackground", "UsePrompt")
    background.set_brush_color(linear((0.01, 0.02, 0.03, 0.8)))
    background.set_padding(u.Margin(12, 6, 12, 6))
    prompt.set_visibility(u.SlateVisibility.COLLAPSED)
    # #2816: the words sit in an InvalidationBox (UsePromptLabel) so UpdateUsePrompt can name the pad's X instead of E
    tree.label("UsePromptLabel", "UsePromptBackground", "E · Använd", size=16, color=WHITE, bold=True, box=True)

    pad_active(wbp)
    measure_hud(wbp, tree)
    aim_dot = tree.add(u.Image, "AimDot", "Root")
    canvas_slot(aim_dot, (0.5, 0.5, 0.5, 0.5), (0.5, 0.5), size=(8, 8))
    round_brush(aim_dot, (1, 1, 1, 0.9))
    brush = aim_dot.get_editor_property("brush")
    outline = brush.get_editor_property("outline_settings")
    outline.set_editor_property("width", 1.0)
    outline.set_editor_property("color", slate((0, 0, 0, 0.35)))
    brush.set_editor_property("outline_settings", outline)
    aim_dot.set_editor_property("brush", brush)
    aim_dot.set_visibility(u.SlateVisibility.HIT_TEST_INVISIBLE)
    variables(wbp, {"UsePromptVisible": BOOL, "PromptElapsed": REAL, "PlanNorth": REAL, "Bearing": REAL, "ShowFps": BOOL, "Frames": INT, "FpsElapsed": REAL,
                    "FpsEvery": REAL, "FpsValue": INT, "LetterRadius": REAL, "VisitorsElapsed": REAL, "VisitorsCount": INT,
                    "RestWords": BP.get_array_type(STRING)})
    rest_prompt(wbp)
    me = class_path(HUD)
    lib = class_path(LIBRARY)
    auto_quality(wbp)

    # UpdateCompass(): bearing clockwise from true north, as src/compass.js; the rose turns by -bearing and the upright
    # letters sit at (sin, -cos)(cardinal - bearing) x LetterRadius from the centre
    g, _, _ = function(wbp, "UpdateCompass")
    player = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    valid = g.pure("KismetSystemLibrary:IsValid", Object=player)
    g.branch(valid)
    rotation = g.pure("Controller:GetControlRotation", target=player)
    split = g.call("KismetMathLibrary:BreakRotator")
    link(rotation, inp(split, "InRot"))
    raw = g.pure("KismetMathLibrary:Add_DoubleDouble", A=g.pure("KismetMathLibrary:Add_DoubleDouble", A=g.get("PlanNorth"), B="90.0"),
                 B=out(split, "Yaw"))
    signed = g.pure("KismetMathLibrary:NormalizeAxis", Angle=raw)
    negative = g.pure("KismetMathLibrary:Less_DoubleDouble", A=signed, B="0.0")
    bearing = g.pure("KismetMathLibrary:SelectFloat", A=g.pure("KismetMathLibrary:Add_DoubleDouble", A=signed, B="360.0"),
                     B=signed, bPickA=negative)
    g.set("Bearing", bearing)
    minus = g.pure("KismetMathLibrary:Multiply_DoubleDouble", A=g.get("Bearing"), B="-1.0")
    g.run("/Script/UMG.Widget:SetRenderTransformAngle", target=g.get("Rose"), Angle=minus)
    for name, _, cardinal, _ in LETTERS:
        angle = g.pure("KismetMathLibrary:Subtract_DoubleDouble", A=str(float(cardinal)), B=g.get("Bearing"))
        x = g.pure("KismetMathLibrary:Multiply_DoubleDouble", A=g.pure("KismetMathLibrary:DegSin", A=angle), B=g.get("LetterRadius"))
        y = g.pure("KismetMathLibrary:Multiply_DoubleDouble", A=g.pure("KismetMathLibrary:DegCos", A=angle), B=g.get("LetterRadius"))
        offset = g.pure("KismetMathLibrary:MakeVector2D", X=x, Y=g.pure("KismetMathLibrary:Multiply_DoubleDouble", A=y, B="-1.0"))
        g.run("/Script/UMG.Widget:SetRenderTranslation", target=g.get(name), Translation=offset)

    # UpdateFps(Delta): frames per FpsEvery window, rounded, as src/fps.js
    g, p, _ = function(wbp, "UpdateFps", [("Delta", REAL)])
    g.set("Frames", g.pure("KismetMathLibrary:Add_IntInt", A=g.get("Frames"), B=1))
    g.set("FpsElapsed", g.pure("KismetMathLibrary:Add_DoubleDouble", A=g.get("FpsElapsed"), B=p["Delta"]))
    g.branch(g.pure("KismetMathLibrary:GreaterEqual_DoubleDouble", A=g.get("FpsElapsed"), B=g.get("FpsEvery")))
    rate = g.pure("KismetMathLibrary:Divide_DoubleDouble", A=g.pure("KismetMathLibrary:Conv_IntToDouble", InInt=g.get("Frames")),
                  B=g.get("FpsElapsed"))
    g.set("FpsValue", g.pure("KismetMathLibrary:Round", A=rate))
    g.set("Frames", 0)
    g.set("FpsElapsed", "0.0")
    words = concat(g, g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get("FpsValue")), " FPS")
    set_label(g, "Fps", words)

    # Refresh(): show or hide the frame rate from hud.fps (default shown, like the web)
    g, _, _ = function(wbp, "Refresh")
    flag = g.call(lib + ":ReadFlag")
    feed(flag, "Key", "hud.fps")
    feed(flag, "Default", True)
    g.set("ShowFps", out(flag, "Value"))
    visibility(g, g.get("Fps"), g.get("ShowFps"))

    g, p, _ = function(wbp, "SetPlayIndicators", [("Show", BOOL)])
    visibility(g, g.get("AimDot"), p["Show"], shown="HitTestInvisible")
    visibility(g, g.get("BtnPause"), p["Show"], shown="Visible")

    g, p, _ = function(wbp, "SetUsePrompt", [("Show", BOOL)])
    g.branch(g.pure("KismetMathLibrary:NotEqual_BoolBool", A=g.get("UsePromptVisible"), B=p["Show"]))
    g.set("UsePromptVisible", p["Show"])
    visibility(g, g.get("UsePrompt"), p["Show"])

    g, p, _ = function(wbp, "UpdateUsePrompt", [("Delta", REAL)])
    elapsed = g.pure("KismetMathLibrary:Add_DoubleDouble", A=g.get("PromptElapsed"), B=p["Delta"])
    g.set("PromptElapsed", elapsed)
    g.branch(g.pure("KismetMathLibrary:GreaterEqual_DoubleDouble", A=g.get("PromptElapsed"), B=PROMPT_EVERY))
    g.set("PromptElapsed", "0.0")
    player = g.pure("/Script/UMG.Widget:GetOwningPlayer")
    paused = g.pure("GameplayStatics:IsGamePaused")
    busy = g.pure("KismetMathLibrary:BooleanOR", A=paused, B=g.get("MeasureActive"))
    can_trace = g.pure("KismetMathLibrary:BooleanAND", A=g.pure("KismetSystemLibrary:IsValid", Object=player),
                       B=g.pure("KismetMathLibrary:Not_PreBool", A=busy))
    unavailable = g.branch(can_trace)
    checked, no_hit = interaction_target(g.g, g.exec, u.load_class(None, DOOR), player, seat_lid=True)
    g.exec = out(checked, "then")
    g.x = 2150
    rest_at = g.run(me + ":RestPrompt")  # (#2829: while resting the prompt at a door also says how to get up)
    # #2849: a door that refuses to shut (an open fridge or freezer with a drawer out) shows the web's reason instead
    aimed = cast_out(checked)
    reason = g.at(g.g.add_get_member_variable_node("BlockedText", DOOR))
    link(aimed, inp(reason, "self"))
    # #3154: a door's use is a simple action, so the crosshair stays clear (src/main.js updateFocus); a refusal still
    # says why, and resting the prompt names the use and the way up as alternatives
    use = select_string(g, out(rest_at, "Resting"), pad_text(g, "Använd · Mellanslag – res dig", "Använd · A – res dig"), "")
    words = select_string(g, g.pure(DOOR + ":Blocked", target=aimed, result="IsBlocked"), out(reason, "BlockedText"), use)
    set_label(g, "UsePromptLabel", words)
    simple = g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=words, B=""))
    g.run(me + ":SetUsePrompt", Show=True)
    hide = Graph(g.g, unavailable)
    hide.x, hide.y = 3600, 900
    hide_call = hide.run(me + ":SetUsePrompt", Show=False)
    link(simple, inp(hide_call, "execute"))
    # #2829: no door there: a seat, a sofa or a bed, or the way up
    r = Graph(g.g, no_hit)
    r.x, r.y = 2150, 440
    hit, = [node for node in g.g.list_all_nodes()
            if any(str(pin.get_pin_name()) == "HitActor" for pin in BP.list_output_pins(node))]
    near = r.pure("KismetMathLibrary:SelectFloat", A=out(hit, "Distance"), B="220.0", bPickA=out(hit, "bBlockingHit"))
    rest_call = r.run(me + ":RestPrompt", Aimed=out(hit, "HitActor"), Distance=near)
    link(out(checked, "CastFailed"), inp(rest_call, "execute"))
    # #3154: a seat, a bed to make, the desk sheet or a thing to take is a simple action: only the dot shows. RestPrompt
    # still names E's action (Words) for tests and tools; the HUD shows it only while resting (the way up)
    plain = r.branch(r.pure("KismetMathLibrary:BooleanOR", A=out(rest_call, "Resting"), B=out(rest_call, "Blocked")))  # (#3116: a refusal shows)
    link(plain, inp(hide_call, "execute"))
    set_label(r, "UsePromptLabel", out(rest_call, "Words"))
    r.run(me + ":SetUsePrompt", Show=True)

    visitor_count(wbp)
    ev = events(wbp)
    event(ev, wbp, "AddEvent|UserInterface|EventConstruct", "Construct", 0)
    ev.run(me + ":Refresh")
    ev.run(me + ":UpdateCompass")
    tick = event(ev, wbp, "AddEvent|UserInterface|EventTick", "Tick", 600)
    ev.run(me + ":UpdateCompass")
    ev.run(me + ":UpdateFps", Delta=out(tick, "InDeltaTime"))
    ev.run(me + ":UpdateAutoQuality", Delta=out(tick, "InDeltaTime"))
    ev.run(me + ":UpdateVisitors", Delta=out(tick, "InDeltaTime"))
    ev.run(me + ":UpdateUsePrompt", Delta=out(tick, "InDeltaTime"))
    ev.run(me + ":UpdateMeasureMarks")
    ev.run(me + ":UpdateMeasureLabel")  # #2816: follows a switch between the pad and the keyboard while measuring
    compiled(wbp)
    default = u.get_default_object(wbp.generated_class())
    default.set_editor_property("PlanNorth", values["planNorth"])
    default.set_editor_property("RestWords", values["restWords"])
    default.set_editor_property("ShowFps", True)
    default.set_editor_property("FpsEvery", FPS_EVERY)
    default.set_editor_property("LetterRadius", float(LETTER_RADIUS))
    return wbp


# WBP_LundenMenu -----------------------------------------------------------------------------------------------------

def bind_widget(ev, widget, name, assign_name, y):
    """Bind a delegate and return the event node generated by Assign."""
    before = {n.get_name() for n in ev.g.list_all_nodes()}
    choices = [str(n) for n in ev.g.list_available_nodes([widget]) if str(n).endswith("|" + assign_name)]
    assign = ev.g.create_node_from_name(choices[0], u.Vector2D(ev.x, ev.y), [widget]) if choices else None
    if not assign:
        raise RuntimeError(f"Could not create {assign_name} for {name}")
    ev.step(assign)
    widget.try_create_connection(inp(assign, "self"))  # the context pin may already be linked
    handler = [n for n in ev.g.list_all_nodes() if n.get_name() not in before
               and n.get_class().get_name() == "K2Node_CustomEvent"]
    if len(handler) != 1:
        raise RuntimeError(f"{assign_name} for {name} made {len(handler)} custom events")
    BP.set_node_pos(handler[0], u.IntPoint(0, y))
    return handler[0]


def menu(extensions, privacy, help_spec):
    wbp = widget_blueprint(MENU)
    tree = Tree(wbp)
    root = tree.add(u.CanvasPanel, "Root", None)
    look = menu_look.Look(tree, *menu_look.assets())  # #3122: the web menu's layout, colours, letters and pictures
    look.stage("Root")
    look.main_page(help_spec["intro"], extensions["menuButtons"])  # #2716: the web's texts (src/main.js showMenu)
    look.dialogs()
    furniture = {"name": "Furniture", "label": "Möbler och prylar", "desc": "Visa eller dölj lös inredning i bostaden",
                 "place": "settings", "section": "play", "icon": "look"}
    look.settings_page([*extensions["menuButtons"], furniture], extensions["volumes"], SENSITIVITY, QUALITY_NAMES, FPS_TARGETS)
    look.privacy_page(privacy)
    look.controls_page(help_spec["page"], help_spec["rows"])
    root.set_visibility(u.SlateVisibility.VISIBLE)
    # #3125: Enter in the name field keeps the focus there (Slate's default drops it, and the keys were dead until a click)
    u.EditorUtilityLibrary.find_source_widget_by_name(wbp, "NameBox").set_editor_property("clear_keyboard_focus_on_commit", False)
    # Byt spelare stands right of everything below it: Down found nothing there
    u.EditorUtilityLibrary.find_source_widget_by_name(wbp, "ExtPlayers").set_navigation_rule(u.UINavigation.DOWN, u.UINavigationRule.EXPLICIT, "ExtLook")

    hud_bp = ASSETS.load_asset(HUD)
    style = BP.get_struct_type(u.ButtonStyle.static_struct())
    variables(wbp, {"Hud": BP.get_object_reference_type(hud_bp.generated_class()), "IsOpen": BOOL, "IsStart": BOOL, "KeyNav": BOOL, "UpdatingResolutions": BOOL,
                    "ResolutionDesktop": BP.get_struct_type(u.IntPoint.static_struct()),
                    "LastFocus": BP.get_object_reference_type(u.Widget.static_class()), "MoreOpen": BOOL, "ReturnPage": INT, "SegmentOn": style, "SegmentOff": style,
                    "Extension": BP.get_object_reference_type(u.UserWidget.static_class()), **boards_bridge.VARIABLES, **furniture_visibility.variables(), **menu_portraits.variables()})
    me = class_path(MENU)
    lib = class_path(LIBRARY)
    save_lib = class_path(SAVE_LIBRARY)
    hud_class = class_path(HUD)

    def owner(g):
        return g.pure("/Script/UMG.Widget:GetOwningPlayer")

    def gus(g):
        return g.pure("GameUserSettings:GetGameUserSettings")

    def on_off(g, flag):
        return select_string(g, flag, "PÅ", "AV")

    def store(g, key_name, words):
        node = g.call(save_lib + ":SetSetting")
        g.step(node)
        feed(node, "Key", key_name)
        feed(node, "Value", words)

    def read_flag(g, key_name, default):
        node = g.call(lib + ":ReadFlag")
        feed(node, "Key", key_name)
        feed(node, "Default", default)
        return out(node, "Value")

    def read_number(g, key_name, default):
        node = g.call(lib + ":ReadNumber")
        feed(node, "Key", key_name)
        feed(node, "Default", default)
        return out(node, "Value")

    quality_buttons = [f"BtnQuality{i}" for i in range(len(QUALITY_NAMES) + 1)]  # 0 Auto, then the levels
    target_buttons = [f"BtnTarget{fps}" for fps in FPS_TARGETS]
    window_buttons = ["BtnWindow0", "BtnWindow1"]  # #3136 Skärm: Helskärm, Fönster
    focus_ring(wbp, tree, ["BtnPlay", "BtnSettings", "BtnMore", *("Ext" + row["name"] for row in extensions["menuButtons"]), "BtnQuit", "NameBox",
                           "ExtFurniture", "BtnMusic", "BtnWeather", *quality_buttons, *target_buttons, *window_buttons, "ResolutionCombo", "BtnFps", "SensSlider", "BtnInvert", "BtnMute",
                           *(f"VolumeSlider{i}" for i in range(len(extensions["volumes"]))), "BtnControls", "BtnBack", "BtnPrivacyBack", "BtnControlsBack"])
    button_ref = BP.get_object_reference_type(u.Button.static_class())

    def cast_to(g, widget, kind):
        cast = g.cast("CastTo" + kind, None)
        g.step(cast)
        link(widget, inp(cast, "Object"))
        return cast_out(cast)

    def parent_of(g, widget):
        return g.pure("/Script/UMG.Widget:GetParent", target=widget)

    # FitStage(): one CSS pixel is one screen pixel in windows under 1080 px high (the project's UI scale shrinks there) and
    # follows the UI scale above that; the page is at least as high as the window, at most 1080 wide, and the title's size is
    # the web's clamp(44px, 5.6vw, 76px)
    g, _, _ = function(wbp, "FitStage")
    maths = "KismetMathLibrary:"
    screen = g.call("/Script/UMG.WidgetLayoutLibrary:GetViewportSize")
    dpi = g.pure(maths + "FMax", A=g.pure("/Script/UMG.WidgetLayoutLibrary:GetViewportScale"), B="0.1")
    pixel = g.pure(maths + "FMax", A=dpi, B="1.0")
    size = g.call(maths + "BreakVector2D")
    feed(size, "InVec", out(screen, "ReturnValue"))
    g.branch(g.pure(maths + "Greater_DoubleDouble", A=out(size, "Y"), B="1.0"))
    wide, high = (g.pure(maths + "Divide_DoubleDouble", A=out(size, axis), B=pixel) for axis in "XY")
    front = g.pure("/Script/UMG.Widget:GetParent", target=g.get("Veil"))
    g.run("/Script/UMG.ScaleBox:SetUserSpecifiedScale", target=cast_to(g, parent_of(g, front), "ScaleBox"),
          InUserSpecifiedScale=g.pure(maths + "Divide_DoubleDouble", A=pixel, B=dpi))
    width_box = parent_of(g, g.get("PageHolder"))
    g.run("/Script/UMG.SizeBox:SetWidthOverride", target=cast_to(g, width_box, "SizeBox"),
          InWidthOverride=g.pure(maths + "FMin", A=g.pure(maths + "Subtract_DoubleDouble", A=wide, B="64.0"), B=str(float(menu_look.PAGE_WIDTH))))
    g.run("/Script/UMG.SizeBox:SetMinDesiredHeight", target=cast_to(g, parent_of(g, parent_of(g, width_box)), "SizeBox"),
          InMinDesiredHeight=g.pure(maths + "Subtract_DoubleDouble", A=high, B="2.0"))  # (rounding: no bar for a page that fits)
    title = g.pure(maths + "FClamp", Value=g.pure(maths + "Multiply_DoubleDouble", A=wide, B=str(menu_look.TITLE_VW)),
                   Min=str(float(menu_look.TITLE_MIN)), Max=str(float(menu_look.TITLE_PX)))
    g.run("/Script/UMG.ScaleBox:SetUserSpecifiedScale", target=cast_to(g, parent_of(g, g.get("Title")), "ScaleBox"),
          InUserSpecifiedScale=g.pure(maths + "Divide_DoubleDouble", A=title, B=str(float(menu_look.TITLE_PX))))

    # UpdateName(): "Anonym" while the name is empty and not being typed
    g, _, _ = function(wbp, "UpdateName")
    typed = g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure("/Script/UMG.EditableTextBox:GetText", target=g.get("NameBox")))
    visibility(g, g.get("NameHint"), g.pure(maths + "BooleanAND", A=g.pure("KismetStringLibrary:IsEmpty", InString=typed),
               B=g.pure(maths + "Not_PreBool", A=g.pure("/Script/UMG.Widget:HasKeyboardFocus", target=g.get("NameBox")))), shown="HitTestInvisible")

    # SetMore(Open): the "Fler val" list, open in the pause menu and closed on the start screen as on the web
    g, p, _ = function(wbp, "SetMore", [("Open", BOOL)])
    g.set("MoreOpen", p["Open"])
    visibility(g, g.get("MoreList"), p["Open"])
    visibility(g, g.get("MoreDown"), p["Open"], shown="HitTestInvisible")
    visibility(g, g.get("MoreRight"), g.pure(maths + "Not_PreBool", A=p["Open"]), shown="HitTestInvisible")
    g, _, _ = function(wbp, "ToggleMore")
    g.run(me + ":SetMore", Open=g.pure(maths + "Not_PreBool", A=g.get("MoreOpen")))

    # MarkSegment(Button, On): the chosen one of a .seg row
    g, p, _ = function(wbp, "MarkSegment", [("Button", button_ref), ("On", BOOL)])
    off = g.branch(p["On"])
    g.run("/Script/UMG.Button:SetStyle", target=p["Button"], InStyle=g.get("SegmentOn"))
    side = Graph(g.g, off)
    side.x, side.y = 600, 500
    side.run("/Script/UMG.Button:SetStyle", target=p["Button"], InStyle=side.get("SegmentOff"))

    menu_portraits.build(wbp, me, save_lib, menu_look.BOARD_ROWS)  # #3122

    # ShowBoards(Status, Tasks, Medals): the start page's top list, the launcher's lines "1. Namn  ·  12" in two columns. It is the web's
    # Totalpoäng (the string table's Scores); Tasks stands in, under its own title, when the launcher could not read that one.
    # An answer with neither rows nor a status is the web's empty list (src/welcome.js `empty`).
    g, p, _ = function(wbp, "ShowBoards", [(name, STRING) for name in ("Status", "Tasks", "Medals")])
    scores = g.pure(boards_bridge.TABLE + "GetTableEntrySourceString", TableId=g.get("TableId"), Key="Scores")
    total = g.pure(maths + "BooleanAND", A=g.pure("KismetStringLibrary:IsEmpty", InString=p["Status"]),
                   B=g.pure(maths + "Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=scores)))
    listed = select_string(g, total, scores, p["Tasks"])
    some = g.pure(maths + "Not_PreBool", A=g.pure("KismetStringLibrary:IsEmpty", InString=listed))
    status = select_string(g, g.pure("KismetStringLibrary:IsEmpty", InString=p["Status"]),
                           "Inga resultat ännu. Bli en av de första!", p["Status"])
    set_label(g, "BoardStatus", select_string(g, some, "Flest klara vardagsuppdrag", status))
    visibility(g, g.get("BoardStatus"), g.pure(maths + "Not_PreBool", A=total))
    lines = g.pure("KismetStringLibrary:ParseIntoArray", SourceString=listed, Delimiter="\n", CullEmptyStrings=True)
    count = g.pure("KismetArrayLibrary:Array_Length", TargetArray=lines)
    there = [g.pure(maths + "Greater_IntInt", A=count, B=i) for i in range(menu_look.BOARD_ROWS)]
    for i in range(menu_look.BOARD_ROWS):
        visibility(g, g.get(f"BoardRow{i}"), there[i])
    faces = g.named("Utilities|FlowControl|Sequence")
    g.step(faces, exec_out="then_1")
    filled = Graph(g.g, out(faces, "then_0"))
    filled.x, filled.y = g.x, 900
    filled.branch(some)
    filled.run(me + ":FillFaces", Looks=select_string(filled, total, "ScoreLooks", "TaskLooks"))
    # #3144: the rows are filled in order and the chain ends at the first row past the list, so an empty or short
    # answer (waiting, offline, unavailable) never reads past the end of the array
    for i in range(menu_look.BOARD_ROWS):
        g.branch(there[i])
        item = g.call("KismetArrayLibrary:Array_Get")
        feed(item, "TargetArray", lines)
        feed(item, "Index", i)
        parts = g.call("KismetStringLibrary:Split")
        feed(parts, "SourceString", out(item, "Item"))
        feed(parts, "InStr", "  ·  ")
        split = out(parts, "ReturnValue")
        set_label(g, f"BoardName{i}", select_string(g, split, out(parts, "LeftS"), out(item, "Item")))
        set_label(g, f"BoardValue{i}", select_string(g, split, out(parts, "RightS"), ""))
    boards_bridge.bridge_functions(wbp, me + ":", {"waiting": "Hämtar topplistan …",
                                                  "failed": "Topplistan kan inte hämtas just nu. Du kan besöka Lunden ändå.",
                                                  "offline": "Topplistan är avstängd för det här besöket."})  # (src/welcome.js)

    # #3430. UComboBoxString also sends selection events for ClearOptions and SetSelectedOption.
    # Suppress those while rebuilding, but allow a confirmed gamepad selection (also Direct).
    combo = "/Script/UMG.ComboBoxString:"
    def pixels(g, option):
        parts = g.call("KismetStringLibrary:Split")
        feed(parts, "SourceString", option)
        feed(parts, "InStr", " ")
        return select_string(g, out(parts, "ReturnValue"), out(parts, "LeftS"), option)

    g, _, _ = function(wbp, "RefreshResolutions")
    g.set("UpdatingResolutions", True)
    widget = g.get("ResolutionCombo")
    g.run(combo + "ClearOptions", target=widget)
    current = g.pure("GameUserSettings:GetScreenResolution", target=gus(g))
    # An exclusive mode can change the desktop metrics themselves. Retain the pre-switch
    # size so it stays recommended and reachable. Resample in windowed and borderless modes.
    exclusive = g.branch(g.pure("KismetMathLibrary:NotEqual_ByteByte",
                                A=g.pure("GameUserSettings:GetFullscreenMode", target=gus(g)), B=0))
    g.set("ResolutionDesktop", g.pure("GameUserSettings:GetDesktopResolution", target=gus(g)))
    desktop = g.get("ResolutionDesktop")
    query = g.run("KismetSystemLibrary:GetSupportedFullscreenResolutions")
    link(exclusive, inp(query, "execute"))
    full = out(query, "Resolutions")
    window = out(g.run("KismetSystemLibrary:GetConvenientWindowedResolutions"), "Resolutions")
    options = out(g.run(lib + ":ResolutionOptions", Current=current, Desktop=desktop,
                        Windowed=g.pure(lib + ":IsWindowed", result="Windowed"), Full=full, Window=window), "Options")
    if not g.g.add_local_variable("Index", INT, ""):
        raise RuntimeError("Could not create option index")
    index = out(g.at(g.g.add_get_local_variable_node("Index")), "Index")
    loop = g.step(g.g.add_branch_node())
    feed(loop, "Condition", g.pure("KismetMathLibrary:Less_IntInt", A=index,
                                  B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=options)))
    option = g.pure("KismetArrayLibrary:Array_Get", TargetArray=options, Index=index, result="Item")
    g.run(combo + "AddOption", target=widget, Option=option)
    skip = g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=pixels(g, option),
                          B=g.pure(lib + ":ResolutionText", Resolution=current, result="Text")))
    g.run(combo + "SetSelectedOption", target=widget, Option=option)
    advance = g.step(g.g.add_set_local_variable_node("Index"))
    link(skip, inp(advance, "execute"))
    feed(advance, "Index", g.pure("KismetMathLibrary:Add_IntInt", A=index, B=1))
    link(g.exec, inp(loop, "execute"))
    g.exec = out(loop, "else")
    g.set("UpdatingResolutions", False)

    # RefreshLabels(): every settings line shows its current value
    g, _, _ = function(wbp, "RefreshLabels")
    level = g.pure("GameUserSettings:GetOverallScalabilityLevel", target=gus(g))
    quality = g.call(lib + ":QualityName")
    feed(quality, "Level", level)
    auto = g.pure(lib + ":AutoGraphics", result="Auto")  # #2525: "Auto (just nu Hög)" or the manual level
    name = out(quality, "Name")
    set_label(g, "QualityNote", select_string(  # (src/qualitysetting.js)
        g, auto, concat(g, "Auto: just nu ", name, ". Bildmålet styr hur mycket Auto belastar enheten, det är inget löfte."),
        concat(g, "Fast nivå: ", name, ". Auto ändrar den inte.")))
    g.run(me + ":MarkSegment", Button=g.get("BtnQuality0"), On=auto)
    for i in range(len(QUALITY_NAMES)):
        chosen = g.pure("KismetMathLibrary:BooleanAND", A=g.pure("KismetMathLibrary:Not_PreBool", A=auto),
                        B=g.pure("KismetMathLibrary:EqualEqual_IntInt", A=level, B=i))
        g.run(me + ":MarkSegment", Button=g.get(f"BtnQuality{i + 1}"), On=chosen)
    target = g.pure(lib + ":TargetFps", result="Fps")
    for fps in FPS_TARGETS:
        g.run(me + ":MarkSegment", Button=g.get(f"BtnTarget{fps}"), On=g.pure("KismetMathLibrary:EqualEqual_IntInt", A=target, B=fps))
    windowed = g.pure(lib + ":IsWindowed", result="Windowed")  # #3136: the window as it is, also after F11
    g.run(me + ":MarkSegment", Button=g.get("BtnWindow0"), On=g.pure("KismetMathLibrary:Not_PreBool", A=windowed))
    g.run(me + ":MarkSegment", Button=g.get("BtnWindow1"), On=windowed)
    g.run(me + ":RefreshResolutions")
    set_label(g, "BtnFpsLabel", concat(g, "Visa bildfrekvens: ", on_off(g, read_flag(g, "hud.fps", True))))
    sens = g.pure("KismetMathLibrary:FClamp", Value=read_number(g, "mouse.sensitivity", "1.0"), Min=SENSITIVITY[0], Max=SENSITIVITY[1])
    set_label(g, "SensLabel", concat(g, "Musens känslighet: ", number_text(g, sens, 2), "×"))
    g.run("/Script/UMG.Slider:SetValue", target=g.get("SensSlider"), InValue=sens)
    set_label(g, "ExtFurnitureLabel", select_string(g, g.get("FurnitureOff"), "Möbler och prylar: AV", "Möbler och prylar: PÅ"))
    set_label(g, "BtnInvertLabel", concat(g, "Invertera musens höjdled: ", on_off(g, read_flag(g, "mouse.invertY", False))))
    set_label(g, "BtnMuteLabel", select_string(g, read_flag(g, "audio.muted", False), "Ljud: AV", "Ljud: PÅ"))
    for i, row in enumerate(extensions["volumes"]):
        level = g.pure("KismetMathLibrary:FClamp", Value=read_number(g, row["key"], "1.0"), Min=0, Max=1)
        percent = g.pure("KismetMathLibrary:Round", A=g.pure("KismetMathLibrary:Multiply_DoubleDouble", A=level, B="100.0"))
        set_label(g, f"VolumeLabel{i}", concat(g, row["label"] + ": ", g.pure("KismetStringLibrary:Conv_IntToString", InInt=percent), " %"))
        g.run("/Script/UMG.Slider:SetValue", target=g.get(f"VolumeSlider{i}"), InValue=level)

    def scroll_box(g, name):
        return cast_to(g, g.pure("/Script/UMG.ContentWidget:GetContent", target=g.get(name + "Holder")), "ScrollBox")

    # Open(Start): the start menu (Välkommen / Spela) or the pause menu (Paus / Fortsätt); pauses the game and gives the
    # menu the mouse and keyboard, with keyboard focus on the first button
    g, p, _ = function(wbp, "Open", [("Start", BOOL)])
    g.set("IsStart", p["Start"])
    for box, key_name in (("Kicker", "kicker"), ("Title", "title"), ("Desc", "desc")):  # #2716
        set_label(g, box, select_string(g, p["Start"], help_spec["intro"]["start"][key_name], help_spec["intro"]["pause"][key_name]))
    set_label(g, "BtnPlayLabel", select_string(g, p["Start"], "Spela", "Fortsätt"))
    current_name = g.call(save_lib + ":GetPlayerName")
    g.step(current_name)
    g.run("/Script/UMG.EditableTextBox:SetText", target=g.get("NameBox"), InText=text(g, out(current_name, "PlayerName")))
    g.run("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", target=g.get("Pages"), Index=0)
    g.run(me + ":SetMore", Open=g.pure("KismetMathLibrary:Not_PreBool", A=p["Start"]))
    g.run("/Script/UMG.ScrollBox:ScrollToStart", target=scroll_box(g, "MainScroll"))
    g.set("KeyNav", g.pure(hud_class + ":PadActive", target=g.get("Hud"), result="Pad"))
    g.run(me + ":FitStage")
    g.run(me + ":RefreshLabels")
    g.run(me + ":RequestBoards")
    g.run(me + ":ShowFigure")
    g.run("/Script/UMG.Widget:SetVisibility", InVisibility="Visible")
    g.run("GameplayStatics:SetGamePaused", bPaused=True)
    g.run(hud_class + ":SetPlayIndicators", target=g.get("Hud"), Show=False)
    g.run(hud_class + ":SetUsePrompt", target=g.get("Hud"), Show=False)
    g.run(hud_class + ":SetVisitors", target=g.get("Hud"), Count=0)
    g.run("/Script/UMG.WidgetBlueprintLibrary:SetInputMode_UIOnlyEx", PlayerController=owner(g), InWidgetToFocus=g.get("BtnPlay"),
          InMouseLockMode="DoNotLock", bFlushInput=True)
    g.set("bShowMouseCursor", True, owner="/Script/Engine.PlayerController", target=owner(g))
    g.set("IsOpen", True)

    # Close(): keeps the typed name (trimmed; an empty name stays empty, shown as Anonym) and gives control back
    g, _, _ = function(wbp, "Close")
    typed = g.pure("KismetStringLibrary:TrimTrailing", SourceString=g.pure("KismetStringLibrary:Trim", SourceString=
                   g.pure("KismetTextLibrary:Conv_TextToString", InText=g.pure("/Script/UMG.EditableTextBox:GetText", target=g.get("NameBox")))))
    before = g.call(save_lib + ":GetPlayerName")
    g.step(before)
    same = g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=typed, B=out(before, "PlayerName")))
    put = g.call(save_lib + ":SetPlayerName")
    g.step(put)
    feed(put, "PlayerName", typed)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    link(same, inp(seq, "execute"))
    g.run("/Script/UMG.Widget:SetVisibility", InVisibility="Collapsed")
    g.run("GameplayStatics:SetGamePaused", bPaused=False)
    g.run(hud_class + ":SetPlayIndicators", target=g.get("Hud"), Show=True)
    g.run("/Script/UMG.WidgetBlueprintLibrary:SetInputMode_GameOnly", PlayerController=owner(g), bFlushInput=True)
    g.set("bShowMouseCursor", False, owner="/Script/Engine.PlayerController", target=owner(g))
    g.set("IsOpen", False)
    # A paused viewport may consume a camera cut without updating its temporal
    # history. Invalidate once on resume, only after an accepted furniture change.
    g.branch(g.get("FurnitureCameraCut"))
    g.set("FurnitureCameraCut", False)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.run("PlayerCameraManager:SetGameCameraCutThisFrame", target=camera)

    g, _, _ = function(wbp, "ShowSettings")
    g.run(me + ":RefreshLabels")
    g.run("/Script/UMG.ScrollBox:ScrollToStart", target=scroll_box(g, "SettingsScroll"))
    g.run("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", target=g.get("Pages"), Index=1)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("BtnQuality0"))

    g, _, _ = function(wbp, "ShowMain")
    g.run("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", target=g.get("Pages"), Index=0)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("BtnSettings"))

    def privacy_scroll(g):
        return scroll_box(g, "PrivacyScroll")

    # A dialog opened from the settings goes back there, one opened over the page goes back to the page
    g, _, _ = function(wbp, "KeepReturn")
    page = g.pure("/Script/UMG.WidgetSwitcher:GetActiveWidgetIndex", target=g.get("Pages"))
    g.branch(g.pure("KismetMathLibrary:LessEqual_IntInt", A=page, B=1))
    g.set("ReturnPage", page)

    g, p, _ = function(wbp, "ReturnTo", [("Button", button_ref)])
    to_page = g.branch(g.pure("KismetMathLibrary:EqualEqual_IntInt", A=g.get("ReturnPage"), B=1))
    g.run("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", target=g.get("Pages"), Index=1)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=p["Button"])
    side = Graph(g.g, to_page)
    side.x, side.y = 600, 500
    side.run(me + ":ShowMain")

    g, _, _ = function(wbp, "ShowPrivacy")
    g.run(me + ":KeepReturn")
    g.run("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", target=g.get("Pages"), Index=2)
    g.run("/Script/UMG.ScrollBox:ScrollToStart", target=privacy_scroll(g))
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("BtnPrivacyBack"))

    g, p, _ = function(wbp, "ScrollPrivacy", [("Delta", REAL)])
    scroll = privacy_scroll(g)
    offset = g.pure("/Script/UMG.ScrollBox:GetScrollOffset", target=scroll)
    end = g.pure("/Script/UMG.ScrollBox:GetScrollOffsetOfEnd", target=scroll)
    shifted = g.pure("KismetMathLibrary:Add_DoubleDouble", A=offset, B=p["Delta"])
    g.run("/Script/UMG.ScrollBox:SetScrollOffset", target=scroll,
          NewScrollOffset=g.pure("KismetMathLibrary:FClamp", Value=shifted, Min=0.0, Max=end))

    g, _, _ = function(wbp, "ClosePrivacy")
    privacy_button = next((row for row in extensions["menuButtons"] if row.get("page") == "Privacy"), None)
    g.run(me + ":ReturnTo", Button=g.get("Ext" + privacy_button["name"] if privacy_button else "BtnBack"))

    def controls_scroll(g):
        return scroll_box(g, "ControlsScroll")

    g, p, _ = function(wbp, "ScrollControls", [("Delta", REAL)])
    scroll = controls_scroll(g)
    offset = g.pure("/Script/UMG.ScrollBox:GetScrollOffset", target=scroll)
    end = g.pure("/Script/UMG.ScrollBox:GetScrollOffsetOfEnd", target=scroll)
    g.run("/Script/UMG.ScrollBox:SetScrollOffset", target=scroll,
          NewScrollOffset=g.pure("KismetMathLibrary:FClamp", Value=g.pure("KismetMathLibrary:Add_DoubleDouble", A=offset, B=p["Delta"]),
                                 Min=0.0, Max=end))

    g, _, _ = function(wbp, "ShowControls")
    g.run(me + ":KeepReturn")
    g.run("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", target=g.get("Pages"), Index=3)
    g.run("/Script/UMG.ScrollBox:ScrollToStart", target=controls_scroll(g))
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("BtnControlsBack"))

    g, _, _ = function(wbp, "CloseControls")
    g.run(me + ":ReturnTo", Button=g.get("BtnControls"))

    # #2716 OpenStart(): the start menu, and for a profile that has not seen it yet the Kontroller page on top of it once
    # (help.seen.<player id> in the save's settings; the web shows its help behind "Inställningar & kontroller")
    g, _, _ = function(wbp, "OpenStart")
    g.run(me + ":Open", Start=True)
    seen_key = concat(g, "help.seen.", g.pure(save_lib + ":GetPlayerId", result="PlayerId"))
    g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=read_flag(g, seen_key, False)))
    store(g, seen_key, "true")
    g.run(me + ":ShowControls")

    # Esc returns from the current subpage, or resumes play from the main page.
    g, _, _ = function(wbp, "Back")
    page = g.pure("/Script/UMG.WidgetSwitcher:GetActiveWidgetIndex", target=g.get("Pages"))
    other_page = g.branch(g.pure("KismetMathLibrary:EqualEqual_IntInt", A=page, B=2))
    g.run(me + ":ClosePrivacy")
    g = Graph(g.g, other_page)
    other_page = g.branch(g.pure("KismetMathLibrary:EqualEqual_IntInt", A=page, B=3))
    g.run(me + ":CloseControls")
    g = Graph(g.g, other_page)
    on_settings = g.pure("KismetMathLibrary:EqualEqual_IntInt", A=page, B=1)
    to_close = g.branch(on_settings)
    g.run(me + ":ShowMain")
    h = Graph(g.g, to_close)
    h.x, h.y = g.x, 400
    h.run(me + ":Close")

    # ChooseQuality(Choice): 0 Auto, 1.. Lägsta, Låg, Medel, Hög, Ultra (#2525; the web's radio row in the same order).
    # Auto keeps its own last level (graphics.auto); a manual choice keeps graphics.quality and Auto never moves it.
    g, p, _ = function(wbp, "ChooseQuality", [("Choice", INT)])
    manual = g.branch(g.pure("KismetMathLibrary:EqualEqual_IntInt", A=p["Choice"], B=0))
    store(g, "graphics.mode", "auto")
    apply = g.run(lib + ":ApplyGraphicsForDisplay", Desktop=g.get("ResolutionDesktop"))
    g.run(hud_class + ":ResetAuto", target=g.get("Hud"))
    g.run(me + ":RefreshLabels")
    m = Graph(g.g, manual)
    m.x, m.y = 300, 500
    store(m, "graphics.mode", "manual")
    store(m, "graphics.quality", m.pure("KismetStringLibrary:Conv_IntToString",
                                         InInt=m.pure("KismetMathLibrary:Subtract_IntInt", A=p["Choice"], B=1)))
    link(m.exec, inp(apply, "execute"))

    # ChooseTarget(Fps): the saved 60/30 FPS target; Auto starts measuring again against the new budget
    g, p, _ = function(wbp, "ChooseTarget", [("Fps", INT)])
    store(g, "graphics.fps", g.pure("KismetStringLibrary:Conv_IntToString", InInt=p["Fps"]))
    g.run(hud_class + ":ResetAuto", target=g.get("Hud"))
    g.run(me + ":RefreshLabels")

    # ChooseWindow(Windowed): #3136 Skärm. Helskärm starts at the desktop size (borderless); Fönster takes a convenient
    # window size (ApplyWindowMode); the applied size is saved.
    g, p, _ = function(wbp, "ChooseWindow", [("Windowed", BOOL)])
    store(g, "graphics.window", select_string(g, p["Windowed"], "windowed", "fullscreen"))
    to_full = g.branch(p["Windowed"])
    apply = g.run(lib + ":ApplyGraphicsForDisplay", Desktop=g.get("ResolutionDesktop"))
    words = g.call(lib + ":ResolutionText")
    feed(words, "Resolution", g.pure("GameUserSettings:GetScreenResolution", target=gus(g)))
    store(g, "graphics.resolution", out(words, "Text"))
    g.run(me + ":RefreshLabels")
    m = Graph(g.g, to_full)
    m.x, m.y = 300, 500
    desk = m.call(lib + ":ResolutionText")
    feed(desk, "Resolution", m.get("ResolutionDesktop"))
    store(m, "graphics.resolution", out(desk, "Text"))
    link(m.exec, inp(apply, "execute"))

    # WatchWindow(): F11 / Alt+Enter while the menu is open show at once (SyncWindowChoice saves the new window)
    g, _, _ = function(wbp, "WatchWindow")
    g.branch(out(g.run(lib + ":SyncWindowChoice", Watch=True), "Changed"))
    g.run(me + ":RefreshLabels")

    g, p, _ = function(wbp, "ChooseResolution", [("Value", STRING)])
    g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=g.get("UpdatingResolutions")))
    size = pixels(g, p["Value"])
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=size, B=""))
    g.run(lib + ":SyncWindowChoice", Watch=False)
    store(g, "graphics.resolution", size)
    g.run(lib + ":ApplyGraphicsForDisplay", Desktop=g.get("ResolutionDesktop"))
    g.run(me + ":RefreshLabels")

    g, _, _ = function(wbp, "ToggleFps")
    store(g, "hud.fps", select_string(g, read_flag(g, "hud.fps", True), "false", "true"))
    g.run(hud_class + ":Refresh", target=g.get("Hud"))
    g.run(me + ":RefreshLabels")

    furniture_visibility.build(wbp, me, lib, save_lib)

    g, _, _ = function(wbp, "ToggleInvert")
    store(g, "mouse.invertY", select_string(g, read_flag(g, "mouse.invertY", False), "false", "true"))
    g.run(lib + ":ApplyMouse", Controller=owner(g))
    g.run(me + ":RefreshLabels")

    g, p, _ = function(wbp, "SetSensitivity", [("Value", REAL)])
    store(g, "mouse.sensitivity", g.pure("KismetStringLibrary:Conv_DoubleToString", InDouble=p["Value"]))
    g.run(lib + ":ApplyMouse", Controller=owner(g))
    g.run(me + ":RefreshLabels")

    g, _, _ = function(wbp, "ToggleMute")
    store(g, "audio.muted", select_string(g, read_flag(g, "audio.muted", False), "false", "true"))
    g.run(lib + ":ApplyVolumes")
    g.run(me + ":RefreshLabels")

    g, p, _ = function(wbp, "SetVolume", [("Key", STRING), ("Value", REAL)])
    store(g, p["Key"], g.pure("KismetStringLibrary:Conv_DoubleToString", InDouble=p["Value"]))
    g.run(lib + ":ApplyVolumes")
    g.run(me + ":RefreshLabels")

    g, _, _ = function(wbp, "Quit")
    g.run("KismetSystemLibrary:QuitGame", SpecificPlayer=owner(g), QuitPreference="Quit", bIgnorePlatformRestrictions=False)

    # OpenExtension(Widget): a menuButtons row's widget over the menu (it removes itself when done; the menu stays)
    g, p, _ = function(wbp, "OpenExtension", [("Widget", BP.get_class_reference_type(u.UserWidget.static_class()))])
    made = g.named("UserInterface|CreateWidget")
    g.step(made)
    link(p["Widget"], inp(made, "Class"))
    link(owner(g), inp(made, "OwningPlayer"))
    g.run("/Script/UMG.UserWidget:AddToViewport", target=out(made, "ReturnValue"), ZOrder=20)
    g.set("Extension", out(made, "ReturnValue"))
    g.run("/Script/UMG.Widget:SetVisibility", target=g.get("Front"), InVisibility="Hidden")

    # RestoreCard(): #2971: the menu's page and dialogs are invisible under an extension (smaller ones showed them around
    # their edges; the picture stays) and back when the extension has removed itself; hidden, so they keep their layout
    g, _, _ = function(wbp, "RestoreCard")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Extension")))
    g.branch(g.pure("KismetMathLibrary:Not_PreBool", A=g.pure("/Script/UMG.Widget:IsInViewport", target=g.get("Extension"))))
    g.step(g.g.add_set_member_variable_node("Extension"))  # (none)
    g.run("/Script/UMG.Widget:SetVisibility", target=g.get("Front"), InVisibility="SelfHitTestInvisible")
    g.run(me + ":ShowFigure")  # (the look may be another after Utseende)
    by_keys = g.pure("KismetMathLibrary:BooleanAND", A=g.get("KeyNav"), B=g.pure("KismetSystemLibrary:IsValid", Object=g.get("LastFocus")))
    by_mouse = g.branch(by_keys)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("LastFocus"))  # #3125: the button the view was opened from
    g = Graph(g.g, by_mouse)
    g.x, g.y = 900, 900
    in_settings = g.pure("KismetMathLibrary:EqualEqual_IntInt", B=1, A=g.pure(
        "/Script/UMG.WidgetSwitcher:GetActiveWidgetIndex", target=g.get("Pages")))
    on_page = g.branch(in_settings)
    g.run("/Script/UMG.Widget:SetKeyboardFocus", target=g.get("BtnBack"))
    side = Graph(g.g, on_page)
    side.x, side.y = g.x, 1400
    side.run("/Script/UMG.Widget:SetKeyboardFocus", target=side.get("BtnPlay"))

    # OnKeyDown: Escape (pad: B or Start) = Back(); every other key goes on to the focused widget's default handling
    graph = BP.add_function_override(wbp, "OnKeyDown")
    if not graph:
        raise RuntimeError("Could not override OnKeyDown")
    editor = GRAPH.get_graph_editor(graph)
    entry = result = None
    for node in list(editor.list_all_nodes()):
        kind = node.get_class().get_name()
        if kind == "K2Node_FunctionEntry":
            entry = node
        elif kind == "K2Node_FunctionResult":
            result = node
        else:
            editor.remove_nodes([node])
    g = Graph(editor, out(entry, "then"))
    pressed = g.pure("KismetInputLibrary:GetKey", Input=out(entry, "InKeyEvent"))
    back = None
    for name in ("Escape", "Gamepad_FaceButton_Right", "Gamepad_Special_Right"):  # the pad's B and Start (#2334) go back too
        same = g.call("KismetInputLibrary:EqualEqual_KeyKey")
        feed(same, "A", pressed)
        feed(same, "B", name)
        back = out(same, "ReturnValue") if back is None else g.pure("KismetMathLibrary:BooleanOR", A=back, B=out(same, "ReturnValue"))
    other = g.branch(back)
    g.run(me + ":Back")
    g.ret(result, ReturnValue=g.pure("/Script/UMG.WidgetBlueprintLibrary:Handled"))
    keys = Graph(editor, other)
    page = keys.pure("/Script/UMG.WidgetSwitcher:GetActiveWidgetIndex", target=keys.get("Pages"))
    # #2716: on the Kontroller page Page Up / Page Down, the arrow keys and the D-pad scroll its list
    on_controls = keys.branch(keys.pure("KismetMathLibrary:EqualEqual_IntInt", A=page, B=3))
    ckeys = Graph(editor, keys.exec)
    for key_name, delta in (("PageDown", 240.0), ("PageUp", -240.0), ("Down", 60.0), ("Up", -60.0),
                            ("Gamepad_DPad_Down", 60.0), ("Gamepad_DPad_Up", -60.0)):
        key = ckeys.call("KismetInputLibrary:EqualEqual_KeyKey")
        feed(key, "A", pressed)
        feed(key, "B", key_name)
        next_key = ckeys.branch(out(key, "ReturnValue"))
        ckeys.run(me + ":ScrollControls", Delta=delta)
        ckeys.ret(editor.add_return_node(), ReturnValue=ckeys.pure("/Script/UMG.WidgetBlueprintLibrary:Handled"))
        ckeys = Graph(editor, next_key)
    keys = Graph(editor, on_controls)
    not_privacy = keys.branch(keys.pure("KismetMathLibrary:EqualEqual_IntInt", A=page, B=2))
    for key_name, delta in (("PageDown", 240.0), ("PageUp", -240.0)):
        key = keys.call("KismetInputLibrary:EqualEqual_KeyKey")
        feed(key, "A", pressed)
        feed(key, "B", key_name)
        next_key = keys.branch(out(key, "ReturnValue"))
        keys.run(me + ":ScrollPrivacy", Delta=delta)
        keys.ret(editor.add_return_node(), ReturnValue=keys.pure("/Script/UMG.WidgetBlueprintLibrary:Handled"))
        keys = Graph(editor, next_key)
    no = editor.add_return_node()
    keys.ret(no, ReturnValue=keys.pure("/Script/UMG.WidgetBlueprintLibrary:Unhandled"))
    link(not_privacy, inp(no, "execute"))
    link(ckeys.exec, inp(no, "execute"))

    # OnPreviewKeyDown / OnPreviewMouseButtonDown: the focus ring shows for keys and the pad, not for the mouse
    for override, by_keys in (("OnPreviewKeyDown", True), ("OnPreviewMouseButtonDown", False)):
        editor = GRAPH.get_graph_editor(BP.add_function_override(wbp, override))
        entry = next(n for n in editor.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([n for n in editor.list_all_nodes() if n != entry])
        g = Graph(editor, out(entry, "then"))
        g.set("KeyNav", by_keys)
        if by_keys:
            # SComboBox releases controller capture on Back but leaves its menu open.
            # Restore the committed item and let Slate dismiss the dropdown before Back reaches the page.
            key_down = g.pure("KismetInputLibrary:GetKey", Input=out(entry, "InKeyEvent"))
            cancel = g.pure("KismetInputLibrary:EqualEqual_KeyKey", A=key_down, B="Gamepad_FaceButton_Right")
            opened = g.pure(combo + "IsOpen", target=g.get("ResolutionCombo"))
            normal = g.branch(g.pure("KismetMathLibrary:BooleanAND", A=cancel, B=opened))
            g.run(me + ":RefreshResolutions")
            g.ret(editor.add_return_node(), ReturnValue=g.pure("/Script/UMG.WidgetBlueprintLibrary:Handled"))
            g = Graph(editor, normal)
        g.ret(editor.add_return_node(), ReturnValue=g.pure("/Script/UMG.WidgetBlueprintLibrary:Unhandled"))

    g, p, _ = function(wbp, "UseKeys", [("On", BOOL)])  # (the pad's player and the tests: the ring without a key press)
    g.set("KeyNav", p["On"])

    # Tick: the focus ring follows the focus, and the layout when a page or the window changes
    ev = events(wbp)
    event(ev, wbp, "AddEvent|UserInterface|EventTick", "Tick", 600)
    ev.branch(ev.get("IsOpen"))
    ev.run(me + ":FitStage")
    ev.run(me + ":UpdateName")
    ev.run(me + ":WatchWindow")
    ev.run(me + ":UpdateFocusRing")
    ev.run(me + ":RestoreCard")
    ev.run(me + ":PollBoards")

    # Construct: the buttons' and sliders' events
    event(ev, wbp, "AddEvent|UserInterface|EventConstruct", "Construct", 0)
    clicks = [("BtnPlay", me + ":Close", {}), ("BtnSettings", me + ":ShowSettings", {}), ("BtnQuit", me + ":Quit", {}),
              *((name, me + ":ChooseQuality", {"Choice": i}) for i, name in enumerate(quality_buttons)),
              *((f"BtnTarget{fps}", me + ":ChooseTarget", {"Fps": fps}) for fps in FPS_TARGETS), ("BtnMore", me + ":ToggleMore", {}),
              *((name, me + ":ChooseWindow", {"Windowed": i == 1}) for i, name in enumerate(window_buttons)),
              *((name, "KismetSystemLibrary:LaunchURL", {"URL": url}) for name, url in LINKS.items()),
              ("BtnFps", me + ":ToggleFps", {}), ("BtnMute", me + ":ToggleMute", {}),
              ("ExtFurniture", me + ":ToggleFurniture", {}), ("BtnInvert", me + ":ToggleInvert", {}), ("BtnBack", me + ":ShowMain", {})]
    clicks.append(("BtnPrivacyBack", me + ":ClosePrivacy", {}))
    clicks.extend((("BtnControls", me + ":ShowControls", {}), ("BtnControlsBack", me + ":CloseControls", {})))
    for row in extensions["menuButtons"]:
        if row.get("page") == "Privacy":
            clicks.append(("Ext" + row["name"], me + ":ShowPrivacy", {}))
            continue
        widget_class = u.load_class(None, row["widget"])
        if not widget_class:
            raise RuntimeError(f"ui-extensions.json: cannot load the widget {row['widget']} ({row['owner']})")
        clicks.append(("Ext" + row["name"], me + ":OpenExtension", {"Widget": row["widget"]}))
    handlers = [(name, "AssignOnClicked", call, args, None) for name, call, args in clicks]
    handlers.append(("ResolutionCombo", "AssignOnSelectionChanged", me + ":ChooseResolution", {}, "SelectedItem"))
    handlers.append(("SensSlider", "AssignOnValueChanged", me + ":SetSensitivity", {}, "Value"))
    for i, row in enumerate(extensions["volumes"]):
        handlers.append((f"VolumeSlider{i}", "AssignOnValueChanged", me + ":SetVolume", {"Key": row["key"]}, "Value"))
    y = 1200
    for name, assign_name, call, args, passed in handlers:
        widget = ev.get(name)
        handler = bind_widget(ev, widget, name, assign_name, y)
        h = Graph(ev.g, out(handler, "then"))
        h.x, h.y = 300, y
        call_node = h.run(call, **args)
        if passed:
            link(out(handler, passed), inp(call_node, "Value"))
        y += 300
        BP.compile_blueprint(wbp)  # so the next Assign sees this event's name and picks a new one
    compiled(wbp)
    default = u.get_default_object(wbp.generated_class())
    for name, value_ in zip(("SegmentOn", "SegmentOff"), menu_look.segment_styles(), strict=True):
        default.set_editor_property(name, value_)
    furniture_visibility.defaults(default)
    boards_bridge.use_table(wbp)
    return wbp


# BPC_LundenUI -----------------------------------------------------------------------------------------------------------

def component(hud_bp, menu_bp):
    bp = blueprint(COMPONENT, u.ActorComponent)
    variables(bp, {"Hud": BP.get_object_reference_type(hud_bp.generated_class()),
                   "Menu": BP.get_object_reference_type(menu_bp.generated_class()),
                   "MousePawn": BP.get_object_reference_type(u.Pawn.static_class()),
                   "StartMenu": BOOL, "WatchSeconds": REAL,
                   "InputSubsystem": BP.get_object_reference_type(u.Object.static_class())})
    me = class_path(COMPONENT)
    lib = class_path(LIBRARY)
    menu_class = class_path(MENU)
    hud_class = class_path(HUD)
    pc_class = u.PlayerController.static_class()

    def controller(g):
        cast = g.cast("CastToPlayerController", None)
        g.step(cast)
        link(g.pure("ActorComponent:GetOwner"), inp(cast, "Object"))
        return cast_out(cast)

    # StartMenuWanted() -> Wanted: StartMenu, except under editor automation (run-python's -run=pythonscript, run-tests'
    # Automation RunTests) and with -LundenNoStartMenu, so other areas' PIE tests and captures run unpaused
    g, _, result = function(bp, "StartMenuWanted", outputs=[("Wanted", BOOL)], pure=True)
    line = g.pure("KismetSystemLibrary:GetCommandLine")
    quiet = None
    for word in SUPPRESS:
        hit = g.pure("KismetStringLibrary:Contains", SearchIn=line, Substring=word, bUseCase=False, bSearchFromEnd=False)
        quiet = hit if quiet is None else g.pure("KismetMathLibrary:BooleanOR", A=quiet, B=hit)
    g.ret(result, Wanted=g.pure("KismetMathLibrary:BooleanAND", A=g.get("StartMenu"),
                                B=g.pure("KismetMathLibrary:Not_PreBool", A=quiet)))

    # CheckMouse(): gives a newly possessed pawn the mouse settings (timer target)
    g, _, _ = function(bp, "CheckMouse")
    g.run(menu_class + ":CheckFurniture", target=g.get("Menu"))
    g.run(lib + ":SyncWindowChoice", Watch=True)  # #3136: F11 / Alt+Enter while playing update the saved Skärm choice
    pc = controller(g)
    pawn = g.pure("Controller:K2_GetPawn", target=pc)
    g.branch(g.pure("KismetMathLibrary:NotEqual_ObjectObject", A=pawn, B=g.get("MousePawn")))
    applied = g.run(lib + ":ApplyMouse", Controller=pc)
    g.branch(out(applied, "Applied"))
    g.set("MousePawn", pawn)

    g, p, _ = function(bp, "SetMeasuring", [("Enabled", BOOL)])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hud")))
    g.run(hud_class + ":SetMeasureMode", target=g.get("Hud"), Active=p["Enabled"])
    pc = controller(g)
    subsystem = g.named("PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem")
    link(pc, inp(subsystem, "PlayerController"))
    target = out(subsystem, "ReturnValue")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=target))
    disabled = g.branch(p["Enabled"])
    mapping = IMC_MEASURE + "." + IMC_MEASURE.rsplit("/", 1)[1]
    g.run("/Script/EnhancedInput.EnhancedInputSubsystemInterface:AddMappingContext", target=target,
          MappingContext=mapping, Priority=MEASURE_PRIORITY)
    side = Graph(g.g, disabled)
    side.x, side.y = g.x, 450
    side.run("/Script/EnhancedInput.EnhancedInputSubsystemInterface:RemoveMappingContext", target=target,
             MappingContext=mapping)

    g, _, _ = function(bp, "ToggleMeasure")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hud")))
    current = g.at(g.g.add_get_member_variable_node("MeasureActive", hud_class))
    link(g.get("Hud"), inp(current, "self"))
    g.run(me + ":SetMeasuring", Enabled=g.pure("KismetMathLibrary:Not_PreBool", A=out(current, "MeasureActive")))

    # BeginPlay: widgets for the local player, the menu input, the saved settings, the start menu
    ev = events(bp)
    event(ev, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    pc = controller(ev)
    ev.branch(ev.pure("Controller:IsLocalController", target=pc))
    made = {}
    for name, widget_bp, order in (("Hud", hud_bp, 0), ("Menu", menu_bp, 10)):
        create_node = ev.named("UserInterface|CreateWidget")
        ev.step(create_node)
        value(create_node, "Class", widget_bp.generated_class().get_path_name())
        link(pc, inp(create_node, "OwningPlayer"))
        typed = ev.cast("CastToUserWidget", u.UserWidget.static_class(), widget_bp.generated_class())
        ev.step(typed)
        link(out(create_node, "ReturnValue"), inp(typed, "Object"))
        ev.set(name, cast_out(typed))
        made[name] = ev.get(name)
        ev.run("/Script/UMG.UserWidget:AddToViewport", target=ev.get(name), ZOrder=order)
    ev.set("Hud", ev.get("Hud"), owner=menu_class, target=ev.get("Menu"))
    pause = ev.at(ev.g.add_get_member_variable_node("BtnPause", hud_class))
    link(ev.get("Hud"), inp(pause, "self"))
    clicked = bind_widget(ev, out(pause, "BtnPause"), "BtnPause", "AssignOnClicked", 1300)
    ev.run("/Script/UMG.Widget:SetVisibility", target=ev.get("Menu"), InVisibility="Collapsed")
    subsystem = ev.named("PlayerController|LocalPlayerSubsystems|GetEnhancedInputLocalPlayerSubsystem")
    link(pc, inp(subsystem, "PlayerController"))
    ev.branch(ev.pure("KismetSystemLibrary:IsValid", Object=out(subsystem, "ReturnValue")))
    ev.set("InputSubsystem", out(subsystem, "ReturnValue"))  # the player's input subsystem, also for tests (Python cannot reach it)
    ev.run("/Script/EnhancedInput.EnhancedInputSubsystemInterface:AddMappingContext", target=out(subsystem, "ReturnValue"),
           MappingContext=IMC_UI + "." + IMC_UI.rsplit("/", 1)[1], Priority=UI_PRIORITY)
    ev.set("ResolutionDesktop", ev.pure("GameUserSettings:GetDesktopResolution", target=ev.pure("GameUserSettings:GetGameUserSettings")),
           owner=menu_class, target=ev.get("Menu"))
    ev.run(lib + ":ApplyGraphics")
    ev.run(hud_class + ":ResetAuto", target=made["Hud"])  # #2525: after the saved level is applied
    ev.run(lib + ":ApplyVolumes")
    ev.run(me + ":CheckMouse")
    ev.run("KismetSystemLibrary:K2_SetTimer", FunctionName="CheckMouse", Time=ev.get("WatchSeconds"), bLooping=True)
    ev.branch(ev.pure(me + ":StartMenuWanted", result="Wanted"))
    ev.run(menu_class + ":OpenStart", target=ev.get("Menu"))  # #2716: the first time for a profile with Kontroller

    # IA_LundenMenu (Esc, also while paused): open the pause menu, or step back when it is open and lost the focus
    action = ev.g.create_node_from_name("Input|EnhancedActionEvents|" + IA_MENU.rsplit("/", 1)[1], u.Vector2D(0, 900), [])
    if not action:
        raise RuntimeError("No event node for IA_LundenMenu yet: run build_ui.py once more (a new input action is listed "
                           "after an editor restart)")
    BP.set_node_pos(action, u.IntPoint(0, 900))
    ev.x, ev.y, ev.exec = 300, 900, out(action, "Started")
    ev.branch(ev.pure("KismetSystemLibrary:IsValid", Object=ev.get("Menu")))
    getter = ev.at(ev.g.add_get_member_variable_node("IsOpen", menu_class))
    link(ev.get("Menu"), inp(getter, "self"))
    closed = ev.branch(out(getter, "IsOpen"))
    ev.run(menu_class + ":Back", target=ev.get("Menu"))
    h = Graph(ev.g, closed)
    h.x, h.y = ev.x, 1300
    stop_measure = h.run(me + ":SetMeasuring", Enabled=False)
    link(out(clicked, "then"), inp(stop_measure, "execute"))  # #3408: the same opening path as Esc and Start
    h.run(menu_class + ":Open", target=ev.get("Menu"), Start=False)

    # The E action needs an event binding for Enhanced Input to consume the legacy UseDoor key.
    for asset, y, handler, args in ((IA_MEASURE, 1700, "ToggleMeasure", {}),
                                    (IA_MEASURE_PICK, 1950, "PickMeasurePoint", {}),
                                    (IA_MEASURE_SUPPRESS_USE, 2200, "SetUsePrompt", {"Show": False})):
        action = ev.named("Input|EnhancedActionEvents|" + asset.rsplit("/", 1)[1], x=0, y=y)
        ev.x, ev.y, ev.exec = 300, y, out(action, "Started")
        if asset == IA_MEASURE:
            ev.run(me + ":" + handler)
        else:
            ev.branch(ev.pure("KismetSystemLibrary:IsValid", Object=ev.get("Hud")))
            ev.run(hud_class + ":" + handler, target=ev.get("Hud"), **args)

    compiled(bp)
    default = u.get_default_object(bp.generated_class())
    default.set_editor_property("StartMenu", True)
    default.set_editor_property("WatchSeconds", WATCH_SECONDS)
    return bp


# Main -------------------------------------------------------------------------------------------------------------------

def asset_file(path):
    return REPO / "unreal/Lunden/Content" / (path.removeprefix("/Game/") + ".uasset")


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    args = [a for a in argv if not a.startswith("--")]
    measurements = json.loads((Path(args[0]) if args else REPO / "unreal/Lunden/Import/measurements.json").read_text(encoding="utf-8"))
    menu_look.check_sources(REPO)
    values = export_values(measurements)
    extensions = load_extensions(REPO / "tools/unreal-engine/ui-extensions.json")
    privacy = windows_privacy((REPO / "index.html").read_text(encoding="utf-8"))
    help_spec = json.loads((REPO / "tools/unreal-engine/help-contract.json").read_text(encoding="utf-8"))  # #2716
    if help_spec.get("formatVersion") != 1 or not help_spec["rows"]:
        raise RuntimeError("Invalid help contract: run node tools/unreal-engine/help-contract.mjs")
    spec = hashlib.sha256(json.dumps({"values": values, "extensions": extensions, "privacy": privacy, "help": help_spec,
                                      "script": Path(__file__).read_text(encoding="utf-8"),
                                      "interaction": Path(__file__).with_name("build_pilot_doors.py").read_text(encoding="utf-8"),
                                      "furniture": Path(furniture_visibility.__file__).read_text(encoding="utf-8"),
                                      "boxes": Path(furniture_visibility.furniture_boxes.__file__).read_text(encoding="utf-8"),
                                      "items": Path(furniture_visibility.furniture_items.__file__).read_text(encoding="utf-8"),
                                      "media": Path(furniture_visibility.furniture_media.__file__).read_text(encoding="utf-8"),
                                      "kitchen": Path(furniture_visibility.furniture_kitchen.__file__).read_text(encoding="utf-8"),
                                      "portraits": [Path(m.__file__).read_text(encoding="utf-8") for m in (menu_portraits, menu_portraits.portraits)],
                                      "interrupt": Path(furniture_visibility.furniture_interrupt.__file__).read_text(encoding="utf-8"),
                                      "nodes": furniture_visibility.MANIFEST.read_text(encoding="utf-8"),
                                      "boards": Path(boards_bridge.__file__).read_text(encoding="utf-8"),
                                      "look": {f.name: hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest() for f in menu_look.files()}
                                      }, sort_keys=True).encode()).hexdigest()
    stamp = json.loads(STAMP.read_text(encoding="utf-8")).get("spec", "") if STAMP.exists() else ""
    input_paths = (IA_MENU, IA_MEASURE, IA_MEASURE_PICK, IA_MEASURE_SUPPRESS_USE, IMC_UI, IMC_MEASURE, IMC_INVERT)
    present = all(ASSETS.does_asset_exist(p) for p in BLUEPRINTS + input_paths + (MIX,))
    if "--check" in flags:
        stored = ASSETS.get_metadata_tag(ASSETS.load_asset(COMPONENT), SPEC_TAG) if present else ""
        if stamp != spec or stored != spec:
            raise RuntimeError(f"{DIR} is not built from these inputs (stamp {stamp[:16]}, asset {stored[:16]}, want {spec[:16]})")
        u.log(f"LUNDEN_UI {DIR}: check passed, spec {spec[:16]}")
        u.log("LUNDEN_UI_OK")
        return
    if present and stamp == spec and "--force" not in flags:
        u.log(f"LUNDEN_UI {DIR}: unchanged, nothing saved; spec {spec[:16]}")
        u.log("LUNDEN_UI_OK")
        return
    # A widget tree cannot be cleared from Python and an asset deleted in this session cannot be created again here, so a
    # rebuild first removes the old Blueprint files (unloaded) and asks for a second run, which starts from nothing.
    stale = [asset_file(p) for p in BLUEPRINTS if asset_file(p).exists()]
    if stale:
        for file in stale:
            try:
                file.unlink()
            except PermissionError:
                raise RuntimeError(f"Cannot remove {file}: take its git lfs lock first") from None
        STAMP.unlink(missing_ok=True)
        u.log(f"LUNDEN_UI removed the old {', '.join(f.stem for f in stale)}; run build_ui.py again to build them")
        u.log("LUNDEN_UI_RUN_AGAIN")
        return
    if input_assets():
        u.log("LUNDEN_UI created the input assets; run build_ui.py again to build the Blueprints")
        u.log("LUNDEN_UI_RUN_AGAIN")
        return
    lib = library(values, extensions)
    save(lib)
    hud_bp = hud(values)
    save(hud_bp)
    menu_bp = menu(extensions, privacy, help_spec)
    save(menu_bp)
    comp = component(hud_bp, menu_bp)
    ASSETS.set_metadata_tag(comp, SPEC_TAG, spec)
    save(comp)
    finish_mouse_settings(lib)
    save(lib)
    STAMP.write_text(json.dumps({"spec": spec, "by": "tools/unreal-engine/python/build_ui.py"}, indent=2) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_UI {DIR}: saved BFL_LundenSettings, WBP_LundenHud, WBP_LundenMenu, BPC_LundenUI; "
          f"{len(extensions['menuButtons'])} menu buttons, {len(extensions['volumes'])} volumes; "
          f"planNorth {values['planNorth']}, look {values['lookDegrees']:.4f} deg; spec {spec[:16]}")
    u.log("LUNDEN_UI_OK")


main(sys.argv[1:])
