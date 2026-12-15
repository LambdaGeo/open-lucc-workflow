#!/usr/bin/env python
"""Print the versions of the compiled libraries (GDAL, GEOS, PROJ, libtiff...) that the workflow uses.

    python container/library_versions.py

The geospatial packages carry their own copies of these libraries inside the wheels, so two packages can use
different versions. `bundled` lists the shared libraries found in each wheel.
"""
from __future__ import annotations

import json
import pathlib
import platform
from importlib.metadata import distribution

import numpy
import pyogrio
import pyproj
import rasterio
import shapely


def bundled(package: str) -> list[str]:
    return sorted({pathlib.PurePath(f).name for f in distribution(package).files or [] if ".so" in pathlib.PurePath(f).name
                   and ".libs" in str(f)})


print(json.dumps({
    "python": platform.python_version(),
    "platform": platform.platform(),
    "numpy": numpy.__version__,
    "rasterio": {"version": rasterio.__version__, "gdal": rasterio.__gdal_version__, "geos": rasterio.__geos_version__,
                 "proj": rasterio.__proj_version__},
    "pyogrio": {"version": pyogrio.__version__, "gdal": pyogrio.__gdal_version_string__},
    "shapely": {"version": shapely.__version__, "geos": shapely.geos_version_string},
    "pyproj": {"version": pyproj.__version__, "proj": pyproj.proj_version_str},
    "bundled": {p: bundled(p) for p in ("rasterio", "pyogrio", "shapely", "pyproj", "numpy", "scipy")},
}, indent=2))
