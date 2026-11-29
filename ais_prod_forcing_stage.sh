#!/bin/bash
#SBATCH --job-name=ais_prod_stage
#SBATCH --account=nn8002k
#SBATCH --qos=preproc
#SBATCH --time=02:00:00
#SBATCH --ntasks=1
#SBATCH --mem-per-cpu=4G
#
# Stage the production forcing for the calibrated AIS rerun.
# Source: the ORIGINAL submission forcing on the NS8002K nird mount
#   (CESM2-own-climatology delta, anomalies applied to MARv3.14 1980-2009).
# Dest:   /cluster/work/users/heig/pdd/ais_08/Forcing_prod/
# The live ais_08/Forcing symlink points at the CALIBRATION delta tree
# (ssp585 only); it is NOT touched by this job.
#
# NS8002K is login-node-only on Betzy, so this must run as a job; the
# 1950-2014 hist + 2015-2100 ssp370 per-year files are filtered out of the
# 1850-2014 Windows.
# Usage: sbatch ais_prod_forcing_stage.sh

set -o errexit
set -o nounset

SRC=/nird/datalake/NS8002K/heig/PDD-AIS/CMIP/ismip6/CESM2
WORK=/cluster/work/users/heig/pdd/ais_08
DST=${WORK}/Forcing_prod

echo "== 1. Source check =="
for d in historical ssp370; do
    npr=$(ls "$SRC/$d/pr_ratio" | wc -l)
    ntas=$(ls "$SRC/$d/tas_anom" | wc -l)
    echo "  $d: pr_ratio $npr, tas_anom $ntas"
    [ "$npr" -eq "$ntas" ] || { echo "ERROR: pr/tas count mismatch in $d"; exit 1; }
done

echo "== 2. Copy per-year forcing (1950-2014, 2015-2100) =="
mkdir -p "$DST/CESM2"/{historical,ssp370}/{pr_ratio,tas_anom}
for v in pr_ratio tas_anom; do
    for y in $(seq 1950 2014); do
        f="$SRC/historical/$v/${v}_Amon_CESM2_historical_r11i1p1f1_${y}_i08000m.nc"
        [ -f "$f" ] || { echo "ERROR: missing $f"; exit 1; }
        cp -p "$f" "$DST/CESM2/historical/$v"/
    done
    for y in $(seq 2015 2100); do
        f="$SRC/ssp370/$v/${v}_Amon_CESM2_ssp370_r11i1p1f1_${y}_i08000m.nc"
        [ -f "$f" ] || { echo "ERROR: missing $f"; exit 1; }
        cp -p "$f" "$DST/CESM2/ssp370/$v"/
    done
done

echo "== 3. Reference climatology (MARv3.14 ERA5 1980-2009) =="
mkdir -p "$DST/MARv3.14"
rsync -a "$WORK/Forcing/MARv3.14/stale-1980-2009/" "$DST/MARv3.14/"

echo "== 4. Constant assets =="
mkdir -p "$DST/constant"
rsync -a "$WORK/Forcing/constant/" "$DST/constant/"

echo "== 5. Verify counts =="
fail=0
for d in historical ssp370; do
    for v in pr_ratio tas_anom; do
        n=$(ls "$DST/CESM2/$d/$v"/*.nc 2>/dev/null | wc -l)
        case "$d" in historical) exp=65 ;; ssp370) exp=86 ;; esac
        echo "  $d/$v: $n (expect $exp)"
        [ "$n" -eq "$exp" ] || fail=1
    done
done
for f in pr_ref tas_ref; do
    [ -s "$DST/MARv3.14/${f}_MARv3.14-monthly-ERA5-1980-2009_08000m.nc" ] \
        || { echo "ERROR: missing MARv3.14 ${f} 1980-2009"; fail=1; }
done
[ -s "$DST/constant/sftgif_BM3_08000m.nc" ] \
    || { echo "ERROR: missing sftgif_BM3_08000m.nc"; fail=1; }

echo "== 6. Link into the model dir =="
RUNDIR=/cluster/projects/nn5011k/heig/PDD/ais_08/pdd-model
ln -sfn "$DST" "$RUNDIR/Forcing_prod"
echo "  $RUNDIR/Forcing_prod -> $(readlink "$RUNDIR/Forcing_prod")"

[ "$fail" -eq 0 ] || { echo "RESULT: FAILURES"; exit 1; }
du -sh "$DST"
echo "== DONE: forcing staged to $DST =="
