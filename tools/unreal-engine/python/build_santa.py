"""#2710: Christmas Eve's guest, his gifts and the Christmas programme on the L1007 map (src/santa.js, src/santagifts.js,
src/santatv.js, src/santaconfig.js, main.js santa.onInteract), from the export's `interaction.santa` rows and zone `santa`
(export-santa.js: the web's own Santa posed on the real sofa, the web's own gift models) and
tools/unreal-engine/santa-contract.json (santa-contract.mjs: the schedule, the words, the laugh, the programme).

BP_LundenSanta (tag santa:l1007, on Level_l1007_interaction with the TVs) reads the civil date and hour every frame from the
ordinary Sky clock (#2349's shared world time) and follows the web:
  * santaState: sitting on the sofa 15–16 and asleep there 16–21 on 24 December (the web's two poses; "Zzzzz" rises over
    the sleeper), else away;
  * E (pad X) on him with empty hands: "HO HO HO" or "God jul" over his head for SANTA.greetingSeconds, his laugh (the web's
    synthesis, rendered to SW_LundenSantaLaugh) at its last SANTA.laugh.seconds, then a wrapped parcel into the hand
    (christmasGifts.give: a toy drawn once from the pool; "Lägg ifrån dig det du håller först" while the hand is busy);
  * the gift has its own life, apart from the tree's decorative parcels: held in front of the view, E (or the right button)
    "Öppna julklappen" opens it into the toy ("Du fick <name>!"), the left button puts it down on the surface looked at
    within HOLD.reach, E takes it up again; it stays where it was put after the visit;
  * the programme (SantaTV): while he is there the living-room TV is on and his (E, the remote and the wheel do nothing to
    it, the set's `SantaHeld`; a set switched off some other way is switched straight back on), showing the clip through the TV's own film
    path (the launcher's CinemaBridge checks it and gives its picture, tv_shared.py FilmAsk) with the web's words under the
    screen: "Laddar Kalle Anka…", the clip's title, or why it cannot be shown; afterwards the TV gets its power and
    programme back.
#3057: the whole sofa is his while he sleeps (Santa.reserves: every rest spot of the sofa's item, his own seat while he sits),
he stays away while the player rests where he would be (Santa.update: on the sofa while he would sleep, on his seat while he
would sit), and the gifts are kept in the profile's KitchenValues (l1007.santa.gift.<slot>.<field>, the web's
christmasGifts.saveState / loadState) and come back after a restart where they were, opened or not, or in the hand.
#3057: the game shows only the clip's still (#3020: no web view, no licensed copy), so E on the locked TV opens the video
in the player's own browser, where the web's wall clock is in it (as #3222 does for films): moving picture and sound.
#3239: his living figure (santa_life.py): the parts in their own frames on anchors moved every frame as Santa.update does
(breathing, head turns towards the TV and the visitor, the wave, the sips from the glass and the blush, the sleeper's lean
and nods), and the greeting in a white speech bubble over his head (greet.js say) instead of glowing words.
#3239: the gifts are BPC_LundenHand's carry items (santa_hand.py: given straight into the hand, put down, taken up, in one
of its five places, kept in its save) and E reaches him only through the hand's shared use (the `lunden:use-claim-e`
marker, counted in the hand's ClaimUses).
Not ported: the clip's moving picture and sound on the screen itself. #3097: parcels on each other are gift_stack.py's, in the hand.
    run-python.ps1 tools/unreal-engine/python/build_santa.py [--check]   (after import_world.py --zones santa and build_lounge_tv.py)
Logs LUNDEN_SANTA_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import random
import struct
import sys
import wave

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asset_reuse  # noqa: E402  #3161
import bestiary_greet  # #3183
import patio_glass_runtime as patio
import player_parts as pp
import sign_font
import river_fishing_input as inputs
import santa_life  # #3239
import santa_hand  # #3239: the gifts in BPC_LundenHand and its shared E
from build_interaction import GRAB_MIN, visibility_pick
import avatar_life  # (santa_life's FnExpr)
from build_drawings import ensure_asset
from build_network_peers import local_value
from build_pilot_doors import blueprint

FOLDER = "/Game/Lunden/Generated/ChristmasEve"  # not Generated/Santa: on Windows that is the zone `santa` folder import_world.py clears
PATH = FOLDER + "/BP_LundenSanta"
WIDGET = FOLDER + "/WBP_LundenSantaPrompt"
TEXT = FOLDER + "/M_LundenSantaText"
LAUGH = FOLDER + "/SW_LundenSantaLaugh"
ZONE_LEVEL = "/Game/Lunden/Generated/santa/Level_santa"
TV = "/Game/Lunden/Generated/LoungeTV/BP_LundenLoungeTV"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
TV_REACH = 330.0  # cm, build_lounge_tv.USE_REACH (E on the set)
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT_FILE = REPO / "tools/unreal-engine/santa-contract.json"
TAG, PART = "santa:l1007", "santa:part"
STAMP = "Lunden.Santa"
ME = pp.class_path(PATH) + ":"
TVC = pp.class_path(TV)
TVF = TVC + ":"
UMG = "/Script/UMG."
ASSETS, MEL = u.EditorAssetLibrary, u.MaterialEditingLibrary
SLOTS = santa_hand.SLOTS  # gifts the game can hand out in one session (*guess*: the web has no limit; each greeting gives one)
KINDS = ("wrapped",)  # + the pool, in the contract's order
SETTLE = .25
TINY = 1e-6
MESSAGE_S = 3.0      # s a message stays under the crosshair (the web's badge; *guess*)
SPEECH_UP = 42.0     # cm over the head where the bubble stands (greet.js: 0.42 × f.s over f.head, s = 1)
BUBBLE_SIZE, BUBBLE_CHARS, BUBBLE_LINE = 7.0, 9, 9.0  # cm letters, characters ("HO HO HO"), line (*guess*: about the web bubble's size at a step)
RATE = 48000
SAVE_LIB = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE_CLASS = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAPS = "/Script/Engine.BlueprintMapLibrary:"
SAVE_KEY = "l1007.santa.gift."  # + slot + "." + field, in KitchenValues (Återställ hemmet clears them, as the web's reset)
SAVE_FIELDS = ("used", "opened", "kind")  # (#3239: where it lies and whether it is in the hand: BPC_LundenHand's save)
FUNCTIONS = ("LifeTick", "SaveSips", "InputAllowed", "ClearSight", "ReadClock", "PlayerBlocks", "SaveGifts", "RestoreGifts", "ApplyState", "SeatTick", "AimBox", "AimSanta", "AimGift", "FindSurface", "ShowSlot", "HandTick",
             "BookGreet", "Greet", "Give", "Open", "Place", "TakeGift", "HoldTick", "TvTick", "AimTv", "WatchClip", "ShowLine", "Say", "TickSanta")


def contract():
    return json.loads(CONTRACT_FILE.read_text(encoding="utf-8"))


def rows():
    m = json.loads((PROJECT / "Import/measurements.json").read_text(encoding="utf-8"))
    s = m["interaction"].get("santa")
    if not s:
        raise RuntimeError("measurements.json has no interaction.santa: export with the zone l1007 (#2710)")
    return s


def source(path):
    return Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")


def signature(spec):
    digest = hashlib.sha256(source(__file__).encode())
    for path in (CONTRACT_FILE, pp.__file__, inputs.__file__, bestiary_greet.__file__, santa_life.__file__, avatar_life.__file__, santa_hand.__file__):
        digest.update(source(path).encode())
    digest.update(json.dumps(spec, sort_keys=True).encode())
    stamp = PROJECT / "Content/Lunden/Generated/santa/import-stamp.json"
    if stamp.is_file():
        digest.update(stamp.read_bytes())
    return digest.hexdigest()


def save(asset, stamp):
    ASSETS.set_metadata_tag(asset, STAMP, stamp)
    if not ASSETS.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + asset.get_path_name())


# the laugh ------------------------------------------------------------------------------------------------------------------

def laugh_samples(L):
    """src/audio.js santaLaugh, offline: per beat a triangle sweep (exponential pitch and gain ramps to 0.0001 over the
    beat), its third harmonic, and white noise through a Web Audio bandpass (RBJ, peak 0 dB) with a linear attack and an
    exponential decay, all times SANTA.laugh.gain. Seeded noise: the same bytes every build."""
    rng = random.Random(2710)
    total = (L["beats"] - 1) * L["gap"] + L["duration"] + .05
    n = int(total * RATE)
    out = [0.0] * n

    def ramp(a, b, frac):  # (exponentialRampToValueAtTime)
        return a * (b / a) ** frac

    for i in range(L["beats"]):
        t0, hz = i * L["gap"], L["hz"] * (1 - i * L["drop"])
        start, count = int(t0 * RATE), int(L["duration"] * RATE)
        for spec, shape in ((L["base"], "triangle"), (L["harmonic"], "sine")):
            f0 = hz * (spec.get("from", 1))
            f1 = hz * spec["to"]
            phase = 0.0
            for k in range(count):
                frac = k / count
                phase += ramp(f0, f1, frac) / RATE
                x = phase % 1.0
                wave_ = (4 * abs(x - .5) - 1) if shape == "triangle" else math.sin(2 * math.pi * phase)
                out[start + k] += wave_ * spec["gain"] * (1e-4 / spec["gain"]) ** frac  # (exponentialRampToValueAtTime(0.0001))
        N = L["noise"]
        w0 = 2 * math.pi * N["freq"] / RATE
        alpha = math.sin(w0) / (2 * N["q"])
        b0, b1, b2, a0, a1, a2 = alpha, 0.0, -alpha, 1 + alpha, -2 * math.cos(w0), 1 - alpha
        x1 = x2 = y1 = y2 = 0.0
        attack = int(N["attack"] * RATE)
        for k in range(count):
            x0 = rng.uniform(-1, 1)
            y0 = (b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0
            x2, x1, y2, y1 = x1, x0, y1, y0
            g = N["gain"] * k / attack if k < attack else N["gain"] * (1e-4 / N["gain"]) ** ((k - attack) / max(1, count - attack))
            out[start + k] += y0 * g
    return [v * L["gain"] for v in out]


def laugh_wave(C, stamp):
    samples = laugh_samples(C["laugh"])
    path = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())) / "SantaLaugh2710.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", max(-32767, min(32767, int(v * 32767)))) for v in samples))
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(path))
    task.set_editor_property("destination_path", FOLDER)
    task.set_editor_property("destination_name", LAUGH.rsplit("/", 1)[1])
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", False)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = u.load_asset(LAUGH)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError("Could not import the laugh")
    save(sound, stamp)
    return sound, len(samples) / RATE


def text_material(stamp):
    """Words that glow over the figure (the engine's TextRender material made unlit, as build_new_year.py)."""
    m = asset_reuse.unlit_text_material(TEXT)  # #3161: kept in place, not deleted (Level_l1007_interaction uses it)
    save(m, stamp)
    return m


def srgb(c):
    v = c / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def prompt_widget(stamp):
    """index.html #prompt under the crosshair (as slide_ride.py's)."""
    bp = ensure_asset(WIDGET, u.WidgetBlueprint, u.WidgetBlueprintFactory())
    lookup = u.EditorUtilityLibrary.find_source_widget_by_name
    add = u.EditorUtilityLibrary.add_source_widget
    if not lookup(bp, "Line"):
        add(bp, u.CanvasPanel, "Root", "")
        add(bp, u.Border, "Panel", "Root")
        box = add(bp, u.InvalidationBox, "Line", "Panel")
        box.set_editor_property("can_cache", False)
        add(bp, u.TextBlock, "LineText", "Line")
    slot = lookup(bp, "Panel").get_editor_property("slot")
    slot.set_anchors(u.Anchors(minimum=u.Vector2D(.5, .5), maximum=u.Vector2D(.5, .5)))
    slot.set_alignment(u.Vector2D(.5, 0))
    slot.set_position(u.Vector2D(0, 36))
    slot.set_auto_size(True)
    panel = lookup(bp, "Panel")
    panel.set_padding(u.Margin(10, 4, 10, 4))
    panel.set_brush_color(u.LinearColor(srgb(20), srgb(35), srgb(45), .75))
    text = lookup(bp, "LineText")
    font = text.get_editor_property("font")
    font.set_editor_property("size", 14)
    text.set_editor_property("font", font)
    text.set_editor_property("justification", u.TextJustify.CENTER)
    text.set_color_and_opacity(u.SlateColor(specified_color=u.LinearColor(1, 1, 1, 1)))
    editor = pp.GRAPH.get_graph_editor_by_name(bp, "SetLine") if "SetLine" in map(str, pp.BP.list_graph_names(bp)) else None
    if editor:
        entry = next(node for node in editor.list_all_nodes() if node.get_class().get_name() == "K2Node_FunctionEntry")
        editor.remove_nodes([node for node in editor.list_all_nodes() if node != entry])
        g = pp.Graph(editor, pp.out(entry, "then"), bp)
        p = {"Text": pp.out(entry, "Text")}
    else:
        g, p = pp.function(bp, "SetLine", [("Text", pp.STRING)])
    label = g.cast(g.pure(UMG + "ContentWidget:GetContent", g.get("Line")), ["CastToTextBlock"], u.TextBlock.static_class())
    g.run(UMG + "TextBlock:SetText", label, InText=g.pure("KismetTextLibrary:Conv_StringToText", InString=p["Text"]))
    pp.compiled(bp)
    save(bp, stamp)
    return bp


# graph helpers -------------------------------------------------------------------------------------------------------------

def num(g, a, op, b):
    return g.op(op + "_DoubleDouble", A=a, B=b)


def add(g, a, b):
    return g.op("Add_DoubleDouble", A=a, B=b)


def mul(g, a, b):
    return g.op("Multiply_DoubleDouble", A=a, B=b)


def ieq(g, a, b):
    return g.op("EqualEqual_IntInt", A=a, B=b)


def both(g, *values):
    result = values[0]
    for v in values[1:]:
        result = g.op("BooleanAND", A=result, B=v)
    return result


def not_(g, v):
    return g.op("Not_PreBool", A=v)


def join(g, other):
    node = g.g.add_branch_node()
    pp.feed(node, "Condition", True)
    g.step(node)
    pp.link(other.exec, pp.inp(node, "execute"))


def set_item(g, array, index, value):
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get(array), Index=index, Item=value, bSizeToFit=True)


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return pp.out(node, "X"), pp.out(node, "Y"), pp.out(node, "Z")


def pressed(g, keys):
    pc = inputs.controller(g)
    result = None
    for key in keys:
        down = g.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key=key)
        result = down if result is None else g.op("BooleanOR", A=result, B=down)
    return result


def settled(g):
    return num(g, g.op("Subtract_DoubleDouble", A=inputs.game_time(g), B=g.get("SwitchedAt")), "Greater", SETTLE)


def camera(g):
    return g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)


# graphs --------------------------------------------------------------------------------------------------------------------

def read_clock(bp, C):
    """ReadClock() -> Ok: santaState at the Sky's civil date and hour (1 sitting, 2 sleeping, 0 away)."""
    g, _ = pp.function(bp, "ReadClock", [], [("Ok", pp.BOOL)])
    sky = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=sky)), 300).ret(Ok=False)
    sky = g.cast(sky, ("CastToActor",), u.Actor.static_class(), u.load_class(None, SKY))
    S = C["schedule"]
    month, day = g.get("Month", SKY, sky), g.get("Day", SKY, sky)
    hour = local_value(g, "H", pp.REAL, g.get("Hour", SKY, sky))
    eve = both(g, ieq(g, month, S["month"]), ieq(g, day, S["date"]))
    sitting = both(g, eve, num(g, hour, "GreaterEqual", S["arrives"]), num(g, hour, "Less", S["sleeps"]))
    sleeping = both(g, eve, num(g, hour, "GreaterEqual", S["sleeps"]), num(g, hour, "Less", S["leaves"]))
    raw = local_value(g, "Raw", pp.INT, g.op("SelectInt", A=1, B=g.op("SelectInt", A=2, B=0, bPickA=sleeping), bPickA=sitting))
    # (Santa.update: away while the player rests on the sofa he would sleep on, or on the seat he would sit on)
    blocked = local_value(g, "Blocked", pp.BOOL, pp.out(g.node_of(ME + "PlayerBlocks", State=raw), "Yes"))
    g.set("PlayerBlocked", blocked)
    # src/santa.js parents the visitor to the sofa. Hiding it interrupts
    # a greeting and removes the visitor's body, text and geometric aim.
    off = g.pure("Actor:ActorHasTag", inputs.controller(g), Tag="lunden:furniture-off")
    g.set("StateNow", g.op("SelectInt", A=0, B=raw, bPickA=g.op("BooleanOR", A=blocked, B=off)))
    g.set("CivilHour", hour)
    year = g.get("Year", SKY, sky)
    g.set("CivilDate", g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=year, B=10000),
                             B=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=month, B=100), B=day)))
    g.ret(Ok=True)


def apply_state(bp):
    """ApplyState(): Santa.update on a change of state: the pose shown, the greeting dropped, the clock of the pose reset."""
    g, _ = pp.function(bp, "ApplyState")
    g.branch(g.op("NotEqual_IntInt", A=g.get("StateNow"), B=g.get("State")))
    g.set("State", g.get("StateNow"))
    g.set("T", 0.0)
    g.set("Delivering", False)
    g.set("Changes", g.op("Add_IntInt", A=g.get("Changes"), B=1))
    g.run("Actor:SetActorHiddenInGame", bNewHidden=ieq(g, g.get("State"), 0))  # #3183: the Djurbok only sees him while here
    g.run("SceneComponent:SetHiddenInGame", g.get("Speech"), NewHidden=True, bPropagateToChildren=False)
    g.run("Actor:SetActorHiddenInGame", g.get("Bubble"), bNewHidden=True)
    # #3239: one figure in both poses (LifeTick places it); the glass is put away while he sleeps
    actor, _, done = g.loop(g.get("Parts"))
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=ieq(g, g.get("State"), 0))
    # #3409: start with a saved NoCollision profile on every part. Only
    # a visible body may take the E trace, never a glass or a walking pawn.
    g.branch(g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("GlassParts"), ItemToFind=actor)))
    visible = g.op("Greater_IntInt", A=g.get("State"), B=0)
    g.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=visible)
    g.branch(visible)
    part = g.cast(g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent"),
                  ["CastToActor"], u.Actor.static_class(), u.StaticMeshComponent.static_class())
    g.run("PrimitiveComponent:SetCollisionEnabled", target=part, NewType="QueryOnly")
    g.run("PrimitiveComponent:SetCollisionResponseToAllChannels", target=part, NewResponse="ECR_Ignore")
    g.run("PrimitiveComponent:SetCollisionResponseToChannel", target=part, Channel="ECC_Visibility", NewResponse="ECR_Block")
    s = g.fork(done, g.y + 300)
    actor, _, _ = s.loop(s.get("GlassParts"))
    s.run("Actor:SetActorHiddenInGame", actor, bNewHidden=s.op("NotEqual_IntInt", A=s.get("State"), B=1))


def seat_tick(bp):
    """SeatTick(): Santa.reserves: his seat while he sits, every seat of the sofa while he sleeps. The web's raycast meets
    him before the sofa he is a child of, so E on him greets; here BPC_LundenRest.PickSpot reads E too (through the
    controller's UseDoor), so the taken seats' aim points are moved out of its reach while he is there, and back when he
    leaves. His seat is the rest spot whose aim point lies in his sitting pick box; the sofa is that spot's item.
    #3116: the taken seats are marked with BPC_LundenRest.SetTaken (src/rest.js `taken`) instead of having their aim
    points moved away, so PickSpot skips them and the HUD says "Upptaget" at the sofa while he sleeps (restTarget's
    `blocked`)."""
    g, _ = pp.function(bp, "SeatTick")
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    rest = inputs.typed_component(g, who, inputs.REST)
    ex, ey, ez = split(g, g.get("PickExtent"))
    radius = local_value(g, "SeatRadius", pp.REAL, g.op("FMax", A=ex, B=ey))
    g.set("SeatSpot", -1)
    base, i, done = g.loop(g.get("SpotAim", inputs.REST, rest))
    cx, cy, cz = split(g, g.get("SitCentre"))
    bx, by, bz = split(g, base)
    flat = g.op("VSize", A=g.op("MakeVector", X=g.op("Subtract_DoubleDouble", A=bx, B=cx), Y=g.op("Subtract_DoubleDouble", A=by, B=cy)))
    g.branch(both(g, ieq(g, g.get("SeatSpot"), -1), num(g, flat, "LessEqual", radius),
                  num(g, g.op("Abs", A=g.op("Subtract_DoubleDouble", A=bz, B=cz)), "LessEqual", ez)))
    g.set("SeatSpot", i)
    g.set("SofaItem", g.item(g.get("SpotItem", inputs.REST, rest), i))
    s = g.fork(done, g.y + 600)
    rest2 = inputs.typed_component(s, inputs.pawn(s), inputs.REST)
    _, i, _ = s.loop(s.get("SpotAim", inputs.REST, rest2))
    # (only the sofa's spots)
    s.branch(both(s, s.pure("KismetStringLibrary:EqualEqual_StrStr", A=s.item(s.get("SpotItem", inputs.REST, rest2), i), B=s.get("SofaItem")),
                  s.pure("KismetStringLibrary:NotEqual_StrStr", A=s.get("SofaItem"), B="")))
    moved = s.pure("KismetArrayLibrary:Array_Contains", TargetArray=s.get("TakenSpots", inputs.REST, rest2), ItemToFind=i)
    mine = both(s, ieq(s, s.get("State"), 1), ieq(s, i, s.get("SeatSpot")))
    want = local_value(s, "SeatTaken", pp.BOOL, s.op("BooleanOR", A=mine, B=ieq(s, s.get("State"), 2)))
    s.branch(s.op("NotEqual_BoolBool", A=want, B=moved))
    s.run(inputs.REST + ":SetTaken", target=rest2, Index=i, Taken=want)
    s.set("SeatsMoved", s.op("Add_IntInt", A=s.get("SeatsMoved"), B=s.op("SelectInt", A=1, B=-1, bPickA=want)))


def player_blocks(bp):
    """PlayerBlocks(State) -> Yes: Santa.update's `rest.target === sofa` rule: the player rests on the sofa while he would
    sleep, or on his seat while he would sit."""
    g, p = pp.function(bp, "PlayerBlocks", [("State", pp.INT)], [("Yes", pp.BOOL)])
    g.fork(g.branch(g.op("Greater_IntInt", A=p["State"], B=0)), 300).ret(Yes=False)
    who = inputs.pawn(g)
    g.fork(g.branch(inputs.valid(g, who)), 300).ret(Yes=False)
    rest = inputs.typed_component(g, who, inputs.REST)
    g.fork(g.branch(inputs.valid(g, rest)), 300).ret(Yes=False)
    spot = local_value(g, "RestSpot", pp.INT, g.get("Spot", inputs.REST, rest))
    g.fork(g.branch(both(g, g.op("GreaterEqual_IntInt", A=spot, B=0),
                         g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.get("SofaItem"), B=""))), 300).ret(Yes=False)
    item = g.item(g.get("SpotItem", inputs.REST, rest), spot)
    on_sofa = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=item, B=g.get("SofaItem"))
    g.ret(Yes=both(g, on_sofa, g.op("BooleanOR", A=ieq(g, p["State"], 2), B=ieq(g, spot, g.get("SeatSpot")))))


def save_key(g, slot, field):
    return g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A=SAVE_KEY,
                  B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=slot)), B="." + field)


def load_save(g):
    sg = u.load_class(None, SAVE_CLASS)
    return local_value(g, "Saved", pp.BP.get_object_reference_type(sg), g.pure(SAVE_LIB + ":LoadSave", result="Save"))


def save_gifts(bp):
    """SaveGifts(): christmasGifts.saveState into the profile's KitchenValues, at every change of a gift."""
    g, _ = pp.function(bp, "SaveGifts")
    g.branch(g.get("Loaded"))
    saved = load_save(g)
    g.branch(inputs.valid(g, saved))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("PlayerId", SAVE_CLASS, saved), B=g.get("Profile")))
    used, i, done = g.loop(g.get("SlotUsed"))
    flag = lambda v: g.op("SelectFloat", A=1.0, B=0.0, bPickA=v)  # noqa: E731
    values = {"used": flag(used), "opened": flag(g.item(g.get("SlotOpened"), i)),
              "kind": g.op("Conv_IntToDouble", InInt=g.item(g.get("SlotKind"), i))}
    for field in SAVE_FIELDS:
        g.run(MAPS + "Map_Add", TargetMap=g.get("KitchenValues", SAVE_CLASS, saved), Key=save_key(g, i, field), Value=values[field])
    t = g.fork(done, g.y + 600)
    t.run(SAVE_LIB + ":WriteSave", Save=saved)
    t.set("Saves", t.op("Add_IntInt", A=t.get("Saves"), B=1))


def restore_gifts(bp):
    """RestoreGifts(): christmasGifts.loadState: which slots hold a gift, opened or not, and its toy. Where each lies and the
    one in the hand come back with BPC_LundenHand's own save (#3239: the gifts are its carry items)."""
    g, _ = pp.function(bp, "RestoreGifts")
    g.set("Loaded", True)
    saved = load_save(g)
    g.branch(inputs.valid(g, saved))
    g.set("Profile", g.get("PlayerId", SAVE_CLASS, saved))
    santa_life.restore_sips(g, saved, SAVE_CLASS, MAPS)  # #3239: Santa.loadState
    _, i, done = g.loop(g.get("SlotUsed"))

    def field(name):
        return pp.out(g.node_of(MAPS + "Map_Find", TargetMap=g.get("KitchenValues", SAVE_CLASS, saved), Key=save_key(g, i, name)), "Value")

    g.branch(num(g, field("used"), "Greater", .5))
    kind = local_value(g, "Kind", pp.INT, g.op("Round", A=field("kind")))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=kind, B=1),
                  g.op("LessEqual_IntInt", A=kind, B=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("ToyNames")))))
    set_item(g, "SlotUsed", i, True)
    set_item(g, "SlotKind", i, kind)
    set_item(g, "SlotOpened", i, num(g, field("opened"), "Greater", .5))
    g.set("Restored", g.op("Add_IntInt", A=g.get("Restored"), B=1))
    g.run(ME + "ShowSlot", Slot=i)


def aim_box(bp):
    """AimBox(Centre, Extent, Yaw) -> Hit, Along: the view ray enters the box within the reach with clear sight."""
    g, p = pp.function(bp, "AimBox", [("Centre", pp.VEC), ("Extent", pp.VEC), ("Yaw", pp.REAL)], [("Hit", pp.BOOL), ("Along", pp.REAL)])
    eye, ray = inputs.eye(g), inputs.forward(g)
    turn = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=p["Yaw"])
    o = split(g, g.op("LessLess_VectorRotator", A=g.op("Subtract_VectorVector", A=eye, B=p["Centre"]), B=turn))
    d = split(g, g.op("LessLess_VectorRotator", A=ray, B=turn))
    h = split(g, p["Extent"])
    enter = leave = None
    for oi, di, hi in zip(o, d, h):
        safe = g.op("SelectFloat", A=di, B=TINY, bPickA=num(g, g.op("Abs", A=di), "Greater", TINY))
        t1 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=mul(g, hi, -1), B=oi), B=safe)
        t2 = g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=hi, B=oi), B=safe)
        lo, hi_ = g.op("FMin", A=t1, B=t2), g.op("FMax", A=t1, B=t2)
        enter = lo if enter is None else g.op("FMax", A=enter, B=lo)
        leave = hi_ if leave is None else g.op("FMin", A=leave, B=hi_)
    along = local_value(g, "Dist", pp.REAL, g.op("FMax", A=enter, B=0))
    hit = both(g, num(g, enter, "LessEqual", leave), num(g, leave, "GreaterEqual", 0), num(g, along, "LessEqual", g.get("Reach")))
    g.fork(g.branch(hit), g.y + 300).ret(Hit=False, Along=along)
    point = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=ray, B=along))
    g.ret(Hit=pp.out(g.node_of(ME + "ClearSight", From=eye, To=point), "Clear"), Along=along)


def aim_santa(bp):
    g, _ = pp.function(bp, "AimSanta", [], [("Hit", pp.BOOL)])
    g.fork(g.branch(g.op("Greater_IntInt", A=g.get("State"), B=0)), 300).ret(Hit=False)
    sleeping = ieq(g, g.get("State"), 2)
    node = g.node_of(ME + "AimBox", Centre=g.op("SelectVector", A=g.get("SleepCentre"), B=g.get("SitCentre"), bPickA=sleeping),
                     Extent=g.get("PickExtent"), Yaw=g.get("PickYaw"))
    g.ret(Hit=pp.out(node, "Hit"))


def show_slot(bp, parts_per_slot):
    """ShowSlot(Slot): the slot's wrapped parcel until opened, then its toy; nothing while the slot is unused."""
    g, p = pp.function(bp, "ShowSlot", [("Slot", pp.INT)])
    s = p["Slot"]
    used, opened, kind = g.item(g.get("SlotUsed"), s), g.item(g.get("SlotOpened"), s), g.item(g.get("SlotKind"), s)
    k, _ = g.count(0, parts_per_slot - 1)
    part_kind = g.item(g.get("PartKind"), k)
    shown = both(g, used, g.op("BooleanOR", A=both(g, ieq(g, part_kind, 0), not_(g, opened)), B=both(g, opened, ieq(g, part_kind, kind))))
    # HandTick redraws every used slot each frame, even after the menu hid its anchor.
    off = g.pure("Actor:ActorHasTag", inputs.controller(g), Tag="lunden:furniture-off")
    shown = both(g, shown, not_(g, off))
    actor = g.item(g.get("GiftParts"), g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=s, B=parts_per_slot), B=k))
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=not_(g, shown))


def say(bp):
    g, p = pp.function(bp, "Say", [("Words", pp.STRING)])
    g.set("Message", p["Words"])
    g.set("MessageUntil", add(g, inputs.game_time(g), MESSAGE_S))


def greet(bp, C, R):
    """Greet(): main.js santa.onInteract: the words over his head, then (TickSanta) the laugh and the gift."""
    g, _ = pp.function(bp, "Greet")
    g.branch(not_(g, g.get("Delivering")))
    words = R["greeting"]["words"]
    g.run("TextRenderComponent:K2_SetText", g.get("Speech"),
          Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.op("SelectString", A=words[0], B=words[1],
                                                                                bPickA=num(g, g.op("RandomFloat"), "Less", .5))))
    g.run("SceneComponent:SetHiddenInGame", g.get("Speech"), NewHidden=False, bPropagateToChildren=False)
    g.run("Actor:SetActorHiddenInGame", g.get("Bubble"), bNewHidden=False)
    g.set("Delivering", True)
    g.set("Delivery", float(C["greeting"]["seconds"]))
    g.set("Laughed", False)
    g.set("Greeted", g.op("Add_IntInt", A=g.get("Greeted"), B=1))
    g.run(pp.class_path(PATH) + ":BookGreet")  # #3183: src/santa.js discoverCreature


def hand(g):
    return inputs.typed_component(g, inputs.pawn(g), inputs.HAND)


def give(bp, C, R, parts_per_slot):
    """Give(): christmasGifts.give: with anything in the hand (handBusy) the web's words; else a wrapped parcel with a toy
    drawn once, its home on the floor SANTA_GIFTS.handReach ahead, taken straight into the hand (#3239: BPC_LundenHand's
    TakeThing; it is one of the hand's carry items from then on)."""
    K = santa_hand.row()
    g, _ = pp.function(bp, "Give")
    # A greeting may have started before the toggle. Do not spend a slot
    # or put an invisible parcel in the hand. A new greeting can give it later.
    g.branch(not_(g, g.pure("Actor:ActorHasTag", inputs.controller(g), Tag="lunden:furniture-off")))
    h = local_value(g, "Hand", pp.BP.get_object_reference_type(u.load_class(None, inputs.HAND)), hand(g))
    hand_free = pp.out(g.node_of(ME + "InputAllowed", CheckHandUse=False), "Allowed")
    busy = g.fork(g.branch(both(g, hand_free, g.op("Less_IntInt", A=g.get("Held", inputs.HAND, h), B=0),
                                not_(g, g.get("SheetHeld", inputs.HAND, h)))), g.y + 300)  # (#2340: handBusy())
    busy.run(ME + "Say", Words=C["gifts"]["words"]["busy"])
    g.set("Free", -1)
    used, i, done = g.loop(g.get("SlotUsed"))
    g.branch(both(g, not_(g, used), ieq(g, g.get("Free"), -1)))
    g.set("Free", i)
    t = g.fork(done, g.y + 400)
    t.branch(t.op("GreaterEqual_IntInt", A=t.get("Free"), B=0))
    slot = t.get("Free")
    # the floor SANTA_GIFTS.handReach ahead of the eye (give: camera position + flat direction × handReach, on the floor)
    eye = inputs.eye(t)
    fx, fy, _ = split(t, inputs.forward(t))
    flat = t.op("Normal", A=t.op("MakeVector", X=fx, Y=fy), Tolerance=0.0001)
    ahead = t.op("Add_VectorVector", A=eye, B=t.op("Multiply_VectorFloat", A=flat, B=t.pure("KismetSystemLibrary:MakeLiteralDouble", Value=float(K["homeAhead"]))))
    trace = t.node_of("KismetSystemLibrary:LineTraceSingle", Start=ahead, End=t.op("Subtract_VectorVector", A=ahead, B=t.op("MakeVector", Z=400.0)),
                      TraceChannel="TraceTypeQuery1", bTraceComplex=True, DrawDebugType="None", bIgnoreSelf=True)
    hit = t.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    _, _, hz = split(t, pp.out(hit, "ImpactPoint"))
    ax, ay, az = split(t, ahead)
    floor = t.op("SelectFloat", A=hz, B=t.op("Subtract_DoubleDouble", A=az, B=170.0), bPickA=pp.out(trace, "ReturnValue"))
    home = t.op("MakeVector", X=ax, Y=ay, Z=t.op("Add_DoubleDouble", A=floor, B=float(K["floorLift"])))
    anchor = t.item(t.get("GiftAnchors"), slot)
    t.run("Actor:K2_SetActorLocationAndRotation", anchor, NewLocation=home, NewRotation=t.op("MakeRotator", Roll=0, Pitch=0, Yaw=0),
          bSweep=False, bTeleport=True)
    index = local_value(t, "Item", pp.INT, t.pure("KismetArrayLibrary:Array_Find", TargetArray=t.get("ItemTags", inputs.HAND, h),
                                                   ItemToFind=t.pure("KismetStringLibrary:Conv_StringToName", InString=t.pure(
                                                       "KismetStringLibrary:Concat_StrStr", A=santa_hand.ITEM, B=t.pure("KismetStringLibrary:Conv_IntToString", InInt=slot)))))
    t.branch(t.op("GreaterEqual_IntInt", A=index, B=0))
    for array, value in (("HomeLocation", home), ("HomeRotation", t.op("MakeRotator", Roll=0, Pitch=0, Yaw=0)), ("HomeKnown", True)):
        t.run("KismetArrayLibrary:Array_Set", TargetArray=t.get(array, inputs.HAND, h), Index=index, Item=value, bSizeToFit=False)
    set_item(t, "SlotUsed", slot, True)
    set_item(t, "SlotOpened", slot, False)
    set_item(t, "SlotKind", slot, t.op("RandomIntegerInRange", Min=1, Max=len(C["gifts"]["pool"])))
    took = t.node_of(inputs.HAND + ":TakeThing", h, Thing=anchor, Box=t.item(t.get("GiftBoxes"), slot), Index=index)
    refused = t.fork(t.branch(pp.out(took, "Taken")), t.y + 300)
    set_item(refused, "SlotUsed", refused.get("Free"), False)
    refused.run(ME + "Say", Words=C["gifts"]["words"]["busy"])
    t.set("Given", t.op("Add_IntInt", A=t.get("Given"), B=1))
    t.run(ME + "HandTick")
    t.run(ME + "SaveGifts")


def open_gift(bp, R):
    """Open(): ChristmasGift.onUse: the parcel becomes the toy drawn at receipt; "Du fick <name>!"."""
    g, _ = pp.function(bp, "Open")
    held = g.get("Held")
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=held, B=0), not_(g, g.item(g.get("SlotOpened"), held))))
    set_item(g, "SlotOpened", held, True)
    g.run(ME + "ShowSlot", Slot=held)
    name = g.item(g.get("ToyNames"), g.op("Subtract_IntInt", A=g.item(g.get("SlotKind"), held), B=1))
    g.run(ME + "Say", Words=g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Concat_StrStr", A="Du fick ", B=name), B="!"))
    g.set("Opened", g.op("Add_IntInt", A=g.get("Opened"), B=1))
    g.run(ME + "SaveGifts")


def hand_tick(bp, parts_per_slot):
    """HandTick(): the gifts as BPC_LundenHand has them (#3239): Held is the slot of the gift in the hand; a gift that leaves
    the hand is counted as put down and saved; each used slot shows its parcel or toy (the hand shows all of a thing's
    parts when it takes it)."""
    g, _ = pp.function(bp, "HandTick")
    h = hand(g)
    g.branch(inputs.valid(g, h))
    g.set("Free", -1)
    anchor, i, done = g.loop(g.get("GiftAnchors"))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=g.get("Held", inputs.HAND, h), B=0),
                  g.op("EqualEqual_ObjectObject", A=g.get("HeldActor", inputs.HAND, h), B=anchor)))
    g.set("Free", i)
    t = g.fork(done, g.y + 400)
    was = local_value(t, "WasHeld", pp.INT, t.get("Held"))
    t.set("Held", t.get("Free"))
    _, i2, shown = t.loop(t.get("SlotUsed"))
    set_item(t, "SlotPlaced", i2, both(t, t.item(t.get("SlotUsed"), i2), t.op("NotEqual_IntInt", A=i2, B=t.get("Held"))))
    t.run("KismetArrayLibrary:Array_Set", TargetArray=t.get("GiftOpened", inputs.HAND, h), Index=i2, Item=t.item(t.get("SlotOpened"), i2), bSizeToFit=False)  # #3097: gift_stack.py
    used = t.branch(t.item(t.get("SlotUsed"), i2))
    t.run(ME + "ShowSlot", Slot=i2)
    e = t.fork(shown, t.y + 400)
    e.branch(both(e, e.op("GreaterEqual_IntInt", A=was, B=0), e.op("NotEqual_IntInt", A=was, B=e.get("Held"))))
    e.set("Placed", e.op("Add_IntInt", A=e.get("Placed"), B=1))
    e.run(ME + "SaveGifts")


def tv_tick(bp, C):
    """TvTick(): SantaTV: locked while he is there (switched on, switched straight back on), the clip through the TV's film
    path with the web's words under the screen; afterwards its power and programme back."""
    g, _ = pp.function(bp, "TvTick")
    tv = g.get("Tv")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=tv))
    # #3409: SantaTV is unavailable with the furniture off.
    off = g.pure("Actor:ActorHasTag", inputs.controller(g), Tag="lunden:furniture-off")
    locked = both(g, g.op("Greater_IntInt", A=g.get("State"), B=0), not_(g, off))
    W = C["tv"]["words"]
    # the end of the visit: everything back
    stop = g.fork(g.branch(locked), g.y + 300)
    stop.branch(stop.get("TvLocked"))
    stop.set("TvLocked", False)
    t = stop.get("Tv")
    stop.set("SantaHeld", False, TVC, t)
    stop.run("TextRenderComponent:K2_SetText", stop.get("Caption", TVC, t), Value=stop.pure("KismetTextLibrary:Conv_StringToText", InString=""))
    back = stop.fork(stop.branch(both(stop, not_(stop, stop.get("TvWasOn")), stop.get("Powered", TVC, t))), stop.y + 300)
    stop.run(TVF + "Toggle", t)
    join(stop, back)
    stop.set("Channel", stop.get("TvChannel"), TVC, t)
    stop.run(TVF + "RefreshScreen", t)
    # the start of the visit
    started = g.fork(g.branch(not_(g, g.get("TvLocked"))), g.y + 600)
    g.set("TvLocked", True)
    g.set("SantaHeld", True, TVC, tv)
    g.set("TvWasOn", g.get("Powered", TVC, tv))
    g.set("TvChannel", g.get("Channel", TVC, tv))
    g.set("TvStarts", g.op("Add_IntInt", A=g.get("TvStarts"), B=1))
    off = g.fork(g.branch(not_(g, g.get("Powered", TVC, tv))), g.y + 300)
    g.run(TVF + "Toggle", tv)
    join(g, off)
    noask = g.fork(g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=g.get("Bridge", TVC, tv), B="")), g.y + 300)
    g.run(TVF + "FilmAsk", tv, Id=C["tv"]["video"])
    join(g, noask)
    join(g, started)
    # every frame of the visit: on, the clip on the screen, the words
    refused = g.fork(g.branch(g.get("Powered", TVC, tv)), g.y + 300)
    refused.run(TVF + "Toggle", refused.get("Tv"))
    refused.set("Refusals", refused.op("Add_IntInt", A=refused.get("Refusals"), B=1))
    join(g, refused)
    dynamic = g.get("Dynamic", TVC, tv)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=dynamic))
    g.run("PrimitiveComponent:SetMaterial", g.get("Screen", TVC, tv), ElementIndex=g.get("ScreenSlot", TVC, tv), Material=dynamic)
    state = g.get("FilmState", TVC, tv)
    thumb = g.get("Thumb", TVC, tv)
    shown = both(g, ieq(g, state, 1), g.pure("KismetSystemLibrary:IsValid", Object=thumb))
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", dynamic, ParameterName="Film", Value=1.0)
    g.run("MaterialInstanceDynamic:SetScalarParameterValue", dynamic, ParameterName="HasThumb", Value=g.op("SelectFloat", A=1, B=0, bPickA=shown))
    pic = g.fork(g.branch(shown), g.y + 300)
    g.run("MaterialInstanceDynamic:SetTextureParameterValue", dynamic, ParameterName="Thumb", Value=thumb)
    join(g, pic)
    no_bridge = g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("Bridge", TVC, tv), B="")
    title = g.get("FilmTitle", TVC, tv)
    ok_words = g.op("SelectString", A=C["tv"]["title"], B=title, bPickA=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=title, B=""))
    words = g.op("SelectString", A=W["unloadable"], B=g.op("SelectString", A=ok_words, B=g.op("SelectString", A=W["failed"], B=W["loading"],
                 bPickA=ieq(g, state, 2)), bPickA=ieq(g, state, 1)), bPickA=no_bridge)
    g.set("TvWords", words)
    g.run("TextRenderComponent:K2_SetText", g.get("Caption", TVC, tv), Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))
    light, _, _ = g.loop(g.get("Lights", TVC, tv))
    g.run("SceneComponent:SetVisibility", light, bNewVisibility=False, bPropagateToChildren=False)


def aim_tv(bp):
    """AimTv() -> Hit: the locked living-room TV is under the crosshair within the set's own E reach, with empty hands
    (the TV's Aimed, which also rules out menus, measuring and furniture editing)."""
    g, _ = pp.function(bp, "AimTv", outputs=[("Hit", pp.BOOL)])
    g.branch(both(g, g.get("TvLocked"), g.pure("KismetSystemLibrary:IsValid", Object=g.get("Tv"))))
    g.ret(Hit=g.pure(TVF + "Aimed", target=g.get("Tv"), result="Hit", Reach=TV_REACH, Remote=False))


def watch_clip(bp, C):
    """WatchClip(): the clip in the player's browser at santaTvPosition(Date.now()) (LastLink and Watches are what a test
    reads; NoBrowser keeps the test from opening a window)."""
    W = C["tv"]["watch"]
    g, _ = pp.function(bp, "WatchClip")
    epoch = g.op("MakeDateTime", Year=1970, Month=1, Day=1)
    now = g.pure("KismetMathLibrary:GetTotalSeconds", A=g.op("Subtract_DateTimeDateTime", A=g.op("UtcNow"), B=epoch))
    length = float(W["seconds"])
    at = mul(g, g.op("Fraction", A=g.op("Divide_DoubleDouble", A=now, B=length)), length)
    seconds = g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.op("FTrunc", A=at))
    link = g.pure("KismetStringLibrary:Concat_StrStr", A=W["url"] + C["tv"]["video"] + "&t=", B=seconds)
    g.set("LastLink", g.pure("KismetStringLibrary:Concat_StrStr", A=link, B="s"))
    g.set("Watches", g.op("Add_IntInt", A=g.get("Watches"), B=1))
    g.branch(not_(g, g.get("NoBrowser")))
    g.run("KismetSystemLibrary:LaunchURL", URL=g.get("LastLink"))


def show_line(bp):
    g, p = pp.function(bp, "ShowLine", [("Text", pp.STRING)])
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=p["Text"], B=g.get("LastLine")))
    g.set("LastLine", p["Text"])
    once = g.fork(g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Board"))), 600)
    widget = once.named("UserInterface|CreateWidget")
    pp.feed(widget, "Class", pp.class_path(WIDGET))
    pp.feed(widget, "OwningPlayer", inputs.controller(once))
    once.step(widget)
    once.set("Board", pp.out(widget, "ReturnValue"))
    once.run(UMG + "UserWidget:AddToViewport", once.get("Board"), ZOrder=2)
    join(g, once)
    hide = g.fork(g.branch(not_(g, g.pure("KismetStringLibrary:IsEmpty", InString=p["Text"]))), 900)
    hide.run(UMG + "Widget:SetVisibility", hide.get("Board"), InVisibility="Collapsed")
    g.run(UMG + "Widget:SetVisibility", g.get("Board"), InVisibility="HitTestInvisible")
    g.run(pp.class_path(WIDGET) + ":SetLine", g.get("Board"), Text=p["Text"])


def tick(bp, C, R, laugh_s):
    g, p = pp.function(bp, "TickSanta", [("Dt", pp.REAL)])
    kept = g.fork(g.branch(not_(g, g.get("Loaded"))), g.y + 300)
    g.run(ME + "RestoreGifts")
    join(g, kept)
    g.branch(pp.out(g.node_of(ME + "ReadClock"), "Ok"))
    g.run(ME + "ApplyState")
    g.run(ME + "SeatTick")
    g.set("PrevT", g.get("T"))
    g.set("T", add(g, g.get("T"), p["Dt"]))
    g.run(ME + "LifeTick", Dt=p["Dt"])  # #3239
    g.run(ME + "TvTick")
    g.run(ME + "HandTick")
    # the greeting: the laugh at its last SANTA.laugh.seconds, then the gift
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    rest = g.fork(pp.out(seq, "then_1"), g.y + 1600)
    g.branch(g.get("Delivering"))
    g.set("Delivery", g.op("Subtract_DoubleDouble", A=g.get("Delivery"), B=p["Dt"]))
    nolaugh = g.fork(g.branch(both(g, not_(g, g.get("Laughed")), num(g, g.get("Delivery"), "LessEqual", C["greeting"]["laughAtLeft"]))), g.y + 300)
    g.set("Laughed", True)
    g.set("Laughs", g.op("Add_IntInt", A=g.get("Laughs"), B=1))
    g.run("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("LaughSound"), Location=g.get("Head"), VolumeMultiplier=1.0, PitchMultiplier=1.0)
    join(g, nolaugh)
    g.branch(num(g, g.get("Delivery"), "LessEqual", 0))
    g.set("Delivering", False)
    g.run("SceneComponent:SetHiddenInGame", g.get("Speech"), NewHidden=True, bPropagateToChildren=False)
    g.run("Actor:SetActorHiddenInGame", g.get("Bubble"), bNewHidden=True)
    g.run(ME + "Give")
    # then: the words over him, the sleeper's text, the keys and the prompt
    r = rest
    # (#3239: the bubble over his moving head, turned to the visitor; the words ride on its front)
    head = r.get("Head")
    eye = inputs.eye(r)
    over = r.op("Add_VectorVector", A=head, B=r.op("MakeVector", Z=SPEECH_UP))
    face = r.pure("KismetMathLibrary:FindLookAtRotation", Start=over, Target=eye)
    yaw = r.pure("KismetMathLibrary:BreakRotator", InRot=face, result="Yaw")
    r.run("Actor:K2_SetActorLocationAndRotation", r.get("Bubble"), NewLocation=over,
          NewRotation=r.op("MakeRotator", Roll=0, Pitch=0, Yaw=yaw), bSweep=False, bTeleport=True)
    Z = R["sleepText"]
    rise = r.op("Fraction", A=r.op("Divide_DoubleDouble", A=r.get("T"), B=float(Z["seconds"])))  # (Santa.update: (t % textSeconds) / textSeconds)
    r.run("SceneComponent:K2_SetWorldLocationAndRotation", r.get("Zzz"),
          NewLocation=r.op("Add_VectorVector", A=r.get("Head"), B=r.op("MakeVector", Z=add(r, float(Z["overHeadCm"]), mul(r, rise, float(Z["riseCm"]))))),
          NewRotation=r.op("MakeRotator", Roll=0, Pitch=0, Yaw=r.pure("KismetMathLibrary:BreakRotator", InRot=r.pure("KismetMathLibrary:FindLookAtRotation", Start=r.get("Head"), Target=eye), result="Yaw")),
          bSweep=False, bTeleport=True)
    r.run("SceneComponent:SetHiddenInGame", r.get("Zzz"), NewHidden=not_(r, both(r, ieq(r, r.get("State"), 2), not_(r, r.get("Delivering")))), bPropagateToChildren=False)
    # keys (#3239: E comes through BPC_LundenHand's shared use: while E has a use here the claim marker's flag is on, the
    # hand ends the press there and counts it in ClaimUses; the gifts lying about are the hand's own carry items)
    pc = inputs.controller(r)
    aim_santa_ = pp.out(r.node_of(ME + "AimSanta"), "Hit")
    santa_hit = local_value(r, "SantaHit", pp.BOOL, aim_santa_)
    tv_hit = local_value(r, "TvHit", pp.BOOL, pp.out(r.node_of(ME + "AimTv"), "Hit"))
    holding = r.op("GreaterEqual_IntInt", A=r.get("Held"), B=0)
    wrapped_held = both(r, holding, not_(r, r.item(r.get("SlotOpened"), r.op("Max", A=r.get("Held"), B=0))))
    h = local_value(r, "TheHand", pp.BP.get_object_reference_type(u.load_class(None, inputs.HAND)), hand(r))
    r.branch(inputs.valid(r, h))
    hand_empty = both(r, r.op("Less_IntInt", A=r.get("Held", inputs.HAND, h), B=0), not_(r, r.get("SheetHeld", inputs.HAND, h)))
    uses = local_value(r, "Uses", pp.INT, r.get("ClaimUses", inputs.HAND, h))
    pressed_e = both(r, r.op("NotEqual_IntInt", A=uses, B=r.get("SeenUses")),
                     r.op("EqualEqual_ObjectObject", A=r.get("ClaimMarker", inputs.HAND, h), B=r.get("Claim")))
    first = r.op("Less_IntInt", A=r.get("SeenUses"), B=0)
    seq = r.named("Utilities|FlowControl|Sequence")
    r.step(seq, exec_out="then_0")
    noe = r.fork(pp.out(seq, "then_1"), r.y + 1400)
    s = r
    s.branch(both(s, pressed_e, not_(s, first)))
    s.set("SeenUses", uses)
    s.branch(settled(s))  # (one act per press: a press that reaches the hand twice within SETTLE s counts once)
    s.set("SwitchedAt", inputs.game_time(s))
    s.set("HandPresses", s.op("Add_IntInt", A=s.get("HandPresses"), B=1))
    other = s.fork(s.branch(s.get("WasSanta")), s.y + 300)
    s.run(ME + "Greet")
    o = other
    notopen = o.fork(o.branch(o.get("WasWrapped")), o.y + 300)
    o.run(ME + "Open")
    t = notopen
    t.branch(t.get("WasTv"))
    t.run(ME + "WatchClip")
    k = noe
    k.set("SeenUses", uses)
    # what E would do now: the claim for the next press (the hand reads it before this tick)
    k.set("WasSanta", santa_hit)
    k.set("WasWrapped", wrapped_held)
    k.set("WasTv", both(k, tv_hit, hand_empty))
    claim = k.op("BooleanOR", A=k.get("WasSanta"), B=k.op("BooleanOR", A=k.get("WasWrapped"), B=k.get("WasTv")))
    k.run("Actor:SetActorEnableCollision", k.get("Claim"), bNewActorEnableCollision=claim)
    # the right button opens a held parcel (the web's right click: useLabel); the left one is the hand's (put it down)
    right = both(k, wrapped_held, k.pure("PlayerController:WasInputKeyJustPressed", target=pc, Key="RightMouseButton"))
    noright = k.fork(k.branch(right), k.y + 300)
    k.run(ME + "Open")
    join(k, noright)
    # the line under the crosshair: a message, else what E does here
    now = inputs.game_time(k)
    message = num(k, now, "Less", k.get("MessageUntil"))
    line = k.op("SelectString", A=f"{C['tv']['watch']['prompt']} · E", B="", bPickA=k.get("WasTv"))
    line = k.op("SelectString", A=f"{C['gifts']['words']['open']} · E · klicka: lägg ner", B=line, bPickA=wrapped_held)
    line = k.op("SelectString", A=f"{R['greeting']['verb'].capitalize()} {R['greeting']['name']} · E", B=line, bPickA=santa_hit)
    line = k.op("SelectString", A=k.get("Message"), B=line, bPickA=message)
    k.run(ME + "ShowLine", Text=line)


def build_blueprint(C, R, stamp, board, laugh, laugh_s, parts_per_slot, part_kind, body_mat):
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    obj = lambda cls: pp.BP.get_object_reference_type(cls)  # noqa: E731
    tv_class = u.load_class(None, TVC)
    if not tv_class:
        raise RuntimeError("Build the L1007 TVs first (build_lounge_tv.py)")
    text = obj(u.TextRenderComponent.static_class())
    kinds = {
        "Parts": pp.array(inputs.ACTOR), "GlassParts": pp.array(inputs.ACTOR), "SitCentre": pp.VEC, "SleepCentre": pp.VEC,
        "PickExtent": pp.VEC, "PickYaw": pp.REAL, "SitHead": pp.VEC, "SleepHead": pp.VEC, "Reach": pp.REAL, "GiftSize": pp.REAL,
        "GiftAnchors": pp.array(inputs.ACTOR), "GiftParts": pp.array(inputs.ACTOR), "PartKind": pp.array(pp.INT), "ToyNames": pp.array(pp.STRING),
        "SlotUsed": pp.array(pp.BOOL), "SlotOpened": pp.array(pp.BOOL), "SlotPlaced": pp.array(pp.BOOL), "SlotKind": pp.array(pp.INT),
        "Held": pp.INT, "Speech": text, "Zzz": text, "LaughSound": obj(u.SoundBase.static_class()), "Tv": obj(tv_class),
        "Board": pp.BP.get_object_reference_type(board.generated_class()), "LastLine": pp.STRING, "Message": pp.STRING, "MessageUntil": pp.REAL,
        "State": pp.INT, "StateNow": pp.INT, "T": pp.REAL, "CivilHour": pp.REAL, "CivilDate": pp.INT, "Changes": pp.INT,
        "Delivering": pp.BOOL, "Delivery": pp.REAL, "Laughed": pp.BOOL, "Greeted": pp.INT, "Laughs": pp.INT, "Given": pp.INT, "Opened": pp.INT,
        "Placed": pp.INT, "Free": pp.INT, "Best": pp.INT, "BestAlong": pp.REAL, "SwitchedAt": pp.REAL, "Ordered": pp.BOOL,
        "SeatsMoved": pp.INT, "TvLocked": pp.BOOL, "TvWasOn": pp.BOOL, "TvChannel": pp.INT, "TvStarts": pp.INT, "Refusals": pp.INT, "TvWords": pp.STRING,
        "SofaItem": pp.STRING, "SeatSpot": pp.INT, "PlayerBlocked": pp.BOOL, "Loaded": pp.BOOL, "Profile": pp.STRING, "Saves": pp.INT,
        "Restored": pp.INT, "LastLink": pp.STRING, "NoBrowser": pp.BOOL, "Watches": pp.INT,
        "GiftBoxes": pp.array(inputs.ACTOR), "Claim": inputs.ACTOR, "SeenUses": pp.INT, "HandPresses": pp.INT,
        "WasSanta": pp.BOOL, "WasWrapped": pp.BOOL, "WasTv": pp.BOOL,
        # #3239: the living figure (santa_life.py)
        "Figure": inputs.ACTOR, "Torso": inputs.ACTOR, "LeftArm": inputs.ACTOR, "RightArm": inputs.ACTOR, "Glass": inputs.ACTOR,
        "Bubble": inputs.ACTOR, "BodyMesh": obj(u.StaticMeshComponent.static_class()), "BodyBase": obj(u.MaterialInterface.static_class()),
        "BodyMat": obj(u.MaterialInstanceDynamic.static_class()), "SitAt": pp.VEC, "SleepAt": pp.VEC, "SitYaw": pp.REAL, "SleepYaw": pp.REAL,
        "TvGaze": pp.VEC, "Head": pp.VEC, "Sips": pp.INT, "SipsTaken": pp.INT, "VisitDate": pp.INT, "SipInProgress": pp.BOOL,
        **{name: pp.REAL for name in santa_life.VARIABLES},
    }
    pp.variables(bp, kinds)
    for name in ("Parts", "GlassParts", "Figure", "Torso", "LeftArm", "RightArm", "Glass", "Bubble", "BodyMesh", "BodyMat", "Head", "Sips",
                 "SipsTaken", "VisitDate", "SipInProgress", *santa_life.VARIABLES, "GiftBoxes", "Claim", "SeenUses", "HandPresses", "GiftAnchors", "GiftParts", "Speech", "Zzz", "Tv", "State", "Held", "SlotUsed", "SlotOpened",
                 "SlotPlaced", "SlotKind", "Greeted", "Laughs", "Given", "Opened", "Placed", "Delivering", "TvLocked", "TvWasOn", "TvStarts",
                 "Refusals", "TvWords", "SeatsMoved", "LastLine", "CivilHour", "CivilDate", "Changes", "Message", "SofaItem", "SeatSpot",
                 "PlayerBlocked", "Saves", "Restored", "Loaded", "LastLink", "NoBrowser", "Watches"):
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    inputs.input_allowed(bp)
    inputs.clear_sight(bp)
    player_blocks(bp)
    read_clock(bp, C)
    apply_state(bp)
    seat_tick(bp)
    aim_box(bp)
    aim_santa(bp)
    show_slot(bp, parts_per_slot)
    save_gifts(bp)
    santa_life.save_sips(bp, SAVE_LIB, SAVE_CLASS, MAPS)
    restore_gifts(bp)
    santa_life.life_tick(bp, C["life"], ME)
    say(bp)
    bestiary_greet.function(bp, "figure:santa")  # #3183
    greet(bp, C, R)
    hand_tick(bp, parts_per_slot)
    give(bp, C, R, parts_per_slot)
    open_gift(bp, R)
    tv_tick(bp, C)
    aim_tv(bp)
    watch_clip(bp, C)
    show_line(bp)
    tick(bp, C, R, laugh_s)
    g = pp.events(bp)
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    g.branch(not_(g, g.get("Ordered")))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=inputs.controller(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Tv")))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=g.get("Tv"))
    # after the Sky (as BP_LundenNewYear): ApplyAnchor sets its Hour less this frame's advance, which its own tick adds back
    sky = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=sky))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=sky)
    g.set("Ordered", True)
    play.run(ME + "TickSanta", Dt=pp.out(tick_event, "DeltaSeconds"))
    pp.compiled(bp)
    default = u.get_default_object(bp.generated_class())
    S = R["sitting"]["pick"]
    for name, value in (("SitCentre", u.Vector(*S["centre"])), ("SleepCentre", u.Vector(*R["sleeping"]["pick"]["centre"])),
                        ("PickExtent", u.Vector(*(v / 2 for v in S["sizeCm"]))), ("PickYaw", float(S["yaw"])),
                        ("SitHead", u.Vector(*R["sitting"]["head"])), ("SleepHead", u.Vector(*R["sleeping"]["head"])),
                        ("Reach", float(R["gift"]["reachCm"])), ("GiftSize", float(max(R["gift"]["sizeCm"]))), ("PartKind", part_kind),
                        ("ToyNames", [R["gift"]["names"][k] for k in C["gifts"]["pool"]]), ("SlotUsed", [False] * SLOTS),
                        ("SlotOpened", [False] * SLOTS), ("SlotPlaced", [False] * SLOTS), ("SlotKind", [1] * SLOTS), ("Held", -1),
                        ("SwitchedAt", -1e9), ("SeenUses", -1), ("LaughSound", laugh), ("State", 0), ("SeatSpot", -1),
                        ("SitAt", u.Vector(*R["sitting"]["place"]["at"])), ("SleepAt", u.Vector(*R["sleeping"]["place"]["at"])),
                        ("SitYaw", float(R["sitting"]["place"]["yaw"])), ("SleepYaw", float(R["sleeping"]["place"]["yaw"])),
                        ("TvGaze", u.Vector(*R["parts"]["tvGaze"])), ("Head", u.Vector(*R["sitting"]["head"])), ("BodyBase", body_mat)):
        default.set_editor_property(name, value)
    save(bp, "pending")
    return bp.generated_class()


# the level -----------------------------------------------------------------------------------------------------------------

def zone_meshes():
    """{node id: (static mesh, materials, transform)} from the imported zone level."""
    loader = u.EditorLoadingAndSavingUtils
    if not loader.load_map(ZONE_LEVEL):
        raise RuntimeError("Import the santa zone first (import_world.py --zones santa)")
    found = {}
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        if isinstance(a, u.StaticMeshActor):
            comp = a.static_mesh_component
            found[a.get_actor_label()] = (comp.static_mesh, [comp.get_material(i) for i in range(comp.get_num_materials())], a.get_actor_transform())
    return found


def mesh_actor(actors, meshes, node, label, transform=None):
    mesh, materials, xf = meshes[node]
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector())
    a.set_actor_label(label)
    a.tags = [u.Name(PART)]
    comp = a.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(mesh)
    for i, m in enumerate(materials):
        comp.set_material(i, m)
    # #3409: save the profile too. Otherwise the engine restores BlockAll
    # on load, even for an invisible part of the figure behind the sofa.
    comp.set_collision_profile_name("NoCollision")
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    a.set_actor_enable_collision(False)  # ApplyState enables only the body during a visit.
    a.set_actor_transform(transform or xf, False, True)
    a.set_actor_hidden_in_game(True)
    return a


def text_actor(actors, label, words, size, colour, material):
    t = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector())
    t.set_actor_label(label)
    t.tags = [u.Name(PART)]
    comp = t.text_render
    comp.set_editor_properties({"horizontal_alignment": u.HorizTextAligment.EHTA_CENTER, "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER,
                                "world_size": size, "text_render_color": colour})
    sign_font.use(comp)
    comp.set_editor_property("text", words)
    comp.set_text_material(material)
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_hidden_in_game(True)
    return comp


def anchor(actors, label, parent=None, at=(0.0, 0.0, 0.0)):
    """An empty movable actor (a StaticMeshActor without mesh, as the gift anchors) in the figure's hierarchy."""
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector())
    a.set_actor_label(label)
    a.tags = [u.Name(PART)]
    a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    a.static_mesh_component.set_collision_profile_name("NoCollision")
    a.set_actor_enable_collision(False)
    if parent is not None:
        a.attach_to_actor(parent, "", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
    a.set_actor_relative_location(u.Vector(*at), False, True)
    a.set_actor_relative_rotation(u.Rotator(), False, True)
    return a


def web_cm(v):
    """Web metres in a parent's frame → that anchor's relative centimetres (x → X, z → Y, y → Z)."""
    return (v[0] * 100.0, v[2] * 100.0, v[1] * 100.0)


def build_figure(actors, R, meshes, body_mat):
    """#3239: the web's hierarchy (figure → torso → shoulders, glass; legs on the figure) with each part's meshes at their
    zone transform relative to their anchor; returns the anchors, the mesh actors, the glass's and the body's component."""
    P = R["parts"]
    F = P["frames"]
    S = R["sitting"]["place"]
    figure = anchor(actors, "Santa figure")
    figure.set_actor_location_and_rotation(u.Vector(*S["at"]), u.Rotator(0, 0, S["yaw"]), False, True)
    torso = anchor(actors, "Santa torso", figure, web_cm(F["torso"]))
    left = anchor(actors, "Santa left shoulder", torso, web_cm(F["left"]))
    right = anchor(actors, "Santa right shoulder", torso, web_cm(F["right"]))
    glass = anchor(actors, "Santa glass", torso, web_cm(F["glass"]))
    parts, glass_parts, body = [], [], None
    for name, parent in (("body", torso), ("legs", figure), ("left", left), ("right", right), ("glass", glass)):
        for n in P["nodes"][name]:
            _, _, xf = meshes[n]
            a = mesh_actor(actors, meshes, n, f"Santa {name} {n}")
            a.attach_to_actor(parent, "", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
            a.set_actor_relative_transform(xf, False, True)
            (glass_parts if name == "glass" else parts).append(a)
            if name == "body":
                a.static_mesh_component.set_material(0, body_mat)
                a.static_mesh_component.set_editor_property("bounds_scale", 1.2)  # (the bend reaches a few cm out)
                body = a.static_mesh_component
    return {"Figure": figure, "Torso": torso, "LeftArm": left, "RightArm": right, "Glass": glass, "Parts": parts + glass_parts,
            "GlassParts": glass_parts, "BodyMesh": body}


def bubble(actors, paper_mat, text_mat):
    """greet.js say: a white bubble with dark words, turned to the visitor (as build_olof.py's), over his head."""
    card = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -5000))
    card.set_actor_label("Santa bubble")
    card.tags = [u.Name(PART)]
    comp = card.static_mesh_component
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_static_mesh(ASSETS.load_asset("/Engine/BasicShapes/Cube"))
    comp.set_material(0, paper_mat)
    comp.set_collision_profile_name("NoCollision")
    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    comp.set_editor_property("cast_shadow", False)
    card.set_actor_scale3d(u.Vector(.01, BUBBLE_CHARS * BUBBLE_SIZE * .56 / 100, (BUBBLE_LINE + 6) / 100))
    card.set_actor_hidden_in_game(True)
    words = text_actor(actors, "Santa greeting", "", BUBBLE_SIZE, u.Color(r=24, g=32, b=38, a=255), text_mat)
    holder = words.get_owner()
    holder.set_actor_location(u.Vector(1.2, 0, -5000), False, True)  # just in front of the card's +X face, at its own size
    holder.attach_to_actor(card, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    words.set_editor_property("cast_shadow", False)
    return card, words


def build_level(cls, C, R, meshes, text_mat, kinds, body_mat, paper_mat):
    loader = u.EditorLoadingAndSavingUtils
    world = loader.load_map(patio.LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction map first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for a in list(actors.get_all_level_actors()):
        if a.actor_has_tag(PART) or a.actor_has_tag(TAG):
            actors.destroy_actor(a)
    figure = build_figure(actors, R, meshes, body_mat)
    anchors, parts, boxes = [], [], []
    for s in range(SLOTS):
        anchor = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, -5000))
        anchor.set_actor_label(f"Santa gift {s}")
        anchor.tags = [u.Name(PART)]
        anchor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        anchor.static_mesh_component.set_collision_profile_name("NoCollision")
        anchor.set_actor_enable_collision(False)
        anchors.append(anchor)
        for kind in kinds:
            for n in R["gift"]["nodes"][kind]:
                part = mesh_actor(actors, meshes, n, f"Santa gift {s} {n}")
                part.attach_to_actor(anchor, "", u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, u.AttachmentRule.KEEP_RELATIVE, False)
                part.set_actor_relative_location(u.Vector(), False, True)
                part.set_actor_relative_rotation(u.Rotator(), False, True)
                parts.append(part)
        # #3239: the hand's grab box for this gift (santa_hand.items: carry item santa-gift-<s>)
        grab = santa_hand.row()["grab"]
        boxes.append(visibility_pick(actors, anchor, f"Santa gift {s} grab", "carry:" + santa_hand.ITEM + str(s),
                                     tuple(c + o for c, o in zip(grab["centre"], (0, 0, -5000))), [max(h, GRAB_MIN) for h in grab["half"]], u.Rotator()))
        boxes[-1].tags = [u.Name("carry:" + santa_hand.ITEM + str(s)), u.Name(PART)]
    claim = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(0, 0, -5000))  # the E claim (santa_hand.TAG), flag off
    claim.set_actor_label("Santa E claim")
    claim.tags = [u.Name(santa_hand.TAG), u.Name(PART)]
    claim.set_actor_enable_collision(False)
    card, speech = bubble(actors, paper_mat, text_mat)
    zzz = text_actor(actors, "Santa asleep", R["sleepText"]["text"], 12.0, u.Color(r=255, g=248, b=223, a=255), text_mat)
    tv_class = u.load_class(None, TVC)
    lounge = [a for a in actors.get_all_level_actors() if a.get_class() == tv_class and str(a.get_editor_property("TvId")) == R["tv"]["mediaId"]]
    if len(lounge) != 1:
        raise RuntimeError("Expected one living-room TV")
    actor = actors.spawn_actor_from_class(cls, u.Vector(*R["sitting"]["head"]))
    actor.set_actor_label("Santa")
    actor.set_actor_hidden_in_game(True)  # (ApplyState shows him)
    actor.tags = [u.Name(TAG)]
    actor.set_editor_properties({**figure, "GiftAnchors": anchors, "GiftParts": parts, "Speech": speech, "Zzz": zzz,
                                 "Tv": lounge[0], "Bubble": card,
                                 "GiftBoxes": boxes, "Claim": claim})
    if not loader.save_map(world, patio.LEVEL):
        raise RuntimeError("Could not save " + patio.LEVEL)


def placed(bp):
    """#2359: build_interaction.py rebuilds Level_l1007_interaction from the import and drops the actor this builder
    placed, so an up-to-date class alone is not enough: the level must hold exactly one actor of it with TAG."""
    if not u.EditorLoadingAndSavingUtils.load_map(patio.LEVEL):
        return False
    found = [a for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors() if a.actor_has_tag(TAG)]
    return len(found) == 1 and found[0].get_class() == bp.generated_class()


def main(argv):
    C, R = contract(), rows()
    stamp = signature(R)
    bp = ASSETS.load_asset(PATH) if ASSETS.does_asset_exist(PATH) else None
    exact = bp is not None and ASSETS.get_metadata_tag(bp, STAMP) == stamp and placed(bp)
    if "--check" in argv:
        if not exact:
            raise RuntimeError("The Santa assets are missing, stale or not placed: run build_santa.py")
        u.log(f"LUNDEN_SANTA_OK check {stamp[:16]}")
        return
    if exact and "--force" not in argv:
        u.log(f"LUNDEN_SANTA_OK unchanged {stamp[:16]}")
        return
    kinds = ("wrapped", *C["gifts"]["pool"])
    part_kind = [i for i, kind in enumerate(kinds) for _ in R["gift"]["nodes"][kind]]
    meshes = zone_meshes()
    figure_nodes = [n for part in R["parts"]["nodes"].values() for n in part]
    missing = [n for n in [*figure_nodes, *(n for k in kinds for n in R["gift"]["nodes"][k])] if n not in meshes]
    if missing:
        raise RuntimeError(f"The santa zone lacks {missing}")
    if len(R["parts"]["nodes"]["body"]) != 1:
        raise RuntimeError("Expected the body as one node (one material)")
    body_mat = santa_life.body_material(C["life"], meshes[R["parts"]["nodes"]["body"][0]][2])  # #3239
    save(body_mat, stamp)
    paper_mat = santa_life.paper()
    save(paper_mat, stamp)
    laugh, laugh_s = laugh_wave(C, stamp)
    text_mat = text_material(stamp)
    board = prompt_widget(stamp)
    cls = build_blueprint(C, R, stamp, board, laugh, laugh_s, len(part_kind), part_kind, body_mat)
    build_level(cls, C, R, meshes, text_mat, kinds, body_mat, paper_mat)
    save(ASSETS.load_asset(PATH), stamp)
    u.log(f"LUNDEN_SANTA_OK parts={len(part_kind)} laugh={laugh_s:.2f}s {stamp[:16]}")


if __name__ == "__main__":
    main(sys.argv[1:])
