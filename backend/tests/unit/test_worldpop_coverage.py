"""Không biến nodata thành dân số bằng 0; ô 0 hợp lệ vẫn được chấp nhận."""

import numpy as np
import pytest
from rasterio.io import MemoryFile
from rasterio.transform import from_origin
from shapely.geometry import box

from pipelines.extract.worldpop import ward_population


@pytest.mark.parametrize("values,expected", [([0, 10], 10), ([0, 0], 0), ([-9999, 10], None)])
def test_nodata_is_missing_and_zero_is_valid(values, expected):
    with MemoryFile() as memory:
        with memory.open(
            driver="GTiff",
            height=1,
            width=2,
            count=1,
            dtype="float32",
            nodata=-9999,
            transform=from_origin(105, 21.01, 0.01, 0.01),
        ) as dataset:
            dataset.write(np.array([values], dtype="float32"), 1)
        with memory.open() as dataset:
            geom = box(105, 21, 105.02, 21.01)
            if expected is None:
                with pytest.raises(ValueError, match="nodata"):
                    ward_population(dataset, geom)
            else:
                population, cells = ward_population(dataset, geom)
                assert population == expected and cells == 2
