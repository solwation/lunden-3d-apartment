"""Both L1007 bunks share the Foundry loft catalogue and the ordinary surface revision protocol (#3452)."""
import json

import unreal as u
import build_network as network
from build_network_peers import string_eq
import furniture_desk as desk
from furniture_edit_graph import K, ME, S, remote
import furniture_loft_mesh as meshes
from furniture_preview import ACTOR, vector
from furniture_seats import LOFT_SPEC, TRANSFORM
import player_parts as pp

ARRAY = "KismetArrayLibrary:"
VARIABLES = {
    "LoftChoice": pp.STRING, "LoftDuvet": ACTOR, "LoftRumpled": ACTOR, "LoftAllowed": pp.array(pp.STRING),
    "BedActors": pp.array(ACTOR), "BedCopies": pp.array(ACTOR), "BedMasks": pp.array(pp.STRING),
    "BedHalf": pp.VEC, "BedOffset": pp.VEC, "BedRug": pp.VEC, "BedRugOffset": pp.VEC,
    "BlockHalf": pp.array(pp.VEC), "BlockOffset": pp.array(pp.VEC), "IsShade": pp.BOOL,
    "LoftRows": pp.array(pp.INT), "LoftPieces": pp.array(pp.INT),
}
INSTANCE_FIELDS = tuple(VARIABLES)
VARIABLES["DeferredLoft"] = pp.STRING
FUNCTIONS = ("RetryLoft", "LoftOverlap", "BlocksLoft", "LoftFree", "LoftReason", "PermitLoft", "SetLoftChoice",
             "ShowLoftRow", "LoftTarget")


def model():
    return json.loads(LOFT_SPEC.read_text(encoding="utf-8"))


def box():
    rect = model()["footprint"]
    def fmt(op):
        return ",".join(str(op(rect[a+"0"], rect[a+"1"]) / 2) for a in "xy") + ",0"
    return fmt(lambda a, b: b-a), fmt(lambda a, b: a+b)


def overlaps(bp):
    # Project both rectangles onto the two axes of A. Repeat with A and B swapped.
    g, p = pp.function(bp, "LoftOverlap", [(n + k, kind) for n in ("A", "B")
                          for k, kind in (("Frame", TRANSFORM), ("Half", pp.VEC), ("Center", pp.VEC))],
                       [("Overlap", pp.BOOL)])
    at = g.op("TransformLocation", T=p["BFrame"], Location=p["BCenter"])
    delta = g.op("Subtract_VectorVector", A=g.op("InverseTransformLocation", T=p["AFrame"], Location=at), B=p["ACenter"])
    axes = []
    for axis in ("1,0,0", "0,1,0"):
        direction = g.op("TransformDirection", T=p["BFrame"], Direction=axis)
        axes.append(vector(g, g.op("InverseTransformDirection", T=p["AFrame"], Direction=direction)))
    dist, ha, hb = (vector(g, x) for x in (delta, p["AHalf"], p["BHalf"]))
    for i in range(2):
        limit = ha[i]
        for j in range(2):
            along = g.op("Multiply_DoubleDouble", A=hb[j], B=g.op("Abs", A=axes[j][i]))
            limit = g.op("Add_DoubleDouble", A=limit, B=along)
        gap = g.op("Subtract_DoubleDouble", A=limit, B=g.op("Abs", A=dist[i]))
        outside = g.branch(g.op("Greater_DoubleDouble", A=gap, B=.0001))
        g.fork(outside, 400 + i * 320).ret(Overlap=False)
    g.ret(Overlap=True)

    g, p = pp.function(bp, "BlocksLoft", [("Bed", ACTOR)], [("Blocked", pp.BOOL)])
    actor = g.get("FurnitureActor")
    other = g.pure("Actor:GetTransform", target=actor)
    bed = g.pure("Actor:GetTransform", target=p["Bed"])
    size, offset = box()
    half, i, done = g.loop(g.get("BlockHalf"))
    g.branch(g.op("NotEqual_ObjectObject", A=actor, B=p["Bed"]))
    g.branch(g.op("BooleanOR", A=g.get("DeskOn"), B=g.pure("Actor:GetActorEnableCollision", target=actor)))
    active = g.get("DeskOn")
    h = g.op("SelectVector", A=size, B=half, bPickA=active)
    o = g.op("SelectVector", A=offset, B=g.item(g.get("BlockOffset"), i), bPickA=active)
    loc = g.op("TransformLocation", T=other, Location=o)
    dz = vector(g, g.op("InverseTransformLocation", T=bed, Location=loc))[2]
    reach = vector(g, h)[2]
    g.branch(g.op("InRange_FloatFloat", Value=dz, Min=g.op("Subtract_DoubleDouble", A=-5, B=reach),
                  Max=g.op("Add_DoubleDouble", A=g.op("SelectFloat", A=180, B=5, bPickA=g.get("IsShade")), B=reach),
                  InclusiveMin=True, InclusiveMax=True))
    for a, b in (((bed, size, offset), (other, h, o)), ((other, h, o), (bed, size, offset))):
        test = g.node_of(ME + "LoftOverlap", AFrame=a[0], AHalf=a[1], ACenter=a[2],
                         BFrame=b[0], BHalf=b[1], BCenter=b[2])
        g.branch(pp.out(test, "Overlap"))
    g.ret(Blocked=True)
    g.fork(done, 900).ret(Blocked=False)

    g, _ = pp.function(bp, "LoftFree", outputs=[("Free", pp.BOOL)])
    receiver, _, done = g.loop(g.get("Receivers"))
    g.branch(pp.out(g.node_of(ME + "BlocksLoft", target=receiver, Bed=g.get("FurnitureActor")), "Blocked"))
    g.ret(Free=False)
    g.fork(done, 450).ret(Free=True)


def build(bp):
    overlaps(bp)
    g, p = pp.function(bp, "LoftReason", [("Choice", pp.STRING), ("Previous", pp.STRING)], [("Reason", pp.STRING)])
    change = g.branch(g.pure(S + "NotEqual_StrStr", A=p["Choice"], B=p["Previous"]))
    g.fork(change, 300).ret(Reason="")
    empty = g.branch(pp.out(g.node_of(ME + "DeskFree"), "Free"))
    g.fork(empty, 500).ret(Reason="Plocka undan från loftsängens skrivbord först.")
    install = g.branch(string_eq(g, p["Previous"], "original"))
    g.fork(install, 700).ret(Reason="")
    space = g.branch(pp.out(g.node_of(ME + "LoftFree"), "Free"))
    g.fork(space, 900).ret(Reason="Flytta möbeln eller läslampan som är i vägen för loftsängen.")
    g.ret(Reason="")

    g, p = pp.function(bp, "PermitLoft", [("Row", pp.INT), ("Choice", pp.STRING)], [("Allowed", pp.BOOL)])
    row, i, done = g.loop(g.get("LoftRows"))
    g.branch(g.op("EqualEqual_IntInt", A=row, B=p["Row"]))
    receiver = g.item(g.get("Receivers"), g.item(g.get("LoftPieces"), i))
    reason = pp.out(g.node_of(ME + "LoftReason", target=receiver, Choice=p["Choice"],
                              Previous=g.item(g.get("FabricChoices"), row)), "Reason")
    blocked = g.branch(g.op("Not_PreBool", A=network.empty(g, reason)))
    g.run(ME + "Notice", Text=reason)
    g.ret(Allowed=False)
    g.fork(blocked, 500).ret(Allowed=True)
    g.fork(done, 750).ret(Allowed=True)

    # Keep one pair of arrays for the active selection and its matching ghost.
    # Inactive parts stay attached to the same piece, but cannot take aim.
    g, p = pp.function(bp, "SetLoftChoice", [("Choice", pp.STRING)])
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=g.get("LoftAllowed"), ItemToFind=p["Choice"]))
    controller = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    off = g.branch(g.pure("Actor:ActorHasTag", controller, Tag="lunden:furniture-off"))
    g.set("DeferredLoft", p["Choice"])
    g = g.fork(off, 350)
    g.set("DeferredLoft", "")
    g.branch(g.pure(S + "NotEqual_StrStr", A=g.get("LoftChoice"), B=p["Choice"]))
    g.set("LoftChoice", p["Choice"])
    original = string_eq(g, p["Choice"], "original")
    size, offset = box()
    for field, stored, value in (("Footprint", "BedHalf", size), ("FootprintOffset", "BedOffset", offset),
                                 ("RugFoot", "BedRug", size), ("RugFootOffset", "BedRugOffset", offset)):
        source = g.get(stored)
        x, y = value.split(",")[:2]
        new = g.op("MakeVector", X=x, Y=y, Z=vector(g, source)[2])
        g.set(field, g.op("SelectVector", A=source, B=new, bPickA=original))
    for key in ("FurnitureParts", "PreviewParts"):
        g.run(ARRAY + "Array_Clear", TargetArray=g.get(key))
    actor, i, done = g.loop(g.get("BedActors"))
    shown = g.pure(S + "Contains", SearchIn=g.item(g.get("BedMasks"), i),
                   Substring=network.join(g, ["|", p["Choice"], "|"]))
    g.run("Actor:SetActorHiddenInGame", actor, bNewHidden=g.op("Not_PreBool", A=shown))
    g.run("Actor:SetActorEnableCollision", actor, bNewActorEnableCollision=shown)
    g.branch(shown)
    g.run(ARRAY + "Array_Add", TargetArray=g.get("FurnitureParts"), NewItem=actor)
    copy = g.item(g.get("BedCopies"), i)
    g.branch(g.pure(K + "IsValid", Object=copy))
    g.run(ARRAY + "Array_Add", TargetArray=g.get("PreviewParts"), NewItem=copy)
    g = g.fork(done, 550)
    g.run(ME + "UpdateLoftBed")
    g.run(ME + "FollowSeats")
    g.run(ME + "SetLoftDesk")

    g, _ = pp.function(bp, "RetryLoft")
    g.branch(g.op("Not_PreBool", A=network.empty(g, g.get("DeferredLoft"))))
    g.run(ME + "SetLoftChoice", Choice=g.get("DeferredLoft"))

    g, p = pp.function(bp, "ShowLoftRow", [("Row", pp.INT), ("Choice", pp.STRING)])
    row, i, _ = g.loop(g.get("LoftRows"))
    g.branch(g.op("EqualEqual_IntInt", A=row, B=p["Row"]))
    receiver = g.item(g.get("Receivers"), g.item(g.get("LoftPieces"), i))
    g.run(ME + "SetLoftChoice", target=receiver, Choice=p["Choice"])

    # The explicit bed command also works when the sheet has its own textile row.
    g, p = pp.function(bp, "LoftTarget", [("Argument", pp.STRING), ("HitPart", ACTOR), ("Fallback", pp.INT)],
                       [("Row", pp.INT)])
    custom = g.branch(g.pure(S + "StartsWith", SourceString=p["Argument"], InPrefix="säng"))
    g.fork(custom, 400).ret(Row=p["Fallback"])
    row, i, done = g.loop(g.get("LoftRows"))
    receiver = g.item(g.get("Receivers"), g.item(g.get("LoftPieces"), i))
    g.branch(g.pure(ARRAY + "Array_Contains", TargetArray=remote(g, receiver, "FurnitureParts"),
                    ItemToFind=p["HitPart"]))
    g.ret(Row=row)
    g.fork(done, 650).ret(Row=-1)


def bind(actors, receivers, measurements, material):
    """Attach the variants in the same frame used by FollowSeats and SetLoftDesk."""
    import furniture_layout as layout
    spec = model()
    parts = meshes.parts(spec)
    hub = next(r for r in receivers if r.get_editor_property("IsHub"))
    prop = hub.get_editor_property
    table = {k: list(prop(k)) for k in ("FabricMeshes", "FabricIds", "FabricSurfaces", "FabricCatalogues",
                                         "FabricLow", "FabricHigh", "FabricChoices", "FabricRevisions", "FabricShown",
                                         "FabricAimActors", "FabricAimOf")}
    slots, pieces = [], []
    rows = {r["webId"]: r for r in measurements["furnishing"]["items"] if r["kind"] == "furniture"}
    for index, receiver in enumerate(receivers):
        get = receiver.get_editor_property
        web_id = get("FurnitureId")
        row, bed = rows[web_id], get("FurnitureActor")
        originals = list(get("FurnitureParts"))
        half, center = [], []
        lamp = web_id.startswith("f-walllamp-")
        if lamp:
            low, high = layout.local_box(bed, originals)
            half.append((high - low) * .5)
            center.append((high + low) * .5)
        elif not web_id.startswith("f-rug-"):
            for rect in row.get("footprint") or []:
                x, y = rect["x"], rect["y"]
                half.append(u.Vector((x[1]-x[0])/2, (y[1]-y[0])/2, 0))
                center.append(u.Vector(sum(x)/2, sum(y)/2, -get("FloorLift")))
        receiver.set_editor_property("BlockHalf", half)
        receiver.set_editor_property("BlockOffset", center)
        receiver.set_editor_property("IsShade", lamp)
        if web_id not in desk.BUNKS:
            continue
        pose = row["unreal"]
        u.log(f"LUNDEN_LOFT_BED {web_id} location={bed.get_actor_location()} rotation={bed.get_actor_rotation()} "
              f'scale={bed.get_actor_scale3d()} expected={pose}')
        created, fields = [], desk.props(web_id, spec, measurements)
        masks = ["|original|"] * len(originals)
        for key, mesh in parts:
            actor = actors.spawn_actor_from_class(u.StaticMeshActor, bed.get_actor_location(), bed.get_actor_rotation())
            actor.set_actor_label(web_id + " loft " + mesh.get_name())
            actor.tags = [u.Name("layout:loft"), u.Name("loft:" + key)]
            comp = actor.static_mesh_component
            comp.set_mobility(u.ComponentMobility.MOVABLE)
            comp.set_static_mesh(mesh)
            comp.set_collision_profile_name("NoCollision" if key == "loft-rumpled" else "BlockAll")
            actor.set_actor_hidden_in_game(True)
            actor.set_actor_enable_collision(False)
            snap = u.AttachmentRule.SNAP_TO_TARGET
            actor.attach_to_actor(bed, "", snap, snap, snap, False)
            created.append(actor)
            visible = "duvet" if key == "loft-rumpled" else key
            masks.append("|" + "|".join(c["key"] for c in spec["choices"] if visible in c["parts"]) + "|")
            if key in ("duvet", "loft-rumpled"):
                fields["LoftDuvet" if key == "duvet" else "LoftRumpled"] = actor
        # The move preview has the same root as the original ghost. Keep just
        # the active copies in PreviewParts, so inactive desktops don't collide.
        extra, copies = layout.preview_parts(actors, bed, created, material)
        keep = u.AttachmentRule.KEEP_WORLD
        for copy in copies:
            copy.attach_to_actor(get("PreviewRoot"), "", keep, keep, keep, False)
        actors.destroy_actor(extra)
        # Only one duvet in the move ghost. BedCare selects either pose in play.
        copies = [None if k == "loft-rumpled" else copy for (k, _), copy in zip(parts, copies)]
        old = iter(get("PreviewParts"))
        lookup = []
        for actor in originals:
            comp = actor.get_component_by_class(u.StaticMeshComponent)
            lookup.append(next(old) if comp and comp.static_mesh else None)
        fields.update(LoftChoice="original", LoftAllowed=[c["key"] for c in spec["choices"]],
                      BedActors=originals + created, BedCopies=lookup + copies, BedMasks=masks,
                      BedHalf=get("Footprint"), BedOffset=get("FootprintOffset"),
                      BedRug=get("RugFoot"), BedRugOffset=get("RugFootOffset"))
        for key, value in fields.items():
            receiver.set_editor_property(key, value)
        if (web_id, "variant") in zip(table["FabricIds"], table["FabricSurfaces"]):
            raise RuntimeError(f"Duplicate loft surface for {web_id}")
        pieces.append(index)
        surface = len(table["FabricIds"])
        slots.append(surface)
        for field, value in (("Meshes", created[0].static_mesh_component), ("Ids", web_id), ("Surfaces", "variant"),
                             ("Catalogues", "säng"), ("Low", u.Vector(1, 1, 1)), ("High", u.Vector(-1, -1, -1)),
                             ("Choices", "original"), ("Revisions", 0), ("Shown", "original")):
            table["Fabric" + field].append(value)
        table["FabricAimActors"].extend(originals + created)
        table["FabricAimOf"].extend([surface] * (len(originals) + len(created)))
    if len(slots) != 2:
        raise RuntimeError(f"Expected both bunk receivers, found {len(slots)}")
    labels, aliases = dict(prop("FabricLabelSets").items()), dict(prop("FabricAliases").items())
    labels["säng"] = "säng tom, stationär, bärbar eller original. Lägg till 1 för lampa, 2 böcker, 4 hörlurar. 7 ger allt."
    aliases["säng|säng original"] = "original"
    for choice in spec["choices"][1:]:
        key = choice["key"]
        _, computer, mask = key.split("-")
        name = {"desktop": "stationär", "laptop": "bärbar", "none": "tom"}[computer]
        aliases["säng|säng " + name + " " + mask] = key
        if mask == "0":
            aliases["säng|säng " + name] = key
    table.update(FabricLabelSets=labels, FabricAliases=aliases, LoftRows=slots, LoftPieces=pieces)
    for field, values in table.items():
        hub.set_editor_property(field, values)
    u.log(f"LUNDEN_LOFT_READY rows {slots}, pieces {pieces}")
