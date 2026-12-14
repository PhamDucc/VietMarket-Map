"""Lưới, dữ liệu thứ cấp và metadata không gian (phần Tú).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-15
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

UPGRADE = [
    """CREATE TABLE geo_entities (
        geo_code text PRIMARY KEY,
        entity_type text NOT NULL CHECK (entity_type IN ('admin', 'grid')),
        UNIQUE (geo_code, entity_type)
    )""",
    "INSERT INTO geo_entities SELECT geo_code, 'admin' FROM admin_units",
    "ALTER TABLE admin_units ADD COLUMN entity_type text NOT NULL DEFAULT 'admin' CHECK (entity_type='admin')",
    """ALTER TABLE admin_units ADD CONSTRAINT admin_entity_fk
       FOREIGN KEY (geo_code, entity_type) REFERENCES geo_entities(geo_code, entity_type)""",
    "ALTER TABLE indicator_values DROP CONSTRAINT indicator_values_geo_code_fkey",
    """ALTER TABLE indicator_values ADD CONSTRAINT indicator_values_geo_code_fkey
       FOREIGN KEY (geo_code) REFERENCES geo_entities(geo_code) ON DELETE CASCADE""",
    "ALTER TABLE sources ADD COLUMN accessed_at timestamptz",
    """CREATE TABLE grid_cell (
        cell_id text PRIMARY KEY CHECK (cell_id LIKE 'GRID:%'),
        entity_type text NOT NULL DEFAULT 'grid' CHECK (entity_type='grid'),
        geo_code text NOT NULL REFERENCES admin_units(geo_code) ON DELETE CASCADE,
        grid_version text NOT NULL,
        row_index integer NOT NULL,
        col_index integer NOT NULL,
        crs integer NOT NULL DEFAULT 32648 CHECK (crs=32648),
        cell_size_m double precision NOT NULL DEFAULT 250 CHECK (cell_size_m=250),
        geom geometry(MultiPolygon,4326) NOT NULL,
        representative_point geometry(Point,4326) NOT NULL,
        CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom)),
        CHECK (ST_Covers(geom, representative_point)),
        UNIQUE (geo_code, grid_version, row_index, col_index),
        UNIQUE (cell_id, grid_version),
        FOREIGN KEY (cell_id, entity_type) REFERENCES geo_entities(geo_code, entity_type)
    )""",
    # Đăng ký tự động để seed, loader và SQL cũ vẫn ghi được sau migration.
    """CREATE FUNCTION register_geo_entity() RETURNS trigger LANGUAGE plpgsql AS $$
    DECLARE code text; kind text;
    BEGIN
        IF TG_TABLE_NAME='admin_units' THEN code:=NEW.geo_code; kind:='admin';
        ELSE
            code:=NEW.cell_id; kind:='grid';
            IF NOT EXISTS (SELECT 1 FROM admin_units
                           WHERE geo_code=NEW.geo_code AND level='xa_phuong') THEN
                RAISE EXCEPTION 'O luoi phai thuoc xa/phuong ton tai' USING ERRCODE='23514';
            END IF;
        END IF;
        IF TG_OP='UPDATE' THEN
            IF (TG_TABLE_NAME='admin_units' AND OLD.geo_code<>NEW.geo_code) THEN
                RAISE EXCEPTION 'Ma dia ban bat bien; tao ma moi va chuyen tham chieu' USING ERRCODE='23514';
            ELSIF TG_TABLE_NAME='grid_cell' THEN
                IF OLD.cell_id<>NEW.cell_id THEN
                    RAISE EXCEPTION 'Ma o bat bien' USING ERRCODE='23514';
                END IF;
            END IF;
        END IF;
        INSERT INTO geo_entities(geo_code,entity_type) VALUES(code,kind) ON CONFLICT DO NOTHING;
        RETURN NEW;
    END $$""",
    """CREATE FUNCTION cleanup_geo_entity() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_TABLE_NAME='admin_units' THEN DELETE FROM geo_entities WHERE geo_code=OLD.geo_code;
        ELSE DELETE FROM geo_entities WHERE geo_code=OLD.cell_id; END IF;
        RETURN OLD;
    END $$""",
    *[
        f"CREATE TRIGGER {table}_register BEFORE INSERT OR UPDATE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION register_geo_entity()"
        for table in ("admin_units", "grid_cell")
    ],
    *[
        f"CREATE TRIGGER {table}_cleanup AFTER DELETE ON {table} "
        "FOR EACH ROW EXECUTE FUNCTION cleanup_geo_entity()"
        for table in ("admin_units", "grid_cell")
    ],
    """CREATE TABLE roads (
        osm_id text PRIMARY KEY,
        name text,
        highway text NOT NULL,
        geom geometry(MultiLineString,4326) NOT NULL,
        source_id text NOT NULL REFERENCES sources(source_id),
        observed_at date,
        CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom))
    )""",
    """CREATE TABLE data_coverage (
        coverage_id bigserial PRIMARY KEY,
        source_id text NOT NULL REFERENCES sources(source_id),
        layer text NOT NULL,
        period text NOT NULL,
        batch_id text NOT NULL,
        status text NOT NULL CHECK (status IN ('complete','partial','failed')),
        geom geometry(MultiPolygon,4326) NOT NULL,
        accessed_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
        metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
        CHECK (NOT ST_IsEmpty(geom) AND ST_IsValid(geom)),
        UNIQUE (source_id,layer,period,batch_id)
    )""",
    """CREATE TABLE grid_metrics (
        cell_id text NOT NULL,
        grid_version text NOT NULL,
        period text NOT NULL,
        method_version text NOT NULL,
        population_cell double precision CHECK (population_cell>=0),
        population_coverage double precision CHECK (population_coverage BETWEEN 0 AND 1),
        education_400m integer CHECK (education_400m>=0),
        office_400m integer CHECK (office_400m>=0),
        transit_400m integer CHECK (transit_400m>=0),
        nearest_road_m double precision CHECK (nearest_road_m>=0),
        nearest_transit_m double precision CHECK (nearest_transit_m>=0),
        competitors_400m integer CHECK (competitors_400m>=0),
        verified_competitors integer CHECK (verified_competitors>=0),
        sample_size integer NOT NULL DEFAULT 0 CHECK (sample_size=0),
        survey_status text NOT NULL DEFAULT 'not_collected' CHECK (survey_status='not_collected'),
        source_id text NOT NULL REFERENCES sources(source_id),
        observed_at date,
        metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
        CHECK (verified_competitors<=competitors_400m),
        PRIMARY KEY (cell_id,grid_version,period,method_version),
        FOREIGN KEY (cell_id,grid_version) REFERENCES grid_cell(cell_id,grid_version) ON DELETE CASCADE
    )""",
    """CREATE TABLE market_insights (
        insight_id bigserial PRIMARY KEY,
        source_id text NOT NULL REFERENCES sources(source_id),
        source_version text NOT NULL,
        indicator_id text NOT NULL,
        segment text NOT NULL DEFAULT 'all',
        period text NOT NULL,
        geography_scope text NOT NULL,
        population_scope text NOT NULL,
        study_sample_size integer CHECK (study_sample_size>0),
        denominator integer CHECK (denominator>0),
        value numeric,
        unit text NOT NULL,
        method text NOT NULL,
        source_page text NOT NULL,
        source_url text NOT NULL,
        limitations text NOT NULL,
        metadata jsonb NOT NULL DEFAULT '{}'::jsonb,
        UNIQUE (source_id,source_version,indicator_id,segment,period,geography_scope,population_scope)
    )""",
    "ALTER TABLE pois ADD COLUMN brand text",
    "ALTER TABLE pois ADD COLUMN brand_source text",
    "ALTER TABLE pois ADD COLUMN price_range text",
    "ALTER TABLE pois ADD COLUMN open_hours text",
    "ALTER TABLE pois ADD COLUMN verified_at date",
    "ALTER TABLE pois ADD COLUMN verification_source text",
    "ALTER TABLE pois ADD COLUMN legacy_verified boolean",
    "UPDATE pois SET legacy_verified=verified",
    """ALTER TABLE pois ADD COLUMN verify_status text NOT NULL DEFAULT 'unverified'
       CHECK (verify_status IN ('unverified','confirmed_open','closed','invalid'))""",
    # Cờ boolean cũ không đủ chứng minh quán đang mở. Giữ snapshot để downgrade.
    "UPDATE pois SET verified=false",
    """ALTER TABLE pois ADD CONSTRAINT pois_verification_evidence
       CHECK (verify_status='unverified' OR
              (verified_at IS NOT NULL AND NULLIF(btrim(verification_source),'') IS NOT NULL))""",
    """CREATE FUNCTION sync_poi_verification() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        NEW.verified := NEW.verify_status='confirmed_open';
        RETURN NEW;
    END $$""",
    """CREATE TRIGGER pois_verification_sync BEFORE INSERT OR UPDATE ON pois
       FOR EACH ROW EXECUTE FUNCTION sync_poi_verification()""",
    *[
        f"CREATE INDEX {table}_geom_gix ON {table} USING gist (geom)"
        for table in ("grid_cell", "roads", "data_coverage")
    ],
    *[
        f"CREATE INDEX {table}_geography_gix ON {table} USING gist ((geom::geography))"
        for table in ("grid_cell", "roads", "pois", "data_coverage")
    ],
    """CREATE INDEX grid_cell_point_geography_gix ON grid_cell
       USING gist ((representative_point::geography))""",
    "CREATE INDEX grid_cell_parent_ix ON grid_cell (geo_code,grid_version)",
]


def upgrade() -> None:
    for stmt in UPGRADE:
        op.execute(stmt)
    _replace_stats(active_only=True)


def _replace_stats(*, active_only: bool) -> None:
    """Giu nguyen chu ky view API; chi loai POI da dong/sai khi nang cap."""
    # View overview giữ nguyên định nghĩa, lưu lại trước khi thay materialized view phụ thuộc.
    op.execute("""DO $$ DECLARE definition text;
    BEGIN
        SELECT pg_get_viewdef('area_overview'::regclass,true) INTO definition;
        CREATE TEMP TABLE vmm_overview_definition ON COMMIT DROP AS SELECT definition AS sql;
    END $$""")
    op.execute("DROP VIEW area_overview")
    op.execute("DROP MATERIALIZED VIEW area_stats")
    condition = " AND p.verify_status NOT IN ('closed','invalid')" if active_only else ""
    op.execute(f"""CREATE MATERIALIZED VIEW area_stats AS
        SELECT a.geo_code,
          count(p.id) FILTER (WHERE p.category='cafe') AS n_cafe,
          count(p.id) FILTER (WHERE p.category='education') AS n_education,
          count(p.id) FILTER (WHERE p.category='office') AS n_office,
          count(p.id) FILTER (WHERE p.category='transit') AS n_transit,
          count(p.id) AS n_poi,
          count(p.id) FILTER (WHERE p.verified) AS n_verified
        FROM admin_units a LEFT JOIN pois p ON ST_Contains(a.geom,p.geom){condition}
        GROUP BY a.geo_code""")
    op.execute("CREATE UNIQUE INDEX area_stats_pk ON area_stats(geo_code)")
    op.execute("""DO $$ DECLARE definition text;
    BEGIN
        SELECT sql INTO definition FROM vmm_overview_definition;
        EXECUTE 'CREATE VIEW area_overview AS ' || definition;
    END $$""")
    op.execute("DROP TABLE vmm_overview_definition")


def downgrade() -> None:
    # Hạ trên DB test: chỉ xóa chỉ tiêu ô, giữ mọi chỉ tiêu hành chính.
    op.execute("DELETE FROM indicator_values WHERE geo_code IN (SELECT cell_id FROM grid_cell)")
    _replace_stats(active_only=False)
    for table in ("grid_metrics", "market_insights", "data_coverage", "roads", "grid_cell"):
        op.execute(f"DROP TABLE {table}")
    op.execute("DELETE FROM geo_entities WHERE entity_type='grid'")
    op.execute("DROP TRIGGER admin_units_register ON admin_units")
    op.execute("DROP TRIGGER admin_units_cleanup ON admin_units")
    op.execute("DROP FUNCTION register_geo_entity()")
    op.execute("DROP FUNCTION cleanup_geo_entity()")
    op.execute("ALTER TABLE indicator_values DROP CONSTRAINT indicator_values_geo_code_fkey")
    op.execute("""ALTER TABLE indicator_values ADD CONSTRAINT indicator_values_geo_code_fkey
       FOREIGN KEY (geo_code) REFERENCES admin_units(geo_code) ON DELETE CASCADE""")
    op.execute("ALTER TABLE admin_units DROP CONSTRAINT admin_entity_fk")
    op.execute("ALTER TABLE admin_units DROP COLUMN entity_type")
    op.execute("DROP TABLE geo_entities")
    op.execute("DROP TRIGGER pois_verification_sync ON pois")
    op.execute("DROP FUNCTION sync_poi_verification()")
    op.execute("UPDATE pois SET verified=legacy_verified WHERE legacy_verified IS NOT NULL")
    for column in (
        "brand",
        "brand_source",
        "price_range",
        "open_hours",
        "verify_status",
        "verified_at",
        "verification_source",
        "legacy_verified",
    ):
        op.execute(f"ALTER TABLE pois DROP COLUMN {column}")
    op.execute("DROP INDEX pois_geography_gix")
    op.execute("ALTER TABLE sources DROP COLUMN accessed_at")
    op.execute("REFRESH MATERIALIZED VIEW area_stats")
