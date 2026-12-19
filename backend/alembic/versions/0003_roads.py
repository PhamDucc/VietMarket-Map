"""OSM ways clipped to Hanoi. Source way IDs survive repeated tile downloads."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""CREATE TABLE road_segments (
        osm_id bigint PRIMARY KEY, name text, highway text NOT NULL,
        access text, foot text, oneway text, service text,
        geom geometry(MultiLineString,4326) NOT NULL, observed_at date NOT NULL DEFAULT CURRENT_DATE,
        source_id text NOT NULL REFERENCES sources(source_id))""")
    op.execute("CREATE INDEX roads_geom_gist ON road_segments USING gist(geom)")
    op.execute("CREATE INDEX roads_name_gin ON road_segments USING gin(lower(name) gin_trgm_ops)")


def downgrade() -> None:
    op.execute("DROP TABLE road_segments")
