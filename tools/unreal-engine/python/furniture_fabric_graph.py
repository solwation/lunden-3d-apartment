"""Preview and confirm only the round bedroom rug's exported textile choices."""

import unreal as u

import build_network as network
from build_network_peers import local_value, split, string_eq
from furniture_edit_graph import K, ME, S, T, connection
import player_parts as pp

MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
I64 = pp.BP.get_basic_type_by_name("int64")
FUNCTIONS = ("SetFabric", "CancelFabric", "SelectFabric", "ConfirmFabric", "SyncFabric")
VARIABLES = {
    "FabricActor": ACTOR, "FabricId": pp.STRING, "FabricSurface": pp.STRING, "FabricLabels": pp.STRING,
    "FabricCentre": pp.VEC, "FabricRadius": pp.REAL,
    "FabricMaterials": pp.BP.get_map_type(pp.STRING, MATERIAL),
    "FabricAliases": pp.BP.get_map_type(pp.STRING, pp.STRING),
    "FabricKnown": pp.BOOL, "FabricChoice": pp.STRING, "FabricPreview": pp.STRING,
    "FabricRevision": I64, "FabricBase": I64,
}
INSTANCE_FIELDS = ("FabricActor", "FabricId", "FabricSurface", "FabricLabels", "FabricMaterials", "FabricAliases", "FabricCentre", "FabricRadius")


def build(bp):
    g, p = pp.function(bp, "SetFabric", [("Choice", pp.STRING)])
    actor = g.get("FabricActor")
    g.branch(g.pure(K + "IsValid", Object=actor))
    visible = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(g.pure(K + "IsValid", Object=visible))
    matches = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricMaterials"), Key=p["Choice"])
    g.branch(pp.out(matches, "ReturnValue"))
    g.run("PrimitiveComponent:SetMaterial", target=visible, ElementIndex=0, Material=pp.out(matches, "Value"))

    g, _ = pp.function(bp, "CancelFabric")
    g.branch(g.op("Not_PreBool", A=network.empty(g, g.get("FabricPreview"))))
    g.set("FabricPreview", "")
    saved = g.get("FabricChoice")
    original = g.op("SelectString", A="original", B=saved, bPickA=network.empty(g, saved))
    g.run(ME + "SetFabric", Choice=original)

    g, _ = pp.function(bp, "ConfirmFabric")
    choice = g.get("FabricPreview")
    g.branch(g.op("Not_PreBool", A=network.empty(g, choice)))
    base = g.pure(S + "Conv_Int64ToString", InInt=g.get("FabricBase"))
    command = network.join(g, [g.get("FabricId"), g.get("FabricSurface"), choice, base], "\t")
    g.run(ME + "SendEdit", Verb="material", Argument=command)

    g, p = pp.function(bp, "SelectFabric", [("Input", pp.STRING)])
    g.branch(network.empty(g, g.get("EditToken")))
    actor = g.get("FabricActor")
    available = g.branch(g.pure(K + "IsValid", Object=actor))
    g.fork(available, 360).run(ME + "Notice", Text="Mattans tygval är inte tillgängliga.")
    known = g.branch(g.get("FabricKnown"))
    g.fork(known, 580).run(ME + "Notice", Text="Väntar på det gemensamma tygvalet.")
    arg = g.pure(S + "ToLower", SourceString=g.pure(S + "Trim", SourceString=p["Input"]))
    lookup = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricAliases"), Key=arg)
    found = g.branch(pp.out(lookup, "ReturnValue"))
    choices = g.fork(found, 810)
    choices.run(ME + "Notice", Text=network.join(choices, ["Mattans tygval", choices.get("FabricLabels")], " · "))
    already = g.branch(network.empty(g, g.get("FabricPreview")))
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    offset = g.op("Subtract_VectorVector", A=pp.out(ray, "Point"), B=g.get("FabricCentre"))
    z = g.call("KismetMathLibrary:BreakVector")
    pp.feed(z, "InVec", offset)
    above = g.op("Abs", A=pp.out(z, "Z"))
    height = g.op("LessEqual_DoubleDouble", A=above, B=5)
    inside = g.op("LessEqual_DoubleDouble", A=g.op("VSizeXY", A=offset), B=g.get("FabricRadius"))
    in_view = g.op("BooleanAND", A=pp.out(ray, "Hit"), B=g.op("BooleanAND", A=height, B=inside))
    away = g.branch(in_view)
    g.fork(away, 1060).run(ME + "Notice", Text="Sikta på den runda mattan i sovrummet för att välja dess tyg.")
    g.run(ME + "CancelPreview")
    g.set("FabricBase", g.get("FabricRevision"))
    # Keep the original surface revision while switching between swatches in one preview.
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(already, pp.inp(merge, "execute"))
    g.set("FabricPreview", pp.out(lookup, "Value"))
    g.run(ME + "SetFabric", Choice=g.get("FabricPreview"))
    g.run(ME + "Notice", Text="Tygvalet visas lokalt. E sparar det.")

    g, _ = pp.function(bp, "SyncFabric")
    g.branch(g.pure(K + "IsValid", Object=g.get("FabricActor")))
    transport = connection(g)
    g.branch(g.pure(K + "IsValid", Object=transport))
    session = g.get("SessionPath", pp.class_path(network.COMPONENT), transport)
    g.branch(g.op("Not_PreBool", A=network.empty(g, session)))
    path = network.join(g, [session, "/furniture-materials.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    packet = g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet")
    lines = local_value(g, "Lines", pp.array(pp.STRING), split(g, packet, "\n"))
    g.branch(string_eq(g, g.item(lines, 0), "1"))
    g.set("FabricKnown", True)
    line, _, _ = g.loop(lines)
    entries = split(g, line, "\t")
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=entries), B=4))
    g.branch(string_eq(g, g.item(entries, 0), g.get("FabricId")))
    g.branch(string_eq(g, g.item(entries, 1), g.get("FabricSurface")))
    rev = g.pure(S + "Conv_StringToInt64", InString=g.item(entries, 3))
    g.branch(g.op("Greater_Int64Int64", A=rev, B=g.get("FabricRevision")))
    g.set("FabricChoice", g.item(entries, 2))
    g.set("FabricRevision", rev)
    g.branch(network.empty(g, g.get("FabricPreview")))
    g.run(ME + "SetFabric", Choice=g.get("FabricChoice"))
