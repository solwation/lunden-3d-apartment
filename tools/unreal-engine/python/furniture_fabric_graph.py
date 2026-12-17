"""Preview and confirm the exported textile choices of the L1007 rugs (#2648) and upholstery surfaces (#2860).

One receiver holds every surface in parallel arrays (FabricMeshes, FabricIds, FabricSurfaces, FabricCatalogues,
FabricLow/High, FabricChoices, FabricRevisions) and every material slot a surface owns in a second set (FabricSlotMeshes,
FabricSlotElements, FabricSlotOf, FabricSlotKeys; a rug has one slot, a sofa cushion one, the gaming chair two, a curtain
one per panel and moving alternate). FabricAimActors/FabricAimOf name extra actors the aim may hit for a surface (a
curtain's pick boxes). The patio's surfaces (#2860) live in another sub-level, which the receiver may not reference: their
slots wait in FabricLateTags/Materials/Of/Keys (the node's actor tag and its imported material) until ResolveFabricLate,
at the start of SyncFabric, finds them in the world and appends them to the slot arrays.
FabricMaterials is keyed `<slot key>/<choice>`. FabricIndex, FabricActor, FabricId and FabricSurface name the surface the
player last aimed at; FabricChoice and FabricRevision mirror that surface's accepted state. Like src/rearrange.js, each
surface keeps its own revision, so a choice on one surface never touches another surface or any furniture pose."""

import unreal as u

import build_network as network
from build_network_peers import local_value, split, string_eq
from furniture_edit_graph import K, ME, S, T, connection
import player_parts as pp

MATERIAL = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
MESH = pp.BP.get_object_reference_type(u.StaticMeshComponent.static_class())
I64 = pp.BP.get_basic_type_by_name("int64")
FUNCTIONS = ("SetFabricOn", "SetFabric", "CancelFabric", "FabricAt", "FabricRow", "SelectFabric", "ConfirmFabric",
             "ApplyFabricPacket", "RestoreFabricCache", "ResolveFabricLate", "SyncFabric")
# #2885: the last accepted material packet, kept like the web's lunden.furniture.layout (src/rearrange.js CACHE) in the
# save's shared settings (BFL_LundenSave GetSetting/SetSetting); the hub writes it (furniture_layout.py CacheFabricPacket)
SAVE_LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave") + ":"
CACHE_KEY = "FurnitureMaterialsCache"
VARIABLES = {
    "FabricActor": ACTOR, "FabricId": pp.STRING, "FabricSurface": pp.STRING, "FabricLabels": pp.STRING,
    "FabricMaterials": pp.BP.get_map_type(pp.STRING, MATERIAL),
    "FabricAliases": pp.BP.get_map_type(pp.STRING, pp.STRING),
    "FabricLabelSets": pp.BP.get_map_type(pp.STRING, pp.STRING),
    "FabricMeshes": pp.array(MESH), "FabricIds": pp.array(pp.STRING), "FabricSurfaces": pp.array(pp.STRING),
    "FabricCatalogues": pp.array(pp.STRING),
    "FabricLow": pp.array(pp.VEC), "FabricHigh": pp.array(pp.VEC),
    "FabricChoices": pp.array(pp.STRING), "FabricRevisions": pp.array(I64), "FabricIndex": pp.INT,
    "FabricSlotMeshes": pp.array(MESH), "FabricSlotElements": pp.array(pp.INT), "FabricSlotOf": pp.array(pp.INT),
    "FabricSlotKeys": pp.array(pp.STRING), "FabricAimActors": pp.array(ACTOR), "FabricAimOf": pp.array(pp.INT),
    "FabricLateTags": pp.array(pp.NAME), "FabricLateMaterials": pp.array(MATERIAL), "FabricLateOf": pp.array(pp.INT),
    "FabricLateKeys": pp.array(pp.STRING), "FabricLateDone": pp.BOOL,
    "FabricKnown": pp.BOOL, "FabricChoice": pp.STRING, "FabricPreview": pp.STRING,
    "FabricRevision": I64, "FabricBase": I64, "FabricCacheRead": pp.BOOL,
}
INSTANCE_FIELDS = ("FabricActor", "FabricId", "FabricSurface", "FabricLabels", "FabricMaterials", "FabricAliases",
                   "FabricLabelSets", "FabricMeshes", "FabricIds", "FabricSurfaces", "FabricCatalogues", "FabricLow",
                   "FabricHigh", "FabricChoices", "FabricRevisions", "FabricIndex", "FabricSlotMeshes",
                   "FabricSlotElements", "FabricSlotOf", "FabricSlotKeys", "FabricAimActors", "FabricAimOf",
                   "FabricLateTags", "FabricLateMaterials", "FabricLateOf", "FabricLateKeys")
# src/rearrange.js aims with a mesh raycast; the rugs have no simple collision, so the floor hit is tested against each
# rug's own mesh box, a little above and below its top. An upholstery surface is found by the part it hits (its box is
# empty: low above high).
SLACK_CM = 5.0


def build(bp):
    g, p = pp.function(bp, "SetFabricOn", [("Index", pp.INT), ("Choice", pp.STRING)])
    owners = g.get("FabricSlotOf")
    owner, slot, _ = g.loop(owners)
    g.branch(g.op("EqualEqual_IntInt", A=owner, B=p["Index"]))
    visible = g.item(g.get("FabricSlotMeshes"), slot)
    g.branch(g.pure(K + "IsValid", Object=visible))
    key = network.join(g, [g.item(g.get("FabricSlotKeys"), slot), "/", p["Choice"]])
    matches = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricMaterials"), Key=key)
    g.branch(pp.out(matches, "ReturnValue"))
    g.run("PrimitiveComponent:SetMaterial", target=visible, ElementIndex=g.item(g.get("FabricSlotElements"), slot),
          Material=pp.out(matches, "Value"))

    g, p = pp.function(bp, "SetFabric", [("Choice", pp.STRING)])
    g.run(ME + "SetFabricOn", Index=g.get("FabricIndex"), Choice=p["Choice"])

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

    # The surface whose own part the furniture ray hit, else the first rug whose mesh box holds the aimed floor point,
    # else -1.
    g, p = pp.function(bp, "FabricAt", [("Point", pp.VEC), ("Actor", ACTOR)], [("Index", pp.INT)])
    found = local_value(g, "Found", pp.INT, -1)
    hit = g.branch(g.pure(K + "IsValid", Object=p["Actor"]))
    part, slot, parts_done = g.loop(g.get("FabricSlotMeshes"))
    g.branch(g.op("Less_IntInt", A=found, B=0))
    g.branch(g.pure(K + "IsValid", Object=part))
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("ActorComponent:GetOwner", target=part), B=p["Actor"]))
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", g.item(g.get("FabricSlotOf"), slot))
    # #2860: a curtain's cloth has no collision; the ray hits the pick box its window covering's E uses
    picks = g.fork(parts_done, 500)
    pick, row, picks_done = picks.loop(picks.get("FabricAimActors"))
    picks.branch(picks.op("Less_IntInt", A=found, B=0))
    picks.branch(picks.op("EqualEqual_ObjectObject", A=pick, B=p["Actor"]))
    setter = picks.at(picks.g.add_set_local_variable_node("Found"))
    picks.step(setter)
    pp.feed(setter, "Found", picks.item(picks.get("FabricAimOf"), row))
    rugs = picks.fork(picks_done, 700)
    matched = rugs.branch(rugs.op("Less_IntInt", A=found, B=0))
    rugs.fork(matched, 900).ret(Index=found)
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    rugs.step(merge)
    pp.link(hit, pp.inp(merge, "execute"))
    g = rugs
    mesh, index, done = g.loop(g.get("FabricMeshes"))
    g.branch(g.op("Less_IntInt", A=found, B=0))
    g.branch(g.pure(K + "IsValid", Object=mesh))
    frame = g.pure("SceneComponent:K2_GetComponentToWorld", target=mesh)
    local = g.op("InverseTransformLocation", T=frame, Location=p["Point"])
    low = g.op("Subtract_VectorVector", A=g.item(g.get("FabricLow"), index), B=f"0,0,{SLACK_CM}")
    high = g.op("Add_VectorVector", A=g.item(g.get("FabricHigh"), index), B=f"0,0,{SLACK_CM}")
    # The mesh box is in the component's unscaled space; the slack is a guess that covers the floor under the rug.
    point, lo, hi = (g.call("KismetMathLibrary:BreakVector") for _ in range(3))
    for node, source in ((point, local), (lo, low), (hi, high)):
        pp.feed(node, "InVec", source)
    inside = None
    for axis in "XYZ":
        within = g.op("InRange_FloatFloat", Value=pp.out(point, axis), Min=pp.out(lo, axis), Max=pp.out(hi, axis))
        inside = within if inside is None else g.op("BooleanAND", A=inside, B=within)
    g.branch(inside)
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", index)
    g.fork(done, 900).ret(Index=found)

    # The surface row of an id and surface name, or -1 (a piece can own several surfaces: the sofa's cushions).
    g, p = pp.function(bp, "FabricRow", [("Id", pp.STRING), ("Surface", pp.STRING)], [("Index", pp.INT)])
    found = local_value(g, "Found", pp.INT, -1)
    item, index, done = g.loop(g.get("FabricIds"))
    g.branch(g.op("Less_IntInt", A=found, B=0))
    g.branch(string_eq(g, item, p["Id"]))
    g.branch(string_eq(g, g.item(g.get("FabricSurfaces"), index), p["Surface"]))
    setter = g.at(g.g.add_set_local_variable_node("Found"))
    g.step(setter)
    pp.feed(setter, "Found", index)
    g.fork(done, 500).ret(Index=found)

    g, p = pp.function(bp, "SelectFabric", [("Input", pp.STRING)])
    g.branch(network.empty(g, g.get("EditToken")))
    available = g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length",
                                                           TargetArray=g.get("FabricMeshes")), B=0))
    g.fork(available, 360).run(ME + "Notice", Text="Tygvalen är inte tillgängliga.")
    known = g.branch(g.get("FabricKnown"))
    g.fork(known, 580).run(ME + "Notice", Text="Väntar på det gemensamma tygvalet.")
    worn = g.run(ME + "Aim", IgnoreFurniture=False)
    ray = g.run(ME + "Aim", IgnoreFurniture=True)
    hit = g.node_of(ME + "FabricAt", Point=pp.out(ray, "Point"), Actor=pp.out(worn, "HitActor"))
    target = local_value(g, "Target", pp.INT, pp.out(hit, "Index"))
    in_view = g.op("BooleanAND", A=g.op("BooleanOR", A=pp.out(ray, "Hit"), B=pp.out(worn, "Hit")),
                   B=g.op("GreaterEqual_IntInt", A=target, B=0))
    away = g.branch(in_view)
    g.fork(away, 810).run(ME + "Notice", Text="Sikta på en matta, en gardin eller ett tyg för att välja dess tyg.")
    catalogue = g.item(g.get("FabricCatalogues"), target)
    arg = g.pure(S + "ToLower", SourceString=g.pure(S + "Trim", SourceString=p["Input"]))
    lookup = g.node_of("BlueprintMapLibrary:Map_Find", TargetMap=g.get("FabricAliases"),
                       Key=network.join(g, [catalogue, "|", arg]))
    found = g.branch(pp.out(lookup, "ReturnValue"))
    choices = g.fork(found, 1060)
    labels = choices.node_of("BlueprintMapLibrary:Map_Find", TargetMap=choices.get("FabricLabelSets"), Key=catalogue)
    choices.run(ME + "Notice", Text=network.join(choices, ["Tygval", pp.out(labels, "Value")], " · "))
    # Another surface's unsaved preview goes back to its accepted choice first (src/rearrange.js beginMaterial cancels).
    other = g.op("NotEqual_IntInt", A=target, B=g.get("FabricIndex"))
    switch = g.op("BooleanAND", A=other, B=g.op("Not_PreBool", A=network.empty(g, g.get("FabricPreview"))))
    leave = g.branch(g.op("Not_PreBool", A=switch))
    restore = g.fork(leave, 1300)
    restore.run(ME + "CancelFabric")
    rejoin = g.g.add_branch_node()
    pp.feed(rejoin, "Condition", True)
    g.step(rejoin)
    pp.link(restore.exec, pp.inp(rejoin, "execute"))
    g.set("FabricIndex", target)
    g.set("FabricId", g.item(g.get("FabricIds"), target))
    g.set("FabricSurface", g.item(g.get("FabricSurfaces"), target))
    g.set("FabricActor", g.pure("ActorComponent:GetOwner", target=g.item(g.get("FabricMeshes"), target)))
    g.set("FabricChoice", g.item(g.get("FabricChoices"), target))
    g.set("FabricRevision", g.item(g.get("FabricRevisions"), target))
    already = g.branch(network.empty(g, g.get("FabricPreview")))
    g.run(ME + "CancelPreview")
    g.set("FabricBase", g.get("FabricRevision"))
    # Keep the surface revision while switching between swatches in one preview.
    merge = g.g.add_branch_node()
    pp.feed(merge, "Condition", True)
    g.step(merge)
    pp.link(already, pp.inp(merge, "execute"))
    g.set("FabricPreview", pp.out(lookup, "Value"))
    g.run(ME + "SetFabric", Choice=g.get("FabricPreview"))
    g.run(ME + "Notice", Text="Tygvalet visas lokalt. E sparar det.")

    g, p = pp.function(bp, "ApplyFabricPacket", [("Packet", pp.STRING)])
    lines = local_value(g, "Lines", pp.array(pp.STRING), split(g, p["Packet"], "\n"))
    g.branch(string_eq(g, g.item(lines, 0), "1"))
    g.set("FabricKnown", True)
    line, _, _ = g.loop(lines)
    entries = local_value(g, "Entries", pp.array(pp.STRING), split(g, line, "\t"))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=entries), B=4))
    lookup = g.node_of(ME + "FabricRow", Id=g.item(entries, 0), Surface=g.item(entries, 1))
    row = local_value(g, "Row", pp.INT, pp.out(lookup, "Index"))
    g.branch(g.op("GreaterEqual_IntInt", A=row, B=0))
    rev = local_value(g, "Edited", I64, g.pure(S + "Conv_StringToInt64", InString=g.item(entries, 3)))
    # An older surface revision never replaces a newer one (cloudflare/layout.js keeps one revision per surface).
    g.branch(g.op("Greater_Int64Int64", A=rev, B=g.item(g.get("FabricRevisions"), row)))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricChoices"), Index=row, Item=g.item(entries, 2),
          bSizeToFit=False)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricRevisions"), Index=row, Item=rev, bSizeToFit=False)
    active = g.branch(g.op("EqualEqual_IntInt", A=row, B=g.get("FabricIndex")))
    g.set("FabricChoice", g.item(entries, 2))
    g.set("FabricRevision", rev)
    g.branch(network.empty(g, g.get("FabricPreview")))
    g.run(ME + "SetFabricOn", Index=row, Choice=g.item(entries, 2))
    g.fork(active, 1500).run(ME + "SetFabricOn", Index=row, Choice=g.item(entries, 2))

    # #2885: a game started without the launcher's snapshot shows the last accepted choices first (src/rearrange.js
    # applies its cache before the first /furniture answer); a newer surface revision from the bridge replaces them.
    g, _ = pp.function(bp, "RestoreFabricCache")
    g.branch(g.op("Not_PreBool", A=g.get("FabricCacheRead")))
    g.set("FabricCacheRead", True)
    cached = g.node_of(SAVE_LIBRARY + "GetSetting", Key=CACHE_KEY)
    g.branch(pp.out(cached, "Found"))
    g.run(ME + "ApplyFabricPacket", Packet=pp.out(cached, "Value"))

    # #2860: once, the patio's slots: every element of the tagged node's meshes that shows the slot's imported material;
    # each found surface then shows its accepted choice (the cache or the bridge may have come first)
    g, _ = pp.function(bp, "ResolveFabricLate")
    g.branch(g.op("Not_PreBool", A=g.get("FabricLateDone")))
    g.set("FabricLateDone", True)
    tag, late, done = g.loop(g.get("FabricLateTags"))
    actor, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    found, _, _ = g.loop(g.pure("Actor:K2_GetComponentsByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent"))
    mesh = g.cast(found, ["CastToStaticMeshComponent", "CastToActorComponent"], u.ActorComponent.static_class(),
                  u.StaticMeshComponent.static_class())
    element, _ = g.count(0, g.op("Subtract_IntInt", A=g.pure("PrimitiveComponent:GetNumMaterials", target=mesh), B=1))
    g.branch(g.op("EqualEqual_ObjectObject", A=g.pure("PrimitiveComponent:GetMaterial", target=mesh, ElementIndex=element),
                  B=g.item(g.get("FabricLateMaterials"), late)))
    of = g.item(g.get("FabricLateOf"), late)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotMeshes"), NewItem=mesh)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotElements"), NewItem=element)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotOf"), NewItem=of)
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("FabricSlotKeys"), NewItem=g.item(g.get("FabricLateKeys"), late))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("FabricMeshes"), Index=of, Item=mesh, bSizeToFit=False)
    g = g.fork(done, 900)
    of, _, _ = g.loop(g.get("FabricLateOf"))
    g.run(ME + "SetFabricOn", Index=of, Choice=g.item(g.get("FabricChoices"), of))

    g, _ = pp.function(bp, "SyncFabric")
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("FabricMeshes")), B=0))
    g.run(ME + "ResolveFabricLate")
    g.run(ME + "RestoreFabricCache")
    transport = connection(g)
    g.branch(g.pure(K + "IsValid", Object=transport))
    session = g.get("SessionPath", pp.class_path(network.COMPONENT), transport)
    g.branch(g.op("Not_PreBool", A=network.empty(g, session)))
    path = network.join(g, [session, "/furniture-materials.csv"])
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    table = g.get("LayoutTable")
    g.branch(g.pure(T + "ImportTableFromCSVFile", TableId=table, Filename=path))
    g.run(ME + "ApplyFabricPacket", Packet=g.pure(T + "GetTableEntrySourceString", TableId=table, Key="Packet"))
