#!/usr/bin/env python3
"""1986-2014 component integrals for both AIS products.

The numbers that would enter SMBMIP Fig 1 (integrated SMB) and Fig 11
(component mass fluxes: precipitation, runoff, sublimation).
"""
import glob
import os

import numpy as np
import netCDF4 as nc

A = 761 * 761 * 64e6
S = 31556926.0
Y0, Y1 = 1986, 2014
PROD = {"calib2026-11": "/cluster/work/users/heig/pdd/ais_08/output_calib",
        "rerun2026-11": "/cluster/work/users/heig/pdd/ais_08/output"}
VARS = ("acabf", "pr", "mrro", "prra", "prsn", "rfr")

res = {}
for label, d in PROD.items():
    res[label] = {}
    for var in VARS:
        p = {}
        for f in glob.glob(os.path.join(d, f"{var}_*.nc")):
            try:
                y = int(os.path.basename(f).rsplit("_", 1)[1].split(".")[0])
            except ValueError:
                continue
            if Y0 <= y <= Y1:
                p[y] = f
        v = []
        for _, f in sorted(p.items()):
            with nc.Dataset(f) as ds:
                a = np.asarray(ds.variables[var][:])
                v.append(float(np.where(np.isfinite(a), a, 0.0).mean())
                         * A * S / 1e12)
        res[label][var] = np.array(v)
        print(f"{label:13s} {var:6s} mean {res[label][var].mean():8.1f} "
              f"sd {res[label][var].std():5.1f} n {res[label][var].size}")

print("--- comparison vs the first submission (SMBMIP figures) ---")
c, r = res["calib2026-11"], res["rerun2026-11"]
for var in VARS:
    print(f"  {var:6s} calib {c[var].mean():8.1f}  rerun "
          f"{r[var].mean():8.1f}  delta {c[var].mean() - r[var].mean():+7.1f}")
# SMB closure per product, and the derived sublimation term used in Fig 11
for label, x in (("calib2026-11", c), ("rerun2026-11", r)):
    sbl = x["pr"].mean() - x["mrro"].mean() - x["acabf"].mean() - \
        x["prra"].mean()
    print(f"  {label}: closure resid "
          f"{np.abs(x['acabf'] + x['mrro'] + x['prra'] - x['pr']).mean():.2e}"
          f" sbl(derived) {sbl:.1f}")
