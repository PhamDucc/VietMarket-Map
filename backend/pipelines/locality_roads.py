"""Use real locality features for orientation only, without assigning a company coordinate."""

from typing import Any

import psycopg

from pipelines.hanoi_localities import Place, locality_key, village_keys

# A single endpoint junction with a named national highway, or a short, named village bridge.
# Require a complete connected line in the ward. Never take the centre of a split road.
JUNCTIONS = """
WITH wanted AS (SELECT * FROM unnest(%s::text[],%s::text[],%s::text[]) AS t(code,locality,road)),
parts AS MATERIALIZED (
   SELECT w.code,w.locality,r.name,r.geom,r.osm_id,a.geom AS area
   FROM road_segments r JOIN wanted w ON lower(r.name)=w.road
   JOIN available_wards a ON a.geo_code=w.code AND ST_Intersects(r.geom,a.geom)
   WHERE r.source_id='osm_roads' AND r.highway IN
       ('trunk','primary','secondary','tertiary','residential','unclassified','service')
),
roads AS (
    SELECT code,locality,name,ST_LineMerge(ST_Union(geom)) AS line
    FROM parts GROUP BY code,locality,name HAVING bool_and(ST_Covers(area,geom))
), valid AS MATERIALIZED (
    SELECT * FROM roads WHERE GeometryType(line)='LINESTRING' AND ST_IsSimple(line)
    AND NOT ST_IsClosed(line) AND ST_Length(line::geography)>=5
), landmarks AS (
    SELECT r.code,r.locality,r.name,
       ('Nút giao '||r.name||' / '||b.name) AS label,ST_Intersection(r.line,b.geom) AS pt
    FROM valid r JOIN road_segments b ON ST_Intersects(ST_Boundary(r.line),b.geom)
    WHERE NOT starts_with(r.locality,'thôn ') AND starts_with(lower(b.name),'quốc lộ ')
        AND ST_Intersects(ST_Boundary(r.line),ST_Points(b.geom))
        AND b.highway IN ('trunk','primary') AND b.source_id='osm_roads'
    UNION ALL
    SELECT code,locality,name,name,ST_LineInterpolatePoint(line,0.5)
    FROM valid WHERE starts_with(locality,'thôn ') AND ST_Length(line::geography)<=200
)
SELECT l.code,l.locality,min(p.osm_id),l.label,ST_X(l.pt),ST_Y(l.pt)
FROM landmarks l JOIN parts p USING(code,locality,name)
WHERE GeometryType(l.pt)='POINT' AND ST_Contains(p.area,l.pt)
      AND ST_DWithin(l.pt,p.geom,0.00000001)
GROUP BY l.code,l.locality,l.label,l.pt
"""


def road_places(
    cur: psycopg.Cursor[Any], records: list[tuple[str, str, str]]
) -> dict[tuple[str, str], Place]:
    wanted = set()
    for _, address, _ in records:
        match = locality_key(address)
        if not match or match[1] == 96:
            continue
        code, _, old = match
        wanted.update([(code, old, old), (code, old, "đường " + old)])
        for village in village_keys(address, old):
            if not village.removeprefix("thôn ")[:1].isdigit():
                wanted.add((code, village, "cầu " + village.removeprefix("thôn ")))
    if not wanted:
        return {}
    cur.execute(JUNCTIONS, tuple(list(col) for col in zip(*sorted(wanted), strict=True)))
    options: dict[tuple[str, str], set[Place]] = {}
    for code, locality, way, label, x, y in cur.fetchall():
        options.setdefault((code, locality), set()).add((f"way/{way}", label, x, y))
    return {k: next(iter(v)) for k, v in options.items() if len(v) == 1}
