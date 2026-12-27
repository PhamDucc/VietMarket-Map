import math
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.project import MAX_POLYGON_POINTS, MapPlan, ProjectIn, ProjectOut


def _legacy_map_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "kind": "map",
        "ward": "00166",
        "ward_name": "Phường Cầu Giấy",
        "group": "office",
        "budget": 35000,
        "weights": {"size": 30, "access": 25, "demand": 25, "competition": 20},
        "pins": ["00166"],
        "category": "cafe",
        "radius_m": 400,
        "a": [105.79, 21.03],
        "b": [105.795, 21.035],
        "zone_mode": "walk",
        "zone_direction": "inbound",
        "route_mode": "walk",
        "checks": {"competition": "ok"},
    }
    payload.update(overrides)
    return payload


def _square_polygon() -> dict[str, Any]:
    return {
        "type": "Polygon",
        "coordinates": [
            [
                [105.78, 21.02],
                [105.80, 21.02],
                [105.80, 21.04],
                [105.78, 21.04],
                [105.78, 21.02],
            ]
        ],
    }


def test_legacy_map_project_remains_compatible() -> None:
    legacy = _legacy_map_payload()
    plan = MapPlan.model_validate(legacy)

    assert plan.viewport is None
    assert plan.polygon is None
    assert plan.companies is None
    assert plan.market is None
    assert plan.market_source == "osm"

    now = datetime.now(UTC)
    out = ProjectOut.model_validate(
        {"id": uuid4(), "name": "Dự án cũ", "content": legacy, "created_at": now, "updated_at": now}
    )
    assert isinstance(out.content, MapPlan)
    assert out.content.market_source == "osm"
    assert out.content.viewport is None


def test_full_map_state_roundtrip() -> None:
    content = _legacy_map_payload(
        viewport={
            "center": [105.7912, 21.0315],
            "zoom": 14.5,
            "bounds": [105.77, 21.01, 105.81, 21.05],
        },
        polygon=_square_polygon(),
        companies={"layers": ["VAB", "F", "restored"], "mode": "", "ward": "00166", "q": "Cầu Giấy"},
        market={
            "enabled": True,
            "layer": "improved",
            "ward": "00166",
            "q": "coffee",
            "batch": 2,
            "min_score": 0.85,
            "heat": False,
        },
        market_source="merged",
    )
    project = ProjectIn.model_validate({"name": "Khảo sát Cầu Giấy", "content": content})
    dumped = project.content.model_dump(mode="json")
    restored = MapPlan.model_validate(dumped)

    assert restored.viewport is not None
    assert restored.viewport.center == (105.7912, 21.0315)
    assert restored.viewport.zoom == 14.5
    assert restored.viewport.bounds == (105.77, 21.01, 105.81, 21.05)
    assert restored.polygon is not None
    assert len(restored.polygon.coordinates[0]) == 5
    assert restored.companies is not None
    assert restored.companies.layers == ["VAB", "F", "restored"]
    assert restored.companies.ward == "00166"
    assert restored.market is not None
    assert restored.market.enabled is True
    assert restored.market.layer == "improved"
    assert restored.market.min_score == 0.85
    assert restored.market_source == "merged"


@pytest.mark.parametrize("source", ["osm", "merged", "strict"])
def test_market_source_allowed_values(source: str) -> None:
    plan = MapPlan.model_validate(_legacy_map_payload(market_source=source))
    assert plan.market_source == source


@pytest.mark.parametrize("bad_source", ["", "wemap", "all", "OSM", 123])
def test_market_source_rejects_invalid(bad_source: Any) -> None:
    with pytest.raises(ValidationError):
        MapPlan.model_validate(_legacy_map_payload(market_source=bad_source))


@pytest.mark.parametrize(
    "bad_viewport",
    [
        {"center": [181.0, 21.0], "zoom": 12},
        {"center": [105.8, 91.0], "zoom": 12},
        {"center": [float("nan"), 21.0], "zoom": 12},
        {"center": [105.8, 21.0], "zoom": -0.1},
        {"center": [105.8, 21.0], "zoom": 22.1},
        {"center": [105.8, 21.0], "zoom": float("inf")},
        {"center": [105.8, 21.0], "zoom": 12, "bounds": [105.9, 21.0, 105.8, 21.1]},
        {"center": [105.8, 21.0], "zoom": 12, "bounds": [105.8, 21.1, 105.9, 21.1]},
        {"center": [105.8, 21.0], "zoom": 12, "extra": 1},
    ],
)
def test_viewport_validation_limits(bad_viewport: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MapPlan.model_validate(_legacy_map_payload(viewport=bad_viewport))


def test_polygon_validation_limits() -> None:
    # Unclosed ring rejected.
    with pytest.raises(ValidationError):
        MapPlan.model_validate(
            _legacy_map_payload(
                polygon={
                    "type": "Polygon",
                    "coordinates": [[[105.78, 21.02], [105.80, 21.02], [105.80, 21.04], [105.78, 21.04]]],
                }
            )
        )

    # Fewer than 3 unique vertices rejected.
    with pytest.raises(ValidationError):
        MapPlan.model_validate(
            _legacy_map_payload(
                polygon={
                    "type": "Polygon",
                    "coordinates": [[[105.78, 21.02], [105.80, 21.02], [105.78, 21.02]]],
                }
            )
        )

    # Self-intersecting bowtie polygon rejected.
    with pytest.raises(ValidationError):
        MapPlan.model_validate(
            _legacy_map_payload(
                polygon={
                    "type": "Polygon",
                    "coordinates": [
                        [
                            [105.78, 21.02],
                            [105.80, 21.04],
                            [105.80, 21.02],
                            [105.78, 21.04],
                            [105.78, 21.02],
                        ]
                    ],
                }
            )
        )

    # Multiple rings (holes) rejected for drawn survey polygons.
    with pytest.raises(ValidationError):
        MapPlan.model_validate(
            _legacy_map_payload(
                polygon={
                    "type": "Polygon",
                    "coordinates": [
                        _square_polygon()["coordinates"][0],
                        [
                            [105.785, 21.025],
                            [105.795, 21.025],
                            [105.795, 21.035],
                            [105.785, 21.035],
                            [105.785, 21.025],
                        ],
                    ],
                }
            )
        )

    # Exact MAX_POLYGON_POINTS convex ring accepted; +1 rejected.
    max_ring = [
        [
            round(105.79 + 0.01 * math.cos(2 * math.pi * i / MAX_POLYGON_POINTS), 6),
            round(21.03 + 0.01 * math.sin(2 * math.pi * i / MAX_POLYGON_POINTS), 6),
        ]
        for i in range(MAX_POLYGON_POINTS)
    ]
    max_ring.append(max_ring[0])
    ok = MapPlan.model_validate(_legacy_map_payload(polygon={"type": "Polygon", "coordinates": [max_ring]}))
    assert ok.polygon is not None
    assert len(ok.polygon.coordinates[0]) == MAX_POLYGON_POINTS + 1

    too_many = [
        [105.78 + i * 0.0001, 21.02 + (0.01 if i % 2 else 0.0)] for i in range(MAX_POLYGON_POINTS + 1)
    ]
    too_many.append(too_many[0])
    with pytest.raises(ValidationError):
        MapPlan.model_validate(_legacy_map_payload(polygon={"type": "Polygon", "coordinates": [too_many]}))


@pytest.mark.parametrize(
    "bad_companies",
    [
        {"layers": ["UNKNOWN"]},
        {"layers": ["VAB", "VAB"]},
        {"layers": ["VAB"], "mode": "ALL"},
        {"layers": ["VAB"], "ward": "bad ward!"},
        {"layers": ["VAB"], "q": "a" * 101},
        {"layers": ["VAB"], "q": "line1\nline2"},
        {"layers": ["VAB"], "extra": True},
    ],
)
def test_companies_validation_limits(bad_companies: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MapPlan.model_validate(_legacy_map_payload(companies=bad_companies))


@pytest.mark.parametrize(
    "bad_market",
    [
        {"enabled": True, "layer": "unknown_layer"},
        {"enabled": True, "layer": "business", "min_score": -0.01},
        {"enabled": True, "layer": "business", "min_score": 1.01},
        {"enabled": True, "layer": "business", "min_score": float("nan")},
        {"enabled": True, "layer": "business", "batch": 3},
        {"enabled": True, "layer": "business", "ward": "bad/ward"},
        {"enabled": True, "layer": "business", "q": "x" * 101},
        {"enabled": True, "layer": "business", "q": "bad\x00text"},
        {"enabled": True, "layer": "business", "extra": 1},
    ],
)
def test_market_filters_validation_limits(bad_market: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MapPlan.model_validate(_legacy_map_payload(market=bad_market))


def test_map_plan_rejects_unknown_top_level_fields() -> None:
    with pytest.raises(ValidationError):
        MapPlan.model_validate(_legacy_map_payload(unknown_field="x"))
