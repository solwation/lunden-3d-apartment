"""#3409: walk and stand on src/world.js furniture.footprints.

Attach each collision shape to the actual imported actor. The same layout move,
hide and restore operations then carry the floor with the visible piece. Leave
interaction, placement and camera traces alone.
"""
import math

import unreal as u
import player_parts as pp


def variables():
    return {"FurnitureBoxRoots": pp.array(pp.NAME), "FurnitureBoxKeys": pp.array(pp.NAME),
            "FurnitureBoxCenters": pp.array(pp.VEC), "FurnitureBoxHalf": pp.array(pp.VEC),
            "FurnitureBoxYaw": pp.array(pp.REAL)}


def defaults(menu, manifest):
    boxes = manifest["boxes"]
    roots = set(manifest["roots"])
    if not boxes:
        raise ValueError("No L1007 furniture collision boxes")
    for row in boxes:
        if (row["root"] not in roots or len(row["center"]) != 3 or len(row["half"]) != 3
                or min(row["half"]) <= 0 or not all(map(math.isfinite, [*row["center"], *row["half"], row["yaw"]]))):
            raise ValueError(f"Invalid furniture collision box {row!r}")
    menu.set_editor_property("FurnitureBoxRoots", [u.Name(r["root"]) for r in boxes])
    menu.set_editor_property("FurnitureBoxKeys", [u.Name(f"lunden:furniture-box-{i}") for i in range(len(boxes))])
    menu.set_editor_property("FurnitureBoxCenters", [u.Vector(*r["center"]) for r in boxes])
    menu.set_editor_property("FurnitureBoxHalf", [u.Vector(*r["half"]) for r in boxes])
    menu.set_editor_property("FurnitureBoxYaw", [float(r["yaw"]) for r in boxes])


def build(bp, me):
    g, _ = pp.function(bp, "InstallFurnitureBoxes")
    tag, i, _ = g.loop(g.get("FurnitureBoxRoots"))
    root, _, _ = g.loop(g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=tag))
    # A level other than the furniture zone can leave and return. Mark each
    # installed box separately on the surviving root, including sectional sofas.
    key = g.item(g.get("FurnitureBoxKeys"), i)
    g.branch(g.op("Not_PreBool", A=g.pure("Actor:ActorHasTag", root, Tag=key)))
    pose = g.op("MakeTransform", Location=g.item(g.get("FurnitureBoxCenters"), i),
                Rotation=g.op("MakeRotator", Roll=0, Pitch=0, Yaw=g.item(g.get("FurnitureBoxYaw"), i)), Scale="1,1,1")
    add = g.node_of("Actor:AddComponentByClass", target=root, Class="/Script/Engine.BoxComponent",
                    bManualAttachment=False, RelativeTransform=pose)
    box = g.cast(pp.out(add, "ReturnValue"), ["CastToActor"], u.Actor.static_class(), u.BoxComponent.static_class())
    g.run("PrimitiveComponent:SetCollisionResponseToAllChannels", box, NewResponse="ECR_Ignore")
    g.run("PrimitiveComponent:SetCollisionResponseToChannel", box, Channel="ECC_Pawn", NewResponse="ECR_Block")
    g.run("BoxComponent:SetBoxExtent", box, InBoxExtent=g.item(g.get("FurnitureBoxHalf"), i), bUpdateOverlaps=False)
    g.run("PrimitiveComponent:SetCollisionEnabled", box, NewType="QueryOnly")
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("Tags", "/Script/Engine.Actor", root), NewItem=key)
