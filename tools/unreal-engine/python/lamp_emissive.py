"""#2460: the actual FloorLamp shade slots follow their own BP_LundenLamp fade and supply.

Source colour is linear RGB, independent of the pool light's colour. Material instances
inherit every texture/surface parameter; only emissive factor and strength are overridden.
This module's data helpers can run without Unreal for export-contract checks.
"""
import math

from river_material import display_gain

APPLY = "ApplySourceEmissive"


def validate(row):
    if not isinstance(row, dict) or row.get("source") not in {"src/lights.js#FloorLamp.show", "src/visitlights.js#fittingMaterial"}:
        raise ValueError("Invalid lamp emissive source")
    node = row.get("node")
    if not isinstance(node, str) or not node:
        raise ValueError("Missing lamp emissive root node")
    for field in ("keys", "nodes"):
        items = row.get(field)
        if (not isinstance(items, list) or not items
                or any(not isinstance(item, str) or not item for item in items) or len(set(items)) != len(items)):
            raise ValueError("Invalid lamp emissive " + field)
    if any(item != node and not item.startswith(node + "__") for item in row["nodes"]):
        raise ValueError("lamp emissive node belongs to a different root")
    colour = row.get("colour")
    if not isinstance(colour, list) or len(colour) != 3:
        raise ValueError("Invalid lamp emissive linear colour")
    for value in [*colour, row.get("idle"), row.get("lit")]:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("Invalid lamp emissive coefficient")
    if row["lit"] < row["idle"]:
        raise ValueError("lamp emissive lit endpoint is below idle")
    return row


def factor(row, k, supply):
    """The same equation written into ApplySourceEmissive; useful for native probe expectations."""
    validate(row)
    intensity = row["idle"] + (row["lit"] - row["idle"]) * k * supply
    return tuple(value * intensity * display_gain() for value in row["colour"])


def configure(lamp, row):
    import unreal as u
    if not row:
        return
    validate(row)
    for name, value in {
        "ShadeRoot": u.Name(row["node"]), "ShadeParent": u.Name("parent:" + row["node"]),
        "ShadeNodes": [u.Name(node) for node in row["nodes"]], "ShadeKeys": row["keys"],
        "ShadeColour": u.Vector(*row["colour"]), "ShadeIdle": row["idle"], "ShadeLit": row["lit"],
        "ShadeDisplayGain": display_gain(),
    }.items():
        lamp.set_editor_property(name, value)


def build(bp):
    import unreal as u
    import player_parts as pp
    bp_lib, graphs = u.BlueprintEditorLibrary, u.BlueprintGraphEditor
    if bp_lib.find_graph(bp, APPLY):
        events = graphs.get_graph_editor_by_name(bp, "EventGraph")
        events.remove_nodes(list(events.list_all_nodes()))
        bp_lib.remove_function_graph(bp, APPLY)
    mid_type = bp_lib.get_object_reference_type(u.MaterialInstanceDynamic.static_class())
    fields = {"ShadeRoot": pp.NAME, "ShadeParent": pp.NAME, "ShadeNodes": pp.array(pp.NAME),
              "ShadeKeys": pp.array(pp.STRING), "ShadeColour": pp.VEC, "ShadeIdle": pp.REAL,
              "ShadeLit": pp.REAL, "ShadeDisplayGain": pp.REAL, "ShadeMaterials": pp.array(mid_type),
              "ShadeBoundNodes": pp.array(pp.NAME)}
    pp.variables(bp, fields)
    # #3318: runtime state, not instance-editable: the next retry of unresolved nodes (game seconds), the K × Supply last written
    # to the MIDs and whether a newly bound MID still needs it.
    pp.variables(bp, {"ShadeRetryAt": pp.REAL, "ShadeWritten": pp.REAL, "ShadeDirty": pp.BOOL})
    for name in fields:
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    g, _ = pp.function(bp, APPLY)
    length = lambda graph, name: graph.pure("KismetArrayLibrary:Array_Length", TargetArray=graph.get(name))
    g.branch(g.op("Greater_IntInt", A=length(g, "ShadeNodes"), B=0))
    # #3318: unresolved nodes are looked up at most once a second (GetAllActorsWithTag scans every actor in the world, and a
    # shade whose actor never streams in did so on every tick of every lamp); a fully bound lamp never looks again.
    now = g.pure("GameplayStatics:GetTimeSeconds")
    pending = g.op("BooleanAND", A=g.op("Less_IntInt", A=length(g, "ShadeBoundNodes"), B=length(g, "ShadeNodes")),
                   B=g.op("GreaterEqual_DoubleDouble", A=now, B=g.get("ShadeRetryAt")))
    settled = g.branch(pending)
    g.set("ShadeRetryAt", g.op("Add_DoubleDouble", A=now, B=1.0))
    # Exact exported mesh ids, never the light's actor tag or all materials of the lamp's atom.
    node, _, resolved = g.loop(g.get("ShadeNodes"))
    g.branch(g.op("Not_PreBool", A=g.pure("KismetArrayLibrary:Array_Contains",
                                        TargetArray=g.get("ShadeBoundNodes"), ItemToFind=node)))
    found = g.node_of("GameplayStatics:GetAllActorsWithTag", Tag=node)
    actor, _, _ = g.loop(pp.out(found, "OutActors"))
    belongs = g.op("BooleanOR", A=g.pure("Actor:ActorHasTag", target=actor, Tag=g.get("ShadeRoot")),
                   B=g.pure("Actor:ActorHasTag", target=actor, Tag=g.get("ShadeParent")))
    g.branch(belongs)
    mesh = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=mesh))
    materials = g.pure("MeshComponent:GetMaterials", target=mesh)
    material, slot, slots_done = g.loop(materials)
    name = g.pure("KismetSystemLibrary:GetObjectName", Object=material)
    g.branch(g.pure("KismetArrayLibrary:Array_Contains", TargetArray=g.get("ShadeKeys"), ItemToFind=name))
    mid = g.pure("PrimitiveComponent:CreateDynamicMaterialInstance", target=mesh,
                 ElementIndex=slot, SourceMaterial=material)
    g.run("KismetArrayLibrary:Array_AddUnique", TargetArray=g.get("ShadeMaterials"), NewItem=mid)
    # Each node is resolved once. Missing streaming actors are retried; matching slots never create a new MID per tick.
    bound = g.fork(slots_done, 700)
    bound.run("KismetArrayLibrary:Array_AddUnique", TargetArray=bound.get("ShadeBoundNodes"), NewItem=node)
    bound.set("ShadeDirty", True)  # its new MIDs get the current factor below, changed or not
    tail = g.fork(resolved, 1000)
    live = tail.op("Multiply_DoubleDouble", A=tail.get("K"), B=tail.get("Supply"))
    boost = tail.op("Subtract_DoubleDouble", A=tail.get("ShadeLit"), B=tail.get("ShadeIdle"))
    intensity = tail.op("Add_DoubleDouble", A=tail.get("ShadeIdle"),
                        B=tail.op("Multiply_DoubleDouble", A=boost, B=live))
    scale = tail.op("Multiply_DoubleDouble", A=intensity, B=tail.get("ShadeDisplayGain"))
    rgb = tail.op("Multiply_VectorFloat", A=tail.get("ShadeColour"), B=scale)
    colour = tail.pure("KismetMathLibrary:Conv_VectorToLinearColor", InVec=rgb)
    # #3318: write only when the factor moved (K fading, Supply) or a MID is new; a steady lamp wrote every tick before.
    # (K × Supply is the only part of the factor that changes in play; `scale`'s pin handle is stale once the vector
    # multiply above has linked it, so the comparison reads `live`.)
    moved = tail.op("Not_PreBool", A=tail.op("NearlyEqual_FloatFloat", A=live, B=tail.get("ShadeWritten"),
                                              ErrorTolerance=0.00001))
    write = tail.g.add_branch_node()
    tail.step(write)
    pp.feed(write, "Condition", tail.op("BooleanOR", A=moved, B=tail.get("ShadeDirty")))
    pp.link(settled, pp.inp(write, "execute"))  # (no lookup due: straight to the write check)
    tail.set("ShadeWritten", live)
    tail.set("ShadeDirty", False)
    mid, _, _ = tail.loop(tail.get("ShadeMaterials"))
    tail.run("MaterialInstanceDynamic:SetVectorParameterValue", target=mid, ParameterName="EmissiveFactor", Value=colour)
    tail.run("MaterialInstanceDynamic:SetScalarParameterValue", target=mid, ParameterName="EmissiveStrength", Value=1.0)
    pp.compiled(bp)
