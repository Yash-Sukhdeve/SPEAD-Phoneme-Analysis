#!/usr/bin/env python3
"""Generate the PDF edition of the SPEAD phoneme-analysis report.

This ReportLab implementation is independent of office-suite conversion and is
intended for deterministic, headless reproduction from the exported tables and
figures.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
    Table, TableStyle,
)


NAVY = colors.HexColor("#15324A")
BLUE = colors.HexColor("#2D6A91")
TEAL = colors.HexColor("#2A7F84")
DARK = colors.HexColor("#1F2933")
GRAY = colors.HexColor("#5B6770")
LIGHT_BLUE = colors.HexColor("#E8EEF5")
LIGHT_TEAL = colors.HexColor("#E8F4F3")
LIGHT_GOLD = colors.HexColor("#FFF4D6")
LIGHT_RED = colors.HexColor("#FBE9E7")
PALE = colors.HexColor("#F5F8FA")

REGULAR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
pdfmetrics.registerFont(TTFont("DV", REGULAR))
pdfmetrics.registerFont(TTFont("DV-Bold", BOLD))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-Bold")


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def styles():
    sample = getSampleStyleSheet()
    return {
        "body": ParagraphStyle(
            "body", parent=sample["BodyText"], fontName="DV", fontSize=9.2,
            textColor=DARK, leading=12.1, spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "small", parent=sample["BodyText"], fontName="DV", fontSize=7.8,
            textColor=GRAY, leading=10, spaceAfter=4,
        ),
        "title": ParagraphStyle(
            "title", parent=sample["Title"], fontName="DV-Bold", fontSize=25,
            textColor=NAVY, leading=29, alignment=TA_LEFT, spaceAfter=12,
        ),
        "subtitle": ParagraphStyle(
            "subtitle", parent=sample["BodyText"], fontName="DV", fontSize=12,
            textColor=GRAY, leading=16, spaceAfter=18,
        ),
        "h1": ParagraphStyle(
            "h1", parent=sample["Heading1"], fontName="DV-Bold", fontSize=15,
            textColor=NAVY, leading=18, spaceBefore=10, spaceAfter=7,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "h2", parent=sample["Heading2"], fontName="DV-Bold", fontSize=11.5,
            textColor=BLUE, leading=14, spaceBefore=8, spaceAfter=5,
            keepWithNext=True,
        ),
        "caption": ParagraphStyle(
            "caption", parent=sample["BodyText"], fontName="DV", fontSize=7.7,
            textColor=GRAY, leading=9.5, alignment=TA_CENTER, spaceAfter=8,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=sample["BodyText"], fontName="DV", fontSize=9,
            textColor=DARK, leading=11.7, leftIndent=13, firstLineIndent=-8,
            bulletIndent=2, spaceAfter=4,
        ),
        "number": ParagraphStyle(
            "number", parent=sample["BodyText"], fontName="DV", fontSize=8.8,
            textColor=DARK, leading=11.4, leftIndent=17, firstLineIndent=-13,
            spaceAfter=5,
        ),
        "table": ParagraphStyle(
            "table", parent=sample["BodyText"], fontName="DV", fontSize=7.2,
            textColor=DARK, leading=9,
        ),
        "table_head": ParagraphStyle(
            "table_head", parent=sample["BodyText"], fontName="DV-Bold",
            fontSize=7.2, textColor=colors.white, leading=9,
        ),
        "callout": ParagraphStyle(
            "callout", parent=sample["BodyText"], fontName="DV", fontSize=9,
            textColor=NAVY, leading=12,
        ),
        "kpi": ParagraphStyle(
            "kpi", parent=sample["BodyText"], fontName="DV-Bold", fontSize=16,
            textColor=NAVY, alignment=TA_CENTER, leading=18,
        ),
        "kpi_label": ParagraphStyle(
            "kpi_label", parent=sample["BodyText"], fontName="DV", fontSize=6.8,
            textColor=GRAY, alignment=TA_CENTER, leading=8,
        ),
    }


def table(st, headers, data, widths, header=NAVY, font_size=7.2):
    body_style = ParagraphStyle(
        f"table_{font_size}", parent=st["table"], fontSize=font_size,
        leading=font_size + 1.8,
    )
    head_style = ParagraphStyle(
        f"table_head_{font_size}", parent=st["table_head"], fontSize=font_size,
        leading=font_size + 1.8,
    )
    formatted = [[Paragraph(str(x), head_style) for x in headers]]
    formatted += [[Paragraph(str(x), body_style) for x in row] for row in data]
    obj = Table(formatted, colWidths=[w * inch for w in widths], repeatRows=1, hAlign="CENTER")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), header),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5DC")),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    for r in range(2, len(formatted), 2):
        commands.append(("BACKGROUND", (0, r), (-1, r), PALE))
    obj.setStyle(TableStyle(commands))
    return obj


def callout(st, title, text, fill=LIGHT_GOLD):
    content = Paragraph(f"<b>{title}</b> {text}", st["callout"])
    obj = Table([[content]], colWidths=[6.7 * inch])
    obj.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fill),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#D5DEE4")),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return obj


def bullets(st, items):
    return [Paragraph(f"•  {item}", st["bullet"]) for item in items]


def numbered(st, items):
    return [Paragraph(f"{i}.  {item}", st["number"]) for i, item in enumerate(items, 1)]


def figure(st, path: Path, caption: str, max_height=4.7 * inch):
    with PILImage.open(path) as image:
        width, height = image.size
    target_width = 6.65 * inch
    target_height = target_width * height / width
    if target_height > max_height:
        target_height = max_height
        target_width = target_height * width / height
    return KeepTogether([
        Image(str(path), width=target_width, height=target_height, hAlign="CENTER"),
        Spacer(1, 3),
        Paragraph(caption, st["caption"]),
    ])


def header_footer(canvas, doc):
    page = canvas.getPageNumber()
    canvas.saveState()
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(GRAY)
    if page > 1:
        canvas.drawString(0.82 * inch, 10.45 * inch, "SPEAD script phoneme coverage audit")
    canvas.drawRightString(7.68 * inch, 0.42 * inch, str(page))
    canvas.restoreState()


def build(root: Path) -> Path:
    st = styles()
    data_dir = root / "outputs" / "data"
    fig_dir = root / "outputs" / "figures"
    output = root / "outputs" / "SPEAD_Phoneme_Analysis_Report.pdf"
    summaries = rows(data_dir / "transcript_and_ngram_summary.csv")
    phones = rows(data_dir / "phone_counts_and_contexts.csv")
    cue_phones = rows(data_dir / "cue_as_target_phone" / "phone_counts_and_contexts.csv")
    projections = rows(data_dir / "corpus_projected_phone_tokens.csv")
    variants = rows(data_dir / "pronunciation_variant_sensitivity.csv")
    divergences = rows(data_dir / "distribution_divergence_summary.csv")
    benchmarks = rows(data_dir / "benchmark_comparison.csv")
    metadata = json.loads((data_dir / "metadata_analysis.json").read_text(encoding="utf-8"))
    analysis = json.loads((data_dir / "phoneme_analysis.json").read_text(encoding="utf-8"))
    by_script = {x["script"]: x for x in summaries}
    by_phone = {x["phone"]: x for x in phones}
    cue_by_phone = {x["phone"]: x for x in cue_phones}
    by_projection = {x["phone"]: x for x in projections}
    div_by_name = {x["comparison"]: x for x in divergences}
    lp, df, comb = by_script["LP_script"], by_script["df_script"], by_script["combined"]
    ref_cov = analysis["results"][2]["reference_coverage"]
    comb_tri_total = int(comb["within_word_triphones"])
    comb_tri_le2 = int(comb["within_word_triphone_singletons"]) + int(comb["within_word_triphone_doubletons"])
    comb_tri_le2_pct = 100.0 * comb_tri_le2 / comb_tri_total
    cue_deltas = []
    for row in phones:
        p = row["phone"]
        diff = int(cue_by_phone[p]["df_count"]) - int(row["df_count"])
        if diff != 0:
            cue_deltas.append(f"{p} {diff:+d}".replace("+", "＋").replace("-", "−"))

    report = SimpleDocTemplate(
        str(output), pagesize=letter, leftMargin=0.82 * inch, rightMargin=0.82 * inch,
        topMargin=0.72 * inch, bottomMargin=0.68 * inch,
        title="SPEAD Phoneme Coverage and ASR Suitability Audit",
        author="OpenAI",
    )
    story = []

    story += [
        Spacer(1, 0.55 * inch),
        Paragraph("SPEAD", ParagraphStyle("brand", parent=st["h2"], textColor=TEAL, fontSize=12)),
        Paragraph("Phoneme Coverage and<br/>ASR Suitability Audit", st["title"]),
        Paragraph(
            "A reproducible CMU/ARPAbet analysis of the low-phoneme and "
            "phoneme-diverse recording scripts", st["subtitle"],
        ),
        callout(
            st, "Research question.",
            "What phonetic material is present, how varied are its contexts, and "
            "is the design sufficient for diagnostic ASR phoneme analysis?",
            LIGHT_TEAL,
        ),
        Spacer(1, 0.42 * inch),
        Paragraph("<b>Prepared:</b> July 23, 2026", st["body"]),
        Paragraph("<b>Inventory:</b> 39-phone stress-stripped CMU/ARPAbet", st["body"]),
        Paragraph(
            "<b>Canonical pronunciation:</b> first entry in pinned CMUdict; "
            "dictionary-variant bounds retained", st["body"],
        ),
        Spacer(1, 0.25 * inch),
        Paragraph(
            "<font color='#5B6770'>Scope note: this is a transcript-level phonological "
            "audit. Allophonic realization and ASR confusion require the audio, "
            "alignments, and recognition hypotheses.</font>", st["body"],
        ),
        PageBreak(),
        Paragraph("Executive verdict", st["h1"]),
    ]
    kpis = []
    for value, label, fill in [
        (f'{int(df["observed_phones_canonical"])}/39', "DF inventory", LIGHT_TEAL),
        (f'{int(lp["observed_phones_canonical"])}/39', "LP inventory", LIGHT_BLUE),
        (f'{float(comb["within_word_diphone_reference_coverage_pct"]):.1f}%', "combined diphones", LIGHT_GOLD),
        (f'{float(comb["within_word_triphone_reference_coverage_pct"]):.1f}%', "combined triphones", LIGHT_RED),
    ]:
        kpis.append([
            Table(
                [[Paragraph(value, st["kpi"])], [Paragraph(label, st["kpi_label"])]],
                colWidths=[1.62 * inch],
                style=TableStyle([
                    ("BACKGROUND", (0, 0), (-1, -1), fill),
                    ("TOPPADDING", (0, 0), (-1, 0), 7),
                    ("BOTTOMPADDING", (0, 1), (-1, -1), 7),
                ]),
            )
        ])
    kpi_table = Table([[x[0] for x in kpis]], colWidths=[1.67 * inch] * 4)
    story += [
        kpi_table, Spacer(1, 8),
        callout(
            st, "Decision.",
            "The phoneme-diverse (DF) script is sufficient for exploratory, "
            "speaker-diverse monophone and broad-class ASR robustness profiling. "
            "It is not sufficient for comprehensive context-conditioned diphone/"
            "triphone analysis, allophonic analysis, or cross-language claims.",
        ),
        Spacer(1, 7),
    ]
    story += bullets(st, [
        "DF covers all 39 phones. Its weakest phones are UH and ZH (5 tokens each; 2/5 DF UH tokens—pure, sure—shift to ER in some GenAm accents), OY (7), Y (11), CH (17), and JH (21).",
        f'LP is not literally low-inventory: it covers {int(lp["observed_phones_canonical"])} of 39 phones, missing only ZH, and tracks DF closely (r = {float(div_by_name["LP_script vs df_script"]["pearson_r"]):.3f}). It is better described as phoneme-skewed and context-poor.',
        f'Combined, {int(comb["within_word_diphones"]):,} of {ref_cov["reference_within_word_diphones"]:,} CMUdict-attested within-word diphones are observed ({float(comb["within_word_diphone_reference_coverage_pct"]):.1f}%), but only {comb_tri_total:,} of {ref_cov["reference_within_word_triphones"]:,} triphones ({float(comb["within_word_triphone_reference_coverage_pct"]):.1f}%).',
        f'Of {comb_tri_total:,} observed combined triphones, {comb_tri_le2:,} ({comb_tri_le2_pct:.1f}%) occur only once or twice. Repeating text across speakers adds acoustic sampling, not new phonotactic contexts.',
        "Metadata support age, gender-code, and race-code summaries, but not accent, native language, dialect region, or actual script assignment.",
    ])
    story += [
        Paragraph("Sufficiency at a glance", st["h2"]),
        table(st, ["Analytic goal", "Judgment", "Why"], [
            ["Inventory audit", "Yes", "DF 39/39; LP 38/39; cue sensitivity is small, though function-word variant bounds are wide."],
            ["Exploratory monophone robustness", "Conditional yes", "100 DF speakers can provide acoustic replication, subject to audio quality and split design."],
            ["Stable rare-phone estimates", "No", "Several DF phones have 5–11 tokens per script and few lexical contexts."],
            ["Diphones", "Limited", f'Combined within-word reference coverage is {float(comb["within_word_diphone_reference_coverage_pct"]):.1f}%.'],
            ["Triphones", "No", f'Coverage is {float(comb["within_word_triphone_reference_coverage_pct"]):.1f}%; {comb_tri_le2_pct:.1f}% of observed types occur ≤2 times.'],
            ["Allophones", "No from text", "Needs aligned audio and manual phonetic audit."],
            ["Cross-language transfer", "No", "English-only inventory; no language/accent metadata."],
            ["General ASR training", "No", "Two repeated scripts lack lexical and domain breadth."],
        ], [1.5, 1.2, 4.0], font_size=7.1),
        PageBreak(),
        Paragraph("1. Inputs, definitions, and reproducibility", st["h1"]),
        Paragraph(
            "This audit treats each script as written content, not as observed speech. "
            "Words extracted from the source PDFs (excluding truncated stutter fragments "
            "shi... and s-) are mapped to a pinned CMU Pronouncing Dictionary. The pipeline "
            "summarizes inventory, word position, lexical contexts, diphones, triphones, "
            "benchmark alignment, and participant metadata.", st["body"],
        ),
        table(st, ["Input", "Role", "Audit treatment"], [
            ["LP_script.pdf", "Quiet-story script", f'{int(lp["word_tokens"]):,} word tokens; source retained.'],
            ["df_script.pdf", "Phoneme-diverse script", f'{int(df["word_tokens"]):,} lexical tokens ({int(df["excluded_fragment_tokens"])} stutters excluded); source retained.'],
            ["SPEAD_metadata.csv", "100 participant rows", "Schema and value audit; invalid age flagged."],
            ["collection_protocol.json", "Declared assumptions", "DF = 100 speakers; LP = 18; not inferable from CSV."],
        ], [1.55, 1.75, 3.4]),
        Paragraph("Pronunciation and counting rules", st["h2"]),
    ]
    story += bullets(st, [
        "Inventory: conventional 39-phone American-English CMU/ARPAbet; stress digits stripped for segment counts and retained in a separate stressed-vowel table.",
        "Canonical pronunciation: first CMUdict entry; minimum/maximum phone-count bounds span every listed dictionary variant.",
        "Manual entries: metronome and companionable. Transparent possessive, plural, third-person, -ed, and -ing morphology is explicitly handled; stutter fragments (shi..., s-) are excluded and 'A' in 'from A to Z' uses EY1. Remaining OOV count is zero.",
        "Primary mode reads printed cue symbols as ordinary lexical items. A sensitivity mode treats quoted s, sh, th, p, k, l, and ee cues as target phones.",
        "Reference denominators are unique within-word n-gram types in the pinned dictionary package (126,046 words). Utterance-bounded cross-word n-grams are exported separately.",
    ])
    story += [
        callout(
            st, "Interpretation boundary.",
            "A dictionary predicts intended phone categories. It cannot establish "
            "actual reductions, misreadings, coarticulation, or allophones.", LIGHT_BLUE,
        ),
        Spacer(1, 5),
        Paragraph("2. Monophone inventory and density", st["h1"]),
    ]
    script_rows = []
    for row in (lp, df, comb):
        label = {"LP_script": "LP", "df_script": "DF", "combined": "Combined"}[row["script"]]
        missing = "ZH" if label == "LP" else "None"
        script_rows.append([
            label, f'{int(row["word_tokens"]):,}', f'{int(row["word_types"]):,}',
            f'{int(row["phone_tokens"]):,}', f'{int(row["observed_phones_canonical"])}/39',
            missing, f'{float(row["normalized_phone_entropy"]):.3f}',
        ])
    story += [
        table(st, ["Script", "Words", "Types", "Phones", "Inventory", "Missing", "Norm. entropy"],
              script_rows, [0.7, 0.7, 0.7, 0.8, 0.9, 0.8, 1.1]),
        Spacer(1, 5),
        figure(st, fig_dir / "fig01_phone_inventory_and_density.png",
               "Figure 1. Canonical monophone counts and normalized density. DF reaches the full inventory; LP misses ZH."),
        Paragraph(
            "Inventory coverage alone is a weak sufficiency criterion. A phone may "
            "be present but concentrated in one word, one position, or one neighboring "
            "context. High-frequency AH, T, S, N, and L dominate, while several "
            "contrastive phones receive only single-digit or low-double-digit exposure.",
            st["body"],
        ),
        Paragraph("Rare-phone audit", st["h2"]),
    ]
    rare_rows = []
    for phone in ["UH", "ZH", "OY", "Y", "CH", "JH", "TH", "SH", "NG"]:
        r = by_phone[phone]
        rare_rows.append([
            phone, r["lp_count"], r["lp_unique_words"], r["df_count"],
            r["df_unique_words"], f'{float(r["df_per_1000_phones"]):.1f}',
            f'{r["df_unique_left_contexts"]}/{r["df_unique_right_contexts"]}',
        ])
    story += [
        table(st, ["Phone", "LP n", "LP words", "DF n", "DF words", "DF /1k", "DF L/R ctx"],
              rare_rows, [0.7, 0.65, 0.9, 0.65, 0.9, 0.8, 1.0]),
        Spacer(1, 4),
        figure(st, fig_dir / "fig02_rare_phone_zoom.png",
               "Figure 2. Low-count phones require special scrutiny because a handful of lexical items can dominate the estimate."),
        Paragraph("3. Lexical and positional variation", st["h1"]),
        Paragraph(
            "In DF, ZH occurs five times in five words (casual, treasure, pleasure, "
            "leisure, measure). OY occurs seven times but in only two word types "
            "(voice six times; joins once). UH occurs five times across wooden, push, "
            "pure, sure, and good—and two of those five (pure, sure) shift to /ER/ in "
            "many General American accents, leaving only three dialect-robust tokens. "
            "The categories are present, but their environments remain narrow.", st["body"],
        ),
        figure(st, fig_dir / "fig05_df_phone_lexical_diversity.png",
               "Figure 3. DF token count versus lexical diversity. Phones below the diagonal are concentrated in repeated words."),
        figure(st, fig_dir / "fig06_word_position_coverage.png",
               "Figure 4. Word-position coverage. Combined, 25 of 39 phones occur initially, medially, and finally; OY, UH, and ZH remain position-constrained."),
        table(st, ["Script", "All 3 positions", "Only 1 position", "Absent"], [
            ["LP", "23", "OY, UH, Y", "ZH"],
            ["DF", "24", "OY, UH, ZH", "None"],
            ["Combined", "25", "OY, UH, ZH", "None"],
        ], [1.0, 1.3, 2.2, 2.2]),
        callout(
            st, "Research consequence.",
            "A pooled phone error rate can hide failures tied to word position, "
            "coarticulation, stress, or a single lexical item. Stratification is essential.",
        ),
        Spacer(1, 4),
        Paragraph("4. Diphone and triphone coverage", st["h1"]),
    ]
    ngrams = []
    for r in (lp, df, comb):
        label = {"LP_script": "LP", "df_script": "DF", "combined": "Combined"}[r["script"]]
        ngrams.append([
            label, r["within_word_diphones"],
            f'{float(r["within_word_diphone_reference_coverage_pct"]):.2f}%',
            f'{r["within_word_diphone_singletons"]}/{r["within_word_diphone_doubletons"]}',
            r["within_word_triphones"],
            f'{float(r["within_word_triphone_reference_coverage_pct"]):.2f}%',
            f'{r["within_word_triphone_singletons"]}/{r["within_word_triphone_doubletons"]}',
        ])
    story += [
        table(st, ["Script", "Diphones", "% ref.", "1×/2×", "Triphones", "% ref.", "1×/2×"],
              ngrams, [0.7, 0.8, 0.75, 0.9, 0.8, 0.75, 0.9]),
        Spacer(1, 5),
        figure(st, fig_dir / "fig03_within_word_diphone_heatmaps.png",
               "Figure 5. Within-word diphone matrices. Pale cells identify unseen or weakly sampled transitions.", max_height=4.0*inch),
        figure(st, fig_dir / "fig04_ngram_coverage_and_repetition.png",
               "Figure 6. Reference coverage and repetition depth. The sharp triphone drop is the main limit on context-conditioned inference."),
    ]
    di = analysis["overlaps"]["within_word_diphones_lp_vs_df"]
    tri = analysis["overlaps"]["within_word_triphones_lp_vs_df"]
    story += [
        table(st, ["Unit", "LP only", "DF only", "Shared", "Union", "Jaccard"], [
            ["Diphone", di["only_a"], di["only_b"], di["intersection"], di["union"], f'{di["jaccard"]:.3f}'],
            ["Triphone", tri["only_a"], tri["only_b"], tri["intersection"], tri["union"], f'{tri["jaccard"]:.3f}'],
        ], [1.2, 1.0, 1.0, 1.0, 1.0, 1.1]),
        Paragraph(
            f'DF adds {di["only_b"]} within-word diphones and {tri["only_b"]} triphones '
            'absent from LP, yet the combined scripts remain far from a comprehensive '
            'context lattice. Splitting cross-word transitions on sentence/clause '
            f'boundaries yields {int(comb["utterance_bounded_diphones"]):,} diphones '
            f'and {int(comb["utterance_bounded_triphones"]):,} triphones. Exhaustive '
            'coverage is not itself required; the problem is that current gaps and '
            'weak repetitions are not targeted to likely ASR confusions.', st["body"],
        ),
        Paragraph("5. Corpus repetition and participant metadata", st["h1"]),
        Paragraph(
            "Under the project-supplied assumption that 100 speakers read DF and 18 "
            "read LP, raw realization counts can be large. This is valuable for "
            "between-speaker acoustic variability and paired robustness tests. It "
            "does not create new word types, transitions, or prosodic environments.",
            st["body"],
        ),
    ]
    projected = []
    for phone in ("UH", "ZH", "OY", "Y", "CH", "TH", "SH"):
        r = by_projection[phone]
        projected.append([
            phone, r["lp_per_script"], r["lp_declared_speakers"],
            f'{int(r["lp_projected_tokens"]):,}', r["df_per_script"],
            r["df_declared_speakers"], f'{int(r["df_projected_tokens"]):,}',
        ])
    story += [
        table(st, ["Phone", "LP/script", "LP spk.", "LP projected", "DF/script", "DF spk.", "DF projected"],
              projected, [0.65, 0.8, 0.75, 1.05, 0.8, 0.75, 1.05]),
        callout(
            st, "Do not mistake replication for coverage.",
            "One hundred DF readings project to 500 ZH tokens, but all remain "
            "drawn from the same five printed instances and lexical contexts.", LIGHT_RED,
        ),
        Paragraph("Metadata audit", st["h2"]),
        figure(st, fig_dir / "fig07_metadata_distributions.png",
               "Figure 7. Participant distributions. Race values remain uninterpreted codes because no codebook was supplied."),
        table(st, ["Measure", "Result", "Interpretation"], [
            ["Records", "100", "One row per subject identifier."],
            ["Gender codes", "F 30; M 70", "Reported exactly as supplied."],
            ["Valid ages", "99", "Subject 65 has non-numeric Age = P."],
            ["Age", "18–41; mean 24.73; median 22", "Population SD = 6.15."],
            ["Race codes", "A25, B17, C34, H3, I13, M5, O2, P1", "No semantic labels inferred."],
            ["Missing fields", "Accent, language, dialect, script assignment", "Blocks stratified transfer/fairness claims."],
        ], [1.25, 2.15, 3.3]),
        Paragraph("6. Pronunciation-cue and variant sensitivity", st["h1"]),
        Paragraph(
            "A second analysis maps quoted s, sh, th, p, k, l, and ee cues to intended "
            "target phones. Inventory conclusions do not change. Only a few DF counts "
            f'move: {", ".join(cue_deltas)}. In contrast, dictionary-variant ranges '
            'are wide for reduced function-word vowels (shown below).', st["body"],
        ),
        figure(st, fig_dir / "fig08_pronunciation_cue_sensitivity.png",
               "Figure 8. Cue-target minus literal-dictionary counts. The primary verdict is robust to this ambiguity."),
        table(st, ["Phone", "LP variant range", "DF variant range", "Primary driver"], [
            [
                r["phone"],
                f'{r["lp_variant_min"]}–{r["lp_variant_max"]} (can. {r["lp_canonical"]})',
                f'{r["df_variant_min"]}–{r["df_variant_max"]} (can. {r["df_canonical"]})',
                r["sensitivity_note"],
            ]
            for r in variants[:6]
        ], [0.6, 1.5, 1.5, 3.1], font_size=6.8),
        PageBreak(),
        Paragraph("7. Benchmark comparison and methodological credibility", st["h1"]),
        Paragraph(
            "Compared against established speech corpora and passages, DF and LP align "
            f'closely with CMUdict lexicon proportions (DF vs. CMUdict: r = '
            f'{float(div_by_name["df_script vs CMUdict lexicon (126,046 words)"]["pearson_r"]):.3f}, '
            f'JSD = {float(div_by_name["df_script vs CMUdict lexicon (126,046 words)"]["js_divergence_bits"]):.3f} bits) '
            f'and with each other (r = {float(div_by_name["LP_script vs df_script"]["pearson_r"]):.3f}, '
            f'JSD = {float(div_by_name["LP_script vs df_script"]["js_divergence_bits"]):.3f} bits). '
            'Like The Rainbow Passage (~330 words), LP misses only /ZH/. Both scripts '
            'concentrate ~57.3%–57.5% of tokens in the top 10 phones (vs. ~47% in '
            'Mines et al., 1978) and remain well below CMU ARCTIC / L2-ARCTIC '
            '(79.6% diphone, 13.7% triphone coverage).', st["body"],
        ),
        table(st, ["Corpus / Passage", "Scale", "Monophones", "Diphones / Triphones", "Alignment & Metadata"], [
            [
                b["corpus_or_passage"], b["unique_text_scale"], b["monophone_coverage"],
                f'{b["diphone_coverage"]} | {b["triphone_coverage"]}', b["alignments_and_demographics"],
            ]
            for b in benchmarks
        ], [1.25, 1.1, 1.15, 1.65, 1.55], font_size=6.3),
        Spacer(1, 4),
        figure(st, fig_dir / "fig09_variant_and_benchmark_comparison.png",
               "Figure 9. CMUdict variant uncertainty (left) and SPEAD vs. CMUdict lexicon-type distribution (right)."),
        callout(
            st, "Credibility verdict.",
            "Reproducible and credible for script-level inventory and exploratory "
            "monophone-design diagnostics; cannot substitute for acoustic forced "
            "alignment or targeted prompt expansion.", LIGHT_BLUE,
        ),
        PageBreak(),
        Paragraph("8. What the scripts can and cannot support", st["h1"]),
        Paragraph("Supported with the actual audio", st["h2"]),
    ]
    story += bullets(st, [
        "Speaker-disjoint evaluation of broad phone and phonetic-class robustness under controlled degradations.",
        "Paired analysis when the same utterance is retained across clean and degraded conditions.",
        "Model-by-degradation profiling at the monophone level, after transcript and alignment quality control.",
        "Within-speaker LP-versus-DF comparisons for the 18 paired readers, framed as a script-complexity contrast.",
        "Hypothesis generation for a follow-up targeted recording.",
    ])
    story += [Paragraph("Not supported without augmentation", st["h2"])]
    story += bullets(st, [
        "Comprehensive diphone, triphone, or allophone-specific error claims.",
        "Language-universal or cross-language transfer conclusions.",
        "Accent-fairness conclusions, because accent/native-language/dialect labels are absent.",
        "General ASR model training from two repeated scripts.",
        "Causal attribution of errors to phonemes from orthographic counts alone.",
    ])
    audio_audit_dir = root / "outputs" / "audio_audit"
    audio_sum_path = audio_audit_dir / "audio_audit_summary.json"
    mfa_sum_path = audio_audit_dir / "mfa_summary.json"
    if audio_sum_path.exists() and mfa_sum_path.exists():
        audio_sum = json.loads(audio_sum_path.read_text(encoding="utf-8"))
        mfa_sum = json.loads(mfa_sum_path.read_text(encoding="utf-8"))
        mfa_comp = rows(audio_audit_dir / "mfa_vs_intended_phone_comparison.csv")
        mfa_by_p = {r["phone"]: r for r in mfa_comp}
        match_counts = audio_sum.get("matched_script_counts", {})
        flag_counts = audio_sum.get("script_match_flag_counts", {})
        story += [
            Paragraph("Reading-difficulty risk and empirical audio audit", st["h2"]),
            Paragraph(
                f'Auditing {audio_sum["total_audio_files"]} .m4a recordings '
                f'({audio_sum["total_duration_hours"]} h) via Silero + WebRTC VAD, '
                f'{audio_sum["asr_model"]}, and MFA 3.3.9 (english_us_arpa; '
                f'{mfa_sum["chunk_alignment_rate_pct"]}% of {mfa_sum["total_chunks_submitted"]:,} '
                f'chunks aligned, {mfa_sum["total_arpabet_phones_aligned"]:,} phones, '
                f'{mfa_sum["spn_rate_pct"]}% spn) reveals concrete collection and reading gaps:',
                st["body"],
            ),
        ]
        story += bullets(st, [
            f'Script-match flags: {match_counts.get("YES", 0)}/{audio_sum["total_audio_files"]} files matched ({flag_counts.get("MATCHED_CLEAN", 0)} clean, {flag_counts.get("MATCHED_MINOR_DISFLUENCIES", 0)} minor disfluencies); {match_counts.get("NO", 0)} did not match ({flag_counts.get("MISMATCH_HIGH_DIVERGENCE", 0)} high divergence, {flag_counts.get("MISMATCH_PARTIAL_INCOMPLETE", 0)} partial, {flag_counts.get("MISMATCH_SPLIT_PART", 0)} split parts, {flag_counts.get("MISMATCH_DOUBLE_READING_2X", 0)} 2× LP, {flag_counts.get("MISMATCH_OUT_OF_ORDER", 0)} out of order, {flag_counts.get("MISMATCH_SILENT_NO_SPEECH", 0)} silent).',
            f'Missing/duplicate audio: {audio_sum["df_subjects_present"]} DF subjects present (IDs {audio_sum["df_missing_subject_ids_1_to_100"]} absent); df_sub089_LP1/LP2 are byte-identical near-silent files.',
            'VAD/onset issues: Subject 94 (DF, LP1, LP2) has 0.0s speech; Subject 97 starts at 11.13s; Subjects 14, 34, and 82_LP start at 0.000s.',
            'Reading anomalies: Subject 39 read DF pages out of order (97.0% bag recall vs 47.8% linear cov); Subject 85 stopped halfway (44.5% cov); Subject 89 had heavy dropouts (28.8%); Subjects 84, 85, 86, 90 read LP twice per file.',
            'Top missed/stumbled words: sheik\'s, sheep\'s, sixth -> six (dropping /TH/), "sh" cue, companionable, perseveres, soliloquy, enunciates.',
            f'MFA realized shifts (DF): AO {mfa_by_p["AO"]["df_intended_canonical"]} -> {mfa_by_p["AO"]["df_mfa_mean_realized"]}, UW {mfa_by_p["UW"]["df_intended_canonical"]} -> {mfa_by_p["UW"]["df_mfa_mean_realized"]}, AA {mfa_by_p["AA"]["df_intended_canonical"]} -> {mfa_by_p["AA"]["df_mfa_mean_realized"]}; per-speaker minimums dropped to {mfa_by_p["UH"]["df_mfa_min_realized"]} UH and {mfa_by_p["ZH"]["df_mfa_min_realized"]} ZH.',
        ])
        fig10 = fig_dir / "fig10_audio_vad_wer_and_mfa_realized.png"
        if fig10.exists():
            story.append(
                figure(st, fig10, "Figure 10. MFA realized vs. intended DF phone counts (left) and DF speaker WER distribution (right).")
            )
    else:
        story += [
            Paragraph("Reading-difficulty risk and unobserved speaker omissions", st["h2"]),
            Paragraph(
                "No audio recordings or per-speaker transcripts were supplied with this text-only audit.", st["body"],
            ),
        ]
    story += [Paragraph("Recommended audio-analysis protocol", st["h2"])]
    story += numbered(st, [
        "Normalize and verify transcripts against recordings; preserve disfluencies, omissions, and repetitions.",
        "Create speaker-disjoint train/development/test partitions before adaptation; preserve the 18 paired readers as an explicit stratum.",
        "Generate clean-audio alignments, then manually audit rare phones and a random sample.",
        "Apply each degradation to the same clean utterance and record every transform parameter.",
        "Align ASR hypotheses at word and phone levels; report substitutions, deletions, insertions, and confusion matrices.",
        "Model phone error with speaker and lexical item as clustering variables; use speaker-cluster bootstrap intervals and multiple-comparison control.",
        "Report tokens, speakers, word types, neighbor contexts, and word positions for every phone estimate; suppress underpowered cells.",
        "Validate key findings on an independent phonetically designed corpus.",
    ])
    story += [
        Paragraph("Targeted script augmentation", st["h2"]),
        table(st, ["Design target", "Next-round recommendation"], [
            ["Rare phones", "10–20 distinct lexical items per target phone."],
            ["Word position", "Initial, medial, final where English phonotactics permit."],
            ["Neighbor context", "≥10 distinct left and ≥10 distinct right contexts per priority phone."],
            ["Transitions", "Use exported missing/low-count diphone and triphone tables."],
            ["Prosody", "Multiple carrier sentences, rates, prominence patterns, phrase positions."],
            ["Metadata", "Balance relevant strata and store accent/language/dialect/script fields."],
            ["Quality control", "Pilot-record, align, and manually inspect before scaling."],
        ], [1.4, 5.3]),
        Paragraph(
            "These are design targets, not universal statistical thresholds. Required "
            "counts depend on the effect size, clustering, degradation variance, "
            "comparison count, and desired precision.", st["body"],
        ),
        Paragraph("9. Limitations", st["h1"]),
    ]
    story += bullets(st, [
        "CMUdict is American-English and contains alternate pronunciations, errors, and omissions. Pinning makes the analysis reproducible, not infallible.",
        "The first listed pronunciation is canonical; Section 6 and the workbook export all-variant bounds and dialect-fragility notes (including UH in pure/sure).",
        "Performance directions, truncated stutters (shi..., s-), and cue letters create interpretation choices; stutters are excluded and cue sensitivity is exported.",
        "Within-word reference coverage is lexical-type coverage, not all theoretically possible or naturally frequent sequences.",
        "Scripts specify intended text, not realized speech; no audio or ASR hypotheses were supplied.",
        "The 100/18 script assignment is a supplied protocol assumption, not verified by SPEAD_metadata.csv.",
    ])
    story += [
        Paragraph("10. Reproduce the analysis", st["h1"]),
        Paragraph(
            "The companion package contains exact inputs, pinned dependencies, "
            "configuration, extracted text, programs, machine-readable results, "
            "figures, workbook and report builders, and integrity hashes. From the "
            "package root:", st["body"],
        ),
        callout(st, "", "<font name='Courier'>bash run_all.sh</font>", PALE),
        Spacer(1, 5),
        Paragraph(
            "Every displayed figure is generated from exported CSV results. Both "
            "report editions are generated from the same tables and figures.", st["body"],
        ),
        Paragraph("References", st["h1"]),
        Paragraph(
            "CMU Pronouncing Dictionary repository — "
            "<link href='https://github.com/cmusphinx/cmudict' color='#2D6A91'>"
            "https://github.com/cmusphinx/cmudict</link>", st["body"],
        ),
        Paragraph(
            "TIMIT Acoustic-Phonetic Continuous Speech Corpus, LDC93S1 — "
            "<link href='https://catalog.ldc.upenn.edu/LDC93S1' color='#2D6A91'>"
            "https://catalog.ldc.upenn.edu/LDC93S1</link>", st["body"],
        ),
        Paragraph(
            "NISTIR 4930: TIMIT design and context coverage rationale — "
            "<link href='https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir4930.pdf' color='#2D6A91'>"
            "https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir4930.pdf</link>", st["body"],
        ),
        Paragraph(
            "Kominek &amp; Black (2004): CMU ARCTIC speech synthesis databases — "
            "<link href='https://festvox.org/cmu_arctic/' color='#2D6A91'>"
            "https://festvox.org/cmu_arctic/</link>", st["body"],
        ),
        Paragraph(
            "Zhao et al. (2018): L2-ARCTIC non-native English speech corpus — "
            "<link href='https://psi.engr.tamu.edu/l2-arctic-corpus/' color='#2D6A91'>"
            "https://psi.engr.tamu.edu/l2-arctic-corpus/</link>", st["body"],
        ),
        Paragraph(
            "Klumpp et al. (2022): Common Phone multilingual acoustic corpus — "
            "<link href='https://aclanthology.org/2022.lrec-1.81/' color='#2D6A91'>"
            "https://aclanthology.org/2022.lrec-1.81/</link>", st["body"],
        ),
        Paragraph(
            "Mines, Hanson &amp; Shoup (1978): Frequency of Occurrence of Phonemes in Conversational English — "
            "<link href='https://pubmed.ncbi.nlm.nih.gov/732398/' color='#2D6A91'>"
            "https://pubmed.ncbi.nlm.nih.gov/732398/</link>", st["body"],
        ),
        Paragraph("Deliverable map", st["h2"]),
        table(st, ["Component", "Location"], [
            ["Inputs", "inputs/"], ["Dependencies and protocol", "requirements.txt, package-lock.json, config/"],
            ["Executable analysis", "scripts/ and run_all.sh"], ["Data results", "outputs/data/"],
            ["Figures", "outputs/figures/"], ["Workbook", "outputs/SPEAD_Phoneme_Analysis.xlsx"],
            ["Reports", "outputs/SPEAD_Phoneme_Analysis_Report.docx and .pdf"],
            ["Integrity hashes", "SHA256SUMS.txt"],
        ], [2.0, 4.7]),
    ]

    report.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(output)
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    build(args.root.resolve())


if __name__ == "__main__":
    main()
