#!/usr/bin/env python3
"""#2362: material families per exported level zone and the Unreal treatment each surface gets.

    python3 -I tools/unreal-engine/material-inventory.py <export dir> [--keys]

Reads only the export (<zone>.glb JSON chunks, measurements.json) and material-map.json; no engine. Treatment is what
import_world.py does at import (rules, instanceOverrides, else Interchange's instance of the GLB material). Derived
builders that change a level's materials afterwards (seasons, weather, facade reflections, mirrors, hedges, river) are
not seen here. `--keys` also lists every surface whose web colour map is neither in the GLB nor replaced by a rule.
"""
import collections
import json
import pathlib
import re
import struct
import sys

ZONES = ('l1007', 'l1007-uteplats', 'l1007-entre', 'hus-l', 'kvarteret', 'gard', 'omgivning', 'vegetation', 'fond',
         'campus', 'paddock', 'utegym')
FAMILIES = ('solar', 'water', 'gravel', 'grass', 'roof seam', 'roof felt/tile', 'brick', 'render', 'paving/asphalt',
            'wood', 'mirror', 'glass/translucent', 'metal', 'tile', 'unlit sign/lamp', 'emissive', 'textured (other)',
            'vertex-coloured (other)', 'plain')
ROOF_SEAM = ('std_43494e_r70_m15_tex_ds',)  # material-map.json: MI_LundenRoofSeam
MIRROR = re.compile(r'^std_(c6d0d4_r6_m90$|ffffff_(r5_m10_e4a4a4a|r30_m10_e262626|r15_m0)_tex)')  # mirror_glass.py


def glb(path):
    with open(path, 'rb') as f:
        f.read(12)
        length = struct.unpack('<II', f.read(8))[0]
        return json.loads(f.read(length))


def family(key, info, mesh, target):
    surface, cmap = info.get('surface'), info.get('map') or ''
    name = f'{cmap} {target} {mesh}'.lower()
    if cmap == 'solar-cell-colour':
        return 'solar'
    if re.search(r'river_(flow|edge)|water', name):
        return 'water'
    if surface == 'gravel' or 'gravel' in name:
        return 'gravel'
    if surface == 'grass' or 'grass' in cmap or 'MI_LundenGrass' in target:
        return 'grass'
    if key in ROOF_SEAM:
        return 'roof seam'
    if surface == 'roof' or re.search(r'roof-surface|backdrop\w*roof|rooffelt', name):
        return 'roof felt/tile'
    if surface == 'brick' or 'brick' in target.lower():
        return 'brick'
    if surface == 'render' or cmap == 'render-albedo':
        return 'render'
    if surface in ('paving', 'asphalt') or re.search(r'paving|asphalt|cobble|kerb', name):
        return 'paving/asphalt'
    if surface == 'wood' or re.search(r'parquet|wood', name):
        return 'wood'
    if MIRROR.search(key):
        return 'mirror'
    if re.search(r'_a\d+', key) or info.get('hint') in ('glass', 'window') or 'glass' in target.lower():
        return 'glass/translucent'
    if info['metalness'] >= .3 or surface in ('metal', 'car'):
        return 'metal'
    if info.get('hint') == 'tile' or 'MI_LundenTile' in target:
        return 'tile'
    if info['type'] == 'bas':
        return 'unlit sign/lamp'
    if info.get('emissive'):
        return 'emissive'
    if info['textured']:
        return 'textured (other)'
    return 'vertex-coloured (other)' if info['vertexColors'] else 'plain'


def inventory(export, table):
    """{(zone, family): {treatment: [(key, mesh, triangles)]}}; a surface is one glTF primitive drawn by one node."""
    looks = json.loads((export / 'measurements.json').read_text(encoding='utf-8'))['materials']
    rules = [(re.compile(r['match']), r.get('mesh') and re.compile(r['mesh']), r['material'].rsplit('.', 1)[-1])
             for r in table['rules']]
    over = table['instanceOverrides']
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for zone in ZONES:
        g = glb(export / f'{zone}.glb')
        for node in g['nodes']:
            if 'mesh' not in node:
                continue
            mesh = g['meshes'][node['mesh']]
            for prim in mesh['primitives']:
                mat = g['materials'][prim['material']]
                key = mat['name']
                if key not in looks:  # collision proxies, not drawn
                    continue
                info = looks[key]
                count = prim.get('indices', prim['attributes']['POSITION'])
                triangles = g['accessors'][count]['count'] // 3
                target = next((t for rx, mx, t in rules if rx.search(key) and (not mx or mx.search(mesh['name']))), '')
                changed = any(rx.search(key) and (not e.get('zones') or zone in e['zones'])
                              and (not e.get('mesh') or re.search(e['mesh'], mesh['name']))
                              for e in over['entries'] + over['wetKinds'] for rx in [re.compile(e['match'])])
                textured = 'baseColorTexture' in mat.get('pbrMetallicRoughness', {})
                if info.get('looks'):
                    colour_map = any(look.get('mapIndex') is not None for look in info['looks'])
                else:
                    colour_map = info.get('map')
                if target:
                    treatment = 'rule'
                elif colour_map and not textured and not info.get('mapMean'):
                    treatment = 'map missing'
                elif changed:
                    treatment = 'override'
                elif textured:
                    treatment = 'GLB texture'
                else:
                    treatment = 'flat factors'
                out[zone, family(key, info, mesh['name'], target)][treatment].append((key, mesh['name'], triangles, target))
    return out


def main(argv):
    root = pathlib.Path(__file__).resolve().parents[2]
    export = pathlib.Path(argv[0])
    table = json.loads((root / 'tools/unreal-engine/material-map.json').read_text(encoding='utf-8'))
    out = inventory(export, table)
    treatments = ('rule', 'override', 'GLB texture', 'flat factors', 'map missing')
    print('Cells: material keys / triangles.\n')
    print('| Zone | Family | ' + ' | '.join(treatments) + ' | Hand-made materials |')
    print('| --- | --- | ' + '--- | ' * len(treatments) + '--- |')
    for zone in ZONES:
        for fam in FAMILIES:
            row = out.get((zone, fam))
            if not row:
                continue
            cells = [f"{len({s[0] for s in row[t]})} / {sum(s[2] for s in row[t])}" if t in row else '' for t in treatments]
            names = sorted({re.sub(r'^M[I]?_Lunden', '', s[3]) for s in row.get('rule', [])})
            print(f"| {zone} | {fam} | " + ' | '.join(cells) + f" | {', '.join(names)} |")
    if '--keys' in argv:
        print()
        for (zone, fam), row in sorted(out.items()):
            seen = collections.defaultdict(lambda: [0, ''])
            for key, mesh, triangles, _ in row.get('map missing', []):
                seen[key][0] += triangles
                seen[key][1] = mesh
            for key, (triangles, mesh) in seen.items():
                print(f'{zone}\t{fam}\t{key}\t{triangles}\t{mesh}')


if __name__ == '__main__':
    main(sys.argv[1:])
