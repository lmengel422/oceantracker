import numpy as np

from oceantracker.shared_info import shared_info as si
from oceantracker.trajectory_modifiers._base_trajectory_modifers import _BaseTrajectoryModifier
from oceantracker.util.parameter_checking import ParamValueChecker as PVC


class DielVerticalMigration(_BaseTrajectoryModifier):
    """Move eligible particles to configured daytime and nighttime depths."""

    update_after_particle_properties = True

    def __init__(self):
        super().__init__()
        self.add_default_params(
            name=PVC("egc_dvm", str),
            daytime_depth=PVC(-15.0, float, units="m"),
            nighttime_depth=PVC(-3.0, float, units="m"),
            sunrise=PVC("03:00", str),
            sunset=PVC("23:00", str),
            use_growth_stage=PVC(True, bool),
            stage_property_name=PVC("stage", str),
            minimum_stage=PVC(0, int, min=0),
            minimum_age=PVC(0.0, float, min=0.0, units="days"),
        )

    def initial_setup(self):
        super().initial_setup()
        sunrise = self._parse_clock_time(self.params["sunrise"], "sunrise")
        sunset = self._parse_clock_time(self.params["sunset"], "sunset")
        if sunrise >= sunset:
            si.msg_logger.msg(
                "DielVerticalMigration sunrise must be earlier than sunset",
                caller=self,
                fatal_error=True,
            )
        self.info["sunrise_seconds"] = sunrise
        self.info["sunset_seconds"] = sunset

    def check_requirements(self):
        required = ["x", "status", "age", "tide", "water_depth"]
        if self.params["use_growth_stage"]:
            required.append(self.params["stage_property_name"])
        self.check_class_required_fields_prop_etc(required_props_list=required, requires3D=True)
        if self.params["use_growth_stage"]:
            for prop in si.class_roles.particle_properties.values():
                if (prop.params.get("stage_property_name") == self.params["stage_property_name"]
                        and "stage_thresholds" in prop.params
                        and self.params["minimum_stage"] >= len(prop.params["stage_thresholds"])):
                    si.msg_logger.msg(
                        "DielVerticalMigration minimum_stage cannot be reached by the configured growth stages",
                        caller=self, error=True,
                        hint="Lower minimum_stage, add growth thresholds, or use the age gate.",
                    )

    def update(self, n_time_step, time_sec, active):
        part_prop = si.class_roles.particle_properties
        moving = part_prop["status"].find_subset_where(
            active,
            "eq",
            si.particle_status_flags.moving,
            out=self.get_partID_buffer("B1"),
        )
        if moving.size == 0:
            return

        if self.params["use_growth_stage"]:
            stage = part_prop[self.params["stage_property_name"]].data
            moving = moving[stage[moving] >= self.params["minimum_stage"]]
        else:
            age = part_prop["age"].data
            moving = moving[age[moving] >= self.params["minimum_age"] * 86400.0]
        if moving.size == 0:
            return

        second_of_day = float(time_sec) % 86400.0
        is_day = self.info["sunrise_seconds"] <= second_of_day < self.info["sunset_seconds"]
        depth = self.params["daytime_depth"] if is_day else self.params["nighttime_depth"]
        depth = -abs(float(depth))

        x = part_prop["x"].data
        tide = part_prop["tide"].data
        water_depth = part_prop["water_depth"].data
        target_z = tide[moving] + depth
        x[moving, 2] = np.maximum(target_z, -water_depth[moving])

    @staticmethod
    def _parse_clock_time(value, name):
        try:
            parts = value.split(":")
            if len(parts) != 2:
                raise ValueError
            hour, minute = (int(part) for part in parts)
            if not 0 <= hour <= 23 or not 0 <= minute <= 59:
                raise ValueError
            return hour * 3600 + minute * 60
        except (AttributeError, TypeError, ValueError):
            si.msg_logger.msg(
                f'DielVerticalMigration {name} must use HH:MM in 24-hour time, got {value!r}',
                fatal_error=True,
            )
            return 0
