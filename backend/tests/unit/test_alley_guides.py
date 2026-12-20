from shapely.geometry import LineString

from pipelines.alley_guides import line_for


def test_only_short_connected_streets():
    a = LineString([(105.8, 21), (105.801, 21)])
    b = LineString([(105.801, 21), (105.802, 21)])
    c = LineString([(105.802, 21), (105.803, 21)])
    fork = LineString([(105.801, 21), (105.801, 21.0001)])
    assert line_for([a, b]).geom_type == "LineString"
    assert line_for([a, c]) is None
    assert line_for([a, b, c]) is None
    assert line_for([a, b, fork]) is None
    assert line_for([]) is None
