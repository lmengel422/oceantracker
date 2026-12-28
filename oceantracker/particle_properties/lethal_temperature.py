import numpy as np

from oceantracker.particle_properties._base_particle_properties import CustomParticleProperty
from oceantracker.shared_info import shared_info as si
from oceantracker.util.biological_util import ensure_reader_field_particle_property
from oceantracker.util.numba_util import njitOTparallel, prange
from oceantracker.util.parameter_checking import ParamValueChecker as PVC


class LethalTemperature(CustomParticleProperty):
    """Kill particles outside configured egg or larval temperature limits."""

    update_after_trajectory_modifiers = True

    def __init__(self):
        super().__init__()
        self.add_default_params(
            name=PVC("lethal_temperature_cause", str),
            dtype=PVC("int8", str),
            units=PVC("cause_code", str),
            description=PVC("0=alive, 1=dead cold, 2=dead hot", str),
            temperature_field=PVC("temp", str),
            use_growth_stage=PVC(True, bool),
            stage_property_name=PVC("stage", str),
            minimum_larval_stage=PVC(0, int, min=0,
                doc_str="First stage using larval limits; default 0 matches EGCGrowth's zoea stage. Set 1 for eggs at stage 0."),
            cold_lethal_temperature_egg=PVC(-100.0, float, units="C"),
            hot_lethal_temperature_egg=PVC(100.0, float, units="C"),
            cold_lethal_temperature_larva=PVC(-100.0, float, units="C"),
            hot_lethal_temperature_larva=PVC(100.0, float, units="C"),
        )

    def add_required_classes_and_settings(self, **kwargs):
        self.params["temperature_field"] = ensure_reader_field_particle_property(
            self.params["temperature_field"], self
        )
        stage_name = self.params["stage_property_name"]
        if self.params["use_growth_stage"] and stage_name not in si.class_roles.particle_properties:
            si.add_class(
                "particle_properties",
                class_name="ManuallyUpdatedParticleProperty",
                name=stage_name,
                initial_value=0,
                dtype="int32",
                units="stage",
                description="Length-derived biological stage",
            )

    def initial_setup(self):
        super().initial_setup()
        params = self.params
        cold = [params["cold_lethal_temperature_egg"], params["cold_lethal_temperature_larva"]]
        hot = [params["hot_lethal_temperature_egg"], params["hot_lethal_temperature_larva"]]
        if any(c >= h for c, h in zip(cold, hot)):
            si.msg_logger.msg(
                "LethalTemperature cold thresholds must be lower than hot thresholds",
                caller=self,
                fatal_error=True,
            )
        self.info["cold_thresholds"] = np.asarray(cold, dtype=np.float64)
        self.info["hot_thresholds"] = np.asarray(hot, dtype=np.float64)

    def check_requirements(self):
        required = ["status", self.params["temperature_field"]]
        if self.params["use_growth_stage"]:
            required.append(self.params["stage_property_name"])
        self.check_class_required_fields_prop_etc(required_props_list=required)

    def update(self, n_time_step, time_sec, active):
        part_prop = si.class_roles.particle_properties
        if self.params["use_growth_stage"]:
            stages = part_prop[self.params["stage_property_name"]].data
            minimum_larval_stage = self.params["minimum_larval_stage"]
        else:
            # Preserve the explicit no-stage mode: all particles use egg limits.
            stages = np.zeros_like(part_prop["status"].data)
            minimum_larval_stage = 1
        self._apply_mortality(
            self.data,
            part_prop[self.params["temperature_field"]].data,
            stages,
            part_prop["status"].data,
            self.info["cold_thresholds"],
            self.info["hot_thresholds"],
            si.particle_status_flags.outside_open_boundary,
            si.particle_status_flags.dead,
            active,
            minimum_larval_stage,
        )

    @staticmethod
    @njitOTparallel
    def _apply_mortality(
        cause,
        temperature,
        stage,
        status,
        cold_thresholds,
        hot_thresholds,
        minimum_alive_status,
        status_dead,
        active,
        minimum_larval_stage=1,
    ):
        for nn in prange(active.size):
            n = active[nn]
            if status[n] < minimum_alive_status:
                continue
            temp = temperature[n]
            if not np.isfinite(temp):
                continue
            stage_index = 1 if stage[n] >= minimum_larval_stage else 0
            if temp <= cold_thresholds[stage_index]:
                cause[n] = 1
                status[n] = status_dead
            elif temp >= hot_thresholds[stage_index]:
                cause[n] = 2
                status[n] = status_dead
