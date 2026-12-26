from shapely.geometry import LineString

from pipelines.location_alleys import interpolate, slash
from pipelines.location_keys import Address
from pipelines.location_match import Pin, Site


def test_slash_requires_corroboration():
    assert set(slash("Số 12/34/56 Trần Phú")) == {
        Address("12", "34", "56", "tran phu"),
        Address("56", "34", "12", "tran phu"),
    }
    assert slash("12-34 Phố Huế") == []


class Local:
    def accepts(self, *args):
        return True

    def ward(self, *args):
        return "00001"


def test_two_bracketing_same_parity_anchors_required():
    site = Site("S", "ABC", "Số 6 ngõ 9 Đội Cấn")
    line = LineString([(105.81, 21), (105.8104, 21)])
    idx = {
        site.key._replace(house=str(n)): [
            Pin(str(n), "osm_alley", "", "", "00001", (x, 21), 0.8, "osm", "odbl")
        ]
        for n, x in [(4, 105.81), (8, 105.8104)]
    }
    assert interpolate(site.key, idx, site, Local(), line).layer == "interpolation"
    idx.pop(site.key._replace(house="4"))
    assert interpolate(site.key, idx, site, Local(), line) is None
