"""#3095: the soft shade on the floor under loose furniture (src/contactshadow.js), without unreal: what
build_contact_shadows.py builds and furniture_seats.py lets follow a moved piece.

The web multiplies the displayed floor by 1 - strength * a, where `a` falls softly over the footprint's edge. Unreal's rooms
have neither global illumination (#2424) nor baked light, so nothing else darkens the floor under a sofa. A decal
darkens the floor's base colour instead, so every light on it is dimmed alike; DISPLAY turns the web's factor on the
displayed colour into one on linear light."""
DISPLAY = 2.2  # the display's gamma
ABOVE, BELOW = 2.0, 4.0  # cm the decal reaches over and under the piece's floor: over a thin rug's pile, down to the floor beside it (*guess*)
SUFFIX = ":contact-shadow"

CODE = """float2 h = Half.xy, p = abs(UV * 2.0 - 1.0) * (h + Soft);
float r = min(Radius, min(h.x, h.y));
float2 q = p - h + r;
float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
float a = 1.0 - smoothstep(-Soft, Soft, d);
return 1.0 - pow(1.0 - Strength * a, DISPLAY);"""


def data(measurements):
    return (measurements.get("furnishing") or {}).get("contactShadows") or {}


def tags(piece, measurements):
    """The tag a piece's shades carry, in a list; empty for a piece without one."""
    return [piece + SUFFIX] if any(row["id"] == piece for row in data(measurements).get("pieces", [])) else []


def code(spec):
    return CODE.replace("Strength", repr(float(spec["strength"]))).replace("Radius", repr(float(spec["radius"]))) \
        .replace("DISPLAY", repr(DISPLAY)).replace("Soft", repr(float(spec["soft"])))


def rows(spec):
    """One decal per rectangle: its tag, centre, the piece's y axis, size (depth, half y, half x with the soft edge) and half sides."""
    made = []
    for piece in spec.get("pieces", []):
        for i, rect in enumerate(piece["rects"]):
            x, y, z = rect["centre"]
            hx, hy = rect["half"]
            made.append({"tag": piece["id"] + SUFFIX, "name": f"{piece['id']}:{i}", "seasonal": piece.get("seasonal"), "half": (hx, hy), "y": tuple(rect["y"]),
                         "centre": (x, y, z + (ABOVE - BELOW) / 2), "size": ((ABOVE + BELOW) / 2, hy + spec["soft"], hx + spec["soft"])})
    return made
