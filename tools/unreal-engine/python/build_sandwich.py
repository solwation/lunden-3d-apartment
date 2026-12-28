"""Build L1007's sandwich (#2916, part of #2641; src/cooking.js dispense / dab / spread / slice / cut / addTopping / eat).

    run-python.ps1 tools/unreal-engine/python/build_sandwich.py [<measurements.json>] [--force | --check]

sandwich-contract.json (sandwich-contract.mjs) carries the web's amounts, bites and texts; measurements.json the carry items
by their store type (the bread bag, the butter, the cheese, the cucumber, the kitchen knife, the butter knife, the cheese
slicer and the cutting board) and the plates (interaction.microwave.plates). This builder makes
Generated/Kitchen/Level_l1007_sandwich with one BP_LundenSandwich actor, drawn with engine shapes (a bread slice, a butter
layer, a cheese slice and up to six cucumber slices; *assumption*: the web's lifemodels.js shapes are not exported) and a
Visibility pick box. #2341: up to nine slices at once (the board's nine spots). The actor is the slice worked on (the one in
the hand, in the toaster or last touched; the toaster, the ducks and the hand's bite read it); the other eight are spares
with their own shapes and pick boxes, riding their board or plate. Touching a spare swaps it in (Aim / Swap), the worked
slice taking its place, unless the worked one is in the hand or the toaster.
  Use(Held, HasHeld, Hit, Carry) -> Used, Place, PlaceLocation, PlaceRotation   (Carry: the hit is a carry thing)
                 #2341: the E (src/life.js / cooking.js: the first allowed action), BPC_LundenHand.TryUse after the toaster
                 (sandwich_hand.py), which keeps the hand from taking a carry thing while a slice is held:
                 - the empty hand at the bread bag put down outside its pantry slot: a slice of bread into the hand
                   (dispense; crumbs by the bag, #388; the worked slice lying somewhere becomes a spare); an empty bag
                   (or one at home) is taken instead; #3380: the right button (the pad's LT) takes a bag with slices left too (BagKeys, each tick;
                   the web's menu row "ta brödpåsen");
                 - a slice of bread in the hand at the board or a plate: laid on its first free spot (life.js putOn, the
                   carrier used); at a carry surface (a worktop): put down loose there, turned as the view;
                 - the cheese or the cucumber in the hand at the board: put down on its first free spot (the cucumber
                   only on spot 0; Place: the hand releases it there);
                 - the cheese slicer at the cheese (or the board it lies on): a cheese slice (12 g) onto the board's first
                   free result spot, or beside the block on a worktop ("Lägg osten på skärbrädan eller bänken först");
                   the kitchen knife at the cucumber on the board: a 10 g slice ("Lägg gurkan på skärbrädan först", the
                   last 10 g the end); the board flat and not in the hand ("Lägg skärbrädan på arbetsbänken först");
                   the tool and the board dirty;
                 - the empty hand at a cheese or cucumber slice: into the hand; with it, E at a slice of bread puts it
                   on (addTopping, "Mackan rymmer inte mer"), at the board onto a free result spot, at a worktop loose;
                 - the butter knife at the butter: a dab (LIFE.butter.g), the knife dirty; at a slice: the butter layer
                   (spread; "Smöret ska ligga under pålägget"); the fried egg at a slice: onto it (#3156);
                 - the cutting board in the hand at a plate: the slices on the board's result spots (1-8) onto the
                   plate's free spots (cooking.js pushSlices; "Det finns inga skivor på brädan", "Tallriken är full");
                 - the empty hand at a slice of bread: taken into the hand (from a plate it remembers the plate).
                 The first layer (and every bite) completes makeSandwich.prep, the last bite makeSandwich.eat
                 (BPC_LundenTasks.CompleteGoal; src/tasks.js: a breadSlice with parts).
  Click(Held, HasHeld, Hit) -> Used, Bit
                 BPC_LundenHand.TryFlashlightClick (a click / the pad's RT, the web's use): the slice in the hand is
                 bitten (four bites; #2900: a crumb on the table or worktop under it, else at the feet, through
                 BP_LundenMess.BiteCrumb; a plate it was taken from dirty). The last bite eats it up.
Save: the active player's KitchenValues keep l1007.sandwich.bag / .butter / .cheese / .cucumber (what is left; missing =
full, as the web's restock), .exists, .bites, .b (butter on it), .c (cheese slices), .u (cucumber slices), .load (the
butter knife's dab), #2341 .w / .s / .p (board or plate, spot, plate row), .f (the plate it was taken from), .h (held),
the spares' .x<i>.<w s p b u c k e t> and the cheese / cucumber slices' .q<i>.<k w s lx ly lz lyaw>. A slice saved in the
hand lies on a free spot of the board after a restart.
Återställ hemmet clears KitchenValues.
Build after build_dishes.py, build_mess.py and build_tasks.py, before build_hand.py.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import shared_mouth  # noqa: E402
import pad_input  # noqa: E402  #3380
import say_hud  # noqa: E402  #2874
from build_coffee import visibility_pick  # noqa: E402
from build_clubhouse import material  # noqa: E402
from build_stats import count_function  # noqa: E402  #2876
from build_network import join  # noqa: E402  #2341: the shared room's slices
from build_network_peers import local_value, split as split_text, string_eq  # noqa: E402

PATH = "/Game/Lunden/Kitchen/BP_LundenSandwich"
LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_sandwich"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
DISHES = pp.class_path("/Game/Lunden/Dishes/BPC_LundenDishes")
TASKS = pp.class_path("/Game/Lunden/Tasks/BPC_LundenTasks")
MESS = pp.class_path("/Game/Lunden/Kitchen/BP_LundenMess")
HOB = pp.class_path("/Game/Lunden/Kitchen/BP_LundenHob")  # #3156: the fried egg (build_hob.py, built before this)
HAND = "/Game/Lunden/Player/BPC_LundenHand"  # #3156: the blocks riding the board are saved as placed things (RememberHome)
ROOM_PATH = "/Game/Lunden/Network/Shared/BPC_LundenSharedRoom"  # #2341: the shared room's table and commands
ROOM = pp.class_path(ROOM_PATH)
MAP = "/Script/Engine.BlueprintMapLibrary:"
K, A, S, G = "KismetSystemLibrary:", "KismetArrayLibrary:", "KismetStringLibrary:", "GameplayStatics:"
M_BREAK = "KismetMathLibrary:BreakVector"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = Path(__file__).resolve().parents[3]
CONTRACT = REPO / "tools/unreal-engine/sandwich-contract.json"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
KEY = "l1007.sandwich."
MAX_CUCUMBER = 6  # LIFE.sandwich.max layers: at most six cucumber slices can show
TOASTED = 0x9a6328  # #2341: toasted bread (*guess*: a golden brown)
USED = 1  # BPC_LundenDishes' cleanliness level for 'used' (dishes-contract.json levels)
# #2341: several slices (src/cooking.js dispense / life.js putOn / pushSlices). The actor is the slice worked on (the one in
# the hand, in the toaster or last touched); the others are spares, drawn by their own shapes, swapped in when touched.
PLATE_AIM = 7.0  # cm: an aim this close to a slice on a plate means the slice, not the plate (as build_sausages.py)
SPARES = 8  # with the actor nine slices: the board's nine spots (ITEMS.board.carrier.slots)
DIRTY = 2
SPARE_FIELDS = (("Where", "XWhere", pp.INT), ("Spot", "XSpot", pp.INT), ("PlateI", "XPlate", pp.INT), ("Bites", "XBites", pp.INT),
                ("HasButter", "XButter", pp.BOOL), ("CheeseN", "XCheese", pp.INT), ("CucN", "XCuc", pp.INT),
                ("EggN", "XEgg", pp.INT), ("Toasted", "XToasted", pp.BOOL),
                # #2341: a slice lying loose (Where 2): where the web laid it (Unreal cm, the surface under it) and its yaw
                ("LooseX", "XLooseX", pp.REAL), ("LooseY", "XLooseY", pp.REAL), ("LooseZ", "XLooseZ", pp.REAL),
                ("LooseYaw", "XLooseYaw", pp.REAL))
LOOSE = 2  # #2341: Where / XWhere of a slice lying loose (the web's `world` place); 0 the board, 1 a plate
# the shapes (cm; *assumption*, read off lifemodels.js breadSlice / cheeseSlice / cucumberSlice by eye)
BREAD = (11.0, 10.0, 1.4)
LIFT_CM = 0.3  # the bread's bottom over the board's top face (cm)
# where the held sandwich rides in front of the camera (cm, camera frame; *assumption*)
HAND_AT = (32.0, 9.0, -14.0)
CUCUMBER_SPOTS = [(-2.6, -2.4), (2.6, -2.4), (-2.6, 2.4), (2.6, 2.4), (0.0, 0.0), (0.0, -3.2)]
COLOURS = {"bread": 0xe8d3a8, "butter": 0xf5e27a, "cheese": 0xf6dc7e, "cucumber": 0x9cc46a}  # lifemodels.js M
# #2341: cheese and cucumber slices as things of their own (src/cooking.js slice / cut lay them on the board's result spots
# or beside the block on the worktop; the hand moves them onto the bread, addTopping). PIECES of them at once, the board's
# eight result spots. Where: 0 on the board's spot, 1 on a plate's spot (#3156), 2 lying loose, 3 in the hand.
PIECES = 8
PIECE_PLATE, PIECE_LOOSE, PIECE_HAND = 1, 2, 3  # (#3156: 1 on the plate of its QPlate row, as pushSlices lays it)
PIECE_HAND_AT = (30.0, 8.0, -12.0)  # cm, camera frame (*assumption*, as HAND_AT)
PIECE_HAND_PITCH = 55.0  # degrees: the held slice tipped towards the eye (*assumption*)
CHEESE_SLICE = (BREAD[0] * 0.86, BREAD[1] * 0.84, 0.3)  # the shapes of the layers on the bread
CUCUMBER_SLICE = (3.6, 3.6, 0.4)
BESIDE_CM = 9.0  # cooking.js slicePlace: a slice off a block on the worktop lies 0.09 m beside it
HOME_NEAR = 12.0  # cm: the bread bag this close to its pantry slot is at home (taken with E), further away it gives slices
# the web's texts that are built from a name (cooking.js `Lägg ${nm(food)} …`, life.js take) and one of Unreal's own
EXTRA_TEXTS = {"cheeseWhere": "Lägg osten på skärbrädan eller bänken först",  # cooking.js slice check, nm(cheese)
               "cucumberWhere": "Lägg gurkan på skärbrädan först",  # cooking.js cut check, nm(cucumber)
               "station": "Lägg skärbrädan på arbetsbänken först",  # cooking.js stationReason
               "toasting": "Ta ut brödet ur brödrosten först"}  # (Unreal: one slice in the toaster is the worked one)
# #3156: the egg's white and yolk thickness (cm): src/eggmodels.js friedEgg's white extruded 0.25 cm; the yolk is a sphere
# flattened by the contract's yolkFlat. How far each layer below lifts it (cm, the shapes below: butter, cheese, cucumber)
EGG_WHITE_CM = 0.25
EGG_LIFT = (0.2, 0.35, 0.45)
VARIABLES = {
    "BagId": pp.NAME, "ButterId": pp.NAME, "CheeseId": pp.NAME, "CucumberId": pp.NAME, "KnifeId": pp.NAME,
    "ButterKnifeId": pp.NAME, "SlicerId": pp.NAME, "BoardId": pp.NAME,
    "Bread": ACTOR, "ButterLayer": ACTOR, "CheeseLayer": ACTOR, "Cucumbers": pp.array(ACTOR), "Pick": ACTOR, "Board": ACTOR,
    "BoardBox": ACTOR, "BoardTopCm": pp.REAL,
    "Exists": pp.BOOL, "InHand": pp.BOOL, "Bites": pp.INT, "HasButter": pp.BOOL, "CheeseN": pp.INT, "CucN": pp.INT,
    "Load": pp.REAL, "BagLeft": pp.REAL, "ButterG": pp.REAL, "CheeseG": pp.REAL, "CucumberG": pp.REAL,
    "BagFull": pp.REAL, "ButterFull": pp.REAL, "CheeseFull": pp.REAL, "CucumberFull": pp.REAL, "DabG": pp.REAL,
    "SliceG": pp.REAL, "CutG": pp.REAL, "EndG": pp.REAL, "BitesFull": pp.INT, "MaxLayers": pp.INT, "Dirty": pp.INT,
    "Texts": pp.array(pp.STRING), "LastRefusal": pp.STRING, "Profile": pp.STRING, "Loaded": pp.BOOL, "Got": pp.REAL,
    "Slices": pp.INT, "Spreads": pp.INT, "Dabs": pp.INT, "Toppings": pp.INT, "BitesTaken": pp.INT, "Eaten": pp.INT,
    "Crumbs": pp.INT, "HandAt": pp.VEC,
    # #3156: fried eggs on the bread (addTopping; one egg is drawn however many), the egg's two shapes, the bread's top (cm)
    "EggN": pp.INT, "EggWhite": ACTOR, "EggYolk": ACTOR, "BreadTop": pp.REAL,
    # #2341: the slice in the toaster (build_toaster.py places it), toasted or not, and the bread's two looks
    "InToaster": pp.BOOL, "Toasted": pp.BOOL, "BreadLooks": pp.array(pp.BP.get_object_reference_type(u.MaterialInterface)),
    # #2341: where the slice lies (Where 0 the board, 1 a plate, 2 loose; its Spot, the PlateI row, Loose*), the plate it
    # was taken from (From, -1 none), the spares (X*: XWhere -1 none) and their shapes, the plates, the carriers' spots,
    # scratch values
    "Where": pp.INT, "Spot": pp.INT, "PlateI": pp.INT, "From": pp.INT,
    "LooseX": pp.REAL, "LooseY": pp.REAL, "LooseZ": pp.REAL, "LooseYaw": pp.REAL,
    **{spare: pp.array(kind) for _, spare, kind in SPARE_FIELDS},
    **{"T" + active: kind for active, _, kind in SPARE_FIELDS},
    "XRoot": pp.array(ACTOR), "XBread": pp.array(ACTOR), "XButterL": pp.array(ACTOR), "XCheeseL": pp.array(ACTOR),
    "XEggW": pp.array(ACTOR), "XEggY": pp.array(ACTOR), "XPick": pp.array(ACTOR), "XCucs": pp.array(ACTOR),
    "PlateTags": pp.array(pp.NAME), "PlateIds": pp.array(pp.STRING), "PlateBoxes": pp.array(ACTOR),
    "BoardSpots": pp.array(pp.VEC), "PlateSpots": pp.array(pp.VEC), "LiftCm": pp.REAL, "PushFrom": pp.INT,
    "AimHit": ACTOR, "Found": pp.INT, "Moved": pp.INT, "Laid": pp.INT, "Pushed": pp.INT, "Swaps": pp.INT, "WasHeld": pp.BOOL,
    # #2341: the shared room's slices (unreal/Launcher/SharedLife.cs): its rows live, the rev shown, the report last sent,
    # the last command (tests), scratch, and counts (rebuilt from the room, reports sent)
    "SliceLive": pp.BOOL, "SliceRevText": pp.STRING, "SliceSent": pp.STRING, "SliceCommand": pp.STRING, "SlicePacket": pp.STRING,
    "SliceText": pp.STRING, "SliceRows": pp.array(pp.STRING), "SliceRevRow": pp.INT, "SliceFirst": pp.INT, "SliceHeld": pp.BOOL,
    "SliceK": pp.INT, "SliceApplied": pp.INT, "SliceShared": pp.INT,
    # #2341: the cheese and cucumber slices (Q*: kind 0 none, 1 cheese, 2 cucumber; where, spot, loose place), their shapes,
    # the one in the hand, the blocks and the bag as things, the bag's home, the carry surfaces, scratch and counts
    "QKind": pp.array(pp.INT), "QWhere": pp.array(pp.INT), "QSpot": pp.array(pp.INT),
    "QLooseX": pp.array(pp.REAL), "QLooseY": pp.array(pp.REAL), "QLooseZ": pp.array(pp.REAL), "QLooseYaw": pp.array(pp.REAL),
    "QRoot": pp.array(ACTOR), "QCheeseL": pp.array(ACTOR), "QCucL": pp.array(ACTOR), "QPick": pp.array(ACTOR),
    "HeldPiece": pp.INT, "PieceHandAt": pp.VEC, "CheeseThing": ACTOR, "CucumberThing": ACTOR, "BagThing": ACTOR,
    "BagHome": pp.VEC, "TakeBag": pp.BOOL, "BagTakes": pp.INT,  # (#3380: right-button tries at the bag)
    "SurfMin": pp.array(pp.VEC), "SurfMax": pp.array(pp.VEC), "Reach": pp.REAL,
    "AimAt": pp.VEC, "AimOk": pp.BOOL, "AimBest": pp.REAL, "QFound": pp.INT, "QSpotFound": pp.INT,
    "Cuts": pp.INT, "Dispensed": pp.INT, "LaidLoose": pp.INT, "PiecesTaken": pp.INT,
    # #3156: a cheese / cucumber slice on a plate (QWhere 1) is on the plate of this PlateIds row; pieces pushed or laid on a
    # plate (counts)
    "QPlate": pp.array(pp.INT), "PiecesPushed": pp.INT, "PiecesPlated": pp.INT,
    # #3156: the cheese and cucumber slices in the shared room (SharedLife.cs OfferPieces): as the bread slices' Slice*
    "PieceLive": pp.BOOL, "PieceRevText": pp.STRING, "PieceSent": pp.STRING, "PieceCommand": pp.STRING, "PiecePacket": pp.STRING,
    "PieceText": pp.STRING, "PieceRows": pp.array(pp.STRING), "PieceRevRow": pp.INT, "PieceApplied": pp.INT, "PieceShared": pp.INT,
    # #3156: the cheese and the cucumber ride the cutting board (src/items.js: what lies on the board is its child): the
    # blocks, their grab boxes and export ids, where each was last saved, and how often one was laid on the board / saved
    "Blocks": pp.array(ACTOR), "BlockBoxes": pp.array(ACTOR), "BlockIds": pp.array(pp.NAME), "BlockLast": pp.array(pp.VEC),
    "BlockRides": pp.INT, "BlockSaves": pp.INT,
    "PlateBest": pp.REAL, "PlateTarget": ACTOR,  # (#3156: Retarget's nearest on the plate)
}
FUNCTIONS = ("CountStat", "Refuse", "Is", "LayerCount", "Show", "PlateActor", "Carrier", "SpotAt",
             "BoardRel", "OnBoard", "BlockAt", "OnSurface", "Occupied", "FreeSpot",
             "FreePiece", "FreePieceSpot", "PlacePiece", "ShowPiece", "Busy", "Name", "Station", "SurfaceAim",
             "FreeSpare", "CanPark", "Place", "PlaceSpare", "ShowSpare", "Park", "Swap", "Aim", "SoilPlate",
             "SliceReport", "ShareSlices", "ApplySharedSlices", "SyncSharedSlices", "SaveSandwich",
             "PieceReport", "SharePieces", "ApplySharedPieces", "FollowBoard",
             "Setup", "Soil", "Goal", "Crumb", "BiteCrumb", "Lay", "LayLoose", "Push", "Bite", "FeedBite", "Retarget",
             "MakePiece", "Use", "Click", "BagKeys", pad_input.FUNCTION)
CONTRACT_TEXTS = ("bagEmpty", "butterEmpty", "cheeseEmpty", "cucumberEnd", "loaded", "unloaded", "buttered", "under", "full",
                  "noBread", "boardFull", "plateFull", "noSlices", "eggRaw")
TEXTS = CONTRACT_TEXTS + tuple(EXTRA_TEXTS)
# #3380: the web takes a bag with slices left from its menu's second row (src/life.js take); Unreal's E has no menu
TAKE_HINT = ("Högerklick: ta brödpåsen", "LT: ta brödpåsen")

_SPOTS = json.loads(CONTRACT.read_text(encoding="utf-8"))
BOARD_SPOTS, PLATE_SPOTS = len(_SPOTS["board"]["spots"]), len(_SPOTS["plate"]["spots"])  # (#2341: 9 and 6)
# the saved values (KitchenValues l1007.sandwich.<key>): "shift" is saved + 1 (missing = -1)
FIELDS = (("bag", "BagLeft", None), ("butter", "ButterG", None), ("cheese", "CheeseG", None), ("cucumber", "CucumberG", None),
          ("load", "Load", None), ("bites", "Bites", "int"), ("c", "CheeseN", "int"), ("u", "CucN", "int"),
          ("exists", "Exists", "bool"), ("b", "HasButter", "bool"), ("e", "EggN", "int"),  # (#3156: e, the eggs)
          ("t", "InToaster", "bool"), ("tst", "Toasted", "bool"),  # (#2341)
          ("w", "Where", "int"), ("s", "Spot", "int"), ("p", "PlateI", "int"), ("f", "From", "shift"),  # (#2341)
          ("h", "InHand", "bool"),
          ("lx", "LooseX", None), ("ly", "LooseY", None), ("lz", "LooseZ", None), ("lyaw", "LooseYaw", None))  # (#2341)
# #2341: a cheese or cucumber slice's values: l1007.sandwich.q<i>.<key>
PIECE_SAVE = (("k", "QKind", "int"), ("w", "QWhere", "int"), ("s", "QSpot", "int"), ("p", "QPlate", "int"),  # (#3156: p)
              ("lx", "QLooseX", None), ("ly", "QLooseY", None), ("lz", "QLooseZ", None), ("lyaw", "QLooseYaw", None))
# #2341: a spare's values: l1007.sandwich.x<i>.<key>
SPARE_SAVE = (("w", "XWhere", "shift"), ("s", "XSpot", "int"), ("p", "XPlate", "int"), ("b", "XBites", "int"),
              ("u", "XButter", "bool"), ("c", "XCheese", "int"), ("k", "XCuc", "int"), ("e", "XEgg", "int"),
              ("t", "XToasted", "bool"),
              ("lx", "XLooseX", None), ("ly", "XLooseY", None), ("lz", "XLooseZ", None), ("lyaw", "XLooseYaw", None))


def to_value(g, value, kind):
    if kind == "int":
        return g.op("Conv_IntToDouble", InInt=value)
    if kind == "shift":
        return g.op("Conv_IntToDouble", InInt=g.op("Add_IntInt", A=value, B=1))
    if kind == "bool":
        return g.op("SelectFloat", A=1.0, B=0.0, bPickA=value)
    return value


def from_value(g, value, kind):
    if kind == "int":
        return g.op("Round", A=value)
    if kind == "shift":
        return g.op("Subtract_IntInt", A=g.op("Round", A=value), B=1)
    if kind == "bool":
        return g.op("Greater_DoubleDouble", A=value, B=0.5)
    return value


def spare_key(g, index, field, letter="x"):
    return g.pure(S + "Concat_StrStr", A=g.pure(S + "Concat_StrStr", A=KEY + letter, B=g.pure(S + "Conv_IntToString", InInt=index)),
                  B="." + field)


def put(g, array, index, value):
    g.run(A + "Array_Set", TargetArray=g.get(array), Index=index, Item=value, bSizeToFit=False)


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def either(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanOR", A=first, B=other)
    return first


def hide(g, thing, hidden):
    """A shape shown or not by its mesh component's visibility (#2341): the hand unhides a carried board's or plate's
    attached actors (hand_inventory.py SetCarryHidden), which must not bring back a layer that is not there."""
    mesh = g.cast(thing, ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    g.run("SceneComponent:SetVisibility", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", mesh),
          bNewVisibility=g.op("Not_PreBool", A=hidden), bPropagateToChildren=False)


def unhide(g, root):
    """#2341: a slice laid loose rides nothing, so a board hidden earlier (somebody else held it: BPC_LundenSharedThings
    hides a hidden thing's attached actors) must not leave it hidden; what shows is decided by the components (hide)."""
    g.run("Actor:SetActorHiddenInGame", target=root, bNewHidden=False)
    child, _, done = g.loop(g.pure("Actor:GetAttachedActors", result="OutActors", target=root, bResetArray=True, bRecursivelyIncludeAttachedActors=True))
    g.run("Actor:SetActorHiddenInGame", target=child, bNewHidden=False)
    g.exec = done


def lying(g):
    """The worked slice lies on the board or a plate (not eaten, in the hand or in the toaster)."""
    return both(g, g.get("Exists"), g.op("Not_PreBool", A=g.get("InHand")), g.op("Not_PreBool", A=g.get("InToaster")))


def merge(g, pins, y):
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    return g.fork(pp.out(node, "then"), y)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def inc(g, name, by=1):
    g.set(name, g.op("Add_IntInt", A=g.get(name), B=by))


def text(g, name):
    return g.item(g.get("Texts"), TEXTS.index(name))


def refuse(g, me, name, y):
    """A branch's false pin -> refuse with the contract's text and return Used."""
    def at(pin):
        r = g.fork(pin, y)
        r.run(me + "Refuse", Text=text(r, name))
        r.ret(Used=True)
    return at


def slice_fields(g, h, values):
    """One slice as the launcher's report has it: `h,w,s,p,n,b,c,u,e,t,x,y,z,yaw` (SharedLife.OfferSlices; x y z yaw the
    loose place, whole cm and degrees)."""
    ints = [h, *values]
    ints = [g.op("SelectInt", A=1, B=0, bPickA=v) if k in (5, 9) else g.op("Round", A=v) if k >= 10 else v
            for k, v in enumerate(ints)]
    return join(g, [g.pure(S + "Conv_IntToString", InInt=v) for v in ints], ",")


def share_functions(bp, me):
    """#2341: the bread slices and sandwiches in the shared room (unreal/Launcher/SharedLife.cs, its comment has the wire).
    The game knows no room ids: it tells what it has (ShareSlices after every change, SaveSandwich) and rebuilds the worked
    slice and the spares from the room's rows whenever their rev is new (ApplySharedSlices): the one in the hand or the
    toaster is the worked one, else the first. Offline, nothing changes."""
    # SliceReport() -> Text: `<bag>\t<slice>\t…`, the worked slice first (when it exists), then the spares in use
    g, _ = pp.function(bp, "SliceReport", [], [("Text", pp.STRING)])
    g.set("SliceText", g.pure(S + "Conv_DoubleToString", InDouble=g.get("BagLeft")))
    none = g.branch(g.get("Exists"))
    h = g.op("SelectInt", A=1, B=g.op("SelectInt", A=2, B=0, bPickA=g.get("InToaster")), bPickA=g.get("InHand"))
    g.set("SliceText", join(g, [g.get("SliceText"), slice_fields(g, h, [g.get(v) for v in (
        "Where", "Spot", "PlateI", "Bites", "HasButter", "CheeseN", "CucN", "EggN", "Toasted",
        "LooseX", "LooseY", "LooseZ", "LooseYaw")])], "\t"))
    g = merge(g, [g.exec, none], 300)
    where, i, done = g.loop(g.get("XWhere"))
    g.branch(g.op("GreaterEqual_IntInt", A=where, B=0))
    g.set("SliceText", join(g, [g.get("SliceText"), slice_fields(g, 0, [where, *(g.item(g.get(v), i) for v in (
        "XSpot", "XPlate", "XBites", "XButter", "XCheese", "XCuc", "XEgg", "XToasted",
        "XLooseX", "XLooseY", "XLooseZ", "XLooseYaw"))])], "\t"))
    g.exec = done
    g.ret(Text=g.get("SliceText"))

    def room(h):
        found = h.pure("Actor:GetComponentByClass", target=h.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=ROOM)
        missing = h.branch(valid(h, found))
        return pp.cast_component(h, found, ROOM_PATH), missing

    # ShareSlices(): what we have now, told once (`shared sl <rev> <report>`) while the room's slices are live
    g, _ = pp.function(bp, "ShareSlices")
    g.branch(g.get("Loaded"))
    g.branch(g.get("SliceLive"))
    report = local_value(g, "Report", pp.STRING, pp.out(g.run(me + "SliceReport"), "Text"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=report, B=g.get("SliceSent")))
    g.set("SliceCommand", join(g, ["shared\tsl", g.get("SliceRevText"), report], "\t"))
    shared, _ = room(g)
    g.branch(pp.out(g.run(ROOM + ":SendShared", target=shared, Command=g.get("SliceCommand")), "Sent"))
    g.set("SliceSent", report)
    inc(g, "SliceShared")

    # ApplySharedSlices(Packet): the Shared table's `sl-rev <rev> <bag>` and `sl h w s p n b c u e t` rows; a new rev
    # rebuilds the slices (and the bag's count) from them
    g, p = pp.function(bp, "ApplySharedSlices", [("Packet", pp.STRING)])
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Packet"], B=g.get("SlicePacket")))
    g.set("SlicePacket", p["Packet"])
    rows = local_value(g, "Rows", pp.array(pp.STRING), split_text(g, p["Packet"], "\n"))
    g.set("SliceRevRow", -1)
    g.run(A + "Array_Clear", TargetArray=g.get("SliceRows"))
    row, i, done = g.loop(rows)
    fields = local_value(g, "Fields", pp.array(pp.STRING), split_text(g, row, "\t"))
    count = g.pure(A + "Array_Length", TargetArray=fields)
    not_rev = g.branch(both(g, ieq(g, count, 3), string_eq(g, g.item(fields, 0), "sl-rev")))
    g.set("SliceRevRow", i)
    g = g.fork(not_rev, 300)
    # (a row on a carrier, in the hand or the toaster has 11 fields: padded with a zero loose place; a loose one has 15)
    g.branch(string_eq(g, g.item(fields, 0), "sl"))
    short = g.branch(ieq(g, count, 15))
    g.run(A + "Array_Add", TargetArray=g.get("SliceRows"), NewItem=row)
    s11 = g.fork(short, 500)
    s11.branch(ieq(s11, count, 11))
    s11.run(A + "Array_Add", TargetArray=s11.get("SliceRows"), NewItem=s11.pure(S + "Concat_StrStr", A=row, B="\t0\t0\t0\t0"))
    g.exec = done
    offline = g.branch(g.op("GreaterEqual_IntInt", A=g.get("SliceRevRow"), B=0))
    g.set("SliceLive", True)
    head = local_value(g, "Head", pp.array(pp.STRING), split_text(g, g.item(rows, g.get("SliceRevRow")), "\t"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(head, 1), B=g.get("SliceRevText")))
    g.set("SliceRevText", g.item(head, 1))
    bag = g.pure(S + "Conv_StringToDouble", InString=g.item(head, 2))
    no_bag = g.branch(g.op("GreaterEqual_DoubleDouble", A=bag, B=0.0))
    g.set("BagLeft", bag)
    g = merge(g, [g.exec, no_bag], 600)
    # the worked slice: the first in the hand or the toaster, else the first
    g.set("SliceFirst", 0)
    g.set("SliceHeld", False)
    row, i, done = g.loop(g.get("SliceRows"))
    g.branch(both(g, g.op("Not_PreBool", A=g.get("SliceHeld")),
                  g.pure(S + "NotEqual_StrStr", A=g.item(split_text(g, row, "\t"), 1), B="0")))
    g.set("SliceFirst", i)
    g.set("SliceHeld", True)
    g.exec = done
    g.set("Exists", False)
    g.set("InHand", False)
    g.set("InToaster", False)
    g.set("From", -1)
    k, done = g.count(0, SPARES - 1)
    put(g, "XWhere", k, -1)
    g.exec = done
    g.set("SliceK", 0)
    row, i, done = g.loop(g.get("SliceRows"))
    f = local_value(g, "F", pp.array(pp.STRING), split_text(g, row, "\t"))
    n = [g.pure(S + "Conv_StringToInt", InString=g.item(f, j)) for j in range(1, 11)]
    loose = [g.op("Conv_IntToDouble", InInt=g.pure(S + "Conv_StringToInt", InString=g.item(f, j))) for j in range(11, 15)]
    spare = g.branch(ieq(g, i, g.get("SliceFirst")))
    g.set("Exists", True)
    g.set("InHand", ieq(g, n[0], 1))
    g.set("InToaster", ieq(g, n[0], 2))
    for var, v in zip(("Where", "Spot", "PlateI", "Bites"), n[1:5]):
        g.set(var, v)
    g.set("HasButter", g.op("Greater_IntInt", A=n[5], B=0))
    for var, v in zip(("CheeseN", "CucN", "EggN"), n[6:9]):
        g.set(var, v)
    g.set("Toasted", g.op("Greater_IntInt", A=n[9], B=0))
    for var, v in zip(("LooseX", "LooseY", "LooseZ", "LooseYaw"), loose):
        g.set(var, v)
    x = g.fork(spare, 500)
    x.branch(x.op("Less_IntInt", A=x.get("SliceK"), B=SPARES))
    k = x.get("SliceK")
    for var, v in zip(("XWhere", "XSpot", "XPlate", "XBites"), n[1:5]):
        put(x, var, k, v)
    put(x, "XButter", k, x.op("Greater_IntInt", A=n[5], B=0))
    for var, v in zip(("XCheese", "XCuc", "XEgg"), n[6:9]):
        put(x, var, k, v)
    put(x, "XToasted", k, x.op("Greater_IntInt", A=n[9], B=0))
    for var, v in zip(("XLooseX", "XLooseY", "XLooseZ", "XLooseYaw"), loose):
        put(x, var, k, v)
    inc(x, "SliceK")
    g.exec = done
    g.run(me + "Place")
    g.run(me + "Show")
    g.set("SliceSent", pp.out(g.run(me + "SliceReport"), "Text"))  # (what the room says is no news to tell it)
    inc(g, "SliceApplied")
    g.run(K + "PrintString", InString=join(g, ["LUNDEN_SANDWICH_SHARED ", g.get("SliceRevText")]), bPrintToScreen=False, bPrintToLog=True)
    k, _ = g.count(0, SPARES - 1)
    g.run(me + "PlaceSpare", I=k)
    g.run(me + "ShowSpare", I=k)
    g.fork(offline, 900).set("SliceLive", False)

    piece_share_functions(bp, me, room)

    # SyncSharedSlices(): the shared room's table, five times a second (BeginPlay's timer); then what changed here
    g, _ = pp.function(bp, "SyncSharedSlices")
    g.branch(g.get("Loaded"))
    shared, missing = room(g)
    offline = g.branch(g.get("Joined", ROOM, shared))
    g.run(me + "ApplySharedSlices", Packet=g.get("Previous", ROOM, shared))
    g.run(me + "ShareSlices")
    g.run(me + "ApplySharedPieces", Packet=g.get("Previous", ROOM, shared))  # (#3156)
    g.run(me + "SharePieces")
    g = merge(g, [missing, offline], 400)
    g.set("SliceLive", False)
    g.set("PieceLive", False)


def piece_share_functions(bp, me, room):
    """#3156: the cheese and cucumber slices in the shared room (unreal/Launcher/SharedLife.cs OfferPieces, its comment has the
    wire), as the bread slices: the game tells its Q* rows after every change (`shared tp <rev>` and `\tk,w,s,p,x,y,z,yaw` per
    piece) and rebuilds them from the room's `tp-rev <rev>` and `tp k w s p x y z yaw` rows whenever the rev is new."""
    # PieceReport() -> Text: `\t<piece>` for each piece there is
    g, _ = pp.function(bp, "PieceReport", [], [("Text", pp.STRING)])
    g.set("PieceText", "")
    kind, i, done = g.loop(g.get("QKind"))
    g.branch(g.op("Greater_IntInt", A=kind, B=0))
    q = lambda name: g.item(g.get(name), i)  # noqa: E731
    ints = [kind, q("QWhere"), g.op("Max", A=0, B=q("QSpot")), g.op("Max", A=0, B=q("QPlate"))]
    ints += [g.op("Round", A=q(v)) for v in ("QLooseX", "QLooseY", "QLooseZ", "QLooseYaw")]
    g.set("PieceText", join(g, [g.get("PieceText"), join(g, [g.pure(S + "Conv_IntToString", InInt=v) for v in ints], ",")], "\t"))
    g.exec = done
    g.ret(Text=g.get("PieceText"))

    # SharePieces(): what we have now, told once (`shared tp <rev><report>`) while the room's pieces are live
    g, _ = pp.function(bp, "SharePieces")
    g.branch(g.get("Loaded"))
    g.branch(g.get("PieceLive"))
    report = local_value(g, "Report", pp.STRING, pp.out(g.run(me + "PieceReport"), "Text"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=report, B=g.get("PieceSent")))
    g.set("PieceCommand", g.pure(S + "Concat_StrStr", A=join(g, ["shared\ttp", g.get("PieceRevText")], "\t"), B=report))
    shared, _ = room(g)
    g.branch(pp.out(g.run(ROOM + ":SendShared", target=shared, Command=g.get("PieceCommand")), "Sent"))
    g.set("PieceSent", report)
    inc(g, "PieceShared")

    # ApplySharedPieces(Packet): the Shared table's `tp-rev <rev>` and `tp k w s p x y z yaw` rows; a new rev rebuilds the
    # pieces from them (the one in our hand is HeldPiece)
    g, p = pp.function(bp, "ApplySharedPieces", [("Packet", pp.STRING)])
    g.branch(g.pure(S + "NotEqual_StrStr", A=p["Packet"], B=g.get("PiecePacket")))
    g.set("PiecePacket", p["Packet"])
    rows = local_value(g, "Rows", pp.array(pp.STRING), split_text(g, p["Packet"], "\n"))
    g.set("PieceRevRow", -1)
    g.run(A + "Array_Clear", TargetArray=g.get("PieceRows"))
    row, i, done = g.loop(rows)
    fields = local_value(g, "Fields", pp.array(pp.STRING), split_text(g, row, "\t"))
    count = g.pure(A + "Array_Length", TargetArray=fields)
    not_rev = g.branch(both(g, ieq(g, count, 2), string_eq(g, g.item(fields, 0), "tp-rev")))
    g.set("PieceRevRow", i)
    g = g.fork(not_rev, 300)
    g.branch(both(g, ieq(g, count, 9), string_eq(g, g.item(fields, 0), "tp")))
    g.run(A + "Array_Add", TargetArray=g.get("PieceRows"), NewItem=row)
    g.exec = done
    offline = g.branch(g.op("GreaterEqual_IntInt", A=g.get("PieceRevRow"), B=0))
    g.set("PieceLive", True)
    head = local_value(g, "Head", pp.array(pp.STRING), split_text(g, g.item(rows, g.get("PieceRevRow")), "\t"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.item(head, 1), B=g.get("PieceRevText")))
    g.set("PieceRevText", g.item(head, 1))
    k, done = g.count(0, PIECES - 1)
    put(g, "QKind", k, 0)
    g.exec = done
    g.set("HeldPiece", -1)
    row, i, done = g.loop(g.get("PieceRows"))
    g.branch(g.op("Less_IntInt", A=i, B=PIECES))
    f = local_value(g, "F", pp.array(pp.STRING), split_text(g, row, "\t"))
    n = [g.pure(S + "Conv_StringToInt", InString=g.item(f, j)) for j in range(1, 9)]
    for var, v in zip(("QKind", "QWhere", "QSpot", "QPlate"), n[:4]):
        put(g, var, i, v)
    for var, v in zip(("QLooseX", "QLooseY", "QLooseZ", "QLooseYaw"), n[4:]):
        put(g, var, i, g.op("Conv_IntToDouble", InInt=v))
    g.branch(ieq(g, n[1], PIECE_HAND))
    g.set("HeldPiece", i)
    g.exec = done
    k, done = g.count(0, PIECES - 1)
    g.run(me + "PlacePiece", I=k)
    g.run(me + "ShowPiece", I=k)
    g.exec = done
    g.set("PieceSent", pp.out(g.run(me + "PieceReport"), "Text"))  # (what the room says is no news to tell it)
    inc(g, "PieceApplied")
    g.run(K + "PrintString", InString=join(g, ["LUNDEN_SANDWICH_PIECES_SHARED ", g.get("PieceRevText")]), bPrintToScreen=False,
          bPrintToLog=True)
    g.fork(offline, 900).set("PieceLive", False)


def follow_function(bp, me):
    """#3156: FollowBoard(), a timer: the cheese and the cucumber ride the cutting board (src/items.js: what lies on the board
    is its child and moves with it). A block lying on the board (OnBoard), not in the hand or a pocket, is attached to it;
    the hand's take attaches it to the view instead and its put-down detaches it. While the board is carried (attached to
    the view, or its grab box off: in the hand or a pocket) a riding block's grab box is off too; once the board lies again,
    a block it moved is saved where it is now (BPC_LundenHand.RememberHome, as a placed thing)."""
    g, _ = pp.function(bp, "FollowBoard")
    g.branch(g.get("Loaded"))
    g.branch(valid(g, g.get("Board")))
    carried = local_value(g, "Carried", pp.BOOL, either(
        g, g.op("EqualEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Board")),
                B=g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)),
        g.op("Not_PreBool", A=g.pure("Actor:GetActorEnableCollision", target=g.get("BoardBox")))))
    block, k, _ = g.loop(g.get("Blocks"))
    g.branch(valid(g, block))
    at = g.pure("Actor:K2_GetActorLocation", target=block)
    parent = g.pure("Actor:GetAttachParentActor", target=block)
    loose = g.branch(g.op("EqualEqual_ObjectObject", A=parent, B=g.get("Board")))
    g.run("Actor:SetActorEnableCollision", target=g.item(g.get("BlockBoxes"), k), bNewActorEnableCollision=g.op("Not_PreBool", A=carried))
    g.branch(g.op("Not_PreBool", A=carried))
    g.branch(g.op("Greater_DoubleDouble", A=g.op("Vector_Distance", V1=at, V2=g.item(g.get("BlockLast"), k)), B=0.5))
    g.run(A + "Array_Set", TargetArray=g.get("BlockLast"), Index=k, Item=at, bSizeToFit=False)
    inc(g, "BlockSaves")
    hand_cls = u.load_class(None, pp.class_path(HAND))
    if hand_cls:
        hand_path = pp.class_path(HAND)
        found = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=hand_path)
        g.branch(valid(g, found))
        hand = pp.cast_component(g, found, HAND)
        index = local_value(g, "Index", pp.INT, g.pure(A + "Array_Find", TargetArray=g.get("ItemTags", hand_path, hand),
                                                       ItemToFind=g.item(g.get("BlockIds"), k)))
        g.branch(g.op("GreaterEqual_IntInt", A=index, B=0))
        g.run(hand_path + ":RememberHome", target=hand, Placed=True, Index=index, Thing=block, Returned=False)
    f = g.fork(loose, 600)
    # (not in the hand (the view) or a pocket (its grab box off); a block the level loaded hangs under its export root)
    f.branch(both(f, f.op("NotEqual_ObjectObject", A=parent, B=f.pure(G + "GetPlayerCameraManager", PlayerIndex=0)),
                  f.pure("Actor:GetActorEnableCollision", target=f.item(f.get("BlockBoxes"), k)), f.op("Not_PreBool", A=carried)))
    f.branch(pp.out(f.run(me + "OnBoard", Thing=block), "Yes"))
    f.run("Actor:K2_AttachToActor", target=block, ParentActor=f.get("Board"), LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    f.run(A + "Array_Set", TargetArray=f.get("BlockLast"), Index=k, Item=at, bSizeToFit=False)
    inc(f, "BlockRides")


def build_functions(bp, me):
    count_function(bp)  # #2876: CountStat(Key, Amount), the statistics' life.bump
    # Refuse(Text): the web's blocked action (its prompt text) on the badge line (#2874), kept for tests and logged
    g, p = pp.function(bp, "Refuse", [("Text", pp.STRING)])
    g.set("LastRefusal", p["Text"])
    g.run(K + "PrintString", InString=p["Text"], bPrintToScreen=False, bPrintToLog=True)
    say_hud.notice(g, p["Text"])  # #2874: on the badge line, as the web's life.say

    # Is(Thing, Id) -> Yes: the carry thing with that export id, or its pick box (whose parent is the thing)
    # (sequential branches: a Blueprint AND reads every pin, so the tag of a missing thing or parent is never asked, #3164)
    g, p = pp.function(bp, "Is", [("Thing", ACTOR), ("Id", pp.NAME)], [("Yes", pp.BOOL)], pure=True)
    none = g.branch(valid(g, p["Thing"]))
    mine = g.branch(g.op("Not_PreBool", A=g.pure("Actor:ActorHasTag", target=p["Thing"], Tag=p["Id"])))
    parent = g.pure("Actor:GetAttachParentActor", target=p["Thing"])
    alone = g.branch(valid(g, parent))
    g.ret(Yes=g.pure("Actor:ActorHasTag", target=parent, Tag=p["Id"]))
    g.fork(none, 300).ret(Yes=False)
    g.fork(mine, 450).ret(Yes=True)
    g.fork(alone, 600).ret(Yes=False)

    # LayerCount() -> N (not "Layers": an actor property): the parts on the bread (butter, cheese slices, cucumber slices)
    g, _ = pp.function(bp, "LayerCount", [], [("N", pp.INT)], pure=True)
    butter = g.op("SelectInt", A=1, B=0, bPickA=g.get("HasButter"))
    g.ret(N=g.op("Add_IntInt", A=g.op("Add_IntInt", A=butter, B=g.op("Add_IntInt", A=g.get("CheeseN"), B=g.get("CucN"))),
                 B=g.get("EggN")))

    # Show(): the parts by the state; a bitten sandwich is shorter (bites left / bites)
    g, _ = pp.function(bp, "Show")
    gone = g.op("Not_PreBool", A=g.get("Exists"))
    bread = g.cast(g.get("Bread"), ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    g.run("PrimitiveComponent:SetMaterial", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", bread),
          ElementIndex=0, Material=g.item(g.get("BreadLooks"), g.op("SelectInt", A=1, B=0, bPickA=g.get("Toasted"))))
    hide(g, g.get("Bread"), gone)
    hide(g, g.get("ButterLayer"), g.op("BooleanOR", A=gone, B=g.op("Not_PreBool", A=g.get("HasButter"))))
    hide(g, g.get("CheeseLayer"), g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=g.get("CheeseN"), B=0)))
    g.run("Actor:SetActorEnableCollision", target=g.get("Pick"),
          bNewActorEnableCollision=both(g, g.get("Exists"), g.op("Not_PreBool", A=g.get("InHand"))))
    left = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("Bites")),
                B=g.op("Conv_IntToDouble", InInt=g.get("BitesFull")))
    g.run("Actor:SetActorScale3D", NewScale3D=g.op("MakeVector", X=g.op("FMax", A=0.25, B=left), Y=1.0, Z=1.0))
    # #3156: the fried egg on top of the layers under it (src/lifemodels.js sandwichLayers: each layer lifts the next)
    no_egg = g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=g.get("EggN"), B=0))
    lift = g.get("BreadTop")
    for flag, cm in zip((g.get("HasButter"), g.op("Greater_IntInt", A=g.get("CheeseN"), B=0),
                         g.op("Greater_IntInt", A=g.get("CucN"), B=0)), EGG_LIFT):
        lift = g.op("Add_DoubleDouble", A=lift, B=g.op("SelectFloat", A=cm, B=0.0, bPickA=flag))
    for var, x, y_, up in (("EggWhite", 0.0, 0.0, EGG_WHITE_CM / 2), ("EggYolk", 0.6, 0.6, EGG_WHITE_CM)):
        hide(g, g.get(var), no_egg)
        g.run("Actor:K2_SetActorRelativeLocation", target=g.get(var), bSweep=False, bTeleport=True,
              NewRelativeLocation=g.op("MakeVector", X=x, Y=y_, Z=g.op("Add_DoubleDouble", A=lift, B=up)))
    cuc, k, _ = g.loop(g.get("Cucumbers"))
    hide(g, cuc, g.op("BooleanOR", A=gone, B=g.op("GreaterEqual_IntInt", A=k, B=g.get("CucN"))))

    # Soil(Id, Level): BPC_LundenDishes on the player's pawn marks the thing used (1) or dirty (2) and saves it (#2651's hook)
    g, p = pp.function(bp, "Soil", [("Id", pp.NAME), ("Level", pp.INT)])
    dishes = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerPawn", PlayerIndex=0), ComponentClass=DISHES)
    g.branch(valid(g, dishes))
    typed = pp.cast_component(g, dishes, DISHES.rsplit(".", 1)[0])
    g.run(DISHES + ":Soil", target=typed, Id=g.pure(S + "Conv_NameToString", InName=p["Id"]), Level=p["Level"])

    # SoilPlate(Index, Level) (#2341): the plate of that PlateIds row (none for -1)
    g, p = pp.function(bp, "SoilPlate", [("Index", pp.INT), ("Level", pp.INT)])
    g.branch(g.op("InRange_IntInt", Value=p["Index"], Min=0, InclusiveMin=True, InclusiveMax=False,
                  Max=g.pure(A + "Array_Length", TargetArray=g.get("PlateIds"))))
    g.run(me + "Soil", Id=g.pure(S + "Conv_StringToName", InString=g.item(g.get("PlateIds"), p["Index"])), Level=p["Level"])

    # Goal(Goal): BPC_LundenTasks.CompleteGoal('makeSandwich', Goal) on the player's controller
    g, p = pp.function(bp, "Goal", [("Goal", pp.STRING)])
    tasks = g.pure("Actor:GetComponentByClass", target=g.pure(G + "GetPlayerController", PlayerIndex=0), ComponentClass=TASKS)
    g.branch(valid(g, tasks))
    typed = pp.cast_component(g, tasks, TASKS.rsplit(".", 1)[0])
    g.run(TASKS + ":CompleteGoal", target=typed, Task="makeSandwich", Goal=p["Goal"])

    # Crumb(Location, Surf): one crumb spot (src/mess.js add through 'crumbs', #388)
    g, p = pp.function(bp, "Crumb", [("Location", pp.VEC), ("Surf", pp.INT)])
    mess_cls = u.load_class(None, MESS)
    if mess_cls:
        found = g.pure(G + "GetActorOfClass", ActorClass=MESS)
        g.branch(valid(g, found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), mess_cls)
        g.run(MESS + ":AddMess", target=typed, Kind=0, Location=p["Location"], Amount=1.0, Room=-1, Surf=p["Surf"])
        inc(g, "Crumbs")

    # BiteCrumb(Feet): a bite's crumb (#2900, src/mess.js fromEvent 'bite'): on the table or worktop under the held
    # sandwich (its own place in front of the camera), else at the feet (BP_LundenMess.BiteCrumb)
    g, p = pp.function(bp, "BiteCrumb", [("Feet", pp.VEC)])
    if mess_cls:
        found = g.pure(G + "GetActorOfClass", ActorClass=MESS)
        g.branch(valid(g, found))
        typed = g.cast(found, ["CastToActor"], u.Actor.static_class(), mess_cls)
        g.run(MESS + ":BiteCrumb", target=typed, Held=g.pure("Actor:K2_GetActorLocation"), Feet=p["Feet"])
        inc(g, "Crumbs")

    # PlateActor(Index) -> Plate (#2341): the plate thing of that PlateIds row (the parent of its grab box), or None
    g, p = pp.function(bp, "PlateActor", [("Index", pp.INT)], [("Plate", ACTOR)])
    inside = g.branch(g.op("InRange_IntInt", Value=p["Index"], Min=0, InclusiveMin=True, InclusiveMax=False,
                           Max=g.pure(A + "Array_Length", TargetArray=g.get("PlateBoxes"))))
    box = g.item(g.get("PlateBoxes"), p["Index"])
    missing = g.branch(valid(g, box))
    g.ret(Plate=g.pure("Actor:GetAttachParentActor", target=box))
    g.fork(missing, 300).ret(Plate=None)
    g.fork(inside, 450).ret(Plate=None)

    # Carrier(Kind, Plate) -> Thing (#2341): the cutting board (Kind 0) or the plate of that row (Kind 1)
    g, p = pp.function(bp, "Carrier", [("Kind", pp.INT), ("Plate", pp.INT)], [("Thing", ACTOR)])
    plate = g.branch(ieq(g, p["Kind"], 0))
    g.ret(Thing=g.get("Board"))
    f = g.fork(plate, 300)
    f.ret(Thing=f.pure(me + "PlateActor", result="Plate", Index=p["Plate"]))

    # SpotAt(Kind, Spot) -> At (#2341): a spot in its carrier's frame (src/lifemodels.js board / plate anchors)
    g, p = pp.function(bp, "SpotAt", [("Kind", pp.INT), ("Spot", pp.INT)], [("At", pp.VEC)], pure=True)
    on_board = g.item(g.get("BoardSpots"), g.op("Clamp", Value=p["Spot"], Min=0, Max=BOARD_SPOTS - 1))
    on_plate = g.item(g.get("PlateSpots"), g.op("Clamp", Value=p["Spot"], Min=0, Max=PLATE_SPOTS - 1))
    g.ret(At=g.op("SelectVector", A=on_board, B=on_plate, bPickA=ieq(g, p["Kind"], 0)))

    # BoardRel(At) -> Rel (#2341): a world point in the cutting board's own frame
    g, p = pp.function(bp, "BoardRel", [("At", pp.VEC)], [("Rel", pp.VEC)], pure=True)
    g.ret(Rel=g.op("InverseTransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Board")), Location=p["At"]))

    # OnBoard(Thing) -> Yes (#2341): the thing lies on the board's face (src/cooking.js boardUnder: its place is on the board).
    # Unreal's blocks do not ride the board: they count as on it where they lie (sequential branches, #3164)
    g, p = pp.function(bp, "OnBoard", [("Thing", ACTOR)], [("Yes", pp.BOOL)])
    no = [g.branch(valid(g, p["Thing"])), g.branch(valid(g, g.get("Board")))]
    rel = local_value(g, "Rel", pp.VEC, g.pure(me + "BoardRel", result="Rel", At=g.pure("Actor:K2_GetActorLocation", target=p["Thing"])))
    top = g.op("Subtract_DoubleDouble", A=g.get("BoardTopCm"), B=g.get("LiftCm"))
    parts = g.call(M_BREAK)
    pp.link(rel, pp.inp(parts, "InVec"))
    g.ret(Yes=both(g, g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=pp.out(parts, "X")), B=21.0),
                   g.op("LessEqual_DoubleDouble", A=g.op("Abs", A=pp.out(parts, "Y")), B=14.0),
                   g.op("GreaterEqual_DoubleDouble", A=pp.out(parts, "Z"), B=g.op("Subtract_DoubleDouble", A=top, B=3.0)),
                   g.op("LessEqual_DoubleDouble", A=pp.out(parts, "Z"), B=g.op("Add_DoubleDouble", A=top, B=8.0))))
    merge(g, no, 400).ret(Yes=False)

    # BlockAt(Spot) -> Yes (#2341): the cheese or the cucumber lies on that spot of the board
    g, p = pp.function(bp, "BlockAt", [("Spot", pp.INT)], [("Yes", pp.BOOL)])
    for k, var in enumerate(("CheeseThing", "CucumberThing")):
        off = g.branch(pp.out(g.run(me + "OnBoard", Thing=g.get(var)), "Yes"))
        rel = g.pure(me + "BoardRel", result="Rel", At=g.pure("Actor:K2_GetActorLocation", target=g.get(var)))
        far = g.branch(g.op("Less_DoubleDouble", B=4.0, A=g.op("VSizeXY", A=g.op(
            "Subtract_VectorVector", A=rel, B=g.pure(me + "SpotAt", result="At", Kind=0, Spot=p["Spot"])))))
        g.ret(Yes=True)
        g = merge(g, [off, far], 300 * (k + 1))
    g.ret(Yes=False)

    # OnSurface(At) -> Yes (#2341): the point lies on one of the carry surfaces (worktops, tables; life.worktopAt)
    g, p = pp.function(bp, "OnSurface", [("At", pp.VEC)], [("Yes", pp.BOOL)])
    lo, i, done = g.loop(g.get("SurfMin"))
    hi = g.item(g.get("SurfMax"), i)
    a, b, at = (g.call(M_BREAK) for _ in range(3))
    for node, pin in ((a, lo), (b, hi), (at, p["At"])):
        pp.link(pin, pp.inp(node, "InVec"))
    g.branch(both(g, g.op("GreaterEqual_DoubleDouble", A=pp.out(at, "X"), B=pp.out(a, "X")),
                  g.op("LessEqual_DoubleDouble", A=pp.out(at, "X"), B=pp.out(b, "X")),
                  g.op("GreaterEqual_DoubleDouble", A=pp.out(at, "Y"), B=pp.out(a, "Y")),
                  g.op("LessEqual_DoubleDouble", A=pp.out(at, "Y"), B=pp.out(b, "Y")),
                  g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=pp.out(at, "Z"), B=pp.out(a, "Z"))), B=3.0)))
    g.ret(Yes=True)
    g.fork(done, 400).ret(Yes=False)

    # Occupied(Kind, Plate, Spot) -> Yes (#2341): a slice lies there (the worked one or a spare); src/items.js check; also a
    # cheese or cucumber slice (#3156: on a plate too), on the board the block itself
    g, p = pp.function(bp, "Occupied", [("Kind", pp.INT), ("Plate", pp.INT), ("Spot", pp.INT)], [("Yes", pp.BOOL)])
    kind, i, done = g.loop(g.get("QKind"))
    g.branch(both(g, g.op("Greater_IntInt", A=kind, B=0), ieq(g, g.item(g.get("QWhere"), i), p["Kind"]),
                  ieq(g, g.item(g.get("QSpot"), i), p["Spot"]),
                  either(g, ieq(g, p["Kind"], 0), ieq(g, g.item(g.get("QPlate"), i), p["Plate"]))))
    g.ret(Yes=True)
    g = g.fork(done, 250)
    plate = g.branch(ieq(g, p["Kind"], 0))
    block = g.branch(g.op("Not_PreBool", A=pp.out(g.run(me + "BlockAt", Spot=p["Spot"]), "Yes")))
    g.fork(block, 300).ret(Yes=True)
    g = merge(g, [g.exec, plate], 400)

    def there(h, where, spot, plate):
        return both(h, ieq(h, where, p["Kind"]), ieq(h, spot, p["Spot"]), either(h, ieq(h, p["Kind"], 0), ieq(h, plate, p["Plate"])))
    free = g.branch(both(g, lying(g), there(g, g.get("Where"), g.get("Spot"), g.get("PlateI"))))
    g.ret(Yes=True)
    g = g.fork(free, 600)
    where, i, done = g.loop(g.get("XWhere"))
    g.branch(there(g, where, g.item(g.get("XSpot"), i), g.item(g.get("XPlate"), i)))
    g.ret(Yes=True)
    g.fork(done, 600).ret(Yes=False)

    # FreeSpot(Kind, Plate) -> Spot (#2341): the first free spot in the carrier's order (src/items.js freeSpot), or -1
    g, p = pp.function(bp, "FreeSpot", [("Kind", pp.INT), ("Plate", pp.INT)], [("Spot", pp.INT)])
    k, done = g.count(0, g.op("SelectInt", A=BOARD_SPOTS - 1, B=PLATE_SPOTS - 1, bPickA=ieq(g, p["Kind"], 0)))
    g.branch(g.op("Not_PreBool", A=g.pure(me + "Occupied", result="Yes", Kind=p["Kind"], Plate=p["Plate"], Spot=k)))
    g.ret(Spot=k)
    g.fork(done, 300).ret(Spot=-1)

    # FreeSpare() -> Index (#2341): an unused spare row, or -1
    g, _ = pp.function(bp, "FreeSpare", [], [("Index", pp.INT)])
    where, i, done = g.loop(g.get("XWhere"))
    g.branch(g.op("Less_IntInt", A=where, B=0))
    g.ret(Index=i)
    g.fork(done, 300).ret(Index=-1)

    # CanPark() -> Yes (#2341): the worked slice can be laid aside as a spare (none, or lying on the board or a plate)
    g, _ = pp.function(bp, "CanPark", [], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("BooleanOR", A=g.op("Not_PreBool", A=g.get("Exists")),
                   B=g.op("Not_PreBool", A=g.op("BooleanOR", A=g.get("InHand"), B=g.get("InToaster")))))

    # FreePiece() -> Index (#2341): an unused cheese / cucumber slice row, or -1
    g, _ = pp.function(bp, "FreePiece", [], [("Index", pp.INT)])
    kind, i, done = g.loop(g.get("QKind"))
    g.branch(g.op("LessEqual_IntInt", A=kind, B=0))
    g.ret(Index=i)
    g.fork(done, 300).ret(Index=-1)

    # FreePieceSpot() -> Spot (#2341): the board's first free result spot (1-8: spot 0 takes only what is cut, the bread
    # and packages; config.js ITEMS.board.carrier.spots), or -1
    g, _ = pp.function(bp, "FreePieceSpot", [], [("Spot", pp.INT)])
    k, done = g.count(1, BOARD_SPOTS - 1)
    g.branch(g.op("Not_PreBool", A=g.pure(me + "Occupied", result="Yes", Kind=0, Plate=0, Spot=k)))
    g.ret(Spot=k)
    g.fork(done, 300).ret(Spot=-1)

    # PlacePiece(I) (#2341): a cheese / cucumber slice in the hand, loose where it was laid, or on its spot of the board or
    # (#3156) a plate, riding it
    g, p = pp.function(bp, "PlacePiece", [("I", pp.INT)])
    root = g.item(g.get("QRoot"), p["I"])
    where = g.item(g.get("QWhere"), p["I"])
    g.branch(g.op("Greater_IntInt", A=g.item(g.get("QKind"), p["I"]), B=0))
    g.run("Actor:K2_DetachFromActor", target=root, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    # (#3156: an unused piece hangs under the sandwich actor, whose X scale shows its bites (0.25 with no sandwich), so a new
    # piece kept that squeezed width when it was detached; a piece is always its own size)
    g.run("Actor:SetActorScale3D", target=root, NewScale3D=g.op("MakeVector", X=1.0, Y=1.0, Z=1.0))
    held = g.branch(ieq(g, where, PIECE_HAND))
    g.run("Actor:K2_AttachToActor", target=root, ParentActor=g.pure(G + "GetPlayerCameraManager", PlayerIndex=0),
          LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=root, NewRelativeLocation=g.get("PieceHandAt"), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", target=root, NewRelativeRotation=g.op("MakeRotator", Roll=0, Pitch=PIECE_HAND_PITCH, Yaw=0),
          bSweep=False, bTeleport=True)  # (its face towards the eye, not edge on)
    b = g.fork(held, 300)
    on = b.branch(ieq(b, where, PIECE_LOOSE))
    b.run("Actor:K2_SetActorLocationAndRotation", target=root, bSweep=False, bTeleport=True,
          NewLocation=b.op("MakeVector", X=b.item(b.get("QLooseX"), p["I"]), Y=b.item(b.get("QLooseY"), p["I"]),
                           Z=b.op("Add_DoubleDouble", A=b.item(b.get("QLooseZ"), p["I"]), B=b.get("LiftCm"))),
          NewRotation=b.op("MakeRotator", Roll=0, Pitch=0, Yaw=b.item(b.get("QLooseYaw"), p["I"])))
    unhide(b, root)
    c = b.fork(on, 600)
    carrier = c.pure(me + "Carrier", result="Thing", Kind=where, Plate=c.item(c.get("QPlate"), p["I"]))
    c.branch(valid(c, carrier))
    c.run("Actor:K2_AttachToActor", target=root, ParentActor=carrier, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    c.run("Actor:K2_SetActorRelativeLocation", target=root, bSweep=False, bTeleport=True,
          NewRelativeLocation=c.pure(me + "SpotAt", result="At", Kind=where, Spot=c.item(c.get("QSpot"), p["I"])))
    c.run("Actor:K2_SetActorRelativeRotation", target=root, NewRelativeRotation=c.op("MakeRotator", Roll=0, Pitch=0, Yaw=0),
          bSweep=False, bTeleport=True)

    # ShowPiece(I) (#2341): its shape by its kind; its pick box only while it lies somewhere
    g, p = pp.function(bp, "ShowPiece", [("I", pp.INT)])
    kind = g.item(g.get("QKind"), p["I"])
    hide(g, g.item(g.get("QCheeseL"), p["I"]), g.op("NotEqual_IntInt", A=kind, B=1))
    hide(g, g.item(g.get("QCucL"), p["I"]), g.op("NotEqual_IntInt", A=kind, B=2))
    g.run("Actor:SetActorEnableCollision", target=g.item(g.get("QPick"), p["I"]), bNewActorEnableCollision=both(
        g, g.op("Greater_IntInt", A=kind, B=0), g.op("NotEqual_IntInt", A=g.item(g.get("QWhere"), p["I"]), B=PIECE_HAND)))

    # Busy() -> Yes (#2341): the hand holds a slice of bread or a cheese / cucumber slice (the hand's lock: life.js take)
    g, _ = pp.function(bp, "Busy", [], [("Yes", pp.BOOL)], pure=True)
    g.ret(Yes=g.op("BooleanOR", A=both(g, g.get("Exists"), g.get("InHand")), B=g.op("GreaterEqual_IntInt", A=g.get("HeldPiece"), B=0)))

    # Name() -> Text (#2341): what the hand holds, as the web names it (cooking.js I.namers.breadSlice; ITEMS names)
    g, _ = pp.function(bp, "Name", [], [("Text", pp.STRING)], pure=True)
    has = lambda var: g.op("Greater_IntInt", A=g.get(var), B=0)  # noqa: E731
    sel = lambda a, b, pick: g.op("SelectString", A=a, B=b, bPickA=pick)  # noqa: E731
    topped = sel("äggmackan", sel("ost- och gurkmackan", sel("ostmackan", sel("gurkmackan", sel("smörgåsen", "", g.get("HasButter")),
                 has("CucN")), has("CheeseN")), both(g, has("CheeseN"), has("CucN"))), has("EggN"))
    plain = g.pure(S + "IsEmpty", InString=topped)
    bread = sel(sel("det rostade brödet", "brödskivan", g.get("Toasted")),
                sel(g.pure(S + "Concat_StrStr", A="den rostade ", B=topped), topped, g.get("Toasted")), plain)
    piece = sel("ostskivan", "gurkskivan", ieq(g, g.item(g.get("QKind"), g.op("Max", A=0, B=g.get("HeldPiece"))), 1))
    g.ret(Text=sel(piece, bread, g.op("GreaterEqual_IntInt", A=g.get("HeldPiece"), B=0)))

    # Station(Held) -> Ok (#2341, cooking.js stationReason): the board lies flat (on a worktop), not in the hand. #3156: the
    # board's own state decides (not attached to the view (the level loads it under its export root), its grab box on): the
    # hand's HeldActor still names the board
    # after it is put down (#3118), so a cheese slice laid on the board right after it was refused
    g, p = pp.function(bp, "Station", [("Held", ACTOR)], [("Ok", pp.BOOL)])
    none = g.branch(valid(g, g.get("Board")))
    up = g.call(M_BREAK)
    pp.link(g.pure("Actor:GetActorUpVector", target=g.get("Board")), pp.inp(up, "InVec"))
    g.ret(Ok=both(g, g.op("Greater_DoubleDouble", A=pp.out(up, "Z"), B=0.9),
                  g.op("NotEqual_ObjectObject", A=g.pure("Actor:GetAttachParentActor", target=g.get("Board")),
                       B=g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)),
                  g.pure("Actor:GetActorEnableCollision", target=g.get("BoardBox"))))
    g.fork(none, 300).ret(Ok=False)

    # SurfaceAim() -> sets AimOk / AimAt (#2341): the nearest carry surface (worktops, tables) the view's ray meets within the
    # hand's reach (the surfaces as planes, as the hand's own placement: the worktops' tops do not block a Visibility trace);
    # a loose slice is laid there, as the web's E puts a held thing down
    g, _ = pp.function(bp, "SurfaceAim")
    g.set("AimOk", False)
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    eye = local_value(g, "Eye", pp.VEC, g.pure("PlayerCameraManager:GetCameraLocation", target=cam))
    ahead = local_value(g, "Ahead", pp.VEC, g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam)))
    e, d = g.call(M_BREAK), g.call(M_BREAK)
    pp.link(eye, pp.inp(e, "InVec"))
    pp.link(ahead, pp.inp(d, "InVec"))
    g.branch(g.op("Less_DoubleDouble", A=pp.out(d, "Z"), B=-0.01))
    g.set("AimBest", g.get("Reach"))
    lo, i, done = g.loop(g.get("SurfMin"))
    a, b = g.call(M_BREAK), g.call(M_BREAK)
    pp.link(lo, pp.inp(a, "InVec"))
    pp.link(g.item(g.get("SurfMax"), i), pp.inp(b, "InVec"))
    t = local_value(g, "T", pp.REAL, g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=pp.out(a, "Z"), B=pp.out(e, "Z")), B=pp.out(d, "Z")))
    at = g.call(M_BREAK)
    hit = local_value(g, "Hit", pp.VEC, g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorVector", A=ahead, B=g.op("MakeVector", X=t, Y=t, Z=t))))
    pp.link(hit, pp.inp(at, "InVec"))
    g.branch(both(g, g.op("Greater_DoubleDouble", A=t, B=0.0), g.op("Less_DoubleDouble", A=t, B=g.get("AimBest")),
                  g.op("GreaterEqual_DoubleDouble", A=pp.out(at, "X"), B=pp.out(a, "X")),
                  g.op("LessEqual_DoubleDouble", A=pp.out(at, "X"), B=pp.out(b, "X")),
                  g.op("GreaterEqual_DoubleDouble", A=pp.out(at, "Y"), B=pp.out(a, "Y")),
                  g.op("LessEqual_DoubleDouble", A=pp.out(at, "Y"), B=pp.out(b, "Y"))))
    g.set("AimBest", t)
    g.set("AimAt", hit)
    g.set("AimOk", True)
    g.exec = done

    # Place(): in the hand in front of the camera, else on its spot of the board or a plate (riding it)
    g, _ = pp.function(bp, "Place")
    g.branch(g.op("Not_PreBool", A=g.get("InToaster")))  # (#2341: in the toaster it rides that)
    g.run("Actor:K2_DetachFromActor", LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    held = g.branch(g.get("InHand"))
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    g.run("Actor:K2_AttachToActor", ParentActor=cam, LocationRule="SnapToTarget", RotationRule="SnapToTarget",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", NewRelativeLocation=g.get("HandAt"), bSweep=False, bTeleport=True)
    b = g.fork(held, 400)
    # #2341: lying loose where the room laid it (its bottom LiftCm over the surface, as on the board)
    carried = b.branch(ieq(b, b.get("Where"), LOOSE))
    b.run("Actor:K2_SetActorLocationAndRotation", bSweep=False, bTeleport=True,
          NewLocation=b.op("MakeVector", X=b.get("LooseX"), Y=b.get("LooseY"), Z=b.op("Add_DoubleDouble", A=b.get("LooseZ"), B=b.get("LiftCm"))),
          NewRotation=b.op("MakeRotator", Roll=0, Pitch=0, Yaw=b.get("LooseYaw")))
    unhide(b, None)  # (None: the actor itself)
    b = b.fork(carried, 600)
    # (the board's spots in its own frame: a board lying flat carries the bread on its face; the grab box's top, #2916)
    carrier = b.pure(me + "Carrier", result="Thing", Kind=b.get("Where"), Plate=b.get("PlateI"))
    b.branch(valid(b, carrier))
    b.run("Actor:K2_AttachToActor", ParentActor=carrier, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    b.run("Actor:K2_SetActorRelativeLocation", bSweep=False, bTeleport=True,
          NewRelativeLocation=b.pure(me + "SpotAt", result="At", Kind=b.get("Where"), Spot=b.get("Spot")))
    b.run("Actor:K2_SetActorRelativeRotation", NewRelativeRotation=b.op("MakeRotator", Roll=0, Pitch=0, Yaw=0),
          bSweep=False, bTeleport=True)

    # PlaceSpare(I) (#2341): a spare on its spot, riding its carrier
    g, p = pp.function(bp, "PlaceSpare", [("I", pp.INT)])
    root = g.item(g.get("XRoot"), p["I"])
    g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("XWhere"), p["I"]), B=0))
    # #2341: lying loose where the room laid it, riding nothing
    carried = g.branch(ieq(g, g.item(g.get("XWhere"), p["I"]), LOOSE))
    g.run("Actor:K2_DetachFromActor", target=root, LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    g.run("Actor:K2_SetActorLocationAndRotation", target=root, bSweep=False, bTeleport=True,
          NewLocation=g.op("MakeVector", X=g.item(g.get("XLooseX"), p["I"]), Y=g.item(g.get("XLooseY"), p["I"]),
                           Z=g.op("Add_DoubleDouble", A=g.item(g.get("XLooseZ"), p["I"]), B=g.get("LiftCm"))),
          NewRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.item(g.get("XLooseYaw"), p["I"])))
    unhide(g, root)
    g = g.fork(carried, 400)
    carrier = g.pure(me + "Carrier", result="Thing", Kind=g.item(g.get("XWhere"), p["I"]), Plate=g.item(g.get("XPlate"), p["I"]))
    g.branch(valid(g, carrier))
    g.run("Actor:K2_AttachToActor", target=root, ParentActor=carrier, LocationRule="KeepWorld", RotationRule="KeepWorld",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", target=root, bSweep=False, bTeleport=True,
          NewRelativeLocation=g.pure(me + "SpotAt", result="At", Kind=g.item(g.get("XWhere"), p["I"]),
                                     Spot=g.item(g.get("XSpot"), p["I"])))
    g.run("Actor:K2_SetActorRelativeRotation", target=root, NewRelativeRotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0),
          bSweep=False, bTeleport=True)

    # ShowSpare(I) (#2341): a spare's shapes by its state, as Show
    g, p = pp.function(bp, "ShowSpare", [("I", pp.INT)])
    x = lambda name: g.item(g.get(name), p["I"])  # noqa: E731
    gone = g.op("Less_IntInt", A=x("XWhere"), B=0)
    bread = g.cast(x("XBread"), ["CastToStaticMeshActor"], u.StaticMeshActor.static_class())
    g.run("PrimitiveComponent:SetMaterial", target=g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", bread),
          ElementIndex=0, Material=g.item(g.get("BreadLooks"), g.op("SelectInt", A=1, B=0, bPickA=x("XToasted"))))
    hide(g, x("XBread"), gone)
    hide(g, x("XButterL"), g.op("BooleanOR", A=gone, B=g.op("Not_PreBool", A=x("XButter"))))
    hide(g, x("XCheeseL"), g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=x("XCheese"), B=0)))
    g.run("Actor:SetActorEnableCollision", target=x("XPick"), bNewActorEnableCollision=g.op("Not_PreBool", A=gone))
    left = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=x("XBites")), B=g.op("Conv_IntToDouble", InInt=g.get("BitesFull")))
    g.run("Actor:SetActorScale3D", target=x("XRoot"), NewScale3D=g.op("MakeVector", X=g.op("FMax", A=0.25, B=left), Y=1.0, Z=1.0))
    no_egg = g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=x("XEgg"), B=0))
    lift = g.get("BreadTop")
    for flag, cm in zip((x("XButter"), g.op("Greater_IntInt", A=x("XCheese"), B=0), g.op("Greater_IntInt", A=x("XCuc"), B=0)), EGG_LIFT):
        lift = g.op("Add_DoubleDouble", A=lift, B=g.op("SelectFloat", A=cm, B=0.0, bPickA=flag))
    for var, x_, y_, up in (("XEggW", 0.0, 0.0, EGG_WHITE_CM / 2), ("XEggY", 0.6, 0.6, EGG_WHITE_CM)):
        hide(g, x(var), no_egg)
        g.run("Actor:K2_SetActorRelativeLocation", target=x(var), bSweep=False, bTeleport=True,
              NewRelativeLocation=g.op("MakeVector", X=x_, Y=y_, Z=g.op("Add_DoubleDouble", A=lift, B=up)))
    for k in range(MAX_CUCUMBER):
        cuc = g.item(g.get("XCucs"), g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=p["I"], B=MAX_CUCUMBER), B=k))
        hide(g, cuc, g.op("BooleanOR", A=gone, B=g.op("LessEqual_IntInt", A=x("XCuc"), B=k)))

    # Park(I) (#2341): the worked slice into spare row I, where it lies
    g, p = pp.function(bp, "Park", [("I", pp.INT)])
    for active, spare, _ in SPARE_FIELDS:
        put(g, spare, p["I"], g.get(active))
    g.run(me + "PlaceSpare", I=p["I"])
    g.run(me + "ShowSpare", I=p["I"])

    # Swap(I) (#2341): spare I becomes the worked slice; the worked one (if any) takes its row
    g, p = pp.function(bp, "Swap", [("I", pp.INT)])
    for active, spare, _ in SPARE_FIELDS:
        g.set("T" + active, g.item(g.get(spare), p["I"]))
    empty = g.branch(g.get("Exists"))
    g.run(me + "Park", I=p["I"])
    e = g.fork(empty, 300)
    put(e, "XWhere", p["I"], -1)
    e.run(me + "ShowSpare", I=p["I"])
    g = merge(g, [g.exec, e.exec], 600)
    for active, _, _ in SPARE_FIELDS:
        g.set(active, g.get("T" + active))
    g.set("Exists", True)
    g.set("InHand", False)
    g.set("InToaster", False)
    g.set("From", -1)
    inc(g, "Swaps")
    g.run(me + "Place")
    g.run(me + "Show")

    # Aim(Hit) -> Yes (#2341): the hit is a slice: the worked one, or a spare swapped in (when the worked one can be laid aside)
    g, p = pp.function(bp, "Aim", [("Hit", ACTOR)], [("Yes", pp.BOOL)])
    none = g.branch(valid(g, p["Hit"]))
    other = g.branch(both(g, g.get("Exists"), g.op("EqualEqual_ObjectObject", A=p["Hit"], B=g.get("Pick"))))
    g.ret(Yes=True)
    g = g.fork(other, 300)
    g.set("Found", g.pure(A + "Array_Find", TargetArray=g.get("XPick"), ItemToFind=p["Hit"]))
    no = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    gone = g.branch(g.op("GreaterEqual_IntInt", A=g.item(g.get("XWhere"), g.get("Found")), B=0))
    busy = g.branch(g.pure(me + "CanPark", result="Yes"))
    g.run(me + "Swap", I=g.get("Found"))
    g.ret(Yes=True)
    merge(g, [none, no, gone, busy], 900).ret(Yes=False)

    share_functions(bp, me)
    follow_function(bp, me)  # #3156

    # SaveSandwich(): read the profile right before writing, so its other keys survive; #2341: in a shared room every
    # change is told (ShareSlices; #3156 SharePieces)
    g, _ = pp.function(bp, "SaveSandwich")
    g.run(me + "ShareSlices")
    g.run(me + "SharePieces")
    g.branch(g.get("Loaded"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.branch(g.pure(S + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    values = g.get("KitchenValues", SAVE, saved)
    for key, var, kind in FIELDS:
        g.run(MAP + "Map_Add", TargetMap=values, Key=KEY + key, Value=to_value(g, g.get(var), kind))
    k, done = g.count(0, SPARES - 1)
    for key, var, kind in SPARE_SAVE:
        g.run(MAP + "Map_Add", TargetMap=values, Key=spare_key(g, k, key), Value=to_value(g, g.item(g.get(var), k), kind))
    g.exec = done
    k, done = g.count(0, PIECES - 1)  # (#2341: the cheese and cucumber slices)
    for key, var, kind in PIECE_SAVE:
        g.run(MAP + "Map_Add", TargetMap=values, Key=spare_key(g, k, key, "q"), Value=to_value(g, g.item(g.get(var), k), kind))
    g.exec = done
    g.run(LIBRARY + ":WriteSave", Save=saved)

    # Setup(): a looping timer until the cutting board and the plates are loaded and the active profile is known; then the
    # saved state
    g, _ = pp.function(bp, "Setup")
    boxes = g.pure(G + "GetAllActorsWithTag", result="OutActors",
                   Tag=g.pure(S + "Conv_StringToName", InString=g.pure(S + "Concat_StrStr", A="carry:",
                                                                         B=g.pure(S + "Conv_NameToString", InName=g.get("BoardId")))))
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=boxes), B=0))
    g.set("BoardBox", g.item(boxes, 0))
    g.set("Board", g.pure("Actor:GetAttachParentActor", target=g.get("BoardBox")))
    g.branch(valid(g, g.get("Board")))
    # (#2341: the plates' grab boxes, every one of them)
    g.run(A + "Array_Clear", TargetArray=g.get("PlateBoxes"))
    tag, _, done = g.loop(g.get("PlateTags"))
    found = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=tag)
    g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
    g.run(A + "Array_Add", TargetArray=g.get("PlateBoxes"), NewItem=g.item(found, 0))
    g.exec = done
    g.branch(ieq(g, g.pure(A + "Array_Length", TargetArray=g.get("PlateBoxes")), g.pure(A + "Array_Length", TargetArray=g.get("PlateTags"))))
    # (#2341: the cheese, the cucumber and the bread bag as things: where they lie decides slicing and the bag's slices;
    # #3156: the blocks, their grab boxes and ids for FollowBoard)
    for var in ("Blocks", "BlockBoxes", "BlockIds", "BlockLast"):
        g.run(A + "Array_Clear", TargetArray=g.get(var))
    for var, id_var in (("CheeseThing", "CheeseId"), ("CucumberThing", "CucumberId"), ("BagThing", "BagId")):
        found = g.pure(G + "GetAllActorsWithTag", result="OutActors", Tag=g.pure(S + "Conv_StringToName", InString=g.pure(
            S + "Concat_StrStr", A="carry:", B=g.pure(S + "Conv_NameToString", InName=g.get(id_var)))))
        g.branch(g.op("Greater_IntInt", A=g.pure(A + "Array_Length", TargetArray=found), B=0))
        g.set(var, g.pure("Actor:GetAttachParentActor", target=g.item(found, 0)))
        if var != "BagThing":
            for array, value in (("Blocks", g.get(var)), ("BlockBoxes", g.item(found, 0)), ("BlockIds", g.get(id_var)),
                                 ("BlockLast", g.pure("Actor:K2_GetActorLocation", target=g.get(var)))):
                g.run(A + "Array_Add", TargetArray=g.get(array), NewItem=value)
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(valid(g, saved))
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    g.branch(g.op("Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("Profile"))))
    g.run(K + "K2_ClearTimer", FunctionName="Setup")
    values = g.get("KitchenValues", SAVE, saved)
    defaults = {"BagLeft": g.get("BagFull"), "ButterG": g.get("ButterFull"), "CheeseG": g.get("CheeseFull"),
                "CucumberG": g.get("CucumberFull")}
    for key, var, kind in FIELDS:
        found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=KEY + key)
        value = g.op("SelectFloat", A=pp.out(found, "Value"), B=defaults.get(var, 0.0), bPickA=pp.out(found, "ReturnValue"))
        g.set(var, from_value(g, value, kind))
    k, done = g.count(0, SPARES - 1)
    for key, var, kind in SPARE_SAVE:
        found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=spare_key(g, k, key))
        value = g.op("SelectFloat", A=pp.out(found, "Value"), B=0.0, bPickA=pp.out(found, "ReturnValue"))
        put(g, var, k, from_value(g, value, kind))
    g.exec = done
    k, done = g.count(0, PIECES - 1)  # (#2341: the cheese and cucumber slices; missing = none)
    for key, var, kind in PIECE_SAVE:
        found = g.node_of(MAP + "Map_Find", TargetMap=values, Key=spare_key(g, k, key, "q"))
        value = g.op("SelectFloat", A=pp.out(found, "Value"), B=0.0, bPickA=pp.out(found, "ReturnValue"))
        put(g, var, k, from_value(g, value, kind))
    # (one saved in the hand lies on a free result spot of the board after the restart, or is gone when there is none)
    g.branch(ieq(g, g.item(g.get("QWhere"), k), PIECE_HAND))
    g.set("QSpotFound", g.pure(me + "FreePieceSpot", result="Spot"))
    put(g, "QWhere", k, 0)
    put(g, "QSpot", k, g.get("QSpotFound"))
    put(g, "QKind", k, g.op("SelectInt", A=g.item(g.get("QKind"), k), B=0, bPickA=g.op("GreaterEqual_IntInt", A=g.get("QSpotFound"), B=0)))
    g.exec = done
    g.set("HeldPiece", -1)
    # (#2341: saved while in the hand: on a free spot of the board after the restart)
    held = g.branch(both(g, g.get("Exists"), g.get("InHand")))
    g.set("Spot", g.op("Max", A=0, B=g.pure(me + "FreeSpot", result="Spot", Kind=0, Plate=0)))
    g.set("Where", 0)
    g.set("From", -1)
    g = merge(g, [g.exec, held], 300)
    g.set("InHand", False)
    g.set("Loaded", True)
    g.run(me + "Place")
    g.run(me + "Show")
    k, done = g.count(0, SPARES - 1)
    g.run(me + "PlaceSpare", I=k)
    g.run(me + "ShowSpare", I=k)
    g.exec = done
    k, _ = g.count(0, PIECES - 1)
    g.run(me + "PlacePiece", I=k)
    g.run(me + "ShowPiece", I=k)

    # Lay(Kind, Plate) (#2341, src/life.js putOn): the slice in the hand onto the first free spot of the board / the plate
    # ("Brädan är full" / "Tallriken är full"); food on a clean carrier leaves it used (life.js)
    g, p = pp.function(bp, "Lay", [("Kind", pp.INT), ("Plate", pp.INT)])
    g.set("Found", g.pure(me + "FreeSpot", result="Spot", Kind=p["Kind"], Plate=p["Plate"]))
    full = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.set("Where", p["Kind"])
    g.set("Spot", g.get("Found"))
    g.set("PlateI", p["Plate"])
    g.set("InHand", False)
    g.set("From", -1)
    inc(g, "Laid")
    g.run(me + "Place")
    g.run(me + "Show")
    plate = g.branch(ieq(g, p["Kind"], 0))
    g.run(me + "Soil", Id=g.get("BoardId"), Level=USED)
    pl = g.fork(plate, 300)
    pl.run(me + "SoilPlate", Index=p["Plate"], Level=USED)
    g = merge(g, [g.exec, pl.exec], 450)
    g.run(me + "SaveSandwich")
    f = g.fork(full, 700)
    f.run(me + "Refuse", Text=f.op("SelectString", A=text(f, "boardFull"), B=text(f, "plateFull"), bPickA=ieq(f, p["Kind"], 0)))

    # Push(Plate) (#2341, src/cooking.js pushSlices): the board in the hand, at a plate: the slices on the board's result
    # spots (1-8; spot 0 is the workpiece) onto the plate's free spots, as many as fit; #3156: the cheese and cucumber
    # slices too, after the bread
    g, p = pp.function(bp, "Push", [("Plate", pp.INT)])

    def result_spot(h, where, spot):
        return both(h, ieq(h, where, 0), h.op("GreaterEqual_IntInt", A=spot, B=h.get("PushFrom")))
    g.set("Found", 0)
    no = g.branch(both(g, lying(g), result_spot(g, g.get("Where"), g.get("Spot"))))
    inc(g, "Found")
    g = merge(g, [g.exec, no], 200)
    where, i, done = g.loop(g.get("XWhere"))
    g.branch(result_spot(g, where, g.item(g.get("XSpot"), i)))
    inc(g, "Found")
    g.exec = done
    kind, i, done = g.loop(g.get("QKind"))  # (#3156: the cheese and cucumber slices on it too: the board's children)
    g.branch(both(g, g.op("Greater_IntInt", A=kind, B=0), result_spot(g, g.item(g.get("QWhere"), i), g.item(g.get("QSpot"), i))))
    inc(g, "Found")
    g.exec = done
    none = g.branch(g.op("Greater_IntInt", A=g.get("Found"), B=0))
    full = g.branch(g.op("GreaterEqual_IntInt", A=g.pure(me + "FreeSpot", result="Spot", Kind=1, Plate=p["Plate"]), B=0))
    g.set("Moved", 0)
    no = g.branch(both(g, lying(g), result_spot(g, g.get("Where"), g.get("Spot"))))
    g.set("TSpot", g.pure(me + "FreeSpot", result="Spot", Kind=1, Plate=p["Plate"]))
    room = g.branch(g.op("GreaterEqual_IntInt", A=g.get("TSpot"), B=0))
    g.set("Where", 1)
    g.set("PlateI", p["Plate"])
    g.set("Spot", g.get("TSpot"))
    g.run(me + "Place")
    inc(g, "Moved")
    g = merge(g, [g.exec, no, room], 400)
    where, i, done = g.loop(g.get("XWhere"))
    g.branch(result_spot(g, where, g.item(g.get("XSpot"), i)))
    g.set("TSpot", g.pure(me + "FreeSpot", result="Spot", Kind=1, Plate=p["Plate"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("TSpot"), B=0))
    put(g, "XWhere", i, 1)
    put(g, "XPlate", i, p["Plate"])
    put(g, "XSpot", i, g.get("TSpot"))
    g.run(me + "PlaceSpare", I=i)
    inc(g, "Moved")
    g.exec = done
    kind, i, done = g.loop(g.get("QKind"))  # (#3156)
    g.branch(both(g, g.op("Greater_IntInt", A=kind, B=0), result_spot(g, g.item(g.get("QWhere"), i), g.item(g.get("QSpot"), i))))
    g.set("TSpot", g.pure(me + "FreeSpot", result="Spot", Kind=1, Plate=p["Plate"]))
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("TSpot"), B=0))
    put(g, "QWhere", i, PIECE_PLATE)
    put(g, "QPlate", i, p["Plate"])
    put(g, "QSpot", i, g.get("TSpot"))
    g.run(me + "PlacePiece", I=i)
    inc(g, "Moved")
    inc(g, "PiecesPushed")
    g.exec = done
    g.run(me + "SoilPlate", Index=p["Plate"], Level=USED)
    inc(g, "Pushed")
    g.run(K + "PrintString", InString="LUNDEN_SANDWICH_PUSHED", bPrintToScreen=False, bPrintToLog=True)
    g.run(me + "SaveSandwich")
    g.fork(none, 700).run(me + "Refuse", Text=text(g, "noSlices"))
    g.fork(full, 850).run(me + "Refuse", Text=text(g, "plateFull"))

    # Bite(): a bite of the held sandwich (cooking.js eat): crumbs on the top under it or at the feet (#2900), the last bite
    # eats it up; taken from a plate,
    # that plate gets crumbs, dirty (#380, #383)
    g, _ = pp.function(bp, "Bite")
    g.run(me + "SoilPlate", Index=g.get("From"), Level=DIRTY)  # (#2341)
    g.set("Bites", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.get("Bites"), B=1)))
    inc(g, "BitesTaken")
    pawn = g.pure(G + "GetPlayerPawn", PlayerIndex=0)
    at = g.pure("Actor:K2_GetActorLocation", target=pawn)
    trace = g.node_of(K + "LineTraceSingle", Start=at, End=g.op("Subtract_VectorVector", A=at, B=g.op("MakeVector", X=0, Y=0, Z=300)),
                      TraceChannel="TraceTypeQuery1", bTraceComplex=False, DrawDebugType="None", bIgnoreSelf=True)
    hit = g.call("GameplayStatics:BreakHitResult")
    pp.link(pp.out(trace, "OutHit"), pp.inp(hit, "Hit"))
    g.run(me + "BiteCrumb", Feet=pp.out(hit, "Location"))
    something = g.op("Greater_IntInt", A=g.pure(me + "LayerCount", result="N"), B=0)
    plain = g.branch(something)
    g.run(me + "Goal", Goal="prep")
    g = merge(g, [g.exec, plain], 300)
    whole = g.branch(g.op("LessEqual_IntInt", A=g.get("Bites"), B=0))
    g.set("Exists", False)
    g.set("InHand", False)
    g.set("From", -1)
    inc(g, "Eaten")
    plain = g.branch(something)
    # cooking.js eat: a sandwich with more than butter on it (cheese or cucumber), eaten up, counts
    # life.bump('sandwiches', 1) (#2876)
    topped = g.op("Greater_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=g.get("CheeseN"), B=g.get("CucN")),
                                           B=g.get("EggN")), B=0)  # (#3156: an egg too, parts other than butter)
    g.run(me + "CountStat", Key="sandwiches", Amount=g.op("SelectInt", A=1, B=0, bPickA=topped))
    g.run(me + "Goal", Goal="eat")
    g = merge(g, [g.exec, plain, whole], 600)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")

    # FeedBite() -> Given (#2939, src/duckbrain.js heldBread / feedBread): a plain slice in the hand (nothing on it) gives a
    # mallard one of its bites; the last one uses it up. No crumbs, statistics or task goals: the player does not eat it.
    g, _ = pp.function(bp, "FeedBite", [], [("Given", pp.BOOL)])
    plain = g.op("EqualEqual_IntInt", A=g.pure(me + "LayerCount", result="N"), B=0)
    held = g.branch(both(g, g.get("Exists"), g.get("InHand"), plain, g.op("Greater_IntInt", A=g.get("Bites"), B=0)))
    g.set("Bites", g.op("Subtract_IntInt", A=g.get("Bites"), B=1))
    whole = g.branch(g.op("LessEqual_IntInt", A=g.get("Bites"), B=0))
    g.set("Exists", False)
    g.set("InHand", False)
    g = merge(g, [g.exec, whole], 300)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")
    g.ret(Given=True)
    g.fork(held, 600).ret(Given=False)

    # Retarget(Hit, Held, HasHeld) -> Target (#2341): the hand's aim at a plate lands on its grab box, which covers what lies
    # on it; the slice (#3156: or cheese / cucumber slice) on that plate nearest the view's line, within PLATE_AIM, is meant
    # instead (as build_sausages.py), unless a slice is held (laid on the plate) or the board is (pushed onto it)
    g, p = pp.function(bp, "Retarget", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)], [("Target", ACTOR)])
    g.set("Found", g.pure(A + "Array_Find", TargetArray=g.get("PlateBoxes"), ItemToFind=p["Hit"]))
    skip = [g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))]
    skip.append(g.branch(g.op("Not_PreBool", A=both(g, g.get("Exists"), g.get("InHand")))))
    skip.append(g.branch(g.op("Not_PreBool", A=both(g, p["HasHeld"], g.pure(me + "Is", result="Yes", Thing=p["Held"],
                                                                                Id=g.get("BoardId"))))))
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)

    def across(h, thing):
        ahead = h.op("GetForwardVector", InRot=h.pure("PlayerCameraManager:GetCameraRotation", target=cam))
        rel = h.op("Subtract_VectorVector", A=h.pure("Actor:K2_GetActorLocation", target=thing),
                   B=h.pure("PlayerCameraManager:GetCameraLocation", target=cam))
        return h.op("VSize", A=h.op("Subtract_VectorVector", A=rel, B=h.op("Multiply_VectorFloat", A=ahead,
                                                                           B=h.op("Dot_VectorVector", A=rel, B=ahead))))
    # (#3156: the nearest of the slices and the cheese / cucumber slices on that plate, a piece only while none is held)
    g.set("PlateBest", PLATE_AIM)
    g.set("PlateTarget", p["Hit"])

    names = iter(("AcrossA", "AcrossB", "AcrossC"))

    def nearer(h, thing, pick):
        d = local_value(h, next(names), pp.REAL, across(h, thing))
        far = h.branch(h.op("Less_DoubleDouble", A=d, B=h.get("PlateBest")))
        h.set("PlateBest", d)
        h.set("PlateTarget", pick)
        return far
    worked = g.branch(both(g, lying(g), ieq(g, g.get("Where"), 1), ieq(g, g.get("PlateI"), g.get("Found"))))
    far = nearer(g, g.get("Bread"), g.get("Pick"))
    g = merge(g, [g.exec, worked, far], 300)
    where, i, done = g.loop(g.get("XWhere"))
    g.branch(both(g, ieq(g, where, 1), ieq(g, g.item(g.get("XPlate"), i), g.get("Found"))))
    nearer(g, g.item(g.get("XBread"), i), g.item(g.get("XPick"), i))
    g = g.fork(done, 600)
    held = g.branch(g.op("Less_IntInt", A=g.get("HeldPiece"), B=0))
    kind, i, done = g.loop(g.get("QKind"))
    g.branch(both(g, g.op("Greater_IntInt", A=kind, B=0), ieq(g, g.item(g.get("QWhere"), i), PIECE_PLATE),
                  ieq(g, g.item(g.get("QPlate"), i), g.get("Found"))))
    nearer(g, g.item(g.get("QRoot"), i), g.item(g.get("QPick"), i))
    g = merge(g, [done, held], 800)
    g.ret(Target=g.get("PlateTarget"))
    merge(g, skip, 900).ret(Target=p["Hit"])


    # LayLoose() (#2341): the slice in the hand put down where the view meets a carry surface (AimAt; the web's E, a `world`
    # place); it lies there turned as the view
    g, _ = pp.function(bp, "LayLoose")
    cam = g.pure(G + "GetPlayerCameraManager", PlayerIndex=0)
    aim = g.call(M_BREAK)
    pp.link(g.get("AimAt"), pp.inp(aim, "InVec"))
    for var, pin in (("LooseX", "X"), ("LooseY", "Y"), ("LooseZ", "Z")):
        g.set(var, pp.out(aim, pin))
    view = g.call("KismetMathLibrary:BreakRotator")
    pp.link(g.pure("PlayerCameraManager:GetCameraRotation", target=cam), pp.inp(view, "InRot"))
    g.set("LooseYaw", pp.out(view, "Yaw"))
    g.set("Where", LOOSE)
    g.set("InHand", False)
    g.set("From", -1)
    inc(g, "Laid")
    inc(g, "LaidLoose")
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")

    # MakePiece(Kind, Board, At, Yaw) -> Made (#2341, cooking.js slice / cut): a new cheese (1) or cucumber (2) slice on the
    # board's first free result spot, or loose at At turned Yaw; "Brädan är full" when there is no room
    g, p = pp.function(bp, "MakePiece", [("Kind", pp.INT), ("Board", pp.BOOL), ("At", pp.VEC), ("Yaw", pp.REAL)], [("Made", pp.BOOL)])
    g.set("QFound", g.pure(me + "FreePiece", result="Index"))
    g.set("QSpotFound", g.op("SelectInt", A=g.pure(me + "FreePieceSpot", result="Spot"), B=0, bPickA=p["Board"]))
    full = g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("QFound"), B=0), g.op("GreaterEqual_IntInt", A=g.get("QSpotFound"), B=0)))
    q = g.get("QFound")
    at = g.call(M_BREAK)
    pp.link(p["At"], pp.inp(at, "InVec"))
    for var, value in (("QKind", p["Kind"]), ("QWhere", g.op("SelectInt", A=0, B=PIECE_LOOSE, bPickA=p["Board"])),
                       ("QSpot", g.get("QSpotFound")), ("QLooseX", pp.out(at, "X")), ("QLooseY", pp.out(at, "Y")),
                       ("QLooseZ", pp.out(at, "Z")), ("QLooseYaw", p["Yaw"])):
        put(g, var, q, value)
    g.run(me + "PlacePiece", I=q)
    g.run(me + "ShowPiece", I=q)
    inc(g, "Cuts")
    g.ret(Made=True)
    f = g.fork(full, 500)
    f.run(me + "Refuse", Text=text(f, "boardFull"))
    f.ret(Made=False)

    # Use(Held, HasHeld, Hit, Carry) -> Used, Place, PlaceLocation, PlaceRotation: the E (src/life.js / cooking.js actions, the
    # first allowed one; BPC_LundenHand.TryUse through sandwich_hand.py, after the toaster). Place: the hand puts the held
    # block down there (the cheese or the cucumber onto the board). Carry: the hand's aim is a carry thing (a slice is not put
    # down behind it; the hand's lock answers).
    g, p = pp.function(bp, "Use", [("Held", ACTOR), ("HasHeld", pp.BOOL), ("Hit", ACTOR), ("Carry", pp.BOOL)],
                       [("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT)])
    g0 = g
    hit = lambda h: h.get("AimHit")  # noqa: E731
    is_ = lambda h, thing, var: h.pure(me + "Is", result="Yes", Thing=thing, Id=h.get(var))  # noqa: E731
    plate_hit = lambda h: h.pure(A + "Array_Find", TargetArray=h.get("PlateBoxes"), ItemToFind=hit(g0))  # noqa: E731
    at_board = lambda h: h.op("EqualEqual_ObjectObject", A=hit(g0), B=h.get("BoardBox"))  # noqa: E731
    unready = g.branch(g.get("Loaded"))
    g.fork(unready, 9000).ret(Used=False)
    # (#2341: a plate's grab box stands for a slice on it near the aim; Retarget)
    g.set("AimHit", g.pure(me + "Retarget", result="Target", Hit=p["Hit"], Held=p["Held"], HasHeld=p["HasHeld"]))
    g.set("QFound", g.pure(A + "Array_Find", TargetArray=g.get("QPick"), ItemToFind=hit(g0)))

    def lock(h):
        """life.js take with the hand full: sandwich_hand.py refuses a carry thing ("Lägg ifrån dig brödskivan först"; Busy,
        Name); any other E (a door, a light) goes on to the hand"""
        h.ret(Used=False)

    def piece_done(h):
        h.run(me + "PlacePiece", I=h.get("HeldPiece"))
        h.run(me + "ShowPiece", I=h.get("HeldPiece"))
        h.set("HeldPiece", -1)
        h.run(me + "SaveSandwich")
        h.ret(Used=True)

    # A. a cheese or cucumber slice in the hand: onto a slice of bread (addTopping), onto the board, put down loose
    y = 300
    not_piece = g.branch(g.op("GreaterEqual_IntInt", A=g.get("HeldPiece"), B=0))
    no_bread = g.branch(g.pure(me + "Aim", result="Yes", Hit=hit(g0)))
    refuse(g, me, "toasting", y + 150)(g.branch(g.op("Not_PreBool", A=g.get("InToaster"))))
    refuse(g, me, "full", y + 300)(g.branch(g.op("Less_IntInt", A=g.pure(me + "LayerCount", result="N"), B=g.get("MaxLayers"))))
    kind = g.item(g.get("QKind"), g.get("HeldPiece"))
    g.set("CheeseN", g.op("Add_IntInt", A=g.get("CheeseN"), B=g.op("SelectInt", A=1, B=0, bPickA=ieq(g, kind, 1))))
    g.set("CucN", g.op("Add_IntInt", A=g.get("CucN"), B=g.op("SelectInt", A=1, B=0, bPickA=ieq(g, kind, 2))))
    put(g, "QKind", g.get("HeldPiece"), 0)
    inc(g, "Toppings")
    g.run(me + "Show")
    g.run(me + "Goal", Goal="prep")
    piece_done(g)
    y += 600
    b = g.fork(no_bread, y)
    no_board = b.branch(at_board(b))
    refuse(b, me, "station", y + 150)(b.branch(pp.out(b.run(me + "Station", Held=p["Held"]), "Ok")))
    b.set("QSpotFound", b.pure(me + "FreePieceSpot", result="Spot"))
    refuse(b, me, "boardFull", y + 300)(b.branch(b.op("GreaterEqual_IntInt", A=b.get("QSpotFound"), B=0)))
    put(b, "QWhere", b.get("HeldPiece"), 0)
    put(b, "QSpot", b.get("HeldPiece"), b.get("QSpotFound"))
    piece_done(b)
    y += 500
    # #3156: onto a plate's first free spot (life.js putOn; food on a clean plate leaves it used)
    c = b.fork(no_board, y)
    c.set("Found", plate_hit(c))
    no_plate = c.branch(c.op("GreaterEqual_IntInt", A=c.get("Found"), B=0))
    c.set("QSpotFound", c.pure(me + "FreeSpot", result="Spot", Kind=1, Plate=c.get("Found")))
    refuse(c, me, "plateFull", y + 150)(c.branch(c.op("GreaterEqual_IntInt", A=c.get("QSpotFound"), B=0)))
    put(c, "QWhere", c.get("HeldPiece"), PIECE_PLATE)
    put(c, "QPlate", c.get("HeldPiece"), c.get("Found"))
    put(c, "QSpot", c.get("HeldPiece"), c.get("QSpotFound"))
    inc(c, "PiecesPlated")
    c.run(me + "SoilPlate", Index=c.get("Found"), Level=USED)
    piece_done(c)
    y += 500
    c = c.fork(no_plate, y)
    c.run(me + "SurfaceAim")
    nowhere = c.branch(both(c, c.get("AimOk"), c.op("Not_PreBool", A=p["Carry"])))
    aim = c.call(M_BREAK)
    pp.link(c.get("AimAt"), pp.inp(aim, "InVec"))
    view = c.call("KismetMathLibrary:BreakRotator")
    pp.link(c.pure("PlayerCameraManager:GetCameraRotation", target=c.pure(G + "GetPlayerCameraManager", PlayerIndex=0)), pp.inp(view, "InRot"))
    for var, value in (("QWhere", PIECE_LOOSE), ("QLooseX", pp.out(aim, "X")), ("QLooseY", pp.out(aim, "Y")),
                       ("QLooseZ", pp.out(aim, "Z")), ("QLooseYaw", pp.out(view, "Yaw"))):
        put(c, var, c.get("HeldPiece"), value)
    piece_done(c)
    y += 400
    lock(c.fork(nowhere, y))

    # B. the slice of bread in the hand: onto the board or a plate (life.js putOn), else put down loose on a surface
    y += 500
    g = g.fork(not_piece, y)
    not_slice = g.branch(both(g, g.get("Exists"), g.get("InHand")))
    no_board = g.branch(at_board(g))
    g.run(me + "Lay", Kind=0, Plate=0)
    g.ret(Used=True)
    g = g.fork(no_board, y + 200)
    g.set("Found", plate_hit(g))
    no_plate = g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0))
    g.run(me + "Lay", Kind=1, Plate=g.get("Found"))
    g.ret(Used=True)
    g = g.fork(no_plate, y + 400)
    g.run(me + "SurfaceAim")
    nowhere = g.branch(both(g, g.get("AimOk"), g.op("Not_PreBool", A=p["Carry"])))
    g.run(me + "LayLoose")
    g.ret(Used=True)
    lock(g.fork(nowhere, y + 600))

    # D. the empty hand: a slice out of the bag put down outside its pantry (dispense; at home or empty the bag itself is
    # taken), a cheese or cucumber slice or a slice of bread taken into the hand
    y += 900
    g = g.fork(not_slice, y)
    holding = g.branch(g.op("Not_PreBool", A=p["HasHeld"]))
    no_bag = g.branch(is_(g, hit(g0), "BagId"))
    taking = g.branch(g.op("Not_PreBool", A=g.get("TakeBag")))  # (#3380: BagKeys: the bag itself, not a slice)
    home = g.branch(both(g, valid(g, g.get("BagThing")), g.op("Greater_DoubleDouble", B=HOME_NEAR, A=g.op("Vector_Distance", V1=g.pure(
        "Actor:K2_GetActorLocation", target=g.get("BagThing")), V2=g.get("BagHome")))))
    # (an empty bag gives nothing: E takes it, as the web's take is the first allowed row then; the bin takes it)
    empty = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("BagLeft"), B=1.0))
    fresh = g.branch(g.get("Exists"))
    refuse(g, me, "toasting", y + 300)(g.branch(g.op("Not_PreBool", A=g.get("InToaster"))))
    g.set("Found", g.pure(me + "FreeSpare", result="Index"))
    refuse(g, me, "boardFull", y + 450)(g.branch(g.op("GreaterEqual_IntInt", A=g.get("Found"), B=0)))
    g.run(me + "Park", I=g.get("Found"))
    g = merge(g, [g.exec, fresh], y + 600)
    for var, value in (("Exists", True), ("InHand", True), ("Bites", g.get("BitesFull")), ("HasButter", False), ("CheeseN", 0),
                       ("CucN", 0), ("EggN", 0), ("InToaster", False), ("Toasted", False), ("Where", 0), ("Spot", 0),
                       ("PlateI", 0), ("From", -1)):
        g.set(var, value)
    g.set("BagLeft", g.op("Subtract_DoubleDouble", A=g.get("BagLeft"), B=1.0))
    inc(g, "Slices")
    inc(g, "Dispensed")
    g.run(me + "Crumb", Location=g.pure("Actor:K2_GetActorLocation", target=g.get("BagThing")), Surf=1)  # (#388: crumbs by the bag)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")
    say_hud.notice(g, pad_input.words(g, me, *TAKE_HINT))  # (#3380: names the key, as the sausage pack's notice)
    g.ret(Used=True)
    y += 900
    g = merge(g, [no_bag, taking, home, empty], y)
    no_piece = g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("QFound"), B=0),
                             g.op("Greater_IntInt", A=g.item(g.get("QKind"), g.op("Max", A=0, B=g.get("QFound"))), B=0)))
    g.set("HeldPiece", g.get("QFound"))
    put(g, "QWhere", g.get("HeldPiece"), PIECE_HAND)
    inc(g, "PiecesTaken")
    g.run(me + "PlacePiece", I=g.get("HeldPiece"))
    g.run(me + "ShowPiece", I=g.get("HeldPiece"))
    g.run(me + "SaveSandwich")
    g.ret(Used=True)
    g = g.fork(no_piece, y + 300)
    nothing = g.branch(g.pure(me + "Aim", result="Yes", Hit=hit(g0)))
    # (#2341: taken from a plate it remembers the plate: crumbs on it when bitten)
    g.set("From", g.op("SelectInt", A=g.get("PlateI"), B=-1,
                       bPickA=both(g, ieq(g, g.get("Where"), 1), g.op("Not_PreBool", A=g.get("InToaster")))))
    g.set("InToaster", False)
    g.set("InHand", True)
    g.run(me + "Place")
    g.run(me + "Show")
    g.run(me + "SaveSandwich")
    g.ret(Used=True)
    g.fork(nothing, y + 500).ret(Used=False)

    # C. a thing in the hand
    y += 900
    h = g.fork(holding, y)
    # #2341: the cutting board in the hand at a plate: its slices pushed over (src/cooking.js pushSlices)
    no_push = h.branch(both(h, is_(h, p["Held"], "BoardId"), h.op("GreaterEqual_IntInt", A=plate_hit(h), B=0)))
    h.run(me + "Push", Plate=plate_hit(h))
    h.ret(Used=True)
    # the butter knife at the butter: a dab
    y += 400
    h = h.fork(no_push, y)
    no_dab = h.branch(both(h, is_(h, p["Held"], "ButterKnifeId"), is_(h, hit(g0), "ButterId")))
    refuse(h, me, "loaded", y + 200)(h.branch(h.op("LessEqual_DoubleDouble", A=h.get("Load"), B=0.0)))
    refuse(h, me, "butterEmpty", y + 350)(h.branch(h.op("Greater_DoubleDouble", A=h.get("ButterG"), B=1e-6)))
    h.set("Got", h.op("FMin", A=h.get("DabG"), B=h.get("ButterG")))
    h.set("ButterG", h.op("FMax", A=0.0, B=h.op("Subtract_DoubleDouble", A=h.get("ButterG"), B=h.get("Got"))))
    h.set("Load", h.get("Got"))
    inc(h, "Dabs")
    h.run(me + "Soil", Id=h.get("ButterKnifeId"), Level=h.get("Dirty"))
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    # the butter knife at a slice (#2341: any of them): spread
    y += 600
    h = h.fork(no_dab, y)
    no_spread = h.branch(is_(h, p["Held"], "ButterKnifeId"))
    missed = h.branch(h.pure(me + "Aim", result="Yes", Hit=hit(g0)))
    toasting = h.branch(h.op("Not_PreBool", A=h.get("InToaster")))
    refuse(h, me, "unloaded", y + 200)(h.branch(h.op("Greater_DoubleDouble", A=h.get("Load"), B=0.0)))
    refuse(h, me, "buttered", y + 350)(h.branch(h.op("Not_PreBool", A=h.get("HasButter"))))
    refuse(h, me, "full", y + 500)(h.branch(h.op("Less_IntInt", A=h.pure(me + "LayerCount", result="N"), B=h.get("MaxLayers"))))
    refuse(h, me, "under", y + 650)(h.branch(h.op("LessEqual_IntInt", A=h.pure(me + "LayerCount", result="N"), B=0)))
    h.set("HasButter", True)
    h.set("Load", 0.0)
    inc(h, "Spreads")
    h.run(me + "Show")
    h.run(me + "Goal", Goal="prep")
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    merge(h, [missed, toasting], y + 800).ret(Used=False)
    # the cheese slicer at the cheese (or at the board it lies on): a cheese slice onto the board's free result spot, or beside
    # the block on a worktop (cooking.js slice / slicePlace); "Lägg osten på skärbrädan eller bänken först"
    y += 1000
    h = h.fork(no_spread, y)
    no_slice = h.branch(both(h, is_(h, p["Held"], "SlicerId"), either(h, is_(h, hit(g0), "CheeseId"), both(
        h, at_board(h), h.pure(me + "OnBoard", result="Yes", Thing=h.get("CheeseThing"))))))
    on = local_value(h, "OnTheBoard", pp.BOOL, h.pure(me + "OnBoard", result="Yes", Thing=h.get("CheeseThing")))
    loose = local_value(h, "OnTop", pp.BOOL, h.pure(me + "OnSurface", result="Yes", At=h.pure(
        "Actor:K2_GetActorLocation", target=h.get("CheeseThing"))))
    refuse(h, me, "cheeseWhere", y + 150)(h.branch(h.op("BooleanOR", A=on, B=loose)))
    station = h.branch(h.op("Not_PreBool", A=on))
    s = h.fork(station, y + 300)
    refuse(s, me, "station", y + 450)(s.branch(pp.out(s.run(me + "Station", Held=p["Held"]), "Ok")))
    h = merge(h, [h.exec, s.exec], y + 600)
    refuse(h, me, "cheeseEmpty", y + 750)(h.branch(h.op("Greater_DoubleDouble", A=h.get("CheeseG"), B=1e-6)))
    block = h.pure("Actor:K2_GetActorLocation", target=h.get("CheeseThing"))
    beside = h.op("Add_VectorVector", A=block, B=h.op("Multiply_VectorVector", A=h.pure("Actor:GetActorRightVector", target=h.get("CheeseThing")),
                                                    B=h.op("MakeVector", X=BESIDE_CM, Y=BESIDE_CM, Z=BESIDE_CM)))
    yaw = h.call("KismetMathLibrary:BreakRotator")
    pp.link(h.pure("Actor:K2_GetActorRotation", target=h.get("CheeseThing")), pp.inp(yaw, "InRot"))
    made = h.branch(pp.out(h.run(me + "MakePiece", Kind=1, Board=on, At=beside, Yaw=pp.out(yaw, "Yaw")), "Made"))
    h.set("CheeseG", h.op("FMax", A=0.0, B=h.op("Subtract_DoubleDouble", A=h.get("CheeseG"), B=h.get("SliceG"))))
    h.run(me + "Soil", Id=h.get("SlicerId"), Level=h.get("Dirty"))
    dry = h.branch(on)
    h.run(me + "Soil", Id=h.get("BoardId"), Level=h.get("Dirty"))  # (src/cooking.js slice: the board under it)
    h = merge(h, [h.exec, dry], y + 900)
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    h.fork(made, y + 1000).ret(Used=True)
    # the kitchen knife at the cucumber (or at the board it lies on): one cucumber slice onto the board's free result spot
    # (cooking.js cut; the web's "skära tre skivor" is a second row of its menu, Unreal's E has none)
    y += 1200
    h = h.fork(no_slice, y)
    no_cut = h.branch(both(h, is_(h, p["Held"], "KnifeId"), either(h, is_(h, hit(g0), "CucumberId"), both(
        h, at_board(h), h.pure(me + "OnBoard", result="Yes", Thing=h.get("CucumberThing"))))))
    refuse(h, me, "cucumberWhere", y + 150)(h.branch(pp.out(h.run(me + "OnBoard", Thing=h.get("CucumberThing")), "Yes")))
    refuse(h, me, "station", y + 300)(h.branch(pp.out(h.run(me + "Station", Held=p["Held"]), "Ok")))
    # cooking.js cutsLeft: (amount - end) / g slices
    refuse(h, me, "cucumberEnd", y + 450)(h.branch(h.op("GreaterEqual_DoubleDouble", A=h.op(
        "Subtract_DoubleDouble", A=h.get("CucumberG"), B=h.get("EndG")), B=h.op("Subtract_DoubleDouble", A=h.get("CutG"), B=1e-6))))
    made = h.branch(pp.out(h.run(me + "MakePiece", Kind=2, Board=True, At=h.op("MakeVector", X=0, Y=0, Z=0), Yaw=0.0), "Made"))
    h.set("CucumberG", h.op("FMax", A=0.0, B=h.op("Subtract_DoubleDouble", A=h.get("CucumberG"), B=h.get("CutG"))))
    h.run(me + "CountStat", Key="cucumberSlices", Amount=1)  # (cooking.js cut: life.bump(cut.stat, made.length), #2876)
    h.run(me + "Soil", Id=h.get("KnifeId"), Level=h.get("Dirty"))
    h.run(me + "Soil", Id=h.get("BoardId"), Level=h.get("Dirty"))
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    h.fork(made, y + 600).ret(Used=True)
    # the cheese or the cucumber in the hand at the board: put down on its free spot (life.js putOn; the cucumber takes
    # spot 0 only, the cheese any: config.js ITEMS.board.carrier.spots), lying where the board is
    y += 800
    h = h.fork(no_cut, y)
    cucumber = local_value(h, "IsCucumber", pp.BOOL, is_(h, p["Held"], "CucumberId"))
    no_block = h.branch(both(h, either(h, cucumber, is_(h, p["Held"], "CheeseId")), at_board(h)))
    refuse(h, me, "station", y + 150)(h.branch(pp.out(h.run(me + "Station", Held=p["Held"]), "Ok")))
    h.set("QSpotFound", h.op("SelectInt", A=h.op("SelectInt", A=-1, B=0, bPickA=h.pure(me + "Occupied", result="Yes", Kind=0, Plate=0, Spot=0)),
                             B=h.pure(me + "FreeSpot", result="Spot", Kind=0, Plate=0), bPickA=cucumber))
    refuse(h, me, "boardFull", y + 300)(h.branch(h.op("GreaterEqual_IntInt", A=h.get("QSpotFound"), B=0)))
    spot = h.op("Subtract_VectorVector", A=h.pure(me + "SpotAt", result="At", Kind=0, Spot=h.get("QSpotFound")),
                B=h.op("MakeVector", X=0, Y=0, Z=h.get("LiftCm")))
    h.ret(Used=True, Place=True, PlaceLocation=h.op("TransformLocation", T=h.pure("Actor:GetTransform", target=h.get("Board")), Location=spot),
          PlaceRotation=h.pure("Actor:K2_GetActorRotation", target=h.get("Board")))
    # #3156: the fried egg in the hand at a slice (#2341: any of them): onto the bread (addTopping; "Stek ägget först" while
    # it is not cooked). The egg leaves the hand: BP_LundenHob's egg is eaten up (EggState 0) and the hand lets it go home,
    # where RefreshMovedHob parks it, as after the last bite
    y += 600
    h = h.fork(no_block, y)
    hob_cls = u.load_class(None, HOB)
    hob_path = hob_cls.get_path_name()
    found = h.pure(G + "GetActorOfClass", ActorClass=HOB)
    no_hob = h.branch(valid(h, found))
    hob = h.cast(found, ["CastToActor"], u.Actor.static_class(), hob_cls)
    no_egg = h.branch(both(h, p["HasHeld"], h.op("EqualEqual_ObjectObject", A=p["Held"], B=h.get("Egg", hob_path, hob))))
    missed = h.branch(h.pure(me + "Aim", result="Yes", Hit=hit(g0)))
    refuse(h, me, "eggRaw", y + 200)(h.branch(h.op("GreaterEqual_DoubleDouble", A=h.get("Cook", hob_path, hob),
                                                   B=h.get("EggSeconds", hob_path, hob))))
    refuse(h, me, "full", y + 350)(h.branch(h.op("Less_IntInt", A=h.pure(me + "LayerCount", result="N"), B=h.get("MaxLayers"))))
    inc(h, "EggN")
    inc(h, "Toppings")
    for var, value in (("EggState", 0), ("Bitten", 0), ("EggFromPlate", 0)):
        h.set(var, value, hob_path, hob)
    h.run(HOB + ":HandHome", target=hob)
    h.run(HOB + ":SaveHob", target=hob)
    h.run(me + "Show")
    h.run(me + "Goal", Goal="prep")
    h.run(me + "SaveSandwich")
    h.ret(Used=True)
    merge(h, [no_hob, no_egg, missed], y + 600).ret(Used=False)

    # Click(Held, HasHeld, Hit) -> Used, Bit: a click / the pad's RT with the slice of bread in the hand takes a bite (the web's
    # click: cooking.js eat, LifeItem.useLabel "Äta"); everything else is the E (Use)
    g, p = pp.function(bp, "Click", [("Held", ACTOR), ("HasHeld", pp.BOOL), ("Hit", ACTOR)], [("Used", pp.BOOL), ("Bit", pp.BOOL)])
    idle = g.branch(both(g, g.get("Loaded"), g.op("Not_PreBool", A=p["HasHeld"]), g.get("Exists"), g.get("InHand")))
    g.run(me + "Bite")
    g = shared_mouth.send(g, "bite")  # #3224: src/cooking.js eat: sfx.mouth('bite')
    g.ret(Used=True, Bit=True)
    g.fork(idle, 400).ret(Used=False)


def bag_keys(bp, me):
    """#3380: src/life.js take, the second row of the web's menu at a bread bag that gives slices. BagKeys(): the right mouse
    button (the pad's LT) just pressed with an empty hand, not paused or in a menu, aimed (the hand's own view ray, Look) at
    the bag: the hand's ordinary E (TryUse) with TakeBag set, so Use leaves the bag to the hand, which takes it (and refuses
    it while a slice is held)."""
    g, _ = pp.function(bp, "BagKeys")
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    g.branch(both(g, pad_input.key(g, pc, "RightMouseButton"), g.op("Not_PreBool", A=g.pure("GameplayStatics:IsGamePaused")),
                  g.op("Not_PreBool", A=g.get("bShowMouseCursor", "/Script/Engine.PlayerController", pc))))
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(valid(g, pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(HAND))
    g.branch(valid(g, found))
    hand = pp.cast_component(g, found, HAND)
    holder = pp.class_path(HAND)
    g.branch(both(g, g.get("Loaded"), g.get("HomeReady", holder, hand), g.op("Less_IntInt", A=g.get("Held", holder, hand), B=0),
                  valid(g, g.get("BagThing"))))
    g.run(holder + ":Look", hand)
    g.branch(g.pure(me + "Is", result="Yes", Thing=g.get("HitActor", holder, hand), Id=g.get("BagId")))
    g.set("TakeBag", True)
    g.run(holder + ":TryUse", hand)
    g.set("TakeBag", False)
    inc(g, "BagTakes")


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(__file__).with_name("say_hud.py"), Path(pad_input.__file__), CONTRACT)
    signature = hashlib.sha256(b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)).hexdigest()
    bp = pp.ASSETS.load_asset(PATH) if pp.ASSETS.does_asset_exist(PATH) else None
    if bp and pp.ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class()
    if "--check" in sys.argv:
        raise RuntimeError(f"{PATH} is not built from this builder ({signature[:16]})")
    for needed, what in ((DISHES, "build_dishes.py"), (TASKS, "build_tasks.py"), (HOB, "build_hob.py")):
        if not u.load_class(None, needed):
            raise RuntimeError(f"Build {what} first")
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    pad_input.add_pad_active(bp)  # #3380: the hint names the pad's button
    build_functions(bp, me)
    bag_keys(bp, me)  # #3380
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(K + "K2_SetTimer", FunctionName="Setup", Time=0.25, bLooping=True)
    g.run(K + "K2_SetTimer", FunctionName="SyncSharedSlices", Time=0.2, bLooping=True)  # #2341
    g.run(K + "K2_SetTimer", FunctionName="FollowBoard", Time=0.1, bLooping=True)  # #3156
    pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)  # #3380
    g.run(me + "BagKeys")
    pp.compiled(bp)
    pp.ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def shape(actors, parent, label, mesh, offset, size, colour):
    obj = actors.spawn_actor_from_class(u.StaticMeshActor, parent.get_actor_location() + u.Vector(*offset))
    obj.set_actor_label(label)
    comp = obj.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(u.load_asset(mesh))
    comp.set_material(0, material(colour))
    comp.set_collision_profile_name("NoCollision")
    comp.set_editor_property("cast_shadow", False)
    obj.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    obj.attach_to_actor(parent, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    comp.set_visibility(False)  # (#2341: by its component, see hide)
    return obj


def spare(actors, sandwich, origin, i, egg):
    """#2341: one spare slice's shapes (as the actor's own) under a root that rides its board or plate."""
    root = actors.spawn_actor_from_class(u.StaticMeshActor, origin)
    root.set_actor_label(f"Sandwich spare {i}")
    root.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    root.attach_to_actor(sandwich, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    cube, cyl = "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Cylinder.Cylinder"
    bx, by, bz = BREAD
    out = {"root": root,
           "bread": shape(actors, root, f"Spare {i} bread", cube, (0, 0, bz / 2), BREAD, COLOURS["bread"]),
           "butter": shape(actors, root, f"Spare {i} butter", cube, (0, 0, bz + 0.1), (bx * 0.92, by * 0.9, 0.2), COLOURS["butter"]),
           "cheese": shape(actors, root, f"Spare {i} cheese", cube, (0, 0, bz + 0.35), (bx * 0.86, by * 0.84, 0.3), COLOURS["cheese"]),
           "cucumbers": [shape(actors, root, f"Spare {i} cucumber {k}", cyl, (x, y, bz + 0.75), (3.6, 3.6, 0.4), COLOURS["cucumber"])
                         for k, (x, y) in enumerate(CUCUMBER_SPOTS[:MAX_CUCUMBER])],
           "white": shape(actors, root, f"Spare {i} egg white", cyl, (0, 0, bz + EGG_WHITE_CM / 2),
                          (2 * egg["whiteCm"], 2 * egg["whiteCm"] * 0.82, EGG_WHITE_CM), int(egg["white"], 16)),
           "yolk": shape(actors, root, f"Spare {i} egg yolk", "/Engine/BasicShapes/Sphere.Sphere", (0.6, 0.6, bz + EGG_WHITE_CM),
                         (2 * egg["yolkCm"], 2 * egg["yolkCm"], 2 * egg["yolkCm"] * egg["yolkFlat"]), int(egg["yolk"], 16))}
    pick = visibility_pick(actors, root, f"Spare {i} pick", "lunden:sandwich-spare",
                           [origin.x, origin.y, origin.z + bz / 2 + 0.6], [bx / 2, by / 2, bz / 2 + 0.6])
    for drawn in pick.get_components_by_class(u.PrimitiveComponent):
        drawn.set_visibility(False)
    pick.set_actor_enable_collision(False)  # (ShowSpare turns it on for a slice there)
    out["pick"] = pick
    return out


def piece(actors, sandwich, origin, i):
    """#2341: one cheese / cucumber slice's two shapes (one shows, by its kind) and its pick box, under a root that rides the
    board, lies loose or rides the camera."""
    root = actors.spawn_actor_from_class(u.StaticMeshActor, origin)
    root.set_actor_label(f"Sandwich piece {i}")
    root.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    root.attach_to_actor(sandwich, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    cube, cyl = "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Cylinder.Cylinder"
    out = {"root": root,
           "cheese": shape(actors, root, f"Piece {i} cheese", cube, (0, 0, CHEESE_SLICE[2] / 2), CHEESE_SLICE, COLOURS["cheese"]),
           "cucumber": shape(actors, root, f"Piece {i} cucumber", cyl, (0, 0, CUCUMBER_SLICE[2] / 2), CUCUMBER_SLICE, COLOURS["cucumber"])}
    pick = visibility_pick(actors, root, f"Piece {i} pick", "lunden:sandwich-piece",
                           [origin.x, origin.y, origin.z + 0.8], [CHEESE_SLICE[0] / 2, CHEESE_SLICE[1] / 2, 0.8])
    for drawn in pick.get_components_by_class(u.PrimitiveComponent):
        drawn.set_visibility(False)
    pick.set_actor_enable_collision(False)  # (ShowPiece turns it on for a slice lying somewhere)
    out["pick"] = pick
    return out


def build_level(cls, spec, contract):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    if pp.ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not pp.ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    world = maps.new_blank_map(False)
    if not world or not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not make " + LEVEL)
    world = maps.load_map(LEVEL)
    origin = u.Vector(*spec["boardAt"])
    sandwich = actors.spawn_actor_from_class(cls, origin)
    sandwich.set_actor_label("L1007 sandwich")
    sandwich.tags = [u.Name("lunden:sandwich")]
    if sandwich.root_component:
        sandwich.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cube, cyl = "/Engine/BasicShapes/Cube.Cube", "/Engine/BasicShapes/Cylinder.Cylinder"
    bx, by, bz = BREAD
    bread = shape(actors, sandwich, "Sandwich bread", cube, (0, 0, bz / 2), BREAD, COLOURS["bread"])
    looks = [material(COLOURS["bread"]), material(TOASTED)]
    butter = shape(actors, sandwich, "Sandwich butter", cube, (0, 0, bz + 0.1), (bx * 0.92, by * 0.9, 0.2), COLOURS["butter"])
    cheese = shape(actors, sandwich, "Sandwich cheese", cube, (0, 0, bz + 0.35), (bx * 0.86, by * 0.84, 0.3), COLOURS["cheese"])
    cucumbers = [shape(actors, sandwich, f"Sandwich cucumber {i}", cyl, (x, y, bz + 0.75), (3.6, 3.6, 0.4), COLOURS["cucumber"])
                 for i, (x, y) in enumerate(CUCUMBER_SPOTS[:MAX_CUCUMBER])]
    egg = contract["egg"]  # #3156: src/eggmodels.js friedEgg, cooked
    white = shape(actors, sandwich, "Sandwich egg white", cyl, (0, 0, bz + EGG_WHITE_CM / 2),
                  (2 * egg["whiteCm"], 2 * egg["whiteCm"] * 0.82, EGG_WHITE_CM), int(egg["white"], 16))
    yolk = shape(actors, sandwich, "Sandwich egg yolk", "/Engine/BasicShapes/Sphere.Sphere", (0.6, 0.6, bz + EGG_WHITE_CM),
                 (2 * egg["yolkCm"], 2 * egg["yolkCm"], 2 * egg["yolkCm"] * egg["yolkFlat"]), int(egg["yolk"], 16))
    pick = visibility_pick(actors, sandwich, "Sandwich pick", "lunden:sandwich-pick",
                           [origin.x, origin.y, origin.z + bz / 2 + 0.6], [bx / 2, by / 2, bz / 2 + 0.6])
    for drawn in pick.get_components_by_class(u.PrimitiveComponent):  # (the hand unhides the board's actors: no grey shape)
        drawn.set_visibility(False)
    spares = [spare(actors, sandwich, origin, i, egg) for i in range(SPARES)]  # #2341: the other slices
    pieces = [piece(actors, sandwich, origin, i) for i in range(PIECES)]  # #2341: cheese and cucumber slices
    top = float(spec["boardTopCm"]) + LIFT_CM
    ids = spec["ids"]
    values = {
        "BagId": u.Name(ids["bag"]), "ButterId": u.Name(ids["butter"]), "CheeseId": u.Name(ids["cheese"]),
        "CucumberId": u.Name(ids["cucumber"]), "KnifeId": u.Name(ids["knife"]), "ButterKnifeId": u.Name(ids["butterKnife"]),
        "SlicerId": u.Name(ids["slicer"]), "BoardId": u.Name(ids["board"]),
        "EggWhite": white, "EggYolk": yolk, "BreadTop": bz,
        "Bread": bread, "ButterLayer": butter, "CheeseLayer": cheese, "Cucumbers": cucumbers, "Pick": pick,
        "BagFull": float(contract["bag"]["slices"]), "ButterFull": float(contract["butter"]["g"]),
        "CheeseFull": float(contract["cheese"]["g"]), "CucumberFull": float(contract["cucumber"]["g"]),
        "DabG": float(contract["butter"]["dab"]), "SliceG": float(contract["cheese"]["slice"]),
        "CutG": float(contract["cucumber"]["cut"]), "EndG": float(contract["cucumber"]["end"]),
        "BitesFull": int(contract["bites"]), "MaxLayers": int(contract["maxLayers"]), "Dirty": int(contract["dirty"]),
        "Texts": [contract["texts"][t] for t in CONTRACT_TEXTS] + list(EXTRA_TEXTS.values()), "HandAt": u.Vector(*HAND_AT), "BreadLooks": looks,
        "BoardTopCm": top,
        # #2341: the spares, the plates and the carriers' spots (the board's on its grab box's top, the plates' over the web's
        # anchors)
        "XRoot": [x["root"] for x in spares], "XBread": [x["bread"] for x in spares], "XButterL": [x["butter"] for x in spares],
        "XCheeseL": [x["cheese"] for x in spares], "XEggW": [x["white"] for x in spares], "XEggY": [x["yolk"] for x in spares],
        "XPick": [x["pick"] for x in spares], "XCucs": [c for x in spares for c in x["cucumbers"]],
        "XWhere": [-1] * SPARES, "XSpot": [0] * SPARES, "XPlate": [0] * SPARES, "XBites": [0] * SPARES,
        "XButter": [False] * SPARES, "XCheese": [0] * SPARES, "XCuc": [0] * SPARES, "XEgg": [0] * SPARES,
        "XToasted": [False] * SPARES, "From": -1,
        **{spare: [0.0] * SPARES for _, spare, kind in SPARE_FIELDS if spare.startswith("XLoose")},
        "PlateTags": [u.Name("carry:" + i) for i in spec["plates"]], "PlateIds": list(spec["plates"]),
        "BoardSpots": [u.Vector(x, y, top) for x, y, _ in contract["board"]["spots"]],
        "PlateSpots": [u.Vector(x, y, z + LIFT_CM) for x, y, z in contract["plate"]["spots"]],
        "PushFrom": int(contract["board"]["pushFrom"]), "LiftCm": LIFT_CM,
        # #2341: the cheese and cucumber slices, the bag's home, the carry surfaces and the hand's reach
        "QRoot": [x["root"] for x in pieces], "QCheeseL": [x["cheese"] for x in pieces], "QCucL": [x["cucumber"] for x in pieces],
        "QPick": [x["pick"] for x in pieces], "QKind": [0] * PIECES, "QWhere": [0] * PIECES, "QSpot": [0] * PIECES,
        "QPlate": [0] * PIECES,  # (#3156)
        **{var: [0.0] * PIECES for var in ("QLooseX", "QLooseY", "QLooseZ", "QLooseYaw")},
        "HeldPiece": -1, "PieceHandAt": u.Vector(*PIECE_HAND_AT), "BagHome": u.Vector(*spec["bagHome"]),
        "SurfMin": [u.Vector(*lo) for lo, _ in spec["surfaces"]], "SurfMax": [u.Vector(*hi) for _, hi in spec["surfaces"]],
        "Reach": float(spec["reach"]),
    }
    for name, value in values.items():
        sandwich.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def read_spec(path, contract):
    carry = json.loads(path.read_text(encoding="utf-8"))["interaction"]["carry"]
    by_type = {}
    for item in carry["items"]:
        store = item.get("store") or {}
        kind = store.get("type") or ("board" if item["id"].startswith("furn_life_boardRack_") else None)
        if kind and kind not in by_type:
            by_type[kind] = item
    ids = {}
    for role, kind in contract["types"].items():
        if kind not in by_type:
            raise RuntimeError(f"measurements.json has no carry item of type {kind} ({role})")
        ids[role] = by_type[kind]["id"]
    board = by_type["board"]
    at = board.get("rest", {}).get("location") or board.get("location") or [0, 0, 0]
    grab = board["grab"]
    plates = json.loads(path.read_text(encoding="utf-8"))["interaction"]["microwave"]["plates"]  # #2341 (export-microwave.js)
    # #2341: the bread bag's home (its store slot), the carry surfaces (life.worktopAt) and the hand's reach
    bag = by_type["breadBag"]["store"]
    slot = next(s for s in carry["stores"] if s["id"] == bag["id"])["slots"][bag["slot"]]
    surfaces = [[t["min"]["unreal"], t["max"]["unreal"]] for t in carry["surfaces"]]  # (lists: the level stamp compares them with its JSON, #3388)
    return {"ids": ids, "boardAt": at, "boardTopCm": grab["centre"][2] + grab["half"][2], "plates": plates,
            "bagHome": slot["location"]["unreal"], "surfaces": surfaces, "reach": carry["reach"]}


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    spec = read_spec(Path(paths[0]) if paths else PROJECT / "Import/measurements.json", contract)
    cls = build_blueprint()
    level = PROJECT / "Content/Lunden/Generated/Kitchen/Level_l1007_sandwich.umap"
    stamp = level.with_name("build-stamp-sandwich.json")
    inputs = {"blueprint": pp.ASSETS.get_metadata_tag(pp.ASSETS.load_asset(PATH), STAMP),
              "engine": u.SystemLibrary.get_engine_version(), "recipe": spec}
    current = stamp.is_file() and level.is_file() and json.loads(stamp.read_text(encoding="utf-8")).get("inputs") == inputs \
        and json.loads(stamp.read_text(encoding="utf-8")).get("level") == hashlib.sha256(level.read_bytes()).hexdigest()
    if "--check" in argv:
        if not current:
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_SANDWICH_CHECK_OK")
        return
    if current and "--force" not in argv:
        u.log("LUNDEN_SANDWICH_BUILD_OK (unchanged)")
        return
    build_level(cls, spec, contract)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log(f"LUNDEN_SANDWICH_BUILD_OK ids={spec['ids']}")


if __name__ == "__main__":
    main(sys.argv[1:])
