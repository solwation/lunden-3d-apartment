"""Place the web's other outdoor cats with a baked day of their own routines on the courtyard interaction level (#2654).

export-outdoor-cats.js bakes each cat's day from the web brain (src/outdoorcatbrain.js schedulePose: its loop, rests and
outings - exploring, stalking with the pounce, chasing a butterfly, climbing a tree, sleeping, washing) for a butterfly
month and a month without butterflies. BP_LundenOutdoorCat plays that day by the shared world clock's hour on the
sky: a fixed-step binary search for the key, then straight interpolation of the position and rotation and the key's clip.
It fades the cat out in rain above OUTDOOR_CATS.rain and while snow lies (MPC_LundenVegetation SnowLies, the web's snowLies)
and in again (#2928: Fade, the web's c.alpha over OUTDOOR_CATS.fade on cat_fade.py's dithered coat).
Kanel is one of them (#2344): its figure also carries the tag `courtyard-cat:Kanel` (Djurboken, the world clock).
#2926: each cat's butterfly (cat_butterflies.py, the zone utekatt-fjarilar) is a static mesh actor the controller flies
along the chases baked with the day (export-outdoor-cats.js flightRows / flightAt: the web brain's own ellipse, height and
heading sums on the day's clock), shown only while a chase has it about and the cat is out, drawn only within the web's
`near` (outdoorcats.js: near only).
#2928: the days vary by date (VARIANTS baked days per season, variant = day of the year mod VARIANTS, from the sky's date);
on a snow day the cat is out in the windows of its snow-day outings (footprinttrail.js catOut, baked per variant) and plays
the spring day then. The visitor layer (outdoorcatbrain.js update, the states it shares with the web: notice, seek, flee,
home, and away when lost) runs per client on the local player's camera: it walks the cat on the export's walk grid (the
web's clearWay: walkable, no drop over maxStep, no wall), and the baked day takes over again once the cat is back home.
A noticing cat within `take` becomes the ordinary cat (BP_LundenIndoorCat.Adopt: petted, carried and put down as that cat)
and takes over again where it was left alone beyond `release` (a social one follows the visitor a little first).
#2928: a raw caught fish (BP_LundenRiverFishing's catches, #2697) lying near a roaming cat: it hesitates by its personality,
walks there on its walk grid, eats it (the Eat clip, the fish shrinking, the hob's chew) and purrs; the catch is gone, counted
as catFishFeeds (outdoorcats.js feed / eat, fishing.eatenByCat). Becoming the ordinary cat shows the found badge ("Katt
hittad", cat.onFound); a cat seen up close (within `near`, in view) counts in "Hitta alla utekatter" (src/outdoorcathunt.js:
the round's finds as one counter, the medal's outdoorCatRounds and its badge), Kanel's sightings through the first cat's.
#2928: two cats of one area resting near each other in the visitor's view walk to meet and touch noses (src/catnuzzle.js:
the Nuzzle clip, the kiss's hearts), then walk home; a resting cat chatters at a small bird perched above it (the brain's
'chatter': turned to it, bursts of clicks).
#2928: a cat on a stalk of its day goes for the nearest squirrel or small bird on the ground within the brain's preyRange on
a clear way (outdoorcatbrain.js 'prey'): it creeps up (the Creep clip), crouches and watches (the Crouch clip); at a
bird it leaps after `wait` s and the bird's flock flies off (small_birds.py's flush); then home, a leap's huntCool after.
Logs LUNDEN_OUTDOOR_CATS_OK.
"""

import hashlib
import json
import math
from pathlib import Path
import re
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import snow_cover
import cat_butterflies
import cat_fade  # #2928: the fade in and out (outdoorcats.js c.alpha), with the indoor cat's dithered coat (#3192)
import cat_audio  # #2928: the meow and the purr after a fish (as the indoor cat's, #2938)
import hob_audio  # #2928: sfx.chew
import say_hud  # #2928: the found badge and the hunt's badges
import river_fishing_input as fishing_input  # #2928: the caught fish a cat may eat
import river_fishing_keep as fishing_keep
from build_stats import COMPONENT as STATS, SAVE as STATS_SAVE, count_function, cat_found_function
from import_world import GENERATED_ROOT, read_stamp, sha256_file
from import_courtyard_cat import model_assets
from river_ducks import join  # #2928
import lift_audio  # #2928: the chatter's clicks

PROJECT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
DEST = "/Game/Lunden/Generated/OutdoorCats"
CONTROL = DEST + "/BP_LundenOutdoorCat"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
INDOOR = "/Game/Lunden/Cats/BP_LundenIndoorCat"  # #2928: the ordinary cat an outdoor cat becomes (build_indoor_cats.py)
ME = pp.class_path(CONTROL) + ":"
ARRAY = "KismetArrayLibrary:"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
ACTOR = BP.get_object_reference_type(u.Actor.static_class())
FIGURE = BP.get_object_reference_type(u.SkeletalMeshComponent.static_class())
ANIMATION = BP.get_object_reference_type(u.AnimationAsset.static_class())
SOUND = BP.get_object_reference_type(u.SoundBase.static_class())
FISHING = fishing_input.CONTROL  # BP_LundenRiverFishing (build_river_fishing.py, built before the outdoor cats)
FO = pp.class_path(FISHING)
MEOW_SPREAD = 0.08  # src/audio.js meow: pitch x 1 +- 0.08 (export-indoor-cats.js meow.spread)
FOOD_TAG = "outdoor-cat-food"  # #2928: on a catch's mesh while a cat goes for it or eats it
EAT_CLIP = 9  # export-outdoor-cats.js CAT_CLIPS 'Eat' (checked in build())
HUNT_KEY = "outdoorCatHunt"  # #2928: one counter for the round: rounds x 2^N + the bit of every cat found in it (N = the cats)
ROUNDS_KEY = "outdoorCatRounds"  # src/outdoorcathunt.js: the `outdoorcats` medal's counter
SEASONS = ("summer", "spring")
VARIANTS = 3  # export-outdoor-cats.js VARIANTS (checked against the export in build())
DAY_VARS = {"Times": pp.array(pp.REAL), "Positions": pp.array(pp.VEC), "Rotations": pp.array(pp.ROT), "ClipIds": pp.array(pp.INT),
            "BfStarts": pp.array(pp.REAL), "BfEnds": pp.array(pp.REAL), "BfT0s": pp.array(pp.REAL), "BfT1s": pp.array(pp.REAL),
            "BfCentres": pp.array(pp.VEC), "BfAmps": pp.array(pp.VEC), "BfRates": pp.array(pp.VEC),
            "SeekStarts": pp.array(pp.REAL), "SeekEnds": pp.array(pp.REAL)}
FLIGHT_VARS = ("BfBase", "BfLift", "BfRate", "BfWobble", "BfWobbleRate", "BfRiseIn", "BfRiseOut")  # FLIGHT (cm, rad/s)
# #2928: the visitor layer's numbers (measurements `visitor`, cm, cm/s, s) and the cat's own traits
VISITOR_VARS = {"NoticeCm": "noticeCm", "SeekRangeCm": "seekRangeCm", "SeekSpeedCm": "seekSpeedCm", "SeekStopCm": "seekStopCm",
                "SeekShare": "seekShare", "ShyRangeCm": "shyRangeCm", "ShyCalm": "shyCalm", "FleeSpeedCm": "fleeSpeedCm",
                "FleeStepCm": "fleeStepCm", "ReachCm": "reachCm", "ReturnSpeedCm": "returnSpeedCm", "MaxReturnCm": "maxReturnCm",
                "AwaySeconds": "away", "MaxStepCm": "maxStepCm", "ReactEvery": "react", "CheckEvery": "check",
                "StillCmPerS": "stillCmPerS", "NoticeCool": "noticeCool", "IdleCool": "idleCool", "NoticeFor": "noticeFor",
                "WalkBlocked": "walkBlocked",
                # becoming the ordinary cat and back, then following (outdoorcats.js promote / demote, the brain's 'follow')
                "TakeCm": "takeCm", "ReleaseCm": "releaseCm", "FollowTime": "followTime", "FollowStopCm": "followStopCm",
                "FollowSocial": "followSocial", "FollowCool": "followCool", "FollowGiveUpCm": "followGiveUpCm",
                "GroundSlackCm": "groundSlackCm",
                # a raw caught fish (outdoorcats.js feed / eat, outdoorcatbrain.js 'food' / 'eat')
                "FoodReachCm": "foodReachCm", "FoodWait": "foodWait", "FoodMaxWait": "foodMaxWait", "FoodSpeedCm": "foodSpeedCm",
                "FoodScan": "foodScan", "FoodGroundCm": "foodGroundCm", "FoodHomeCm": "foodHomeCm", "FishStopCm": "fishStopCm",
                "FishEat": "fishEat", "ChewEvery": "chewEvery", "ChewGain": "chewGain", "MeowNearCm": "meowNearCm"}
STATES = {"route": 0, "notice": 1, "seek": 2, "flee": 3, "home": 4, "away": 5, "follow": 6, "bound": 7, "food": 8, "eat": 9,
          "social": 10, "chatter": 11, "prey": 12, "leap": 13}
# #2928: src/catnuzzle.js (OUTDOOR_CATS.nuzzle) and the brain's chatter (OUTDOOR_CATS.brain.hunt), read from src/config.js in
# web_social(): variable <- (block, key, factor to Unreal units)
NUZZLE_VARS = {"NzScan": ("scan", 1), "NzChance": ("chance", 1), "NzCooldown": ("cooldown", 1), "NzReachCm": ("reach", 100),
               "NzMinCm": ("minDistance", 100), "NzSpeedCm": ("speed", 100), "NzTurn": ("turn", 57.29578), "NzFace": ("face", 57.29578),
               "NzArriveCm": ("arrive", 100), "NzSettle": ("settle", 1), "NzDuration": ("duration", 1), "NzTimeout": ("timeout", 1),
               "NzHeadCm": ("maxHeadShift", 100), "NzGapCm": ("viewerGap", 100), "NzHeartLiftCm": ("heartLift", 100),
               "NzHeartScale": ("heartScale", 1), "NzHeartCount": ("hearts", 1)}
CHATTER_VARS = {"ChatRangeCm": ("chatterRange", 100), "ChatUpCm": ("chatterUp", 100), "ChatChance": ("chatterChance", 1),
                "ChatCoolSecs": ("chatterCool", 1), "ChatBurstEvery": ("burstEvery", 1), "ChatLevel": ("level", 1)}
# #2928: the hunt (outdoorcatbrain.js 'prey' / 'leap', outdoorcatprey.js pickPrey / leapTo / leapPose): variable <- (block,
# key, factor); `brain` keys from OUTDOOR_CATS.brain, the others from brain.hunt
PREY_VARS = {"PreyRangeCm": ("brain", "preyRange", 100), "CreepCm": ("brain", "creep", 100), "BirdBias": ("hunt", "birdBias", 1),
             "PreyStopCm": ("hunt", "stop", 100), "PreyWaitSecs": ("hunt", "wait", 1), "PreyCoolSecs": ("hunt", "huntCool", 1),
             "LeapLenCm": ("hunt", "leapLen", 100), "LeapSecs": ("hunt", "leapSecs", 1), "LeapAfter": ("hunt", "after", 1),
             "PreyGiveUp": ("hunt", "giveUp", 1),
             # #2344 (main.js birdThreats): how near a cat must come to flush the birds, x their flush distance
             "StalkFlush": ("hunt", "stalkFlush", 1), "RestFlush": ("hunt", "restFlush", 1)}
SQUIRREL_STOP_CM, SQUIRREL_GIVE_UP = 180.0, 25.0  # outdoorcatbrain.js 'prey': a squirrel's stop (1.8 m) and time (25 s), literals there
PREY_KEEP_CM = 150.0  # outdoorcatbrain.js 'prey': the prey is the one within 1.5 m of where it was
PREY_LEAP_ANYWAY_CM = 160.0  # 'prey': a flock lifting this close beyond `stop`: it leaps at the empty spot anyway
PREY_CLOSE_CM = 12.0  # 'prey': within stop + 0.12 m it wiggles, then leaps
PREY_GROUND_CM = 40.0  # a squirrel's haunch or a bird this close above the cat's walk grid is on the ground (squirrel_scare.GROUND_CM)
SQUIRREL_TAG = "lunden:squirrel"  # squirrel_share.TAG: every squirrel's animal actor (squirrels.py)
BIRD_LOOP_TAG = "small-birds:loop"  # small_birds.py: each small bird's BP_LundenSmallBird (Bird, Flock, Visible)
SITE = "/Game/Lunden/Generated/SiteWorld"  # build_site.py FOLDER: small_birds.py's classes
SMALL_BIRD, BIRD_FLOCK = SITE + "/BP_LundenSmallBird", SITE + "/BP_LundenBirdFlock"  # small_birds.py BIRD_NAME, FLOCK_NAME
FLOCK_CALM = 1.5  # small_birds.py CALM_SECONDS: just flushed, the flock's new course stands this long
CREEP_CLIP, POUNCE_CLIP = 1, 8  # CAT_CLIPS 'Creep', 'Pounce' (checked in build())
LEAP_CLIP_AT = 0.49  # s into the Pounce clip where its hop starts: the leap plays it from there
SNIFF_CLIP, SLEEP_CLIP = 7, 6  # CAT_CLIPS 'Sniff', 'Sleep'
NUZZLE_CLIP, CHATTER_CLIP, CROUCH_CLIP, LOOK_UP_CLIP = 11, 12, 13, 14  # #3097: CAT_CLIPS 'Nuzzle', 'Chatter', 'Crouch', 'LookUp' (checked in build())
NUZZLE_SECS = 2 * math.pi  # the Nuzzle clip's length (checked in build()): one turn of the rub's 3 and 2 rad/s
GAIT_CLIPS = (0, 1, 2, 3, 10)  # Walk, Creep, Chase, Climb, Descend (#3552): walking (a stop starts when the day's clip leaves them)
BUSY_CLIPS = (1, 2, 3, 6, 8, 10)  # Creep, Chase, Climb, Sleep, Pounce, Descend: catnuzzle.js available() leaves out climb/chase/sleep/crouch/pounce
NOSE_RADIUS_CM = 1.0  # catnuzzlepose.js catNoseShape radius (0.006 x the head's scale: under a centimetre)
NZ_ADJUST_CM, NZ_ADJUST_SPEED = 15.0, 20.0  # how far and fast the standing cat leans to touch noses (catnuzzlepose.js moves the head; *guess*)
HEARTS = "/Game/Lunden/Network/Shared/BP_LundenKissHearts"  # the kiss's hearts (kiss_effects.py), as the squirrels' (#2928)
BIRD_TAG = "small-birds:bird"  # small_birds.py: each small bird's and corvid's mesh actor
BIRD_SCAN, BIRD_REFRESH, BIRD_STILL_CM, BIRD_KEEP_CM = 0.5, 5.0, 3.0, 150.0  # s, s, cm a perched bird moves at most between scans, the web's 1.5 m
BIRD_SEEN = 1.0  # s: a bird counts as shown while drawn this recently (Blueprint cannot read another actor's hidden flag)
CHATTER_SOUND = "/Game/Lunden/Generated/OutdoorCats/SW_LundenCatChatter"
THREAT_EVERY = 0.2  # s between a cat's looks for birds to scare (*guess*)
CHASE_CLIP, WALK_CLIP, LOOK_CLIP = 2, 0, 4  # export-outdoor-cats.js CAT_CLIPS (checked in build())
FLEE_TURNS = (0.0, 0.6, -0.6, 1.2, -1.2)  # rad off straight away (outdoorcatbrain.js update 'flee')
VARIABLES = {
    "Cat": ACTOR, "Figure": FIGURE, "Clips": pp.array(ANIMATION), "Sky": ACTOR,
    **DAY_VARS, **{f"{season.capitalize()}{v}{name}": kind for season in SEASONS for v in range(VARIANTS) for name, kind in DAY_VARS.items()},
    "SummerMonths": pp.array(pp.INT), "MaxRain": pp.REAL, "UseSummer": pp.BOOL, "DayLoaded": pp.BOOL,
    "ActiveClip": pp.INT, "Clock": pp.REAL, "Lo": pp.INT, "Hi": pp.INT, "Mid": pp.INT, "Hit": pp.BOOL, "Key": pp.INT,
    "Out": pp.BOOL, "Butterfly": ACTOR, "BfKey": pp.INT, **{name: pp.REAL for name in FLIGHT_VARS},
    "Variant": pp.INT, "LoadedVariant": pp.INT, "Snowing": pp.BOOL, "SnowOut": pp.BOOL, "SnowClock": pp.REAL, "SnowKey": pp.INT,
    "SnowStarts": pp.array(pp.REAL), "SnowEnds": pp.array(pp.REAL), "SeekKey": pp.INT, "SeekNow": pp.BOOL,
    **{name: pp.REAL for name in VISITOR_VARS}, "Social": pp.REAL, "Shy": pp.REAL, "React": pp.BOOL,
    "WalkX0": pp.REAL, "WalkY0": pp.REAL, "WalkCell": pp.REAL, "WalkNx": pp.INT, "WalkNy": pp.INT, "WalkCm": pp.array(pp.INT),
    "WalkJ0": pp.array(pp.INT), "WalkStart": pp.array(pp.INT), "WalkLen": pp.array(pp.INT),
    "State": pp.INT, "StateT": pp.REAL, "ReactT": pp.REAL, "CheckT": pp.REAL, "SeekCool": pp.REAL, "Still": pp.REAL,
    "LastEye": pp.VEC, "Eye": pp.VEC, "Here": pp.VEC, "Dist": pp.REAL, "Dt": pp.REAL, "Yaw": pp.REAL, "AwayUntil": pp.REAL,
    "SchedLoc": pp.VEC, "SchedRot": pp.ROT, "SchedClip": pp.INT, "Target": pp.VEC, "Speed": pp.REAL, "StopCm": pp.REAL,
    "Face": pp.BOOL, "Walking": pp.BOOL, "ClearOk": pp.BOOL, "ClearN": pp.INT, "ClearZ": pp.REAL, "ClearA": pp.VEC, "ClearB": pp.VEC,
    "Ahead": pp.REAL, "Delta": pp.VEC,
    "CatName": pp.STRING, "OrdinaryFigure": pp.INT, "Takes": pp.INT, "Returns": pp.INT,  # #2928: the ordinary cat
    # #2928: a fish (its catch on BP_LundenRiverFishing, -1 none), the cat's traits and voice
    "Curious": pp.REAL, "Lazy": pp.REAL, "Pitch": pp.REAL, "Size": pp.REAL, "DrawCm": pp.REAL,
    "MeowSound": SOUND, "PurrSound": SOUND, "ChewSound": SOUND, "Fishing": ACTOR, "Others": pp.array(ACTOR),
    "FishIndex": pp.INT, "FishOk": pp.BOOL, "FishHeld": pp.BOOL, "FishSpot": pp.VEC, "FishAt": pp.VEC, "FishScale": pp.VEC, "FishT": pp.REAL,
    "FishWait": pp.REAL, "FoodScanT": pp.REAL, "EatT": pp.REAL, "ChewT": pp.REAL, "Best": pp.INT, "BestCm": pp.REAL,
    "BestAt": pp.VEC, "Taken": pp.BOOL, "Chews": pp.INT, "Fed": pp.INT, "Meows": pp.INT,
    # #2928: found (cat.onFound on becoming the ordinary cat) and the hunt (src/outdoorcathunt.js)
    "Breed": pp.STRING, "CoatLabel": pp.STRING, "DiscoveryId": pp.STRING, "Rare": pp.BOOL, "Found": pp.BOOL, "FoundBadges": pp.INT, "LastSaid": pp.STRING, "HuntIndex": pp.INT, "HuntBits": pp.array(pp.INT),
    "HuntTotal": pp.INT, "HuntSpan": pp.INT, "HuntMaxLevel": pp.INT, "NearCm": pp.REAL, "HuntSeen": pp.BOOL,
    "HuntValue": pp.INT,
    "HuntMask": pp.INT, "HuntCount": pp.INT, "Sightings": pp.INT, "SeenNow": pp.BOOL,
    # #2928: the fade (outdoorcats.js c.alpha over OUTDOOR_CATS.fade s; cat_fade.py's M_LundenCatFade on the figure's slots)
    "Alpha": pp.REAL, "FadeSeconds": pp.REAL, "FadeMaterial": BP.get_object_reference_type(u.MaterialInterface.static_class()),
    "FadeOn": pp.BOOL, "FadeKept": pp.array(BP.get_object_reference_type(u.MaterialInterface.static_class())), "FadeNow": pp.REAL,
    "Fades": pp.INT,
    # #2928: nuzzling (src/catnuzzle.js): the pair's lead scans its Peers (the later cats), both walk to the meeting goals
    **{name: pp.REAL for name in NUZZLE_VARS}, "Peers": pp.array(ACTOR), "Area": pp.STRING, "NoseBone": pp.NAME, "Partner": ACTOR,
    "NzLead": pp.BOOL, "NzOk": pp.BOOL, "NzAt": pp.VEC, "NzGoal": pp.VEC, "NzYaw": pp.REAL, "NzPoint": pp.VEC, "NzDir": pp.VEC,
    "NzAge": pp.REAL, "NzContact": pp.REAL, "NzBurst": pp.BOOL, "NzArrived": pp.BOOL, "NzScanT": pp.REAL, "NzCoolUntil": pp.REAL,
    "NzAdjust": pp.REAL, "NzHearts": ACTOR, "NzD": pp.REAL, "NzU": pp.VEC, "NzGoalB": pp.VEC, "NzYawB": pp.REAL, "Nuzzles": pp.INT,
    "NzNoseGap": pp.REAL, "Me": ACTOR, "NzRa": pp.REAL, "NzRb": pp.REAL,
    # #2928: chattering at a perched bird (outdoorcatbrain.js 'chatter', outdoorcatprey.js pickPerched / chatterAt)
    **{name: pp.REAL for name in CHATTER_VARS}, "ChatSecsMin": pp.REAL, "ChatSecsMax": pp.REAL, "Birds": pp.array(ACTOR),
    "BirdLast": pp.array(pp.VEC), "BirdsT": pp.REAL, "ChatScanT": pp.REAL, "ChatCool": pp.REAL, "ChatWant": pp.BOOL,
    "WasWalking": pp.BOOL, "ChatBird": ACTOR, "ChatSpot": pp.VEC, "ChatSecs": pp.REAL, "ChatN": pp.INT, "ChatBest": pp.REAL,
    "ChatterSound": SOUND, "Chatters": pp.INT, "Chats": pp.INT, "Stops": pp.INT, "ChatPick": pp.INT, "BirdStill": pp.BOOL,
    # #2928: the hunt (outdoorcatbrain.js 'prey' / 'leap'): the prey (a squirrel's animal or a small bird's mesh; its loop)
    **{name: pp.REAL for name in PREY_VARS}, "Stalking": pp.BOOL, "PreyCool": pp.REAL, "PreyRefreshT": pp.REAL,
    "Squirrels": pp.array(ACTOR), "BirdLoops": pp.array(ACTOR), "PreyCand": ACTOR, "PreyCandLoop": ACTOR, "PreyCandKind": pp.INT,
    "PreyActor": ACTOR, "PreyLoop": ACTOR, "PreyKind": pp.INT, "PreySpot": pp.VEC, "PreyAt": pp.VEC, "PreyOk": pp.BOOL,
    "PreyBest": pp.REAL, "PreyFound": pp.BOOL, "PreyWait": pp.REAL, "LeapAim": pp.VEC, "LeapFrom": pp.VEC, "LeapTo": pp.VEC,
    "LeapYaw": pp.REAL, "Hunts": pp.INT, "Leaps": pp.INT, "PreyFlushes": pp.INT,
    # #2344: the bird flocks the cat scares while it is out
    "Flocks": pp.array(ACTOR), "ThreatT": pp.REAL, "ThreatK": pp.REAL,
}
FUNCTIONS = ("LoadDay", "UpdateWeather", "FindKey", "AdvanceDay", "FindBfKey", "AdvanceButterfly", "FindSnowKey", "SnowCheck",
             "FindSeekKey", "SeekCheck", "GroundAt", "Clear", "SetState", "SetClip", "GoAway", "ReactTo", "FleeAim", "Step",
             "Settle", "Move", "Behave", "TryTake", "Bound", "Visitor",
             "Say", "CountStat", "CountCat", "FindFishing", "Meow", "FaceTo", "FoundBadge", "SeeOwn", "FishFree", "TakenByOther", "LetGo", "Feed",
             "FoodBehave", "InView", "HuntFind", "SightOwn", "FadeTo", "ClearFade", "Fade",
             "NoseAt", "NzAvailable", "NzInfo", "NzJoin", "NzLeave", "NzStop", "NzScanPairs", "NzHeartsBurst", "NzBehave", "ChatScan", "ChatBehave",
             "PreyConsider", "PreyScan", "PreyCheck", "FlushPrey", "StartLeap", "PreyBehave", "BirdThreat")
BUTTERFLY_PHASE = 2.399  # rad between one cat's butterfly and the next (the web's wings follow each cat's own clock)
SEARCH_STEPS = 18  # 2^18 keys: far above the densest baked day


def op(g, name, **args):
    return g.op(name, **args)


def load_day(bp):
    """LoadDay: the active day's arrays become the season's day of today's variant (a copy, only when either changes)."""
    g, _ = pp.function(bp, "LoadDay")
    chains = []
    for s, season in enumerate(SEASONS):
        chain = g if s == 0 else g.fork(spring, 300 + 900 * s)
        if s == 0:
            spring = chain.branch(chain.get("UseSummer"))
        for v in range(VARIANTS):
            c = chain if v == 0 else chain.fork(other, 300 + 900 * s + 300 * v)
            if v < VARIANTS - 1:
                other = c.branch(op(c, "EqualEqual_IntInt", A=c.get("Variant"), B=v))
            for name in DAY_VARS:
                c.set(name, c.get(f"{season.capitalize()}{v}{name}"))
            chains.append(c)
    for chain in chains:
        chain.set("DayLoaded", True)
        chain.set("LoadedVariant", chain.get("Variant"))
        chain.set("ActiveClip", -1)
        chain.set("State", op(chain, "SelectInt", A=STATES["bound"], B=STATES["route"], bPickA=is_state(chain, "bound")))  # (#2928)


def weather_graph(bp, sky_class):
    """UpdateWeather (every second): the season's day, and out only when dry and no snow lies (outdoorcats.js isOut)."""
    g, _ = pp.function(bp, "UpdateWeather")
    find = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.set("Sky", find)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    # #2928: today's variant (day of the year mod VARIANTS) and the snow day's windows
    date = g.pure("KismetMathLibrary:MakeDateTime", Year=g.get("Year", SKY, sky), Month=g.get("Month", SKY, sky),
                  Day=g.get("Day", SKY, sky), Hour=0, Minute=0, Second=0, Millisecond=0)
    g.set("Variant", op(g, "Percent_IntInt", A=g.pure("KismetMathLibrary:GetDayOfYear", A=date), B=VARIANTS))
    snow = g.pure("KismetMaterialLibrary:GetScalarParameterValue",
                  Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1], ParameterName="SnowLies")
    g.set("Snowing", op(g, "GreaterEqual_DoubleDouble", A=snow, B=0.5))
    g.set("SnowClock", op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=g.get("Variant")), B=86400.0),
                          B=op(g, "Multiply_DoubleDouble", A=op(g, "FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999), B=3600.0)))
    g.run(ME + "SnowCheck")
    summer = op(g, "BooleanAND", A=g.pure(ARRAY + "Array_Contains", TargetArray=g.get("SummerMonths"), ItemToFind=g.get("Month", SKY, sky)),
                B=op(g, "Not_PreBool", A=g.get("Snowing")))
    changed = op(g, "BooleanOR", A=op(g, "BooleanOR", A=op(g, "Not_PreBool", A=g.get("DayLoaded")),
                                      B=op(g, "NotEqual_BoolBool", A=summer, B=g.get("UseSummer"))),
                 B=op(g, "NotEqual_IntInt", A=g.get("Variant"), B=g.get("LoadedVariant")))
    dry = op(g, "LessEqual_DoubleDouble", A=g.get("Rain", SKY, sky), B=g.get("MaxRain"))
    g.set("Out", op(g, "BooleanAND", A=dry, B=op(g, "BooleanOR", A=op(g, "Not_PreBool", A=g.get("Snowing")), B=g.get("SnowOut"))))
    # (#2928: Fade shows and hides the cat from Out and its state, fading as the web's c.alpha)
    g.branch(changed)
    g.set("UseSummer", summer)
    g.run(ME + "LoadDay")


def window_check(bp, name, finder, starts, ends, clock, result, closed):
    """`result` = the clock is inside one of the windows (starts[i] ... ends[i], time-ordered; false when there are none)."""
    g, _ = pp.function(bp, name)
    g.set(result, False)
    g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get(starts)), B=0))
    g.run(ME + finder)
    key = g.get(finder.replace("Find", ""))
    upper = op(g, "LessEqual_DoubleDouble" if closed else "Less_DoubleDouble", A=g.get(clock), B=g.item(g.get(ends), key))
    g.set(result, op(g, "BooleanAND", A=op(g, "GreaterEqual_DoubleDouble", A=g.get(clock), B=g.item(g.get(starts), g.get(finder.replace("Find", "")))),
                     B=upper))


def find_key(bp, name="FindKey", times="Times", result="Key", clock="Clock"):
    """FindKey: Key = the last key whose time is at most Clock (fixed-step binary search, no branch inside the loop)."""
    g, _ = pp.function(bp, name)
    count = g.pure(ARRAY + "Array_Length", TargetArray=g.get(times))
    g.set("Lo", 0)
    g.set("Hi", op(g, "Max", A=0, B=op(g, "Subtract_IntInt", A=count, B=1)))
    _, done = g.count(1, SEARCH_STEPS)
    g.set("Mid", op(g, "Divide_IntInt", A=op(g, "Add_IntInt", A=op(g, "Add_IntInt", A=g.get("Lo"), B=g.get("Hi")), B=1), B=2))
    g.set("Hit", op(g, "LessEqual_DoubleDouble", A=g.item(g.get(times), g.get("Mid")), B=g.get(clock)))
    g.set("Lo", op(g, "SelectInt", A=g.get("Mid"), B=g.get("Lo"), bPickA=g.get("Hit")))
    g.set("Hi", op(g, "SelectInt", A=g.get("Hi"), B=op(g, "Subtract_IntInt", A=g.get("Mid"), B=1), bPickA=g.get("Hit")))
    end = g.fork(done, 400)
    end.set(result, end.get("Lo"))


def butterfly_graph(bp):
    """AdvanceButterfly (after AdvanceDay, on its Clock): the butterfly of the chase whose stretch holds the clock, by
    export-outdoor-cats.js flightAt (the ellipse about its centre, the height with its wobble and its rise before and
    after, heading along the ellipse), shown; hidden when no chase has it about or the cat is in (rain, snow)."""
    g, _ = pp.function(bp, "AdvanceButterfly")
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Butterfly")))
    hide = [g.branch(g.get("Out")), g.branch(op(g, "EqualEqual_IntInt", A=g.get("State"), B=STATES["route"])),
            g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("BfStarts")), B=0))]
    g.run(ME + "FindBfKey")
    key, clock = g.get("BfKey"), g.get("Clock")
    hide.append(g.branch(op(g, "GreaterEqual_DoubleDouble", A=clock, B=g.item(g.get("BfStarts"), key))))
    hide.append(g.branch(op(g, "LessEqual_DoubleDouble", A=clock, B=g.item(g.get("BfEnds"), key))))
    add = lambda a, b: op(g, "Add_DoubleDouble", A=a, B=b)
    mul = lambda a, b: op(g, "Multiply_DoubleDouble", A=a, B=b)
    sub = lambda a, b: op(g, "Subtract_DoubleDouble", A=a, B=b)
    part = lambda v, axis: g.pure("KismetMathLibrary:BreakVector", InVec=v, result=axis)
    t0, t1 = g.item(g.get("BfT0s"), key), g.item(g.get("BfT1s"), key)
    t = sub(op(g, "FClamp", Value=clock, Min=t0, Max=t1), t0)
    centre, amp, rate = (g.item(g.get(name), key) for name in ("BfCentres", "BfAmps", "BfRates"))
    wx, wy = mul(part(rate, "X"), t), mul(part(rate, "Y"), t)
    x = add(part(centre, "X"), mul(part(amp, "X"), op(g, "Sin", A=wx)))
    y = add(part(centre, "Y"), mul(part(amp, "Y"), op(g, "Sin", A=wy)))
    z = add(add(part(centre, "Z"), g.get("BfBase")),
            add(add(mul(g.get("BfLift"), op(g, "Sin", A=add(mul(t, g.get("BfRate")), part(rate, "Z")))),
                    mul(g.get("BfWobble"), op(g, "Sin", A=mul(t, g.get("BfWobbleRate"))))),
                add(mul(g.get("BfRiseIn"), op(g, "FMax", A=sub(t0, clock), B=0.0)),
                    mul(g.get("BfRiseOut"), op(g, "FMax", A=sub(clock, t1), B=0.0)))))
    # its heading: along the ellipse (outdoorcats.js turns bfMesh along its step), the mesh's front toward +X
    yaw = g.pure("KismetMathLibrary:DegAtan2", Y=mul(mul(part(amp, "Y"), part(rate, "Y")), op(g, "Cos", A=wy)),
                 X=mul(mul(part(amp, "X"), part(rate, "X")), op(g, "Cos", A=wx)))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Butterfly"), NewLocation=op(g, "MakeVector", X=x, Y=y, Z=z),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw), bSweep=False, bTeleport=True)
    g.run("Actor:SetActorHiddenInGame", g.get("Butterfly"), bNewHidden=False)
    for i, pin in enumerate(hide):
        g.fork(pin, 500 + 150 * i).run("Actor:SetActorHiddenInGame", g.get("Butterfly"), bNewHidden=True)


def advance_graph(bp, sky_class):
    """AdvanceDay: the pose at the sky's hour between the key and the next one, and the key's clip."""
    g, _ = pp.function(bp, "AdvanceDay")
    g.branch(op(g, "BooleanAND", A=g.get("DayLoaded"), B=g.get("Out")))
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=g.get("Sky")))
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    hour = op(g, "FClamp", Value=g.get("Hour", SKY, sky), Min=0.0, Max=23.9999)
    g.set("Clock", op(g, "Multiply_DoubleDouble", A=hour, B=3600.0))
    g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1))
    g.run(ME + "FindKey")
    last = op(g, "Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times")), B=1)
    key = g.get("Key")
    after = op(g, "Min", A=op(g, "Add_IntInt", A=key, B=1), B=last)
    times = g.get("Times")
    t0 = g.item(times, key)
    span = op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.item(times, after), B=t0), B=0.001)
    alpha = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=g.get("Clock"), B=t0), B=span),
               Min=0.0, Max=1.0)
    positions, rotations = g.get("Positions"), g.get("Rotations")
    where = op(g, "VLerp", A=g.item(positions, key), B=g.item(positions, after), Alpha=alpha)
    turn = op(g, "RLerp", A=g.item(rotations, key), B=g.item(rotations, after), Alpha=alpha, bShortestPath=True)
    # #2928: the scheduled pose; shown only while the visitor layer leaves the cat on its day (route)
    g.set("SchedLoc", where)
    g.set("SchedRot", turn)
    g.set("SchedClip", g.item(g.get("ClipIds"), g.get("Key")))
    g.branch(op(g, "EqualEqual_IntInt", A=g.get("State"), B=STATES["route"]))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=g.get("SchedLoc"), NewRotation=g.get("SchedRot"),
          bSweep=False, bTeleport=True)
    g.run(ME + "SetClip", Id=g.get("SchedClip"))


def set_clip(bp):
    """SetClip(Id): play clip Id looping when it is not the one playing."""
    g, p = pp.function(bp, "SetClip", [("Id", pp.INT)])
    g.branch(op(g, "NotEqual_IntInt", A=p["Id"], B=g.get("ActiveClip")))
    g.set("ActiveClip", p["Id"])
    g.run("SkeletalMeshComponent:PlayAnimation", g.get("Figure"),
          NewAnimToPlay=g.item(g.get("Clips"), g.get("ActiveClip")), bLooping=True)
    g.run("SkeletalMeshComponent:SetPlayRate", g.get("Figure"), Rate=1.0)


# --- #2928: the visitor layer (outdoorcatbrain.js update) ------------------------------------------------------------------

def is_state(g, name):
    return op(g, "EqualEqual_IntInt", A=g.get("State"), B=STATES[name])


def ground_at(bp):
    """GroundAt(P) -> Cm: the walk grid's ground (Unreal Z) in P's cell, WalkBlocked outside the grid, outside its row's
    kept span or where a cat may not walk (export-outdoor-cats.js walkGrid)."""
    g, p = pp.function(bp, "GroundAt", [("P", pp.VEC)], [("Cm", pp.REAL)], pure=True)
    part = lambda axis: g.pure("KismetMathLibrary:BreakVector", InVec=p["P"], result=axis)
    ix = op(g, "Round", A=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=part("X"), B=g.get("WalkX0")), B=g.get("WalkCell")))
    iy = op(g, "Round", A=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=part("Y"), B=g.get("WalkY0")), B=g.get("WalkCell")))
    nx = g.get("WalkNx")
    row = op(g, "Clamp", Value=ix, Min=0, Max=op(g, "Subtract_IntInt", A=nx, B=1))
    j = op(g, "Subtract_IntInt", A=iy, B=g.item(g.get("WalkJ0"), row))
    inside = op(g, "BooleanAND", A=op(g, "BooleanAND", A=op(g, "GreaterEqual_IntInt", A=ix, B=0), B=op(g, "Less_IntInt", A=ix, B=nx)),
                B=op(g, "BooleanAND", A=op(g, "GreaterEqual_IntInt", A=j, B=0), B=op(g, "Less_IntInt", A=j, B=g.item(g.get("WalkLen"), row))))
    last = op(g, "Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("WalkCm")), B=1)
    index = op(g, "Clamp", Value=op(g, "Add_IntInt", A=g.item(g.get("WalkStart"), row), B=j), Min=0, Max=last)
    cell = op(g, "Conv_IntToDouble", InInt=g.item(g.get("WalkCm"), index))
    g.ret(Cm=op(g, "SelectFloat", A=cell, B=g.get("WalkBlocked"), bPickA=inside))


def ground(g, point):
    return g.pure(ME + "GroundAt", result="Cm", P=point)


def clear(bp):
    """Clear(A, B) -> ClearOk: outdoorcats.js clearWay on the walk grid: every WalkCell step from A to B walkable, none
    rising or dropping more than MaxStepCm from the one before."""
    g, p = pp.function(bp, "Clear", [("A", pp.VEC), ("B", pp.VEC)])
    g.set("ClearA", p["A"])
    g.set("ClearB", p["B"])
    g.set("ClearOk", True)
    length = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("ClearB"), B=g.get("ClearA")))
    g.set("ClearN", op(g, "Max", A=1, B=op(g, "FCeil", A=op(g, "Divide_DoubleDouble", A=length, B=g.get("WalkCell")))))
    g.set("ClearZ", ground(g, g.get("ClearA")))
    k, done = g.count(1, g.get("ClearN"))
    at = op(g, "VLerp", A=g.get("ClearA"), B=g.get("ClearB"),
            Alpha=op(g, "Divide_DoubleDouble", A=op(g, "Conv_IntToDouble", InInt=k), B=op(g, "Conv_IntToDouble", InInt=g.get("ClearN"))))
    here = ground(g, at)
    bad = op(g, "BooleanOR", A=op(g, "EqualEqual_DoubleDouble", A=here, B=g.get("WalkBlocked")),
             B=op(g, "Greater_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=here, B=g.get("ClearZ"))), B=g.get("MaxStepCm")))
    g.set("ClearOk", op(g, "BooleanAND", A=g.get("ClearOk"), B=op(g, "Not_PreBool", A=bad)))
    g.set("ClearZ", ground(g, at))
    g.fork(done, 400)


def set_state(bp):
    """SetState(New): outdoorcatbrain.js set (the state's clocks restart); leaving the day keeps the cat's heading."""
    g, p = pp.function(bp, "SetState", [("New", pp.INT)])
    leaving = g.branch(is_state(g, "route"))
    g.set("Yaw", g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", g.get("Cat")), result="Yaw"))
    g.set("Here", g.pure("Actor:K2_GetActorLocation", g.get("Cat")))
    rest = g.fork(leaving, 300)
    for chain in (g, rest):
        chain.set("State", p["New"])
        chain.set("StateT", 0.0)
        chain.set("CheckT", 0.0)


def go_away(bp):
    """GoAway: lost (a blocked or too long way home): hidden for AwaySeconds, then back on its day (outdoorcats.js 'away')."""
    g, _ = pp.function(bp, "GoAway")
    g.run(ME + "SetState", New=STATES["away"])
    g.set("AwayUntil", op(g, "Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("AwaySeconds")))
    g.run("Actor:SetActorHiddenInGame", g.get("Cat"), bNewHidden=True)
    g.set("Alpha", 0.0)


def face_yaw(g, delta):
    """The actor yaw facing along `delta` (export-outdoor-cats.js: webRotationYToUnrealYaw(atan2(dx, dz)) - 90)."""
    part = lambda axis: g.pure("KismetMathLibrary:BreakVector", InVec=delta, result=axis)
    return op(g, "Multiply_DoubleDouble", A=g.pure("KismetMathLibrary:DegAtan2", Y=part("X"), X=part("Y")), B=-1.0)


def react(bp):
    """React (every ReactEvery s, on its day or on its way home, on the ground, not chasing its butterfly): a shy cat flees
    a visitor who is near and moving, any cat notices one within NoticeCm, a social one walks up to one within its seek
    range on a clear way (the full range during a stop the brain gave to company, SeekShare of it otherwise)."""
    g, _ = pp.function(bp, "ReactTo")
    g.branch(op(g, "BooleanOR", A=is_state(g, "route"), B=is_state(g, "home")))
    g.set("ReactT", op(g, "Subtract_DoubleDouble", A=g.get("ReactT"), B=g.get("Dt")))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("ReactT"), B=0.0))
    g.set("ReactT", g.get("ReactEvery"))
    here = g.get("Here")
    below = ground(g, here)
    g.branch(op(g, "NotEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")))
    z = g.pure("KismetMathLibrary:BreakVector", InVec=g.get("Here"), result="Z")
    g.branch(op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z, B=ground(g, g.get("Here")))), B=10.0))
    g.branch(op(g, "Not_PreBool", A=op(g, "BooleanAND", A=is_state(g, "route"),
                                        B=op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=CHASE_CLIP))))
    shy = op(g, "BooleanAND", A=op(g, "Greater_DoubleDouble", A=g.get("Shy"), B=0.5),
             B=op(g, "BooleanAND", A=op(g, "Less_DoubleDouble", A=g.get("Dist"), B=g.get("ShyRangeCm")),
                  B=op(g, "Less_DoubleDouble", A=g.get("Still"), B=g.get("ShyCalm"))))
    calm = g.branch(shy)
    g.run(ME + "SetState", New=STATES["flee"])
    n = g.fork(calm, 400)
    far = n.branch(op(n, "Less_DoubleDouble", A=n.get("Dist"), B=n.get("NoticeCm")))
    n.run(ME + "SetState", New=STATES["notice"])
    s = n.fork(far, 700)
    s.run(ME + "SeekCheck")
    seek_range = op(s, "Multiply_DoubleDouble", A=op(s, "Multiply_DoubleDouble", A=s.get("SeekRangeCm"), B=s.get("Social")),
                    B=op(s, "SelectFloat", A=1.0, B=s.get("SeekShare"), bPickA=s.get("SeekNow")))
    s.branch(op(s, "Greater_DoubleDouble", A=seek_range, B=s.get("NoticeCm")))
    seek_range = op(s, "Multiply_DoubleDouble", A=op(s, "Multiply_DoubleDouble", A=s.get("SeekRangeCm"), B=s.get("Social")),
                    B=op(s, "SelectFloat", A=1.0, B=s.get("SeekShare"), bPickA=s.get("SeekNow")))
    s.branch(op(s, "Less_DoubleDouble", A=s.get("Dist"), B=seek_range))
    s.branch(op(s, "LessEqual_DoubleDouble", A=s.get("SeekCool"), B=0.0))
    s.run(ME + "Clear", A=s.get("Here"), B=s.get("Eye"))
    s.branch(s.get("ClearOk"))
    s.run(ME + "SetState", New=STATES["seek"])


def flee_aim(bp):
    """FleeAim: FleeStepCm straight away from the visitor or turned a little, the first step that stays within ReachCm of
    its scheduled place on a clear way; none: cornered, it sits and watches."""
    g, _ = pp.function(bp, "FleeAim")
    chain = g
    for i, turn in enumerate(FLEE_TURNS):
        c = chain
        away = op(c, "Subtract_VectorVector", A=c.get("Here"), B=c.get("Eye"))
        heading = op(c, "Add_DoubleDouble", A=c.pure("KismetMathLibrary:DegAtan2", Y=c.pure("KismetMathLibrary:BreakVector", InVec=away, result="Y"),
                                                    X=c.pure("KismetMathLibrary:BreakVector", InVec=away, result="X")), B=turn * 57.29578)
        step = op(c, "MakeVector", X=op(c, "Multiply_DoubleDouble", A=c.get("FleeStepCm"), B=op(c, "DegCos", A=heading)),
                  Y=op(c, "Multiply_DoubleDouble", A=c.get("FleeStepCm"), B=op(c, "DegSin", A=heading)), Z=0.0)
        c.set("Target", op(c, "Add_VectorVector", A=c.get("Here"), B=step))
        c.run(ME + "Clear", A=c.get("Here"), B=c.get("Target"))
        within = op(c, "Less_DoubleDouble", A=op(c, "VSizeXY", A=op(c, "Subtract_VectorVector", A=c.get("Target"), B=c.get("SchedLoc"))),
                    B=c.get("ReachCm"))
        no = c.branch(op(c, "BooleanAND", A=c.get("ClearOk"), B=within))
        c.set("Speed", c.get("FleeSpeedCm"))
        chain = c.fork(no, 400 + 300 * i)
    chain.set("Target", chain.get("Here"))
    chain.set("Face", True)


def step_graph(bp):
    """Step: walk toward Target at Speed, StopCm short, on the walk grid's ground, turning toward the way it goes."""
    g, _ = pp.function(bp, "Step")
    go = op(g, "FMin", A=g.get("Ahead"), B=op(g, "Multiply_DoubleDouble", A=g.get("Speed"), B=g.get("Dt")))
    way = g.pure("KismetMathLibrary:Normal", A=g.get("Delta"), Tolerance=0.0001)
    g.set("Here", op(g, "Add_VectorVector", A=g.get("Here"), B=op(g, "Multiply_VectorFloat", A=way, B=go)))
    z = ground(g, g.get("Here"))
    flat = lambda axis: g.pure("KismetMathLibrary:BreakVector", InVec=g.get("Here"), result=axis)
    g.set("Here", op(g, "MakeVector", X=flat("X"), Y=flat("Y"),
                     Z=op(g, "SelectFloat", A=flat("Z"), B=z, bPickA=op(g, "EqualEqual_DoubleDouble", A=z, B=g.get("WalkBlocked")))))
    g.set("Yaw", g.pure("KismetMathLibrary:FixedTurn", InCurrent=g.get("Yaw"), InDesired=face_yaw(g, g.get("Delta")),
                        InDeltaRate=op(g, "Multiply_DoubleDouble", A=g.get("Dt"), B=343.77)))  # (6 rad/s)
    g.set("Walking", True)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=g.get("Here"),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Yaw")), bSweep=False, bTeleport=True)
    g.run(ME + "SetClip", Id=op(g, "SelectInt", A=CREEP_CLIP, B=WALK_CLIP, bPickA=is_state(g, "prey")))  # (#2928: it creeps on prey)


def settle(bp):
    """Settle: standing, it looks about, and turns to the visitor when it watches them or came to them."""
    g, _ = pp.function(bp, "Settle")
    g.run(ME + "SetClip", Id=op(g, "SelectInt", A=CROUCH_CLIP, B=LOOK_CLIP, bPickA=is_state(g, "prey")))  # (#2928, #3097: crouched at prey, wiggling)
    g.branch(op(g, "BooleanOR", A=g.get("Face"), B=op(g, "BooleanOR", A=is_state(g, "seek"), B=is_state(g, "follow"))))
    g.set("Yaw", g.pure("KismetMathLibrary:FixedTurn", InCurrent=g.get("Yaw"),
                        InDesired=face_yaw(g, op(g, "Subtract_VectorVector", A=g.get("Eye"), B=g.get("Here"))),
                        InDeltaRate=op(g, "Multiply_DoubleDouble", A=g.get("Dt"), B=171.89)))  # (3 rad/s)
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=g.get("Here"),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Yaw")), bSweep=False, bTeleport=True)


def move(bp):
    """Move: the walk of outdoorcatbrain.js update's tail: toward Target, the way ahead checked every CheckEvery s while it
    seeks or flees (blocked: a fleeing cat is cornered, any other goes home); otherwise it settles."""
    g, _ = pp.function(bp, "Move")
    g.set("Walking", False)
    delta = op(g, "Subtract_VectorVector", A=g.get("Target"), B=g.get("Here"))
    g.set("Delta", op(g, "MakeVector", X=g.pure("KismetMathLibrary:BreakVector", InVec=delta, result="X"),
                      Y=g.pure("KismetMathLibrary:BreakVector", InVec=delta, result="Y"), Z=0.0))
    g.set("Ahead", op(g, "Subtract_DoubleDouble", A=op(g, "VSizeXY", A=g.get("Delta")), B=g.get("StopCm")))
    still = g.branch(op(g, "BooleanAND", A=op(g, "Greater_DoubleDouble", A=g.get("Speed"), B=0.0),
                        B=op(g, "BooleanAND", A=op(g, "Greater_DoubleDouble", A=g.get("Ahead"), B=5.0),
                             B=op(g, "Not_PreBool", A=is_state(g, "notice")))))
    g.fork(still, 900).run(ME + "Settle")
    homeward = g.branch(op(g, "Not_PreBool", A=is_state(g, "home")))
    g.fork(homeward, 1200).run(ME + "Step")
    g.set("CheckT", op(g, "Subtract_DoubleDouble", A=g.get("CheckT"), B=g.get("Dt")))
    later = g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("CheckT"), B=0.0))
    g.fork(later, 1500).run(ME + "Step")
    g.set("CheckT", g.get("CheckEvery"))
    ahead = op(g, "Add_VectorVector", A=g.get("Here"), B=op(g, "Multiply_VectorFloat",
                                                              A=g.pure("KismetMathLibrary:Normal", A=g.get("Delta"), Tolerance=0.0001),
                                                              B=op(g, "FMin", A=g.get("Ahead"), B=150.0)))
    g.run(ME + "Clear", A=g.get("Here"), B=ahead)
    blocked = g.branch(g.get("ClearOk"))
    g.run(ME + "Step")
    b = g.fork(blocked, 1800)
    fleeing = is_state(b, "flee")
    b.set("Face", fleeing)
    b.run(ME + "SetState", New=op(b, "SelectInt", A=STATES["flee"], B=STATES["home"], bPickA=is_state(b, "flee")))
    b.run(ME + "Settle")


def behave(bp):
    """Behave: the state's aim (outdoorcatbrain.js update's switch), then Move."""
    g, _ = pp.function(bp, "Behave")
    g.set("Speed", 0.0)
    g.set("StopCm", 0.0)
    g.set("Face", False)
    g.set("Target", g.get("Here"))
    # #2928: nuzzling (NzBehave) and chattering at a bird (ChatBehave)
    rest = g.branch(is_state(g, "social"))
    g.run(ME + "NzBehave")
    g = g.fork(rest, 60)
    rest = g.branch(is_state(g, "chatter"))
    g.run(ME + "ChatBehave")
    g = g.fork(rest, 100)
    rest = g.branch(either(g, is_state(g, "prey"), is_state(g, "leap")))  # #2928: the hunt (PreyBehave)
    g.run(ME + "PreyBehave")
    g = g.fork(rest, 125)
    # #2928: a fish (FoodBehave)
    rest = g.branch(op(g, "BooleanOR", A=is_state(g, "food"), B=is_state(g, "eat")))
    g.run(ME + "FoodBehave")
    g = g.fork(rest, 150)
    flat = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("Eye"), B=g.get("Here")))
    # notice: it watches; the visitor walks off, or it is not taken up for NoticeFor s: home (and no seeking for a while)
    other = g.branch(is_state(g, "notice"))
    g.set("Face", True)
    stays = g.branch(op(g, "Greater_DoubleDouble", A=g.get("Dist"), B=op(g, "Add_DoubleDouble", A=g.get("NoticeCm"), B=150.0)))
    g.set("SeekCool", g.get("NoticeCool"))
    g.run(ME + "SetState", New=STATES["home"])
    g.run(ME + "Move")
    w = g.fork(stays, 300)
    bored = w.branch(op(w, "Greater_DoubleDouble", A=w.get("StateT"), B=w.get("NoticeFor")))
    w.set("SeekCool", w.get("IdleCool"))
    w.run(ME + "SetState", New=STATES["home"])
    w.run(ME + "Move")
    w.fork(bored, 600).run(ME + "Move")
    # seek: up to SeekStopCm of the visitor, then it notices them; too far: home
    s = g.fork(other, 900)
    other = s.branch(is_state(s, "seek"))
    near = s.branch(op(s, "Greater_DoubleDouble", A=s.get("Dist"),
                       B=op(s, "Add_DoubleDouble", A=op(s, "Multiply_DoubleDouble", A=s.get("SeekRangeCm"), B=s.get("Social")), B=300.0)))
    s.set("SeekCool", s.get("NoticeCool"))
    s.run(ME + "SetState", New=STATES["home"])
    s.run(ME + "Move")
    t = s.fork(near, 1200)
    t.set("Target", t.get("Eye"))
    t.set("StopCm", t.get("SeekStopCm"))
    t.set("Speed", t.get("SeekSpeedCm"))
    flat = op(t, "VSizeXY", A=op(t, "Subtract_VectorVector", A=t.get("Eye"), B=t.get("Here")))
    there = t.branch(op(t, "LessEqual_DoubleDouble", A=flat, B=op(t, "Add_DoubleDouble", A=t.get("SeekStopCm"), B=15.0)))
    t.run(ME + "SetState", New=STATES["notice"])
    t.run(ME + "Move")
    t.fork(there, 1500).run(ME + "Move")
    # flee: out of range home; the visitor stands still long enough: it notices them; else a step away
    f = s.fork(other, 1800)
    other = f.branch(is_state(f, "flee"))
    near = f.branch(op(f, "Greater_DoubleDouble", A=f.get("Dist"), B=op(f, "Add_DoubleDouble", A=f.get("ShyRangeCm"), B=200.0)))
    f.run(ME + "SetState", New=STATES["home"])
    f.run(ME + "Move")
    h = f.fork(near, 2100)
    moving = h.branch(op(h, "GreaterEqual_DoubleDouble", A=h.get("Still"), B=h.get("ShyCalm")))
    h.run(ME + "SetState", New=STATES["notice"])
    h.run(ME + "Move")
    a = h.fork(moving, 2400)
    a.run(ME + "FleeAim")
    a.run(ME + "Move")
    # home: back to the scheduled place (waiting under it when the day has the cat up); lost on a long or blocked way
    # #2928 follow: after being the ordinary cat a social one walks after the visitor for FollowTime s, FollowStopCm short
    w = f.fork(other, 2700)
    other = w.branch(is_state(w, "follow"))
    done = w.branch(op(w, "BooleanAND", A=op(w, "LessEqual_DoubleDouble", A=w.get("StateT"), B=w.get("FollowTime")),
                       B=op(w, "LessEqual_DoubleDouble", A=w.get("Dist"), B=w.get("FollowGiveUpCm"))))
    w.set("Target", w.get("Eye"))
    w.set("StopCm", w.get("FollowStopCm"))
    w.set("Speed", w.get("SeekSpeedCm"))
    w.run(ME + "Move")
    q = w.fork(done, 2850)
    q.set("SeekCool", q.get("FollowCool"))
    q.run(ME + "SetState", New=STATES["home"])
    q.run(ME + "Move")
    o = w.fork(other, 2950)
    o.branch(is_state(o, "home"))
    o.set("Target", o.get("SchedLoc"))
    o.set("Speed", o.get("ReturnSpeedCm"))
    gap = op(o, "VSizeXY", A=op(o, "Subtract_VectorVector", A=o.get("SchedLoc"), B=o.get("Here")))
    walking = o.branch(op(o, "Less_DoubleDouble", A=gap, B=25.0))
    z = o.pure("KismetMathLibrary:BreakVector", InVec=o.get("SchedLoc"), result="Z")
    up = o.branch(op(o, "Less_DoubleDouble", A=op(o, "Abs", A=op(o, "Subtract_DoubleDouble", A=z, B=ground(o, o.get("SchedLoc")))), B=10.0))
    o.run(ME + "SetState", New=STATES["route"])
    u2 = o.fork(up, 3000)
    u2.set("Speed", 0.0)
    u2.run(ME + "Move")
    m = o.fork(walking, 3300)
    m.set("CheckT", op(m, "Subtract_DoubleDouble", A=m.get("CheckT"), B=m.get("Dt")))
    later = m.branch(op(m, "LessEqual_DoubleDouble", A=m.get("CheckT"), B=0.0))
    m.set("CheckT", m.get("CheckEvery"))
    m.run(ME + "Clear", A=m.get("Here"), B=m.get("SchedLoc"))
    gap = op(m, "VSizeXY", A=op(m, "Subtract_VectorVector", A=m.get("SchedLoc"), B=m.get("Here")))
    lost = m.branch(op(m, "BooleanAND", A=m.get("ClearOk"), B=op(m, "LessEqual_DoubleDouble", A=gap, B=m.get("MaxReturnCm"))))
    m.run(ME + "Move")
    m.fork(lost, 3600).run(ME + "GoAway")
    m.fork(later, 3900).run(ME + "Move")


def ordinary(g, indoor_class):
    """The ordinary cat (BP_LundenIndoorCat): continues only when it exists; returns it cast."""
    found = g.pure("GameplayStatics:GetActorOfClass", ActorClass=indoor_class.get_path_name())
    missing = g.branch(g.pure("KismetSystemLibrary:IsValid", Object=found))
    return g.cast(found, ["CastToActor"], u.Actor.static_class(), indoor_class), missing


def try_take(bp, indoor_class):
    """TryTake: outdoorcats.js step: a cat on the ground noticing a visitor within TakeCm becomes the ordinary cat when that
    cat is free (not out, not held): BP_LundenIndoorCat.Adopt sits the model of its breed and coat where it stands, and
    this one hides (bound) until Bound gives it back."""
    g, _ = pp.function(bp, "TryTake")
    g.branch(is_state(g, "notice"))
    g.branch(op(g, "Less_DoubleDouble", A=g.get("Dist"), B=g.get("TakeCm")))
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("OrdinaryFigure"), B=0))
    z = g.pure("KismetMathLibrary:BreakVector", InVec=g.get("Here"), result="Z")
    g.branch(op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z, B=ground(g, g.get("Here")))), B=10.0))
    cat, _ = ordinary(g, indoor_class)
    owner = pp.class_path(INDOOR)
    g.branch(op(g, "Not_PreBool", A=g.get("Visible", owner, cat)))
    g.branch(op(g, "Not_PreBool", A=g.get("Carried", owner, cat)))
    yaw = g.pure("KismetMathLibrary:BreakRotator", InRot=g.pure("Actor:K2_GetActorRotation", g.get("Cat")), result="Yaw")
    path = indoor_class.get_path_name()
    g.run(path + ":Adopt", target=cat, Index=g.get("OrdinaryFigure"), Location=g.get("Here"), Yaw=yaw, Name=g.get("CatName"),
          Who=g.get("CatName"))
    g.run(ME + "SetState", New=STATES["bound"])
    g.run("Actor:SetActorHiddenInGame", g.get("Cat"), bNewHidden=True)
    g.set("Alpha", 0.0)
    g.set("Takes", op(g, "Add_IntInt", A=g.get("Takes"), B=1))
    # #2928: outdoorcats.js promote: found once per visit (cat.onFound: stats.js catFound's badge) and seen for the hunt
    g.run(ME + "FoundBadge")
    g.run(ME + "SeeOwn")


def bound_graph(bp, indoor_class):
    """Bound (every tick while it is the ordinary cat): outdoorcats.js step 'bound'. Left alone outdoors (not held, petted,
    just put down or walking off) on its walk grid's ground and more than ReleaseCm from the visitor, it takes over again
    there (demote): a social one follows the visitor a little, any other goes home. When the ordinary cat is no longer it
    (walked off, faded, behind a door as another cat) it is away for AwaySeconds (unbind)."""
    g, _ = pp.function(bp, "Bound")
    cat, missing = ordinary(g, indoor_class)
    path = indoor_class.get_path_name()
    state = g.node_of(path + ":OutdoorState", target=cat, Who=g.get("CatName"))
    lost = g.branch(pp.out(state, "Ours"))
    g.branch(pp.out(state, "Loose"))
    where = pp.out(state, "Location")
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    eye = g.pure("PlayerCameraManager:GetCameraLocation", camera)
    g.branch(op(g, "Greater_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=eye, B=where)), B=g.get("ReleaseCm")))
    z = g.pure("KismetMathLibrary:BreakVector", InVec=where, result="Z")
    g.branch(op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z, B=ground(g, where))), B=g.get("GroundSlackCm")))
    g.set("Here", where)
    g.set("Yaw", pp.out(state, "Yaw"))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=g.get("Here"),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Yaw")), bSweep=False, bTeleport=True)
    g.run(path + ":Release", target=cat)
    g.run("Actor:SetActorHiddenInGame", g.get("Cat"), bNewHidden=False)
    g.set("Alpha", 1.0)  # (outdoorcats.js demote: alpha 1)
    g.run(ME + "ClearFade")
    g.set("ActiveClip", -1)
    g.run(ME + "SetState", New=op(g, "SelectInt", A=STATES["follow"], B=STATES["home"],
                                  bPickA=op(g, "GreaterEqual_DoubleDouble", A=g.get("Social"), B=g.get("FollowSocial"))))
    g.set("Returns", op(g, "Add_IntInt", A=g.get("Returns"), B=1))
    for i, pin in enumerate((missing, lost)):
        g.fork(pin, 500 + 200 * i).run(ME + "GoAway")


def fade_graph(bp):
    """#2928: outdoorcats.js update's fade. Fade(Delta): alpha towards 1 while the cat is out (dry, on its day or snow-day
    window: Out) and not away, else towards 0, over FadeSeconds (OUTDOOR_CATS.fade); hidden at 0. While below 1 the figure's
    slots carry cat_fade.py's dithered M_LundenCatFade (FadeTo, as the indoor cat's walk off, #3192); at 1 its own coat is
    back (ClearFade). The ordinary cat (bound) is drawn by BP_LundenIndoorCat: Fade leaves it hidden."""
    g, p = pp.function(bp, "FadeTo", [("Value", pp.REAL)])
    g.set("FadeNow", p["Value"])
    on = g.branch(op(g, "Not_PreBool", A=g.get("FadeOn")))
    g.branch(op(g, "Less_DoubleDouble", A=p["Value"], B=1.0))
    g.set("FadeOn", True)
    g.run(ARRAY + "Array_Clear", TargetArray=g.get("FadeKept"))
    g.set("Fades", op(g, "Add_IntInt", A=g.get("Fades"), B=1))
    count = g.pure("PrimitiveComponent:GetNumMaterials", target=g.get("Figure"))
    slot, done = g.count(0, op(g, "Subtract_IntInt", A=count, B=1))
    original = g.pure("PrimitiveComponent:GetMaterial", target=g.get("Figure"), ElementIndex=slot)
    g.run(ARRAY + "Array_Add", TargetArray=g.get("FadeKept"), NewItem=original)  # (ClearFade puts them back)
    made = g.run("PrimitiveComponent:CreateDynamicMaterialInstance", target=g.get("Figure"), ElementIndex=slot,
                 SourceMaterial=g.get("FadeMaterial"))
    g.run("MaterialInstanceDynamic:K2_CopyMaterialInstanceParameters", target=pp.out(made, "ReturnValue"), Source=original,
          bQuickParametersOnly=False)
    d = g.fork(done, 700)
    d.run("MeshComponent:SetScalarParameterValueOnMaterials", target=d.get("Figure"), ParameterName=cat_fade.PARAM,
          ParameterValue=d.get("FadeNow"))
    s = g.fork(on, 1000)
    s.run("MeshComponent:SetScalarParameterValueOnMaterials", target=s.get("Figure"), ParameterName=cat_fade.PARAM,
          ParameterValue=p["Value"])

    g, _ = pp.function(bp, "ClearFade")
    g.set("FadeNow", 1.0)
    g.branch(g.get("FadeOn"))
    g.set("FadeOn", False)
    kept, slot, done = g.loop(g.get("FadeKept"))
    g.run("PrimitiveComponent:SetMaterial", target=g.get("Figure"), ElementIndex=slot, Material=kept)
    d = g.fork(done, 500)
    d.run(ARRAY + "Array_Clear", TargetArray=d.get("FadeKept"))

    g, p = pp.function(bp, "Fade", [("Delta", pp.REAL)])
    g.branch(op(g, "Not_PreBool", A=is_state(g, "bound")))
    show = op(g, "BooleanAND", A=g.get("Out"), B=op(g, "Not_PreBool", A=is_state(g, "away")))
    step = op(g, "Divide_DoubleDouble", A=p["Delta"], B=op(g, "FMax", A=g.get("FadeSeconds"), B=0.01))
    g.set("Alpha", op(g, "FClamp", Value=op(g, "Add_DoubleDouble", A=g.get("Alpha"),
                                            B=op(g, "SelectFloat", A=step, B=op(g, "Multiply_DoubleDouble", A=step, B=-1.0), bPickA=show)),
                      Min=0.0, Max=1.0))
    g.run("Actor:SetActorHiddenInGame", g.get("Cat"), bNewHidden=op(g, "LessEqual_DoubleDouble", A=g.get("Alpha"), B=0.0))
    full = g.branch(op(g, "Less_DoubleDouble", A=g.get("Alpha"), B=1.0))
    g.run(ME + "FadeTo", Value=g.get("Alpha"))
    g.fork(full, 300).run(ME + "ClearFade")


def visitor(bp):
    """Visitor(Dt) (every tick after AdvanceDay): the local player's camera is the visitor; while the cat is out and React is
    set, it reacts and acts; in rain or snow it is back on its day; away, it comes back on its day after AwaySeconds."""
    g, p = pp.function(bp, "Visitor", [("Delta", pp.REAL)])
    g.set("Dt", p["Delta"])
    g.branch(g.get("DayLoaded"))
    g.branch(g.get("React"))
    free = g.branch(op(g, "Not_PreBool", A=is_state(g, "bound")))  # (#2928: the ordinary cat now, in any weather)
    g.fork(free, 200).run(ME + "Bound")
    inside = g.branch(g.get("Out"))
    shelter = g.fork(inside, 300)
    shelter.run(ME + "LetGo")  # (#2928: a fish)
    shelter.set("State", STATES["route"])
    camera = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure("KismetSystemLibrary:IsValid", Object=camera))
    back = g.branch(op(g, "Not_PreBool", A=is_state(g, "away")))
    r = g.fork(back, 600)
    r.branch(op(r, "GreaterEqual_DoubleDouble", A=r.pure("GameplayStatics:GetTimeSeconds"), B=r.get("AwayUntil")))
    r.run(ME + "SetState", New=STATES["route"])
    r.set("Alpha", 0.0)  # (outdoorcats.js: c.resume(); c.alpha = 0 - Fade brings it in)
    g.set("Eye", g.pure("PlayerCameraManager:GetCameraLocation", camera))
    g.set("Here", g.pure("Actor:K2_GetActorLocation", g.get("Cat")))
    g.set("Dist", op(g, "VSize", A=op(g, "Subtract_VectorVector", A=g.get("Eye"), B=g.get("Here"))))
    # how long the visitor has stood still (outdoorcats.js update: under 0.25 m/s)
    pace = op(g, "Divide_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("Eye"), B=g.get("LastEye"))),
              B=op(g, "FMax", A=g.get("Dt"), B=0.001))
    g.set("Still", op(g, "SelectFloat", A=op(g, "Add_DoubleDouble", A=g.get("Still"), B=g.get("Dt")), B=0.0,
                      bPickA=op(g, "Less_DoubleDouble", A=pace, B=g.get("StillCmPerS"))))
    g.set("LastEye", g.get("Eye"))
    g.set("StateT", op(g, "Add_DoubleDouble", A=g.get("StateT"), B=g.get("Dt")))
    g.set("SeekCool", op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("SeekCool"), B=g.get("Dt")), B=0.0))
    g.run(ME + "SightOwn")  # #2928: the hunt
    g.run(ME + "Feed")  # #2928: a fish
    g.run(ME + "NzScanPairs")  # #2928: nuzzling
    g.run(ME + "ChatScan")  # #2928: chattering at a perched bird
    g.run(ME + "ReactTo")
    g.run(ME + "PreyScan")  # #2928: the hunt, when ReactTo found nothing to do
    g.run(ME + "Behave")
    g.run(ME + "TryTake")



# --- #2928: fish, the found badge and the hunt (outdoorcats.js feed / eat / promote / onSeen) -------------------------------

def either(g, *conditions):
    out = conditions[0]
    for other in conditions[1:]:
        out = op(g, "BooleanOR", A=out, B=other)
    return out


def every(g, *conditions):
    out = conditions[0]
    for other in conditions[1:]:
        out = op(g, "BooleanAND", A=out, B=other)
    return out


def valid(g, pin):
    return g.pure("KismetSystemLibrary:IsValid", Object=pin)


def concat(g, *parts):
    out = parts[0]
    for part in parts[1:]:
        out = g.pure("KismetStringLibrary:Concat_StrStr", A=out, B=part)
    return out


def number(g, pin):
    return g.pure("KismetStringLibrary:Conv_IntToString", InInt=pin)


def held_up_cm():
    """src/config.js OUTDOOR_CATS.food.held: how high over the ground a held fish may be and still lure (cm)."""
    text = (Path(__file__).resolve().parents[3] / "src/config.js").read_text(encoding="utf-8")
    found = re.search(r"food: \{[^}\n]*\bheld: ([\d.]+) \}", text)
    if not found:
        raise RuntimeError("build_outdoor_cats: OUTDOOR_CATS.food.held not found in src/config.js")
    return 100.0 * float(found.group(1))


def food_tags(g, actor):
    """The catch's mesh component's tags (a cat's claim; Actor.Tags would be this controller's own)."""
    body = g.pure("Actor:GetComponentByClass", target=actor, ComponentClass="/Script/Engine.StaticMeshComponent")
    return body, g.get("ComponentTags", "/Script/Engine.ActorComponent", body)


def fishing_of(g, fish_class):
    """FindFishing, then the chain goes on only with BP_LundenRiverFishing there; returns it cast."""
    g.run(ME + "FindFishing")
    g.branch(valid(g, g.get("Fishing")))
    return g.cast(g.get("Fishing"), ["CastToActor"], u.Actor.static_class(), fish_class)


def fish_functions(bp, fish_class):
    g, _ = pp.function(bp, "FindFishing")
    g.branch(op(g, "Not_PreBool", A=valid(g, g.get("Fishing"))))
    g.set("Fishing", g.pure("GameplayStatics:GetActorOfClass", ActorClass=fish_class.get_path_name()))

    # Meow: src/audio.js meow at the cat (30 cm up) in its voice and pitch x 1 +- MEOW_SPREAD (as the indoor cat's)
    g, _ = pp.function(bp, "Meow")
    pitch = op(g, "Multiply_DoubleDouble", A=g.get("Pitch"), B=op(g, "RandomFloatInRange", Min=1.0 - MEOW_SPREAD, Max=1.0 + MEOW_SPREAD))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("MeowSound"),
          Location=op(g, "Add_VectorVector", A=g.get("Here"), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=30.0)),
          VolumeMultiplier=1.0, PitchMultiplier=pitch)
    g.set("Meows", op(g, "Add_IntInt", A=g.get("Meows"), B=1))

    # FaceTo(P): it turns on the spot toward P (3 rad/s, as outdoorcatbrain.js turnTo(..., dt * 3))
    g, p = pp.function(bp, "FaceTo", [("P", pp.VEC)])
    g.set("Yaw", g.pure("KismetMathLibrary:FixedTurn", InCurrent=g.get("Yaw"),
                        InDesired=face_yaw(g, op(g, "Subtract_VectorVector", A=p["P"], B=g.get("Here"))),
                        InDeltaRate=op(g, "Multiply_DoubleDouble", A=g.get("Dt"), B=171.89)))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=g.get("Here"),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Yaw")), bSweep=False, bTeleport=True)

    # FishFree(Index) -> FishOk, FishSpot: that catch is a raw fish lying loose (fishing.feedable: used, not in the hand or
    # a place of the inventory, not in the pan or on a grill, not cooked; river_fishing_keep.py)
    g, p = pp.function(bp, "FishFree", [("Index", pp.INT)])
    g.set("FishOk", False)
    fish = fishing_of(g, fish_class)
    i = p["Index"]
    # #2344: BP_LundenRiverFishing.CatFood: loose, or held out in the hand (the web's feedable)
    food = g.node_of(FO + ":CatFood", target=fish, Index=i)
    g.branch(pp.out(food, "Ok"))
    g.set("FishHeld", pp.out(food, "Held"))
    g.set("FishSpot", pp.out(food, "Spot"))
    g.set("FishOk", True)

    # TakenByOther(Index) -> Taken: another cat goes for that catch already (outdoorcats.js marks it `outdoorCat`: here the
    # catch's tag FOOD_TAG, set while a cat goes for it or eats it)
    g, p = pp.function(bp, "TakenByOther", [("Index", pp.INT)])
    fish = fishing_of(g, fish_class)
    body, _ = food_tags(g, g.item(g.get("Kept", FO, fish), p["Index"]))
    g.set("Taken", every(g, g.pure("ActorComponent:ComponentHasTag", target=body, Tag=FOOD_TAG),
                         op(g, "NotEqual_IntInt", A=g.get("FishIndex"), B=p["Index"])))

    # LetGo: outdoorcats.js letGo: it no longer goes for its fish (whole again, free for another cat)
    g, _ = pp.function(bp, "LetGo")
    g.branch(op(g, "GreaterEqual_IntInt", A=g.get("FishIndex"), B=0))
    g.set("Best", g.get("FishIndex"))
    g.set("FishIndex", -1)
    fish = fishing_of(g, fish_class)
    _, tags = food_tags(g, g.item(g.get("Kept", FO, fish), g.get("Best")))
    g.run(ARRAY + "Array_RemoveItem", TargetArray=tags, Item=FOOD_TAG)
    g.branch(every(g, op(g, "Greater_DoubleDouble", A=g.get("EatT"), B=0.0),
                   g.item(g.get("KeptUsed", FO, fish), g.get("Best"))))
    g.set("EatT", 0.0)
    g.run("Actor:SetActorScale3D", g.item(g.get("Kept", FO, fish), g.get("Best")), NewScale3D=g.get("FishScale"))

    # Feed: outdoorcats.js feed. A cat going for a fish keeps to it while it is a raw fish lying loose; a roaming one on
    # the ground looks every FoodScan s for the nearest within FoodReachCm x (0.8 + 0.4 curious) on the ground, not taken,
    # not too far from its place on the day, on a clear way: it goes for it (it hesitates FishWait s first) with a meow
    # when the visitor is near.
    g, _ = pp.function(bp, "Feed")
    has = g.branch(op(g, "Less_IntInt", A=g.get("FishIndex"), B=0))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("Dist"), B=g.get("DrawCm")))
    g.branch(either(g, *(is_state(g, name) for name in ("route", "home", "notice", "seek", "follow", "flee"))))
    below = ground(g, g.get("Here"))
    z = g.pure("KismetMathLibrary:BreakVector", InVec=g.get("Here"), result="Z")
    g.branch(every(g, op(g, "NotEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")),
                   op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z, B=below)), B=10.0)))
    g.set("FoodScanT", op(g, "Subtract_DoubleDouble", A=g.get("FoodScanT"), B=g.get("Dt")))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("FoodScanT"), B=0.0))
    g.set("FoodScanT", g.get("FoodScan"))
    fish = fishing_of(g, fish_class)
    g.set("Best", -1)
    g.set("BestCm", op(g, "Multiply_DoubleDouble", A=g.get("FoodReachCm"),
                       B=op(g, "Add_DoubleDouble", A=0.8, B=op(g, "Multiply_DoubleDouble", A=0.4, B=g.get("Curious")))))
    n, done = g.count(0, op(g, "Subtract_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Kept", FO, fish)), B=1))
    g.run(ME + "FishFree", Index=n)
    g.branch(g.get("FishOk"))
    spot = g.get("FishSpot")
    under = ground(g, spot)
    up = op(g, "Subtract_DoubleDouble", A=g.pure("KismetMathLibrary:BreakVector", InVec=spot, result="Z"), B=under)
    # #2344 (#1782): on the ground (within FoodGroundCm), or in a hand held out over it (10 cm under to food.held up)
    high = every(g, g.get("FishHeld"), op(g, "GreaterEqual_DoubleDouble", A=up, B=-10.0),
                 op(g, "LessEqual_DoubleDouble", A=up, B=held_up_cm()))
    low = every(g, op(g, "Not_PreBool", A=g.get("FishHeld")), op(g, "LessEqual_DoubleDouble", A=op(g, "Abs", A=up), B=g.get("FoodGroundCm")))
    g.branch(every(g, op(g, "NotEqual_DoubleDouble", A=under, B=g.get("WalkBlocked")), either(g, high, low)))
    away = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("FishSpot"), B=g.get("Here")))
    g.branch(every(g, op(g, "Less_DoubleDouble", A=away, B=g.get("BestCm")),
                   op(g, "Less_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("FishSpot"), B=g.get("SchedLoc"))),
                      B=g.get("FoodHomeCm"))))
    g.run(ME + "TakenByOther", Index=n)
    g.branch(op(g, "Not_PreBool", A=g.get("Taken")))
    g.set("BestAt", g.get("FishSpot"))
    g.run(ME + "Clear", A=g.get("Here"), B=g.get("BestAt"))
    g.branch(g.get("ClearOk"))
    g.set("Best", n)
    g.set("BestCm", op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("BestAt"), B=g.get("Here"))))
    e = g.fork(done, 500)
    e.branch(op(e, "GreaterEqual_IntInt", A=e.get("Best"), B=0))
    e.set("FishIndex", e.get("Best"))
    e.set("FishAt", e.get("BestAt"))
    e.set("FishScale", e.pure("Actor:GetActorScale3D", target=e.item(e.get("Kept", FO, fish), e.get("Best"))))
    _, tags = food_tags(e, e.item(e.get("Kept", FO, fish), e.get("Best")))
    e.run(ARRAY + "Array_AddUnique", TargetArray=tags, NewItem=FOOD_TAG)
    e.set("FishT", 0.0)
    e.set("EatT", 0.0)
    e.set("ChewT", 0.0)
    # outdoorcatbrain.js foodWait: a social or curious cat comes at once, a lazy one slowly, a shy one slowest
    mix = op(e, "Add_DoubleDouble", A=op(e, "Add_DoubleDouble", A=1.0, B=op(e, "Multiply_DoubleDouble", A=2.5, B=e.get("Shy"))),
             B=op(e, "Subtract_DoubleDouble", A=op(e, "Multiply_DoubleDouble", A=0.8, B=e.get("Lazy")),
                  B=op(e, "Add_DoubleDouble", A=op(e, "Multiply_DoubleDouble", A=0.8, B=e.get("Social")),
                       B=op(e, "Multiply_DoubleDouble", A=0.5, B=e.get("Curious")))))
    e.set("FishWait", op(e, "Multiply_DoubleDouble", A=e.get("FoodWait"), B=op(e, "FClamp", Value=mix, Min=0.25, Max=4.0)))
    e.run(ME + "SetState", New=STATES["food"])
    e.branch(op(e, "Less_DoubleDouble", A=e.get("Dist"), B=e.get("MeowNearCm")))
    e.run(ME + "Meow")  # ("is that for me?")
    # going for one: still a loose raw fish and still food or eat (the spot follows the fish); else it lets go, and home
    h = g.fork(has, 900)
    h.run(ME + "FishFree", Index=h.get("FishIndex"))
    lost = h.branch(every(h, h.get("FishOk"), either(h, is_state(h, "food"), is_state(h, "eat"))))
    h.branch(is_state(h, "food"))
    h.set("FishAt", h.get("FishSpot"))
    k = h.fork(lost, 1100)
    k.run(ME + "LetGo")
    k.branch(either(k, is_state(k, "food"), is_state(k, "eat")))
    k.run(ME + "SetState", New=STATES["home"])

    # FoodBehave: outdoorcatbrain.js 'food' (it hesitates turned to the fish, a shy cat only once the visitor stands
    # still or after FoodMaxWait s; then it walks there, StopCm x its size short) and 'eat' (outdoorcats.js eat: head down at
    # the fish, which shrinks, a chew every ChewEvery s; at the end the catch is gone, counted, and it purrs and goes home)
    g, _ = pp.function(bp, "FoodBehave")
    eating = g.branch(is_state(g, "food"))
    ready = g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("FishT"), B=g.get("FishWait")))
    g.set("Target", g.get("FishAt"))
    g.set("StopCm", op(g, "Multiply_DoubleDouble", A=g.get("FishStopCm"), B=g.get("Size")))
    g.set("Speed", g.get("FoodSpeedCm"))
    gap = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("FishAt"), B=g.get("Here")))
    there = g.branch(op(g, "Greater_DoubleDouble", A=gap, B=op(g, "Add_DoubleDouble", A=g.get("StopCm"), B=6.0)))
    g.run(ME + "Move")
    t = g.fork(there, 300)
    t.run(ME + "SetState", New=STATES["eat"])
    w = g.fork(ready, 500)
    shy = every(w, op(w, "Greater_DoubleDouble", A=w.get("Shy"), B=0.5), op(w, "Less_DoubleDouble", A=w.get("Dist"), B=w.get("ShyRangeCm")),
                op(w, "Less_DoubleDouble", A=w.get("Still"), B=w.get("ShyCalm")),
                op(w, "LessEqual_DoubleDouble", A=w.get("StateT"), B=w.get("FoodMaxWait")))
    w.set("FishT", op(w, "Add_DoubleDouble", A=w.get("FishT"), B=op(w, "SelectFloat", A=0.0, B=w.get("Dt"), bPickA=shy)))
    w.run(ME + "SetClip", Id=LOOK_CLIP)
    w.run(ME + "FaceTo", P=w.get("FishAt"))
    e = g.fork(eating, 800)
    e.run(ME + "SetClip", Id=EAT_CLIP)
    e.run(ME + "FaceTo", P=e.get("FishAt"))
    e.set("EatT", op(e, "Add_DoubleDouble", A=e.get("EatT"), B=e.get("Dt")))
    e.set("ChewT", op(e, "Subtract_DoubleDouble", A=e.get("ChewT"), B=e.get("Dt")))
    fish = fishing_of(e, fish_class)
    actor = e.item(e.get("Kept", FO, fish), e.get("FishIndex"))
    left = op(e, "FMax", A=0.05, B=op(e, "Subtract_DoubleDouble", A=1.0, B=op(e, "Divide_DoubleDouble", A=e.get("EatT"), B=e.get("FishEat"))))
    e.run("Actor:SetActorScale3D", actor, NewScale3D=op(e, "Multiply_VectorFloat", A=e.get("FishScale"), B=left))
    done = e.branch(op(e, "Less_DoubleDouble", A=e.get("EatT"), B=e.get("FishEat")))
    e.branch(op(e, "LessEqual_DoubleDouble", A=e.get("ChewT"), B=0.0))
    e.set("ChewT", e.get("ChewEvery"))
    e.set("Chews", op(e, "Add_IntInt", A=e.get("Chews"), B=1))
    e.run("GameplayStatics:PlaySoundAtLocation", Sound=e.get("ChewSound"), Location=e.get("FishAt"),
          VolumeMultiplier=e.get("ChewGain"), PitchMultiplier=1.0)
    d = e.fork(done, 1100)
    actor = d.item(d.get("Kept", FO, fish), d.get("FishIndex"))
    d.run("Actor:SetActorScale3D", actor, NewScale3D=d.get("FishScale"))
    d.run("Actor:SetActorHiddenInGame", actor, bNewHidden=True)
    _, tags = food_tags(d, actor)
    d.run(ARRAY + "Array_RemoveItem", TargetArray=tags, Item=FOOD_TAG)
    # fishing.eatenByCat: gone (BP_LundenRiverFishing TickKeep frees the catch, as one eaten from the hand) and counted
    d.run(FO + ":CatEaten", target=fish, Index=d.get("FishIndex"))  # #2344: also out of the hand
    d.set("FishIndex", -1)
    d.set("EatT", 0.0)
    d.set("Fed", op(d, "Add_IntInt", A=d.get("Fed"), B=1))
    d.run(ME + "CountStat", Key="catFishFeeds", Amount=1)  # (main.js fishing.onCatFed: bump('catFishFeeds'))
    d.run("GameplayStatics:PlaySoundAtLocation", Sound=d.get("PurrSound"),
          Location=op(d, "Add_VectorVector", A=d.get("Here"), B=op(d, "MakeVector", X=0.0, Y=0.0, Z=20.0)),
          VolumeMultiplier=1.0, PitchMultiplier=1.0)
    d.run(ME + "SetState", New=STATES["home"])


def found_functions(bp):
    # HuntFind(Index): src/outdoorcathunt.js findOutdoorCat in BPC_LundenStats: the round is HUNT_KEY = rounds x HuntSpan + one
    # bit per cat found (Bump only adds: the last find's + 1 carries the round over); a new find in the round says
    # "N av M utekatter hittade", the last one counts a round (ROUNDS_KEY, the `outdoorcats` medal) and says the next level
    g, p = pp.function(bp, "HuntFind", [("Index", pp.INT)])
    g.branch(every(g, op(g, "GreaterEqual_IntInt", A=p["Index"], B=0), op(g, "Less_IntInt", A=p["Index"], B=g.get("HuntTotal"))))
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    comp = g.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(STATS))
    g.branch(valid(g, comp))
    stats = pp.cast_component(g, comp, STATS)
    loaded = pp.out(g.node_of(pp.class_path(STATS) + ":LoadStats", target=stats), "Stats")
    g.branch(valid(g, loaded))
    counters = g.get("Counters", pp.class_path(STATS_SAVE), loaded)
    g.set("HuntValue", pp.out(g.node_of("/Script/Engine.BlueprintMapLibrary:Map_Find", TargetMap=counters, Key=HUNT_KEY), "Value"))
    bit = g.item(g.get("HuntBits"), p["Index"])
    mask = op(g, "Percent_IntInt", A=g.get("HuntValue"), B=g.get("HuntSpan"))
    g.branch(op(g, "EqualEqual_IntInt", A=op(g, "And_IntInt", A=mask, B=bit), B=0))
    g.set("HuntMask", op(g, "Or_IntInt", A=op(g, "Percent_IntInt", A=g.get("HuntValue"), B=g.get("HuntSpan")), B=bit))
    g.run(ME + "CountStat", Key=HUNT_KEY, Amount=g.item(g.get("HuntBits"), p["Index"]))
    g.set("HuntCount", 0)
    b, _, counted = g.loop(g.get("HuntBits"))
    g.set("HuntCount", op(g, "Add_IntInt", A=g.get("HuntCount"),
                          B=op(g, "SelectInt", A=1, B=0, bPickA=op(g, "NotEqual_IntInt", A=op(g, "And_IntInt", A=g.get("HuntMask"), B=b), B=0))))
    a = g.fork(counted, 600)
    all_found = a.branch(op(a, "Less_IntInt", A=a.get("HuntCount"), B=a.get("HuntTotal")))
    a.set("LastSaid", concat(a, number(a, a.get("HuntCount")), " av ", number(a, a.get("HuntTotal")), " utekatter hittade"))
    a.set("Sightings", op(a, "Add_IntInt", A=a.get("Sightings"), B=1))
    a.run(ME + "Say", Text=a.get("LastSaid"))
    r = a.fork(all_found, 800)
    r.run(ME + "CountStat", Key=HUNT_KEY, Amount=1)
    r.run(ME + "CountStat", Key=ROUNDS_KEY, Amount=1)
    nxt = op(r, "Add_IntInt", A=op(r, "Divide_IntInt", A=r.get("HuntValue"), B=r.get("HuntSpan")), B=2)
    word = op(r, "SelectString", A="Nivå ", B="Omgång ", bPickA=op(r, "LessEqual_IntInt", A=nxt, B=r.get("HuntMaxLevel")))
    r.set("LastSaid", concat(r, "Alla ", number(r, r.get("HuntTotal")), " utekatter hittade! ", word, number(r, nxt), " börjar"))
    r.set("Sightings", op(r, "Add_IntInt", A=r.get("Sightings"), B=1))
    r.run(ME + "Say", Text=r.get("LastSaid"))

    # FoundBadge: cat.onFound (main.js -> stats.js catFound): "Katt hittad", a rare breed "Ovanlig katt hittad"; once per visit
    g, _ = pp.function(bp, "FoundBadge")
    g.branch(op(g, "Not_PreBool", A=g.get("Found")))
    g.set("Found", True)
    g.set("FoundBadges", op(g, "Add_IntInt", A=g.get("FoundBadges"), B=1))
    g.set("LastSaid", op(g, "SelectString", A="Ovanlig katt hittad", B="Katt hittad", bPickA=g.get("Rare")))
    g.run(ME + "Say", Text=g.get("LastSaid"))
    g.run(ME + "CountCat", Breed=g.get("Breed"), Label=g.get("CoatLabel"), Rare=g.get("Rare"), Kitten=False)  # #2876

    # SeeOwn: this cat counts for the hunt once per approach (outdoorcats.js huntSeen)
    g, _ = pp.function(bp, "SeeOwn")
    g.branch(op(g, "Not_PreBool", A=g.get("HuntSeen")))
    g.set("HuntSeen", True)
    g.run(ME + "HuntFind", Index=g.get("HuntIndex"))

    # InView(P) -> SeenNow: P is on the local player's screen (outdoorcats.js socialVisible: the camera's frustum)
    g, p = pp.function(bp, "InView", [("P", pp.VEC)])
    g.set("SeenNow", False)
    pc = g.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)
    g.branch(valid(g, pc))
    shown = g.node_of("GameplayStatics:ProjectWorldToScreen", Player=pc, WorldPosition=p["P"], bPlayerViewportRelative=False)
    at = pp.out(shown, "ScreenPosition")
    size = g.pure("/Script/UMG.WidgetLayoutLibrary:GetViewportSize")
    x = g.pure("KismetMathLibrary:BreakVector2D", InVec=at, result="X")
    y = g.pure("KismetMathLibrary:BreakVector2D", InVec=at, result="Y")
    g.set("SeenNow", every(g, pp.out(shown, "ReturnValue"), op(g, "GreaterEqual_DoubleDouble", A=x, B=0.0),
                           op(g, "GreaterEqual_DoubleDouble", A=y, B=0.0),
                           op(g, "LessEqual_DoubleDouble", A=x, B=g.pure("KismetMathLibrary:BreakVector2D", InVec=size, result="X")),
                           op(g, "LessEqual_DoubleDouble", A=y, B=g.pure("KismetMathLibrary:BreakVector2D", InVec=size, result="Y"))))

    # SightOwn: seen up close (within NearCm and in view; rendered, so not hidden), counted once per approach and re-armed
    # only once it is beyond NearCm again (outdoorcats.js onSeen)
    g, _ = pp.function(bp, "SightOwn")
    actor = g.get("Cat")
    where = g.pure("Actor:K2_GetActorLocation", target=actor)
    near = op(g, "Less_DoubleDouble", A=op(g, "VSize", A=op(g, "Subtract_VectorVector", A=g.get("Eye"), B=where)), B=g.get("NearCm"))
    g.set("HuntSeen", every(g, g.get("HuntSeen"), near))
    g.branch(every(g, op(g, "Not_PreBool", A=g.get("HuntSeen")), near,
                   g.pure("Actor:WasRecentlyRendered", target=actor, Tolerance=0.25)))
    g.run(ME + "InView", P=op(g, "Add_VectorVector", A=where, B=op(g, "MakeVector", X=0.0, Y=0.0, Z=20.0)))
    g.branch(g.get("SeenNow"))
    g.set("HuntSeen", True)
    g.run(ME + "HuntFind", Index=g.get("HuntIndex"))


# --- #2928: nuzzling (src/catnuzzle.js, catnuzzlepose.js) and chattering at perched birds (outdoorcatbrain.js 'chatter') ------

def peer_of(g, pin, bp):
    """`pin` (an actor) cast to this controller's own class; the chain goes on only when it is one."""
    return g.cast(pin, ["CastToActor"], u.Actor.static_class(), bp.generated_class())


def flat_vec(g, v):
    part = lambda axis: g.pure("KismetMathLibrary:BreakVector", InVec=v, result=axis)
    return op(g, "MakeVector", X=part("X"), Y=part("Y"), Z=0.0)


def z_of(g, v):
    return g.pure("KismetMathLibrary:BreakVector", InVec=v, result="Z")


def nose(g, target=None):
    return g.pure(ME + "NoseAt", target=target, result="Cm")


def nuzzle_functions(bp):
    # NoseAt -> Cm: the nose bone where the clip has it now (catnuzzlepose.js catNoseShape measures the real nose too)
    g, _ = pp.function(bp, "NoseAt", [], [("Cm", pp.VEC)], pure=True)
    g.ret(Cm=g.pure("SceneComponent:GetSocketLocation", target=g.get("Figure"), InSocketName=g.get("NoseBone")))

    # NzAvailable(Active) -> NzOk: catnuzzle.js available() and seen(): out and faded in, on the ground, no fish, not the
    # ordinary cat, beyond take + viewerGap from the visitor; on its day and not busy (or already nuzzling: Active), off its
    # cooldown; its nose within the web's near and on screen (outdoorcats.js socialVisible)
    g, p = pp.function(bp, "NzAvailable", [("Active", pp.BOOL)])
    g.set("NzOk", False)
    below = ground(g, g.get("Here"))
    idle = every(g, is_state(g, "route"), op(g, "Not_PreBool", A=either(g, *(op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=c) for c in BUSY_CLIPS))))
    g.branch(every(g, g.get("Out"), op(g, "Greater_DoubleDouble", A=g.get("Alpha"), B=0.9),
                   op(g, "NotEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")),
                   op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z_of(g, g.get("Here")), B=below)), B=10.0),
                   op(g, "Less_IntInt", A=g.get("FishIndex"), B=0),
                   op(g, "Greater_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("Eye"), B=g.get("Here"))),
                      B=op(g, "Add_DoubleDouble", A=g.get("TakeCm"), B=g.get("NzGapCm"))),
                   either(g, every(g, p["Active"], is_state(g, "social")),
                          every(g, op(g, "Not_PreBool", A=p["Active"]), idle,
                                op(g, "GreaterEqual_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("NzCoolUntil"))))))
    g.branch(op(g, "Less_DoubleDouble", A=op(g, "VSize", A=op(g, "Subtract_VectorVector", A=g.get("Eye"), B=nose(g))),
                B=op(g, "FMin", A=g.get("NearCm"), B=g.get("DrawCm"))))
    g.run(ME + "InView", P=nose(g))
    g.set("NzOk", g.get("SeenNow"))

    # NzInfo(P) -> what the pair's other cat reads of this one, with its nose and its ground at P (impure: neither a get nor
    # a pure call of another instance of the own class gets a target pin)
    g, p = pp.function(bp, "NzInfo", [("P", pp.VEC)], [("St", pp.INT), ("Ok", pp.BOOL), ("Ar", pp.STRING), ("At", pp.VEC),
                                                      ("Cl", pp.BOOL), ("So", pp.REAL), ("Arr", pp.BOOL), ("No", pp.VEC), ("Gr", pp.REAL)])
    g.ret(St=g.get("State"), Ok=g.get("NzOk"), Ar=g.get("Area"), At=g.get("Here"), Cl=g.get("ClearOk"), So=g.get("Social"),
          Arr=g.get("NzArrived"), No=nose(g), Gr=ground(g, p["P"]))

    # NzJoin(...): this cat joins a pair (catnuzzle.js: c.set('social') with its goal), leaving its day where it stands
    g, p = pp.function(bp, "NzJoin", [("P", ACTOR), ("Lead", pp.BOOL), ("Goal", pp.VEC), ("Face", pp.REAL), ("Dir", pp.VEC),
                                      ("Point", pp.VEC)])
    for name, pin in (("Partner", "P"), ("NzLead", "Lead"), ("NzGoal", "Goal"), ("NzYaw", "Face"), ("NzDir", "Dir"), ("NzPoint", "Point")):
        g.set(name, p[pin])
    g.run(ME + "SetState", New=STATES["social"])
    g.set("NzAt", g.get("Here"))
    g.set("NzAdjust", 0.0)
    g.set("NzArrived", False)
    g.set("NzAge", 0.0)
    g.set("NzContact", 0.0)
    g.set("NzBurst", False)

    # NzLeave: catnuzzle.js stop() for this cat: the cooldown, and home onto its day when it was nuzzling
    g, _ = pp.function(bp, "NzLeave")
    g.set("NzCoolUntil", op(g, "Add_DoubleDouble", A=g.pure("GameplayStatics:GetTimeSeconds"), B=g.get("NzCooldown")))
    g.set("NzAdjust", 0.0)
    g.branch(is_state(g, "social"))
    g.run(ME + "SetState", New=STATES["home"])

    # NzStop: catnuzzle.js stop(): both cats
    g, _ = pp.function(bp, "NzStop")
    g.run(ME + "NzLeave")
    g.branch(valid(g, g.get("Partner")))
    partner = peer_of(g, g.get("Partner"), bp)
    g.run(ME + "NzLeave", target=partner)

    # NzHeartsBurst(At): the web's Hearts.burst at nuzzle.heartScale (BP_LundenKissHearts, spawned the first time, as the squirrels')
    g, p = pp.function(bp, "NzHeartsBurst", [("At", pp.VEC)])
    spawned = g.branch(op(g, "Not_PreBool", A=valid(g, g.get("NzHearts"))))
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(HEARTS))
    pp.feed(spawn, "SpawnTransform", op(g, "MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("NzHearts", pp.out(spawn, "ReturnValue"))
    join(g, g.exec, spawned)
    g.branch(valid(g, g.get("NzHearts")))
    hearts_class = u.load_class(None, pp.class_path(HEARTS))
    if not hearts_class:
        raise RuntimeError("BP_LundenKissHearts is required for the nuzzle's hearts (build_network_shared.py)")
    hearts = g.cast(g.get("NzHearts"), ["CastToActor"], u.Actor.static_class(), hearts_class)
    g.set("HeartScale", g.get("NzHeartScale"), pp.class_path(HEARTS), hearts)
    g.run(ARRAY + "Array_Resize", TargetArray=g.get("Hearts", pp.class_path(HEARTS), hearts), Size=op(g, "FFloor", A=g.get("NzHeartCount")))  # (the kiss's ten less five: they stay hidden)
    g.run(pp.class_path(HEARTS) + ":Burst", hearts, At=p["At"])

    # NzScanPairs (the lead: every NzScan s on its day): catnuzzle.js update's scan over this cat and each later cat (Peers):
    # both available and seen, the same area, minDistance ... reach apart, the meeting goals nose to nose on the line between
    # them on clear ways, the noses' heights within maxHeadShift, and the chance by their sociability: both walk to meet
    g, _ = pp.function(bp, "NzScanPairs")
    g.branch(is_state(g, "route"))
    g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Peers")), B=0))
    g.set("NzScanT", op(g, "Subtract_DoubleDouble", A=g.get("NzScanT"), B=g.get("Dt")))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("NzScanT"), B=0.0))
    g.set("NzScanT", g.get("NzScan"))
    g.run(ME + "NzAvailable", Active=False)
    g.branch(g.get("NzOk"))
    item, _, _ = g.loop(g.get("Peers"))
    g.branch(is_state(g, "route"))  # (a pair already started with an earlier peer)
    peer = peer_of(g, item, bp)
    g.run(ME + "NzAvailable", target=peer, Active=False)
    first = g.node_of(ME + "NzInfo", target=peer, P=g.get("Here"))
    info = lambda name: pp.out(first, name)
    g.branch(info("Ok"))
    g.branch(g.pure("KismetStringLibrary:EqualEqual_StrStr", A=g.get("Area"), B=info("Ar")))
    g.set("NzD", op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=info("At"), B=g.get("Here"))))
    g.branch(every(g, op(g, "GreaterEqual_DoubleDouble", A=g.get("NzD"), B=g.get("NzMinCm")),
                   op(g, "LessEqual_DoubleDouble", A=g.get("NzD"), B=g.get("NzReachCm"))))
    # (numbers into Multiply_VectorFloat come from variables or plain calls: a promotable operator there turns vector, #2659)
    g.set("NzU", g.pure("KismetMathLibrary:Normal", A=flat_vec(g, op(g, "Subtract_VectorVector", A=info("At"), B=g.get("Here"))), Tolerance=0.0001))
    g.set("NzRa", op(g, "Add_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=nose(g), B=g.get("Here"))), B=NOSE_RADIUS_CM))
    g.set("NzRb", op(g, "Add_DoubleDouble", A=op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=info("No"), B=info("At"))), B=NOSE_RADIUS_CM))
    mid = op(g, "VLerp", A=g.get("Here"), B=info("At"), Alpha=0.5)
    g.set("NzGoal", op(g, "Subtract_VectorVector", A=mid, B=op(g, "Multiply_VectorFloat", A=g.get("NzU"), B=g.get("NzRa"))))
    mid = op(g, "VLerp", A=g.get("Here"), B=info("At"), Alpha=0.5)
    g.set("NzGoalB", op(g, "Add_VectorVector", A=mid, B=op(g, "Multiply_VectorFloat", A=g.get("NzU"), B=g.get("NzRb"))))
    g.run(ME + "Clear", A=g.get("Here"), B=g.get("NzGoal"))
    g.branch(g.get("ClearOk"))
    g.run(ME + "Clear", target=peer, A=info("At"), B=g.get("NzGoalB"))
    second = g.node_of(ME + "NzInfo", target=peer, P=g.get("NzGoalB"))
    g.branch(pp.out(second, "Cl"))
    head_a = lambda: op(g, "Add_DoubleDouble", A=ground(g, g.get("NzGoal")),
                        B=op(g, "Subtract_DoubleDouble", A=z_of(g, nose(g)), B=z_of(g, g.get("Here"))))
    head_b = lambda: op(g, "Add_DoubleDouble", A=pp.out(second, "Gr"),
                        B=op(g, "Subtract_DoubleDouble", A=z_of(g, pp.out(second, "No")), B=z_of(g, info("At"))))
    g.branch(op(g, "LessEqual_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=head_a(), B=head_b())), B=g.get("NzHeadCm")))
    social = op(g, "Multiply_DoubleDouble", A=op(g, "Add_DoubleDouble", A=g.get("Social"), B=info("So")), B=0.5)
    g.branch(op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"),
                B=op(g, "Multiply_DoubleDouble", A=g.get("NzChance"),
                     B=op(g, "Add_DoubleDouble", A=0.6, B=op(g, "Multiply_DoubleDouble", A=0.4, B=social)))))
    # the pair: goals on the ground, each facing the other; the meeting point at the noses' mean height
    point = op(g, "VLerp", A=g.get("NzGoal"), B=g.get("NzGoalB"), Alpha=0.5)
    g.set("NzPoint", op(g, "MakeVector", X=g.pure("KismetMathLibrary:BreakVector", InVec=point, result="X"),
                        Y=g.pure("KismetMathLibrary:BreakVector", InVec=point, result="Y"),
                        Z=op(g, "Multiply_DoubleDouble", A=op(g, "Add_DoubleDouble", A=head_a(), B=head_b()), B=0.5)))
    for name in ("NzGoal", "NzGoalB"):
        v = g.get(name)
        below = ground(g, v) if name == "NzGoal" else pp.out(second, "Gr")
        g.set(name, op(g, "MakeVector", X=g.pure("KismetMathLibrary:BreakVector", InVec=v, result="X"),
                       Y=g.pure("KismetMathLibrary:BreakVector", InVec=v, result="Y"), Z=below))
    back = op(g, "NegateVector", A=g.get("NzU"))
    g.run(ME + "NzJoin", P=item, Lead=True, Goal=g.get("NzGoal"), Face=face_yaw(g, g.get("NzU")), Dir=g.get("NzU"), Point=g.get("NzPoint"))
    g.run(ME + "NzJoin", target=peer, P=g.get("Me"), Lead=False, Goal=g.get("NzGoalB"), Face=face_yaw(g, back),
          Dir=op(g, "NegateVector", A=g.get("NzU")), Point=g.get("NzPoint"))

    # NzBehave (state social): catnuzzle.js update for this cat: it turns toward its goal's heading (turn rad/s) and, once
    # facing it within `face`, walks there at `speed`; arrived, it stands nose to nose (the Nuzzle clip, leaning up to
    # NZ_ADJUST_CM so the noses touch as poseCatNuzzle moves the head). Both count the contact while both have arrived; the lead ends it:
    # after `settle` s the hearts burst at the noses, after settle + duration (or `timeout`, or anything failing) both go home.
    g, _ = pp.function(bp, "NzBehave")
    fails = [g.branch(valid(g, g.get("Partner")))]
    partner = peer_of(g, g.get("Partner"), bp)
    other = g.node_of(ME + "NzInfo", target=partner, P=g.get("Here"))
    fails.append(g.branch(op(g, "EqualEqual_IntInt", A=pp.out(other, "St"), B=STATES["social"])))
    g.run(ME + "NzAvailable", Active=True)
    fails.append(g.branch(g.get("NzOk")))
    fails.append(g.branch(op(g, "Not_PreBool", A=every(g, g.get("NzLead"), op(g, "Greater_DoubleDouble", A=g.get("NzAge"), B=g.get("NzTimeout"))))))
    g.set("NzAge", op(g, "Add_DoubleDouble", A=g.get("NzAge"), B=g.get("Dt")))
    ready = op(g, "Less_DoubleDouble", A=op(g, "Abs", A=g.pure("KismetMathLibrary:NormalizeAxis",
                                                                    Angle=op(g, "Subtract_DoubleDouble", A=g.get("NzYaw"), B=g.get("Yaw")))),
               B=g.get("NzFace"))
    g.set("Face", ready)
    g.set("Yaw", g.pure("KismetMathLibrary:FixedTurn", InCurrent=g.get("Yaw"), InDesired=g.get("NzYaw"),
                        InDeltaRate=op(g, "Multiply_DoubleDouble", A=g.get("Dt"), B=g.get("NzTurn"))))
    way = flat_vec(g, op(g, "Subtract_VectorVector", A=g.get("NzGoal"), B=g.get("NzAt")))
    go = op(g, "SelectFloat", A=op(g, "FMin", A=op(g, "VSizeXY", A=way), B=op(g, "Multiply_DoubleDouble", A=g.get("NzSpeedCm"), B=g.get("Dt"))),
            B=0.0, bPickA=g.get("Face"))
    g.set("NzAt", op(g, "Add_VectorVector", A=g.get("NzAt"),
                     B=op(g, "Multiply_VectorFloat", A=g.pure("KismetMathLibrary:Normal", A=way, Tolerance=0.0001), B=go)))
    below = ground(g, g.get("NzAt"))
    g.set("NzAt", op(g, "MakeVector", X=g.pure("KismetMathLibrary:BreakVector", InVec=g.get("NzAt"), result="X"),
                     Y=g.pure("KismetMathLibrary:BreakVector", InVec=g.get("NzAt"), result="Y"),
                     Z=op(g, "SelectFloat", A=z_of(g, g.get("NzGoal")), B=below,
                          bPickA=op(g, "EqualEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")))))
    g.run(ME + "Clear", A=g.get("NzAt"), B=g.get("NzGoal"))
    fails.append(g.branch(g.get("ClearOk")))
    left = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.get("NzGoal"), B=g.get("NzAt")))
    g.set("NzArrived", every(g, g.get("Face"), op(g, "LessEqual_DoubleDouble", A=left, B=g.get("NzArriveCm"))))
    both = every(g, g.get("NzArrived"), pp.out(other, "Arr"))  # (each counts the contact, so both heads start together)
    g.set("NzContact", op(g, "Add_DoubleDouble", A=g.get("NzContact"), B=op(g, "SelectFloat", A=g.get("Dt"), B=0.0, bPickA=both)))
    walking = every(g, g.get("Face"), op(g, "Not_PreBool", A=g.get("NzArrived")))
    g.run(ME + "SetClip", Id=op(g, "SelectInt", A=WALK_CLIP, B=NUZZLE_CLIP, bPickA=walking))
    # #3097: the rub (catnuzzlepose.js poseCatNuzzle) from `settle` s of contact on, still before: both heads to the same side at
    # once, so the cat facing the other way turns its own way round: the lead (side -1) reads the clip backwards (its waves are odd)
    stands = g.branch(g.get("NzArrived"))
    turn = op(g, "Percent_FloatFloat", B=NUZZLE_SECS,
              A=op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("NzContact"), B=g.get("NzSettle")), B=0.0))
    g.run("SkeletalMeshComponent:SetPosition", g.get("Figure"), bFireNotifies=False,
          InPos=op(g, "SelectFloat", A=op(g, "Subtract_DoubleDouble", A=NUZZLE_SECS, B=turn), B=turn, bPickA=g.get("NzLead")))
    join(g, g.exec, stands)
    # the lean: the nose onto the meeting point along its heading (only while it stands there)
    aim = g.get("NzPoint")  # (the noses' radius, under a centimetre, left out)
    err = g.pure("KismetMathLibrary:Dot_VectorVector", A=op(g, "Subtract_VectorVector", A=aim, B=nose(g)), B=g.get("NzDir"))
    step = op(g, "Multiply_DoubleDouble", A=g.get("Dt"), B=NZ_ADJUST_SPEED)
    lean = op(g, "FClamp", Value=op(g, "Add_DoubleDouble", A=g.get("NzAdjust"), B=op(g, "FClamp", Value=err, Min=op(g, "Multiply_DoubleDouble", A=step, B=-1.0), Max=step)),
              Min=-NZ_ADJUST_CM, Max=NZ_ADJUST_CM)
    g.set("NzAdjust", op(g, "SelectFloat", A=lean, B=0.0, bPickA=g.get("NzArrived")))
    g.set("Here", op(g, "Add_VectorVector", A=g.get("NzAt"), B=op(g, "Multiply_VectorFloat", A=g.get("NzDir"), B=g.get("NzAdjust"))))
    g.run("Actor:K2_SetActorLocationAndRotation", g.get("Cat"), NewLocation=g.get("Here"),
          NewRotation=op(g, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=g.get("Yaw")), bSweep=False, bTeleport=True)
    g.branch(g.get("NzLead"))
    other = g.node_of(ME + "NzInfo", target=partner, P=g.get("Here"))
    over = g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("NzContact"), B=op(g, "Add_DoubleDouble", A=g.get("NzSettle"), B=g.get("NzDuration"))))
    g.branch(every(g, op(g, "Not_PreBool", A=g.get("NzBurst")), op(g, "GreaterEqual_DoubleDouble", A=g.get("NzContact"), B=g.get("NzSettle"))))
    g.set("NzBurst", True)
    g.set("Nuzzles", op(g, "Add_IntInt", A=g.get("Nuzzles"), B=1))
    g.set("NzNoseGap", op(g, "VSize", A=op(g, "Subtract_VectorVector", A=nose(g), B=pp.out(other, "No"))))
    at = op(g, "VLerp", A=nose(g), B=pp.out(other, "No"), Alpha=0.5)
    g.run(ME + "NzHeartsBurst", At=op(g, "Add_VectorVector", A=at, B=op(g, "MakeVector", X=0.0, Y=0.0, Z=g.get("NzHeartLiftCm"))))
    for i, pin in enumerate(fails + [over]):
        g.fork(pin, 600 + 200 * i).run(ME + "NzStop")


def chatter_functions(bp):
    # ChatScan (every tick on the visitor layer): a stop of its day begins when its clip leaves walking (each stop is one
    # chance: chatterChance x (0.4 + curious), outdoorcatprey.js wantsChatter); resting there (Look, Wash, Sniff) on the
    # ground, off its chatterCool, every BIRD_SCAN s it looks for the nearest small bird perched (shown and still since the
    # last look) at least chatterUp above its ground and 1 m ... chatterRange away (pickPerched): it chatters at it
    g, _ = pp.function(bp, "ChatScan")
    g.set("ChatCool", op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("ChatCool"), B=g.get("Dt")), B=0.0))
    walking = either(g, *(op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=c) for c in GAIT_CLIPS))
    stop = every(g, is_state(g, "route"), op(g, "Not_PreBool", A=walking), g.get("WasWalking"))
    roll = op(g, "Less_DoubleDouble", A=op(g, "RandomFloat"), B=op(g, "FClamp", Value=op(g, "Multiply_DoubleDouble", A=g.get("ChatChance"),
                                                                                       B=op(g, "Add_DoubleDouble", A=0.4, B=g.get("Curious"))), Min=0.0, Max=1.0))
    new = g.branch(stop)
    g.set("ChatWant", roll)
    g.set("Stops", op(g, "Add_IntInt", A=g.get("Stops"), B=1))
    join(g, g.exec, new)
    walking = either(g, *(op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=c) for c in GAIT_CLIPS))
    g.set("WasWalking", either(g, walking, op(g, "Not_PreBool", A=is_state(g, "route"))))
    g.branch(every(g, is_state(g, "route"), g.get("ChatWant"), op(g, "LessEqual_DoubleDouble", A=g.get("ChatCool"), B=0.0),
                   either(g, *(op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=c) for c in (LOOK_CLIP, 5, SNIFF_CLIP)))))
    below = ground(g, g.get("Here"))
    g.branch(every(g, op(g, "NotEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")),
                   op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z_of(g, g.get("Here")), B=below)), B=10.0)))
    g.set("ChatScanT", op(g, "Subtract_DoubleDouble", A=g.get("ChatScanT"), B=g.get("Dt")))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("ChatScanT"), B=0.0))
    g.set("ChatScanT", BIRD_SCAN)
    g.set("BirdsT", op(g, "Subtract_DoubleDouble", A=g.get("BirdsT"), B=BIRD_SCAN))
    fresh = g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("BirdsT"), B=0.0))
    g.set("BirdsT", BIRD_REFRESH)
    g.set("Birds", g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=BIRD_TAG))
    join(g, g.exec, fresh)
    g.set("ChatPick", -1)
    g.set("ChatBest", g.get("ChatRangeCm"))
    g.run(ARRAY + "Array_Resize", TargetArray=g.get("BirdLast"), Size=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Birds")))
    bird, i, done = g.loop(g.get("Birds"))
    at = g.pure("Actor:K2_GetActorLocation", target=bird)
    g.set("BirdStill", op(g, "Less_DoubleDouble", A=op(g, "VSize", A=op(g, "Subtract_VectorVector", A=at, B=g.item(g.get("BirdLast"), i))),
                          B=BIRD_STILL_CM))  # (still since the last look, read before BirdLast moves on)
    g.run(ARRAY + "Array_Set", TargetArray=g.get("BirdLast"), Index=i, Item=g.pure("Actor:K2_GetActorLocation", target=bird), bSizeToFit=True)
    g.branch(g.get("BirdStill"))
    g.branch(g.pure("Actor:WasRecentlyRendered", target=bird, Tolerance=BIRD_SEEN))  # (shown: a hidden actor is never drawn)
    at = g.pure("Actor:K2_GetActorLocation", target=bird)
    d = op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=at, B=g.get("Here")))
    g.branch(every(g, op(g, "GreaterEqual_DoubleDouble", A=d, B=100.0), op(g, "Less_DoubleDouble", A=d, B=g.get("ChatBest")),
                   op(g, "GreaterEqual_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=z_of(g, at), B=ground(g, g.get("Here"))), B=g.get("ChatUpCm"))))
    g.set("ChatBest", op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=bird), B=g.get("Here"))))
    g.set("ChatPick", i)
    g.set("ChatSpot", g.pure("Actor:K2_GetActorLocation", target=bird))
    e = g.fork(done, 700)
    e.branch(op(e, "GreaterEqual_IntInt", A=e.get("ChatPick"), B=0))
    e.set("ChatBird", e.item(e.get("Birds"), e.get("ChatPick")))
    e.set("ChatWant", False)
    e.set("ChatSecs", op(e, "RandomFloatInRange", Min=e.get("ChatSecsMin"), Max=e.get("ChatSecsMax")))
    e.set("ChatN", -1)
    e.set("Chats", op(e, "Add_IntInt", A=e.get("Chats"), B=1))
    e.run(ME + "SetState", New=STATES["chatter"])

    # ChatBehave (state chatter): outdoorcatbrain.js 'chatter': turned to the bird, low on its feet with the head raised, the
    # jaw and tail trembling in the clicks' bursts (#3097: the Chatter clip starts with the state), a burst of clicks every burstEvery s (sfx.catChatter at
    # `level`); the bird gone or flown (moved over 1.5 m), the visitor within notice + 0.5 m, or its time up: chatterCool,
    # then it notices the visitor or goes home
    g, _ = pp.function(bp, "ChatBehave")
    fails = [g.branch(valid(g, g.get("ChatBird")))]
    fails.append(g.branch(g.pure("Actor:WasRecentlyRendered", target=g.get("ChatBird"), Tolerance=BIRD_SEEN)))
    fails.append(g.branch(every(g, op(g, "Less_DoubleDouble", A=op(g, "VSize", A=op(g, "Subtract_VectorVector",
                                                                                  A=g.pure("Actor:K2_GetActorLocation", target=g.get("ChatBird")),
                                                                                  B=g.get("ChatSpot"))), B=BIRD_KEEP_CM),
                                op(g, "GreaterEqual_DoubleDouble", A=g.get("Dist"), B=op(g, "Add_DoubleDouble", A=g.get("NoticeCm"), B=50.0)),
                                op(g, "LessEqual_DoubleDouble", A=g.get("StateT"), B=g.get("ChatSecs")))))
    g.run(ME + "SetClip", Id=CHATTER_CLIP)
    g.run(ME + "FaceTo", P=g.get("ChatSpot"))
    n = op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=g.get("StateT"), B=op(g, "FMax", A=g.get("ChatBurstEvery"), B=0.05)))
    g.branch(op(g, "NotEqual_IntInt", A=n, B=g.get("ChatN")))
    g.set("ChatN", op(g, "FFloor", A=op(g, "Divide_DoubleDouble", A=g.get("StateT"), B=op(g, "FMax", A=g.get("ChatBurstEvery"), B=0.05))))
    g.set("Chatters", op(g, "Add_IntInt", A=g.get("Chatters"), B=1))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ChatterSound"),
          Location=op(g, "Add_VectorVector", A=g.get("Here"), B=op(g, "MakeVector", X=0.0, Y=0.0, Z=40.0)),
          VolumeMultiplier=g.get("ChatLevel"), PitchMultiplier=1.0)
    for i, pin in enumerate(fails):
        f = g.fork(pin, 600 + 250 * i)
        f.set("ChatCool", f.get("ChatCoolSecs"))
        near = op(f, "Less_DoubleDouble", A=f.get("Dist"), B=op(f, "Add_DoubleDouble", A=f.get("NoticeCm"), B=50.0))
        f.run(ME + "SetState", New=op(f, "SelectInt", A=STATES["notice"], B=STATES["home"], bPickA=near))


def prey_functions(bp, bird_class, flock_class):
    """#2928: outdoorcatbrain.js update's hunt (main.js prey(): squirrels on the ground, small birds sitting on the ground)."""
    bird_owner, flock_owner = bird_class.get_path_name(), flock_class.get_path_name()
    flat_d = lambda g, a, b: op(g, "VSizeXY", A=op(g, "Subtract_VectorVector", A=a, B=b))
    is_bird = lambda g: op(g, "EqualEqual_IntInt", A=g.get("PreyKind"), B=1)

    def on_ground(g, at):
        below = ground(g, at)
        return every(g, op(g, "NotEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")),
                     op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z_of(g, at), B=ground(g, at))), B=PREY_GROUND_CM))

    # PreyConsider: outdoorcatprey.js pickPrey's step for PreyCand (its loop PreyCandLoop, kind PreyCandKind: 0 squirrel, 1
    # bird): on the cat's walk grid's ground, within preyRange, nearer than the best so far (a bird's distance x birdBias)
    # and on a clear way
    g, _ = pp.function(bp, "PreyConsider")
    g.branch(valid(g, g.get("PreyCand")))
    at = g.pure("Actor:K2_GetActorLocation", target=g.get("PreyCand"))
    d = flat_d(g, at, g.get("Here"))
    bias = op(g, "SelectFloat", A=g.get("BirdBias"), B=1.0, bPickA=op(g, "EqualEqual_IntInt", A=g.get("PreyCandKind"), B=1))
    g.branch(every(g, on_ground(g, at), op(g, "Less_DoubleDouble", A=d, B=g.get("PreyRangeCm")),
                   op(g, "Less_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=d, B=bias), B=g.get("PreyBest"))))
    g.run(ME + "Clear", A=g.get("Here"), B=g.pure("Actor:K2_GetActorLocation", target=g.get("PreyCand")))
    g.branch(g.get("ClearOk"))
    at = g.pure("Actor:K2_GetActorLocation", target=g.get("PreyCand"))
    g.set("PreyBest", op(g, "Multiply_DoubleDouble", A=flat_d(g, at, g.get("Here")),
                         B=op(g, "SelectFloat", A=g.get("BirdBias"), B=1.0, bPickA=op(g, "EqualEqual_IntInt", A=g.get("PreyCandKind"), B=1))))
    g.set("PreyFound", True)
    g.set("PreyActor", g.get("PreyCand"))
    g.set("PreyLoop", g.get("PreyCandLoop"))
    g.set("PreyKind", g.get("PreyCandKind"))
    g.set("PreySpot", g.pure("Actor:K2_GetActorLocation", target=g.get("PreyCand")))

    # PreyScan (every tick after ReactTo): Stalking is the baked day's stalk outing (its Creep and Pounce, and the look after
    # them until it walks again: the web's kind 'stalk'); when ReactTo looked this tick and left the cat on its day or way
    # home, on the ground, off its huntCool, the visitor beyond notice and within the cull distance: the nearest prey
    # (pickPrey) and the hunt begins
    g, _ = pp.function(bp, "PreyScan")
    g.set("PreyCool", op(g, "FMax", A=op(g, "Subtract_DoubleDouble", A=g.get("PreyCool"), B=g.get("Dt")), B=0.0))
    clip = lambda c: op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=c)
    g.set("Stalking", either(g, clip(CREEP_CLIP), clip(POUNCE_CLIP),
                             every(g, g.get("Stalking"), op(g, "NotEqual_IntInt", A=g.get("SchedClip"), B=WALK_CLIP))))
    g.branch(every(g, either(g, is_state(g, "route"), is_state(g, "home")),
                   op(g, "EqualEqual_DoubleDouble", A=g.get("ReactT"), B=g.get("ReactEvery")),  # (ReactTo looked just now)
                   g.get("Stalking"), op(g, "LessEqual_DoubleDouble", A=g.get("PreyCool"), B=0.0),
                   op(g, "GreaterEqual_DoubleDouble", A=g.get("Dist"), B=g.get("NoticeCm")),
                   op(g, "Less_DoubleDouble", A=g.get("Dist"), B=g.get("DrawCm"))))
    below = ground(g, g.get("Here"))
    g.branch(every(g, op(g, "NotEqual_DoubleDouble", A=below, B=g.get("WalkBlocked")),
                   op(g, "Less_DoubleDouble", A=op(g, "Abs", A=op(g, "Subtract_DoubleDouble", A=z_of(g, g.get("Here")), B=below)), B=10.0)))
    g.set("PreyRefreshT", op(g, "Subtract_DoubleDouble", A=g.get("PreyRefreshT"), B=g.get("ReactEvery")))
    fresh = g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("PreyRefreshT"), B=0.0))
    g.set("PreyRefreshT", BIRD_REFRESH)
    g.set("Squirrels", g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=SQUIRREL_TAG))
    g.set("BirdLoops", g.pure("GameplayStatics:GetAllActorsWithTag", result="OutActors", Tag=BIRD_LOOP_TAG))
    join(g, g.exec, fresh)
    g.set("PreyFound", False)
    g.set("PreyBest", 1.0e9)
    squirrel, _, done = g.loop(g.get("Squirrels"))
    g.set("PreyCand", squirrel)
    g.set("PreyCandLoop", squirrel)
    g.set("PreyCandKind", 0)
    g.run(ME + "PreyConsider")
    b = g.fork(done, 500)
    loop, _, done = b.loop(b.get("BirdLoops"))
    bird = b.cast(loop, ["CastToActor"], u.Actor.static_class(), bird_class)
    b.branch(b.get("Visible", bird_owner, bird))  # (its flock shown: daylight, fair weather, the eye in its area)
    b.set("PreyCand", b.get("Bird", bird_owner, bird))
    b.set("PreyCandLoop", loop)
    b.set("PreyCandKind", 1)
    b.run(ME + "PreyConsider")
    e = b.fork(done, 800)
    e.branch(e.get("PreyFound"))
    e.set("PreyWait", 0.0)
    e.set("Hunts", op(e, "Add_IntInt", A=e.get("Hunts"), B=1))
    e.run(ME + "SetState", New=STATES["prey"])

    # PreyCheck -> PreyOk, PreyAt: the prey is still there: within 1.5 m of where it was, on the ground, a bird still shown
    g, _ = pp.function(bp, "PreyCheck")
    g.set("PreyOk", False)
    g.branch(valid(g, g.get("PreyActor")))
    g.set("PreyAt", g.pure("Actor:K2_GetActorLocation", target=g.get("PreyActor")))
    g.branch(every(g, on_ground(g, g.get("PreyAt")), op(g, "Less_DoubleDouble", A=flat_d(g, g.get("PreyAt"), g.get("PreySpot")), B=PREY_KEEP_CM)))
    squirrel = g.branch(is_bird(g))
    bird = g.cast(g.get("PreyLoop"), ["CastToActor"], u.Actor.static_class(), bird_class)
    g.branch(g.get("Visible", bird_owner, bird))
    g.set("PreyOk", True)
    g.fork(squirrel, 400).set("PreyOk", True)

    # FlushPrey: the bird's flock flies off, as small_birds.py's flush when the eye comes near (the web's flock flees the
    # leaping cat: its threat at the full flush distance): while it sits on the stay, its clock jumps to the stay's departure
    g, _ = pp.function(bp, "FlushPrey")
    bird = g.cast(g.get("PreyLoop"), ["CastToActor"], u.Actor.static_class(), bird_class)
    flock = g.cast(g.get("Flock", bird_owner, bird), ["CastToActor"], u.Actor.static_class(), flock_class)
    key = g.get("Key", flock_owner, flock)
    g.branch(every(g, op(g, "GreaterEqual_IntInt", A=key, B=0),
                   op(g, "Less_IntInt", A=key, B=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Times", flock_owner, flock)))))
    clock = g.get("Clock", flock_owner, flock)
    until = g.item(g.get("Untils", flock_owner, flock), g.get("Key", flock_owner, flock))
    g.branch(every(g, op(g, "GreaterEqual_DoubleDouble", A=clock, B=g.item(g.get("Times", flock_owner, flock), g.get("Key", flock_owner, flock))),
                   op(g, "Less_DoubleDouble", A=clock, B=until)))
    g.set("Offset", op(g, "Add_DoubleDouble", A=g.get("Offset", flock_owner, flock),
                       B=op(g, "Subtract_DoubleDouble", A=g.item(g.get("Untils", flock_owner, flock), g.get("Key", flock_owner, flock)),
                            B=g.get("Clock", flock_owner, flock))), flock_owner, flock)
    g.set("Flushes", op(g, "Add_IntInt", A=g.get("Flushes", flock_owner, flock), B=1), flock_owner, flock)
    g.set("CalmUntil", op(g, "Add_DoubleDouble", A=g.pure("KismetSystemLibrary:GetGameTimeInSeconds"), B=FLOCK_CALM), flock_owner, flock)
    g.set("PreyFlushes", op(g, "Add_IntInt", A=g.get("PreyFlushes"), B=1))

    # StartLeap: outdoorcatprey.js leapTo at LeapAim (at most leapLen, 85 % of the way: it lands short) on a clear way: the
    # leap (the Pounce clip from its hop), a bird's flock flies off; a blocked way: home
    g, _ = pp.function(bp, "StartLeap")
    d = op(g, "FMax", A=flat_d(g, g.get("LeapAim"), g.get("Here")), B=1.0)
    way = op(g, "Divide_VectorFloat", A=flat_vec(g, op(g, "Subtract_VectorVector", A=g.get("LeapAim"), B=g.get("Here"))), B=d)
    g.set("LeapTo", op(g, "Add_VectorVector", A=g.get("Here"), B=op(g, "Multiply_VectorFloat", A=way,
                                                                     B=op(g, "FMin", A=g.get("LeapLenCm"), B=op(g, "Multiply_DoubleDouble", A=d, B=0.85)))))
    g.run(ME + "Clear", A=g.get("Here"), B=g.get("LeapTo"))
    blocked = g.branch(g.get("ClearOk"))
    to = g.get("LeapTo")
    g.set("LeapTo", op(g, "MakeVector", X=g.pure("KismetMathLibrary:BreakVector", InVec=to, result="X"),
                       Y=g.pure("KismetMathLibrary:BreakVector", InVec=to, result="Y"), Z=ground(g, to)))
    g.set("LeapFrom", g.get("Here"))
    g.set("LeapYaw", face_yaw(g, op(g, "Subtract_VectorVector", A=g.get("LeapAim"), B=g.get("Here"))))
    g.set("Yaw", g.get("LeapYaw"))
    g.run(ME + "SetState", New=STATES["leap"])
    g.set("Leaps", op(g, "Add_IntInt", A=g.get("Leaps"), B=1))
    g.set("ActiveClip", POUNCE_CLIP)
    g.run("SkeletalMeshComponent:PlayAnimation", g.get("Figure"), NewAnimToPlay=g.item(g.get("Clips"), POUNCE_CLIP), bLooping=False)
    g.run("SkeletalMeshComponent:SetPosition", g.get("Figure"), InPos=LEAP_CLIP_AT, bFireNotifies=False)
    g.run("SkeletalMeshComponent:SetPlayRate", g.get("Figure"), Rate=1.0)
    g.branch(is_bird(g))
    g.run(ME + "FlushPrey")
    g.fork(blocked, 500).run(ME + "SetState", New=STATES["home"])

    # PreyBehave (prey, leap): outdoorcatbrain.js 'prey': creep up to it (StopCm short: a bird's `stop`, a squirrel's 1.8 m),
    # crouch and watch; at a bird, within stop + 0.12 m for `wait` s: the leap. Gone (a bird's flock lifted) close by: it
    # leaps at the empty spot anyway; gone, the stalk over or its time up (a bird's giveUp, a squirrel's 25 s): home.
    # 'leap': leapPose's way forward over leapSecs, then it looks `after` s; then huntCool and home.
    g, _ = pp.function(bp, "PreyBehave")
    leaping = g.branch(is_state(g, "prey"))
    g.run(ME + "PreyCheck")
    gone = g.branch(g.get("PreyOk"))
    ends = g.branch(every(g, g.get("Stalking"), op(g, "LessEqual_DoubleDouble", A=g.get("StateT"),
                                                      B=op(g, "SelectFloat", A=g.get("PreyGiveUp"), B=SQUIRREL_GIVE_UP, bPickA=is_bird(g)))))
    g.set("PreySpot", g.get("PreyAt"))
    g.set("Target", g.get("PreyAt"))
    g.set("Speed", g.get("CreepCm"))
    g.set("StopCm", op(g, "SelectFloat", A=g.get("PreyStopCm"), B=SQUIRREL_STOP_CM, bPickA=is_bird(g)))
    far = g.branch(every(g, is_bird(g), op(g, "LessEqual_DoubleDouble", A=flat_d(g, g.get("PreyAt"), g.get("Here")),
                                            B=op(g, "Add_DoubleDouble", A=g.get("PreyStopCm"), B=PREY_CLOSE_CM))))
    g.set("PreyWait", op(g, "Add_DoubleDouble", A=g.get("PreyWait"), B=g.get("Dt")))
    wait = g.branch(op(g, "GreaterEqual_DoubleDouble", A=g.get("PreyWait"), B=g.get("PreyWaitSecs")))
    g.set("LeapAim", g.get("PreySpot"))
    g.run(ME + "StartLeap")
    for i, pin in enumerate((wait, far)):
        w = g.fork(pin, 400 + 200 * i)
        w.run(ME + "Move")  # (standing: Settle's Crouch clip)
    e = g.fork(ends, 900)
    e.run(ME + "SetState", New=STATES["home"])
    e.run(ME + "Move")
    x = g.fork(gone, 1100)
    anyway = x.branch(every(x, is_bird(x), op(x, "Less_DoubleDouble", A=x.get("StateT"), B=x.get("PreyGiveUp")),
                            op(x, "Less_DoubleDouble", A=flat_d(x, x.get("PreySpot"), x.get("Here")),
                               B=op(x, "Add_DoubleDouble", A=x.get("PreyStopCm"), B=PREY_LEAP_ANYWAY_CM))))
    x.set("LeapAim", x.get("PreySpot"))
    x.run(ME + "StartLeap")
    y = x.fork(anyway, 1300)
    y.run(ME + "SetState", New=STATES["home"])
    y.run(ME + "Move")
    # the leap
    l = g.fork(leaping, 1600)
    k = op(l, "FClamp", Value=op(l, "Divide_DoubleDouble", A=op(l, "Divide_DoubleDouble", A=l.get("StateT"), B=op(l, "FMax", A=l.get("LeapSecs"), B=0.01)),
                                   B=0.75), Min=0.0, Max=1.0)
    fwd = op(l, "Multiply_DoubleDouble", A=op(l, "Multiply_DoubleDouble", A=k, B=k), B=op(l, "Subtract_DoubleDouble", A=3.0, B=op(l, "Multiply_DoubleDouble", A=2.0, B=k)))
    l.set("Here", op(l, "VLerp", A=l.get("LeapFrom"), B=l.get("LeapTo"), Alpha=fwd))
    l.run("Actor:K2_SetActorLocationAndRotation", l.get("Cat"), NewLocation=l.get("Here"),
          NewRotation=op(l, "MakeRotator", Roll=0.0, Pitch=0.0, Yaw=l.get("LeapYaw")), bSweep=False, bTeleport=True)
    l.branch(op(l, "GreaterEqual_DoubleDouble", A=l.get("StateT"), B=l.get("LeapSecs")))
    l.run(ME + "SetClip", Id=LOOK_UP_CLIP)  # (landed on nothing: it looks up after the bird)
    l.branch(op(l, "Greater_DoubleDouble", A=l.get("StateT"), B=op(l, "Add_DoubleDouble", A=l.get("LeapSecs"), B=l.get("LeapAfter"))))
    l.set("PreyCool", l.get("PreyCoolSecs"))
    l.run(ME + "SetState", New=STATES["home"])


def control_class():
    signature = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    existing = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if existing and ASSETS.get_metadata_tag(existing, "Lunden.OutdoorCatGraph") == signature:
        return existing.generated_class()
    if existing:
        pp.events(existing)
        for name in FUNCTIONS:
            BP.remove_function_graph(existing, name)
        bp = existing
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], DEST, u.Blueprint, factory)
    if not bp:
        raise RuntimeError("Could not create the outdoor cat controller")
    sky_class = u.load_class(None, SKY)
    if not sky_class:
        raise RuntimeError("BP_LundenSky is required for the outdoor cats' clock and weather")
    indoor_class = u.load_class(None, pp.class_path(INDOOR))
    if not indoor_class:
        raise RuntimeError("Build the indoor cat (build_indoor_cats.py) before the outdoor cats: they become it (#2928)")
    bird_class, flock_class = u.load_class(None, pp.class_path(SMALL_BIRD)), u.load_class(None, pp.class_path(BIRD_FLOCK))
    if not bird_class or not flock_class:
        raise RuntimeError("Build the site (build_site.py: small_birds.py) before the outdoor cats: they stalk its small birds (#2928)")
    fish_class = u.load_class(None, FO)
    if not fish_class:
        raise RuntimeError("Build the river fishing (build_river_fishing.py) before the outdoor cats: they eat its catches (#2928)")
    pp.variables(bp, VARIABLES)
    for name in VARIABLES:
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    say_hud.build(bp)  # #2928
    cat_found_function(bp)  # #2876
    count_function(bp)
    set_clip(bp)
    ground_at(bp)
    clear(bp)
    set_state(bp)
    go_away(bp)
    fade_graph(bp)  # #2928 (FadeTo, ClearFade, Fade: before the graphs that call them)
    find_key(bp)
    find_key(bp, "FindBfKey", "BfStarts", "BfKey")
    find_key(bp, "FindSnowKey", "SnowStarts", "SnowKey", "SnowClock")
    find_key(bp, "FindSeekKey", "SeekStarts", "SeekKey")
    window_check(bp, "SnowCheck", "FindSnowKey", "SnowStarts", "SnowEnds", "SnowClock", "SnowOut", False)
    window_check(bp, "SeekCheck", "FindSeekKey", "SeekStarts", "SeekEnds", "Clock", "SeekNow", True)
    load_day(bp)
    weather_graph(bp, sky_class)
    advance_graph(bp, sky_class)
    butterfly_graph(bp)
    react(bp)
    flee_aim(bp)
    step_graph(bp)
    settle(bp)
    move(bp)
    fish_functions(bp, fish_class)
    found_functions(bp)
    nuzzle_functions(bp)  # #2928
    chatter_functions(bp)
    prey_functions(bp, bird_class, flock_class)  # #2928: the hunt
    behave(bp)
    bird_threat(bp, flock_class)  # #2344
    try_take(bp, indoor_class)
    bound_graph(bp, indoor_class)
    visitor(bp)
    graph = pp.events(bp)
    pp.event(graph, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    graph.run(ME + "UpdateWeather")
    graph.run("KismetSystemLibrary:K2_SetTimer", FunctionName="UpdateWeather", Time=1.0, bLooping=True)
    tick = pp.event(graph, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    graph.run(ME + "AdvanceDay")
    graph.run(ME + "Visitor", Delta=pp.out(tick, "DeltaSeconds"))
    graph.run(ME + "Fade", Delta=pp.out(tick, "DeltaSeconds"))  # #2928
    graph.run(ME + "AdvanceButterfly")
    graph.run(ME + "BirdThreat", Delta=pp.out(tick, "DeltaSeconds"))  # #2344
    pp.compiled(bp)
    ASSETS.set_metadata_tag(bp, "Lunden.OutdoorCatGraph", signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the outdoor cat controller")
    return bp.generated_class()


def bird_threat(bp, flock_class):
    """BirdThreat(Delta): every THREAT_EVERY s a cat that is out (not away, not the ordinary cat) is a threat to every bird
    flock (small_birds.py Threat; main.js birdThreats): stalking a bird it comes `stalkFlush` x the flush distance near,
    walking or leaping the whole of it, sitting or lying `restFlush` x. The gulls only land on roofs out of a cat's reach."""
    owner = flock_class.get_path_name()
    g, p = pp.function(bp, "BirdThreat", [("Delta", pp.REAL)])
    g.set("ThreatT", op(g, "Subtract_DoubleDouble", A=g.get("ThreatT"), B=p["Delta"]))
    g.branch(op(g, "LessEqual_DoubleDouble", A=g.get("ThreatT"), B=0.0))
    g.set("ThreatT", THREAT_EVERY)
    g.branch(every(g, g.get("Out"), op(g, "Not_PreBool", A=is_state(g, "away")), op(g, "Not_PreBool", A=is_state(g, "bound")),
                   valid(g, g.get("Cat"))))
    known = g.fork(g.branch(op(g, "Greater_IntInt", A=g.pure(ARRAY + "Array_Length", TargetArray=g.get("Flocks")), B=0)), 300)
    known.set("Flocks", known.pure("GameplayStatics:GetAllActorsOfClass", result="OutActors", ActorClass=owner))
    moving = either(g, is_state(g, "leap"),
                    every(g, is_state(g, "route"), either(g, op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=WALK_CLIP),
                                                           op(g, "EqualEqual_IntInt", A=g.get("SchedClip"), B=CHASE_CLIP))),
                    every(g, op(g, "Not_PreBool", A=is_state(g, "route")), g.get("Walking")))
    stalking = every(g, is_state(g, "prey"), op(g, "EqualEqual_IntInt", A=g.get("PreyKind"), B=1))
    g.set("ThreatK", op(g, "SelectFloat", A=g.get("StalkFlush"),
                        B=op(g, "SelectFloat", A=1.0, B=g.get("RestFlush"), bPickA=moving), bPickA=stalking))
    actor, _, done = g.loop(g.get("Flocks"))
    flock = g.cast(actor, ["CastToActor"], u.Actor.static_class(), flock_class)
    g.run(owner + ":Threat", target=flock, At=g.pure("Actor:K2_GetActorLocation", target=g.get("Cat")), K=g.get("ThreatK"))


def day_values(day, flight):
    return {"Times": [float(t) for t in day["times"]], "Positions": [u.Vector(*p) for p in day["cm"]],
            "Rotations": [u.Rotator(roll=r, pitch=0.0, yaw=y) for y, r in zip(day["yaw"], day["roll"], strict=True)],
            "ClipIds": [int(c) for c in day["clip"]],
            "BfStarts": [float(c["start"]) for c in flight], "BfEnds": [float(c["end"]) for c in flight],
            "BfT0s": [float(c["t0"]) for c in flight], "BfT1s": [float(c["t1"]) for c in flight],
            "BfCentres": [u.Vector(*c["centre"]) for c in flight], "BfAmps": [u.Vector(*c["amp"]) for c in flight],
            "BfRates": [u.Vector(*c["rate"]) for c in flight],
            "SeekStarts": [float(a) for a, _ in day["seek"]], "SeekEnds": [float(b) for _, b in day["seek"]]}


def flight_values(flight):
    """FLIGHT (export-outdoor-cats.js) in cm: the butterfly's height sums."""
    return {"BfBase": 100.0 * flight["base"], "BfLift": 100.0 * flight["lift"], "BfRate": float(flight["rate"]),
            "BfWobble": 100.0 * flight["wobble"], "BfWobbleRate": float(flight["wobbleRate"]),
            "BfRiseIn": 100.0 * flight["riseIn"], "BfRiseOut": 100.0 * flight["riseOut"]}


def web_fade():
    """OUTDOOR_CATS.fade (s) from src/config.js (the export does not carry it): the cats' fade in and out (#2928)."""
    config = (PROJECT.parents[1] / "src/config.js").read_text(encoding="utf-8")
    block = re.search(r"export const OUTDOOR_CATS = \{(.*?)\n\};", config, re.S)
    value = re.search(r"\n  maxReturn: [\d.]+, away: [\d.]+, fade: ([\d.]+),", block.group(1)) if block else None
    if not value:
        raise RuntimeError("OUTDOOR_CATS.fade in src/config.js has another form")
    return float(value.group(1))


def web_social():
    """#2928: OUTDOOR_CATS.nuzzle and the chatter numbers of OUTDOOR_CATS.brain.hunt from src/config.js (the export carries
    neither): {variable: value} in Unreal units, plus ChatSecsMin / ChatSecsMax (chatterSecs)."""
    config = (PROJECT.parents[1] / "src/config.js").read_text(encoding="utf-8")
    block = re.search(r"export const OUTDOOR_CATS = \{(.*?)\n\};", config, re.S)
    nuzzle = re.search(r"\n  nuzzle: \{([^}]*)\}", block.group(1)) if block else None
    hunt = re.search(r"\n    hunt: \{([^}]*)\}", block.group(1)) if block else None
    if not nuzzle or not hunt:
        raise RuntimeError("OUTDOOR_CATS.nuzzle or brain.hunt in src/config.js has another form")
    rows = [dict((k, v) for k, v in re.findall(r"(\w+):\s*(\[[^\]]*\]|-?[\d.]+)", m.group(1))) for m in (nuzzle, hunt)]
    values = {}
    for table, row in ((NUZZLE_VARS, rows[0]), (CHATTER_VARS, rows[1])):
        for name, (key, factor) in table.items():
            if key not in row:
                raise RuntimeError(f"src/config.js OUTDOOR_CATS lacks {key}: update build_outdoor_cats.py")
            values[name] = float(row[key]) * factor
    low, high = (float(v) for v in rows[1]["chatterSecs"].strip("[]").split(","))
    # the hunt (#2928): brain.preyRange and brain.creep, and brain.hunt's
    for name, (where, key, factor) in PREY_VARS.items():
        value = rows[1].get(key) if where == "hunt" else (re.search(rf"\n    [^\n]*\b{key}: ([\d.]+)", block.group(1)) or [None, None])[1]
        if value is None:
            raise RuntimeError(f"src/config.js OUTDOOR_CATS.brain lacks {key}: update build_outdoor_cats.py")
        values[name] = float(value) * factor
    return {**values, "ChatSecsMin": low, "ChatSecsMax": high}


def chatter_sound():
    """#2928: src/audio.js sfx.catChatter baked once: 8 quick dry clicks (band-passed noise 2300-3000 Hz, Q 2.2, 30 ms each,
    every 62-74 ms, gain 0.7-1; the web draws 7-10 of them anew each burst). Played at `level` (ChatLevel) per burst."""
    from tap_audio import EFFECTS
    import storage_audio
    assets = u.EditorAssetLibrary
    spec = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    sound = assets.load_asset(CHATTER_SOUND) if assets.does_asset_exist(CHATTER_SOUND) else None
    if sound and assets.get_metadata_tag(sound, "Lunden.ChatterSpec") == spec:
        return sound
    import random
    rng = random.Random(2182)
    mix = lift_audio.Mix(0.62, 2182)
    t = 0.0
    for _ in range(8):
        mix.noise(t, 0.03, "bandpass", 2300 + 700 * rng.random(), 2.2, 0.7 + 0.3 * rng.random(), attack=0.002)
        t += 0.062 + 0.012 * rng.random()
    staging = PROJECT / "Saved" / "LundenCatAudio"
    staging.mkdir(parents=True, exist_ok=True)
    name = CHATTER_SOUND.rsplit("/", 1)[1]
    wav = staging / (name + ".wav")
    lift_audio.write(wav, mix.out)
    task = u.AssetImportTask()
    for k, v in {"filename": str(wav), "destination_path": DEST, "destination_name": name, "automated": True,
                 "replace_existing": True}.items():
        task.set_editor_property(k, v)
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    sound = assets.load_asset(CHATTER_SOUND)
    if not isinstance(sound, u.SoundWave):
        raise RuntimeError(f"Could not import {wav}")
    storage_audio.build(PROJECT)
    sound.set_editor_property("looping", False)
    sound.set_editor_property("sound_class_object", assets.load_asset(EFFECTS))
    sound.set_editor_property("attenuation_settings", assets.load_asset(storage_audio.FOLDER + "/ATT_LundenStorage"))
    assets.set_metadata_tag(sound, "Lunden.ChatterSpec", spec)
    if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + CHATTER_SOUND)
    return sound


def nose_bone(figure, name):
    """The rig's nose bone (export-courtyard-cat.js names it `<prefix>-nose`)."""
    bones = [str(figure.get_bone_name(i)) for i in range(figure.get_num_bones())]
    found = [b for b in bones if b.lower().replace("_", "-").endswith("nose")]
    if len(found) != 1:
        raise RuntimeError(f"{name}'s rig must have one nose bone: {found} of {len(bones)}")
    return found[0]


def build(import_dir):
    spec = json.loads((import_dir / "measurements.json").read_text(encoding="utf-8"))["interaction"].get("outdoorCats")
    if not spec:
        u.log("LUNDEN_OUTDOOR_CATS skipped, not part of this export")
        return
    fade_seconds, fade_material = web_fade(), cat_fade.build()  # #2928
    rigs = {}
    for cat in spec["cats"]:
        stamp = read_stamp(cat["zone"])
        glb = import_dir / (cat["zone"] + ".glb")
        if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
            raise RuntimeError(f"Import the exact stamped {cat['zone']} assets before placing {cat['name']}")
        rig, clips, _ = model_assets(f"{GENERATED_ROOT}/{cat['zone']}", cat)
        rigs[cat["name"]] = (rig, clips)
    flights = spec["butterflies"]
    stamp = read_stamp(flights["zone"])
    glb = import_dir / (flights["zone"] + ".glb")
    if not stamp or not glb.is_file() or stamp["export"]["sha256"] != sha256_file(glb):
        raise RuntimeError(f"Import the exact stamped {flights['zone']} assets before placing the butterflies")
    butterflies = cat_butterflies.meshes_in(f"{GENERATED_ROOT}/{flights['zone']}", flights["nodes"])
    names = spec["clipNames"]
    if spec["variants"] != VARIANTS or (names[CHASE_CLIP], names[WALK_CLIP], names[LOOK_CLIP]) != ("Chase", "Walk", "Look") \
            or len(names) <= EAT_CLIP or names[EAT_CLIP] != "Eat" \
            or (names[CREEP_CLIP], names[POUNCE_CLIP], names[SNIFF_CLIP], names[SLEEP_CLIP]) != ("Creep", "Pounce", "Sniff", "Sleep") \
            or names[NUZZLE_CLIP:LOOK_UP_CLIP + 1] != ["Nuzzle", "Chatter", "Crouch", "LookUp"] \
            or any(abs(c["clips"][NUZZLE_CLIP]["seconds"] - NUZZLE_SECS) > 1e-3 for c in spec["cats"]):
        raise RuntimeError("export-outdoor-cats.js VARIANTS or CAT_CLIPS changed: update build_outdoor_cats.py")
    missing = [key for key in VISITOR_VARS.values() if key not in spec["visitor"]]
    if missing:
        raise RuntimeError(f"measurements.json outdoorCats.visitor lacks {missing}: re-export with this commit (#2928)")
    visitor_values = {name: float(spec["visitor"][key]) for name, key in VISITOR_VARS.items()}
    # #2928: the ordinary cat's model of each cat's breed and coat (BP_LundenIndoorCat's figures are the indoor export's cats)
    indoor = json.loads((import_dir / "measurements.json").read_text(encoding="utf-8"))["interaction"].get("indoorCats") or {"cats": []}
    models = {(c["breed"], c["coat"]): i for i, c in enumerate(indoor["cats"]) if not c.get("kitten")}
    # #2928: the hunt's round, the meow, purr and chew
    hunt = spec.get("hunt")
    if not hunt or any("hunt" not in cat for cat in spec["cats"]):
        raise RuntimeError("measurements.json outdoorCats lacks the hunt: re-export with this commit (#2928)")
    names_in_round = hunt["names"]
    if set(names_in_round) != {cat["name"] for cat in spec["cats"]} or len(names_in_round) > 30:
        raise RuntimeError(f"The hunt's cats must be the outdoor cats, Kanel too (#2344): re-export with this commit ({names_in_round})")
    sounds = cat_audio.build(PROJECT)
    chew = hob_audio.build(PROJECT)["Chew"]
    hunt_values = {"HuntBits": [1 << i for i in range(len(names_in_round))], "HuntTotal": len(names_in_round),
                   "HuntSpan": 1 << len(names_in_round), "HuntMaxLevel": int(hunt["maxLevel"]), "NearCm": float(hunt["nearCm"]),
                   "ChewSound": chew, "DrawCm": float(spec["drawDistanceCm"])}
    social_values, chatter = web_social(), chatter_sound()  # #2928
    controller_class = control_class()
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the courtyard interaction level before adding the outdoor cats")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    for actor in actors.get_all_level_actors():
        # (and #2344: Kanel's former patrol and its figure, spawned by build_courtyard_cat.py before)
        if any(str(tag).startswith(("outdoor-cat:", "outdoor-cat-day:", "outdoor-cat-butterfly:", "courtyard-cat:", "cat-patrol:"))
               for tag in actor.tags):
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace a previous outdoor cat actor")
    keys = flight_keys = walk_cells = 0
    controllers = []
    for n, cat in enumerate(spec["cats"]):
        rig, clips = rigs[cat["name"]]
        days = {f"{season.capitalize()}{v}": day_values(cat["days"][season][v], cat["butterfly"]["days"][season][v])
                for season in SEASONS for v in range(VARIANTS)}
        start, turn = days["Summer0"]["Positions"][0], days["Summer0"]["Rotations"][0]
        figure_actor = actors.spawn_actor_from_class(u.SkeletalMeshActor, start, turn)
        figure_actor.set_actor_label(cat["name"])
        figure_actor.tags = [u.Name(f"outdoor-cat:{cat['name']}"), u.Name(f"cat-breed:{cat['breed']}"),
                             u.Name(f"cat-coat:{cat['coat']}"), u.Name(f"cat-area:{cat['area']}")]
        if cat["name"] == "Kanel":  # (#2344: the tag Djurboken and the world clock find Kanel by)
            figure_actor.tags = list(figure_actor.tags) + [u.Name("courtyard-cat:Kanel")]
        figure = figure_actor.skeletal_mesh_component
        figure.set_skeletal_mesh_asset(rig)
        figure.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        figure.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        figure.set_mobility(u.ComponentMobility.MOVABLE)
        figure.set_cull_distance(spec["drawDistanceCm"])
        figure.play_animation(clips[spec["clipNames"].index("Look")], True)
        # #2926: its butterfly, hidden until its flight shows it; tiny, so no shadow (the web's mesh casts none)
        butterfly = actors.spawn_actor_from_class(u.StaticMeshActor, start, u.Rotator())
        butterfly.set_actor_label(f"{cat['name']} butterfly")
        butterfly.tags = [u.Name(f"outdoor-cat-butterfly:{cat['name']}")]
        wings = butterfly.static_mesh_component
        wings.set_mobility(u.ComponentMobility.MOVABLE)
        wings.set_static_mesh(butterflies[cat["butterfly"]["node"]])
        wings.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        wings.set_cast_shadow(False)
        wings.set_cull_distance(flights["drawDistanceCm"])
        wings.set_editor_property("bounds_scale", 3.0)  # (the wings hinge out of the mesh's own bounds)
        wings.set_custom_primitive_data_float(0, (n * BUTTERFLY_PHASE) % 6.283)
        butterfly.set_actor_hidden_in_game(True)
        controller = actors.spawn_actor_from_class(controller_class, start, u.Rotator())
        controller.set_actor_label(f"{cat['name']} day")
        controller.tags = [u.Name(f"outdoor-cat-day:{cat['name']}")]
        values = {"Cat": figure_actor, "Figure": figure, "Clips": clips, "SummerMonths": spec["summerMonths"], "Butterfly": butterfly,
                  "MaxRain": spec["dryWeatherMax"], "ActiveClip": -1, **flight_values(flights["flight"]),
                  "Alpha": 0.0, "FadeSeconds": fade_seconds, "FadeMaterial": fade_material,  # #2928 (fades in, as the web's alpha 0)
                  # #2928: snow-day windows (variant v's at v days' seconds on), the visitor layer and the walk grid
                  "SnowStarts": [float(v * 86400 + a) for v, w in enumerate(cat["snow"]) for a, _ in w],
                  "SnowEnds": [float(v * 86400 + b) for v, w in enumerate(cat["snow"]) for _, b in w],
                  **visitor_values, "Social": float(cat["social"]), "Shy": float(cat["shy"]), "React": True,
                  "CatName": cat["name"], "OrdinaryFigure": models.get((cat["breed"], cat["coat"]), -1),
                  "WalkX0": float(cat["walk"]["x0"]), "WalkY0": float(cat["walk"]["y0"]), "WalkCell": float(cat["walk"]["cellCm"]),
                  "WalkNx": int(cat["walk"]["nx"]), "WalkNy": int(cat["walk"]["ny"]), "WalkCm": [int(v) for v in cat["walk"]["cm"]],
                  "WalkJ0": [int(v) for v in cat["walk"]["j0"]], "WalkStart": [int(v) for v in cat["walk"]["start"]],
                  "WalkLen": [int(v) for v in cat["walk"]["len"]],
                  # #2928: a fish, the found badge and the hunt
                  **hunt_values, "Curious": float(cat["curious"]), "Lazy": float(cat["lazy"]), "Pitch": float(cat["pitch"]),
                  "Size": float(cat["size"]), "Rare": bool(cat["rare"]), "Breed": cat["breed"],
                  "DiscoveryId": f"cat:{cat['breed']}:{cat['coat']}:adult",  # src/bestiary.js catEntryId (build_bestiary.py ObserveActs)
                  "CoatLabel": cat["coat"] if cat["breed"] == "huskatt" else f"{cat['breed']} ({cat['coat']})", "FishIndex": -1, "HuntIndex": int(cat["hunt"]),
                  "MeowSound": sounds[cat_audio.VOICES[cat["voice"]]], "PurrSound": sounds["purr"][("Fish", cat_audio.VOICES[cat["voice"]])]}
        # #2928: nuzzling and chattering (the pair's lead scans the later cats: Peers, set below)
        values.update({**social_values, "Area": cat["area"], "NoseBone": nose_bone(figure, cat["name"]), "Me": controller,
                       "NzScanT": 0.27 * n, "ChatScanT": 0.05 * n, "ChatterSound": chatter, "WasWalking": True,
                       "PreyRefreshT": 0.0})
        for day, arrays in days.items():
            values.update({day + name: value for name, value in arrays.items()})
        controller.set_editor_properties(values)
        controllers.append(controller)
        keys += sum(len(d["Times"]) for d in days.values())
        flight_keys += sum(len(d["BfStarts"]) for d in days.values())
        walk_cells += len(cat["walk"]["cm"])
    for n, controller in enumerate(controllers):
        controller.set_editor_property("Peers", controllers[n + 1:])
    if not levels.save_map(world, LEVEL):
        raise RuntimeError("Could not save the generated courtyard interaction level")
    takeable = sum(1 for cat in spec["cats"] if (cat["breed"], cat["coat"]) in models)
    if takeable < len(spec["cats"]):
        u.log_warning(f"LUNDEN_OUTDOOR_CATS only {takeable} of {len(spec['cats'])} cats have an ordinary cat model of their breed and coat")
    u.log(f"LUNDEN_OUTDOOR_CATS_OK {len(spec['cats'])} cats, {keys} schedule keys, {flight_keys} butterfly chases, "
          f"{walk_cells} walk cells, {takeable} can become the ordinary cat, "
          f"{sum(1 for i, a in enumerate(spec['cats']) for b in spec['cats'][i + 1:] if a['area'] == b['area'])} pairs may nuzzle, "
          f"stalking prey within {social_values['PreyRangeCm']:.0f} cm")


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else PROJECT / "Import")
