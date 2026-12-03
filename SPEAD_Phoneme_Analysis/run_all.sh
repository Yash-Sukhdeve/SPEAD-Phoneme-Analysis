#!/usr/bin/env bash
set -euo pipefail

PACKAGE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -n "${CODEX_PRIMARY_RUNTIME_PYTHON:-}" ]]; then
  PYTHON_BIN="$CODEX_PRIMARY_RUNTIME_PYTHON"
elif [[ -x "$PACKAGE_ROOT/.venv/bin/python" ]]; then
  PYTHON_BIN="$PACKAGE_ROOT/.venv/bin/python"
else
  PYTHON_BIN="python3"
fi
NODE_BIN="${CODEX_PRIMARY_RUNTIME_NODE:-node}"
RUNTIME_MODULES="${CODEX_PRIMARY_RUNTIME_NODE_MODULES:-}"

cd "$PACKAGE_ROOT"

mkdir -p working outputs/data/cue_as_target_phone outputs/figures tmp/workbook_build

if [[ ! -d node_modules/cmu-pronouncing-dictionary ]]; then
  npm ci
fi

"$PYTHON_BIN" scripts/extract_text.py \
  --lp-pdf inputs/LP_script.pdf \
  --df-pdf inputs/df_script.pdf \
  --output-dir working

"$NODE_BIN" scripts/analyze_phonemes.mjs \
  --lp-text working/lp_raw.txt \
  --df-text working/df_raw.txt \
  --output-dir outputs/data \
  --cue-mode literal_dictionary

"$NODE_BIN" scripts/analyze_phonemes.mjs \
  --lp-text working/lp_raw.txt \
  --df-text working/df_raw.txt \
  --output-dir outputs/data/cue_as_target_phone \
  --cue-mode cue_as_target_phone

"$PYTHON_BIN" scripts/analyze_metadata.py \
  --metadata inputs/SPEAD_metadata.csv \
  --phone-counts outputs/data/phone_counts_and_contexts.csv \
  --protocol config/collection_protocol.json \
  --output-dir outputs/data

"$PYTHON_BIN" scripts/compare_benchmarks.py \
  --data-dir outputs/data

"$PYTHON_BIN" scripts/generate_visualizations.py \
  --data-dir outputs/data \
  --cue-data-dir outputs/data/cue_as_target_phone \
  --output-dir outputs/figures

if [[ -n "$RUNTIME_MODULES" && -d "$RUNTIME_MODULES/@oai/artifact-tool" ]]; then
  ln -sfn "$RUNTIME_MODULES" tmp/workbook_build/node_modules
  cp scripts/build_workbook.mjs tmp/workbook_build/build_workbook.mjs
  "$NODE_BIN" tmp/workbook_build/build_workbook.mjs "$PACKAGE_ROOT"
else
  "$PYTHON_BIN" scripts/build_workbook_openpyxl.py "$PACKAGE_ROOT"
fi

"$PYTHON_BIN" scripts/build_report.py --root "$PACKAGE_ROOT"
"$PYTHON_BIN" scripts/build_report_pdf.py --root "$PACKAGE_ROOT"
"$PYTHON_BIN" scripts/create_manifest.py --root "$PACKAGE_ROOT"
"$PYTHON_BIN" scripts/package_release.py --root "$PACKAGE_ROOT"

printf '%s\n' "Rebuild complete: $PACKAGE_ROOT/outputs"
