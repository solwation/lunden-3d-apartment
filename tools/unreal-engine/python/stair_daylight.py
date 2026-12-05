"""#2452: the vertex stage of src/stairdaylight.js, on the exported stairwell bakes.
#2521: its fragment detail (paint grain, the hand-height wear band on walls, polished patches on floors and treads) from
the export's seeded texture (T_LundenStairDetail, Generated) and each house's floors (TEXCOORD_0.v = set index + 1)."""
import base64
import math
import os

SOURCE_BY_ZONE = {"hus-l": "src/core.js", "kvarteret": "src/corehouse.js"}
LEGACY = "/Game/Lunden/Generated/StairwellMaterials/M_LundenStairwellLight"
MATERIAL = "/Game/Lunden/Generated/StairwellMaterials/M_LundenStairwellDaylight"
PARAMETERS = ("Daylight", "Rain", "Snow")
TEXTURE = "/Game/Lunden/Generated/StairwellMaterials/T_LundenStairDetail"
TAG = "Lunden.TexelHash"


def object_path(package):
    return package + "." + package.rsplit("/", 1)[-1]


def spec(legacy, data):
    """The master's spec: the texture by its texel hash only (its PNG bytes depend on the browser's encoder)."""
    if not data.get("detail") or not data.get("floors"):
        raise RuntimeError("Missing stair detail (#2521): rerun export-world.mjs")
    data = {**data, "detail": {k: v for k, v in data["detail"].items() if k != "png"}}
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


def detail_hlsl(data):
    """#2521: src/stairdaylight.js's fragment step, the same literals. Inputs: Color (the daylight-blended bake), WorldCm
    (absolute world position), SetUV (TEXCOORD_0) and Detail (T_LundenStairDetail). Web axes: x = X, y = Z, z = Y (m)."""
    d, sets = data["detail"], data["floors"]
    if not sets or any(not 1 <= len(f) <= 6 for f in sets):
        raise ValueError("Invalid stair floor sets")

    def literal(value):
        if not math.isfinite(value):
            raise ValueError("Non-finite stair detail coefficient")
        return f"{value:.3f}"

    floors = ", ".join(literal(f[i]) if i < len(f) else "-1000.000" for f in sets for i in range(6))
    return f"""float3 p = float3(WorldCm.x, WorldCm.z, WorldCm.y) * 0.01;
float3 dn = normalize(cross(ddx(p), ddy(p)));
float wall = 1.0 - step(0.5, abs(dn.y));
float2 puv = lerp(p.xz, float2(p.x + p.z, p.y), wall);
float fineN = Texture2DSample(Detail, DetailSampler, puv * {literal(d["scale"][0])}).r;
float broadN = Texture2DSample(Detail, DetailSampler, puv * {literal(d["scale"][1])}).g;
float v = SetUV.y >= 0.5 ? SetUV.y : 1.0 - SetUV.y;
int s = clamp((int)round(v) - 1, 0, {len(sets) - 1});
float F[{len(sets) * 6}] = {{ {floors} }};
float band = 0.0;
for (int i = 0; i < 6; i++) band = max(band, 1.0 - smoothstep(0.0, {literal(d["wearHalf"])}, abs(p.y - F[s * 6 + i] - {literal(d["wearHeight"])})));
float k = 1.0 + {literal(d["amount"])} * (fineN - 0.5) * 2.0;
k *= 1.0 - wall * band * {literal(d["wearAmount"])} * (0.45 + 0.55 * broadN);
k += (1.0 - wall) * smoothstep(0.55, 0.85, broadN) * {literal(d["polish"])};
return Color * k;"""


def _texture_ok(unreal, asset, digest):
    eal = unreal.EditorAssetLibrary
    return (isinstance(asset, unreal.Texture2D) and eal.get_metadata_tag(asset, TAG) == digest
            and not asset.get_editor_property("srgb")
            and asset.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP
            and all(asset.get_editor_property(a) == unreal.TextureAddress.TA_WRAP for a in ("address_x", "address_y")))


def build_texture(unreal, data, scratch):
    """Import T_LundenStairDetail from the export's PNG (linear, uncompressed, wrapped, mipmapped as the web's
    DataTexture) unless the saved one already carries the same texel hash. Returns 'kept' or 'imported'."""
    eal = unreal.EditorAssetLibrary
    detail = data["detail"]
    asset = eal.load_asset(TEXTURE) if eal.does_asset_exist(TEXTURE) else None
    if asset is not None and _texture_ok(unreal, asset, detail["hash"]):
        return "kept"
    os.makedirs(scratch, exist_ok=True)
    folder, name = TEXTURE.rsplit("/", 1)
    file = os.path.join(scratch, name + ".png")
    with open(file, "wb") as f:
        f.write(base64.b64decode(detail["png"]))
    task = unreal.AssetImportTask()
    task.filename, task.destination_path, task.destination_name = file, folder, name
    task.automated, task.replace_existing, task.save = True, True, False
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    asset = eal.load_asset(TEXTURE)
    if not isinstance(asset, unreal.Texture2D):
        raise RuntimeError(f"Expected an imported Texture2D at {TEXTURE}")
    asset.set_editor_property("srgb", False)
    asset.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
    asset.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    asset.set_editor_property("address_x", unreal.TextureAddress.TA_WRAP)
    asset.set_editor_property("address_y", unreal.TextureAddress.TA_WRAP)
    eal.set_metadata_tag(asset, TAG, detail["hash"])
    eal.set_metadata_tag(asset, "Lunden.Builder", "tools/unreal-engine/python/stair_daylight.py (#2521)")
    if not eal.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"could not save {TEXTURE}")
    return "imported"


def check_texture(unreal, data):
    eal = unreal.EditorAssetLibrary
    asset = eal.load_asset(TEXTURE) if eal.does_asset_exist(TEXTURE) else None
    return _texture_ok(unreal, asset, data["detail"]["hash"])
