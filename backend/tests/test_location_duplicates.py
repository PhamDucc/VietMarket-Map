from pipelines.location_duplicates import siblings
from pipelines.location_match import Site


def test_shared_address_is_not_a_duplicate():
    a = "Số 26 Lò Đúc, Phường A, Quận B"
    sites = [
        Site("1", "An Thịnh", a, "123"),
        Site("2", "Bình Minh", a),
        Site("3", "Tên khác", a, "123"),
        Site("4", "Công ty TNHH An Thịnh", "26 phố Lò Đúc, Phường A, Quận B"),
        Site("5", "An Thịnh", "27 Lò Đúc, Phường A, Quận B", "123"),
    ]
    assert siblings({r.sid: r for r in sites}) == {"1": ["3", "4"], "3": ["1"], "4": ["1"]}
