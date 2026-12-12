"""Schema ban đầu (tuần 1-2): nguồn, địa bàn, điểm quan tâm, chỉ tiêu, view tổng hợp.

Revision ID: 0001
Revises:
Create Date: 2026-12-12
"""
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE = [
    "CREATE EXTENSION IF NOT EXISTS postgis",
    "CREATE EXTENSION IF NOT EXISTS unaccent",
    "CREATE EXTENSION IF NOT EXISTS pg_trgm",
    """
    CREATE TABLE sources (
      source_id   text PRIMARY KEY,
      name        text NOT NULL,
      url         text,
      license     text,
      geo_level   text,
      note        text,
      updated_at  date
    )""",
    """
    CREATE TABLE admin_units (
      geo_code           text PRIMARY KEY,
      name               text NOT NULL,
      level              text NOT NULL DEFAULT 'xa_phuong',
      parent_code        text,
      valid_from         date,
      geography_version  text,
      source_id          text REFERENCES sources(source_id),
      geom               geometry(MultiPolygon, 4326) NOT NULL
    )""",
    "CREATE INDEX admin_units_geom_gix ON admin_units USING gist (geom)",
    "CREATE INDEX admin_units_name_trgm ON admin_units USING gin (lower(name) gin_trgm_ops)",
    """
    CREATE TABLE pois (
      id          bigserial PRIMARY KEY,
      osm_id      text UNIQUE,
      name        text,
      category    text NOT NULL,          -- cafe | education | office | transit
      geom        geometry(Point, 4326) NOT NULL,
      source_id   text REFERENCES sources(source_id),
      verified    boolean NOT NULL DEFAULT false,
      observed_at date
    )""",
    "CREATE INDEX pois_geom_gix ON pois USING gist (geom)",
    "CREATE INDEX pois_cat_ix ON pois (category)",
    """
    CREATE TABLE indicator_values (
      indicator_id        text NOT NULL,
      geo_code            text NOT NULL REFERENCES admin_units(geo_code) ON DELETE CASCADE,
      geography_version   text,
      period              text NOT NULL,
      value               numeric,
      unit                text,
      source_id           text NOT NULL REFERENCES sources(source_id),
      observation_status  text NOT NULL DEFAULT 'observed', -- observed | modeled | survey | demo
      quality_flag        text,
      PRIMARY KEY (indicator_id, geo_code, period, source_id)
    )""",
    # Thống kê điểm theo địa bàn (làm mới sau mỗi lần nạp POI)
    """
    CREATE MATERIALIZED VIEW area_stats AS
    SELECT a.geo_code,
           count(p.id) FILTER (WHERE p.category = 'cafe')      AS n_cafe,
           count(p.id) FILTER (WHERE p.category = 'education') AS n_education,
           count(p.id) FILTER (WHERE p.category = 'office')    AS n_office,
           count(p.id) FILTER (WHERE p.category = 'transit')   AS n_transit,
           count(p.id)                                          AS n_poi,
           count(p.id) FILTER (WHERE p.verified)                AS n_verified
    FROM admin_units a
    LEFT JOIN pois p ON ST_Contains(a.geom, p.geom)
    GROUP BY a.geo_code""",
    "CREATE UNIQUE INDEX area_stats_pk ON area_stats (geo_code)",
    """
    CREATE VIEW area_overview AS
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
      ORDER BY period DESC LIMIT 1) dem ON true""",
]

DOWNGRADE = [
    "DROP VIEW IF EXISTS area_overview",
    "DROP MATERIALIZED VIEW IF EXISTS area_stats",
    "DROP TABLE IF EXISTS indicator_values",
    "DROP TABLE IF EXISTS pois",
    "DROP TABLE IF EXISTS admin_units",
    "DROP TABLE IF EXISTS sources",
]


def upgrade() -> None:
    for stmt in UPGRADE:
        op.execute(stmt)


def downgrade() -> None:
    for stmt in DOWNGRADE:
        op.execute(stmt)
