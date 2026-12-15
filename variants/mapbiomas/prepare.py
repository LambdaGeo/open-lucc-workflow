#!/usr/bin/env python
"""Check the land-use shares exported by DisSCube and give the bands the names the workflow reads.

    python variants/mapbiomas/prepare.py data/raw_mapbiomas_10km.tif data/named_mapbiomas_10km.tif

A source with a year gives bands named <class>_<year>; the workflow reads <class>. The values are not changed.
Exit status 1 if the seven shares do not add to 1 in a cell with data: a code of the map is in no class of land_use.toml.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import rasterio

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "scripts"))
from _common import LAND_USES  # noqa: E402

TOLERANCE = 1e-6


def main(src_path: str, out_path: str) -> int:
    with rasterio.open(src_path) as src:
        profile, data = src.profile.copy(), src.read()
        names = []
        for d in src.descriptions:
            stem = d.rsplit("_", 1)
            names.append(stem[0] if len(stem) == 2 and stem[1].isdigit() and stem[0] in LAND_USES else d)
    missing = [lu for lu in LAND_USES if lu not in names]
    if missing:
        print("FAIL missing land-use bands:", missing)
        return 1
    total = np.sum([data[names.index(lu)] for lu in LAND_USES], axis=0)
    has_data = np.isfinite(total)
    off = np.abs(total[has_data] - 1.0)
    print(f"{src_path}: {has_data.sum():,} cells with land use, largest deviation of the sum from 1: {off.max():.3g}")
    if off.max() > TOLERANCE:
        print(f"FAIL the shares do not add to 1 in {(off > TOLERANCE).sum():,} cells: a code of the map is in no class")
        return 1
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(data)
        for i, n in enumerate(names, 1):
            dst.set_band_description(i, n)
            dst.update_tags(i, name=n)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
