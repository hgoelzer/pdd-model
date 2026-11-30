#!/usr/bin/env python3
"""Extract spatially integrated scalar time series, once per product.

Writes one netCDF file per product to the cache directory. Each variable is
stored with dims (region, year):

    region: full, grounded, shelf        (CISM geometry masks)
    year:   1950..2100 (per product availability)

Flux variables (acabf pr mrro prra prsn) are integrated to Gt/yr; tas is an
area mean over the region, not an integral.

The original submission stores mrro as MELT ONLY (closed as
acabf = pr - mrro - prra); the 2026 reruns store mrro = melt + rain
(closed as acabf = pr - mrro). prra is added for the submission so the cached
mrro is TOTAL runoff and comparable across products. Recorded in the global
attribute mrro_convention.

Usage (bet login node, env nc):
    python3 smbmip_cache.py                 # build any missing caches
    python3 smbmip_cache.py --force         # rebuild all
    python3 smbmip_cache.py --label submission
"""
import argparse
import glob
import os
import time

import numpy as np
import netCDF4 as nc

CELL = 8000.0 ** 2
S = 31556926.0
WORK = "/cluster/work/users/heig/pdd/ais_08/"
NRD = ("/nird/datalake/NS8002K/heig/PDD-AIS/Output/ais_08/"
       "output_08000m/")
GEO = WORK + "constant/BMA3_CISM3_sm6_v4_08000m.nc"
CACHE = WORK + "series_cache/"

PRODUCTS = {"calibMAR2026-11": WORK + "output_calibmar",
            "calib2026-11": WORK + "output_calib",
            "rerun2026-11": WORK + "output",
            "submission": NRD}
MELT_ONLY_MRRO = {"submission"}
FLUX = ("acabf", "pr", "mrro", "prra", "prsn")
UNITS = {"acabf": "Gt yr-1", "pr": "Gt yr-1", "mrro": "Gt yr-1",
         "prra": "Gt yr-1", "prsn": "Gt yr-1", "tas": "degC"}
REGIONS = ("full", "grounded", "shelf")


def masks():
    with nc.Dataset(GEO) as g:
        gm = np.asarray(g.variables["grounded_mask"][:]).squeeze() > 0
        fm = np.asarray(g.variables["floating_mask"][:]).squeeze() > 0
    return {"full": gm | fm, "grounded": gm, "shelf": fm}


def year_file(d, var, y):
    sub = "Historical" if y < 2015 else "SSP370"
    for cand in (os.path.join(d, f"{var}_*_{y}.nc"),
                 os.path.join(d, sub, f"{var}_*_{y}.nc")):
        hits = glob.glob(cand)
        if hits:
            return hits[0]
    return None


def read_year(d, var, y, tries=5):
    """Read one variable for one year.

    NIRD reads intermittently raise 'NetCDF: HDF error' under concurrent
    access, so retry with a short back-off before giving up.
    """
    f = year_file(d, var, y)
    if f is None:
        return None
    for k in range(tries):
        try:
            with nc.Dataset(f) as ds:
                a = np.asarray(ds.variables[var][:])
            a = np.where(np.isfinite(a), a, 0.0)
            return a.mean(axis=0) if a.ndim == 3 else a
        except (RuntimeError, OSError) as e:
            if k == tries - 1:
                raise RuntimeError(f"{f}: {e}") from e
            time.sleep(1.5 * (k + 1))
    return None


def _add_years(years, d):
    names = os.listdir(d) if os.path.isdir(d) else []
    for fn in names:
        if fn.endswith(".nc"):
            try:
                years.add(int(fn.rsplit("_", 1)[1].split(".")[0]))
            except (IndexError, ValueError):
                pass


def available_years(d):
    years = set()
    _add_years(years, d)
    for sub in ("Historical", "SSP370"):
        _add_years(years, os.path.join(d, sub))
    return sorted(years)


MASK_CACHE = None


def _masks_for_worker():
    global MASK_CACHE
    if MASK_CACHE is None:
        MASK_CACHE = masks()
    return MASK_CACHE


def safe_read(d, var, y):
    try:
        return read_year(d, var, y)
    except RuntimeError as e:
        print(f"  WARN {var} {y}: {e}", flush=True)
        return None


def year_row(label, d, y):
    """All scalars for one year: {var: {region: value}}."""
    m = _masks_for_worker()
    fluxes = {v: safe_read(d, v, y) for v in FLUX}
    if fluxes["mrro"] is not None and label in MELT_ONLY_MRRO:
        rain = safe_read(d, "prra", y)
        if rain is not None:
            fluxes["mrro"] = fluxes["mrro"] + rain
    tas = safe_read(d, "tas", y)
    row = {}
    for v, a in fluxes.items():
        row[v] = {r: np.nan if a is None else
                  float(a[m[r]].sum()) * CELL * S / 1e12 for r in REGIONS}
    row["tas"] = {r: np.nan if tas is None else
                  float(tas[m[r]].mean()) for r in REGIONS}
    return y, row


def extract(label, d, out, workers=8):
    years = available_years(d)
    if not years:
        raise SystemExit(f"{label}: no netCDF files under {d}")
    print(f"[{label}] {len(years)} years {years[0]}..{years[-1]} "
          f"({workers} workers)", flush=True)

    from multiprocessing import Pool
    with Pool(workers) as pool:
        rows = pool.starmap(year_row, [(label, d, y) for y in years])
    rows.sort()

    data = {v: {r: [] for r in REGIONS} for v in list(FLUX) + ["tas"]}
    for _, row in rows:
        for v in data:
            for r in REGIONS:
                data[v][r].append(row[v][r])

    os.makedirs(os.path.dirname(out), exist_ok=True)
    tmp = out + ".tmp"
    with nc.Dataset(tmp, "w") as ds:
        ds.createDimension("region", len(REGIONS))
        ds.createDimension("year", len(years))
        ds.setncattr("source_dir", d)
        ds.setncattr("product", label)
        ds.setncattr("grid", "8 km ISMIP6 AIS, epsg:3031")
        ds.setncattr("masks", "BMA3_CISM3_sm6_v4_08000m "
                              "(grounded 188380 + shelf 23664 = 212044)")
        ds.setncattr("integration",
                     "sum over mask * %g m2 * %g s / 1e12" % (CELL, S))
        ds.setncattr("mrro_convention",
                     "melt-only source + prra added (total runoff)"
                     if label in MELT_ONLY_MRRO
                     else "melt + rain, as written by the model")
        rc = ds.createVariable("region", "S1", ("region",))
        rc[:] = np.array(list(REGIONS), dtype="S1")
        yv = ds.createVariable("year", "i4", ("year",))
        yv[:] = np.array(years)
        yv.units = "calendar year"
        for v, per in data.items():
            var = ds.createVariable(v, "f8", ("region", "year"))
            var[:] = np.array([per[r] for r in REGIONS])
            var.units = UNITS[v]
            var.long_name = ("area mean over region" if v == "tas"
                             else "integrated over region")
    os.replace(tmp, out)
    print(f"wrote {out}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", choices=sorted(PRODUCTS))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out-dir", default=CACHE)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    labels = [a.label] if a.label else list(PRODUCTS)
    for label in labels:
        out = os.path.join(a.out_dir, f"{label}_integrated_08000m.nc")
        if os.path.exists(out) and not a.force:
            print(f"[{label}] cached, skip ({out})", flush=True)
            continue
        extract(label, PRODUCTS[label], out, workers=a.workers)


if __name__ == "__main__":
    main()
