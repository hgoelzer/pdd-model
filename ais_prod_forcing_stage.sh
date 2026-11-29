#!/bin/bash
# HAND-RUN on the Betzy LOGIN NODE (e.g. login-2) — NOT an sbatch job.
#
# VERIFIED 2026-11-29 (job 1838000, node b5201): NS8002K
# /nird/datalake/NS8002K is NOT visible from Betzy COMPUTE nodes
# ("DIR_NOT_VISIBLE"). It IS visible on login-2. So this copy cannot be
# staged from a job; run it in a login-node shell.
#
# The #SBATCH header is intentionally omitted so an accidental
# `sbatch ais_prod_forcing_stage.sh` cannot silently produce an empty tree.
#
# Copies the ORIGINAL submission forcing (CESM2-own-climatology delta,
# anomalies applied to MARv3.14 ERA5 1980-2009) into a separate tree so the
# live ./Forcing (calibration delta, ssp585 only) is untouched.
#
# Usage (login node):
#   bash ais_prod_forcing_stage.sh
# ~8.4 GB; takes several minutes. Verify counts afterwards with
# `bash ais_prod_forcing_stage.sh verify`.

set -o errexit
set -o nounset

SRC=/nird/datalake/NS8002K/heig/PDD-AIS/CMIP/ismip6/CESM2
WORK=/cluster/work/users/heig/pdd/ais_08
DST=$WORK/Forcing_prod
RUNDIR=/cluster/projects/nn5011k/heig/PDD/ais_08/pdd-model

verify() {
    local fail=0 n exp sc v d f
    for d in historical:65 ssp370:86; do
        sc=${d%%:*}; exp=${d##*:}
        for v in pr_ratio tas_anom; do
            n=$(ls "$DST/CESM2/$sc/$v"/*.nc 2>/dev/null | wc -l)
            echo "  $sc/$v: $n (expect $exp)"
            [ "$n" -eq "$exp" ] || fail=1
        done
    done
    for f in pr_ref tas_ref; do
        [ -s "$DST/MARv3.14/${f}_MARv3.14-monthly-ERA5-1980-2009_08000m.nc" ] \
            || { echo "ERROR: missing MARv3.14 ${f} 1980-2009"; fail=1; }
    done
    [ -s "$DST/constant/sftgif_BM3_08000m.nc" ] \
        || { echo "ERROR: missing sftgif_BM3_08000m.nc"; fail=1; }
    [ "$fail" -eq 0 ] || { echo "RESULT: FAILURES"; return 1; }
    echo "RESULT: counts OK"
}

if [ "${1:-copy}" = "verify" ]; then
    verify
    exit $?
fi

echo "== 0. Mount check (login node only) =="
[ -d "$SRC/historical/pr_ratio" ] \
    || { echo "ERROR: NS8002K not visible here - run on a login node"; exit 1; }

echo "== 1. Copy per-year forcing (1950-2014, 2015-2100) =="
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

echo "== 2. Reference climatology + static assets =="
mkdir -p "$DST/MARv3.14" "$DST/constant"
cp -p "$WORK/Forcing/MARv3.14/stale-1980-2009/"*.nc "$DST/MARv3.14/"
cp -p "$WORK/Forcing/constant/"*.nc "$DST/constant/"

echo "== 3. Link into the model dir =="
ln -sfn "$DST" "$RUNDIR/Forcing_prod"
echo "  $RUNDIR/Forcing_prod -> $(readlink "$RUNDIR/Forcing_prod")"

echo "== 4. Verify =="
verify || exit 1
du -sh "$DST"
echo "== DONE: forcing staged to $DST =="
