"""Record matching method and protect reviewed business-to-POI links."""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE address_candidates ADD COLUMN method text NOT NULL DEFAULT 'unknown'")
    op.execute("ALTER TABLE company_locations ADD COLUMN link_evidence text")
    op.execute("""CREATE FUNCTION invalidate_link() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
      IF NEW.poi_id IS NULL OR NEW.review <> 'verified' OR
        (OLD.poi_id IS NOT NULL AND OLD.geom IS DISTINCT FROM NEW.geom) THEN
        NEW.poi_id:=NULL;
        NEW.link_evidence:=NULL;
      END IF;
      RETURN NEW;
    END;$$""")
    op.execute(
        "CREATE TRIGGER reset_link BEFORE UPDATE ON company_locations FOR EACH ROW EXECUTE FUNCTION invalidate_link()"
    )
    op.execute("""CREATE FUNCTION moved_poi() RETURNS trigger LANGUAGE plpgsql AS $$
      BEGIN
        UPDATE company_locations SET poi_id=NULL WHERE poi_id=OLD.id;
        RETURN NEW;
      END;$$""")
    op.execute("""CREATE TRIGGER clear_moved_link AFTER UPDATE ON pois FOR EACH ROW
        WHEN (ROW(OLD.geom,OLD.name,OLD.category) IS DISTINCT FROM ROW(NEW.geom,NEW.name,NEW.category))
        EXECUTE FUNCTION moved_poi()""")
    op.execute("CREATE INDEX location_poi_idx ON company_locations(poi_id) WHERE poi_id IS NOT NULL")


def downgrade() -> None:
    op.execute("DROP TRIGGER clear_moved_link ON pois")
    op.execute("DROP FUNCTION moved_poi()")
    op.execute("DROP TRIGGER reset_link ON company_locations")
    op.execute("DROP FUNCTION invalidate_link()")
    op.execute("DROP INDEX location_poi_idx")
    op.execute("ALTER TABLE company_locations DROP COLUMN link_evidence")
    op.execute("ALTER TABLE address_candidates DROP COLUMN method")
