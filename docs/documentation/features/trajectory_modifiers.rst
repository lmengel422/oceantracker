Biological trajectory modifiers
-------------------------------

Diel vertical migration
~~~~~~~~~~~~~~~~~~~~~~~

``DielVerticalMigration`` moves eligible particles to a configured depth below
the instantaneous surface. Depths are negative meters in OceanTracker's
vertical coordinate system, and targets deeper than the local water column are
clamped to the seabed. Sunrise and sunset are ``HH:MM`` UTC times. By default,
migration requires the configured stage property to reach ``minimum_stage``;
set ``use_growth_stage=False`` to gate migration by ``minimum_age`` instead.
Age and stage are updated before the gate is evaluated at the current model
time. Migration changes depth instantaneously rather than imposing a swimming
speed.

.. code-block:: python

   ot.add_class(
       "trajectory_modifiers",
       class_name="DielVerticalMigration",
       daytime_depth=-15.0,
       nighttime_depth=-3.0,
       sunrise="03:00",
       sunset="23:00",
   )

The default ``minimum_stage=0`` permits the default zoea stage to migrate.
Set a higher minimum only with corresponding growth thresholds; a stage gate
that the configured growth stages cannot reach is rejected during setup.
For egg/larval configurations, set the desired larval stage explicitly.

Recruitment
~~~~~~~~~~~

``Recruitment`` marks particles recruited when they meet an age or length
criterion inside one of the configured non-overlapping polygons. A positive
``duration_min`` requires continuous residence in the polygon. The output
properties ``recruited``, ``recruitment_zone_id``, and ``time_recruited`` record
the result; zone IDs are zero-based polygon indices. ``stop_moving=True``
changes recruited particles to the stationary status.
The age or length gate uses this step's updated properties, so a threshold
reached exactly at a model time is applied at that time without a one-step
delay. Residence includes time spent in the polygon before eligibility.

.. code-block:: python

   ot.add_class(
       "trajectory_modifiers",
       class_name="Recruitment",
       criterion="length",
       limit_length=0.93,
       duration_min=0.0,
       polygon_list=[{"points": recruitment_polygon}],
       stop_moving=True,
   )
