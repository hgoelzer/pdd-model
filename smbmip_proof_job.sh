#!/bin/bash
#SBATCH --job-name=smbmip_proof
#SBATCH --account=nn8002k
#SBATCH --qos=preproc
#SBATCH --time=01:00:00
#SBATCH --ntasks=1
#SBATCH --mem-per-cpu=8G
#
# Reproduction proof for the two bare-bone SMBMIP source archives.
# For each ice sheet: build gpdd_monthly_inout.x from the stripped tree,
# run the first few years, and compare every produced file byte-for-byte
# (md5) against the archived production output.
#
# Inputs are NOT copied: Forcing/ and Forcing_prod/ are symlinks into the
# existing production clones, where the namelists' relative paths resolve.
# Proof runs use nt=3 (1950-1952) and a separate ./output_proof directory,
# so no archived output can be touched.
#
# Usage: sbatch smbmip_proof_job.sh

set -o errexit
set -o nounset

PROOF=/cluster/work/users/heig/pdd/prove_smbmip
GRIS_PROD=/cluster/projects/nn5011k/heig/PDD/gris_01/pdd-model
AIS_PROD=/cluster/projects/nn5011k/heig/PDD/ais_08/pdd-model
GRIS_OUT=/cluster/work/users/heig/pdd/gris_01/output_ismip7
AIS_OUT=/cluster/work/users/heig/pdd/ais_08/output_calibmar_s40
EXPECT_BIN=990ed2a43fae1bb675a1e914b4d21125

echo "== Setup: proof namelists (nt=3, outpathname ./output_proof) =="
echo "PWD: $PWD"

# ---------------------------------------------------------------- GrIS
cd "$PROOF/pdd-model-smbmip-gris"
ln -sfn "$GRIS_PROD/Forcing" Forcing
[ -r Forcing/CESM2/historical/pr_ratio/pr_ratio_Amon_CESM2_historical_r11i1p1f1_1950_i01000m.nc ] \
    || { echo "ERROR: GrIS forcing not readable"; exit 1; }

rm -rf obj/*.o obj/*.mod output_proof
mkdir -p output_proof
for per in historical ssp370; do
    sed -e 's/^\(  nt  *= *\)[0-9][0-9]*$/\13/' \
        -e 's#^\(  outpathname = \).*$#\1"./output_proof"#' \
        "params_CESM2_${per}_anom_01km_ismip7.nml" \
        > "params_CESM2_${per}_anom_01km_ismip7_proof.nml"
    grep -qE '^  nt           = 3$' "params_CESM2_${per}_anom_01km_ismip7_proof.nml" \
        || { echo "ERROR: nt edit failed for $per"; exit 1; }
    grep -q 'outpathname = "./output_proof"' "params_CESM2_${per}_anom_01km_ismip7_proof.nml" \
        || { echo "ERROR: outpathname edit failed for $per"; exit 1; }
done

echo "== GrIS build =="
source setenv.sh
make clean
make gpdd_monthly_inout
BIN=$(md5sum gpdd_monthly_inout.x | awk '{print $1}')
echo "GrIS binary md5: $BIN"
[ "$BIN" = "$EXPECT_BIN" ] \
    || { echo "ERROR: GrIS binary md5 != production $EXPECT_BIN"; exit 1; }

echo "== GrIS run (1950-1952, ssp370 2015-2017) =="
./gpdd_monthly_inout.x params_CESM2_historical_anom_01km_ismip7_proof.nml
./gpdd_monthly_inout.x params_CESM2_ssp370_anom_01km_ismip7_proof.nml
ls output_proof | wc -l

echo "== GrIS compare vs archived production =="
declare -i n_ok=0 n_bad=0
for f in output_proof/*.nc; do
    b=$(basename "$f")
    case "$b" in
        *Historical_*) prod="$GRIS_OUT/Historical/$b" ;;
        *SSP370_*)     prod="$GRIS_OUT/SSP370/$b" ;;
        *) echo "UNKNOWN PERIOD: $b"; n_bad+=1; continue ;;
    esac
    if [ ! -r "$prod" ]; then
        echo "MISSING PROD: $prod"; n_bad+=1; continue
    fi
    if cmp -s "$f" "$prod"; then
        n_ok+=1
    else
        echo "DIFFERS: $b"
        echo "  proof $(md5sum "$f" | awk '{print $1}')"
        echo "  prod  $(md5sum "$prod" | awk '{print $1}')"
        n_bad+=1
    fi
done
echo "GRIS RESULT: identical $n_ok, differing/missing $n_bad"

# ----------------------------------------------------------------- AIS
cd "$PROOF/pdd-model-smbmip-ais"
ln -sfn "$AIS_PROD/Forcing_prod" Forcing_prod
[ -r Forcing_prod/CESM2/historical/pr_ratio/pr_ratio_Amon_CESM2_historical_r11i1p1f1_1950_i08000m.nc ] \
    || { echo "ERROR: AIS forcing not readable"; exit 1; }

rm -rf obj/*.o obj/*.mod output_proof
mkdir -p output_proof
GCM_ROOT_HIST=AIS_NORCEPDD1_CESM2_Historical_r11i1p1f1
GCM_ROOT_SSP=AIS_NORCEPDD1_CESM2_SSP370_r11i1p1f1
for per in historical ssp370; do
    sed -e 's/^\(  nt  *= *\)[0-9][0-9]*$/\13/' \
        -e 's#^\(  outpathname = \).*$#\1"./output_proof"#' \
        "params_CESM2_${per}_anom_ais_08km_calibmar_s40.nml" \
        > "params_CESM2_${per}_anom_ais_08km_calibmar_s40_proof.nml"
    grep -qE '^  nt           = 3$' "params_CESM2_${per}_anom_ais_08km_calibmar_s40_proof.nml" \
        || { echo "ERROR: nt edit failed for $per"; exit 1; }
    grep -q 'outpathname = "./output_proof"' "params_CESM2_${per}_anom_ais_08km_calibmar_s40_proof.nml" \
        || { echo "ERROR: outpathname edit failed for $per"; exit 1; }
done

echo "== AIS build =="
source setenv.sh
make clean
make gpdd_monthly_inout
BIN=$(md5sum gpdd_monthly_inout.x | awk '{print $1}')
echo "AIS binary md5: $BIN"
[ "$BIN" = "$EXPECT_BIN" ] \
    || { echo "ERROR: AIS binary md5 != production $EXPECT_BIN"; exit 1; }

echo "== AIS run (1950-1952, ssp370 2015-2017) =="
./gpdd_monthly_inout.x params_CESM2_historical_anom_ais_08km_calibmar_s40_proof.nml
./gpdd_monthly_inout.x params_CESM2_ssp370_anom_ais_08km_calibmar_s40_proof.nml
ls output_proof | wc -l

echo "== AIS compare vs archived production (output_calibmar_s40) =="
n_ok=0; n_bad=0
for f in output_proof/*.nc; do
    b=$(basename "$f")
    prod="$AIS_OUT/$b"
    if [ ! -r "$prod" ]; then
        echo "MISSING PROD: $prod"; n_bad+=1; continue
    fi
    if cmp -s "$f" "$prod"; then
        n_ok+=1
    else
        echo "DIFFERS: $b"
        echo "  proof $(md5sum "$f" | awk '{print $1}')"
        echo "  prod  $(md5sum "$prod" | awk '{print $1}')"
        n_bad+=1
    fi
done
echo "AIS RESULT: identical $n_ok, differing/missing $n_bad"

echo "== DONE =="
