"""#2608: the web's real weather (src/realweather.js RealWeather.at) for the sky, on the always-loaded Interaction level.

    run-python.ps1 tools/unreal-engine/python/build_real_weather.py [--check | --force]

The stock UnrealGame runtime has no Blueprint HTTP or JSON, so the launcher (unreal/Launcher/WeatherBridge.cs) fetches the
site's hourly Open-Meteo series with the web's request, keeps the web's month cache in its profile (it survives a restart)
and publishes `weather.csv` (one string-table row per hour, key W<yyyyMMddHH>) in the directory it passes as
-LundenWeatherBridge=. Generated/RealWeather/BP_LundenRealWeather reads that table (at BeginPlay and every
TABLE_SECONDS), and each tick, before the sky (a tick prerequisite), blends the sky's hour exactly as RealWeather.at does:
temperature, strength, cloud cover and wind linearly between the hour and the next, the kind and the thunderstorm from the
hour that weighs more (rain ≤ 0.01: nothing falls). It then writes BP_LundenSky's Rain (rain or hail), Snow, Hail, Storm,
WeatherOvercast (the web's weather.overcast; the sky scales it × 0.7 under snow like weather.js) and, when the hour has wind,
WindSpeed and WindFromDeg (windsim.js windFrom of the blended vector). Temperature stays on the actor for later readers.

Snow cover (#2609): the row's 16th field is the cover src/snowcover.js shows in that hour (the launcher spins the depth up
as the web does). UpdateSnow (every tick, also without the launcher) shows it while the weather is real, else the
calendar's (1 in SEASON.snowMonths), or ForceCover when that is 0…1 (the web's &snow=, tests and captures); it eases
towards a new real value over SNOW_COVER.ease seconds as the web's shown cover does, and snaps otherwise. It writes
MPC_LundenVegetation's SnowCover and SnowLies (the hysteresis of snowcover.js lyingNow) for the ground materials
(python/snow_cover.py) and hands SnowCover and the real temperature (10 °C without real weather, the web's weather.temp ?? 10
for want of its simulated temperature) to the player's BPC_LundenAudio while its UseSky is on (a test that turns it off
sets them itself); its PickStep chooses the snow steps.

Hoar frost (#2610): FrostTarget is src/frost.js frostCover (temperature, cloud cover, wind, rain, lying snow, the sun's
height, the slow build-up after sunset) with FROST's numbers (python/frost_cover.py). UpdateFrost (every tick after
UpdateSnow) feeds it the real hour's temperature, cloud cover, rain and wind (10 °C, i.e. no frost, without real weather: the
web's simulated temperature is not ported, #2785), the shown snow cover, the sky's SunDirection.Z and its clock (evening:
hour ≥ 12), or pins it at ForceFrost when that is 0…1 (the web's &frost=, tests and captures). Like FrostCover.update it
eases over FROST.ease seconds (Delta ≤ 0 or a forced value snaps) and writes MPC_LundenVegetation's FrostCover (0 below
0.003) for the frost step of the grass and roof materials.

Simulated wind (#2612): ApplyWind (every tick, also without the launcher) gives the sky windsim.js simWind for its date and
hour whenever the real weather has no wind for it (no table, no row, an hour without wind, or the player's own weather):
python/wind_sim.py transcribes simWind into pure functions (SimWind and its mulberry32, calendar and blend helpers), with
the sky's Rain / Snow (what falls) and Storm as the web's forced or drawn weather hands them in. The foliage, the clouds,
the wind sound and later readers (the window coverings, #2752) all follow the sky's WindSpeed / WindFromDeg. A wind set
on the sky by someone else (a test, a capture) since the last write hands the wind over for the rest of the visit, as
WindManual does when set on the actor.

Fallback: without the argument, the file, a row for the hour or a well-formed row nothing is written and the sky keeps its
own (manual) weather; an hour without data after real hours resets the sky to clear once. A manual toggle on the sky
(ToggleRain/Snow/Hail/Storm: the sky's values no longer what this actor wrote) hands the weather back to the player for
the rest of the visit, as the web's forced weather wins over the real one. --check verifies without saving.
Ends with LUNDEN_REAL_WEATHER_OK.
"""
import hashlib
from pathlib import Path
import sys

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_parts as pp
import snow_cover
import frost_cover
import wind_sim
import wet_ground  # #2800: the history names (pure: wet-params.json)
from build_network import join, replace
from build_network_peers import split

FOLDER = "/Game/Lunden/Generated/RealWeather"
CONTROL = FOLDER + "/BP_LundenRealWeather"
TABLE = FOLDER + "/ST_LundenRealWeather"
LEVEL = "/Game/Lunden/Generated/Interaction/Level_kvarteret_interaction"
SKY = "/Game/Lunden/Lighting/BP_LundenSky.BP_LundenSky_C"
ME = pp.class_path(CONTROL) + ":"
TAG = "Lunden.RealWeatherGraph"
ACTOR_TAG = "weather:real"
S, K, T, M = "KismetStringLibrary:", "KismetSystemLibrary:", "KismetStringTableLibrary:", "KismetMathLibrary:"
ASSETS, BP = u.EditorAssetLibrary, u.BlueprintEditorLibrary
AUDIO = "/Game/Lunden/Audio/BPC_LundenAudio"
FUNCTIONS = ("ReadTable", "AttachSky", "Evaluate", "ApplyWeather", "UpdateSnow", "FrostTarget", "UpdateFrost", "ApplyWind",
             "WriteHistory") + wind_sim.NAMES
FIELDS = 16            # WeatherBridge.Row: A temp rain kind storm overcast, B temp rain kind storm overcast, hasWind, A x z, B x z, cover
SNOW = snow_cover.PARAMS
FROST = frost_cover.PARAMS
WIND_RECOMPUTE = 1 / 360  # h: SimWind again after 10 s of game clock (the wind moves ~1e-3 m/s in that time; our pick)
TABLE_SECONDS = 60.0   # the launcher rewrites the table at most every 5 minutes (WeatherBridge.Refresh)


def op(g, name, **args):
    return g.op(name, **args)


def lerp(g, a, b, f):
    return op(g, "Add_DoubleDouble", A=a, B=op(g, "Multiply_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=b, B=a), B=f))


def read_table(bp):
    g, _ = pp.function(bp, "ReadTable")
    path = g.get("WeatherFile")
    g.branch(op(g, "Not_PreBool", A=g.pure(S + "IsEmpty", InString=path)))
    g.branch(g.pure("BlueprintPathsLibrary:FileExists", InPath=path))
    ok = g.pure(T + "ImportTableFromCSVFile", TableId=g.get("TableId"), Filename=path)
    g.set("HasTable", ok)
    g.set("LastKey", "")
    g.set("HistDirty", True)  # #2800: WriteHistory copies the new rows


def attach_sky(bp):
    g, _ = pp.function(bp, "AttachSky")
    g.branch(op(g, "Not_PreBool", A=g.pure(K + "IsValid", Object=g.get("Sky"))))
    sky = g.pure("GameplayStatics:GetActorOfClass", ActorClass=SKY)
    g.branch(g.pure(K + "IsValid", Object=sky))
    g.set("Sky", sky)
    me = g.pure("GameplayStatics:GetActorOfClass", ActorClass=pp.class_path(CONTROL))
    g.run("Actor:AddTickPrerequisiteActor", g.get("Sky"), PrerequisiteActor=me)


def evaluate(bp):
    """Evaluate(Year, Month, Day, Hour) → Found: RealWeather.at for the date and fractional hour from the table's row."""
    g, p = pp.function(bp, "Evaluate", [("Year", pp.INT), ("Month", pp.INT), ("Day", pp.INT), ("Hour", pp.REAL)], [("Found", pp.BOOL)])
    g.branch(g.get("HasTable"))
    h0 = op(g, "Min", A=op(g, "FFloor", A=p["Hour"]), B=23)
    code = op(g, "Add_IntInt", A=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=p["Year"], B=1000000),
                                       B=op(g, "Multiply_IntInt", A=p["Month"], B=10000)),
              B=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=p["Day"], B=100), B=h0))
    key = g.pure(S + "Concat_StrStr", A="W", B=g.pure(S + "Conv_IntToString", InInt=code))
    g.set("Key", key)
    g.set("F", op(g, "Subtract_DoubleDouble", A=p["Hour"], B=op(g, "Conv_IntToDouble", InInt=h0)))
    same = g.branch(op(g, "Not_PreBool", A=g.pure(S + "EqualEqual_StrStr", A=g.get("Key"), B=g.get("LastKey"))))
    # a new hour: parse its row once into V (an hour without a row, or a malformed one, finds nothing)
    g.set("LastKey", "")
    g.branch(g.pure(T + "IsRegisteredTableEntry", TableId=g.get("TableId"), Key=g.get("Key")))
    row = g.pure(T + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=g.get("Key"))
    g.set("Fields", split(g, row, ","))
    g.branch(op(g, "EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Fields")), B=FIELDS))
    g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get("V"))
    element, _, done = g.loop(g.get("Fields"))
    g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get("V"), NewItem=g.pure(S + "Conv_StringToDouble", InString=element))
    g = g.fork(done, 700)
    g.set("LastKey", g.get("Key"))
    rejoin = g.exec
    # the blend (both paths: the parsed hour, or the same hour as last tick)
    h = pp.Graph(g.g, None, bp)
    h.x, h.y = g.x + 300, 1300
    v = [h.item(h.get("V"), i) for i in range(FIELDS)]
    f = h.get("F")
    rain = lerp(h, v[1], v[6], f)
    some = op(h, "Greater_DoubleDouble", A=rain, B=0.01)
    a_kind = op(h, "NotEqual_DoubleDouble", A=v[2], B=0.0)
    b_none = op(h, "EqualEqual_DoubleDouble", A=v[7], B=0.0)
    a_weighs = op(h, "GreaterEqual_DoubleDouble", A=op(h, "Multiply_DoubleDouble", A=op(h, "Subtract_DoubleDouble", A=1.0, B=f), B=v[1]),
                  B=op(h, "Multiply_DoubleDouble", A=f, B=v[6]))
    pick_a = op(h, "BooleanAND", A=a_kind, B=op(h, "BooleanOR", A=b_none, B=a_weighs))
    kind = op(h, "SelectFloat", A=op(h, "SelectFloat", A=v[2], B=v[7], bPickA=pick_a), B=0.0, bPickA=some)
    storm = op(h, "BooleanAND", A=some, B=op(h, "NotEqual_DoubleDouble", A=op(h, "SelectFloat", A=v[3], B=v[8], bPickA=pick_a), B=0.0))
    setters = [("Temperature", lerp(h, v[0], v[5], f)), ("Rain", rain), ("Kind", op(h, "Round", A=kind)), ("Storm", storm),
               ("Overcast", lerp(h, v[4], v[9], f)), ("HasWind", op(h, "Greater_DoubleDouble", A=v[10], B=0.5)),
               ("WindX", lerp(h, v[11], v[13], f)), ("WindZ", lerp(h, v[12], v[14], f)), ("RowCover", v[15])]
    entry = None
    for name, source in setters:
        node = h.set(name, source)
        entry = entry or node
    h.ret(Found=True)
    pp.link(rejoin, pp.inp(entry, "execute"))
    pp.link(same, pp.inp(entry, "execute"))


def apply_weather(bp, sky_class):
    g, _ = pp.function(bp, "ApplyWeather")
    g.run(ME + "AttachSky")
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    g.branch(op(g, "Not_PreBool", A=g.get("Manual")))
    # a manual toggle since our last write hands the weather back to the player
    changed = op(g, "BooleanOR", A=op(g, "BooleanOR", A=op(g, "NotEqual_DoubleDouble", A=g.get("Rain", SKY, sky), B=g.get("LastRain")),
                                      B=op(g, "NotEqual_DoubleDouble", A=g.get("Snow", SKY, sky), B=g.get("LastSnow"))),
                 B=op(g, "BooleanOR", A=op(g, "NotEqual_BoolBool", A=g.get("Hail", SKY, sky), B=g.get("LastHail")),
                      B=op(g, "NotEqual_BoolBool", A=g.get("Storm", SKY, sky), B=g.get("LastStorm"))))
    took = g.branch(op(g, "Not_PreBool", A=op(g, "BooleanAND", A=g.get("Real"), B=changed)))
    manual = g.fork(took, 600)
    manual.set("Manual", True)
    manual.set("Real", False)
    manual.set("WeatherOvercast", -1.0, SKY, sky)
    manual.set("Temperature", 10.0, SKY, sky)  # #2800: the web's weather.temp ?? 10 (its simulated temperature is not ported)
    found = g.node_of(ME + "Evaluate", Year=g.get("Year", SKY, sky), Month=g.get("Month", SKY, sky), Day=g.get("Day", SKY, sky),
                      Hour=g.get("Hour", SKY, sky))
    missing = g.branch(pp.out(found, "Found"))
    # no data for this hour: the fallback weather (once clear, if real weather was shown)
    gone = g.fork(missing, 900)
    gone.branch(gone.get("Real"))
    for name, value in (("Rain", 0.0), ("Snow", 0.0), ("Hail", False), ("Storm", False), ("WeatherOvercast", -1.0), ("Temperature", 10.0)):
        gone.set(name, value, SKY, sky)
    gone.set("Real", False)
    kind = g.get("Kind")
    snow = op(g, "EqualEqual_IntInt", A=kind, B=2)
    hail = op(g, "EqualEqual_IntInt", A=kind, B=3)
    falls = op(g, "BooleanOR", A=op(g, "EqualEqual_IntInt", A=kind, B=1), B=hail)
    rain_out = op(g, "SelectFloat", A=g.get("Rain"), B=0.0, bPickA=falls)
    snow_out = op(g, "SelectFloat", A=g.get("Rain"), B=0.0, bPickA=snow)
    g.set("LastRain", rain_out)
    g.set("LastSnow", snow_out)
    g.set("LastHail", hail)
    g.set("LastStorm", g.get("Storm"))
    for name, source in (("Rain", g.get("LastRain")), ("Snow", g.get("LastSnow")), ("Hail", g.get("LastHail")),
                         ("Storm", g.get("LastStorm")), ("WeatherOvercast", g.get("Overcast")),
                         ("Temperature", g.get("Temperature"))):  # #2800: the wet ground dries with the real temperature, as on the web
        g.set(name, source, SKY, sky)
    g.set("Real", True)
    g.branch(g.get("HasWind"))
    set_wind(g, sky, g.get("WindX"), g.get("WindZ"))


def write_history(bp, sky_class):
    """#2800: WriteHistory: the table rows of the 13 hours the sky's WetClock asks for (HistWant, its first hour in whole game
    hours since 2000-01-01) into the sky's HistRA/HistKA/HistRB/HistKB (each row's rain and kind for its hour and the next;
    kind -1 for an hour without a row) and HistBase, so a catch-up after a clock jump integrates the real weather's history
    (src/weather.js fallAt: real data first). HistBase -2 while there is no real history (no table, or the player's own weather:
    the web's forced weather, the same as now). Rewritten when the hour asked for changes or the table was re-read."""
    g, _ = pp.function(bp, "WriteHistory")
    g.run(ME + "AttachSky")
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    none = g.fork(g.branch(op(g, "BooleanAND", A=g.get("HasTable"), B=op(g, "Not_PreBool", A=g.get("Manual")))), 600)
    none.set("HistBase", wet_ground.NO_HISTORY, SKY, sky)
    want = g.get("HistWant", SKY, sky)
    g.branch(op(g, "GreaterEqual_IntInt", A=want, B=0))
    g.branch(op(g, "BooleanOR", A=g.get("HistDirty"), B=op(g, "BooleanOR", A=op(g, "NotEqual_IntInt", A=want, B=g.get("HistFor")),
                                                              B=op(g, "NotEqual_IntInt", A=g.get("HistBase", SKY, sky), B=want))))
    g.set("HistFor", want)
    for name in wet_ground.HISTORY:
        g.run("KismetArrayLibrary:Array_Clear", TargetArray=g.get(name))
    j, done = g.count(0, wet_ground.HISTORY_HOURS - 1)
    epoch = g.node_of(M + "MakeDateTime", Year=2000, Month=1, Day=1)
    hours = op(g, "Conv_IntToDouble", InInt=op(g, "Add_IntInt", A=g.get("HistFor"), B=j))
    date = g.node_of(M + "BreakDateTime", InDateTime=op(g, "Add_DateTimeTimespan", A=pp.out(epoch, "ReturnValue"), B=op(g, "FromHours", Hours=hours)))
    code = op(g, "Add_IntInt", A=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=pp.out(date, "Year"), B=1000000),
                                       B=op(g, "Multiply_IntInt", A=pp.out(date, "Month"), B=10000)),
              B=op(g, "Add_IntInt", A=op(g, "Multiply_IntInt", A=pp.out(date, "Day"), B=100), B=pp.out(date, "Hour")))
    g.set("Key", g.pure(S + "Concat_StrStr", A="W", B=g.pure(S + "Conv_IntToString", InInt=code)))
    missing = [g.branch(g.pure(T + "IsRegisteredTableEntry", TableId=g.get("TableId"), Key=g.get("Key")))]
    g.set("Fields", split(g, g.pure(T + "GetTableEntrySourceString", TableId=g.get("TableId"), Key=g.get("Key")), ","))
    missing.append(g.branch(op(g, "EqualEqual_IntInt", A=g.pure("KismetArrayLibrary:Array_Length", TargetArray=g.get("Fields")), B=FIELDS)))
    for name, index in zip(wet_ground.HISTORY, (1, 2, 6, 7)):  # WeatherBridge.Row: A rain, A kind, B rain, B kind
        g.run("KismetArrayLibrary:Array_Add", TargetArray=g.get(name),
              NewItem=g.pure(S + "Conv_StringToDouble", InString=g.item(g.get("Fields"), index)))
    gap = g.fork(None, 1100)  # (an hour without a well-formed row: kind -1, read as dry)
    first = None
    for name, value in zip(wet_ground.HISTORY, ("0.0", "-1.0", "0.0", "-1.0")):
        node = gap.run("KismetArrayLibrary:Array_Add", TargetArray=gap.get(name), NewItem=value)
        first = first or node
    for pin in missing:
        pp.link(pin, pp.inp(first, "execute"))
    out = g.fork(done, 1400)
    for name in wet_ground.HISTORY:
        out.set(name, out.get(name), SKY, sky)
    out.set("HistBase", out.get("HistFor"), SKY, sky)
    out.set("HistDirty", False)


def set_wind(g, sky, x, z):
    """The sky's WindSpeed and WindFromDeg from a downwind vector (windsim.js windFrom: (atan2(-x, z)° + 360) % 360, 0 in a calm)."""
    speed = op(g, "Sqrt", A=op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=x, B=x), B=op(g, "Multiply_DoubleDouble", A=z, B=z)))
    first = g.set("WindSpeed", speed, SKY, sky)
    angle = op(g, "DegAtan2", Y=op(g, "Multiply_DoubleDouble", A=x, B=-1.0), X=z)
    heading = op(g, "SelectFloat", A=op(g, "Add_DoubleDouble", A=angle, B=360.0), B=angle, bPickA=op(g, "Less_DoubleDouble", A=angle, B=0.0))
    g.set("WindFromDeg", op(g, "SelectFloat", A=heading, B=0.0, bPickA=op(g, "Greater_DoubleDouble", A=g.get("WindSpeed", SKY, sky), B=0.0)), SKY, sky)
    return first


def apply_wind(bp, sky_class):
    """ApplyWind: windsim.js simWind on the sky whenever the real weather gave it no wind (weather.js state(): `if (!s.wind)`)."""
    g, _ = pp.function(bp, "ApplyWind")
    g.run(ME + "AttachSky")
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    g.branch(op(g, "Not_PreBool", A=g.get("WindManual")))
    real = op(g, "BooleanAND", A=op(g, "BooleanAND", A=g.get("Real"), B=g.get("HasWind")), B=op(g, "Not_PreBool", A=g.get("Manual")))
    sim = g.branch(real)  # (continues on real wind; the simulated one on the else pin)
    # the real wind: ApplyWeather wrote it this tick; remember it, so only someone else's change counts as a hand-over
    for name, source in (("LastWindSpeed", g.get("WindSpeed", SKY, sky)), ("LastWindFrom", g.get("WindFromDeg", SKY, sky)), ("WroteWind", True)):
        g.set(name, source)
    s = g.fork(sim, 700)
    changed = op(s, "BooleanAND", A=s.get("WroteWind"),
                 B=op(s, "BooleanOR", A=op(s, "NotEqual_DoubleDouble", A=s.get("WindSpeed", SKY, sky), B=s.get("LastWindSpeed")),
                      B=op(s, "NotEqual_DoubleDouble", A=s.get("WindFromDeg", SKY, sky), B=s.get("LastWindFrom"))))
    handed = s.branch(op(s, "Not_PreBool", A=changed))
    s.fork(handed, 1100).set("WindManual", True)
    # SimWind costs ~0.3 ms in the editor: recomputed when the clock has moved WIND_RECOMPUTE h (or the date, what falls
    # or the storm changed), else the last vector stays (the wind moves ~1e-3 m/s in that time)
    i2d = lambda name: op(s, "Conv_IntToDouble", InInt=s.get(name, SKY, sky))
    falls = op(s, "FMax", A=s.get("Rain", SKY, sky), B=s.get("Snow", SKY, sky))
    stamp = op(s, "Add_DoubleDouble", A=op(s, "Multiply_DoubleDouble", A=op(s, "Add_DoubleDouble", A=op(s, "Multiply_DoubleDouble",
               A=op(s, "Add_DoubleDouble", A=op(s, "Multiply_DoubleDouble", A=i2d("Year"), B=12.0), B=i2d("Month")), B=31.0), B=i2d("Day")), B=24.0),
               B=s.get("Hour", SKY, sky))
    stale = op(s, "BooleanOR", A=op(s, "Not_PreBool", A=s.get("HasSim")),
               B=op(s, "BooleanOR", A=op(s, "GreaterEqual_DoubleDouble", A=op(s, "Abs", A=op(s, "Subtract_DoubleDouble", A=stamp, B=s.get("SimStamp"))),
                                       B=WIND_RECOMPUTE),
                    B=op(s, "BooleanOR", A=op(s, "NotEqual_DoubleDouble", A=falls, B=s.get("SimFalls")),
                         B=op(s, "NotEqual_BoolBool", A=s.get("Storm", SKY, sky), B=s.get("SimStorm")))))
    keep = s.branch(stale)
    wind = s.node_of(ME + "SimWind", Year=i2d("Year"), Month=i2d("Month"), Day=i2d("Day"), Hour=s.get("Hour", SKY, sky),
                     Rain=falls, Storm=s.get("Storm", SKY, sky))
    s.set("SimX", pp.out(wind, "X"))
    s.set("SimZ", pp.out(wind, "Z"))
    for name, source in (("SimStamp", stamp), ("SimFalls", falls), ("SimStorm", s.get("Storm", SKY, sky))):
        s.set(name, source)
    s.set("HasSim", True)
    first = set_wind(s, sky, s.get("SimX"), s.get("SimZ"))
    pp.link(keep, pp.inp(first, "execute"))
    for name, source in (("LastWindSpeed", s.get("WindSpeed", SKY, sky)), ("LastWindFrom", s.get("WindFromDeg", SKY, sky)), ("WroteWind", True)):
        s.set(name, source)


def update_snow(bp, sky_class):
    """UpdateSnow(Delta): snowcover.js SnowCover.update's shown cover, published to the materials and the footsteps."""
    g, p = pp.function(bp, "UpdateSnow", [("Delta", pp.REAL)])
    g.run(ME + "AttachSky")
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    month = g.get("Month", SKY, sky)
    in_months = None
    for m in SNOW["snowMonths"]:
        hit = op(g, "EqualEqual_IntInt", A=month, B=int(m))
        in_months = hit if in_months is None else op(g, "BooleanOR", A=in_months, B=hit)
    calendar = op(g, "SelectFloat", A=1.0, B=0.0, bPickA=in_months)
    real = op(g, "BooleanAND", A=g.get("Real"), B=op(g, "Not_PreBool", A=g.get("Manual")))
    forced = op(g, "GreaterEqual_DoubleDouble", A=g.get("ForceCover"), B=0.0)
    target = op(g, "SelectFloat", A=op(g, "FClamp", Value=g.get("ForceCover"), Min=0.0, Max=1.0),
                B=op(g, "SelectFloat", A=g.get("RowCover"), B=calendar, bPickA=real), bPickA=forced)
    live = op(g, "BooleanAND", A=real, B=op(g, "Not_PreBool", A=forced))
    snap = op(g, "BooleanOR", A=op(g, "Not_PreBool", A=g.get("Shown")),
              B=op(g, "Not_PreBool", A=op(g, "BooleanAND", A=live, B=g.get("LastLive"))))
    shown = g.get("SnowCover")
    eased = op(g, "Add_DoubleDouble", A=shown, B=op(g, "Multiply_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=target, B=shown),
                                                     B=op(g, "FMin", A=1.0, B=op(g, "Divide_DoubleDouble", A=p["Delta"], B=float(SNOW["ease"])))))
    g.set("SnowCover", op(g, "SelectFloat", A=target, B=eased, bPickA=snap))
    g.set("Shown", True)
    g.set("LastLive", live)
    cover = g.get("SnowCover")
    was = g.get("SnowLies")
    g.set("SnowLies", op(g, "BooleanOR", A=op(g, "BooleanAND", A=was, B=op(g, "Greater_DoubleDouble", A=cover, B=float(SNOW["gone"]))),
                         B=op(g, "BooleanAND", A=op(g, "Not_PreBool", A=was),
                              B=op(g, "GreaterEqual_DoubleDouble", A=cover, B=float(SNOW["lies"])))))
    for name, source in (("SnowCover", g.get("SnowCover")), ("SnowLies", op(g, "SelectFloat", A=1.0, B=0.0, bPickA=g.get("SnowLies")))):
        g.run("KismetMaterialLibrary:SetScalarParameterValue", Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1],
              ParameterName=name, ParameterValue=source)
    # the footsteps (src/main.js stepProfile: snowState.cover and weather.temp ?? 10)
    pawn = g.pure("GameplayStatics:GetPlayerPawn", PlayerIndex=0)
    g.branch(g.pure(K + "IsValid", Object=pawn))
    found = g.pure("Actor:GetComponentByClass", target=pawn, ComponentClass=pp.class_path(AUDIO))
    audio = pp.cast_component(g, found, AUDIO)
    g.branch(g.get("UseSky", pp.class_path(AUDIO), audio))  # (UseSky off: a test sets the weather itself)
    g.set("SnowCover", g.get("SnowCover"), pp.class_path(AUDIO), audio)
    g.set("Temperature", op(g, "SelectFloat", A=g.get("Temperature"), B=10.0, bPickA=real), pp.class_path(AUDIO), audio)


def ramp(g, a, b, x):
    """src/frost.js ramp: smoothstep from a to b (either direction)."""
    t = op(g, "FClamp", Value=op(g, "Divide_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=x, B=float(a)), B=float(b - a)), Min=0.0, Max=1.0)
    return op(g, "Multiply_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=t, B=t),
              B=op(g, "Subtract_DoubleDouble", A=3.0, B=op(g, "Multiply_DoubleDouble", A=t, B=2.0)))


def frost_target(bp):
    """FrostTarget(Temp, Overcast, Wind, Rain, Snow, SunY, Evening) → Cover: src/frost.js frostCover."""
    g, p = pp.function(bp, "FrostTarget", [("Temp", pp.REAL), ("Overcast", pp.REAL), ("Wind", pp.REAL), ("Rain", pp.REAL),
                                           ("Snow", pp.REAL), ("SunY", pp.REAL), ("Evening", pp.BOOL)], [("Cover", pp.REAL)], pure=True)
    F = FROST
    terms = [ramp(g, F["temp"][1], F["temp"][0], p["Temp"]), ramp(g, F["overcast"][1], F["overcast"][0], p["Overcast"]),
             ramp(g, F["wind"][1], F["wind"][0], p["Wind"]), ramp(g, F["snow"][1], F["snow"][0], p["Snow"]),
             ramp(g, F["sun"][1], F["sun"][0], p["SunY"]),
             op(g, "SelectFloat", A=ramp(g, 0.0, F["grow"], op(g, "Multiply_DoubleDouble", A=p["SunY"], B=-1.0)), B=1.0, bPickA=p["Evening"]),
             op(g, "SelectFloat", A=1.0, B=0.0, bPickA=op(g, "LessEqual_DoubleDouble", A=p["Rain"], B=float(F["rain"])))]
    cover = terms[0]
    for t in terms[1:]:
        cover = op(g, "Multiply_DoubleDouble", A=cover, B=t)
    g.ret(Cover=cover)


def update_frost(bp, sky_class):
    """UpdateFrost(Delta): src/frost.js FrostCover.update, published to the season collection."""
    g, p = pp.function(bp, "UpdateFrost", [("Delta", pp.REAL)])
    g.run(ME + "AttachSky")
    sky = g.cast(g.get("Sky"), ("CastToActor",), u.Actor.static_class(), sky_class)
    real = op(g, "BooleanAND", A=g.get("Real"), B=op(g, "Not_PreBool", A=g.get("Manual")))
    x, z = g.get("WindX"), g.get("WindZ")
    own = op(g, "Sqrt", A=op(g, "Add_DoubleDouble", A=op(g, "Multiply_DoubleDouble", A=x, B=x), B=op(g, "Multiply_DoubleDouble", A=z, B=z)))
    wind = op(g, "SelectFloat", A=own, B=g.get("WindSpeed", SKY, sky), bPickA=op(g, "BooleanAND", A=real, B=g.get("HasWind")))
    sun = g.node_of(M + "BreakVector", InVec=g.get("SunDirection", SKY, sky))
    target = g.node_of(ME + "FrostTarget", Temp=op(g, "SelectFloat", A=g.get("Temperature"), B=10.0, bPickA=real),
                       Overcast=g.get("Overcast"), Wind=wind, Rain=op(g, "SelectFloat", A=g.get("Rain"), B=0.0, bPickA=real),
                       Snow=g.get("SnowCover"), SunY=pp.out(sun, "Z"),
                       Evening=op(g, "GreaterEqual_DoubleDouble", A=g.get("Hour", SKY, sky), B=12.0))
    forced = op(g, "GreaterEqual_DoubleDouble", A=g.get("ForceFrost"), B=0.0)
    goal = op(g, "SelectFloat", A=op(g, "FClamp", Value=g.get("ForceFrost"), Min=0.0, Max=1.0), B=pp.out(target, "Cover"), bPickA=forced)
    g.set("FrostGoal", goal)
    shown = g.get("FrostCover")
    eased = op(g, "Add_DoubleDouble", A=shown, B=op(g, "Multiply_DoubleDouble", A=op(g, "Subtract_DoubleDouble", A=g.get("FrostGoal"), B=shown),
                                                     B=op(g, "FMin", A=1.0, B=op(g, "Divide_DoubleDouble", A=p["Delta"], B=float(FROST["ease"])))))
    snap = op(g, "BooleanOR", A=forced, B=op(g, "LessEqual_DoubleDouble", A=p["Delta"], B=0.0))
    g.set("FrostCover", op(g, "SelectFloat", A=g.get("FrostGoal"), B=eased, bPickA=snap))
    cover = g.get("FrostCover")
    g.run("KismetMaterialLibrary:SetScalarParameterValue", Collection=snow_cover.COLLECTION + "." + snow_cover.COLLECTION.rsplit("/", 1)[1],
          ParameterName=frost_cover.NAMES[0], ParameterValue=op(g, "SelectFloat", A=0.0, B=cover, bPickA=op(g, "Less_DoubleDouble", A=cover, B=0.003)))


def control_class():
    signature = hashlib.sha256(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in
                                         (Path(__file__), Path(wind_sim.__file__), wind_sim.PARAMS_FILE))
                               + repr(sorted(FROST.items())).encode("utf-8")).hexdigest()  # (#2610: and the frost numbers; #2612: the wind)
    bp = ASSETS.load_asset(CONTROL) if ASSETS.does_asset_exist(CONTROL) else None
    if bp and ASSETS.get_metadata_tag(bp, TAG) == signature and ASSETS.does_asset_exist(TABLE) and "--force" not in sys.argv:
        return bp.generated_class()
    if bp:
        pp.events(bp)
        for name in FUNCTIONS:
            if BP.find_graph(bp, name):
                BP.remove_function_graph(bp, name)
    else:
        factory = u.BlueprintFactory()
        factory.set_editor_property("parent_class", u.Actor.static_class())
        bp = u.AssetToolsHelpers.get_asset_tools().create_asset(CONTROL.rsplit("/", 1)[1], FOLDER, u.Blueprint, factory)
    sky_class = u.load_class(None, SKY)
    snow_cover.ensure_collection(check=True)
    frost_cover.ensure_collection(check=True)
    if not u.load_class(None, pp.class_path(AUDIO)):
        raise RuntimeError("The snow footsteps need BPC_LundenAudio (build_audio.py)")
    if not bp or not sky_class:
        raise RuntimeError("The real weather needs the Lunden sky Blueprint (build_lighting.py)")
    if not u.get_default_object(sky_class).get_editor_property("WeatherOvercast") == -1.0:
        raise RuntimeError("BP_LundenSky has no WeatherOvercast input yet: rebuild it with build_lighting.py --force")
    if not u.get_default_object(sky_class).get_editor_property("HistBase") == -1:
        raise RuntimeError("BP_LundenSky has no catch-up history (#2800) yet: rebuild it with build_lighting.py")
    pp.variables(bp, {"TableAsset": BP.get_object_reference_type(u.Object.static_class()), "TableId": pp.NAME,
                      "Sky": BP.get_object_reference_type(u.Actor.static_class()), "WeatherFile": pp.STRING,
                      "HasTable": pp.BOOL, "Real": pp.BOOL, "Manual": pp.BOOL, "Key": pp.STRING, "LastKey": pp.STRING,
                      "Fields": pp.array(pp.STRING), "V": pp.array(pp.REAL), "F": pp.REAL,
                      "Temperature": pp.REAL, "Rain": pp.REAL, "Kind": pp.INT, "Storm": pp.BOOL, "Overcast": pp.REAL,
                      "HasWind": pp.BOOL, "WindX": pp.REAL, "WindZ": pp.REAL,
                      "LastRain": pp.REAL, "LastSnow": pp.REAL, "LastHail": pp.BOOL, "LastStorm": pp.BOOL,
                      "RowCover": pp.REAL, "SnowCover": pp.REAL, "SnowLies": pp.BOOL, "Shown": pp.BOOL, "LastLive": pp.BOOL,
                      "ForceCover": pp.REAL, "FrostCover": pp.REAL, "FrostGoal": pp.REAL, "ForceFrost": pp.REAL,
                      "WindManual": pp.BOOL, "WroteWind": pp.BOOL, "LastWindSpeed": pp.REAL,
                      "LastWindFrom": pp.REAL, "SimX": pp.REAL, "SimZ": pp.REAL, "HasSim": pp.BOOL,
                      "SimStamp": pp.REAL, "SimFalls": pp.REAL, "SimStorm": pp.BOOL,
                      "HistFor": pp.INT, "HistDirty": pp.BOOL, **{n: pp.array(pp.REAL) for n in wet_ground.HISTORY}})
    for name in ("WeatherFile", "Manual", "ForceCover", "Shown", "ForceFrost", "FrostCover", "WindManual", "WroteWind"):  # (instance-editable for tests/captures that hand it a table or reset it)
        BP.set_blueprint_variable_instance_editable(bp, name, True)
    read_table(bp)
    attach_sky(bp)
    evaluate(bp)
    apply_weather(bp, sky_class)
    update_snow(bp, sky_class)
    frost_target(bp)
    update_frost(bp, sky_class)
    wind_sim.build(bp, ME)
    apply_wind(bp, sky_class)
    write_history(bp, sky_class)
    g = pp.events(bp)
    pp.event(g, bp, "AddEvent|EventBeginPlay", "ReceiveBeginPlay", 0)
    parse = g.node_of(K + "ParseParamValue", InString=g.pure(K + "GetCommandLine"), InParam="-LundenWeatherBridge=")
    g.branch(pp.out(parse, "ReturnValue"))
    path = replace(g, pp.out(parse, "OutValue"), [("%29", ")"), ("%2C", ","), ("%20", " "), ("%25", "%")])
    g.branch(g.pure("BlueprintPathsLibrary:DirectoryExists", InPath=path))
    g.set("WeatherFile", join(g, [path, "/weather.csv"]))
    g.run(ME + "AttachSky")
    g.run(ME + "ReadTable")
    g.run(K + "K2_SetTimer", FunctionName="ReadTable", Time=TABLE_SECONDS, bLooping=True, bMaxOncePerFrame=True)
    tick = pp.event(g, bp, "AddEvent|EventTick", "ReceiveTick", 600)
    skip = g.branch(op(g, "Not_PreBool", A=g.pure(S + "IsEmpty", InString=g.get("WeatherFile"))))
    g.run(ME + "ApplyWeather")
    snow = g.run(ME + "UpdateSnow", Delta=pp.out(tick, "DeltaSeconds"))  # (the calendar's cover also without real weather)
    pp.link(skip, pp.inp(snow, "execute"))
    g.run(ME + "UpdateFrost", Delta=pp.out(tick, "DeltaSeconds"))  # #2610: after the snow cover (no frost under snow)
    g.run(ME + "ApplyWind")  # (#2612: the simulated wind whenever the hour has no real wind)
    g.run(ME + "WriteHistory")  # (#2800: the history the sky's catch-up after a clock jump asks for)
    pp.compiled(bp)
    table = ASSETS.load_asset(TABLE) if ASSETS.does_asset_exist(TABLE) else None
    if not table:
        table = u.AssetToolsHelpers.get_asset_tools().create_asset(TABLE.rsplit("/", 1)[1], FOLDER, u.StringTable, u.StringTableFactory())
        if not table or not ASSETS.save_loaded_asset(table, only_if_is_dirty=False):
            raise RuntimeError("Could not save the real weather's string table")
    u.get_default_object(bp.generated_class()).set_editor_properties(
        {"TableAsset": table, "TableId": u.StringTableLibrary.get_table_id(table), "Temperature": 10.0, "Overcast": -1.0,
         "ForceCover": -1.0, "ForceFrost": -1.0, **wind_sim.defaults()})
    ASSETS.set_metadata_tag(bp, TAG, signature)
    if not ASSETS.save_loaded_asset(bp, only_if_is_dirty=False):
        raise RuntimeError("Could not save the real weather")
    return bp.generated_class()


def install(check):
    cls = u.load_class(None, pp.class_path(CONTROL)) if check else control_class()
    if not cls or not ASSETS.does_asset_exist(TABLE):
        raise RuntimeError("Build the real weather first")
    levels = u.EditorLoadingAndSavingUtils
    world = levels.load_map(LEVEL)
    if not world:
        raise RuntimeError("Build the courtyard interaction level first")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem)
    found = [a for a in actors.get_all_level_actors() if a.actor_has_tag(ACTOR_TAG)]
    exact = len(found) == 1 and found[0].get_class() == cls
    if check and not exact:
        raise RuntimeError("The interaction level must contain exactly one real weather actor")
    if not exact:
        for actor in found:
            if not actors.destroy_actor(actor):
                raise RuntimeError("Could not replace the previous real weather actor")
        actor = actors.spawn_actor_from_class(cls, u.Vector(), u.Rotator())
        if not actor:
            raise RuntimeError("Could not place the real weather in the interaction level")
        actor.set_actor_label("Real weather")
        actor.tags = [u.Name(ACTOR_TAG)]
        if not levels.save_map(world, LEVEL):
            raise RuntimeError("Could not save the interaction level with the real weather")
    if check:
        registry = u.AssetRegistryHelpers.get_asset_registry()
        registry.scan_paths_synchronous([FOLDER, LEVEL.rsplit("/", 1)[0]], True)
        hard = u.AssetRegistryDependencyOptions(include_hard_package_references=True)
        for package, dependency in ((LEVEL, CONTROL), (CONTROL, TABLE)):
            if dependency not in [str(item) for item in registry.get_dependencies(package, hard) or []]:
                raise RuntimeError(f"The cook dependency {package} → {dependency} is missing")
    u.log("LUNDEN_REAL_WEATHER_OK actor=1")


if __name__ == "__main__":
    install("--check" in sys.argv[1:])
