"""Directory identities, operating locations and independently reviewed coordinates."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE companies (
        tax_code text PRIMARY KEY, name text NOT NULL, industry text, status text)""")
    op.execute("""CREATE TABLE company_locations (
        site_id text PRIMARY KEY, tax_code text REFERENCES companies(tax_code), name text NOT NULL, kind text, registration_code text,
        address text NOT NULL, address_norm text NOT NULL, industry text, status text, source text NOT NULL,
        review text NOT NULL DEFAULT 'pending' CHECK(review IN ('pending','verified','unmatched','rejected')),
        ward_code text REFERENCES admin_units(geo_code), geom geometry(Point,4326), evidence text, attribution text,
        poi_id bigint REFERENCES pois(id) ON DELETE SET NULL, imported_at date DEFAULT CURRENT_DATE NOT NULL,
        CHECK ((review='verified')=(geom IS NOT NULL)),
        CHECK (review <> 'verified' OR (ward_code IS NOT NULL AND evidence IS NOT NULL)))""")
    op.execute("CREATE INDEX company_geom_gix ON company_locations USING gist(geom)")
    op.execute("CREATE INDEX company_tax_idx ON company_locations(tax_code)")
    op.execute("CREATE INDEX company_ward_idx ON company_locations(ward_code)")
    op.execute("""CREATE TABLE location_reviews (
        review_id bigserial PRIMARY KEY, site_id text NOT NULL REFERENCES company_locations(site_id),
        reviewed_at timestamptz NOT NULL DEFAULT now(), address text NOT NULL, geom geometry(Point,4326),
        review text NOT NULL, evidence text NOT NULL)""")

    op.execute("""CREATE FUNCTION review_site_change() RETURNS trigger LANGUAGE plpgsql AS $review$
    BEGIN
      IF ROW(OLD.name,OLD.address_norm,OLD.registration_code) IS DISTINCT FROM ROW(NEW.name,NEW.address_norm,NEW.registration_code) THEN
        NEW.geom:=NULL; NEW.evidence:=NULL; NEW.attribution:=NULL; NEW.ward_code:=NULL; NEW.poi_id:=NULL; NEW.review:='pending';
      ELSIF NEW.review='verified' AND ROW(OLD.geom,OLD.evidence,OLD.review) IS DISTINCT FROM ROW(NEW.geom,NEW.evidence,NEW.review) THEN
        INSERT INTO location_reviews(site_id,address,geom,review,evidence) VALUES(NEW.site_id,NEW.address,NEW.geom,NEW.review,NEW.evidence);
      END IF;
      RETURN NEW;
    END; $review$""")
    op.execute(
        "CREATE TRIGGER location_changes BEFORE UPDATE ON company_locations FOR EACH ROW EXECUTE FUNCTION review_site_change()"
    )


def downgrade() -> None:
    for table in ("location_reviews", "company_locations", "companies"):
        op.execute("DROP TABLE " + table)
    op.execute("DROP FUNCTION review_site_change()")
