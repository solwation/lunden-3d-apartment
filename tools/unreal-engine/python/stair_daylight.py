"""#2452: the vertex stage of src/stairdaylight.js, on the exported stairwell bakes."""
import math

SOURCE_BY_ZONE = {"hus-l": "src/core.js", "kvarteret": "src/corehouse.js"}
LEGACY = "/Game/Lunden/Generated/StairwellMaterials/M_LundenStairwellLight"
MATERIAL = "/Game/Lunden/Generated/StairwellMaterials/M_LundenStairwellDaylight"
PARAMETERS = ("Daylight", "Rain", "Snow")


def object_path(package):
    return package + "." + package.rsplit("/", 1)[-1]


def spec(legacy, data):
    return {**legacy, "stairDaylight": data,
            "source": "src/stairdaylight.js vertex shader, src/config.js STAIR_DAYLIGHT, src/core.js and src/corehouse.js dayK",
            "assumption": "Native raw cloud cover follows max(Rain, Snow), as in DuskLight. The web provides it independently."}


def hlsl(data):
    """The same literals (to three decimals) as the web vertex patch."""
    def literal(value):
        if not math.isfinite(value):
            raise ValueError("Non-finite stair daylight coefficient")
        return f"{value:.3f}"

    ambient, gain, knee, shoulder, sharp, overcast = (
        literal(data[key]) for key in ("ambient", "gain", "knee", "shoulder", "sharp", "overcast"))
    r, g, b = (literal(x) for x in data["tint"])
    if float(shoulder) <= 0:
        raise ValueError("Non-positive stair daylight shoulder")
    return f"""float uDay = saturate(Daylight) * (1.0 - {overcast} * saturate(max(Rain, Snow)));
float dk = pow(saturate(DayUV.x), {sharp});
float3 c = BakedRGB * lerp(1.0, {ambient}, uDay * (1.0 - dk));
float3 b = c * (1.0 + {gain} * dk * uDay * float3({r}, {g}, {b}));
float m = max(max(b.r, b.g), max(b.b, 1e-4));
float mc = max(max(c.r, c.g), c.b);
float t = m > {knee} ? {knee} + {shoulder} * (1.0 - exp(-(m - {knee}) / {shoulder})) : m;
return b * (max(t, min(m, mc)) / m);"""
