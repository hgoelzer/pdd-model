#!/usr/bin/env python3
"""Manuscript-matched plots: SMBMIP Fig 14-18 style, NORCEPDD only.

Replicates the paper's conventions so the two NORCEPDD products can be read
against the published figures:
  - anomalies relative to 1986-2015 (mean over that window)
  - 10-year moving means for the time series (Figs 14, 16, 17, 18)
  - cumulative from the 2015 anchor, right-hand SLE axis at 361.8 Gt/mm
    (Fig 15)
  - panels: (a) grounded ice, (b) ice shelves, using the CISM masks
  - right-hand bars: 2091-2100 mean +/- 1 sigma
  - y-axis limits taken from the manuscript figures
"""
import argparse
import os

import numpy as np
import netCDF4 as nc

BASE0, BASE1 = 1986, 2015
BAR0, BAR1 = 2091, 2100
SLE_GT_PER_MM = 361.8
WORK = "/cluster/work/users/heig/pdd/ais_08/"
CACHE = WORK + "series_cache/"
# Scalar cache built once by smbmip_cache.py: per product, per variable,
# dims (region, year), flux variables already integrated to Gt/yr. The
# original submission's melt-only mrro has prra added at build time, so
# every cached mrro is TOTAL runoff and the figures need no special case.
REDO = "submission_msc2"
PROD = ("calibMAR2026-11", "calib2026-11", "rerun2026-11",
        "submission", REDO)
STYLE = {"calibMAR2026-11": ("#e67e22", "-."),
         "calib2026-11": ("#c0392b", "-"),
         "rerun2026-11": ("#2c3e50", "--"),
         "submission": ("#7f8c8d", ":"),
         REDO: ("#8e44ad", (0, (1, 1)))}
# Legend text. The submission ran seasonalcycle = 1 (the code default; its
# namelist omits the key) while every 2026 product sets seasonalcycle = 0.
# Physics is otherwise identical (0.00297 / 0.00791 / sigma 4.5 / rainlimit
# 1.0). "submission_msc2" is the same run read the manuscript's way: melt-only
# mrro (rain removed), so its Fig 17 statistic is like-for-like with the paper.
LEGEND = {"calibMAR2026-11": "calibMAR2026-11 (scycle=0, runoff=total)",
          "calib2026-11": "calib2026-11 (scycle=0, runoff=total)",
          "rerun2026-11": "rerun2026-11 (scycle=0, runoff=total)",
          "submission": "submission Apr-2026 (scycle=1, runoff=total)",
          REDO: "submission Apr-2026 manuscript form "
                "(scycle=1, runoff=melt only)"}
# Which cached product each series reads, and how mrro is formed.
SOURCE = {"calibMAR2026-11": ("calibMAR2026-11", "total"),
          "calib2026-11": ("calib2026-11", "total"),
          "rerun2026-11": ("rerun2026-11", "total"),
          "submission": ("submission", "total"),
          REDO: ("submission", "melt")}
NOTE = ("Five curves. The 2026 products ran seasonalcycle = 0; the Apr-2026 "
        "submission ran\nseasonalcycle = 1 (code default, namelist omits the "
        "key). Its manuscript form plots\nmelt-only runoff. Physics is "
        "otherwise identical, so offsets are configuration and runoff\n"
        "definition, not calibration. All curves integrate on the native "
        "8 km grounded/shelf\nmask; the published NORCEPDD1 curve used the "
        "SMBMIP 2 km common grid and mask,\nwhich clips the melt-dense "
        "coastal fringe (~20 % of runoff, much less of SMB),\nso the "
        "manuscript reads about 90 Gt yr-1 lower. Mask-independent: every "
        "curve\nshifts together. Fig 17 grounded panel uses 0-1100 Gt yr-1 "
        "so all five curves\nfit; the manuscript axis stops at 400.")
REGION_OF = {"grounded": 1, "shelf": 2}

# variable, label -- manuscript axis limits
FIGS = {
    "fig14": ("acabf", r"$\Delta$ SMB (Gt yr$^{-1}$)"),
    "fig16": ("pr", r"$\Delta$ Precip (Gt yr$^{-1}$)"),
    "fig17": ("mrro", r"$\Delta$ Runoff (Gt yr$^{-1}$)"),
}
YLIMS = {"fig14": ((-200, 1000), (-400, 100)),
         "fig16": ((-200, 1000), (-50, 200)),
         # fig17 grounded: widened from the manuscript's 400 top so every
         # curve fits -- rerun peaks at ~985 (10-yr mean) and its 2091-2100
         # bar at ~1115 with sigma. Shelf keeps the manuscript limits.
         "fig17": ((-50, 1100), (0, 600))}


def cache_path(label):
    return os.path.join(CACHE, f"{label}_integrated_08000m.nc")


def series(key, var, region):
    """{year: scalar} for a series key; flux integrated, tas area-mean.

    key is a figure series (see SOURCE); it resolves to a cached product plus
    a runoff mode. For mrro, mode "melt" subtracts prra, giving the melt-only
    field that the manuscript figure plots.
    """
    label, mode = SOURCE[key]
    p = cache_path(label)
    if not os.path.exists(p):
        raise SystemExit(f"missing cache {p} -- run smbmip_cache.py")
    i = REGION_OF[region]
    with nc.Dataset(p) as ds:
        years = np.asarray(ds.variables["year"][:]).astype(int)
        vals = np.asarray(ds.variables[var][:])[i]
        if var == "mrro" and mode == "melt":
            vals = vals - np.asarray(ds.variables["prra"][:])[i]
    return {int(y): float(v) for y, v in zip(years, vals)}



def movmean(vals, win=10):
    n = len(vals)
    return np.array([np.mean(vals[max(0, i - win // 2):min(n, i + win // 2 + 1)])
                     for i in range(n)])


def anomaly(s, var):
    ys = np.array(sorted(s))
    v = np.array([s[y] for y in ys])
    base = np.mean([s[y] for y in ys if BASE0 <= y <= BASE1])
    a = v - base
    if var != "tas":
        a = movmean(a)
    return ys, a, base


def bar(s, var):
    base = np.mean([s[y] for y in s if BASE0 <= y <= BASE1])
    end = np.array([s[y] for y in s if BAR0 <= y <= BAR1]) - base
    return end.mean(), end.std()


def plot_anom(var, ylabel, ylims, out, plt, auto=False):
    fig, axes = plt.subplots(2, 1, figsize=(11, 7.5), sharex=True)
    titles = ("(a) Grounded ice", "(b) Ice shelves")
    regions = ("grounded", "shelf")
    for ax, region, title, ylim in zip(axes, regions, titles, ylims):
        rows = []
        yend = None
        traced = []
        for label in PROD:
            if label == REDO and var != "mrro":
                continue   # identical to "submission" for SMB and precip
            s = series(label, var, region)
            ys, a, base = anomaly(s, var)
            yend = ys[-1]
            traced.append(a)
            c, ls = STYLE[label]
            ax.plot(ys, a, color=c, ls=ls, lw=1.4, label=LEGEND[label])
            m, sd = bar(s, var)
            rows.append((label, m, sd, c))
        ax.set_title(title, loc="left", fontsize=10)
        ax.set_ylabel(ylabel)
        ax.axhline(0, color="0.6", lw=0.8)
        ax.grid(alpha=0.2)
        if auto:
            lo = min(float(np.nanmin(a)) for a in traced)
            hi = max(float(np.nanmax(a)) for a in traced)
            bar_lo = min(0.0, min(m - sd for _, m, sd, _ in rows))
            bar_hi = max(0.0, max(m + sd for _, m, sd, _ in rows))
            lo, hi = min(lo, bar_lo), max(hi, bar_hi)
            pad = 0.05 * (hi - lo)
            ax.set_ylim(lo - pad, hi + pad)
        elif ylim:
            ax.set_ylim(*ylim)
        ax.set_xlim(1985, yend + 2)
        # right-hand bars on their own inset axis, as in the manuscript
        axb = ax.inset_axes([1.02, 0.0, 0.20, 1.0])
        lo, hi = ax.get_ylim()
        for i, (label, m, sd, c) in enumerate(rows):
            # floating bar from 0 to the value, so the sign is visible even
            # when the value is negative or exceeds the panel range
            axb.bar(i, m, bottom=0.0, color=c, alpha=0.75, width=0.6)
            axb.errorbar(i, m, yerr=sd, color="black", capsize=5, lw=1.2)
        axb.set_xlim(-0.6, len(rows) - 0.4)
        axb.set_ylim(lo, hi)
        axb.axhline(0, color="0.6", lw=0.8)
        axb.set_xticks([])
        axb.set_ylabel(f"2091-2100 mean $\\pm$ 1$\\sigma$", fontsize=8)
        axb.tick_params(labelsize=8)
        axb.set_title("2091-2100", fontsize=7)
        # flag any bar outside the displayed axis
        off = ([] if auto else
               [f"{lb} {m:+.0f}" for lb, m, _, _ in rows if m < lo or m > hi])
        if off:
            ax.text(0.02, 0.04, "offscale: " + ", ".join(off),
                    transform=ax.transAxes, fontsize=7, color="0.35")
    axes[0].legend(loc="upper left", frameon=False, fontsize=8)
    axes[-1].set_xlabel("Year")
    fig.suptitle(f"NORCEPDD, manuscript conventions ({var})", fontsize=11)
    fig.text(0.01, -0.01, NOTE, fontsize=7, color="0.30", va="top")
    fig.tight_layout()
    fig.savefig(out, dpi=140, bbox_inches="tight")
    print(f"wrote {out}", flush=True)


def plot_cumulative(out, plt):
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    titles = ("(a) Grounded ice", "(b) Ice shelves")
    regions = ("grounded", "shelf")
    for ax, region, title in zip(axes, regions, titles):
        for label in PROD:
            if label == REDO:
                continue   # differs from "submission" only in runoff
            s = series(label, "acabf", region)
            ys = np.array(sorted(s))
            v = np.array([s[y] for y in ys])
            i0 = int(np.searchsorted(ys, BASE1))
            cum = np.cumsum(v[i0:] - np.mean(v[(ys >= BASE0) & (ys <= BASE1)]))
            c, ls = STYLE[label]
            ax.plot(ys[i0:], cum, color=c, ls=ls, lw=1.5, label=LEGEND[label])
        ax.set_title(title, loc="left", fontsize=10)
        ax.set_ylabel("Cumulative $\\Delta$ SMB (Gt)")
        ax.axhline(0, color="0.6", lw=0.8)
        ax.grid(alpha=0.2)
        ax2 = ax.twinx()
        lim = ax.get_ylim()
        ax2.set_ylim(lim[0] / SLE_GT_PER_MM, lim[1] / SLE_GT_PER_MM)
        ax2.set_ylabel("Cumulative SLE (mm)")
    axes[0].legend(loc="upper left", frameon=False, fontsize=8)
    axes[-1].set_xlabel("Year")
    fig.suptitle("NORCEPDD cumulative SMB anomaly, 1986-2015 baseline, "
                 "SLE right axis", fontsize=11)
    fig.text(0.01, -0.01, NOTE, fontsize=7, color="0.30", va="top")
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    print(f"wrote {out}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="fig_compare")
    ap.add_argument("--auto-ylim", action="store_true",
                    help="expand axes to fit the data instead of using the "
                         "manuscript limits (axes then not comparable to the "
                         "published panels)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    for tag, (var, ylabel) in FIGS.items():
        plot_anom(var, ylabel, YLIMS[tag], os.path.join(a.out, f"{tag}.png"),
                  plt, auto=a.auto_ylim)
    plot_cumulative(os.path.join(a.out, "fig15.png"), plt)


if __name__ == "__main__":
    main()

