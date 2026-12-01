#!/bin/bash
# HAND-RUN on the Betzy LOGIN NODE (e.g. login-2) — NOT an sbatch job.
#
# VERIFIED 2026-11-29 (job 1838000, node b5201): NS8002K is NOT visible from
# Betzy COMPUTE nodes, so an rsync to NIRD must run on a login node.
# (This also corrects the old ais_archive_job.sh header claim that the mount
# was reachable from compute nodes.)
#
# Archives the calibMAR DDFs with sigma=4.0 (sigma end member) to a NEW NIRD dir; the
# original taj-era archive output_08000m/ and the default-physics rerun
# output_08000m_rerun2026-11/ and the m=0.80 output_08000m_calib2026-11/
# are untouched.
#   src: /cluster/work/users/heig/pdd/ais_08/output_calibmar_s40/  (1359 files, 9 vars)
#   dst: /nird/datalake/NS8002K/heig/PDD-AIS/Output/ais_08/output_08000m_calibMAR2026-11_s40/
#
# Usage (login node):
#   bash ais_archive_calibmar_s40.sh
# Check-only: `bash ais_archive_calibmar_s40.sh verify`

set -o errexit
set -o nounset

SRC=/cluster/work/users/heig/pdd/ais_08/output_calibmar_s40
DST=/nird/datalake/NS8002K/heig/PDD-AIS/Output/ais_08/output_08000m_calibMAR2026-11_s40

verify() {
    local n
    n=$(ls "$DST"/*.nc 2>/dev/null | wc -l)
    echo "  destination .nc files: $n (expect 1359)"
    [ "$n" -eq 1359 ] || { echo "RESULT: FAILURES"; return 1; }
    echo "RESULT: counts OK"
}

if [ "${1:-copy}" = "verify" ]; then
    verify
    exit $?
fi

echo "== 0. Mount check (login node only) =="
[ -d /nird/datalake/NS8002K/heig/PDD-AIS/Output ] \
    || { echo "ERROR: NS8002K not visible here - run on a login node"; exit 1; }

echo "== 1. Source check =="
NSRC=$(ls "$SRC"/*.nc 2>/dev/null | wc -l)
echo "  source .nc files: $NSRC (expect 1359)"
[ "$NSRC" -eq 1359 ] || { echo "ERROR: unexpected source count"; exit 1; }

echo "== 2. Copy =="
mkdir -p "$DST"
rsync -a --info=progress2 "$SRC"/ "$DST"/ | tail -2

echo "== 3. Verify =="
verify || exit 1
du -sh "$DST"
cmp "$SRC/acabf_AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1_1950.nc" \
    "$DST/acabf_AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1_1950.nc" \
    && echo "  spot-check acabf 1950: identical" \
    || { echo "ERROR: spot-check failed"; exit 1; }
cmp "$SRC/mrro_AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1_2100.nc" \
    "$DST/mrro_AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1_2100.nc" \
    && echo "  spot-check mrro 2100: identical" \
    || { echo "ERROR: spot-check failed"; exit 1; }

echo "== DONE: calibrated rerun archived to $DST =="
