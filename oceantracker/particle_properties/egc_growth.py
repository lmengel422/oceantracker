import numpy as np

from oceantracker.particle_properties._base_particle_properties import CustomParticleProperty
from oceantracker.shared_info import shared_info as si
from oceantracker.util.biological_util import ensure_reader_field_particle_property
from oceantracker.util.numba_util import njitOTparallel, prange
from oceantracker.util.parameter_checking import ParameterListChecker as PLC, ParamValueChecker as PVC


class EGCGrowth(CustomParticleProperty):
    """EGC length growth and length-derived life stage."""

    def __init__(self):
        super().__init__()
        self.add_default_params(
            name=PVC("length", str),
            units=PVC("mm", str),
            description=PVC("EGC particle length", str),
            l_settle=PVC(1.27, float, min=0.0, units="mm"),
            l_hatch=PVC(0.62, float, min=0.0, units="mm"),
            beta=PVC(3.689, float),
            temperature_field=PVC("temp", str),
            stage_property_name=PVC("stage", str),
            stage_tags=PLC(["zoea"], str, min_len=1),
            stage_thresholds=PLC([0.62], float, min_len=1, units="mm"),
        )

    def add_required_classes_and_settings(self, **kwargs):
        params = self.params
        params["temperature_field"] = ensure_reader_field_particle_property(
            params["temperature_field"], self
        )

        if params["stage_property_name"] not in si.class_roles.particle_properties:
            si.add_class(
                "particle_properties",
                class_name="ManuallyUpdatedParticleProperty",
                name=params["stage_property_name"],
                initial_value=0,
                dtype="int32",
                units="stage",
                description="Length-derived biological stage",
            )

    def initial_setup(self):
        super().initial_setup()
        params = self.params
        thresholds = np.asarray(params["stage_thresholds"], dtype=np.float64)

        if thresholds.size == 0 or np.any(~np.isfinite(thresholds)) or np.any(np.diff(thresholds) < 0):
            si.msg_logger.msg(
                "EGCGrowth stage_thresholds must be finite and in ascending order",
                caller=self,
                fatal_error=True,
            )
        if len(params["stage_tags"]) != thresholds.size:
            si.msg_logger.msg(
                "EGCGrowth stage_tags and stage_thresholds must have the same length",
                caller=self,
                fatal_error=True,
            )
        if params["l_settle"] < params["l_hatch"]:
            si.msg_logger.msg(
                "EGCGrowth l_settle must be greater than or equal to l_hatch",
                caller=self,
                fatal_error=True,
            )

        self.info["stage_thresholds"] = thresholds
        self.info["stage_tags"] = list(params["stage_tags"])
        self.stage_property = si.class_roles.particle_properties[params["stage_property_name"]]

    def check_requirements(self):
        self.check_class_required_fields_prop_etc(
            required_props_list=["age", self.params["temperature_field"], self.params["stage_property_name"]]
        )

    def initial_value_at_birth(self, new_part_IDs):
        self.set_values(self.params["l_hatch"], new_part_IDs)
        self._update_stage(new_part_IDs)

    def update(self, n_time_step, time_sec, active):
        part_prop = si.class_roles.particle_properties
        # Bookkeeping also runs at birth, including releases after time zero.
        # Only particles that have elapsed a model step should grow.
        active = active[np.abs(part_prop["age"].data[active]) > 0.0]
        if active.size == 0:
            return
        temperature = part_prop[self.params["temperature_field"]].data
        active_temperature = temperature[active]
        invalid = np.isfinite(active_temperature) & (active_temperature <= 0.0)
        if np.any(invalid):
            si.msg_logger.msg(
                "EGCGrowth requires positive finite Celsius temperatures; NaN temperatures produce no growth",
                caller=self,
                fatal_error=True,
            )
            return

        self._advance_length(
            self.data,
            temperature,
            abs(float(si.settings.time_step)) / 86400.0,
            self.params["l_settle"],
            self.params["l_hatch"],
            self.params["beta"],
            active,
        )
        self._update_stage(active)

    def _update_stage(self, active):
        stage = np.searchsorted(self.info["stage_thresholds"], self.data[active], side="right") - 1
        self.stage_property.set_values(np.maximum(stage, 0).astype(np.int32), active)

    @staticmethod
    @njitOTparallel
    def _advance_length(length, temperature, dt_day, l_settle, l_hatch, beta, active):
        for nn in prange(active.size):
            n = active[nn]
            temp = temperature[n]
            if not np.isfinite(temp):
                continue
            log_temp = np.log(temp / 15.0)
            denominator = np.exp(beta - 1.34 * log_temp - 0.28 * log_temp * log_temp)
            length[n] += ((l_settle - l_hatch) / denominator) * dt_day
