"""#3221: the lights that follow a computer's power (web src/tillydesk.js deskPower), in BP_LundenLime.

A station that has parts to light (Olofs dator: home_computers.py) carries them in `LightParts`, their one material in
`LightOff` and the lit one in `LightOn`. Lit while the computer is on (the room's power with the room, our own session
without it) and the flat has power (MPC_LundenWeather PowerAvailable); the material is swapped only when that changes.
The other stations leave the arrays empty.
"""

import unreal as u

import player_parts as pp

MPC = "/Game/Lunden/Lighting/MPC_LundenWeather"


def variables():
    materials = pp.BP.get_object_reference_type(u.MaterialInterface.static_class())
    return {"LightParts": pp.array(pp.BP.get_object_reference_type(u.StaticMeshActor.static_class())),
            "LightOn": pp.array(materials), "LightOff": pp.array(materials), "LightsLit": pp.BOOL}


EDITABLE = ("LightParts", "LightOn", "LightOff")


def install(bp, me):
    """ShowLights(): called every tick, after the room's state is read."""
    g, _ = pp.function(bp, "ShowLights")
    on = g.op("BooleanOR", A=g.op("BooleanAND", A=g.get("Shared"), B=g.get("RoomPower")),
              B=g.op("BooleanAND", A=g.op("Not_PreBool", A=g.get("Shared")), B=g.get("Session")))
    mains = g.pure("KismetMaterialLibrary:GetScalarParameterValue", Collection=MPC, ParameterName="PowerAvailable")
    lit = g.op("BooleanAND", A=on, B=g.op("Greater_DoubleDouble", A=mains, B=0.5))
    g.branch(g.op("NotEqual_BoolBool", A=lit, B=g.get("LightsLit")))
    g.set("LightsLit", g.op("Not_PreBool", A=g.get("LightsLit")))
    part, index, _ = g.loop(g.get("LightParts"))
    mesh = g.get("StaticMeshComponent", "/Script/Engine.StaticMeshActor", part)
    off = g.fork(g.branch(g.get("LightsLit")), g.y + 400)
    g.run("PrimitiveComponent:SetMaterial", mesh, ElementIndex=0, Material=g.item(g.get("LightOn"), index))
    off.run("PrimitiveComponent:SetMaterial", mesh, ElementIndex=0, Material=off.item(off.get("LightOff"), index))
