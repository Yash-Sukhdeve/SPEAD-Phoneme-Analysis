# SPEAD phoneme coverage and ASR suitability audit

This package reproduces the transcript-level analysis of `LP_script.pdf`,
`df_script.pdf`, and `SPEAD_metadata.csv`. It includes source copies, dependency
pins, executable analysis, machine-readable tables, nine figures, a structured
workbook, editable and PDF reports, and integrity hashes.

## Main finding

The phoneme-diverse (DF) script covers all 39 stress-stripped CMU/ARPAbet phones
and is suitable for exploratory monophone or broad-class ASR robustness
profiling across speakers. It is not sufficient for comprehensive
context-conditioned diphone/triphone analysis, allophonic analysis, or
cross-language claims.

The LP script is not literally low-inventory: it covers 38/39 phones and misses
only `ZH`. It is better described as phoneme-skewed and context-poor.

Across both scripts:

- 1,764 lexical word tokens (excluding 2 truncated stutter fragments `shi...`, `s-`) and 6,122 canonical phone tokens;
- 39/39 monophones;
- 499/1,271 CMUdict-attested within-word diphones (39.26%);
- 1,086/17,720 CMUdict-attested within-word triphones (6.13%);
- 760/1,086 observed triphones (70.0%) occur only once or twice.

## Rebuild

The supplied outputs were built with Python 3.11+, Node.js 20+, and the pinned
dependencies in `requirements.txt`, `package.json`, and `package-lock.json`. On
Debian/Ubuntu systems, ensure the OS `python3-venv` package is installed so
`python3 -m venv .venv` has `ensurepip` available.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
bash run_all.sh
sha256sum -c SHA256SUMS.txt
```

`run_all.sh` uses `CODEX_PRIMARY_RUNTIME_PYTHON` and
`CODEX_PRIMARY_RUNTIME_NODE` when those variables are available, otherwise it
uses `python3` and `node`.

The XLSX builder uses `@oai/artifact-tool` when running inside the Codex primary
runtime and falls back to `scripts/build_workbook_openpyxl.py` (`openpyxl`) in
standard Python environments. The PDF report is built directly with ReportLab and
therefore does not require LibreOffice.

## Reproduction sequence

1. `scripts/extract_text.py` extracts both PDFs and writes a source manifest.
2. `scripts/analyze_phonemes.mjs` runs the primary literal-dictionary analysis.
3. The same analyzer runs the cue-as-target-phone sensitivity analysis.
4. `scripts/analyze_metadata.py` audits participant metadata and applies the
   declared 100-DF/18-LP corpus projection.
5. `scripts/compare_benchmarks.py` computes dictionary-variant sensitivity,
   CMUdict distribution divergence, and literature benchmark comparisons.
6. `scripts/generate_visualizations.py` generates all nine PNG figures.
7. `scripts/build_workbook.mjs` (or `scripts/build_workbook_openpyxl.py`
   fallback) creates the multi-sheet XLSX workbook.
8. `scripts/build_report.py` and `scripts/build_report_pdf.py` generate the DOCX
   and PDF reports from the exported results.
9. `scripts/create_manifest.py` writes `SHA256SUMS.txt`.
10. `scripts/package_release.py` creates the clean distributable ZIP.

## Method decisions

- Inventory: conventional 39-phone American-English CMU/ARPAbet.
- Dictionary: `cmu-pronouncing-dictionary@3.0.0`.
- Stress: removed for segment counts; preserved in
  `stressed_vowel_counts.csv`.
- Pronunciation: first dictionary entry is canonical; all-variant count bounds
  are exported and summarized in `pronunciation_variant_sensitivity.csv`.
- Manual lexical entries & fallbacks: `metronome` and `companionable`, plus
  possessive, `-s/-es`, `-ing`, and `-ed` morphological fallbacks.
- Disfluency & letter-name handling: truncated stutter fragments (`shi...`, `s-`)
  are logged and excluded from lexical counts; `A` in `from A to Z` maps to `EY1`.
- Cue ambiguity: the primary mode reads quoted sound labels as lexical items; a
  sensitivity run maps the intended `s`, `sh`, `th`, `p`, `k`, `l`, and `ee` cues
  to target phones.
- N-gram denominator: unique within-word types attested in the pinned dictionary
  package. This is lexical reference coverage, not natural-speech frequency.
- Corpus projection: DF = 100 speakers and LP = 18 speakers, as supplied by the
  project protocol. This assignment is not encoded in the metadata CSV.

## Directory map

| Path | Contents |
|---|---|
| `inputs/` | Exact source copies |
| `config/` | Explicit collection assumptions |
| `scripts/` | Extraction, analysis, visualization, workbook, report, and manifest code |
| `working/` | Reproducibly extracted text and extraction manifest |
| `outputs/data/` | CSV, JSON, and normalized-text results |
| `outputs/data/cue_as_target_phone/` | Pronunciation-cue sensitivity run |
| `outputs/figures/` | Nine publication-ready PNG figures |
| `outputs/SPEAD_Phoneme_Analysis.xlsx` | Structured results workbook |
| `outputs/SPEAD_Phoneme_Analysis_Report.docx` | Editable technical report |
| `outputs/SPEAD_Phoneme_Analysis_Report.pdf` | Rendered technical report |
| `SHA256SUMS.txt` | Reproducibility and integrity hashes |

## Important limitations

This is a script-level phonological audit. It cannot establish the realized
phone, allophone, reduction, or ASR confusion without audio, verified
transcripts, alignments, and model hypotheses. The participant table has no
native-language, accent, dialect-region, or script-assignment fields. Subject 65
has non-numeric `Age=P`; age summaries use 99 valid rows. Race values remain
uninterpreted codes because no codebook was supplied.

For the methodological rationale, see:

- <https://github.com/cmusphinx/cmudict>
- <https://catalog.ldc.upenn.edu/LDC93S1>
- <https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir4930.pdf>
