"""Build the two kettle grills (#2873): the courtyard's and L1007's patio kettle, lit and put out with E.

    run-python.ps1 tools/unreal-engine/python/build_grill.py [<measurements.json>] [--force | --check]

measurements.json interaction.grills (export-grill.js) carries, per kettle, its root node (the courtyard's own zone
`gard-grill`, the patio's furniture piece), the lid's hinge, the coals, the flames' base, the E box and the warm light in
the kettle's own frame, plus GRILL.burnSeconds and the web's flame, glow and light numbers. This builder copies the imported
gard-grill level to Generated/Outdoor/Level_grills and gives it one BP_LundenGrill actor per kettle (src/grill.js Grill):

- E with an empty hand on the kettle (its E box up to the grate, its bowl or its lid) lights it or puts it out
  (Grill.toggle). It goes out by itself after GRILL.burnSeconds (Grill.update).
- Lit, the lid swings open at the back (rotation.x up to 1.9 rad, dt * 1.5, smoothstep), flames lick up out of the kettle
  (GRILL.flames camera-facing additive tongues up to GRILL.height, their phases and circling as the web's), the coals glow
  and a warm point light (GRILL.light at 1.4 m, range 9 m, 0xff9a40) flickers. All of it fades in at dt * 0.8 and out at
  dt * 0.5 (Grill.k). A power cut leaves it burning (the web's `fire` lamp).
- The actor follows its kettle's root every tick, so the patio kettle's fire moves with the piece when it is rearranged.
- The courtyard grill's remaining burn time is saved (src/keep.js `grill`: KitchenValues courtyard.grill.Burn) and a
  restart lights it again with what was left; the patio kettle is not saved (as on the web).

The hand (build_hand.py, grill_hand.py) asks each BP_LundenGrill's UseGrill in TryUse. Build before build_hand.py.
The whole chicken on the grate is BP_LundenOven's (build_oven.py: it owns the chicken's cooking; this kettle answers Owns
and gives its Grate). The sausages are BP_LundenSausages' (build_sausages.py: it sets Food; the oven sets HasChicken).
- Smoke and sparks (grill_effects.py): one mesh of tiny quads each, laid out by its material's world position offset in the
  kettle's frame; the tick writes k and the top's height into their custom primitive data and hides them at k <= 0.01.
- Sounds (grill_audio.py, src/audio.js): lit, the whoomp (sfx.ignite) and the roar (sfx.fire, faded in over 1.5 s, attached
  so it follows a moved kettle); while it burns a crackle every 0.15 + 0.45 random s; put out, the lid's clack (sfx.lid) and
  the roar fades out over 1.5 s.
- The caught fish on the grate is BP_LundenRiverFishing's (river_fishing_keep.py: it sets HasFish; it cooks while On).
"""

import hashlib
import json
import math
from pathlib import Path
import random
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp  # noqa: E402
import river_material  # noqa: E402
import grill_audio  # noqa: E402  #2873
import grill_effects  # noqa: E402  #2873
from coffee_steam import place as effect_place  # noqa: E402
from build_pilot_doors import attach  # noqa: E402
from build_coffee import visibility_pick  # noqa: E402
from build_stats import count_function  # noqa: E402
from river_fish import custom, expr, linear  # noqa: E402

PATH = "/Game/Lunden/Outdoor/BP_LundenGrill"
LEVEL = "/Game/Lunden/Generated/Outdoor/Level_grills"
FOLDER = "/Game/Lunden/Outdoor"
FLAME = FOLDER + "/M_LundenGrillFlame"
COALS = FOLDER + "/M_LundenGrillCoals"
STAMP = "Lunden.SpecHash"
LIBRARY = pp.class_path("/Game/Lunden/Save/BFL_LundenSave")
SAVE = pp.class_path("/Game/Lunden/Save/SG_LundenSave")
MAP = "/Script/Engine.BlueprintMapLibrary:"
KL = "KismetStringLibrary:"
PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ACTOR = pp.BP.get_object_reference_type(u.Actor)
COLOR = pp.BP.get_struct_type(u.LinearColor.static_struct())
ASSETS, MEL = pp.ASSETS, u.MaterialEditingLibrary
LID_NEAR = 3.0  # cm: the lid's hinge group lies this close to its exported hinge (rounding)
SAVE_EVERY = 5.0  # s: the courtyard grill's burn time is checkpointed this often while it burns (*guess*)


def candela_per_web():
    """build_lighting.py CANDELA_PER_WEB (#2307: candela per web light intensity), read from its source as
    river_material.display_gain reads its exposure."""
    import ast
    tree = ast.parse(Path(__file__).with_name("build_lighting.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "CANDELA_PER_WEB" for t in node.targets):
            return float(ast.literal_eval(node.value))
    raise RuntimeError("build_lighting.py has no CANDELA_PER_WEB")


FUNCTIONS = ("FindFixtures", "StopRoar", "SetOn", "Owns", "UseGrill", "TickGrill", "PoseFlames", "TickEffects", "RestoreGrill", "SaveGrill", "CountStat")
SOUND = pp.BP.get_object_reference_type(u.SoundBase)
MESH = pp.BP.get_object_reference_type(u.StaticMeshComponent)

# src/grill.js flameTexture: a tongue (round at the bottom, pointed at the top) filled with a radial gradient from
# (32, 92) on a 64 x 128 canvas, additive. The plane's local X is up (+50 cm the tip), Y across.
FLAME_CODE = """
float v = saturate((50.0 - P.x) / 100.0) * 128.0;   // canvas y, 0 at the tip
float x = (P.y / 100.0) * 64.0;                      // canvas x - 32
float t = saturate((v - 2.0) / 122.0);
float half_w = 30.0 * pow(saturate(sin(3.14159 * t)), 0.55) * saturate(t / 0.18 + 0.25);
float inside = saturate((half_w - abs(x)) / 3.0);
float d = saturate(length(float2(x, v - 86.0)) / 60.0);
float4 c0 = float4(255, 250, 210, 255) / 255.0, c1 = float4(255, 190, 60, 242) / 255.0;
float4 c2 = float4(255, 80, 10, 140) / 255.0, c3 = float4(160, 20, 0, 0) / 255.0;
float4 c = d < 0.25 ? lerp(c0, c1, d / 0.25) : d < 0.6 ? lerp(c1, c2, (d - 0.25) / 0.35) : lerp(c2, c3, (d - 0.6) / 0.4);
float3 lin = pow(c.rgb, 2.2);
return lin * c.a * inside * Glow * Gain;
"""

# src/grill.js softTexture('rgba(255,200,90,1)', 'rgba(140,20,0,0.0)') on a CircleGeometry, coloured by coalMat.color, additive
COALS_CODE = """
float r = length(P.xy) / 50.0;
float4 c = lerp(float4(255, 200, 90, 255) / 255.0, float4(140, 20, 0, 0), saturate(r));
return pow(c.rgb, 2.2) * c.a * (r < 1.0 ? 1.0 : 0.0) * Tint * Gain;
"""


def key(name):
    return "courtyard.grill." + name


def join(g, *pins):
    """One exec line again from several (a Branch on true that every pin enters)."""
    node = g.at(g.g.add_branch_node())
    pp.feed(node, "Condition", True)
    for pin in pins:
        if pin is not None:
            pp.link(pin, pp.inp(node, "execute"))
    g.exec = pp.out(node, "then")


def either(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanOR", A=first, B=other)
    return first


def same(g, a, b):
    return g.op("EqualEqual_ObjectObject", A=a, B=b)


def parent(g, actor):
    return g.pure("Actor:GetAttachParentActor", target=actor)


def hidden(g, actor, hide):
    g.run("Actor:SetActorHiddenInGame", target=actor, bNewHidden=hide)


def valid(g, thing):
    return g.pure("KismetSystemLibrary:IsValid", Object=thing)


def variables():
    return {
        **{n: ACTOR for n in ("Root", "Kettle", "Lid", "Pick", "Light", "Coals")},
        "Flames": pp.array(ACTOR), "FlameA": pp.array(pp.REAL), "FlameR": pp.array(pp.REAL), "FlamePh": pp.array(pp.REAL),
        "FlameF": pp.array(pp.REAL), "RootTag": pp.NAME, "LidHinge": pp.VEC, "Top": pp.VEC, "CoalsAt": pp.VEC, "Grate": pp.VEC,
        "ClosedRot": pp.ROT, "OpenDeg": pp.REAL, "LidSpeed": pp.REAL, "Candela": pp.REAL, "HeightCm": pp.REAL,
        "WidthCm": pp.REAL, "WobbleCm": pp.REAL, "BurnSeconds": pp.REAL, "EaseUp": pp.REAL, "EaseDown": pp.REAL,
        "CoalTint": pp.VEC, "Saved": pp.BOOL, "GrillName": pp.STRING,
        # #2873: what lies on the grate, set by its owners: Food the sausages on it (BP_LundenSausages), HasChicken the whole bird
        # (BP_LundenOven); the lid stays open over food (src/grill.js occupied, #708) and each refuses the other
        "Food": pp.INT, "HasChicken": pp.BOOL,
        "HasFish": pp.BOOL,  # a caught fish on the grate (BP_LundenRiverFishing, river_fishing_keep.py)
        "On": pp.BOOL, "Burn": pp.REAL, "K": pp.REAL, "LidK": pp.REAL, "T": pp.REAL, "Lit": pp.INT,
        # #2873: smoke and sparks (grill_effects.py) and the fire's sounds (grill_audio.py); Ignites / Crackles / Clacks count
        # what played (tests)
        "Smoke": MESH, "Sparks": MESH, "IgniteSound": SOUND, "FireSound": SOUND, "LidSound": SOUND,
        "CrackleSounds": pp.array(SOUND), "Roar": pp.BP.get_object_reference_type(u.AudioComponent), "CrackleT": pp.REAL,
        "FireFadeIn": pp.REAL, "FireFadeOut": pp.REAL, "CrackleMin": pp.REAL, "CrackleSpan": pp.REAL,
        "Ignites": pp.INT, "Crackles": pp.INT, "Clacks": pp.INT,
        "Profile": pp.STRING, "Loaded": pp.BOOL, "NextSave": pp.REAL,
    }


def find_fixtures(bp, me):
    """FindFixtures(): the kettle's root by its tag, the lid's hinge group among its parts (the one at the exported hinge),
    made movable with the lid in it, and its closed pose. The tick calls it until the lid is found (levels stream in)."""
    g, _ = pp.function(bp, "FindFixtures")
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("RootTag"))
    g.branch(g.op("Greater_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=found), B=0))
    g.set("Root", g.item(found, 0))
    hinge = g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("Root")), Location=g.get("LidHinge"))
    part, _, done = g.loop(g.pure("Actor:GetAttachedActors", target=g.get("Root"), result="OutActors", bResetArray=True,
                                  bRecursivelyIncludeAttachedActors=True))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Vector_Distance", V1=g.pure("Actor:K2_GetActorLocation", target=part), V2=hinge), B=LID_NEAR))
    g.set("Lid", part)
    g.exec = done
    g.branch(valid(g, g.get("Lid")))
    g.set("Kettle", parent(g, g.get("Lid")))
    # imported parts are static: the lid's group and the lid in it move (as parasol_control.py's canopy)
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=g.get("Lid")), NewMobility="Movable")
    piece, _, done = g.loop(g.pure("Actor:GetAttachedActors", target=g.get("Lid"), result="OutActors", bResetArray=True,
                                   bRecursivelyIncludeAttachedActors=True))
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=piece), NewMobility="Movable")
    g.exec = done
    g.set("ClosedRot", g.op("InverseTransformRotation", T=g.pure("Actor:GetTransform", target=g.get("Kettle")),
                            Rotation=g.pure("Actor:K2_GetActorRotation", target=g.get("Lid"))))


def set_on(bp, me):
    """SetOn(Lit): Grill.set: burning for GRILL.burnSeconds, or out; the courtyard's is saved at once."""
    g, p = pp.function(bp, "SetOn", [("Lit", pp.BOOL)])
    g.branch(g.op("NotEqual_BoolBool", A=p["Lit"], B=g.get("On")))
    g.set("On", p["Lit"])
    g.set("Burn", g.op("SelectFloat", A=g.get("BurnSeconds"), B=0, bPickA=p["Lit"]))
    g.set("Lit", g.op("Add_IntInt", A=g.get("Lit"), B=g.op("SelectInt", A=1, B=0, bPickA=p["Lit"])))
    # #2873: sfx.ignite and the roar (sfx.fire) when lit; sfx.lid and the roar's stop() when put out (Grill.set)
    at = g.op("TransformLocation", T=g.pure("Actor:GetTransform"), Location=g.get("Top"))
    off = g.branch(p["Lit"])
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("IgniteSound"), Location=at)
    g.set("Ignites", g.op("Add_IntInt", A=g.get("Ignites"), B=1))
    g.run(me + ":StopRoar")
    g.set("Roar", g.pure("GameplayStatics:SpawnSoundAttached", Sound=g.get("FireSound"),
                         AttachToComponent=g.pure("Actor:K2_GetRootComponent"), Location=g.get("Top"), bAutoDestroy=True))
    g.set("CrackleT", 0.0)
    loud = g.branch(valid(g, g.get("Roar")))  # (none without an audio device, -nosound)
    g.run("AudioComponent:FadeIn", target=g.get("Roar"), FadeInDuration=g.get("FireFadeIn"), FadeVolumeLevel=1.0,
          StartTime=0.0, FadeCurve="Linear")
    o = g.fork(off, 700)
    o.run("GameplayStatics:PlaySoundAtLocation", Sound=o.get("LidSound"), Location=at)
    o.set("Clacks", o.op("Add_IntInt", A=o.get("Clacks"), B=1))
    o.run(me + ":StopRoar")
    join(g, g.exec, loud, o.exec)
    g.run(me + ":SaveGrill")


def stop_roar(bp, me):
    """StopRoar(): the roar fades out over 1.5 s (sfx.fire's stop()) and destroys itself."""
    g, _ = pp.function(bp, "StopRoar")
    g.branch(valid(g, g.get("Roar")))
    g.run("AudioComponent:FadeOut", target=g.get("Roar"), FadeOutDuration=g.get("FireFadeOut"), FadeVolumeLevel=0.0, FadeCurve="Linear")
    g.step(g.g.add_set_member_variable_node("Roar"))


def effects(bp, me):
    """TickEffects(Delta): the smoke's and sparks' k and the top's height (grill_effects.py), shown while k > 0.01; while it
    burns a crackle every CrackleMin + CrackleSpan random s (src/grill.js update: crackleT)."""
    g, p = pp.function(bp, "TickEffects", [("Delta", pp.REAL)])
    k = g.get("K")
    show = g.op("Greater_DoubleDouble", A=k, B=0.01)
    for name in ("Smoke", "Sparks"):
        skip = g.branch(valid(g, g.get(name)))
        mesh = g.get(name)
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=mesh, DataIndex=0, Value=k)
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=mesh, DataIndex=1, Value=top_z(g, g.get("Top")))
        g.run("SceneComponent:SetVisibility", target=mesh, bNewVisibility=show, bPropagateToChildren=False)
        join(g, g.exec, skip)
    g.branch(g.get("On"))
    g.set("CrackleT", g.op("Subtract_DoubleDouble", A=g.get("CrackleT"), B=p["Delta"]))
    g.branch(g.op("LessEqual_DoubleDouble", A=g.get("CrackleT"), B=0))
    sounds = g.get("CrackleSounds")
    pick = g.op("RandomIntegerInRange", Min=0, Max=g.op("Subtract_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=sounds), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(sounds, pick),
          Location=g.op("TransformLocation", T=g.pure("Actor:GetTransform"), Location=g.get("Top")))
    g.set("Crackles", g.op("Add_IntInt", A=g.get("Crackles"), B=1))
    g.set("CrackleT", g.op("Add_DoubleDouble", A=g.get("CrackleMin"), B=g.op("Multiply_DoubleDouble", A=g.op("RandomFloat"), B=g.get("CrackleSpan"))))


def use(bp, me):
    """Owns(Hit) -> Yes: the hit is this kettle (its E box, bowl, lid group or lid). UseGrill(Hit, HasHeld) -> Used: E with an
    empty hand on it toggles it. With something in the hand E goes on: the chicken onto the grate is BP_LundenOven's (#2873)."""
    g, p = pp.function(bp, "Owns", [("Hit", ACTOR)], [("Yes", pp.BOOL)])
    hit = p["Hit"]
    skip = g.branch(both_(g, valid(g, hit), valid(g, g.get("Pick"))))
    g.fork(skip, 300).ret(Yes=False)
    up = parent(g, hit)
    g.ret(Yes=either(g, same(g, hit, g.get("Pick")), same(g, hit, g.get("Lid")),
                     both_(g, valid(g, g.get("Kettle")), same(g, up, g.get("Kettle"))),
                     both_(g, valid(g, g.get("Lid")), same(g, up, g.get("Lid")))))

    g, p = pp.function(bp, "UseGrill", [("Hit", ACTOR), ("HasHeld", pp.BOOL)], [("Used", pp.BOOL)])
    skip = g.branch(g.op("Not_PreBool", A=p["HasHeld"]))
    g.fork(skip, 300).ret(Used=False)
    mine = g.branch(g.pure(me + ":Owns", result="Yes", Hit=p["Hit"]))
    g.run(me + ":SetOn", Lit=g.op("Not_PreBool", A=g.get("On")))
    # The web counts user toggles that light a grill. Restoring a saved fire also calls SetOn.
    out = g.branch(g.get("On"))
    g.run(me + ":CountStat", Key="grill", Amount=1)
    join(g, g.exec, out)
    g.ret(Used=True)
    g.fork(mine, 600).ret(Used=False)


def both_(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = g.op("BooleanAND", A=first, B=other)
    return first


def flames(bp, me):
    """PoseFlames(): src/grill.js update's flames: circling the kettle's middle at 0.6 rad/s, h = (0.35 + 0.35 (0.5 + 0.5
    sin(f t + ph))) GRILL.height k standing on the coals, 0.22 + 0.08 sin(9 t + ph) m wide, opacity k (0.65 + 0.35
    sin(13 t + ph)), facing the camera (the web's sprites)."""
    g, _ = pp.function(bp, "PoseFlames")
    t, k = g.get("T"), g.get("K")
    show = g.op("Greater_DoubleDouble", A=k, B=0.01)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0))
    flame, i, done = g.loop(g.get("Flames"))
    hidden(g, flame, g.op("Not_PreBool", A=show))
    g.branch(show)
    ph = g.item(g.get("FlamePh"), i)
    a = g.op("Add_DoubleDouble", A=g.item(g.get("FlameA"), i), B=g.op("Multiply_DoubleDouble", A=t, B=0.6))
    r = g.item(g.get("FlameR"), i)
    wave = g.op("Add_DoubleDouble", A=0.5, B=g.op("Multiply_DoubleDouble", A=0.5, B=g.op("Sin", A=g.op(
        "Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=t, B=g.item(g.get("FlameF"), i)), B=ph))))
    h = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=g.op("Add_DoubleDouble", A=0.35, B=g.op("Multiply_DoubleDouble", A=0.35, B=wave)),
                                             B=g.get("HeightCm")), B=k)
    h = g.op("FMax", A=h, B=0.1)
    top, coals = g.get("Top"), g.get("CoalsAt")
    rel = g.op("MakeVector",
               X=g.op("Add_DoubleDouble", A=top_x(g, top), B=g.op("Multiply_DoubleDouble", A=g.op("Cos", A=a), B=r)),
               Y=g.op("Add_DoubleDouble", A=top_y(g, top), B=g.op("Multiply_DoubleDouble", A=g.op("Sin", A=a), B=r)),
               Z=g.op("Add_DoubleDouble", A=top_z(g, coals), B=g.op("Multiply_DoubleDouble", A=h, B=0.5)))
    g.run("Actor:K2_SetActorRelativeLocation", target=flame, NewRelativeLocation=rel, bSweep=False, bTeleport=True)
    width = g.op("Add_DoubleDouble", A=g.get("WidthCm"), B=g.op("Multiply_DoubleDouble", A=g.get("WobbleCm"), B=g.op("Sin", A=g.op(
        "Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=t, B=9.0), B=ph))))
    g.run("Actor:SetActorScale3D", target=flame, NewScale3D=g.op("MakeVector", X=g.op("Divide_DoubleDouble", A=h, B=100.0),
                                                                     Y=g.op("Divide_DoubleDouble", A=width, B=100.0), Z=1.0))
    look = g.op("FindLookAtRotation", Start=g.pure("Actor:K2_GetActorLocation", target=flame), Target=eye)
    yaw = rot_yaw(g, look)
    g.run("Actor:K2_SetActorRotation", target=flame, NewRotation=g.op("MakeRotator", Roll=0, Pitch=90, Yaw=yaw), bTeleportPhysics=True)
    glow = g.op("Multiply_DoubleDouble", A=k, B=g.op("Add_DoubleDouble", A=0.65, B=g.op("Multiply_DoubleDouble", A=0.35, B=g.op("Sin", A=g.op(
        "Add_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=t, B=13.0), B=ph)))))
    mesh = g.pure("Actor:GetComponentByClass", target=flame, ComponentClass="/Script/Engine.StaticMeshComponent")
    g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=mesh, DataIndex=0, Value=glow)
    g.exec = done


def _break(g, path, pin, name):
    node = g.call("KismetMathLibrary:" + path)
    pp.feed(node, pin, name)
    return node


def top_x(g, v):
    return pp.out(_break(g, "BreakVector", "InVec", v), "X")


def top_y(g, v):
    return pp.out(_break(g, "BreakVector", "InVec", v), "Y")


def top_z(g, v):
    return pp.out(_break(g, "BreakVector", "InVec", v), "Z")


def rot_yaw(g, r):
    return pp.out(_break(g, "BreakRotator", "InRot", r), "Yaw")


def tick(bp, me):
    g, p = pp.function(bp, "TickGrill", [("Delta", pp.REAL)])
    delta = p["Delta"]
    ready = g.branch(valid(g, g.get("Lid")))
    g.fork(ready, 2400).run(me + ":FindFixtures")
    # follow the kettle's root (a rearranged patio kettle takes its fire along)
    g.run("Actor:K2_SetActorTransform", NewTransform=g.pure("Actor:GetTransform", target=g.get("Root")), bSweep=False, bTeleport=True)
    g.set("T", g.op("Add_DoubleDouble", A=g.get("T"), B=delta))
    # burnt out (Grill.update: burn -= dt; <= 0 puts it out)
    burning = g.branch(g.get("On"))
    g.set("Burn", g.op("Subtract_DoubleDouble", A=g.get("Burn"), B=delta))
    out = g.branch(g.op("Greater_DoubleDouble", A=g.get("Burn"), B=0))
    nxt = g.pure("GameplayStatics:GetTimeSeconds")
    due = g.branch(g.op("GreaterEqual_DoubleDouble", A=nxt, B=g.get("NextSave")))
    g.set("NextSave", g.op("Add_DoubleDouble", A=nxt, B=SAVE_EVERY))
    g.run(me + ":SaveGrill")
    o = g.fork(out, 2600)
    o.run(me + ":SetOn", Lit=False)
    join(g, g.exec, burning, due, o.exec)
    on = g.op("SelectFloat", A=1, B=0, bPickA=g.get("On"))
    g.set("K", g.op("FInterpTo_Constant", Current=g.get("K"), Target=on, DeltaTime=delta,
                    InterpSpeed=g.op("SelectFloat", A=g.get("EaseUp"), B=g.get("EaseDown"), bPickA=g.get("On"))))
    # the lid stays open over food on the grate (src/grill.js update: lidOpen = on || occupied(), #708)
    lid_open = g.op("SelectFloat", A=1, B=0, bPickA=either(g, g.get("On"), g.op("Greater_IntInt", A=g.get("Food"), B=0), g.get("HasChicken"), g.get("HasFish")))
    g.set("LidK", g.op("FInterpTo_Constant", Current=g.get("LidK"), Target=lid_open, DeltaTime=delta, InterpSpeed=g.get("LidSpeed")))
    # the lid swings up and back about its hinge's local X (web rotation.x > 0 is Unreal roll > 0), smoothstep
    lid_ok = g.branch(valid(g, g.get("Lid")))
    lk = g.get("LidK")
    smooth = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=lk, B=lk), B=g.op("Subtract_DoubleDouble", A=3, B=g.op("Multiply_DoubleDouble", A=2, B=lk)))
    roll = g.op("Multiply_DoubleDouble", A=smooth, B=g.get("OpenDeg"))
    g.run("Actor:K2_SetActorRelativeRotation", target=g.get("Lid"),
          NewRelativeRotation=g.op("ComposeRotators", A=g.op("MakeRotator", Roll=roll, Pitch=0, Yaw=0), B=g.get("ClosedRot")),
          bSweep=False, bTeleport=True)
    join(g, g.exec, lid_ok)
    t, k = g.get("T"), g.get("K")
    flick = g.op("Add_DoubleDouble", A=0.85, B=g.op("Multiply_DoubleDouble", A=0.15, B=g.op("Multiply_DoubleDouble",
                 A=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=t, B=23.0)), B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=t, B=7.3)))))
    light = g.pure("Actor:GetComponentByClass", target=g.get("Light"), ComponentClass="/Script/Engine.PointLightComponent")
    g.run("LightComponent:SetIntensity", target=light, NewIntensity=g.op("Multiply_DoubleDouble", A=g.get("Candela"),
                                                                         B=g.op("Multiply_DoubleDouble", A=k, B=flick)))
    hidden(g, g.get("Light"), g.op("LessEqual_DoubleDouble", A=k, B=0.001))
    # the coals' glow: coalMat.color (k (0.8 + 0.2 sin 3t), 0.55 k, 0.3 k)
    tint = g.get("CoalTint")
    coals = g.pure("Actor:GetComponentByClass", target=g.get("Coals"), ComponentClass="/Script/Engine.StaticMeshComponent")
    red = g.op("Multiply_DoubleDouble", A=k, B=g.op("Add_DoubleDouble", A=top_x(g, tint),
                                                    B=g.op("Multiply_DoubleDouble", A=0.2, B=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=t, B=3.0)))))
    for index, value in ((0, red), (1, g.op("Multiply_DoubleDouble", A=k, B=top_y(g, tint))), (2, g.op("Multiply_DoubleDouble", A=k, B=top_z(g, tint)))):
        g.run("PrimitiveComponent:SetCustomPrimitiveDataFloat", target=coals, DataIndex=index, Value=value)
    hidden(g, g.get("Coals"), g.op("LessEqual_DoubleDouble", A=k, B=0.001))
    g.run(me + ":PoseFlames")
    g.run(me + ":TickEffects", Delta=delta)


def save_grill(bp, me):
    g, _ = pp.function(bp, "SaveGrill")
    g.branch(both_(g, g.get("Loaded"), g.get("Saved")))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.branch(g.pure(KL + "EqualEqual_StrStr", A=g.get("PlayerId", SAVE, saved), B=g.get("Profile")))
    # src/keep.js grill.save: { burn: Math.round(grill.burn) } while it burns, nothing when out
    burn = g.op("SelectFloat", A=g.op("Conv_IntToDouble", InInt=g.op("Round", A=g.get("Burn"))), B=0, bPickA=g.get("On"))
    g.run(MAP + "Map_Add", TargetMap=g.get("KitchenValues", SAVE, saved), Key=key("Burn"), Value=burn)
    g.run(LIBRARY + ":WriteSave", Save=saved)


def restore_grill(bp, me):
    g, _ = pp.function(bp, "RestoreGrill")
    g.set("Loaded", True)
    g.branch(g.get("Saved"))
    saved = g.pure(LIBRARY + ":LoadSave", result="Save")
    g.set("Profile", g.get("PlayerId", SAVE, saved))
    found = g.node_of(MAP + "Map_Find", TargetMap=g.get("KitchenValues", SAVE, saved), Key=key("Burn"))
    left = pp.out(found, "Value")
    g.branch(g.op("Greater_DoubleDouble", A=left, B=0))
    # src/keep.js grill.load: grill.set(true, { silent }) and the burn time that was left
    g.run(me + ":SetOn", Lit=True)
    g.set("Burn", left)
    g.run(me + ":SaveGrill")


def build_blueprint():
    sources = (Path(__file__), Path(pp.__file__), Path(grill_audio.__file__), Path(grill_effects.__file__))
    code = b"".join(path.read_bytes().replace(b"\r\n", b"\n") for path in sources)
    signature = hashlib.sha256(code).hexdigest()
    bp = ASSETS.load_asset(PATH) if ASSETS.does_asset_exist(PATH) else None
    if bp and ASSETS.get_metadata_tag(bp, STAMP) == signature and "--force" not in sys.argv:
        return bp.generated_class(), signature
    if bp:
        event_graph = pp.GRAPH.get_graph_editor_by_name(bp, "EventGraph")
        event_graph.remove_nodes(list(event_graph.list_all_nodes()))
        for name in FUNCTIONS:
            if pp.BP.find_graph(bp, name):
                pp.BP.remove_function_graph(bp, name)
        pp.BP.compile_blueprint(bp)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor)
        folder, name = PATH.rsplit("/", 1)
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not build " + PATH)
    wanted = variables()
    pp.variables(bp, wanted)
    for name in wanted:
        pp.BP.set_blueprint_variable_instance_editable(bp, name, True)
    me = pp.class_path(PATH)
    find_fixtures(bp, me)
    save_grill(bp, me)
    stop_roar(bp, me)
    set_on(bp, me)
    restore_grill(bp, me)
    count_function(bp)
    use(bp, me)
    flames(bp, me)
    effects(bp, me)
    tick(bp, me)
    g = pp.events(bp)
    pp.event(g, bp, "Add Event|Event BeginPlay", "ReceiveBeginPlay", 0)
    g.run(me + ":RestoreGrill")
    tick_event = pp.event(g, bp, "Add Event|Event Tick", "ReceiveTick", 500)
    g.run(me + ":TickGrill", Delta=pp.out(tick_event, "DeltaSeconds"))
    pp.event(g, bp, "Add Event|Event EndPlay", "ReceiveEndPlay", 1000)
    g.run(me + ":SaveGrill")
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, STAMP, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + PATH)
    return bp.generated_class(), signature


def material(path, label, code, inputs, signature):
    """An unlit, additive, two-sided material from a Custom node over the mesh's local position and custom primitive data."""
    if ASSETS.does_asset_exist(path):
        m = ASSETS.load_asset(path)
        if ASSETS.get_metadata_tag(m, STAMP) == signature:
            return m
        MEL.delete_all_material_expressions(m)
    else:
        folder, name = path.rsplit("/", 1)
        m = u.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, u.Material, u.MaterialFactoryNew())
        if not m:
            raise RuntimeError("Could not make " + path)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m.set_editor_property("two_sided", True)
    pins = {"P": (expr(m, u.MaterialExpressionLocalPosition, -900, 0), ""),
            "Gain": (expr(m, u.MaterialExpressionConstant, -900, 400, r=river_material.display_gain()), "")}
    for name, (index, y) in inputs.items():
        if name == "Tint":
            node = expr(m, u.MaterialExpressionScalarParameter, -1200, y, parameter_name="TintR", use_custom_primitive_data=True, primitive_data_index=0)
            gn = expr(m, u.MaterialExpressionScalarParameter, -1200, y + 100, parameter_name="TintG", use_custom_primitive_data=True, primitive_data_index=1)
            bn = expr(m, u.MaterialExpressionScalarParameter, -1200, y + 200, parameter_name="TintB", use_custom_primitive_data=True, primitive_data_index=2)
            rg = expr(m, u.MaterialExpressionAppendVector, -1000, y)
            MEL.connect_material_expressions(node, "", rg, "A")
            MEL.connect_material_expressions(gn, "", rg, "B")
            rgb = expr(m, u.MaterialExpressionAppendVector, -950, y + 100)
            MEL.connect_material_expressions(rg, "", rgb, "A")
            MEL.connect_material_expressions(bn, "", rgb, "B")
            pins[name] = (rgb, "")
        else:
            pins[name] = (expr(m, u.MaterialExpressionScalarParameter, -900, y, parameter_name=name, use_custom_primitive_data=True,
                               primitive_data_index=index), "")
    node = custom(m, label, code, pins, -500, 0, u.CustomMaterialOutputType.CMOT_FLOAT3)
    if not MEL.connect_material_property(node, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Could not wire " + path)
    MEL.recompile_material(m)
    ASSETS.set_metadata_tag(m, STAMP, signature)
    if not ASSETS.save_loaded_asset(m, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + path)
    return m


def build_level(cls, spec, signature):
    maps = u.EditorLoadingAndSavingUtils
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    flame_mat = material(FLAME, "Lunden grill flame (grill.js flameTexture, additive)", FLAME_CODE, {"Glow": (0, 200)}, signature)
    coal_mat = material(COALS, "Lunden grill coals (grill.js softTexture, coalMat)", COALS_CODE, {"Tint": (0, 200)}, signature)
    smoke_mesh, spark_mesh = grill_effects.build_assets()
    sounds = grill_audio.build(PROJECT)
    zone = spec["zone"]
    source = f"/Game/Lunden/Generated/{zone}/Level_{zone}"
    if ASSETS.does_asset_exist(LEVEL):
        maps.new_blank_map(False)
        if not ASSETS.delete_asset(LEVEL):
            raise RuntimeError(f"Could not clear previous generated level {LEVEL}")
    imported = maps.load_map(source)
    if not imported or not maps.save_map(imported, LEVEL):
        raise RuntimeError(f"Could not copy {source} to {LEVEL}")
    world = maps.load_map(LEVEL)
    for actor in actors.get_all_level_actors():
        if actor.tags and isinstance(actor, u.StaticMeshActor):
            actor.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    plane = u.load_asset("/Engine/BasicShapes/Plane")  # 100 cm, in its XY plane
    for row in spec["grills"]:
        rng = random.Random(f"grill-{row['id']}")
        grill = actors.spawn_actor_from_class(cls, u.Vector(*row["rootLocation"]))
        grill.set_actor_label(f"Grill {row['id']}")
        grill.tags = [u.Name("lunden:grill"), u.Name("grill:" + row["id"])]
        origin = u.Vector(*row["rootLocation"])

        def at(rel):  # (built with the actor unturned; it takes its root's turn in the first tick)
            return [origin.x + rel[0], origin.y + rel[1], origin.z + rel[2]]

        pick = visibility_pick(actors, grill, f"Grill {row['id']} E box", "grill-use:" + row["id"], at(row["pick"]["centre"]),
                               [max(2.0, h) for h in row["pick"]["halfCm"]])
        L = row["light"]
        light = actors.spawn_actor_from_class(u.PointLight, u.Vector(*at(L["at"])))
        light.set_actor_label(f"Grill {row['id']} fire light")
        lc = light.point_light_component
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        lc.set_editor_property("attenuation_radius", float(L["rangeCm"]))
        lc.set_editor_property("cast_shadows", False)  # one shadow-casting light (the sun/moon), as the web
        lc.set_light_color(linear(L["colour"]))
        lc.set_intensity(0.0)
        light.set_actor_hidden_in_game(True)
        attach(light, grill)
        C = row["coals"]
        coals = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*at(C["centre"])))
        coals.set_actor_label(f"Grill {row['id']} coals")
        cm = coals.static_mesh_component
        cm.set_mobility(u.ComponentMobility.MOVABLE)
        cm.set_static_mesh(plane)
        cm.set_material(0, coal_mat)
        cm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        cm.set_editor_property("cast_shadow", False)
        coals.set_actor_scale3d(u.Vector(C["radiusCm"] / 50, C["radiusCm"] / 50, 1))
        coals.set_actor_hidden_in_game(True)
        coals.set_actor_enable_collision(False)  # (the hand's view ray must reach the E box, not the glow)
        attach(coals, grill)
        F = row["flames"]
        flames_, a, r, ph, f = [], [], [], [], []
        for i in range(F["count"]):
            # src/grill.js: a = i / n 2 pi + rnd, r = (0.05 + 0.15 rnd) q, ph = 10 rnd, f = 6 + 6 rnd
            a.append(i / F["count"] * 2 * math.pi + rng.random())
            r.append(F["r0Cm"] + (F["r1Cm"] - F["r0Cm"]) * rng.random())
            ph.append(10 * rng.random())
            f.append(6 + 6 * rng.random())
            flame = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*at(row["top"])))
            flame.set_actor_label(f"Grill {row['id']} flame {i}")
            fm = flame.static_mesh_component
            fm.set_mobility(u.ComponentMobility.MOVABLE)
            fm.set_static_mesh(plane)
            fm.set_material(0, flame_mat)
            fm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            fm.set_editor_property("cast_shadow", False)
            flame.set_actor_hidden_in_game(True)
            flame.set_actor_enable_collision(False)
            attach(flame, grill)
            flames_.append(flame)
        smoke = effect_place(actors, smoke_mesh, f"Grill {row['id']} smoke", origin, grill, attach)
        sparks = effect_place(actors, spark_mesh, f"Grill {row['id']} sparks", origin, grill, attach)
        values = {
            "Smoke": smoke, "Sparks": sparks, "IgniteSound": sounds["Ignite"], "FireSound": sounds["Fire"], "LidSound": sounds["Lid"],
            "CrackleSounds": [sounds[f"Crackle{i}"] for i in range(grill_audio.CRACKLES)], "FireFadeIn": grill_audio.FIRE_FADE_IN,
            "FireFadeOut": grill_audio.FIRE_FADE_OUT, "CrackleMin": grill_audio.CRACKLE_MIN, "CrackleSpan": grill_audio.CRACKLE_SPAN,
            "RootTag": u.Name(row["root"]), "Pick": pick, "Light": light, "Coals": coals, "Flames": flames_,
            "FlameA": a, "FlameR": r, "FlamePh": ph, "FlameF": f,
            "LidHinge": u.Vector(*row["lid"]["hinge"]), "Top": u.Vector(*row["top"]), "CoalsAt": u.Vector(*C["centre"]),
            # the cooking grate (src/grill.js grateTop): the E box stops there (export-grill.js pick, #717)
            "Grate": u.Vector(row["pick"]["centre"][0], row["pick"]["centre"][1], row["pick"]["centre"][2] + row["pick"]["halfCm"][2]),
            "OpenDeg": math.degrees(row["lid"]["openRad"]), "LidSpeed": float(row["lid"]["speed"]),
            "Candela": candela_per_web() * float(L["intensity"]), "HeightCm": float(F["heightCm"]), "WidthCm": float(F["widthCm"]),
            "WobbleCm": float(F["wobbleCm"]), "BurnSeconds": float(spec["burnSeconds"]), "EaseUp": float(spec["ease"]["up"]),
            "EaseDown": float(spec["ease"]["down"]), "CoalTint": u.Vector(*spec["coalColour"]), "Saved": bool(row["saved"]),
            "GrillName": row["name"],
        }
        for name, value in values.items():
            grill.set_editor_property(name, value)
    if not maps.save_map(world, LEVEL):
        raise RuntimeError("Could not save " + LEVEL)


def main(argv):
    paths = [arg for arg in argv if not arg.startswith("--")]
    measurements = Path(paths[0]) if paths else PROJECT / "Import/measurements.json"
    spec = json.loads(measurements.read_text(encoding="utf-8"))["interaction"]["grills"]
    cls, signature = build_blueprint()
    generated = PROJECT / "Content/Lunden/Generated"
    imported = json.loads((generated / spec["zone"] / "import-stamp.json").read_text(encoding="utf-8"))
    level = generated / "Outdoor/Level_grills.umap"
    stamp = level.with_name("build-stamp-grills.json")
    inputs = {"importFingerprint": imported["contentFingerprint"], "importGlb": imported["export"]["sha256"],
              "blueprint": signature, "engine": u.SystemLibrary.get_engine_version(), "recipe": spec,
              "audio": grill_audio.SPEC, "effects": grill_effects.spec()}
    if "--check" in argv:
        old = json.loads(stamp.read_text(encoding="utf-8")) if stamp.is_file() else {}
        if old.get("inputs") != inputs or not level.is_file() or old.get("level") != hashlib.sha256(level.read_bytes()).hexdigest():
            raise RuntimeError(f"{LEVEL} is not built from these inputs")
        u.log("LUNDEN_GRILL_CHECK_OK")
        return
    if "--force" not in argv and stamp.is_file() and level.is_file():
        old = json.loads(stamp.read_text(encoding="utf-8"))
        if old.get("inputs") == inputs and old.get("level") == hashlib.sha256(level.read_bytes()).hexdigest():
            u.log("LUNDEN_GRILL_BUILD_OK (unchanged)")
            return
    build_level(cls, spec, signature)
    stamp.write_text(json.dumps({"inputs": inputs, "level": hashlib.sha256(level.read_bytes()).hexdigest()},
                                indent=1, sort_keys=True) + "\n", encoding="utf-8")
    u.log("LUNDEN_GRILL_BUILD_OK")


if __name__ == "__main__":
    main(sys.argv[1:])
