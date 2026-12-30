"""Lunden (#2282): key coverage of tools/unreal-engine/material-map.json against a web export. Plain Python 3, no Unreal.

    python3 tools/unreal-engine/tests/test_materials.py [<export dir>] [--table]

<export dir> defaults to unreal/Lunden/Import (the folder tools/unreal-engine/export-world.mjs writes). Checks:
  1. every material key on a building or ground node (`scope`: zones x kinds) matches a rule or a default with a reason;
  2. every rule names a material listed under `materials`, and every rule with a `mesh` selector still selects a mesh
     with that key in the export (a moved surface changes its id: the rule would silently stop applying);
  3. every instance names a listed master and only parameters that master has;
  4. every material carries `source` and an `assumption` field, and an entry whose source or note says *guess* keeps an
     assumption text (plan-material's markers stay with the material);
  5. (#2308) every lawn key has a rule to a grass instance of its own colour; (#2433) every gravel key (the shared stone
     map) a rule to a gravel instance whose colour over the map's mean is the key's, vertex colour drawn where it has one;
  6. (#2318) every web look with a patterned surface (brick, roof seams, asphalt, paving: PATTERNED) reaches a material that
     draws that surface (its `surface` field), on every mesh that shows it, in every zone of the export. The class comes from
     the export itself (measurements.json materials[].looks: the web's own weather class, or the colour map's name, or the
     class of another look drawing the same canvas, `mapIndex`), never from a list of keys here. A look without a colour
     map (the web's plain brick pilasters, a plain asphalt path) is drawn in full by Interchange's instance and may stay.
  7. (#2321) every export key with vertex colours, in every zone, draws them: a rule's material multiplies the vertex
     colour in, the GLB material has a base colour texture (Interchange's textured branch multiplies the vertex colour
     itself), or the key matches `vertexColor.match` and the glTF master Interchange gives it (from the GLB material:
     KHR_materials_unlit, transmission, clearcoat, sheen, else M_Default) has a vertex-colour copy listed under
     `vertexColor.masters` and built as a `gltf-vertex-color` material from that master.
     (#2801: the model zones with their own importers, the cats, mallards, ponies, squirrels and river fish and flora,
     keep their vertex colours themselves and are left out.)
  8. (#2416) meshes drawing the same web canvas (measurements.json materials[].looks[].mapIndex), in any zone, reach the
     same material: a `mesh` selector that misses a sibling (Hus L's screen walls) would send it to the key's catch-all.
  9. (#2425) the A/B/C windows' soldier courses (src/surroundings.js openingTexture, map `site-opening-soldiers`) are in
     the export, every key drawing them carries that canvas as its GLB base colour texture, and no rule replaces it, so
     they cannot fall back to Interchange's plain white instance (the wide white surround #2425 found). #2813: the same
     for L1007's stone worktop (src/interior.js worktopStone, map `worktop-stone`), which rendered white.
 10. (#2448) a rule never makes a double-sided web surface single-sided: every mesh whose GLB material is `doubleSided`
     (the web's THREE.DoubleSide, the export's `_ds`), in every zone, reaches a two-sided material when a rule replaces
     Interchange's instance (which keeps the glTF flag), unless the rule says why one side is enough (`singleSided`).
     The garage box's retaining walls face into the box; with a single-sided brick the park saw the terrain's grass step
     4 cm behind them (#2448).
 11. (#2435) every web unlit label the export keeps with its image (a `bas` key with a texture: MeshBasicMaterial with a
     map) is marked `unlit` with a power-cut share 0-1, carries KHR_materials_unlit and its base colour texture in every GLB,
     and is not replaced by a rule, and material-map.json `unlitLabel` names a generated gltf-unlit-label copy of
     Interchange's unlit master, so the importer can put it on that master (import_world.py --check verifies the assets).
     (#2561) The tap water keys build_interaction.py draws with its own material (measurements.json interaction.tapVisuals
     roles on the taps' meshes: the splash ring) are not labels and must not carry `unlit`/`powerCut`.
 12. (#2440) `instanceOverrides`: every entry matches a key of the export in its zones that no rule replaces, says why,
     draws only a near-opaque key opaque (web opacity >= OPAQUE_MIN), and maps the key's Interchange master onto a listed
     `gltf-surface-forward` (or #2490 `gltf-mirror-tint`, #2792 `gltf-frost`) copy of that master under /Game/Lunden/Generated/
     (an untextured vertex-coloured key's master is then its `vertexColor` copy; a `mesh` entry must select a mesh). Every translucent key with an emissive
     colour (a glowing translucent fitting: the patio beer) has a rule or an override: on Interchange's translucent
     instance the translucency volume lit the beer at about 0.3 of an opaque surface (grey-brown instead of golden).
 13. (#2459) the shared glTF translucency target is a generated ForwardShading copy of the standard lit master.
     The native import check verifies the saved alpha-blended instances.
--table prints one line per key: key, nodes, rule material or "default: <reason>".
Exit 0 when all hold, 1 otherwise; prints MATERIAL_COVERAGE_OK.
"""
import json
import os
import re
import struct
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MASTER_PARAMS = {
    "screen-wall": set(),  # #2443: source canvases on UV0, no procedural tiling/tint parameters
    "site-glass": set(),  # #2455: tint and optical settings follow the export
    "surface": {"BaseColor", "Roughness", "Metallic"},
    "tiled": {"LitterShare", "NightDiffuse", "FilterBrick", "FilterJoint", "BedJoint", "TexelBlur", "HueJitter", "SaturationJitter", "LightnessJitter", "Size", "Color", "JointColor", "Joint", "Bond", "Stagger", "Variation", "Grain", "Roughness", "JointRoughness",
              "SnowHold", "SnowRoof", "SnowCap", "WetKind"},  # #2609: the snow cover (python/snow_cover.py; #2783 SnowCap); #2611 WetKind (python/wet_ground.py)
    "backdrop-texture": {"BaseColor", "Roughness", "Metallic"},
    "glass": {"BaseColor", "Opacity", "Roughness", "Specular"},
    "grass": {"Color", "Ground", "BladeRange", "BladeLength", "Cell", "StrokeWidth", "StrawTint", "BladeTint",
              "VertexColorWeight", "Roughness", "Tile", "PatchCells", "PatchContrast", "Dry", "Lush", "TuftCount", "TuftRadius",
              "TuftShade", "BedColor", "BedWeight", "SnowHold", "SnowRoof", "SnowWhole"},  # #2784 SnowWhole
    "gravel": {"Color", "VertexColorWeight", "SnowHold", "SnowRoof", "WetKind"},
}
GLTF_VC = "gltf-vertex-color"  # #2321: build_materials.py's copy of an Interchange glTF master times the vertex colour
GLTF_MIRROR_TINT = "gltf-mirror-tint"  # #2490: build_materials.py's copy for a tinted mirror's opaque tint
GLTF_FORWARD = "gltf-surface-forward"  # #2440: build_materials.py's copy of an Interchange master with ForwardShading
GLTF_CAP = "gltf-snowcap"  # #2783: build_materials.py's copy of a glTF master with the thin snow cap
GLTF_SNOW = "gltf-season-snow"  # #2963: build_materials.py's copy of a glTF master that turns all snow while snow lies
GLTF_FROST = "gltf-frost"  # #2792: build_materials.py's copy of a glTF master with the hoar-frost step (python/frost_cover.py)
GLTF_WET = "gltf-wet"  # #2798: build_materials.py's copy of a glTF master with the web's rain (python/wet_surface.py)
WET_KINDS = ("asphalt", "paving", "gravel", "paint", "brick", "render", "roof", "car", "wood", "metal")  # #2798: wet_surface.KINDS
GLTF_STRAND = "gltf-screen-strand"  # #2630: build_materials.py's copy of a glTF master that widens thin strands on screen
FROST_KINDS = ("car", "glass", "wood")  # #2792: frost_cover.GLTF_KINDS
OPAQUE_MIN = 0.85  # #2440: a translucent key drawn opaque loses at most this much see-through
BAKED = "baked-light"  # #2431: build_materials.py's unlit master, emissive = vertex colour x display gain x power
GLTF_LABEL = "gltf-unlit-label"  # #2435: Interchange's unlit master x display gain x power, for the web's unlit labels
GLTF_MASTERS = (("KHR_materials_unlit", "/InterchangeAssets/gltf/M_Unlit.M_Unlit"),  # Interchange's choice by extension
                ("KHR_materials_transmission", "/InterchangeAssets/gltf/M_Transmission.M_Transmission"),
                ("KHR_materials_clearcoat", "/InterchangeAssets/gltf/M_ClearCoat.M_ClearCoat"),
                ("KHR_materials_sheen", "/InterchangeAssets/gltf/M_Sheen.M_Sheen"),
                ("KHR_materials_pbrSpecularGlossiness", "/InterchangeAssets/gltf/M_SpecularGlossiness.M_SpecularGlossiness"))
GLTF_DEFAULT = "/InterchangeAssets/gltf/M_Default.M_Default"
GRAVEL_MAP = "gravel-stones-colour"  # #2433: src/gravelsurface.js gravelTextures' colour map name
GRASS_MAP = "shared-grass-detail"  # src/grass.js grassTexture's name; measurements.json materials[].map since #2308
# #2318: web surface classes whose look is a pattern in the colour map (joints, seams, aggregate) that Interchange's plain
# instance loses, and colour-map names that carry a class themselves (src/roofsurface.js roofMap, src/asphaltsurface.js)
PATTERNED = ("brick", "roof", "asphalt", "paving")
MAP_CLASS = {"roof-surface": "roof", "asphalt-aggregate-colour": "asphalt"}
# fixed surfaces whose canvas travels by name: #2425 src/surroundings.js openingTexture, #2813 src/interior.js worktopStone
NAMED_CANVASES = {"soldier courses": "site-opening-soldiers", "stone worktop": "worktop-stone"}


def hex_channels(text):
    v = text.lstrip("#")
    return [int(v[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def linear_of(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_byte(lin):
    return 255 * (lin * 12.92 if lin <= 0.0031308 else 1.055 * lin ** (1 / 2.4) - 0.055)


def look_classes(export_materials):
    """[(key, look, class)] for every look of the export whose surface is PATTERNED and drawn by a colour map."""
    by_map = {}
    for info in export_materials.values():
        for look in info.get("looks", []):
            cls = MAP_CLASS.get(look.get("map")) or look.get("surface")
            if look.get("mapIndex") is not None and cls:
                by_map.setdefault(look["mapIndex"], set()).add(cls)
    out = []
    for key, info in export_materials.items():
        for look in info.get("looks", []):
            if look.get("mapIndex") is None:
                continue  # no colour map: the key's colour, roughness and metalness are the whole web look
            cls = MAP_CLASS.get(look.get("map")) or look.get("surface")
            if not cls:  # an untagged material drawing a tagged one's canvas (the school wall's historic brick)
                same = by_map.get(look["mapIndex"], set())
                cls = next(iter(same)) if len(same) == 1 else None
            if cls in PATTERNED:
                out.append((key, look, cls))
    return out


def zone_meshes(export_dir):
    """{node id: (zone, [(mesh name, keys)])} for every node with an id in every zone GLB of the export."""
    out = {}
    for name in sorted(os.listdir(export_dir)):
        if not name.endswith(".glb") or name == "fixture.glb":
            continue
        j = glb_json(os.path.join(export_dir, name))
        nodes, meshes, materials = j["nodes"], j.get("meshes", []), [m.get("name", "") for m in j.get("materials", [])]

        def walk(i, acc):
            n = nodes[i]
            if "mesh" in n:
                mesh = meshes[n["mesh"]]
                acc.append((mesh.get("name", ""), {materials[p["material"]] for p in mesh.get("primitives", []) if "material" in p}))
            for c in n.get("children", []):
                walk(c, acc)
            return acc
        for i, n in enumerate(nodes):
            nid = (n.get("extras") or {}).get("id")
            if nid and (n.get("extras") or {}).get("kind") not in ("zone", "part"):
                out[nid] = (name[:-4], walk(i, []))
    return out


def glb_json(path):
    with open(path, "rb") as f:
        head = f.read(20)
        length = struct.unpack("<I", head[12:16])[0]
        return json.loads(f.read(length))


def scope_nodes(export_dir, scope):
    """(zone, node id, mesh names of the node's subtree, material keys) for every in-scope node."""
    out = []
    for zone in scope["zones"]:
        j = glb_json(os.path.join(export_dir, zone + ".glb"))
        nodes, meshes, materials = j["nodes"], j.get("meshes", []), [m.get("name", "") for m in j.get("materials", [])]

        def walk(i, acc):
            n = nodes[i]
            if "mesh" in n:
                mesh = meshes[n["mesh"]]
                keys = {materials[p["material"]] for p in mesh.get("primitives", []) if "material" in p}
                acc.append((mesh.get("name", ""), keys))
            for c in n.get("children", []):
                walk(c, acc)
            return acc
        for i, n in enumerate(nodes):
            ex = n.get("extras") or {}
            if ex.get("kind") in scope["kinds"]:
                out.append((zone, ex["id"], walk(i, []), set(ex.get("materialKeys", []))))
    return out


def skeletal_zones(export_dir):
    """#2801: the model zones import_world.py hands to their own importers (import_skeletal_zone: the cats, the mallards,
    the ponies, the squirrels, the river's fish and flora). Each keeps COLOR_0 itself on a generated copy of the Lunden
    vertex-colour master or its own graph (import_courtyard_cat.coat_materials, river_ducks, paddock_ponies, squirrels,
    river_fish, river_habitat, cat_butterflies) and fails its import --check when it does not, so Interchange's glTF masters and
    vertexColor.match never see these keys. The same derivation as import_world.main."""
    path = os.path.join(export_dir, "measurements.json")
    if not os.path.isfile(path):
        return set()
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    site, interaction = m.get("site", {}), m.get("interaction", {})
    zones = {"gard-kanel"}  # (import_courtyard_cat.ZONE: Kanel, imported whenever its zone is exported)
    zones |= {c["zone"] for c in interaction.get("outdoorCats", {}).get("cats", [])}
    zones |= {b["zone"] for b in [interaction.get("outdoorCats", {}).get("butterflies")] if b}  # #2926 (cat_butterflies)
    zones |= {c["zone"] for c in interaction.get("indoorCats", {}).get("cats", [])}
    zones |= {d["zone"] for d in site.get("riverDucks", {}).get("models", [])}
    zones |= {s["zone"] for s in site.get("squirrels", {}).get("animals", [])}
    zones |= {p["zone"] for p in site.get("paddockPonies", {}).get("models", [])}
    zones |= {x["zone"] for x in (site.get("riverFish"), site.get("riverHabitat")) if x}
    return zones


def vertex_color_check(export_dir, table, rule_rx, errors):
    """#2321: Interchange's glTF masters ignore COLOR_0, so a vertex-coloured key on one renders as its plain (often
    white) base colour. Every key whose GLB material is vertex-coloured (the export's `_vc`, or COLOR_0 on a primitive
    using it) must reach a material that multiplies the vertex colour in. Returns the number of such keys."""
    mats, vc = table["materials"], table.get("vertexColor") or {}
    match = re.compile(vc.get("match", "(?!)"))
    masters = vc.get("masters", {})
    for src, dst in masters.items():
        spec = mats.get(dst.split(".")[0])
        if not spec or spec.get("graph") != GLTF_VC or spec.get("from") != src.split(".")[0]:
            errors.append(f"vertexColor master {src} -> {dst} is not a listed {GLTF_VC} material built from {src.split('.')[0]}")
    keys, skeletal = {}, skeletal_zones(export_dir)
    for name in sorted(os.listdir(export_dir)):
        if not name.endswith(".glb") or name[:-4] in skeletal:
            continue
        j = glb_json(os.path.join(export_dir, name))
        materials = j.get("materials", [])
        colored = {p["material"] for mesh in j.get("meshes", []) for p in mesh.get("primitives", [])
                   if "material" in p and "COLOR_0" in p.get("attributes", {})}
        for mesh in j.get("meshes", []):
            for p in mesh.get("primitives", []):
                if "material" not in p:
                    continue
                m = materials[p["material"]]
                key = m.get("name", "")
                if "_vc" not in key and p["material"] not in colored:
                    continue
                entry = keys.setdefault(key, {"zones": set(), "meshes": set(), "material": m})
                entry["zones"].add(name[:-4])
                entry["meshes"].add(mesh.get("name", ""))
    for key, entry in sorted(keys.items()):
        where = f"{key} ({', '.join(sorted(entry['zones']))})"
        ruled, unruled = set(), False
        for mesh in entry["meshes"]:
            hit = next((r for rx, mx, r in rule_rx if rx.search(key) and (mx is None or mx.search(mesh))), None)
            if hit:
                ruled.add(hit["material"].split(".")[0])
            else:
                unruled = True
        for target in sorted(ruled):
            spec = mats.get(target, {})
            parent = mats.get(spec.get("parent"), {}) if "parent" in spec else spec
            weight = spec.get("params", {}).get("VertexColorWeight", 0)
            backdrop_vc = parent.get("graph") == "backdrop-texture" and parent.get("vertexColors") is True
            draws_land = parent.get("graph") == "river" and parent.get("mode") == "edge"
            # #2441: a grass instance with BedWeight reads COLOR_0 red as the terrain's river-bed mud share
            bed = parent.get("graph") == "grass" and spec.get("params", {}).get("BedWeight", 0) > 0
            if not (parent.get("graph") in (GLTF_VC, BAKED, "site-glass") or backdrop_vc or draws_land or bed
                    or (parent.get("graph") in ("grass", "gravel") and weight > 0)):
                errors.append(f"vertex-coloured key {where}: rule material {target} does not multiply the vertex colour in")
        if not unruled:
            continue  # every mesh using the key gets a rule's material
        if "baseColorTexture" in entry["material"].get("pbrMetallicRoughness", {}):
            continue  # Interchange's textured branch (bHasBaseColorTexture) multiplies the vertex colour itself
        if not match.search(key):
            errors.append(f"vertex-coloured key {where} does not match vertexColor.match {match.pattern!r}: it would render without its vertex colour")
            continue
        ext = entry["material"].get("extensions", {})
        master = next((m for e, m in GLTF_MASTERS if e in ext), GLTF_DEFAULT)
        if master not in masters:
            errors.append(f"vertex-coloured key {where}: Interchange gives it {master}, which vertexColor.masters does not map")
    return len(keys)


def glb_master(m):
    """The glTF master Interchange gives a GLB material (its extensions decide, else M_Default)."""
    return next((path for ext, path in GLTF_MASTERS if ext in (m.get("extensions") or {})), GLTF_DEFAULT)


def effective_master(table, key, m):
    """The master an imported instance has when the overrides run: the vertex-colour copy (`vertexColor`) for an untextured
    vertex-coloured key, else Interchange's glTF master."""
    master, vc = glb_master(m), table.get("vertexColor") or {}
    textured_ = "baseColorTexture" in ((m.get("pbrMetallicRoughness") or {}))
    if re.search(vc.get("match", "_vc"), key) and not textured_:
        return (vc.get("masters") or {}).get(master, master)
    return master


def mesh_keys(path):
    """(material key, glTF mesh name) pairs of a GLB; the mesh name is the StaticMesh asset name a `mesh` regex sees."""
    g = glb_json(path)
    names = [m.get("name", "") for m in g.get("materials", [])]
    return {(names[p["material"]], mesh.get("name", "")) for mesh in g.get("meshes", [])
            for p in mesh.get("primitives", []) if p.get("material") is not None}


def instance_override_check(export_dir, table, rule_rx, errors):
    """#2440: `instanceOverrides.entries` against the export; returns {key: entry match} of the overridden keys."""
    mats = table["materials"]
    entries = (table.get("instanceOverrides") or {}).get("entries", [])
    mpath = os.path.join(export_dir, "measurements.json")
    info = json.load(open(mpath, encoding="utf-8")).get("materials", {}) if os.path.isfile(mpath) else {}
    used = {}  # (zone, key) -> GLB material
    for name in sorted(os.listdir(export_dir)):
        if name.endswith(".glb") and name != "fixture.glb":
            for m in glb_json(os.path.join(export_dir, name)).get("materials", []):
                used[(name[:-4], m.get("name", ""))] = m
    replaced = lambda key: any(rx.search(key) for rx, _, _ in rule_rx)
    hits = {}
    for e in entries:
        rx = re.compile(e["match"])
        where = [(z, k, m) for (z, k), m in used.items() if rx.search(k) and (not e.get("zones") or z in e["zones"])]
        if not str(e.get("reason", "")).strip():
            errors.append(f"instanceOverrides {e['match']} has no reason")
        if not where:
            errors.append(f"instanceOverrides {e['match']} matches no key of the export in {e.get('zones') or 'any zone'}")
        if not ({"blend", "masters"} & set(e)):
            errors.append(f"instanceOverrides {e['match']} changes nothing (needs blend or masters)")
        if e.get("blend") not in (None, "opaque"):
            errors.append(f"instanceOverrides {e['match']}: blend {e['blend']!r} is not supported (only \"opaque\")")
        for src, dst in (e.get("masters") or {}).items():
            spec = mats.get(dst.split(".")[0])
            if not spec or spec.get("graph") not in (GLTF_FORWARD, GLTF_MIRROR_TINT, GLTF_FROST, GLTF_SNOW, GLTF_CAP, GLTF_STRAND, GLTF_WET) or str(spec.get("from")).split(".")[0] != src.split(".")[0] or not dst.startswith("/Game/Lunden/Generated/"):
                errors.append(f"instanceOverrides {e['match']}: {src} -> {dst} is not a listed generated {GLTF_FORWARD}, {GLTF_MIRROR_TINT}, {GLTF_FROST}, {GLTF_SNOW}, {GLTF_CAP}, {GLTF_STRAND} or {GLTF_WET} copy of {src}")
        if e.get("mesh"):  # #2792: the entry changes a copy of the instance for the meshes it names; they must exist
            mx, named = re.compile(e["mesh"]), set()
            for name in sorted(os.listdir(export_dir)):
                if name.endswith(".glb") and (not e.get("zones") or name[:-4] in e["zones"]):
                    named |= {n for k, n in mesh_keys(os.path.join(export_dir, name)) if rx.search(k) and mx.search(n)}
            if not named:
                errors.append(f"instanceOverrides {e['match']}: mesh {e['mesh']!r} selects no mesh with that key in {e.get('zones') or 'any zone'}")
        for zone, key, m in where:
            hits[key] = e["match"]
            if replaced(key):
                errors.append(f"instanceOverrides {e['match']}: a rule replaces {key}, so the override never applies")
            opacity = (info.get(key) or {}).get("opacity", 1)
            if e.get("blend") == "opaque" and opacity < OPAQUE_MIN:
                errors.append(f"instanceOverrides {e['match']}: {key} is {opacity:.0%} opaque on the web; drawing it opaque "
                              f"needs at least {OPAQUE_MIN:.0%}")
            if e.get("masters") and effective_master(table, key, m) not in e["masters"]:
                errors.append(f"instanceOverrides {e['match']}: {zone}/{key} is on {effective_master(table, key, m)} before the overrides, which it does not map")
    for (zone, key), m in sorted(used.items()):
        if re.search(r"_a\d+", key) and re.search(r"_e[0-9a-f]{6}", key) and not replaced(key):
            first = next((e for e in entries if re.search(e["match"], key)), None)
            if first is None or (first.get("zones") and zone not in first["zones"]):
                errors.append(f"translucent emissive key {zone}/{key} stays on Interchange's translucent instance: its "
                              "translucency volume lit the patio beer at about 0.3 of an opaque surface (#2440); add an "
                              "instanceOverrides entry or a rule")
    return hits


def wet_kinds_check(export_dir, table, errors):
    """#2798: `instanceOverrides.wetKinds`: a known kind, a key of the export in its zones (and a mesh, when it names one), and
    each such key's first instanceOverrides entry puts it on a copy with the wet step (gltf-wet, or `wet` on a frost / snow-cap copy) (import_world.py sets WetKind there). Returns the
    number of (zone, key, mesh) slots."""
    mats = table["materials"]
    entries = (table.get("instanceOverrides") or {}).get("entries", [])
    n = 0
    for w in (table.get("instanceOverrides") or {}).get("wetKinds", []):
        rx, mx = re.compile(w["match"]), re.compile(w["mesh"]) if w.get("mesh") else None
        if w.get("kind") not in WET_KINDS:
            errors.append(f"wetKinds {w['match']}: kind {w.get('kind')!r} is not one of {WET_KINDS}")
        slots = []
        for name in sorted(os.listdir(export_dir)):
            zone = name[:-4]
            if not name.endswith(".glb") or name == "fixture.glb" or (w.get("zones") and zone not in w["zones"]):
                continue
            slots += [(zone, k, mesh) for k, mesh in mesh_keys(os.path.join(export_dir, name)) if rx.search(k) and (mx is None or mx.search(mesh))]
        if not slots:
            errors.append(f"wetKinds {w['match']} matches no key{' and mesh' if mx else ''} of the export in {w.get('zones') or 'any zone'}")
        for zone, key, mesh in slots:
            n += 1
            first = next((e for e in entries if (not e.get("zones") or zone in e["zones"]) and re.search(e["match"], key)
                          and (not e.get("mesh") or re.search(e["mesh"], mesh))), None)
            targets = [mats.get(t.split(".")[0], {}) for t in ((first or {}).get("masters") or {}).values()]
            if not targets or any(not t.get("wet") for t in targets):
                errors.append(f"wetKinds {w['match']}: {zone}/{key} on {mesh} is not put on a copy with the wet step (`wet`) by its instanceOverrides entry")
    return n


def two_sided(mats, path):
    """The material's effective two-sidedness: its own `twoSided`, else its master's (a master without one is single-sided)."""
    spec = mats.get(path.split(".")[0], {})
    if spec.get("graph") == "river":
        return True  # river_material.py builds both river masters two-sided (the camera may be under the bridge's water)
    if "twoSided" in spec:
        return bool(spec["twoSided"])
    return bool(mats.get(spec.get("parent"), {}).get("twoSided")) if "parent" in spec else False


def double_sided_check(export_dir, mats, rule_rx, errors):
    """#2448: (key, mesh) pairs of double-sided GLB materials a rule replaces, and the rules that keep them single-sided
    with a reason. A rule without a reason sending one to a single-sided material is an error."""
    checked, excused = set(), set()
    for name in sorted(os.listdir(export_dir)):
        if not name.endswith(".glb"):
            continue
        j = glb_json(os.path.join(export_dir, name))
        materials = j.get("materials", [])
        for mesh in j.get("meshes", []):
            for p in mesh.get("primitives", []):
                if "material" not in p or not materials[p["material"]].get("doubleSided"):
                    continue
                key, mesh_name = materials[p["material"]].get("name", ""), mesh.get("name", "")
                hit = next((r for rx, mx, r in rule_rx if rx.search(key) and (mx is None or mx.search(mesh_name))), None)
                if not hit or (key, mesh_name) in checked:
                    continue
                checked.add((key, mesh_name))
                if two_sided(mats, hit["material"]):
                    continue
                if hit.get("singleSided"):
                    excused.add(hit["match"] + (" " + hit["mesh"] if hit.get("mesh") else ""))
                    continue
                errors.append(f"double-sided key {key} on {name[:-4]}/{mesh_name}: rule {hit['match']} sends it to single-sided "
                              f"{hit['material'].split('.')[-1]} (set twoSided on the material, or give the rule a singleSided reason)")
    return checked, excused


def separately_built_keys(interaction, by_node, errors):
    """#2561: material keys of the tap water meshes build_interaction.py draws with its own tap_visuals material.

    The same rule as build_interaction.build_water: a role with a `tapVisuals` spec, on every tap row that names a mesh
    for it, except a shower's stream (the shower spray keeps its imported material). The exporter names these through
    nameInteractionMaterial, which keeps the source descriptor nested and omits the powered label flag (check-export.mjs
    rejects `unlit` on lunden_tap_splash), so they are not powered unlit labels."""
    interaction = interaction or {}
    spec = interaction.get("tapVisuals") or {}
    keys = set()
    taps = list(interaction.get("taps", []))
    for unit in interaction.get("visits", {}).values():
        taps.extend(unit["taps"])
    for row in taps:
        for role in ("stream", "splash"):
            nid = row.get(role)
            if not spec.get(role) or not nid or (row.get("shower") and role != "splash"):
                continue
            if nid not in by_node:
                errors.append(f"tap water mesh {nid} ({role}) is in no GLB")
                continue
            keys.update(k for _, mkeys in by_node[nid][1] for k in mkeys)
    return keys


def unlit_label_check(export_dir, export_materials, table, rule_rx, errors, separate=frozenset()):
    """#2424/#2435: generic Basic keys must be unlit; mapped labels must also retain their image.

    `separate` (#2561, separately_built_keys) holds the tap water keys Unreal builds its own material for: they must
    not carry the powered label flag (`unlit`/`powerCut`), and are not labels."""
    section, mats = table.get("unlitLabel") or {}, table["materials"]
    master = mats.get((section.get("master") or "").split(".")[0])
    if (not master or master.get("graph") != GLTF_LABEL or master.get("from") != section.get("from")
            or section.get("from") != GLTF_MASTERS[0][1].split(".")[0] or not section["master"].startswith("/Game/Lunden/Generated/")):
        errors.append(f"material-map.json unlitLabel must name a generated {GLTF_LABEL} material built from {GLTF_MASTERS[0][1].split('.')[0]}")
    labels = {}
    for key, info in sorted(export_materials.items()):
        if key in separate:
            if "unlit" in info or "powerCut" in info:
                errors.append(f"{key} is a separately built tap water material but carries the powered unlit-label flag "
                              f"(unlit {info.get('unlit')}, powerCut {info.get('powerCut')}) (#2561)")
            continue
        if info.get("type") != "bas" or info.get("garageBake") or key.endswith("_patio_string_bulb"):
            continue
        cut = info.get("powerCut")
        if info.get("unlit") is not True or not isinstance(cut, (int, float)) or not 0 <= cut <= 1:
            errors.append(f"web unlit label {key} is exported lit (unlit {info.get('unlit')}, powerCut {cut}): re-export (#2435)")
            continue
        labels[key] = cut
        hits = [r for rx, mx, r in rule_rx if rx.search(key)]
        hit = next((r for r in hits if mats.get(r["material"].split(".")[0], {}).get("graph") != BAKED), None)
        if hit:
            errors.append(f"unlit label {key}: rule {hit['match']} replaces it with {hit['material']} (lit, without its image)")
    if not labels:
        errors.append("the export has no unlit labels (#2400/#2435: the flats' number signs at least)")
    seen = set()
    for name in sorted(os.listdir(export_dir)):
        if not name.endswith(".glb"):
            continue
        for m in glb_json(os.path.join(export_dir, name)).get("materials", []):
            if m.get("name") not in labels:
                continue
            seen.add(m["name"])
            info = export_materials[m["name"]]
            needs_texture = bool(info.get("texture") or info.get("map") or info.get("textured"))  # (#2801: named keys)
            if ("KHR_materials_unlit" not in m.get("extensions", {})
                    or (needs_texture and "baseColorTexture" not in m.get("pbrMetallicRoughness", {}))):
                errors.append(f"{name}: unlit label {m['name']} lacks KHR_materials_unlit or its base colour texture (it would import lit)")
    for key in sorted(set(labels) - seen):
        errors.append(f"unlit label {key} is in no GLB")
    return labels


def catch_all_check(by_node, rule_rx, errors):
    """#2442: a mesh-split key's fallback must explicitly name each intended residual mesh."""
    checked = set()
    for zone, parts in by_node.values():
        for name, keys in parts:
            for key in keys:
                if not any(mx is not None and rx.search(key) for rx, mx, _ in rule_rx):
                    continue
                hit = next((r for rx, mx, r in rule_rx if rx.search(key) and (mx is None or mx.search(name))), None)
                if hit is None or hit.get("mesh"):
                    continue
                catches = hit.get("catches")
                if not isinstance(catches, list) or name not in catches:
                    errors.append(f"shared key {key} on {zone}/{name} reaches an undeclared catch-all {hit['material']}; add a source-specific selector or explicit catches")
                checked.add((zone, name, key))
    return len(checked)


def parquet_check(export_dir, rule_rx, errors, zone, key, roughness, tile_size):
    """Keep distinct source colour and roughness maps on the native glTF instance."""
    data = glb_json(os.path.join(export_dir, f"{zone}.glb"))
    materials = data.get("materials", [])
    slots = [i for i, material in enumerate(materials) if material.get("name") == key]
    if len(slots) != 1:
        errors.append(f"{zone}: expected one textured parquet material {key}")
        return data, set()
    slot = slots[0]
    pbr = materials[slot].get("pbrMetallicRoughness", {})
    texture_ids = set()
    for channel in ("baseColorTexture", "metallicRoughnessTexture"):
        binding = pbr.get(channel, {})
        index = binding.get("index")
        try:
            texture = data["textures"][index]
            sampler = data["samplers"][texture["sampler"]]
            image = data["images"][texture["source"]]
        except (KeyError, IndexError, TypeError):
            errors.append(f"{key}: missing embedded {channel} texture, sampler or image")
            continue
        scale = binding.get("extensions", {}).get("KHR_texture_transform", {}).get("scale", [])
        if (image.get("mimeType") != "image/png" or "bufferView" not in image
            or sampler.get("wrapS") != 10497 or sampler.get("wrapT") != 10497
            or len(scale) != 2 or any(abs(actual - expected) > 1e-6
                                     for actual, expected in zip(scale, (1 / tile_size[0], 1 / tile_size[1])))):
            errors.append(f"{key}: {channel} must tile its embedded source image every {tile_size} metres")
        texture_ids.add(texture["source"])
    if len(texture_ids) != 2 or pbr.get("metallicFactor") != 0 or pbr.get("roughnessFactor") != roughness:
        errors.append(f"{key}: expected distinct colour and roughness images on the source non-metallic finish")
    meshes = {mesh["name"] for mesh in data["meshes"]
              if any(p.get("material") == slot for p in mesh["primitives"])}
    for name in meshes:
        if any(rx.search(key) and (mx is None or mx.search(name)) for rx, mx, _ in rule_rx):
            errors.append(f"{name}: a material rule replaces the source parquet from glTF")
    return data, meshes


def standard_parquet_check(export_dir, rule_rx, errors):
    """#2605: visit flats use the standard three-stave finish, including stair treads."""
    data, meshes = parquet_check(export_dir, rule_rx, errors, "hus-l",
                                 "std_ffffff_r75_m0_tex_standard_parquet", .75, (1.2, 4.4))
    if any(m.get("name") == "std_ffffff_r75_m0_tex" for m in data.get("materials", [])):
        errors.append("Hus L: unexpectedly falling back to untextured standard parquet")
    for name in ("mesh_l0_xm2195_z635_y0", "mesh_l1_xm3860_z712_y640"):
        if name not in meshes:
            errors.append(f"{name}: visit-flat floor lost the source standard parquet")
    return len(meshes)


def l1007_parquet_check(export_dir, rule_rx, errors):
    """#2487: five Ek Chalk floor plates carry the source finish; the stairs retain their existing look."""
    data, meshes = parquet_check(export_dir, rule_rx, errors, "l1007",
                                 "std_ffffff_r70_m0_tex_l1007_ek_chalk", .70, (1.08, 4.0))
    floor_plates = {"mesh_l0_x288_z635_y0", "mesh_l1_x288_z285_y325", "mesh_l1_x288_z1015_y325",
                    "mesh_l1_x193_z665_y325", "mesh_l1_x565_z665_y325"}
    if meshes != floor_plates:
        errors.append(f"L1007 Ek Chalk must cover exactly the floor plates: unexpected/missing {sorted(meshes ^ floor_plates)}")
    legacy = {i for i, m in enumerate(data.get("materials", [])) if m.get("name") == "std_ffffff_r70_m0_tex"}
    tread_meshes = {mesh["name"] for mesh in data["meshes"]
                   if any(p.get("material") in legacy for p in mesh["primitives"])}
    if len(tread_meshes) != 15 or tread_meshes & floor_plates:
        errors.append("L1007: the 15 existing stair treads must keep the original procedural material")
    return len(meshes)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    export_dir = args[0] if args else os.path.join(ROOT, "unreal", "Lunden", "Import")
    with open(os.path.join(ROOT, "tools", "unreal-engine", "material-map.json"), encoding="utf-8") as f:
        table = json.load(f)
    errors = []
    mats, rules, defaults = table["materials"], table["rules"], table.get("defaults", [])
    rule_rx = [(re.compile(r["match"]), re.compile(r["mesh"]) if r.get("mesh") else None, r) for r in rules]
    default_rx = [(re.compile(d["match"]), d) for d in defaults]

    # 2. rules -> listed materials
    for r in rules:
        if r["material"].split(".")[0] not in mats:
            errors.append(f"rule {r['match']} names {r['material']}, which is not listed under materials")
    for d in defaults:
        if not d.get("reason"):
            errors.append(f"default {d['match']} has no reason")
    # 3. instances -> masters and their parameters
    for path, spec in mats.items():
        if "parent" in spec:
            parent = mats.get(spec["parent"])
            if parent is None or "parent" in parent:
                errors.append(f"{path}: parent {spec['parent']} is not a listed master")
                continue
            supported = ({"AsphaltPatch", "RoadWear", "ZebraPaint", "LitterShare", "SnowHold", "SnowCap", "SnowRoof", "WetKind"}
                         if parent.get("asphalt") else {"Roughness", "LitterShare", "SnowHold", "SnowCap", "SnowRoof", "WetKind"}
                         if parent.get("courtBrick") else MASTER_PARAMS.get(parent.get("graph"), set()))
            unknown = set(spec.get("params", {})) - supported
            params = spec.get("params", {})
            if parent.get("graph") == "tiled" and bool(params.get("FilterBrick")) != (spec.get("surface") == "brick"):
                errors.append(f"{path}: only running-bond brick surfaces should enable the mortar footprint filter")
            if (params.get("FilterBrick") or params.get("FilterJoint")) and (params.get("Bond") != 0.5 or params.get("Stagger") != 0):
                errors.append(f"{path}: the mortar footprint filter expects alternate half-brick rows")
            if params.get("FilterJoint") and (params.get("FilterBrick") or not params.get("TexelBlur", 0) > 0):
                errors.append(f"{path}: FilterJoint (#2497) is the non-brick joint filter and needs the web canvas TexelBlur")
            if unknown:
                errors.append(f"{path}: {parent.get('graph')} master has no parameter(s) {sorted(unknown)}")
        elif spec.get("graph", "constant") not in ("constant", "river", GLTF_VC, GLTF_FORWARD, GLTF_MIRROR_TINT, BAKED, GLTF_LABEL, GLTF_FROST, GLTF_SNOW, GLTF_CAP, GLTF_STRAND, GLTF_WET, *MASTER_PARAMS):
            errors.append(f"{path}: unknown graph {spec.get('graph')}")
        if spec.get("graph") == GLTF_STRAND:  # #2630: build_materials.py screen_strand_ok reads the same three numbers
            strand = spec.get("screenStrand")
            if (not path.startswith("/Game/Lunden/Generated/") or not spec.get("from") or not isinstance(strand, dict)
                    or set(strand) != {"pixels", "radiusCm", "maxOffsetCm"}
                    or not all(type(v) in (float, int) and v > 0 for v in strand.values())):
                errors.append(f"{path}: a {GLTF_STRAND} master is generated (under /Game/Lunden/Generated/) from a `from` master "
                              "with positive screenStrand pixels, radiusCm and maxOffsetCm")
        if spec.get("graph") == GLTF_FROST and (not path.startswith("/Game/Lunden/Generated/") or spec.get("frost") not in FROST_KINDS
                                                or not spec.get("from")):
            errors.append(f"{path}: a {GLTF_FROST} master is generated (under /Game/Lunden/Generated/) from a `from` master "
                          f"with a frost kind {FROST_KINDS}")
        if spec.get("graph") == GLTF_CAP and (not path.startswith("/Game/Lunden/Generated/") or not spec.get("from")):
            errors.append(f"{path}: a {GLTF_CAP} master is generated (under /Game/Lunden/Generated/) from a `from` master")
        if spec.get("graph") in (GLTF_FROST, GLTF_CAP, GLTF_WET) and "wet" in spec and spec["wet"] is not True and spec["wet"] not in WET_KINDS:
            errors.append(f"{path}: wet {spec['wet']!r} is not one of {WET_KINDS} (#2798)")
        if spec.get("graph") == GLTF_WET and (not path.startswith("/Game/Lunden/Generated/") or not spec.get("wet") or not spec.get("from")):
            errors.append(f"{path}: a {GLTF_WET} master is generated (under /Game/Lunden/Generated/) from a `from` master with a wet kind")
        if spec.get("graph") == GLTF_SNOW and (not path.startswith("/Game/Lunden/Generated/") or spec.get("snow") not in ("ground", "roof") or not spec.get("from")):
            errors.append(f"{path}: a {GLTF_SNOW} master is generated (under /Game/Lunden/Generated/) from a `from` master with snow \"ground\" or \"roof\" (#2784)")
        if "opacityScale" in spec:
            profile = spec["opacityScale"]
            if (spec.get("graph") != GLTF_FORWARD or not isinstance(profile, dict)
                    or set(profile) != {"dark", "daylight"}
                    or not all(type(value) in (float, int) and 0 < value < float("inf") for value in profile.values())):
                errors.append(f"{path}: opacityScale requires a glTF forward master with positive daylight and dark scales")
        if spec.get("graph") == GLTF_MIRROR_TINT:
            tint = spec.get("mirrorTint")
            names = {"reflect", "tintDay", "tintNight", "reflectDay", "reflectNight"}
            if (not path.startswith("/Game/Lunden/Generated/") or not isinstance(tint, dict) or set(tint) != names
                    or not re.fullmatch(r"#[0-9a-f]{6}", str(tint.get("reflect")))
                    or not all(type(tint[n]) in (float, int) and 0 <= tint[n] < 100 for n in names - {"reflect"})):
                errors.append(f"{path}: a {GLTF_MIRROR_TINT} master is generated and needs mirrorTint {sorted(names)} "
                              "(reflect #rrggbb, non-negative gains)")
        if spec.get("graph") == BAKED and (not path.startswith("/Game/Lunden/Generated/")
                                           or not 0 <= spec.get("emergency", -1) <= 1 or spec.get("twoSided") is not True
                                           or not 0 < spec.get("opacity", 1) <= 1
                                           or not re.fullmatch(r"#[0-9a-f]{6}", spec.get("color", "#ffffff"))):
            errors.append(f"{path}: a {BAKED} master is generated (under /Game/Lunden/Generated/), two-sided, with emergency 0-1, "
                          "an optional opacity 0-1 and an optional #rrggbb color")
        if spec.get("graph") == "site-glass" and (not path.startswith("/Game/Lunden/Generated/") or not spec.get("raster")):
            errors.append(f"{path}: site glass must be generated and use raster geometry")
        if spec.get("graph") == "backdrop-texture":
            canvas = spec.get("canvas", "")
            if not re.fullmatch(r"[A-Za-z]+", canvas) or not os.path.isfile(os.path.join(
                    ROOT, "tools", "unreal-engine", "backdrop-textures", canvas + ".png")):
                errors.append(f"{path}: missing backdrop canvas {canvas}")
            if not all(isinstance(spec.get(key), bool) for key in ("vertexColors", "twoSided")):
                errors.append(f"{path}: backdrop must specify vertexColors and twoSided")
        # 4. source / assumption
        if not spec.get("source") or "assumption" not in spec:
            errors.append(f"{path}: needs `source` and `assumption`")
        if re.search(r"guess", (spec.get("source") or "") + (spec.get("note") or ""), re.I) and not spec.get("assumption"):
            errors.append(f"{path}: source says guess but the assumption is empty")

    # 5. #2308: every lawn key of the export (its colour map is the grass detail map, in any zone) has a rule to a grass
    # instance whose Color is the key's own colour
    mpath = os.path.join(export_dir, "measurements.json")
    if os.path.isfile(mpath):
        with open(mpath, encoding="utf-8") as f:
            export_materials = json.load(f).get("materials", {})
        lawns = {k: v for k, v in export_materials.items() if v.get("map") == GRASS_MAP}
        for key, info in sorted(lawns.items()):
            rule = next((r for rx, mx, r in rule_rx if rx.search(key) and mx is None), None)
            target = mats.get(rule["material"].split(".")[0]) if rule else None
            parent = mats.get(target.get("parent")) if target else None
            if not parent or parent.get("graph") != "grass":
                errors.append(f"lawn key {key} (map {GRASS_MAP}) has no rule to a grass material")
            elif target["params"].get("Color", "").lower() != info["color"].lower():
                errors.append(f"lawn key {key}: {rule['material']} Color {target['params'].get('Color')} is not the key's {info['color']}")
        print(f"lawn keys (map {GRASS_MAP}): {len(lawns)}, each on a grass material with its own colour")

        # 5b. #2433: every gravel key (the shared stone map) has a rule to a gravel instance whose Color, divided by the map's
        # linear mean as the web's gravelColor does, gives the key's colour (the export clips it to 1 per channel)
        mean = (json.load(open(mpath, encoding="utf-8")).get("site", {}).get("gravelSurface") or {}).get("mean")
        gravels = {k: v for k, v in export_materials.items() if v.get("map") == GRAVEL_MAP}
        for key, info in sorted(gravels.items()):
            rule = next((r for rx, mx, r in rule_rx if rx.search(key) and mx is None), None)
            target = mats.get(rule["material"].split(".")[0]) if rule else None
            parent = mats.get(target.get("parent")) if target else None
            if not parent or parent.get("graph") != "gravel":
                errors.append(f"gravel key {key} (map {GRAVEL_MAP}) has no rule to a gravel material")
            elif not mean:
                errors.append("measurements.json has no site.gravelSurface.mean: re-export (#2433)")
            else:
                want = [srgb_byte(min(1.0, linear_of(c) / mean)) for c in hex_channels(target["params"].get("Color", "#000000"))]
                got = hex_channels(info["color"])
                if any(abs(w - g * 255) > 1.01 for w, g in zip(want, got)):
                    errors.append(f"gravel key {key}: {rule['material']} Color {target['params'].get('Color')} / mean {mean} "
                                  f"is not the key's {info['color']}")
            if info.get("vertexColors") and target and target.get("params", {}).get("VertexColorWeight", 0) <= 0:
                errors.append(f"gravel key {key} is vertex-coloured (the boule court's tint) but {rule['material']} ignores it")
        print(f"gravel keys (map {GRAVEL_MAP}): {len(gravels)}, each on a gravel material with the web's colour")

        # 6. #2318: patterned web surfaces never fall back to Interchange's plain instance or another surface's material
        patterned, by_node, checked = look_classes(export_materials), zone_meshes(export_dir), {}
        if not any("looks" in info for info in export_materials.values()):
            errors.append("measurements.json has no materials[].looks: the export predates #2318, export again")
        for key, look, cls in patterned:
            nodes = look.get("nodes") or [nid for nid, (_, parts) in by_node.items() if any(key in k for _, k in parts)]
            for nid in nodes:
                zone, parts = by_node.get(nid, (None, []))
                for mesh_name, mkeys in parts:
                    if key not in mkeys:
                        continue
                    hit = next((r for rx, mx, r in rule_rx if rx.search(key) and (mx is None or mx.search(mesh_name))), None)
                    target = mats.get(hit["material"].split(".")[0]) if hit else None
                    got = target.get("surface") if target else None
                    if got != cls:
                        errors.append(f"{cls} look of key {key} on {zone}/{mesh_name} reaches "
                                      f"{hit['material'].split('.')[-1] if hit else 'the import default'} (draws {got or 'no ' + cls})")
                    if look.get("map") == "asphalt-aggregate-colour":
                        parent = mats.get(target["parent"], {}) if target and "parent" in target else {}
                        repair = mesh_name.startswith("mesh_street-asphalt-patches_")
                        if not parent.get("asphalt") or target.get("params", {}).get("AsphaltPatch") != int(repair):
                            errors.append(f"{zone}/{mesh_name}: expected the aggregate material with AsphaltPatch={int(repair)}")
                    checked.setdefault(cls, set()).add((zone, mesh_name, key))
        print("patterned surfaces (#2318): " + ", ".join(f"{c} {len(checked.get(c, ()))} mesh(es)" for c in PATTERNED)
              + f" from {len(patterned)} look(s); each on a material that draws its surface")

        # 6b. #2416: meshes drawing the same web canvas (a look's mapIndex) reach the same material in every zone. A
        # `mesh` selector names surfaces one by one; a sibling it misses (Hus L's patio and terrace screen walls next to
        # L1007's) falls through to the shared key's catch-all (white wall tiles) although the web paints it alike
        canvases = shared = 0
        for key, info in sorted(export_materials.items()):
            for look in info.get("looks", []):
                if look.get("mapIndex") is None:
                    continue
                reach = {}
                for nid in look.get("nodes") or []:
                    zone, parts = by_node.get(nid, (None, []))
                    for mesh_name, mkeys in parts:
                        if key in mkeys:
                            hit = next((r for rx, mx, r in rule_rx if rx.search(key) and (mx is None or mx.search(mesh_name))), None)
                            reach.setdefault(hit["material"].split(".")[-1] if hit else "the import default", []).append(f"{zone}/{mesh_name}")
                canvases += 1
                if len(reach) > 1:
                    errors.append(f"key {key} canvas {look['mapIndex']} ({look.get('surface') or look.get('map') or 'untagged'}) "
                                  "reaches different materials: " + "; ".join(f"{m}: {', '.join(sorted(w))}" for m, w in sorted(reach.items())))
                elif reach and sum(len(w) for w in reach.values()) > 1:
                    shared += 1
        print(f"shared web canvases (#2416): {canvases} look(s), {shared} drawn on several meshes, each mesh on the same material")
        # 9. #2425, #2813: the soldier courses and the stone worktop keep their canvas (both were plain white without it)
        textured = {m["name"] for name in sorted(os.listdir(export_dir)) if name.endswith(".glb")
                    for m in glb_json(os.path.join(export_dir, name)).get("materials", [])
                    if "baseColorTexture" in m.get("pbrMetallicRoughness", {})}
        for label, map_name in NAMED_CANVASES.items():
            keys = sorted(k for k, v in export_materials.items()
                          if v.get("map") == map_name or any(l.get("map") == map_name for l in v.get("looks", [])))
            if not keys:
                errors.append(f"no export key draws the {label} (map {map_name}): the web texture lost its name?")
            for key in keys:
                if key not in textured:
                    errors.append(f"{label} key {key} has no base colour texture in its GLB")
                hit = next((r for rx, mx, r in rule_rx if rx.search(key)), None)
                if hit:
                    errors.append(f"{label} key {key}: rule {hit['match']} replaces its canvas with {hit['material']}")
            print(f"{label}: {', '.join(keys) or 'none'}, each with its canvas in the GLB")

        # 11. #2435: the web's unlit labels stay unlit (a lit plate takes the wall's light and goes dark in a dark room)
        with open(mpath, encoding="utf-8") as f:
            interaction = json.load(f).get("interaction")
        separate = separately_built_keys(interaction, zone_meshes(export_dir), errors)
        labels = unlit_label_check(export_dir, export_materials, table, rule_rx, errors, separate)
        print(f"unlit labels (#2435): {len(labels)} keys, {sum(1 for v in labels.values() if v < 1)} dimmed by a power cut, "
              "each unlit with its image in every GLB; "
              f"{len(separate)} tap water key(s) built separately without the label flag (#2561: {', '.join(sorted(separate)) or 'none'})")

    # 10. #2448: double-sided web surfaces stay double-sided under a rule's material
    before = len(errors)
    checked, excused = double_sided_check(export_dir, mats, rule_rx, errors)
    single = len(errors) - before
    print(f"double-sided surfaces under rules (#2448): {len(checked)} key/mesh pair(s), "
          + (f"{single} on a single-sided material" if single else "each on a two-sided material")
          + (f" or a rule with a singleSided reason ({len(excused)}: {', '.join(sorted(excused))})" if excused else ""))
    for r in rules:
        if "singleSided" in r and not str(r["singleSided"]).strip():
            errors.append(f"rule {r['match']} has an empty singleSided reason")

    # 12. #2440: overrides on Interchange's own instances
    overridden = instance_override_check(export_dir, table, rule_rx, errors)
    print(f"instance overrides (#2440): {len(overridden)} key(s) changed on Interchange's instance ({', '.join(sorted(overridden))})")
    print(f"wet kinds (#2798): {wet_kinds_check(export_dir, table, errors)} zone/key/mesh slot(s), each on a copy with the wet step")

    # #2459: the shared rule must point to a generated copy of the lit standard glTF master.
    forward_target = (table.get("gltfTranslucency") or {}).get("master", "")
    forward_spec = mats.get(forward_target.split(".")[0], {})
    if not (forward_target.startswith("/Game/Lunden/Generated/") and forward_spec.get("graph") == GLTF_FORWARD
            and forward_spec.get("from") == GLTF_DEFAULT):
        errors.append("gltfTranslucency.master must name a generated gltf-surface-forward copy of Interchange M_Default")

    # 7. #2321: vertex colours drawn in every zone
    vc_keys = vertex_color_check(export_dir, table, rule_rx, errors)
    print(f"vertex-coloured keys (all zones): {vc_keys}, each on a master that multiplies the vertex colour in")

    # 13. Unknown siblings of a shared patterned key may not silently become wall tiles.
    catches = catch_all_check(zone_meshes(export_dir), rule_rx, errors)
    print(f"explicit shared-key catch-alls (#2442): {catches} mesh/key pairs")
    parquet = standard_parquet_check(export_dir, rule_rx, errors)
    print(f"standard parquet (#2605): {parquet} Hus L meshes with both source maps")
    parquet = l1007_parquet_check(export_dir, rule_rx, errors)
    print(f"Ek Chalk parquet (#2487): {parquet} L1007 floor plates with both source maps")

    # 1. coverage, per (key, mesh) so mesh selectors count
    nodes = scope_nodes(export_dir, table["scope"])
    per_key, selector_hits = {}, {i: 0 for i, r in enumerate(rules) if r.get("mesh")}
    for zone, node_id, parts, keys in nodes:
        for key in keys:
            per_key.setdefault(key, {"nodes": 0, "targets": set()})["nodes"] += 1
        for mesh_name, mkeys in parts:
            for key in mkeys:
                hit = next(((i, r) for i, (rx, mx, r) in enumerate(rule_rx) if rx.search(key) and (mx is None or mx.search(mesh_name))), None)
                if hit:
                    per_key.setdefault(key, {"nodes": 0, "targets": set()})["targets"].add(hit[1]["material"].split(".")[-1])
    # a `mesh` selector may name a mesh of any zone (#2318: the façades, roofs and ground outside the scope zones)
    for _, parts in zone_meshes(export_dir).values():
        for mesh_name, mkeys in parts:
            for key in mkeys:
                hit = next((i for i, (rx, mx, r) in enumerate(rule_rx) if rx.search(key) and (mx is None or mx.search(mesh_name))), None)
                if hit in selector_hits:
                    selector_hits[hit] += 1
    for i, n in selector_hits.items():
        if n == 0:
            errors.append(f"rule {rules[i]['match']} with mesh {rules[i]['mesh']} selects no mesh in the export (moved surface?)")
    mapped = defaulted = 0
    lines = []
    for key in sorted(per_key, key=lambda k: (-per_key[k]["nodes"], k)):
        info = per_key[key]
        if info["targets"]:
            mapped += 1
            lines.append(f"  {key:34s} {info['nodes']:4d}  -> {', '.join(sorted(info['targets']))}")
            continue
        d = next((d for rx, d in default_rx if rx.search(key)), None)
        if d is None:
            errors.append(f"key {key} ({info['nodes']} nodes) has neither a rule nor a default")
            lines.append(f"  {key:34s} {info['nodes']:4d}  UNMAPPED")
        else:
            defaulted += 1
            lines.append(f"  {key:34s} {info['nodes']:4d}  default: {d['reason'][:90]}")
    if "--table" in argv:
        print("\n".join(lines))
    print(f"material keys on {len(nodes)} building/ground nodes ({', '.join(table['scope']['zones'])}): "
          f"{len(per_key)} keys, {mapped} mapped by rules, {defaulted} on the import default with a reason, "
          f"{len(per_key) - mapped - defaulted} unmapped")
    for e in errors:
        print("ERROR: " + e)
    if errors:
        return 1
    print("MATERIAL_COVERAGE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
