import threading
import time
from typing import Any

import pytest

from app.services.wemap_budget import SHARED_BUDGET, Budget, WeMapBudgetError, get_shared_budget
from app.services.wemap_core import parse_places
from app.services.wemap_validation import validate_address


class _FakeClock:
    def __init__(self, start: float = 100.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class _HttpStatusError(Exception):
    def __init__(self, code: int, message: str, headers: dict[str, str] | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.headers = headers or {}


def test_parse_places_supports_pelias_and_nominatim_geojson_without_leaks():
    payload = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [105.79, 21.03]},
                "properties": {
                    "name": "Quán  Mẫu",
                    "label": "12 Lý Thường Kiệt, Hoàn Kiếm, Hà Nội",
                    "licence": "ODbL",
                    "url": "https://apis.wemap.asia/v2/secret?key=DEMO-KEY-123",
                    "id": "internal-99",
                },
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [105.80, 21.02, 5.0]},
                "properties": {
                    "display_name": "Số 5 Phố Huế, Hai Bà Trưng, Hà Nội",
                    "address": {"house_number": "5", "road": "Phố Huế"},
                    "api_key": "DO-NOT-LEAK",
                },
            },
            # Duplicate of first point with normalized whitespace and case
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [105.7900001, 21.0300001]},
                "properties": {
                    "name": "quán mẫu",
                    "label": "12 Lý Thường Kiệt, Hoàn Kiếm, Hà Nội",
                },
            },
            # Distinct place sharing exact coordinates -> kept
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [105.79, 21.03]},
                "properties": {
                    "name": "Văn Phòng Khác",
                    "label": "12 Lý Thường Kiệt, Hoàn Kiếm, Hà Nội",
                },
            },
            # Malformed / invalid entries skipped
            "not-a-dict",
            {
                "type": "Other",
                "geometry": {"type": "Point", "coordinates": [105.8, 21.0]},
                "properties": {"name": "X"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[105.8, 21.0], [105.9, 21.1]]},
                "properties": {"name": "Line"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [float("nan"), 21.0]},
                "properties": {"name": "NaN"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [105.8, float("inf")]},
                "properties": {"name": "Inf"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [True, 21.0]},
                "properties": {"name": "Bool"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [21.03, 105.79]},
                "properties": {"name": "Swapped"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [100.5, 13.7]},
                "properties": {"name": "Outside VN"},
            },
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [105.8, 21.0]},
                "properties": {},
            },
        ],
    }

    places = parse_places(payload)
    assert len(places) == 3
    for item in places:
        assert set(item) == {"name", "address", "lng", "lat", "source"}
        assert item["source"] == "wemap"
    assert places[0] == {
        "name": "Quán Mẫu",
        "address": "12 Lý Thường Kiệt, Hoàn Kiếm, Hà Nội",
        "lng": 105.79,
        "lat": 21.03,
        "source": "wemap",
    }
    assert places[1]["name"] == "5 Phố Huế"
    assert places[1]["address"] == "Số 5 Phố Huế, Hai Bà Trưng, Hà Nội"
    assert places[2]["name"] == "Văn Phòng Khác"


@pytest.mark.parametrize(
    "bad_payload",
    [
        [],
        {"type": "Feature"},
        {"type": "FeatureCollection", "features": "nope"},
        {"type": "FeatureCollection"},
    ],
)
def test_parse_places_rejects_invalid_payload(bad_payload: Any):
    with pytest.raises(ValueError):
        parse_places(bad_payload)


def test_budget_defaults_to_zero_and_validates_config():
    assert get_shared_budget() is SHARED_BUDGET
    assert SHARED_BUDGET.status()["limit"] == 0

    called = False

    def fetch() -> dict[str, Any]:
        nonlocal called
        called = True
        return {"ok": True}

    default_budget = Budget()
    with pytest.raises(WeMapBudgetError) as err:
        default_budget.run("k1", fetch)
    assert err.value.code == "quota_exhausted"
    assert not called
    assert default_budget.status()["blocked_quota"] == 1

    for kwargs in (
        {"limit": -1},
        {"limit": True},
        {"max_cache": 0},
        {"ttl_s": 0},
        {"cooldown_s": float("nan")},
        {"ttl_s": True},
    ):
        with pytest.raises(ValueError):
            Budget(**kwargs)  # type: ignore[arg-type]


def test_budget_cache_ttl_lru_and_deepcopy_isolation():
    clock = _FakeClock()
    budget = Budget(limit=3, ttl_s=10.0, max_cache=2, clock=clock)
    calls = 0

    def make_fetch(tag: str) -> Any:
        def _inner() -> dict[str, Any]:
            nonlocal calls
            calls += 1
            return {"tag": tag, "items": [tag]}

        return _inner

    first = budget.run("a", make_fetch("A"))
    first["items"].append("mutated")
    hit = budget.run("a", make_fetch("A2"))
    assert hit == {"tag": "A", "items": ["A"]}
    assert calls == 1

    budget.run("b", make_fetch("B"))
    # Access "a" so "b" becomes least recently used
    budget.run("a", make_fetch("A3"))
    budget.run("c", make_fetch("C"))
    st = budget.status()
    assert st["used"] == 3 and st["remaining"] == 0 and st["cache_size"] == 2
    assert st["cache_hits"] == 2

    # Still hits cached "a" even though quota is exhausted
    assert budget.run("a", make_fetch("A4"))["tag"] == "A"

    # After TTL expires, "a" is evicted and exhausted quota blocks refetch
    clock.advance(10.0)
    with pytest.raises(WeMapBudgetError) as err:
        budget.run("a", make_fetch("A5"))
    assert err.value.code == "quota_exhausted"
    assert calls == 3


def test_budget_preserves_quota_cooldown_and_sanitizes_errors():
    clock = _FakeClock()
    budget = Budget(limit=5, cooldown_s=30.0, clock=clock)
    secret_url = "https://apis.wemap.asia/v2/geocode-2/search?key=SECRET-TOKEN-999"

    def fail_429() -> dict[str, Any]:
        raise _HttpStatusError(429, secret_url, headers={"Retry-After": "45"})

    with pytest.raises(WeMapBudgetError) as err_429:
        budget.run("k429", fail_429)
    assert err_429.value.code == "rate_limited"
    assert err_429.value.retry_after_s == 45.0
    assert "SECRET-TOKEN-999" not in str(err_429.value)
    assert "wemap.asia" not in str(err_429.value)
    assert budget.status()["used"] == 1
    assert budget.status()["cooldown_active"] is True

    with pytest.raises(WeMapBudgetError) as err_paused:
        budget.run("k_next", lambda: {"ok": True})
    assert err_paused.value.code == "cooldown_active"
    assert budget.status()["used"] == 1

    clock.advance(45.0)

    def fail_503() -> dict[str, Any]:
        raise _HttpStatusError(503, secret_url)

    with pytest.raises(WeMapBudgetError) as err_503:
        budget.run("k503", fail_503)
    assert err_503.value.code == "upstream_unavailable"
    assert err_503.value.retry_after_s == 30.0

    clock.advance(30.0)

    def fail_timeout() -> dict[str, Any]:
        raise TimeoutError(secret_url)

    with pytest.raises(WeMapBudgetError) as err_timeout:
        budget.run("k_to", fail_timeout)
    assert err_timeout.value.code == "timeout"
    assert "SECRET-TOKEN-999" not in str(err_timeout.value)

    clock.advance(30.0)
    with pytest.raises(WeMapBudgetError) as err_bad:
        budget.run("k_bad", lambda: ["not-a-dict"])  # type: ignore[arg-type, return-value]
    assert err_bad.value.code == "invalid_response"

    st = budget.status()
    assert st["used"] == 4 and st["errors"] == 4
    assert "SECRET-TOKEN-999" not in str(st)


def test_budget_thread_safety_limit_and_single_flight():
    budget = Budget(limit=3)
    barrier = threading.Barrier(6)
    lock = threading.Lock()
    fetches = 0
    errors: list[str] = []
    successes = 0

    def worker(idx: int) -> None:
        nonlocal fetches, successes
        barrier.wait()

        def fetch() -> dict[str, Any]:
            nonlocal fetches
            with lock:
                fetches += 1
            time.sleep(0.01)
            return {"idx": idx}

        try:
            budget.run(f"key-{idx}", fetch)
            with lock:
                successes += 1
        except WeMapBudgetError as exc:
            with lock:
                errors.append(exc.code)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert fetches == 3 and successes == 3
    assert errors == ["quota_exhausted"] * 3

    # Single-flight coalescing on identical key
    sf_budget = Budget(limit=1)
    sf_barrier = threading.Barrier(5)
    sf_calls = 0
    results: list[dict[str, Any]] = []

    def sf_worker() -> None:
        nonlocal sf_calls
        sf_barrier.wait()

        def fetch() -> dict[str, Any]:
            nonlocal sf_calls
            with lock:
                sf_calls += 1
            time.sleep(0.02)
            return {"shared": True}

        out = sf_budget.run("same", fetch)
        with lock:
            results.append(out)

    sf_threads = [threading.Thread(target=sf_worker) for _ in range(5)]
    for t in sf_threads:
        t.start()
    for t in sf_threads:
        t.join()

    assert sf_calls == 1
    assert sf_budget.status()["used"] == 1
    assert results == [{"shared": True}] * 5


def test_validate_address_vietnamese_alleys_house_numbers_and_boundary():
    exact = validate_address(
        "Tầng 5, Tòa nhà Mẫu, Số 12A Đường Hoà Bình, Ba Đình, Hà Nội",
        {"name": "Quán Mẫu", "address": "12a Đường Hòa Bình, Ba Đình, Hà Nội"},
        inside_ward=True,
    )
    assert exact["verified"] is False
    assert exact["review_status"] == "priority_review"
    assert exact["matches"] == {
        "inside_ward": True,
        "house_number": "exact",
        "alley": "not_applicable",
        "street": "exact",
    }

    xa_dan = validate_address(
        "Số 10 Phố Xã Đàn, Đống Đa, Hà Nội",
        {"name": "Shop", "address": "10 Xã Đàn, Đống Đa, Hà Nội"},
        inside_ward=True,
    )
    assert xa_dan["verified"] is False
    assert xa_dan["review_status"] == "priority_review"
    assert xa_dan["parsed"]["address_street"] == "xa dan"

    doi_can = validate_address(
        "Số 20 Đội Cấn, Ba Đình, Hà Nội",
        {"name": "Shop", "address": "20 Doi Can, Ba Dinh, Ha Noi"},
        inside_ward=True,
    )
    assert doi_can["verified"] is False
    assert doi_can["review_status"] == "priority_review"

    diff_suffix = validate_address(
        "12 Phố Huế, Hai Bà Trưng, Hà Nội",
        {"name": "Shop", "address": "12A Phố Huế, Hai Bà Trưng, Hà Nội"},
        inside_ward=True,
    )
    assert diff_suffix["verified"] is False
    assert diff_suffix["matches"]["house_number"] == "mismatch"
    assert diff_suffix["review_status"] == "reject_candidate"

    diff_slash = validate_address(
        "12 Phố Huế, Hà Nội",
        {"name": "Shop", "address": "12/3 Phố Huế, Hà Nội"},
        inside_ward=True,
    )
    assert diff_slash["matches"]["house_number"] == "mismatch"
    assert diff_slash["review_status"] == "reject_candidate"

    alley_match = validate_address(
        "Số 5, Ngõ 9, Ngách 2, Phố Liễu Giai, Ba Đình, Hà Nội",
        {"name": "Nhà Mẫu", "address": "5 Ngách 9/2 Liễu Giai, Ba Đình, Hà Nội"},
        inside_ward=True,
    )
    assert alley_match["verified"] is False
    assert alley_match["matches"]["alley"] == "exact"
    assert alley_match["review_status"] == "priority_review"

    alley_only = validate_address(
        "Ngõ 9 Phố Liễu Giai, Ba Đình, Hà Nội",
        {"name": "Điểm Ngõ", "address": "Ngõ 9 Liễu Giai, Ba Đình, Hà Nội"},
        inside_ward=True,
    )
    assert alley_only["verified"] is False
    assert alley_only["parsed"]["address_house"] == ""
    assert alley_only["matches"]["house_number"] == "missing_in_address"
    assert alley_only["review_status"] == "manual_review"

    alley_mismatch = validate_address(
        "Số 5 Ngõ 9 Phố Liễu Giai, Hà Nội",
        {"name": "Nhà Khác", "address": "5 Ngõ 10 Liễu Giai, Hà Nội"},
        inside_ward=True,
    )
    assert alley_mismatch["matches"]["alley"] == "mismatch"
    assert alley_mismatch["review_status"] == "reject_candidate"

    street_mismatch = validate_address(
        "12 Phố Huế, Hà Nội",
        {"name": "Shop", "address": "12 Bà Triệu, Hà Nội"},
        inside_ward=True,
    )
    assert street_mismatch["matches"]["street"] == "mismatch"
    assert street_mismatch["review_status"] == "reject_candidate"

    outside = validate_address(
        "12 Phố Huế, Hà Nội",
        {"name": "Shop", "address": "12 Phố Huế, Hà Nội"},
        inside_ward=False,
    )
    assert outside["verified"] is False
    assert outside["review_status"] == "reject_candidate"
    assert "outside_ward" in outside["reasons"]

    with pytest.raises(ValueError):
        validate_address("12 Phố Huế", {"address": "12 Phố Huế"}, inside_ward="yes")  # type: ignore[arg-type]
