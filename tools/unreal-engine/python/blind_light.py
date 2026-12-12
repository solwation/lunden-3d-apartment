"""#2751: src/blinds.js Blinds.update's light in Unreal, one BP_LundenBlindLight in the L1007 interaction level.

* The visitor's room loses daylight by how much of its glass its blinds and curtains cover (BLINDS.dim.dark/light,
  Curtain.daylightCut), eased over BLINDS.fade. The eased share is the weather collection's RoomDim, which UpdateSky
  (build_lighting.py) applies as daycycle.js does: inDay = day x (1 - dim) for the ambient, hemisphere and fill.
* Every covering's current cover goes to WindowCovers0..3, from which M_LundenWindowDaylight computes each home window's
  pass (src/windowlight.js windowPass), so a drawn blind also takes the window's own light, as on the web.
* The white pleated blinds glow (BLINDS.glow): daylight through them, more with the sun on their facade, warm from a lit
  room; a blackout blind only a little from a lit room.

The player's room is world.roomAt(player.level, x, z) from the exported raster (interaction.windowCoveringLight).
The web numbers are export data; only the native emissive gains below are Unreal-side guesses.
"""
import hashlib
from pathlib import Path

import unreal as u
import player_parts as pp

PATH = "/Game/Lunden/Generated/Interaction/BP_LundenBlindLight"
TAG = "lunden:blind-light"
WEATHER = "/Game/Lunden/Lighting/MPC_LundenWeather"
LAMP = "/Game/Lunden/Lighting/BP_LundenLamp"
MOTION = "lunden:window-covering:motion"
COVER_SLOTS = 16  # window_light.COVER_SLOTS
# The curtains' native emissive-unit guesses (build_curtains.DAY_GAIN / LAMP_GAIN, #2508): the same imported glTF
# EmissiveFactor scale, so the blinds' web emissive goes through the same conversion (*guess*, not measured on a blind).
DAY_GAIN = (22.6, 20.85, 19.0)
LAMP_GAIN = (13.37, 16.89, 24.68)
TICK = 0.05  # s; the room's fade (BLINDS.fade 1.2 s) stays smooth at 20 updates a second


def signature():
    return hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def controller(visible_path, covering_class):
    """Build (or reuse) BP_LundenBlindLight. visible_path: build_curtains' IsLampVisible; covering_class: the
    window covering motion controller (its Cover is the web's Blind.cover / Curtain.cover)."""
    assets, bp_lib = pp.ASSETS, pp.BP
    spec = signature() + ":" + visible_path
    lamp = assets.load_asset(LAMP)
    weather = assets.load_asset(WEATHER)
    if not lamp or not weather:
        raise RuntimeError("Build the Lunden lighting assets before the blind light")
    if assets.does_asset_exist(PATH):
        bp = assets.load_asset(PATH)
        if assets.get_metadata_tag(bp, "Lunden.SpecHash") == spec:
            return bp.generated_class()
        pp.events(bp)
        for name in ("Update", "UpdateGlow", "PlayerRoom", "RoomAt"):
            if bp_lib.find_graph(bp, name):
                bp_lib.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    obj = bp_lib.get_object_reference_type
    R, I, B, V = pp.REAL, pp.INT, pp.BOOL, pp.VEC
    config = {"Coverings": pp.array(obj(covering_class)), "Weight": pp.array(R), "Cut": pp.array(R),
              "IsCurtain": pp.array(B), "CoverRoom": pp.array(I), "Out": pp.array(R), "Dark": pp.array(B),
              "CoverDefaults": pp.array(R), "Raster": pp.array(I), "NX": I, "NZ": I, "Cell": R, "Floor": R,
              "LevelSwitch": R, "Top": R, "EyeHeight": R, "Fade": R,
              "Panels": pp.array(obj(u.StaticMeshActor.static_class())), "PanelCovering": pp.array(I),
              "LampTags": pp.array(pp.NAME), "LampRoom": pp.array(I), "RoomLitInit": pp.array(B),
              "DayColour": V, "WarmColour": V, "DarkColour": V, "GlowDay": R, "GlowSun": R, "GlowLamp": R,
              "UseEye": B, "Eye": V}
    state = {"Dim": R, "Goal": R, "Started": B, "Room": I, "W": R, "CutSum": R, "CC": R, "CoverValues": pp.array(R),
             "RoomLit": pp.array(B)}
    pp.variables(bp, {**config, **state})
    for name in config:
        bp_lib.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH) + ":"
    mpc = weather.get_path_name()
    cover_class = covering_class.get_path_name()

    # RoomAt(Location): world.roomAt(player.level, x, z) for an eye at Location (cm), + 1 (0: no covering room / not in the flat)
    g, pins = pp.function(bp, "RoomAt", [("Location", V)], [("Room", I)])
    where = g.node_of("KismetMathLibrary:BreakVector", InVec=pins["Location"])
    x = g.op("Divide_DoubleDouble", A=pp.out(where, "X"), B="100")
    z = g.op("Divide_DoubleDouble", A=pp.out(where, "Y"), B="100")
    feet = g.op("Subtract_DoubleDouble", A=g.op("Divide_DoubleDouble", A=pp.out(where, "Z"), B="100"), B=g.get("EyeHeight"))
    i = g.op("FFloor", A=g.op("Divide_DoubleDouble", A=x, B=g.get("Cell")))
    k = g.op("FFloor", A=g.op("Divide_DoubleDouble", A=z, B=g.get("Cell")))
    upper = g.op("Greater_DoubleDouble", A=feet, B=g.op("Add_DoubleDouble", A=g.get("Floor"), B=g.get("LevelSwitch")))
    level = g.op("SelectInt", A=1, B=0, bPickA=upper)
    inside = [g.op("GreaterEqual_IntInt", A=i, B=0), g.op("Less_IntInt", A=i, B=g.get("NX")),
              g.op("GreaterEqual_IntInt", A=k, B=0), g.op("Less_IntInt", A=k, B=g.get("NZ")),
              g.op("Greater_DoubleDouble", A=feet, B=g.op("Subtract_DoubleDouble", A=g.get("Floor"), B="0.5")),
              g.op("Less_DoubleDouble", A=feet, B=g.get("Top"))]
    both = inside[0]
    for more in inside[1:]:
        both = g.op("BooleanAND", A=both, B=more)
    outside = g.branch(both)
    g.fork(outside, 600).ret(Room=0)
    plane = g.op("Multiply_IntInt", A=g.get("NX"), B=g.get("NZ"))
    cell = g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=level, B=plane),
                B=g.op("Add_IntInt", A=g.op("Multiply_IntInt", A=k, B=g.get("NX")), B=i))
    g.ret(Room=g.item(g.get("Raster"), cell))

    # PlayerRoom: at the player's camera, or at Eye when UseEye (an editor-world capture has no camera manager)
    g, _ = pp.function(bp, "PlayerRoom", outputs=[("Room", I)])
    camera = g.fork(g.branch(g.get("UseEye")), 400)
    g.ret(Room=g.pure(me + "RoomAt", result="Room", Location=g.get("Eye")))
    manager = camera.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    none = camera.branch(camera.pure("KismetSystemLibrary:IsValid", Object=manager))
    camera.fork(none, 700).ret(Room=0)
    camera.ret(Room=camera.pure(me + "RoomAt", result="Room",
                                Location=camera.pure("PlayerCameraManager:GetCameraLocation", target=manager)))

    # UpdateGlow: Blinds.update's emissive for each blind fabric (white: day, sun on its facade, warm lit room; dark: lit)
    g, _ = pp.function(bp, "UpdateGlow")
    g.set("RoomLit", g.get("RoomLitInit"))
    found = g.run("GameplayStatics:GetAllActorsOfClass", ActorClass=lamp.generated_class().get_path_name())
    actor, _, lamps_done = g.loop(pp.out(found, "OutActors"))
    typed = g.cast(actor, ["CastToActor", "Cast To Actor"], u.Actor.static_class(), lamp.generated_class())
    g.branch(g.get("IsOn", lamp.generated_class().get_path_name(), typed))
    g.branch(g.pure(visible_path, result="Visible", Lamp=typed))
    tag, j, _ = g.loop(g.get("LampTags"))
    g.branch(g.pure("Actor:ActorHasTag", target=typed, Tag=tag))
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("RoomLit"), Index=g.item(g.get("LampRoom"), j), Item=True)
    g = g.fork(lamps_done, 900)

    def read(name):
        return g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=mpc, ParameterName=name)
    daylight = g.op("FMax", A=read("Daylight"), B="0")
    overcast = read("Overcast")
    powered = g.op("Greater_DoubleDouble", A=read("PowerAvailable"), B="0.5")
    sun = g.node_of("KismetMathLibrary:BreakColor",
                    InColor=g.pure("KismetMaterialLibrary:GetVectorParameterValue", Collection=mpc, ParameterName="SunDir"))
    clear = g.op("Subtract_DoubleDouble", A="1", B=overcast)
    day = g.op("Multiply_DoubleDouble", A=daylight,
               B=g.op("Subtract_DoubleDouble", A="1", B=g.op("Multiply_DoubleDouble", A=overcast, B="0.5")))
    high = g.op("Multiply_DoubleDouble", A=g.op("FClamp", Value=g.op("Multiply_DoubleDouble", A=pp.out(sun, "B"), B="4"),
                                                Min="0", Max="1"), B=clear)
    lamp_share = g.op("Multiply_DoubleDouble", A=g.get("GlowLamp"),
                      B=g.op("Subtract_DoubleDouble", A="1", B=g.op("Multiply_DoubleDouble", A=daylight, B="0.7")))
    panel, p, _ = g.loop(g.get("Panels"))
    c = g.item(g.get("PanelCovering"), p)
    lit = g.op("BooleanAND", A=g.item(g.get("RoomLit"), g.item(g.get("CoverRoom"), c)), B=powered)
    on = g.op("SelectFloat", A="1", B="0", bPickA=lit)
    sun_on = g.op("Multiply_DoubleDouble", A=g.op("FMax", A=g.op("Multiply_DoubleDouble", A=pp.out(sun, "G"),
                                                                    B=g.item(g.get("Out"), c)), B="0"), B=high)
    dg = g.op("Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=day, B=g.get("GlowDay")),
              B=g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=sun_on, B=g.get("GlowSun")), B=daylight))
    lg = g.op("Multiply_DoubleDouble", A=on, B=lamp_share)
    # MakeVector + scale: a float literal on the promotable vector operators is silently dropped (see build notes)
    white = g.op("Add_VectorVector", A=g.op("Multiply_VectorFloat", A=g.get("DayColour"), B=dg),
                 B=g.op("Multiply_VectorFloat", A=g.get("WarmColour"), B=lg))
    dark = g.op("Multiply_VectorFloat", A=g.get("DarkColour"), B=on)
    colour = g.op("SelectVector", A=dark, B=white, bPickA=g.item(g.get("Dark"), c))
    mesh = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", panel)
    g.run("MeshComponent:SetVectorParameterValueOnMaterials", target=mesh, ParameterName="EmissiveFactor", ParameterValue=colour)

    # Update(DeltaSeconds): the covers, the room's goal and its eased dim (Blinds.update), then the glow
    g, pins = pp.function(bp, "Update", [("DeltaSeconds", R)])
    g.set("Room", g.pure(me + "PlayerRoom", result="Room"))
    for name in ("W", "CutSum", "CC"):
        g.set(name, 0)
    g.set("CoverValues", g.get("CoverDefaults"))
    covering, ci, covers_done = g.loop(g.get("Coverings"))
    cover = g.get("Cover", cover_class, covering)
    g.run("KismetArrayLibrary:Array_Set", TargetArray=g.get("CoverValues"), Index=ci, Item=cover)
    mine = g.op("BooleanAND", A=g.op("EqualEqual_IntInt", A=g.item(g.get("CoverRoom"), ci), B=g.get("Room")),
                B=g.op("Greater_IntInt", A=g.get("Room"), B=0))
    g.branch(mine)
    share = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=cover, B=g.item(g.get("Cut"), ci)),
                 B=g.item(g.get("Weight"), ci))
    blind = g.fork(g.branch(g.item(g.get("IsCurtain"), ci)), 1300)
    g.set("CC", g.op("Add_DoubleDouble", A=g.get("CC"), B=share))
    blind.set("W", blind.op("Add_DoubleDouble", A=blind.get("W"), B=blind.item(blind.get("Weight"), ci)))
    blind.set("CutSum", blind.op("Add_DoubleDouble", A=blind.get("CutSum"), B=share))
    g = g.fork(covers_done, 1700)
    some = g.op("Greater_DoubleDouble", A=g.get("W"), B="0")
    w = g.op("SelectFloat", A=g.get("W"), B="1", bPickA=some)
    goal = g.op("SelectFloat", A=g.op("Divide_DoubleDouble", A=g.get("CutSum"), B=w), B="0", bPickA=some)
    cc = g.op("FMin", A=g.op("Divide_DoubleDouble", A=g.get("CC"), B=w), B="1")
    g.set("Goal", g.op("Subtract_DoubleDouble", A="1", B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A="1", B=goal),
                                                               B=g.op("Subtract_DoubleDouble", A="1", B=cc))))
    rate = g.op("FMin", A=g.op("Divide_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=pins["DeltaSeconds"], B="3"),
                               B=g.get("Fade")), B="1")
    rate = g.op("SelectFloat", A=rate, B="1", bPickA=g.get("Started"))
    eased = g.op("Add_DoubleDouble", A=g.get("Dim"),
                 B=g.op("Multiply_DoubleDouble", A=g.op("Subtract_DoubleDouble", A=g.get("Goal"), B=g.get("Dim")), B=rate))
    g.set("Dim", eased)
    near = g.op("Less_DoubleDouble", A=g.op("Abs", A=g.op("Subtract_DoubleDouble", A=g.get("Goal"), B=g.get("Dim"))), B="0.001")
    g.set("Dim", g.op("SelectFloat", A=g.get("Goal"), B=g.get("Dim"), bPickA=near))
    g.set("Started", True)
    g.run("KismetMaterialLibrary:SetScalarParameterValue", Collection=mpc, ParameterName="RoomDim", ParameterValue=g.get("Dim"))
    for slot in range(COVER_SLOTS // 4):
        colour = g.node_of("KismetMathLibrary:MakeColor")
        for n, channel in enumerate("RGBA"):
            pp.feed(colour, channel, g.item(g.get("CoverValues"), 4 * slot + n))
        g.run("KismetMaterialLibrary:SetVectorParameterValue", Collection=mpc, ParameterName=f"WindowCovers{slot}",
              ParameterValue=pp.out(colour, "ReturnValue"))
    g.run(me + "UpdateGlow")

    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    g.run("Actor:SetActorTickInterval", TickInterval=str(TICK))
    g.run(me + "Update", DeltaSeconds="0")
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    g.run(me + "Update", DeltaSeconds=pp.out(tick, "DeltaSeconds"))
    pp.compiled(bp)
    assets.set_metadata_tag(bp, "Lunden.SpecHash", spec)
    if not assets.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class()


def values(light, rows, by_id, motion, lights):
    """The actor's instance values from interaction.windowCoveringLight / windowCoverings and the exported lamps."""
    ids = [b["id"] for b in light["blinds"]] + [c["id"] for c in light["curtains"]]
    if len(ids) > COVER_SLOTS:
        raise RuntimeError("More L1007 coverings than cover slots")
    rows_by_web = {r["webId"]: r for r in rows}
    coverings = [motion[rows_by_web[i]["id"]] for i in ids]
    dim, glow = light["dim"], light["glow"]
    blinds, cloth = light["blinds"], light["curtains"]
    panels, panel_covering = [], []
    for n, b in enumerate(blinds):
        for part in rows_by_web[b["id"]]["parts"]:
            if part["change"]["half"][2] > 4 * part["rest"]["half"][2]:  # the fabric (window_coverings.reference)
                for key in ("original", "alternate"):
                    panels.append(by_id[part[key]])
                    panel_covering.append(n)
    lamp_tags, lamp_room = [], []
    raster = light["raster"]
    for lamp in lights:
        if lamp.get("unit"):  # a visited flat's lamp: lights.roomLit is L1007's own rooms
            continue
        if lamp.get("kind") == "room":
            r = next((n + 1 for n, room in enumerate(light["rooms"])
                      if room["level"] == lamp["level"] and room["room"] == lamp["room"]), 0)
        else:  # a floor/table lamp belongs to the room it stands in (lights.js floorRooms: roomAt at the lamp)
            web, r = lamp["position"]["web"], 0
            i, k = int(web[0] // raster["cell"]), int(web[2] // raster["cell"])
            # a lamp on a wall or in a corner: the nearest room cell around it, as RoomMap.at looks a little around
            for di, dk in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1), (2, 0), (-2, 0), (0, 2), (0, -2)):
                ii, kk = i + di, k + dk
                if not r and 0 <= ii < raster["nx"] and 0 <= kk < raster["nz"] and lamp["level"] in (0, 1):
                    r = raster["levels"][lamp["level"]][kk * raster["nx"] + ii]
        if r:
            lamp_tags.append(u.Name("lamp:" + lamp["id"]))
            lamp_room.append(r)
    covers = [float(rows_by_web[i]["motion"]["samples"][-1 if rows_by_web[i]["drawn"] else 0]["cover"]) for i in ids]
    return {
        "Coverings": coverings,
        "Weight": [float(b["width"]) for b in blinds] + [float(c["glass"]) for c in cloth],
        "Cut": [float(dim["dark"] if b["dark"] else dim["light"]) for b in blinds] + [float(c["daylightCut"]) for c in cloth],
        "IsCurtain": [False] * len(blinds) + [True] * len(cloth),
        "CoverRoom": [b["room"] + 1 for b in blinds] + [c["room"] + 1 for c in cloth],
        "Out": [float(b["out"]) for b in blinds] + [0.0] * len(cloth),
        "Dark": [bool(b["dark"]) for b in blinds] + [False] * len(cloth),
        "CoverDefaults": covers + [0.0] * (COVER_SLOTS - len(covers)),
        "Raster": [int(v) for level in raster["levels"] for v in level], "NX": int(raster["nx"]), "NZ": int(raster["nz"]),
        "Cell": float(raster["cell"]), "Floor": float(light["floor"]), "LevelSwitch": float(light["levelSwitch"]),
        "Top": float(light["top"]), "EyeHeight": 1.62, "Fade": float(light["fade"]),
        "Panels": panels, "PanelCovering": panel_covering, "LampTags": lamp_tags, "LampRoom": lamp_room,
        "RoomLitInit": [False] * (len(light["rooms"]) + 1),
        "DayColour": u.Vector(*(v * k for v, k in zip(light["colors"]["day"], DAY_GAIN))),
        "WarmColour": u.Vector(*(v * k for v, k in zip(light["colors"]["warm"], LAMP_GAIN))),
        "DarkColour": u.Vector(*(glow["dark"] * k for k in DAY_GAIN)),
        "GlowDay": float(glow["day"]), "GlowSun": float(glow["sun"]), "GlowLamp": float(glow["lamp"]),
    }


def place(light, rows, actors, cls, lights):
    """Spawn or update the one controller in the open interaction level. Returns whether the level changed."""
    every = list(actors.get_all_level_actors())
    by_id = {str(a.tags[0]): a for a in every if a.tags}
    motion = {str(a.tags[1]): a for a in every if len(a.tags) == 2 and str(a.tags[0]) == MOTION}
    found = [a for a in every if a.tags and str(a.tags[0]) == TAG]
    changed = False
    actor = found.pop() if found else None
    for extra in found:
        actors.destroy_actor(extra)
        changed = True
    if not actor:
        actor = actors.spawn_actor_from_class(cls, u.Vector(0, 0, 0))
        actor.set_actor_label("blind light")
        actor.tags = [u.Name(TAG)]
        changed = True
    for name, value in values(light, rows, by_id, motion, lights).items():
        actual = actor.get_editor_property(name)
        if (list(actual) if isinstance(value, list) else actual) != value:
            actor.set_editor_property(name, value)
            changed = True
    u.log(f"LUNDEN_BLIND_LIGHT {len(rows)} coverings, changed={changed}")
    return changed
