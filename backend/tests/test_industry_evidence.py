from app.services.company_review import review
from app.services.registry import classify


def test_industry_provenance_and_filters():
    data = [
        dict(
            site_id=str(i),
            name=n,
            address="Phường X",
            url="",
            kind="",
            registration_code=code,
            industry=ind,
            tier=None,
        )
        for i, (n, code, ind) in enumerate(
            [
                ("Truyền thông An", "0000000001", "Ngành gốc"),
                ("Quảng cáo Hà Nội", "0000000001", ""),
                ("Quảng cáo Hà Nội", "", ""),
                ("Dược phẩm và thực phẩm", "", ""),
                ("Máy móc dược phẩm", "", ""),
                ("Dịch vụ tổng hợp", "", ""),
            ]
        )
    ]
    classify(data, {})
    assert data[0]["industry"] == data[1]["industry"] == "Ngành gốc"
    assert data[1]["basis"] == "registration"
    assert data[2]["basis"] == "name_keyword" and data[2]["evidence"] == "quang cao"
    assert data[3]["basis"] == "keyword_conflict" and not data[3]["industry"]
    assert data[4]["basis"] == data[5]["basis"] == "unknown"
    view = review(data, "truyen thong", 0, 10, basis="name_keyword")
    assert view["matched"] == 1 and view["companies"][0]["site_id"] == "2"
    assert sum(view["industry_sources"].values()) == 6
    assert view["queue"]["calls"] == 0
