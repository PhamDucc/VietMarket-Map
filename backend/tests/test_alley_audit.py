import shapely as sh

from pipelines.alley_audit import inspect, named


def test_accents_and_boundary_touch():
    assert named("Ng. 15") and not named("Ng. Văn Cừ")
    assert named("Ngõ12") and named("  NGÁCH 1/2") and not named("Ngô Quyền")
    line = sh.LineString([(0, 0), (1, 1)])
    rows = inspect(
        {"a": sh.box(0, 0, 1, 1), "b": sh.box(1, 1, 2, 2)},
        iter([(1, "Ngõ 2", False, False, line), (2, "", True, False, line), (3, "", False, True, line)]),
    )
    assert rows["a"] == {"ways": 3, "named": [1], "tagged": [2], "unnamed_local": 1}
    assert rows["b"]["ways"] == 0
