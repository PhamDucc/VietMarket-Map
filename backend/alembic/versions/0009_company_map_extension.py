"""Add separate offline extension table for tier E estimated company points."""

from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE company_map_extension(
        site_id text PRIMARY KEY REFERENCES company_locations(site_id) ON DELETE CASCADE,
        tier text NOT NULL CHECK (tier = 'E'),
        method text NOT NULL CHECK (method IN ('building_alias','address_range','extended_interpolation')),
        label text NOT NULL CHECK (btrim(label) <> ''),
        reason text NOT NULL CHECK (btrim(reason) <> ''),
        attribution text NOT NULL CHECK (btrim(attribution) <> ''),
        osm_ids text[] NOT NULL CHECK (cardinality(osm_ids) > 0),
        ward_code text NOT NULL REFERENCES admin_units(geo_code),
        geom geometry(Point,4326) NOT NULL,
        distance_m float8 NOT NULL CHECK (distance_m >= 0 AND distance_m <= 60),
        span_m float8,
        historic_id bigint CHECK (historic_id IS NULL OR historic_id > 0),
        street_id bigint NOT NULL CHECK (street_id > 0),
        CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom) AND GeometryType(geom) = 'POINT'),
        CHECK (
            (method IN ('building_alias','address_range') AND cardinality(osm_ids) = 1 AND span_m IS NULL)
            OR (method = 'extended_interpolation' AND cardinality(osm_ids) = 2
                AND osm_ids[1] <> osm_ids[2] AND span_m IS NOT NULL AND span_m >= 3 AND span_m <= 260)
        )
    )""")
    op.execute("CREATE INDEX map_extension_geom_gix ON company_map_extension USING gist(geom)")
    op.execute("""CREATE FUNCTION forget_map_extension() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          DELETE FROM company_map_extension WHERE site_id=NEW.site_id;
          RETURN NEW;
        END; $$""")
    op.execute("""CREATE TRIGGER discard_map_extension AFTER UPDATE ON company_locations
        FOR EACH ROW WHEN (ROW(OLD.address_norm,OLD.name,OLD.registration_code) IS DISTINCT FROM
        ROW(NEW.address_norm,NEW.name,NEW.registration_code))
        EXECUTE FUNCTION forget_map_extension()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER discard_map_extension ON company_locations")
    op.execute("DROP FUNCTION forget_map_extension()")
    op.execute("DROP TABLE company_map_extension")
