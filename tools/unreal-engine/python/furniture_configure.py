"""#3496: Konfigurera in Möblera om (src/rearrange.js beginConfig ... moveConfigured, src/configureview.js, #3484).

The hub holds the session. ConfigRows are the surfaces (rows of the Fabric arrays, furniture_fabric_graph.py) of the piece
ConfigId; ConfigNow is the choice each is tried with and ConfigBase its revision when the view opened. A choice is tried on
the piece itself, seen only here; packets that arrive meanwhile are kept in FabricChoices but not shown (ShowAccepted).
Klar sends everything that differs in one write, and ConfigEnd puts back whatever is not accepted.

Materials are stepped through here (FabricSets, FabricNames). The form's options are the launcher's: SendEdit `form` with the
form as it is, an option and a number of steps; its answer (FurnitureShape.cs FormAnswer) is the new form, why it cannot be
had, the row that shows it (furniture_shape.py) and the options' lines. Presses made meanwhile are added up in ConfigSteps.

Deviations: a line is stepped through (measures by whole 5 cm) instead of buttons, sliders and swatches, so that a gamepad
reaches everything; a loft bed that has no room says so but is not moved from the view."""

import unreal as u

import build_network as network
from build_network_peers import local_value, split, string_eq
import configure_view as view
from furniture_edit_graph import K, ME, S, remote
from furniture_preview import both, either, negate, trace, vector
import player_parts as pp

ARRAY = "KismetArrayLibrary:"
CAPTURE = "/Script/Engine.SceneCaptureComponent"
UMG = "/Script/UMG."
V, R = pp.class_path(view.VIEW), pp.class_path(view.ROW)
I64 = pp.BP.get_basic_type_by_name("int64")
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
FOV, PITCH = 26.0, 20.0  # src/configureview.js FOV; its pitch 0.38 rad
VARIABLES = {
    "ConfigId": pp.STRING, "ConfigName": pp.STRING, "ConfigRows": pp.array(pp.INT), "ConfigNow": pp.array(pp.STRING),
    "ConfigBase": pp.array(I64), "ConfigForm": pp.INT, "ConfigPiece": pp.INT, "ConfigProblem": pp.STRING,
    "ConfigKey": pp.STRING, "ConfigSteps": pp.INT, "ConfigAgain": pp.BOOL, "ConfigMoving": pp.BOOL,
    "ConfigActors": pp.array(ACTOR), "ConfigDirty": pp.INT, "ConfigYaw": pp.REAL, "ConfigSaving": pp.BOOL,
    # the lines: a form option's key or "m" and the number of the surface among ConfigRows; what each says; what is drawn now
    "ConfigKeys": pp.array(pp.STRING), "ConfigWords": pp.array(pp.STRING), "ConfigValues": pp.array(pp.STRING),
    "ConfigTips": pp.array(pp.STRING), "ConfigDrawn": pp.STRING,
    # what a piece put down elsewhere is saved with (furniture_preview.py PlacePiece)
    "MoveChoices": pp.STRING,
    "FabricNames": pp.BP.get_map_type(pp.STRING, pp.STRING), "FabricSets": pp.BP.get_map_type(pp.STRING, pp.STRING),
}
INSTANCE_FIELDS = ("FabricNames", "FabricSets")
FUNCTIONS = ("ShowAccepted", "SetMoveChoices", "ShapeFits", "ConfigAim", "ShowConfigure", "ConfigAsk", "ApplyForm", "ConfigWorn",
             "ConfigList", "ConfigDress", "ConfigCheck", "ConfigStep", "ConfigReset", "ConfigChanged", "ConfigSave", "ConfigMove",
             "ConfigEnd", "ConfigShoot", "ConfigTick")


def length(g, array):
    return g.pure(ARRAY + "Array_Length", TargetArray=array)


def number(g, value):
    return g.pure(S + "Conv_IntToString", InInt=value)


def clear(g, *names):
    for name in names:
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(name))


def append(g, name, item):
    g.run(ARRAY + "Array_Add", TargetArray=g.get(name), NewItem=item)


def put(g, name, index, item):
    g.run(ARRAY + "Array_Set", TargetArray=g.get(name), Index=index, Item=item, bSizeToFit=False)


def assign(g, name, value):
    """Set an existing local variable."""
    setter = g.at(g.g.add_set_local_variable_node(name))
    g.step(setter)
    pp.feed(setter, name, value)


def valid(g, thing):
    return g.pure(K + "IsValid", Object=thing)


def is_open(g):
    return g.get("Open", V, g.get("ConfigView"))


def capital(g, text):
    return network.join(g, [g.pure(S + "ToUpper", SourceString=g.pure(S + "Left", SourceString=text, Count=1)),
                            g.pure(S + "RightChop", SourceString=text, Count=1)])


def name_of(g, *key):
    return pp.out(g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricNames"), Key=network.join(g, list(key))), "Value")


def choices_of(g, row):
    """The surface's choices in the web's order, "id<tab>name" each."""
    found = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricSets"), Key=g.item(g.get("FabricCatalogues"), row))
    return split(g, pp.out(found, "Value"), "\n")


def accepted(bp):
    """After SetFabricOn, before ApplyFabricPacket (furniture_fabric_graph.build)."""
    # A choice someone else saved waits while its surface is being configured: ConfigEnd shows it.
    g, p = pp.function(bp, "ShowAccepted", [("Index", pp.INT), ("Choice", pp.STRING)])
    g.branch(negate(g, g.pure(ARRAY + "Array_Contains", TargetArray=g.get("ConfigRows"), ItemToFind=p["Index"])))
    g.run(ME + "SetFabricOn", Index=p["Index"], Choice=p["Choice"])


def accept(bp):
    """Before furniture_preview.use, whose PlacePiece reads what SetMoveChoices keeps."""
    g, p = pp.function(bp, "SetMoveChoices", [("Text", pp.STRING)])
    g.set("MoveChoices", p["Text"])

    # On the piece: src/rearrange.js fits, the footprint's rectangles against the walls where the piece stands
    # (FloorSpot's trace, which takes the whole box)
    g, _ = pp.function(bp, "ShapeFits", outputs=[("Fits", pp.BOOL)])
    g.run(ME + "Aim", IgnoreFurniture=True)  # (fills AimActors, which the trace passes over: with every piece, only the walls are left)
    other, _, done = g.loop(g.get("Receivers"))
    g.run(ARRAY + "Array_Append", TargetArray=g.get("AimActors"), SourceArray=remote(g, other, "FurnitureParts"))
    g = g.fork(done, 400)
    at = g.pure("Actor:K2_GetActorLocation", target=g.get("FurnitureActor"))
    turn = g.pure("Actor:K2_GetActorRotation", target=g.get("FurnitureActor"))
    half, i, done = g.loop(g.get("BlockHalf"))
    w, d, _ = vector(g, half)
    x, y, _ = vector(g, g.item(g.get("BlockOffset"), i))
    middle = g.op("MakeVector", X=x, Y=y, Z=vector(g, g.get("FootprintOffset"))[2])
    centre = g.op("Add_VectorVector", A=at, B=g.op("GreaterGreater_VectorRotator", A=middle, B=turn))
    size = g.op("MakeVector", X=g.op("Subtract_DoubleDouble", A=w, B=1), Y=g.op("Subtract_DoubleDouble", A=d, B=1), Z=vector(g, g.get("Footprint"))[2])
    wall = trace(g, "BoxTraceSingle", centre, g.op("Add_VectorVector", A=centre, B=g.op("MakeVector", X=0, Y=0, Z=0.2)), HalfSize=size, Orientation=turn)
    g.branch(pp.out(wall, "ReturnValue"))
    g.ret(Fits=False)
    g.fork(done, 700).ret(Fits=True)


def build(bp):
    """Inside furniture_preview.use, after BeginPiece and before UseFurniture."""
    row_ref, view_ref = (pp.BP.get_object_reference_type(u.load_class(None, path)) for path in (R, V))
    pp.variables(bp, {"ConfigView": view_ref, "ConfigItems": pp.array(row_ref),
                      "ConfigLens": pp.BP.get_object_reference_type(u.SceneCaptureComponent2D.static_class())})

    # ConfigWorn(Row): is the surface on the piece as it is now (the bunk's bedding is not on the loft bed)? A surface
    # without cloth of its own is the rug's pile.
    g, p = pp.function(bp, "ConfigWorn", [("Row", pp.INT)], [("Worn", pp.BOOL)])
    bare = local_value(g, "Bare", pp.BOOL, True)
    of, i, done = g.loop(g.get("FabricSlotOf"))
    g.branch(g.op("EqualEqual_IntInt", A=of, B=p["Row"]))
    mesh = g.item(g.get("FabricSlotMeshes"), i)
    g.branch(valid(g, mesh))
    assign(g, "Bare", False)
    g.branch(negate(g, g.get("bHidden", "/Script/Engine.Actor", g.pure("ActorComponent:GetOwner", target=mesh))))
    g.ret(Worn=True)
    g.fork(done, 700).ret(Worn=bare)

    # ConfigDress(): new lines only when they are other lines, so that the button in focus keeps it
    g, _ = pp.function(bp, "ConfigDress")
    g.branch(valid(g, g.get("ConfigView")))
    keys = g.pure(S + "JoinStringArray", SourceArray=g.get("ConfigKeys"), Separator="|")
    same = g.branch(negate(g, string_eq(g, keys, g.get("ConfigDrawn"))))
    g.set("ConfigDrawn", keys)
    g.run(V + ":ClearRows", g.get("ConfigView"))
    clear(g, "ConfigItems")
    key, i, built = g.loop(g.get("ConfigKeys"))
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", R)
    pp.feed(made, "OwningPlayer", g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    g.step(made)
    append(g, "ConfigItems", pp.out(made, "ReturnValue"))
    g.run(V + ":AddRow", g.get("ConfigView"), Row=pp.out(made, "ReturnValue"))
    # the line last pressed keeps the focus, else the first has it
    g.branch(either(g, g.op("EqualEqual_IntInt", A=i, B=0), string_eq(g, key, g.get("ConfigKey"))))
    g.run(V + ":FocusRow", g.get("ConfigView"), Row=pp.out(made, "ReturnValue"))
    g = g.fork(built, 900)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(same, pp.inp(merge, "execute"))
    item, i, _ = g.loop(g.get("ConfigItems"))
    g.run(R + ":Dress", item, Words=g.item(g.get("ConfigWords"), i), Choice=g.item(g.get("ConfigValues"), i), Tip=g.item(g.get("ConfigTips"), i))

    # ConfigList(Lines): the form's lines from the launcher's answer (nothing while there is none) and a line per material
    g, p = pp.function(bp, "ConfigList", [("Lines", pp.array(pp.STRING))])
    clear(g, "ConfigKeys", "ConfigWords", "ConfigValues", "ConfigTips")
    line, i, done = g.loop(p["Lines"])
    g.branch(g.op("Greater_IntInt", A=i, B=3))
    parts = split(g, line, "\t")
    g.branch(g.op("EqualEqual_IntInt", A=length(g, parts), B=4))
    for k, name in enumerate(("ConfigKeys", "ConfigWords", "ConfigValues", "ConfigTips")):
        append(g, name, g.item(parts, k))
    g = g.fork(done, 700)
    row, k, done = g.loop(g.get("ConfigRows"))
    g.branch(g.op("NotEqual_IntInt", A=k, B=g.get("ConfigForm")))
    g.branch(pp.out(g.node_of(ME + "ConfigWorn", Row=row), "Worn"))
    called = local_value(g, "Called", pp.STRING, "")
    assign(g, "Called", "")
    choice, _, named = g.loop(choices_of(g, row))
    parts = split(g, choice, "\t")
    g.branch(string_eq(g, g.item(parts, 0), g.item(g.get("ConfigNow"), k)))
    assign(g, "Called", g.item(parts, 1))
    g = g.fork(named, 1300)
    append(g, "ConfigKeys", network.join(g, ["m", number(g, k)]))
    append(g, "ConfigWords", name_of(g, g.get("ConfigId"), "/", g.item(g.get("FabricSurfaces"), row)))
    append(g, "ConfigValues", called)
    append(g, "ConfigTips", "")
    g = g.fork(done, 1600)
    g.run(ME + "ConfigDress")
    g.set("ConfigDirty", 3)  # (the parts, their materials and the lens settle)

    # ConfigCheck(): src/rearrange.js configProblem, and what the view then offers
    g, _ = pp.function(bp, "ConfigCheck")
    g.branch(valid(g, g.get("ConfigView")))

    def said(g, words, ready, elsewhere=False):
        g.run(V + ":SetStatus", g.get("ConfigView"), Words=words, Ready=ready, Elsewhere=elsewhere)
    fine = g.branch(negate(g, network.empty(g, g.get("ConfigProblem"))))
    said(g, g.get("ConfigProblem"), False)
    g = g.fork(fine, 400)
    form = g.get("ConfigForm")
    shaped = g.branch(both(g, g.op("GreaterEqual_IntInt", A=form, B=0), g.op("GreaterEqual_IntInt", A=g.get("ConfigPiece"), B=0)))
    said(g.fork(shaped, 1500), "", True)
    row = g.item(g.get("ConfigRows"), form)
    choice = g.item(g.get("ConfigNow"), form)
    changed = g.branch(negate(g, string_eq(g, choice, g.item(g.get("FabricChoices"), row))))
    said(g.fork(changed, 1300), "", True)
    # the loft bed's own rules, with their reason (furniture_loft.py)
    allowed = g.run(ME + "PermitLoft", Row=row, Choice=choice)
    refused = g.branch(pp.out(allowed, "Allowed"))
    said(g.fork(refused, 1100), g.get("StatusText"), False)
    here = g.run(ME + "ShapeFits", target=g.item(g.get("Receivers"), g.get("ConfigPiece")))
    sofa = g.pure(ARRAY + "Array_Contains", TargetArray=g.get("ShapeRows"), ItemToFind=row)
    crowded = g.branch(either(g, negate(g, sofa), pp.out(here, "Fits")))
    said(g, "", True)
    g = g.fork(crowded, 900)
    said(g, network.join(g, [capital(g, g.get("ConfigName")), " får inte plats här. Flytta den dit den får plats."]), False, True)

    # ConfigAsk(Key, Steps): one question at a time
    g, p = pp.function(bp, "ConfigAsk", [("Key", pp.STRING), ("Steps", pp.INT)])
    waiting = g.branch(network.empty(g, g.get("EditToken")))
    later = g.fork(waiting, 500)
    later.set("ConfigSteps", later.op("Add_IntInt", A=p["Steps"], B=later.op(
        "SelectInt", A=later.get("ConfigSteps"), B=0, bPickA=string_eq(later, p["Key"], later.get("ConfigKey")))))
    later.set("ConfigKey", p["Key"])
    later.set("ConfigAgain", True)
    g.run(ME + "SendEdit", Verb="form", Argument=network.join(g, [
        g.get("ConfigId"), g.item(g.get("ConfigNow"), g.get("ConfigForm")), p["Key"], number(g, p["Steps"])], "\t"))

    g, p = pp.function(bp, "ApplyForm", [("Packet", pp.STRING)])
    lines = local_value(g, "Lines", pp.array(pp.STRING), split(g, p["Packet"], "\n"))
    g.branch(both(g, g.op("GreaterEqual_IntInt", A=length(g, lines), B=4), negate(g, g.get("ConfigMoving")),
                  g.op("Greater_IntInt", A=length(g, g.get("ConfigRows")), B=g.get("ConfigForm")), g.op("GreaterEqual_IntInt", A=g.get("ConfigForm"), B=0)))
    fresh = g.branch(negate(g, both(g, g.get("ConfigAgain"), network.empty(g, g.get("ConfigKey")))))  # (Återställ original was pressed meanwhile)
    put(g, "ConfigNow", g.get("ConfigForm"), g.item(lines, 1))
    g.set("ConfigProblem", g.item(lines, 2))
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    seen = g.fork(pp.out(steps, "then_0"), 700)
    seen.branch(network.empty(seen, seen.get("ConfigProblem")))
    plain = seen.branch(negate(seen, network.empty(seen, seen.item(lines, 3))))
    seen.run(ME + "KeepShape", Line=seen.item(lines, 3))
    merge = seen.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    seen.step(merge)
    pp.link(plain, pp.inp(merge, "execute"))
    seen.run(ME + "SetFabricOn", Index=seen.item(seen.get("ConfigRows"), seen.get("ConfigForm")), Choice=seen.item(lines, 1))
    g.run(ME + "ConfigList", Lines=lines)
    g.run(ME + "ConfigCheck")
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", g.get("ConfigAgain"))
    g.step(merge)
    pp.link(fresh, pp.inp(merge, "execute"))
    g.set("ConfigAgain", False)
    more = local_value(g, "More", pp.INT, g.get("ConfigSteps"))
    g.set("ConfigSteps", 0)
    g.run(ME + "ConfigAsk", Key=g.get("ConfigKey"), Steps=more)

    # ConfigStep(Line, Steps): a press on one line
    g, p = pp.function(bp, "ConfigStep", [("Line", pp.INT), ("Steps", pp.INT)])
    key = g.item(g.get("ConfigKeys"), p["Line"])
    shape = g.branch(both(g, g.pure(S + "StartsWith", SourceString=key, InPrefix="m"), g.pure(S + "IsNumeric", SourceString=g.pure(
        S + "RightChop", SourceString=key, Count=1))))
    k = local_value(g, "Surface", pp.INT, g.pure(S + "Conv_StringToInt", InString=g.pure(S + "RightChop", SourceString=key, Count=1)))
    row = local_value(g, "Row", pp.INT, g.item(g.get("ConfigRows"), k))
    listed = local_value(g, "Listed", pp.array(pp.STRING), choices_of(g, row))
    at = local_value(g, "At", pp.INT, 0)
    choice, i, done = g.loop(listed)
    g.branch(string_eq(g, g.item(split(g, choice, "\t"), 0), g.item(g.get("ConfigNow"), k)))
    assign(g, "At", i)
    g = g.fork(done, 700)
    count = length(g, listed)
    to = g.op("Percent_IntInt", A=g.op("Add_IntInt", A=g.op("Add_IntInt", A=at, B=p["Steps"]), B=g.op("Multiply_IntInt", A=count, B=100)), B=count)
    chosen = local_value(g, "Chosen", pp.array(pp.STRING), split(g, g.item(listed, to), "\t"))
    put(g, "ConfigNow", k, g.item(chosen, 0))
    g.run(ME + "SetFabricOn", Index=row, Choice=g.item(chosen, 0))
    put(g, "ConfigValues", p["Line"], g.item(chosen, 1))
    g.run(ME + "ConfigDress")
    g.run(ME + "ConfigCheck")
    g.set("ConfigDirty", 3)
    g = g.fork(shape, 1100)
    g.run(ME + "ConfigAsk", Key=key, Steps=p["Steps"])

    g, _ = pp.function(bp, "ConfigReset")
    row, k, done = g.loop(g.get("ConfigRows"))
    put(g, "ConfigNow", k, "original")
    g.run(ME + "SetFabricOn", Index=row, Choice="original")
    g = g.fork(done, 500)
    g.set("ConfigProblem", "")
    g.set("ConfigKey", "")
    g.set("ConfigSteps", 0)
    bare = g.branch(g.op("GreaterEqual_IntInt", A=g.get("ConfigForm"), B=0))
    g.run(ME + "ConfigAsk", Key="", Steps=0)
    g = g.fork(bare, 900)
    g.run(ME + "ConfigList", Lines=split(g, "", "\n"))
    g.run(ME + "ConfigCheck")

    # ConfigChanged() -> Text, Count: id, surface, choice and revision of everything that differs from what is saved
    g, _ = pp.function(bp, "ConfigChanged", outputs=[("Text", pp.STRING), ("Count", pp.INT)])
    rows = local_value(g, "Rows", pp.array(pp.STRING), split(g, "", "\n"))
    g.run(ARRAY + "Array_Clear", TargetArray=rows)
    row, k, done = g.loop(g.get("ConfigRows"))
    now = g.item(g.get("ConfigNow"), k)
    g.branch(negate(g, string_eq(g, now, g.item(g.get("FabricChoices"), row))))
    g.run(ARRAY + "Array_Add", TargetArray=rows, NewItem=network.join(g, [
        g.get("ConfigId"), g.item(g.get("FabricSurfaces"), row), now, g.pure(S + "Conv_Int64ToString", InInt=g.item(g.get("ConfigBase"), k))], "\t"))
    g.fork(done, 700).ret(Text=g.pure(S + "JoinStringArray", SourceArray=rows, Separator="\t"), Count=length(g, rows))

    # ConfigEnd(): the view closes and the piece shows what is saved
    g, _ = pp.function(bp, "ConfigEnd")
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    shut = g.fork(pp.out(steps, "then_0"), 500)
    shut.branch(valid(shut, shut.get("ConfigView")))
    shut.branch(is_open(shut))
    shut.run(V + ":End", shut.get("ConfigView"))
    g.set("ConfigMoving", False)
    g.set("ConfigSaving", False)
    g.set("ConfigAgain", False)
    row, k, done = g.loop(g.get("ConfigRows"))
    saved = g.item(g.get("FabricChoices"), row)
    g.branch(negate(g, string_eq(g, saved, g.item(g.get("FabricShown"), row))))
    g.run(ME + "SetFabricOn", Index=row, Choice=saved)
    g = g.fork(done, 900)
    clear(g, "ConfigRows", "ConfigNow", "ConfigBase", "ConfigActors")

    g, _ = pp.function(bp, "ConfigSave")
    g.branch(both(g, network.empty(g, g.get("EditToken")), network.empty(g, g.get("ConfigProblem"))))
    made = g.run(ME + "ConfigChanged")
    same = g.branch(g.op("Greater_IntInt", A=pp.out(made, "Count"), B=0))
    none = g.fork(same, 500)
    none.run(ME + "ConfigEnd")
    none.run(ME + "Notice", Text="Inget ändrades.")
    g.run(ME + "SendEdit", Verb="material", Argument=pp.out(made, "Text"))
    lost = g.branch(negate(g, network.empty(g, g.get("EditToken"))))
    down = g.fork(lost, 800)
    down.run(V + ":SetStatus", down.get("ConfigView"), Words=down.get("StatusText"), Ready=True, Elsewhere=False)
    g.set("ConfigSaving", True)
    g.set("DoneText", network.join(g, ["Valen för ", g.get("ConfigName"), " är sparade och delas med alla."]))
    g.run(V + ":SetStatus", g.get("ConfigView"), Words="Sparar …", Ready=False, Elsewhere=False)

    # ConfigMove(): src/rearrange.js moveConfigured, the piece in hand with its new form, both saved where it is put down
    g, _ = pp.function(bp, "ConfigMove")
    g.branch(both(g, network.empty(g, g.get("EditToken")), g.op("GreaterEqual_IntInt", A=g.get("ConfigPiece"), B=0)))
    made = g.run(ME + "ConfigChanged")
    piece = g.item(g.get("Receivers"), g.get("ConfigPiece"))
    g.run(ME + "SetMoveChoices", target=piece, Text=network.join(g, [number(g, pp.out(made, "Count")), pp.out(made, "Text")], "\t"))
    g.set("ConfigMoving", True)
    g.run(V + ":End", g.get("ConfigView"))
    g.run(ME + "BeginPiece", target=piece)

    # ConfigShoot(): the piece alone, from ConfigYaw, its colours and then its normals
    g, _ = pp.function(bp, "ConfigShoot")
    ready = g.g.add_branch_node()
    g.step(ready)
    pp.feed(ready, "Condition", negate(g, valid(g, g.get("ConfigLens"))))
    part = g.pure("Actor:AddComponentByClass", Class=CAPTURE + "2D", bManualAttachment=True, RelativeTransform=g.op("MakeTransform", Scale="1,1,1"))
    g.set("ConfigLens", g.cast(part, ["CastToActor"], u.Actor.static_class(), u.SceneCaptureComponent2D.static_class()))
    for field, value, kind in (("bCaptureEveryFrame", False, ""), ("bCaptureOnMovement", False, ""), ("PrimitiveRenderMode", "PRM_UseShowOnlyList", ""),
                               ("FOVAngle", FOV, "2D")):
        g.set(field, value, CAPTURE + kind, g.get("ConfigLens"))
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(pp.out(ready, "else"), pp.inp(merge, "execute"))
    clear(g, "ConfigActors")
    moved = g.branch(g.op("GreaterEqual_IntInt", A=g.get("ConfigPiece"), B=0))
    part, _, own = g.loop(remote(g, g.item(g.get("Receivers"), g.get("ConfigPiece")), "FurnitureParts"))
    g.branch(negate(g, g.get("bHidden", "/Script/Engine.Actor", part)))
    append(g, "ConfigActors", part)
    # what has no receiver (a curtain, a towel) is the cloth itself; of the curtain's two sets only the drawn one is seen
    g = g.fork(moved, 900)
    of, i, cloth = g.loop(g.get("FabricSlotOf"))
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=g.get("ConfigRows"), ItemToFind=of))
    mesh = g.item(g.get("FabricSlotMeshes"), i)
    g.branch(valid(g, mesh))
    g.branch(negate(g, g.get("bHidden", "/Script/Engine.Actor", g.pure("ActorComponent:GetOwner", target=mesh))))
    g.run(ARRAY + "Array_AddUnique", TargetArray=g.get("ConfigActors"), NewItem=g.pure("ActorComponent:GetOwner", target=mesh))
    g = g.fork(own, 1300)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(cloth, pp.inp(merge, "execute"))
    g.branch(g.op("Greater_IntInt", A=length(g, g.get("ConfigActors")), B=0))
    box = g.node_of("GameplayStatics:GetActorArrayBounds", Actors=g.get("ConfigActors"), bOnlyCollidingComponents=False)
    centre, extent = pp.out(box, "Center"), pp.out(box, "BoxExtent")
    # the piece's front is its local +Y (the web's +z) and the lens looks back at it; a curtain or a towel, whose mesh knows
    # no front, is seen from where the player stands. A rug and a flat thing: more from above.
    ahead = g.op("BreakRotator", result="Yaw", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=g.pure(
        "GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)))
    facing = local_value(g, "Front", pp.REAL, g.op("SelectFloat", A=g.op("Subtract_DoubleDouble", A=g.op(
        "BreakRotator", result="Yaw", InRot=g.pure("Actor:K2_GetActorRotation", target=g.item(g.get("ConfigActors"), 0))), B=90.0), B=ahead,
        bPickA=g.op("GreaterEqual_IntInt", A=g.get("ConfigPiece"), B=0)))
    flat = g.op("Less_DoubleDouble", A=vector(g, extent)[2], B=8.0)
    look = local_value(g, "Look", pp.ROT, g.op("MakeRotator", Roll=0, Pitch=g.op("SelectFloat", A=-55.0, B=-PITCH, bPickA=flat), Yaw=g.op(
        "Subtract_DoubleDouble", A=facing, B=g.get("ConfigYaw"))))
    away = g.op("Divide_DoubleDouble", A=g.op("VSize", A=extent), B=g.op("DegSin", A=FOV / 2))
    at = g.op("Subtract_VectorVector", A=centre, B=g.op("Multiply_VectorFloat", A=g.op("GetForwardVector", InRot=look), B=away))
    g.run("SceneComponent:K2_SetWorldLocationAndRotation", g.get("ConfigLens"), NewLocation=at, NewRotation=look, bSweep=False, bTeleport=True)
    paint = g.pure(UMG + "Image:GetDynamicMaterial", g.get("Picture", V, g.get("ConfigView")))
    level = g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.op("BreakRotator", result="Yaw", InRot=look))
    for name, way in (("Side", g.op("GetRightVector", InRot=level)), ("Toward", g.op("Multiply_VectorFloat", A=g.op("GetForwardVector", InRot=level), B=-1))):
        g.run("MaterialInstanceDynamic:SetVectorParameterValue", paint, ParameterName=name, Value=g.op("Conv_VectorToLinearColor", InVec=way))
    g.set("ShowOnlyActors", g.get("ConfigActors"), CAPTURE, g.get("ConfigLens"))
    for name, source, _ in view.LAYERS:
        g.set("CaptureSource", source, CAPTURE, g.get("ConfigLens"))
        g.set("TextureTarget", g.get(name + "Target", V, g.get("ConfigView")), CAPTURE + "2D", g.get("ConfigLens"))
        g.run("SceneCaptureComponent2D:CaptureScene", g.get("ConfigLens"))

    # ConfigAim() -> Id: the piece in hand, the one aimed at, or whose cloth is
    g, _ = pp.function(bp, "ConfigAim", outputs=[("Id", pp.STRING)])
    piece, _, none = g.loop(g.get("Receivers"))
    g.branch(remote(g, piece, "Previewing"))
    g.ret(Id=remote(g, piece, "FurnitureId"))
    g = g.fork(none, 500)
    worn = g.run(ME + "Aim", IgnoreFurniture=False)
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = local_value(g, "Seen", ACTOR, pp.out(worn, "HitActor"))
    piece, _, none = g.loop(g.get("Receivers"))
    g.branch(both(g, pp.out(worn, "Hit"), g.pure(ARRAY + "Array_Contains", TargetArray=remote(g, piece, "FurnitureParts"), ItemToFind=hit)))
    own = remote(g, piece, "FurnitureId")
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=g.get("FabricIds"), ItemToFind=own))
    g.ret(Id=own)
    g = g.fork(none, 900)
    row = g.node_of(ME + "FabricAt", Point=pp.out(ray, "Point"), Actor=hit)
    nothing = g.branch(both(g, either(g, pp.out(worn, "Hit"), pp.out(ray, "Hit")), g.op("GreaterEqual_IntInt", A=pp.out(row, "Index"), B=0)))
    g.ret(Id=g.item(g.get("FabricIds"), pp.out(row, "Index")))
    g.fork(nothing, 1200).ret(Id="")

    # ShowConfigure(Id): the view for that piece, or for the one aimed at
    g, p = pp.function(bp, "ShowConfigure", [("Id", pp.STRING)])
    g.branch(both(g, g.get("Editing"), network.empty(g, g.get("EditToken"))))
    free = g.branch(negate(g, g.pure(ME + "Busy", result="Busy")))
    g.fork(free, 400).run(ME + "Notice", Text="Lägg ifrån dig det du håller och res dig först.")
    known = g.branch(g.get("FabricKnown"))
    g.fork(known, 600).run(ME + "Notice", Text="Väntar på de gemensamma valen. Försök igen om en stund.")
    aimed = g.run(ME + "ConfigAim")
    wanted = local_value(g, "Wanted", pp.STRING, g.op("SelectString", A=pp.out(aimed, "Id"), B=p["Id"], bPickA=network.empty(g, p["Id"])))
    some = g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=g.get("FabricIds"), ItemToFind=wanted))
    g.fork(some, 800).run(ME + "Notice", Text="Sikta på en möbel, matta, gardin eller handduk som går att konfigurera.")
    piece, _, done = g.loop(g.get("Receivers"))
    g.run(ME + "CancelPreview", target=piece)
    g.run(ME + "CancelFabric", target=piece)
    g = g.fork(done, 700)
    g.run(ME + "ConfigEnd")
    g.set("ConfigId", wanted)
    g.set("ConfigForm", -1)
    g.set("ConfigPiece", -1)
    g.set("ConfigName", name_of(g, wanted))
    for name, value in (("ConfigProblem", ""), ("ConfigKey", ""), ("ConfigSteps", 0), ("ConfigAgain", False), ("ConfigSaving", False),
                        ("ConfigDrawn", ""), ("ConfigYaw", 28.6)):  # (0.5 rad: the piece's front, a little from the side)
        g.set(name, value)
    clear(g, "ConfigActors", "ConfigItems")
    one, i, done = g.loop(g.get("FabricIds"))
    g.branch(string_eq(g, one, wanted))
    append(g, "ConfigRows", i)
    append(g, "ConfigNow", g.item(g.get("FabricChoices"), i))
    append(g, "ConfigBase", g.item(g.get("FabricRevisions"), i))
    g.branch(string_eq(g, g.item(g.get("FabricSurfaces"), i), "variant"))
    g.set("ConfigForm", g.op("Subtract_IntInt", A=length(g, g.get("ConfigRows")), B=1))
    g = g.fork(done, 1100)
    piece, i, done = g.loop(g.get("Receivers"))
    g.branch(string_eq(g, remote(g, piece, "FurnitureId"), wanted))
    g.set("ConfigPiece", i)
    g.set("ConfigName", remote(g, piece, "PieceName"))
    g = g.fork(done, 1400)
    made = g.named("UserInterface|CreateWidget")
    pp.feed(made, "Class", V)
    pp.feed(made, "OwningPlayer", g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0))
    g.step(made)
    g.branch(valid(g, pp.out(made, "ReturnValue")))
    g.set("ConfigView", pp.out(made, "ReturnValue"))
    g.run(UMG + "UserWidget:AddToViewport", g.get("ConfigView"), ZOrder=8)
    g.run(V + ":Begin", g.get("ConfigView"))
    g.run(V + ":SetTitle", g.get("ConfigView"), Words=network.join(g, ["Konfigurera ", g.get("ConfigName")]))
    # the first lines are the materials; the form's come with the launcher's answer
    g.run(ME + "ConfigList", Lines=split(g, "", "\n"))
    g.run(ME + "ConfigCheck")
    g.branch(g.op("GreaterEqual_IntInt", A=g.get("ConfigForm"), B=0))
    g.run(ME + "ConfigAsk", Key="", Steps=0)

    # ConfigTick(): the hub, each frame
    g, _ = pp.function(bp, "ConfigTick")
    g.branch(g.op("Greater_IntInt", A=length(g, g.get("ConfigRows")), B=0))
    here = g.branch(g.get("ConfigMoving"))
    # put down, put away or cancelled: PlacePiece keeps the preview until the answer has come
    g.branch(negate(g, remote(g, g.item(g.get("Receivers"), g.get("ConfigPiece")), "Previewing")))
    g.run(ME + "ConfigEnd")
    g = g.fork(here, 400)
    g.branch(both(g, valid(g, g.get("ConfigView")), is_open(g)))
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    turn = g.fork(pp.out(steps, "then_0"), 800)
    turned = turn.get("Turned", V, turn.get("ConfigView"))
    turn.branch(turn.op("NotEqual_DoubleDouble", A=turned, B=0.0))
    turn.set("ConfigYaw", turn.op("Add_DoubleDouble", A=turn.get("ConfigYaw"), B=turned))
    turn.set("Turned", 0.0, V, turn.get("ConfigView"))
    turn.set("ConfigDirty", turn.op("Max", A=1, B=turn.get("ConfigDirty")))
    steps = g.named("Utilities|FlowControl|Sequence")
    g.step(steps, exec_out="then_1")
    shot = g.fork(pp.out(steps, "then_0"), 1100)
    shot.branch(shot.op("Greater_IntInt", A=shot.get("ConfigDirty"), B=0))
    shot.set("ConfigDirty", shot.op("Subtract_IntInt", A=shot.get("ConfigDirty"), B=1))
    shot.run(ME + "ConfigShoot")
    asked = local_value(g, "Wish", pp.STRING, g.get("Asked", V, g.get("ConfigView")))
    g.set("Asked", "", V, g.get("ConfigView"))
    g.branch(negate(g, g.get("ConfigSaving")))
    for i, (what, function) in enumerate((("cancel", "ConfigEnd"), ("reset", "ConfigReset"), ("done", "ConfigSave"), ("move", "ConfigMove")), 1):
        other = g.branch(string_eq(g, asked, what))
        g.run(ME + function)
        g.ret()
        g = g.fork(other, 1100 + 300 * i)
    item, i, _ = g.loop(g.get("ConfigItems"))
    step = g.get("Step", R, item)
    g.branch(g.op("NotEqual_IntInt", A=step, B=0))
    pressed = local_value(g, "Pressed", pp.INT, step)
    g.set("Step", 0, R, item)
    g.run(ME + "ConfigStep", Line=i, Steps=pressed)
    g.ret()  # (the lines may be others now)


def names(measured, items, kinds):
    """FabricNames and FabricSets of the rugs and the upholstery (src/materialcatalog.js, the surfaces' own names); a piece is
    called what its receiver calls it (furniture_layout.py PieceName)."""
    named = {row["webId"]: kinds.get(row["webId"].split("-")[1], row["name"] or "möbeln") for row in items if row["webId"] and row["kind"] == "furniture"}
    sets = {}
    line = lambda choices: "\n".join(c["id"] + "\t" + c["name"] for c in choices)  # noqa: E731
    for spec in measured["surfaces"]:
        tall = (spec.get("pile") or {}).get("tall")
        named[spec["id"] + "/textile"] = "Mattans tyg"
        sets["matta" if not tall else "matta|" + tall["choice"]] = line(spec["choices"] + ([{"id": tall["choice"], "name": tall["name"]}] if tall else []))
        if spec.get("pile"):
            named[spec["id"] + "/" + spec["pile"]["surface"]] = "Lugg"
            sets["lugg"] = line(spec["pile"]["choices"])
    upholstery = measured.get("upholstery") or {"choices": [], "surfaces": []}
    sets["klädsel"] = line(upholstery["choices"])
    for spec in upholstery["surfaces"]:
        named[spec["id"] + "/" + spec["surface"]] = spec["name"]
    return named, sets


def curtain_names(hub, spec):
    """furniture_fabric_assets.bind_curtains adds its rows later (build_curtains)."""
    named, sets = (dict(hub.get_editor_property(name).items()) for name in ("FabricNames", "FabricSets"))
    sets["gardin"] = "\n".join(c["id"] + "\t" + c["name"] for c in spec["choices"])
    for row in spec["surfaces"]:
        named[row["id"]] = (row["name"] or "gardinerna") + (f" ({row['room']})" if row.get("room") else "")  # (src/main.js curtainMaterialTargets)
        named[row["id"] + "/" + row["surface"]] = "Gardinernas tyg"
    hub.set_editor_property("FabricNames", named)
    hub.set_editor_property("FabricSets", sets)
