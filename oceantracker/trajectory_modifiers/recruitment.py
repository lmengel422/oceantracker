from oceantracker.shared_info import shared_info as si
from oceantracker.trajectory_modifiers._base_trajectory_modifers import _BaseTrajectoryModifier
from oceantracker.util.parameter_checking import ParameterListChecker as PLC, ParamValueChecker as PVC


class Recruitment(_BaseTrajectoryModifier):
    """Mark particles recruited when eligible inside a configured polygon."""

    update_after_particle_properties = True

    def __init__(self):
        super().__init__()
        self.add_default_params(
            name=PVC("recruitment", str),
            criterion=PVC("length", str, possible_values=["age", "length"]),
            limit_age=PVC(30.0, float, min=0.0, units="days"),
            limit_length=PVC(0.93, float, min=0.0, units="mm"),
            duration_min=PVC(0.0, float, min=0.0, units="days"),
            stop_moving=PVC(True, bool),
            polygon_list=PLC([], dict, min_len=1, doc_str="Non-overlapping 2D recruitment polygons"),
        )

    def add_required_classes_and_settings(self, **kwargs):
        names = self._property_names()
        if names["inside"] not in si.class_roles.particle_properties:
            si.add_class(
                "particle_properties",
                class_name="InsidePolygonsNonOverlapping2D",
                name=names["inside"],
                polygon_list=self.params["polygon_list"],
                initial_value=-1,
                dtype="int32",
                write=False,
            )
        for name, initial_value, dtype, units in (
            (names["recruited"], 0, "int8", "boolean"),
            (names["zone"], -1, "int32", "zone_id"),
            (names["time"], 0.0, "float64", "seconds"),
            (names["current_zone"], -1, "int32", "zone_id"),
            (names["duration"], 0.0, "float64", "seconds"),
        ):
            if name not in si.class_roles.particle_properties:
                si.add_class(
                    "particle_properties",
                    class_name="ManuallyUpdatedParticleProperty",
                    name=name,
                    initial_value=initial_value,
                    dtype=dtype,
                    units=units,
                    write=name not in (names["current_zone"], names["duration"]),
                )

    def check_requirements(self):
        required = ["status", "age"]
        if self.params["criterion"] == "length":
            required.append("length")
        self.check_class_required_fields_prop_etc(required_props_list=required)

    def initial_setup(self):
        super().initial_setup()
        names = self._property_names()
        self.info["property_names"] = names
        self.inside_property = si.class_roles.particle_properties[names["inside"]]
        self.info["duration_min_seconds"] = self.params["duration_min"] * 86400.0

    def update(self, n_time_step, time_sec, active):
        names = self.info["property_names"]
        part_prop = si.class_roles.particle_properties
        self.inside_property.update(n_time_step, time_sec, active)

        recruited = part_prop[names["recruited"]].data
        zone_id = self.inside_property.data
        current_zone = part_prop[names["current_zone"]].data
        duration = part_prop[names["duration"]].data
        recruitment_zone = part_prop[names["zone"]].data
        time_recruited = part_prop[names["time"]].data
        status = part_prop["status"].data
        age = part_prop["age"].data
        length = part_prop["length"].data if self.params["criterion"] == "length" else None

        eligible_status = status[active] >= si.particle_status_flags.stationary
        candidates = active[eligible_status & (recruited[active] == 0)]
        if candidates.size == 0:
            return

        step_seconds = abs(float(si.settings.time_step))
        for n in candidates:
            polygon_id = zone_id[n]
            if polygon_id < 0:
                current_zone[n] = -1
                duration[n] = 0.0
                continue

            if current_zone[n] != polygon_id:
                current_zone[n] = polygon_id
                duration[n] = 0.0
            else:
                duration[n] += step_seconds

            meets_criterion = (
                age[n] >= self.params["limit_age"] * 86400.0
                if self.params["criterion"] == "age"
                else length[n] >= self.params["limit_length"]
            )
            if not meets_criterion or duration[n] < self.info["duration_min_seconds"]:
                continue

            recruited[n] = 1
            recruitment_zone[n] = polygon_id
            time_recruited[n] = time_sec
            if self.params["stop_moving"]:
                status[n] = si.particle_status_flags.stationary

    def _property_names(self):
        prefix = self.params["name"].replace(" ", "_").lower()
        return {
            "inside": f"{prefix}_inside_zone",
            "recruited": "recruited",
            "zone": "recruitment_zone_id",
            "time": "time_recruited",
            "current_zone": f"{prefix}_current_zone",
            "duration": f"{prefix}_time_in_zone",
        }
