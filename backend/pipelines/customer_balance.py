"""Compare supply with catchment proxies within the same type of administrative unit."""

from statistics import median

from app.services.menu import MENU


def compare_supply(row, rows):
    kind = row["name"].split()[0].lower()
    peers = [
        w
        for w in rows
        if w["name"].split()[0].lower() == kind and w.get("area") and w.get("population") and w.get("count")
    ]

    def scale(w, key):
        return w[key] * 10000 / w["population"] if key == "count" else w[key] / w["area"]

    results = {}
    for key in ("education", "office", "transit", "count"):
        values = [scale(w, key) for w in peers if w.get(key) is not None]
        value = scale(row, key) if row.get(key) and row.get("area") and row.get("population") else None
        ref = median(values) if values else None
        results[key] = dict(
            value=round(value, 2) if value is not None else None,
            reference=round(ref, 2) if ref is not None else None,
            side=None if value is None or ref is None else (value > ref) - (value < ref),
        )
    return dict(
        metrics=results,
        peers=len(peers),
        kind=kind,
        prices=[dict(group=k, brand=b, item=n, amount=v, url=u) for k, b, n, v, u in MENU],
    )
