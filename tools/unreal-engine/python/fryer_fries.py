"""L1007 air-fryer fries: the authored freezer bag, the basket load, and a serving in the standard hand."""
import unreal as u

import player_parts as pp
from build_coffee import visibility_pick
from build_pilot_doors import attach

LEVEL = "/Game/Lunden/Generated/Kitchen/Level_l1007_oven"
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COMPONENT = pp.BP.get_object_reference_type(u.StaticMeshComponent)
MID = pp.BP.get_object_reference_type(u.MaterialInstanceDynamic)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
STATE = {"FriesPoursUsed": pp.INT, "FriesCount": pp.INT, "FriesCook": pp.REAL,
         "FriesServed": pp.INT, "FriesServedCook": pp.REAL}
FUNCTIONS = ("FindFriesBag", "PaintFries", "ShowFries", "TickFries", "PourFries", "ServeFries", "EatFries")
TEXTS = {"empty": "FriesEmpty", "fish": "FriesFish", "full": "FriesFull", "heated": "FriesHeated",
         "frozen": "FriesFrozen", "warming": "FriesWarming", "busy": "FriesBusy"}


def variables():
    return {
        **{v: ACTOR for v in ("FriesBag", "FriesBunch", "FriesBunchBox")},
        "FriesBagTag": pp.NAME, "FriesHeap": pp.array(COMPONENT), "FriesSticks": pp.array(COMPONENT),
        "FriesHeapMid": MID, "FriesBunchMid": MID, "FriesPalette": pp.array(COLOR),
        **{v: pp.INT for v in ("FriesPortions", "FriesPour", "FriesCapacity", "FriesServing")},
        **{v: pp.REAL for v in ("FriesRate", "FriesGolden", "FriesBurnAt", "FriesBurnt")},
        **{v: pp.STRING for v in TEXTS.values()},
    }


def carry_item(row, fallback_icon):
    held = row["held"]
    return {"id": row["id"], "name": "pommesen", "held": {k: held[k] for k in ("location", "axes")},
            "hand": held["hand"], "pocketable": True, "icon": fallback_icon, "grab": {"half": row["half"]},
            "rest": {"lift": 0.1, "axes": {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}}}


def build(bp, me, oven):
    g, _ = pp.function(bp, "FindFriesBag")
    g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("FriesBag"))))
    boxes = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("FriesBagTag"))
    box, _, _ = g.loop(boxes)
    g.set("FriesBag", g.pure("Actor:GetAttachParentActor", target=box))
    bag_shape(g)

    g, p = pp.function(bp, "ShowFries", [("Serving", pp.BOOL)])
    serving = g.branch(p["Serving"])
    # The four serving sticks keep their own visibility when the hand shows the whole actor after a pocket swap.
    for h, meshes, count, material in ((g, "FriesSticks", "FriesServed", "FriesBunchMid"),
                                        (g.fork(serving, 550), "FriesHeap", "FriesCount", "FriesHeapMid")):
        need_mid = h.branch(h.op("Not_PreBool", A=h.pure("KismetSystemLibrary:IsValid", Object=h.get(material))))
        h.set(material, h.pure("PrimitiveComponent:CreateDynamicMaterialInstance",
                               target=h.item(h.get(meshes), 0), ElementIndex=0))
        oven.join(h, h.exec, need_mid)
        part, i, done = h.loop(h.get(meshes))
        h.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0, Material=h.get(material))
        h.run("SceneComponent:SetVisibility", target=part, bNewVisibility=h.op("Less_IntInt", A=i, B=h.get(count)),
              bPropagateToChildren=False)
        h.exec = done

    g, p = pp.function(bp, "PaintFries", [("Serving", pp.BOOL)])
    cook = g.op("SelectFloat", A=g.get("FriesServedCook"), B=g.get("FriesCook"), bPickA=p["Serving"])
    tan = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=cook, B=g.get("FriesGolden")), Min=0, Max=1)
    dark = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("FriesBurnAt")),
                                    B=g.op("Subtract_DoubleDouble", A=g.get("FriesBurnt"), B=g.get("FriesBurnAt"))), Min=0, Max=1)
    palette = g.get("FriesPalette")
    golden = g.op("LinearColorLerp", A=g.item(palette, 0), B=g.item(palette, 1), Alpha=tan)
    colour = g.op("LinearColorLerp", A=golden, B=g.item(palette, 2), Alpha=dark)
    basket = g.branch(p["Serving"])
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FriesBunchMid")))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get("FriesBunchMid"), ParameterName="BaseColorFactor", Value=colour)
    h = g.fork(basket, 450)
    h.branch(h.pure("KismetSystemLibrary:IsValid", Object=h.get("FriesHeapMid")))
    h.run("MaterialInstanceDynamic:SetVectorParameterValue", target=h.get("FriesHeapMid"), ParameterName="BaseColorFactor", Value=colour)

    g, p = pp.function(bp, "TickFries", [("Elapsed", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get("FriesCount"), B=0))
    g.set("FriesCook", g.op("FMin", A=g.get("FriesBurnt"), B=g.op("Add_DoubleDouble", A=g.get("FriesCook"),
                           B=g.op("Multiply_DoubleDouble", A=p["Elapsed"], B=g.get("FriesRate")))))
    g.run(me + ":PaintFries", Serving=False)

    g, _ = pp.function(bp, "PourFries")
    after = g.op("Add_IntInt", A=g.get("FriesCount"), B=g.get("FriesPour"))
    checks = [
        (g.op("Less_IntInt", A=g.get("FriesPoursUsed"), B=g.get("FriesPortions")), "FriesEmpty"),
        (g.op("Not_PreBool", A=g.get("FishInFryer")), "FriesFish"),
        (g.op("LessEqual_IntInt", A=after, B=g.get("FriesCapacity")), "FriesFull"),
        (g.op("LessEqual_DoubleDouble", A=g.get("FriesCook"), B=0), "FriesHeated"),
    ]
    for i, (condition, message) in enumerate(checks):
        refusal = g.fork(g.branch(condition), 350 + i * 230)
        refusal.run(me + ":Refuse", Text=refusal.get(message))
        refusal.ret()
    g.set("FriesCount", after)
    g.set("FriesPoursUsed", g.op("Add_IntInt", A=g.get("FriesPoursUsed"), B=1))
    bag_shape(g)
    g.run(me + ":ShowFries", Serving=False)
    g.run(me + ":PaintFries", Serving=False)
    g.run(me + ":SaveOven")

    g, _ = pp.function(bp, "ServeFries", outputs=[("Grab", ACTOR)])
    ready = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("FriesCook"), B=g.get("FriesGolden")))
    h = g.fork(ready, 450)
    h.run(me + ":Refuse", Text=h.op("SelectString", A=h.get("FriesWarming"), B=h.get("FriesFrozen"),
                                   bPickA=h.op("Greater_DoubleDouble", A=h.get("FriesCook"), B=0)))
    h.ret(Grab=None)
    free = g.branch(g.op("EqualEqual_IntInt", A=g.get("FriesServed"), B=0))
    h = g.fork(free, 700)
    h.run(me + ":Refuse", Text="Ät upp pommesen du tagit först")
    h.ret(Grab=None)
    g.set("FriesServed", g.op("Min", A=g.get("FriesServing"), B=g.get("FriesCount")))
    g.set("FriesServedCook", g.get("FriesCook"))
    g.set("FriesCount", g.op("Subtract_IntInt", A=g.get("FriesCount"), B=g.get("FriesServed")))
    g.set("FriesCook", g.op("SelectFloat", A=0, B=g.get("FriesCook"),
                            bPickA=g.op("EqualEqual_IntInt", A=g.get("FriesCount"), B=0)))
    g.run(me + ":ShowFries", Serving=False)
    g.run(me + ":ShowFries", Serving=True)
    g.run(me + ":PaintFries", Serving=True)
    g.run(me + ":SaveOven")
    g.run("Actor:SetActorEnableCollision", target=g.get("FriesBunchBox"), bNewActorEnableCollision=True)
    g.ret(Grab=g.get("FriesBunchBox"))

    g, _ = pp.function(bp, "EatFries", outputs=[("Gone", pp.BOOL)])
    g.set("FriesServed", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.get("FriesServed"), B=1)))
    g.run(me + ":ShowFries", Serving=True)
    g.run(me + ":SaveOven")
    g.ret(Gone=g.op("EqualEqual_IntInt", A=g.get("FriesServed"), B=0))


def bag_shape(g):
    used = g.op("Divide_DoubleDouble", A=g.op("Conv_IntToDouble", InInt=g.get("FriesPoursUsed")),
                B=g.op("Conv_IntToDouble", InInt=g.get("FriesPortions")))
    thickness = g.op("Subtract_DoubleDouble", A=1.0, B=g.op("Multiply_DoubleDouble", A=0.55, B=used))
    g.run("Actor:SetActorScale3D", target=g.get("FriesBag"), NewScale3D=g.op("MakeVector", X=1, Y=thickness, Z=1))


def place(actors, anchor, row, linear, rotator):
    world = anchor.get_actor_transform()
    # While the serving is empty, the normal carry box is disabled. Put its home just to the side
    # of the appliance, so a saved serving without a more recent hand/surface pose still has a home.
    home = u.MathLibrary.transform_location(world, u.Vector(-20, 0, 2))
    bunch = actors.spawn_actor_from_class(u.TargetPoint, home)
    bunch.set_actor_label("Air fryer fries serving")
    bunch.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    b = row["bunch"]
    box = visibility_pick(actors, bunch, "Fries serving grab", "carry:" + b["id"],
                          (home.x + b["half"][0], home.y, home.z), b["half"])
    box.set_actor_enable_collision(False)

    mesh = u.load_asset("/Engine/BasicShapes/Cube")
    material = u.load_asset("/InterchangeAssets/gltf/M_Default")
    if material is None:
        raise RuntimeError("The Interchange glTF surface material is required for the fries")

    def sticks(parent, rows):
        transform = parent.get_actor_transform()
        components = []
        for i, stick in enumerate(rows, 1):
            at = u.MathLibrary.transform_location(transform, u.Vector(*stick["centre"]))
            angle = u.MathLibrary.compose_rotators(rotator(stick["axes"]), parent.get_actor_rotation())
            actor = actors.spawn_actor_from_class(u.StaticMeshActor, at, angle)
            actor.set_actor_label(f"{parent.get_actor_label()} fry {i}")
            component = actor.static_mesh_component
            component.set_mobility(u.ComponentMobility.MOVABLE)
            component.set_static_mesh(mesh)
            component.set_material(0, material)
            component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            component.set_visibility(False)
            actor.set_actor_scale3d(u.Vector(*(v / 100 for v in stick["size"])))
            attach(actor, parent)
            components.append(component)
        return components

    return {
        "FriesBagTag": u.Name("carry:" + row["bag"]), "FriesBunch": bunch, "FriesBunchBox": box,
        "FriesHeap": sticks(anchor, row["heap"]), "FriesSticks": sticks(bunch, b["sticks"]),
        "FriesPortions": row["portions"], "FriesPour": row["pour"], "FriesCapacity": row["capacity"],
        "FriesServing": row["serving"], "FriesRate": row["rate"], "FriesGolden": float(row["golden"]),
        "FriesBurnAt": float(row["burnAt"]), "FriesBurnt": float(row["burnt"]),
        "FriesPalette": [linear(f"{colour:06x}") for colour in row["colours"]],
        **{prop: row["texts"][key] for key, prop in TEXTS.items()},
    }
