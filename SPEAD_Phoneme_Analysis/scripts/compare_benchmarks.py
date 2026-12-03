#!/usr/bin/env python3
"""Compare SPEAD phoneme distributions and coverage against reference benchmarks."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def js_divergence_bits(p: np.ndarray, q: np.ndarray, eps: float = 1e-12) -> float:
    p_s = np.clip(p, eps, None)
    q_s = np.clip(q, eps, None)
    p_s = p_s / p_s.sum()
    q_s = q_s / q_s.sum()
    m = 0.5 * (p_s + q_s)
    kl_pm = float(np.sum(p_s * np.log2(p_s / m)))
    kl_qm = float(np.sum(q_s * np.log2(q_s / m)))
    return 0.5 * (kl_pm + kl_qm)


def kl_divergence_bits(p: np.ndarray, q: np.ndarray, eps: float = 1e-9) -> float:
    p_s = np.clip(p, eps, None)
    q_s = np.clip(q, eps, None)
    p_s = p_s / p_s.sum()
    q_s = q_s / q_s.sum()
    return float(np.sum(p_s * np.log2(p_s / q_s)))


def average_ranks(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty_like(values, dtype=float)
    n = len(values)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg_rank = 0.5 * (i + j) + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg_rank
        i = j + 1
    return ranks


def pearson_r(x: np.ndarray, y: np.ndarray) -> float:
    return float(np.corrcoef(x, y)[0, 1])


def spearman_rho(x: np.ndarray, y: np.ndarray) -> float:
    return pearson_r(average_ranks(x), average_ranks(y))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="outputs/data")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    phones = read_csv(data_dir / "phone_counts_and_contexts.csv")
    cmudict_ref = read_csv(data_dir / "cmudict_reference_phone_distribution.csv")
    summary = {row["script"]: row for row in read_csv(data_dir / "transcript_and_ngram_summary.csv")}

    ref_by_phone = {row["phone"]: row for row in cmudict_ref}

    # 1. Pronunciation-variant sensitivity audit across all 39 phones.
    variant_rows = []
    notes = {
        "AH": "Function-word reduction/full-vowel alternates (the, a, and, of, to)",
        "IY": "Function-word vowel alternates (the as DH IY0 vs DH AH0; leisure)",
        "EY": "Article 'a' alternates (AH0 vs EY1) and function words",
        "AA": "Low-back/function-word alternates (was, on, not)",
        "AE": "Function-word reduction alternates (and, had, that, at)",
        "IH": "Unstressed vowel reduction alternates across polysyllables",
        "TH": "Alternate TH/DH pronunciations (e.g., with as W IH1 DH vs W IH1 TH)",
        "UW": "Reduced vs full vowel in function words (to, you)",
        "UH": "Dialect-fragile in DF: 2/5 tokens (pure, sure) are /ER/ for many GenAm speakers",
    }
    for row in phones:
        lp_min = int(row["lp_variant_min"])
        lp_can = int(row["lp_count"])
        lp_max = int(row["lp_variant_max"])
        df_min = int(row["df_variant_min"])
        df_can = int(row["df_count"])
        df_max = int(row["df_variant_max"])
        variant_rows.append(
            {
                "phone": row["phone"],
                "broad_class": row["broad_class"],
                "lp_variant_min": lp_min,
                "lp_canonical": lp_can,
                "lp_variant_max": lp_max,
                "lp_variant_range": lp_max - lp_min,
                "lp_rel_range_pct": (100.0 * (lp_max - lp_min) / lp_can) if lp_can else 0.0,
                "df_variant_min": df_min,
                "df_canonical": df_can,
                "df_variant_max": df_max,
                "df_variant_range": df_max - df_min,
                "df_rel_range_pct": (100.0 * (df_max - df_min) / df_can) if df_can else 0.0,
                "sensitivity_note": notes.get(row["phone"], ""),
            }
        )
    variant_rows.sort(key=lambda r: (-r["df_variant_range"], -r["lp_variant_range"], r["phone"]))
    write_csv(
        data_dir / "pronunciation_variant_sensitivity.csv",
        list(variant_rows[0]),
        variant_rows,
    )

    # 2. Per-phone distribution comparison against CMUdict canonical lexicon baseline.
    dist_rows = []
    lp_vec = np.array([float(r["lp_count"]) for r in phones], dtype=float)
    df_vec = np.array([float(r["df_count"]) for r in phones], dtype=float)
    comb_vec = np.array([float(r["combined_count"]) for r in phones], dtype=float)
    cmu_vec = np.array([float(ref_by_phone[r["phone"]]["cmudict_canonical_count"]) for r in phones], dtype=float)
    uni_vec = np.ones(len(phones), dtype=float) / len(phones)

    lp_p = lp_vec / lp_vec.sum()
    df_p = df_vec / df_vec.sum()
    comb_p = comb_vec / comb_vec.sum()
    cmu_p = cmu_vec / cmu_vec.sum()

    for idx, row in enumerate(phones):
        dist_rows.append(
            {
                "phone": row["phone"],
                "broad_class": row["broad_class"],
                "lp_share_pct": 100.0 * lp_p[idx],
                "df_share_pct": 100.0 * df_p[idx],
                "combined_share_pct": 100.0 * comb_p[idx],
                "cmudict_lexicon_share_pct": 100.0 * cmu_p[idx],
                "lp_minus_cmudict_pp": 100.0 * (lp_p[idx] - cmu_p[idx]),
                "df_minus_cmudict_pp": 100.0 * (df_p[idx] - cmu_p[idx]),
            }
        )
    write_csv(data_dir / "phone_distribution_vs_cmudict.csv", list(dist_rows[0]), dist_rows)

    def top10_pct(p: np.ndarray) -> float:
        return float(100.0 * np.sort(p)[::-1][:10].sum())

    div_rows = [
        {
            "comparison": "LP_script vs CMUdict lexicon (126,046 words)",
            "js_divergence_bits": js_divergence_bits(lp_p, cmu_p),
            "kl_p_given_q_bits": kl_divergence_bits(lp_p, cmu_p),
            "pearson_r": pearson_r(lp_p, cmu_p),
            "spearman_rho": spearman_rho(lp_p, cmu_p),
            "source_top10_share_pct": top10_pct(lp_p),
            "target_top10_share_pct": top10_pct(cmu_p),
        },
        {
            "comparison": "df_script vs CMUdict lexicon (126,046 words)",
            "js_divergence_bits": js_divergence_bits(df_p, cmu_p),
            "kl_p_given_q_bits": kl_divergence_bits(df_p, cmu_p),
            "pearson_r": pearson_r(df_p, cmu_p),
            "spearman_rho": spearman_rho(df_p, cmu_p),
            "source_top10_share_pct": top10_pct(df_p),
            "target_top10_share_pct": top10_pct(cmu_p),
        },
        {
            "comparison": "combined vs CMUdict lexicon (126,046 words)",
            "js_divergence_bits": js_divergence_bits(comb_p, cmu_p),
            "kl_p_given_q_bits": kl_divergence_bits(comb_p, cmu_p),
            "pearson_r": pearson_r(comb_p, cmu_p),
            "spearman_rho": spearman_rho(comb_p, cmu_p),
            "source_top10_share_pct": top10_pct(comb_p),
            "target_top10_share_pct": top10_pct(cmu_p),
        },
        {
            "comparison": "LP_script vs df_script",
            "js_divergence_bits": js_divergence_bits(lp_p, df_p),
            "kl_p_given_q_bits": kl_divergence_bits(lp_p, df_p),
            "pearson_r": pearson_r(lp_p, df_p),
            "spearman_rho": spearman_rho(lp_p, df_p),
            "source_top10_share_pct": top10_pct(lp_p),
            "target_top10_share_pct": top10_pct(df_p),
        },
        {
            "comparison": "LP_script vs Uniform (1/39)",
            "js_divergence_bits": js_divergence_bits(lp_p, uni_vec),
            "kl_p_given_q_bits": kl_divergence_bits(lp_p, uni_vec),
            "pearson_r": math.nan,
            "spearman_rho": math.nan,
            "source_top10_share_pct": top10_pct(lp_p),
            "target_top10_share_pct": 100.0 * 10.0 / 39.0,
        },
        {
            "comparison": "df_script vs Uniform (1/39)",
            "js_divergence_bits": js_divergence_bits(df_p, uni_vec),
            "kl_p_given_q_bits": kl_divergence_bits(df_p, uni_vec),
            "pearson_r": math.nan,
            "spearman_rho": math.nan,
            "source_top10_share_pct": top10_pct(df_p),
            "target_top10_share_pct": 100.0 * 10.0 / 39.0,
        },
    ]
    write_csv(data_dir / "distribution_divergence_summary.csv", list(div_rows[0]), div_rows)

    # 3. Literature benchmark comparison table.
    lp_s = summary["LP_script"]
    df_s = summary["df_script"]
    comb_s = summary["combined"]
    benchmarks = [
        {
            "corpus_or_passage": "SPEAD LP_script (this audit)",
            "design_method": "Single quiet narrative script",
            "unique_text_scale": f"{int(lp_s['word_tokens']):,} words ({int(lp_s['word_types'])} types)",
            "speaker_scale": "18 speakers (declared protocol)",
            "monophone_coverage": f"{int(lp_s['observed_phones_canonical'])}/39 (misses ZH)",
            "diphone_coverage": f"{float(lp_s['within_word_diphone_reference_coverage_pct']):.2f}% within-word CMUdict",
            "triphone_coverage": f"{float(lp_s['within_word_triphone_reference_coverage_pct']):.2f}% within-word CMUdict",
            "alignments_and_demographics": "Text audit only; no script/accent/L1 fields in CSV",
            "reference": "SPEAD package",
        },
        {
            "corpus_or_passage": "SPEAD df_script (this audit)",
            "design_method": "Single theatrical warm-up script",
            "unique_text_scale": f"{int(df_s['word_tokens']):,} words ({int(df_s['word_types'])} types)",
            "speaker_scale": "100 speakers (declared protocol)",
            "monophone_coverage": f"{int(df_s['observed_phones_canonical'])}/39 (UH=5, ZH=5, OY=7)",
            "diphone_coverage": f"{float(df_s['within_word_diphone_reference_coverage_pct']):.2f}% within-word CMUdict",
            "triphone_coverage": f"{float(df_s['within_word_triphone_reference_coverage_pct']):.2f}% within-word CMUdict",
            "alignments_and_demographics": "Text audit only; age 18-41, gender/race codes",
            "reference": "SPEAD package",
        },
        {
            "corpus_or_passage": "SPEAD Combined (this audit)",
            "design_method": "LP + DF scripts combined",
            "unique_text_scale": f"{int(comb_s['word_tokens']):,} words ({int(comb_s['word_types'])} types)",
            "speaker_scale": "100 DF / 18 LP (protocol)",
            "monophone_coverage": f"{int(comb_s['observed_phones_canonical'])}/39",
            "diphone_coverage": f"{float(comb_s['within_word_diphone_reference_coverage_pct']):.2f}% within-word CMUdict",
            "triphone_coverage": f"{float(comb_s['within_word_triphone_reference_coverage_pct']):.2f}% within-word CMUdict",
            "alignments_and_demographics": "Text audit only; no audio alignments supplied",
            "reference": "SPEAD package",
        },
        {
            "corpus_or_passage": "The Rainbow Passage",
            "design_method": "Standard clinical/linguistic read passage",
            "unique_text_scale": "~329-332 words",
            "speaker_scale": "Standardized single-text protocol",
            "monophone_coverage": "~38/39 (structurally misses /ZH/)",
            "diphone_coverage": "Not engineered for exhaustive diphones",
            "triphone_coverage": "Not engineered for exhaustive triphones",
            "alignments_and_demographics": "Used in SLP/articulation & dialect studies",
            "reference": "Fairbanks (1960)",
        },
        {
            "corpus_or_passage": "Comma Gets a Cure",
            "design_method": "Engineered around Wells' lexical sets",
            "unique_text_scale": "~375 words",
            "speaker_scale": "Multi-dialect archive (IDEA)",
            "monophone_coverage": "Covers standard English lexical sets",
            "diphone_coverage": "Targeted dialectal vowel/consonant contexts",
            "triphone_coverage": "Limited to 1 passage",
            "alignments_and_demographics": "Explicit speaker origin/dialect metadata",
            "reference": "McCullough, Somerville & Honorof (IDEA)",
        },
        {
            "corpus_or_passage": "Harvard / IEEE Sentences",
            "design_method": "72 lists x 10 phonetically balanced sentences",
            "unique_text_scale": "720 sentences",
            "speaker_scale": "Variable across benchmarks",
            "monophone_coverage": "100% (natural English frequency balance)",
            "diphone_coverage": "Broad natural diphone balance",
            "triphone_coverage": "Moderate across 720 sentences",
            "alignments_and_demographics": "Standard for intelligibility & ASR evaluation",
            "reference": "IEEE (1969)",
        },
        {
            "corpus_or_passage": "CMU ARCTIC / L2-ARCTIC",
            "design_method": "Greedy subset selection (dataset_select) from Gutenberg",
            "unique_text_scale": "1,132 utterances (~39,000+ phones)",
            "speaker_scale": "Single/multi-speaker; L2-ARCTIC: 24 L1-diverse",
            "monophone_coverage": "100%",
            "diphone_coverage": "79.6% diphone coverage (~1,339 unstressed)",
            "triphone_coverage": "13.7% triphone coverage",
            "alignments_and_demographics": "Manual phone error tags & L1 labels in L2-ARCTIC",
            "reference": "Kominek & Black (2004); Zhao et al. (2018)",
        },
        {
            "corpus_or_passage": "TIMIT",
            "design_method": "2 SA + 450 MIT SX (compact) + 1,890 SI (diverse)",
            "unique_text_scale": "2,342 unique sentences",
            "speaker_scale": "630 speakers across 8 dialect regions",
            "monophone_coverage": "100%",
            "diphone_coverage": "SX crafted to maximize phone-pair coverage",
            "triphone_coverage": "Broad allophonic context maximization (SI)",
            "alignments_and_demographics": "Hand-verified time-aligned phone labels",
            "reference": "Garofolo et al. (NISTIR 4930)",
        },
        {
            "corpus_or_passage": "Common Phone",
            "design_method": "Filtered Common Voice across 6 languages",
            "unique_text_scale": "~116.5 hours read speech",
            "speaker_scale": ">11,000 speakers",
            "monophone_coverage": "101 IPA symbols (multilingual)",
            "diphone_coverage": "Large-scale natural context distribution",
            "triphone_coverage": "Large-scale natural context distribution",
            "alignments_and_demographics": "G2P-MAUS Praat TextGrids; Wav2Vec2 PER 11.0% EN",
            "reference": "Klumpp et al. (LREC 2022)",
        },
        {
            "corpus_or_passage": "Mines, Hanson & Shoup",
            "design_method": "Casual conversational interview corpus",
            "unique_text_scale": "103,887 phoneme occurrences",
            "speaker_scale": "26 adult speakers (16M, 10F)",
            "monophone_coverage": "Natural conversational frequency baseline",
            "diphone_coverage": "Top-10 phones = ~47% (vs SPEAD ~57.3%)",
            "triphone_coverage": "Natural conversational transitions",
            "alignments_and_demographics": "Manual ARPAbet-variant phonetic transcription",
            "reference": "Mines, Hanson & Shoup (1978)",
        },
    ]
    write_csv(data_dir / "benchmark_comparison.csv", list(benchmarks[0]), benchmarks)

    print(
        json.dumps(
            {
                "top10_share_pct": {
                    "LP_script": round(top10_pct(lp_p), 2),
                    "df_script": round(top10_pct(df_p), 2),
                    "combined": round(top10_pct(comb_p), 2),
                    "CMUdict_lexicon": round(top10_pct(cmu_p), 2),
                },
                "divergences": div_rows,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
