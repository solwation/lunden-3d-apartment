"""L1007's air fryer, on the oven actor so both can use the same hand and fish finger."""

import unreal as u

import fryer_audio
import fryer_fries
import fryer_vent
import player_parts as pp
import room_audio
from build_coffee import visibility_pick
from build_pilot_doors import attach

ACTOR = pp.BP.get_object_reference_type(u.Actor)
DIGITS = pp.BP.get_object_reference_type(u.TextRenderComponent)
STATE = {"FryerOpen": pp.BOOL, "FryerRunning": pp.BOOL, "FryerLeft": pp.REAL, "FryerDone": pp.BOOL,
         "FishInFryer": pp.BOOL, **fryer_fries.STATE}
FUNCTIONS = ("FindFryer", "FryerDisplay", "FryerFan", "FryerVent", "TickFryer", "RefreshFryerFish", "UseFryer", *fryer_fries.FUNCTIONS)
USE_RESULTS = [("Used", pp.BOOL), ("Place", pp.BOOL), ("PlaceLocation", pp.VEC), ("PlaceRotation", pp.ROT),
               ("GrabOverride", ACTOR)]
KL = "KismetStringLibrary:"


def variables():
    return {
        **fryer_fries.variables(),
        **fryer_vent.variables(),
        **{name: ACTOR for name in ("FryerBasket", "FryerAnchor", "FryerHandle", "FryerTray", "FryerPanel")},
        "FryerFanSound": pp.BP.get_object_reference_type(u.SoundBase),
        "FryerDoneSound": pp.BP.get_object_reference_type(u.SoundBase),
        "FryerFanVoice": pp.BP.get_object_reference_type(u.AudioComponent), "FryerFanOn": pp.BOOL,
        "FryerDigits": DIGITS, "FryerBasketTag": pp.NAME, "FryerHome": pp.VEC, "FryerOut": pp.VEC,
        "FryerFishSeat": pp.VEC, "FryerFishRotation": pp.ROT,
        **{name: pp.REAL for name in ("FryerSlide", "FryerTravel", "FryerCycle", "FryerClock", "FryerRate")},
        **{name: pp.STRING for name in ("FryerTemperature", "FryerOpenText", "FryerEndText", "FryerEggText",
                                       "FryerChickenText", "FryerOtherText", "FryerShown")},
    }


def seat(g):
    return g.op("TransformLocation", T=g.pure("Actor:GetTransform", target=g.get("FryerAnchor")),
                Location=g.get("FryerFishSeat"))


def find(bp, me):
    g, _ = pp.function(bp, "FindFryer")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FryerAnchor")))
    found = g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=g.get("FryerBasketTag"))
    basket, _, _ = g.loop(found)
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=basket), NewMobility="Movable")
    g.run("Actor:SetActorEnableCollision", target=basket, bNewActorEnableCollision=False)
    parts = g.pure("Actor:GetAttachedActors", target=basket, result="OutActors", bResetArray=True,
                   bRecursivelyIncludeAttachedActors=True)
    part, _, done = g.loop(parts)
    g.run("SceneComponent:SetMobility", target=g.pure("Actor:K2_GetRootComponent", target=part), NewMobility="Movable")
    g.run("Actor:SetActorEnableCollision", target=part, bNewActorEnableCollision=False)
    g.exec = done
    g.run("Actor:K2_AttachToActor", target=basket, ParentActor=g.get("FryerAnchor"), LocationRule="KeepWorld",
          RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.set("FryerBasket", basket)
    # A resumed profile starts with the basket already at its saved position.
    g.set("FryerTravel", g.op("SelectFloat", A=1, B=0, bPickA=g.get("FryerOpen")))
    for function in ("ShowFries", "PaintFries", "ShowFriesServing", "PaintFriesServing"):
        g.run(me + ":" + function)



def display(bp, me):
    g, _ = pp.function(bp, "FryerDisplay")
    remaining = g.op("FCeil", A=g.op("Multiply_DoubleDouble", A=g.get("FryerLeft"), B=g.get("FryerClock")))
    minutes = g.op("Divide_IntInt", A=remaining, B=60)
    seconds = g.op("Percent_IntInt", A=remaining, B=60)
    pad = g.op("SelectString", A="0", B="", bPickA=g.op("Less_IntInt", A=seconds, B=10))
    two = g.pure(KL + "Concat_StrStr", A=pad, B=g.pure(KL + "Conv_IntToString", InInt=seconds))
    minute = g.pure(KL + "Concat_StrStr", A=g.pure(KL + "Conv_IntToString", InInt=minutes), B=":")
    clock = g.pure(KL + "Concat_StrStr", A=minute, B=two)
    running = g.pure(KL + "Concat_StrStr", A=g.get("FryerTemperature"), B=clock)
    idle = g.op("SelectString", A=g.get("FryerEndText"), B="", bPickA=g.get("FryerDone"))
    lit = g.op("SelectString", A=running, B=idle, bPickA=g.get("FryerRunning"))
    shown = g.op("SelectString", A=lit, B="", bPickA=g.pure(me + ":Powered", result="Yes"))
    g.branch(g.op("Not_PreBool", A=g.pure(KL + "EqualEqual_StrStr", A=g.get("FryerShown"), B=shown)))
    g.set("FryerShown", shown)
    g.run("TextRenderComponent:K2_SetText", target=g.get("FryerDigits"),
          Value=g.pure("KismetTextLibrary:Conv_StringToText", InString=g.get("FryerShown")))


def fan(bp):
    g, p = pp.function(bp, "FryerFan", [("Active", pp.BOOL)])
    # Only a heat transition starts or fades a voice, including when a saved run resumes.
    g.branch(g.op("NotEqual_BoolBool", A=p["Active"], B=g.get("FryerFanOn")))
    g.set("FryerFanOn", p["Active"])
    idle = g.branch(p["Active"])
    voice = g.pure("GameplayStatics:SpawnSoundAtLocation", Sound=g.get("FryerFanSound"),
                   Location=g.get("FryerHome"), bAutoDestroy=True)
    g.set("FryerFanVoice", voice)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FryerFanVoice")))
    g.run("AudioComponent:FadeIn", target=g.get("FryerFanVoice"), FadeInDuration=fryer_audio.FAN_IN,
          FadeVolumeLevel=1.0, StartTime=0.0, FadeCurve="Linear")

    g = g.fork(idle, 700)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FryerFanVoice")))
    g.run("AudioComponent:FadeOut", target=g.get("FryerFanVoice"), FadeOutDuration=fryer_audio.FAN_OUT,
          FadeVolumeLevel=0.0, FadeCurve="Linear")
    g.step(g.g.add_set_member_variable_node("FryerFanVoice"))


def tick(bp, me, names, oven):
    g, p = pp.function(bp, "TickFryer", [("Delta", pp.REAL)])
    missing = g.branch(g.op("Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.get("FryerBasket"))))
    g.run(me + ":FindFryer")
    oven.join(g, g.exec, missing)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FryerBasket")))
    g.run(me + ":FindFriesBag")

    step = g.op("Divide_DoubleDouble", A=p["Delta"], B=g.get("FryerSlide"))
    travel = g.get("FryerTravel")
    g.set("FryerTravel", g.op("SelectFloat", bPickA=g.get("FryerOpen"),
                             A=g.op("FMin", A=1, B=g.op("Add_DoubleDouble", A=travel, B=step)),
                             B=g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=travel, B=step))))
    k = g.get("FryerTravel")
    eased = g.op("Multiply_DoubleDouble", A=g.op("Multiply_DoubleDouble", A=k, B=k),
                 B=g.op("Subtract_DoubleDouble", A=3, B=g.op("Multiply_DoubleDouble", A=2, B=k)))
    g.run("Actor:K2_SetActorLocation", target=g.get("FryerAnchor"), bSweep=False, bTeleport=True,
          NewLocation=g.op("VLerp", A=g.get("FryerHome"), B=g.get("FryerOut"), Alpha=eased))
    accessible = oven.both(g, g.get("FryerOpen"), g.op("GreaterEqual_DoubleDouble", A=k, B=0.98))
    g.run("Actor:SetActorEnableCollision", target=g.get("FryerTray"), bNewActorEnableCollision=accessible)
    fish = g.branch(g.get("FishInFryer"))
    g.run(me + ":Ride", Thing=names.hob_get(g, "Fish"), Parent=g.get("FryerAnchor"),
          Location=g.get("FryerFishSeat"), Rotation=g.get("FryerFishRotation"))
    oven.join(g, g.exec, fish)

    active = oven.both(g, g.get("FryerRunning"), g.op("Not_PreBool", A=g.get("FryerOpen")),
                       g.op("Less_DoubleDouble", A=k, B=0.02), g.pure(me + ":Powered", result="Yes"))
    g.run(me + ":FryerFan", Active=active)
    paused = g.branch(active)
    cooking = g.branch(g.get("FishInFryer"))
    elapsed = g.op("FMin", A=p["Delta"], B=g.get("FryerLeft"))
    g.set("FishCook", g.op("FMin", A=g.get("FishBurnt"), B=g.op("Add_DoubleDouble", A=g.get("FishCook"),
                           B=g.op("Multiply_DoubleDouble", A=elapsed, B=g.get("FryerRate")))))
    oven.burn_check(g, me, "FishCook", "FishBurnAt", "FishBurntBefore", True)
    oven.join(g, g.exec, cooking)
    g.run(me + ":TickFries", Elapsed=elapsed)
    g.set("FryerLeft", g.op("FMax", A=0, B=g.op("Subtract_DoubleDouble", A=g.get("FryerLeft"), B=p["Delta"])))
    pending = g.branch(g.op("LessEqual_DoubleDouble", A=g.get("FryerLeft"), B=0))
    g.set("FryerRunning", False)
    g.set("FryerDone", True)
    # #2876: main.js airFryer.onDone: a batch counts with food in it
    g.run(me + ":CountStat", Key="airfried", Amount=g.op("SelectInt", A=1, B=0, bPickA=g.op(
        "BooleanOR", A=oven.either(g, g.get("FishInFryer"), g.get("SausageInFryer"),
                                   g.pure("KismetSystemLibrary:IsValid", Object=g.get("CatchInFryer"))),
        B=g.op("Greater_IntInt", A=g.get("FriesCount"), B=0))))
    g.run(me + ":FryerFan", Active=False)
    g.run(room_audio.PLAY, Sound=g.get("FryerDoneSound"), Location=g.get("FryerHome"))
    g.run(me + ":SaveOven")
    h = g.fork(pending, 800)
    h.run(me + ":CheckpointOven")
    oven.join(g, g.exec, h.exec, paused)
    g.run(me + ":FryerVent", Delta=p["Delta"], Heating=active)
    g.run(me + ":FryerDisplay")


def refresh(bp, me, names, oven):
    g, p = pp.function(bp, "RefreshFryerFish", [("Thing", ACTOR)])
    thing = p["Thing"]
    g.branch(oven.same(g, thing, names.hob_get(g, "Fish")))
    loose = g.branch(g.pure(me + ":Held", result="Yes", Thing=thing))
    g.branch(g.get("FishInFryer"))
    g.set("FishInFryer", False)
    g.run(me + ":SaveOven")

    h = g.fork(loose, 500)
    h.branch(oven.both(h, h.get("FryerOpen"), h.pure("KismetSystemLibrary:IsValid", Object=h.get("FryerAnchor")),
                       h.op("EqualEqual_IntInt", A=h.get("FriesCount"), B=0)))
    h.branch(h.op("Less_DoubleDouble", A=h.op("Vector_Distance", V1=h.pure("Actor:K2_GetActorLocation", target=thing),
                                             V2=seat(h)), B=oven.ON_TRAY))
    h.set("FishInFryer", True)
    h.set("FishInPan", False)
    h.set("FishOnTray", False)
    h.run(me + ":SaveOven")


def use(bp, me, names, oven):
    g, p = pp.function(bp, "UseFryer", [("Hit", ACTOR), ("Held", ACTOR), ("HasHeld", pp.BOOL)],
                       [("Handled", pp.BOOL), *USE_RESULTS])
    hit, held, carrying = p["Hit"], p["Held"], p["HasHeld"]
    no_basket = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("FryerBasket")))
    g.fork(no_basket, 450).ret(Handled=False)
    other_target = g.branch(oven.both(g, oven.same(g, hit, names.hob_get(g, "FishBox")), g.get("FishInFryer"),
                                      oven.either(g, g.op("Not_PreBool", A=g.get("FryerOpen")),
                                                  g.op("Less_DoubleDouble", A=g.get("FryerTravel"), B=0.98))))
    g.ret(Handled=True, Used=True)
    g = g.fork(other_target, 250)

    other = g.branch(oven.same(g, hit, g.get("FryerPanel")))
    closed = g.branch(g.get("FryerOpen"))
    g.run(me + ":Refuse", Text=g.get("FryerOpenText"))
    g.ret(Handled=True, Used=True)
    g = g.fork(closed, 600)
    powered = g.branch(g.pure(me + ":Powered", result="Yes"))
    g.fork(powered, 800).ret(Handled=True, Used=True)
    starting = g.branch(g.get("FryerRunning"))
    g.set("FryerRunning", False)
    g.set("FryerLeft", 0)
    h = g.fork(starting, 1000)
    h.set("FryerRunning", True)
    h.set("FryerLeft", h.get("FryerCycle"))
    oven.join(g, g.exec, h.exec)
    g.set("FryerDone", False)
    g.run(me + ":FryerDisplay")
    g.run(me + ":SaveOven")
    g.ret(Handled=True, Used=True)

    g = g.fork(other, 1250)
    tray = oven.same(g, hit, g.get("FryerTray"))
    basket = g.branch(oven.either(g, oven.same(g, hit, g.get("FryerHandle")), tray))
    g.fork(basket, 3000).ret(Handled=False)
    empty = g.branch(oven.both(g, carrying, tray))
    other_food = g.branch(oven.same(g, held, g.get("FriesBag")))
    g.run(me + ":PourFries")
    g.ret(Handled=True, Used=True)
    g = g.fork(other_food, 1450)
    wrong = g.branch(oven.same(g, held, names.hob_get(g, "Fish")))
    busy = g.branch(g.op("EqualEqual_IntInt", A=g.get("FriesCount"), B=0))
    h = g.fork(busy, 1550)
    h.run(me + ":Refuse", Text=h.get("FriesBusy"))
    h.ret(Handled=True, Used=True)
    g.ret(Handled=True, Place=True, PlaceLocation=seat(g),
          PlaceRotation=g.op("ComposeRotators", A=g.get("FryerFishRotation"),
                             B=g.pure("Actor:K2_GetActorRotation", target=g.get("FryerAnchor"))))
    h = g.fork(wrong, 1550)
    egg = oven.either(h, oven.same(h, held, names.hob_get(h, "RawEgg")), oven.same(h, held, names.hob_get(h, "Egg")))
    fallback = h.op("SelectString", A=h.get("FryerEggText"), B=h.get("FryerOtherText"), bPickA=egg)
    h.run(me + ":Refuse", Text=h.op("SelectString", A=h.get("FryerChickenText"), B=fallback,
                                   bPickA=oven.same(h, held, h.get("Chicken"))))
    h.ret(Handled=True, Used=True)

    g = g.fork(empty, 1800)
    other_use = g.branch(oven.both(g, tray, g.op("Not_PreBool", A=carrying),
                                    g.op("Greater_IntInt", A=g.get("FriesCount"), B=0)))
    serving = g.run(me + ":ServeFries")
    grab = pp.out(serving, "Grab")
    refused = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=grab))
    g.ret(Handled=True, GrabOverride=grab)
    g.fork(refused, 1950).ret(Handled=True, Used=True)
    g = g.fork(other_use, 2100)
    toggle = g.branch(oven.both(g, tray, g.get("FishInFryer"), g.op("Not_PreBool", A=carrying)))
    g.ret(Handled=True, GrabOverride=names.hob_get(g, "FishBox"))
    g = g.fork(toggle, 2100)
    g.set("FryerOpen", g.op("Not_PreBool", A=g.get("FryerOpen")))
    g.set("FryerDone", False)
    g.run(me + ":FryerDisplay")
    g.run(me + ":SaveOven")
    g.ret(Handled=True, Used=True)


def build(bp, me, names, oven):
    fryer_fries.build(bp, me, oven)
    find(bp, me)
    display(bp, me)
    fan(bp)
    fryer_vent.build(bp, oven)
    tick(bp, me, names, oven)
    refresh(bp, me, names, oven)
    use(bp, me, names, oven)


def place(actors, oven, spec, linear, rotator):
    yaw = u.Rotator(yaw=spec["yaw"])
    anchor = actors.spawn_actor_from_class(u.TargetPoint, u.Vector(*spec["home"]), yaw)
    anchor.set_actor_label("Air fryer basket anchor")
    anchor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    spots = {}
    for prop, tag, frame in (("FryerHandle", "handle", anchor), ("FryerTray", "tray", anchor),
                             ("FryerPanel", "panel", oven)):
        row = spec[tag]
        pick = visibility_pick(actors, frame, "Air fryer " + tag, "airfryer:" + tag, row["centre"], row["halfCm"])
        pick.set_actor_rotation(yaw, False)
        spots[prop] = pick
    spots["FryerTray"].set_actor_enable_collision(False)

    position = u.Vector(*spec["panel"]["centre"])
    position.z += 0.3
    # TextRender's plane normal is its X axis, with the top of the text along local Z.
    angle = u.Rotator(pitch=90, yaw=spec["yaw"] - 90)
    screen = actors.spawn_actor_from_class(u.TextRenderActor, position, angle)
    screen.set_actor_label("Air fryer display")
    screen.set_actor_enable_collision(False)
    digits = screen.get_component_by_class(u.TextRenderComponent)
    digits.set_mobility(u.ComponentMobility.MOVABLE)
    digits.set_editor_properties({"world_size": 2.8, "horizontal_alignment": u.HorizTextAligment.EHTA_CENTER,
                                  "vertical_alignment": u.VerticalTextAligment.EVRTA_TEXT_CENTER,
                                  "text_render_color": u.Color(r=255, g=91, b=31, a=255), "text": u.Text("")})
    attach(screen, oven)
    return {
        **fryer_fries.place(actors, anchor, spec["fries"], linear, rotator),
        **fryer_vent.place(actors, oven, spec),
        **spots, "FryerAnchor": anchor, "FryerDigits": digits, "FryerBasketTag": u.Name(spec["basket"]),
        "FryerHome": u.Vector(*spec["home"]), "FryerOut": u.Vector(*spec["out"]),
        "FryerFishSeat": u.Vector(*spec["fish"]["location"]), "FryerFishRotation": u.Rotator(yaw=spec["fish"]["yaw"]),
        "FryerRate": float(spec["fish"]["rate"]), "FryerSlide": float(spec["slideSeconds"]),
        "FryerCycle": float(spec["cycleSeconds"]), "FryerClock": float(spec["clock"]),
        "FryerTemperature": f'{spec["temperature"]}°C  ', "FryerOpenText": spec["texts"]["open"],
        "FryerEndText": spec["texts"]["done"], "FryerEggText": spec["texts"]["egg"],
        "FryerChickenText": spec["texts"]["chicken"], "FryerOtherText": spec["texts"]["other"],
    }
