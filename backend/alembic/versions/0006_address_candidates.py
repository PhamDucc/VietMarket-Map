"""Store unverified geocoding evidence separately from approved operating locations."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE address_candidates(
       id bigserial PRIMARY KEY, site_id text REFERENCES company_locations(site_id) ON DELETE CASCADE NOT NULL,
       provider text NOT NULL CHECK(provider IN ('osm','wemap')),external_id text NOT NULL,
       label text NOT NULL,attribution text NOT NULL,
       ward_code text NOT NULL REFERENCES admin_units(geo_code),
       geom geometry(Point,4326) NOT NULL, imported_at date NOT NULL DEFAULT CURRENT_DATE,
       UNIQUE(site_id,provider,external_id))""")
    op.execute("CREATE INDEX candidate_geom_gix ON address_candidates USING gist(geom)")
    op.execute("""CREATE FUNCTION forget_stale_candidates() RETURNS trigger LANGUAGE plpgsql AS $clear$
       BEGIN
         DELETE FROM address_candidates WHERE site_id=NEW.site_id;
         RETURN NEW;
       END; $clear$""")
    op.execute("""CREATE TRIGGER discard_candidates AFTER UPDATE ON company_locations
        FOR EACH ROW WHEN (ROW(OLD.address_norm,OLD.name,OLD.registration_code) IS DISTINCT FROM
        ROW(NEW.address_norm,NEW.name,NEW.registration_code))
        EXECUTE FUNCTION forget_stale_candidates()""")


def downgrade() -> None:
    op.execute("DROP TRIGGER discard_candidates ON company_locations")
    op.execute("DROP FUNCTION forget_stale_candidates()")
    op.execute("DROP TABLE address_candidates")
