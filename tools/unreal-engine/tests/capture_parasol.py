"""#2543: snap a private editor capture to the existing #2403 automatic target.

AdvanceParasol owns the rule and pose. Its private instance fields cannot be restored
with editor setters: the caller must discard its own unsaved map in finally. These
are capture snapshots, never a claim about elapsed game time or Tick behavior.
"""
import json
import math

import unreal as u

from parasol_control import validate

STATE = ("ParasolCanopy", "ParasolOpen", "ParasolAuto", "ParasolReady", "ParasolManual",
         "ParasolManualTarget", "ParasolManualAuto")


class CaptureParasol:
    def __init__(self, world, collection, rows):
        validate(rows)
        if len(rows) != 1:
            raise RuntimeError("Capture requires the actual single exported patio parasol")
        if collection is None:
            raise RuntimeError("Capture requires the actual UpdateSky weather collection")
        self.world, self.collection, self.row = world, collection, rows[0]
        drivers = u.GameplayStatics.get_all_actors_with_tag(world, "patio:string-driver")
        canopies = u.GameplayStatics.get_all_actors_with_tag(world, self.row["mesh"])
        if len(drivers) != 1 or len(canopies) != 1:
            raise RuntimeError("Capture requires exactly one patio driver and exported canopy")
        self.driver, self.canopy = drivers[0], canopies[0]
        self.component = self.canopy.get_component_by_class(u.StaticMeshComponent)
        parent = self.canopy.get_attach_parent_actor()
        if (not parent or self.row["id"] not in [str(tag) for tag in parent.tags]
                or not self.component or self.component != self.canopy.root_component
                or self.component.get_owner() != self.canopy or not self.component.static_mesh):
            raise RuntimeError("Capture parasol must keep its actual mesh root and exported furniture parent")
        self.initial = self.readback()
        if self.initial["controller"]["ParasolManual"]:
            raise RuntimeError("Automatic capture requires an unsaved map without a manual parasol override")
        u.log("LUNDEN_CAPTURE_PARASOL_INITIAL " + json.dumps(self.initial))

    def readback(self):
        state = {key: self.driver.get_editor_property(key) for key in STATE}
        bound = state["ParasolCanopy"]
        state["ParasolCanopy"] = bound.get_path_name() if bound else None
        component = self.component
        location = component.get_editor_property("relative_location")
        scale = component.get_editor_property("relative_scale3d")
        rotation = component.get_editor_property("relative_rotation")
        return {"driver": self.driver.get_path_name(), "controller": state,
                "canopy": self.canopy.get_path_name(), "component": component.get_path_name(),
                "componentOwner": component.get_owner().get_path_name(),
                "parent": self.canopy.get_attach_parent_actor().get_path_name(),
                "mesh": component.static_mesh.get_path_name(),
                "relativeLocationCm": [location.x, location.y, location.z],
                "relativeScale": [scale.x, scale.y, scale.z],
                "relativeRotationRollPitchYaw": [rotation.roll, rotation.pitch, rotation.yaw],
                "mobility": str(component.get_editor_property("mobility"))}

    def snap(self):
        # Match UpdatePatioParasol's own MPC inputs, including SunDir.B (the vertical sun component).
        scalar = lambda name: u.MaterialLibrary.get_scalar_parameter_value(self.world, self.collection, name)
        raw_month, daylight, overcast = scalar("Month"), scalar("Daylight"), scalar("Overcast")
        sun_height = u.MaterialLibrary.get_vector_parameter_value(self.world, self.collection, "SunDir").b
        if (not all(math.isfinite(value) for value in (raw_month, daylight, sun_height, overcast))
                or not 1 <= int(raw_month) <= 12 or daylight < 0):
            raise RuntimeError("Parasol capture needs initialized UpdateSky MPC inputs")
        if self.driver.get_editor_property("ParasolManual"):
            raise RuntimeError("An automatic capture acquired a manual parasol override")
        self.driver.call_method("AdvanceParasol", (0.0, int(raw_month), sun_height, overcast, True))
        if self.driver.get_editor_property("ParasolCanopy") != self.canopy:
            raise RuntimeError("Parasol controller resolved a different canopy")
        result = {"inputs": {"rawMonth": raw_month, "month": int(raw_month), "daylight": daylight,
                             "sunHeight": sun_height, "overcast": overcast},
                  "call": {"function": "AdvanceParasol", "elapsed": 0.0, "first": True},
                  "actual": self.readback()}
        u.log("LUNDEN_CAPTURE_PARASOL " + json.dumps(result))
        return result
