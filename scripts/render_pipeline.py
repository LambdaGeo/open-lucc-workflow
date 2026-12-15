#!/usr/bin/env python
"""Render the DisSCube derivation pipeline for a grid of the Brazil Data Cube.

The derivations are those of the disscube-recipes case `luccme_br`
(commit f21523f, copied unchanged into pipeline/grid/); only the [grid] block changes.

    python scripts/render_pipeline.py --name br_5km  --out build/pipelines/br_5km.toml
    python scripts/render_pipeline.py --name br_10km --out build/pipelines/br_10km.toml

Grids (configs below):
  br_5km   5,280 m: 20 x 20 cells per BDC_SM tile (105.6 km), nested exactly.
  br_10km  10,560 m: 10 x 10 cells per tile, an exact 2 x 2 aggregation of br_5km.
"""
from __future__ import annotations

import argparse
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "pipeline" / "grid" / "derivations.template.toml"

# Brazil bbox on the BDC_SM tile grid (as in disscube-recipes/cases/luccme_br), lower-left origin
BBOX = (2465600.0, 7360000.0, 7956800.0, 12112000.0)
GRIDS = {"br_5km": 5280.0, "br_10km": 10560.0}


def bbox_for(res: float) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = BBOX
    nx = math.ceil((x1 - x0) / res)
    ny = math.ceil((y1 - y0) / res)
    return (x0, y0, x0 + nx * res, y0 + ny * res)


def replace_land_use(text: str, block: str) -> str:
    """Put `block` (sources and derivations) in place of the land-use derivations of the template."""
    parts = re.split(r"(?m)^(?=\[\[derive\]\])", text)
    at = [i for i, p in enumerate(parts) if re.search(r'(?m)^role = "land_use"', p)]
    if len(at) != 7:
        raise SystemExit(f"expected 7 land-use derivations in the template, found {len(at)}")
    # the last block also holds the comments that follow it: keep them
    tail = re.split(r'(?m)^role = "land_use"\n', parts[at[-1]], maxsplit=1)[1]
    kept = [p for i, p in enumerate(parts) if i not in at]
    return "".join([*kept[:at[0]], block.rstrip("\n") + "\n", tail, *kept[at[0]:]])


def render(name: str) -> str:
    if name not in GRIDS:
        raise SystemExit(f"unknown grid {name!r}; known: {sorted(GRIDS)}")
    res = GRIDS[name]
    text = TEMPLATE.read_text(encoding="utf-8")
    bbox = bbox_for(res)
    text, n1 = re.subn(r'(?m)^name\s*=\s*"br_10km"', f'name = "{name}"', text, count=1)
    text, n2 = re.subn(r"(?m)^resolution\s*=\s*10560\.0", f"resolution = {res}", text, count=1)
    text, n3 = re.subn(r"(?m)^bbox\s*=\s*\[[^\]]*\]", "bbox = [" + ", ".join(f"{v}" for v in bbox) + "]", text, count=1)
    if (n1, n2, n3) != (1, 1, 1):
        raise SystemExit("the template's [grid] block changed; update render_pipeline.py")
    return text


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--out", required=True, type=pathlib.Path)
    ap.add_argument("--land-use", type=pathlib.Path, help="TOML block that replaces the land-use derivations (see variants/)")
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    text = render(a.name)
    if a.land_use:
        text = replace_land_use(text, a.land_use.read_text(encoding="utf-8"))
    a.out.write_text(text, encoding="utf-8")
    print(f"{a.out}: grid {a.name} ({GRIDS[a.name]:.0f} m)")


if __name__ == "__main__":
    main()
