"""Keep published population ahead of the reference plan and raster estimates."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None
PREVIOUS = """
    CREATE OR REPLACE VIEW area_overview AS
    SELECT a.geo_code, a.name, a.level, a.geography_version,
           (ST_Area(a.geom::geography) / 1e6)::float8       AS area_km2,
           ST_X(ST_PointOnSurface(a.geom))::float8          AS lng,
           ST_Y(ST_PointOnSurface(a.geom))::float8          AS lat,
           COALESCE(s.n_cafe, 0)::int       AS n_cafe,
           COALESCE(s.n_education, 0)::int  AS n_education,
           COALESCE(s.n_office, 0)::int     AS n_office,
           COALESCE(s.n_transit, 0)::int    AS n_transit,
           COALESCE(s.n_poi, 0)::int        AS n_poi,
           COALESCE(s.n_verified, 0)::int   AS n_verified,
           pop.value::float8                AS population,
           pop.observation_status           AS pop_status,
           pop.period                       AS pop_period,
           pop.source_id                    AS pop_source,
           dem.value::float8                AS demand_index
    FROM admin_units a
    LEFT JOIN area_stats s USING (geo_code)
    LEFT JOIN LATERAL (
      SELECT value, observation_status, period, source_id FROM indicator_values
      WHERE geo_code = a.geo_code AND indicator_id = 'population'
      -- ưu tiên số công bố (observed) hơn số ước tính (modeled), rồi mới đến kỳ mới nhất
      ORDER BY (observation_status = 'observed') DESC, period DESC LIMIT 1) pop ON true
    LEFT JOIN LATERAL (
      SELECT value FROM indicator_values
      WHERE geo_code = a.geo_code AND indicator_id = 'demand_index'
      ORDER BY period DESC LIMIT 1) dem ON true"""


def upgrade() -> None:
    op.execute(
        PREVIOUS.replace(
            "(observation_status = 'observed') DESC, period DESC",
            "CASE observation_status WHEN 'observed' THEN 1 WHEN 'reference' THEN 2 WHEN 'modeled' THEN 3 ELSE 4 END, period DESC, source_id",
        )
    )


def downgrade() -> None:
    op.execute(PREVIOUS)
