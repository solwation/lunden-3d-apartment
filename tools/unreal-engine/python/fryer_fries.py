"""L1007 fries: one freezer bag and serving, with the basket and oven tray using their own heat."""
import unreal as u

import build_stats as stats  # noqa: E402  #2876: the local variable helpers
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
TRAY_STATE = {"TrayFriesCount": pp.INT, "TrayFriesCook": pp.REAL}
LOAD_FUNCTIONS = ("ShowFries", "PaintFries", "TickFries", "PourFries", "ServeFries")
FUNCTIONS = ("FindFriesBag", "FindTrayFries", "ShowFriesServing", "PaintFriesServing", "EatFries",
             *(vessel + name for vessel in ("", "Tray") for name in LOAD_FUNCTIONS))
TRAY_TEXTS = {key: "TrayFries" + key[0].upper() + key[1:]
              for key in ("full", "frozen", "onTray", "inFryer", "fish", "chicken", "busy")}
TEXTS = {"empty": "FriesEmpty", "fish": "FriesFish", "full": "FriesFull", "heated": "FriesHeated",
         "frozen": "FriesFrozen", "warming": "FriesWarming", "busy": "FriesBusy"}


def variables():
    return {
        **{v: ACTOR for v in ("FriesBag", "FriesBunch", "FriesBunchBox", "TrayFriesAnchor", "TrayFriesBox")},
        "FriesBagTag": pp.NAME, "FriesHeap": pp.array(COMPONENT), "FriesSticks": pp.array(COMPONENT),
        "TrayFriesHeap": pp.array(COMPONENT), "TrayFriesMid": MID, "TrayFriesOffset": pp.VEC, "TrayFriesRate": pp.REAL,
        "FriesHeapMid": MID, "FriesBunchMid": MID, "FriesPalette": pp.array(COLOR),
        **{v: pp.INT for v in ("FriesPortions", "FriesPour", "FriesCapacity", "FriesServing")},
        **{v: pp.REAL for v in ("FriesRate", "FriesGolden", "FriesBurnAt", "FriesBurnt")},
        **{v: pp.STRING for v in (*TEXTS.values(), *TRAY_TEXTS.values())},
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

    show(bp, oven, "ShowFriesServing", "FriesSticks", "FriesServed", "FriesBunchMid")
    paint(bp, "PaintFriesServing", "FriesServedCook", "FriesBunchMid")
    build_load(bp, me, oven, tray=False)
    build_load(bp, me, oven, tray=True)

    g, _ = pp.function(bp, "FindTrayFries")
    tray, anchor = g.get("Tray"), g.get("TrayFriesAnchor")
    g.branch(oven.both(g, *(g.pure("KismetSystemLibrary:IsValid", Object=a) for a in (tray, anchor))))
    g.run(me + ":Ride", Thing=anchor, Parent=tray, Location=g.get("TrayFriesOffset"),
          Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=0))
    g.run(me + ":TrayShowFries")
    g.run(me + ":TrayPaintFries")

    g, _ = pp.function(bp, "EatFries", outputs=[("Gone", pp.BOOL)])
    g.set("FriesServed", g.op("Max", A=0, B=g.op("Subtract_IntInt", A=g.get("FriesServed"), B=1)))
    g.run(me + ":CountStat", Key="fries", Amount=1)  # #2876: src/fries.js onEaten, once per fry
    g.run(me + ":ShowFriesServing")
    g.run(me + ":SaveOven")
    g.ret(Gone=g.op("EqualEqual_IntInt", A=g.get("FriesServed"), B=0))


def show(bp, oven, name, meshes, count, material):
    g, _ = pp.function(bp, name)
    need_mid = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get(material))))
    g.set(material, g.pure("PrimitiveComponent:CreateDynamicMaterialInstance",
                           target=g.item(g.get(meshes), 0), ElementIndex=0))
    oven.join(g, g.exec, need_mid)
    part, i, _ = g.loop(g.get(meshes))
    g.run("PrimitiveComponent:SetMaterial", target=part, ElementIndex=0, Material=g.get(material))
    # Keep the visibility per component when the hand shows the whole serving after a pocket swap.
    g.run("SceneComponent:SetVisibility", target=part, bNewVisibility=g.op("Less_IntInt", A=i, B=g.get(count)),
          bPropagateToChildren=False)


def paint(bp, name, heat, material):
    g, _ = pp.function(bp, name)
    cook = g.get(heat)
    tan = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=cook, B=g.get("FriesGolden")), Min=0, Max=1)
    dark = g.op("FClamp", Value=g.op("Divide_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=cook, B=g.get("FriesBurnAt")),
                                    B=g.op("Subtract_DoubleDouble", A=g.get("FriesBurnt"), B=g.get("FriesBurnAt"))), Min=0, Max=1)
    palette = g.get("FriesPalette")
    golden = g.op("LinearColorLerp", A=g.item(palette, 0), B=g.item(palette, 1), Alpha=tan)
    colour = g.op("LinearColorLerp", A=golden, B=g.item(palette, 2), Alpha=dark)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get(material)))
    g.run("MaterialInstanceDynamic:SetVectorParameterValue", target=g.get(material), ParameterName="BaseColorFactor", Value=colour)


def build_load(bp, me, oven, tray):
    prefix = "Tray" if tray else ""
    count, heat, rate = (prefix + "Fries" + key for key in ("Count", "Cook", "Rate"))
    other_count = "FriesCount" if tray else "TrayFriesCount"
    show_name, paint_name, tick_name, pour_name, serve_name = (prefix + name for name in LOAD_FUNCTIONS)
    material = "TrayFriesMid" if tray else "FriesHeapMid"
    show(bp, oven, show_name, prefix + "FriesHeap", count, material)
    paint(bp, paint_name, heat, material)

    g, p = pp.function(bp, tick_name, [("Elapsed", pp.REAL)])
    g.branch(g.op("Greater_IntInt", A=g.get(count), B=0))
    stats.local(g, "WasBurnt", pp.BOOL)
    stats.lset(g, "WasBurnt", g.op("GreaterEqual_DoubleDouble", A=g.get(heat), B=g.get("FriesBurnAt")))
    g.set(heat, g.op("FMin", A=g.get("FriesBurnt"), B=g.op("Add_DoubleDouble", A=g.get(heat),
                        B=g.op("Multiply_DoubleDouble", A=p["Elapsed"], B=g.get(rate)))))
    g.run(me + ":" + paint_name)
    if tray:
        g.run(me + ":CheckpointOven")
    # #2876: src/fries.js onBurnt: main.js bump('friesBurnt') and penalize('burnt'), once per load
    g.branch(oven.both(g, g.op("GreaterEqual_DoubleDouble", A=g.get(heat), B=g.get("FriesBurnAt")),
                       g.op("Not_PreBool", A=stats.lget(g, "WasBurnt"))))
    g.run(me + ":CountStat", Key="friesBurnt", Amount=1)
    g.run(me + ":PenalizeScore", Key="burnt")

    g, _ = pp.function(bp, pour_name)
    after = g.op("Add_IntInt", A=g.get(count), B=g.get("FriesPour"))
    checks = [(g.op("Less_IntInt", A=g.get("FriesPoursUsed"), B=g.get("FriesPortions")), "FriesEmpty")]
    if tray:
        checks.extend((
            (g.pure(me + ":TrayOpen", result="Yes"), "TextOpen"),
            (g.op("Not_PreBool", A=g.get("FishOnTray")), "TrayFriesFish"),
            (g.op("Not_PreBool", A=g.get("ChickenOnTray")), "TrayFriesChicken"),
        ))
    else:
        checks.append((g.op("Not_PreBool", A=g.get("FishInFryer")), "FriesFish"))
    checks.extend((
        (g.op("EqualEqual_IntInt", A=g.get(other_count), B=0), "TrayFriesInFryer" if tray else "TrayFriesOnTray"),
        (g.op("LessEqual_IntInt", A=after, B=g.get("FriesCapacity")), "TrayFriesFull" if tray else "FriesFull"),
        (g.op("LessEqual_DoubleDouble", A=g.get(heat), B=0), "FriesHeated"),
    ))
    for i, (condition, message) in enumerate(checks):
        refusal = g.fork(g.branch(condition), 350 + i * 230)
        refusal.run(me + ":Refuse", Text=refusal.get(message))
        refusal.ret()
    g.set(count, after)
    g.set("FriesPoursUsed", g.op("Add_IntInt", A=g.get("FriesPoursUsed"), B=1))
    bag_shape(g)
    g.run(me + ":" + show_name)
    g.run(me + ":" + paint_name)
    g.run(me + ":SaveOven")

    g, _ = pp.function(bp, serve_name, outputs=[("Grab", ACTOR)])
    ready = g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get(heat), B=g.get("FriesGolden")))
    h = g.fork(ready, 450)
    h.run(me + ":Refuse", Text=h.op("SelectString", A=h.get("FriesWarming"), B=h.get("TrayFriesFrozen" if tray else "FriesFrozen"),
                                   bPickA=h.op("Greater_DoubleDouble", A=h.get(heat), B=0)))
    h.ret(Grab=None)
    free = g.branch(g.op("EqualEqual_IntInt", A=g.get("FriesServed"), B=0))
    h = g.fork(free, 700)
    h.run(me + ":Refuse", Text="Ät upp pommesen du tagit först")
    h.ret(Grab=None)
    g.set("FriesServed", g.op("Min", A=g.get("FriesServing"), B=g.get(count)))
    g.set("FriesServedCook", g.get(heat))
    g.set(count, g.op("Subtract_IntInt", A=g.get(count), B=g.get("FriesServed")))
    g.set(heat, g.op("SelectFloat", A=0, B=g.get(heat), bPickA=g.op("EqualEqual_IntInt", A=g.get(count), B=0)))
    g.run(me + ":" + show_name)
    g.run(me + ":ShowFriesServing")
    g.run(me + ":PaintFriesServing")
    g.run(me + ":SaveOven")
    g.run("Actor:SetActorEnableCollision", target=g.get("FriesBunchBox"), bNewActorEnableCollision=True)
    g.ret(Grab=g.get("FriesBunchBox"))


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

    return {
        "FriesBagTag": u.Name("carry:" + row["bag"]), "FriesBunch": bunch, "FriesBunchBox": box,
        "FriesHeap": sticks(actors, anchor, row["heap"], rotator), "FriesSticks": sticks(actors, bunch, b["sticks"], rotator),
        "FriesPortions": row["portions"], "FriesPour": row["pour"], "FriesCapacity": row["capacity"],
        "FriesServing": row["serving"], "FriesRate": row["rate"], "FriesGolden": float(row["golden"]),
        "FriesBurnAt": float(row["burnAt"]), "FriesBurnt": float(row["burnt"]),
        "FriesPalette": [linear(f"{colour:06x}") for colour in row["colours"]],
        **{prop: row["texts"][key] for key, prop in TEXTS.items()},
    }



def place_tray(actors, home, row, heap, rotator):
    anchor = actors.spawn_actor_from_class(u.TargetPoint, home + u.Vector(*row["offset"]))
    anchor.set_actor_label("Oven tray fries")
    anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    centre = home + u.Vector(*row["centre"])
    box = visibility_pick(actors, anchor, "Oven tray fries pick", "oven:fries", (centre.x, centre.y, centre.z), (10, 8, 2))
    box.set_actor_enable_collision(False)
    return {
        "TrayFriesAnchor": anchor, "TrayFriesBox": box, "TrayFriesOffset": u.Vector(*row["offset"]),
        "TrayFriesRate": float(row["rate"]), "TrayFriesHeap": sticks(actors, anchor, heap, rotator),
        **{prop: row["texts"][key] for key, prop in TRAY_TEXTS.items()},
    }


def sticks(actors, parent, rows, rotator):
    mesh = u.load_asset("/Engine/BasicShapes/Cube")
    material = u.load_asset("/InterchangeAssets/gltf/M_Default")
    if material is None:
        raise RuntimeError("The Interchange glTF surface material is required for the fries")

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
        component.set_visibility(False)
        actor.set_actor_scale3d(u.Vector(*(v / 100 for v in stick["size"])))
        attach(actor, parent)
        # The vessel and serving pick boxes own the E trace, including where hidden sticks lie.
        component.set_collision_profile_name("NoCollision")
        actor.set_actor_enable_collision(False)
        components.append(component)
    return components
