#!/usr/bin/env python3
"""SMBMIP comparison: 1986-2014 component integrals, full / grounded / shelf.

Numbers that enter SMBMIP Fig 1 (integrated SMB) and Fig 11 (component mass
fluxes). Reads the scalar cache written by smbmip_cache.py, so no per-year
netCDF is opened here. The cache is built on the CISM geometry masks, verified
2026-11-29: grid identical to the PDD output (761x761, -3040000..3040000), no
mask overlap, grounded 188380 + shelf 23664 = 212044 = the sftgif_BM3 count.

Cached mrro is TOTAL runoff for every product (the original submission's
melt-only field has prra added at build time).
"""
import numpy as np
import netCDF4 as nc

from smbmip_fig_compare import PROD, SOURCE, cache_path

Y0, Y1 = 1986, 2014
REGIONS = ("full", "grounded", "shelf")
VARS = ("acabf", "pr", "mrro", "prra", "prsn")


def window(label, var, region):
    """Series key -> windowed array, honouring the mrro mode."""
    src, mode = SOURCE[label]
    with nc.Dataset(cache_path(src)) as ds:
        years = np.asarray(ds.variables["year"][:]).astype(int)
        vals = np.asarray(ds.variables[var][:])[REGIONS.index(region)]
        if var == "mrro" and mode == "melt":
            vals = vals - np.asarray(ds.variables["prra"][:])[
                REGIONS.index(region)]
    keep = (years >= Y0) & (years <= Y1)
    return vals[keep]


res = {}
for label in PROD:
    res[label] = {r: {v: window(label, v, r) for v in VARS}
                  for r in REGIONS}
    for r in REGIONS:
        for v in VARS:
            x = res[label][r][v]
            print(f"{label:15s} {r:8s} {v:6s} mean {np.nanmean(x):8.1f} "
                  f"sd {np.nanstd(x):5.1f} n {np.isfinite(x).sum()}",
                  flush=True)

print("--- Fig 1 (integrated SMB) and Fig 11 (components) ---")
for r in REGIONS:
    for label in PROD:
        x = res[label][r]
        sbl = (np.nanmean(x["pr"]) - np.nanmean(x["mrro"])
               - np.nanmean(x["acabf"]))
        print(f"  {r:8s} {label:15s} SMB {np.nanmean(x['acabf']):8.1f} "
              f"precip {np.nanmean(x['pr']):8.1f} "
              f"runoff {np.nanmean(x['mrro']):8.1f} sbl {sbl:+7.1f}")

