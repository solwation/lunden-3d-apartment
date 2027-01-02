"""#2947: a player crouched all the way down and still, with a squirrel nut in the hand, lures a squirrel on the ground: it
creeps up to the hand, takes the nut, chirps and sends up hearts (src/squirrels.js watchPlayer / take / fedBy / chirp,
src/squirrelbrain.js onGround / approach / take; #1686, #1699), installed into BP_LundenSquirrel by squirrels.py.

The web's rule: the visitor lures while crouched (player.crouched), still (under SQUIRRELS.still m/s for `stillFor` s) and
holding a squirrel nut the room says is theirs (not awaiting an answer). A squirrel on the ground within its look's `lure`
range comes (approach): it creeps at SQUIRRELS.run x 0.7 x its speed x a stop-and-go factor towards the hand, `handAhead`
in front of the eye, stops `reach` from it, sits up for `take` s (take) and takes the nut. The hand empties, the bestiary
records `squirrel:<name>` `feed`, main.js counts squirrelFeeds, the squirrel chirps (sfx.chirp at its own pitch) and
SQUIRRELS.hearts hearts burst at it; then it runs up a trunk with the nut (startToTree(true)). The lure ending (getting up,
moving, the nut gone) or the hand more than 1.4 x its range away ends the approach: within 3 m it flees up a trunk, else
it carries on. A lured squirrel is not frightened by the touch rule (squirrels.js onScare: `d < touch && !lure`).

Unreal (values from measurements.json site.squirrels.scare.lure and each look's lureCm, export-squirrels.js lureRows):
  WatchLure (each tick on the baked day): Lure, the still time (the pawn's ground speed), HandAt (HandAheadCm along the
    camera's flat forward) and the nut: BP_LundenSharedNuts holds one (HeldSlot) and waits for no answer (Pending).
  FeedCheck (after ScareCheck): a squirrel out on the ground (squirrel_scare.py OnGround) within its LureCm leaves its
    baked day (Off, Phase 10).
  FeedStep (while Off with Phase >= 10): 10 creeps to the hand (squirrel_scare.py RunTo), 11 sits facing it for
    TakeSeconds and takes the nut: BP_LundenSharedNuts.SendSharedNutCommand `shared sq f slot born animal` (the launcher's
    SharedSquirrels.cs tells the room as the web's solo SquirrelSync.feed does), then StartFlight: the scare's flight up its
    nearest baked climb, clinging and back into its day (squirrel_scare.py phases 1-5, not counted as a scare).
  FeedReward (each tick): when the room has committed the feed (BP_LundenSharedNuts FedCount, LastFedKey
    `slot:born:animal` from the launcher's `sq-fed` row) and the animal is this one: Feeds, CountStat squirrelFeeds, the
    chirp (SW_LundenSquirrelChirp<pitch>, baked from sfx.chirp) and the hearts (BP_LundenKissHearts at HeartScale, SQUIRRELS.hearts of its ten), and
    BPC_LundenBestiary.Record(`squirrel:<name>`, `feed`). The web's fedBy does the same on the room's 'F'; this also covers
    a web leader feeding a squirrel from this player's hand.
Deviations: every nut in Unreal comes from the shared room (BP_LundenSharedNuts), so feeding needs the room: a Windows
player alone near the squirrels leads silently and its baked squirrels take the nut (the web's solo player in a room);
while a web leader leads, its brain does the luring. The approach runs straight (no walkable rule, as the scare's flight).
The lure tests the pawn's ground speed, not the camera's smoothed speed. The take shows the eat clip without
the sit-up rise. After the take it clings for the scare's calm time before it comes down. A refused feed shows the shared
nuts' put notice. Without lure rows (an export before #2947's feed) LureCm is 0 and nothing is lured.
"""

import hashlib
from pathlib import Path

import unreal as u

import player_parts as pp
import squirrel_scare
from build_stats import count_function
from lift_audio import Mix, write

V, R, I, B = pp.VEC, pp.REAL, pp.INT, pp.BOOL
K = "KismetSystemLibrary:"
S = "KismetStringLibrary:"
NUTS = "/Game/Lunden/Network/Shared/BP_LundenSharedNuts"
HEARTS = "/Game/Lunden/Network/Shared/BP_LundenKissHearts"
BESTIARY = "/Game/Lunden/Bestiary/BPC_LundenBestiary"
AUDIO = "/Game/Lunden/Generated/SquirrelAudio"  # outside the squirrel zones (their import stamps)
SPEC_TAG = "Lunden.SquirrelChirpSpec"
TRANSCRIBED = "79a5a67cacc772ffd1afe30fe6c93f2dc7316525e0f2e553108ee1a06adc7c95"  # src/audio.js chirp(), to its closing "},"
RUN, EAT = 1, 4  # export-squirrels.js SQUIRREL_CLIPS run and eat
FLEE = 1  # squirrel_scare.py ScareStep phase 1 (to the trunk)
APPROACH, TAKE = 10, 11

ACTOR = pp.BP.get_object_reference_type(u.Actor.static_class())
SOUND = pp.BP.get_object_reference_type(u.SoundBase.static_class())
VARS = {
    "Lure": B, "LureCm": R, "StillCm": R, "StillSeconds": R, "HandAheadCm": R, "ReachCm": R, "ApproachCm": R,
    "TakeSeconds": R, "QuitFactor": R, "FleeNearCm": R, "StillT": R, "HandAt": V, "LurePlayer": V, "Nuts": ACTOR,
    "FeedT": R, "Lures": I, "Takes": I, "Feeds": I, "SeenFed": I, "ChirpSound": SOUND, "LookScale": R, "FeedHeartScale": R, "FeedHeartCount": I,
    "FeedHearts": ACTOR, "Creep": R, "HandGap": R, "FedParts": pp.array(pp.STRING),
}
FUNCTIONS = ("FindNuts", "WatchLure", "StartFlight", "StartFeed", "QuitFeed", "FeedCheck", "SendFeed", "FeedStep",
             "CountStat", "FeedReward")


def now(g):
    return g.pure(K + "GetGameTimeInSeconds")


def nuts_class():
    return u.load_class(None, pp.class_path(NUTS))


def web_body(repo):
    text = (repo / "src/audio.js").read_text(encoding="utf-8").replace("\r\n", "\n")
    start = text.index("  chirp(pos, pitch = 1) {")
    return text[start:text.index("\n  },", start)]


def bake(chirp, pitch):
    """sfx.chirp(pos, pitch): `notes` rising sine chirps `gap` s apart, `dur` s each, from hz x pitch (x 1.06 on the odd
    ones) up by x`rise` at 0.6 with the octave at 0.12, through out(pos, gain): the float samples."""
    notes, gap, dur = int(chirp["notes"]), float(chirp["gap"]), float(chirp["dur"])
    m = Mix((notes - 1) * gap + dur + 0.06, 2947 + round(pitch * 100))
    for i in range(notes):
        hz = chirp["hz"] * pitch * (1 + (i % 2) * 0.06)
        m.tone(i * gap, dur, hz, hz * chirp["rise"], 0.6)
        m.tone(i * gap, dur, hz * 2, hz * 2 * chirp["rise"], 0.12)
    return [v * chirp["gain"] for v in m.out]


def pitch_of(index, jitter):
    """squirrels.js chirp: k = the animal's index - 1, pitch 1 + k x pitchJitter."""
    return 1 + (index - 1) * jitter


def chirp_sounds(project, chirp, count):
    """One SoundWave per squirrel (its pitch), in the Effects class with out()'s panner (inverse, `ref` m)."""
    from tap_audio import EFFECTS
    body = hashlib.sha256(web_body(project.parents[1]).encode()).hexdigest()
    if body != TRANSCRIBED:
        raise RuntimeError("src/audio.js sfx.chirp changed: transcribe it again in squirrel_feed.py (#2947)")
    assets = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    effects = assets.load_asset(EFFECTS)
    if not effects:
        raise RuntimeError(f"Missing sound class {EFFECTS} (build_audio.py)")
    module = hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    att_path = AUDIO + "/ATT_LundenSquirrelChirp"
    att = assets.load_asset(att_path) if assets.does_asset_exist(att_path) else None
    if not att:
        att = tools.create_asset("ATT_LundenSquirrelChirp", AUDIO, u.SoundAttenuation, u.SoundAttenuationFactory())
    settings = att.get_editor_property("attenuation")
    settings.set_editor_property("distance_algorithm", u.AttenuationDistanceModel.INVERSE)
    settings.set_editor_property("attenuation_shape_extents", u.Vector(float(chirp["ref"]) * 100, 0, 0))  # out(pos, gain, ref)
    settings.set_editor_property("falloff_distance", 5000.0)
    att.set_editor_property("attenuation", settings)
    if not assets.save_loaded_asset(att, only_if_is_dirty=False):
        raise RuntimeError("Could not save " + att_path)
    staging = project / "Saved" / "LundenSquirrelChirp"
    staging.mkdir(parents=True, exist_ok=True)
    sounds = []
    for index in range(count):
        pitch = pitch_of(index, float(chirp["pitchJitter"]))
        name = f"SW_LundenSquirrelChirp{round(pitch * 100)}"
        path = AUDIO + "/" + name
        spec = hashlib.sha256((module + repr(sorted(chirp.items())) + repr(pitch)).encode()).hexdigest()
        sound = assets.load_asset(path) if assets.does_asset_exist(path) else None
        if not sound or assets.get_metadata_tag(sound, SPEC_TAG) != spec:
            wav = staging / (name + ".wav")
            write(wav, bake(chirp, pitch))
            task = u.AssetImportTask()
            for k, v in {"filename": str(wav), "destination_path": AUDIO, "destination_name": name,
                         "automated": True, "replace_existing": True}.items():
                task.set_editor_property(k, v)
            tools.import_asset_tasks([task])
            sound = assets.load_asset(path)
            if not isinstance(sound, u.SoundWave):
                raise RuntimeError(f"Could not import {wav}")
            sound.set_editor_property("looping", False)
            sound.set_editor_property("sound_class_object", effects)
            sound.set_editor_property("attenuation_settings", att)
            assets.set_metadata_tag(sound, SPEC_TAG, spec)
            if not assets.save_loaded_asset(sound, only_if_is_dirty=False):
                raise RuntimeError(f"Could not save {path}")
        sounds.append(sound)
    return sounds


def defaults(spec, row, index, sounds):
    """The instance values of one squirrel's feed layer (LureCm 0 without the export's lure rows)."""
    scare = spec["scare"]
    lure, look = scare.get("lure"), scare["animals"][index]
    if not lure or "lureCm" not in look:
        return {"LureCm": 0.0, "LookScale": float(row["scale"])}
    return {"LureCm": float(look["lureCm"]), "StillCm": float(lure["stillCmPerSec"]), "StillSeconds": float(lure["stillSeconds"]),
            "HandAheadCm": float(lure["handAheadCm"]), "ReachCm": float(lure["reachCm"]),
            "ApproachCm": float(lure["approachCmPerSec"]), "TakeSeconds": float(lure["takeSeconds"]),
            "QuitFactor": float(lure["quitFactor"]), "FleeNearCm": float(lure["fleeNearCm"]),
            "FeedHeartScale": float(lure["heartScale"]), "FeedHeartCount": int(lure["hearts"]), "LookScale": float(row["scale"]),
            "ChirpSound": sounds[index] if sounds else None}


def find_nuts(bp):
    g, _ = pp.function(bp, "FindNuts")
    g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Nuts"))))
    g.set("Nuts", g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(NUTS)))


def nuts_of(g):
    """The shared nuts actor, cast (the chain goes on only when it exists)."""
    g.branch(g.pure(K + "IsValid", Object=g.get("Nuts")))
    return g.cast(g.get("Nuts"), ["CastToActor"], u.Actor.static_class(), nuts_class())


def watch_lure(bp, me):
    """WatchLure: squirrels.js watchPlayer's lure for the local player, its hand point and the still time."""
    g, _ = pp.function(bp, "WatchLure")
    g.set("Lure", False)
    pawn = g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    g.set("LurePlayer", g.pure("Actor:K2_GetActorLocation", target=pawn))
    speed = g.op("VSizeXY", A=g.pure("Actor:GetVelocity", target=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0)))
    dt = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    g.set("StillT", g.op("SelectFloat", A=g.op("Add_DoubleDouble", A=g.get("StillT"), B=dt), B=0.0,
                         bPickA=g.op("Less_DoubleDouble", A=speed, B=g.get("StillCm"))))
    cam = g.pure("GameplayStatics:GetPlayerCameraManager", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=cam))
    ahead = g.node_of("KismetMathLibrary:BreakVector", InVec=g.op("GetForwardVector", InRot=g.pure("PlayerCameraManager:GetCameraRotation", target=cam)))
    flat = g.op("Normal", A=g.op("MakeVector", X=pp.out(ahead, "X"), Y=pp.out(ahead, "Y"), Z=0.0), Tolerance=0.0001)
    g.set("HandAt", g.op("Add_VectorVector", A=g.get("LurePlayer"), B=g.op("Multiply_VectorFloat", A=flat, B=g.get("HandAheadCm"))))
    moves = g.pure("Pawn:GetMovementComponent", target=g.pure("GameplayStatics:GetPlayerCharacter", PlayerIndex=0))
    g.branch(g.pure("NavMovementComponent:IsCrouching", target=moves))
    g.branch(g.op("GreaterEqual_DoubleDouble", A=g.get("StillT"), B=g.get("StillSeconds")))
    g.run(me + "FindNuts")
    nuts = nuts_of(g)
    held = g.op("GreaterEqual_IntInt", A=g.get("HeldSlot", pp.class_path(NUTS), nuts), B=0)
    g.set("Lure", g.op("BooleanAND", A=held, B=g.op("Not_PreBool", A=g.get("Pending", pp.class_path(NUTS), nuts))))


def start_flight(bp):
    """StartFlight: from where it is, the scare's flight (squirrel_scare.py phase 1) to the foot of its nearest baked climb."""
    g, _ = pp.function(bp, "StartFlight")
    g.set("Off", True)
    g.set("Phase", FLEE)
    g.set("PhaseT", 0.0)
    g.set("Pick", 0)
    g.set("Best", 1e12)
    item, index, _ = g.loop(g.get("ClimbFrom"))
    g.branch(squirrel_scare.in_season(g, item))  # #3350: a trunk of this season's day
    d = g.op("Vector_Distance2D", V1=g.item(g.get("Positions"), item), V2=g.get("Here"))
    g.branch(g.op("Less_DoubleDouble", A=d, B=g.get("Best")))
    g.set("Best", d)
    g.set("Pick", index)


def start_feed(bp):
    g, _ = pp.function(bp, "StartFeed")
    g.set("Off", True)
    g.set("Phase", APPROACH)
    g.set("PhaseT", 0.0)
    g.set("FeedT", 0.0)
    g.set("Here", g.get("BakedAt"))
    g.set("HereRot", g.get("BakedRot"))
    g.set("Lures", g.op("Add_IntInt", A=g.get("Lures"), B=1))


def quit_feed(bp, me):
    """QuitFeed: squirrelbrain.js approach without the lure: within 3 m up a trunk, else back to its day (phase 5)."""
    g, _ = pp.function(bp, "QuitFeed")
    far = g.branch(g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=g.get("LurePlayer"), V2=g.get("Here")), B=g.get("FleeNearCm")))
    g.run(me + "StartFlight")
    f = g.fork(far, g.y + 300)
    f.set("Phase", 5)


def feed_check(bp, me):
    """FeedCheck (on the baked day, not Off): squirrelbrain.js onGround's lure: a ground squirrel within its range comes."""
    g, _ = pp.function(bp, "FeedCheck")
    g.branch(g.op("Not_PreBool", A=g.get("Off")))
    g.branch(g.get("Lure"))
    g.branch(g.op("Greater_DoubleDouble", A=g.get("LureCm"), B=0.0))
    g.branch(g.op("Less_DoubleDouble", A=g.op("Vector_Distance2D", V1=g.get("LurePlayer"), V2=g.get("BakedAt")), B=g.get("LureCm")))
    g.branch(g.pure(me + "OnGround", result="Yes"))
    g.run(me + "StartFeed")


def send_feed(bp, me):
    """SendFeed: the nut in the hand is this squirrel's (squirrels.js take: SquirrelSync.feed through the launcher)."""
    g, _ = pp.function(bp, "SendFeed")
    g.run(me + "FindNuts")
    nuts = nuts_of(g)
    owner = pp.class_path(NUTS)
    g.branch(g.op("BooleanAND", A=g.op("GreaterEqual_IntInt", A=g.get("HeldSlot", owner, nuts), B=0),
                  B=g.op("Not_PreBool", A=g.get("Pending", owner, nuts))))
    g.run(owner + ":SendSharedNutCommand", target=nuts, Action="f", Slot=g.get("HeldSlot", owner, nuts),
          Born=g.get("HeldBorn", owner, nuts), Extra=g.pure(S + "Concat_StrStr", A="\t", B=g.pure(S + "Conv_IntToString", InInt=g.get("Index"))))
    g.set("Takes", g.op("Add_IntInt", A=g.get("Takes"), B=1))


def feed_step(bp, me):
    """FeedStep (each tick while Off with Phase >= 10): 10 creep to the hand, 11 take."""
    g, _ = pp.function(bp, "FeedStep")
    dt = g.pure("GameplayStatics:GetWorldDeltaSeconds")
    take = g.branch(g.op("EqualEqual_IntInt", A=g.get("Phase"), B=APPROACH))
    # 10: creep up (squirrelbrain.js approach: stop-and-go, `reach` short of the hand)
    g.set("HandGap", g.op("Vector_Distance2D", V1=g.get("Here"), V2=g.get("HandAt")))
    ok = g.op("BooleanAND", A=g.get("Lure"), B=g.op("LessEqual_DoubleDouble", A=g.get("HandGap"),
                                                      B=g.op("Multiply_DoubleDouble", A=g.get("LureCm"), B=g.get("QuitFactor"))))
    quit_ = g.branch(ok)
    there = g.branch(g.op("Greater_DoubleDouble", A=g.get("HandGap"), B=g.get("ReachCm")))
    g.set("PhaseT", g.op("Add_DoubleDouble", A=g.get("PhaseT"), B=dt))
    g.set("Creep", g.op("Add_DoubleDouble", A=0.55, B=g.op("Multiply_DoubleDouble", A=0.45, B=g.op(
        "Abs", A=g.op("Sin", A=g.op("Multiply_DoubleDouble", A=g.get("PhaseT"), B=2.2))))))
    g.run(me + "RunTo", To=g.get("HandAt"), CmPerSec=g.op("Multiply_DoubleDouble", A=g.get("ApproachCm"),
                                                          B=g.op("Multiply_DoubleDouble", A=g.get("Speed"), B=g.get("Creep"))))
    g.run(me + "Place")
    g.run(me + "PlayClip", Clip=RUN, Rate=g.op("FMax", A=0.6, B=g.op("Multiply_DoubleDouble", A=g.get("Speed"), B=g.get("Creep"))))
    q = g.fork(quit_, g.y + 300)
    q.run(me + "QuitFeed")
    a = g.fork(there, g.y + 500)
    a.set("Phase", TAKE)
    a.set("FeedT", 0.0)
    # 11: take (sits facing the hand for `take` s, then the nut is its; off up a trunk with it)
    t = g.fork(take, g.y + 800)
    lost = t.branch(t.get("Lure"))
    t.set("FeedT", t.op("Add_DoubleDouble", A=t.get("FeedT"), B=dt))
    toward = t.op("Subtract_VectorVector", A=t.get("HandAt"), B=t.get("Here"))
    yaw = t.op("Subtract_DoubleDouble", A=t.pure("KismetMathLibrary:BreakRotator", result="Yaw", InRot=t.op("Conv_VectorToRotator", InVec=toward)),
               B=90.0)
    t.set("HereRot", t.op("MakeRotator", Roll=0.0, Pitch=0.0, Yaw=yaw))
    t.run(me + "Place")
    t.run(me + "PlayClip", Clip=EAT, Rate=1.0)
    t.branch(t.op("GreaterEqual_DoubleDouble", A=t.get("FeedT"), B=t.get("TakeSeconds")))
    t.run(me + "SendFeed")
    t.run(me + "StartFlight")
    t.fork(lost, t.y + 300).run(me + "QuitFeed")


def feed_reward(bp, me):
    """FeedReward (each tick): squirrels.js fedBy for the local feeder once the room committed it (the launcher's sq-fed)."""
    g, _ = pp.function(bp, "FeedReward")
    g.run(me + "FindNuts")
    nuts = nuts_of(g)
    owner = pp.class_path(NUTS)
    g.branch(g.op("NotEqual_IntInt", A=g.get("FedCount", owner, nuts), B=g.get("SeenFed")))
    g.set("SeenFed", g.get("FedCount", owner, nuts))
    g.set("FedParts", g.pure(S + "ParseIntoArray", SourceString=g.get("LastFedKey", owner, nuts), Delimiter=":", CullEmptyStrings=True))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("FedParts")), B=3))
    g.branch(g.op("EqualEqual_IntInt", A=g.pure(S + "Conv_StringToInt", InString=g.item(g.get("FedParts"), 2)), B=g.get("Index")))
    g.set("Feeds", g.op("Add_IntInt", A=g.get("Feeds"), B=1))
    g.set("FedNut", True)  # (the nut in its mouth up the trunk, squirrel_carry.py)
    g.run(me + "CountStat", Key="squirrelFeeds", Amount=1)  # src/main.js squirrels onFeed: bump('squirrelFeeds')
    at = g.op("Add_VectorVector", A=g.pure("Actor:K2_GetActorLocation", target=g.get("Animal")),
              B=g.op("MakeVector", X=0.0, Y=0.0, Z=g.op("Multiply_DoubleDouble", A=20.0, B=g.get("LookScale"))))
    g.run("GameplayStatics:PlaySoundAtLocation", Sound=g.get("ChirpSound"), Location=at)
    spawned = g.branch(g.op("Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("FeedHearts"))))
    # (the Spawn Actor From Class node, as shared_social.py)
    action = next(str(n) for n in g.g.list_available_nodes([]) if str(n).replace(" ", "").lower().endswith("spawnactorfromclass"))
    spawn = g.named(action)
    pp.feed(spawn, "Class", pp.class_path(HEARTS))
    pp.feed(spawn, "SpawnTransform", g.op("MakeTransform", Scale="1,1,1"))
    pp.feed(spawn, "CollisionHandlingOverride", "AlwaysSpawn")
    g.step(spawn)
    g.set("FeedHearts", pp.out(spawn, "ReturnValue"))
    h = g.fork(spawned, g.y + 300)
    join = h.named("Utilities|FlowControl|Sequence")
    h.step(join, exec_out="then_0")
    pp.link(g.exec, pp.inp(join, "execute"))
    h.branch(h.pure(K + "IsValid", Object=h.get("FeedHearts")))
    hearts = h.cast(h.get("FeedHearts"), ["CastToActor"], u.Actor.static_class(), u.load_class(None, pp.class_path(HEARTS)))
    h.set("HeartScale", h.get("FeedHeartScale"), pp.class_path(HEARTS), hearts)
    h.run("KismetArrayLibrary:Array_Resize", TargetArray=h.get("Hearts", pp.class_path(HEARTS), hearts), Size=h.get("FeedHeartCount"))  # (the kiss's ten less two: they stay hidden)
    at2 = h.op("Add_VectorVector", A=h.pure("Actor:K2_GetActorLocation", target=h.get("Animal")),
               B=h.op("MakeVector", X=0.0, Y=0.0, Z=h.op("Multiply_DoubleDouble", A=20.0, B=h.get("LookScale"))))
    h.run(pp.class_path(HEARTS) + ":Burst", hearts, At=at2)
    pc = h.pure("GameplayStatics:GetPlayerController", PlayerIndex=0)  # (the book lives on the player controller)
    h.branch(h.pure(K + "IsValid", Object=pc))
    book = pp.cast_component(h, h.pure("Actor:GetComponentByClass", target=pc, ComponentClass=pp.class_path(BESTIARY)), BESTIARY)
    h.run(pp.class_path(BESTIARY) + ":Record", book, Id=h.get("DiscoveryId"), Action="feed", Times=1)


def install(bp, me):
    """After squirrel_scare.install (OnGround, RunTo, Place, PlayClip) and before squirrel_share.install (Step calls these)."""
    find_nuts(bp)
    watch_lure(bp, me)
    start_flight(bp)
    start_feed(bp)
    quit_feed(bp, me)
    feed_check(bp, me)
    send_feed(bp, me)
    feed_step(bp, me)
    count_function(bp)
    feed_reward(bp, me)
