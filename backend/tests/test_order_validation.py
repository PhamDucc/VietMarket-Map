import math
from typing import Any

from app.services.order_validation import order_validation
from app.services.studio import Study, estimate
from app.services.studio_reports import Report, tables


def _row(ward: str, demand: Any, orders: Any, with_orders: Any = None) -> dict[str, Any]:
    return {"ward": ward, "demand": demand, "orders": orders, "with_orders": with_orders}


def test_positive_keeps_zero_and_ignores_with_orders() -> None:
    rows = [
        _row("00001", 10.0, 0, 99.0),
        _row("00002", 20.0, 5, 80.0),
        _row("00003", 30.0, 10, 60.0),
        _row("00004", 40.0, 20, 40.0),
        _row("00005", 50.0, 40, 10.0),
    ]
    out = order_validation(rows)
    assert (out["n"], out["missing"], out["status"], out["rho"]) == (5, 0, "ok", 1.0)
    assert "nhân quả" in out["note"]


def test_ties_use_average_ranks() -> None:
    rows = [
        _row(f"0000{i}", d, o)
        for i, (d, o) in enumerate(zip([10, 20, 20, 30, 40], [0, 1, 2, 3, 4], strict=True), 1)
    ]
    out = order_validation(rows)
    assert (out["n"], out["missing"], out["status"]) == (5, 0, "ok")
    assert out["rho"] == round(math.sqrt(0.95), 4)
    both_tied = [
        _row(f"0000{i}", d, o)
        for i, (d, o) in enumerate(zip([10, 20, 20, 30, 30], [0, 5, 5, 10, 10], strict=True), 1)
    ]
    assert order_validation(both_tied)["rho"] == 1.0


def test_reversed_order() -> None:
    rows = [_row(f"0000{i}", float(i * 10), 50 - i * 10) for i in range(1, 6)]
    out = order_validation(rows)
    assert (out["n"], out["missing"], out["status"], out["rho"]) == (5, 0, "ok", -1.0)


def test_missing_and_insufficient() -> None:
    bad = [
        _row("00001", 10.0, None),
        _row("00002", None, 5),
        _row("00003", 20.0, -1),
        _row("00004", 30.0, True),
        _row("00005", float("nan"), 10),
    ]
    good = [_row(f"0001{i}", float(i * 10), i) for i in range(4)]
    low = order_validation(bad + good)
    assert (low["n"], low["missing"], low["status"], low["rho"]) == (4, 5, "insufficient", None)
    enough = order_validation(bad[:2] + good + [_row("00015", 80.0, 9)])
    assert (enough["n"], enough["missing"], enough["status"], enough["rho"]) == (5, 2, "ok", 1.0)


def test_constant_series() -> None:
    zero_orders = [_row(f"0000{i}", float(i * 10), 0) for i in range(1, 6)]
    out_o = order_validation(zero_orders)
    assert (out_o["n"], out_o["missing"], out_o["status"], out_o["rho"]) == (5, 0, "constant", None)
    flat_demand = [_row(f"0000{i}", 50.0, i * 2) for i in range(5)]
    out_d = order_validation(flat_demand)
    assert (out_d["n"], out_d["missing"], out_d["status"], out_d["rho"]) == (5, 0, "constant", None)


def test_scenarios_and_report_scope(monkeypatch: Any) -> None:
    study = Study.model_validate(
        {"period": "2026-01", "transactions": [{"ward": str(10000 + i), "orders": i} for i in range(5)]}
    )
    rows = [
        dict(
            ward=str(10000 + i),
            name="A",
            population=(i + 1) * 100,
            counts={"office": 1} if i < 5 else {},
            competitors=None,
            area_km2=1,
        )
        for i in range(6)
    ]
    data = estimate(study, rows)
    assert data["validation"]["rho"] == 1
    assert rows[-1]["sensitivity"] is None
    assert (
        rows[0]["sensitivity"]["population_40"] > rows[0]["demand"] > rows[0]["sensitivity"]["population_80"]
    )
    monkeypatch.setattr("app.services.studio_reports.dashboard", lambda study: data)
    report = tables(Report(study=study, format="xlsx", wards=["10000", "10001"]))
    assert len(report["Độ nhạy"]) == 3
    assert "5 cặp" in report["Phương pháp"][-3][1] and "Spearman = 1.0" in report["Phương pháp"][-3][1]
    assert "2 cặp" in report["Phương pháp"][-2][1] and "chưa xác định" in report["Phương pháp"][-2][1]
