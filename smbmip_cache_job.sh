#!/bin/bash
#SBATCH --job-name=smbmip_cache
#SBATCH --account=nn8002k
#SBATCH --qos=preproc
#SBATCH --time=01:00:00
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem-per-cpu=4G
#
# Build the scalar time-series cache for every AIS product: one netCDF per
# product in $USERWORK/pdd/ais_08/series_cache/, holding spatially integrated
# fluxes (full / grounded / shelf) for each variable and year.
#
# Reads only work storage for the three 2026 products; the original
# submission lives on NIRD, which is NOT visible from compute nodes -- so
# that label must be run on a login node instead (see the README note in
# smbmip_cache.py). Run with --label to restrict the products.
#
# Usage: sbatch smbmip_cache_job.sh
#        sbatch smbmip_cache_job.sh --label rerun2026-11

set -o errexit
set -o nounset

RUNDIR=/cluster/projects/nn5011k/heig/PDD/ais_08/pdd-model
cd "$RUNDIR"
source setenv.sh
PY=/cluster/projects/nn11016k/miniforge3/envs/nc/bin/python

echo "== host $(hostname) $(date -Is) =="
echo "== workers ${SLURM_CPUS_PER_TASK} =="

"$PY" -u smbmip_cache.py --workers "${SLURM_CPUS_PER_TASK}" "$@"

echo "== done $(date -Is) =="
ls -l "$USERWORK/pdd/ais_08/series_cache/"
