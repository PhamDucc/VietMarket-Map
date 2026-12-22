"""Keep offline display evidence separate from verified company locations."""

from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE company_map_evidence(
        site_id text PRIMARY KEY REFERENCES company_locations(site_id) ON DELETE CASCADE,
        tier text NOT NULL CHECK (tier IN ('A','B','C','I','N','R','Z')),
        method text NOT NULL, label text NOT NULL, reason text NOT NULL,
        attribution text NOT NULL, osm_ids text[] NOT NULL CHECK (cardinality(osm_ids)>0),
        ward_code text REFERENCES admin_units(geo_code), geom geometry(Geometry,4326) NOT NULL,
        distance_m float8, span_m float8, historic_id bigint, street_id bigint,
        CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom)),
        CHECK ((tier='R' AND GeometryType(geom) IN ('LINESTRING','MULTILINESTRING')) OR
            (tier<>'R' AND GeometryType(geom)='POINT' AND ward_code IS NOT NULL))
    )""")
    op.execute("CREATE INDEX map_evidence_geom_gix ON company_map_evidence USING gist(geom)")
    op.execute("""CREATE INDEX map_verified_identity_idx
                  ON company_locations(registration_code) WHERE review='verified'""")
    op.execute("""CREATE FUNCTION forget_map_evidence() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          DELETE FROM company_map_evidence WHERE site_id=NEW.site_id;
          RETURN NEW;
        END; $$""")
    op.execute("""CREATE TRIGGER discard_map_evidence AFTER UPDATE ON company_locations
        FOR EACH ROW WHEN (ROW(OLD.address_norm,OLD.name,OLD.registration_code) IS DISTINCT FROM
        ROW(NEW.address_norm,NEW.name,NEW.registration_code))
        EXECUTE FUNCTION forget_map_evidence()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER discard_map_evidence ON company_locations")
    op.execute("DROP FUNCTION forget_map_evidence()")
    op.execute("DROP INDEX map_verified_identity_idx")
    op.execute("DROP TABLE company_map_evidence")
