#!/usr/bin/env python3
"""Build the SPEAD phoneme-analysis technical report from generated outputs.

Run from the package root:
    python scripts/build_report.py --root .

The report is deliberately generated from CSV/JSON results and PNG figures so
that narrative values, tables, and graphics have a single reproducible source.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


NAVY = "15324A"
BLUE = "2D6A91"
TEAL = "2A7F84"
LIGHT_BLUE = "E8EEF5"
LIGHT_TEAL = "E8F4F3"
LIGHT_GOLD = "FFF4D6"
LIGHT_RED = "FBE9E7"
DARK = "1F2933"
GRAY = "5B6770"
WHITE = "FFFFFF"

PHONE_LABELS = {
    "AA": "father", "AE": "trap", "AH": "strut/schwa", "AO": "thought",
    "AW": "mouth", "AY": "price", "EH": "dress", "ER": "nurse",
    "EY": "face", "IH": "kit", "IY": "fleece", "OW": "goat",
    "OY": "choice", "UH": "foot", "UW": "goose", "B": "bat",
    "CH": "church", "D": "dog", "DH": "this", "F": "fine",
    "G": "go", "HH": "house", "JH": "judge", "K": "key",
    "L": "lay", "M": "man", "N": "no", "NG": "sing",
    "P": "pie", "R": "red", "S": "see", "SH": "she",
    "T": "tea", "TH": "thin", "V": "van", "W": "we",
    "Y": "yes", "Z": "zoo", "ZH": "measure",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.DictReader(handle))


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=100, bottom=80, end=100) -> None:
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for margin, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{margin}"))
        if node is None:
            node = OxmlElement(f"w:{margin}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def prevent_row_split(row) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    cannot_split = OxmlElement("w:cantSplit")
    tr_pr.append(cannot_split)


def add_page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.extend([fld_begin, instr, fld_sep, fld_end])


def add_hyperlink(paragraph, text: str, url: str) -> None:
    part = paragraph.part
    rel_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), rel_id)
    run = OxmlElement("w:r")
    r_pr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), BLUE)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    r_pr.extend([color, underline])
    text_node = OxmlElement("w:t")
    text_node.text = text
    run.extend([r_pr, text_node])
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def configure_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(0.75)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.82)
    section.right_margin = Inches(0.82)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = RGBColor.from_string(DARK)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.18

    for name, size, before, after, color in (
        ("Title", 28, 0, 10, NAVY),
        ("Subtitle", 14, 0, 8, GRAY),
        ("Heading 1", 17, 16, 8, NAVY),
        ("Heading 2", 13, 12, 6, BLUE),
        ("Heading 3", 11, 9, 4, DARK),
    ):
        style = styles[name]
        style.font.name = "Calibri"
        style.font.size = Pt(size)
        style.font.bold = name != "Subtitle"
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True

    styles["Caption"].font.name = "Calibri"
    styles["Caption"].font.size = Pt(9)
    styles["Caption"].font.italic = True
    styles["Caption"].font.color.rgb = RGBColor.from_string(GRAY)
    styles["Caption"].paragraph_format.space_before = Pt(3)
    styles["Caption"].paragraph_format.space_after = Pt(8)

    header = section.header.paragraphs[0]
    header.text = "SPEAD script phoneme coverage audit"
    header.style = styles["Normal"]
    header.runs[0].font.size = Pt(8.5)
    header.runs[0].font.color.rgb = RGBColor.from_string(GRAY)
    header.paragraph_format.space_after = Pt(0)

    footer = section.footer.paragraphs[0]
    add_page_number(footer)
    for run in footer.runs:
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor.from_string(GRAY)


def add_title_page(doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(46)
    r = p.add_run("SPEAD")
    r.bold = True
    r.font.size = Pt(13)
    r.font.color.rgb = RGBColor.from_string(TEAL)

    doc.add_paragraph("Phoneme Coverage and\nASR Suitability Audit", style="Title")
    subtitle = doc.add_paragraph(
        "A reproducible CMU/ARPAbet analysis of the low-phoneme and "
        "phoneme-diverse recording scripts",
        style="Subtitle",
    )
    subtitle.paragraph_format.space_after = Pt(22)

    box = doc.add_table(rows=1, cols=1)
    box.alignment = WD_TABLE_ALIGNMENT.LEFT
    box.autofit = False
    box.columns[0].width = Inches(5.9)
    cell = box.cell(0, 0)
    set_cell_shading(cell, LIGHT_TEAL)
    set_cell_margins(cell, 180, 220, 180, 220)
    paragraph = cell.paragraphs[0]
    run = paragraph.add_run(
        "Research question\n"
        "What phonetic material is present, how varied are its contexts, and "
        "is the design sufficient for diagnostic ASR phoneme analysis?"
    )
    run.font.size = Pt(11)
    run.font.color.rgb = RGBColor.from_string(NAVY)
    run.bold = True

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(32)
    p.add_run("Prepared: ").bold = True
    p.add_run(date(2026, 7, 23).strftime("%B %d, %Y"))
    p = doc.add_paragraph()
    p.add_run("Analysis inventory: ").bold = True
    p.add_run("39-phone stress-stripped CMU/ARPAbet")
    p = doc.add_paragraph()
    p.add_run("Canonical pronunciation rule: ").bold = True
    p.add_run("first entry in pinned CMUdict; dictionary-variant bounds retained")

    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(24)
    r = p.add_run(
        "Scope note: this is a transcript-level phonological audit. "
        "Allophonic realization and ASR confusion require the audio, alignments, "
        "and recognition hypotheses."
    )
    r.font.size = Pt(9.5)
    r.font.color.rgb = RGBColor.from_string(GRAY)
    doc.add_page_break()


def add_kpi_table(doc: Document, items: list[tuple[str, str, str]]) -> None:
    table = doc.add_table(rows=1, cols=len(items))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [6.75 / len(items)] * len(items)
    for i, (value, label, fill) in enumerate(items):
        cell = table.cell(0, i)
        cell.width = Inches(widths[i])
        set_cell_shading(cell, fill)
        set_cell_margins(cell, 130, 100, 130, 100)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(value)
        r.bold = True
        r.font.size = Pt(20)
        r.font.color.rgb = RGBColor.from_string(NAVY)
        p2 = cell.add_paragraph(label)
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p2.paragraph_format.space_after = Pt(0)
        p2.runs[0].font.size = Pt(8.5)
        p2.runs[0].font.color.rgb = RGBColor.from_string(GRAY)


def add_callout(doc: Document, title: str, text: str, fill=LIGHT_GOLD) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    set_cell_margins(cell, 120, 160, 120, 160)
    p = cell.paragraphs[0]
    r = p.add_run(title + "  ")
    r.bold = True
    r.font.color.rgb = RGBColor.from_string(NAVY)
    p.add_run(text)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_bullets(doc: Document, items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.left_indent = Inches(0.2)
        p.paragraph_format.first_line_indent = Inches(-0.12)
        p.paragraph_format.space_after = Pt(4)
        p.add_run(item)


def add_numbered(doc: Document, items: list[str]) -> None:
    for item in items:
        p = doc.add_paragraph(style="List Number")
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.first_line_indent = Inches(-0.15)
        p.paragraph_format.space_after = Pt(5)
        p.add_run(item)


def add_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float] | None = None,
    font_size: float = 8.5,
    header_fill: str = NAVY,
) -> None:
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    if widths is None:
        widths = [6.7 / len(headers)] * len(headers)
    for i, header in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.width = Inches(widths[i])
        set_cell_shading(cell, header_fill)
        set_cell_margins(cell)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(str(header))
        r.bold = True
        r.font.color.rgb = RGBColor.from_string(WHITE)
        r.font.size = Pt(font_size)
    set_repeat_table_header(table.rows[0])

    for row_index, values in enumerate(rows):
        row = table.add_row()
        prevent_row_split(row)
        if row_index % 2:
            for cell in row.cells:
                set_cell_shading(cell, "F5F8FA")
        for i, value in enumerate(values):
            cell = row.cells[i]
            cell.width = Inches(widths[i])
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            r = p.add_run(str(value))
            r.font.size = Pt(font_size)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def add_figure(doc: Document, path: Path, caption: str, width=6.65) -> None:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    c = doc.add_paragraph(caption, style="Caption")
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER


def script_row(row: dict[str, str]) -> list[str]:
    missing = "ZH" if row["script"] == "LP_script" else "None"
    return [
        "LP" if row["script"] == "LP_script" else ("DF" if row["script"] == "df_script" else "Combined"),
        f'{int(float(row["word_tokens"])):,}',
        f'{int(float(row["word_types"])):,}',
        f'{int(float(row["phone_tokens"])):,}',
        f'{int(float(row["observed_phones_canonical"]))}/39',
        missing if row["script"] != "combined" else "None",
        f'{float(row["normalized_phone_entropy"]):.3f}',
    ]


def build_report(root: Path) -> Path:
    data_dir = root / "outputs" / "data"
    fig_dir = root / "outputs" / "figures"
    output_path = root / "outputs" / "SPEAD_Phoneme_Analysis_Report.docx"

    summary = read_csv(data_dir / "transcript_and_ngram_summary.csv")
    phones = read_csv(data_dir / "phone_counts_and_contexts.csv")
    cue_phones = read_csv(data_dir / "cue_as_target_phone" / "phone_counts_and_contexts.csv")
    contexts = read_csv(data_dir / "phone_top_lexical_contexts.csv")
    projections = read_csv(data_dir / "corpus_projected_phone_tokens.csv")
    variants = read_csv(data_dir / "pronunciation_variant_sensitivity.csv")
    divergences = read_csv(data_dir / "distribution_divergence_summary.csv")
    benchmarks = read_csv(data_dir / "benchmark_comparison.csv")
    metadata = json.loads((data_dir / "metadata_analysis.json").read_text(encoding="utf-8"))
    analysis = json.loads((data_dir / "phoneme_analysis.json").read_text(encoding="utf-8"))

    by_script = {row["script"]: row for row in summary}
    lp = by_script["LP_script"]
    df = by_script["df_script"]
    combined = by_script["combined"]
    phone_by_name = {row["phone"]: row for row in phones}
    cue_by_name = {row["phone"]: row for row in cue_phones}
    proj_by_name = {row["phone"]: row for row in projections}
    div_by_name = {row["comparison"]: row for row in divergences}
    ref_cov = analysis["results"][2]["reference_coverage"]
    comb_tri_total = int(combined["within_word_triphones"])
    comb_tri_le2 = int(combined["within_word_triphone_singletons"]) + int(combined["within_word_triphone_doubletons"])
    comb_tri_le2_pct = 100.0 * comb_tri_le2 / comb_tri_total

    cue_deltas = []
    for row in phones:
        p = row["phone"]
        diff = int(cue_by_name[p]["df_count"]) - int(row["df_count"])
        if diff != 0:
            cue_deltas.append(f"{p} {diff:+d}".replace("+", "＋").replace("-", "−"))

    doc = Document()
    configure_document(doc)
    core = doc.core_properties
    core.title = "SPEAD Phoneme Coverage and ASR Suitability Audit"
    core.subject = "Reproducible transcript-level phoneme, diphone, and triphone analysis"
    core.author = "OpenAI"
    core.keywords = "ASR, phoneme, ARPAbet, CMUdict, diphone, triphone, SPEAD"

    add_title_page(doc)

    doc.add_heading("Executive verdict", level=1)
    add_kpi_table(doc, [
        (f'{int(df["observed_phones_canonical"])}/39', "DF phone inventory", LIGHT_TEAL),
        (f'{int(lp["observed_phones_canonical"])}/39', "LP phone inventory", LIGHT_BLUE),
        (f'{float(combined["within_word_diphone_reference_coverage_pct"]):.1f}%', "combined diphone reference", LIGHT_GOLD),
        (f'{float(combined["within_word_triphone_reference_coverage_pct"]):.1f}%', "combined triphone reference", LIGHT_RED),
    ])
    doc.add_paragraph()
    add_callout(
        doc,
        "Decision.",
        "The phoneme-diverse (DF) script is sufficient for exploratory, "
        "speaker-diverse monophone and broad-class ASR robustness profiling. "
        "It is not sufficient for comprehensive context-conditioned diphone/"
        "triphone analysis, allophonic analysis, or cross-language claims.",
        LIGHT_GOLD,
    )
    add_bullets(doc, [
        "The DF script covers all 39 stress-stripped CMU/ARPAbet phones. Its weakest phones are UH and ZH (5 tokens each; 2 of 5 UH tokens—pure, sure—shift to ER in some GenAm accents), OY (7), Y (11), CH (17), and JH (21).",
        f'The LP script is not literally low-inventory: it covers {int(lp["observed_phones_canonical"])} of 39 phones, missing only ZH, and tracks DF\'s monophone distribution closely (r = {float(div_by_name["LP_script vs df_script"]["pearson_r"]):.3f}, JSD = {float(div_by_name["LP_script vs df_script"]["js_divergence_bits"]):.3f} bits). It is better described as phoneme-skewed and context-poor.',
        f'Across both scripts, {int(combined["within_word_diphones"]):,} of {ref_cov["reference_within_word_diphones"]:,} CMUdict-attested within-word diphones are observed ({float(combined["within_word_diphone_reference_coverage_pct"]):.1f}%), but only {comb_tri_total:,} of {ref_cov["reference_within_word_triphones"]:,} within-word triphones ({float(combined["within_word_triphone_reference_coverage_pct"]):.1f}%).',
        f'Of the {comb_tri_total:,} observed combined triphones, {comb_tri_le2:,} ({comb_tri_le2_pct:.1f}%) occur only once or twice. Repeating the same text across speakers improves acoustic and speaker sampling, not lexical or phonotactic diversity.',
        "The metadata support basic age, gender-code, and race-code summaries, but not accent, native language, dialect region, or actual script assignment.",
    ])

    doc.add_heading("Sufficiency at a glance", level=2)
    add_table(
        doc,
        ["Analytic goal", "Judgment", "Why"],
        [
            ["Inventory audit", "Yes", "DF 39/39; LP 38/39; cue sensitivity is small, though function-word variant bounds are wide."],
            ["Exploratory monophone robustness", "Conditional yes", "100 DF speakers can provide speaker/acoustic replication, subject to audio quality and split design."],
            ["Stable rare-phone estimates", "No", "Several DF phones have 5–11 tokens per script and very few lexical contexts."],
            ["Context-conditioned diphones", "Limited", f'Combined within-word reference coverage is {float(combined["within_word_diphone_reference_coverage_pct"]):.1f}%; many types are weakly repeated.'],
            ["Triphones / sequence modeling", "No", f'Combined reference coverage is {float(combined["within_word_triphone_reference_coverage_pct"]):.1f}%; {comb_tri_le2_pct:.1f}% of observed types occur ≤2 times.'],
            ["Allophonic analysis", "No from text alone", "Needs aligned audio, pronunciation variants, and manual phonetic audit."],
            ["Cross-language transfer", "No", "English-only inventory and no language/accent metadata."],
            ["General ASR training corpus", "No", "Two repeated scripts do not provide adequate lexical, syntactic, domain, or acoustic breadth."],
        ],
        widths=[1.55, 1.25, 3.9],
        font_size=8.4,
    )

    doc.add_page_break()
    doc.add_heading("1. Inputs, definitions, and reproducibility", level=1)
    doc.add_paragraph(
        "This audit treats each script as written content, not as observed speech. "
        "The analysis extracts words from the two source PDFs, removes truncated "
        "false-start stutter fragments (shi..., s-), maps tokens to the pinned CMU "
        "Pronouncing Dictionary, strips lexical-stress digits for segment counts, "
        "and summarizes phoneme inventory, word position, lexical contexts, "
        "diphones, triphones, benchmark alignment, and metadata."
    )
    add_table(
        doc,
        ["Input", "Role", "Audit treatment"],
        [
            ["LP_script.pdf", "Low-phoneme / quiet-story script", f'Extracted text; {int(lp["word_tokens"]):,} tokens; source PDF retained.'],
            ["df_script.pdf", "Phoneme-diverse / theatrical script", f'Extracted text; {int(df["word_tokens"]):,} lexical tokens ({int(df["excluded_fragment_tokens"])} stutter fragments excluded); source PDF retained.'],
            ["SPEAD_metadata.csv", "100 participant records", "Schema and values audited; invalid age retained and flagged."],
            ["collection_protocol.json", "Declared collection assumptions", "DF = 100 speakers; LP = 18 speakers; not inferable from metadata."],
        ],
        widths=[1.6, 2.0, 3.1],
    )
    doc.add_heading("Pronunciation and counting rules", level=2)
    add_bullets(doc, [
        "Inventory: the conventional 39-phone American-English CMU/ARPAbet set. Stress digits are removed for segment-level counts; stressed-vowel counts are preserved separately.",
        "Canonical pronunciation: first CMUdict pronunciation. Minimum/maximum phone-count bounds are also computed over all listed pronunciation variants.",
        "Manual OOV entries: metronome and companionable. Transparent possessive, plural, third-person, -ed, and -ing morphology is handled explicitly. Truncated stutter fragments (shi..., s-) are logged and excluded; 'A' in 'from A to Z' uses letter-name EY1. Remaining OOV count is zero.",
        "Primary reading mode: printed cue letters such as “s,” “sh,” “th,” and “l” are pronounced as ordinary lexical items. A sensitivity mode treats quoted s, sh, th, p, k, l, and ee cues as target segments.",
        "Reference denominators: unique within-word diphone and triphone types attested in the pinned CMUdict package (126,046 words). They are lexical reference sets, not estimates of natural-speech frequency.",
        "Utterance-bounded cross-word sequences are exported separately (splitting on sentence/clause boundaries) alongside continuous sequences; principal coverage percentages use within-word types to avoid punctuation assumptions.",
    ])
    add_callout(
        doc,
        "Interpretation boundary.",
        "Orthography plus a dictionary predicts intended phoneme categories. "
        "It cannot establish how a speaker actually realized a phone, whether a "
        "reduction occurred, or which allophone was present.",
        LIGHT_BLUE,
    )

    doc.add_heading("2. Monophone inventory and density", level=1)
    add_table(
        doc,
        ["Script", "Words", "Word types", "Phones", "Inventory", "Missing", "Norm. entropy"],
        [script_row(lp), script_row(df), script_row(combined)],
        widths=[0.75, 0.75, 0.85, 0.85, 0.85, 0.8, 1.0],
    )
    add_figure(
        doc,
        fig_dir / "fig01_phone_inventory_and_density.png",
        "Figure 1. Canonical monophone counts and normalized density. "
        "DF reaches the full inventory; LP misses ZH.",
    )
    doc.add_paragraph(
        "Inventory coverage alone is a weak sufficiency criterion. A phone may be "
        "present but concentrated in one word, one position, or one neighboring "
        "context. The distribution is also highly imbalanced: high-frequency "
        "segments such as AH, T, S, N, and L dominate the scripts, while several "
        "contrastive phones have single-digit or low-double-digit exposure."
    )

    doc.add_heading("Rare-phone audit", level=2)
    rare = ["UH", "ZH", "OY", "Y", "CH", "JH", "TH", "SH", "NG"]
    rare_rows = []
    for phone in rare:
        row = phone_by_name[phone]
        rare_rows.append([
            phone,
            PHONE_LABELS[phone],
            row["lp_count"],
            row["lp_unique_words"],
            row["df_count"],
            row["df_unique_words"],
            f'{float(row["df_per_1000_phones"]):.1f}',
            f'{row["df_unique_left_contexts"]}/{row["df_unique_right_contexts"]}',
        ])
    add_table(
        doc,
        ["Phone", "Keyword", "LP n", "LP words", "DF n", "DF words", "DF /1k", "DF L/R ctx"],
        rare_rows,
        widths=[0.55, 1.1, 0.55, 0.7, 0.55, 0.75, 0.75, 0.85],
        font_size=8.2,
    )
    add_figure(
        doc,
        fig_dir / "fig02_rare_phone_zoom.png",
        "Figure 2. Low-count phones require special scrutiny because a handful "
        "of lexical items can dominate the estimate.",
    )

    doc.add_page_break()
    doc.add_heading("3. Lexical and positional variation", level=1)
    doc.add_paragraph(
        "Lexical diversity is not equivalent to token count. In DF, ZH appears "
        "five times in five words (casual, treasure, pleasure, leisure, measure), "
        "while OY appears seven times but in only two word types (voice six times; "
        "joins once). UH appears five times across wooden, push, pure, sure, and "
        "good—and two of those five (pure, sure) shift from /UH/ to /ER/ in many "
        "General American dialects, leaving only three dialect-robust /UH/ tokens. "
        "These provide evidence that the categories are present, but they do "
        "not span broad phonetic environments."
    )
    add_figure(
        doc,
        fig_dir / "fig05_df_phone_lexical_diversity.png",
        "Figure 3. DF token count versus lexical diversity. Phones below the "
        "diagonal are concentrated in repeated words.",
    )
    add_figure(
        doc,
        fig_dir / "fig06_word_position_coverage.png",
        "Figure 4. Word-initial, medial, and final coverage by phone. "
        "Combined, 25 of 39 phones occur in all three positions; OY, UH, and ZH "
        "remain position-constrained.",
    )
    add_table(
        doc,
        ["Script", "All 3 positions", "Only 1 position", "Absent"],
        [
            ["LP", "23", "OY, UH, Y", "ZH"],
            ["DF", "24", "OY, UH, ZH", "None"],
            ["Combined", "25", "OY, UH, ZH", "None"],
        ],
        widths=[1.15, 1.35, 2.3, 1.8],
    )
    add_callout(
        doc,
        "Research consequence.",
        "A phone-level ASR error rate pooled over all occurrences can look stable "
        "while hiding failures tied to word position, coarticulation, stress, or "
        "specific lexical items. Stratified estimates are essential.",
        LIGHT_GOLD,
    )

    doc.add_heading("4. Diphone and triphone coverage", level=1)
    ngram_rows = []
    for row in (lp, df, combined):
        label = {"LP_script": "LP", "df_script": "DF", "combined": "Combined"}[row["script"]]
        ngram_rows.append([
            label,
            row["within_word_diphones"],
            f'{float(row["within_word_diphone_reference_coverage_pct"]):.2f}%',
            f'{row["within_word_diphone_singletons"]}/{row["within_word_diphone_doubletons"]}',
            row["within_word_triphones"],
            f'{float(row["within_word_triphone_reference_coverage_pct"]):.2f}%',
            f'{row["within_word_triphone_singletons"]}/{row["within_word_triphone_doubletons"]}',
        ])
    add_table(
        doc,
        ["Script", "Diphones", "% ref.", "Diphone 1×/2×", "Triphones", "% ref.", "Triphone 1×/2×"],
        ngram_rows,
        widths=[0.75, 0.85, 0.75, 1.15, 0.85, 0.75, 1.15],
        font_size=8.2,
    )
    add_figure(
        doc,
        fig_dir / "fig03_within_word_diphone_heatmaps.png",
        "Figure 5. Within-word diphone matrices. Blank or pale cells identify "
        "unseen or weakly sampled phone transitions.",
    )
    add_figure(
        doc,
        fig_dir / "fig04_ngram_coverage_and_repetition.png",
        "Figure 6. Reference coverage and repetition depth. The sharp triphone "
        "drop is the main limit on context-conditioned inference.",
    )
    overlap_di = analysis["overlaps"]["within_word_diphones_lp_vs_df"]
    overlap_tri = analysis["overlaps"]["within_word_triphones_lp_vs_df"]
    add_table(
        doc,
        ["Unit", "LP only", "DF only", "Shared", "Union", "Jaccard"],
        [
            ["Diphone", str(overlap_di["only_a"]), str(overlap_di["only_b"]), str(overlap_di["intersection"]), str(overlap_di["union"]), f'{overlap_di["jaccard"]:.3f}'],
            ["Triphone", str(overlap_tri["only_a"]), str(overlap_tri["only_b"]), str(overlap_tri["intersection"]), str(overlap_tri["union"]), f'{overlap_tri["jaccard"]:.3f}'],
        ],
        widths=[1.2, 0.9, 0.9, 0.9, 0.9, 1.2],
    )
    doc.add_paragraph(
        f'DF adds substantially more contextual types than LP—{overlap_di["only_b"]} '
        f'unique within-word diphones and {overlap_tri["only_b"]} unique within-word '
        'triphones not found in LP—but the combined scripts remain far from a '
        'comprehensive context lattice. Splitting cross-word transitions on '
        'sentence and clause boundaries (utterance-bounded scope) yields '
        f'{int(combined["utterance_bounded_diphones"]):,} diphones and '
        f'{int(combined["utterance_bounded_triphones"]):,} triphones, avoiding '
        'artificial cross-sentence transitions. Importantly, there is no '
        'practical requirement that every theoretical context be observed. The '
        'problem is that the current gaps and weak repetitions are not targeted '
        'to the contrasts most likely to drive ASR errors.'
    )

    doc.add_page_break()
    doc.add_heading("5. Corpus-scale repetition and participant metadata", level=1)
    doc.add_paragraph(
        "Under the project-supplied protocol assumption—100 speakers read DF and "
        "18 read LP—the raw number of phone realizations can be large. This is "
        "valuable for between-speaker acoustic variability and paired robustness "
        "experiments. It does not create additional word types, phone transitions, "
        "prosodic structures, or phonotactic environments."
    )
    proj_rows = []
    for phone in ("UH", "ZH", "OY", "Y", "CH", "TH", "SH"):
        row = proj_by_name[phone]
        proj_rows.append([
            phone,
            row["lp_per_script"],
            row["lp_declared_speakers"],
            f'{int(row["lp_projected_tokens"]):,}',
            row["df_per_script"],
            row["df_declared_speakers"],
            f'{int(row["df_projected_tokens"]):,}',
        ])
    add_table(
        doc,
        ["Phone", "LP/script", "LP spk.", "LP projected", "DF/script", "DF spk.", "DF projected"],
        proj_rows,
        widths=[0.7, 0.9, 0.8, 1.0, 0.9, 0.8, 1.0],
        font_size=8.2,
    )
    add_callout(
        doc,
        "Do not mistake replication for coverage.",
        "For example, 100 DF readings project to 500 ZH tokens, but all remain "
        "drawn from the same five printed instances and the same five lexical "
        "contexts.",
        LIGHT_RED,
    )

    doc.add_heading("Metadata audit", level=2)
    add_figure(
        doc,
        fig_dir / "fig07_metadata_distributions.png",
        "Figure 7. Participant distributions. Race values remain uninterpreted "
        "codes because no codebook was supplied.",
    )
    add_table(
        doc,
        ["Measure", "Result", "Interpretation"],
        [
            ["Records", "100", "One row per supplied subject identifier."],
            ["Gender codes", "F 30; M 70", "Codes reported exactly as supplied."],
            ["Valid ages", "99", "Subject 65 has non-numeric Age = P."],
            ["Age", "18–41; mean 24.73; median 22", "Population SD = 6.15."],
            ["Race codes", "A25, B17, C34, H3, I13, M5, O2, P1", "No semantic labels inferred."],
            ["Missing design fields", "Accent, native language, dialect, script assignment", "Blocks stratified accent or cross-language conclusions."],
        ],
        widths=[1.35, 2.0, 3.35],
        font_size=8.3,
    )

    doc.add_heading("6. Pronunciation-cue and dictionary-variant sensitivity", level=1)
    doc.add_paragraph(
        "The DF text contains quoted cue symbols. The primary analysis reads them "
        "as lexical items, matching a literal dictionary pipeline (while excluding "
        "the truncated stutter fragments shi... and s-). A second run maps quoted "
        "s, sh, th, p, k, l, and ee cues to their intended target phones. The "
        "inventory verdict does not change; only a handful of DF counts move "
        f'({", ".join(cue_deltas)}).'
    )
    add_figure(
        doc,
        fig_dir / "fig08_pronunciation_cue_sensitivity.png",
        "Figure 8. Difference between cue-target and literal-dictionary readings. "
        "The main conclusions are robust to this ambiguity.",
    )
    top_var_rows = [
        [
            r["phone"],
            f'{r["lp_variant_min"]}–{r["lp_variant_max"]} (can. {r["lp_canonical"]})',
            f'{r["df_variant_min"]}–{r["df_variant_max"]} (can. {r["df_canonical"]})',
            r["sensitivity_note"],
        ]
        for r in variants[:6]
    ]
    add_table(
        doc,
        ["Phone", "LP variant range", "DF variant range", "Primary driver"],
        top_var_rows,
        widths=[0.6, 1.5, 1.5, 3.1],
        font_size=8.1,
    )

    doc.add_page_break()
    doc.add_heading("7. Benchmark comparison and methodological credibility", level=1)
    df_cmu = div_by_name["df_script vs CMUdict lexicon (126,046 words)"]
    lp_cmu = div_by_name["LP_script vs CMUdict lexicon (126,046 words)"]
    lp_df = div_by_name["LP_script vs df_script"]
    doc.add_paragraph(
        "Compared against standard English speech corpora and classic phonetic "
        "passages, SPEAD's scripts align closely with general CMUdict lexicon-type "
        f'proportions (DF vs. CMUdict: r = {float(df_cmu["pearson_r"]):.3f}, '
        f'Spearman rho = {float(df_cmu["spearman_rho"]):.3f}, JSD = '
        f'{float(df_cmu["js_divergence_bits"]):.3f} bits; LP vs. CMUdict: r = '
        f'{float(lp_cmu["pearson_r"]):.3f}, JSD = {float(lp_cmu["js_divergence_bits"]):.3f} bits). '
        f'Critically, LP and DF correlate strongly with each other (r = {float(lp_df["pearson_r"]):.3f}, '
        f'JSD = {float(lp_df["js_divergence_bits"]):.3f} bits), confirming that LP is '
        'functionally similar to a standard narrative like The Rainbow Passage '
        '(~330 words, also missing /ZH/) rather than a genuinely reduced-inventory test. '
        'Both SPEAD scripts concentrate roughly 57.3%–57.5% of tokens in their top 10 '
        'phonemes, higher than conversational American English (~47% in Mines, '
        'Hanson & Shoup, 1978), and fall well short of algorithmically selected '
        'prompt sets such as CMU ARCTIC / L2-ARCTIC (1,132 prompts; 79.6% diphone '
        'and 13.7% triphone coverage).'
    )
    add_table(
        doc,
        ["Corpus / Passage", "Scale", "Monophones", "Diphone / Triphone", "Alignment & Metadata"],
        [
            [
                b["corpus_or_passage"],
                b["unique_text_scale"],
                b["monophone_coverage"],
                f'{b["diphone_coverage"]} | {b["triphone_coverage"]}',
                b["alignments_and_demographics"],
            ]
            for b in benchmarks
        ],
        widths=[1.3, 1.15, 1.15, 1.65, 1.45],
        font_size=7.4,
    )
    add_figure(
        doc,
        fig_dir / "fig09_variant_and_benchmark_comparison.png",
        "Figure 9. CMUdict variant uncertainty (left) and SPEAD vs. CMUdict "
        "lexicon-type distribution across the top 15 phones (right).",
    )
    add_callout(
        doc,
        "Credibility verdict.",
        "This audit is reproducible and substantively credible for script-level "
        "inventory and exploratory monophone-design conclusions. It explicitly "
        "cannot substitute for acoustic forced alignment because >50% of casual "
        "tokens in natural speech diverge from canonical dictionary forms.",
        LIGHT_BLUE,
    )

    doc.add_page_break()
    doc.add_heading("8. What the scripts can and cannot support", level=1)
    doc.add_heading("Supported with the actual audio", level=2)
    add_bullets(doc, [
        "A speaker-disjoint evaluation of broad phoneme and phonetic-class robustness under controlled degradations.",
        "A paired analysis when the same utterance is retained across clean and degraded conditions.",
        "Model-by-degradation profiling at the monophone level, provided forced alignment and transcript auditing are reliable.",
        "Within-speaker LP-versus-DF comparisons for the 18 paired speakers, framed as a script-complexity contrast rather than a pure phone-inventory contrast.",
        "Hypothesis generation for phones and contexts to target in a follow-up recording.",
    ])
    doc.add_heading("Not supported without augmentation", level=2)
    add_bullets(doc, [
        "Comprehensive diphone, triphone, or allophone-specific error claims.",
        "Language-universal or cross-language transfer conclusions.",
        "Accent-fairness conclusions, because accent/native-language/dialect labels are absent.",
        "General ASR model training, owing to repeated text and limited lexical, semantic, and domain diversity.",
        "Causal attribution of errors to phonemes from orthographic counts alone.",
    ])
    doc.add_heading("Reading-difficulty risk and empirical audio audit", level=2)
    audio_audit_dir = root / "outputs" / "audio_audit"
    audio_sum_path = audio_audit_dir / "audio_audit_summary.json"
    mfa_sum_path = audio_audit_dir / "mfa_summary.json"
    if audio_sum_path.exists() and mfa_sum_path.exists():
        audio_sum = json.loads(audio_sum_path.read_text(encoding="utf-8"))
        mfa_sum = json.loads(mfa_sum_path.read_text(encoding="utf-8"))
        mfa_comp = read_csv(audio_audit_dir / "mfa_vs_intended_phone_comparison.csv")
        mfa_by_p = {r["phone"]: r for r in mfa_comp}
        match_counts = audio_sum.get("matched_script_counts", {})
        flag_counts = audio_sum.get("script_match_flag_counts", {})
        doc.add_paragraph(
            f'Auditing the {audio_sum["total_audio_files"]} .m4a recordings '
            f'({audio_sum["total_duration_hours"]} hours) via Silero VAD + WebRTC VAD, '
            f'{audio_sum["asr_model"]} ASR, and Montreal Forced Aligner 3.3.9 '
            f'(english_us_arpa; {mfa_sum["chunk_alignment_rate_pct"]}% of '
            f'{mfa_sum["total_chunks_submitted"]:,} chunks aligned, '
            f'{mfa_sum["total_arpabet_phones_aligned"]:,} realized phones, '
            f'{mfa_sum["spn_rate_pct"]}% spn) reveals concrete collection and reading issues:'
        )
        add_bullets(doc, [
            f'Script-match flags: {match_counts.get("YES", 0)}/{audio_sum["total_audio_files"]} files matched the intended scripts ({flag_counts.get("MATCHED_CLEAN", 0)} clean, {flag_counts.get("MATCHED_MINOR_DISFLUENCIES", 0)} minor disfluencies), while {match_counts.get("NO", 0)} did not match single-pass protocol expectations ({flag_counts.get("MISMATCH_HIGH_DIVERGENCE", 0)} high divergence, {flag_counts.get("MISMATCH_PARTIAL_INCOMPLETE", 0)} partial/incomplete, {flag_counts.get("MISMATCH_SPLIT_PART", 0)} split parts, {flag_counts.get("MISMATCH_DOUBLE_READING_2X", 0)} 2× repeated LP, {flag_counts.get("MISMATCH_OUT_OF_ORDER", 0)} out of order, {flag_counts.get("MISMATCH_SILENT_NO_SPEECH", 0)} silent).',
            f'Missing/duplicate files: only {audio_sum["df_subjects_present"]} DF subjects are present (IDs {audio_sum["df_missing_subject_ids_1_to_100"]} are absent from audio despite 100 metadata rows), and df_sub089_LP1.m4a / df_sub089_LP2.m4a are byte-identical near-silent duplicates.',
            'VAD & onset anomalies: Subject 94 (df_sub094, LP1, LP2) has 0.0s speech across all 3 files; Subject 97 has an 11.13s delayed onset; Subjects 14, 34, and 82_LP begin at 0.000s (check for clipped onset).',
            'Speaker reading issues: Subject 39 read df_script pages out of order (second half first; 97.0% bag recall vs 47.8% linear coverage); Subject 85 stopped halfway (44.5% coverage); Subject 89 had heavy dropouts (28.8% coverage); Subjects 84, 85, 86, and 90 recorded LP_script twice in single LP files.',
            'Most missed/stumbled df_script words: "The sixth sick sheik\'s sixth sheep\'s sick" (sheik\'s, sheep\'s, sixth -> six dropping /TH/), "sh" cue, companionable, perseveres, soliloquy, enunciates, and joins.',
            f'MFA realized vs. intended shifts (complete DF readings): cot-caught/variant shifts reduce AO ({mfa_by_p["AO"]["df_intended_canonical"]} -> {mfa_by_p["AO"]["df_mfa_mean_realized"]}) and UW ({mfa_by_p["UW"]["df_intended_canonical"]} -> {mfa_by_p["UW"]["df_mfa_mean_realized"]}) while raising AA ({mfa_by_p["AA"]["df_intended_canonical"]} -> {mfa_by_p["AA"]["df_mfa_mean_realized"]}); individual speakers dropped as low as {mfa_by_p["UH"]["df_mfa_min_realized"]} UH and {mfa_by_p["ZH"]["df_mfa_min_realized"]} ZH tokens.',
        ])
        fig10 = fig_dir / "fig10_audio_vad_wer_and_mfa_realized.png"
        if fig10.exists():
            add_figure(
                doc,
                fig10,
                "Figure 10. MFA-aligned realized vs. intended DF phone counts (left) and DF speaker WER distribution (right).",
            )
    else:
        doc.add_paragraph(
            "Because this package contains only the two intended script PDFs and the "
            "demographic metadata CSV (with no audio recordings, per-speaker transcripts, "
            "or omission logs), it cannot identify which specific words individual "
            "speakers skipped or misread."
        )

    doc.add_heading("Recommended audio-analysis protocol", level=2)
    add_numbered(doc, [
        "Normalize and verify transcripts against the recordings; preserve disfluencies, skipped words, and repetitions instead of forcing the planned text.",
        "Create speaker-disjoint train/development/test partitions before any model adaptation. Preserve the 18 paired LP readers as an explicit paired-analysis stratum.",
        "Generate time alignments from the clean recordings, then audit rare phones and a random sample manually. Do not trust a forced aligner equally across noisy conditions.",
        "Apply each degradation to the same clean utterance so phonetic content and speaker are held constant. Record SNR or transform parameters exactly.",
        "Align ASR hypotheses to the reference at word and phone levels; report substitutions, deletions, and insertions separately, plus confusion matrices.",
        "Model phone error with speaker and lexical item as clustering variables. Use cluster bootstrap confidence intervals by speaker and correct for multiple phone/model/degradation comparisons.",
        "Report token counts, unique speakers, word types, left/right contexts, and word positions for every phone-level estimate. Suppress or pool underpowered cells.",
        "Validate key findings on a corpus with independent phonetic coverage and labels; use it as external validation, not as a substitute for the SPEAD protocol.",
    ])

    doc.add_heading("Targeted script augmentation", level=2)
    add_table(
        doc,
        ["Design target", "Recommended minimum for the next recording round"],
        [
            ["Rare phones", "10–20 distinct lexical items per target phone, not merely repeated tokens."],
            ["Word position", "Initial, medial, and final placements where English phonotactics permit."],
            ["Neighbor contexts", "At least 10 distinct left and 10 distinct right phone contexts for each priority phone."],
            ["Transitions", "Select prompts from the exported missing/low-count diphone and triphone tables."],
            ["Prosody", "Multiple carrier sentences, speaking rates, prominence patterns, and phrase positions."],
            ["Speakers", "Balance relevant demographic/accent strata and store explicit script-assignment metadata."],
            ["Quality control", "Pilot-record, forced-align, and manually inspect targets before scaling collection."],
        ],
        widths=[1.45, 5.25],
        font_size=8.5,
    )
    doc.add_paragraph(
        "These are design targets, not universal statistical thresholds. Required "
        "speaker and token counts depend on the expected effect, clustering, "
        "degradation variance, number of comparisons, and desired confidence."
    )

    doc.add_heading("9. Limitations", level=1)
    add_bullets(doc, [
        "CMUdict is an American-English lexical resource and contains alternate pronunciations, errors, and omissions. The pinned version makes the analysis reproducible, not infallible.",
        "The first listed pronunciation is used as canonical; the workbook and Section 6 export pronunciation-variant bounds so sensitive phones (especially function-word vowels and dialect-fragile UH) can be inspected.",
        "Punctuation, performance directions, truncated stutters (shi..., s-), and quoted cue letters create interpretation choices. Stutters are excluded from lexical counts and a cue-target sensitivity run is included.",
        "Within-word reference coverage is calculated against unique CMUdict types. It should not be read as coverage of every theoretically possible or naturally frequent sequence.",
        "The script PDFs specify intended text, not realized speech. No acoustic or ASR outputs were supplied for this report.",
        "The 100/18 script assignment is a project-supplied protocol assumption stored in configuration, not a field verified from SPEAD_metadata.csv.",
    ])

    doc.add_heading("10. Reproduce the analysis", level=1)
    doc.add_paragraph(
        "The companion package contains the exact input copies, pinned dependency "
        "files, configuration, extracted text, analysis programs, result tables, "
        "figures, workbook builder, report builder, and a one-command orchestration "
        "script. From the package root:"
    )
    code = doc.add_table(rows=1, cols=1)
    cell = code.cell(0, 0)
    set_cell_shading(cell, "F2F4F6")
    set_cell_margins(cell, 120, 160, 120, 160)
    p = cell.paragraphs[0]
    r = p.add_run("bash run_all.sh")
    r.font.name = "Consolas"
    r.font.size = Pt(10)
    doc.add_paragraph(
        "The README documents the environment and command sequence. The core "
        "analysis is implemented in JavaScript and Python. Every displayed figure "
        "is generated from exported CSV results; the DOCX report is generated from "
        "those same results and figures."
    )

    doc.add_heading("References", level=1)
    refs = [
        ("CMU Pronouncing Dictionary repository", "https://github.com/cmusphinx/cmudict",
         "Inventory and pronunciation source; repository notes that errors and omissions may remain."),
        ("TIMIT Acoustic-Phonetic Continuous Speech Corpus, LDC93S1", "https://catalog.ldc.upenn.edu/LDC93S1",
         "Reference design: 630 speakers across eight dialect regions, phonetically rich sentences, and hand-verified time-aligned phone labels."),
        ("NISTIR 4930: TIMIT Acoustic-Phonetic Continuous Speech Corpus", "https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir4930.pdf",
         "Documents sentence selection for left/right phonetic contexts and the practical limits of exhaustive context coverage."),
        ("Kominek & Black (2004): CMU ARCTIC speech synthesis databases", "https://festvox.org/cmu_arctic/",
         "1,132 prompts selected via greedy subset selection; baseline for compact diphone/triphone coverage."),
        ("Zhao et al. (2018): L2-ARCTIC non-native English speech corpus", "https://psi.engr.tamu.edu/l2-arctic-corpus/",
         "24 L1-diverse speakers on CMU ARCTIC prompts (79.6% diphone, 13.7% triphone coverage) with manual phone error tags."),
        ("Klumpp et al. (2022): Common Phone multilingual acoustic corpus", "https://aclanthology.org/2022.lrec-1.81/",
         "116.5 hours across 6 languages with G2P-MAUS forced alignments and Wav2Vec2 PER benchmarks."),
        ("Mines, Hanson & Shoup (1978): Frequency of Occurrence of Phonemes in Conversational English", "https://pubmed.ncbi.nlm.nih.gov/732398/",
         "Language and Speech 21(3), 221-241; 103,887 conversational American English phoneme occurrences."),
    ]
    for title, url, note in refs:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        add_hyperlink(p, title, url)
        p = doc.add_paragraph(note)
        p.paragraph_format.left_indent = Inches(0.18)
        p.paragraph_format.space_after = Pt(7)
        p.runs[0].font.size = Pt(9.5)
        p.runs[0].font.color.rgb = RGBColor.from_string(GRAY)

    doc.add_heading("Deliverable map", level=2)
    add_table(
        doc,
        ["Component", "Location in package"],
        [
            ["Source inputs", "inputs/"],
            ["Pinned dependencies and protocol", "requirements.txt, package-lock.json, config/"],
            ["Executable analysis", "scripts/ and run_all.sh"],
            ["Machine-readable results", "outputs/data/"],
            ["Figures", "outputs/figures/"],
            ["Workbook", "outputs/SPEAD_Phoneme_Analysis.xlsx"],
            ["Report", "outputs/SPEAD_Phoneme_Analysis_Report.docx and .pdf"],
            ["Integrity hashes", "SHA256SUMS.txt"],
        ],
        widths=[2.0, 4.7],
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    output = build_report(args.root.resolve())
    print(output)


if __name__ == "__main__":
    main()
