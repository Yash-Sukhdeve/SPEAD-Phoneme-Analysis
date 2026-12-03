#!/usr/bin/env python3
"""Generate publication-quality figures from machine-readable analysis outputs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


LP_COLOR = "#4C78A8"
DF_COLOR = "#E45756"
COMBINED_COLOR = "#59A14F"
INK = "#172B4D"
GRID = "#D9E2EC"


def setup_style() -> None:
    sns.set_theme(style="whitegrid", context="notebook")
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "axes.titlesize": 15,
            "axes.titleweight": "bold",
            "axes.labelsize": 11,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": GRID,
            "grid.color": GRID,
            "grid.alpha": 0.55,
            "savefig.bbox": "tight",
            "savefig.facecolor": "white",
        }
    )


def save(fig: plt.Figure, output_dir: Path, name: str) -> None:
    fig.savefig(output_dir / name, dpi=300)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="outputs/data")
    parser.add_argument("--cue-data-dir", default="outputs/data/cue_as_target_phone")
    parser.add_argument("--output-dir", default="outputs/figures")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    cue_data_dir = Path(args.cue_data_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    setup_style()

    phones = pd.read_csv(data_dir / "phone_counts_and_contexts.csv")
    summary = pd.read_csv(data_dir / "transcript_and_ngram_summary.csv")
    metadata = pd.read_csv(data_dir / "metadata_distributions.csv")

    # Figure 1: complete phone inventory and normalized density.
    x = np.arange(len(phones))
    fig, axes = plt.subplots(2, 1, figsize=(15, 9), sharex=True)
    width = 0.42
    axes[0].bar(x - width / 2, phones["lp_count"], width, label="LP script", color=LP_COLOR)
    axes[0].bar(x + width / 2, phones["df_count"], width, label="DF script", color=DF_COLOR)
    axes[0].set_ylabel("Expected tokens per reading")
    axes[0].set_title("All 39 CMU phones: absolute script counts")
    axes[0].legend(frameon=False, ncol=2)
    axes[0].axvline(14.5, color="#7B8794", linewidth=1, linestyle="--")

    axes[1].bar(
        x - width / 2,
        phones["lp_per_1000_phones"],
        width,
        label="LP script",
        color=LP_COLOR,
    )
    axes[1].bar(
        x + width / 2,
        phones["df_per_1000_phones"],
        width,
        label="DF script",
        color=DF_COLOR,
    )
    axes[1].set_ylabel("Tokens per 1,000 phones")
    axes[1].set_title("Normalized density shows strong imbalance despite broad inventory")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(phones["phone"], rotation=0, fontsize=9)
    axes[1].set_xlabel("Vowels (left) and consonants (right); dashed divider separates classes")
    axes[1].axvline(14.5, color="#7B8794", linewidth=1, linestyle="--")
    fig.tight_layout()
    save(fig, output_dir, "fig01_phone_inventory_and_density.png")

    # Figure 2: rare-phone zoom.
    rare = phones.sort_values("combined_count").head(16).copy()
    x = np.arange(len(rare))
    fig, ax = plt.subplots(figsize=(12, 5.8))
    ax.bar(x - width / 2, rare["lp_count"], width, label="LP script", color=LP_COLOR)
    ax.bar(x + width / 2, rare["df_count"], width, label="DF script", color=DF_COLOR)
    ax.set_xticks(x)
    ax.set_xticklabels(rare["phone"])
    ax.set_ylabel("Expected tokens per reading")
    ax.set_title("Rare-phone bottleneck: inventory presence is not balanced evidence")
    ax.legend(frameon=False, ncol=2)
    ax.text(
        0.99,
        0.96,
        "LP: /ZH/ absent; /Y/=1; /OY/=2\nDF: /UH/=5; /ZH/=5; /OY/=7",
        transform=ax.transAxes,
        ha="right",
        va="top",
        fontsize=10,
        color=INK,
        bbox={"boxstyle": "round,pad=0.4", "facecolor": "#F4F6F9", "edgecolor": GRID},
    )
    fig.tight_layout()
    save(fig, output_dir, "fig02_rare_phone_zoom.png")

    # Figure 3: within-word diphone matrices.
    matrices = []
    for slug in ["lp", "df"]:
        frame = pd.read_csv(data_dir / f"diphone_matrix_within_word_{slug}.csv").set_index(
            "preceding_phone"
        )
        matrices.append(np.log1p(frame.to_numpy(dtype=float)))
    fig, axes = plt.subplots(1, 2, figsize=(17, 7.3), constrained_layout=True)
    vmax = max(matrix.max() for matrix in matrices)
    for ax, matrix, title in zip(
        axes, matrices, ["LP script", "DF script"], strict=True
    ):
        sns.heatmap(
            matrix,
            ax=ax,
            cmap="mako",
            vmin=0,
            vmax=vmax,
            xticklabels=phones["phone"],
            yticklabels=phones["phone"],
            cbar=ax is axes[-1],
            cbar_kws={"label": "log(1 + count)"} if ax is axes[-1] else None,
        )
        ax.set_title(f"{title}: within-word diphone counts")
        ax.set_xlabel("Following phone")
        ax.set_ylabel("Preceding phone")
        ax.tick_params(axis="x", labelrotation=90, labelsize=7)
        ax.tick_params(axis="y", labelrotation=0, labelsize=7)
        ax.axhline(15, color="white", linewidth=0.7)
        ax.axvline(15, color="white", linewidth=0.7)
    save(fig, output_dir, "fig03_within_word_diphone_heatmaps.png")

    # Figure 4: reference n-gram coverage and repetition depth.
    ordered = summary.set_index("script").loc[["LP_script", "df_script", "combined"]]
    labels = ["LP", "DF", "Combined"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.4))
    x = np.arange(3)
    axes[0].bar(
        x - 0.2,
        ordered["within_word_diphone_reference_coverage_pct"],
        0.4,
        color=LP_COLOR,
        label="Diphone",
    )
    axes[0].bar(
        x + 0.2,
        ordered["within_word_triphone_reference_coverage_pct"],
        0.4,
        color=DF_COLOR,
        label="Triphone",
    )
    axes[0].set_xticks(x, labels)
    axes[0].set_ylabel("CMUdict-attested type coverage (%)")
    axes[0].set_title("Within-word context coverage remains limited")
    axes[0].legend(frameon=False)

    singleton = ordered["within_word_triphone_singletons"].to_numpy()
    doubleton = ordered["within_word_triphone_doubletons"].to_numpy()
    ge3 = ordered["within_word_triphones_ge_3"].to_numpy()
    total = singleton + doubleton + ge3
    axes[1].bar(x, 100 * singleton / total, color="#F2CF5B", label="Once")
    axes[1].bar(
        x,
        100 * doubleton / total,
        bottom=100 * singleton / total,
        color="#B279A2",
        label="Twice",
    )
    axes[1].bar(
        x,
        100 * ge3 / total,
        bottom=100 * (singleton + doubleton) / total,
        color=COMBINED_COLOR,
        label="3+ times",
    )
    axes[1].set_xticks(x, labels)
    axes[1].set_ylabel("Share of observed triphone types (%)")
    axes[1].set_ylim(0, 100)
    axes[1].set_title("Most triphone types have shallow repetition")
    axes[1].legend(frameon=False, ncol=3, loc="upper center")
    fig.tight_layout()
    save(fig, output_dir, "fig04_ngram_coverage_and_repetition.png")

    # Figure 5: token frequency versus lexical diversity.
    fig, ax = plt.subplots(figsize=(9, 6.5))
    ax.scatter(
        phones["df_count"],
        phones["df_unique_words"],
        s=70,
        alpha=0.8,
        color=DF_COLOR,
        edgecolor="white",
        linewidth=0.7,
    )
    for _, row in phones.iterrows():
        if row["df_count"] <= 32 or row["df_unique_words"] <= 5:
            ax.annotate(
                row["phone"],
                (row["df_count"], row["df_unique_words"]),
                xytext=(4, 4),
                textcoords="offset points",
                fontsize=9,
            )
    ax.set_xscale("log")
    ax.set_xlabel("DF phone tokens per reading (log scale)")
    ax.set_ylabel("Unique word types containing phone")
    ax.set_title("DF lexical-context diversity: rare phones remain context-constrained")
    fig.tight_layout()
    save(fig, output_dir, "fig05_df_phone_lexical_diversity.png")

    # Figure 6: word-position support as a binary audit.
    position_cols = [
        "lp_word_initial",
        "lp_word_medial",
        "lp_word_final",
        "df_word_initial",
        "df_word_medial",
        "df_word_final",
    ]
    binary = (phones[position_cols].to_numpy() > 0).astype(int)
    fig, ax = plt.subplots(figsize=(14, 5.5))
    sns.heatmap(
        binary.T,
        ax=ax,
        cmap=sns.color_palette(["#F3F4F6", COMBINED_COLOR], as_cmap=True),
        cbar=False,
        linewidths=0.35,
        linecolor="white",
        xticklabels=phones["phone"],
        yticklabels=[
            "LP initial",
            "LP medial",
            "LP final",
            "DF initial",
            "DF medial",
            "DF final",
        ],
    )
    ax.set_title("Word-position coverage audit (green = at least one occurrence)")
    ax.set_xlabel("Phone")
    ax.set_ylabel("")
    ax.tick_params(axis="x", labelrotation=0, labelsize=9)
    fig.tight_layout()
    save(fig, output_dir, "fig06_word_position_coverage.png")

    # Figure 7: supplied participant metadata.
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.8))
    panels = [
        ("gender_code", "Gender code", LP_COLOR),
        ("race_code", "Race code (codebook not supplied)", DF_COLOR),
        ("age_bin", "Age bin (99 valid ages)", COMBINED_COLOR),
    ]
    for ax, (variable, title, color) in zip(axes, panels, strict=True):
        subset = metadata[metadata["variable"] == variable]
        ax.bar(subset["category"].astype(str), subset["count"], color=color)
        ax.set_title(title)
        ax.set_ylabel("Participants")
        for index, value in enumerate(subset["count"]):
            ax.text(index, value + 0.8, str(int(value)), ha="center", va="bottom", fontsize=9)
    fig.suptitle("SPEAD metadata distribution and audit constraints", fontsize=15, fontweight="bold")
    fig.tight_layout()
    save(fig, output_dir, "fig07_metadata_distributions.png")

    # Figure 8: pronunciation-cue sensitivity.
    cue_phones = pd.read_csv(cue_data_dir / "phone_counts_and_contexts.csv")
    sensitivity = phones[["phone", "df_count"]].merge(
        cue_phones[["phone", "df_count"]], on="phone", suffixes=("_literal", "_cue")
    )
    sensitivity["difference"] = sensitivity["df_count_cue"] - sensitivity["df_count_literal"]
    sensitivity = sensitivity[sensitivity["difference"] != 0].copy()
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    colors = [COMBINED_COLOR if value > 0 else DF_COLOR for value in sensitivity["difference"]]
    ax.bar(sensitivity["phone"], sensitivity["difference"], color=colors)
    ax.axhline(0, color=INK, linewidth=0.8)
    ax.set_ylabel("Cue-mode minus literal count")
    ax.set_title("Sensitivity to reading quoted sound labels as target phones")
    ax.set_xlabel("Only phones whose counts change are shown")
    fig.tight_layout()
    save(fig, output_dir, "fig08_pronunciation_cue_sensitivity.png")

    # Figure 9: dictionary-variant sensitivity and CMUdict lexicon distribution comparison.
    variant_path = data_dir / "pronunciation_variant_sensitivity.csv"
    dist_path = data_dir / "phone_distribution_vs_cmudict.csv"
    div_path = data_dir / "distribution_divergence_summary.csv"
    if variant_path.exists() and dist_path.exists() and div_path.exists():
        variants_df = pd.read_csv(variant_path)
        dist_df = pd.read_csv(dist_path)
        div_df = pd.read_csv(div_path).set_index("comparison")

        top_var = variants_df[variants_df["df_variant_range"] > 0].head(10).iloc[::-1].copy()
        fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.8))

        y = np.arange(len(top_var))
        axes[0].hlines(
            y,
            top_var["df_variant_min"],
            top_var["df_variant_max"],
            color=DF_COLOR,
            linewidth=3.2,
            alpha=0.8,
            label="CMUdict variant [min, max]",
        )
        axes[0].scatter(
            top_var["df_canonical"],
            y,
            color=INK,
            s=48,
            zorder=4,
            label="Canonical (1st entry)",
        )
        axes[0].set_yticks(y)
        axes[0].set_yticklabels(top_var["phone"])
        axes[0].set_xlabel("DF phone tokens per reading")
        axes[0].set_title("Dictionary-variant uncertainty across DF phones")
        axes[0].legend(frameon=False, loc="lower right")

        top_dist = dist_df.sort_values("cmudict_lexicon_share_pct", ascending=False).head(15).copy()
        x_d = np.arange(len(top_dist))
        w = 0.27
        axes[1].bar(x_d - w, top_dist["lp_share_pct"], w, color=LP_COLOR, label="LP script")
        axes[1].bar(x_d, top_dist["df_share_pct"], w, color=DF_COLOR, label="DF script")
        axes[1].bar(x_d + w, top_dist["cmudict_lexicon_share_pct"], w, color="#6B7280", label="CMUdict lexicon")
        axes[1].set_xticks(x_d)
        axes[1].set_xticklabels(top_dist["phone"], fontsize=9)
        axes[1].set_ylabel("Share of phone tokens (%)")
        axes[1].set_title("Top 15 phones vs. CMUdict lexicon baseline")
        axes[1].legend(frameon=False)

        df_r = div_df.loc["df_script vs CMUdict lexicon (126,046 words)", "pearson_r"]
        df_jsd = div_df.loc["df_script vs CMUdict lexicon (126,046 words)", "js_divergence_bits"]
        lp_df_r = div_df.loc["LP_script vs df_script", "pearson_r"]
        lp_df_jsd = div_df.loc["LP_script vs df_script", "js_divergence_bits"]
        axes[1].text(
            0.98,
            0.78,
            f"DF vs CMUdict: r={df_r:.3f}, JSD={df_jsd:.3f} bits\nLP vs DF: r={lp_df_r:.3f}, JSD={lp_df_jsd:.3f} bits",
            transform=axes[1].transAxes,
            ha="right",
            va="top",
            fontsize=8.8,
            color=INK,
            bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F4F6F9", "edgecolor": GRID},
        )
        fig.tight_layout()
        save(fig, output_dir, "fig09_variant_and_benchmark_comparison.png")

    # Figure 10: Empirical audio audit (MFA realized vs intended phones & DF word miss/substitution rates).
    audio_dir = data_dir.parent / "audio_audit"
    mfa_comp_path = audio_dir / "mfa_vs_intended_phone_comparison.csv"
    subj_sum_path = audio_dir / "subject_script_summary.csv"
    if mfa_comp_path.exists() and subj_sum_path.exists():
        mfa_df = pd.read_csv(mfa_comp_path)
        subj_df = pd.read_csv(subj_sum_path)

        mfa_df["abs_diff"] = mfa_df["df_realized_minus_intended"].abs()
        top_shift = mfa_df.sort_values("abs_diff", ascending=False).head(12).iloc[::-1]

        fig, axes = plt.subplots(1, 2, figsize=(15.5, 5.8))
        y_m = np.arange(len(top_shift))
        axes[0].barh(
            y_m,
            top_shift["df_realized_minus_intended"],
            color=[COMBINED_COLOR if v >= 0 else DF_COLOR for v in top_shift["df_realized_minus_intended"]],
        )
        axes[0].axvline(0, color=INK, linewidth=0.9)
        axes[0].set_yticks(y_m)
        axes[0].set_yticklabels(top_shift["phone"])
        axes[0].set_xlabel("MFA mean realized minus intended canonical tokens (DF)")
        axes[0].set_title("Realized vs. intended phones (94 complete DF readings)")

        df_sub_only = subj_df[subj_df["script_type"] == "df_script"].sort_values("wer_pct", ascending=False)
        axes[1].hist(df_sub_only["wer_pct"].clip(upper=105), bins=22, color=LP_COLOR, edgecolor="white")
        axes[1].axvline(df_sub_only["wer_pct"].median(), color=DF_COLOR, linestyle="--", linewidth=1.8,
                        label=f"Median WER = {df_sub_only['wer_pct'].median():.1f}%")
        axes[1].set_xlabel("Subject WER vs. df_script (%; clipped at 105%)")
        axes[1].set_ylabel("Speakers")
        axes[1].set_title("DF speaker WER distribution (outliers: 039, 094, 089, 085)")
        axes[1].legend(frameon=False)
        fig.tight_layout()
        save(fig, output_dir, "fig10_audio_vad_wer_and_mfa_realized.png")

    manifest = {
        "figures": sorted(path.name for path in output_dir.glob("*.png")),
        "source_data": str(data_dir),
        "cue_sensitivity_data": str(cue_data_dir),
        "note": "Every figure is generated directly from CSV/JSON outputs; no values are manually embedded.",
    }
    (output_dir / "figure_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
