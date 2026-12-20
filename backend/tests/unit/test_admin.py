import json

import pytest

from pipelines.admin import PROVINCES, records


def test_admin_rejects_duplicates_and_lost_zero(tmp_path):
    path = tmp_path / "data.json"

    def write(codes):
        fs = [
            {
                "properties": {"ma_tinh": code, "ten": "Tỉnh"},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[103, 20], [104, 20], [104, 21], [103, 20]]],
                },
            }
            for code in codes
        ]
        path.write_text(json.dumps({"type": "FeatureCollection", "features": fs}), encoding="utf8")

    write(sorted(PROVINCES))
    assert len(records(path, False)) == 34
    for codes in [["01", "01"], [1], ["1"], ["01"]]:
        write(codes)
        with pytest.raises(ValueError):
            records(path, False)
