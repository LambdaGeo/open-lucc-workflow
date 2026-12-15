#!/usr/bin/env python3
"""Figures for the note: driver maps and the verification-run result.

    python scripts/make_figures.py --input data/br_10km.tif \
        --lucc runs/<label>/lucc_<id>.tif --outdir results/figures --tag 10k

Reads only the input raster and the model output; nothing is fitted or edited.
Every result panel is labelled "verification run, not a land-use projection".

Output band order (disslucc 0.5.0): the land uses in the order of `land_use_types`
of model/verification_model.toml, then the saturation band. The script checks that
the land-use bands sum to 1 inside the mask before plotting.
"""
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator

LU = ["forest_vegetation", "country_vegetation", "pasture_management",
      "agricultural", "mosaic_of_occupations", "forestry", "others"]
LU_LABEL = {"forest_vegetation": "Forest", "country_vegetation": "Other natural vegetation",
            "pasture_management": "Pasture", "agricultural": "Agriculture",
            "mosaic_of_occupations": "Mosaic of occupations", "forestry": "Forestry",
            "others": "Others"}
LU_COLOR = {"forest_vegetation": "#1b5e20", "country_vegetation": "#a5c26b",
            "pasture_management": "#f2c14e", "agricultural": "#b5651d",
            "mosaic_of_occupations": "#c0504d", "forestry": "#2a7f9e", "others": "#bdbdbd"}

# Transport cost to ports: the discrete grey legend chosen by the author (QGIS colour map),
# classes in the units of the band divided by 1000.
PORT_BREAKS = [0, 129, 249, 466, 797, np.inf]
PORT_GREYS = ["#fafafa", "#bdbdbd", "#808080", "#424242", "#050505"]
PORT_LABELS = ["3 - 129", "129 - 249", "249 - 466", "466 - 797", "797 - 2519"]


def read(path):
    with rasterio.open(path) as s:
        data = s.read().astype(float)
        names = list(s.descriptions)
        ext = (s.bounds.left / 1e3, s.bounds.right / 1e3, s.bounds.bottom / 1e3, s.bounds.top / 1e3)
    return data, names, ext


def style(ax, ext):
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_facecolor("white")


def masked(a, mask):
    return np.where(mask, a, np.nan)


def res_label(ext, shape):
    return f"{(ext[1] - ext[0]) / shape[2]:.2f} km"


# Figures of the note are drawn at the width of the page (6.3 in), so that the sizes below are the printed sizes.
PAGE_WIDTH = 6.3
TITLE_PT, TEXT_PT = 8.5, 8


def bar(fig, im, ax, label=None):
    cb = fig.colorbar(im, ax=ax, orientation="horizontal", shrink=0.8, pad=0.02, aspect=22)
    cb.ax.tick_params(labelsize=TEXT_PT, length=2, pad=2)
    cb.locator = MaxNLocator(nbins=4)
    cb.update_ticks()
    if label:
        cb.set_label(label, fontsize=TEXT_PT, labelpad=1)


def drivers(cs, names, ext, mask, out):
    band = {n: cs[i] for i, n in enumerate(names)}
    fig, axes = plt.subplots(2, 3, figsize=(PAGE_WIDTH, 5.1), constrained_layout=True)
    # (a) network cost to ports, author's discrete legend
    ax = axes[0, 0]
    port = masked(band["e_connport"] / 1e3, mask)
    cm = ListedColormap(PORT_GREYS)
    norm = BoundaryNorm(PORT_BREAKS[:-1] + [3000], cm.N)
    ax.imshow(port, cmap=cm, norm=norm, extent=ext, interpolation="nearest")
    ax.legend(handles=[Patch(fc=c, ec="#555", label=name) for c, name in zip(PORT_GREYS, PORT_LABELS)],
              loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=2, fontsize=TEXT_PT, frameon=False,
              handlelength=1.2, handletextpad=0.4, columnspacing=0.8, labelspacing=0.25, borderaxespad=0).set_in_layout(False)
    ax.set_title("(a) Network cost to ports", fontsize=TITLE_PT)
    spec = [
        ("(b) Unpaved roads", band["e_uroads"] / 1e3, "magma_r", None, "Distance (km)"),
        ("(c) Railways", band["e_railway"] / 1e3, "magma_r", None, "Distance (km)"),
        ("(d) Protected areas", band["c_ucspas"], "Greens", (0, 1), "Share of the cell"),
        ("(e) Paved roads", band["e_proads"] / 1e3, "magma_r", None, "Distance (km)"),
        ("(f) Municipal seats", band["e_cities"] / 1e3, "magma_r", None, "Distance (km)"),
    ]
    for ax, (title, arr, cmap, lim, label) in zip(axes.ravel()[1:], spec):
        arr = masked(arr, mask)
        lo, hi = lim if lim else (0, np.nanpercentile(arr, 98))
        im = ax.imshow(arr, cmap=cmap, extent=ext, interpolation="nearest", vmin=lo, vmax=hi)
        bar(fig, im, ax, label)
        ax.set_title(title, fontsize=TITLE_PT)
    for ax in axes.ravel():
        style(ax, ext)
        ax.set_anchor("N")
    fig.savefig(out, dpi=400)
    plt.close(fig)


def change(cs, names, lucc, ext, mask, out):
    """The two change maps of the note: forest lost, and pasture and agriculture gained, per cell."""
    init = np.stack([cs[names.index(n)] for n in LU])
    final = lucc[:len(LU)]
    forest = LU.index("forest_vegetation")
    anth = [LU.index("pasture_management"), LU.index("agricultural")]
    fig, axes = plt.subplots(1, 2, figsize=(PAGE_WIDTH, 3.4), constrained_layout=True)
    panels = ((axes[0], init[forest] - final[forest], "Reds", "(a) Forest lost"),
              (axes[1], final[anth].sum(axis=0) - init[anth].sum(axis=0), "YlOrBr",
               "(b) Pasture and agriculture gained"))
    for ax, d, cmap, title in panels:
        d = masked(d, mask)
        im = ax.imshow(d, cmap=cmap, vmin=0, vmax=np.nanpercentile(d, 99.8), extent=ext, interpolation="nearest")
        bar(fig, im, ax, "Share of the cell")
        ax.set_title(title, fontsize=TITLE_PT)
        style(ax, ext)
    fig.savefig(out, dpi=400)
    plt.close(fig)


def results(cs, names, lucc, ext, mask, out):
    init = np.stack([cs[names.index(n)] for n in LU])
    final = lucc[:len(LU)]
    s = np.nansum(final[:, mask], axis=0)
    if not np.allclose(s, 1.0, atol=1e-6):
        raise SystemExit(f"land-use bands do not sum to 1 (min {s.min():.6f}, max {s.max():.6f}); "
                         "check the band order of the output")
    cmap = ListedColormap([LU_COLOR[n] for n in LU])

    def dominant(a):
        d = np.argmax(a, axis=0).astype(float)
        return np.where(mask, d, np.nan)

    fig, axes = plt.subplots(2, 2, figsize=(9.6, 7.4), constrained_layout=True)
    for ax, arr, title in ((axes[0, 0], init, "(a) Initial state: dominant land use"),
                           (axes[0, 1], final, "(b) Final state: dominant land use")):
        ax.imshow(dominant(arr), cmap=cmap, vmin=-0.5, vmax=len(LU) - 0.5, extent=ext,
                  interpolation="nearest")
        ax.set_title(title, fontsize=9)
    axes[0, 0].legend(handles=[Patch(fc=LU_COLOR[n], label=LU_LABEL[n]) for n in LU],
                      loc="lower left", fontsize=7, frameon=False)
    # change maps: magnitude of change, sequential, 0 = no change (loss and gain are shown separately)
    forest = LU.index("forest_vegetation")
    anth = [LU.index("pasture_management"), LU.index("agricultural")]
    panels = ((axes[1, 0], init[forest] - final[forest], "Reds", "(c) Forest share lost"),
              (axes[1, 1], final[anth].sum(axis=0) - init[anth].sum(axis=0), "YlOrBr",
               "(d) Pasture + agriculture share gained"))
    for ax, d, cmap, title in panels:
        d = masked(d, mask)
        im = ax.imshow(d, cmap=cmap, vmin=0, vmax=np.nanpercentile(d, 99.8), extent=ext,
                       interpolation="nearest")
        cb = fig.colorbar(im, ax=ax, shrink=0.6, pad=0.01)
        cb.ax.tick_params(labelsize=7)
        ax.set_title(title, fontsize=9)
    for ax in axes.ravel():
        style(ax, ext)
    fig.suptitle(f"Verification run, not a land-use projection (declared parameters, {res_label(ext, cs.shape)} grid)",
                 fontsize=10)
    fig.savefig(out, dpi=300)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True)
    ap.add_argument("--lucc", required=True)
    ap.add_argument("--outdir", default="results/figures")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    out = Path(a.outdir)
    out.mkdir(parents=True, exist_ok=True)
    cs, names, ext = read(a.input)
    lucc, _, _ = read(a.lucc)
    mask = cs[names.index("mask")] == 1
    sfx = f"_{a.tag}" if a.tag else ""
    drivers(cs, names, ext, mask, out / f"fig_drivers{sfx}.png")
    results(cs, names, lucc, ext, mask, out / f"fig_result{sfx}.png")
    change(cs, names, lucc, ext, mask, out / f"fig_change{sfx}.png")
    print("wrote", *(out / f"fig_{n}{sfx}.png" for n in ("drivers", "result", "change")))


if __name__ == "__main__":
    main()
