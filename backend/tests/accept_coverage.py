"""Offline acceptance of the real snapshot and public API. No production DB required."""

import logging
from collections import Counter

from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    api = TestClient(app)
    root = "/api/v1/expansion"
    info = api.get(root + "/summary").raise_for_status().json()
    assert info["total"] == 115448 and len(info["layers"]) == 12
    report = info["coverage"]
    assert len(report["wards"]) == 126 and report["active"] >= report["previous"] > 0
    if "sync" not in report:
        assert report["active"] == 19468 and report["previous"] == 8081 and report["verified"] == 51
    results = {}
    for view in report["views"]:
        key = view["key"]
        data = []
        while True:
            page = (
                api.get(root, params={"layer": key, "limit": 300, "offset": len(data)})
                .raise_for_status()
                .json()
            )
            assert page["total"] == page["points"] == view["total"]
            data.extend(page["items"])
            if not page["has_more"]:
                break
            assert page["items"]
        assert len(data) == len({i["id"] for i in data}) == view["total"]
        points = api.get(root, params={"layer": key, "bbox": "105,20,107,22"}).raise_for_status().json()
        assert sum(i["count"] for i in points["clusters"]) + len(points["items"]) == view["total"]
        results[key] = {i["site_id"]: i for i in data}
    all_sites = results["coverage"]
    assert results["approved"].keys() == {k for k, v in all_sites.items() if v["verified"]}
    quality = report["quality"]
    assert quality["positions"] == report["positions"] and quality["records"] == report["display"]
    assert not quality["outside"] and not quality["unchecked"]
    assert results["approved"].keys() <= results["numbered"].keys() <= all_sites.keys()
    assert len({(v["lon"], v["lat"]) for v in results["numbered"].values()}) == quality["numbered_positions"]
    extra = results["additional"]
    if report.get("improved"):
        assert results["improved"].keys() <= results["numbered"].keys()
        assert all(not r["verified"] and 0 <= r["shift_m"] <= 100 for r in results["improved"].values())
        assert sum(report["partition"].values()) == report["active"]
        assert report["partition"]["mapped"] == report["display"]
    if "proximity" in results:
        assert results["proximity"].keys() == {
            k
            for k, v in extra.items()
            if v["method"]
            in {
                "village",
                "corridor",
                "bracket",
                "nearby",
                "junction",
                "linear",
                "street_cluster",
                "lane_cluster",
                "sequence",
                "settlement",
                "project",
                "frontage",
                "local_road",
                "parent",
                "adjacent",
            }
        }
    assert all(not r["verified"] for r in extra.values())
    assert not results["numbered"].keys() & results.get("proximity", {}).keys()
    assert all(k in results["numbered"] for k, v in extra.items() if v["method"] in {"unit", "shared"})
    refs = results["refinement"]
    if "consensus" in results:
        assert results["consensus"].keys() <= extra.keys()
        assert len(results["consensus"]) == report["review"]["actions"].get("proposed", 0)
        assert sum(report["review"]["actions"].values()) == report["review"]["total"]
    base = {k: v for k, v in all_sites.items() if v["group"] == "base"}
    assert (
        len(base) == report["previous"]
        and len(extra) == report["new"]
        and report["display"] == len(all_sites)
    )
    assert not (base.keys() & extra.keys()) and base.keys() | extra.keys() == all_sites.keys()
    assert refs.keys() <= base.keys() and all(
        (base[k].get("previous_method") or base[k]["method"]) in "FGQNZLT" for k in refs
    )
    assert sum(r["verified"] for r in all_sites.values()) == report["verified"]
    assert all(
        not x["verified"] and x["source_id"] and 0 < x["score"] <= 1
        for x in [*extra.values(), *refs.values()]
    )
    assert len({(x["lon"], x["lat"]) for x in all_sites.values()}) == report["positions"]
    assert Counter(x["method"] for x in extra.values()) == report["methods"]
    by_ward = Counter(v["ward"] for v in all_sites.values())
    for w in report["wards"]:
        scoped = (
            api.get(root, params={"layer": "coverage", "ward": w["code"], "limit": 1})
            .raise_for_status()
            .json()
        )
        assert scoped["total"] == w["before"] + w["added"] == by_ward[w["code"]]
    print(
        "Checked all 126 wards, verified flags, clusters and site IDs.",
        report["display"],
        report["new"],
        report["upgrades"],
    )


if __name__ == "__main__":
    main()
