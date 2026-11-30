#!/usr/bin/env python3
"""Fig 17 equivalent: runoff anomalies vs 1986-2015, grounded and shelf.

Reproduces the SMBMIP Fig 17 statistic for each AIS product:
  - annual runoff (mrro) integrated over grounded / floating ice
  - anomaly relative to the 1986-2015 baseline mean
  - 2091-2100 mean and +/- 1 sigma (the right-hand bars in the figure)
"""
import glob
import os

import numpy as np
import netCDF4 as nc

CELL = 8000.0 ** 2
S = 31556926.0
BASE0, BASE1 = 1986, 2015
END0, END1 = 2091, 2100
WORK = "/cluster/work/users/heig/pdd/ais_08/"
GEO = WORK + "constant/BMA3_CISM3_sm6_v4_08000m.nc"
PROD = {"calibMAR2026-11": WORK + "output_calibmar",
        "calib2026-11": WORK + "output_calib",
        "rerun2026-11": WORK + "output"}


def masks():
    with nc.Dataset(GEO) as g:
        gm = np.asarray(g.variables["grounded_mask"][:]).squeeze() > 0
        fm = np.asarray(g.variables["floating_mask"][:]).squeeze() > 0
    return {"grounded": gm, "shelf": fm}


def runoff_series(d, mask):
    """{year: integrated mrro, Gt/yr} over the mask."""
    p = {}
    for f in glob.glob(os.path.join(d, "mrro_*.nc")):
        try:
            y = int(os.path.basename(f).rsplit("_", 1)[1].split(".")[0])
        except ValueError:
            continue
        p[y] = f
    out = {}
    for y, f in sorted(p.items()):
        with nc.Dataset(f) as ds:
            a = np.asarray(ds.variables["mrro"][:])
        a = np.where(np.isfinite(a), a, 0.0)
        a = a.mean(axis=0) if a.ndim == 3 else a
        out[y] = float(a[mask].sum()) * CELL * S / 1e12
    return out


M = masks()
print("--- Fig 17 statistic: runoff anomaly vs 1986-2015 (Gt/yr) ---")
for region, mask in M.items():
    print(f"[{region}]")
    for label, d in PROD.items():
        s = runoff_series(d, mask)
        base = np.mean([v for y, v in s.items() if BASE0 <= y <= BASE1])
        end = np.array([v for y, v in s.items() if END0 <= y <= END1])
        anom_end = end - base
        anom_2100 = s.get(2100, np.nan) - base
        print(f"  {label:13s} baseline {base:7.1f}  "
              f"2091-2100 {anom_end.mean():+7.1f} +/- {anom_end.std():5.1f}  "
              f"2100 {anom_2100:+7.1f}")
