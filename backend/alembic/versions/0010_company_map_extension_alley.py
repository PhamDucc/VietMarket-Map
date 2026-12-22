"""Extend tier E company map evidence constraints for Hanoi alley methods."""

from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None

UPGRADE = [
    """ALTER TABLE company_map_extension
        DROP CONSTRAINT company_map_extension_method_check,
        DROP CONSTRAINT company_map_extension_check,
        ADD CONSTRAINT company_map_extension_method_allowed CHECK (
            method IN (
                'building_alias',
                'address_range',
                'extended_interpolation',
                'alley_number',
                'alley_interpolation',
                'alley_mouth_estimate'
            )
        ),
        ADD CONSTRAINT company_map_extension_alley_sources CHECK (
            method NOT IN ('alley_number', 'alley_interpolation', 'alley_mouth_estimate')
            OR (
                array_ndims(osm_ids) = 1 AND array_lower(osm_ids, 1) = 1
                AND osm_ids[1] IS NOT NULL AND osm_ids[1] ~ '^(way|node)/[1-9][0-9]*$'
                AND (
                    cardinality(osm_ids) = 1
                    OR (osm_ids[2] IS NOT NULL AND osm_ids[2] ~ '^(way|node)/[1-9][0-9]*$')
                )
            )
        ),
        ADD CONSTRAINT company_map_extension_method_evidence CHECK (
            (method IN ('building_alias', 'address_range') AND cardinality(osm_ids) = 1 AND span_m IS NULL)
            OR (
                method = 'extended_interpolation'
                AND cardinality(osm_ids) = 2
                AND osm_ids[1] <> osm_ids[2]
                AND span_m IS NOT NULL
                AND span_m >= 3
                AND span_m <= 260
            )
            OR (
                method = 'alley_number'
                AND historic_id IS NOT NULL
                AND historic_id > 0
                AND distance_m <= 25
                AND cardinality(osm_ids) = 1
                AND span_m IS NULL
            )
            OR (
                method = 'alley_interpolation'
                AND historic_id IS NOT NULL
                AND historic_id > 0
                AND distance_m <= 25
                AND cardinality(osm_ids) = 2
                AND osm_ids[1] <> osm_ids[2]
                AND span_m IS NOT NULL
                AND span_m >= 3
                AND span_m <= 150
            )
            OR (
                method = 'alley_mouth_estimate'
                AND historic_id IS NOT NULL
                AND historic_id > 0
                AND distance_m <= 25
                AND cardinality(osm_ids) = 2
                AND osm_ids[1] <> osm_ids[2]
                AND (osm_ids[1] LIKE 'way/%' OR osm_ids[2] LIKE 'way/%')
                AND span_m IS NOT NULL
                AND span_m >= 3
                AND span_m <= 100
            )
        )""",
]

DOWNGRADE = [
    """DELETE FROM company_map_extension
        WHERE method IN ('alley_number', 'alley_interpolation', 'alley_mouth_estimate')""",
    """ALTER TABLE company_map_extension
        DROP CONSTRAINT company_map_extension_method_allowed,
        DROP CONSTRAINT company_map_extension_alley_sources,
        DROP CONSTRAINT company_map_extension_method_evidence,
        ADD CONSTRAINT company_map_extension_method_check CHECK (
            method IN ('building_alias', 'address_range', 'extended_interpolation')
        ),
        ADD CONSTRAINT company_map_extension_check CHECK (
            (method IN ('building_alias', 'address_range') AND cardinality(osm_ids) = 1 AND span_m IS NULL)
            OR (
                method = 'extended_interpolation'
                AND cardinality(osm_ids) = 2
                AND osm_ids[1] <> osm_ids[2]
                AND span_m IS NOT NULL
                AND span_m >= 3
                AND span_m <= 260
            )
        )""",
]


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
