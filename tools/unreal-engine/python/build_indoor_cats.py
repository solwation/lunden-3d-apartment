"""Put the web's indoor cat behind L1007's doors (#2655, part of #2344).

The web's cat (src/cat.js CatSpawner) turns up behind a door the visitor opens: 30 % on an empty door, 12 % stolen from
another door, and reopening its own door after closing it, half the time it is gone, else it moves. It rests where the
moment says (catrest.js restPlan: a sun patch while the sun shines in, the bed in the evening, a radiator otherwise),
else sits up on furniture or on the floor beyond the door. It sleeps until the visitor comes near (a stretch, then it
sits), washes or looks about in blocks while it sits (catlife.js sitChoice), and walks off when left alone (countIgnored,
leave: away from the visitor, round obstacles; on furniture it turns away where it is).

export-indoor-cats.js runs the production placement on the real world for every door and side and keeps the spots each
choice can give (measurements.json interaction.indoorCats). BP_LundenIndoorCat (a child of BP_LundenInteractionListener,
#2312) makes the web's draws on every door change and plays one of the breed/coat models (import_courtyard_cat.py) with
its Walk, Look, Wash and Sleep clips. Logs LUNDEN_INDOOR_CATS_OK.

#2656: petting, carrying and putting down (src/cat.js pet / pickUp / putDown / releasedBehave, src/miele.js MieleHeld,
src/main.js cat.interact.options and `softOnly`). BPC_LundenHand.TryUse asks UseCat first (cat_hand.py): E on the cat pets
it (PET_TIME, then it walks off); a second E while it is petted, with a free hand, takes it into the arms (Unreal has no
choice menu). Carried, it rides in the camera (MIELE.held, the Look clip as the sitting pose) and every E goes to
PutDownAim: a bed or a sofa (the export's soft places), the floor or the ground outdoors; never a table or a worktop. Put
down it looks at the player for MIELE.linger s, then walks off (outdoors it stays, CAT_OUTDOOR.stay). Something taken
into the hand puts it down at the feet (MieleHeld.putBack). HeldCatState gives the web's `cat` field for the presence
packet (build_network.py) and LookOf the model a remote player's carried cat is shown with (build_network_peers.py).
The controller is versioned (/Game/Lunden/Cats, not Generated) so the hand, the network and the peer may name it; the
level actor and its figures stay generated.

#2937: Miele and kittens (src/cat.js placeBehind, setCat, updatePlay, leave; src/main.js checkMiele). Miele is drawn by her
BREEDS weight among the grown cats, never while she is out (mieleLock: a draw of her gives a huskatt until she has walked
off), and MieleDaily's extra chance clamp((k - grace) / (by - grace), 0, 1) for the day's k-th new cat until she has been
seen that day (within MIELE.see, in view, no wall between); she is always called Miele. A new cat is a kitten of its breed
and coat at KITTEN.chance (decided before the spot: up on furniture at max(CAT_FURNITURE.chance, KITTEN.furniture)), with a
kitten name, its own model (shapeOf(breed, true)), a game on the spot every KITTEN.every s while it sits (one of the
pounce, spin and bat clips for KITTEN.play s) and a KITTEN.run times quicker walk off.

#2928: an outdoor cat becomes this cat (src/outdoorcats.js promote; build_outdoor_cats.py calls Adopt): the cat of its breed
and coat sits where it stood, outdoors, with its name, until OutdoorState finds it left alone far from the visitor and the
outdoor cat takes over again (Release); petting, carrying and putting down are this cat's own.

#2938: fish fingers and meowing (src/cat.js findFish / updateFish, behave, releasedBehave; src/audio.js meow). Sitting on the
floor it goes for the fish finger lying loose on its floor within reach (BP_LundenHob's one finger): a meow, a turn to it,
the walk, and the Eat clip while BP_LundenOven.EatOven takes it a bite at a time, with the hob's chew. It meows in its
voice and pitch (cat_audio.py) when found, on waking, now and then while it sits and just after being put down.

#2938, the rest (src/cat.js pet, updateFish, raiseTail / updateTail / tailIdle, restBehave, groom, sitLook, leave, hurt; src/miele.js
purr): it purrs (cat_audio.py's purr per voice and length) when a pat starts, after the fish finger and, renewed every
MIELE.carryPurr s, in the arms. Waking it plays the Stretch clip; sitting, a 'wrap' block plays Wrap (the tail round the paws)
and a washing block washes the flank (WashFlank) in CAT_LIFE.sit.flank of its 6 s cycles after the first. Now and then
(CAT_TAIL_UP.every s) it raises its tail for CAT_TAIL_UP.seconds: up on its feet (StandTail), first a stretch when it had sat
CAT_LIFE.stretch.after s, turning half to a whole way round on the spot in CAT_TAIL_UP.turn s; it walks off tail up
(WalkTail) at CAT_TAIL_UP.leave. Hurt (src/cat.js hurt: the Nerf dart here, the gun, the lightsaber and the wands in
cat_weapons.py): a dart that flies within
hurt.radiusCm x its size of its middle makes it hiss and run off at CAT_HURT.speed x the leave speed; no pat then, and no
cat turns up behind a door for CAT_HURT.away s. The fade (the figure is hidden at the end), the ears following a sound and the
living tail spring stay as the clips have them (docs/development/unreal.md).

#2956 (cat_care.py): the care clips (export-indoor-cats.js CARE_CLIPS): petted it plays Pet (src/cat.js updatePetting: the eyes
shut, the head up into the hand, rubbing), in the arms Held (heldBehave, blinking), hugged Hug (eyes shut), and put down on the
floor Stand (releasedBehave: up on its feet) until it walks off; asleep its eyes are shut. A click in the arms hugs it (the
squeeze, a purr, hearts), a petted rare cat has stars round it, and carried a ring shows where E puts it down; a table refuses it
with the web's words.
"""

import hashlib
import json
import math
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import cat_audio
import cat_care
import cat_fade  # #3192
import cat_life  # #3192
import cat_keep  # #2344
import cat_lure  # #2344
import cat_toy  # #3183
import cat_weapons  # #2344
import say_hud
from build_stats import count_function, cat_found_function, thing_function, penalize_function, CONTRACT as STATS_CONTRACT, local_stats, found, COMPONENT as STATS_COMPONENT, SAVE as STATS_SAVE  # #3129, #3183
from build_interaction import LISTENER
from import_world import GENERATED_ROOT, read_stamp, sha256_file
from import_courtyard_cat import model_assets

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DEST = "/Game/Lunden/Cats"  # #2656: versioned (the hand, the network and the peer call it); its level actor stays generated
CONTROL = DEST + "/BP_LundenIndoorCat"
OLD_CONTROL = "/Game/Lunden/Generated/IndoorCats/BP_LundenIndoorCat"  # #2655's generated copy, removed once replaced
HAND = "/Game/Lunden/Player/BPC_LundenHand"
HOB = "/Game/Lunden/Kitchen/BP_LundenHob"  # #2938: the fish finger (its Fish, FishBox, FishOut, ChewSound)
OVEN = "/Game/Lunden/Kitchen/BP_LundenOven"  # #2938: its bites (EatOven), on the tray or in the pan
LEVEL = "/Game/Lunden/Generated/Interaction/Level_l1007_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ME = pp.class_path(CONTROL) + ":"
ARRAY = "KismetArrayLibrary:"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
ANIMATION = BP.get_object_reference_type(u.AnimationAsset.static_class())
MESH = BP.get_object_reference_type(u.SkeletalMesh.static_class())
WALK, LOOK, WASH, SLEEP, EAT = range(5)  # clip order (export-indoor-cats.js INDOOR_CLIPS; #2938: Eat)
PLAY_FIRST = 5  # #2937: a kitten's games are clips 5, 6, 7 (export-indoor-cats.js KITTEN_CLIPS); the grown cats repeat Look there
STRETCH, WRAP, FLANK, WALK_TAIL, STAND_TAIL = range(8, 13)  # #2938: LIFE_CLIPS, after the games (KITTEN_CLIPS' order)
PET, HELD, HUG, STAND = range(13, 17)  # #2956: CARE_CLIPS, after the small motions
NERF_TAG = "nerf:2714"  # #2938: build_nerf.py's darts (and the target's parts, which never fly at a cat)
DART_STEP = (2.0, 200.0)  # cm a dart moves in a frame while it flies (30 m/s; a resting or hidden one moves less, a refired one jumps)
PURR_KINDS = ("Pet", "Fish", "Carry")  # cat_audio.PURR_SECONDS, Purrs = kind x 4 + voice
ADOPT_MEOW = (1.0, 2.0)  # s: src/outdoorcats.js promote's nextMeow, 1 + 2 random
SOUND = BP.get_object_reference_type(u.SoundBase.static_class())
AUDIO = BP.get_object_reference_type(u.AudioComponent.static_class())
LEAVE_OFFSETS = [0, 0.5, -0.5, 1.0, -1.0, 1.5, -1.5, 2.2, -2.2]  # src/cat.js leave(): radians off "away"
LEAVE_CLEAR = 16.0  # cm: src/cat.js leave() keeps 0.16 m from a wall
AIM_LIFT, AIM_RADIUS = 18.0, 24.0  # cm: #2656 *guess*: the sitting cat's middle and the view ray's slack (the figure has no collision)
PLACE_SLACK = 5.0  # cm past the view's first hit a put-down spot may lie (hand_place.py REACH_SLACK)
DROP_AHEAD = 45.0  # cm: src/main.js miele.dropSpot, at the feet a little in front
STATS = pp.class_path(STATS_COMPONENT) + ":"  # #3183: BPC_LundenStats (build_stats.py)
PLING = "/Game/Lunden/Generated/Dishwasher/Audio/SW_LundenDishwasherPling"  # #3183: sfx.pling (dishwasher_audio.py, 880 x 0.8 Hz)
PLING_PITCH = 1.2 / 0.8  # #3183: main.js checkMiele sfx.pling(head, 1.2) on the dishwasher's pling(pos, 0.8) wave
POUNCE = 0.5  # #3183: src/config.js KITTEN.pounce, until the export carries kitten.pounce (export-indoor-cats.js)
MIELE_WORDS = ("Du hittade Miele!", "Miele igen!")  # #3183: main.js checkMiele's badge (its emoji: the UI font has none)
DAILY_KEYS = ("mieleDay.day", "mieleDay.cats", "mieleDay.seen")  # #3183: stats.mieleDay { day, cats, seen } in the stats slot
R, I, B, S, V = pp.REAL, pp.INT, pp.BOOL, pp.STRING, pp.VEC
TUNABLES = {
    "Appear": R, "Steal": R, "Vanish": R, "FurnitureChance": R, "RestChance": R, "MinSun": R, "LowSun": R,
    "EveningFrom": R, "EveningTo": R, "WakeCm": R, "StayScale": R, "StretchSeconds": R, "SitBlock": R, "GroomWeight": R,
    "WrapWeight": R, "LookWeight": R, "IgnoredSeconds": R, "LeaveDistCm": R, "LeaveSpeedCm": R, "LeaveFade": R, "Rise": R,
    "Sets": I, "ClipCount": I,
    "PetSeconds": R, "LingerSeconds": R, "OutdoorStay": R, "HeldCm": V, "HeldTilt": R,  # #2656
    "KittenChance": R, "KittenFurniture": R, "PlayMin": R, "PlayMax": R, "PlaySeconds": R, "KittenRun": R, "Lilla": R,  # #2937
    "DailyGrace": R, "DailyBy": R, "MieleSeeCm": R, "MieleIndex": I, "MieleName": S, "HuskattCount": I,
    # #2938: fish fingers and meowing (the export's `fish` and `meow`)
    "FishReachCm": R, "FishNotice": R, "FishSpeedCm": R, "FishStopCm": R, "FishEat": R, "FishLook": R, "FishScanEvery": R,
    "FishFloorCm": R, "ChewEvery": R, "ChewGain": R, "MeowFound0": R, "MeowFoundSpread": R, "MeowWake0": R, "MeowWakeSpread": R,
    "MeowEvery0": R, "MeowEverySpread": R, "MeowFish0": R, "MeowFishSpread": R, "MeowAfter0": R, "MeowAfterSpread": R,
    "MeowSpread": R, "MeowReleased": R, "Pounce": R,  # #3183: KITTEN.pounce
    # #2938: purring, the tail up, the flank, the stretch and the hurt cat (the export's purr, tailUp, flank, stretchAfter, hurt)
    "PurrPet": R, "PurrFish": R, "PurrCarry": R, "TailEveryMin": R, "TailEveryMax": R, "TailSecondsMin": R, "TailSecondsMax": R,
    "TailTurn": R, "TailLeave": R, "FlankShare": R, "StretchAfter": R, "HurtSpeed": R, "HurtAway": R, "HurtRadiusCm": R,
}
DATA = {
    "FigureActors": pp.array(ACTOR), "Figures": pp.array(FIGURE), "AllClips": pp.array(ANIMATION), "Weights": pp.array(R),
    "Names": pp.array(S), "Breeds": pp.array(S), "Labels": pp.array(S), "Rares": pp.array(B), "PhotoDone": B, "ButtDistCm": R, "ButtConeCos": R, "ButtBackCm": R, "ButtUpCm": R, "ButtTailS": R, "ButtCounted": S, "DoorIds": pp.array(S), "DoorCentres": pp.array(V), "DoorNormals": pp.array(V),
    "SpotCm": pp.array(V), "SpotYaw": pp.array(R), "SpotOn": pp.array(I), "SpotSleep": pp.array(I),
    "SetStart": pp.array(I), "SetCount": pp.array(I), "SetSpots": pp.array(I), "LeaveOffsets": pp.array(R),
    "SoftMin": pp.array(V), "SoftMax": pp.array(V), "WebBreed": pp.array(I), "WebCoat": pp.array(I),  # #2656
    "KittenOf": pp.array(I), "FigureKitten": pp.array(B), "KittenNames": pp.array(S),  # #2937
    "Meows": pp.array(SOUND), "FigurePitch": pp.array(R), "FigureVoice": pp.array(I), "FigureSize": pp.array(R),  # #2938
    "Purrs": pp.array(SOUND), "Hiss": SOUND, "Pling": SOUND, "NerfActors": pp.array(ACTOR), "NerfWas": pp.array(V), "NerfSpent": pp.array(B), "DartIndex": I, "DartOff": V,
}
STATE = {
    "Sky": ACTOR, "Visible": B, "Figure": I, "CatName": S, "CatDoor": S, "ClosedSince": B, "Rest": I, "Waking": B,
    "WakeT": R, "On": I, "Ignored": R, "SitT": R, "Block": I, "Clip": I, "Leaving": B, "LeaveT": R, "LeaveYaw": R,
    "LeaveFrom": R, "LeaveD": R, "LeaveGone": R, "LastSet": I, "LastSpot": I, "Base": I, "SetPick": I, "NewFigure": I,
    "Roll": R, "BestD": R, "BestYaw": R, "Away": R, "TryD": R, "Encounters": I, "Wakes": I, "Leaves": I, "Vanished": I,
    # test hooks (#2655): -1 = the web's own draw
    "ForceRoll": R, "ForceSet": I, "ForceSpot": I, "ForceFigure": I,
    # #2656: petting, carrying, putting down
    "PetT": R, "Carried": B, "Released": B, "ReleasedT": R, "Outdoor": B, "Pets": I, "PickUps": I, "PutDowns": I, "Refusals": I,
    "TopAlong": R, "FloorAlong": R, "FloorSpot": V, "Limit": R, "SoftAlong": R, "SoftTry": R, "SoftSpot": V, "PlaceOn": I,
    # #2937: kittens and Miele (ForceKitten / ForceMiele: test hooks, the web's &catkitten-style forceKitten and &miele)
    "KittenNext": B, "IsKitten": B, "IsMiele": B, "MieleLock": B, "MieleSeen": B, "TodayKey": I, "DailyKey": I, "DailyCats": I,
    "DailySeen": B, "Extra": R, "PlayWait": R, "PlayT": R, "Speed": R, "Kittens": I, "Mieles": I, "Plays": I, "MieleSights": I,
    "ForceKitten": B, "ForceMiele": B,
    # #2938: meowing and the fish finger (FishPhase 0 none, 1 notice, 2 walk, 3 eat, 4 look after it)
    "NextMeow": R, "MeowCount": I, "ReleasedMeowed": B, "Hob": ACTOR, "Oven": ACTOR, "FishPhase": I, "FishT": R, "FishScanT": R,
    "FishAt": V, "ChewT": R, "Chews": I, "FishBitesDone": I, "FishEaten": I, "FishSeen": I,
    # #2928: an outdoor cat that became this cat (src/outdoorcats.js promote: k.outdoorCat), and how often
    "OutdoorCat": S, "Adoptions": I,
    # #2938: purring (PurrKind: 0 petted, 1 fish, 2 carried), the tail up (TailStretch: stretching first), the sitting choice
    # (0 wash, 1 wrap, 2 look) and its washing cycle, the walk off tail up, the hurt cat
    "PurrAudio": AUDIO, "PurrT": R, "PurrCount": I, "PurrKind": I, "TailWait": R, "TailUp": B, "TailT": R, "TailStretch": B,
    "TurnFrom": R, "TurnBy": R, "TailRaises": I, "Stretches": I, "SitRoll": R, "Choice": I, "Cycle": I, "Flanks": I, "LeaveTail": B,
    "AwayFor": R, "HurtFlight": B, "Hurts": I, "DartHit": B, "FlankNow": B,
    # #3183: a kitten's pounce after a pat (PounceT < 0: none), Miele found (her badge said again?), MieleDaily kept in the stats
    "PounceT": R, "Pounces": I, "MieleAgain": B, "MieleFinds": I, "DailyLoaded": B, "DailyKept": I,
    # #3192: the fade over the last CAT_LEAVE.fade s of the walk off (cat_fade.py)
    "FadeOn": B, "FadeNow": R, "Fades": I, "FadeMaterial": BP.get_object_reference_type(u.MaterialInterface.static_class()), "FadeKept": pp.array(BP.get_object_reference_type(u.MaterialInterface.static_class())),
}
PARTS = (TUNABLES, DATA, STATE, cat_care.VARIABLES, cat_keep.VARIABLES, cat_weapons.variables(ACTOR), cat_lure.variables(ACTOR, V),
         cat_toy.variables(ACTOR, BP.get_object_reference_type(u.DecalComponent.static_class())), cat_life.variables(ACTOR))
VARIABLES = {name: kind for part in PARTS for name, kind in part.items()}
if len(VARIABLES) != sum(map(len, PARTS)):  # (TailTurn was a number here and a list in cat_life.py)
    raise RuntimeError("two parts of the indoor cat share a variable: " + ", ".join(sorted(n for n in VARIABLES if sum(n in part for part in PARTS) > 1)))
FUNCTIONS = ("PlayClip", "HideCat", "DrawRoll", "ChooseSet", "MaybeNewCat", "PlaceBehind", "StartLeave", "StartLeaveFrom", "LeaveStep", "Step",
             "Pet", "PickUp", "PutDown", "PutBack", "UseCat", "NoteIndoorSpot", "PutDownAim", "HeldCatState", "LookOf", "HandBusy",
             "PlayStep", "SitStep", "CheckMiele", "Adopt", "OutdoorState", "Release",
             "Meow", "MeowWithSpread", "MeowEvery", "ReleasedMeow", "FishLying", "FishTurn", "FishChew", "FishStep",
             "Purr", "StopPurr", "CarryPurr", "TailStep", "GroomStep", "Hurt", "HurtStep", "Scare", "Say", "PenalizeScore", "CountStat", "CountCat", "CountThing", "PhotoOnce", "PhotoDue", "CheckCatButt",
             "LoadDaily", "KeepDaily", "MieleScore", "KittenPounce", "PounceStep", "FadeTo", "ClearFade") + cat_toy.FUNCTIONS + cat_life.FUNCTIONS + cat_care.FUNCTIONS + cat_keep.FUNCTIONS + cat_weapons.FUNCTIONS + cat_lure.FUNCTIONS
EVENT = "OnInteractableChanged"


def op(g, name, **args):
    return g.op(name, **args)


def player_location(g):
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    return g.pure("Actor:K2_GetActorLocation", pawn)


def figure_actor(g):
    return g.item(g.get("FigureActors"), g.get("Figure"))


def play_clip(bp):
    """PlayClip(Index): the clip on the current figure, only when it changes."""
    g, p = pp.function(bp, "PlayClip", [("Index", I)])
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    g.branch(op(g, "NotEqual_IntInt", A=p["Index"], B=g.get("Clip")))
    g.set("Clip", p["Index"])
    clip = g.item(g.get("AllClips"), op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=g.get("Figure"), B=g.get("ClipCount")), B=g.get("Clip")))
    g.run("SkeletalMeshComponent:PlayAnimation", g.item(g.get("Figures"), g.get("Figure")), NewAnimToPlay=clip, bLooping=True)


def hide_cat(bp):
    """HideCat: src/cat.js hide()."""
    g, _ = pp.function(bp, "HideCat")
    for name, value in (("Visible", False), ("CatDoor", ""), ("Leaving", False), ("Rest", 0), ("Waking", False), ("Clip", -1),
                        ("PetT", 0.0), ("Released", False), ("Outdoor", False), ("OutdoorCat", ""), ("FishPhase", 0),
                        ("TailUp", False), ("HurtFlight", False)):
        g.set(name, value)
    g.run(ME + "StopPurr")  # #2938 (main.js: the cat goes and stops purring)
    g.run(ME + "HideRing")  # #2956
    g.run(ME + "ClearFade")  # #3192: its own coat again for the next time
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    g.run("Actor:SetActorHiddenInGame", figure_actor(g), bNewHidden=True)


def draw_roll(bp):
    """DrawRoll: Roll = a uniform draw, or ForceRoll when a test sets it."""
    g, _ = pp.function(bp, "DrawRoll")
    forced = op(g, "GreaterEqual_DoubleDouble", A=g.get("ForceRoll"), B=0.0)
    g.set("Roll", op(g, "SelectFloat", A=g.get("ForceRoll"), B=op(g, "RandomFloat"), bPickA=forced))


def count_at(g, offset):
    return g.item(g.get("SetCount"), op(g, "Add_IntInt", A=g.get("Base"), B=offset))


def choose_set(bp, sky_class):
    """ChooseSet: roomSpot's order. Rest (CAT_REST.chance) where restPlan says (sun ≥ minSun: the month and hour's sun set;
    evening: the bed; else a radiator) when that set has a spot; else furniture (CAT_FURNITURE.chance); else the floor."""
    g, _ = pp.function(bp, "ChooseSet")
    # #2937: a kitten-to-be goes up more often (roomSpot: max(chance.furniture, KITTEN.furniture), 0 stays 0)
    kitten_up = op(g, "SelectFloat", A=op(g, "FMax", A=g.get("FurnitureChance"), B=g.get("KittenFurniture")), B=g.get("FurnitureChance"),
                   bPickA=g.get("KittenNext"))
    up = op(g, "SelectFloat", A=kitten_up, B=0.0, bPickA=op(g, "Greater_DoubleDouble", A=g.get("FurnitureChance"), B=0.0))
    furniture = op(g, "BooleanAND", A=op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=up),
                   B=op(g, "Greater_IntInt", A=count_at(g, 1), B=0))
    g.set("SetPick", op(g, "SelectInt", A=1, B=0, bPickA=furniture))
    rest_roll = op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("RestChance"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    sun_y = pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.get("SunDirection", SKY, sky)), "Z")
    t = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=sun_y, B=g.get("LowSun")),
                                  B=op(g, "Subtract_DoubleDouble", A=0.35, B=g.get("LowSun"))), Min=0.0, Max=1.0)
    smooth = op(g, "Multiply_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=t),
                B=op(g, "Subtract_DoubleDouble", A=3.0, B=op(g, "Multiply_DoubleDouble", A=2.0, B=t)))
    own = g.get("WeatherOvercast", SKY, sky)
    overcast = op(g, "FClamp", Value=op(g, "SelectFloat", A=own, B=op(g, "FMax", A=g.get("Rain", SKY, sky), B=g.get("Snow", SKY, sky)),
                                         bPickA=op(g, "GreaterEqual_DoubleDouble", A=own, B=0.0)), Min=0.0, Max=1.0)
    sun = op(g, "Multiply_DoubleDouble", A=smooth, B=op(g, "Subtract_DoubleDouble", A=1.0, B=overcast))
    hour = op(g, "FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.999)
    evening = op(g, "BooleanOR", A=op(g, "GreaterEqual_DoubleDouble", A=hour, B=g.get("EveningFrom")),
                 B=op(g, "Less_DoubleDouble", A=hour, B=g.get("EveningTo")))
    month = op(g, "Clamp", Value=g.get("Month", SKY, sky), Min=1, Max=12)
    sun_set = op(g, "Add_IntInt", A=4, B=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=op(g, "Subtract_IntInt", A=month, B=1), B=24),
                                            B=op(g, "FFloor", A=hour)))
    rest_set = op(g, "SelectInt", A=sun_set, B=op(g, "SelectInt", A=2, B=3, bPickA=evening),
                  bPickA=op(g, "GreaterEqual_DoubleDouble", A=sun, B=g.get("MinSun")))
    usable = op(g, "BooleanAND", A=rest_roll, B=op(g, "Greater_IntInt", A=count_at(g, rest_set), B=0))
    g.set("SetPick", op(g, "SelectInt", A=rest_set, B=g.get("SetPick"), bPickA=usable))


def maybe_new_cat(bp):
    """MaybeNewCat: a cat turning up from nowhere is a new cat (pickCat's breed weight and coat, a name); one that moved keeps it.
    #2937: Miele (mieleLock, MieleDaily's extra chance for the day's k-th new cat, her own name) and a kitten of the drawn
    breed and coat when KittenNext (never Miele; a kitten name)."""
    g, _ = pp.function(bp, "MaybeNewCat")
    g.branch(op(g, "Not_PreBool", A=g.get("Visible")))
    g.set("OutdoorCat", "")  # (#2928: a new cat is no outdoor cat)
    g.run(ME + "LoadDaily")  # #3183: the day's record from the stats slot, once per game
    # MieleDaily.today(): a new local date starts over
    now = op(g, "Now")
    g.set("TodayKey", op(g, "Add_IntInt", A=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=op(g, "GetYear", A=now), B=10000),
                                                             B=op(g, "Multiply_IntInt", A=op(g, "GetMonth", A=now), B=100)),
                         B=op(g, "GetDay", A=now)))
    fresh = op(g, "NotEqual_IntInt", A=g.get("TodayKey"), B=g.get("DailyKey"))
    g.set("DailyCats", op(g, "SelectInt", A=0, B=g.get("DailyCats"), bPickA=fresh))
    fresh = op(g, "NotEqual_IntInt", A=g.get("TodayKey"), B=g.get("DailyKey"))
    g.set("DailySeen", op(g, "BooleanAND", A=g.get("DailySeen"), B=op(g, "Not_PreBool", A=fresh)))
    g.set("DailyKey", g.get("TodayKey"))
    weights = g.get("Weights")
    total = g.item(weights, op(g, "Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=weights), B=1))
    g.set("Roll", op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=total))
    g.set("NewFigure", 0)
    item, index, done = g.loop(g.get("Weights"))
    g.set("NewFigure", op(g, "SelectInt", A=op(g, "Add_IntInt", A=index, B=1), B=g.get("NewFigure"),
                          bPickA=op(g, "LessEqual_DoubleDouble", A=item, B=g.get("Roll"))))
    end = g.fork(done, 400)
    last = op(end, "Subtract_IntInt", A=end.pure(ARRAY + "Array_Length", TargetArray=end.get("Weights")), B=1)
    end.set("Figure", op(end, "Min", A=end.get("NewFigure"), B=last))
    miele = end.get("MieleIndex")
    # she is only out once until she has walked off: BREEDS[0] (a huskatt, one of its coats) instead
    locked = op(end, "BooleanAND", A=op(end, "EqualEqual_IntInt", A=end.get("Figure"), B=miele), B=end.get("MieleLock"))
    end.set("Figure", op(end, "SelectInt", A=op(end, "RandomIntegerInRange", Min=0, Max=op(end, "Subtract_IntInt", A=end.get("HuskattCount"), B=1)),
                         B=end.get("Figure"), bPickA=locked))
    # not seen today: the k-th new cat is her with clamp((k - grace) / (by - grace), 0, 1) on top of her weight
    k = op(end, "Conv_IntToDouble", InInt=op(end, "Add_IntInt", A=end.get("DailyCats"), B=1))
    ramp = op(end, "FClamp", Value=op(end, "Divide_DoubleDouble", A=op(end, "Subtract_DoubleDouble", A=k, B=end.get("DailyGrace")),
                                       B=op(end, "Subtract_DoubleDouble", A=end.get("DailyBy"), B=end.get("DailyGrace"))), Min=0.0, Max=1.0)
    end.set("Extra", op(end, "SelectFloat", A=0.0, B=ramp, bPickA=end.get("DailySeen")))
    daily = both(end, op(end, "NotEqual_IntInt", A=end.get("Figure"), B=end.get("MieleIndex")), op(end, "Not_PreBool", A=end.get("MieleLock")),
                 op(end, "Greater_DoubleDouble", A=end.get("Extra"), B=0.0), op(end, "Less_DoubleDouble", A=op(end, "RandomFloat"), B=end.get("Extra")))
    end.set("Figure", op(end, "SelectInt", A=end.get("MieleIndex"), B=end.get("Figure"), bPickA=daily))
    end.set("Figure", op(end, "SelectInt", A=end.get("MieleIndex"), B=end.get("Figure"), bPickA=end.get("ForceMiele")))
    forced = op(end, "GreaterEqual_IntInt", A=end.get("ForceFigure"), B=0)
    end.set("Figure", op(end, "SelectInt", A=op(end, "Min", A=end.get("ForceFigure"), B=last), B=end.get("Figure"), bPickA=forced))
    # Miele is always grown; a kitten of the others when KittenNext
    kid = end.item(end.get("KittenOf"), end.get("Figure"))
    end.set("Figure", op(end, "SelectInt", A=kid, B=end.get("Figure"),
                         bPickA=both(end, end.get("KittenNext"), op(end, "GreaterEqual_IntInt", A=kid, B=0))))
    end.set("ForceMiele", False)
    end.set("ForceKitten", False)
    end.set("IsKitten", end.item(end.get("FigureKitten"), end.get("Figure")))
    end.set("IsMiele", op(end, "EqualEqual_IntInt", A=end.get("Figure"), B=end.get("MieleIndex")))
    names, kitten_names = end.get("Names"), end.get("KittenNames")

    def any_of(array):
        return end.item(array, op(end, "RandomIntegerInRange", Min=0, Max=op(end, "Subtract_IntInt", A=end.pure(ARRAY + "Array_Length", TargetArray=array), B=1)))
    lilla = end.pure("KismetStringLibrary:Concat_StrStr", A="Lilla ", B=any_of(names))
    kitten_name = op(end, "SelectString", A=lilla, B=any_of(kitten_names), bPickA=op(end, "Less_DoubleDouble", A=op(end, "RandomFloat"), B=end.get("Lilla")))
    end.set("CatName", op(end, "SelectString", A=end.get("MieleName"),
                          B=op(end, "SelectString", A=kitten_name, B=any_of(names), bPickA=end.get("IsKitten")), bPickA=end.get("IsMiele")))
    # her lock and sighting; the day's count of other cats while she is not seen
    end.set("MieleLock", op(end, "BooleanOR", A=end.get("MieleLock"), B=end.get("IsMiele")))
    end.set("MieleSeen", op(end, "BooleanAND", A=end.get("MieleSeen"), B=op(end, "Not_PreBool", A=end.get("IsMiele"))))
    counted = both(end, op(end, "Not_PreBool", A=end.get("IsMiele")), op(end, "Not_PreBool", A=end.get("DailySeen")))
    end.set("DailyCats", op(end, "Add_IntInt", A=end.get("DailyCats"), B=op(end, "SelectInt", A=1, B=0, bPickA=counted)))
    # #2876: a new physical cat may be photographed once; main.js cat.onFound (not Miele: CheckMiele counts her)
    end.set("PhotoDone", False)
    end.branch(op(end, "Not_PreBool", A=end.get("IsMiele")))
    end.run(ME + "CountCat", Breed=end.item(end.get("Breeds"), end.get("Figure")), Label=end.item(end.get("Labels"), end.get("Figure")),
            Rare=end.item(end.get("Rares"), end.get("Figure")), Kitten=end.get("IsKitten"))
    end.set("Kittens", op(end, "Add_IntInt", A=end.get("Kittens"), B=op(end, "SelectInt", A=1, B=0, bPickA=end.get("IsKitten"))))
    end.set("Mieles", op(end, "Add_IntInt", A=end.get("Mieles"), B=op(end, "SelectInt", A=1, B=0, bPickA=end.get("IsMiele"))))
    end.set("PlayWait", end.get("PlayMin"))  # (setCat: KITTEN.every[0] before the first game)
    end.run(ME + "KeepDaily")  # #3183: MieleDaily.counted's keep
    end.set("Encounters", op(end, "Add_IntInt", A=end.get("Encounters"), B=1))


def place_behind(bp):
    """PlaceBehind(Door): the side the visitor opened it from, the set, a spot of it; src/cat.js placeBehind."""
    g, p = pp.function(bp, "PlaceBehind", [("Door", I)])
    # #2937: a new cat is a kitten now and then, decided first (kittens go up on the furniture more often); one that moves keeps it
    roll = both(g, op(g, "Not_PreBool", A=g.get("Visible")),
                op(g, "BooleanOR", A=g.get("ForceKitten"), B=op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("KittenChance"))))
    g.set("KittenNext", op(g, "BooleanOR", A=both(g, g.get("Visible"), g.get("IsKitten")), B=roll))
    rel = op(g, "Subtract_VectorVector", A=player_location(g), B=g.item(g.get("DoorCentres"), p["Door"]))
    side = op(g, "SelectInt", A=0, B=1, bPickA=op(g, "GreaterEqual_DoubleDouble",
                                                  A=op(g, "Dot_VectorVector", A=rel, B=g.item(g.get("DoorNormals"), p["Door"])), B=0.0))
    g.set("Base", op(g, "Multiply_IntInt", A=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=p["Door"], B=2), B=side), B=g.get("Sets")))
    g.run(ME + "ChooseSet")
    forced_set = op(g, "GreaterEqual_IntInt", A=g.get("ForceSet"), B=0)
    g.set("SetPick", op(g, "SelectInt", A=g.get("ForceSet"), B=g.get("SetPick"), bPickA=forced_set))
    count = count_at(g, g.get("SetPick"))
    g.branch(op(g, "Greater_IntInt", A=count, B=0))
    count = count_at(g, g.get("SetPick"))
    last = op(g, "Subtract_IntInt", A=count, B=1)
    forced = op(g, "GreaterEqual_IntInt", A=g.get("ForceSpot"), B=0)
    k = op(g, "SelectInt", A=op(g, "Min", A=g.get("ForceSpot"), B=last), B=op(g, "RandomIntegerInRange", Min=0, Max=last), bPickA=forced)
    first = g.item(g.get("SetStart"), op(g, "Add_IntInt", A=g.get("Base"), B=g.get("SetPick")))
    g.set("LastSpot", g.item(g.get("SetSpots"), op(g, "Add_IntInt", A=first, B=k)))
    # #3485: a place on a piece in Förrådet (furniture_store.py parks it under the ground): no cat behind this door now
    g.branch(op(g, "Greater_DoubleDouble", A=pp.out(g.node_of("KismetMathLibrary:BreakVector", InVec=g.item(g.get("SpotCm"), g.get("LastSpot"))), "Z"),
                B=-50000.0))
    g.set("LastSet", g.get("SetPick"))
    g.run(ME + "MaybeNewCat")
    spot = g.get("LastSpot")
    turn = op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.item(g.get("SpotYaw"), spot))
    g.run("Actor:K2_SetActorLocationAndRotation", figure_actor(g), NewLocation=g.item(g.get("SpotCm"), g.get("LastSpot")),
          NewRotation=turn, bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", figure_actor(g), bNewHidden=False)
    g.set("Rest", g.item(g.get("SpotSleep"), g.get("LastSpot")))
    g.set("On", g.item(g.get("SpotOn"), g.get("LastSpot")))
    g.set("Visible", True)
    g.set("Outdoor", False)  # (#2928: an outdoor cat that became this one is indoors now)
    g.set("CatDoor", g.item(g.get("DoorIds"), p["Door"]))
    for name, value in (("ClosedSince", False), ("Ignored", 0.0), ("Block", -1), ("Waking", False), ("Leaving", False), ("Clip", -1),
                        ("PlayT", 0.0), ("TailUp", False), ("HurtFlight", False)):
        g.set(name, value)
    g.set("TailWait", op(g, "RandomFloatInRange", Min=g.get("TailEveryMin"), Max=g.get("TailEveryMax")))  # #2938: nextTailWait
    g.set("SitT", op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=4.0))
    g.set("FishPhase", 0)
    g.set("NextMeow", op(g, "Add_DoubleDouble", A=g.get("MeowFound0"),
                         B=op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("MeowFoundSpread"))))  # #2938: meows when found
    g.run(ME + "PlayClip", Index=op(g, "SelectInt", A=SLEEP, B=WASH, bPickA=op(g, "Greater_IntInt", A=g.get("Rest"), B=0)))


def on_changed(bp):
    """OnInteractableChanged: src/cat.js onOpen (appear / steal / vanish / move) and onClose."""
    names = {str(n) for n in BP.list_graph_names(bp)}
    graph = pp.GRAPH.get_graph_editor_by_name(bp, EVENT) if EVENT in names else pp.GRAPH.get_graph_editor(BP.add_function_override(bp, EVENT))
    entry = next(n for n in graph.list_all_nodes() if n.get_class().get_name() == "K2Node_FunctionEntry")
    graph.remove_nodes([n for n in graph.list_all_nodes() if n != entry])
    g = pp.Graph(graph, pp.out(entry, "then"), bp)
    # #3409: no new cat behind a door while furniture is hidden. A released
    # cat still needs Step to finish walking off, so keep its controller ticking.
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pc))
    g.branch(op(g, "Not_PreBool", A=g.pure("Actor:ActorHasTag", pc, Tag="lunden:furniture-off")))
    g.run(ME + "HearDoor", Id=pp.out(entry, "Id"), IsOpen=pp.out(entry, "IsOpen"))  # #3192: src/cat.js onOpen, the ears to the door
    door = g.pure(ARRAY + "Array_Find", TargetArray=g.get("DoorIds"), ItemToFind=pp.out(entry, "Id"))
    g.branch(op(g, "BooleanAND", A=op(g, "GreaterEqual_IntInt", A=door, B=0), B=op(g, "Not_PreBool", A=g.get("Carried"))))  # (#2656: not from the arms)
    g.branch(op(g, "BooleanOR", A=g.get("Visible"), B=op(g, "LessEqual_DoubleDouble", A=g.get("AwayFor"), B=0.0)))  # #2938: hurt, it keeps away
    ours = op(g, "BooleanAND", A=g.get("Visible"), B=g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("CatDoor"), B=pp.out(entry, "Id")))
    closed = g.branch(pp.out(entry, "IsOpen"))
    shut = g.fork(closed, 300)
    shut.branch(op(shut, "BooleanAND", A=shut.get("Visible"),
                   B=shut.pure("KismetStringLibrary:EqualEqual_StrStr", A=shut.get("CatDoor"), B=pp.out(entry, "Id"))))
    shut.set("ClosedSince", True)
    g.run(ME + "DrawRoll")
    door_now = g.pure(ARRAY + "Array_Find", TargetArray=g.get("DoorIds"), ItemToFind=pp.out(entry, "Id"))
    other = g.branch(ours)
    g.branch(g.get("ClosedSince"))
    move = g.branch(op(g, "Less_DoubleDouble", A=g.get("Roll"), B=g.get("Vanish")))
    g.set("Vanished", op(g, "Add_IntInt", A=g.get("Vanished"), B=1))
    g.run(ME + "HideCat")
    m = g.fork(move, 600)
    m.run(ME + "PlaceBehind", Door=door_now)
    o = g.fork(other, 900)
    chance = op(o, "SelectFloat", A=o.get("Steal"), B=o.get("Appear"), bPickA=o.get("Visible"))
    o.branch(op(o, "Less_DoubleDouble", A=o.get("Roll"), B=chance))
    o.run(ME + "PlaceBehind", Door=o.pure(ARRAY + "Array_Find", TargetArray=o.get("DoorIds"), ItemToFind=pp.out(entry, "Id")))


def heading_vector(g, degrees):
    return op(g, "MakeVector", X=op(g, "DegCos", A=degrees), Y=op(g, "DegSin", A=degrees), Z=0.0)


def start_leave(bp):
    """StartLeave: leave away from the visitor."""
    g, _ = pp.function(bp, "StartLeave")
    g.run(ME + "StartLeaveFrom", From=player_location(g))


def start_leave_from(bp):
    """StartLeaveFrom: pick the clearest direction away from From, or turn in place on furniture (src/cat.js leave)."""
    g, p = pp.function(bp, "StartLeaveFrom", [("From", V)])
    rel = op(g, "Subtract_VectorVector", A=figure_location(g), B=p["From"])
    parts = g.node_of("KismetMathLibrary:BreakVector", InVec=rel)
    g.set("Away", op(g, "DegAtan2", Y=pp.out(parts, "Y"), X=pp.out(parts, "X")))
    turn = g.pure("Actor:K2_GetActorRotation", figure_actor(g))
    g.set("LeaveFrom", pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=turn), "Yaw"))
    for name, value in (("Leaving", True), ("LeaveT", 0.0), ("LeaveGone", 0.0), ("Rest", 0), ("Waking", False), ("Ignored", 0.0),
                        ("BestD", -1000.0), ("FishPhase", 0)):
        g.set(name, value)
    g.set("BestYaw", g.get("Away"))
    g.set("PlayT", 0.0)
    g.set("TailUp", False)
    g.set("LeaveTail", op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("TailLeave")))  # #2938: off it goes, tail up
    g.set("Speed", op(g, "Multiply_DoubleDouble", A=g.get("LeaveSpeedCm"),
                      B=op(g, "SelectFloat", A=g.get("KittenRun"), B=1.0, bPickA=g.get("IsKitten"))))  # #2937: a kitten scampers
    g.set("Leaves", op(g, "Add_IntInt", A=g.get("Leaves"), B=1))
    floor = g.branch(op(g, "Greater_IntInt", A=g.get("On"), B=0))
    g.set("LeaveD", 0.0)
    g.set("LeaveYaw", g.get("Away"))
    g.run(ME + "PlayClip", Index=LOOK)
    f = g.fork(floor, 400)
    offset, _, done = f.loop(f.get("LeaveOffsets"))
    yaw = op(f, "Add_DoubleDouble", A=f.get("Away"), B=op(f, "Multiply_DoubleDouble", A=offset, B=57.29577951308232))
    start = op(f, "Add_VectorVector", A=f.pure("Actor:K2_GetActorLocation", figure_actor(f)), B=op(f, "MakeVector", X=0.0, Y=0.0, Z=15.0))
    end = op(f, "Add_VectorVector", A=start, B=op(f, "Multiply_VectorFloat", A=heading_vector(f, yaw), B=f.get("LeaveDistCm")))
    ignored = f.named("Utilities|Array|MakeArray")
    trace = f.run("KismetSystemLibrary:LineTraceSingle", Start=start, End=end, TraceChannel="TraceTypeQuery1",
                  bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(f.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    hit = f.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    free = op(f, "SelectFloat", A=op(f, "FMax", A=op(f, "Subtract_DoubleDouble", A=pp.out(hit, "Distance"), B=LEAVE_CLEAR), B=0.0),
              B=f.get("LeaveDistCm"), bPickA=pp.out(trace, "ReturnValue"))
    f.set("TryD", free)
    better = op(f, "Greater_DoubleDouble", A=f.get("TryD"), B=op(f, "Add_DoubleDouble", A=f.get("BestD"), B=30.0))
    f.set("BestYaw", op(f, "SelectFloat", A=yaw, B=f.get("BestYaw"), bPickA=better))
    f.set("BestD", op(f, "SelectFloat", A=f.get("TryD"), B=f.get("BestD"), bPickA=better))
    e = f.fork(done, 700)
    e.set("LeaveD", e.get("BestD"))
    e.set("LeaveYaw", e.get("BestYaw"))
    e.run(ME + "PlayClip", Index=op(e, "SelectInt", A=WALK_TAIL, B=WALK, bPickA=e.get("LeaveTail")))


def leave_step(bp):
    """LeaveStep(Dt): src/cat.js updateLeaving: turn in 0.5 s, walk LeaveD at CAT_LEAVE.speed, gone after the fade."""
    g, p = pp.function(bp, "LeaveStep", [("Dt", R)])
    pouncing = g.node_of(ME + "PounceStep", Dt=p["Dt"])  # #3183: a kitten's pounce before it runs
    g.branch(op(g, "Not_PreBool", A=pp.out(pouncing, "Pouncing")))
    g.set("LeaveT", op(g, "Add_DoubleDouble", A=g.get("LeaveT"), B=p["Dt"]))
    t = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=g.get("LeaveT"), B=0.5), Min=0.0, Max=1.0)
    ease = op(g, "Multiply_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=t),
              B=op(g, "Subtract_DoubleDouble", A=3.0, B=op(g, "Multiply_DoubleDouble", A=2.0, B=t)))
    target = op(g, "Subtract_DoubleDouble", A=g.get("LeaveYaw"), B=90.0)
    delta = op(g, "NormalizeAxis", Angle=op(g, "Subtract_DoubleDouble", A=target, B=g.get("LeaveFrom")))
    yaw = op(g, "Add_DoubleDouble", A=g.get("LeaveFrom"), B=op(g, "Multiply_DoubleDouble", A=delta, B=ease))
    left = op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("LeaveD"), B=g.get("LeaveGone")), B=0.0)
    go = op(g, "SelectFloat", A=op(g, "FMin", A=op(g, "Multiply_DoubleDouble", A=g.get("Speed"), B=p["Dt"]), B=left), B=0.0,
            bPickA=op(g, "GreaterEqual_DoubleDouble", A=t, B=1.0))
    g.set("TryD", go)
    g.set("LeaveGone", op(g, "Add_DoubleDouble", A=g.get("LeaveGone"), B=g.get("TryD")))
    where = op(g, "Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", figure_actor(g)),
               B=op(g, "Multiply_VectorFloat", A=heading_vector(g, g.get("LeaveYaw")), B=g.get("TryD")))
    g.run("Actor:K2_SetActorLocationAndRotation", figure_actor(g), NewLocation=where,
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    walk = op(g, "Add_DoubleDouble", A=op(g, "Divide_DoubleDouble", A=g.get("LeaveD"), B=g.get("Speed")),
              B=op(g, "Add_DoubleDouble", A=0.5, B=g.get("Rise")))
    gone = op(g, "Add_DoubleDouble", A=op(g, "FMax", A=0.5, B=op(g, "Subtract_DoubleDouble", A=walk, B=g.get("LeaveFade"))), B=g.get("LeaveFade"))
    # #3192: src/cat.js updateLeaving's setOpacity: faded out over the last CAT_LEAVE.fade s
    g.run(ME + "FadeTo", Value=op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=gone, B=g.get("LeaveT")),
                                                     B=g.get("LeaveFade")), Min=0.0, Max=1.0))
    g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("LeaveT"), B=gone))
    g.set("MieleLock", op(g, "BooleanAND", A=g.get("MieleLock"), B=op(g, "Not_PreBool", A=g.get("IsMiele"))))  # she walked off: she may come again
    g.run(ME + "HideCat")


def kitten_pounce(bp):
    """#3183: src/cat.js updatePetting / updateLeaving: a kitten whose pat ran out pounces (L.pounce, KITTEN.pounce of the
    times) at the visitor before it turns and runs: facing them, the pounce game (clip PLAY_FIRST) for KITTEN.play s.
    KittenPounce starts it after StartLeave; PounceStep(Dt) -> Pouncing holds the walk off while it lasts."""
    g, _ = pp.function(bp, "KittenPounce")
    g.set("PounceT", -1.0)
    g.branch(both(g, g.get("IsKitten"), g.get("Leaving"), op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("Pounce"))))
    g.set("PounceT", 0.0)
    g.set("Pounces", op(g, "Add_IntInt", A=g.get("Pounces"), B=1))
    g.run("Actor:K2_SetActorRotation", figure_actor(g), NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0,
          Yaw=face_yaw(g, figure_location(g), player_location(g))), bTeleportPhysics=True)
    g.run(ME + "PlayClip", Index=PLAY_FIRST)

    g, p = pp.function(bp, "PounceStep", [("Dt", R)], [("Pouncing", B)])
    idle = g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("PounceT"), B=0.0))
    g.set("PounceT", op(g, "Add_DoubleDouble", A=g.get("PounceT"), B=p["Dt"]))
    still = g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("PounceT"), B=g.get("PlaySeconds")))
    g.set("PounceT", -1.0)
    # then it turns from where it faces now (L.from) and runs: StartLeave's clip again
    turn = g.pure("Actor:K2_GetActorRotation", figure_actor(g))
    g.set("LeaveFrom", pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=turn), "Yaw"))
    g.set("LeaveT", 0.0)
    g.run(ME + "PlayClip", Index=op(g, "SelectInt", A=LOOK, B=op(g, "SelectInt", A=WALK_TAIL, B=WALK, bPickA=g.get("LeaveTail")),
                                    bPickA=op(g, "Greater_IntInt", A=g.get("On"), B=0)))
    g.ret(Pouncing=False)
    g.fork(still, 600).ret(Pouncing=True)
    g.fork(idle, 800).ret(Pouncing=False)


# --- #2656: petting, carrying and putting down ---------------------------------------------------------------------------

def figure_location(g):
    return g.pure("Actor:K2_GetActorLocation", figure_actor(g))


def split(g, vector):
    node = g.node_of("KismetMathLibrary:BreakVector", InVec=vector)
    return [pp.out(node, k) for k in "XYZ"]


def both(g, *conditions):
    first = conditions[0]
    for other in conditions[1:]:
        first = op(g, "BooleanAND", A=first, B=other)
    return first


def inside(g, value, low, high):
    return op(g, "InRange_FloatFloat", Value=value, Min=low, Max=high, InclusiveMin=True, InclusiveMax=True)


def face_yaw(g, at, towards):
    """The figure's yaw facing `towards` from `at` (the figure's heading is its yaw + 90, see StartLeave)."""
    rel = split(g, op(g, "Subtract_VectorVector", A=towards, B=at))
    return op(g, "Subtract_DoubleDouble", A=op(g, "DegAtan2", Y=rel[1], X=rel[0]), B=90.0)


def photo(bp):
    """#2876: PhotoOnce: src/cat.js photoOnce, one `catPhotos` per physical cat (pet and hug share it); PhotoDue: 0.7 s
    into a pat (updatePetting's petPhase)."""
    g, _ = pp.function(bp, "PhotoOnce")
    g.branch(op(g, "Not_PreBool", A=g.get("PhotoDone")))
    g.set("PhotoDone", True)
    g.run(ME + "CountStat", Key="catPhotos", Amount=1)
    g, _ = pp.function(bp, "PhotoDue")
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=op(g, "Subtract_DoubleDouble", A=g.get("PetSeconds"), B=0.7)))
    g.run(ME + "PhotoOnce")


def pet(bp):
    """Pet: src/cat.js pet(): a cat on its way stays; PET_TIME of purring (#2956: the Pet clip), then it leaves."""
    g, _ = pp.function(bp, "Pet")
    g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried"))))
    g.set("FishPhase", 0)  # (petting beats a fish finger)
    g.set("TailUp", False)  # #2938: it sits for the pat
    g.set("TailWait", op(g, "RandomFloatInRange", Min=g.get("TailEveryMin"), Max=g.get("TailEveryMax")))
    g.branch(op(g, "Not_PreBool", A=both(g, g.get("Leaving"), g.get("HurtFlight"))))  # running from being hurt: no pat
    g.run(ME + "Purr", Kind=op(g, "SelectInt", A=0, B=-1, bPickA=op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0)))  # #2938: a new pat purrs
    # #2876: src/cat.js onPet: a new pat counts, a renewed one does not
    g.run(ME + "CountStat", Key="petted", Amount=op(g, "SelectInt", A=1, B=0, bPickA=op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0)))
    # #2876: main.js cat.onPet, a kitten's new pat also counts in kittenPets
    g.run(ME + "CountStat", Key="kittenPets", Amount=op(g, "SelectInt", A=1, B=0, bPickA=both(
        g, g.get("IsKitten"), op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0))))
    for name, value in (("Leaving", False), ("Released", False), ("Rest", 0), ("Waking", False), ("Ignored", 0.0), ("PlayT", 0.0),
                        ("FishPhase", 0)):
        g.set(name, value)
    g.set("PetT", g.get("PetSeconds"))
    g.set("NextMeow", op(g, "FMax", A=g.get("NextMeow"), B=op(g, "Add_DoubleDouble", A=g.get("PetSeconds"), B=2.0)))  # #2938
    g.set("Pets", op(g, "Add_IntInt", A=g.get("Pets"), B=1))
    g.set("Clip", -1)
    g.run(ME + "PlayClip", Index=PET)  # #2956: eyes shut, the head up into the hand (was the Look clip)


def pick_up(bp):
    """PickUp: src/cat.js pickUp() with src/miele.js MieleHeld: into the arms, a child of the camera at MIELE.held, sitting
    (the Look clip), facing the player and tipped up by MIELE.held.tilt; nothing else going on."""
    g, _ = pp.function(bp, "PickUp")
    g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0)))
    for name, value in (("Carried", True), ("PetT", 0.0), ("Leaving", False), ("Released", False), ("Rest", 0), ("Waking", False),
                        ("Ignored", 0.0), ("CatDoor", ""), ("Outdoor", False), ("On", 0), ("FishPhase", 0)):
        g.set(name, value)
    g.set("PickUps", op(g, "Add_IntInt", A=g.get("PickUps"), B=1))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.run("Actor:K2_AttachToActor", figure_actor(g), ParentActor=camera, LocationRule="SnapToTarget", RotationRule="SnapToTarget",
          ScaleRule="KeepWorld", bWeldSimulatedBodies=False)
    g.run("Actor:K2_SetActorRelativeLocation", figure_actor(g), NewRelativeLocation=g.get("HeldCm"), bSweep=False, bTeleport=True)
    g.run("Actor:K2_SetActorRelativeRotation", figure_actor(g), NewRelativeRotation=op(g, "MakeRotator", Roll=g.get("HeldTilt"), Pitch=0.0, Yaw=90.0),
          bSweep=False, bTeleport=True)
    g.set("Clip", -1)
    g.run(ME + "PlayClip", Index=HELD)  # #2956: heldBehave (was the Look clip)
    g.set("HugT", 1.0)
    g.set("TailUp", False)
    g.run(ME + "Purr", Kind=2)  # #2938: src/miele.js onTake: a purr, renewed every MIELE.carryPurr s (CarryPurr)
    g.set("PurrT", g.get("PurrCarry"))


def put_down(bp):
    """PutDown(Location, OnSoft, Outside): src/cat.js putDown(): at the spot facing the player; on a bed or a sofa, or outdoors,
    it sits (`on`); releasedBehave then looks at the player for MIELE.linger s."""
    g, p = pp.function(bp, "PutDown", [("Location", V), ("OnSoft", B), ("Outside", B)])
    g.branch(g.get("Carried"))
    g.run(ME + "StopPurr")  # #2938: src/miele.js letGo
    g.run("Actor:K2_DetachFromActor", figure_actor(g), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld")
    yaw = face_yaw(g, p["Location"], g.pure("PlayerCameraManager:GetCameraLocation", target=g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)))
    g.run("Actor:K2_SetActorLocationAndRotation", figure_actor(g), NewLocation=p["Location"],
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    for name, value in (("Carried", False), ("Released", True), ("ReleasedT", 0.0), ("Ignored", 0.0), ("Leaving", False),
                        ("ReleasedMeowed", False)):
        g.set(name, value)
    g.set("Outdoor", p["Outside"])
    g.set("On", op(g, "SelectInt", A=1, B=0, bPickA=op(g, "BooleanOR", A=p["OnSoft"], B=p["Outside"])))
    g.set("PutDowns", op(g, "Add_IntInt", A=g.get("PutDowns"), B=1))
    g.run("Actor:SetActorScale3D", figure_actor(g), NewScale3D=op(g, "MakeVector", X=1.0, Y=1.0, Z=1.0))  # #2956 (a hug's squeeze)
    g.set("HugT", 1.0)
    g.run(ME + "HideRing")
    g.set("Clip", -1)
    # #2956: releasedBehave's wantStand: up on its feet on the floor, sitting on a bed, a sofa or outdoors (`on`)
    g.run(ME + "PlayClip", Index=op(g, "SelectInt", A=LOOK, B=STAND, bPickA=op(g, "BooleanOR", A=p["OnSoft"], B=p["Outside"])))


def put_back(bp):
    """PutBack: src/miele.js putBack() / dropSpot: the hand is needed, so down at the feet, a little in front."""
    g, _ = pp.function(bp, "PutBack")
    g.branch(g.get("Carried"))
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=pawn))
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    capsule = g.get("CapsuleComponent", "/Script/Engine.Character", target=pawn)
    half = g.pure("CapsuleComponent:GetScaledCapsuleHalfHeight", target=capsule)
    ahead = g.op("Normal", A=g.op("Multiply_VectorVector", A=g.pure("Actor:GetActorForwardVector", target=pawn), B=g.op("MakeVector", X=1.0, Y=1.0, Z=0.0)))
    feet = op(g, "Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=pawn), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=half))
    g.run(ME + "PutDown", Location=op(g, "Add_VectorVector", A=feet, B=op(g, "Multiply_VectorFloat", A=ahead, B=g.pure("KismetSystemLibrary:MakeLiteralDouble", Value=DROP_AHEAD))),
          OnSoft=False, Outside=False)


def hand_busy(bp, hand_class):
    """HandBusy -> Busy: the player's BPC_LundenHand holds something (its Held index), so the cat cannot be taken."""
    g, _ = pp.function(bp, "HandBusy", outputs=[("Busy", B)], pure=True)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=hand_class.get_path_name())
    absent = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    hand = g.cast(found, ["CastToActorComponent"], u.ActorComponent.static_class(), hand_class)
    g.ret(Busy=op(g, "BooleanOR", A=op(g, "GreaterEqual_IntInt", A=g.get("Held", pp.class_path(HAND), hand), B=0),
                  B=g.get("SheetHeld", pp.class_path(HAND), hand)))  # #2340: or the drawing
    g.fork(absent, 400).ret(Busy=False)


def use_cat(bp):
    """UseCat(HasHeld, Eye, Ahead, HitDistance, Reach) -> Used: BPC_LundenHand.TryUse's first question (cat_hand.py). The view
    ray passes the cat within reach and before what it hits: E pets it (src/main.js cat.interact.options' first choice); a
    second E while it purrs, with a free hand, takes it up (the "ta upp" choice; #2656 decision: Unreal has no choice menu)."""
    g, p = pp.function(bp, "UseCat", [("HasHeld", B), ("Eye", V), ("Ahead", V), ("HitDistance", R), ("Reach", R)], [("Used", B)])
    shown = g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0)))
    middle = op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=AIM_LIFT))
    along = op(g, "Dot_VectorVector", A=op(g, "Subtract_VectorVector", A=middle, B=p["Eye"]), B=p["Ahead"])
    nearest = op(g, "Add_VectorVector", A=p["Eye"], B=op(g, "Multiply_VectorFloat", A=p["Ahead"], B=along))
    miss = op(g, "Vector_Distance", V1=middle, V2=nearest)
    limit = op(g, "FMin", A=p["Reach"], B=op(g, "Add_DoubleDouble", A=p["HitDistance"], B=AIM_RADIUS))
    aimed = g.branch(both(g, inside(g, along, 0.0, limit), op(g, "LessEqual_DoubleDouble", A=miss, B=AIM_RADIUS)))
    petting = g.branch(both(g, op(g, "Greater_DoubleDouble", A=g.get("PetT"), B=0.0), op(g, "Not_PreBool", A=p["HasHeld"])))
    g.run(ME + "PickUp")
    g.ret(Used=True)
    pet_ = g.fork(petting, 500)
    pet_.run(ME + "Pet")
    pet_.ret(Used=True)
    for pin, y in ((shown, 700), (aimed, 800)):
        g.fork(pin, y).ret(Used=False)


def note_indoor_spot(bp):
    """NoteIndoorSpot(Top, Distance, Spot, Limit): the hand's FindSpot answer (a hard top, else the floor indoors) before
    OutdoorSpot overwrites it."""
    g, p = pp.function(bp, "NoteIndoorSpot", [("Top", I), ("Distance", R), ("Spot", V), ("Limit", R)])
    found = both(g, op(g, "GreaterEqual_DoubleDouble", A=p["Distance"], B=0.0), op(g, "LessEqual_DoubleDouble", A=p["Distance"], B=p["Limit"]))
    top = op(g, "GreaterEqual_IntInt", A=p["Top"], B=0)
    g.set("TopAlong", op(g, "SelectFloat", A=p["Distance"], B=-1.0, bPickA=both(g, found, top)))
    g.set("FloorAlong", op(g, "SelectFloat", A=p["Distance"], B=-1.0, bPickA=both(g, found, op(g, "Not_PreBool", A=top))))
    g.set("FloorSpot", p["Spot"])
    g.set("Limit", p["Limit"])


def held_cat_state(bp):
    """HeldCatState -> State: src/ghostcat.js heldCatState for the presence packet: "breed,coat,kitten" (the web's BREEDS and
    coats indices, 1 for a kitten, #2937) while the cat is in the arms, else empty."""
    g, _ = pp.function(bp, "HeldCatState", outputs=[("State", S)], pure=True)
    figure = g.get("Figure")
    carried = both(g, g.get("Carried"), op(g, "GreaterEqual_IntInt", A=figure, B=0))
    safe = op(g, "Max", A=figure, B=0)
    text = g.pure("KismetStringLibrary:Concat_StrStr", A=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.item(g.get("WebBreed"), safe)), B=",")
    text = g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.item(g.get("WebCoat"), safe)))
    text = g.pure("KismetStringLibrary:Concat_StrStr", A=text, B=op(g, "SelectString", A=",1", B=",0", bPickA=g.get("IsKitten")))  # #2937
    g.ret(State=op(g, "SelectString", A=text, B="", bPickA=carried))


def look_of(bp):
    """LookOf(Breed, Coat) -> Mesh, Clip, Size, Found: the model of the web's breed and coat indices, its Held clip and its
    size (a remote player's carried cat and the cradle of their arms, build_network_peers.py; #2957: was the Look clip)."""
    g, p = pp.function(bp, "LookOf", [("Breed", I), ("Coat", I)], [("Mesh", MESH), ("Clip", ANIMATION), ("Size", R), ("Found", B)])
    breed, index, done = g.loop(g.get("WebBreed"))
    g.branch(both(g, op(g, "EqualEqual_IntInt", A=breed, B=p["Breed"]), op(g, "EqualEqual_IntInt", A=g.item(g.get("WebCoat"), index), B=p["Coat"])))
    mesh = g.pure("SkeletalMeshComponent:GetSkeletalMeshAsset", g.item(g.get("Figures"), index))
    clip = g.item(g.get("AllClips"), op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=index, B=g.get("ClipCount")), B=HELD))
    g.ret(Mesh=mesh, Clip=clip, Size=g.item(g.get("FigureSize"), index), Found=True)
    g.fork(done, 500).ret(Size=1.0, Found=False)


def step(bp):
    """Step(Dt): every frame while the cat is out: leaving, left alone (countIgnored), asleep / waking (restBehave), sitting."""
    g, p = pp.function(bp, "Step", [("Dt", R)])
    g.set("AwayFor", op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("AwayFor"), B=p["Dt"]), B=0.0))  # #2938 (also while gone)
    g.run(ME + "HurtStep")  # #2938: a dart through it
    g.run(ME + "CatchRelease")  # #2344
    for name in ("RifleStep", "SaberStep", "WandStep"):  # #2344
        g.run(ME + name)
    g.run(ME + "StepHearts")  # #2956: a hug's hearts rise on after it is put down
    g.run(ME + "StepStars", Dt=p["Dt"])  # #2956: round a petted rare cat
    g.branch(g.get("Visible"))
    g.run(ME + "CheckMiele")  # #2937
    g.run(ME + "CheckCatButt")  # #2876
    # #2656: in the arms (put down at the feet when the hand takes something), just put down, purring
    loose = g.branch(g.get("Carried"))
    busy = g.branch(g.pure(ME + "HandBusy", result="Busy"))
    g.run(ME + "PutBack")
    arms = g.fork(busy, 100)
    arms.run(ME + "CarryPurr", Dt=p["Dt"])  # #2938
    arms.run(ME + "HugStep", Dt=p["Dt"])  # #2956: a hug's squeeze, its eyes open again after it
    r = g.fork(loose, 150)
    r.run(ME + "HideRing")  # #2956 (only while carried)
    lingering = r.branch(r.get("Released"))
    r.set("ReleasedT", op(r, "Add_DoubleDouble", A=r.get("ReleasedT"), B=p["Dt"]))
    r.run(ME + "ReleasedMeow")  # #2938
    r.set("Ignored", 0.0)
    r.branch(op(r, "GreaterEqual_DoubleDouble", A=r.get("ReleasedT"), B=r.get("LingerSeconds")))
    r.set("Released", False)
    r.branch(op(r, "Not_PreBool", A=r.get("Outdoor")))
    r.run(ME + "StartLeave")
    q = r.fork(lingering, 220)
    purring = q.branch(op(q, "Greater_DoubleDouble", A=q.get("PetT"), B=0.0))
    q.set("PetT", op(q, "Subtract_DoubleDouble", A=q.get("PetT"), B=p["Dt"]))
    q.run(ME + "PhotoDue")  # #2876
    q.set("Ignored", 0.0)
    q.branch(op(q, "LessEqual_DoubleDouble", A=q.get("PetT"), B=0.0))
    q.set("PetT", 0.0)
    q.run(ME + "StartLeave")
    q.run(ME + "KittenPounce")  # #3183: a kitten pounces at you first
    g = q.fork(purring, 260)
    staying = g.branch(g.get("Leaving"))
    g.run(ME + "LeaveStep", Dt=p["Dt"])
    s = g.fork(staying, 300)
    scale = op(s, "SelectFloat", A=s.get("StayScale"), B=1.0, bPickA=op(s, "Greater_IntInt", A=s.get("Rest"), B=0))
    s.set("Ignored", op(s, "Add_DoubleDouble", A=s.get("Ignored"), B=op(s, "Multiply_DoubleDouble", A=p["Dt"], B=scale)))
    after = op(s, "SelectFloat", A=s.get("OutdoorStay"), B=s.get("IgnoredSeconds"), bPickA=s.get("Outdoor"))  # (CAT_OUTDOOR.stay, #1287)
    stay = s.branch(op(s, "GreaterEqual_DoubleDouble", A=s.get("Ignored"), B=after))
    s.run(ME + "StartLeave")
    a = s.fork(stay, 600)
    sitting = a.branch(op(a, "Greater_IntInt", A=a.get("Rest"), B=0))
    asleep = a.branch(a.get("Waking"))
    a.set("WakeT", op(a, "Add_DoubleDouble", A=a.get("WakeT"), B=p["Dt"]))
    a.branch(op(a, "GreaterEqual_DoubleDouble", A=a.get("WakeT"), B=a.get("StretchSeconds")))
    for name, value in (("Rest", 0), ("Waking", False), ("SitT", 0.0), ("Ignored", 0.0), ("Block", -1)):
        a.set(name, value)
    z = a.fork(asleep, 900)
    cat = z.pure("Actor:K2_GetActorLocation", figure_actor(z))
    near = op(z, "Less_DoubleDouble", A=op(z, "VSizeXY", A=op(z, "Subtract_VectorVector", A=cat, B=player_location(z))), B=z.get("WakeCm"))
    z.branch(near)
    z.set("Waking", True)
    z.set("WakeT", 0.0)
    z.run(ME + "Hear", At=player_location(z))  # #3192: restBehave's hear(eye)
    z.set("NextMeow", op(z, "Add_DoubleDouble", A=z.get("MeowWake0"),
                         B=op(z, "Multiply_DoubleDouble", A=op(z, "RandomFloat"), B=z.get("MeowWakeSpread"))))  # #2938
    z.set("Wakes", op(z, "Add_IntInt", A=z.get("Wakes"), B=1))
    z.set("Stretches", op(z, "Add_IntInt", A=z.get("Stretches"), B=1))
    z.run(ME + "PlayClip", Index=STRETCH)  # #2938: up, the stretch (restBehave's stretchPose), then it sits
    w = a.fork(sitting, 1200)
    fish = w.node_of(ME + "FishStep", Dt=p["Dt"])  # #2938: after a fish finger on the floor (the washing waits)
    w.branch(op(w, "Not_PreBool", A=pp.out(fish, "Busy")))
    w.run(ME + "MeowEvery", Dt=p["Dt"], Least=w.get("MeowEvery0"), Spread=w.get("MeowEverySpread"))  # now and then
    tail = w.node_of(ME + "TailStep", Dt=p["Dt"])  # #2938: now and then the tail straight up (the washing waits)
    w.branch(op(w, "Not_PreBool", A=pp.out(tail, "Up")))
    toy = w.node_of(ME + "ToyStep", Dt=p["Dt"])  # #3183: a kitten goes after a cup on the floor (the washing waits)
    w.branch(op(w, "Not_PreBool", A=pp.out(toy, "Busy")))
    playing = w.node_of(ME + "PlayStep", Dt=p["Dt"])  # #2937: a kitten plays on the spot now and then (the washing waits)
    w.branch(op(w, "Not_PreBool", A=pp.out(playing, "Playing")))
    w.run(ME + "SitStep", Dt=p["Dt"])


def sit_step(bp):
    """SitStep(Dt): sitting idle it washes or looks about in blocks of CAT_LIFE.sit.block s (catlife.js sitChoice, the first washes)."""
    g, p = pp.function(bp, "SitStep", [("Dt", R)])
    w = g
    w.set("SitT", op(w, "Add_DoubleDouble", A=w.get("SitT"), B=p["Dt"]))
    block = op(w, "FFloor", A=op(w, "Divide_DoubleDouble", A=w.get("SitT"), B=w.get("SitBlock")))
    same = w.branch(op(w, "NotEqual_IntInt", A=block, B=w.get("Block")))
    w.set("Block", op(w, "FFloor", A=op(w, "Divide_DoubleDouble", A=w.get("SitT"), B=w.get("SitBlock"))))
    total = op(w, "Add_DoubleDouble", A=w.get("GroomWeight"), B=op(w, "Add_DoubleDouble", A=w.get("WrapWeight"), B=w.get("LookWeight")))
    w.set("SitRoll", op(w, "Multiply_DoubleDouble", A=op(w, "RandomFloat"), B=total))
    groom = op(w, "BooleanOR", A=op(w, "LessEqual_IntInt", A=w.get("Block"), B=0), B=op(w, "Less_DoubleDouble", A=w.get("SitRoll"), B=w.get("GroomWeight")))
    wrap = op(w, "Less_DoubleDouble", A=w.get("SitRoll"), B=op(w, "Add_DoubleDouble", A=w.get("GroomWeight"), B=w.get("WrapWeight")))
    w.set("Choice", op(w, "SelectInt", A=0, B=op(w, "SelectInt", A=1, B=2, bPickA=wrap), bPickA=groom))  # #2938: sitChoice's three
    w.set("Cycle", -1)
    w.run(ME + "GroomStep")
    w.fork(same, 300).run(ME + "GroomStep")


def groom_step(bp):
    """GroomStep: #2938 the sitting block's clip: the tail round the paws (Wrap), looking about (Look) or washing, a 6 s cycle at a
    time: the flank (WashFlank) in FlankShare of the cycles after the first (catlife.js groomKind), else the face (Wash)."""
    g, _ = pp.function(bp, "GroomStep")
    washing = g.branch(op(g, "EqualEqual_IntInt", A=g.get("Choice"), B=0))
    cycle = op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=g.get("SitT"), B=6.0))
    g.branch(op(g, "NotEqual_IntInt", A=cycle, B=g.get("Cycle")))
    g.set("Cycle", op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=g.get("SitT"), B=6.0)))
    g.set("FlankNow", both(g, op(g, "Greater_IntInt", A=g.get("Cycle"), B=0), op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=g.get("FlankShare"))))
    g.set("Flanks", op(g, "Add_IntInt", A=g.get("Flanks"), B=op(g, "SelectInt", A=1, B=0, bPickA=g.get("FlankNow"))))
    g.run(ME + "PlayClip", Index=op(g, "SelectInt", A=FLANK, B=WASH, bPickA=g.get("FlankNow")))
    o = g.fork(washing, 300)
    o.run(ME + "PlayClip", Index=op(o, "SelectInt", A=WRAP, B=LOOK, bPickA=op(o, "EqualEqual_IntInt", A=o.get("Choice"), B=1)))


def play_step(bp):
    """PlayStep(Dt) -> Playing: src/cat.js updatePlay: a kitten waits KITTEN.every s, then plays one of its three games on the
    spot (pounce, spin, bat: clips PLAY_FIRST..+2) for KITTEN.play s; afterwards the sitting blocks start over."""
    g, p = pp.function(bp, "PlayStep", [("Dt", R)], [("Playing", B)])
    grown = g.branch(g.get("IsKitten"))
    idle = g.branch(op(g, "Greater_DoubleDouble", A=g.get("PlayT"), B=0.0))
    g.set("PlayT", op(g, "Subtract_DoubleDouble", A=g.get("PlayT"), B=p["Dt"]))
    still = g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("PlayT"), B=0.0))
    g.set("PlayT", 0.0)
    g.set("PlayWait", op(g, "RandomFloatInRange", Min=g.get("PlayMin"), Max=g.get("PlayMax")))
    g.set("Block", -1)
    g.ret(Playing=True)
    g.fork(still, 300).ret(Playing=True)
    i = g.fork(idle, 500)
    i.set("PlayWait", op(i, "Subtract_DoubleDouble", A=i.get("PlayWait"), B=p["Dt"]))
    waiting = i.branch(op(i, "LessEqual_DoubleDouble", A=i.get("PlayWait"), B=0.0))
    i.set("PlayT", i.get("PlaySeconds"))
    i.set("Plays", op(i, "Add_IntInt", A=i.get("Plays"), B=1))
    i.run(ME + "PlayClip", Index=op(i, "Add_IntInt", A=PLAY_FIRST, B=op(i, "RandomIntegerInRange", Min=0, Max=2)))
    i.ret(Playing=True)
    i.fork(waiting, 700).ret(Playing=False)
    g.fork(grown, 900).ret(Playing=False)


def check_miele(bp):
    """CheckMiele: src/main.js checkMiele: Miele counts as seen (MieleDaily.seen: no extra chance for the rest of the day) once
    her head is within MIELE.see of the eye, in view and with nothing between (a Visibility trace; the figure has no collision)."""
    g, _ = pp.function(bp, "CheckMiele")
    g.branch(both(g, g.get("IsMiele"), op(g, "Not_PreBool", A=g.get("MieleSeen")), op(g, "Not_PreBool", A=g.get("Carried")),
                  op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0)))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", target=camera)
    head = op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=AIM_LIFT))
    rel = op(g, "Subtract_VectorVector", A=head, B=eye)
    ahead = op(g, "GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=camera))
    half = op(g, "Multiply_DoubleDouble", A=g.pure("PlayerCameraManager:GetFOVAngle", target=camera), B=0.5)
    in_view = op(g, "Greater_DoubleDouble", A=op(g, "Dot_VectorVector", A=op(g, "Normal", A=rel), B=ahead), B=op(g, "DegCos", A=half))
    g.branch(both(g, op(g, "Less_DoubleDouble", A=op(g, "VSize", A=rel), B=g.get("MieleSeeCm")), in_view))
    ignored = g.named("Utilities|Array|MakeArray")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=g.pure("PlayerCameraManager:GetCameraLocation", target=camera),
                  End=op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=AIM_LIFT)),
                  TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    g.branch(op(g, "Not_PreBool", A=pp.out(trace, "ReturnValue")))
    g.set("MieleSeen", True)
    g.set("DailySeen", True)
    g.set("MieleSights", op(g, "Add_IntInt", A=g.get("MieleSights"), B=1))
    # #3183: MieleDaily.seen's keep, heart fireworks from her head, a meow and a pling, then the badge and SCORE.first.miele
    g.run(ME + "KeepDaily")
    head = op(g, "Multiply_DoubleDouble", A=g.item(g.get("FigureSize"), g.get("Figure")), B=cat_care.HEAD_UP)
    g.set("HeartBursts", op(g, "Add_IntInt", A=g.get("HeartBursts"), B=1))
    g.run(ME + "Burst", At=op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=head)))
    g.run(ME + "Meow")
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("Pling"),
          Location=op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=head)),
          VolumeMultiplier=1.0, PitchMultiplier=PLING_PITCH)
    g.run(ME + "MieleScore")


def butt_values():
    """#2876: src/cat.js buttFacing's numbers (stats-contract.json catButt) as the controller's values."""
    butt = json.loads(STATS_CONTRACT.read_text(encoding="utf-8"))["catButt"]
    return {"ButtDistCm": butt["dist"] * 100.0, "ButtConeCos": math.cos(math.radians(butt["cone"])),
            "ButtBackCm": butt["back"] * 100.0, "ButtUpCm": butt["up"] * 100.0, "ButtTailS": float(butt["tailSeconds"])}


def check_cat_butt(bp):
    """#2876: CheckCatButt: main.js checkCatButt: the tail up (the WalkTail clip, or StandTail once the tail has risen),
    the X behind the standing cat within ButtDistCm of the eye and the cone behind it, on the screen with nothing
    between: `catButts`, once per tail-up (the cat, TailRaises and Leaves), the thing its name, breed and coat."""
    g, _ = pp.function(bp, "CheckCatButt")
    risen = both(g, op(g, "EqualEqual_IntInt", A=g.get("Clip"), B=STAND_TAIL),
                 op(g, "GreaterEqual_DoubleDouble", A=g.get("TailT"), B=g.get("ButtTailS")))
    g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0),
                  op(g, "BooleanOR", A=op(g, "EqualEqual_IntInt", A=g.get("Clip"), B=WALK_TAIL), B=risen)))
    yaw = g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", figure_actor(g)), result="Yaw")
    forward = heading_vector(g, op(g, "Add_DoubleDouble", A=yaw, B=90.0))
    size = g.item(g.get("FigureSize"), g.get("Figure"))
    back = op(g, "Multiply_VectorFloat", A=forward, B=op(g, "Multiply_DoubleDouble", A=g.get("ButtBackCm"), B=size))
    up = op(g, "MakeVector", X=0.0, Y=0.0, Z=op(g, "Multiply_DoubleDouble", A=g.get("ButtUpCm"), B=size))
    point = op(g, "Add_VectorVector", A=op(g, "Subtract_VectorVector", A=figure_location(g), B=back), B=up)
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    rel = op(g, "Subtract_VectorVector", A=g.pure("PlayerCameraManager:GetCameraLocation", target=camera), B=point)
    flat = split(g, rel)
    behind = op(g, "Dot_VectorVector", A=op(g, "Normal", A=op(g, "MakeVector", X=flat[0], Y=flat[1], Z=0.0)), B=forward)
    g.branch(both(g, op(g, "LessEqual_DoubleDouble", A=op(g, "VSize", A=rel), B=g.get("ButtDistCm")),
                  op(g, "Less_DoubleDouble", A=behind, B=op(g, "Multiply_DoubleDouble", A=g.get("ButtConeCos"), B=-1.0))))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    seen = g.node_of("GameplayStatics:ProjectWorldToScreen", Player=pc, WorldPosition=point, bPlayerViewportRelative=False)
    at = g.node_of("KismetMathLibrary:BreakVector2D", InVec=pp.out(seen, "ScreenPosition"))
    view = g.node_of("KismetMathLibrary:BreakVector2D", InVec=g.pure("/Script/UMG.WidgetLayoutLibrary:GetViewportSize"))
    g.branch(both(g, pp.out(seen, "ReturnValue"), inside(g, pp.out(at, "X"), 0.0, pp.out(view, "X")),
                  inside(g, pp.out(at, "Y"), 0.0, pp.out(view, "Y"))))
    ignored = g.named("Utilities|Array|MakeArray")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    trace = g.run("KismetSystemLibrary:LineTraceSingle", Start=g.pure("PlayerCameraManager:GetCameraLocation", target=camera),
                  End=point, TraceChannel="TraceTypeQuery1", bTraceComplex=False, ActorsToIgnore=pp.out(ignored, "Array"),
                  bIgnoreSelf=True)
    pp.link(g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    g.branch(op(g, "Not_PreBool", A=pp.out(trace, "ReturnValue")))

    def text(*parts):
        result = parts[0]
        for part in parts[1:]:
            result = g.pure("KismetStringLibrary:Concat_StrStr", A=result, B=part)
        return result

    thing = text(g.get("CatName"), "|", g.item(g.get("Breeds"), g.get("Figure")), "|", g.item(g.get("Labels"), g.get("Figure")))
    number = lambda name: g.pure("KismetStringLibrary:Conv_IntToString", InInt=g.get(name))
    period = text(thing, "#", number("TailRaises"), "/", number("Leaves"))
    g.branch(g.pure("KismetStringLibrary:NotEqual_StrStr", A=period, B=g.get("ButtCounted")))
    g.set("ButtCounted", period)
    g.run(ME + "CountThing", Key="catButts", Id=thing)


def miele_daily(bp):
    """#3183: MieleDaily's load / keep (src/main.js: stats.mieleDay, kept with the statistics, RESET_KEEP keeps it):
    LoadDaily reads { day, cats, seen } from the player's stats slot (BPC_LundenStats, counters DAILY_KEYS) once per game,
    KeepDaily writes them back. Without a stats slot they stay in the running game, as before."""
    sg = pp.class_path(STATS_SAVE)
    g, _ = pp.function(bp, "LoadDaily")
    g.branch(op(g, "Not_PreBool", A=g.get("DailyLoaded")))
    stats = local_stats(g)
    slot = g.node_of(STATS + "Slot", stats)
    g.branch(pp.out(slot, "Valid"))
    saved = pp.out(g.node_of(STATS + "LoadStats", stats), "Stats")
    g.set("DailyLoaded", True)
    counters = g.get("Counters", sg, saved)
    g.set("DailyKey", found(g, counters, DAILY_KEYS[0]))
    g.set("DailyCats", found(g, g.get("Counters", sg, saved), DAILY_KEYS[1]))
    g.set("DailySeen", op(g, "Greater_IntInt", A=found(g, g.get("Counters", sg, saved), DAILY_KEYS[2]), B=0))

    g, _ = pp.function(bp, "KeepDaily")
    stats = local_stats(g)
    slot = g.node_of(STATS + "Slot", stats)
    g.branch(pp.out(slot, "Valid"))
    saved = pp.out(g.node_of(STATS + "LoadStats", stats), "Stats")
    for key, value in zip(DAILY_KEYS, (g.get("DailyKey"), g.get("DailyCats"), op(g, "SelectInt", A=1, B=0, bPickA=g.get("DailySeen")))):
        g.run("BlueprintMapLibrary:Map_Add", TargetMap=g.get("Counters", sg, saved), Key=key, Value=value)
    g.run("GameplayStatics:SaveGameToSlot", SaveGameObject=saved, SlotName=pp.out(slot, "Slot"), UserIndex=0)
    g.set("DailyKept", op(g, "Add_IntInt", A=g.get("DailyKept"), B=1))
    g.set("DailyLoaded", True)  # (what the slot holds now is this game's)

    # MieleScore: main.js checkMiele's `again = !!stats.seen.miele.Miele`, its badge and bump('miele', 1, 'Miele')
    g, _ = pp.function(bp, "MieleScore")
    stats = local_stats(g)
    slot = g.node_of(STATS + "Slot", stats)
    g.branch(pp.out(slot, "Valid"))
    saved = pp.out(g.node_of(STATS + "LoadStats", stats), "Stats")
    g.set("MieleAgain", op(g, "Greater_IntInt", A=found(g, g.get("Counters", sg, saved), "miele"), B=0))
    g.run(ME + "Say", Text=op(g, "SelectString", A=MIELE_WORDS[1], B=MIELE_WORDS[0], bPickA=g.get("MieleAgain")))
    g.run(STATS + "Bump", stats, Key="miele", Amount=1)
    g.set("MieleFinds", op(g, "Add_IntInt", A=g.get("MieleFinds"), B=1))


# --- #2928: an outdoor cat becomes this cat (src/outdoorcats.js promote / demote) -----------------------------------------

def adopt(bp):
    """Adopt(Index, Location, Yaw, Name, Who): src/outdoorcats.js promote: the free ordinary cat becomes outdoor cat Who (model
    Index, its breed and coat, grown, its name), sitting where it stood, outdoors (#1287: it stays CAT_OUTDOOR.stay)."""
    g, p = pp.function(bp, "Adopt", [("Index", I), ("Location", V), ("Yaw", R), ("Name", S), ("Who", S)])
    g.branch(both(g, op(g, "Not_PreBool", A=g.get("Visible")), op(g, "Not_PreBool", A=g.get("Carried")),
                  op(g, "GreaterEqual_IntInt", A=p["Index"], B=0)))
    g.set("Figure", p["Index"])
    g.set("IsKitten", g.item(g.get("FigureKitten"), g.get("Figure")))
    g.set("IsMiele", False)
    g.set("CatName", p["Name"])
    g.set("OutdoorCat", p["Who"])
    g.run("Actor:K2_SetActorLocationAndRotation", figure_actor(g), NewLocation=p["Location"],
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=p["Yaw"]), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", figure_actor(g), bNewHidden=False)
    for name, value in (("Visible", True), ("Outdoor", True), ("On", 0), ("CatDoor", ""), ("ClosedSince", False), ("Rest", 0),
                        ("Waking", False), ("Leaving", False), ("Released", False), ("PetT", 0.0), ("Ignored", 0.0), ("Block", -1),
                        ("Clip", -1), ("PlayT", 0.0), ("FishPhase", 0), ("PhotoDone", False)):
        g.set(name, value)
    g.set("SitT", op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=4.0))
    g.set("NextMeow", op(g, "RandomFloatInRange", Min=ADOPT_MEOW[0], Max=ADOPT_MEOW[0] + ADOPT_MEOW[1]))  # #2938
    g.set("Adoptions", op(g, "Add_IntInt", A=g.get("Adoptions"), B=1))
    g.run(ME + "PlayClip", Index=LOOK)


def outdoor_state(bp):
    """OutdoorState(Who) -> Ours, Loose, Location, Yaw: whether the ordinary cat is still outdoor cat Who, and whether it is
    left alone outdoors (src/outdoorcats.js step 'bound': not held, petted, just put down or walking off) with its place."""
    g, p = pp.function(bp, "OutdoorState", [("Who", S)], [("Ours", B), ("Loose", B), ("Location", V), ("Yaw", R)])
    ours = both(g, g.get("Visible"), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0),
                g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("OutdoorCat"), B=p["Who"]))
    g.branch(ours)
    loose = both(g, op(g, "Not_PreBool", A=g.get("Carried")), op(g, "LessEqual_DoubleDouble", A=g.get("PetT"), B=0.0),
                 op(g, "Not_PreBool", A=g.get("Released")), op(g, "Not_PreBool", A=g.get("Leaving")), g.get("Outdoor"))
    turn = g.pure("Actor:K2_GetActorRotation", figure_actor(g))
    g.ret(Ours=True, Loose=loose, Location=figure_location(g),
          Yaw=pp.out(g.node_of("KismetMathLibrary:BreakRotator", InRot=turn), "Yaw"))


def release(bp):
    """Release: src/outdoorcats.js demote: the outdoor cat takes over again where this one sits; the ordinary cat is gone."""
    g, _ = pp.function(bp, "Release")
    g.branch(g.get("Visible"))
    g.run(ME + "HideCat")


# --- #2938: meowing and fish fingers (src/cat.js behave, findFish, updateFish; src/audio.js meow) --------------------------

def meow(bp):
    """Meow: sfx.meow at the cat (30 cm up) in its voice (cat_audio.py's wave), its pitch (coat x breed) x 1 +- MeowSpread."""
    g, _ = pp.function(bp, "Meow")
    g.run(ME + "MeowWithSpread", Spread=g.get("MeowSpread"))


def meow_with_spread(bp):
    g, p = pp.function(bp, "MeowWithSpread", [("Spread", R)])
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0))
    voice = g.item(g.get("FigureVoice"), g.get("Figure"))
    pitch = op(g, "Multiply_DoubleDouble", A=g.item(g.get("FigurePitch"), g.get("Figure")),
               B=op(g, "RandomFloatInRange", Min=op(g, "Subtract_DoubleDouble", A=1.0, B=p["Spread"]),
                    Max=op(g, "Add_DoubleDouble", A=1.0, B=p["Spread"])))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.item(g.get("Meows"), voice),
          Location=op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=30.0)),
          VolumeMultiplier=1.0, PitchMultiplier=pitch)
    g.set("MeowCount", op(g, "Add_IntInt", A=g.get("MeowCount"), B=1))


def meow_every(bp):
    """MeowEvery(Dt, Least, Spread): the meow clock runs down; at 0 a meow and the next in Least + Spread x random s."""
    g, p = pp.function(bp, "MeowEvery", [("Dt", R), ("Least", R), ("Spread", R)])
    g.set("NextMeow", op(g, "Subtract_DoubleDouble", A=g.get("NextMeow"), B=p["Dt"]))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("NextMeow"), B=0.0))
    g.run(ME + "Meow")
    g.set("NextMeow", op(g, "Add_DoubleDouble", A=p["Least"], B=op(g, "Multiply_DoubleDouble", A=op(g, "RandomFloat"), B=p["Spread"])))


def released_meow(bp):
    """ReleasedMeow: src/cat.js releasedBehave: just put down, a meow at the visitor after MeowReleased s (once)."""
    g, _ = pp.function(bp, "ReleasedMeow")
    g.branch(both(g, op(g, "Not_PreBool", A=g.get("ReleasedMeowed")), op(g, "Greater_DoubleDouble", A=g.get("ReleasedT"), B=g.get("MeowReleased"))))
    g.set("ReleasedMeowed", True)
    g.run(ME + "Meow")


def fish_lying(bp, hob_class, oven_class):
    """FishLying -> Lying, Middle: the one fish finger is out of its pack, loose (not in a hand, on the oven's tray or in the
    pan: the web's state 'placed' outside the oven) and where its middle is (its grab box)."""
    g, _ = pp.function(bp, "FishLying", outputs=[("Lying", B), ("Middle", V)])
    g.branch(both(g, g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")), g.pure("KismetSystemLibrary:IsValid", Object=g.get("Oven"))))
    hob = g.cast(g.get("Hob"), ["CastToActor"], u.Actor.static_class(), hob_class)
    oven = g.cast(g.get("Oven"), ["CastToActor"], u.Actor.static_class(), oven_class)
    hp, op_ = pp.class_path(HOB), pp.class_path(OVEN)
    fish = g.get("Fish", hp, hob)
    loose = both(g, g.get("FishOut", hp, hob), op(g, "Not_PreBool", A=g.pure("KismetSystemLibrary:IsValid", Object=g.pure("Actor:GetAttachParentActor", target=fish))),
                 op(g, "Not_PreBool", A=g.get("FishOnTray", op_, oven)), op(g, "Not_PreBool", A=g.get("FishInPan", op_, oven)))
    g.ret(Lying=loose, Middle=g.pure("Actor:K2_GetActorLocation", target=g.get("FishBox", hp, hob)))


def fish_turn(bp):
    """FishTurn(Towards, Dt): the cat turns on the spot toward a point (about 3 rad/s, as the web's head and body follow)."""
    g, p = pp.function(bp, "FishTurn", [("Towards", V), ("Dt", R)])
    here = figure_location(g)
    yaw = g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", figure_actor(g)), result="Yaw")
    turned = op(g, "FixedTurn", InCurrent=yaw, InDesired=face_yaw(g, here, p["Towards"]), InDeltaRate=op(g, "Multiply_DoubleDouble", A=p["Dt"], B=171.9))
    g.run("Actor:K2_SetActorRotation", figure_actor(g), NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=turned), bTeleportPhysics=True)


def fish_chew(bp, hob_class):
    """FishChew(Dt): while it eats, sfx.chew(at the fish, ChewGain) every ChewEvery s (the hob's baked chew)."""
    g, p = pp.function(bp, "FishChew", [("Dt", R)])
    g.set("ChewT", op(g, "Subtract_DoubleDouble", A=g.get("ChewT"), B=p["Dt"]))
    g.branch(both(g, op(g, "LessEqual_DoubleDouble", A=g.get("ChewT"), B=0.0), op(g, "Less_DoubleDouble", A=g.get("FishT"), B=g.get("FishEat"))))
    g.set("ChewT", g.get("ChewEvery"))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Hob")))
    hob = g.cast(g.get("Hob"), ["CastToActor"], u.Actor.static_class(), hob_class)
    g.set("Chews", op(g, "Add_IntInt", A=g.get("Chews"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ChewSound", pp.class_path(HOB), hob), Location=g.get("FishAt"),
          VolumeMultiplier=g.get("ChewGain"), PitchMultiplier=1.0)


def fish_step(bp, hob_class, oven_class):
    """FishStep(Dt) -> Busy: src/cat.js updateFish. Every FishScanEvery s a cat sitting on the floor (not up on furniture)
    looks for the fish finger lying on its floor (within FishFloorCm up or down) within FishReachCm with nothing between
    (a Visibility trace); found: a meow at once, it turns to it for FishNotice s, walks there at FishSpeedCm to FishStopCm x its
    size short, eats it in FishEat s (the Eat clip; a chew every ChewEvery s; BP_LundenOven.EatOven a bite at a time, so the
    finger shortens, the last bite puts it back in its pack) and meows every 6 - 12 s meanwhile. Taken away first: it looks
    after it (at the visitor) for FishLook s. Busy while any of that runs (the washing waits, nobody ignores it)."""
    g, p = pp.function(bp, "FishStep", [("Dt", R)], [("Busy", B)])
    idle = g.branch(op(g, "Greater_IntInt", A=g.get("FishPhase"), B=0))
    # running: its clocks, the meows, and taken away first -> look
    g.set("FishT", op(g, "Add_DoubleDouble", A=g.get("FishT"), B=p["Dt"]))
    g.set("Ignored", 0.0)
    g.run(ME + "MeowEvery", Dt=p["Dt"], Least=g.get("MeowFish0"), Spread=g.get("MeowFishSpread"))
    state = g.node_of(ME + "FishTarget")  # #2344: the fish finger or a catch
    gone = g.branch(op(g, "BooleanOR", A=pp.out(state, "Lying"), B=op(g, "EqualEqual_IntInt", A=g.get("FishPhase"), B=4)))
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    # 4: look after it at the visitor
    look = g.branch(op(g, "EqualEqual_IntInt", A=g.get("FishPhase"), B=4))
    g.run(ME + "PlayClip", Index=LOOK)
    g.run(ME + "FishTurn", Towards=g.pure("PlayerCameraManager:GetCameraLocation", target=camera), Dt=p["Dt"])
    waits = [g.branch(op(g, "Greater_DoubleDouble", A=g.get("FishT"), B=g.get("FishLook")))]
    g.set("FishPhase", 0)
    g.ret(Busy=True)
    t = g.fork(gone, 400)
    t.set("FishPhase", 4)
    t.set("FishT", 0.0)
    t.ret(Busy=True)
    # 1: notice (turns to it), then up and walking
    n = g.fork(look, 700)
    notice = n.branch(op(n, "EqualEqual_IntInt", A=n.get("FishPhase"), B=1))
    n.run(ME + "PlayClip", Index=LOOK)
    n.run(ME + "FishTurn", Towards=n.get("FishAt"), Dt=p["Dt"])
    waits.append(n.branch(op(n, "Greater_DoubleDouble", A=n.get("FishT"), B=n.get("FishNotice"))))
    n.set("FishPhase", 2)
    n.set("FishT", 0.0)
    n.ret(Busy=True)
    # 2: walk to it (straight, facing it), FishStopCm x size short
    w = n.fork(notice, 1000)
    walk = w.branch(op(w, "EqualEqual_IntInt", A=w.get("FishPhase"), B=2))
    w.run(ME + "PlayClip", Index=WALK)
    # #2344: a catch held out moves with the hand, and the way to it may close: then it gives up and looks after it
    follow = w.node_of(ME + "CatchFollow")
    free = w.branch(pp.out(follow, "Blocked"))
    w.set("FishPhase", 4)
    w.set("FishT", 0.0)
    w.ret(Busy=True)
    w = w.fork(free, 1150)
    here = figure_location(w)
    hx, hy, hz = split(w, here)
    ax, ay, _ = split(w, w.get("FishAt"))
    flat = op(w, "MakeVector", X=op(w, "Subtract_DoubleDouble", A=ax, B=hx), Y=op(w, "Subtract_DoubleDouble", A=ay, B=hy), Z=0.0)
    dist = op(w, "VSizeXY", A=flat)
    stop = op(w, "Multiply_DoubleDouble", A=w.get("FishStopCm"), B=w.item(w.get("FigureSize"), w.get("Figure")))
    go = op(w, "FMin", A=op(w, "Multiply_DoubleDouble", A=w.get("FishSpeedCm"), B=p["Dt"]), B=op(w, "FMax", A=0.0, B=op(w, "Subtract_DoubleDouble", A=dist, B=stop)))
    w.set("TryD", go)
    step = op(w, "Multiply_VectorFloat", A=w.pure("KismetMathLibrary:Normal", A=flat, Tolerance=0.0001), B=w.get("TryD"))
    w.run("Actor:K2_SetActorLocationAndRotation", figure_actor(w), NewLocation=op(w, "Add_VectorVector", A=figure_location(w), B=step),
          NewRotation=op(w, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=face_yaw(w, figure_location(w), w.get("FishAt"))), bSweep=False, bTeleport=True)
    hx, hy, _ = split(w, figure_location(w))
    left = op(w, "Subtract_DoubleDouble", A=op(w, "VSizeXY", A=op(w, "MakeVector", X=op(w, "Subtract_DoubleDouble", A=ax, B=hx),
                                                                 Y=op(w, "Subtract_DoubleDouble", A=ay, B=hy), Z=0.0)),
              B=op(w, "Multiply_DoubleDouble", A=w.get("FishStopCm"), B=w.item(w.get("FigureSize"), w.get("Figure"))))
    waits.append(w.branch(op(w, "Less_DoubleDouble", A=left, B=1.0)))
    for name, value in (("FishPhase", 3), ("FishT", 0.0), ("ChewT", 0.0), ("FishBitesDone", 0)):
        w.set(name, value)
    w.ret(Busy=True)
    # 3: eat, a bite at a time (the oven's EatOven: the finger shortens; the last bite eats it), chewing
    e = w.fork(walk, 1300)
    e.run(ME + "PlayClip", Index=EAT)
    e.run(ME + "FishChew", Dt=p["Dt"])
    hp = pp.class_path(HOB)
    # #2344: a catch shrinks over FishEat s (cat.js updateFish), then fishing.eatenByCat
    c = e
    finger = c.branch(op(c, "GreaterEqual_IntInt", A=c.get("FishCatch"), B=0))
    fish = cat_lure.fishing(c, ME)
    left = op(c, "FMax", A=0.05, B=op(c, "Subtract_DoubleDouble", A=1.0, B=op(c, "Divide_DoubleDouble", A=c.get("FishT"), B=c.get("FishEat"))))
    c.run("Actor:SetActorScale3D", c.item(c.get("Kept", cat_lure.FO, fish), c.get("FishCatch")),
          NewScale3D=op(c, "Multiply_VectorFloat", A=c.get("CatchScale"), B=left))
    chewing = c.branch(op(c, "GreaterEqual_DoubleDouble", A=c.get("FishT"), B=c.get("FishEat")))
    actor = c.item(c.get("Kept", cat_lure.FO, fish), c.get("FishCatch"))
    c.run("Actor:SetActorScale3D", actor, NewScale3D=c.get("CatchScale"))
    _, tags = cat_lure.body_of(c, c.item(c.get("Kept", cat_lure.FO, fish), c.get("FishCatch")))
    c.run(ARRAY + "Array_RemoveItem", TargetArray=tags, Item=cat_lure.TAG)
    c.run(cat_lure.FO + ":CatEaten", target=fish, Index=c.get("FishCatch"))
    c.set("FishCatch", -1)
    c.set("FishPhase", 0)
    c.set("CatchesEaten", op(c, "Add_IntInt", A=c.get("CatchesEaten"), B=1))
    c.run(ME + "CountStat", Key="catFishFeeds", Amount=1)  # (main.js fishing.onCatFed)
    c.run(ME + "Purr", Kind=1)
    c.set("NextMeow", op(c, "Add_DoubleDouble", A=c.get("MeowAfter0"), B=op(c, "Multiply_DoubleDouble", A=op(c, "RandomFloat"), B=c.get("MeowAfterSpread"))))
    c.set("SitT", 0.0)
    c.set("Block", -1)
    c.ret(Busy=True)
    e.fork(chewing, 2100).ret(Busy=True)
    b = e.fork(finger, 1700)
    oven = b.cast(b.get("Oven"), ["CastToActor"], u.Actor.static_class(), oven_class)
    bites = op(b, "Conv_IntToDouble", InInt=op(b, "Max", A=1, B=b.get("FishBites", pp.class_path(OVEN), oven)))
    due = op(b, "Multiply_DoubleDouble", A=op(b, "Conv_IntToDouble", InInt=op(b, "Add_IntInt", A=b.get("FishBitesDone"), B=1)),
             B=op(b, "Divide_DoubleDouble", A=b.get("FishEat"), B=bites))
    later = b.branch(op(b, "GreaterEqual_DoubleDouble", A=b.get("FishT"), B=due))
    b.set("FishBitesDone", op(b, "Add_IntInt", A=b.get("FishBitesDone"), B=1))
    hob2 = b.cast(b.get("Hob"), ["CastToActor"], u.Actor.static_class(), hob_class)
    bite = b.node_of(oven_class.get_path_name() + ":EatOven", target=oven, Held=b.get("Fish", hp, hob2))
    more = b.branch(pp.out(bite, "Gone"))
    b.set("FishPhase", 0)
    b.set("FishEaten", op(b, "Add_IntInt", A=b.get("FishEaten"), B=1))
    b.run(ME + "Purr", Kind=1)  # #2938: then a purr
    b.set("NextMeow", op(b, "Add_DoubleDouble", A=b.get("MeowAfter0"), B=op(b, "Multiply_DoubleDouble", A=op(b, "RandomFloat"), B=b.get("MeowAfterSpread"))))
    b.set("SitT", 0.0)  # (then it sits and washes itself)
    b.set("Block", -1)
    b.ret(Busy=True)
    for k, pin in enumerate([later, more] + waits):
        b.fork(pin, 1800 + 100 * k).ret(Busy=True)
    # idle: every FishScanEvery s, on the floor, the fish finger lying on its floor within reach in the open
    i = g.fork(idle, 2200)
    i.set("FishScanT", op(i, "Subtract_DoubleDouble", A=i.get("FishScanT"), B=p["Dt"]))
    i.branch(both(i, op(i, "LessEqual_DoubleDouble", A=i.get("FishScanT"), B=0.0), op(i, "EqualEqual_IntInt", A=i.get("On"), B=0)))
    i.set("FishScanT", i.get("FishScanEvery"))
    scan = i.node_of(ME + "CatchScan")  # #2344: a caught fish first
    none = i.branch(pp.out(scan, "Found"))
    for name, value in (("FishPhase", 1), ("FishT", 0.0), ("NextMeow", 0.0), ("Ignored", 0.0)):
        i.set(name, value)
    i.set("FishSeen", op(i, "Add_IntInt", A=i.get("FishSeen"), B=1))
    i.ret(Busy=True)
    i = i.fork(none, 2500)
    found = i.node_of(ME + "FishLying")
    i.branch(pp.out(found, "Lying"))
    mid = pp.out(found, "Middle")
    here = figure_location(i)
    _, _, mz = split(i, mid)
    _, _, hz = split(i, here)
    i.branch(op(i, "LessEqual_DoubleDouble", A=op(i, "Abs", A=op(i, "Subtract_DoubleDouble", A=mz, B=hz)), B=i.get("FishFloorCm")))
    i.set("FishAt", mid)
    dist = op(i, "VSizeXY", A=op(i, "Subtract_VectorVector", A=i.get("FishAt"), B=figure_location(i)))
    i.branch(op(i, "Less_DoubleDouble", A=dist, B=i.get("FishReachCm")))
    ignored = i.named("Utilities|Array|MakeArray")
    lift = op(i, "MakeVector", X=0.0, Y=0.0, Z=12.0)
    trace = i.run("KismetSystemLibrary:LineTraceSingle", Start=op(i, "Add_VectorVector", A=figure_location(i), B=lift),
                  End=op(i, "Add_VectorVector", A=i.get("FishAt"), B=lift), TraceChannel="TraceTypeQuery1", bTraceComplex=False,
                  ActorsToIgnore=pp.out(ignored, "Array"), bIgnoreSelf=True)
    pp.link(i.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0), pp.inp(ignored, "[0]"))
    hit = i.node_of("GameplayStatics:BreakHitResult", Hit=pp.out(trace, "OutHit"))
    dist = op(i, "VSizeXY", A=op(i, "Subtract_VectorVector", A=i.get("FishAt"), B=figure_location(i)))
    i.branch(op(i, "BooleanOR", A=op(i, "Not_PreBool", A=pp.out(trace, "ReturnValue")),
                B=op(i, "GreaterEqual_DoubleDouble", A=pp.out(hit, "Distance"), B=op(i, "Subtract_DoubleDouble", A=dist, B=25.0))))
    for name, value in (("FishPhase", 1), ("FishT", 0.0), ("NextMeow", 0.0), ("Ignored", 0.0)):  # a meow at once: "is that for me?"
        i.set(name, value)
    i.set("FishSeen", op(i, "Add_IntInt", A=i.get("FishSeen"), B=1))
    i.ret(Busy=True)


# --- #2938: purring, the tail up, the hurt cat ---------------------------------------------------------------------------

def purr(bp):
    """Purr(Kind): sfx.purr in the cat's voice and pitch (coat x breed), PURR_KINDS[Kind] long; at the cat (30 cm up), or in the
    arms (Kind 2, MieleHeld.purr: listener-relative, a 2D sound). A purr before it stops first. Kind < 0: nothing."""
    g, p = pp.function(bp, "Purr", [("Kind", I)])
    g.branch(both(g, op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0), op(g, "GreaterEqual_IntInt", A=p["Kind"], B=0)))
    g.run(ME + "StopPurr")
    g.set("PurrKind", p["Kind"])
    g.set("PurrCount", op(g, "Add_IntInt", A=g.get("PurrCount"), B=1))

    def sound(c):
        return c.item(c.get("Purrs"), op(c, "Add_IntInt", A=op(c, "Multiply_IntInt", A=c.get("PurrKind"), B=4),
                                         B=c.item(c.get("FigureVoice"), c.get("Figure"))))

    arms = g.branch(op(g, "NotEqual_IntInt", A=p["Kind"], B=2))
    g.set("PurrAudio", g.pure("GameplayStatics:SpawnSoundAtLocation", Sound=sound(g),
                              Location=op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=30.0)),
                              VolumeMultiplier=1.0, PitchMultiplier=g.item(g.get("FigurePitch"), g.get("Figure"))))
    a = g.fork(arms, 300)
    a.set("PurrAudio", a.pure("GameplayStatics:SpawnSound2D", Sound=sound(a), VolumeMultiplier=1.0,
                              PitchMultiplier=a.item(a.get("FigurePitch"), a.get("Figure"))))


def stop_purr(bp):
    """StopPurr: MieleHeld.stopPurr (put down, taken away, hurt, hidden): the purr stops."""
    g, _ = pp.function(bp, "StopPurr")
    g.set("PurrT", 0.0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("PurrAudio")))
    g.run("AudioComponent:Stop", target=g.get("PurrAudio"))


def carry_purr(bp):
    """CarryPurr(Dt): MieleHeld.update: in the arms the purr is renewed every MIELE.carryPurr s."""
    g, p = pp.function(bp, "CarryPurr", [("Dt", R)])
    g.set("PurrT", op(g, "Subtract_DoubleDouble", A=g.get("PurrT"), B=p["Dt"]))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("PurrT"), B=0.0))
    g.run(ME + "Purr", Kind=2)
    g.set("PurrT", g.get("PurrCarry"))


def tail_step(bp):
    """TailStep(Dt) -> Up: src/cat.js updateTail / raiseTail / tailIdle. Sitting idle, every CAT_TAIL_UP.every s the tail goes up
    for CAT_TAIL_UP.seconds: up on its feet (StandTail), after a long sit (CAT_LIFE.stretch.after) a stretch first (Stretch,
    then SitT starts over), turning half to a whole way round on the spot in CAT_TAIL_UP.turn s; down again, it sits."""
    g, p = pp.function(bp, "TailStep", [("Dt", R)], [("Up", B)])
    g.set("TailWait", op(g, "Subtract_DoubleDouble", A=g.get("TailWait"), B=p["Dt"]))
    due = g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("TailWait"), B=0.0))
    down = g.branch(g.get("TailUp"))
    g.set("TailUp", False)
    g.set("TailWait", op(g, "RandomFloatInRange", Min=g.get("TailEveryMin"), Max=g.get("TailEveryMax")))
    g.set("Block", -1)  # (the sitting blocks start again)
    g.ret(Up=False)
    r = g.fork(down, 300)
    r.set("TailUp", True)
    r.set("TailWait", op(r, "RandomFloatInRange", Min=r.get("TailSecondsMin"), Max=r.get("TailSecondsMax")))
    r.set("TailT", 0.0)
    r.set("TailStretch", op(r, "Greater_DoubleDouble", A=r.get("SitT"), B=r.get("StretchAfter")))
    r.set("TurnFrom", r.pure("KismetMathLibrary:BreakRotator", InRot=r.pure("Actor:K2_GetActorRotation", figure_actor(r)), result="Yaw"))
    side = op(r, "SelectFloat", A=-180.0, B=180.0, bPickA=op(r, "Less_DoubleDouble", A=op(r, "RandomFloat"), B=0.5))
    r.set("TurnBy", op(r, "Multiply_DoubleDouble", A=side, B=op(r, "RandomFloatInRange", Min=0.5, Max=1.0)))
    r.set("TailRaises", op(r, "Add_IntInt", A=r.get("TailRaises"), B=1))
    r.ret(Up=True)
    s = g.fork(due, 600)
    sitting = s.branch(s.get("TailUp"))
    turning = s.branch(s.get("TailStretch"))
    s.run(ME + "PlayClip", Index=STRETCH)
    s.set("TailT", op(s, "Add_DoubleDouble", A=s.get("TailT"), B=p["Dt"]))
    more = s.branch(op(s, "GreaterEqual_DoubleDouble", A=s.get("TailT"), B=s.get("StretchSeconds")))
    for name, value in (("TailStretch", False), ("TailT", 0.0), ("SitT", 0.0)):
        s.set(name, value)
    s.set("Stretches", op(s, "Add_IntInt", A=s.get("Stretches"), B=1))
    s.ret(Up=True)
    s.fork(more, 800).ret(Up=True)
    t = s.fork(turning, 1000)
    t.run(ME + "PlayClip", Index=STAND_TAIL)
    t.set("TailT", op(t, "Add_DoubleDouble", A=t.get("TailT"), B=p["Dt"]))
    k = op(t, "FClamp", Value=op(t, "Divide_DoubleDouble", A=t.get("TailT"), B=t.get("TailTurn")), Min=0.0, Max=1.0)
    ease = op(t, "Multiply_DoubleDouble", A=op(t, "Multiply_DoubleDouble", A=k, B=k),
              B=op(t, "Subtract_DoubleDouble", A=3.0, B=op(t, "Multiply_DoubleDouble", A=2.0, B=k)))
    yaw = op(t, "Add_DoubleDouble", A=t.get("TurnFrom"), B=op(t, "Multiply_DoubleDouble", A=t.get("TurnBy"), B=ease))
    t.run("Actor:K2_SetActorRotation", figure_actor(t), NewRotation=op(t, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bTeleportPhysics=True)
    t.ret(Up=True)
    s.fork(sitting, 1200).ret(Up=False)


def scare(bp):
    """Scare(From): the vacuum sends the cat away with a meow at 1.5 times its ordinary adult speed (src/cat.js scare)."""
    g, p = pp.function(bp, "Scare", [("From", V)])
    g.run(ME + "StopPurr")
    g.set("PetT", 0.0)
    g.set("Released", False)
    g.run(ME + "MeowWithSpread", Spread=0.0)
    g.run(ME + "StartLeaveFrom", From=p["From"])
    g.set("HurtFlight", False)
    g.set("Speed", op(g, "Multiply_DoubleDouble", A=g.get("LeaveSpeedCm"), B=1.5))


def hurt(bp):
    """Hurt(Weapon: dart, rifle, saber, wand): src/cat.js hurt: it hisses (cat_audio.py), stops purring, leaves the fish, runs off at CAT_HURT.speed x the
    leave speed (StartLeave), once per flight; no cat turns up behind a door for CAT_HURT.away s. Never in the arms.
    #3129: main.js cat.onHurt: penalize(cat.kitten ? 'kittenShot' : 'catShot', weapon) off the score."""
    g, p = pp.function(bp, "Hurt", [("Weapon", pp.STRING)])
    g.branch(both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "Not_PreBool", A=both(g, g.get("Leaving"), g.get("HurtFlight")))))
    g.run(ME + "StopPurr")
    for name, value in (("PetT", 0.0), ("Released", False), ("FishPhase", 0), ("TailUp", False)):
        g.set(name, value)
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("Hiss"),
          Location=op(g, "Add_VectorVector", A=figure_location(g), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=30.0)), VolumeMultiplier=1.0, PitchMultiplier=1.0)
    g.run(ME + "StartLeave")
    g.set("HurtFlight", True)
    g.set("Speed", op(g, "Multiply_DoubleDouble", A=g.get("Speed"), B=g.get("HurtSpeed")))
    g.set("AwayFor", g.get("HurtAway"))
    g.set("Hurts", op(g, "Add_IntInt", A=g.get("Hurts"), B=1))
    g.run(ME + "PenalizeScore", Key=g.pure("KismetStringLibrary:Concat_StrStr", B=p["Weapon"],
                                           A=op(g, "SelectString", A="kittenShot:", B="catShot:", bPickA=g.get("IsKitten"))))


def hurt_step(bp):
    """HurtStep: src/toys.js Darts.impact's `h.cat`: a Nerf dart (build_nerf.py's actors, tag NERF_TAG) whose step this frame
    (DART_STEP: flying, not lying or refired) passes within HurtRadiusCm x its size of the cat's middle hurts it. Every frame,
    the cat out or not, so a dart's last place is always the last frame's. #3097: only this player's unspent dart (the web's
    `d.remote` and `d.spent`), and it stops there (cat_weapons.py StopDart). Spent is the last frame's: a dart that met the
    wall behind the cat in the same step met the cat first."""
    g, _ = pp.function(bp, "HurtStep")
    path = pp.class_path(cat_weapons.NERF)
    nerf = g.cast(g.get("NerfControl"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, path))
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get("NerfActors"))
    g.run(ARRAY + "Array_Resize", TargetArray=g.get("NerfWas"), Size=count)
    g.run(ARRAY + "Array_Resize", TargetArray=g.get("NerfSpent"), Size=count)
    actor, i, _ = g.loop(g.get("NerfActors"))
    g.set("DartIndex", g.pure(ARRAY + "Array_Find", TargetArray=g.get("Darts", path, nerf), ItemToFind=actor))
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("DartIndex"), B=0))  # (the target's parts carry the tag too)
    size = g.item(g.get("FigureSize"), op(g, "Max", A=g.get("Figure"), B=0))
    shown = g.pure("Actor:K2_GetActorLocation", g.item(g.get("FigureActors"), op(g, "Max", A=g.get("Figure"), B=0)))  # (no -1 index)
    middle = op(g, "Add_VectorVector", A=shown, B=op(g, "MakeVector", X=0.0, Y=0.0, Z=op(g, "Multiply_DoubleDouble", A=AIM_LIFT, B=size)))
    now = g.pure("Actor:K2_GetActorLocation", target=actor)
    was = g.item(g.get("NerfWas"), i)
    step = op(g, "Vector_Distance", V1=now, V2=was)
    near = op(g, "Vector_Distance", V1=op(g, "FindClosestPointOnSegment", Point=middle, SegmentStart=was, SegmentEnd=now), V2=middle)
    g.set("DartHit", both(g, g.get("Visible"), op(g, "Not_PreBool", A=g.get("Carried")), op(g, "GreaterEqual_IntInt", A=g.get("Figure"), B=0),
                          op(g, "Not_PreBool", A=g.item(g.get("NerfSpent"), i)), op(g, "Not_PreBool", A=g.item(g.get("DRemote", path, nerf), g.get("DartIndex"))),
                          inside(g, step, DART_STEP[0], DART_STEP[1]),
                          op(g, "Less_DoubleDouble", A=near, B=op(g, "Multiply_DoubleDouble", A=g.get("HurtRadiusCm"), B=size))))
    g.set("DartOff", op(g, "Normal", A=op(g, "Subtract_VectorVector", A=was, B=middle), Tolerance=1e-8))
    g.run(ARRAY + "Array_Set", TargetArray=g.get("NerfWas"), Index=i, Item=g.pure("Actor:K2_GetActorLocation", target=actor), bSizeToFit=False)
    g.run(ARRAY + "Array_Set", TargetArray=g.get("NerfSpent"), Index=i, bSizeToFit=False,
          Item=op(g, "BooleanOR", A=g.get("DartHit"), B=g.item(g.get("DSpent", path, nerf), g.get("DartIndex"))))
    g.branch(g.get("DartHit"))
    g.run(ME + "StopDart", Index=g.get("DartIndex"), Away=g.get("DartOff"),
          At=op(g, "Add_VectorVector", A=middle, B=op(g, "Multiply_VectorFloat", A=g.get("DartOff"), B=op(g, "Multiply_DoubleDouble", A=g.get("HurtRadiusCm"), B=size))))
    g.run(ME + "Hurt", Weapon="dart")


def control_class():
    signature = hashlib.sha256(b"".join(Path(f).read_bytes().replace(b"\r\n", b"\n")
                                        for f in (__file__, cat_care.__file__, cat_fade.__file__, cat_life.__file__, cat_keep.__file__, cat_toy.__file__, cat_weapons.__file__, cat_lure.__file__))).hexdigest()  # #2956, #3192
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, "Lunden.IndoorCatGraph") == signature:
        return existing.generated_class()
    if existing:
        pp.events(existing)
        for name in FUNCTIONS:
            if name in {str(n) for n in BP.list_graph_names(existing)}:
                BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.load_class(None, pp.class_path(LISTENER)))
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the indoor cat controller")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the indoor cat's rest plan")
    hand_class = u.load_class(None, pp.class_path(HAND))
    if not hand_class:
        raise RuntimeError("BPC_LundenHand is required for carrying the indoor cat (build_hand.py)")
    hob_class, oven_class = u.load_class(None, pp.class_path(HOB)), u.load_class(None, pp.class_path(OVEN))
    if not hob_class or not oven_class:
        raise RuntimeError("BP_LundenHob and BP_LundenOven are required for the cat's fish finger (#2938)")
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    play_clip(bp)
    say_hud.build(bp)  # #2956 (cat_care's words)
    count_function(bp)  # #2876: CountStat(Key, Amount), main.js cat.onPet and miele.onHug (before Pet and Hug call it)
    cat_found_function(bp)
    thing_function(bp)
    check_cat_butt(bp)
    photo(bp)
    penalize_function(bp)  # #3129: PenalizeScore(Key), main.js cat.onHurt's penalize (before Hurt calls it)
    cat_care.build_early(bp, ME)  # #2956 (before PutDown calls HideRing)
    meow_with_spread(bp)
    meow(bp)  # (#3183: CheckMiele calls it)
    stop_purr(bp)  # #2938 (called from what follows)
    purr(bp)
    carry_purr(bp)
    groom_step(bp)
    tail_step(bp)
    cat_fade.functions(bp, ME, figure_actor, op)  # #3192 (HideCat and LeaveStep call them)
    hide_cat(bp)
    draw_roll(bp)
    choose_set(bp, sky_class)
    miele_daily(bp)  # #3183 (MaybeNewCat and CheckMiele call them)
    maybe_new_cat(bp)
    place_behind(bp)
    start_leave_from(bp)
    start_leave(bp)
    kitten_pounce(bp)  # #3183 (LeaveStep calls PounceStep)
    leave_step(bp)
    hurt(bp)  # #2938
    cat_weapons.functions(bp, ME, {"op": op, "both": both, "figure_location": figure_location, "lift": AIM_LIFT})  # #2344
    hurt_step(bp)  # (calls StopDart)
    hand_busy(bp, hand_class)
    pet(bp)
    put_down(bp)
    pick_up(bp)
    put_back(bp)
    use_cat(bp)
    note_indoor_spot(bp)
    cat_care.build(bp, ME, HELD, HUG)  # #2956: the hug, stars, ring and words (PutDownAim)
    held_cat_state(bp)
    look_of(bp)
    sit_step(bp)
    play_step(bp)
    check_miele(bp)
    adopt(bp)
    outdoor_state(bp)
    release(bp)
    scare(bp)
    meow_every(bp)
    released_meow(bp)
    fish_lying(bp, hob_class, oven_class)
    fish_turn(bp)
    fish_chew(bp, hob_class)
    cat_lure.functions(bp, ME, figure_location, figure_actor)  # #2344 (after fish_lying: FishTarget calls it)
    fish_step(bp, hob_class, oven_class)
    cat_toy.functions(bp, ME, {"op": op, "both": both, "split": split, "figure_location": figure_location, "figure_actor": figure_actor,
                                "face_yaw": face_yaw, "ACTOR": ACTOR, "BP": BP, "WALK": WALK, "LOOK": LOOK, "BAT": PLAY_FIRST + 2})
    cat_life.functions(bp, ME, {"op": op, "both": both, "figure_actor": figure_actor})  # #3192: the ears and the tail's spring
    step(bp)
    cat_keep.build(bp, ME, figure_actor, WASH)  # #2344: keep.js `cat`, the cat after a restart
    pp.compiled(bp)
    on_changed(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.set("Sky", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY))
    graph.set("Hob", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(HOB)))  # #2938
    graph.set("Oven", graph.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(OVEN)))
    graph.set("NerfActors", graph.pure("GameplayStatics:GetAllActorsWithTag", Tag=NERF_TAG, result="OutActors"))  # #2938
    cat_weapons.begin_play(graph)  # #2344
    cat_life.begin_play(graph)  # #3192: the figures' post-process AnimBlueprints find the controller
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 400)
    graph.run(ME + "Step", Dt=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "KeepStep", Dt=pp.out(tick, "DeltaSeconds"))  # #2344
    graph.run(ME + "LifeStep", Dt=pp.out(tick, "DeltaSeconds"))  # #3192
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.IndoorCatGraph", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the indoor cat controller")
    return bp.generated_class()


def build(import_dir):
    spec = json.loads((import_dir / "measurements.json").read_text(encoding="utf-8"))["interaction"].get("indoorCats")
    if not spec:
        u.log("LUNDEN_INDOOR_CATS skipped, not part of this export")
        return
    rigs = []
    for cat in spec["cats"]:
        stamp = read_stamp(cat["zone"])
        glb = import_dir / (cat["zone"] + ".glb")
        if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
            raise RuntimeError(f"Import the exact stamped {cat['zone']} assets before placing the indoor cat")
        rig, clips, _ = model_assets(f"{GENERATED_ROOT}/{cat['zone']}", cat)
        want = spec["kitten"]["clipNames"] if cat.get("kitten") else spec["clipNames"]
        if [c["name"].rsplit("_", 1)[-1] for c in cat["clips"]] != want:
            raise RuntimeError(f"{cat['zone']}: clips differ from {want}")
        rigs.append((rig, clips, want))
    clip_count = len(spec["kitten"]["clipNames"])  # #2937: the grown cats and Miele repeat Look in the kittens' game slots
    controller_class = control_class()
    life_source = hashlib.sha256(Path(cat_life.__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()[:16]
    lives = []
    for cat, (rig, _, _) in zip(spec["cats"], rigs, strict=True):  # #3192: the ears and the tail over the clips
        if "life" not in cat:
            raise RuntimeError("measurements.json interaction.indoorCats has no life bones: re-export with this commit (#3192)")
        bones = hashlib.sha256(json.dumps(cat["life"], sort_keys=True).encode()).hexdigest()[:16]
        lives.append(cat_life.anim_blueprint(cat["zone"], rig, cat["life"], CONTROL, f"{life_source}:{bones}"))
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the L1007 interaction level before adding the indoor cat")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        if any(str(tag).startswith(("indoor-cat", "indoor-cat-model:")) for tag in actor.tags):
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace a previous indoor cat actor")
    home = u.Vector(*spec["doors"][0]["centreCm"])
    figure_actors, figures, all_clips, cumulative, total = [], [], [], [], 0.0
    slots = spec["kitten"]["clipNames"]  # #2938: every model's clips in the kittens' order, Look where a grown cat has no game
    for cat, (rig, clips, names) in zip(spec["cats"], rigs, strict=True):
        a = actors.spawn_actor_from_class(u.SkeletalMeshActor, home, u.Rotator())
        a.set_actor_label("Indoor cat " + cat["name"])
        a.tags = [u.Name("indoor-cat-model:" + cat["zone"]), u.Name("cat-breed:" + cat["breed"]), u.Name("cat-coat:" + cat["coat"]),
                  u.Name("cat-age:" + ("kitten" if cat.get("kitten") else "adult"))]  # (#2937: src/bestiary.js catEntryId's last part)
        f = a.skeletal_mesh_component
        f.set_skeletal_mesh_asset(rig)
        f.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        f.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        f.set_mobility(u.ComponentMobility.MOVABLE)
        f.play_animation(clips[WASH], True)
        a.set_actor_hidden_in_game(True)
        a.set_is_temporarily_hidden_in_editor(False)
        figure_actors.append(a)
        figures.append(f)
        by_name = dict(zip(names, clips))
        all_clips.extend(by_name.get(name, clips[LOOK]) for name in slots)
        total += cat["weight"]
        cumulative.append(total)
    controller = actors.spawn_actor_from_class(controller_class, home, u.Rotator())
    controller.set_actor_label("Indoor cat")
    controller.tags = [u.Name("indoor-cat")]
    sp, ch, rest, sit, lv = spec["spots"], spec["chances"], spec["rest"], spec["sit"], spec["leave"]
    carry = spec.get("carry")
    if not carry:
        raise RuntimeError("measurements.json interaction.indoorCats.carry is missing: re-export with this commit (#2656)")
    kit, mi = spec.get("kitten"), spec.get("miele")
    if not kit or not mi:
        raise RuntimeError("measurements.json interaction.indoorCats has no kittens or Miele: re-export with this commit (#2937)")
    fi, mw = spec.get("fish"), spec.get("meow")
    if not fi or not mw or spec["clipNames"][EAT] != "Eat" or kit["clipNames"].index("PlayPounce") != PLAY_FIRST:
        raise RuntimeError("measurements.json interaction.indoorCats lacks the Eat clip, fish or meow: re-export with this commit (#2938)")
    if tuple(mw["voices"]) != cat_audio.VOICES:
        raise RuntimeError("export-indoor-cats.js VOICES differ from cat_audio.py VOICES")
    pu, tu, hu = spec.get("purr"), spec.get("tailUp"), spec.get("hurt")
    life = ["Stretch", "Wrap", "WashFlank", "WalkTail", "StandTail"]
    if not pu or not tu or not hu or kit["clipNames"][STRETCH:STAND_TAIL + 1] != life or spec["clipNames"][EAT + 1:EAT + 1 + len(life)] != life:
        raise RuntimeError("measurements.json interaction.indoorCats lacks the small motions' clips, purr, tailUp or hurt: re-export with this commit (#2938)")
    if kit["clipNames"][PET:STAND + 1] != ["Pet", "Held", "Hug", "Stand"]:
        raise RuntimeError("measurements.json interaction.indoorCats lacks the care clips: re-export with this commit (#2956)")
    if [pu["petSeconds"], pu["fishSeconds"], pu["carrySeconds"]] != [cat_audio.PURR_SECONDS[k] for k in PURR_KINDS]:
        raise RuntimeError("export-indoor-cats.js purr lengths differ from cat_audio.py PURR_SECONDS")
    meows = cat_audio.build(PROJECT)
    pling = ASSETS.load_asset(PLING) if ASSETS.does_asset_exist(PLING) else None  # #3183
    if not pling:
        raise RuntimeError("Build the dishwasher (build_dishwasher.py) first: Miele found plays its pling (#3183)")
    values = {
        "Appear": ch["appear"], "Steal": ch["steal"], "Vanish": ch["vanish"], "FurnitureChance": ch["furniture"], "RestChance": ch["rest"],
        "MinSun": rest["minSun"], "LowSun": rest["lowSun"], "EveningFrom": rest["evening"][0], "EveningTo": rest["evening"][1],
        "WakeCm": rest["wakeCm"], "StayScale": rest["stayScale"], "StretchSeconds": rest["stretchSeconds"], "SitBlock": sit["blockSeconds"],
        "GroomWeight": sit["groom"], "WrapWeight": sit["wrap"], "LookWeight": sit["look"], "IgnoredSeconds": spec["ignoredSeconds"],
        "LeaveDistCm": lv["distCm"], "LeaveSpeedCm": lv["speedCm"], "LeaveFade": lv["fadeSeconds"], "Rise": lv["riseSeconds"],
        "Sets": spec["sets"], "ClipCount": clip_count,
        "FigureActors": figure_actors, "Figures": figures, "AllClips": all_clips, "Weights": cumulative,
        "Names": spec["names"], "Breeds": [c["breed"] for c in spec["cats"]],
        # #2876: src/cat.js catLabel and breed.rare, per figure
        "Labels": [c["coat"] if c["breed"] == "huskatt" else f"{c['breed']} ({c['coat']})" for c in spec["cats"]],
        "Rares": [bool(c["rare"]) for c in spec["cats"]],
        **butt_values(),
        "DoorIds": [d["id"] for d in spec["doors"]], "DoorCentres": [u.Vector(*d["centreCm"]) for d in spec["doors"]],
        "DoorNormals": [u.Vector(d["normal"][0], d["normal"][1], 0.0) for d in spec["doors"]],
        "SpotCm": [u.Vector(*c) for c in sp["cm"]], "SpotYaw": [float(y) for y in sp["yaw"]], "SpotOn": sp["on"], "SpotSleep": sp["sleep"],
        "SetStart": spec["setStart"], "SetCount": spec["setCount"], "SetSpots": spec["setSpots"],
        "LeaveOffsets": [float(o) for o in LEAVE_OFFSETS], "Figure": -1, "Clip": -1, "Block": -1, "LastSet": -1, "LastSpot": -1,
        "ForceRoll": -1.0, "ForceSet": -1, "ForceSpot": -1, "ForceFigure": -1,
        "PetSeconds": carry["petSeconds"], "LingerSeconds": carry["lingerSeconds"], "OutdoorStay": carry["outdoorStay"],
        "HeldCm": u.Vector(*carry["heldCm"]), "HeldTilt": carry["heldTiltDeg"],
        "SoftMin": [u.Vector(*b["min"]) for b in carry["soft"]], "SoftMax": [u.Vector(*b["max"]) for b in carry["soft"]],
        "WebBreed": [c["web"][0] for c in spec["cats"]], "WebCoat": [c["web"][1] for c in spec["cats"]],
        # #2937
        "KittenChance": kit["chance"], "KittenFurniture": kit["furniture"], "PlayMin": kit["every"][0], "PlayMax": kit["every"][1],
        "PlaySeconds": kit["playSeconds"], "KittenRun": kit["run"], "Lilla": kit["lilla"], "KittenNames": kit["names"],
        "DailyGrace": float(mi["daily"]["grace"]), "DailyBy": float(mi["daily"]["by"]), "MieleSeeCm": mi["seeCm"], "MieleName": mi["name"],
        "MieleIndex": spec["mieleIndex"], "HuskattCount": spec["huskattCount"], "KittenOf": spec["kittenOf"],
        "FigureKitten": [bool(c.get("kitten")) for c in spec["cats"]], "Speed": lv["speedCm"], "ForceKitten": False, "ForceMiele": False,
        # #2938
        "FishReachCm": fi["reachCm"], "FishNotice": fi["notice"], "FishSpeedCm": fi["speedCm"], "FishStopCm": fi["stopCm"], "FishEat": fi["eat"],
        "FishLook": fi["look"], "FishScanEvery": fi["scan"], "FishFloorCm": fi["floorCm"], "ChewEvery": fi["chewEvery"], "ChewGain": fi["chewGain"],
        "MeowFound0": mw["found"][0], "MeowFoundSpread": mw["found"][1], "MeowWake0": mw["wake"][0], "MeowWakeSpread": mw["wake"][1],
        "MeowEvery0": mw["every"][0], "MeowEverySpread": mw["every"][1], "MeowFish0": mw["fishEvery"][0], "MeowFishSpread": mw["fishEvery"][1],
        "MeowAfter0": mw["afterFish"][0], "MeowAfterSpread": mw["afterFish"][1], "MeowSpread": mw["spread"], "MeowReleased": mw["released"],
        "Meows": [meows[v] for v in cat_audio.VOICES], "FigurePitch": [float(c["pitch"]) for c in spec["cats"]],
        "FigureVoice": [int(c["voice"]) for c in spec["cats"]], "FigureSize": [float(c["size"]) for c in spec["cats"]],
        "NextMeow": 1.0, "FishPhase": 0, "FishCatch": -1,
        # #2938
        "PurrPet": pu["petSeconds"], "PurrFish": pu["fishSeconds"], "PurrCarry": pu["carrySeconds"],
        "Purrs": [meows["purr"][(k, v)] for k in PURR_KINDS for v in cat_audio.VOICES], "Hiss": meows["hiss"],
        "TailEveryMin": tu["every"][0], "TailEveryMax": tu["every"][1], "TailSecondsMin": tu["seconds"][0], "TailSecondsMax": tu["seconds"][1],
        "TailTurn": tu["turn"], "TailLeave": tu["leave"], "FlankShare": spec["flank"], "StretchAfter": spec["stretchAfter"],
        "HurtSpeed": hu["speed"], "HurtAway": hu["away"], "HurtRadiusCm": hu["radiusCm"], "TailWait": tu["every"][0], "AwayFor": 0.0,
        # #3183
        "Pounce": float(kit.get("pounce", POUNCE)), "PounceT": -1.0, "Pling": pling,
        "FadeMaterial": cat_fade.build(), "FadeNow": 1.0, "FadeOn": False,  # #3192
        **cat_life.values(spec),  # #3192
        "LifeAnims": lives,  # #3357: set on each figure at BeginPlay, never on the imported rig
    }
    import paddock_ponies
    values.update(cat_care.place(actors, home, spec, paddock_ponies.heart_material()))  # #2956
    controller.set_editor_properties(values)
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated L1007 interaction level")
    if ASSETS.does_asset_exist(OLD_CONTROL) and not ASSETS.delete_asset(OLD_CONTROL):
        u.log_warning("LUNDEN_INDOOR_CATS could not remove the old generated " + OLD_CONTROL)
    u.log(f"LUNDEN_INDOOR_CATS_OK {len(spec['cats'])} models ({sum(1 for c in spec['cats'] if c.get('kitten'))} kittens, Miele {spec['mieleIndex']}), {len(spec['doors'])} doors, {len(sp['cm'])} spots")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Import")
