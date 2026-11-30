#!/usr/bin/env python3
"""Fig 17 equivalent: runoff anomalies vs 1986-2015, grounded and shelf.

Reproduces the SMBMIP Fig 17 statistic for each AIS product:
  - annual runoff (mrro) integrated over grounded / floating ice
  - anomaly relative to the 1986-2015 baseline mean
  - 2091-2100 mean and +/- 1 sigma (the right-hand bars in the figure)

Reads the scalar cache (smbmip_cache.py). Cached mrro is TOTAL runoff for
every product, so the original submission is comparable.
"""
import numpy as np

from smbmip_fig_compare import PROD, series

BASE0, BASE1 = 1986, 2015
END0, END1 = 2091, 2100
REGIONS = ("grounded", "shelf")

print("--- Fig 17 statistic: runoff anomaly vs 1986-2015 (Gt/yr) ---")
for region in REGIONS:
    print(f"[{region}]")
    for label in PROD:
        s = series(label, "mrro", region)
        base = np.nanmean([v for y, v in s.items() if BASE0 <= y <= BASE1])
        end = np.array([v for y, v in s.items() if END0 <= y <= END1]) - base
        anom_2100 = s.get(2100, np.nan) - base
        print(f"  {label:15s} baseline {base:7.1f}  "
              f"2091-2100 {np.nanmean(end):+7.1f} +/- {np.nanstd(end):5.1f}  "
              f"2100 {anom_2100:+7.1f}")

