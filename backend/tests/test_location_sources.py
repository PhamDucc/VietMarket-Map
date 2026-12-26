from pipelines.location_keys import parse
from pipelines.location_match import Pin
from pipelines.location_sources import index_pins


def test_derived_address_does_not_double_count_the_place():
    def make(key, layer, x):
        return Pin(key, layer, "Cafe", "26 Phố Lò Đúc", "00001", (x, 21.0), 0.9, "Source", "Test")

    a = make("1", "business", 105.8)
    b = make("2", "address", 105.8)
    c = make("3", "address", 105.82)
    assert index_pins([a, b, c])[parse("26 Lò Đúc")] == [a, c]
