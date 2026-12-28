Biological particle properties
------------------------------

EGC growth
~~~~~~~~~~

``EGCGrowth`` adds a particle length property (``length`` by default) and an
integer life-stage property (``stage`` by default). Length starts at
``l_hatch`` and is updated from the reader's temperature field using the EGC
temperature-dependent growth equation. Temperatures must be positive Celsius
values; missing (NaN) temperatures leave length unchanged.

.. code-block:: python

   ot.add_class(
       "particle_properties",
       class_name="EGCGrowth",
       l_settle=1.27,
       l_hatch=0.62,
       beta=3.689,
       temperature_field="temp",
       stage_thresholds=[0.62],
       stage_tags=["zoea"],
   )

``stage_thresholds`` are sorted ascending and map to zero-based stages: a
particle's stage is the index of the highest threshold it has reached, with a
minimum stage of zero. ``stage_tags`` are labels retained with the growth
configuration; the output stage property is numeric.

Length starts at ``l_hatch`` even when the first stage threshold differs.
Birth bookkeeping does not advance growth, including particles released later
in a run. Each subsequent model step advances growth once. DVM and recruitment
then use the updated age, length and stage. Growth samples temperature at the
advected position before instantaneous migration; the output temperature is
refreshed at the final position, so these can differ on migration steps.

The configured temperature field must be included in the reader's
``load_fields``. For readers that map file variables to OceanTracker names,
the file name can be given as ``temperature_field`` (for example, ``temp`` is
resolved to ``water_temperature`` when that mapped field is loaded).

Lethal temperature
~~~~~~~~~~~~~~~~~~

``LethalTemperature`` compares the configured temperature field against
separate egg and larval cold/hot limits. ``minimum_larval_stage=0`` applies the
larval limits to the default zoea stage and all later stages. If stage zero
represents eggs in your configuration, set ``minimum_larval_stage=1`` so it
uses egg limits instead. It marks out-of-range particles dead
and records ``lethal_temperature_cause`` as 1 for cold mortality or 2 for hot
mortality (0 means no recorded thermal death). NaN temperatures do not cause
mortality. Set ``use_growth_stage=False`` to always use egg limits.

Thermal mortality is evaluated after migration, using the final position's
temperature and the current stage. With tracks enabled, each death is written
once, including its cause code. A death between scheduled track outputs forces
an extra output timestep so its state is saved before particle-buffer removal.

.. code-block:: python

   ot.add_class(
       "particle_properties",
       class_name="LethalTemperature",
       temperature_field="temp",
       cold_lethal_temperature_egg=-100.0,
       hot_lethal_temperature_egg=100.0,
       cold_lethal_temperature_larva=-100.0,
       hot_lethal_temperature_larva=100.0,
   )

The default thresholds are intentionally broad. Configure limits appropriate
to the species and temperature units in the reader.
