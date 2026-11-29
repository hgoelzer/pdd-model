#!/bin/bash
#SBATCH --job-name=nird_mount_probe
#SBATCH --account=nn8002k
#SBATCH --qos=preproc
#SBATCH --time=00:05:00
#SBATCH --ntasks=1
#SBATCH --mem-per-cpu=2G
#
# Read-only probe: is NS8002K visible from a Betzy COMPUTE node?
# (Memory notes conflict: projectbrief says login-node-only, ais_archive_job
# says mounted. Settle it before the staging job depends on it.)
# Usage: sbatch nird_mount_probe.sh

set -o nounset

P=/nird/datalake/NS8002K/heig/PDD-AIS/CMIP/ismip6/CESM2/historical/pr_ratio
F=pr_ratio_Amon_CESM2_historical_r11i1p1f1_1950_i08000m.nc

echo "host=$(hostname)"
if [ -d "$P" ]; then
    echo "DIR_VISIBLE"
    echo "files=$(ls "$P" | wc -l)"
    ls -l "$P/$F" 2>&1 | tail -1
    if head -c 64 "$P/$F" > /dev/null 2>&1; then
        echo "READ_OK"
    else
        echo "READ_FAIL"
    fi
else
    echo "DIR_NOT_VISIBLE"
fi
