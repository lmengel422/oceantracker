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

.. code-block:: python

   ot.add_class(
       "trajectory_modifiers",
       class_name="DielVerticalMigration",
       daytime_depth=-15.0,
       nighttime_depth=-3.0,
       sunrise="03:00",
       sunset="23:00",
   )

With the default stage gate, particles migrate only at stages greater than or
equal to 1. A single growth threshold such as ``[0.62]`` produces only stage 0,
so use an age gate or configure a later threshold if those particles should
migrate.

Recruitment
~~~~~~~~~~~

``Recruitment`` marks particles recruited when they meet an age or length
criterion inside one of the configured non-overlapping polygons. A positive
``duration_min`` requires continuous residence in the polygon. The output
properties ``recruited``, ``recruitment_zone_id``, and ``time_recruited`` record
the result; zone IDs are zero-based polygon indices. ``stop_moving=True``
changes recruited particles to the stationary status.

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
