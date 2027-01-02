"""#2291: the avatars' looks, /Game/Lunden/Avatar/Looks/, built headless from this script.

The web keeps a figure's appearance in a look code (src/config.js encodeAvatarLook / decodeAvatarLook): 7, 9 or 12
digits and a tagged extension. tools/unreal-engine/avatar-looks.mjs writes avatar-looks.json from src/config.js: the
digit ranges, the tags in the encoder's order, a field table (digit or tag, multiplier, radix, value when absent) and
the palettes, checked against the web's own decoder for thousands of looks.

Assets (one owner, #2291):
  Looks/BPC_LundenLook   ActorComponent; BP_LundenAvatar carries it as the row "Look" of avatar-extensions.json.
                           ParseLook(Code) -> Valid    keeps the digits and one value per known tag (Digits, Tags),
                                                       as decodeAvatarLook accepts them (an invalid code: Valid false)
                           EncodeLook() -> Code        the digits (a 7-digit code gains "00", as the web writes 9) and
                                                       the tags in the encoder's order, without the wire tags d and s
                           LookField(Name) -> Value    one field of the table (skinDigit, hair, height, glasses ...)
                         The code round-trips exactly because the tags are kept as numbers, not re-derived.
                           ApplyLook(Code) -> Applied  dresses BP_LundenAvatar: Figure (the core piece, ABP_LundenLook)
                                                       on Body, the pieces the look's rules pick (a pooled component
                                                       each, leader pose Figure), the region colours, the web's scale
                                                       (FigureScale, HeadScale); sets LookCode/HeightScale/WidthScale on
                                                       the avatar and updates its hit zones. Body stays animating, hidden.
  Looks/Pieces/          SKM_LundenLookPiece_NNN, the web's own figure cut into pieces (avatar-parts.json), from
                         GLBs written by `node tools/unreal-engine/avatar-parts.mjs --out unreal/Lunden/Saved/avatar-parts`
  Looks/SK_LundenLook    their skeleton (the web rig's 15 bones; not Rig/Web's, which stays editor-only)
  Looks/M_LundenLook     UV0 = (colour region, shade), UV1/UV2 = a fixed colour; one vector parameter per region
  Looks/IK_LundenLook, RTG_LundenMannequinToWeb, ABP_LundenLook
                         the figure follows Body (the Mannequin) by retargeting at run time; the head bone scales

Run (Windows checkout; lock every .uasset under Avatar/Looks first; the GLBs in Saved/avatar-parts must match
avatar-parts.json):
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File tools/unreal-engine/run-python.ps1 tools/unreal-engine/python/build_avatar_looks.py [--force | --check | --pieces-only]
(--material-only, --pieces-only and --choices-only combine in one run, #2348)
A run whose inputs are unchanged (metadata Lunden.SpecHash on BPC_LundenLook) saves nothing; --check fails when an
asset is missing or was built from other inputs. Logs LUNDEN_AVATAR_LOOKS_OK.
"""
import functools
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import unreal as u

sys.path.insert(0, str(Path(__file__).parent))
import view_fov  # noqa: E402  #2620: the player camera's aspect ratio (the mirror's angle)
import avatar_life  # noqa: E402  #2671: gaze, blinking, expressions, talking, breathing & weather reactions
import avatar_hair
import avatar_portrait
import avatar_editor
import avatar_editor_preview
import menu_look
import avatar_idle  # noqa: E402  #2348
import avatar_sleep  # noqa: E402  #2348
import person_look  # noqa: E402  #3530
import avatar_social  # noqa: E402  #2672: the greeter's wave
import collection_ids  # noqa: E402  clear_graph
import mirror_glass  # noqa: E402  #2904: the flat's other mirror glasses
import peer_held  # noqa: E402  #2348: what our own mirror figure holds
import death_scene  # noqa: E402  #3476: our own death seen from outside
import flight_view  # noqa: E402  #3475: our own figure in the jetpack's flight
import jump_view  # noqa: E402  #3537: our own figure in the e-scooter's jump
import ride_crash  # noqa: E402  #3486: our own figures' fall off a bicycle, with its camera
import self_hit  # noqa: E402  #2348: our own figures' flinch when hit and the mirror image's saber cut
import mirror_typing  # noqa: E402  #2348: the "Skriver…" bubble over our mirror image while we type
import gym_pump  # noqa: E402  #3011: GYM_PUMP (the arm pump's swelling)

LOOKS = "/Game/Lunden/Avatar/Looks"
COMPONENT = LOOKS + "/BPC_LundenLook"
COMPONENT_CLASS = COMPONENT + ".BPC_LundenLook_C"
PIECES = LOOKS + "/Pieces"
PIECE_BOUNDS = 16.0  # x each piece's culling box (a beard's is about 0.12 m: it then reaches the head of a lying figure)
MATERIAL = LOOKS + "/M_LundenLook"
LENS_MATERIAL = LOOKS + "/M_LundenLookLens"  # #2348: the clear lenses, the rim pieces' second section
RTG = LOOKS + "/RTG_LundenMannequinToWeb"
ABP = LOOKS + "/ABP_LundenLook"
ABP_CLASS = ABP + ".ABP_LundenLook_C"
AVATAR_CLASS = "/Game/Lunden/Avatar/Rig/BP_LundenAvatar.BP_LundenAvatar_C"
REST_CLASS = "/Game/Lunden/Player/BPC_LundenRest.BPC_LundenRest_C"
NETWORK_CLASS = "/Game/Lunden/Network/BPC_LundenNetwork.BPC_LundenNetwork_C"
LOOK_SKELETON = LOOKS + "/SK_LundenLook"  # the web rig's bones (models/avatar-rigged.glb), the looks' own copy
IK_LOOK = LOOKS + "/IK_LundenLook"
MANNY_MESH = "/Game/Lunden/Avatar/Rig/Mannequin/SKM_Manny_Simple"
IK_WEB = "/Game/Lunden/Avatar/Rig/IK_LundenWeb"
IK_MANNY = "/Game/Lunden/Avatar/Rig/IK_LundenMannequin"
GLB_TAG = "Lunden.GlbHash"
SPEC_TAG = "Lunden.SpecHash"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
DATA_FILE = REPO / "tools/unreal-engine/avatar-looks.json"
PARTS_FILE = REPO / "tools/unreal-engine/avatar-parts.json"
GLB_DIR = PROJECT / "Saved/avatar-parts"  # node tools/unreal-engine/avatar-parts.mjs --out <this folder>
MACROS = "/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:"
M = "KismetMathLibrary:"
S = "KismetStringLibrary:"
A = "KismetArrayLibrary:"
MAP = "BlueprintMapLibrary:"

ASSETS = u.EditorAssetLibrary
REG = u.AssetRegistryHelpers.get_asset_registry()
BP = u.BlueprintEditorLibrary
GRAPH = u.BlueprintGraphEditor
TOOLS = u.AssetToolsHelpers.get_asset_tools()
INT = BP.get_basic_type_by_name("int")
BOOL = BP.get_basic_type_by_name("bool")
STRING = BP.get_basic_type_by_name("string")
STRINGS = BP.get_array_type(STRING)
INTS = BP.get_array_type(INT)
TAGMAP = BP.get_map_type(STRING, INT)
REAL = BP.get_basic_type_by_name("real")
BOOLS = BP.get_array_type(BOOL)
REALS = BP.get_array_type(REAL)
VECTOR = BP.get_struct_type(u.Vector.static_struct())
COLOURS = BP.get_array_type(BP.get_struct_type(u.LinearColor.static_struct()))
COLOUR = BP.get_struct_type(u.LinearColor.static_struct())
report = {"engine": u.SystemLibrary.get_engine_version()}


def log(text):
    u.log("LUNDEN_AVATAR_LOOKS " + text)


def pins(node, find):
    return [str(p.get_pin_name()) for p in find(node)]


def out(node, name="ReturnValue"):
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


class Fn:
    """A function graph with an exec cursor: `then(node)` appends a node to the running exec chain."""

    def __init__(self, bp, name, inputs=(), outputs=(), pure=False):
        self.g = GRAPH.create_and_edit_function_graph(bp, name)
        if not self.g:
            raise RuntimeError("Could not create the function " + name)
        self.params = {}
        for pname, ptype in inputs:
            self.params[pname] = self.g.add_graph_input_parameter(pname, ptype)
        self.result = None
        for pname, ptype in outputs:
            self.result = self.g.add_graph_output_parameter(pname, ptype)
        if pure:
            self.g.set_is_pure_function(True)
        self.cur = self.g.find_graph_entry_pin()
        self.x, self.y = 300, 0

    def place(self, node):
        if not node:
            raise RuntimeError(f"node creation failed at {self.x},{self.y}")
        BP.set_node_pos(node, u.IntPoint(self.x, self.y))
        self.x += 220
        return node

    def wire(self, node, ins):
        # Connect typed pins before setting literals so promotable operators resolve their pin type first.
        ordered = sorted(ins.items(), key=lambda kv: not hasattr(kv[1], "try_create_connection"))
        for pin, src in ordered:
            if src is None:
                continue
            pin = "self" if pin == "self_" else pin  # the target pin (a keyword argument cannot be called self)
            if hasattr(src, "try_create_connection"):
                link(src, inp(node, pin))
            else:
                text = ("true" if src else "false") if isinstance(src, bool) else str(src)
                if not inp(node, pin).set_pin_value(text):
                    raise RuntimeError(f"Could not set {node.get_name()}.{pin} to {text}")
        return node

    def call(self, path, **ins):
        full = path if path.startswith("/") else "/Script/Engine." + path
        return self.wire(self.place(self.g.add_call_function_node(full)), ins)

    def get(self, name):
        return out(self.place(self.g.add_get_member_variable_node(name, "")), name)

    def local(self, name, ptype, default=""):
        if not self.g.add_local_variable(name, ptype, default):
            raise RuntimeError("Could not add the local variable " + name)

    def lget(self, name):
        return out(self.place(self.g.add_get_local_variable_node(name)), name)

    def then(self, node):
        link(self.cur, BP.find_execute_pin(node))
        self.cur = BP.find_then_pin(node)
        return node

    def set(self, name, src, local=False):
        node = self.place(self.g.add_set_local_variable_node(name) if local else self.g.add_set_member_variable_node(name, ""))
        self.wire(node, {name: src})
        return self.then(node)

    def exec_call(self, path, **ins):
        return self.then(self.call(path, **ins))

    def branch(self, condition):
        node = self.place(self.g.add_branch_node())
        self.wire(node, {"Condition": condition})
        link(self.cur, BP.find_execute_pin(node))
        return out(node, "then"), out(node, "else")

    def macro(self, name, **ins):
        node = self.place(self.g.add_macro_node(MACROS + name))
        self.wire(node, ins)
        exec_in = [p for p in BP.list_input_pins(node) if str(p.get_pin_name()) in ("Exec", "execute")]
        link(self.cur, exec_in[0])
        return node

    def finish(self, fresh=False, **outs):
        """Wire the exec chain into a return node: the function's own, or with `fresh` another one (a return node's
        literal outputs are shared by every path into it)."""
        ret = self.result if self.result and not fresh else self.place(self.g.add_return_node())
        self.wire(ret, outs)
        link(self.cur, BP.find_execute_pin(ret))
        return ret

    # pure helpers returning output pins
    def f(self, path, pin="ReturnValue", **ins):
        return out(self.call(path, **ins), pin)

    def any(self, *conds):
        acc = conds[0]
        for c in conds[1:]:
            acc = self.f(M + "BooleanOR", A=acc, B=c)
        return acc

    def all(self, *conds):
        acc = conds[0]
        for c in conds[1:]:
            acc = self.f(M + "BooleanAND", A=acc, B=c)
        return acc

    def plain_digits(self, text):
        """IsNumeric without a sign, point or space (FCString::IsNumeric accepts those)."""
        bad = [self.f(S + "Contains", SearchIn=text, Substring=ch) for ch in ("+", "-", ".", " ")]
        return self.all(self.f(S + "IsNumeric", SourceString=text), self.f(M + "Not_PreBool", A=self.any(*bad)))


def blueprint(path, parent):
    if ASSETS.does_asset_exist(path):
        return ASSETS.load_asset(path)
    factory = u.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    folder, name = path.rsplit("/", 1)
    bp = TOOLS.create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create " + path)
    return bp


def variables(bp, wanted):
    have = {str(n) for n in BP.list_member_variable_names(bp)}
    for name, kind in wanted.items():
        if name in have:
            if BP.get_member_variable_type(bp, name).export_text() != kind.export_text():
                BP.change_member_variable_type(bp, name, kind)
        elif not BP.add_member_variable(bp, name, kind):
            raise RuntimeError("Could not add the variable " + name)


def remove_functions(bp, names):
    events = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    if events:
        events.remove_nodes([n for n in events.list_all_nodes()])
    for name in names:
        if BP.find_graph(bp, name):
            BP.remove_function_graph(bp, name)
    BP.compile_blueprint(bp)


def compiled(bp, graphs):
    BP.compile_blueprint(bp)
    broken = [f"{name}: {n.get_name()}" for name in graphs
              for n in GRAPH.get_graph_editor_by_name(bp, name).list_nodes_with_errors()]
    if broken:
        raise RuntimeError(f"{bp.get_name()} failed to compile: " + "; ".join(broken))


# BPC_LundenLook: the code --------------------------------------------------------------------------------------------

VARS = {
    "Letters": STRINGS, "DigitMax": INTS, "HeightMin": INT, "HeightMax": INT, "HeightChild": INT, "HeightGrown": INT, "ExtMax": INT, "ExtMaxTags": INT,
    "Face": INT, "FaceKeys": STRINGS, "FaceSteps": INTS, "LastLookSeed": STRING,
    "KnownTags": STRINGS, "EncodeTags": STRINGS,
    "FieldNames": STRINGS, "FieldDigit": INTS, "FieldTag": STRINGS, "FieldMult": INTS, "FieldRadix": INTS, "FieldNone": INTS,
    "LookCode": STRING, "LookValid": BOOL, "Digits": STRING, "Tags": TAGMAP,
    # #2670: the menu's choices (avatar-looks.json choiceRule)
    "TagBase": INTS, "SkinNear": INTS, "SkinOld": INT, "TopDigits": INTS, "TopsSeeded": INT, "UPack": INT,
    "BeardFacial": INTS, "BeardCuts": INTS, "HaircutCounts": INTS,
    # #2348: the body build's seeded steps (the wire's old build d) and middle, as the web's avatarBuildStep
    "BuildSeeded": INTS, "BuildMid": INT,
}
FUNCTIONS = ("ParseLook", "EncodeLook", "LookField", "FaceStep", "SetField", "ChoiceValue", "SetKind", "SetChoice", "LookValues", "EnsureFigure", "ChoosePieces", "ColourLook", "ScaleLook",
             "ShapeLook", "WearPortrait", "NextPiece", "SparePieces", "ApplyLook", "TickFigure") + person_look.FUNCTIONS + avatar_life.LIFE_FUNCTIONS + avatar_social.SOCIAL_FUNCTIONS


def figure_vars():
    mesh = BP.get_object_reference_type(u.SkeletalMesh)
    comp = BP.get_object_reference_type(u.SkeletalMeshComponent)
    out = {
        "PortraitMesh": comp, "Figure": comp, "PieceComps": BP.get_array_type(comp), "Mat": BP.get_object_reference_type(u.MaterialInstanceDynamic),
        "PieceMeshes": BP.get_array_type(mesh), "CoreMesh": mesh, "BoxPiece": INTS, "BoxAllowed": BOOLS, "SlotCount": INT,
        # #3482: the grown hairstyles' pieces wear HairMat; HairComps are the pooled components that wear one now
        "PieceHair": BOOLS, "HairComps": BP.get_array_type(comp), "HairMat": BP.get_object_reference_type(u.MaterialInstanceDynamic), "HaircutAxis": INT, "FixedHaircut": INT,
        "AxisFields": STRINGS, "AxisMax": INTS, "AxisOffset": INTS, "BeardCutAxis": INT,
        "SkinColours": COLOURS, "TopColours": COLOURS, "PantsColours": COLOURS, "ShoeColours": COLOURS, "HairColours": COLOURS,
        "EyeColours": COLOURS, "BrowColours": COLOURS, "LipstickColours": COLOURS, "LipTint": COLOUR, "SkinBase": INT,
        "LipSkinMix": REAL, "LipDark": REAL, "LipstickMix": REAL,
        "SeededTall": REALS, "HeightPivot": REAL, "HeightTop": REAL, "HeightAdult": REAL, "HeadPow": REAL,
        "FigureScale": VECTOR, "HeadScale": REAL, "CaptureOnly": BOOL,
        # #3011: the arm pump 0 … 1 (src/avatar.js setPump), set on the player's own figures by BP_LundenMirror
        "Pump": REAL,
        # #2348: body build, hair length and age (avatar-parts.json `shape`): morph weights per step, age's material
        # values per step (fold, grey, matte, bag, white, temple)
        "BuildSlim": REALS, "BuildHeavy": REALS, "HairLong": REALS, "HairShort": REALS, "HairMid": INT, "AgeTable": REALS,
        # #2348: the face and head sliders' values per step (avatar-parts.json `shape.face`, field-major)
        "FaceValues": REALS,
        # #3011: another player's gym pose (src/gymbodypose.js): both hands on the apparatus, set by BP_LundenPeer SetGym
        "GymAlpha": REAL, "GymHandL": VECTOR, "GymHandR": VECTOR, "GymPoleL": VECTOR, "GymPoleR": VECTOR,
    }
    out.update({"Colour" + n: COLOUR for n in REGION_PARAMS})
    return out


def figure_defaults(looks, parts):
    """The rules and palettes as the component's defaults (avatar-parts.json, avatar-looks.json)."""
    axes = [(a, parts["ranges"][a]) for a in parts["axes"]] + list(parts["shown"].items())
    offsets, total = [], 0
    for _, values in axes:
        if values != list(range(len(values))):
            raise RuntimeError(f"choice values are not 0..n-1: {axes}")
        offsets.append(total)
        total += len(values)
    names = [p["name"] for p in parts["pieces"]]
    if len(looks["palettes"]["hair"]) != HAIR_COLOURS:
        raise RuntimeError("config.js HAIR changed: update HAIR_COLOURS (the grey hair's packing, #3469)")
    if parts["hair"]["greyPower"] != HAIR_GREY_POWER:
        raise RuntimeError("avatar-hair.mjs greyPower changed: update HAIR_GREY_POWER")
    if looks["age"] != AGE or parts["shape"]["ageCurve"] != AGE_CURVE:
        raise RuntimeError("config.js AGE_YEARS or AVATAR_AGE changed: update AGE and AGE_CURVE (#3479)")
    cut = looks["choiceRule"]["haircut"]
    if (cut["mult"], cut["pack"], cut["hats"], cut["tag"]) != (HAIRCUT_MULT, HAIRCUT_PACK, HATS, "q"):
        raise RuntimeError("the hat tag's packing changed: update HAIRCUT_MULT, HAIRCUT_PACK and HATS (#3470) and build_save.py keep_olof_face")
    box_piece, allowed = [], []
    for i, piece in enumerate(parts["pieces"]):
        for box in piece["any"]:
            box_piece.append(i)
            for (axis, values) in axes:
                allowed += [v in box.get(axis, values) for v in values]
    pal = looks["palettes"]
    lin = lambda hexes: [srgb_linear(h) for h in hexes]  # noqa: E731
    h = parts["heightRule"]
    return {
        "PieceMeshes": [ASSETS.load_asset(PIECES + "/" + n) for n in names], "CoreMesh": ASSETS.load_asset(PIECES + "/" + parts["core"]),
        "BoxPiece": box_piece, "BoxAllowed": allowed, "SlotCount": total,
        "PieceHair": ["hair" in p for p in parts["pieces"]], "HaircutAxis": [a for a, _ in axes].index("haircut"),
        "FixedHaircut": len(parts["shown"]["haircut"]) - 1,
        "AxisFields": [a for a, _ in axes], "AxisMax": [len(v) - 1 for _, v in axes], "AxisOffset": offsets,
        "BeardCutAxis": [a for a, _ in axes].index("beardCut"),
        "SkinColours": lin([c["colour"] for c in pal["skin"]]), "TopColours": lin(pal["top"]), "PantsColours": lin(pal["pants"]),
        "ShoeColours": lin(pal["shoes"]), "HairColours": lin(pal["hair"]), "EyeColours": lin(pal["eyes"]),
        "BrowColours": lin(parts["brows"]), "LipstickColours": lin(parts["lips"]["lipstick"]), "LipTint": srgb_linear(parts["lips"]["tint"]),
        "SkinBase": next(d["max"] for d in looks["digits"] if d["name"] == "skinDigit") + 1,
        "LipSkinMix": parts["lips"]["skinMix"], "LipDark": parts["lips"]["dark"], "LipstickMix": parts["lips"]["lipstickMix"],
        "SeededTall": h["seededTall"], "HeightPivot": h["pivot"], "HeightTop": h["top"], "HeightAdult": float(h["adult"]),
        "HeadPow": h["headPow"], "FigureScale": u.Vector(1, 1, 1), "HeadScale": 1.0,
        "BuildSlim": parts["shape"]["build"]["slim"], "BuildHeavy": parts["shape"]["build"]["heavy"],
        "HairLong": parts["shape"]["hair"]["long"], "HairShort": parts["shape"]["hair"]["short"], "HairMid": parts["shape"]["hair"]["mid"],
        "AgeTable": [v for row in parts["shape"]["age"] for v in row],
        "FaceValues": [v for f in parts["shape"]["face"]["fields"] for v in f["values"]],
    }


def data_defaults(data):
    fields = data["fields"]
    return {
        "Letters": [chr(c) for c in range(ord("a"), ord("z") + 1)],
        "DigitMax": [d["max"] for d in data["digits"]],
        "HeightMin": data["height"]["min"], "HeightMax": data["height"]["max"],
        "HeightChild": data["height"]["adult"], "HeightGrown": data["height"]["grown"],  # #3489
        "ExtMax": data["extMax"], "ExtMaxTags": data["extMaxTags"],
        "KnownTags": [t["tag"] for t in data["tags"]], "EncodeTags": [t["tag"] for t in data["tags"] if t["encode"]],
        "FaceKeys": list(data["faceSteps"]), "FaceSteps": [v for table in data["faceSteps"].values() for v in table],
        "FieldNames": [f["name"] for f in fields],
        "FieldDigit": [f["at"] if isinstance(f["at"], int) else (len(data["digits"]) if f["at"] == "height" else -1) for f in fields],
        "FieldTag": [f["at"] if isinstance(f["at"], str) and f["at"] != "height" else "" for f in fields],
        "FieldMult": [f["mult"] for f in fields],
        # radix 0 (the rest of the value) reads as a modulus no tag value reaches
        "FieldRadix": [f["radix"] or 1 << 30 for f in fields],
        "FieldNone": [f["none"] for f in fields],
        "TagBase": data["choiceRule"]["tagBase"], "SkinNear": data["choiceRule"]["skinNear"], "SkinOld": data["choiceRule"]["skinOld"],
        "TopDigits": data["choiceRule"]["topDigit"], "TopsSeeded": data["choiceRule"]["topsSeeded"], "UPack": data["choiceRule"]["uPack"],
        "BeardFacial": data["choiceRule"]["beardFacial"], "BeardCuts": data["choiceRule"]["beardCut"],
        "HaircutCounts": data["choiceRule"]["haircut"]["counts"],
        "BuildSeeded": data["choiceRule"]["buildSeeded"], "BuildMid": data["choiceRule"]["buildMid"],
    }


SLIDER_GROUPS = ("eol", "jbr", "tyh")
HAIR_GREY_POWER = 1.4  # src/avatarhaircut.js (checked against avatar-parts.json hair.greyPower)
HAIR_COLOURS = 8  # config.js HAIR (checked against avatar-looks.json below)


HAIRCUT_MULT, HAIRCUT_PACK, HATS = 1000, 55, 5  # #3470 avatar-looks.mjs HAIRCUT (checked against avatar-looks.json below)
BROW_HAIR = 9  # avatar-looks.mjs: the brows' value in the `v` tag for "like the hair"; the tens are the grey hair (#3469)


AGE_CURVE = {"last": 10, "from": 1, "power": 1.5, "matte": 0.22}  # #3479 src/avatarage.js ageParams (checked against avatar-parts.json `shape.ageCurve`)
# #3479 config.js AGE_YEARS (checked against avatar-looks.json `age` below): a child's and a grown-up's years, the youngest face, the years to
# the oldest, and a child's height (cm - grow[0]) / grow[1]
AGE = {"child": [3, 17], "adult": [18, 90], "young": 25, "span": 65, "grow": [74, 6], "last": 10, "key": "years"}


def age_limits(fn, child):
    return [fn.f(M + "SelectInt", A=a, B=b, bPickA=child) for a, b in zip(AGE["child"], AGE["adult"])]


def chosen_years(fn):
    """avatar-looks.mjs yearsOf: the code's years if they fit the figure's kind, else -1."""
    y = fn.f(mine("LookField"), pin="Value", Name=AGE["key"])
    low, high = age_limits(fn, is_child(fn))
    return fn.f(M + "SelectInt", A=y, B=-1, bPickA=fn.all(fn.f(M + "GreaterEqual_IntInt", A=y, B=low), fn.f(M + "LessEqual_IntInt", A=y, B=high)))


def age_years(fn):
    """avatar-looks.mjs ageYears: the chosen years, else a child's from the height and a grown-up's from the old step."""
    y, field = chosen_years(fn), lambda n: fn.f(mine("LookField"), pin="Value", Name=n)
    grown = fn.f(M + "Subtract_IntInt", A=field("height"), B=AGE["grow"][0])
    small = fn.f(M + "Clamp", Value=fn.f(M + "Divide_IntInt", A=grown, B=AGE["grow"][1]), Min=AGE["child"][0], Max=AGE["child"][1])
    steps = fn.f(M + "Multiply_IntInt", A=field("age"), B=2 * AGE["span"])
    old = fn.f(M + "Divide_IntInt", A=fn.f(M + "Add_IntInt", A=steps, B=(2 * AGE["young"] + 1) * AGE["last"]), B=2 * AGE["last"])
    return fn.f(M + "SelectInt", A=y, B=fn.f(M + "SelectInt", A=small, B=old, bPickA=is_child(fn)), bPickA=fn.f(M + "GreaterEqual_IntInt", A=y, B=0))


def years_step(fn, years):
    """avatar-looks.mjs stepOf: the nearest old step, for clients that do not know the years."""
    over = fn.f(M + "Multiply_IntInt", A=fn.f(M + "Subtract_IntInt", A=years, B=AGE["young"]), B=2 * AGE["last"])
    return fn.f(M + "Clamp", Value=fn.f(M + "Divide_IntInt", A=fn.f(M + "Add_IntInt", A=over, B=AGE["span"]), B=2 * AGE["span"]), Min=0, Max=AGE["last"])


def grey_tens(fn):
    """The grey hair already read from a packed `k` or `a` (its tens in Found's `v`), kept when only a brow colour follows."""
    find = fn.call(MAP + "Map_Find", TargetMap=fn.lget("Found"), Key="v")
    return fn.f(M + "Multiply_IntInt", A=fn.f(M + "Divide_IntInt", A=out(find, "Value"), B=10), B=10)


def expand_tags(fn, tag, value, digits):
    """Expand compact groups directly into Found, in token order. Leave fn.cur on the ordinary tag path."""
    # #3479: an `s` of 100 or more is the age in years, kept beside any other `s`
    fn.cur, ordinary = fn.branch(fn.all(fn.f(S + "EqualEqual_StrStr", A=tag, B="s"), fn.f(M + "GreaterEqual_IntInt", A=value, B=100)))
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "GreaterEqual_IntInt", A=value, B=100 + AGE["child"][0]), fn.f(M + "LessEqual_IntInt", A=value, B=100 + AGE["adult"][1])))
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Found"), Key=AGE["key"], Value=fn.f(M + "Subtract_IntInt", A=value, B=100))
    fn.cur = ordinary
    for group in (*SLIDER_GROUPS, "gx", "iv", "kav", "av"):
        match = fn.all(fn.f(S + "EqualEqual_StrStr", A=tag, B=group[0]), fn.f(M + "GreaterEqual_IntInt", A=value, B=100))
        fn.cur, ordinary = fn.branch(match)
        packed = fn.f(M + "Subtract_IntInt", A=value, B=100)
        if group in SLIDER_GROUPS:
            valid = fn.f(M + "Less_IntInt", A=packed, B=729)
            values = [fn.f(M + "Percent_IntInt", A=fn.f(M + "Divide_IntInt", A=packed, B=d), B=9) for d in (1, 9, 81)]
        elif group == "gx":
            valid = fn.f(M + "Less_IntInt", A=packed, B=900)
            earrings = fn.f(M + "Percent_IntInt", A=fn.f(M + "Divide_IntInt", A=packed, B=5), B=5)
            glasses = fn.f(M + "Add_IntInt", A=fn.f(M + "Percent_IntInt", A=packed, B=5),
                           B=fn.f(M + "Multiply_IntInt", A=earrings, B=10))
            values = [glasses, fn.f(M + "Divide_IntInt", A=packed, B=25)]
        elif group in ("kav", "av"):  # #3469: the grey hair in with the build and the neck, or the neck alone
            unit = 81 if group == "kav" else 9
            valid = fn.all(fn.f(M + "GreaterEqual_IntInt", A=packed, B=unit), fn.f(M + "Less_IntInt", A=packed, B=11 * unit))
            grey = fn.f(M + "Multiply_IntInt", A=fn.f(M + "Divide_IntInt", A=packed, B=unit), B=10)
            values = [fn.f(M + "Percent_IntInt", A=fn.f(M + "Divide_IntInt", A=packed, B=d), B=9) for d in ((1, 9) if unit == 81 else (1,))]
            values.append(fn.f(M + "Add_IntInt", A=grey, B=BROW_HAIR))
        else:
            valid = fn.all(fn.f(M + "GreaterEqual_IntInt", A=packed, B=8), fn.f(M + "Less_IntInt", A=packed, B=88))
            values = [fn.f(M + "Divide_IntInt", A=packed, B=8), fn.f(M + "Add_IntInt", A=fn.f(M + "Percent_IntInt", A=packed, B=8), B=grey_tens(fn))]
        fn.cur, _ = fn.branch(valid)
        for key, item in zip(group, values):
            if key == "x":  # The web validates the expanded necklace independently of the glasses.
                fn.cur, _ = fn.branch(fn.f(M + "Less_IntInt", A=fn.f(M + "Percent_IntInt", A=item, B=10), B=5))
            fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Found"), Key=key, Value=item)
        fn.cur = ordinary
    # #3470: a hairstyle beyond the digit's own, above hat and age. An unknown one keeps the hat and the age; 105-154 is nothing.
    fn.cur, ordinary = fn.branch(fn.all(fn.f(S + "EqualEqual_StrStr", A=tag, B="q"), fn.f(M + "GreaterEqual_IntInt", A=value, B=105)))
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=value, B=100 + HAIRCUT_PACK))
    packed = fn.f(M + "Subtract_IntInt", A=value, B=100)
    low, cut = fn.f(M + "Percent_IntInt", A=packed, B=HAIRCUT_PACK), fn.f(M + "Divide_IntInt", A=packed, B=HAIRCUT_PACK)
    style = fn.f(S + "Conv_StringToInt", InString=fn.f(S + "GetSubstring", SourceString=digits, StartIndex=5, Length=1))
    known = fn.f(M + "Less_IntInt", A=cut, B=fn.f(A + "Array_Get", pin="Item", TargetArray=fn.get("HaircutCounts"), Index=style))
    hat_age = fn.f(M + "Add_IntInt", A=fn.f(M + "Percent_IntInt", A=low, B=HATS),
                   B=fn.f(M + "Multiply_IntInt", A=fn.f(M + "Divide_IntInt", A=low, B=HATS), B=10))
    above = fn.f(M + "SelectInt", A=fn.f(M + "Multiply_IntInt", A=cut, B=HAIRCUT_MULT), B=0, bPickA=known)
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Found"), Key="q", Value=fn.f(M + "Add_IntInt", A=hat_age, B=above))
    fn.cur = ordinary


def hat_wire(fn, tag, value):
    """The number written for a tag: the hat's with a hairstyle above it packed as the web packs it (avatar-looks.mjs hatWire)."""
    age = fn.f(M + "Percent_IntInt", A=fn.f(M + "Divide_IntInt", A=value, B=10), B=100)
    terms = (fn.f(M + "Percent_IntInt", A=value, B=10), fn.f(M + "Multiply_IntInt", A=age, B=HATS),
             fn.f(M + "Multiply_IntInt", A=fn.f(M + "Divide_IntInt", A=value, B=HAIRCUT_MULT), B=HAIRCUT_PACK), 100)
    packed = functools.reduce(lambda a, b: fn.f(M + "Add_IntInt", A=a, B=b), terms)
    return fn.f(M + "SelectInt", A=packed, B=value, bPickA=fn.all(fn.f(S + "EqualEqual_StrStr", A=tag, B="q"),
                                                                fn.f(M + "GreaterEqual_IntInt", A=value, B=HAIRCUT_MULT)))


def parse_look(bp, ndigits):
    fn = Fn(bp, "ParseLook", [("Code", STRING)], [("Valid", BOOL)])
    code = fn.params["Code"]
    fn.local("Work", STRING)
    fn.local("Ok", BOOL, "true")
    fn.local("ExtOk", BOOL, "true")
    fn.local("Found", TAGMAP)
    # Put a comma before every lower-case letter, then split: the digits, then one "letter + digits" per tag.
    fn.set("Work", code, local=True)
    loop = fn.macro("ForEachLoop", Array=fn.get("Letters"))
    fn.cur = out(loop, "LoopBody")
    letter = out(loop, "Array Element")
    fn.set("Work", fn.f(S + "Replace", SourceString=fn.lget("Work"), From=letter,
                        To=fn.f(S + "Concat_StrStr", A=",", B=letter), SearchCase="CaseSensitive"), local=True)
    fn.cur = out(loop, "Completed")
    split = fn.call(S + "ParseIntoArray", SourceString=fn.lget("Work"), Delimiter=",", CullEmptyStrings=False)
    parts = out(split, "ReturnValue")
    digits = fn.f(A + "Array_Get", pin="Item", TargetArray=parts, Index=0)
    count = fn.f(S + "Len", S=digits)
    shape = fn.all(fn.any(*[fn.f(M + "EqualEqual_IntInt", A=count, B=n) for n in (7, 9, 12)]), fn.plain_digits(digits),
                   fn.f(M + "Not_PreBool", A=fn.f(S + "Contains", SearchIn=code, Substring=",")))
    fn.set("Ok", shape, local=True)
    # Every digit within its range (avatarCodeValid), the height within AVATAR_HEIGHT.
    last = fn.f(M + "Subtract_IntInt", A=fn.f(M + "Min", A=count, B=ndigits), B=1)
    each = fn.macro("ForLoop", FirstIndex=0, LastIndex=last)
    fn.cur = out(each, "LoopBody")
    i = out(each, "Index")
    digit = fn.f(S + "Conv_StringToInt", InString=fn.f(S + "GetSubstring", SourceString=digits, StartIndex=i, Length=1))
    limit = fn.f(A + "Array_Get", pin="Item", TargetArray=fn.get("DigitMax"), Index=i)
    fn.set("Ok", fn.all(fn.lget("Ok"), fn.f(M + "LessEqual_IntInt", A=digit, B=limit)), local=True)
    fn.cur = out(each, "Completed")
    height = fn.f(S + "Conv_StringToInt", InString=fn.f(S + "RightChop", SourceString=digits, Count=ndigits))
    in_range = fn.all(fn.f(M + "GreaterEqual_IntInt", A=height, B=fn.get("HeightMin")),
                      fn.f(M + "LessEqual_IntInt", A=height, B=fn.get("HeightMax")))
    twelve = fn.f(M + "EqualEqual_IntInt", A=count, B=12)
    fn.set("Ok", fn.all(fn.lget("Ok"), fn.any(fn.f(M + "Not_PreBool", A=twelve), in_range)), local=True)
    good, bad = fn.branch(fn.lget("Ok"))
    # Invalid: no look (the web falls back to the player's seed look).
    fn.cur = bad
    fn.set("LookValid", False)
    fn.set("Face", 0)
    fn.set("Digits", "")
    fn.exec_call(MAP + "Map_Clear", TargetMap=fn.get("Tags"))
    fn.set("LookCode", "")
    fn.finish(Valid=fn.get("LookValid"))  # one shared result node: return the variable, not a literal
    # The extension: at most ExtMax characters and ExtMaxTags tags, each a letter and 1-3 digits, or none of it counts.
    fn.cur = good
    ext = fn.f(S + "RightChop", SourceString=code, Count=count)
    tags = fn.f(M + "Subtract_IntInt", A=fn.f(A + "Array_Length", TargetArray=parts), B=1)
    fn.set("ExtOk", fn.all(fn.f(M + "LessEqual_IntInt", A=fn.f(S + "Len", S=ext), B=fn.get("ExtMax")),
                           fn.f(M + "LessEqual_IntInt", A=tags, B=fn.get("ExtMaxTags"))), local=True)
    fn.exec_call(MAP + "Map_Clear", TargetMap=fn.lget("Found"))
    tokens = fn.macro("ForEachLoop", Array=parts)
    fn.cur = out(tokens, "LoopBody")
    token, index = out(tokens, "Array Element"), out(tokens, "Array Index")
    rest = fn.f(S + "RightChop", SourceString=token, Count=1)
    size = fn.f(S + "Len", S=rest)
    token_ok = fn.all(fn.f(M + "GreaterEqual_IntInt", A=size, B=1), fn.f(M + "LessEqual_IntInt", A=size, B=3),
                      fn.plain_digits(rest))
    is_tag, _ = fn.branch(fn.f(M + "Greater_IntInt", A=index, B=0))
    fn.cur = is_tag
    fn.set("ExtOk", fn.all(fn.lget("ExtOk"), token_ok), local=True)
    tag = fn.f(S + "Left", SourceString=token, Count=1)
    known, _ = fn.branch(fn.all(token_ok, fn.f(A + "Array_Contains", TargetArray=fn.get("KnownTags"), ItemToFind=tag)))
    fn.cur = known
    # w0..8 set width only. w10..88 set face and width. A bad w does not invalidate other tags. (#3469: v0..8 the brows only.)
    value = fn.f(S + "Conv_StringToInt", InString=rest)
    expand_tags(fn, tag, value, digits)
    is_w = fn.f(S + "EqualEqual_StrStr", A=tag, B="w")
    width_ok = fn.f(M + "Less_IntInt", A=fn.f(M + "Percent_IntInt", A=value, B=10), B=9)
    fn.cur, _ = fn.branch(fn.any(fn.f(M + "Not_PreBool", A=is_w),
                                 fn.all(width_ok, fn.f(M + "Less_IntInt", A=value, B=90))))
    is_v = fn.f(S + "EqualEqual_StrStr", A=tag, B="v")
    previous = fn.call(MAP + "Map_Find", TargetMap=fn.lget("Found"), Key=tag)
    tens = fn.f(M + "Multiply_IntInt", A=fn.f(M + "Divide_IntInt", A=out(previous, "Value"), B=10), B=10)
    legacy = fn.all(fn.any(is_w, is_v), fn.f(M + "Less_IntInt", A=value, B=10), out(previous, "ReturnValue"))
    packed = fn.f(M + "Add_IntInt", A=value, B=fn.f(M + "SelectInt", A=tens, B=0, bPickA=legacy))
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Found"), Key=tag, Value=packed)
    fn.cur = out(tokens, "Completed")
    fn.set("Digits", digits)
    fn.set("LookValid", True)
    keep, drop = fn.branch(fn.lget("ExtOk"))
    fn.cur = keep
    fn.set("Tags", fn.lget("Found"))
    after = fn.cur
    fn.cur = drop
    fn.exec_call(MAP + "Map_Clear", TargetMap=fn.get("Tags"))
    # both paths continue to the encoding
    encode = fn.call("/Game/Lunden/Avatar/Looks/BPC_LundenLook.BPC_LundenLook_C:EncodeLook")
    link(after, BP.find_execute_pin(encode))
    link(fn.cur, BP.find_execute_pin(encode))
    fn.cur = BP.find_then_pin(encode)
    fn.set("LookCode", out(encode, "Code"))
    fn.set("Face", fn.f(mine("LookField"), pin="Value", Name="face"))
    fn.finish(Valid=fn.get("LookValid"))


ADULT_MARK = 8  # #3489: the `s` tag of a grown-up shorter than HeightChild (avatar-looks.json height.mark)


def encode_look(bp):
    fn = Fn(bp, "EncodeLook", [], [("Code", STRING)])
    fn.local("Text", STRING)
    fn.local("Packed", TAGMAP)
    for name in ("Grey", "Brows", "Neck", "Build"):
        fn.local(name, INT)
    seven = fn.f(M + "EqualEqual_IntInt", A=fn.f(S + "Len", S=fn.get("Digits")), B=7)
    digits = fn.f(S + "Concat_StrStr", A=fn.get("Digits"), B=fn.f(M + "SelectString", A="00", B="", bPickA=seven))
    # The other seeded-scale values are transport-only. Keep Olof's session identity on mirrors and peers.
    marker = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key="s")
    portrait = fn.f(M + "EqualEqual_IntInt", A=out(marker, "Value"), B=9)
    # #3489: the grown-up's mark, only on a figure it can stand on (avatar-looks.mjs unrealEncode)
    tall = fn.f(S + "Conv_StringToInt", InString=fn.f(S + "RightChop", SourceString=fn.get("Digits"), Count=9))
    grown = fn.all(fn.f(M + "EqualEqual_IntInt", A=out(marker, "Value"), B=ADULT_MARK),
                   fn.f(M + "GreaterEqual_IntInt", A=tall, B=fn.get("HeightGrown")), fn.f(M + "Less_IntInt", A=tall, B=fn.get("HeightChild")))
    suffix = fn.f(M + "SelectString", A="s9", B=fn.f(M + "SelectString", A="s" + str(ADULT_MARK), B="", bPickA=grown), bPickA=portrait)

    def present(key, find):
        # Even a packed triple of middle steps must re-encode as no sliders.
        v = out(find, "Value")
        if isinstance(key, str):  # Fixed group members while building the compact map.
            if key == "v":  # a brow colour alone: no grey hair and not "like the hair"
                return fn.all(out(find, "ReturnValue"), fn.f(M + "Less_IntInt", A=v, B=HAIR_COLOURS))
            if key == "i":
                return out(find, "ReturnValue")
            return fn.all(out(find, "ReturnValue"), fn.f(M + "NotEqual_IntInt", A=v, B=0 if key in "gx" else 4))
        slider = fn.f(S + "Contains", SearchIn="weoljbrtyha", Substring=key)
        accessory = fn.f(S + "Contains", SearchIn="gxq", Substring=key)
        neutral = fn.any(fn.all(slider, fn.f(M + "EqualEqual_IntInt", A=v, B=4)),
                         fn.all(accessory, fn.f(M + "EqualEqual_IntInt", A=v, B=0)))
        return fn.all(out(find, "ReturnValue"), fn.f(M + "Not_PreBool", A=neutral))

    def write_ext(values):
        fn.set("Text", "", local=True)
        loop = fn.macro("ForEachLoop", Array=fn.get("EncodeTags"))
        fn.cur = out(loop, "LoopBody")
        tag = out(loop, "Array Element")
        find = fn.call(MAP + "Map_Find", TargetMap=values, Key=tag)
        fn.cur, _ = fn.branch(present(tag, find))
        piece = fn.f(S + "Concat_StrStr", A=tag, B=fn.f(S + "Conv_IntToString", InInt=hat_wire(fn, tag, out(find, "Value"))))
        fn.set("Text", fn.f(S + "Concat_StrStr", A=fn.lget("Text"), B=piece), local=True)
        fn.cur = out(loop, "Completed")
        return fn.f(S + "Concat_StrStr", A=fn.lget("Text"), B=suffix)

    years = chosen_years(fn)
    written = fn.f(S + "Concat_StrStr", A="s", B=fn.f(S + "Conv_IntToString", InInt=fn.f(M + "Add_IntInt", A=years, B=100)))

    def finish(ext, fresh=False):
        # #3479: the years come first and only take room that is left (an older client reads the last `s`)
        room = fn.f(M + "LessEqual_IntInt", A=fn.f(S + "Len", S=ext), B=fn.f(M + "Subtract_IntInt", A=fn.get("ExtMax"), B=4))
        aged = fn.f(M + "SelectString", A=written, B="", bPickA=fn.all(room, fn.f(M + "GreaterEqual_IntInt", A=years, B=0)))
        code = fn.f(S + "Concat_StrStr", A=fn.f(S + "Concat_StrStr", A=digits, B=aged), B=ext)
        fn.finish(fresh=fresh, Code=fn.f(M + "SelectString", A=code, B="", bPickA=fn.get("LookValid")))

    ext = write_ext(fn.get("Tags"))
    fn.cur, long_code = fn.branch(fn.f(M + "LessEqual_IntInt", A=fn.f(S + "Len", S=ext), B=fn.get("ExtMax")))
    finish(ext)
    fn.cur = long_code
    # compactLookExt folds every complete group, even after the first reaches the length limit.
    # Work on a copy so LookField and later edits keep reading the individual values.
    fn.set("Packed", fn.get("Tags"), local=True)

    def rejoin(*pins):
        join_at = fn.place(fn.g.add_branch_node())
        fn.wire(join_at, {"Condition": True})
        for pin in pins:
            link(pin, BP.find_execute_pin(join_at))
        fn.cur = out(join_at, "then")

    def pack_grey():
        """#3469 (config.js compactLookExt): still too long, the grey hair moves in with the build and the neck, or the neck alone."""
        text = write_ext(fn.lget("Packed"))
        find = {k: fn.call(MAP + "Map_Find", TargetMap=fn.lget("Packed"), Key=k) for k in "vka"}
        v = out(find["v"], "Value")
        fn.cur, short = fn.branch(fn.all(fn.f(M + "Greater_IntInt", A=fn.f(S + "Len", S=text), B=fn.get("ExtMax")),
                                         out(find["v"], "ReturnValue"), fn.f(M + "GreaterEqual_IntInt", A=v, B=10)))
        # Read everything first: the values below are pins on the find nodes, evaluated before the map changes.
        fn.set("Grey", fn.f(M + "Divide_IntInt", A=v, B=10), local=True)
        fn.set("Brows", fn.f(M + "Percent_IntInt", A=v, B=10), local=True)
        fn.set("Neck", fn.f(M + "SelectInt", A=out(find["a"], "Value"), B=4, bPickA=out(find["a"], "ReturnValue")), local=True)
        fn.set("Build", fn.f(M + "SelectInt", A=out(find["k"], "Value"), B=-1, bPickA=out(find["k"], "ReturnValue")), local=True)
        fn.exec_call(MAP + "Map_Remove", TargetMap=fn.lget("Packed"), Key="v")
        fn.exec_call(MAP + "Map_Remove", TargetMap=fn.lget("Packed"), Key="a")
        fn.cur, no_brows = fn.branch(fn.f(M + "Less_IntInt", A=fn.lget("Brows"), B=HAIR_COLOURS))
        fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Packed"), Key="v", Value=fn.lget("Brows"))
        rejoin(fn.cur, no_brows)
        total = lambda *terms: functools.reduce(lambda a, b: fn.f(M + "Add_IntInt", A=a, B=b), terms)  # noqa: E731
        times = lambda name, n: fn.f(M + "Multiply_IntInt", A=fn.lget(name), B=n)  # noqa: E731
        fn.cur, alone = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=fn.lget("Build"), B=0))
        fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Packed"), Key="k", Value=total(fn.lget("Build"), times("Neck", 9), times("Grey", 81), 100))
        built = fn.cur
        fn.cur = alone
        fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Packed"), Key="a", Value=total(fn.lget("Neck"), times("Grey", 9), 100))
        rejoin(built, fn.cur, short)

    for group in (*SLIDER_GROUPS, "gx", "iv"):
        if group == "iv":
            pack_grey()
        found = [fn.call(MAP + "Map_Find", TargetMap=fn.lget("Packed"), Key=k) for k in group]
        ready = [present(k, f) for k, f in zip(group, found)]
        if group == "gx":  # #3470: never with a beard colour, which has no room there
            ready.append(fn.f(M + "Less_IntInt", A=out(found[1], "Value"), B=36))
        fn.cur, missing = fn.branch(fn.all(*ready))
        a, b, *rest = [out(f, "Value") for f in found]
        if group in SLIDER_GROUPS:
            v = fn.f(M + "Add_IntInt", A=a, B=fn.f(M + "Multiply_IntInt", A=b, B=9))
            v = fn.f(M + "Add_IntInt", A=v, B=fn.f(M + "Multiply_IntInt", A=rest[0], B=81))
        elif group == "gx":
            earrings = fn.f(M + "Multiply_IntInt", A=fn.f(M + "Divide_IntInt", A=a, B=10), B=5)
            v = fn.f(M + "Add_IntInt", A=fn.f(M + "Percent_IntInt", A=a, B=10), B=earrings)
            v = fn.f(M + "Add_IntInt", A=v, B=fn.f(M + "Multiply_IntInt", A=b, B=25))
        else:
            v = fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=a, B=8), B=b)
        fn.exec_call(MAP + "Map_Add", TargetMap=fn.lget("Packed"), Key=group[0], Value=fn.f(M + "Add_IntInt", A=v, B=100))
        for key in group[1:]:
            fn.exec_call(MAP + "Map_Remove", TargetMap=fn.lget("Packed"), Key=key)
        rejoin(fn.cur, missing)
    finish(write_ext(fn.lget("Packed")), fresh=True)


def look_field(bp, ndigits):
    fn = Fn(bp, "LookField", [("Name", STRING)], [("Value", INT)], pure=True)
    i = fn.f(A + "Array_Find", TargetArray=fn.get("FieldNames"), ItemToFind=fn.params["Name"])
    # SelectInt evaluates both inputs. Menu aliases (top, skin) are not field names. Keep the
    # fallback read in bounds, then return -1 for an unknown name as before.
    safe = fn.f(M + "Max", A=i, B=0)
    at = lambda arr: fn.f(A + "Array_Get", pin="Item", TargetArray=fn.get(arr), Index=safe)  # noqa: E731
    digit, tag, mult, radix, none = at("FieldDigit"), at("FieldTag"), at("FieldMult"), at("FieldRadix"), at("FieldNone")
    digits = fn.get("Digits")
    count = fn.f(S + "Len", S=digits)
    one = fn.f(S + "Conv_StringToInt", InString=fn.f(S + "GetSubstring", SourceString=digits, StartIndex=digit, Length=1))
    from_digit = fn.f(M + "SelectInt", A=one, B=none, bPickA=fn.f(M + "Less_IntInt", A=digit, B=count))
    tall = fn.f(S + "Conv_StringToInt", InString=fn.f(S + "RightChop", SourceString=digits, Count=ndigits))
    from_height = fn.f(M + "SelectInt", A=tall, B=none, bPickA=fn.f(M + "EqualEqual_IntInt", A=count, B=ndigits + 3))
    find = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key=tag)
    packed = fn.f(M + "Percent_IntInt", A=fn.f(M + "Divide_IntInt", A=out(find, "Value"), B=mult), B=radix)
    from_tag = fn.f(M + "SelectInt", A=packed, B=none, bPickA=out(find, "ReturnValue"))
    is_height = fn.f(M + "EqualEqual_IntInt", A=digit, B=ndigits)
    is_digit = fn.f(M + "GreaterEqual_IntInt", A=digit, B=0)
    value = fn.f(M + "SelectInt", A=fn.f(M + "SelectInt", A=from_height, B=from_digit, bPickA=is_height), B=from_tag,
                 bPickA=is_digit)
    known = fn.f(M + "GreaterEqual_IntInt", A=i, B=0)
    ret = fn.result
    fn.wire(ret, {"Value": fn.f(M + "SelectInt", A=value, B=-1, bPickA=known)})
    link(fn.cur, BP.find_execute_pin(ret))


def face_step(bp):
    """The web's faceShapeValue in slider steps. The menu and code still use the raw LookField."""
    fn = Fn(bp, "FaceStep", [("Name", STRING)], [("Value", INT)], pure=True)
    name = fn.params["Name"]
    i = fn.f(A + "Array_Find", TargetArray=fn.get("FaceKeys"), ItemToFind=name)
    raw = fn.f(mine("LookField"), pin="Value", Name=name)
    valid = fn.all(fn.f(M + "GreaterEqual_IntInt", A=raw, B=0), fn.f(M + "Less_IntInt", A=raw, B=9))
    step = fn.f(M + "SelectInt", A=raw, B=4, bPickA=valid)
    base = fn.f(M + "Multiply_IntInt", A=fn.f(M + "Max", A=i, B=0), B=81)
    row = fn.f(M + "Multiply_IntInt", A=fn.get("Face"), B=9)
    index = fn.f(M + "Add_IntInt", A=base, B=fn.f(M + "Add_IntInt", A=row, B=step))
    mapped = get_at(fn, fn.get("FaceSteps"), index)
    known = fn.f(M + "GreaterEqual_IntInt", A=i, B=0)
    fn.wire(fn.result, {"Value": fn.f(M + "SelectInt", A=mapped, B=raw, bPickA=known)})
    link(fn.cur, BP.find_execute_pin(fn.result))


def join(fn, pins, path, **ins):
    """Call `path` after any of the exec `pins` (the paths of a branch meet again); returns the node."""
    node = fn.call(path, **ins)
    for pin in pins:
        link(pin, BP.find_execute_pin(node))
    fn.cur = BP.find_then_pin(node)
    return node


def set_field(bp, ndigits):
    """#2670 SetField(Name, Value): write one field of the table into the digits or its tag (avatar-looks.mjs setField).
    A tag back at its value when absent (TagBase) is dropped, as the web's encoder drops it; a one-field tag whose field
    has no value when absent (-1: body build) is dropped for a negative value."""
    fn = Fn(bp, "SetField", [("Name", STRING), ("Value", INT)])
    name, value = fn.params["Name"], fn.params["Value"]
    fn.local("D", STRING)
    fn.local("Old", INT)
    i = fn.f(A + "Array_Find", TargetArray=fn.get("FieldNames"), ItemToFind=name)
    at = lambda arr: get_at(fn, fn.get(arr), i)  # noqa: E731
    digit, tag, mult, radix, none = at("FieldDigit"), at("FieldTag"), at("FieldMult"), at("FieldRadix"), at("FieldNone")
    digits = fn.get("Digits")
    seven = fn.f(M + "EqualEqual_IntInt", A=fn.f(S + "Len", S=digits), B=7)
    fn.set("D", fn.f(S + "Concat_StrStr", A=digits, B=fn.f(M + "SelectString", A="00", B="", bPickA=seven)), local=True)
    is_digit, not_digit = fn.branch(fn.all(fn.f(M + "GreaterEqual_IntInt", A=digit, B=0), fn.f(M + "Less_IntInt", A=digit, B=ndigits)))
    fn.cur = is_digit
    d = fn.lget("D")
    head = fn.f(S + "Concat_StrStr", A=fn.f(S + "Left", SourceString=d, Count=digit), B=fn.f(S + "Conv_IntToString", InInt=value))
    fn.set("Digits", fn.f(S + "Concat_StrStr", A=head, B=fn.f(S + "RightChop", SourceString=d, Count=fn.f(M + "Add_IntInt", A=digit, B=1))))
    fn.finish()
    fn.cur = not_digit
    height, tagged = fn.branch(fn.f(M + "EqualEqual_IntInt", A=digit, B=ndigits))
    fn.cur = height
    cm = fn.f(M + "SelectString", A=fn.f(S + "Conv_IntToString", InInt=value), B="", bPickA=fn.f(M + "GreaterEqual_IntInt", A=value, B=0))
    fn.set("Digits", fn.f(S + "Concat_StrStr", A=fn.f(S + "Left", SourceString=fn.lget("D"), Count=ndigits), B=cm))
    fn.finish(fresh=True)
    fn.cur = tagged
    single, packed = fn.branch(fn.f(M + "Less_IntInt", A=none, B=0))
    fn.cur = single
    drop1, keep1 = fn.branch(fn.f(M + "Less_IntInt", A=value, B=0))
    fn.cur = drop1
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key=tag)
    fn.finish(fresh=True)
    fn.cur = keep1
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.get("Tags"), Key=tag, Value=value)
    fn.finish(fresh=True)
    fn.cur = packed
    base = get_at(fn, fn.get("TagBase"), fn.f(A + "Array_Find", TargetArray=fn.get("KnownTags"), ItemToFind=tag))
    find = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key=tag)
    fn.set("Old", fn.f(M + "SelectInt", A=out(find, "Value"), B=base, bPickA=out(find, "ReturnValue")), local=True)
    old = fn.lget("Old")
    cur = fn.f(M + "Percent_IntInt", A=fn.f(M + "Divide_IntInt", A=old, B=mult), B=radix)
    now = fn.f(M + "Add_IntInt", A=old, B=fn.f(M + "Multiply_IntInt", A=fn.f(M + "Subtract_IntInt", A=value, B=cur), B=mult))
    fn.set("Old", now, local=True)
    drop2, keep2 = fn.branch(fn.f(M + "EqualEqual_IntInt", A=fn.lget("Old"), B=base))
    fn.cur = drop2
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key=tag)
    fn.finish(fresh=True)
    fn.cur = keep2
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.get("Tags"), Key=tag, Value=fn.lget("Old"))
    fn.finish(fresh=True)


def build_step(fn, field):
    """#2348 src/config.js avatarBuildStep: the chosen step (k), else the seeded step of the wire's old build (d 0-2),
    else the middle."""
    k, d = field("bodyBuild"), field("build")
    ge, lt = (lambda a, b: fn.f(M + "GreaterEqual_IntInt", A=a, B=b)), (lambda a, b: fn.f(M + "Less_IntInt", A=a, B=b))  # noqa: E731
    seeded = get_at(fn, fn.get("BuildSeeded"), fn.f(M + "Clamp", Value=d, Min=0, Max=2))
    old = fn.f(M + "SelectInt", A=seeded, B=fn.get("BuildMid"), bPickA=fn.all(ge(d, 0), fn.f(M + "LessEqual_IntInt", A=d, B=2)))
    return fn.f(M + "SelectInt", A=k, B=old, bPickA=fn.all(ge(k, 0), lt(k, fn.f(A + "Array_Length", TargetArray=fn.get("BuildSlim")))))


def is_child(fn):
    """#3489 (config.js isChildLook): below HeightChild cm a figure is a child, unless its player chose Vuxen (from HeightGrown). #3479: years under 18 are a child's at any height."""
    field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    cm = field("height")
    grown = fn.all(fn.f(M + "EqualEqual_IntInt", A=field("tallIndex"), B=ADULT_MARK), fn.f(M + "GreaterEqual_IntInt", A=cm, B=fn.get("HeightGrown")))
    years = field(AGE["key"])
    return fn.any(fn.all(fn.f(M + "GreaterEqual_IntInt", A=years, B=0), fn.f(M + "Less_IntInt", A=years, B=AGE["adult"][0])),
                  fn.all(fn.f(M + "GreaterEqual_IntInt", A=cm, B=0), fn.f(M + "Less_IntInt", A=cm, B=fn.get("HeightChild")), fn.f(M + "Not_PreBool", A=grown)))


def set_kind(bp, first, young):
    """#3489 SetKind(Kind, Value): the choice Barn (0) or Vuxen (1), or (Kind false) a height within the figure's kind
    (avatar-looks.mjs setKind). A session portrait (s9) keeps its tag: its grown-up is never shorter than HeightChild."""
    fn = Fn(bp, "SetKind", [("Kind", BOOL), ("Value", INT)])
    kind, value = fn.params["Kind"], fn.params["Value"]
    for name in ("Cm", "Now"):
        fn.local(name, INT)
    for name in ("Child", "Portrait", "Young"):
        fn.local(name, BOOL)
    pick = lambda c, a, b: fn.f(M + "SelectInt", A=a, B=b, bPickA=c)  # noqa: E731
    ge, lt = (lambda a, b: fn.f(M + "GreaterEqual_IntInt", A=a, B=b)), (lambda a, b: fn.f(M + "Less_IntInt", A=a, B=b))  # noqa: E731
    no = lambda a: fn.f(M + "Not_PreBool", A=a)  # noqa: E731
    child, cm = fn.lget("Child"), fn.lget("Cm")
    fn.set("Child", is_child(fn), local=True)
    fn.set("Cm", fn.f(mine("LookField"), pin="Value", Name="height"), local=True)
    fn.set("Portrait", fn.f(M + "EqualEqual_IntInt", A=fn.f(mine("LookField"), pin="Value", Name="tallIndex"), B=9), local=True)
    to_child = fn.f(M + "EqualEqual_IntInt", A=value, B=0)
    fn.set("Young", fn.any(fn.all(kind, to_child), fn.all(no(kind), child)), local=True)
    low = pick(child, fn.get("HeightMin"), pick(fn.lget("Portrait"), fn.get("HeightChild"), fn.get("HeightGrown")))
    high = pick(child, fn.f(M + "Subtract_IntInt", A=fn.get("HeightChild"), B=1), fn.get("HeightMax"))
    stays = fn.any(no(child), fn.all(ge(cm, fn.get("HeightGrown")), no(fn.lget("Portrait"))))
    chosen = pick(to_child, pick(fn.all(ge(cm, 0), lt(cm, fn.get("HeightChild"))), cm, first["child"]), pick(stays, cm, first["adult"]))
    fn.set("Now", pick(kind, chosen, fn.f(M + "Clamp", Value=value, Min=low, Max=high)), local=True)
    other, same = fn.branch(fn.all(kind, fn.f(M + "NotEqual_IntInt", A=value, B=fn.f(M + "SelectInt", A=0, B=1, bPickA=child))))
    fn.cur = other  # #3479: the other kind's age is not kept
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key=AGE["key"])
    join(fn, [fn.cur, same], mine("SetField"), Name="height", Value=fn.lget("Now"))
    fn.cur, _ = fn.branch(no(fn.lget("Portrait")))
    mark, bare = fn.branch(fn.all(no(fn.lget("Young")), ge(fn.lget("Now"), fn.get("HeightGrown")), lt(fn.lget("Now"), fn.get("HeightChild"))))
    fn.cur = mark
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.get("Tags"), Key="s", Value=ADULT_MARK)
    fn.finish(fresh=True)
    fn.cur = bare
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key="s")
    fn.cur, _ = fn.branch(fn.all(kind, to_child, no(child)))
    for name in young:
        fn.exec_call(mine("SetField"), Name=name, Value=0)
    fn.finish(fresh=True)


def choice_value(bp):
    """#2670 ChoiceValue(Choice) -> Value: a menu choice's current value (avatar-looks.mjs choiceValue): the skin tone
    0-9, the top 0-10, the web's facial hair (4 stubble, 5 short beard, 6 goatee), else the field."""
    fn = Fn(bp, "ChoiceValue", [("Choice", STRING)], [("Value", INT)], pure=True)
    key = fn.params["Choice"]
    field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    eq_s = lambda a, b: fn.f(S + "EqualEqual_StrStr", A=a, B=b)  # noqa: E731
    eq = lambda a, b: fn.f(M + "EqualEqual_IntInt", A=a, B=b)  # noqa: E731
    ext = field("skinExt")
    skin = fn.f(M + "SelectInt", A=fn.f(M + "Add_IntInt", A=fn.f(M + "Subtract_IntInt", A=fn.get("SkinOld"), B=1), B=ext),
                B=field("skinDigit"), bPickA=fn.f(M + "Greater_IntInt", A=ext, B=0))
    u_top = field("uTop")
    top = fn.f(M + "SelectInt", A=u_top, B=field("topDigit"), bPickA=fn.f(M + "GreaterEqual_IntInt", A=u_top, B=0))
    cut = field("beardCut")
    beard = fn.f(M + "SelectInt", A=fn.f(M + "Add_IntInt", A=cut, B=3), B=field("facial"), bPickA=fn.f(M + "Greater_IntInt", A=cut, B=0))
    # #2348: an unchosen body build reads as the web's slider shows it (avatarBuildStep): the wire's old build, else the middle
    build = build_step(fn, field)
    cut_value = fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=field("style"), B=10), B=field("haircut"))  # #3482
    kind = fn.f(M + "SelectInt", A=0, B=1, bPickA=is_child(fn))  # #3489
    v = fn.f(M + "SelectInt", A=skin, B=fn.f(M + "SelectInt", A=top, B=fn.f(M + "SelectInt", A=beard, B=fn.f(M + "SelectInt", A=build,
             B=fn.f(M + "SelectInt", A=cut_value, B=fn.f(M + "SelectInt", A=kind, B=fn.f(M + "SelectInt", A=field("beardColour"), B=fn.f(M + "SelectInt", A=age_years(fn), B=field(key), bPickA=eq_s(key, "age")), bPickA=eq_s(key, "beard")), bPickA=eq_s(key, "kind")),
                       bPickA=eq_s(key, "haircut")), bPickA=eq_s(key, "bodyBuild")),
             bPickA=eq_s(key, "facial")), bPickA=eq_s(key, "top")), bPickA=eq_s(key, "skin"))
    ret = fn.result
    fn.wire(ret, {"Value": v})
    link(fn.cur, BP.find_execute_pin(ret))


# #3401: the mirror controls in src/olofname.js fixedLookFields, in the order of avatar-looks.json.
FIXED_CHOICES = ("gender", "age", "skin", "haircut", "style", "hairLength", "grey", "hair", "facial", "beard", "brows", "eyes", "eyeSize", "eyeShape",
                 "face", "headWidth", "headLength", "jaw", "noseSize", "noseWidth", "noseForm", "ears", "browThick", "browY",
                 "lipstick", "eyeMakeup", "blush", "freckles", "marks", "blotch", "skinSeed")


def set_choice(bp):
    """#2670 SetChoice(Code, Choice, Value) -> Result: the code with one menu choice set as the web's customizer sets it
    (avatar-looks.mjs setChoice, checked there against the web's setters and encoder): parse, write the field (the skin
    tone's old digit, the top's digit, facial hair and the beard's cut), then the `u` tag (top beyond the digit's ten,
    extended skin tone) and the `z` tag (no metal without a ring, bracelet or watch; #2348: no outer mode without an outer
    layer). An invalid code returns ""."""
    fn = Fn(bp, "SetChoice", [("Code", STRING), ("Choice", STRING), ("Value", INT)], [("Result", STRING)])
    key, value = fn.params["Choice"], fn.params["Value"]
    fn.local("Top", INT)
    fn.local("Tone", INT)
    parsed = fn.exec_call(mine("ParseLook"), Code=fn.params["Code"])
    good, bad = fn.branch(out(parsed, "Valid"))
    fn.cur = bad
    fn.finish(Result="")
    fn.cur = good
    # #3489: Barn, Vuxen and the height go together
    kind, other = fn.branch(fn.any(*(fn.f(S + "EqualEqual_StrStr", A=key, B=k) for k in ("kind", "height"))))
    fn.cur = kind
    fn.exec_call(mine("SetKind"), Kind=fn.f(S + "EqualEqual_StrStr", A=key, B="kind"), Value=value)
    made = fn.exec_call(mine("EncodeLook"))
    fn.set("LookCode", out(made, "Code"))
    fn.set("Face", fn.f(mine("LookField"), pin="Value", Name="face"))
    fn.finish(fresh=True, Result=fn.get("LookCode"))
    fn.cur = other
    fn.set("Top", fn.f(mine("ChoiceValue"), pin="Value", Choice="top"), local=True)
    fn.set("Tone", fn.f(mine("LookField"), pin="Value", Name="skinExt"), local=True)
    eq_s = lambda a, b: fn.f(S + "EqualEqual_StrStr", A=a, B=b)  # noqa: E731
    eq = lambda a, b: fn.f(M + "EqualEqual_IntInt", A=a, B=b)  # noqa: E731

    def clamp(arr):
        last = fn.f(M + "Subtract_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get(arr)), B=1)
        return get_at(fn, fn.get(arr), fn.f(M + "Clamp", Value=value, Min=0, Max=last))
    is_skin, is_top, is_facial = eq_s(key, "skin"), eq_s(key, "top"), eq_s(key, "facial")
    is_cut = eq_s(key, "haircut")  # #3482: the value is 10 x the style digit + the place in the digit's list
    cut_style, cut_place = fn.f(M + "Divide_IntInt", A=value, B=10), fn.f(M + "Percent_IntInt", A=value, B=10)
    name = fn.f(M + "SelectString", A="skinDigit", B=fn.f(M + "SelectString", A="topDigit",
                B=fn.f(M + "SelectString", A="style", B=fn.f(M + "SelectString", A="beardColour", B=key, bPickA=eq_s(key, "beard")), bPickA=is_cut),
                bPickA=is_top), bPickA=is_skin)
    is_age, (low, high) = eq_s(key, "age"), age_limits(fn, is_child(fn))  # #3479: years, within the kind's limits
    years = fn.f(M + "Clamp", Value=value, Min=low, Max=high)
    v = fn.f(M + "SelectInt", A=clamp("SkinNear"), B=fn.f(M + "SelectInt", A=clamp("TopDigits"), B=fn.f(M + "SelectInt",
             A=clamp("BeardFacial"), B=fn.f(M + "SelectInt", A=cut_style, B=fn.f(M + "SelectInt", A=years_step(fn, years), B=value, bPickA=is_age), bPickA=is_cut), bPickA=is_facial), bPickA=is_top), bPickA=is_skin)
    # Generic figures still accept every field. The named menu filters these choices before editing.
    face_change = fn.all(fn.any(*(eq_s(key, field) for field in FIXED_CHOICES)),
                         fn.f(M + "NotEqual_IntInt", A=fn.f(mine("ChoiceValue"), pin="Value", Choice=key), B=value),
                         fn.f(M + "NotEqual_IntInt", A=fn.f(mine("LookField"), pin="Value", Name="tallIndex"), B=ADULT_MARK))  # (#3489: the mark stays)
    clear, keep = fn.branch(face_change)
    fn.cur = clear
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key="s")
    join(fn, [fn.cur, keep], mine("SetField"), Name=name, Value=v)
    # #2348: the skin seed is written only with a skin variation (config.js skinVarCode)
    look = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    fn.exec_call(mine("SetField"), Name=AGE["key"], Value=fn.f(M + "SelectInt", A=years, B=look(AGE["key"]), bPickA=is_age))
    plain = fn.all(eq(look("freckles"), 0), eq(look("marks"), 0), eq(look("blotch"), 0))
    fn.exec_call(mine("SetField"), Name="skinSeed", Value=fn.f(M + "SelectInt", A=0, B=look("skinSeed"), bPickA=plain))
    # #2348: the outer layer's mode only with an outer layer (config.js encodeAvatarLook)
    fn.exec_call(mine("SetField"), Name="outerMode", Value=fn.f(M + "SelectInt", A=0, B=look("outerMode"), bPickA=eq(look("outer"), 0)))
    # #3470: choosing one of the digits' own styles drops the web's hairstyle above it
    fn.exec_call(mine("SetField"), Name="haircut", Value=fn.f(M + "SelectInt", A=cut_place,
                 B=fn.f(M + "SelectInt", A=0, B=look("haircut"), bPickA=eq_s(key, "style")), bPickA=is_cut))
    beard, no_beard = fn.branch(is_facial)
    fn.cur = beard
    fn.exec_call(mine("SetField"), Name="beardCut", Value=clamp("BeardCuts"))
    top = fn.f(M + "SelectInt", A=value, B=fn.lget("Top"), bPickA=is_top)
    meet = fn.place(fn.g.add_set_local_variable_node("Top"))  # both paths meet here
    fn.wire(meet, {"Top": top})
    link(fn.cur, BP.find_execute_pin(meet))
    link(no_beard, BP.find_execute_pin(meet))
    fn.cur = BP.find_then_pin(meet)
    # #3470: a beard's own colour only with a beard, a moustache or stubble (config.js encodeAvatarLook)
    smooth_face = fn.all(eq(look("facial"), 0), fn.f(M + "NotEqual_IntInt", A=look("beardCut"), B=1))
    fn.exec_call(mine("SetField"), Name="beardColour", Value=fn.f(M + "SelectInt", A=0, B=look("beardColour"), bPickA=smooth_face))
    tone = fn.f(M + "SelectInt", A=fn.f(M + "Max", A=0, B=fn.f(M + "Add_IntInt", A=fn.f(M + "Subtract_IntInt", A=value, B=fn.get("SkinOld")), B=1)),
                B=fn.lget("Tone"), bPickA=is_skin)
    fn.set("Tone", tone, local=True)
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key="u")
    has_u, no_u = fn.branch(fn.any(fn.f(M + "Greater_IntInt", A=fn.lget("Tone"), B=0),
                                   fn.f(M + "GreaterEqual_IntInt", A=fn.lget("Top"), B=fn.get("TopsSeeded"))))
    fn.cur = has_u
    fn.exec_call(MAP + "Map_Add", TargetMap=fn.get("Tags"), Key="u",
                 Value=fn.f(M + "Add_IntInt", A=fn.lget("Top"), B=fn.f(M + "Multiply_IntInt", A=fn.get("UPack"), B=fn.lget("Tone"))))
    field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    bare = fn.all(eq(field("ring"), 0), eq(field("bracelet"), 0), eq(field("watch"), 0))
    branch = fn.place(fn.g.add_branch_node())
    fn.wire(branch, {"Condition": bare})
    link(fn.cur, BP.find_execute_pin(branch))
    link(no_u, BP.find_execute_pin(branch))
    fn.cur = out(branch, "then")
    fn.exec_call(MAP + "Map_Remove", TargetMap=fn.get("Tags"), Key="z")
    encode = join(fn, [fn.cur, out(branch, "else")], mine("EncodeLook"))
    fn.set("LookCode", out(encode, "Code"))
    fn.set("Face", fn.f(mine("LookField"), pin="Value", Name="face"))
    fn.finish(fresh=True, Result=fn.get("LookCode"))


def build_component(data, parts, life, social):
    person_look.ready()  # #3530
    bp = blueprint(COMPONENT, u.ActorComponent)
    remove_functions(bp, FUNCTIONS)
    variables(bp, {**VARS, **figure_vars(), **avatar_life.life_vars(), **avatar_social.social_vars(),
                   **avatar_idle.idle_vars(), **avatar_sleep.sleep_vars(), **person_look.member_types(SimpleNamespace(**globals()))})
    for name in {**avatar_life.life_vars(), **avatar_social.social_vars(), **avatar_idle.idle_vars(), **avatar_sleep.sleep_vars()}:  # #2671/#2672: set per figure (mirror, own body, peers, tests)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    for name in ("Pump", "GymAlpha", "GymHandL", "GymHandR", "GymPoleL", "GymPoleR"):  # #3011: set per figure (mirror, peers, tests)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    BP.compile_blueprint(bp)
    ndigits = len(data["digits"])
    look_field(bp, ndigits)
    BP.compile_blueprint(bp)
    encode_look(bp)  # #3479: writes the chosen years, which it reads through LookField
    BP.compile_blueprint(bp)
    face_step(bp)
    parse_look(bp, ndigits)
    set_field(bp, ndigits)  # #2670: the menu's choices
    choice_value(bp)
    BP.compile_blueprint(bp)
    set_kind(bp, data["height"]["first"], data["height"]["young"])  # #3489
    BP.compile_blueprint(bp)
    set_choice(bp)
    BP.compile_blueprint(bp)
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    # each compiled before the next, which calls it
    for step in (look_values, ensure_figure, wear_portrait, next_piece, spare_pieces, choose_pieces, colour_look, lambda b: scale_look(b, avatar_cls), shape_look):
        step(bp)
        BP.compile_blueprint(bp)
    person_look.install(bp, SimpleNamespace(**globals()), parts, data)  # #3530: PersonPick, PersonDress, PersonWear, PersonFace
    apply_look(bp, avatar_cls)
    BP.compile_blueprint(bp)
    avatar_life.build_life_functions(bp, life, {
        "Fn": Fn, "out": out, "inp": inp, "link": link, "cast": cast,
        "other_get": other_get, "other_set": other_set, "get_at": get_at, "mine": mine,
        "AVATAR_CLASS": AVATAR_CLASS, "COMPONENT_CLASS": COMPONENT_CLASS,
        "BOOL": BOOL, "INT": INT, "REAL": REAL, "STRING": STRING, "VECTOR": VECTOR,
    }, social)
    BP.compile_blueprint(bp)
    # A name may be entered after spawn. Refresh a seeded appearance once per name change,
    # leaving menu previews alone. Read only the controller's session cache on the own mirror.
    fn = Fn(bp, "TickFigure", [("Delta", REAL)])
    fn.exec_call(mine("StepLife"), Delta=fn.params["Delta"])
    fn.exec_call(mine("PersonFace"), Delta=fn.params["Delta"])  # #3530
    fn.cur, _ = fn.branch(fn.get("IsSelfMirror"))
    owner = "/Game/Lunden/Save/BPC_LundenSave.BPC_LundenSave_C"
    pc = fn.f("GameplayStatics:GetPlayerController", PlayerIndex=0)
    fn.cur, _ = fn.branch(fn.f("KismetSystemLibrary:IsValid", Object=pc))
    cache = cast(fn, fn.f("Actor:GetComponentByClass", self_=pc, ComponentClass=owner), u.load_class(None, owner))
    current = other_get(fn, cache, "SessionLook", owner)
    seed = other_get(fn, cache, "SessionSeed", owner)
    renamed = fn.f(S + "NotEqual_StrStr", A=seed, B=fn.get("LastLookSeed"))
    fn.cur, _ = fn.branch(fn.any(renamed, fn.f(S + "Contains", SearchIn=current, Substring="s9")))
    fn.set("LastLookSeed", seed)
    fn.cur, _ = fn.branch(fn.f(S + "NotEqual_StrStr", A=current, B=fn.get("LookCode")))
    fn.exec_call(mine("ApplyLook"), Code=current)
    fn.finish()
    BP.compile_blueprint(bp)
    events_graph(bp, [("ReceiveTick", mine("TickFigure"), "DeltaSeconds")])
    compiled(bp, list(FUNCTIONS) + ["EventGraph"])
    default = u.get_default_object(bp.generated_class())
    tick = default.get_editor_property("primary_component_tick")
    # bCanEverTick is not exposed to Python; the Kismet compiler sets it on the CDO because ReceiveTick is implemented
    tick.set_editor_property("start_with_tick_enabled", True)
    default.set_editor_property("primary_component_tick", tick)
    for name, v in {**data_defaults(data), **figure_defaults(data, parts),
                    **avatar_life.life_defaults(life, parts, srgb_linear), **avatar_social.social_defaults(),
                    **avatar_idle.idle_defaults(), **avatar_sleep.sleep_defaults(), **person_look.defaults(parts)}.items():
        default.set_editor_property(name, v)
    return bp


# The figure: the web's own pieces (avatar-parts.json) --------------------------------------------------------------

MATS = u.MaterialEditingLibrary
REGION_PARAMS = ("Skin", "Top", "Pants", "Hair", "Shoes", "Lips", "Iris", "Beard", "Brow", "Leather")
# UV0 = (region, shade), UV1 = (red, green), UV2 = (blue, -) of a fixed colour; regions as src/avatar.js REGION
SHADER = """int r = (int)round(UV.x);
float3 c = r == 0 ? Skin : r == 1 ? Top : r == 2 ? Pants : r == 3 ? Hair : r == 5 ? Shoes : r == 6 ? Lips
  : r == 7 ? Iris : r == 8 ? Beard : r == 9 ? Brow : r == 10 ? Leather : float3(Fixed.xy, FixedB.x);
return r == 4 ? float3(Fixed.xy, FixedB.x) : c * UV.y;"""


def srgb_linear(hex_colour):
    """#rrggbb (sRGB) as linear RGB, as three.js's Color(hex) does with colour management."""
    out = []
    for i in (1, 3, 5):
        c = int(hex_colour[i:i + 2], 16) / 255
        out.append(c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return u.LinearColor(out[0], out[1], out[2], 1.0)


def build_material(life, social):
    avatar_life.build_puff_material(life)
    avatar_life.build_lens_material(LENS_MATERIAL)
    return avatar_life.build_look_material(MATERIAL, REGION_PARAMS, life, social["kiss"])


def import_glb(src, skeleton):
    """One piece GLB as a SkeletalMesh in Pieces/ (onto `skeleton`, or making a new one); returns the import's paths."""
    pipe = u.InterchangeGenericAssetsPipeline()
    if skeleton:
        pipe.get_editor_property("common_skeletal_meshes_and_animations_properties").set_editor_property("skeleton", skeleton)
    meshes = pipe.get_editor_property("mesh_pipeline")
    meshes.set_editor_property("create_physics_asset", False)
    # no welding: parts meet at shared points (a trouser leg's inner seam and the other leg's) that follow other bones
    meshes.set_editor_property("threshold_position", 0.0)
    pipe.get_editor_property("animation_pipeline").set_editor_property("import_animations", False)
    pipe.get_editor_property("material_pipeline").set_editor_property("import_materials", False)
    common = pipe.get_editor_property("common_meshes_properties")
    common.set_editor_property("force_all_mesh_as_type", u.InterchangeForceMeshType.IFMT_SKELETAL_MESH)
    common.set_editor_property("recompute_normals", False)
    common.set_editor_property("use_full_precision_u_vs", True)
    stack = u.InterchangePipelineStackOverride()
    stack.add_pipeline(pipe)
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = PIECES
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.options = stack
    TOOLS.import_asset_tasks([task])
    return [str(p) for p in task.imported_object_paths]


def dress(mesh, material):
    """The piece's own material, and the clear lenses' section (#2348, glTF material M_LundenLookLens) its own. A list: a
    slot taken from the engine's array is a copy, and writing to it changed nothing (#3466)."""
    slots = list(mesh.get_editor_property("materials"))
    want = [ASSETS.load_asset(LENS_MATERIAL) if "Lens" in str(s.get_editor_property("material_slot_name")) + str(
        s.get_editor_property("imported_material_slot_name")) else material for s in slots]
    if [s.get_editor_property("material_interface") for s in slots] == want:
        return
    for slot, wanted in zip(slots, want):
        slot.set_editor_property("material_interface", wanted)
    mesh.set_editor_property("materials", slots)


def extend_small_bounds(mesh):
    """#3466/#3277: thin pieces (such as eyebrows, 0.7 cm tall) have a culling box too small for PIECE_BOUNDS to reach
    the head of a lying figure; pad their local half-extent to at least 12 cm so x16 covers the whole bed pose.
    Setting the property recalculates the extended bounds (SkeletalMesh PostEditChangeProperty)."""
    ext = mesh.get_imported_bounds().box_extent
    pad = u.Vector(max(0.0, 12.0 - ext.x), max(0.0, 12.0 - ext.y), max(0.0, 12.0 - ext.z))
    cur = mesh.get_editor_property("positive_bounds_extension")
    if pad.x > cur.x + 0.01 or pad.y > cur.y + 0.01 or pad.z > cur.z + 0.01:
        want = u.Vector(max(pad.x, cur.x), max(pad.y, cur.y), max(pad.z, cur.z))
        mesh.set_editor_property("positive_bounds_extension", want)
        mesh.set_editor_property("negative_bounds_extension", want)


def import_pieces(parts, mat):
    """Every piece GLB on the looks' skeleton (made from the core piece, so nothing the game loads reaches the editor-only
    web rig in Rig/Web/); a piece whose GLB hash is unchanged is kept."""
    order = sorted(parts["pieces"], key=lambda p: p["name"] != parts["core"])
    if not ASSETS.does_asset_exist(LOOK_SKELETON) and ASSETS.does_directory_exist(PIECES):
        ASSETS.delete_directory(PIECES)  # pieces on another skeleton: import them all again
    made = []
    hair_mat = avatar_hair.install(GLB_DIR, parts)  # #3482
    for piece in order:
        dst = PIECES + "/" + piece["name"]
        made.append(dst)
        if ASSETS.does_asset_exist(dst) and ASSETS.get_metadata_tag(ASSETS.load_asset(dst), GLB_TAG) == piece["sha256"] \
                and ASSETS.does_asset_exist(LOOK_SKELETON):
            if "hair" in piece:
                mesh = ASSETS.load_asset(dst)
                dress(mesh, hair_mat)
                extend_small_bounds(mesh)
            continue
        src = GLB_DIR / (piece["name"] + ".glb")
        if not src.exists() or hashlib.sha256(src.read_bytes()).hexdigest() != piece["sha256"]:
            raise RuntimeError(f"{src} is missing or stale: run node tools/unreal-engine/avatar-parts.mjs --out {GLB_DIR}")
        if piece["name"] == parts["core"] and not ASSETS.does_asset_exist(LOOK_SKELETON):
            paths = import_glb(src, None)
            skels = [str(d.package_name) for d in REG.get_assets_by_path(PIECES, recursive=True)
                     if str(d.asset_class_path.asset_name) == "Skeleton"]
            if len(skels) != 1 or not ASSETS.rename_asset(skels[0], LOOK_SKELETON):
                raise RuntimeError(f"The core piece made no single skeleton: {skels} ({paths})")
        else:
            paths = import_glb(src, ASSETS.load_asset(LOOK_SKELETON))
        mesh = ASSETS.load_asset(dst)
        if not mesh or mesh.skeleton.get_path_name() != ASSETS.load_asset(LOOK_SKELETON).get_path_name():
            raise RuntimeError(f"{piece['name']} did not import onto {LOOK_SKELETON}: {paths}")
        dress(mesh, hair_mat if "hair" in piece else mat)
        if "hair" in piece:
            extend_small_bounds(mesh)
        ASSETS.set_metadata_tag(mesh, GLB_TAG, piece["sha256"])
    wanted = set(made) | {avatar_portrait.MESH, avatar_portrait.HEAD}
    for path in [str(d.package_name) for d in REG.get_assets_by_path(PIECES, recursive=True)]:
        if path not in wanted:
            ASSETS.delete_asset(path)
    return made


def build_ik_rig(core):
    """IK_LundenLook: #2290's IK_LundenWeb (its chains, read only) on the looks' skeleton."""
    # An existing rig keeps its identity: delete_asset leaves its package behind here, and the copy then fails (#3466).
    rig = ASSETS.load_asset(IK_LOOK) if ASSETS.does_asset_exist(IK_LOOK) else ASSETS.duplicate_asset(IK_WEB, IK_LOOK)
    ctl = u.IKRigController.get_controller(rig)

    def chains(c):
        return [(str(x.get_editor_property("chain_name")), str(x.get_editor_property("start_bone").get_editor_property("bone_name")),
                 str(x.get_editor_property("end_bone").get_editor_property("bone_name"))) for x in c.get_retarget_chains()]
    if chains(ctl) != chains(u.IKRigController.get_controller(ASSETS.load_asset(IK_WEB))):
        raise RuntimeError(f"{IK_LOOK}: its chains differ from {IK_WEB}'s; delete the package in a fresh editor and build again")
    if not ctl.set_skeletal_mesh(core):
        raise RuntimeError("IK_LundenLook: could not use the core piece")
    return rig


def build_retargeter(core):
    """The Mannequin's motion (BP_LundenAvatar's Body) onto the web rig, at run time (#2290's rigs, read only)."""
    if ASSETS.does_asset_exist(RTG):
        rtg = ASSETS.load_asset(RTG)
    else:
        folder, name = RTG.rsplit("/", 1)
        rtg = TOOLS.create_asset(name, folder, u.IKRetargeter, u.IKRetargetFactory())
    ctl = u.IKRetargeterController.get_controller(rtg)
    src, dst = ASSETS.load_asset(IK_MANNY), ASSETS.load_asset(IK_LOOK)
    ctl.set_ik_rig(u.RetargetSourceOrTarget.SOURCE, src)
    ctl.set_ik_rig(u.RetargetSourceOrTarget.TARGET, dst)
    ctl.set_preview_mesh(u.RetargetSourceOrTarget.SOURCE, ASSETS.load_asset(MANNY_MESH))
    ctl.set_preview_mesh(u.RetargetSourceOrTarget.TARGET, core)
    ctl.remove_all_ops()
    ctl.add_default_ops()
    # #2367: no Root Motion op. The web rig's root bone is hips itself (no separate root bone above it), so the op put hips on
    # the ground under the pelvis after Pelvis Motion and the FK chains had placed it: the pieces rigid on hips (the
    # briefs, the fly) sank into the floor and the trousers' waist stretched down to them.
    root_motion = ctl.get_index_of_op_by_name("Root Motion")
    if root_motion < 0 or not ctl.remove_retarget_op(root_motion) or ctl.get_index_of_op_by_name("Root Motion") >= 0:
        raise RuntimeError(f"{RTG}: could not remove the default Root Motion op")
    ctl.assign_ik_rig_to_all_ops(u.RetargetSourceOrTarget.SOURCE, src)
    ctl.assign_ik_rig_to_all_ops(u.RetargetSourceOrTarget.TARGET, dst)
    ctl.auto_map_chains(u.AutoMapChainType.CLEAR, True)
    web_chains = [str(c.get_editor_property("chain_name")) for c in u.IKRigController.get_controller(dst).get_retarget_chains()]
    for chain_name in web_chains:
        ctl.set_source_chain(chain_name, chain_name)
    # The web rig's arms hang down, the Mannequin stands in an A pose: align the web rig to the Mannequin's pose.
    ctl.auto_align_all_bones(u.RetargetSourceOrTarget.TARGET, u.RetargetAutoAlignMethod.CHAIN_TO_CHAIN)
    report["retarget"] = web_chains
    return rtg


def anim_node(ed, name, x, y, **props):
    node = ed.create_node_from_name(name, u.Vector2D(x, y), [])
    if not node:
        raise RuntimeError("No anim node " + name)
    if props:
        data = node.get_editor_property("node")
        for key, v in props.items():
            data.set_editor_property(key, v)
        node.set_editor_property("node", data)
    return node


def build_anim(rtg, core, reuse=False):
    """ABP_LundenLook: the web rig follows its attached parent (Body) through RTG; torso breathes, head scales & turns.
    With `reuse` (#3011 --pump-only) the existing asset keeps its identity and gets its graphs anew: the figures' loaded
    component references it, so it cannot be deleted then."""
    if reuse and ASSETS.does_asset_exist(ABP):
        abp = ASSETS.load_asset(ABP)
        if BP.find_graph(abp, "PullHead"):
            BP.remove_function_graph(abp, "PullHead")
        ed = GRAPH.get_graph_editor_by_name(abp, "AnimGraph")
        ed.remove_nodes([n for n in ed.list_all_nodes() if n.get_class().get_name() != "AnimGraphNode_Root"])
        events = GRAPH.get_graph_editor_by_name(abp, "EventGraph")
        events.remove_nodes([n for n in events.list_all_nodes()])
        BP.compile_blueprint(abp)
    else:
        if ASSETS.does_asset_exist(ABP):
            ASSETS.delete_asset(ABP)
        factory = u.AnimBlueprintFactory()
        factory.set_editor_property("target_skeleton", ASSETS.load_asset(LOOK_SKELETON))
        factory.set_editor_property("parent_class", u.AnimInstance)
        factory.set_editor_property("preview_skeletal_mesh", core)
        folder, name = ABP.rsplit("/", 1)
        abp = TOOLS.create_asset(name, folder, u.AnimBlueprint, factory)
    rot_type = BP.get_struct_type(u.Rotator.static_struct())
    variables(abp, {"StandAlpha": REAL, "HugOffset": VECTOR, "WaveAlpha": REAL, "WaveRotation": rot_type,
                    "HeadScale": VECTOR, "HeadRot": rot_type, "TorsoRot": rot_type,
                    "HandRTarget": VECTOR, "HandRPole": VECTOR, "HandRAlpha": REAL,  # #2672: the wave's right hand
                    "HandLTarget": VECTOR, "HandLPole": VECTOR, "HandLAlpha": REAL,  # and the hug's two
                    "ArmScale": VECTOR, "ElbowScale": VECTOR})  # #3011: the arm pump (anim_pull_head)
    BP.compile_blueprint(abp)
    d = u.get_default_object(abp.generated_class())
    d.set_editor_property("HeadScale", u.Vector(1, 1, 1))
    d.set_editor_property("ArmScale", u.Vector(1, 1, 1))
    d.set_editor_property("ElbowScale", u.Vector(1, 1, 1))
    d.set_editor_property("HeadRot", u.Rotator(0, 0, 0))
    d.set_editor_property("TorsoRot", u.Rotator(0, 0, 0))
    ed = GRAPH.get_graph_editor_by_name(abp, "AnimGraph")
    root = [n for n in ed.list_all_nodes() if n.get_class().get_name() == "AnimGraphNode_Root"][0]
    names = [str(n) for n in ed.list_available_nodes([])]
    found = [n for n in names if n.replace(" ", "").lower().endswith("retargetposefrommesh")]
    if not found:
        raise RuntimeError("No Retarget Pose From Mesh node: " + str([n for n in names if "etarget" in n][:20]))
    follow = anim_node(ed, found[0], -1200, 0, retarget_from=u.RetargetSourceMode.PARENT_SKELETAL_MESH_COMPONENT,
                       ik_retargeter_asset=rtg)
    to_cs = ed.create_node_from_name("Animation|ConvertSpaces|LocalToComponent", u.Vector2D(-900, 0), [])
    link(out(follow, "Pose"), inp(to_cs, "LocalPose"))

    def orient(previous, bone, x, weight, rotation=None):
        ref = u.BoneReference()
        ref.set_editor_property("bone_name", bone)
        node = anim_node(ed, "Animation|SkeletalControls|Transform(Modify)Bone", x, 0, bone_to_modify=ref,
                         rotation_mode=u.BoneModificationMode.BMM_REPLACE, rotation_space=u.BoneControlSpace.BCS_COMPONENT_SPACE,
                         translation_mode=u.BoneModificationMode.BMM_IGNORE, scale_mode=u.BoneModificationMode.BMM_IGNORE)
        link(previous, inp(node, "ComponentPose"))
        link(out(ed.add_get_member_variable_node(weight, ""), weight), inp(node, "Alpha"))
        if rotation:
            link(out(ed.add_get_member_variable_node(rotation, ""), rotation), inp(node, "Rotation"))
        return out(node, "Pose")

    # #2999: remove the mannequin's twisted stance and the head's counterturn
    # before adding breath, gaze and gestures. Keep the weight shift and leg IK.
    straight = orient(out(to_cs, "ComponentPose"), "torso", -800, "StandAlpha")
    forward = orient(straight, "head", -700, "StandAlpha")
    tref = u.BoneReference()
    tref.set_editor_property("bone_name", "torso")
    torso = anim_node(ed, "Animation|SkeletalControls|Transform(Modify)Bone", -600, 0, bone_to_modify=tref,
                      rotation_mode=u.BoneModificationMode.BMM_ADDITIVE, rotation_space=u.BoneControlSpace.BCS_BONE_SPACE,
                      translation_mode=u.BoneModificationMode.BMM_ADDITIVE, translation_space=u.BoneControlSpace.BCS_COMPONENT_SPACE,
                      scale_mode=u.BoneModificationMode.BMM_IGNORE)
    link(out(ed.add_get_member_variable_node("HugOffset", ""), "HugOffset"), inp(torso, "Translation"))
    link(forward, inp(torso, "ComponentPose"))
    tget = ed.add_get_member_variable_node("TorsoRot", "")
    link(out(tget, "TorsoRot"), inp(torso, "Rotation"))
    ref = u.BoneReference()
    ref.set_editor_property("bone_name", "head")
    head = anim_node(ed, "Animation|SkeletalControls|Transform(Modify)Bone", -300, 0, bone_to_modify=ref,
                     scale_mode=u.BoneModificationMode.BMM_REPLACE, scale_space=u.BoneControlSpace.BCS_BONE_SPACE,
                     rotation_mode=u.BoneModificationMode.BMM_ADDITIVE, rotation_space=u.BoneControlSpace.BCS_BONE_SPACE,
                     translation_mode=u.BoneModificationMode.BMM_IGNORE)
    link(out(torso, "Pose"), inp(head, "ComponentPose"))
    getter = ed.add_get_member_variable_node("HeadScale", "")
    link(out(getter, "HeadScale"), inp(head, "Scale"))
    hget = ed.add_get_member_variable_node("HeadRot", "")
    link(out(hget, "HeadRot"), inp(head, "Rotation"))
    # #2672: the hands to the wave's / hug's targets (src/olof.js ik: shoulder, elbow, hand towards the pole), with alpha
    last = head
    for i, side in enumerate("RL"):
        hand = u.BoneReference()
        hand.set_editor_property("bone_name", "hand" + side)
        arm = anim_node(ed, "Animation|SkeletalControls|TwoBoneIK", -150 + 150 * i, 0, ik_bone=hand,
                        effector_location_space=u.BoneControlSpace.BCS_COMPONENT_SPACE,
                        joint_target_location_space=u.BoneControlSpace.BCS_COMPONENT_SPACE, allow_stretching=False)
        link(out(last, "Pose"), inp(arm, "ComponentPose"))
        for var, pin in ((f"Hand{side}Target", "EffectorLocation"), (f"Hand{side}Pole", "JointTargetLocation"), (f"Hand{side}Alpha", "Alpha")):
            link(out(ed.add_get_member_variable_node(var, ""), var), inp(arm, pin))
        last = arm
    pose = orient(out(last, "Pose"), "handR", 75, "WaveAlpha", "WaveRotation")
    # #3011: the arm pump (src/avatar.js armPump, src/gympump.js armPumpShape): the upper arm (shoulder bone, which runs
    # straight down its local -Z to the elbow) widens in its local X and Y, and the elbow takes the inverse, so the
    # forearm and the hand keep their size and place. See anim_pull_head for the amount.
    for i, side in enumerate("RL"):
        for j, (bone, var) in enumerate((("shoulder", "ArmScale"), ("elbow", "ElbowScale"))):
            ref = u.BoneReference()
            ref.set_editor_property("bone_name", bone + side)
            node = anim_node(ed, "Animation|SkeletalControls|Transform(Modify)Bone", 150 + 150 * (2 * i + j), 0, bone_to_modify=ref,
                             scale_mode=u.BoneModificationMode.BMM_REPLACE, scale_space=u.BoneControlSpace.BCS_BONE_SPACE,
                             rotation_mode=u.BoneModificationMode.BMM_IGNORE, translation_mode=u.BoneModificationMode.BMM_IGNORE)
            link(pose, inp(node, "ComponentPose"))
            link(out(ed.add_get_member_variable_node(var, ""), var), inp(node, "Scale"))
            pose = out(node, "Pose")
    to_ls = ed.create_node_from_name("Animation|ConvertSpaces|ComponentToLocal", u.Vector2D(800, 0), [])
    link(pose, inp(to_ls, "ComponentPose"))
    link(out(to_ls, "Pose"), inp(root, "Result"))
    BP.compile_blueprint(abp)
    broken = [n.get_name() for n in ed.list_nodes_with_errors()]
    if broken:
        raise RuntimeError("ABP_LundenLook failed to compile: " + str(broken))
    return abp


def cast(fn, obj, cls):
    """An impure cast of `obj` to `cls` (a class object) on the exec chain; returns its typed output pin."""
    node = fn.place(fn.g.create_node_from_name("Utilities|Casting|CastToActor", u.Vector2D(0, 0), []))
    if not fn.g.retarget_node_class(node, u.Actor.static_class(), cls):
        raise RuntimeError("Could not make a cast to " + cls.get_name())
    link(obj, inp(node, "Object"))
    fn.then(node)
    return [p for p in BP.list_output_pins(node) if str(p.get_pin_name()).startswith("As")][0]


def other_get(fn, obj, name, cls_path):
    node = fn.place(fn.g.add_get_member_variable_node(name, cls_path))
    link(obj, inp(node, "self"))
    return out(node, name)


def other_set(fn, obj, name, cls_path, src):
    node = fn.place(fn.g.add_set_member_variable_node(name, cls_path))
    link(obj, inp(node, "self"))
    fn.wire(node, {name: src})
    return fn.then(node)


def get_at(fn, array, index):
    return fn.f(A + "Array_Get", pin="Item", TargetArray=array, Index=index)


def mine(name):
    return COMPONENT_CLASS + ":" + name


def look_values(bp):
    """LookValues() -> Slots: per choice of the rules (avatar-parts.json axes + shown) the slot of its value, the value
    as the web's figure reads it (an unknown value is 0; the beard's cut needs a fitting facial hair, beardCutOf)."""
    fn = Fn(bp, "LookValues", [], [("Slots", INTS)])
    fn.local("Out", INTS)
    loop = fn.macro("ForEachLoop", Array=fn.get("AxisFields"))
    fn.cur = out(loop, "LoopBody")
    i = out(loop, "Array Index")
    v = fn.f(mine("LookField"), pin="Value", Name=out(loop, "Array Element"))
    ok = fn.all(fn.f(M + "GreaterEqual_IntInt", A=v, B=0), fn.f(M + "LessEqual_IntInt", A=v, B=get_at(fn, fn.get("AxisMax"), i)))
    value = fn.f(M + "SelectInt", A=v, B=0, bPickA=ok)
    fn.exec_call(A + "Array_Add", TargetArray=fn.lget("Out"), NewItem=fn.f(M + "Add_IntInt", A=value, B=get_at(fn, fn.get("AxisOffset"), i)))
    fn.cur = out(loop, "Completed")
    cut, facial = fn.f(mine("LookField"), pin="Value", Name="beardCut"), fn.f(mine("LookField"), pin="Value", Name="facial")
    eq = lambda a, b: fn.f(M + "EqualEqual_IntInt", A=a, B=b)  # noqa: E731
    one = fn.all(eq(cut, 1), eq(facial, 0))
    two = fn.all(fn.any(eq(cut, 2), eq(cut, 3)), fn.any(eq(facial, 1), eq(facial, 3)))
    norm = fn.f(M + "SelectInt", A=cut, B=0, bPickA=fn.any(one, two))
    axis = fn.get("BeardCutAxis")
    fn.exec_call(A + "Array_Set", TargetArray=fn.lget("Out"), Index=axis,
                 Item=fn.f(M + "Add_IntInt", A=norm, B=get_at(fn, fn.get("AxisOffset"), axis)), bSizeToFit=False)
    # #3482: the fixed portrait's own mesh has its hair: the haircut slot's last value, which no grown piece has
    marker = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key="s")
    cut_axis = fn.get("HaircutAxis")
    own_hair = fn.f(M + "Add_IntInt", A=fn.get("FixedHaircut"), B=get_at(fn, fn.get("AxisOffset"), cut_axis))
    haircut = fn.f(mine("LookField"), pin="Value", Name="haircut")
    known = fn.all(fn.f(M + "GreaterEqual_IntInt", A=haircut, B=0), fn.f(M + "Less_IntInt", A=haircut, B=fn.get("FixedHaircut")))
    grown = fn.f(M + "Add_IntInt", A=fn.f(M + "SelectInt", A=haircut, B=0, bPickA=known), B=get_at(fn, fn.get("AxisOffset"), cut_axis))
    fn.exec_call(A + "Array_Set", TargetArray=fn.lget("Out"), Index=cut_axis,
                 Item=fn.f(M + "SelectInt", A=own_hair, B=grown, bPickA=eq(out(marker, "Value"), 9)), bSizeToFit=False)
    # #2671 (src/avataroutwear.js wornLook): when outerwear is worn, cut becomes 2 + outer (3 jacket, 4 coat) and sleeves 1
    outer = fn.f(mine("LookField"), pin="Value", Name="outer")
    wear_ow, keep_top = fn.branch(fn.all(fn.get("OuterWorn"), fn.f(M + "Greater_IntInt", A=outer, B=0)))
    fn.cur = wear_ow
    cut_ax, slv_ax = fn.get("CutAxis"), fn.get("SleevesAxis")
    fn.exec_call(A + "Array_Set", TargetArray=fn.lget("Out"), Index=cut_ax,
                 Item=fn.f(M + "Add_IntInt", A=fn.f(M + "Add_IntInt", A=2, B=outer), B=get_at(fn, fn.get("AxisOffset"), cut_ax)), bSizeToFit=False)
    fn.exec_call(A + "Array_Set", TargetArray=fn.lget("Out"), Index=slv_ax,
                 Item=fn.f(M + "Add_IntInt", A=1, B=get_at(fn, fn.get("AxisOffset"), slv_ax)), bSizeToFit=False)
    fn.finish(Slots=fn.lget("Out"))
    fn.cur = keep_top
    fn.finish(fresh=True, Slots=fn.lget("Out"))


def ensure_figure(bp):
    """EnsureFigure() -> Ok: the web figure (Figure, the core piece) on BP_LundenAvatar's Body, which it follows."""
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    fn = Fn(bp, "EnsureFigure", [], [("Ok", BOOL)])
    owner = fn.f("ActorComponent:GetOwner")
    avatar = cast(fn, owner, avatar_cls)
    has, new = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Figure")))
    fn.cur = has
    fn.finish(Ok=True)
    fn.cur = new
    add = fn.exec_call("Actor:AddComponentByClass", self_=avatar, Class="/Script/Engine.SkeletalMeshComponent",
                       bManualAttachment=True,
                       RelativeTransform=fn.f(M + "MakeTransform", Scale="1,1,1"))
    comp = cast(fn, out(add, "ReturnValue"), u.SkeletalMeshComponent.static_class())
    fn.set("Figure", comp)
    body = other_get(fn, avatar, "Body", AVATAR_CLASS)
    fn.exec_call("SceneComponent:K2_AttachToComponent", self_=comp, Parent=body, SocketName="None",
                 LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="KeepRelative", bWeldSimulatedBodies=False)
    # The retargeter carries the Mannequin's global directions over, so the figure faces as Body does: no turn.
    fn.exec_call("SceneComponent:K2_SetRelativeRotation", self_=comp, NewRotation="0,0,0", bSweep=False, bTeleport=True)
    fn.exec_call("SkeletalMeshComponent:SetSkeletalMeshAsset", self_=comp, NewMesh=fn.get("CoreMesh"))
    fn.exec_call("SkeletalMeshComponent:SetAnimInstanceClass", self_=comp, NewClass=ABP_CLASS)
    fn.exec_call("PrimitiveComponent:SetVisibleInSceneCaptureOnly", self_=comp, bValue=fn.get("CaptureOnly"))  # the player's own figure
    # Body keeps animating out of sight: the figure reads its bones every frame.
    other_set(fn, body, "VisibilityBasedAnimTickOption", "/Script/Engine.SkinnedMeshComponent", "AlwaysTickPoseAndRefreshBones")
    fn.exec_call("SceneComponent:SetVisibility", self_=body, bNewVisibility=False, bPropagateToChildren=False)
    made = fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=comp, ElementIndex=0,
                        SourceMaterial=MATERIAL + "." + MATERIAL.rsplit("/", 1)[1], OptionalName="None")
    fn.set("Mat", out(made))
    hair = fn.exec_call("KismetMaterialLibrary:CreateDynamicMaterialInstance",
                        Parent=avatar_hair.MATERIAL + "." + avatar_hair.MATERIAL.rsplit("/", 1)[1], OptionalName="None")
    fn.set("HairMat", out(hair))  # #3482
    fn.finish(Ok=True)


def wear_portrait(bp):
    """Reuse the figure's head bone, preserving the clothing, glasses and hand IK."""
    fn = Fn(bp, "WearPortrait", [])
    marker = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key="s")
    on = fn.f(M + "EqualEqual_IntInt", A=out(marker, "Value"), B=9)
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.get("Mat"), ParameterName="OlofPortrait",
                 Value=fn.f(M + "SelectFloat", A=1.0, B=2.0, bPickA=on))
    existing, need = fn.branch(fn.f("KismetSystemLibrary:IsValid", Object=fn.get("PortraitMesh")))
    fn.cur = need
    owner = fn.f("ActorComponent:GetOwner")
    added = fn.exec_call("Actor:AddComponentByClass", self_=owner, Class="/Script/Engine.SkeletalMeshComponent",
                        bManualAttachment=True, RelativeTransform=fn.f(M + "MakeTransform", Scale="1,1,1"))
    comp = cast(fn, out(added), u.SkeletalMeshComponent.static_class())
    fn.set("PortraitMesh", comp)
    fn.exec_call("SceneComponent:K2_AttachToComponent", self_=comp, Parent=fn.get("Figure"), SocketName="None",
                 LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
    fn.exec_call("PrimitiveComponent:SetCollisionEnabled", self_=comp, NewType="NoCollision")
    fn.exec_call("PrimitiveComponent:SetBoundsScale", self_=comp, NewBoundsScale=PIECE_BOUNDS)
    fn.exec_call("PrimitiveComponent:SetVisibleInSceneCaptureOnly", self_=comp, bValue=fn.get("CaptureOnly"))
    comp = fn.get("PortraitMesh")
    join(fn, (existing, fn.cur), "SceneComponent:SetVisibility", self_=comp, bNewVisibility=True, bPropagateToChildren=False)
    fixed, custom = fn.branch(on)
    for pin, mesh, materials in ((fixed, avatar_portrait.MESH, (avatar_portrait.SKIN, avatar_portrait.PLAIN)),
                                 (custom, avatar_portrait.HEAD, (avatar_portrait.FACE, avatar_portrait.EYES))):
        fn.cur = pin
        fn.exec_call("SkeletalMeshComponent:SetSkeletalMeshAsset", self_=comp, NewMesh=mesh + "." + mesh.rsplit("/", 1)[1])
        # Never rely on Interchange slot fallback. Reset both overrides even on a reused component.
        for index, material in enumerate(materials):
            fn.exec_call("PrimitiveComponent:SetMaterial", self_=comp, ElementIndex=index,
                         Material=material + "." + material.rsplit("/", 1)[1])
        fn.exec_call("SkinnedMeshComponent:SetLeaderPoseComponent", self_=comp, NewLeaderBoneComponent=fn.get("Figure"),
                     bForceUpdate=True, bInFollowerShouldTickPose=False)
    fn.finish()


def next_piece(bp):
    """NextPiece(Mesh) -> Comp: the next component of the pool, with this mesh on, led by Figure. The piece components are a pool (a component
    may only destroy components of its own): each look sets PiecesUsed to 0 and reuses them in order; more are made when they run out."""
    fn = Fn(bp, "NextPiece", [("Mesh", BP.get_object_reference_type(u.SkeletalMesh))], [("Comp", BP.get_object_reference_type(u.SkeletalMeshComponent))])
    fn.local("Now", BP.get_object_reference_type(u.SkeletalMeshComponent))
    pooled, fresh = fn.branch(fn.f(M + "Less_IntInt", A=fn.get("PiecesUsed"), B=fn.f(A + "Array_Length", TargetArray=fn.get("PieceComps"))))
    fn.cur = pooled
    fn.set("Now", get_at(fn, fn.get("PieceComps"), fn.get("PiecesUsed")), local=True)
    pooled_end = fn.cur
    fn.cur = fresh
    owner = fn.f("ActorComponent:GetOwner")
    add = fn.exec_call("Actor:AddComponentByClass", self_=owner, Class="/Script/Engine.SkeletalMeshComponent",
                       bManualAttachment=True,
                       RelativeTransform=fn.f(M + "MakeTransform", Scale="1,1,1"))
    comp = cast(fn, out(add, "ReturnValue"), u.SkeletalMeshComponent.static_class())
    fn.set("Now", comp, local=True)
    fn.exec_call("SceneComponent:K2_AttachToComponent", self_=comp, Parent=fn.get("Figure"), SocketName="None",
                 LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
    fn.exec_call("SkinnedMeshComponent:SetLeaderPoseComponent", self_=comp, NewLeaderBoneComponent=fn.get("Figure"),
                 bForceUpdate=True, bInFollowerShouldTickPose=False)
    # #3277: a piece's culling box is the standing figure's; seated or lying, the hair's stood up to a figure's length from
    # the head, and the hair went away as soon as that place left the view
    fn.exec_call("PrimitiveComponent:SetBoundsScale", self_=comp, NewBoundsScale=PIECE_BOUNDS)
    fn.exec_call("PrimitiveComponent:SetVisibleInSceneCaptureOnly", self_=comp, bValue=fn.get("CaptureOnly"))
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("PieceComps"), NewItem=comp)
    common = fn.exec_call("SkeletalMeshComponent:SetSkeletalMeshAsset", self_=fn.lget("Now"), NewMesh=fn.params["Mesh"])
    link(pooled_end, BP.find_execute_pin(common))
    # #3482: a pooled component may have been hidden as a hairstyle under the Spider-Man suit
    fn.exec_call("SceneComponent:SetVisibility", self_=fn.lget("Now"), bNewVisibility=True, bPropagateToChildren=False)
    fn.set("PiecesUsed", fn.f(M + "Add_IntInt", A=fn.get("PiecesUsed"), B=1))
    fn.finish(Comp=fn.lget("Now"))


def spare_pieces(bp):
    """SparePieces(): the pool's components after the last one used have no mesh."""
    fn = Fn(bp, "SparePieces", [])
    spare = fn.macro("ForEachLoop", Array=fn.get("PieceComps"))
    fn.cur = out(spare, "LoopBody")
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=out(spare, "Array Index"), B=fn.get("PiecesUsed")))
    fn.exec_call("SkeletalMeshComponent:SetSkeletalMeshAsset", self_=out(spare, "Array Element"), NewMesh=None)
    fn.cur = out(spare, "Completed")
    fn.finish()


def choose_pieces(bp):
    """ChoosePieces(): the pieces the look's rules pick (BoxAllowed: per alternative of a piece, one flag per slot).
    NextPiece and SparePieces keep the components that wear them."""
    fn = Fn(bp, "ChoosePieces", [])
    fn.local("Shown", BOOLS)
    fn.local("Ok", BOOL, "true")
    fn.local("Slots", INTS)
    fn.exec_call(A + "Array_Clear", TargetArray=fn.get("HairComps"))
    fn.set("PiecesUsed", 0)
    fn.set("Slots", out(fn.exec_call(mine("LookValues")), "Slots"), local=True)
    fn.exec_call(A + "Array_Resize", TargetArray=fn.lget("Shown"), Size=fn.f(A + "Array_Length", TargetArray=fn.get("PieceMeshes")))
    boxes = fn.macro("ForEachLoop", Array=fn.get("BoxPiece"))
    fn.cur = out(boxes, "LoopBody")
    b = out(boxes, "Array Index")
    fn.set("Ok", True, local=True)
    axes = fn.macro("ForEachLoop", Array=fn.lget("Slots"))
    fn.cur = out(axes, "LoopBody")
    at = fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=b, B=fn.get("SlotCount")), B=out(axes, "Array Element"))
    fn.set("Ok", fn.all(fn.lget("Ok"), get_at(fn, fn.get("BoxAllowed"), at)), local=True)
    fn.cur = out(axes, "Completed")
    yes, _ = fn.branch(fn.lget("Ok"))
    fn.cur = yes
    fn.exec_call(A + "Array_Set", TargetArray=fn.lget("Shown"), Index=out(boxes, "Array Element"), Item=True, bSizeToFit=False)
    fn.cur = out(boxes, "Completed")
    pieces = fn.macro("ForEachLoop", Array=fn.get("PieceMeshes"))
    fn.cur = out(pieces, "LoopBody")
    mesh = out(pieces, "Array Element")
    shown = get_at(fn, fn.lget("Shown"), out(pieces, "Array Index"))
    extra = fn.all(shown, fn.f(M + "Not_PreBool", A=fn.f("/Script/Engine.KismetMathLibrary:EqualEqual_ObjectObject", A=mesh, B=fn.get("CoreMesh"))))
    yes, _ = fn.branch(extra)
    fn.cur = yes
    comp = out(fn.exec_call(mine("NextPiece"), Mesh=mesh), "Comp")
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=comp, ElementIndex=0, Material=fn.get("Mat"))
    # #2348: the clear lenses, the rim pieces' second section (on a piece without one the element is ignored)
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=comp, ElementIndex=1,
                 Material=LENS_MATERIAL + "." + LENS_MATERIAL.rsplit("/", 1)[1])
    hairy, _ = fn.branch(get_at(fn, fn.get("PieceHair"), out(pieces, "Array Index")))
    fn.cur = hairy
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=comp, ElementIndex=0, Material=fn.get("HairMat"))
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("HairComps"), NewItem=comp)
    fn.cur = out(pieces, "Completed")
    fn.exec_call(mine("SparePieces"))
    fn.finish()


def colour_look(bp):
    """ColourLook(): the material's region colours from the look's palettes (as avatarModelGeometry's `pal`)."""
    fn = Fn(bp, "ColourLook", [])
    field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    skin_ext = field("skinExt")
    skin_i = fn.f(M + "SelectInt", A=fn.f(M + "Add_IntInt", A=fn.f(M + "Subtract_IntInt", A=fn.get("SkinBase"), B=1), B=skin_ext),
                  B=field("skinDigit"), bPickA=fn.f(M + "Greater_IntInt", A=skin_ext, B=0))
    u_top = field("uTop")
    top_i = fn.f(M + "SelectInt", A=u_top, B=field("topDigit"), bPickA=fn.f(M + "GreaterEqual_IntInt", A=u_top, B=0))
    skin = get_at(fn, fn.get("SkinColours"), skin_i)
    hair = get_at(fn, fn.get("HairColours"), field("hair"))
    shoes = get_at(fn, fn.get("ShoeColours"), field("shoes"))
    brows_i = field("brows")
    brow_known = fn.all(fn.f(M + "GreaterEqual_IntInt", A=brows_i, B=0),
                        fn.f(M + "Less_IntInt", A=brows_i, B=fn.f(A + "Array_Length", TargetArray=fn.get("BrowColours"))))
    brow = fn.f(M + "SelectColor", A=get_at(fn, fn.get("BrowColours"), fn.f(M + "Max", A=brows_i, B=0)), B=hair, bPickA=brow_known)
    lips = fn.f(M + "Multiply_LinearColorFloat", A=fn.f(M + "LinearColorLerp", A=skin, B=fn.get("LipTint"), Alpha=fn.get("LipSkinMix")),
                B=fn.get("LipDark"))
    stick = field("lipstick")
    has_stick = fn.all(fn.f(M + "Greater_IntInt", A=stick, B=0),
                       fn.f(M + "Less_IntInt", A=stick, B=fn.f(A + "Array_Length", TargetArray=fn.get("LipstickColours"))))
    lips = fn.f(M + "SelectColor", A=fn.f(M + "LinearColorLerp", A=lips, B=get_at(fn, fn.get("LipstickColours"), stick),
                                          Alpha=fn.get("LipstickMix")), B=lips, bPickA=has_stick)
    outer = field("outer")
    ow_col = fn.f(M + "SelectColor", A=get_at(fn, fn.get("CoatColours"), top_i),
                  B=get_at(fn, fn.get("JacketColours"), top_i), bPickA=fn.f(M + "EqualEqual_IntInt", A=outer, B=2))
    top_col = fn.f(M + "SelectColor", A=ow_col, B=get_at(fn, fn.get("TopColours"), top_i),
                   bPickA=fn.all(fn.get("OuterWorn"), fn.f(M + "Greater_IntInt", A=outer, B=0)))
    beard_i = field("beardColour")  # #3470: HAIR index + 1, 0 = like the hair
    own_beard = fn.all(fn.f(M + "Greater_IntInt", A=beard_i, B=0),
                       fn.f(M + "LessEqual_IntInt", A=beard_i, B=fn.f(A + "Array_Length", TargetArray=fn.get("HairColours"))))
    beard = fn.f(M + "SelectColor", A=get_at(fn, fn.get("HairColours"), fn.f(M + "Max", A=fn.f(M + "Subtract_IntInt", A=beard_i, B=1), B=0)),
                 B=hair, bPickA=own_beard)
    colours = {"Skin": skin, "Top": top_col, "Pants": get_at(fn, fn.get("PantsColours"), field("pants")),
               "Hair": hair, "Shoes": shoes, "Lips": lips, "Iris": get_at(fn, fn.get("EyeColours"), field("eyes")),
               "Beard": beard, "Brow": brow, "Leather": shoes}
    for name, colour in colours.items():
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName=name, Value=colour)
        fn.set("Colour" + name, colour)
    # #3482 M_LundenHair: the hair's and the skin's colours, the band in the top's, the grey as src/avatarhaircut.js
    for name in ("Hair", "Skin", "Top", "Beard", "Brow"):
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("HairMat"), ParameterName=name, Value=colours[name])
    last_grey = fn.f(M + "Subtract_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get("AgeTable")), B=6)
    step = fn.f(M + "Clamp", Value=field("grey"), Min=0, Max=fn.f(M + "Divide_IntInt", A=last_grey, B=6))
    share = fn.f(M + "Divide_DoubleDouble", A=fn.f(M + "Conv_IntToDouble", InInt=step),
                 B=fn.f(M + "Conv_IntToDouble", InInt=fn.f(M + "Divide_IntInt", A=last_grey, B=6)))
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.get("HairMat"), ParameterName="Grey",
                 Value=fn.f(M + "MultiplyMultiply_FloatFloat", Base=share, Exp=HAIR_GREY_POWER))
    # #2348 the skin's details (M_LundenLook reads them as the web's skinVarOf / makeupOf: out of range is none):
    # SkinVar = (skin seed, skin tone, freckles, marks), SkinMake = (blotch, eye make-up, blush)
    num = lambda v: fn.f(M + "Conv_IntToDouble", InInt=v)  # noqa: E731
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName="SkinVar",
                 Value=fn.f(M + "MakeColor", R=num(field("skinSeed")), G=num(skin_i), B=num(field("freckles")), A=num(field("marks"))))
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName="SkinMake",
                 Value=fn.f(M + "MakeColor", R=num(field("blotch")), G=num(field("eyeMakeup")), B=num(field("blush")),
                            A=fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=has_stick)))
    # #2348 ClothMetal = (the top's pattern, the metal): src/avatarpattern.js effectivePattern (none under a worn jacket or
    # coat) and AVATAR_RING.colours[metal]; M_LundenLook treats out-of-range values as the web (plain, the first metal)
    worn = fn.all(fn.get("OuterWorn"), fn.f(M + "Greater_IntInt", A=outer, B=0))
    pattern = fn.f(M + "SelectInt", A=0, B=field("pattern"), bPickA=worn)
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName="ClothMetal",
                 Value=fn.f(M + "MakeColor", R=num(pattern), G=num(field("metal")), B=0.0, A=0.0))
    fn.finish()


def scale_look(bp, avatar_cls):
    """ScaleLook(): the web's scale (src/avatar.js): a chosen height scales the figure whole (avatarProportions' body)
    and its head bone (head); without one the seeded `tall` (wire tag s) stretches its height, else 1."""
    fn = Fn(bp, "ScaleLook", [])
    field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    cm = field("height")
    has = fn.f(M + "GreaterEqual_IntInt", A=cm, B=0)
    cmf = fn.f(M + "Conv_IntToDouble", InInt=cm)
    child = fn.f(M + "Less_DoubleDouble", A=cmf, B=fn.get("HeightAdult"))
    head = fn.f(M + "SelectFloat", A=fn.f(M + "MultiplyMultiply_FloatFloat", Base=fn.f(M + "Divide_DoubleDouble", A=fn.get("HeightAdult"), B=cmf),
                                          Exp=fn.get("HeadPow")), B=1.0, bPickA=child)
    body = fn.f(M + "Divide_DoubleDouble", A=fn.f(M + "Divide_DoubleDouble", A=cmf, B=100.0),
                B=fn.f(M + "Add_DoubleDouble", A=fn.get("HeightPivot"), B=fn.f(M + "Multiply_DoubleDouble", A=fn.get("HeightTop"), B=head)))
    ti = field("tallIndex")
    tall_known = fn.all(fn.f(M + "GreaterEqual_IntInt", A=ti, B=0),
                        fn.f(M + "Less_IntInt", A=ti, B=fn.f(A + "Array_Length", TargetArray=fn.get("SeededTall"))))
    # SelectFloat evaluates both inputs. Keep the portrait marker s9 out of the five seeded heights.
    safe_ti = fn.f(M + "SelectInt", A=ti, B=0, bPickA=tall_known)
    tall = fn.f(M + "SelectFloat", A=get_at(fn, fn.get("SeededTall"), safe_ti), B=1.0, bPickA=tall_known)
    sx = fn.f(M + "SelectFloat", A=body, B=1.0, bPickA=has)
    sz = fn.f(M + "SelectFloat", A=body, B=tall, bPickA=has)
    fn.set("FigureScale", fn.f(M + "MakeVector", X=sx, Y=sx, Z=sz))
    fn.set("HeadScale", fn.f(M + "SelectFloat", A=head, B=1.0, bPickA=has))
    world = fn.f(M + "Multiply_VectorVector", A=fn.get("FigureScale"),
                 B=fn.f("Actor:GetActorScale3D", self_=fn.f("ActorComponent:GetOwner")))
    fn.exec_call("SceneComponent:SetWorldScale3D", self_=fn.get("Figure"), NewScale=world)
    anim = fn.f("SkeletalMeshComponent:GetAnimInstance", self_=fn.get("Figure"))
    valid, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=anim))
    fn.cur = valid
    typed = cast(fn, anim, u.load_class(None, ABP_CLASS))
    hs = fn.get("HeadScale")
    other_set(fn, typed, "HeadScale", ABP_CLASS, fn.f(M + "MakeVector", X=hs, Y=hs, Z=hs))
    fn.finish()


def shape_look(bp):
    """#2348 ShapeLook(): body build and hair length as the pieces' morph targets (avatar-parts.mjs; the pieces follow
    Figure's, their leader's, morph curves), age as M_LundenLook's AgeA / AgeB / AgeSeed. Weights per step from
    avatar-parts.json `shape`; an unknown step reads as the web's (the middle, young)."""
    fn = Fn(bp, "ShapeLook", [])
    field = lambda n: fn.f(mine("LookField"), pin="Value", Name=n)  # noqa: E731
    fig = fn.get("Figure")
    ok, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fig))
    fn.cur = ok
    step = build_step(fn, field)
    female = fn.f(M + "EqualEqual_IntInt", A=field("gender"), B=1)
    slim, heavy = get_at(fn, fn.get("BuildSlim"), step), get_at(fn, fn.get("BuildHeavy"), step)
    for key, on in (("f", female), ("m", fn.f(M + "Not_PreBool", A=female))):
        for suffix, w in (("", 1.0), ("_slim", slim), ("_heavy", heavy)):
            fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=f"build_{key}{suffix}",
                         Value=fn.f(M + "SelectFloat", A=w, B=0.0, bPickA=on), bRemoveZeroWeight=False)
    h = field("hairLength")
    h_ok = fn.all(fn.f(M + "GreaterEqual_IntInt", A=h, B=0), fn.f(M + "Less_IntInt", A=h, B=fn.f(A + "Array_Length", TargetArray=fn.get("HairLong"))))
    hs = fn.f(M + "SelectInt", A=h, B=fn.get("HairMid"), bPickA=h_ok)
    fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName="hair_long", Value=get_at(fn, fn.get("HairLong"), hs), bRemoveZeroWeight=False)
    fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName="hair_short", Value=get_at(fn, fn.get("HairShort"), hs), bRemoveZeroWeight=False)
    # #2348 the face and head sliders: each morph's weight (a · (b or 1) − minus) / div of the fields' values
    # (avatar-parts.json shape.face); an unknown step reads as the middle, as avatarShape
    face = json.loads(PARTS_FILE.read_text(encoding="utf-8"))["shape"]["face"]
    names, n = [f["field"] for f in face["fields"]], face["steps"]
    value = {}
    for i, name in enumerate(names):
        k = fn.f(mine("FaceStep"), pin="Value", Name=name)
        k_ok = fn.all(fn.f(M + "GreaterEqual_IntInt", A=k, B=0), fn.f(M + "Less_IntInt", A=k, B=n))
        value[name] = get_at(fn, fn.get("FaceValues"), fn.f(M + "Add_IntInt", A=i * n, B=fn.f(M + "SelectInt", A=k, B=face["mid"], bPickA=k_ok)))
    marker = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key="s")
    fixed = fn.f(M + "EqualEqual_IntInt", A=out(marker, "Value"), B=9)
    weights = {}
    for m in face["morphs"]:
        v = value[m["a"]] if not m["b"] else fn.f(M + "Multiply_DoubleDouble", A=value[m["a"]], B=value[m["b"]])
        w = fn.f(M + "Divide_DoubleDouble", A=fn.f(M + "Subtract_DoubleDouble", A=v, B=float(m["minus"])), B=float(m["div"]))
        if m["name"] != "neck":
            w = fn.f(M + "SelectFloat", A=0.0, B=w, bPickA=fixed)
        weights[m["name"]] = w
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=m["name"], Value=w, bRemoveZeroWeight=False)
    # #2348 the nose's form: one full variant on the portrait (an unknown form is
    # straight, as noseFormOf), and the gender's face form: gender_m 1 − g, gender_f g (applyFaceShape's uGender)
    forms = json.loads(PARTS_FILE.read_text(encoding="utf-8"))["shape"]["forms"]
    nose_form = field(forms["nose"]["field"])
    for m in forms["nose"]["morphs"]:
        w = fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.f(M + "EqualEqual_IntInt", A=nose_form, B=m["value"]))
        weights[m["name"]] = w
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=m["name"], Value=w, bRemoveZeroWeight=False)
    g = fn.f(M + "FClamp", Value=fn.f(M + "Conv_IntToDouble", InInt=field(forms["gender"]["field"])), Min=0.0, Max=1.0)
    for name, w in zip(forms["gender"]["morphs"], (fn.f(M + "Subtract_DoubleDouble", A=1.0, B=g), g)):
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=name, Value=w, bRemoveZeroWeight=False)
    # #2348 the hair tucked under headwear: hair_hat 1 with any hat the web draws (applyFaceShape's uHat)
    hat = field(forms["hat"]["field"])
    on = fn.all(fn.f(M + "Greater_IntInt", A=hat, B=0), fn.f(M + "Less_IntInt", A=hat, B=forms["hat"]["count"]))
    fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=forms["hat"]["morph"],
                 Value=fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=on), bRemoveZeroWeight=False)
    # the eye's gaze and blink scale with it (M_LundenLook EyeScale = uEye)
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName="EyeScale",
                 Value=fn.f(M + "MakeColor", R=value["eyeSize"], G=fn.f(M + "Multiply_DoubleDouble", A=value["eyeSize"], B=value["eyeShape"]), B=1.0, A=0.0))
    a = field("age")
    steps = fn.f(M + "Divide_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get("AgeTable")), B=6)
    known = lambda v: fn.f(M + "SelectInt", A=v, B=0, bPickA=fn.all(fn.f(M + "GreaterEqual_IntInt", A=v, B=0), fn.f(M + "Less_IntInt", A=v, B=steps)))  # noqa: E731
    a_s, g_s = known(a), known(field("grey"))
    # #3469: the folds, the matte skin and the bags follow the age, the grey, white and temple hair its own step (greyStepOf)
    row = lambda i: get_at(fn, fn.get("AgeTable"), fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=g_s, B=6), B=i))  # noqa: E731
    # #3479 config.js ageAt: 0 … 1 from the chosen years, else from the old step; src/avatarage.js ageParams, smooth between the steps
    real, years = (lambda v: fn.f(M + "Conv_IntToDouble", InInt=v)), chosen_years(fn)  # noqa: E731
    share = lambda v, low, high: fn.f(M + "FClamp", Value=fn.f(M + "Divide_DoubleDouble", A=fn.f(M + "Subtract_DoubleDouble", A=v, B=float(low)), B=float(high - low)), Min=0.0, Max=1.0)  # noqa: E731
    old = fn.f(M + "GreaterEqual_IntInt", A=years, B=0)
    age = fn.f(M + "SelectFloat", A=share(real(years), AGE["young"], AGE["young"] + AGE["span"]), B=share(real(a_s), 0, AGE["last"]), bPickA=old)
    at, curve = fn.f(M + "Multiply_DoubleDouble", A=age, B=float(AGE["last"])), AGE_CURVE
    fold = fn.f(M + "MultiplyMultiply_FloatFloat", Base=share(at, curve["from"], curve["last"]), Exp=curve["power"])
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName="AgeA",
                 Value=fn.f(M + "MakeColor", R=fold, G=row(1), B=fn.f(M + "Multiply_DoubleDouble", A=fold, B=curve["matte"]), A=0.0))
    fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("Mat"), ParameterName="AgeB",
                 Value=fn.f(M + "MakeColor", R=share(at, 1, curve["last"]), G=row(4), B=row(5), A=0.0))
    # the strands' phase per figure: the web hashes the look's skin, hair, style, figure and skin seed (avatarage.js
    # ageSeed); here a fraction of the same fields (*assumption*: another phase, the same kind of pattern)
    mix = fn.f(M + "Add_IntInt", A=fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=field("skinDigit"), B=7),
                                                       B=fn.f(M + "Multiply_IntInt", A=field("hair"), B=13)),
               B=fn.f(M + "Add_IntInt", A=fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=field("style"), B=29),
                                                B=fn.f(M + "Multiply_IntInt", A=field("gender"), B=31)),
                      B=fn.f(M + "Multiply_IntInt", A=field("skinSeed"), B=37)))
    seed = fn.f(M + "Fraction", A=fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "Conv_IntToDouble", InInt=mix), B=0.618034))
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.get("Mat"), ParameterName="AgeSeed",
                 Value=fn.f(M + "SelectFloat", A=seed, B=0.0, bPickA=fn.any(fn.f(M + "Greater_DoubleDouble", A=age, B=0.0), fn.f(M + "Greater_IntInt", A=g_s, B=0))))
    # #3399. The 12 web templates are mixed along three axes. The base is
    # already in the mesh, so the exporter writes deltas for 1 through 11.
    fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName="olof_specs",
                 Value=fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fixed), bRemoveZeroWeight=False)
    head = fn.get("PortraitMesh")
    num = lambda v: fn.f(M + "Conv_IntToDouble", InInt=v)  # noqa: E731
    young = fn.f(M + "Subtract_DoubleDouble", A=1.0, B=age)
    normal = fn.f(M + "Subtract_DoubleDouble", A=1.0, B=fn.f(M + "Add_DoubleDouble", A=slim, B=heavy))
    for i in range(1, 12):
        amount = fn.f(M + "Multiply_DoubleDouble", A=(normal, slim, heavy)[i % 3], B=(young, age)[(i // 3) % 2])
        w = fn.f(M + "SelectFloat", A=amount if i >= 6 else 0.0, B=0.0 if i >= 6 else amount, bPickA=female)
        w = fn.f(M + "SelectFloat", A=0.0, B=w, bPickA=fixed)
        weights[f"portrait_{i}"] = w
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=fig, MorphTargetName=f"portrait_{i}", Value=w, bRemoveZeroWeight=False)
    # #3482: the beard's and the brows' own hairs grey as the rest of the figure (M_LundenHair)
    for name in ("AgeA", "AgeB"):
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=fn.get("HairMat"), ParameterName=name,
                     Value=out(fn.exec_call("MaterialInstanceDynamic:K2_GetVectorParameterValue", self_=fn.get("Mat"), ParameterName=name)))
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=fn.get("HairMat"), ParameterName="AgeSeed", Value=seed)
    _, custom = fn.branch(fixed)
    fn.cur = custom
    for name, w in weights.items():
        fn.exec_call("SkeletalMeshComponent:SetMorphTarget", self_=head, MorphTargetName=name, Value=w, bRemoveZeroWeight=False)

    def material(index):
        return out(fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=head,
                                ElementIndex=index, OptionalName="None"))

    def vector(mid, key, v):
        fn.exec_call("MaterialInstanceDynamic:SetVectorParameterValue", self_=mid, ParameterName=key, Value=v)

    skin, eyes = material(0), material(1)
    vector(eyes, "Iris", fn.get("ColourIris"))
    for name in ("Skin", "Brow", "Lips", "SkinMake", "SkinVar", "AgeA", "AgeB", "Beard"):
        vector(skin, name, out(fn.exec_call("MaterialInstanceDynamic:K2_GetVectorParameterValue", self_=fn.get("Mat"), ParameterName=name)))
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=skin, ParameterName="AgeSeed", Value=seed)
    # #3482 the skin under the beard: the row of avatar-parts.json hair.whiskers.under (4 x facial + beard cut)
    small = lambda v: fn.f(M + "SelectInt", A=v, B=0, bPickA=fn.all(fn.f(M + "GreaterEqual_IntInt", A=v, B=0), fn.f(M + "Less_IntInt", A=v, B=4)))  # noqa: E731
    row_of = fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=small(field("facial")), B=4), B=small(field("beardCut")))
    grey_share = fn.f(M + "Divide_DoubleDouble", A=num(g_s), B=num(fn.f(M + "Max", A=fn.f(M + "Subtract_IntInt", A=steps, B=1), B=1)))
    for name, v in (("BeardCut", num(row_of)), ("BeardGrey", grey_share)):
        fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=skin, ParameterName=name, Value=v)
    # src/avatarheadskin.js skinDetail uses the persisted fields, before FaceStep.
    def rem(v, mod):
        return fn.f(M + "Percent_IntInt", A=v, B=mod)

    def div(v, divisor):
        return fn.f(M + "Divide_IntInt", A=v, B=divisor)

    detail = fn.f(M + "Add_IntInt", A=step, B=fn.f(M + "Multiply_IntInt", A=fn.get("Face"), B=11))
    for key in ("eyeShape", "headWidth", "headLength", "noseSize", "noseWidth", "ears", "jaw"):
        detail = fn.f(M + "Add_IntInt", A=fn.f(M + "Multiply_IntInt", A=detail, B=3), B=field(key))
    # (seed ^ (seed >> 2)) & 1
    variant = rem(fn.f(M + "Add_IntInt", A=detail, B=div(detail, 4)), 2)
    tile = fn.f(M + "SelectInt", A=3, B=fn.f(M + "SelectInt", A=2, B=variant,
                bPickA=fn.f(M + "GreaterEqual_IntInt", A=a_s, B=5)), bPickA=fn.f(M + "GreaterEqual_IntInt", A=a_s, B=8))
    strength = fn.f(M + "Add_DoubleDouble", A=0.85, B=fn.f(M + "Multiply_DoubleDouble", A=0.03, B=num(rem(detail, 11))))
    vector(skin, "Tile", fn.f(M + "MakeColor", R=num(tile), G=fn.f(M + "SelectFloat", A=0.0, B=1.0, bPickA=female),
                              B=num(rem(div(detail, 2), 2)), A=strength))
    fn.finish()


def apply_look(bp, avatar_cls):
    """ApplyLook(Code) -> Applied: parse, dress and scale; BP_LundenAvatar keeps the code and its hit-zone scales."""
    fn = Fn(bp, "ApplyLook", [("Code", STRING)], [("Applied", BOOL)])
    fn.local("Before", STRING)
    fn.set("Before", fn.get("LookCode"), local=True)
    ok = fn.exec_call(mine("ParseLook"), Code=fn.params["Code"])
    good, bad = fn.branch(out(ok, "Valid"))
    fn.cur = bad  # an invalid code changes nothing: the look before it is parsed again
    fn.exec_call(mine("ParseLook"), Code=fn.lget("Before"))
    fn.finish(Applied=False)
    fn.cur = good
    fig = fn.exec_call(mine("EnsureFigure"))
    has, _ = fn.branch(out(fig, "Ok"))
    fn.cur = has
    fn.exec_call(mine("PersonPick"))  # #3530: Foundry's shared person, where it can show the whole look
    fn.exec_call(mine("PersonDress"))
    fn.exec_call(mine("WearPortrait"))
    fn.exec_call(mine("ColourLook"))
    fn.exec_call(mine("ScaleLook"))
    fn.exec_call(mine("ShapeLook"))  # #2348
    # In a paused mirror, pooled accessories can keep the previous head's curves.
    # Fit newly assigned pieces to this head. The portrait uses its original mesh
    # initialization, including the dedicated glasses calibration.
    marker = fn.call(MAP + "Map_Find", TargetMap=fn.get("Tags"), Key="s")
    fixed = fn.f(M + "EqualEqual_IntInt", A=out(marker, "Value"), B=9)
    loop = fn.macro("ForEachLoop", Array=fn.get("PieceComps"))
    fn.cur = out(loop, "LoopBody")
    fn.cur, _ = fn.branch(fn.all(fn.get("IsSelfMirror"), fixed))
    fn.exec_call("SkeletalMeshComponent:SetSkeletalMeshAsset", self_=out(loop, "Array Element"), NewMesh=None)
    fn.cur = out(loop, "Completed")
    person, earlier = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=fn.get("PersonFigure"), B=0))
    fn.cur = person
    fn.exec_call(mine("PersonWear"))
    worn = fn.cur
    fn.cur = earlier
    fn.exec_call(mine("ChoosePieces"))
    loop = fn.macro("ForEachLoop", Array=fn.get("PieceComps"))
    link(worn, [p for p in BP.list_input_pins(loop) if str(p.get_pin_name()) in ("Exec", "execute")][0])
    fn.cur = out(loop, "LoopBody")
    comp = out(loop, "Array Element")
    mesh = fn.f("SkeletalMeshComponent:GetSkeletalMeshAsset", self_=comp)
    fn.cur, _ = fn.branch(fn.all(fn.get("IsSelfMirror"), fn.f(M + "Not_PreBool", A=fixed),
                                 fn.f("KismetSystemLibrary:IsValid", Object=mesh)))
    fn.exec_call("SkinnedMeshComponent:SetLeaderPoseComponent", self_=comp, NewLeaderBoneComponent=fn.get("Figure"),
                 bForceUpdate=True, bInFollowerShouldTickPose=False)
    fn.cur = out(loop, "Completed")
    avatar = cast(fn, fn.f("ActorComponent:GetOwner"), avatar_cls)
    other_set(fn, avatar, "LookCode", AVATAR_CLASS, fn.get("LookCode"))
    scale = fn.get("FigureScale")
    other_set(fn, avatar, "HeightScale", AVATAR_CLASS, fn.f(M + "BreakVector", pin="Z", InVec=scale))
    other_set(fn, avatar, "WidthScale", AVATAR_CLASS, fn.f(M + "BreakVector", pin="X", InVec=scale))
    fn.exec_call(AVATAR_CLASS + ":UpdateHitZones", self_=avatar)
    fn.finish(fresh=True, Applied=True)


# The player's own figure, the mirror and the look menu ----------------------------------------------------------------

def spawn_avatar(fn, avatar_class):
    names = [str(n) for n in fn.g.list_available_nodes([])]
    spawn_name = next((n for n in names if n.replace(" ", "").lower().endswith("spawnactorfromclass")), None)
    if not spawn_name:
        raise RuntimeError("No Spawn Actor from Class node")
    spawn = fn.place(fn.g.create_node_from_name(spawn_name, u.Vector2D(0, 0), []))
    fn.wire(spawn, {"Class": AVATAR_CLASS, "SpawnTransform": fn.f(M + "MakeTransform", Scale="1,1,1")})
    fn.then(spawn)
    made = cast(fn, out(spawn, "ReturnValue"), avatar_class)
    fn.exec_call("Actor:SetActorEnableCollision", self_=made, bNewActorEnableCollision=False)
    return made

SAVE_LIB = "/Game/Lunden/Save/BFL_LundenSave.BFL_LundenSave_C"
MIRROR = LOOKS + "/BP_LundenMirror"
MIRROR_CLASS = MIRROR + ".BP_LundenMirror_C"
STATS_CLASS = "/Game/Lunden/Stats/BPC_LundenStats.BPC_LundenStats_C"  # #3011: GymPumpNow (build_stats.py, gym_pump.py)
MIRROR_MATERIAL = LOOKS + "/M_LundenMirror"
MIRROR_LEVEL = LOOKS + "/Level_LundenMirror"
# #3210 src/main.js updateReactionCam: the camera's glide (s, its `ease`) and when it starts back (REACT.duration - ease)
_REACT = json.loads((Path(__file__).resolve().parents[1] / "avatar-social.json").read_text(encoding="utf-8"))["react"]
REACT_CAM_EASE = 0.35
REACT_CAM_END = float(_REACT["duration"]) - REACT_CAM_EASE
MENU = LOOKS + "/WBP_LundenLookMenu"
MENU_CLASS = MENU + ".WBP_LundenLookMenu_C"
PLAIN_LOOK = "012340100"  # Fallback for missing or invalid codes only. BFL_LundenSave seeds new players by name.


def events_graph(bp, wired):
    """EventGraph: each (event override, function to call with the event's float `DeltaSeconds` if it has one)."""
    ed = GRAPH.get_graph_editor_by_name(bp, "EventGraph")
    ed.remove_nodes([n for n in ed.list_all_nodes()])
    y = 0
    for override, call, delta in wired:
        node = BP.add_event_override(bp, override, u.IntPoint(0, y))
        if not node:
            raise RuntimeError(f"{bp.get_name()}: no event {override}")
        c = ed.add_call_function_node(call)
        if not c:
            raise RuntimeError(f"{bp.get_name()}: cannot call {call}")
        BP.set_node_pos(c, u.IntPoint(400, y))
        link(BP.find_then_pin(node), BP.find_execute_pin(c))
        if delta:
            link(out(node, delta), inp(c, "Delta"))
        y += 300


def self_avatar(bp):
    """SelfAvatar() -> Avatar: the player's own BP_LundenAvatar (its Look has CaptureOnly), made when missing: seen only
    by scene captures (the mirror), no collision, wearing the saved look (BFL_LundenSave.GetLookCode) or the plain one."""
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    ref = BP.get_object_reference_type(avatar_cls)
    fn = Fn(bp, "SelfAvatar", [], [("Avatar", ref)])
    fn.local("Found", ref)
    found = fn.exec_call("GameplayStatics:GetAllActorsOfClass", ActorClass=AVATAR_CLASS)
    loop = fn.macro("ForEachLoop", Array=out(found, "OutActors"))
    fn.cur = out(loop, "LoopBody")
    typed = cast(fn, out(loop, "Array Element"), avatar_cls)
    mine_, _ = fn.branch(other_get(fn, other_get(fn, typed, "Look", AVATAR_CLASS), "CaptureOnly", COMPONENT_CLASS))
    fn.cur = mine_
    fn.set("Found", typed, local=True)
    fn.cur = out(loop, "Completed")
    have, none = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.lget("Found")))
    fn.cur = have
    fn.finish(Avatar=fn.lget("Found"))
    fn.cur = none
    made = spawn_avatar(fn, avatar_cls)
    fn.set("Found", made, local=True)
    look = other_get(fn, made, "Look", AVATAR_CLASS)
    other_set(fn, look, "CaptureOnly", COMPONENT_CLASS, True)
    other_set(fn, look, "IsSelfMirror", COMPONENT_CLASS, True)
    fn.exec_call("PrimitiveComponent:SetVisibleInSceneCaptureOnly", self_=other_get(fn, made, "Body", AVATAR_CLASS), bValue=True)
    saved = out(fn.exec_call(SAVE_LIB + ":GetLookCode"), "LookCode")
    code = fn.f(M + "SelectString", A=PLAIN_LOOK, B=saved, bPickA=fn.f(M + "EqualEqual_IntInt", A=fn.f(S + "Len", S=saved), B=0))
    applied = fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=look, Code=code)
    good, bad = fn.branch(out(applied, "Applied"))
    fn.cur = bad
    fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=look, Code=PLAIN_LOOK)
    fn.finish(fresh=True, Avatar=fn.lget("Found"))
    fn.cur = good
    fn.finish(fresh=True, Avatar=fn.lget("Found"))


def anim_pull_head(social):
    """ABP_LundenLook reads its Look's HeadScale, HeadRot and TorsoRot every update."""
    abp = ASSETS.load_asset(ABP)
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    fn = Fn(abp, "PullHead", [("Delta", REAL)])
    comp = fn.f("AnimInstance:GetOwningComponent")
    typed = cast(fn, fn.f("ActorComponent:GetOwner", self_=comp), avatar_cls)
    look = other_get(fn, typed, "Look", AVATAR_CLASS)
    hs = other_get(fn, look, "HeadScale", COMPONENT_CLASS)
    fn.set("HeadScale", fn.f(M + "MakeVector", X=hs, Y=hs, Z=hs))
    fn.set("HeadRot", other_get(fn, look, "HeadRot", COMPONENT_CLASS))
    fn.set("TorsoRot", other_get(fn, look, "TorsoRot", COMPONENT_CLASS))
    # (#3011: a gym pose's hands, BPC_LundenLook GymAlpha, take the place of the gestures' while it lasts)
    gym = fn.f(M + "Greater_DoubleDouble", A=other_get(fn, look, "GymAlpha", COMPONENT_CLASS), B=0.0)

    def read(name):
        return other_get(fn, look, name, COMPONENT_CLASS)

    def body(name):
        return other_get(fn, typed, name, AVATAR_CLASS)

    still = avatar_idle.standing_still(fn, body, read, social["idle"])
    target = fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=still)
    fn.set("StandAlpha", fn.f(M + "FInterpTo_Constant", Current=fn.get("StandAlpha"), Target=target,
                                 DeltaTime=fn.params["Delta"], InterpSpeed=6.0))
    # #2999: poseHug measures the gap from the centre of each figure. Cancel
    # only the retargeted hips' fore/aft drift at the torso during contact.
    # Read hips, not torso, so the correction never feeds back into itself.
    hips = fn.f("SceneComponent:GetSocketTransform", self_=comp, InSocketName="hips", TransformSpace="RTS_Component")
    origin = fn.f(M + "BreakTransform", pin="Location", InTransform=hips)
    depth = fn.f(M + "BreakVector", pin="Y", InVec=origin)
    weight = fn.f(M + "Multiply_DoubleDouble", A=fn.get("StandAlpha"), B=read("HugArms"))
    shift = fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "Subtract_DoubleDouble", A=0.0, B=depth), B=weight)
    fn.set("HugOffset", fn.f(M + "MakeVector", X=0.0, Y=shift, Z=0.0))
    # StepReact, StepMouth, StepDance and StepIdle take the hand only at a
    # strictly greater weight. A hug or gym exercise always has priority.
    occupied = fn.any(gym, fn.f(M + "Greater_DoubleDouble", A=read("HugArms"), B=0.0),
                      fn.f(M + "Greater_DoubleDouble", A=read("HandRAlpha"), B=read("WaveAlpha")))
    fn.set("WaveAlpha", fn.f(M + "SelectFloat", A=0.0, B=read("WaveAlpha"), bPickA=occupied))
    fn.set("WaveRotation", read("WaveRotation"))
    for side in "RL":
        for mine_, theirs, pick in ((f"Hand{side}Target", f"GymHand{side}", "SelectVector"), (f"Hand{side}Pole", f"GymPole{side}", "SelectVector"),
                                    (f"Hand{side}Alpha", "GymAlpha", "SelectFloat")):
            fn.set(mine_, fn.f(M + pick, A=other_get(fn, look, theirs, COMPONENT_CLASS), B=other_get(fn, look, mine_, COMPONENT_CLASS), bPickA=gym))
    # #3011: the web swells the upper arm's cross-section by 1 + circumference x pump x sin^2(pi t) along it (zero at the
    # shoulder and the elbow). One bone scales the whole segment evenly, so it takes the width with the same volume:
    # sqrt(mean((1 + c p w)^2)) = sqrt(1 + c p + 3/8 c^2 p^2) (mean of sin^2 = 1/2, of sin^4 = 3/8)
    c = gym_pump.constants()["circumference"]
    pump = fn.f(M + "FClamp", Value=other_get(fn, look, "Pump", COMPONENT_CLASS), Min=0.0, Max=1.0)
    wide = fn.f(M + "Sqrt", A=fn.f(M + "Add_DoubleDouble", A=fn.f(M + "Add_DoubleDouble", A=1.0, B=fn.f(M + "Multiply_DoubleDouble", A=pump, B=c)),
                                   B=fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "Multiply_DoubleDouble", A=pump, B=pump), B=0.375 * c * c)))
    fn.set("ArmScale", fn.f(M + "MakeVector", X=wide, Y=wide, Z=1.0))
    narrow = fn.f(M + "Divide_DoubleDouble", A=1.0, B=wide)
    fn.set("ElbowScale", fn.f(M + "MakeVector", X=narrow, Y=narrow, Z=1.0))
    fn.finish()
    BP.compile_blueprint(abp)
    events_graph(abp, [("BlueprintUpdateAnimation", ABP_CLASS + ":PullHead", "DeltaTimeX")])
    compiled(abp, ["PullHead", "EventGraph", "AnimGraph"])


def build_mirror_material():
    """Unlit: the capture's displayed picture at the screen position, taken back to scene light (mirror_glass.SCENE_HLSL and
    the inverse exposure), so that the player's own exposure and tone mapping show it once, not twice (#2904)."""
    if ASSETS.does_asset_exist(MIRROR_MATERIAL):
        mat = ASSETS.load_asset(MIRROR_MATERIAL)
        collection_ids.clear_graph(mat)
    else:
        folder, name = MIRROR_MATERIAL.rsplit("/", 1)
        mat = TOOLS.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    screen = MATS.create_material_expression(mat, u.MaterialExpressionScreenPosition, -900, 0)
    flip = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -650, 0)
    flip.set_editor_property("code", "return float2(1.0 - UV.x, UV.y);")  # the reflected camera's picture, mirrored
    flip.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    ci = u.CustomInput()
    ci.set_editor_property("input_name", "UV")
    flip.set_editor_property("inputs", [ci])
    MATS.connect_material_expressions(screen, "ViewportUV", flip, "UV")
    tex = MATS.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -400, 0)
    tex.set_editor_property("parameter_name", "Reflection")
    tex.set_editor_property("texture", ASSETS.load_asset("/Engine/EngineResources/DefaultTexture"))
    MATS.connect_material_expressions(flip, "", tex, "UVs")
    light = MATS.create_material_expression(mat, u.MaterialExpressionCustom, -150, 0)
    light.set_editor_property("code", mirror_glass.SCENE_HLSL)
    light.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    light.set_editor_property("description", "Displayed colour to exposed linear light (the inverse of M_LundenNeutralTonemap)")
    shown = u.CustomInput()
    shown.set_editor_property("input_name", "Shown")
    light.set_editor_property("inputs", [shown])
    inverse = MATS.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -150, 250)
    scene = MATS.create_material_expression(mat, u.MaterialExpressionMultiply, 100, 0)
    if not (MATS.connect_material_expressions(tex, "RGB", light, "Shown") and MATS.connect_material_expressions(light, "", scene, "A")
            and MATS.connect_material_expressions(inverse, "", scene, "B")
            and MATS.connect_material_property(scene, "", u.MaterialProperty.MP_EMISSIVE_COLOR)):
        raise RuntimeError(MIRROR_MATERIAL + ": could not wire the picture")
    errors = list(MATS.recompile_material(mat) or [])
    if errors:
        raise RuntimeError(f"{MIRROR_MATERIAL}: {errors}")
    mirror_on_nanite(mat)
    return mat


def mirror_on_nanite(mat):
    """#2904: the imported glasses that wear M_LundenMirror may be Nanite meshes; a cooked game draws the default material
    on those without the usage."""
    usage = u.MaterialUsage.MATUSAGE_NANITE
    if not MATS.has_material_usage(mat, usage):
        MATS.set_base_material_usage(mat, usage, True)
        MATS.recompile_material(mat)
    if not MATS.has_material_usage(mat, usage):
        raise RuntimeError("Could not set the Nanite usage of " + MIRROR_MATERIAL)


# #2904: one capture and one render target serve every mirror, as the web's shared Reflector target (src/reflections.js
# updateReflections): the best glass within MIRROR_REACH wears the live picture, the others keep their imported glass.
MIRROR_REACH = 400.0  # cm: src/reflections.js MAX_DIST
MIRROR_STOREY = 200.0  # cm between eye and glass centre: the web compares levels (*guess*: under a storey, over a standing eye)
MIRROR_HOME = 3000.0  # cm from a glass within which it is looked up when missing (*guess*: its flat, its patio)
MIRROR_BURST = 30  # frames captured whatever WasRecentlyRendered says, after a new glass or a jump (*guess*)
MIRROR_PICK = ("ResolveGlasses", "ResolveWhenDue", "Consider", "PickMirror", "Activate")
# #3137: the capture's size, fitted to the viewport each frame it renders (FitTarget). At BeginPlay a packaged game's viewport
# can still be 0 x 0, so the old once-only half-viewport target came out at the 64 px floor: a smeared picture. Medel and
# up (overall scalability 2..4, or a custom mix, -1) take the full viewport; Lägsta and Låg half of it, as before.
MIRROR_FULL_LEVEL = 2  # Unreal overall scalability of Medel (build_ui.QUALITY_NAMES)
MIRROR_LOW_SCALE = 0.5  # of the viewport, below MIRROR_FULL_LEVEL (the Surface tiers)
MIRROR_MIN_PX = 64
VALID = "/Script/Engine.KismetSystemLibrary:IsValid"


def build_mirror_pick(bp):
    """Index 0 is the hall's own plane (Glass), i + 1 the imported glass MirrorTags[i]; BestIndex -1: no mirror in use.
    The imported glass keeps its shape and follows its door or moved furniture; only its material is swapped."""
    me = MIRROR_CLASS + ":"
    smc = u.StaticMeshComponent.static_class()

    # ResolveGlasses(Eye): the streamed actors' mesh components; a missing or unloaded one is looked up again while the eye
    # is within MIRROR_HOME of it (#3110: the visited flats lie 25-40 m from L1007); #3111: and its tint, if it has one
    fn = Fn(bp, "ResolveGlasses", [("Eye", VECTOR)])
    loop = fn.macro("ForEachLoop", Array=fn.get("MirrorTags"))
    index = out(loop, "Array Index")
    fn.cur = out(loop, "LoopBody")
    near = fn.f(M + "Less_DoubleDouble", A=fn.f(M + "Vector_Distance", V1=fn.params["Eye"], V2=get_at(fn, fn.get("MirrorCentres"), index)),
                B=MIRROR_HOME)
    fn.cur, _ = fn.branch(near)
    steps = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(steps))
    for then, tags, comps, wanted in (("Then_0", "MirrorTags", "MirrorGlass", None), ("Then_1", "MirrorTintTags", "MirrorTint", True)):
        fn.cur = out(steps, then)
        tag = out(loop, "Array Element") if wanted is None else get_at(fn, fn.get(tags), index)
        missing = fn.f(M + "Not_PreBool", A=fn.f(VALID, Object=get_at(fn, fn.get(comps), index)))
        if wanted:
            missing = fn.all(missing, fn.f(M + "NotEqual_NameName", A=tag, B="None"))
        fn.cur, _ = fn.branch(missing)
        found = out(fn.exec_call("GameplayStatics:GetAllActorsWithTag", Tag=tag), "OutActors")
        fn.cur, _ = fn.branch(fn.f(A + "Array_IsValidIndex", TargetArray=found, IndexToTest=0))
        comp = cast(fn, fn.f("Actor:GetComponentByClass", self_=get_at(fn, found, 0), ComponentClass="/Script/Engine.StaticMeshComponent"), smc)
        fn.exec_call(A + "Array_Set", TargetArray=fn.get(comps), Index=index, Item=comp, bSizeToFit=True)
    BP.compile_blueprint(bp)

    # ResolveWhenDue(Delta, Eye): once a second
    fn = Fn(bp, "ResolveWhenDue", [("Delta", REAL), ("Eye", VECTOR)])
    fn.set("SinceResolve", fn.f(M + "Add_DoubleDouble", A=fn.get("SinceResolve"), B=fn.params["Delta"]))
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.get("SinceResolve"), B=1.0))
    fn.set("SinceResolve", 0.0)
    fn.exec_call(me + "ResolveGlasses", Eye=fn.params["Eye"])
    fn.finish()
    BP.compile_blueprint(bp)

    # Consider(...): keep the glass when it is the best so far (in front of it, not facing away; near and head-on wins)
    fn = Fn(bp, "Consider", [("Index", INT), ("Centre", VECTOR), ("Normal", VECTOR), ("Eye", VECTOR), ("Forward", VECTOR)])
    away = fn.f(M + "Subtract_VectorVector", A=fn.params["Eye"], B=fn.params["Centre"])
    distance = fn.f(M + "VSize", A=away)
    facing = fn.f(M + "Divide_DoubleDouble", A=fn.f(M + "Dot_VectorVector", A=away, B=fn.params["Forward"]),
                  B=fn.f(M + "FMax", A=distance, B=1.0))  # -1 = looking straight at it
    score = fn.f(M + "Multiply_DoubleDouble", A=distance, B=fn.f(M + "Add_DoubleDouble", A=facing, B=2.0))
    storey = fn.f(M + "Abs", A=fn.f(M + "BreakVector", pin="Z", InVec=away))
    less = lambda a, b: fn.f(M + "Less_DoubleDouble", A=a, B=b)  # noqa: E731
    fn.cur, _ = fn.branch(fn.all(
        less(distance, MIRROR_REACH), less(storey, MIRROR_STOREY), less(facing, 0.0), less(score, fn.get("BestScore")),
        fn.f(M + "Greater_DoubleDouble", A=fn.f(M + "Dot_VectorVector", A=away, B=fn.params["Normal"]), B=0.0)))
    fn.set("BestScore", score)
    fn.set("BestIndex", fn.params["Index"])
    fn.set("BestCentre", fn.params["Centre"])
    fn.set("BestNormal", fn.params["Normal"])
    fn.finish()
    BP.compile_blueprint(bp)

    # PickMirror(Eye, Forward): with none in reach the capture stays at the hall glass (not rendered)
    fn = Fn(bp, "PickMirror", [("Eye", VECTOR), ("Forward", VECTOR)])
    view = {"Eye": fn.params["Eye"], "Forward": fn.params["Forward"]}
    fn.set("BestScore", 1e9)
    fn.set("BestIndex", -1)
    fn.set("BestCentre", fn.f("Actor:K2_GetActorLocation"))
    fn.set("BestNormal", fn.f("Actor:GetActorForwardVector"))
    fn.exec_call(me + "Consider", Index=0, Centre=fn.f("Actor:K2_GetActorLocation"), Normal=fn.f("Actor:GetActorForwardVector"), **view)
    loop = fn.macro("ForEachLoop", Array=fn.get("MirrorGlass"))
    index = out(loop, "Array Index")
    fn.cur = out(loop, "LoopBody")
    fn.cur, _ = fn.branch(fn.f(VALID, Object=out(loop, "Array Element")))
    place = fn.f("SceneComponent:K2_GetComponentToWorld", self_=out(loop, "Array Element"))
    fn.exec_call(me + "Consider", Index=fn.f(M + "Add_IntInt", A=index, B=1),
                 Centre=fn.f(M + "TransformLocation", T=place, Location=get_at(fn, fn.get("MirrorFronts"), index)),
                 Normal=fn.f(M + "TransformDirection", T=place, Direction=get_at(fn, fn.get("MirrorNormals"), index)), **view)
    BP.compile_blueprint(bp)

    # Activate(): hand the live picture to BestIndex, and the previous imported glass its own material back. #3111: a tinted
    # glass (SKOGSGRÄNSEN) keeps its own material; its tint (M_LundenMirrorTint, build_materials.py) shows the picture
    # through it while its Live parameter is 1, and the tint is the component whose rendering decides the capture.
    fn = Fn(bp, "Activate", [])
    fn.cur, _ = fn.branch(fn.f(M + "NotEqual_IntInt", A=fn.get("BestIndex"), B=fn.get("ActiveIndex")))
    steps = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(steps))
    fn.cur = out(steps, "Then_0")
    fn.cur, _ = fn.branch(fn.f(M + "Greater_IntInt", A=fn.get("ActiveIndex"), B=0))
    fn.cur, _ = fn.branch(fn.f(VALID, Object=fn.get("ActiveGlass")))
    tinted, plain = fn.branch(fn.get("ActiveTinted"))
    fn.cur = tinted
    mid = out(fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=fn.get("ActiveGlass"), ElementIndex=0, OptionalName="None"))
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=mid, ParameterName="Live", Value=0.0)
    fn.cur = plain
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=fn.get("ActiveGlass"), ElementIndex=0, Material=fn.get("ActiveFallback"))
    fn.cur = out(steps, "Then_1")
    fn.set("ActiveIndex", fn.get("BestIndex"))
    fn.set("Burst", MIRROR_BURST)
    fn.exec_call("SceneComponent:SetVisibility", self_=fn.get("Glass"), bNewVisibility=fn.f(M + "EqualEqual_IntInt", A=fn.get("BestIndex"), B=0))
    fn.set("ActiveGlass", fn.get("Glass"))
    fn.set("ActiveTinted", False)
    fn.cur, _ = fn.branch(fn.f(M + "Greater_IntInt", A=fn.get("BestIndex"), B=0))
    row = fn.f(M + "Subtract_IntInt", A=fn.get("BestIndex"), B=1)
    tint = get_at(fn, fn.get("MirrorTint"), row)
    tinted, plain = fn.branch(fn.f(VALID, Object=tint))
    fn.cur = tinted
    fn.set("ActiveGlass", tint)
    fn.set("ActiveTinted", True)
    mid = out(fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=tint, ElementIndex=0, OptionalName="None"))
    fn.exec_call("MaterialInstanceDynamic:SetTextureParameterValue", self_=mid, ParameterName="Reflection", Value=fn.get("MirrorTarget"))
    fn.exec_call("MaterialInstanceDynamic:SetScalarParameterValue", self_=mid, ParameterName="Live", Value=1.0)
    fn.cur = plain
    fn.set("ActiveGlass", get_at(fn, fn.get("MirrorGlass"), row))
    fn.set("ActiveFallback", fn.f("PrimitiveComponent:GetMaterial", self_=fn.get("ActiveGlass"), ElementIndex=0))
    fn.exec_call("PrimitiveComponent:SetMaterial", self_=fn.get("ActiveGlass"), ElementIndex=0, Material=fn.get("MirrorMid"))
    compiled(bp, MIRROR_PICK)


def build_mirror_motion(bp):
    pawn_ref = BP.get_object_reference_type(u.Pawn.static_class())
    fn = Fn(bp, "RestTransform", [("Pawn", pawn_ref)],
            [("Active", BOOL), ("Settled", BOOL), ("Feet", VECTOR), ("Yaw", REAL), ("Pose", INT)])
    pawn = fn.params["Pawn"]
    valid_node = "/Script/Engine.KismetSystemLibrary:IsValid"
    rest = fn.f("Actor:GetComponentByClass", self_=pawn, ComponentClass=REST_CLASS)
    net = fn.f("Actor:GetComponentByClass", self_=pawn, ComponentClass=NETWORK_CLASS)
    has_rest, no_rest = fn.branch(fn.all(fn.f(valid_node, Object=rest), fn.f(valid_node, Object=net)))
    fn.cur = no_rest
    fn.finish(Active=False)
    fn.cur = has_rest
    rest = cast(fn, rest, u.load_class(None, REST_CLASS))
    net = cast(fn, net, u.load_class(None, NETWORK_CLASS))
    spot = other_get(fn, rest, "Spot", REST_CLASS)
    bases = other_get(fn, net, "RootBases", NETWORK_CLASS)
    offsets = other_get(fn, net, "RootOffsets", NETWORK_CLASS)
    headings = other_get(fn, rest, "SpotYaw", REST_CLASS)
    lies = other_get(fn, rest, "SpotLie", REST_CLASS)
    valid = fn.all(*(fn.f(A + "Array_IsValidIndex", TargetArray=array, IndexToTest=spot)
                     for array in (bases, offsets, headings, lies)))
    ready, not_ready = fn.branch(valid)
    fn.cur = not_ready
    fn.finish(fresh=True, Active=False)
    fn.cur = ready
    height = other_get(fn, fn.get("Avatar"), "HeightScale", AVATAR_CLASS)
    feet = fn.f(M + "Add_VectorVector", A=get_at(fn, bases, spot),
                B=fn.f(M + "Multiply_VectorFloat", A=get_at(fn, offsets, spot), B=height))
    # #2669: pose 3 (the long sit, #1237) where the web stretches the legs out (measurements spawn.restLegsUp)
    long_sit = fn.f(A + "Array_Contains", TargetArray=fn.get("LongSitSpots"), ItemToFind=spot)
    pose = fn.f(M + "SelectInt", A=2, B=fn.f(M + "SelectInt", A=3, B=1, bPickA=long_sit), bPickA=get_at(fn, lies, spot))
    settled = fn.f(M + "GreaterEqual_DoubleDouble", A=other_get(fn, rest, "Alpha", REST_CLASS), B=1)
    fn.finish(fresh=True, Active=True, Settled=settled, Feet=feet, Yaw=get_at(fn, headings, spot), Pose=pose)
    compiled(bp, ["RestTransform"])


def build_first_person_rest(bp, avatar_cls):
    me = MIRROR_CLASS + ":"
    component_ref = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
    fn = Fn(bp, "HideRestUpperBody", [("Mesh", component_ref)])
    mesh = fn.params["Mesh"]
    valid_node = "/Script/Engine.KismetSystemLibrary:IsValid"
    fn.cur, _ = fn.branch(fn.f(valid_node, Object=mesh))
    fn.exec_call("PrimitiveComponent:SetHiddenInSceneCapture", self_=mesh, bValue=True)
    for bone in ("head", "shoulderL", "shoulderR"):
        fn.exec_call("SkinnedMeshComponent:HideBoneByName", self_=mesh, BoneName=bone, PhysBodyOption="PBO_None")
    fn.finish()
    BP.compile_blueprint(bp)

    fn = Fn(bp, "PrepareRestBody", [("Pawn", BP.get_object_reference_type(u.Pawn.static_class()))])
    have, spawn = fn.branch(fn.f(valid_node, Object=fn.get("FirstPersonRest")))
    fn.cur = spawn
    body = spawn_avatar(fn, avatar_cls)
    fn.exec_call("Actor:SetActorHiddenInGame", self_=body, bNewHidden=True)
    # #2669: the own body walks with the player now: it must never catch the player's use/focus ray or capsule
    fn.exec_call("Actor:SetActorEnableCollision", self_=body, bNewActorEnableCollision=False)
    fn.exec_call("Actor:SetOwner", self_=body, NewOwner=fn.params["Pawn"])
    other_set(fn, other_get(fn, body, "Look", AVATAR_CLASS), "IsOwnBody", COMPONENT_CLASS, True)
    fn.set("FirstPersonRest", body)
    fn.finish()
    fn.cur = have
    fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    fn = Fn(bp, "DressRestBody", [], [("Ready", BOOL)])
    target = fn.get("FirstPersonRest")
    target_look = other_get(fn, target, "Look", AVATAR_CLASS)
    code = other_get(fn, fn.get("Avatar"), "LookCode", AVATAR_CLASS)
    avatar_code = other_get(fn, target, "LookCode", AVATAR_CLASS)
    same = fn.f(S + "EqualEqual_StrStr", A=code, B=avatar_code)
    unchanged, changed = fn.branch(fn.all(same, fn.f(valid_node, Object=other_get(fn, target_look, "Figure", COMPONENT_CLASS))))
    fn.cur = unchanged
    fn.finish(Ready=True)
    fn.cur = changed
    applied = fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=target_look, Code=code)
    ready, failed = fn.branch(out(applied, "Applied"))
    fn.cur = failed
    fn.finish(fresh=True, Ready=False)
    fn.cur = ready
    fn.set("SelfTorsoHidden", False)  # #2669: fresh pieces show their torso until SetSelfTorso hides it
    fn.exec_call(me + "HideRestUpperBody", Mesh=other_get(fn, target_look, "Figure", COMPONENT_CLASS))
    pieces = fn.macro("ForEachLoop", Array=other_get(fn, target_look, "PieceComps", COMPONENT_CLASS))
    fn.cur = out(pieces, "LoopBody")
    fn.exec_call(me + "HideRestUpperBody", Mesh=out(pieces, "Array Element"))
    fn.cur = out(pieces, "Completed")
    fn.finish(fresh=True, Ready=True)
    BP.compile_blueprint(bp)

    # #2669: sitting and standing the own camera sees the lap and legs, not the inside of the shirt: the web clips the
    # chest with an inner near plane (src/avatarselfview.js), Unreal hides the web rig's torso subtree (chest, arms, head;
    # the legs hang from the hips). Lying keeps #2348's view: only head and arms hidden. Applied only on change.
    fn = Fn(bp, "SetSelfTorso", [("Hide", BOOL)])
    fn.cur, _ = fn.branch(fn.f(M + "NotEqual_BoolBool", A=fn.params["Hide"], B=fn.get("SelfTorsoHidden")))
    fn.set("SelfTorsoHidden", fn.params["Hide"])
    look = other_get(fn, fn.get("FirstPersonRest"), "Look", AVATAR_CLASS)
    loop = fn.macro("ForEachLoop", Array=other_get(fn, look, "PieceComps", COMPONENT_CLASS))
    for body in ("loop", "figure"):
        if body == "loop":
            fn.cur = out(loop, "LoopBody")
            mesh = out(loop, "Array Element")
        else:
            fn.cur = out(loop, "Completed")
            mesh = other_get(fn, look, "Figure", COMPONENT_CLASS)
        hide, show = fn.branch(fn.params["Hide"])
        fn.cur = hide
        fn.exec_call("SkinnedMeshComponent:HideBoneByName", self_=mesh, BoneName="torso", PhysBodyOption="PBO_None")
        hidden_end = fn.cur
        fn.cur = show
        fn.exec_call("SkinnedMeshComponent:UnHideBoneByName", self_=mesh, BoneName="torso")
        for bone in ("head", "shoulderL", "shoulderR"):
            fn.exec_call("SkinnedMeshComponent:HideBoneByName", self_=mesh, BoneName=bone, PhysBodyOption="PBO_None")
        if body == "figure":
            fn.finish(fresh=True)
            fn.cur = hidden_end
            fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # ShowWholeSelf(Show): #3210 the reaction camera sees our whole body (src/main.js ghosts.showSelf): the head, the
    # shoulders and the torso shown; afterwards the first-person hiding comes back (SetSelfTorso applies again)
    fn = Fn(bp, "ShowWholeSelf", [("Show", BOOL)])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "NotEqual_BoolBool", A=fn.params["Show"], B=fn.get("SelfAllShown")),
                                 fn.f(valid_node, Object=fn.get("FirstPersonRest"))))
    fn.set("SelfAllShown", fn.params["Show"])
    fn.set("SelfTorsoHidden", False)
    look = other_get(fn, fn.get("FirstPersonRest"), "Look", AVATAR_CLASS)
    loop = fn.macro("ForEachLoop", Array=other_get(fn, look, "PieceComps", COMPONENT_CLASS))
    for body in ("loop", "figure"):
        if body == "loop":
            fn.cur = out(loop, "LoopBody")
            mesh = out(loop, "Array Element")
        else:
            fn.cur = out(loop, "Completed")
            mesh = other_get(fn, look, "Figure", COMPONENT_CLASS)
        show, hide = fn.branch(fn.params["Show"])
        fn.cur = show
        for bone in ("torso", "head", "shoulderL", "shoulderR"):
            fn.exec_call("SkinnedMeshComponent:UnHideBoneByName", self_=mesh, BoneName=bone)
        fn.exec_call("PrimitiveComponent:SetHiddenInSceneCapture", self_=mesh, bValue=False)
        shown_end = fn.cur
        fn.cur = hide
        fn.exec_call(me + "HideRestUpperBody", Mesh=mesh)
        if body == "figure":
            fn.finish(fresh=True)
            fn.cur = shown_end
            fn.finish(fresh=True)
    BP.compile_blueprint(bp)

    # #2669: the same first-person body sits, lies (#2348) and, rooted behind the eye, stands and walks (#2145)
    fn = Fn(bp, "UpdateRestBody", [("Pawn", BP.get_object_reference_type(u.Pawn.static_class())),
                                  ("Visible", BOOL), ("Feet", VECTOR), ("Yaw", REAL), ("Pose", INT),
                                  ("Speed", REAL), ("Crouch", REAL)])
    show, hide = fn.branch(fn.params["Visible"])
    fn.cur = hide
    fn.cur, _ = fn.branch(fn.f(valid_node, Object=fn.get("FirstPersonRest")))
    fn.exec_call("Actor:SetActorHiddenInGame", self_=fn.get("FirstPersonRest"), bNewHidden=True)
    fn.finish()
    fn.cur = show
    fn.exec_call(me + "PrepareRestBody", Pawn=fn.params["Pawn"])
    dressed = fn.exec_call(me + "DressRestBody")
    fn.cur, _ = fn.branch(out(dressed, "Ready"))
    body = fn.get("FirstPersonRest")
    # #2995: the own body in a hug or a kiss turns to the partner and steps in, as the mirror image (EmbraceOffset)
    held = fn.exec_call(COMPONENT_CLASS + ":EmbraceOffset", self_=other_get(fn, body, "Look", AVATAR_CLASS),
                        Feet=fn.params["Feet"], Yaw=fn.params["Yaw"])
    fn.exec_call("Actor:K2_SetActorLocationAndRotation", self_=body, NewLocation=out(held, "OutFeet"),
                 NewRotation=fn.f(M + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=out(held, "OutYaw")), bSweep=False, bTeleport=True)
    fn.exec_call(AVATAR_CLASS + ":SetMotion", self_=body, InSpeed=fn.params["Speed"], InCrouch=fn.params["Crouch"],
                 InAirborne=False, InPose=fn.params["Pose"])
    # #2671: keep own body's weather, outerwear and breath in lockstep with the mirror avatar
    self_look = other_get(fn, body, "Look", AVATAR_CLASS)
    mirror_look = other_get(fn, fn.get("Avatar"), "Look", AVATAR_CLASS)
    snap = fn.call(COMPONENT_CLASS + ":GetSyncState", self_=mirror_look)
    fn.exec_call(
        COMPONENT_CLASS + ":SyncSelfState", self_=self_look,
        InWet=out(snap, "OutWet"), InSnow=out(snap, "OutSnow"),
        InOutdoors=out(snap, "OutOutdoors"), InOuterWorn=out(snap, "OutOuterWorn"),
        InHeat=out(snap, "OutHeat"), InFlush=out(snap, "OutFlush"), InSheen=out(snap, "OutSheen"),
        InPhase=out(snap, "OutPhase"), InDrive=out(snap, "OutDrive"),
        InChest=out(snap, "OutChest"), InBelly=out(snap, "OutBelly"),
        InShoulder=out(snap, "OutShoulder"), InLeanDeg=out(snap, "OutLeanDeg"),
    )
    ow_now = other_get(fn, self_look, "OuterWorn", COMPONENT_CLASS)
    ow_seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(ow_seq))
    fn.cur = out(ow_seq, "Then_0")
    ow_diff, _ = fn.branch(fn.f(M + "NotEqual_BoolBool", A=ow_now, B=fn.get("SelfLastOuterWorn")))
    fn.cur = ow_diff
    fn.set("SelfLastOuterWorn", ow_now)
    fn.set("SelfTorsoHidden", False)
    fn.exec_call(me + "HideRestUpperBody", Mesh=other_get(fn, self_look, "Figure", COMPONENT_CLASS))
    ow_loop = fn.macro("ForEachLoop", Array=other_get(fn, self_look, "PieceComps", COMPONENT_CLASS))
    fn.cur = out(ow_loop, "LoopBody")
    fn.exec_call(me + "HideRestUpperBody", Mesh=out(ow_loop, "Array Element"))
    fn.cur = out(ow_seq, "Then_1")
    fn.exec_call(me + "SetSelfTorso", Hide=fn.all(fn.f(M + "NotEqual_IntInt", A=fn.params["Pose"], B=2),
                                                  fn.f(M + "Not_PreBool", A=seen_from_outside(fn))))
    fn.exec_call(me + "ShowWholeSelf", Show=seen_from_outside(fn))  # #3210
    fn.exec_call("Actor:SetActorHiddenInGame", self_=body, bNewHidden=False)
    fn.finish(fresh=True)
    compiled(bp, ["HideRestUpperBody", "PrepareRestBody", "DressRestBody", "SetSelfTorso", "ShowWholeSelf", "UpdateRestBody"])


def seen_from_outside(fn):
    """The reaction camera (#3210), the fall off a bicycle (#3486), the jetpack's flight (#3475), the e-scooter's jump (#3537) or our death (#3476): the whole own body shows, on our feet."""
    return fn.any(fn.get("ReactCamOn"), fn.get("CrashOn"), fn.get("FlightShown"), fn.get("JumpSeen"), fn.get("DeathOn"))


def build_own_embrace(bp):
    """#2995: the player's own figures in a hug or a kiss the room accepted (src/ghosts.js startHug / startKiss on selfGhost,
    the mirror image and the first-person body): StartOwnEmbrace(Toward, Kiss, Reach) starts it on both looks (they do not
    move their actors: Update places them through EmbraceOffset), StopOwnEmbrace() lets go early (updateHugs)."""
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    me = MIRROR_CLASS + ":"
    valid_node = "/Script/Engine.KismetSystemLibrary:IsValid"

    # StartReactCam(): #3210 src/main.js startReactionCam: the camera glides REACT_CAM.ease s out to `dist` in front of us
    # (`side` to the right, a little above the aim) and looks back at our body (1.35 m over the feet standing, 0.95
    # seated) for the reaction; Update glides it back as the reaction ends
    fn = Fn(bp, "StartReactCam", [])
    pawn = fn.f("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    pc = fn.f("GameplayStatics:GetPlayerController", PlayerIndex=0)
    fn.cur, _ = fn.branch(fn.all(fn.f(valid_node, Object=pawn), fn.f(valid_node, Object=pc)))
    made, spawn = fn.branch(fn.f(valid_node, Object=fn.get("ReactCam")))
    fn.cur = spawn
    names = [str(n) for n in fn.g.list_available_nodes([])]
    node = fn.place(fn.g.create_node_from_name(next(n for n in names if n.replace(" ", "").lower().endswith("spawnactorfromclass")),
                                               u.Vector2D(0, 0), []))
    fn.wire(node, {"Class": "/Script/Engine.CameraActor", "SpawnTransform": fn.f(M + "MakeTransform", Scale="1,1,1")})
    fn.then(node)
    fn.set("ReactCam", out(node, "ReturnValue"))
    joined = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(joined))
    link(made, BP.find_execute_pin(joined))
    fn.cur = out(joined, "Then_0")
    rest = fn.exec_call(me + "RestTransform", Pawn=pawn)
    seated = out(rest, "Active")
    yaw = fn.f(M + "SelectFloat", A=out(rest, "Yaw"), B=fn.f(M + "BreakRotator", pin="Yaw", InRot=fn.f("Pawn:GetControlRotation", self_=pawn)),
               bPickA=seated)
    feet = fn.f(M + "SelectVector", A=out(rest, "Feet"), B=fn.f("Pawn:GetNavAgentLocation", self_=pawn), bPickA=seated)
    turn = fn.f(M + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw)
    aim = fn.f(M + "Add_VectorVector", A=feet, B=fn.f(M + "MakeVector", X=0.0, Y=0.0,
                                                     Z=fn.f(M + "SelectFloat", A=95.0, B=135.0, bPickA=seated)))
    at = fn.f(M + "Add_VectorVector", A=aim, B=fn.f(M + "Add_VectorVector",
              A=fn.f(M + "Multiply_VectorFloat", A=fn.f(M + "GetForwardVector", InRot=turn),
                     B=fn.f("KismetSystemLibrary:MakeLiteralDouble", Value=130.0)),  # #3265: a literal B is dropped (#3208)
              B=fn.f(M + "Add_VectorVector", A=fn.f(M + "Multiply_VectorFloat", A=fn.f(M + "GetRightVector", InRot=turn),
                                                                     B=fn.f("KismetSystemLibrary:MakeLiteralDouble", Value=25.0)),
                     B="0,0,6")))
    fn.exec_call("Actor:K2_SetActorLocationAndRotation", self_=fn.get("ReactCam"), NewLocation=at,
                 NewRotation=fn.f(M + "FindLookAtRotation", Start=at, Target=aim), bSweep=False, bTeleport=True)
    fn.exec_call("CameraComponent:SetFieldOfView", self_=other_get(fn, fn.get("ReactCam"), "CameraComponent", "/Script/Engine.CameraActor"),
                 InFieldOfView=fn.f("PlayerCameraManager:GetFOVAngle", self_=fn.f("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)))
    fn.exec_call("PlayerController:SetViewTargetWithBlend", self_=pc, NewViewTarget=fn.get("ReactCam"),
                 BlendTime=float(REACT_CAM_EASE), BlendFunc="VTBlend_EaseInOut", BlendExp=2.0)
    fn.set("ReactCamOn", True)
    fn.finish()
    BP.compile_blueprint(bp)

    for name, params in (("StartOwnEmbrace", [("Toward", VECTOR), ("Kiss", BOOL), ("Reach", REAL)]), ("StopOwnEmbrace", []),
                         ("StartOwnReact", [("Kind", BP.get_basic_type_by_name("int"))]),
                         ("StartOwnDance", [("Kind", BP.get_basic_type_by_name("int"))])):
        fn = Fn(bp, name, params)
        fn.local("Looks", BP.get_array_type(BP.get_object_reference_type(u.load_class(None, COMPONENT_CLASS))))
        if name == "StartOwnReact":
            fn.exec_call(me + "StartReactCam")  # #3210
        mirror = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
        fn.exec_call(A + "Array_Add", TargetArray=fn.lget("Looks"), NewItem=mirror)
        seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
        link(fn.cur, BP.find_execute_pin(seq))
        fn.cur = out(seq, "Then_0")
        fn.cur, _ = fn.branch(fn.f(valid_node, Object=fn.get("FirstPersonRest")))
        fn.exec_call(A + "Array_Add", TargetArray=fn.lget("Looks"), NewItem=other_get(fn, fn.get("FirstPersonRest"), "Look", AVATAR_CLASS))
        fn.cur = out(seq, "Then_1")
        loop = fn.macro("ForEachLoop", Array=fn.lget("Looks"))
        fn.cur = out(loop, "LoopBody")
        look = out(loop, "Array Element")
        if name == "StopOwnEmbrace":
            fn.exec_call(COMPONENT_CLASS + ":StopEmbrace", self_=look)
        elif name == "StartOwnReact":  # #2996: our own BIO reaction on the mirror image and the first-person body
            fn.exec_call(COMPONENT_CLASS + ":StartReact", self_=look, Kind=fn.params["Kind"])
        elif name == "StartOwnDance":  # #3026: our own dance (BP_LundenDj; 0 stops)
            fn.exec_call(COMPONENT_CLASS + ":StartDance", self_=look, Kind=fn.params["Kind"])
        else:
            kiss, hug = fn.branch(fn.params["Kiss"])
            fn.cur = kiss
            fn.exec_call(COMPONENT_CLASS + ":StartKiss", self_=look, Toward=fn.params["Toward"], Moves=False, Reach=fn.params["Reach"])
            fn.cur = hug
            fn.exec_call(COMPONENT_CLASS + ":StartHug", self_=look, Toward=fn.params["Toward"], Moves=False)
    compiled(bp, ["StartReactCam", "StartOwnEmbrace", "StopOwnEmbrace", "StartOwnReact", "StartOwnDance"])


def build_mirror(looks):
    m = looks["mirror"]
    bp = blueprint(MIRROR, u.Actor)
    rest_functions = ("RestTransform", "HideRestUpperBody", "PrepareRestBody", "DressRestBody", "SetSelfTorso", "ShowWholeSelf",
                      "UpdateRestBody", "StartReactCam", "StartOwnEmbrace", "StopOwnEmbrace", "StartOwnReact", "StartOwnDance")
    remove_functions(bp, ("SelfAvatar", "FitTarget", "Setup", "Update") + MIRROR_PICK + rest_functions + (peer_held.MIRROR_FUNCTION,) + peer_held.MIRROR_EXTRA + self_hit.FUNCTIONS + mirror_typing.FUNCTIONS + ride_crash.MIRROR_FUNCTIONS + flight_view.FUNCTIONS + jump_view.FUNCTIONS + death_scene.FUNCTIONS + ("Say",))
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    variables(bp, {"Glass": BP.get_object_reference_type(u.StaticMeshComponent),
                   "Capture": BP.get_object_reference_type(u.SceneCaptureComponent2D),
                   "Avatar": BP.get_object_reference_type(avatar_cls), "FirstPersonRest": BP.get_object_reference_type(avatar_cls),
                   "GlassWidth": REAL, "GlassHeight": REAL, "SelfTorsoHidden": BOOL, "SelfLastOuterWorn": BOOL,
                   # #3210: the reaction camera (src/main.js startReactionCam) and our whole body shown meanwhile
                   "CrashOn": BOOL, "FlightShown": BOOL, "JumpSeen": BOOL, "DeathOn": BOOL,  # #3486 (ride_crash.py), #3475 (flight_view.py), #3537 (jump_view.py), #3476 (death_scene.py)
                   "ReactCam": BP.get_object_reference_type(u.CameraActor), "ReactCamOn": BOOL, "SelfAllShown": BOOL,
                   "LongSitSpots": INTS,
                   "Reflected": VECTOR,
                   # #2904: the other glasses and the one in use (build_mirror_pick)
                   "MirrorTags": BP.get_array_type(BP.get_basic_type_by_name("name")), "MirrorFronts": BP.get_array_type(VECTOR),
                   "MirrorNormals": BP.get_array_type(VECTOR),
                   "MirrorGlass": BP.get_array_type(BP.get_object_reference_type(u.StaticMeshComponent)),
                   # #3110: each glass' world centre (looked up near it); #3111: a tinted glass' tint ("None": none) and the one in use
                   "MirrorCentres": BP.get_array_type(VECTOR), "MirrorTintTags": BP.get_array_type(BP.get_basic_type_by_name("name")),
                   "MirrorTint": BP.get_array_type(BP.get_object_reference_type(u.StaticMeshComponent)), "ActiveTinted": BOOL,
                   "MirrorMid": BP.get_object_reference_type(u.MaterialInstanceDynamic),
                   "ActiveGlass": BP.get_object_reference_type(u.StaticMeshComponent),
                   "ActiveFallback": BP.get_object_reference_type(u.MaterialInterface),
                   "BestScore": REAL, "BestIndex": INT, "BestCentre": VECTOR, "BestNormal": VECTOR,
                   "ActiveIndex": INT, "Burst": INT, "SinceResolve": REAL,
                   # #3317: where the last capture was taken from, and the frame parity of a still view
                   "CapturedAt": VECTOR, "CapturedDir": VECTOR, "CaptureOdd": BOOL,
                   # #3137: the capture's target, fitted by FitTarget
                   "MirrorTarget": BP.get_object_reference_type(u.TextureRenderTarget2D)})
    BP.compile_blueprint(bp)
    self_avatar(bp)
    BP.compile_blueprint(bp)
    build_mirror_motion(bp)
    build_first_person_rest(bp, avatar_cls)
    build_own_embrace(bp)
    build_mirror_pick(bp)
    held_meshes = peer_held.import_meshes()  # #2348
    peer_held.mirror_component(bp)
    peer_held.install_mirror(bp, AVATAR_CLASS.rsplit(".", 1)[0], COMPONENT)
    peer_held.paint_step(bp)  # (after install_mirror, which makes the held variables)
    peer_held.weapon_step(bp)
    self_hit.install(bp, MIRROR_CLASS, AVATAR_CLASS.rsplit(".", 1)[0], COMPONENT)  # #2348 (after install_mirror: SwingSw)
    mirror_typing.install(bp, MIRROR_CLASS, AVATAR_CLASS.rsplit(".", 1)[0])  # #2348
    ride_crash.mirror(bp)  # #3486: StartOwnCrash, CrashStep
    death_scene.install(bp)  # #3476: DeathStep
    flight_view.install(bp, MIRROR_CLASS + ":")  # #3475: FlightStep
    jump_view.install(bp)  # #3537: RideJump
    me = MIRROR_CLASS + ":"

    # FitTarget(): #3137 the capture's target follows the viewport and the graphics level (MIRROR_FULL_LEVEL); a viewport
    # that is not sized yet (0 x 0 at a packaged game's BeginPlay, or minimised) keeps the last size
    fn = Fn(bp, "FitTarget", [])
    view = fn.f("/Script/UMG.WidgetLayoutLibrary:GetViewportSize")
    gus = out(fn.exec_call("GameUserSettings:GetGameUserSettings"))  # (impure: on the exec chain, or the compiler prunes it)
    level = fn.f("GameUserSettings:GetOverallScalabilityLevel", self_=gus)
    low = fn.all(fn.f(M + "GreaterEqual_IntInt", A=level, B=0), fn.f(M + "Less_IntInt", A=level, B=MIRROR_FULL_LEVEL))
    scale = fn.f(M + "SelectFloat", A=MIRROR_LOW_SCALE, B=1.0, bPickA=low)
    fit = lambda c: fn.f(M + "Max", A=fn.f(M + "FTrunc", A=fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "BreakVector2D", pin=c, InVec=view), B=scale)), B=MIRROR_MIN_PX)  # noqa: E731
    sized = fn.all(fn.f(M + "GreaterEqual_DoubleDouble", A=fn.f(M + "BreakVector2D", pin="X", InVec=view), B=1.0),
                   fn.f(M + "GreaterEqual_DoubleDouble", A=fn.f(M + "BreakVector2D", pin="Y", InVec=view), B=1.0))
    fn.cur, _ = fn.branch(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("MirrorTarget")))
    # (the target's own size, not a remembered one: whatever resized it last)
    rt2d = "/Script/Engine.TextureRenderTarget2D"
    changed = fn.any(fn.f(M + "NotEqual_IntInt", A=fit("X"), B=other_get(fn, fn.get("MirrorTarget"), "SizeX", rt2d)),
                     fn.f(M + "NotEqual_IntInt", A=fit("Y"), B=other_get(fn, fn.get("MirrorTarget"), "SizeY", rt2d)))
    fn.cur, _ = fn.branch(fn.all(sized, changed))
    fn.exec_call("KismetRenderingLibrary:ResizeRenderTarget2D", TextureRenderTarget=fn.get("MirrorTarget"), Width=fit("X"), Height=fit("Y"))
    fn.finish()
    BP.compile_blueprint(bp)

    # Setup(): the glass (a plane facing the actor's +X), its render target and the capture with a clip plane at the glass
    fn = Fn(bp, "Setup", [])
    root = fn.f("Actor:K2_GetRootComponent")
    add = fn.exec_call("Actor:AddComponentByClass", Class="/Script/Engine.StaticMeshComponent", bManualAttachment=True,
                       RelativeTransform=fn.f(M + "MakeTransform", Scale="1,1,1"))
    glass = cast(fn, out(add, "ReturnValue"), u.StaticMeshComponent.static_class())
    fn.set("Glass", glass)
    fn.exec_call("SceneComponent:K2_AttachToComponent", self_=glass, Parent=root, SocketName="None", LocationRule="SnapToTarget",
                 RotationRule="SnapToTarget", ScaleRule="SnapToTarget", bWeldSimulatedBodies=False)
    fn.exec_call("StaticMeshComponent:SetStaticMesh", self_=glass, NewMesh="/Engine/BasicShapes/Plane.Plane")
    # the plane faces +Z: pitch -90 turns it to +X; its X (then up) is the glass height, Y the width (100 cm plane)
    fn.exec_call("SceneComponent:K2_SetRelativeRotation", self_=glass, NewRotation="-90,0,0", bSweep=False, bTeleport=True)
    fn.exec_call("SceneComponent:SetRelativeScale3D", self_=glass,
                 NewScale3D=fn.f(M + "MakeVector", X=fn.f(M + "Divide_DoubleDouble", A=fn.get("GlassHeight"), B=100.0),
                                 Y=fn.f(M + "Divide_DoubleDouble", A=fn.get("GlassWidth"), B=100.0), Z=1.0))
    fn.exec_call("PrimitiveComponent:SetCollisionEnabled", self_=glass, NewType="NoCollision")
    fn.exec_call("PrimitiveComponent:SetCastShadow", self_=glass, NewCastShadow=False)
    # (#3137: sized by FitTarget, below and before each capture)
    rt = fn.exec_call("KismetRenderingLibrary:CreateRenderTarget2D", Width=MIRROR_MIN_PX, Height=MIRROR_MIN_PX, Format="RTF_RGBA8")
    other_set(fn, out(rt), "TargetGamma", "/Script/Engine.TextureRenderTarget", 2.2)
    fn.set("MirrorTarget", out(rt))
    made = fn.exec_call("PrimitiveComponent:CreateDynamicMaterialInstance", self_=glass, ElementIndex=0,
                        SourceMaterial=MIRROR_MATERIAL + ".M_LundenMirror", OptionalName="None")
    fn.exec_call("MaterialInstanceDynamic:SetTextureParameterValue", self_=out(made), ParameterName="Reflection",
                 Value=out(rt))
    fn.set("MirrorMid", out(made))
    fn.set("ActiveGlass", glass)
    fn.set("ActiveIndex", -2)  # (none yet: the first Update picks)
    fn.set("SinceResolve", 1.0)
    fn.exec_call(A + "Array_Resize", TargetArray=fn.get("MirrorGlass"), Size=fn.f(A + "Array_Length", TargetArray=fn.get("MirrorTags")))
    fn.exec_call(A + "Array_Resize", TargetArray=fn.get("MirrorTint"), Size=fn.f(A + "Array_Length", TargetArray=fn.get("MirrorTags")))
    add2 = fn.exec_call("Actor:AddComponentByClass", Class="/Script/Engine.SceneCaptureComponent2D", bManualAttachment=False,
                        RelativeTransform=fn.f(M + "MakeTransform", Scale="1,1,1"))
    cap = cast(fn, out(add2, "ReturnValue"), u.SceneCaptureComponent2D.static_class())
    fn.set("Capture", cap)
    sc = "/Script/Engine.SceneCaptureComponent2D"
    other_set(fn, cap, "TextureTarget", sc, out(rt))
    other_set(fn, cap, "bCaptureEveryFrame", "/Script/Engine.SceneCaptureComponent", False)
    other_set(fn, cap, "bCaptureOnMovement", "/Script/Engine.SceneCaptureComponent", False)
    # #2904/#2948: indoors the light is a post-process material (build_window_light.py M_LundenWindowDaylight, on the sky's
    # Weather component; the game has no Lumen at any level). The default source, SceneColorHDR, is copied before any
    # post-processing, and without a view state Unreal skips every post-process material: the room came out black.
    # So the capture takes the displayed picture, as render_view and the report's and bestiary's cameras do.
    other_set(fn, cap, "CaptureSource", "/Script/Engine.SceneCaptureComponent", "SCS_FinalColorLDR")
    other_set(fn, cap, "bAlwaysPersistRenderingState", "/Script/Engine.SceneCaptureComponent", True)
    other_set(fn, cap, "bEnableClipPlane", sc, True)
    fn.set("Avatar", out(fn.exec_call(me + "SelfAvatar"), "Avatar"))
    fn.exec_call(me + "FitTarget")
    fn.finish()
    BP.compile_blueprint(bp)

    # Update(Delta): the figure stands where the player stands; the capture is the player's camera reflected in the glass
    fn = Fn(bp, "Update", [("Delta", REAL)])
    pawn = fn.f("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    ok, _ = fn.branch(fn.all(fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=pawn),
                             fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Avatar")),
                             fn.f("/Script/Engine.KismetSystemLibrary:IsValid", Object=fn.get("Capture"))))
    fn.cur = ok
    yaw = fn.f(M + "BreakRotator", pin="Yaw", InRot=fn.f("Pawn:GetControlRotation", self_=pawn))
    rest = fn.exec_call(me + "RestTransform", Pawn=pawn)
    active = out(rest, "Active")
    feet = fn.f(M + "SelectVector", A=out(rest, "Feet"), B=fn.f("Pawn:GetNavAgentLocation", self_=pawn), bPickA=active)
    body_yaw = fn.f(M + "SelectFloat", A=out(rest, "Yaw"), B=yaw, bPickA=active)
    pose = fn.f(M + "SelectInt", A=out(rest, "Pose"), B=0, bPickA=active)
    # #2995: in a hug or a kiss the mirror image turns to the partner and steps in (BPC_LundenLook.EmbraceOffset)
    held = fn.exec_call(COMPONENT_CLASS + ":EmbraceOffset", self_=other_get(fn, fn.get("Avatar"), "Look", AVATAR_CLASS),
                        Feet=feet, Yaw=body_yaw)
    fn.exec_call("Actor:K2_SetActorLocationAndRotation", self_=fn.get("Avatar"), NewLocation=out(held, "OutFeet"),
                 NewRotation=fn.f(M + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=out(held, "OutYaw")), bSweep=False, bTeleport=True)
    vel = fn.f("Actor:GetVelocity", self_=pawn)
    speed = fn.f(M + "VSizeXY", A=vel)
    moves = fn.f("Pawn:GetMovementComponent", self_=pawn)
    crouch = fn.f(M + "SelectFloat", A=1.0, B=0.0, bPickA=fn.f("NavMovementComponent:IsCrouching", self_=moves))
    fn.exec_call(AVATAR_CLASS + ":SetMotion", self_=fn.get("Avatar"), InSpeed=speed, InCrouch=crouch,
                 InAirborne=False, InPose=pose)
    # #2669 (src/avatarselfview.js): resting, the body shows once settled on its spot (restBodyReady); otherwise only
    # on the ground, not carried by anything (standBodyReady), rooted SELF_STAND back (+crouchBack) behind the eye
    valid_node = "/Script/Engine.KismetSystemLibrary:IsValid"
    standing = fn.all(fn.f(M + "Not_PreBool", A=active), fn.f("NavMovementComponent:IsMovingOnGround", self_=moves),
                      fn.f(M + "Not_PreBool", A=fn.f(valid_node, Object=fn.f("Actor:GetAttachParentActor", self_=pawn))))
    back = fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "Add_DoubleDouble",  # (a wire first: promotable pins)
                                                  A=fn.f(M + "Multiply_DoubleDouble", A=crouch, B=float(looks["mirror"]["selfStand"]["crouchBack"] * 100)),
                                                  B=float(looks["mirror"]["selfStand"]["back"] * 100)),
                B=other_get(fn, fn.get("Avatar"), "HeightScale", AVATAR_CLASS))
    behind = fn.f(M + "Subtract_VectorVector", A=feet, B=fn.f(M + "Multiply_VectorFloat", B=back,
                  A=fn.f(M + "GetForwardVector", InRot=fn.f(M + "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw))))
    # (#3210: under the reaction camera the body stands on our feet, not behind the eye, and always shows)
    # (#3537: in the e-scooter's jump it stands still on the deck and faces the way it goes)
    on_deck = fn.f(M + "Add_VectorVector", A=feet, B=fn.f(M + "MakeVector", X=0.0, Y=0.0, Z=jump_view.spec()["deckCm"]))
    own_feet = fn.f(M + "SelectVector", A=on_deck, B=feet, bPickA=fn.get("JumpSeen"))
    own_yaw = fn.f(M + "SelectFloat", A=fn.get("JumpYaw"), B=body_yaw, bPickA=fn.get("JumpSeen"))
    own_speed = fn.f(M + "SelectFloat", A=0.0, B=speed, bPickA=fn.get("JumpSeen"))
    fn.exec_call(me + "UpdateRestBody", Pawn=pawn, Visible=fn.any(fn.all(active, out(rest, "Settled")), standing, seen_from_outside(fn)),
                 Feet=fn.f(M + "SelectVector", A=own_feet, B=behind, bPickA=fn.any(active, seen_from_outside(fn))), Yaw=own_yaw, Pose=pose,
                 Speed=own_speed, Crouch=crouch)
    # #3011: our arm pump (BPC_LundenStats.GymPumpNow, gym_pump.py: sampled four times a minute) on our own figures
    pump_seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(pump_seq))
    fn.cur = out(pump_seq, "Then_0")
    stats = fn.f("Actor:GetComponentByClass", self_=fn.f("GameplayStatics:GetPlayerController", PlayerIndex=0), ComponentClass=STATS_CLASS)
    fn.cur, _ = fn.branch(fn.f(valid_node, Object=stats))
    as_stats = fn.place(fn.g.create_node_from_name("Utilities|Casting|CastToActorComponent", u.Vector2D(0, 0), []))
    if not fn.g.retarget_node_class(as_stats, u.ActorComponent.static_class(), u.load_class(None, STATS_CLASS)):
        raise RuntimeError("Could not make a cast to BPC_LundenStats (build_stats.py first)")
    link(stats, inp(as_stats, "Object"))
    fn.then(as_stats)
    typed = [p for p in BP.list_output_pins(as_stats) if str(p.get_pin_name()).startswith("As")][0]
    pumped = out(fn.exec_call(STATS_CLASS + ":GymPumpNow", self_=typed), "Value")
    other_set(fn, other_get(fn, fn.get("Avatar"), "Look", AVATAR_CLASS), "Pump", COMPONENT_CLASS, pumped)
    fn.cur, _ = fn.branch(fn.f(valid_node, Object=fn.get("FirstPersonRest")))
    other_set(fn, other_get(fn, fn.get("FirstPersonRest"), "Look", AVATAR_CLASS), "Pump", COMPONENT_CLASS, pumped)
    fn.cur = out(pump_seq, "Then_1")
    # #3210 src/main.js updateReactionCam: back to the eye over the last REACT_CAM_EASE s of the reaction (or when it ended)
    cam_seq = fn.place(fn.g.create_node_from_name("Utilities|FlowControl|Sequence", u.Vector2D(0, 0), []))
    link(fn.cur, BP.find_execute_pin(cam_seq))
    fn.cur = out(cam_seq, "Then_0")
    react_t = other_get(fn, other_get(fn, fn.get("Avatar"), "Look", AVATAR_CLASS), "ReactT", COMPONENT_CLASS)
    fn.cur, _ = fn.branch(fn.all(fn.get("ReactCamOn"), fn.any(fn.f(M + "Less_DoubleDouble", A=react_t, B=0.0),
                                                            fn.f(M + "GreaterEqual_DoubleDouble", A=react_t, B=float(REACT_CAM_END)))))
    fn.set("ReactCamOn", False)
    fn.exec_call("PlayerController:SetViewTargetWithBlend", self_=fn.f("GameplayStatics:GetPlayerController", PlayerIndex=0),
                 NewViewTarget=pawn, BlendTime=float(REACT_CAM_EASE), BlendFunc="VTBlend_EaseInOut", BlendExp=2.0)
    fn.cur = out(cam_seq, "Then_1")
    cam = fn.f("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    loc = fn.f("PlayerCameraManager:GetCameraLocation", self_=cam)
    rot = fn.f("PlayerCameraManager:GetCameraRotation", self_=cam)
    # #2671: forward player camera pitch to mirror avatar's head
    cam_pitch = fn.f(M + "NormalizeAxis", Angle=fn.f(M + "BreakRotator", pin="Pitch", InRot=rot))
    fn.exec_call(COMPONENT_CLASS + ":SetLookAngles", self_=other_get(fn, fn.get("Avatar"), "Look", AVATAR_CLASS), InYaw=0.0, InPitch=cam_pitch)
    fn.exec_call(me + "SelfHitStep", Delta=fn.params["Delta"])  # #2348: our flinch when hit and the saber's cut
    fn.exec_call(me + "TypingStep")  # #2348: "Skriver…" over the image while we type
    fn.exec_call(me + peer_held.MIRROR_FUNCTION, Pitch=cam_pitch)  # #2348: the figure holds what we hold
    fn.exec_call(me + "WeaponStep")  # #2348: and its weapon's prop
    fn.exec_call(me + "CrashStep", Delta=fn.params["Delta"])  # #3486: thrown off a bicycle (after SelfHitStep, whose bend it replaces)
    fn.exec_call(me + "DeathStep", Delta=fn.params["Delta"])  # #3476 (after CrashStep, whose last life it takes over)
    fn.exec_call(me + "FlightStep", Delta=fn.params["Delta"])  # #3475
    # #2904: which glass is in use (the web's one active Reflector); the glasses stream in, so look for missing ones once a second
    fn.exec_call(me + "ResolveWhenDue", Delta=fn.params["Delta"], Eye=loc)
    fn.exec_call(me + "PickMirror", Eye=loc, Forward=fn.f(M + "GetForwardVector", InRot=rot))
    fn.exec_call(me + "Activate")
    n = fn.get("BestNormal")
    p0 = fn.get("BestCentre")
    cap_class = "/Script/Engine.SceneCaptureComponent2D"
    other_set(fn, fn.get("Capture"), "ClipPlaneBase", cap_class, p0)
    other_set(fn, fn.get("Capture"), "ClipPlaneNormal", cap_class, n)
    reflect = lambda v, point: fn.f(M + "Subtract_VectorVector", A=v, B=fn.f(M + "Multiply_VectorFloat", A=n, B=fn.f(  # noqa: E731
        M + "Multiply_DoubleDouble", A=fn.f(M + "Dot_VectorVector", A=fn.f(M + "Subtract_VectorVector", A=v, B=p0) if point else v, B=n), B=2.0)))
    where = reflect(loc, True)
    jumped = fn.f(M + "Greater_DoubleDouble", A=fn.f(M + "Vector_Distance", V1=fn.get("Reflected"), V2=where), B=50.0)  # cm in one frame
    fn.set("Burst", fn.f(M + "SelectInt", A=MIRROR_BURST, B=fn.f(M + "Max", A=fn.f(M + "Subtract_IntInt", A=fn.get("Burst"), B=1), B=0), bPickA=jumped))
    fn.set("Reflected", where)
    forward = reflect(fn.f(M + "GetForwardVector", InRot=rot), False)
    up = reflect(fn.f(M + "GetUpVector", InRot=rot), False)
    fn.exec_call("SceneComponent:K2_SetWorldLocationAndRotation", self_=fn.get("Capture"), NewLocation=where,
                 NewRotation=fn.f(M + "MakeRotFromXZ", X=forward, Z=up), bSweep=False, bTeleport=True)
    # #2620: the player's view keeps its vertical angle (LocalPlayer AspectRatio_MaintainYFOV): GetFOVAngle is the
    # horizontal angle at view_fov.ASPECT, not at this viewport's shape. A scene capture's FOVAngle is horizontal at its
    # target's shape, and the glass samples the capture at screen positions, so it takes the screen's horizontal angle.
    view = fn.f("/Script/UMG.WidgetLayoutLibrary:GetViewportSize")
    aspect = fn.f(M + "Divide_DoubleDouble", A=fn.f(M + "BreakVector2D", pin="X", InVec=view),
                  B=fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "FMax", A=fn.f(M + "BreakVector2D", pin="Y", InVec=view), B=1.0),
                         B=view_fov.ASPECT))
    half_tan = fn.f(M + "DegTan", A=fn.f(M + "Multiply_DoubleDouble", A=fn.f("PlayerCameraManager:GetFOVAngle", self_=cam), B=0.5))
    horizontal = fn.f(M + "Multiply_DoubleDouble", A=fn.f(M + "DegAtan", A=fn.f(M + "Multiply_DoubleDouble", A=half_tan, B=aspect)), B=2.0)
    other_set(fn, fn.get("Capture"), "FOVAngle", "/Script/Engine.SceneCaptureComponent2D", horizontal)
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=fn.get("BestIndex"), B=0))
    seen, _ = fn.branch(fn.any(fn.f("PrimitiveComponent:WasRecentlyRendered", self_=fn.get("ActiveGlass"), Tolerance=0.25),
                               fn.f(M + "Greater_IntInt", A=fn.get("Burst"), B=0)))
    fn.cur = seen  # only while the glass in use is on screen (or just became the one in use): one extra scene render
    # #3317: the capture is a whole second scene render (5-6 ms GPU at Hög in PIE, most of it per view, not per pixel: a half
    # size target saved under 2 ms, every other frame about half). While the reflected eye stands still (no move, no turn,
    # no burst) every other frame is captured; any movement captures every frame, so the picture never lags a step.
    still = fn.all(fn.f(M + "Less_DoubleDouble", A=fn.f(M + "Vector_Distance", V1=fn.get("CapturedAt"), V2=where), B=0.1),
                   fn.f(M + "Greater_DoubleDouble", A=fn.f(M + "Dot_VectorVector", A=fn.get("CapturedDir"), B=forward), B=0.999999),
                   fn.f(M + "LessEqual_IntInt", A=fn.get("Burst"), B=0))
    fn.set("CaptureOdd", fn.f(M + "Not_PreBool", A=fn.get("CaptureOdd")))
    fn.cur, _ = fn.branch(fn.any(fn.f(M + "Not_PreBool", A=still), fn.get("CaptureOdd")))
    fn.set("CapturedAt", where)
    fn.set("CapturedDir", forward)
    fn.exec_call(me + "FitTarget")
    fn.exec_call("SceneCaptureComponent2D:CaptureScene", self_=fn.get("Capture"))
    fn.finish()
    BP.compile_blueprint(bp)
    events_graph(bp, [("ReceiveBeginPlay", me + "Setup", None), ("ReceiveTick", me + "Update", "DeltaSeconds")])
    compiled(bp, ["SelfAvatar", "FitTarget", "Setup", "Update", *MIRROR_PICK, *rest_functions])
    d = u.get_default_object(bp.generated_class())
    tick = d.get_editor_property("primary_actor_tick")
    tick.set_editor_property("tick_group", u.TickingGroup.TG_POST_UPDATE_WORK)  # after the camera has moved this frame
    d.set_editor_property("primary_actor_tick", tick)
    d.set_editor_property("LongSitSpots", [i for i, v in enumerate(rest_legs_up()) if v])
    peer_held.defaults(d, held_meshes)
    self_hit.defaults(d)
    ride_crash.mirror_defaults(d)  # #3486
    death_scene.defaults(d)  # #3476
    d.set_editor_property("GlassWidth", float(m["width"]))
    d.set_editor_property("GlassHeight", float(m["height"]))
    glasses = mirror_rows(looks)
    d.set_editor_property("MirrorTags", [u.Name(r["id"]) for r in glasses])
    d.set_editor_property("MirrorFronts", [u.Vector(*r["front"]) for r in glasses])
    d.set_editor_property("MirrorNormals", [u.Vector(*r["normal"]) for r in glasses])
    d.set_editor_property("MirrorCentres", [u.Vector(*r["centre"]) for r in glasses])
    d.set_editor_property("MirrorTintTags", [u.Name(r["tint"] or "None") for r in glasses])
    u.log(f"LUNDEN_MIRROR_GLASSES {len(glasses)}: " + ", ".join(r["id"] for r in glasses))
    return bp


def build_mirror_level(looks):
    """Level_LundenMirror: one BP_LundenMirror at the web's glass, facing out of the wall (world-levels.json row)."""
    m = looks["mirror"]
    levels = u.get_editor_subsystem(u.LevelEditorSubsystem)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if ASSETS.does_asset_exist(MIRROR_LEVEL):
        if not levels.load_level(MIRROR_LEVEL):
            raise RuntimeError("Could not open " + MIRROR_LEVEL)
        for old in actors.get_all_level_actors():
            if old.get_class().get_path_name() == MIRROR_CLASS:
                actors.destroy_actor(old)
    elif not levels.new_level(MIRROR_LEVEL):
        raise RuntimeError("Could not create " + MIRROR_LEVEL)
    actor = actors.spawn_actor_from_class(u.load_class(None, MIRROR_CLASS), u.Vector(*m["centre"]), u.Rotator(roll=0, pitch=0, yaw=m["yaw"]))
    actor.set_actor_label("HallMirror")
    if not levels.save_current_level():
        raise RuntimeError("Could not save " + MIRROR_LEVEL)


# Increment when changing the tree. Python cannot clear an existing UMG hierarchy.
MENU_TREE = "3480.1"
MENU_FUNCTIONS = ("BeginEditor", "FocusTab", "SelfAvatar", "Refresh", "Apply", "Done", "PreviewOuter", "SetupLook", "ResetOlof", "RandomLook",
                  "AcceptFace", "PickFace", "RandomFace", "Remember", "Drag", "Undo", "Edit", "Slide", "TypeNumber", "NextSkin",
                  "SelectTab", "ChangeTab", "FocusField", "Manual", "DrawControls", "ShowControl", "ToggleCode",
                  "OnPreviewKeyDown", *("SyncTab" + str(i) for i in range(len(avatar_editor.TABS))),
                  *avatar_editor_preview.FUNCTIONS)


def label(fn, button):
    """The TextBlock inside a button or holder."""
    return cast(fn, fn.f("/Script/UMG.ContentWidget:GetContent", self_=fn.get(button)), u.TextBlock.static_class())


def show(fn, name, test):
    fn.exec_call(MENU_CLASS + ":ShowControl", Control=fn.get(name), ShownNow=test)


def highlight(fn, button, active, swatch=False):
    colour = fn.f(M + "SelectColor", A=menu_look.css("#49adff" if swatch else avatar_editor.ACTIVE).export_text(),
                  B=menu_look.css(avatar_editor.NORMAL).export_text(), bPickA=active)
    fn.exec_call("/Script/UMG.Button:SetBackgroundColor", self_=fn.get(button), InBackgroundColor=colour)


def shown_number(fn, value, spec):
    """#3480: a slider's value as the number beside it (src/numberfield.js shownOf): its own with a unit, else 0 to 100."""
    value = fn.f(M + "Conv_IntToDouble", InInt=value)
    if spec["key"] in avatar_editor.WHOLE:
        return value
    return fn.f(M + "Conv_IntToDouble", InInt=fn.f(M + "Round", A=fn.f(M + "Multiply_DoubleDouble", A=value, B=100 / spec["max"])))


def type_number(wbp):
    """TypeNumber(Key, Shown, Now, Scale): a number typed beside a slider, which stands at Now: the nearest step (src/numberfield.js stepOf) as
    one step in Undo. The same step again only writes the number back, so leaving the field untouched chooses nothing."""
    me = MENU_CLASS + ":"
    fn = Fn(wbp, "TypeNumber", [("Key", STRING), ("Shown", REAL), ("Now", REAL), ("Scale", REAL)])
    fn.cur, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.get("Syncing")))
    value = fn.f(M + "Round", A=fn.f(M + "Multiply_DoubleDouble", A=fn.params["Shown"], B=fn.params["Scale"]))
    fn.cur, same = fn.branch(fn.f(M + "NotEqual_IntInt", A=value, B=fn.f(M + "Round", A=fn.params["Now"])))
    fn.exec_call(me + "Drag", Active=False)
    fn.exec_call(me + "Edit", Key=fn.params["Key"], Value=value)
    fn.finish()
    fn.cur = same
    fn.exec_call(me + "Refresh")
    fn.finish()


def editor_controls(wbp, data):
    fn = Fn(wbp, "ShowControl", [("Control", BP.get_object_reference_type(u.Widget)), ("ShownNow", BOOL)])
    for pin, value in zip(fn.branch(fn.params["ShownNow"]), ("Visible", "Collapsed")):
        fn.cur = pin
        fn.exec_call("/Script/UMG.Widget:SetVisibility", self_=fn.params["Control"], InVisibility=value)
        fn.finish()
    BP.compile_blueprint(wbp)
    me = MENU_CLASS + ":"
    values = {row["key"]: row["values"] for row in data["choices"]}
    groups = data["editor"]["categories"]
    for i, group in enumerate(groups):
        fn = Fn(wbp, "SyncTab" + str(i))
        avatar = out(fn.exec_call(me + "SelfAvatar"), "Avatar")
        look = other_get(fn, avatar, "Look", AVATAR_CLASS)
        choice = lambda key: fn.f(COMPONENT_CLASS + ":ChoiceValue", pin="Value", self_=look, Choice=key)  # noqa: E731
        for spec in group["fields"]:
            key, kind = spec["key"], spec["kind"]
            if key == "bodyBuild":
                preview = other_get(fn, fn.get("PreviewAvatar"), "Look", AVATAR_CLASS)
                value = fn.f(COMPONENT_CLASS + ":ChoiceValue", pin="Value", self_=preview, Choice=key)
            else:
                value = choice(key)
            free = fn.f(M + "NotEqual_IntInt", A=fn.get("CurrentFace"), B=9)
            if spec.get("when") == "kind=1":  # #3489: not for a child
                show(fn, "Row_" + key, fn.all(free, fn.f(M + "EqualEqual_IntInt", A=choice("kind"), B=1)))
            elif key != "face" and key in FIXED_CHOICES:
                show(fn, "Row_" + key, free)
            if spec.get("when") == "beard":  # #3470: only with a beard to colour
                show(fn, "Row_" + key, fn.all(free, fn.f(M + "Greater_IntInt", A=choice("facial"), B=0)))
            if spec.get("when") == "cut=0":
                show(fn, "Row_" + key, fn.f(M + "EqualEqual_IntInt", A=choice("cut"), B=0))
            if spec.get("when") == "outer>0":
                show(fn, "Row_" + key, fn.f(M + "Greater_IntInt", A=choice("outer"), B=0))
            if kind == "slider":
                if key == "height":
                    cm = fn.f(M + "Round", A=fn.f(M + "Multiply_DoubleDouble", A=other_get(fn, avatar, "HeightScale", AVATAR_CLASS),
                                                       B=float(data["height"]["base"])))
                    value = fn.f(M + "SelectInt", A=cm, B=value, bPickA=fn.f(M + "Less_IntInt", A=value, B=0))
                    words = fn.f(S + "Concat_StrStr", A=fn.f(S + "Conv_IntToString", InInt=value), B=" cm")
                    fn.exec_call("/Script/UMG.TextBlock:SetText", self_=label(fn, "Summary_height"),
                                 InText=fn.f("KismetTextLibrary:Conv_StringToText", InString=words))
                elif key == "age":  # #3479: the face is the same up to AGE["young"]
                    words = fn.f(S + "Concat_StrStr", A=fn.f(S + "Conv_IntToString", InInt=value), B=fn.f(M + "SelectString",
                        A=f" år (ansiktet som {AGE['young']})", B=" år", bPickA=fn.f(M + "Less_IntInt", A=value, B=AGE["young"])))
                    fn.exec_call("/Script/UMG.TextBlock:SetText", self_=label(fn, "Summary_age"), InText=fn.f("KismetTextLibrary:Conv_StringToText", InString=words))
                elif key in ("bodyBuild", "grey"):
                    words = get_at(fn, fn.get("Names_" + key), value)
                    fn.exec_call("/Script/UMG.TextBlock:SetText", self_=label(fn, "Summary_" + key),
                                 InText=fn.f("KismetTextLibrary:Conv_StringToText", InString=words))
                fn.exec_call("/Script/UMG.Slider:SetValue", self_=fn.get("Slide_" + key), InValue=fn.f(M + "Conv_IntToDouble", InInt=value))
                fn.exec_call("/Script/UMG.SpinBox:SetValue", self_=fn.get("Number_" + key), NewValue=shown_number(fn, value, spec))  # #3480
            elif kind == "select":
                fn.exec_call("/Script/UMG.ComboBoxString:SetSelectedIndex", self_=fn.get("Select_" + key), Index=value)
            elif kind in ("colors", "buttons"):
                for j, opt in enumerate(values[key]):
                    highlight(fn, f"Btn_{key}_{j}", fn.f(M + "EqualEqual_IntInt", A=value, B=opt["value"]), kind == "colors")
        fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "FocusTab")
    for i, button in enumerate(avatar_editor.TABS):
        fn.cur, skip = fn.branch(fn.f(M + "EqualEqual_IntInt", A=fn.get("Tab"), B=i))
        fn.exec_call("/Script/UMG.Widget:SetKeyboardFocus", self_=fn.get(button))
        fn.finish()
        fn.cur = skip
    fn.finish()

    fn = Fn(wbp, "DrawControls")
    locked = fn.f(M + "EqualEqual_IntInt", A=fn.get("CurrentFace"), B=9)
    show(fn, "BtnTab1", fn.f(M + "Not_PreBool", A=locked))
    hair = fn.f(M + "EqualEqual_IntInt", A=fn.get("Tab"), B=1)
    fall_back = fn.all(locked, hair)
    fn.set("View", fn.f(M + "SelectString", A="body", B=fn.get("View"), bPickA=fall_back))
    fn.set("ManualView", fn.all(fn.get("ManualView"), fn.f(M + "Not_PreBool", A=fall_back)))
    fn.set("Tab", fn.f(M + "SelectInt", A=0, B=fn.get("Tab"), bPickA=fall_back))
    words = fn.f(M + "SelectString", A="Byt ansiktsform för att ändra hår och hud", B="Välj en del och se ändringen direkt", bPickA=locked)
    fn.exec_call("/Script/UMG.TextBlock:SetText", self_=label(fn, "Subtitle"),
                 InText=fn.f("KismetTextLibrary:Conv_StringToText", InString=words))
    fn.exec_call("/Script/UMG.WidgetSwitcher:SetActiveWidgetIndex", self_=fn.get("Pages"), Index=fn.get("Tab"))
    for i, button in enumerate(avatar_editor.TABS):
        highlight(fn, button, fn.f(M + "EqualEqual_IntInt", A=fn.get("Tab"), B=i))
    for button, view in (("BtnFull", "body"), ("BtnNear", "face")):
        highlight(fn, button, fn.f(S + "EqualEqual_StrStr", A=fn.get("View"), B=view))
    fn.exec_call(me + "UpdatePreview", View=fn.get("View"), Key=fn.get("FocusKey"))
    fn.finish()

    fn = Fn(wbp, "Remember", [("Code", STRING)])
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Not_PreBool", A=fn.get("Restoring")),
                                 fn.f(M + "Not_PreBool", A=fn.get("Recorded")),
                                 fn.f(M + "Greater_IntInt", A=fn.f(S + "Len", S=fn.get("Shown")), B=0),
                                 fn.f(S + "NotEqual_StrStr", A=fn.get("Shown"), B=fn.params["Code"])))
    fn.exec_call(A + "Array_Add", TargetArray=fn.get("History"), NewItem=fn.get("Shown"))
    fn.set("Recorded", fn.get("Dragging"))
    fn.cur, _ = fn.branch(fn.f(M + "Greater_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get("History")), B=data["editor"]["undo"]))
    fn.exec_call(A + "Array_Remove", TargetArray=fn.get("History"), IndexToRemove=0)
    fn.finish()

    fn = Fn(wbp, "Drag", [("Active", BOOL)])
    fn.set("Dragging", fn.params["Active"])
    fn.set("Recorded", False)
    fn.finish()

    fn = Fn(wbp, "ToggleCode")
    fn.set("ShowCode", fn.f(M + "Not_PreBool", A=fn.get("ShowCode")))
    show(fn, "CodeRow", fn.get("ShowCode"))
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "Manual", [("Near", BOOL)])
    fn.set("ManualView", True)
    fn.set("View", fn.f(M + "SelectString", A="face", B="body", bPickA=fn.params["Near"]))
    fn.exec_call(me + "DrawControls")
    fn.finish()

    fn = Fn(wbp, "SelectTab", [("Number", INT)])
    fn.set("Tab", fn.f(M + "Clamp", Value=fn.params["Number"], Min=0, Max=len(groups) - 1))
    fn.set("ManualView", False)
    fn.set("FocusKey", "")
    fn.set("View", get_at(fn, fn.get("TabViews"), fn.get("Tab")))
    scroll = cast(fn, fn.f("/Script/UMG.ContentWidget:GetContent", self_=fn.get("FieldsHolder")), u.ScrollBox.static_class())
    fn.exec_call("/Script/UMG.ScrollBox:ScrollToStart", self_=scroll)
    fn.exec_call(me + "DrawControls")
    fn.exec_call(me + "FocusTab")
    fn.finish()

    fn = Fn(wbp, "FocusField", [("Key", STRING)])
    fn.cur, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.get("ManualView")))
    fn.set("FocusKey", fn.params["Key"])
    index = fn.f(A + "Array_Find", TargetArray=fn.get("FieldKeys"), ItemToFind=fn.params["Key"])
    fn.cur, _ = fn.branch(fn.f(M + "GreaterEqual_IntInt", A=index, B=0))
    fn.set("View", get_at(fn, fn.get("FieldViews"), index))
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "ChangeTab", [("Step", INT)])
    n = len(groups)
    index = fn.f(M + "Percent_IntInt", A=fn.f(M + "Add_IntInt", A=fn.f(M + "Add_IntInt", A=fn.get("Tab"), B=n), B=fn.params["Step"]), B=n)
    skip = fn.all(fn.f(M + "EqualEqual_IntInt", A=index, B=1), fn.f(M + "EqualEqual_IntInt", A=fn.get("CurrentFace"), B=9))
    fn.exec_call(me + "SelectTab", Number=fn.f(M + "SelectInt", A=fn.f(M + "Add_IntInt", A=index, B=fn.params["Step"]), B=index, bPickA=skip))
    fn.finish()
    BP.compile_blueprint(wbp)


def editor_actions(wbp, data):
    me = MENU_CLASS + ":"
    fn = Fn(wbp, "Undo")
    fn.local("Previous", STRING)
    count = fn.f(A + "Array_Length", TargetArray=fn.get("History"))
    fn.cur, _ = fn.branch(fn.f(M + "Greater_IntInt", A=count, B=0))
    last = fn.f(M + "Subtract_IntInt", A=count, B=1)
    fn.set("Previous", get_at(fn, fn.get("History"), last), local=True)
    fn.exec_call(A + "Array_Remove", TargetArray=fn.get("History"), IndexToRemove=last)
    fn.set("Restoring", True)
    fn.exec_call(me + "AcceptFace", Code=fn.lget("Previous"))
    fn.set("Restoring", False)
    fn.cur, _ = fn.branch(fn.f(M + "EqualEqual_IntInt", A=count, B=0))
    fn.exec_call(me + "FocusTab")
    fn.finish()

    fn = Fn(wbp, "Edit", [("Key", STRING), ("Value", INT)])
    key = fn.params["Key"]
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "Not_PreBool", A=fn.get("Syncing")),
                                 fn.f(A + "Array_Contains", TargetArray=fn.get("ChoiceKeys"), ItemToFind=key)))
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    fn.exec_call(me + "FocusField", Key=key)
    made = fn.exec_call(COMPONENT_CLASS + ":SetChoice", self_=look, Code=fn.get("Shown"), Choice=key, Value=fn.params["Value"])
    fn.exec_call("/Script/UMG.EditableTextBox:SetText", self_=fn.get("CodeBox"),
                 InText=fn.f("KismetTextLibrary:Conv_StringToText", InString=out(made, "Result")))
    fn.exec_call(me + "Apply")
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "Slide", [("Key", STRING), ("Position", REAL)])
    fn.exec_call(me + "Edit", Key=fn.params["Key"], Value=fn.f(M + "Round", A=fn.params["Position"]))
    fn.finish()

    type_number(wbp)

    fn = Fn(wbp, "NextSkin")
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    before = fn.f(COMPONENT_CLASS + ":ChoiceValue", pin="Value", self_=look, Choice="skinSeed")
    n = next(len(c["values"]) for c in data["choices"] if c["key"] == "skinSeed")
    fn.exec_call(me + "Edit", Key="skinSeed", Value=fn.f(M + "Percent_IntInt", A=fn.f(M + "Add_IntInt", A=before, B=1), B=n))
    fn.finish()
    BP.compile_blueprint(wbp)


def choice_defaults(choices):
    keys, starts, counts, values = [], [], [], []
    for c in choices:
        keys.append(c["key"])
        starts.append(len(values))
        counts.append(len(c["values"]))
        values += [v["value"] for v in c["values"]]
    return {"ChoiceKeys": keys, "ChoiceStart": starts, "ChoiceCount": counts,
            "ValueList": values}


def build_menu(data):
    """The full-screen editor in the mirror and the start menu."""
    folder, name = MENU.rsplit("/", 1)
    # Python cannot clear a widget tree: an existing one of this tree version is kept and its graphs rebuilt, an older
    # one is made again.
    if ASSETS.does_asset_exist(MENU) and ASSETS.get_metadata_tag(ASSETS.load_asset(MENU), "Lunden.MenuTree") != MENU_TREE:
        if not ASSETS.delete_asset(MENU):
            raise RuntimeError("Could not remove the older " + MENU)
    fresh = not ASSETS.does_asset_exist(MENU)
    wbp = TOOLS.create_asset(name, folder, u.WidgetBlueprint, u.WidgetBlueprintFactory()) if fresh else ASSETS.load_asset(MENU)
    if not fresh:
        remove_functions(wbp, MENU_FUNCTIONS)
    handlers = avatar_editor.tree(wbp, data, fresh)
    restricted = {"ChoiceKeys": STRINGS, "ChoiceStart": INTS, "ChoiceCount": INTS}
    menu_choices = [c for c in data["choices"] if c["key"] != "face"]
    faces = [v["name"] for c in data["choices"] if c["key"] == "face" for v in c["values"]] + ["Olof"]
    variables(wbp, {"Names_bodyBuild": STRINGS, "Names_grey": STRINGS, "CurrentFace": INT, **{"All" + key: kind for key, kind in restricted.items()},
                    "OlofCode": STRING, **{"Free" + key: kind for key, kind in restricted.items()}, "History": STRINGS,
                    "Shown": STRING, "DefaultCode": STRING, "Dragging": BOOL, "Recorded": BOOL, "Restoring": BOOL,
                    "Syncing": BOOL, "ShowCode": BOOL, "Tab": INT, "View": STRING, "ManualView": BOOL, "FocusKey": STRING,
                    "TabViews": STRINGS, "FieldViews": STRINGS, "FieldKeys": STRINGS, **avatar_editor_preview.variables(),
                    "ChoiceKeys": STRINGS, "ChoiceStart": INTS,
                    "ChoiceCount": INTS, "ValueList": INTS})
    BP.compile_blueprint(wbp)
    self_avatar(wbp)
    BP.compile_blueprint(wbp)
    avatar_editor_preview.build(wbp, data)
    editor_controls(wbp, data)
    me = MENU_CLASS + ":"
    text_of = lambda fn, s: fn.f("KismetTextLibrary:Conv_StringToText", InString=s)  # noqa: E731

    # A player change or a pasted code can precede the mirror's tick. Start history at the
    # saved appearance, even when the mirror figure already exists and the world is paused.
    fn = Fn(wbp, "BeginEditor")
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    saved = out(fn.exec_call(SAVE_LIB + ":GetLookCode"), "LookCode")
    fn.cur, _ = fn.branch(fn.f(S + "NotEqual_StrStr", A=saved, B=other_get(fn, look, "LookCode", COMPONENT_CLASS)))
    fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=look, Code=saved)
    fn.finish()

    fn = Fn(wbp, "SetupLook", [])
    name = out(fn.exec_call(SAVE_LIB + ":GetPlayerName"), "PlayerName")
    fn.set("DefaultCode", out(fn.exec_call(SAVE_LIB + ":NewPlayerLook", Name=name), "Code"))
    fn.set("OlofCode", out(fn.exec_call(SAVE_LIB + ":OlofDefault", Name=name), "Code"))
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    portrait = fn.f(S + "Contains", SearchIn=other_get(fn, look, "LookCode", COMPONENT_CLASS), Substring="s9")
    fn.set("CurrentFace", fn.f(M + "SelectInt", A=9, B=other_get(fn, look, "Face", COMPONENT_CLASS), bPickA=portrait))
    for i in range(len(faces)):
        highlight(fn, "BtnFace" + str(i), fn.f(M + "EqualEqual_IntInt", A=fn.get("CurrentFace"), B=i))
    locked, free = fn.branch(portrait)
    for pin, prefix in ((locked, "Free"), (free, "All")):
        fn.cur = pin
        for key in restricted:
            fn.set(key, fn.get(prefix + key))
        fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "Refresh", [])  # the figure's current code in the box
    avatar = out(fn.exec_call(me + "SelfAvatar"), "Avatar")
    code = other_get(fn, other_get(fn, avatar, "Look", AVATAR_CLASS), "LookCode", COMPONENT_CLASS)
    fn.exec_call("/Script/UMG.EditableTextBox:SetText", self_=fn.get("CodeBox"), InText=text_of(fn, code))
    fn.exec_call(me + "SetupLook")
    fn.exec_call(me + "Remember", Code=code)
    fn.set("Shown", code)
    named = fn.f(M + "Greater_IntInt", A=fn.f(S + "Len", S=fn.get("OlofCode")), B=0)
    show(fn, "BtnFace9", named)
    show(fn, "CodeRow", fn.get("ShowCode"))
    title = fn.f(M + "SelectString", A="Återställ till Olof", B="Återställ", bPickA=named)
    fn.exec_call("/Script/UMG.TextBlock:SetText", self_=label(fn, "BtnReset"), InText=text_of(fn, title))
    can_undo = fn.f(M + "Greater_IntInt", A=fn.f(A + "Array_Length", TargetArray=fn.get("History")), B=0)
    fn.exec_call("/Script/UMG.Widget:SetIsEnabled", self_=fn.get("BtnUndo"), bInIsEnabled=can_undo)
    fn.set("Syncing", True)
    fn.exec_call(me + "DrawControls")  # dress the preview before reading the name-seeded body build
    for i in range(len(avatar_editor.TABS)):
        fn.exec_call(me + "SyncTab" + str(i))
    fn.set("Syncing", False)
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "Apply", [], [("Applied", BOOL)])  # a valid code dresses the figure and is saved as the web writes it
    typed = fn.f("KismetTextLibrary:Conv_TextToString", InText=fn.f("/Script/UMG.EditableTextBox:GetText", self_=fn.get("CodeBox")))
    clean = fn.f(S + "Trim", SourceString=fn.f(S + "TrimTrailing", SourceString=typed))
    avatar = out(fn.exec_call(me + "SelfAvatar"), "Avatar")
    look = other_get(fn, avatar, "Look", AVATAR_CLASS)
    applied = fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=look, Code=clean)
    good, bad = fn.branch(out(applied, "Applied"))
    fn.cur = bad
    fn.exec_call(me + "Refresh")
    fn.finish(Applied=False)
    fn.cur = good
    # ApplyLook has validated and canonicalised the typed code. The save layer enforces the active portrait
    # for edits from every origin. Dress the figure again only when a pasted code or preset needed repair.
    actual = other_get(fn, look, "LookCode", COMPONENT_CLASS)
    fn.exec_call(SAVE_LIB + ":SetLookCode", LookCode=actual)
    kept = out(fn.exec_call(SAVE_LIB + ":GetLookCode"), "LookCode")
    changed, unchanged = fn.branch(fn.f(S + "NotEqual_StrStr", A=kept, B=actual))
    fn.cur = changed
    fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=look, Code=kept)
    fn.exec_call(me + "Refresh")
    fn.finish(fresh=True, Applied=True)
    fn.cur = unchanged
    fn.exec_call(me + "Refresh")
    fn.finish(fresh=True, Applied=True)
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "AcceptFace", [("Code", STRING)])
    fn.exec_call(SAVE_LIB + ":WriteMirrorLook", Code=fn.params["Code"], FaceSelected=True)
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    fn.exec_call(COMPONENT_CLASS + ":ApplyLook", self_=look, Code=out(fn.exec_call(SAVE_LIB + ":GetLookCode"), "LookCode"))
    fn.exec_call(me + "Refresh")
    fn.finish()
    BP.compile_blueprint(wbp)

    def max_face(fn):
        named = fn.f(M + "Greater_IntInt", A=fn.f(S + "Len", S=fn.get("OlofCode")), B=0)
        return fn.f(M + "SelectInt", A=9, B=8, bPickA=named)

    fn = Fn(wbp, "PickFace", [("Number", INT)])
    fn.exec_call(me + "FocusField", Key="face")
    number = fn.params["Number"]
    fn.cur, _ = fn.branch(fn.all(fn.f(M + "GreaterEqual_IntInt", A=number, B=0),
                                 fn.f(M + "LessEqual_IntInt", A=number, B=max_face(fn))))
    current = out(fn.exec_call(SAVE_LIB + ":GetLookCode"), "LookCode")
    plain = fn.f(S + "Replace", SourceString=current, From="s9", To="")
    portrait, ordinary = fn.branch(fn.f(M + "EqualEqual_IntInt", A=number, B=9))
    fn.cur = portrait
    fn.exec_call(me + "AcceptFace", Code=fn.f(S + "Concat_StrStr", A=plain, B="s9"))
    fn.finish()
    fn.cur = ordinary
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    made = fn.exec_call(COMPONENT_CLASS + ":SetChoice", self_=look, Code=plain, Choice="face", Value=number)
    fn.exec_call(me + "AcceptFace", Code=out(made, "Result"))
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "RandomFace", [])
    last = max_face(fn)
    delta = fn.f(M + "RandomIntegerInRange", Min=1, Max=last)
    number = fn.f(M + "Percent_IntInt", A=fn.f(M + "Add_IntInt", A=fn.get("CurrentFace"), B=delta),
                  B=fn.f(M + "Add_IntInt", A=last, B=1))
    fn.exec_call(me + "PickFace", Number=number)
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "ResetOlof", [])
    named = fn.f(M + "Greater_IntInt", A=fn.f(S + "Len", S=fn.get("OlofCode")), B=0)
    fn.exec_call(me + "AcceptFace", Code=fn.f(M + "SelectString", A=fn.get("OlofCode"), B=fn.get("DefaultCode"), bPickA=named))
    fn.finish()
    BP.compile_blueprint(wbp)
    editor_actions(wbp, data)

    # Roll a full ordinary look. The save layer restores locked features when wearing the portrait.
    fn = Fn(wbp, "RandomLook", [])
    look = other_get(fn, out(fn.exec_call(me + "SelfAvatar"), "Avatar"), "Look", AVATAR_CLASS)
    fn.exec_call(COMPONENT_CLASS + ":SetChoice", self_=look, Code=other_get(fn, look, "LookCode", COMPONENT_CLASS),
                 Choice="face", Value=fn.f(M + "RandomIntegerInRange", Min=0, Max=8))
    loop = fn.macro("ForEachLoop", Array=fn.get("ChoiceKeys"))
    fn.cur = out(loop, "LoopBody")
    i = out(loop, "Array Index")
    start = get_at(fn, fn.get("ChoiceStart"), i)
    count = get_at(fn, fn.get("ChoiceCount"), i)
    roll = fn.f(M + "RandomIntegerInRange", Min=0, Max=fn.f(M + "Subtract_IntInt", A=count, B=1))
    value = get_at(fn, fn.get("ValueList"), fn.f(M + "Add_IntInt", A=start, B=roll))
    # #3489: a child stays a child and a grown-up a grown-up; a child keeps its age and gets no grey hair or beard
    is_key = lambda k: fn.f(S + "EqualEqual_StrStr", A=out(loop, "Array Element"), B=k)  # noqa: E731
    young = fn.f(M + "EqualEqual_IntInt", A=fn.f(COMPONENT_CLASS + ":ChoiceValue", pin="Value", self_=look, Choice="kind"), B=0)
    fn.cur, _ = fn.branch(fn.f(M + "Not_PreBool", A=fn.any(is_key("kind"), fn.all(young, fn.any(*(is_key(k) for k in ("age", "grey", "facial")))))))
    low, high = fn.f(M + "SelectInt", A=105, B=155, bPickA=young), fn.f(M + "SelectInt", A=155, B=195, bPickA=young)
    value = fn.f(M + "SelectInt", A=fn.f(M + "RandomIntegerInRange", Min=low, Max=high), B=value, bPickA=is_key("height"))
    value = fn.f(M + "SelectInt", A=fn.f(M + "RandomIntegerInRange", Min=AGE["adult"][0], Max=AGE["adult"][1]), B=value, bPickA=is_key("age"))  # #3479
    # #3482: "style" is only the knitted cap now: roll it one time in five, after the hairstyle, and a beard's own colour as seldom
    fn.cur, skip_cap = fn.branch(fn.any(fn.f(M + "Not_PreBool", A=fn.any(is_key("style"), is_key("beard"))),
                                        fn.f(M + "EqualEqual_IntInt", A=fn.f(M + "RandomIntegerInRange", Min=0, Max=4), B=0)))
    fn.exec_call(COMPONENT_CLASS + ":SetChoice", self_=look, Code=other_get(fn, look, "LookCode", COMPONENT_CLASS),
                 Choice=out(loop, "Array Element"), Value=value)
    fn.cur = out(loop, "Completed")
    fn.exec_call("/Script/UMG.EditableTextBox:SetText", self_=fn.get("CodeBox"),
                 InText=text_of(fn, other_get(fn, look, "LookCode", COMPONENT_CLASS)))
    fn.exec_call(me + "Apply")
    fn.finish()
    BP.compile_blueprint(wbp)

    # #2348 PreviewOuter(On): while the menu is open the own mirror figure wears the chosen outer layer (src/main.js
    # Ghost.outerPreview → stepOuter's preview). It looks the figure up as SelfAvatar does but makes none (also from Destruct).
    avatar_cls = u.load_class(None, AVATAR_CLASS)
    fn = Fn(wbp, "PreviewOuter", [("On", BOOL)])
    found = fn.exec_call("GameplayStatics:GetAllActorsOfClass", ActorClass=AVATAR_CLASS)
    loop = fn.macro("ForEachLoop", Array=out(found, "OutActors"))
    fn.cur = out(loop, "LoopBody")
    look = other_get(fn, cast(fn, out(loop, "Array Element"), avatar_cls), "Look", AVATAR_CLASS)
    mine_, _ = fn.branch(other_get(fn, look, "CaptureOnly", COMPONENT_CLASS))
    fn.cur = mine_
    other_set(fn, look, "OuterPreview", COMPONENT_CLASS, fn.params["On"])
    fn.cur = out(loop, "Completed")
    fn.finish()
    BP.compile_blueprint(wbp)

    fn = Fn(wbp, "Done", [])
    fn.exec_call(me + "PreviewOuter", On=False)
    fn.exec_call("/Script/UMG.Widget:RemoveFromParent")
    fn.finish()

    BP.compile_blueprint(wbp)
    avatar_editor.keys(wbp)
    avatar_editor.bind(wbp, handlers)
    compiled(wbp, list(MENU_FUNCTIONS) + ["EventGraph"])
    default = u.get_default_object(wbp.generated_class())
    groups = data["editor"]["categories"]
    for choice in menu_choices:
        if choice["key"] in ("bodyBuild", "grey"):
            default.set_editor_property("Names_" + choice["key"], [v["name"] for v in choice["values"]])
    default.set_editor_property("TabViews", [data["editor"]["tabs"][g["key"]] for g in groups])
    default.set_editor_property("View", "body")
    for prop, field in (("FieldKeys", "key"), ("FieldViews", "view")):
        default.set_editor_property(prop, [spec[field] for g in groups for spec in g["fields"]])
    for key, value in choice_defaults(menu_choices).items():
        default.set_editor_property(key, value)
        if key in restricted:
            default.set_editor_property("All" + key, value)
            default.set_editor_property("Free" + key, [v for v, c in zip(value, menu_choices) if c["key"] not in FIXED_CHOICES])
    ASSETS.set_metadata_tag(wbp, "Lunden.MenuTree", MENU_TREE)
    return wbp


def rest_legs_up():
    """#2669: per rest spot, the long sit (measurements.json spawn.restLegsUp; empty for an older export: plain sitting)."""
    spawn = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))["spawn"]
    return [bool(v) for v in spawn.get("restLegsUp", {}).get("legsUp", [])]


def mirror_rows(looks):
    """#2904: the flat's mirror glasses besides the hall's, and the visited flats' (#3110), from the imported export."""
    return mirror_glass.all_rows(PROJECT / "Import", looks["mirror"]["centre"])


def spec_hash(data_text, parts_text, life_text, social_text):
    h = hashlib.sha256()
    # line endings normalised, so a CRLF (autocrlf) checkout hashes the script like LF (#2309)
    for part in (Path(__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_editor.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_editor_preview.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_editor_preview.pp.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(menu_look.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_portrait.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_portrait.olof_portrait.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 (REPO / "models/olof-portrait-desktop.glb").read_bytes(), avatar_portrait.WEB_ATLAS.read_bytes(),
                 Path(avatar_life.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(mirror_glass.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_social.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 Path(avatar_idle.__file__).read_bytes().replace(b"\r\n", b"\n"),
                 avatar_sleep.stamp_bytes(),  # #2348
                 avatar_hair.stamp_bytes(),  # #3482
                 person_look.stamp_bytes(),  # #3530
                 peer_held.stamp_bytes(),  # #2348
                 self_hit.stamp_bytes(),  # #2348
                 ride_crash.stamp_bytes(),  # #3486
                 flight_view.stamp_bytes(),  # #3475
                 jump_view.stamp_bytes(),  # #3537
                 death_scene.stamp_bytes(),  # #3476
                 mirror_typing.stamp_bytes(),  # #2348
                 avatar_social.PHONE_DATA.read_bytes().replace(b"\r\n", b"\n"),  # #2348
                 avatar_social.REACH_DATA.read_bytes().replace(b"\r\n", b"\n"),  # #2348
                 data_text.encode(), parts_text.encode(), life_text.encode(), social_text.encode(),
                 json.dumps(rest_legs_up()).encode(), json.dumps(mirror_rows(json.loads(data_text))).encode(),
                 json.dumps(gym_pump.constants(), sort_keys=True).encode(),  # #3011
                 u.SystemLibrary.get_engine_version().encode()):
        h.update(hashlib.sha256(part).digest())
    return h.hexdigest()


def main(argv):
    force, check = "--force" in argv, "--check" in argv
    data_text = DATA_FILE.read_text(encoding="utf-8")
    data = json.loads(data_text)
    parts_text = PARTS_FILE.read_text(encoding="utf-8").replace("\r\n", "\n")
    parts = json.loads(parts_text)
    life_text = (REPO / "tools/unreal-engine/avatar-life.json").read_text(encoding="utf-8").replace("\r\n", "\n")
    life = json.loads(life_text)
    social_text = (REPO / "tools/unreal-engine/avatar-social.json").read_text(encoding="utf-8").replace("\r\n", "\n")
    social = json.loads(social_text)  # #2672
    spec = spec_hash(data_text, parts_text, life_text, social_text)
    assets = [COMPONENT, MATERIAL, LENS_MATERIAL, avatar_life.PUFF_MATERIAL, LOOK_SKELETON, IK_LOOK, RTG, ABP, MIRROR_MATERIAL, MIRROR, MENU, MIRROR_LEVEL] + [PIECES + "/" + p["name"] for p in parts["pieces"]]
    portraits = avatar_portrait.PACKAGES
    assets += [*portraits, avatar_editor_preview.MATERIAL, *avatar_hair.packages(parts)]
    missing = [p for p in assets if not ASSETS.does_asset_exist(p)]
    have = ASSETS.get_metadata_tag(ASSETS.load_asset(COMPONENT), SPEC_TAG) if not missing else None
    if "--portrait-only" in argv:
        if any(path not in portraits + [avatar_editor_preview.MATERIAL] for path in missing):
            raise RuntimeError(f"Build the existing avatar before importing the portrait: {missing}")
        mat = avatar_life.build_look_material(MATERIAL, REGION_PARAMS, life, social["kiss"])
        import_pieces(parts, mat)
        avatar_portrait.install(GLB_DIR, ASSETS.load_asset(LOOK_SKELETON), import_glb, parts)
        bp = build_component(data, parts, life, social)
        build_menu(data)
        ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
        for path in [MATERIAL, COMPONENT, MENU, LOOK_SKELETON] + [PIECES + "/" + piece["name"] for piece in parts["pieces"]]:
            if not ASSETS.save_asset(path, only_if_is_dirty=path not in (MATERIAL, COMPONENT, MENU)):
                raise RuntimeError("Could not save " + path)
        u.log("LUNDEN_AVATAR_PORTRAIT_BUILD_OK")
        return
    if "--mirror-only" in argv:
        if missing:
            raise RuntimeError(f"Build the existing avatar looks before updating the mirror: {missing}")
        build_mirror_material()
        build_mirror(data)
        ASSETS.set_metadata_tag(ASSETS.load_asset(COMPONENT), SPEC_TAG, spec)
        for package in (MIRROR_MATERIAL, MIRROR, COMPONENT):
            if not ASSETS.save_asset(package, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {package}")
        u.log("LUNDEN_AVATAR_MIRROR_BUILD_OK")
        return
    if "--pump-only" in argv:  # #3011: the arm pump: ABP_LundenLook, the component (and the menu that calls it), the mirror
        if missing:
            raise RuntimeError(f"Build the existing avatar looks before adding the arm pump: {missing}")
        core = ASSETS.load_asset(PIECES + "/" + parts["core"])
        build_anim(ASSETS.load_asset(RTG), core, reuse=True)
        bp = build_component(data, parts, life, social)
        anim_pull_head(social)
        build_menu(data)
        build_mirror(data)
        ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
        for package in (ABP, COMPONENT, MENU, MIRROR):
            if not ASSETS.save_asset(package, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {package}")
        u.log("LUNDEN_AVATAR_PUMP_BUILD_OK")
        return
    # #2670 --choices-only, #2348 --material-only, #3233 --pieces-only: one part of the looks anew; #2348: they combine
    # in one editor start (material, then the pieces on it, then the component's functions and the menu)
    partial = [f for f in ("--material-only", "--pieces-only", "--choices-only") if f in argv]
    if partial:
        if [p for p in missing if (p not in (MENU, avatar_editor_preview.MATERIAL) or "--choices-only" not in partial) and (p not in (LENS_MATERIAL, avatar_life.PUFF_MATERIAL) or "--material-only" not in partial)]:  # (the menu itself is made when missing)
            raise RuntimeError(f"Build the existing avatar looks before updating {', '.join(partial)}: {missing}")
        saves = []  # (package, only if dirty)
        if "--material-only" in partial:  # the looks' materials alone, each filled anew in place (#3161: the puff too)
            build_material(life, social)
            saves += [(MATERIAL, False), (LENS_MATERIAL, False), (avatar_life.PUFF_MATERIAL, False)]
        if "--pieces-only" in partial:  # only the pieces' GLBs changed (their data), the rest of the looks as it is
            import_pieces(parts, ASSETS.load_asset(MATERIAL))
            avatar_portrait.install(GLB_DIR, ASSETS.load_asset(LOOK_SKELETON), import_glb, parts)
            # (only the imported pieces are dirty: the others stay as committed, without their LFS locks)
            saves += [(PIECES + "/" + p["name"], True) for p in parts["pieces"]]
        if "--choices-only" in partial:  # the component's code functions and the look menu, from the existing pieces
            build_component(data, parts, life, social)
            build_menu(data)
            saves.append((MENU, False))
        ASSETS.set_metadata_tag(ASSETS.load_asset(COMPONENT), SPEC_TAG, spec)
        for package, dirty_only in saves + [(COMPONENT, False)]:
            if not ASSETS.save_asset(package, only_if_is_dirty=dirty_only):
                raise RuntimeError(f"Could not save {package}")
        for flag, ok in (("--material-only", "LUNDEN_AVATAR_MATERIAL_BUILD_OK"), ("--pieces-only", "LUNDEN_AVATAR_PIECES_BUILD_OK"),
                         ("--choices-only", "LUNDEN_AVATAR_CHOICES_BUILD_OK")):
            if flag in partial:
                u.log(ok)
        return
    if check:
        if missing or have != spec:
            raise RuntimeError(f"avatar looks out of date: missing {missing}, spec {have} != {spec}")
        log(f"check ok ({len(assets)} assets, spec {spec[:12]})")
        u.log("LUNDEN_AVATAR_LOOKS_OK")
        return
    if not force and not missing and have == spec:
        log(f"unchanged, nothing saved (spec {spec[:12]})")
        u.log("LUNDEN_AVATAR_LOOKS_OK")
        return
    mat = build_material(life, social)
    import_pieces(parts, mat)
    avatar_portrait.install(GLB_DIR, ASSETS.load_asset(LOOK_SKELETON), import_glb, parts)
    core = ASSETS.load_asset(PIECES + "/" + parts["core"])
    build_ik_rig(core)
    rtg = build_retargeter(core)
    build_anim(rtg, core, reuse=True)  # (#3466: in place when it exists, like the rig)
    bp = build_component(data, parts, life, social)
    anim_pull_head(social)
    # #3466: a new variable can be needed both ways: the peers (built by build_player.py) read the look component, the mirror
    # writes to the player. Then run --no-mirror, build_player.py and --mirror-only, which also writes the stamp.
    no_mirror = "--no-mirror" in argv
    if not no_mirror:
        build_mirror_material()
        build_mirror(data)
    build_menu(data)
    if not no_mirror:
        ASSETS.set_metadata_tag(bp, SPEC_TAG, spec)
    for path in assets:
        if path == MIRROR_LEVEL or no_mirror and path in (MIRROR, MIRROR_MATERIAL):
            continue
        if not ASSETS.save_asset(path, only_if_is_dirty=False):
            raise RuntimeError("Could not save " + path)
    if no_mirror:
        u.log("LUNDEN_AVATAR_LOOKS_NO_MIRROR_OK")
        return
    build_mirror_level(data)  # after BP_LundenMirror is saved: the level holds one instance
    report["spec"] = spec
    (PROJECT / "Saved/avatar-looks-build.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    log(f"built {len(assets)} assets (spec {spec[:12]})")
    u.log("LUNDEN_AVATAR_LOOKS_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
