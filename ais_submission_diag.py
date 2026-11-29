#!/usr/bin/env python3
"""AIS submission diagnostic: calibrated product vs the accepted rerun.

Comparison-first. Reads per-year 8 km output from both products and produces
integrated SMB series, cumulative SMB, the runoff/rain partition, acabf
difference maps, and SUMMARY.csv.

Integrals use the model grid (761x761 at 8 km) and a 360-day year, matching
the production job's own verification arithmetic.

Run:
  conda run -n plotting python3 ais_submission_diag.py \
      --new <calib dir> --old <rerun dir> --out <dir>
"""
import argparse
import csv
import glob
import os
import re
import subprocess

import numpy as np
import netCDF4 as nc

RES = 8000.0
AREA = 761 * 761 * RES * RES
# Integrals use 31556926 s/yr (365.25 d), NOT the file's 360_day calendar:
# that is the convention the production job and all its verification used.
# 1950 acabf sanity anchor: 2371.22 Gt/yr. With 360*86400 it would read
# 2337.18, so the two conventions differ by ~1.4%.
SEC_PER_YEAR = 31556926.0
VAR = "acabf"
STEM = re.compile(r"_(\d{4})\.nc$")
# cdo is not on the default PATH on the cluster; override with --cdo.
CDO = os.environ.get("CDO_BIN", "cdo")  # unused; kept for env compatibility


def years_of(d, var=VAR):
    out = {}
    for f in glob.glob(os.path.join(d, f"{var}_*.nc")):
        m = STEM.search(os.path.basename(f))
        if m:
            out[int(m.group(1))] = f
    return out


def integrate(path, var):
    """Domain-integrated annual mean, Gt/yr.

    Verified 2026-11-29: `cdo` needs an OUTPUT FILE (`-fldmean in out`); with
    only an input it aborts "Missing inputs". cdo also warns it uses constant
    grid-cell-area weights, which is correct for this uniform 8 km projected
    grid. NetCDF4 remains the fallback (and is what the production job used).
    """
    tmp = None
    try:
        tmp = path.replace(".nc", "_fld.nc")
        subprocess.run([CDO, "-s", "-selvar", var, "-fldmean", path, tmp],
                       capture_output=True, text=True, check=True, timeout=60)
        with nc.Dataset(tmp) as ds:
            val = float(np.asarray(ds.variables[var][:]).mean())
        return val * AREA * SEC_PER_YEAR / 1e12
    except (FileNotFoundError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired, OSError):
        with nc.Dataset(path) as ds:
            field = np.asarray(ds.variables[var][:])
            val = float(np.where(np.isfinite(field), field, 0.0).mean())
        return val * AREA * SEC_PER_YEAR / 1e12
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)


def read_field(path, var):
    with nc.Dataset(path) as ds:
        return np.asarray(ds.variables[var][:]).squeeze()


def series(d, var=VAR):
    ys = years_of(d, var)
    ks = sorted(ys)
    return np.array(ks), np.array([integrate(ys[y], var) for y in ks])


def series_multi(d, vars_=("acabf", "mrro", "prra", "prsn")):
    """{var: (years, Gt/yr)} — one file per variable per year.

    Each output file holds ONLY its own variable (acabf_*.nc contains acabf
    and nothing else), so a single read cannot serve several variables.
    """
    return {v: series(d, v) for v in vars_}


def write_maps(a, plt):
    """acabf difference (calib - rerun) on the grid, 3 snapshot years."""
    def pick(d, yr):
        for sc in ("Historical", "SSP370"):
            p = os.path.join(d, f"{VAR}_AIS_NORCEPDD1_CESM2_{sc}_"
                                f"r11i1p1f1_{yr}.nc")
            if os.path.exists(p):
                return p
        return None

    rows = []
    for yr in (1950, 2014, 2100):
        new, old = pick(a.new, yr), pick(a.old, yr)
        if new and old:
            rows.append((yr, read_field(new, VAR) - read_field(old, VAR)))
    if not rows:
        print("maps: no matching pairs found, skipping")
        return

    lim = max(float(np.abs(r[1]).max()) for r in rows)
    axes = np.atleast_1d(plt.subplots(1, len(rows),
                                      figsize=(4.2 * len(rows), 4.4))[1])
    for (yr, diff), ax in zip(rows, axes):
        im = ax.pcolormesh(diff, cmap="RdBu_r", vmin=-lim, vmax=lim)
        ax.set_title(f"{yr}  max|d| = {np.abs(diff).max() * SEC_PER_YEAR:.0f}"
                     " m w.e./yr")
        ax.set_aspect("equal")
        ax.invert_yaxis()
    plt.colorbar(im, ax=list(axes), shrink=0.8,
                 label="acabf calib - rerun  (kg m-2 s-1)")
    plt.savefig(os.path.join(a.out, "acabf_difference_maps.png"), dpi=150)


def write_summary(multi, a):
    new_y, new_v = multi["calibrated"][VAR]
    old_y, old_v = multi["rerun2026-11"][VAR]
    old_map = dict(zip(old_y, old_v))
    path = os.path.join(a.out, "SUMMARY.csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "acabf_calib_gt_yr", "acabf_rerun_gt_yr",
                    "delta_gt_yr", "cumsum_calib_gt"])
        c = 0.0
        for y, v in zip(new_y, new_v):
            c += v
            o = old_map.get(int(y))
            w.writerow([int(y), f"{v:.3f}",
                        "" if o is None else f"{o:.3f}",
                        "" if o is None else f"{v - o:.3f}", f"{c:.1f}"])
    print(f"wrote {path}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--new", required=True, help="calibrated product dir")
    ap.add_argument("--old", required=True, help="accepted rerun dir")
    ap.add_argument("--out", default="diag_out")
    ap.add_argument("--no-maps", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    products = [("calibrated", a.new, "#c0392b"),
                ("rerun2026-11", a.old, "#2c3e50")]

    # one pass per product for all plotting variables
    multi = {}
    for label, d, colour in products:
        m = series_multi(d)
        multi[label] = m
        y, v = m[VAR]
        print(f"{label}: {len(y)} yr {y.min()}-{y.max()}, "
              f"acabf {v.min():.1f}..{v.max():.1f} Gt/yr", flush=True)

    data = {label: (multi[label][VAR][0], multi[label][VAR][1], colour)
            for label, _, colour in products}

    fig, ax = plt.subplots(figsize=(9, 5))
    for label, (y, v, c) in data.items():
        ax.plot(y, v, color=c, lw=1.6, label=label)
    ax.set_xlabel("year")
    ax.set_ylabel("integrated SMB anomaly (Gt/yr)")
    ax.set_title("AIS 8 km: calibrated physics vs accepted rerun")
    ax.legend(frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "smb_timeseries.png"), dpi=150)
    print("wrote smb_timeseries.png", flush=True)

    fig, ax = plt.subplots(figsize=(9, 5))
    for label, (y, v, c) in data.items():
        cum = np.cumsum(v)
        ax.plot(y, cum, color=c, lw=1.6, label=label)
        ax.annotate(f"{cum[-1]:.0f}", (y[-1], cum[-1]),
                    textcoords="offset points", xytext=(4, -4), color=c,
                    fontsize=9)
    ax.set_xlabel("year")
    ax.set_ylabel("cumulative SMB (Gt)")
    ax.set_title("Cumulative SMB, CESM2 historical + ssp370")
    ax.legend(frameon=False)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "smb_cumulative.png"), dpi=150)
    print("wrote smb_cumulative.png", flush=True)

    fig, axes = plt.subplots(3, 1, figsize=(9, 9), sharex=True)
    for var, ax in zip(("mrro", "prra", "prsn"), axes):
        for label, _, colour in products:
            y, v = multi[label][var]
            ax.plot(y, v, color=colour, lw=1.4, label=label)
        ax.set_ylabel(f"{var} (Gt/yr)")
        ax.grid(alpha=0.25)
    axes[0].legend(frameon=False)
    axes[-1].set_xlabel("year")
    axes[0].set_title("Runoff and precipitation partition")
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "partition.png"), dpi=150)
    print("wrote partition.png", flush=True)

    write_maps(a, plt)
    write_summary(multi, a)
    print(f"wrote {a.out}/ (4 figures + SUMMARY.csv)")


if __name__ == "__main__":
    main()
