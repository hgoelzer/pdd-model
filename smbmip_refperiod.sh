#!/bin/bash
#SBATCH --job-name=smbmip_ref
#SBATCH --account=nn8002k
#SBATCH --qos=preproc
#SBATCH --time=00:30:00
#SBATCH --ntasks=1
#SBATCH --mem-per-cpu=8G
#
# 1986-2014 component integrals for both AIS products, for comparison with
# SMBMIP Fig 1 (integrated SMB) and Fig 11 (component fluxes).
# Usage: sbatch smbmip_refperiod.sh

set -o errexit
set -o nounset

cd /cluster/projects/nn5011k/heig/PDD/ais_08/pdd-model
PY=/cluster/projects/nn11016k/miniforge3/envs/nc/bin/python

$PY smbmip_refperiod.py
