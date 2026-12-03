# Project Memory & Guidelines (`SPEAD_Phoneme_Analysis_Reproducible_Package`)

## Repository Layout
- Workspace root: `/media/lab2208/ssd/Speech_Processing/SPEAD_Phoneme_Analysis_Reproducible_Package`
- Reproducible package root: `SPEAD_Phoneme_Analysis/`
  - `inputs/` — immutable source files: `LP_script.pdf`, `df_script.pdf`, `SPEAD_metadata.csv`
  - `config/collection_protocol.json` — declared protocol assumption (`df_script_recorded_speakers: 100`, `lp_script_recorded_speakers: 18`)
  - `scripts/` — extraction, phoneme analysis, metadata audit, benchmark comparison, visualization, XLSX/DOCX/PDF builders, manifest, and ZIP packager
  - `outputs/` — generated `data/`, `figures/` (9 PNGs), `SPEAD_Phoneme_Analysis.xlsx`, `SPEAD_Phoneme_Analysis_Report.docx`, `SPEAD_Phoneme_Analysis_Report.pdf`, and release ZIP
  - `SHA256SUMS.txt` — integrity manifest covering all package inputs, scripts, and outputs (excluding `.venv/`, `node_modules/`, `qa/`, `tmp/`)

## Workflow & Scripting Preferences
- **Do not run inline Python at runtime**: Always write or reuse/copy existing scripts cleanly instead of running ad-hoc `python -c` / `python - <<'EOF'` snippets; check existing scripts first before writing a new one, and avoid unnecessary re-edits.
- **Audio source path**: `/media/lab2208/ssd/Speech_Processing/SPEAD_data/data/` (`130 .m4a` files, 15.66 h; 98 DF subjects—IDs 10 and 87 absent—plus 18 LP subjects `082–086, 088–100`). Do not redistribute raw audio (`SPEAD_User_Agreement.docx`).

## Empirical Audio Audit (`outputs/audio_audit/`)
- **VAD & speech onset** (`scripts/audit_audio.py`: Silero VAD + WebRTC VAD): 123 `OK`, 3 silent (`df_sub094.m4a`, `df_sub094_LP1.m4a`, `df_sub094_LP2.m4a` = 0.0s speech), 3 immediate onset (`0.000s`: `df_sub014`, `df_sub034`, `df_sub082_LP`), 1 delayed onset (`11.13s`: `df_sub097`). `df_sub089_LP1.m4a` and `df_sub089_LP2.m4a` are byte-identical duplicates (only ~39 words).
- **ASR (`Systran/faster-whisper-small`)**: `df_sub039` read pages out of order; `df_sub085` stopped halfway (42.9% coverage); `df_sub089` had dropouts (25.5% coverage); `df_sub084_LP`, `085_LP`, `086_LP`, `090_LP1_LP2` read `LP_script` twice in one file. Most missed/stumbled `df_script` words: `sheik's`, `sheep's`, `sixth` (`-> six` dropping `/TH/`), `"sh"` cue, `companionable`, `perseveres`, `soliloquy`, `enunciates`, `joins`.
- **MFA forced alignment** (`scripts/run_mfa_corpus.py`: MFA 3.3.9 `english_us_arpa`): 8,984/8,985 chunks aligned (99.99%), 426,208 ARPAbet phones, 0.12% `spn`.

## Data & Epistemic Boundaries (Do Not Violate)
- **Text-only audit**: This package contains only intended reading scripts and a 100-row demographic table (`Subject, Gender, Race, Age`). **No audio recordings, forced alignments, ASR hypotheses, or per-speaker transcripts/omission logs exist here.**
- **Missed words by speakers**: Speakers may have stumbled on or skipped words during recording (especially `df_script` tongue twisters like *"The sixth sick sheik's sixth sheep's sick"*, *"Peter Piper picked a peck of pickled peppers"*, and low-frequency words like *soliloquy, crescendos, reverberating, enunciates, perseveres, cavernous, treacherous, companionable, leisure, metronome*), but actual per-speaker omissions cannot be enumerated without per-speaker transcripts or audio.
- **Metadata constraints**: `SPEAD_metadata.csv` has 100 records (`F: 30`, `M: 70`), `Subject 65` has `Age='P'` (99 valid ages, 18–41), `Race` codes (`A, B, C, H, I, M, O, P`) have no codebook (do not infer semantic labels), and native language, accent, dialect region, and script assignment are absent.

## Methodological & Code Invariants
- **Dictionary & inventory**: 39 stress-stripped American-English ARPAbet phones via pinned `cmu-pronouncing-dictionary@3.0.0`. First entry is canonical; min/max variant bounds are retained.
- **Disfluency & cue handling** (`scripts/analyze_phonemes.mjs`):
  - Truncated stutter fragments (`shi...`, `s-` from *"The sixth shi… the sixth s-"*) are logged and excluded prior to dictionary lookup (`LP_script`: 766 words / 2,370 phones, 38/39 missing `ZH`; `df_script`: 998 lexical words + 2 excluded fragments / 3,752 phones, 39/39; `combined`: 1,764 words / 6,122 phones).
  - `"A"` in `"from A to Z"` resolves to `EY1` rather than canonical article `AH0`.
  - Morphological fallbacks: `possessiveFallback`, `sSuffixFallback`, `ingFallback`, `edFallback`, plus manual entries (`metronome`, `companionable`) -> 0 OOV tokens.
  - Sensitivity run (`outputs/data/cue_as_target_phone/`) maps quoted `s, sh, th, p, k, l, ee` cues to target phones.
- **Rare-phone & dialect caveats**: `UH` (5 tokens in DF) relies on `pure` and `sure` for 2 of 5 occurrences, which shift to `/ER/` in many General American accents; `OY` (7 tokens) spans only 2 words (`voice` ×6, `joins` ×1); `ZH` (5 tokens) spans 5 words (`casual, treasure, pleasure, leisure, measure`).
- **Workbook formula invariant**: `scripts/build_workbook.mjs` and `scripts/build_workbook_openpyxl.py` link `Executive Summary` KPI cards to `'Ngram Summary'!I2`, `'Ngram Summary'!I3`, `'Ngram Summary'!U4/100`, and `'Ngram Summary'!V4/100`. Append any new columns in `transcript_and_ngram_summary.csv` after column `V`—never shift columns `A`–`V`.

## Rebuild & Verification
From `SPEAD_Phoneme_Analysis/` (with Python 3.11+ including `python3-venv` on Debian/Ubuntu, and Node.js 20+):
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
bash run_all.sh
sha256sum -c SHA256SUMS.txt
```
- Python environment: `.venv/` (`requirements.txt`, including `openpyxl==3.1.5` for portable XLSX generation when `@oai/artifact-tool` is unavailable).
- Node dependencies: `npm ci` (`cmu-pronouncing-dictionary@^3.0.0`).
