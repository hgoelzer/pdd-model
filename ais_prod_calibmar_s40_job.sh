#!/bin/bash
#SBATCH --job-name=ais_calmar_s40
#SBATCH --account=nn8002k
#SBATCH --qos=preproc
#SBATCH --time=02:00:00
#SBATCH --ntasks=1
#SBATCH --mem-per-cpu=4G
#
# AIS sigma end member LOW (sigma=4.0), DDFs at the calibMAR central:
#   CESM2 historical 1950-2014 + ssp370 2015-2100, 8 km ISMIP6 AIS grid
#   ddfactorsnow=0.00212, ddfactorice=0.00332, sigma=4.0, rainlimit=0.802,
#   pmax=0.3, seasonalcycle=0
# Compared with calibMAR: ONLY sigma changes, so the 2100 acabf difference is
# attributable to the sigma import alone (production-box low bound = top of
# the MAR3 conditional sigma range 3.5-4.0).
# Forcing: ./Forcing_prod  (staged 1950-2100 + MARv3.14 1980-2009).
# Output:  ./output_calibmar_s40 -> work storage output_calibmar_s40
# Usage: sbatch ais_prod_calibmar_s40_job.sh

set -o errexit
set -o nounset

RUNDIR=/cluster/projects/nn5011k/heig/PDD/ais_08/pdd-model
cd "$RUNDIR"
source setenv.sh
PY=/cluster/projects/nn11016k/miniforge3/envs/nc/bin/python

SIGMA_EXPECT=4.0
OUTDIR=output_calibmar_s40
NML_HIST=params_CESM2_historical_anom_ais_08km_calibmar_s40.nml
NML_SSP=params_CESM2_ssp370_anom_ais_08km_calibmar_s40.nml
NML_HIST_VAL=params_CESM2_historical_anom_ais_08km_calibmar_s40_val1yr.nml
NML_SSP_VAL=params_CESM2_ssp370_anom_ais_08km_calibmar_s40_val1yr.nml

echo "== 1. Verify code version and namelists =="
git merge-base --is-ancestor 90c77b8 HEAD \
    || { echo "ERROR: run dir missing commit 90c77b8"; exit 1; }
git log --oneline -1
for nml in "$NML_HIST" "$NML_SSP"; do
    grep -q 'seasonalcycle = 0' "$nml" \
        || { echo "ERROR: $nml lacks seasonalcycle=0"; exit 1; }
    grep -q 'x0 = -3040000.0' "$nml" \
        || { echo "ERROR: $nml lacks AIS grid origin x0"; exit 1; }
    grep -q 'ddfactorsnow = 0.00212' "$nml" \
        || { echo "ERROR: $nml not the calibMAR DDF set"; exit 1; }
    grep -q 'ddfactorice  = 0.00332' "$nml" \
        || { echo "ERROR: $nml not the calibMAR DDF set"; exit 1; }
    grep -q "sigma        = $SIGMA_EXPECT " "$nml" \
        || { echo "ERROR: $nml sigma != $SIGMA_EXPECT"; exit 1; }
    grep -q 'Forcing_prod' "$nml" \
        || { echo "ERROR: $nml not on Forcing_prod"; exit 1; }
done

echo "== 2. Forcing presence check =="
for d in historical:65 ssp370:86; do
    sc=${d%%:*}; exp=${d##*:}
    for v in pr_ratio tas_anom; do
        n=$(ls "Forcing_prod/CESM2/$sc/$v" 2>/dev/null | wc -l)
        echo "  $sc/$v: $n (expect $exp)"
        [ "$n" -eq "$exp" ] \
            || { echo "ERROR: incomplete forcing - run the stage job"; exit 1; }
    done
done

echo "== 3. Build serial driver =="
# NB: build in the shared rundir. Submit SERIALISED
# (--dependency=afterany:<prev>) - two jobs here race on
# obj/*.mod and one dies with "Cannot rename ncio.mod0".
make clean
make gpdd_monthly_inout

echo "== 4. Pre-flight 1-yr runs (hist 1950, ssp370 2015) =="
rm -rf output_val1yr_s40
mkdir -p output_val1yr_s40
./gpdd_monthly_inout.x "$NML_HIST_VAL" > log_val_hist.txt 2>&1
./gpdd_monthly_inout.x "$NML_SSP_VAL" > log_val_ssp.txt 2>&1
echo "== 5. Pre-flight gate =="
cat > check_preflight.py <<'PYEOF'
import sys
import netCDF4 as nc

AREA = 761 * 761 * 64e6
SEC = 31556926.0

def gt(path, var):
    with nc.Dataset(path) as d:
        return d.variables[var][:].mean().item() * AREA * SEC / 1e12

fails = 0

# Grid metadata (epsg:3031, origin -3040000) in both periods
for f in ["output_val1yr_s40/acabf_AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1_1950.nc",
          "output_val1yr_s40/acabf_AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1_2015.nc"]:
    with nc.Dataset(f) as d:
        x = d.variables["x"][:]
        y = d.variables["y"][:]
        gi = getattr(d, "grid_information", "MISSING")
        ok = abs(x[0] + 3040000) < 1 and abs(y[0] + 3040000) < 1 and "3031" in gi
        print(f"{f.split('/')[-1]}: x {x[0]:.0f}..{x[-1]:.0f} "
              f"y {y[0]:.0f}..{y[-1]:.0f} {gi} {'OK' if ok else 'FAIL'}")
        if not ok:
            fails += 1

# SMB closure in both pre-flights; pr must reproduce the accepted rerun2026-11
# (Nov rerun). Compared against that output, not a hardcoded constant: the
# pdais memory-bank "2696.6" figure is a different product/year.
OLDOUT = "/cluster/work/users/heig/pdd/ais_08/output"
for root, yr in [("AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1", 1950),
                 ("AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1", 2015)]:
    acabf = gt(f"output_val1yr_s40/acabf_{root}_{yr}.nc", "acabf")
    mrro = gt(f"output_val1yr_s40/mrro_{root}_{yr}.nc", "mrro")
    pr = gt(f"output_val1yr_s40/pr_{root}_{yr}.nc", "pr")
    prsn = gt(f"output_val1yr_s40/prsn_{root}_{yr}.nc", "prsn")
    prra = gt(f"output_val1yr_s40/prra_{root}_{yr}.nc", "prra")
    err = abs(acabf + mrro - pr)
    print(f"{yr} closure |acabf+mrro-pr| = {err:.2e} Gt/yr; "
          f"pr {pr:.2f} = prsn {prsn:.2f} + prra {prra:.2f}; "
          f"acabf {acabf:.2f} mrro {mrro:.2f}")
    if err > 1e-3:
        fails += 1
    try:
        old = gt(f"{OLDOUT}/pr_{root}_{yr}.nc", "pr")
    except OSError:
        print(f"FAIL pr gate {yr}: accepted rerun output not found")
        fails += 1
    else:
        ok = abs(pr - old) <= 0.01
        print(f"{yr} pr vs accepted rerun {old:.2f} {'OK' if ok else 'FAIL'}")
        if not ok:
            fails += 1

sys.exit(1 if fails else 0)
PYEOF
$PY check_preflight.py

echo "== 6. Full runs (output to ./output_calibmar_s40) =="
WORK=/cluster/work/users/heig/pdd/ais_08/output_calibmar_s40
mkdir -p "$WORK"
ln -sfn "$WORK" output_calibmar_s40
OUTTGT=$(readlink -f output_calibmar_s40)
[ "$OUTTGT" = "$WORK" ] || { echo "ERROR: output target $OUTTGT"; exit 1; }
rm -f "$OUTTGT"/*.nc
./gpdd_monthly_inout.x "$NML_HIST" > log_full_hist.txt 2>&1
echo "historical 1950-2014 done"
./gpdd_monthly_inout.x "$NML_SSP" > log_full_ssp.txt 2>&1
echo "ssp370 2015-2100 done"

echo "== 7. Verification of full output =="
cat > check_rerun.py <<'PYEOF'
import glob
import sys
import netCDF4 as nc

AREA = 761 * 761 * 64e6
SEC = 31556926.0
# 9 output variables (outputvars=0): acabf mrro pdd pr prra prsn rfr
# snicefreez tas. 65 yr historical, 86 yr ssp370.
ROOTS = [("Historical", "AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1", 1950, 2014, 585),
         ("SSP370", "AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1", 2015, 2100, 774)]

def gt(path, var):
    with nc.Dataset(path) as d:
        return d.variables[var][:].mean().item() * AREA * SEC / 1e12

fails = []
for tag, root, y0, y1, nexp in ROOTS:
    fs = glob.glob(f"output_calibmar_s40/*_{root}_*.nc")
    if len(fs) != nexp:
        fails.append(f"{tag} file count {len(fs)} != {nexp}")
        print(f"FAIL {tag}: {len(fs)} files, expected {nexp}")
        continue
    print(f"{tag}: {len(fs)} files OK")
    for y in range(y0, y1 + 1):
        acabf = gt(f"output_calibmar_s40/acabf_{root}_{y}.nc", "acabf")
        mrro = gt(f"output_calibmar_s40/mrro_{root}_{y}.nc", "mrro")
        pr = gt(f"output_calibmar_s40/pr_{root}_{y}.nc", "pr")
        err = abs(acabf + mrro - pr)
        if err > 1e-3:
            fails.append(f"{tag} {y} closure {err:.2e}")
        if y == y0 or y == y1 or (y - y0) % 10 == 0:
            print(f"  {y}  pr {pr:8.1f}  acabf {acabf:8.1f}  mrro {mrro:8.1f} Gt/yr")
    for y in (y0, y1):
        with nc.Dataset(f"output_calibmar_s40/acabf_{root}_{y}.nc") as d:
            x = d.variables["x"][:]
            yax = d.variables["y"][:]
            gi = getattr(d, "grid_information", "MISSING")
            if not (abs(x[0] + 3040000) < 1 and abs(yax[0] + 3040000) < 1
                    and "3031" in gi):
                fails.append(f"{tag} {y} grid metadata")
                print(f"FAIL {tag} {y} grid: {x[0]:.0f} {yax[0]:.0f} {gi}")

# Physics-independent gate: pr must reproduce the accepted rerun2026-11.
# Compared against /cluster/work/users/heig/pdd/ais_08/output/ (the Nov rerun),
# NOT a hardcoded constant: the pdais-memory-bank "2696.6" figure refers to a
# different product/year and does not apply here.
GATES = [
    ("AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1", 1950),
    ("AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1", 2015),
]
OLDOUT = "/cluster/work/users/heig/pdd/ais_08/output"
for root, yr in GATES:
    try:
        old = gt(f"{OLDOUT}/pr_{root}_{yr}.nc", "pr")
    except OSError:
        print(f"SKIP pr gate {yr}: accepted rerun not available")
        continue
    new = gt(f"output_calibmar_s40/pr_{root}_{yr}.nc", "pr")
    ok = abs(new - old) <= 0.01
    print(f"{yr} pr {new:.2f} vs accepted rerun {old:.2f} "
          f"{'OK' if ok else 'FAIL'}")
    if not ok:
        fails.append(f"{yr} pr gate")

if fails:
    print("RESULT: FAILURES:")
    for f in fails:
        print(f"  {f}")
    sys.exit(1)
print("RESULT: ALL CHECKS PASSED")
PYEOF
$PY check_rerun.py

echo "== DONE =="

