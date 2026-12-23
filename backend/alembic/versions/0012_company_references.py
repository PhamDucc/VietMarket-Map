"""Optional reference markers and non-spatial commune samples."""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE company_references(
        site_id text PRIMARY KEY REFERENCES company_locations(site_id) ON DELETE CASCADE,
        evidence_id text REFERENCES company_map_evidence(site_id) ON DELETE CASCADE,
        tier text NOT NULL CHECK (tier IN ('T','Z','N','L','D')),
        ward_code text NOT NULL REFERENCES admin_units(geo_code),
        geom geometry(Point,4326), clause int,
        place_name text, place_id text,
        CHECK ((tier='D')=(geom IS NULL)),
        CHECK (geom IS NULL OR (ST_IsValid(geom) AND NOT ST_IsEmpty(geom))),
        CHECK ((tier IN ('T','Z','N'))=(evidence_id IS NOT NULL)),
        CHECK (evidence_id IS NULL OR evidence_id=site_id),
        CHECK ((tier IN ('D','L'))=(clause IS NOT NULL)),
        CHECK (clause IS NULL OR clause BETWEEN 1 AND 126),
        CHECK ((tier='L')=(place_id IS NOT NULL) AND (tier='L')=(place_name IS NOT NULL)),
        CHECK (place_id IS NULL OR place_id ~ '^(node|way)/[1-9][0-9]*$')
    )""")
    op.execute("CREATE INDEX company_reference_geom_gix ON company_references USING gist(geom)")
    op.execute("CREATE INDEX company_reference_evidence_idx ON company_references(evidence_id)")
    op.execute("""CREATE FUNCTION forget_company_references() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          DELETE FROM company_references WHERE site_id=NEW.site_id;
          RETURN NEW;
        END; $$""")
    op.execute("""CREATE TRIGGER discard_company_references AFTER UPDATE ON company_locations
        FOR EACH ROW WHEN (ROW(OLD.address_norm,OLD.name,OLD.registration_code,OLD.review)
        IS DISTINCT FROM ROW(NEW.address_norm,NEW.name,NEW.registration_code,NEW.review))
        EXECUTE FUNCTION forget_company_references()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER discard_company_references ON company_locations")
    op.execute("DROP FUNCTION forget_company_references()")
    op.execute("DROP TABLE company_references")
