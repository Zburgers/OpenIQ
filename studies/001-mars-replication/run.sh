#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
upstream="$root/external/vendor/mars-irt"
pin=04eecdaf77d0ee657c65351eab5ed9e744b1ce14
actual=$(git -C "$upstream" rev-parse HEAD)
if [[ "$actual" != "$pin" ]]; then
  echo "Study 001 source SHA mismatch: $actual != $pin" >&2
  exit 1
fi

export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1
umask 077
mkdir -p /tmp/openiq-study001
out=$(mktemp -d /tmp/openiq-study001/run.XXXXXXXX)
echo "upstream=$pin output=$out"
mkdir "$out/source" "$out/rebuilt"
git -C "$upstream" archive "$pin" 03_Calibration/raw 03_Calibration/data \
  03_Calibration/designs 03_Calibration/scripts/collate_data.py \
  03_Calibration/scripts/make_design.py 04_Validation/01_Assembly.ipynb \
  04_Validation/data/params.csv 04_Validation/data/shortform/mars.csv \
  04_Validation/data/longform/mars.csv | tar -xf - -C "$out/source"
calibration="$out/rebuilt/03_Calibration"
cp -a "$out/source/03_Calibration" "$calibration"
# The pinned collation script expects this tracked input under data/.
cp "$calibration/designs/dimensionality.csv" "$calibration/data/dimensionality.csv"

python3 "$calibration/scripts/collate_data.py" >"$out/collate.log" 2>&1
python3 "$calibration/scripts/make_design.py" >"$out/design.log" 2>&1

status=0
python3 "$root/studies/001-mars-replication/check_feasible.py" \
  "$out/source" "$calibration" | tee "$out/checks.log" || status=1
if [[ -z "${R_LIBS:-}" && -d /tmp/openiq-study001/R-library ]]; then
  export R_LIBS=/tmp/openiq-study001/R-library
fi
Rscript --vanilla "$root/psychometrics/R/study001_mirt_crosscheck.R" \
  "$calibration/data" "$out/source/04_Validation/data/params.csv" \
  2>&1 | tee "$out/mirt.log" || status=1
echo "Study 001 feasible checks exit=$status. G0-4 remains open."
exit "$status"
