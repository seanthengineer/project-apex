#!/usr/bin/env bash
# Copy reviewed M06 result tables (derived errors and summaries only; no telemetry, no
# pickles) from the git-ignored scratch area into docs/research/m06/results/.
set -euo pipefail
cd "$(dirname "$0")/.."
G=outputs/generated/m06; R=docs/research/m06/results
mkdir -p "$R"/sessions "$R"/stage0 "$R"/e2
cp $G/analysis/primary_session.csv $G/analysis/primary_circuit.csv $G/analysis/sf_point.csv \
   $G/analysis/secondary_point.csv $G/analysis/diagnostics.json $G/analysis/k4_K0.csv \
   $G/analysis/r2_adversarial.csv $G/analysis/missing_*.csv $G/analysis/m1_*.csv \
   $G/analysis/m3_*.csv "$R"/
cp $G/analysis/primary_2025Japa_2026Azer.json "$R"/primary_summary.json
for t in 2025_Japanese_Grand_Prix_Q 2026_Azerbaijan_Grand_Prix_Q; do
  mkdir -p "$R/sessions/$t"
  cp $G/sessions/$t/{scores,estimates,cohort,crossfold_c,offset_test,boundary_test}.csv \
     $G/sessions/$t/manifest.json "$R/sessions/$t/"
done
cp $G/stage0/repro_suzuka.json $G/stage0/repro_baku.json $G/stage0/repro_baku_check.csv \
   $G/stage0/audit_2025_Japanese_Grand_Prix_Q.json $G/stage0/audit_2026_Azerbaijan_Grand_Prix_Q.json "$R"/stage0/
if [ -f $G/analysis/e2_summary.json ]; then
  cp $G/analysis/e2_summary.json $G/analysis/e2_sessions_*.csv "$R"/e2/
fi
du -sh "$R"

# ---- 27 Nov 2026 continuation: P1-P3, twelve-circuit pool, G2, superseded pre-fix G2
A2=$G/analysis_v2; X="$R"/cross_circuit
mkdir -p "$X"/sessions "$X"/followup "$X"/superseded
cp $A2/primary_session.csv $A2/primary_circuit.csv $A2/g2.json $A2/g2_bands.csv \
   $A2/unpenalised_both_success.csv $A2/followup_offsets.json $A2/followup_offsets_session.csv \
   $A2/followup_lineonly.json $A2/followup_lineonly_session.csv "$X"/
cp "$(ls -t $A2/primary_20*.json | head -1)" "$X"/primary_summary.json   # newest = full pool
cp $G/analysis/followup_canary.json "$X"/followup_canary.json
for d in $G/sessions_v2/*_Q; do
  t=$(basename "$d"); mkdir -p "$X/sessions/$t"
  cp "$d"/manifest.json "$d"/cohort.csv "$X/sessions/$t/"
  python - "$d/scores.csv" "$X/sessions/$t/scores_sf.csv" <<'PY'
import sys, pandas as pd
s = pd.read_csv(sys.argv[1]); s[s["mask"] == "sf"].to_csv(sys.argv[2], index=False)
PY
done
for d in $G/followup/*_Q; do
  t=$(basename "$d"); mkdir -p "$X/followup/$t"
  for f in canary_dose.json lineonly_info.json lineonly_boundaries.csv; do
    [ -f "$d/$f" ] && cp "$d/$f" "$X/followup/$t/"
  done
done
cp $G/superseded/aus_broken_fold/g2_12circuits_broken_fold.json "$X"/superseded/
du -sh "$R" "$X"

# ---- final completion (27 Nov 2026): LC label-counterfactual test (R0 evidence; R0 NOT resolved)
mkdir -p "$X"/lc && cp $G/lc/*.json "$X"/lc/
du -sh "$X"/lc
