"""Pixel trên cạnh không đếm đôi, phân biệt số 0 và thiếu dữ liệu."""

import pytest

from pipelines.transform.grid import aggregate_pixels, cell_id, neighbors


def test_half_open_edges_and_conservation():
    groups = aggregate_pixels([(249.999, 249.999, 1.25), (250, 250, 2.5), (250, 0, 3.75), (-0.1, -0.1, 4)])
    assert groups[(0, 0)]["population"] == 1.25
    assert groups[(1, 1)]["population"] == 2.5
    assert groups[(0, 1)]["population"] == 3.75
    assert groups[(-1, -1)]["population"] == 4
    assert sum(g["pixels_total"] for g in groups.values()) == 4
    assert sum(g["population"] for g in groups.values()) == 11.5


def test_zero_and_missing_are_distinct():
    groups = aggregate_pixels([(1, 1, 0), (251, 1, None), (252, 2, 10)])
    assert groups[(0, 0)]["population"] == 0
    assert groups[(0, 1)]["population"] is None
    assert groups[(0, 1)]["coverage"] == 0.5
    assert groups[(0, 1)]["available_sum"] == 10
    with pytest.raises(ValueError):
        aggregate_pixels([(float("nan"), 1, 3)])


def test_id_and_neighbor_rule():
    assert cell_id("00166", "v1", 3, 4) == "GRID:00166:v1:3:4"
    assert len(set(neighbors(3, 4))) == 9 and (3, 4) in neighbors(3, 4)


def test_raster_mask_and_grid_keep_the_same_pixel_sum(tmp_path, monkeypatch):
    from pathlib import Path

    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from shapely.geometry import box

    from pipelines.extract.worldpop import RasterCoverageError, grid_populations, ward_population

    monkeypatch.setenv("PROJ_DATA", str(Path(rasterio.__file__).parent / "proj_data"))
    path = tmp_path / "sample.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=2,
        width=3,
        count=1,
        dtype="float32",
        crs="EPSG:4326",
        nodata=-9999,
        transform=from_origin(105, 21.002, 0.001, 0.001),
    ) as src:
        src.write(np.array([[0, 1.25, 2.5], [3.5, -9999, 4]], dtype="float32"), 1)
    geom = box(105, 21, 105.003, 21.002)
    groups = grid_populations(path, geom)
    assert sum(g["pixels_total"] for g in groups.values()) == 6
    assert sum(g["pixels_valid"] for g in groups.values()) == 5
    assert sum(g["available_sum"] for g in groups.values()) == 11.25
    with rasterio.open(path) as src, pytest.raises(RasterCoverageError) as caught:
        ward_population(src, geom)
    assert caught.value.available_sum == 11.25
