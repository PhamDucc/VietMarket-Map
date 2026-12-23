"""Keep guide points and review leads out of the address evidence relations."""

from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE company_guides(
        site_id text NOT NULL REFERENCES company_locations(site_id) ON DELETE CASCADE,
        tier text NOT NULL CHECK (tier IN ('F','G','Q')),
        method text NOT NULL, label text NOT NULL, ward_code text NOT NULL REFERENCES admin_units(geo_code),
        geom geometry(Point,4326) NOT NULL, route geometry(Geometry,4326) NOT NULL,
        recovered boolean NOT NULL, length_m float8 NOT NULL CHECK (length_m BETWEEN 5 AND 6000),
        span_m float8, footprints integer NOT NULL CHECK (footprints>=0), osm_ids text[] NOT NULL,
        way_ids text[] NOT NULL, attribution text NOT NULL,
        PRIMARY KEY(site_id,tier),
        CHECK (ST_IsValid(route) AND NOT ST_IsEmpty(route) AND NOT ST_IsEmpty(geom)
            AND GeometryType(route) IN ('LINESTRING','MULTILINESTRING')),
        CHECK (cardinality(osm_ids)>0 AND cardinality(way_ids)>0),
        CHECK ((tier='F' AND method='lane_representative' AND NOT recovered AND length_m<=100
                 AND GeometryType(route)='LINESTRING' AND ST_IsSimple(route) AND NOT ST_IsClosed(route))
            OR (tier='G' AND method='lane_entrance')
            OR (tier='Q' AND method IN ('partial_building','alley_number','alley_interpolation','alley_mouth_estimate')))
    )""")
    op.execute("CREATE INDEX company_guides_geom_gix ON company_guides USING gist(geom)")
    op.execute("""CREATE FUNCTION forget_company_guides() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          DELETE FROM company_guides WHERE site_id=NEW.site_id;
          RETURN NEW;
        END; $$""")
    op.execute("""CREATE TRIGGER discard_company_guides AFTER UPDATE ON company_locations
        FOR EACH ROW WHEN (ROW(OLD.address_norm,OLD.name,OLD.registration_code,OLD.review)
        IS DISTINCT FROM ROW(NEW.address_norm,NEW.name,NEW.registration_code,NEW.review))
        EXECUTE FUNCTION forget_company_guides()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER discard_company_guides ON company_locations")
    op.execute("DROP FUNCTION forget_company_guides()")
    op.execute("DROP TABLE company_guides")
