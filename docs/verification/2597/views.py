"""#2597: the paired web / Unreal lift-panel views, computed from an export's measurements.json.

    python3 docs/verification/2597/views.py <measurements.json> > docs/verification/2597/views.json

Per house (L and A): `travel` (the landing of stop 1, its call lit, the car on its way up from stop 0 and nearest
stop 0), `car` (inside the car, bound for stop 2 from the car, nearest stop 1) and `cut` (the landing of stop 1 in a
power cut, the car there). The camera stands on the landing / in the car looking at the indicator and the button plate.
"""
import json
import math
import sys

EYE = 1.62
m = json.load(open(sys.argv[1], encoding="utf-8"))
lifts = {r["house"]: r for r in m["interaction"]["lifts"]}
buttons = m["interaction"]["liftButtons"]
views = []


def web(n):  # a unit vector on Unreal axes -> web axes
    return [n[0], n[2], n[1]]


def aim(eye, target):
    d = [b - a for a, b in zip(eye, target)]
    yaw = math.degrees(math.atan2(-d[0], -d[2]))
    return round(yaw, 3), round(math.degrees(math.atan2(d[1], math.hypot(d[0], d[2]))), 3)


for house in ("l", "a"):
    row = lifts[house]
    stops = [s["web"][1] for s in row["stops"]]
    start = stops[row["start"]]
    panel = row["panel"]
    k = 1
    ind = panel["indicators"][1 + k]
    c, n = ind["centre"]["web"], web(ind["normal"])
    calls = [b["position"]["web"] for b in buttons if b["house"] == house and b["kind"] == "call" and b["stop"] == k]
    p = [sum(v[i] for v in calls) / len(calls) for i in range(3)]
    target = [(c[0] + p[0]) / 2, (c[1] + p[1]) / 2, (c[2] + p[2]) / 2]
    eye = [target[0] + n[0] * 1.7, stops[k] + EYE, target[2] + n[2] * 1.7]
    yaw, pitch = aim(eye, target)
    travel = {"at": None, "target": k, "height": stops[0] + 0.4 * (stops[1] - stops[0]), "v": row["speed"], "lit": [k, False],
              "powered": True}
    views.append({"id": f"{house}-travel", "house": house, "eye": eye, "yawDeg": yaw, "pitchDeg": pitch, "state": travel})
    views.append({"id": f"{house}-cut", "house": house, "eye": eye, "yawDeg": yaw, "pitchDeg": pitch,
                  "state": {"at": k, "target": None, "height": stops[k], "v": 0, "lit": None, "powered": False}})
    # in the car: its indicator over the door and its button column, the car bound for stop 2 from stop 1
    h = stops[1] + 0.3 * (stops[2] - stops[1])
    ind = panel["indicators"][0]
    c, n = list(ind["centre"]["web"]), web(ind["normal"])
    cars = [b["position"]["web"] for b in buttons if b["house"] == house and b["kind"] == "car"]
    p = [sum(v[i] for v in cars) / len(cars) for i in range(3)]
    target = [(c[0] + p[0]) / 2, (c[1] + p[1]) / 2 - start + h, (c[2] + p[2]) / 2]
    eye = [target[0] + n[0] * 1.25 - (p[0] - c[0]) * 0.4, h + EYE, target[2] + n[2] * 1.25 - (p[2] - c[2]) * 0.4]
    yaw, pitch = aim(eye, target)
    views.append({"id": f"{house}-car", "house": house, "eye": eye, "yawDeg": yaw, "pitchDeg": pitch,
                  "state": {"at": None, "target": 2, "height": h, "v": row["speed"], "lit": [2, True], "powered": True}})
for v in views:
    v["eye"] = [round(x, 4) for x in v["eye"]]
    v["state"]["height"] = round(v["state"]["height"], 4)
print(json.dumps({"viewport": [1280, 720], "verticalFovDeg": 72, "hour": 14, "views": views}, indent=1))
