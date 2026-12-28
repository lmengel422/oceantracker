from oceantracker.shared_info import shared_info as si


def ensure_reader_field_particle_property(field_name, caller):
    fgm = si.core_class_roles.field_group_manager
    reader = fgm.reader
    if field_name in reader.fields:
        reader_field_name = field_name
    else:
        reader_field_name = next(
            (
                internal_name
                for internal_name, field_info in reader.info["field_info"].items()
                if field_name in field_info["file_vars_info"]
                and internal_name in reader.fields
            ),
            None,
        )

    if reader_field_name is None:
        si.msg_logger.msg(
            f'Required reader field "{field_name}" is not loaded',
            caller=caller,
            hint=f'Add the reader field to reader["load_fields"] (mapped field names are accepted).',
            error=True,
        )

    if reader_field_name not in si.class_roles.particle_properties:
        si.add_class(
            "particle_properties",
            class_name="FieldParticleProperty",
            name=reader_field_name,
            time_varying=True,
            dtype="float64",
        )
    return reader_field_name
