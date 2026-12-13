"""Build the roof picnic on Karpvägen 6–8 (#2700): the web's site (src/roofpicnic.js) with its shared state through the
room (#1864: cloudflare/picnic.js, src/picnicclient.js; the launcher's unreal/Launcher/SharedPicnic.cs).

    run-python.ps1 tools/unreal-engine/python/build_picnic.py [--check]

Input: tools/unreal-engine/picnic-contract.json (picnic-contract.mjs: the site in Unreal centimetres, the drink rules and
the words). Everything it writes is generated (Content/Lunden/Generated/Picnic, ignored by Git) and the actors go into
the always-loaded Level_kvarteret_interaction (tag picnic:2700), after build_interaction.py:

  the blanket (its colour and the woven stripes as thin strips), two cushions, the board, six cheese and six charcuterie
  portions, two wine glasses with their wine, the bottle, three lanterns lit at dusk (MPC_LundenWeather Daylight under
  ROOF_PICNIC.nightAt), and BP_LundenPicnic, which reads the launcher's rows every tick:
    pk ready r food0 food1 / pko i x y z pitch yaw roll ml used held mine / seq pkok k / seq pkno k why
  and shows them: the portions left, each glass's wine (its ml of the glass's 250), the items where the room has them
  (hidden while another player holds one, in front of the camera while we do). E on a glass or the bottle takes it; E on
  the food eats a portion (hands empty); holding the bottle, E on a glass pours; holding something, E on a flat place in
  reach puts it down there (turned as one looks); the left button (pad RT) sips from a held glass. Every request goes to
  the room (`shared pk …`) and only its answer changes anything; a refusal is shown under the board for three seconds.
  Without the room the picnic stands as laid and says the web's "Picknicken väntar på rummet".
Ends with LUNDEN_PICNIC_OK.
"""

import hashlib
import json
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_network as net  # noqa: E402
import pad_input  # noqa: E402
import player_parts as pp  # noqa: E402
import sign_font  # noqa: E402
import river_fishing_input as inputs  # noqa: E402
from build_clubhouse import material, rgb_linear  # noqa: E402
from build_network_peers import local_value, split, string_eq, STRINGS  # noqa: E402
from build_pilot_doors import blueprint  # noqa: E402
from build_stats import local, lget, lset  # noqa: E402

FOLDER = "/Game/Lunden/Generated/Picnic"
PATH = FOLDER + "/BP_LundenPicnic"
GLASS = FOLDER + "/M_LundenPicnicGlass"
WINE = FOLDER + "/M_LundenPicnicWine"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
ME = pp.class_path(PATH) + ":"
NET = pp.class_path(net.COMPONENT)
PC = "/Script/Engine.PlayerController"
S, A, K, TABLE = "KismetStringLibrary:", "KismetArrayLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:"
TAG = "picnic:2700"
FLAG = "Lunden.Picnic"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
REPO = PROJECT.parents[1]
CONTRACT = REPO / "tools/unreal-engine/picnic-contract.json"
WEAVE = .12                        # fabric(): the fine white weave over the whole cloth at 12 %
CANDLE_CD = 1.0                    # cd: a candle's light (*guess*: one candela, its definition)
NOTICE_SECONDS = 3.0               # the web's badge (*guess*)
HELD = (50.0, 26.0, -30.0)         # cm in front, right and below the eye for a held item's foot (src/config.js CUPS held, a glass's)
FLAT = .7                          # a put needs a surface this level (normal z; *guess*, the web's GroundPlacement maxSlope)
MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"
ASSETS = u.EditorAssetLibrary
OBJ = lambda cls: pp.BP.get_object_reference_type(cls)  # noqa: E731


def translucent(path, colour, opacity, rough):
    if ASSETS.does_asset_exist(path):
        ASSETS.delete_asset(path)
    folder, name = path.rsplit("/", 1)
    m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mel = u.MaterialEditingLibrary
    c = mel.create_material_expression(m, u.MaterialExpressionConstant3Vector, -400, 0)
    c.set_editor_property("constant", rgb_linear(colour))
    o = mel.create_material_expression(m, u.MaterialExpressionConstant, -400, 200)
    o.set_editor_property("r", opacity)
    r = mel.create_material_expression(m, u.MaterialExpressionConstant, -400, 300)
    r.set_editor_property("r", rough)
    mel.connect_material_property(c, "", u.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(o, "", u.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(r, "", u.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)  # (its highlights: glass reads as glass)
    mel.recompile_material(m)
    ASSETS.save_loaded_asset(m, only_if_is_dirty=False)
    return m


# the blueprint ------------------------------------------------------------------------------------------------------------

def say_graph(bp):
    g, p = pp.function(bp, "Say", [("Words", pp.STRING)])
    g.set("Said", p["Words"])
    g.set("SaidUntil", g.op("Add_DoubleDouble", A=inputs.game_time(g), B=NOTICE_SECONDS))


def edge_graph(bp):
    g, p = pp.function(bp, "Edge", [("Index", pp.INT), ("Down", pp.BOOL)], [("Pulse", pp.BOOL)])
    was = g.item(g.get("Keys"), p["Index"])
    local(g, "Rising", pp.BOOL)
    lset(g, "Rising", g.op("BooleanAND", A=p["Down"], B=g.op("Not_PreBool", A=was)))
    g.run(A + "Array_Set", TargetArray=g.get("Keys"), Index=p["Index"], Item=p["Down"], bSizeToFit=True)
    g.ret(Pulse=lget(g, "Rising"))


def pressed(g, index, keys):
    pc = inputs.controller(g)
    down = None
    for key in keys:
        held = g.pure(PC + ":IsInputKeyDown", target=pc, Key=key)
        down = held if down is None else g.op("BooleanOR", A=down, B=held)
    return pp.out(g.node_of(ME + "Edge", Index=index, Down=down), "Pulse")


def transport(g):
    found = g.pure("Actor:GetComponentByClass", target=inputs.pawn(g), ComponentClass=NET)
    return pp.cast_component(g, found, net.COMPONENT)


def send_graph(bp, texts):
    """Ask(Args): `shared pk <args>` for the launcher (PicnicClient.request): one at a time, only when the room is ready."""
    g, p = pp.function(bp, "Ask", [("Args", pp.STRING)])
    ready = g.op("BooleanAND", A=g.get("Ready"), B=g.op("Not_PreBool", A=g.get("Pending")))
    g.fork(g.branch(ready), g.y + 400).run(ME + "Say", Words=texts["waiting"])
    t = transport(g)
    written = g.pure(NET + ":WritePacket", t, result="Written", Packet=g.pure(S + "Concat_StrStr", A="shared\tpk\t", B=p["Args"]))
    g.branch(written)
    g.set("Pending", True)
    g.set("PendingAt", inputs.game_time(g))
    g.set("Asked", g.op("Add_IntInt", A=g.get("Asked"), B=1))


def num(g, text):
    return g.pure(S + "Conv_StringToDouble", InString=text)


def integer(g, text):
    return g.pure(S + "Conv_StringToInt", InString=text)


def read_graph(bp):
    """ReadRoom(): the launcher's Shared rows when they change (BPC_LundenNetwork's peers table)."""
    g, _ = pp.function(bp, "ReadRoom")
    t = transport(g)
    packet = local_value(g, "Packet", pp.STRING, g.pure(TABLE + "GetTableEntrySourceString",
                                                         TableId=g.get("PeerTableId", NET, t), Key="Shared"))
    g.branch(g.pure(S + "NotEqual_StrStr", A=packet, B=g.get("LastPacket")))
    g.set("LastPacket", packet)
    g.set("SawRow", False)
    rows = local_value(g, "Rows", STRINGS, split(g, packet, "\n"))
    row, _, done = g.loop(rows)
    f = local_value(g, "Fields", STRINGS, split(g, row, "\t"))
    count = local_value(g, "Count", pp.INT, g.pure(A + "Array_Length", TargetArray=f))
    head = g.item(f, 0)
    # pk ready r food0 food1
    s = side(g)
    s.branch(s.op("BooleanAND", A=string_eq(s, head, "pk"), B=s.op("EqualEqual_IntInt", A=count, B=5)))
    s.set("SawRow", True)
    s.set("Shared", True)
    s.set("Ready", string_eq(s, s.item(f, 1), "1"))
    for k in (0, 1):
        s.run(A + "Array_Set", TargetArray=s.get("Food"), Index=k, Item=integer(s, s.item(f, 3 + k)), bSizeToFit=True)
    # pko i x y z pitch yaw roll ml used held mine
    s = side(g)
    s.branch(s.op("BooleanAND", A=string_eq(s, head, "pko"), B=s.op("EqualEqual_IntInt", A=count, B=12)))
    i = local_value(s, "Item", pp.INT, integer(s, s.item(f, 1)))
    s.branch(s.op("InRange_IntInt", Value=i, Min=0, Max=2, InclusiveMin=True, InclusiveMax=True))
    point = s.op("MakeVector", X=num(s, s.item(f, 2)), Y=num(s, s.item(f, 3)), Z=num(s, s.item(f, 4)))
    s.run(A + "Array_Set", TargetArray=s.get("ItemAt"), Index=i, Item=point, bSizeToFit=True)
    s.run(A + "Array_Set", TargetArray=s.get("ItemYaw"), Index=i, Item=num(s, s.item(f, 6)), bSizeToFit=True)
    s.run(A + "Array_Set", TargetArray=s.get("ItemMl"), Index=i, Item=num(s, s.item(f, 8)), bSizeToFit=True)
    s.run(A + "Array_Set", TargetArray=s.get("ItemHeld"), Index=i, Item=string_eq(s, s.item(f, 10), "1"), bSizeToFit=True)
    s.run(A + "Array_Set", TargetArray=s.get("ItemMine"), Index=i, Item=string_eq(s, s.item(f, 11), "1"), bSizeToFit=True)
    # seq pkok k / seq pkno k why: the answer to our request (each event once)
    g.branch(g.op("GreaterEqual_IntInt", A=count, B=3))
    seq = local_value(g, "Seq", pp.INT, integer(g, head))
    ok, no = string_eq(g, g.item(f, 1), "pkok"), string_eq(g, g.item(f, 1), "pkno")
    g.branch(g.op("BooleanAND", A=g.op("BooleanOR", A=ok, B=no), B=g.op("Greater_IntInt", A=seq, B=g.get("LastSeq"))))
    g.set("LastSeq", seq)
    g.set("Pending", False)
    g.branch(no)
    g.run(ME + "Say", Words=g.pure(S + "Concat_StrStr", A=g.item(f, 3), B=""))
    # no picnic row: the room is gone (or an older room): the site as laid, nothing to ask
    d = g.fork(done, g.y + 900)
    d.branch(d.op("Not_PreBool", A=d.get("SawRow")))
    d.set("Shared", False)
    d.set("Ready", False)
    d.set("Pending", False)


def side(g):
    node = g.named("Utilities|FlowControl|Sequence")
    g.step(node, exec_out="then_1")
    return g.fork(pp.out(node, "then_0"), g.y + 450)


def held_index(g):
    """The item we hold, or -1."""
    local(g, "Mine", pp.INT, "-1")
    flag, index, done = g.loop(g.get("ItemMine"))
    g.branch(g.op("BooleanAND", A=flag, B=g.item(g.get("ItemHeld"), index)))
    lset(g, "Mine", index)
    return g.fork(done, g.y + 400), lambda h: lget(h, "Mine")


def show_graph(bp, c):
    """Show(): the room's picnic on the site: the items, the wine, the portions left, the lanterns at dusk, the line."""
    g, _ = pp.function(bp, "Show")
    eye, ray = inputs.eye(g), inputs.forward(g)
    cam = inputs.camera(g)
    view = g.pure("PlayerCameraManager:GetCameraRotation", target=cam)
    right = g.op("GetRightVector", InRot=view)
    up = g.op("GetUpVector", InRot=view)
    item, i, done = g.loop(g.get("Items"))
    held = g.item(g.get("ItemHeld"), i)
    mine = g.op("BooleanAND", A=held, B=g.item(g.get("ItemMine"), i))
    half = g.item(g.get("ItemHalf"), i)
    lift = g.op("MakeVector", X=0, Y=0, Z=half)
    base = g.op("Add_VectorVector", A=g.item(g.get("ItemAt"), i), B=lift)
    hand = g.op("Add_VectorVector", A=g.op("Add_VectorVector", A=eye, B=lift), B=g.op("Add_VectorVector",
               A=g.op("Multiply_VectorVector", A=ray, B=g.op("MakeVector", X=HELD[0], Y=HELD[0], Z=HELD[0])),
               B=g.op("Add_VectorVector", A=g.op("Multiply_VectorVector", A=right, B=g.op("MakeVector", X=HELD[1], Y=HELD[1], Z=HELD[1])), B=g.op("Multiply_VectorVector", A=up, B=g.op("MakeVector", X=HELD[2], Y=HELD[2], Z=HELD[2])))))
    where = g.op("SelectVector", A=hand, B=base, bPickA=mine)
    # held, it turns with the view as the web's camera child does (upright on the screen, not leaning out of its corner)
    looking = g.node_of("KismetMathLibrary:BreakRotator", InRot=view)
    turn = g.op("MakeRotator", Roll=0, Pitch=g.op("SelectFloat", A=pp.out(looking, "Pitch"), B=0, bPickA=mine),
                Yaw=g.op("SelectFloat", A=pp.out(looking, "Yaw"), B=g.item(g.get("ItemYaw"), i), bPickA=mine))
    g.run("Actor:K2_SetActorLocationAndRotation", item, NewLocation=where, NewRotation=turn, bSweep=False, bTeleport=True)
    away = local_value(g, "Away", pp.BOOL, g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=mine)))
    g.run("Actor:SetActorHiddenInGame", item, bNewHidden=away)
    # its parts (a glass's foot and stem, the bottle's neck, label and seal) with it
    parts = pp.out(g.node_of("Actor:GetAttachedActors", item, bResetArray=True), "OutActors")
    part, _, parted = g.loop(parts)
    g.run("Actor:SetActorHiddenInGame", part, bNewHidden=away)
    g = g.fork(parted, g.y + 300)
    # the wine: its share of the glass's 250 ml up the bowl (Glass.show); none: hidden
    g.branch(g.op("Less_IntInt", A=i, B=2))
    liquid = g.item(g.get("Liquids"), i)
    fill = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.item(g.get("ItemMl"), i), B=c["glass"]["capacityMl"]), Min=0, Max=1)
    bowl = c["glass"]["bowlToCm"] - c["glass"]["bowlFromCm"]
    tall = g.op("FMax", A=g.op("Multiply_DoubleDouble", A=fill, B=bowl), B=.05)
    # (its own actor, in world units: the glass's bowl is scaled, so a child's scale would be the bowl's times its own)
    inner = (c["glass"]["radiusCm"] - .4) * 2 / 100
    g.run("Actor:SetActorScale3D", liquid, NewScale3D=g.op("MakeVector", X=inner, Y=inner, Z=g.op("Divide_DoubleDouble", A=tall, B=100)))
    rise = g.op("Add_DoubleDouble", A=-bowl / 2 + .3, B=g.op("Divide_DoubleDouble", A=tall, B=2))
    g.run("Actor:K2_SetActorLocationAndRotation", liquid, NewLocation=g.op("Add_VectorVector", A=where,
          B=g.op("Multiply_VectorVector", A=g.op("GetUpVector", InRot=turn), B=g.op("MakeVector", X=rise, Y=rise, Z=rise))),
          NewRotation=turn, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", liquid, bNewHidden=g.op("BooleanOR", A=g.op("LessEqual_DoubleDouble", A=fill, B=.0001), B=away))
    g = g.fork(done, g.y + 700)
    # the portions left: the first ones drawn (RoofPicnic.refresh's draw range)
    for k, name in ((0, "Cheese"), (1, "Charcuterie")):
        portion, j, finished = g.loop(g.get(name))
        g.run("Actor:SetActorHiddenInGame", portion, bNewHidden=g.op("GreaterEqual_IntInt", A=j, B=g.item(g.get("Food"), k)))
        g = g.fork(finished, g.y + 300)
    # the lanterns at dusk (RoofPicnic.update: daylight < nightAt)
    day = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="Daylight")
    lantern, _, lit = g.loop(g.get("Lanterns"))
    g.run("Actor:SetActorHiddenInGame", lantern, bNewHidden=g.op("GreaterEqual_DoubleDouble", A=day, B=c["site"]["nightAt"]))
    g = g.fork(lit, g.y + 300)
    # the line under the board: a refusal for three seconds, else what E does at the aimed thing
    words = g.op("SelectString", A=g.get("Said"), B=g.get("Hint"), bPickA=g.op("Less_DoubleDouble", A=inputs.game_time(g), B=g.get("SaidUntil")))
    line = g.get("Line")
    g.run("TextRenderComponent:K2_SetText", g.pure("Actor:GetComponentByClass", target=line, ComponentClass="/Script/Engine.TextRenderComponent"),
          Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=words))
    face = g.op("FindLookAtRotation", Start=g.pure("Actor:K2_GetActorLocation", line), Target=eye)
    g.run("Actor:K2_SetActorRotation", line, NewRotation=g.op("MakeRotator", Roll=0, Pitch=0,
          Yaw=pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=face), "Yaw")), bTeleportPhysics=True)


def aim_graph(bp):
    """Aim() -> Kind (0 nothing, 1 an item, 2 the food, 3 a flat place), Index, Point: what the view meets within reach."""
    g, _ = pp.function(bp, "Aim", [], [("Kind", pp.INT), ("Index", pp.INT), ("Point", pp.VEC)])
    eye = inputs.eye(g)
    end = g.op("Add_VectorVector", A=eye, B=g.op("Multiply_VectorFloat", A=inputs.forward(g), B=g.get("Reach")))
    local(g, "Skip", pp.array(OBJ(u.Actor)))
    g.run(A + "Array_Add", TargetArray=lget(g, "Skip"), NewItem=inputs.pawn(g))
    mine = g.get("HeldNow")
    keep = g.fork(g.branch(g.op("GreaterEqual_IntInt", A=mine, B=0)), g.y + 300)
    g.run(A + "Array_Add", TargetArray=lget(g, "Skip"), NewItem=g.item(g.get("Items"), mine))
    after = g.named("Utilities|FlowControl|Sequence")
    g.step(after, exec_out="then_0")
    pp.link(keep.exec, pp.inp(after, "execute"))
    trace = g.node_of(K + "LineTraceSingle", Start=eye, End=end, TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                      ActorsToIgnore=lget(g, "Skip"), DrawDebugType="None", bIgnoreSelf=True)
    hit = g.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    point = local_value(g, "Spot", pp.VEC, pp.out(hit, "ImpactPoint"))
    normal = local_value(g, "Normal", pp.VEC, pp.out(hit, "ImpactNormal"))
    who = local_value(g, "Struck", OBJ(u.Actor), pp.out(hit, "HitActor"))
    g.fork(g.branch(pp.out(trace, "ReturnValue")), g.y + 400).ret(Kind=0, Index=-1, Point=point)
    found = g.pure(A + "Array_Find", TargetArray=g.get("Items"), ItemToFind=who)
    g.fork(g.branch(g.op("Less_IntInt", A=found, B=0)), g.y + 500).ret(Kind=1, Index=found, Point=point)
    food = g.pure(A + "Array_Find", TargetArray=g.get("FoodPicks"), ItemToFind=who)
    g.fork(g.branch(g.op("Less_IntInt", A=food, B=0)), g.y + 600).ret(Kind=2, Index=food, Point=point)
    flat = g.op("GreaterEqual_DoubleDouble", A=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=normal), "Z"), B=FLAT)
    g.fork(g.branch(flat), g.y + 700).ret(Kind=0, Index=-1, Point=point)
    g.ret(Kind=3, Index=-1, Point=point)


def use_graph(bp, c, texts):
    """UseKeys(): E and the left button (PicnicClient's take / put / pour / bite / sip, each a request to the room)."""
    g, _ = pp.function(bp, "UseKeys")
    aim = g.node_of(ME + "Aim")
    kind = local_value(g, "Kind", pp.INT, pp.out(aim, "Kind"))
    index = local_value(g, "Index", pp.INT, pp.out(aim, "Index"))
    point = local_value(g, "Point", pp.VEC, pp.out(aim, "Point"))
    mine = g.get("HeldNow")
    holding = g.op("GreaterEqual_IntInt", A=mine, B=0)
    # the hint: what E does here
    labels = c["labels"]
    hint = ""
    for cond, words in ((g.op("BooleanAND", A=g.op("Not_PreBool", A=holding), B=g.op("EqualEqual_IntInt", A=kind, B=1)),
                         g.pure(S + "Concat_StrStr", A="E · ta ", B=g.op("SelectString", A=labels["bottle"], B=labels["glass"],
                                                                          bPickA=g.op("EqualEqual_IntInt", A=index, B=2)))),
                        (g.op("BooleanAND", A=g.op("Not_PreBool", A=holding), B=g.op("EqualEqual_IntInt", A=kind, B=2)),
                         g.pure(S + "Concat_StrStr", A="E · ", B=g.op("SelectString", A=texts["charcuterie"], B=texts["cheese"],
                                                                     bPickA=g.op("EqualEqual_IntInt", A=index, B=1)))),
                        (g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=mine, B=2), B=g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=kind, B=1),
                                                                                         B=g.op("Less_IntInt", A=index, B=2))), "E · hälla vin i glaset"),
                        (g.op("BooleanAND", A=holding, B=g.op("EqualEqual_IntInt", A=kind, B=3)),
                         g.op("SelectString", A="E · ställa ner · vänsterklick · smutta", B="E · ställa ner", bPickA=g.op("Less_IntInt", A=mine, B=2)))):
        hint = g.op("SelectString", A=words, B=hint, bPickA=cond)
    g.set("Hint", hint)
    e = local_value(g, "UseNow", pp.BOOL, pressed(g, 0, ("E", pad_input.PAD["E"])))
    sip = local_value(g, "SipNow", pp.BOOL, pressed(g, 1, ("LeftMouseButton", pad_input.PAD["LeftMouseButton"])))
    g.branch(pp.out(g.node_of(ME + "InputAllowed", CheckHandUse=False), "Allowed"))
    # the left button: a sip from our glass
    s = side(g)
    s.branch(s.op("BooleanAND", A=sip, B=s.op("InRange_IntInt", Value=mine, Min=0, Max=1, InclusiveMin=True, InclusiveMax=True)))
    s.run(ME + "Ask", Args=s.pure(S + "Concat_StrStr", A="sip\t", B=s.pure(S + "Conv_IntToString", InInt=mine)))
    g.branch(e)
    istr = g.pure(S + "Conv_IntToString", InInt=index)
    # hands empty: take an item, eat a portion
    h = g.fork(g.branch(g.op("Not_PreBool", A=holding)), g.y + 400)
    food = g.fork(g.branch(g.op("EqualEqual_IntInt", A=kind, B=1)), g.y + 300)
    g.run(ME + "Ask", Args=g.pure(S + "Concat_StrStr", A="take\t", B=istr))
    food.branch(food.op("EqualEqual_IntInt", A=kind, B=2))
    food.branch(food.op("Greater_IntInt", A=food.item(food.get("Food"), index), B=0))
    food.run(ME + "Ask", Args=food.pure(S + "Concat_StrStr", A="bite\t", B=istr))
    # holding the bottle, E on a glass pours into it
    pours = h.op("BooleanAND", A=h.op("EqualEqual_IntInt", A=mine, B=2),
                 B=h.op("BooleanAND", A=h.op("EqualEqual_IntInt", A=kind, B=1), B=h.op("Less_IntInt", A=index, B=2)))
    put = h.fork(h.branch(pours), h.y + 500)
    h.run(ME + "Ask", Args=h.pure(S + "Concat_StrStr", A="pour\t", B=istr))
    # holding something, E on a flat place puts it down there, turned as one looks
    put.branch(put.op("EqualEqual_IntInt", A=kind, B=3))
    x, y, z = (pp.out(put.node_of("KismetMathLibrary:BreakVector", InVec=point), k) for k in "XYZ")
    yaw = pp.out(put.node_of("KismetMathLibrary:BreakRotator", InRot=put.pure("Controller:GetControlRotation", target=inputs.controller(put))), "Yaw")
    parts = ["put", put.pure(S + "Conv_IntToString", InInt=mine)] + [put.pure(S + "Conv_DoubleToString", InDouble=v) for v in (x, y, z, yaw)]
    put.run(ME + "Ask", Args=net.join(put, parts, "\t"))


def tick_graph(bp):
    g, p = pp.function(bp, "TickPicnic", [("DeltaSeconds", pp.REAL)])
    who = inputs.pawn(g)
    g.branch(inputs.valid(g, who))
    g.branch(g.pure("Pawn:IsLocallyControlled", target=who))
    g.run(ME + "ReadRoom")
    # an answer that never came (the launcher sends again; the game stops waiting after 4 s)
    s = side(g)
    s.branch(s.op("BooleanAND", A=s.get("Pending"), B=s.op("Greater_DoubleDouble", A=s.op("Subtract_DoubleDouble", A=inputs.game_time(s), B=s.get("PendingAt")), B=4.0)))
    s.set("Pending", False)
    rest, mine = held_index(g)
    rest.set("HeldNow", mine(rest))
    near = rest.op("LessEqual_DoubleDouble", A=rest.op("Vector_Distance", V1=rest.pure("Actor:K2_GetActorLocation", who), V2=rest.get("Centre")),
                   B=rest.get("Near"))
    rest.branch(rest.op("BooleanOR", A=near, B=rest.op("GreaterEqual_IntInt", A=rest.get("HeldNow"), B=0)))
    rest.run(ME + "UseKeys")
    rest.run(ME + "Show")


def build_blueprint(c):
    bp, fresh = blueprint(PATH, u.Actor)
    if not fresh:
        graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        graph.remove_nodes(list(graph.list_all_nodes()))
        for name in ("Say", "Edge", "InputAllowed", "Ask", "ReadRoom", "Show", "Aim", "UseKeys", "TickPicnic", pad_input.FUNCTION):
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
    actor = OBJ(u.Actor)
    kinds = {"Items": pp.array(actor), "Liquids": pp.array(actor), "Cheese": pp.array(actor), "Charcuterie": pp.array(actor),
             "FoodPicks": pp.array(actor), "Lanterns": pp.array(actor), "Line": actor,
             "ItemAt": pp.array(pp.VEC), "ItemYaw": pp.array(pp.REAL), "ItemMl": pp.array(pp.REAL), "ItemHeld": pp.array(pp.BOOL),
             "ItemMine": pp.array(pp.BOOL), "ItemHalf": pp.array(pp.REAL), "Food": pp.array(pp.INT), "Keys": pp.array(pp.BOOL),
             "Shared": pp.BOOL, "Ready": pp.BOOL, "Pending": pp.BOOL, "PendingAt": pp.REAL, "Asked": pp.INT, "LastSeq": pp.INT,
             "LastPacket": pp.STRING, "SawRow": pp.BOOL, "Said": pp.STRING, "SaidUntil": pp.REAL, "Hint": pp.STRING,
             "HeldNow": pp.INT, "Centre": pp.VEC, "Near": pp.REAL, "Reach": pp.REAL, "Ordered": pp.BOOL}
    pp.variables(bp, kinds)
    for name in kinds:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)  # (the builder fills them; the PIE test reads them)
    pad_input.add_pad_active(bp)
    say_graph(bp)
    edge_graph(bp)
    inputs.input_allowed(bp)
    send_graph(bp, c["texts"])
    read_graph(bp)
    show_graph(bp, c)
    aim_graph(bp)
    use_graph(bp, c, c["texts"])
    tick_graph(bp)
    g = pp.events(bp)
    tick_event = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 0)
    seq = g.named("Utilities|FlowControl|Sequence")
    g.step(seq, exec_out="then_0")
    play = g.fork(pp.out(seq, "then_1"), 800)
    g.branch(g.op("Not_PreBool", A=g.get("Ordered")))
    g.branch(inputs.valid(g, inputs.controller(g)))
    g.run("Actor:AddTickPrerequisiteActor", PrerequisiteActor=inputs.controller(g))
    g.set("Ordered", True)
    play.run(ME + "TickPicnic", DeltaSeconds=pp.out(tick_event, "DeltaSeconds"))
    pp.compiled(bp)
    pp.ASSETS.save_loaded_asset(bp, only_if_is_dirty=False)
    return bp.generated_class()


# the site -----------------------------------------------------------------------------------------------------------------

def spawn(actors, mesh, mat, centre, size, yaw_deg, label, tags, collision="NoCollision"):
    a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*centre), u.Rotator(roll=0, pitch=0, yaw=yaw_deg))
    a.set_actor_label(label)
    a.tags = [u.Name(TAG), *[u.Name(t) for t in tags]]
    comp = a.static_mesh_component
    comp.set_static_mesh(mesh)
    comp.set_material(0, mat)
    comp.set_mobility(u.ComponentMobility.MOVABLE)
    comp.set_collision_profile_name(collision)
    comp.set_cast_shadow(size[2] > 1.5)
    a.set_actor_scale3d(u.Vector(size[0] / 100, size[1] / 100, size[2] / 100))
    return a


def pick_only(actor):
    comp = actor.static_mesh_component
    comp.set_collision_enabled(u.CollisionEnabled.QUERY_ONLY)
    comp.set_collision_response_to_all_channels(u.CollisionResponseType.ECR_IGNORE)
    comp.set_collision_response_to_channel(u.CollisionChannel.ECC_VISIBILITY, u.CollisionResponseType.ECR_BLOCK)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(((a >> 16) & 255, (a >> 8) & 255, a & 255), ((b >> 16) & 255, (b >> 8) & 255, b & 255)))


def build_site(c, cls):
    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError("Level_kvarteret_interaction is required (build_interaction.py)")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for old in actors.get_all_level_actors():
        if old.actor_has_tag(TAG) and not actors.destroy_actor(old):
            raise RuntimeError("Could not replace the previous picnic")
    cube, cyl = ASSETS.load_asset("/Engine/BasicShapes/Cube"), ASSETS.load_asset("/Engine/BasicShapes/Cylinder")
    yaw_deg = c["site"]["yaw"]
    for i, b in enumerate(c["boxes"]):
        colour = b["colour"]
        if b["role"] == "blanket":
            colour = sum(round(v + (255 - v) * WEAVE) << sh for v, sh in zip(mix(colour, colour, 0), (16, 8, 0)))
        spawn(actors, cube, material(colour), b["centre"], b["sizeCm"], b["yaw"], f"Picnic {b['role']} {i}", ["picnic:" + b["role"]],
              "BlockAll" if b["role"] in ("blanket", "board") else "NoCollision")
    # the woven stripes (fabric(): every 16 of 128 px a 4 px band, accent and stripe in turn at 60 %, both ways)
    blanket = next(b for b in c["boxes"] if b["role"] == "blanket")
    cloth = c["site"]["cloth"]
    w, d, h = blanket["sizeCm"]
    import math
    rad = math.radians(yaw_deg)
    ax, ay = math.cos(rad), math.sin(rad)          # the group's local x in Unreal
    bx, by = -math.sin(rad), math.cos(rad)         # its local z (Unreal y after the mirror)
    for n in range(cloth["size"] // cloth["every"]):
        colour = cloth["accent"] if (n * cloth["every"]) % 32 else cloth["stripe"]
        tint = mix(cloth["base"], colour, cloth["alpha"])
        tint = tuple(round(v + (255 - v) * WEAVE) for v in tint)
        rgb = (tint[0] << 16) | (tint[1] << 8) | tint[2]
        t = (n * cloth["every"] + cloth["width"] / 2) / cloth["size"] - .5
        band = cloth["width"] / cloth["size"]
        for along, size in ((0, (w * band, d, .1)), (1, (w, d * band, .1))):
            off = t * (w if along == 0 else d)
            cx = blanket["centre"][0] + (ax if along == 0 else bx) * off
            cy = blanket["centre"][1] + (ay if along == 0 else by) * off
            spawn(actors, cube, material(rgb), (cx, cy, blanket["centre"][2] + h / 2 + .05), size, yaw_deg, f"Picnic stripe {n}{'xz'[along]}", ["picnic:stripe"])
    # the portions
    cheese, charcuterie = [], []
    for k, portions in enumerate(c["food"]):
        for i, f in enumerate(portions):
            if f["kind"] == "cheese":
                a = spawn(actors, cube, material(f["colour"]), f["centre"], f["sizeCm"], f["yaw"], f"Picnic cheese {i}", ["picnic:food"])
                rind = spawn(actors, cube, material(f["rind"]), (f["centre"][0], f["centre"][1], f["centre"][2] - f["sizeCm"][2] / 2 + .2),
                             (f["sizeCm"][0], f["sizeCm"][1], .4), f["yaw"], f"Picnic rind {i}", ["picnic:food"])
                rind.attach_to_actor(a, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
                cheese.append(a)
            else:
                size = (f["radiusCm"] * 2, f["radiusCm"] * 2, f["heightCm"])
                a = spawn(actors, cyl, material(f["colour"]), f["centre"], size, 0, f"Picnic salami {i}", ["picnic:food"])
                charcuterie.append(a)
    picks = []
    for k, f in enumerate(c["foodPick"]):
        p = spawn(actors, cube, material(0xffffff), f["centre"], f["sizeCm"], f["yaw"], f"Picnic food pick {k}", ["picnic:pick"])
        p.static_mesh_component.set_visibility(False)
        pick_only(p)
        picks.append(p)
    # the glasses with their wine, and the bottle
    glass_m = translucent(GLASS, c["glass"]["colour"], c["glass"]["opacity"], .08)
    wine_m = translucent(WINE, c["glass"]["wine"], c["glass"]["wineOpacity"], .1)
    items, liquids, halves = [], [], []
    gr, gh = c["glass"]["radiusCm"], c["glass"]["heightCm"]
    for i in (0, 1):
        home = c["homes"][i]["location"]
        # the bowl is the item (its pick); the foot and the stem hang on it (the web's lathe: foot, stem, bowl from 8.9 cm)
        b0 = c["glass"]["bowlFromCm"]
        body = spawn(actors, cyl, glass_m, (home[0], home[1], home[2] + (b0 + gh) / 2), (gr * 2, gr * 2, gh - b0), 0, f"Picnic wine glass {i}", ["picnic:glass"])
        pick_only(body)
        for label, rr, z0, z1 in (("foot", gr * .9, 0, .5), ("stem", .45, .5, b0)):
            part = spawn(actors, cyl, glass_m, (home[0], home[1], home[2] + (z0 + z1) / 2), (rr * 2, rr * 2, z1 - z0), 0, f"Picnic wine glass {i} {label}", ["picnic:glass"])
            part.attach_to_actor(body, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
        wine = spawn(actors, cyl, wine_m, (home[0], home[1], home[2] + b0 + 2), ((gr - .4) * 2, (gr - .4) * 2, 4), 0, f"Picnic wine {i}", ["picnic:wine"])
        items.append(body)
        liquids.append(wine)
        halves.append((b0 + gh) / 2)
    b = c["bottle"]
    home = c["homes"][2]["location"]
    br, bh = b["radiusCm"], b["heightCm"]
    body = spawn(actors, cyl, material(b["colour"]), (home[0], home[1], home[2] + bh * .65 / 2), (br * 2, br * 2, bh * .65), 0, "Picnic bottle", ["picnic:bottle"])
    pick_only(body)
    for label, colour, rr, z0, z1 in (("neck", b["colour"], br * .4, bh * .65, bh), ("label", b["label"], br * 1.01, bh * .27, bh * .53),
                                       ("seal", b["seal"], br * .43, bh * .875, bh)):
        part = spawn(actors, cyl, material(colour), (home[0], home[1], home[2] + (z0 + z1) / 2), (rr * 2, rr * 2, z1 - z0), 0, f"Picnic bottle {label}", ["picnic:bottle"])
        part.attach_to_actor(body, "", u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, u.AttachmentRule.KEEP_WORLD, False)
    items.append(body)
    halves.append(bh * .65 / 2)
    # the lanterns (a cage and its candle, glowing), shown at dusk
    lanterns = []
    lt = c["lantern"]
    for i, l in enumerate(c["lanterns"]):
        x, y, z = l["centre"]
        cage = spawn(actors, cube, material(lt["metal"]), (x, y, z + 1.25), (lt["radiusCm"] * 2, lt["radiusCm"] * 2, 2.5), 0, f"Picnic lantern {i}", ["picnic:lantern"])
        lanterns.append(cage)
        for label, colour, size, at, lit in (("top", lt["metal"], (lt["radiusCm"] * 2, lt["radiusCm"] * 2, 2.5), z + lt["heightCm"], True),
                                             ("candle", lt["wax"], (lt["radiusCm"], lt["radiusCm"], lt["heightCm"] * .45), z + lt["heightCm"] * .27, False),
                                             ("flame", lt["glow"], (2.5, 2.5, 5), z + lt["heightCm"] * .55, False)):
            mat = material(colour, lit=lit)
            lanterns.append(spawn(actors, cyl if label != "top" else cube, mat, (x, y, at), size, 0, f"Picnic lantern {i} {label}", ["picnic:lantern"]))
        for ox, oy in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
            lanterns.append(spawn(actors, cube, material(lt["metal"]), (x + ox * lt["radiusCm"], y + oy * lt["radiusCm"], z + lt["heightCm"] / 2),
                                  (1.2, 1.2, lt["heightCm"]), 0, f"Picnic lantern {i} post", ["picnic:lantern"]))
        # the candle's own light where the web draws a glow decal on the blanket (#2952: real light, not a halo)
        lamp = actors.spawn_actor_from_class(u.PointLight, u.Vector(x, y, z + lt["heightCm"] * .6))
        lamp.set_actor_label(f"Picnic lantern {i} light")
        lamp.tags = [u.Name(TAG), u.Name("picnic:lantern")]
        light = lamp.point_light_component
        light.set_mobility(u.ComponentMobility.MOVABLE)
        light.set_editor_properties({"intensity_units": u.LightUnits.CANDELAS, "intensity": CANDLE_CD,
                                     "attenuation_radius": lt["glowRadiusCm"] * 6, "source_radius": 1.0, "cast_shadows": False,
                                     "light_color": u.Color(r=255, g=176, b=92, a=255)})
        lanterns.append(lamp)
    # the line under the board (refusals and what E does)
    board = next(b for b in c["boxes"] if b["role"] == "board")
    line = actors.spawn_actor_from_class(u.TextRenderActor, u.Vector(board["centre"][0], board["centre"][1], board["centre"][2] + 32))
    line.set_actor_label("Picnic line")
    line.tags = [u.Name(TAG), u.Name("picnic:line")]
    text = sign_font.use(line.text_render)
    text.set_editor_properties({"world_size": 6.0, "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                "text_render_color": u.Color(r=24, g=36, b=64, a=255)})
    text.set_mobility(u.ComponentMobility.MOVABLE)
    # the controller
    ctl = actors.spawn_actor_from_class(cls, u.Vector(*c["site"]["centre"]))
    ctl.set_actor_label("Roof picnic")
    ctl.tags = [u.Name(TAG), u.Name("picnic:controller")]
    ctl.set_editor_properties({
        "Items": items, "Liquids": liquids, "Cheese": cheese, "Charcuterie": charcuterie, "FoodPicks": picks, "Lanterns": lanterns,
        "Line": line, "ItemAt": [u.Vector(*h["location"]) for h in c["homes"]], "ItemYaw": [0.0, 0.0, 0.0],
        "ItemMl": [c["rules"]["glassMl"], c["rules"]["glassMl"], c["rules"]["bottleMl"]], "ItemHeld": [False] * 3, "ItemMine": [False] * 3,
        "ItemHalf": halves, "Food": [c["rules"]["portions"]] * 2, "Keys": [False, False], "HeldNow": -1,
        "Centre": u.Vector(*c["site"]["centre"]), "Near": 600.0, "Reach": c["rules"]["reachCm"]})
    if not u.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the picnic in Level_kvarteret_interaction")
    return len(items), len(cheese) + len(charcuterie)


def main(argv):
    c = json.loads(CONTRACT.read_text(encoding="utf-8"))
    c["labels"] = {"glass": "vinglaset", "bottle": "vinflaskan"}
    digest = hashlib.sha256(CONTRACT.read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    for module in (__file__, inputs.__file__, pp.__file__, pad_input.__file__):
        digest.update(Path(module).read_text(encoding="utf-8").replace("\r\n", "\n").encode())
    signature = digest.hexdigest()
    existing = ASSETS.load_asset(PATH) if ASSETS.does_asset_exist(PATH) else None
    current = existing is not None and ASSETS.get_metadata_tag(existing, FLAG) == signature
    if "--check" in argv:
        if not current:
            raise RuntimeError("The roof picnic is missing or stale: run build_picnic.py")
        u.log(f"LUNDEN_PICNIC_OK {signature[:16]} (checked)")
        return
    cls = existing.generated_class() if current else build_blueprint(c)
    items, food = build_site(c, cls)
    bp = ASSETS.load_asset(PATH)
    ASSETS.set_metadata_tag(bp, FLAG, signature)
    ASSETS.save_loaded_asset(bp, only_if_is_dirty=False)
    u.log(f"LUNDEN_PICNIC_OK {signature[:16]} items={items} food={food}")


if __name__ == "__main__":
    main(sys.argv[1:])
