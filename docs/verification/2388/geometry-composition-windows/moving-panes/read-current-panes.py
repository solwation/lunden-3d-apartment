"""Read exported panes from the loaded Unreal actor transforms for a diagnostic."""
from itertools import product
from math import sqrt
import json
from pathlib import Path

import unreal as ue


def as_web(position):
    return (position.x * .01, position.z * .01, position.y * .01)


def to_native(position):
    x, y, z = position
    return ue.Vector(x * 100, z * 100, y * 100)


def actor_with_tag(actors, tag):
    [actor] = [a for a in actors if tag in map(str, a.tags)]
    return actor


def pane_components(actors, panes, glass_material):
    populated = {}
    for row in panes:
        actor = actor_with_tag(actors, row['id'])
        available = [
            (component, index)
            for component in actor.get_components_by_class(ue.StaticMeshComponent)
            for index in range(component.get_num_materials())
            if component.get_material(index) == glass_material
        ]
        [(component, slot)] = available
        populated[row['id']] = component, slot
    return populated


def read_closed_boxes(actors, panes, original):
    components = pane_components(actors, panes, original)
    local_corners = {}
    for pane in panes:
        pane_id = pane['id']
        component, _ = components[pane_id]
        transform = component.get_world_transform()
        to_local = ue.MathLibrary.inverse_transform_location
        local_corners[pane_id] = tuple(
            to_local(transform, to_native(point))
            for point in product(*zip(pane['min'], pane['max'], strict=True))
        )
    return components, local_corners


def runtime_boxes(components, corners):
    boxes = {}
    for pane_id, (component, _) in components.items():
        current = component.get_world_transform()
        c = tuple(as_web(ue.MathLibrary.transform_location(current, corner))
                  for corner in corners[pane_id])
        edges = [[a-b for a,b in zip(c[i],c[0],strict=True)] for i in (4,2,1)]
        widths = [sqrt(sum(a*a for a in edge)) for edge in edges]
        axes = [[a/width for a in edge] for edge,width in zip(edges,widths,strict=True)]
        assert all(width > 0 for width in widths)
        assert all(abs(sum(a*b for a,b in zip(axes[j],axes[k],strict=True)))<1e-5
                   for j,k in ((0,1),(0,2),(1,2)))
        boxes[pane_id] = dict(center=tuple((a+b)/2 for a,b in zip(c[0],c[-1],strict=True)),
                               halfWidths=[width*.5 for width in widths],axes=axes,
                               closedSampleCorner=c[0])
    return boxes


def format_vector(value):
    return 'float3(' + ','.join(format(x, '.12f') for x in value) + ')'


def replace_coverage(shader, boxes):
    start = shader.index('float nearest = 2.0;')
    end = shader.index('if (nearest > 1.0) return Background;', start)
    body = '''
float nearest = 2.0;
float3 sourceNormal = float3(0,0,1);
'''
    for box in boxes.values():
        axes = ','.join(format_vector(axis) for axis in box['axes'])
        body += f'''{{
    float3 axes[3] = {{{axes}}};
    float3 w = camera - {format_vector(box['center'])};
    float3 extents = {format_vector(box['halfWidths'])};
    float front = 0.0;
    float back = 1.0;
    float3 faceNormal = axes[2];
    [unroll] for (int d=0; d<3; ++d) {{
        float origin = dot(w, axes[d]);
        float dir = dot(ray, axes[d]);
        if (abs(dir) <= 1e-7) {{
            if (abs(origin) > extents[d]) front = 2.0;
        }} else {{
            float q0 = (-extents[d]-origin)/dir;
            float q1 = ( extents[d]-origin)/dir;
            if (min(q0,q1) > front) {{
                front = min(q0,q1);
                faceNormal = dir > 0.0 ? -axes[d] : axes[d];
            }}
            back = min(back,max(q0,q1));
        }}
    }}
    if (front>0.0 && front<=back && front<nearest) {{
        nearest = front;
        sourceNormal = faceNormal;
    }}
}}
'''
    result = shader[:start] + body + shader[end:]
    result = result.replace(
        'if (nearest > 1.0) return Background;',
        '''if (nearest > 1.0) return Background;
if (ForegroundDepth.r > 0.0 && ForegroundDepth.r < nearest * SceneDepth.r)
    return Background;''')
    return result.replace('float3 n = float3(0.0, 0.0, 1.0);','float3 n = sourceNormal;')
