#!/usr/bin/env python3
"""SMBMIP comparison: 1986-2014 component integrals, full / grounded / shelf.

Produces the numbers that enter SMBMIP Fig 1 (integrated SMB) and Fig 11
(component mass fluxes), using the CISM geometry masks for the grounded and
floating split. Verified 2026-11-29: the geometry grid is identical to the
PDD output grid (761x761, -3040000..3040000), the two masks do not overlap,
and grounded+floating = 212044 cells = exactly the all-ice sftgif_BM3 mask.
"""
import glob
import os

import numpy as np
import netCDF4 as nc

CELL = 8000.0 ** 2
S = 31556926.0
Y0, Y1 = 1986, 2014
WORK = "/cluster/work/users/heig/pdd/ais_08/"
GEO = WORK + "constant/BMA3_CISM3_sm6_v4_08000m.nc"
PROD = {"calibMAR2026-11": WORK + "output_calibmar",
        "calib2026-11": WORK + "output_calib",
        "rerun2026-11": WORK + "output"}
VARS = ("acabf", "pr", "mrro", "prra", "prsn")


def masks():
    with nc.Dataset(GEO) as g:
        gm = np.asarray(g.variables["grounded_mask"][:]).squeeze() > 0
        fm = np.asarray(g.variables["floating_mask"][:]).squeeze() > 0
    return gm, fm, gm | fm


G, F, ALL = masks()
REGIONS = {"full": ALL, "grounded": G, "shelf": F}


def annual_masked(d, var, mask):
    p = {}
    for f in glob.glob(os.path.join(d, f"{var}_*.nc")):
        try:
            y = int(os.path.basename(f).rsplit("_", 1)[1].split(".")[0])
        except ValueError:
            continue
        if Y0 <= y <= Y1:
            p[y] = f
    out = []
    for _, f in sorted(p.items()):
        with nc.Dataset(f) as ds:
            a = np.asarray(ds.variables[var][:])
        a = np.where(np.isfinite(a), a, 0.0)
        a = a.mean(axis=0) if a.ndim == 3 else a
        out.append(float(a[mask].sum()) * CELL * S / 1e12)
    return np.array(out)


print(f"mask cells: full {ALL.sum()}, grounded {G.sum()}, shelf {F.sum()}",
      flush=True)
res = {}
for label, d in PROD.items():
    res[label] = {r: {v: annual_masked(d, v, m) for v in VARS}
                  for r, m in REGIONS.items()}
    for r in REGIONS:
        for v in VARS:
            x = res[label][r][v]
            print(f"{label:13s} {r:8s} {v:6s} mean {x.mean():8.1f} "
                  f"sd {x.std():5.1f} n {x.size}", flush=True)

print("--- Fig 1 (integrated SMB) and Fig 11 (components) ---")
for r in REGIONS:
    for label in PROD:
        x = res[label][r]
        sbl = x["pr"].mean() - x["mrro"].mean() - x["acabf"].mean()
        print(f"  {r:8s} {label:13s} SMB {x['acabf'].mean():8.1f} "
              f"precip {x['pr'].mean():8.1f} runoff {x['mrro'].mean():8.1f} "
              f"sbl {sbl:+7.1f}")
