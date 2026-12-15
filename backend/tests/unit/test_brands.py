"""Chỉ nhận tag thương hiệu có nguồn; tên quán trùng không phải bằng chứng chuỗi."""

import pytest

from pipelines.transform.brands import parse


def raw(tags=None, *, number=1, snapshot="2026-12-14T17:53:03Z"):
    return {
        "osm3s": {"timestamp_osm_base": snapshot},
        "elements": [
            {
                "type": "node",
                "id": number,
                "lat": 21.005,
                "lon": 105.005,
                "tags": {"amenity": "cafe", "name": "Tên trùng không chứng minh chuỗi", **(tags or {})},
            }
        ],
    }


def test_tag_normalization_keeps_raw_and_qid():
    result = parse(raw({"brand": "  Cà  phê\u00a0Ａ ", "brand:wikidata": "Q123"}), {"raw_sha256": "test"})[
        "node/1"
    ]
    assert result["brand"] == "Cà phê A"
    proof = result["evidence"]
    assert proof["raw_tags"]["brand"] == "  Cà  phê\u00a0Ａ "
    assert proof["brand_wikidata"] == "Q123" and proof["object_updated_at"] is None
    assert proof["source_url"] == "https://www.openstreetmap.org/node/1"
    assert proof["raw_sha256"] == "test" and proof["snapshot_at"] == "2026-12-14T17:53:03+00:00"


def test_wikidata_only_has_identity_without_inventing_brand_label():
    result = parse(raw({"brand:wikidata": "Q123"}), {})["node/1"]
    assert result["brand"] is None
    assert result["evidence"]["resolution"] == "wikidata_only"
    assert result["evidence"]["brand_wikidata"] == "Q123"


@pytest.mark.parametrize("tags", [{}, {"name": "Highlands Coffee"}, {"brand:wikidata": "bad"}])
def test_no_name_inference_or_invalid_identity(tags):
    result = parse(raw(tags), {})["node/1"]
    assert result["brand"] is None and result["evidence"]["brand_wikidata"] is None


@pytest.mark.parametrize("tags", [{"brand": "A; B"}, {"brand": "A", "brand:wikidata": "Q1;Q2"}])
def test_ambiguous_tags_are_not_split_into_assumed_chains(tags):
    result = parse(raw(tags), {})["node/1"]
    assert result["brand"] is None and result["evidence"]["resolution"] == "ambiguous_multiple_brands"


@pytest.mark.parametrize("mutation", ["duplicate", "remark", "bad_id", "bad_brand", "bad_timestamp"])
def test_invalid_batch_rejected(mutation):
    data = raw({"brand": "A"})
    if mutation == "duplicate":
        data["elements"].append(data["elements"][0])
    elif mutation == "remark":
        data["remark"] = "timeout"
    elif mutation == "bad_id":
        data["elements"][0]["id"] = True
    elif mutation == "bad_brand":
        data["elements"][0]["tags"]["brand"] = ["A"]
    else:
        data["osm3s"]["timestamp_osm_base"] = "2026-12-14"
    with pytest.raises(ValueError):
        parse(data, {})
