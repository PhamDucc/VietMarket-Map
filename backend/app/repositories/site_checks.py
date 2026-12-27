"""Truy vấn quanh một điểm cho danh sách kiểm tra trước khi thuê."""

from app.db.session import Row, query, query_one


def catchment(lng: float, lat: float, radius: int) -> str | None:
    """GeoJSON vòng tròn quanh điểm. None nếu điểm nằm ngoài các xã, phường đã nạp."""
    row = query_one(
        """
        WITH c AS (SELECT ST_SetSRID(ST_MakePoint(%s,%s),4326) AS pt)
        SELECT ST_AsGeoJSON(ST_Buffer(pt::geography,%s,48)::geometry) AS area FROM c
        WHERE EXISTS (SELECT 1 FROM admin_units a WHERE ST_Covers(a.geom,pt) AND (a.level='xa_phuong'
          OR (a.level='demo' AND NOT EXISTS (SELECT 1 FROM admin_units w WHERE w.level='xa_phuong'))))""",
        (lng, lat, radius),
    )
    return row["area"] if row else None


def places(lng: float, lat: float, radius: int) -> list[Row]:
    """Mọi điểm quan tâm trong bán kính, gần trước."""
    return query(
        """
        WITH c AS (SELECT ST_SetSRID(ST_MakePoint(%s,%s),4326) AS pt, %s::float8 AS r)
        SELECT p.name, p.category, p.verified, ST_Distance(p.geom::geography,c.pt::geography) AS distance
        FROM pois p, c
        WHERE p.geom && ST_Buffer(c.pt::geography,c.r*1.05)::geometry
          AND ST_DWithin(p.geom::geography,c.pt::geography,c.r)
        ORDER BY distance, p.id""",
        (lng, lat, radius),
    )


def roads(lng: float, lat: float) -> list[Row]:
    """Đường trong 200 m mà khách có thể ghé, gần trước; bỏ đường cao tốc và lối trong tòa nhà."""
    return query(
        """
        WITH c AS (SELECT ST_SetSRID(ST_MakePoint(%s,%s),4326) AS pt)
        SELECT r.name, r.highway, r.oneway, ST_Distance(r.geom::geography,c.pt::geography) AS distance
        FROM road_segments r, c
        WHERE r.geom && ST_Buffer(c.pt::geography,210)::geometry AND ST_DWithin(r.geom::geography,c.pt::geography,200)
          AND r.highway NOT IN ('motorway','motorway_link','corridor','elevator','raceway','busway')
        ORDER BY distance, r.osm_id""",
        (lng, lat),
    )
