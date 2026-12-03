#!/usr/bin/env python3
"""Portable openpyxl builder for SPEAD_Phoneme_Analysis.xlsx."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


NAVY = "17324D"
PALE = "EAF0F6"
LIGHT = "F6F8FA"
GOLD_BG = "FFF7E0"
GOLD_FG = "6B4F00"
BORDER_COLOR = "D9E2EC"
INK = "1F2933"
WHITE = "FFFFFF"


def parse_typed_csv(path: Path) -> list[list]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        raw_rows = list(csv.reader(handle))
    typed = []
    for row_idx, row in enumerate(raw_rows):
        if not any(cell != "" for cell in row):
            continue
        out_row = []
        for val in row:
            if row_idx == 0 or val == "":
                out_row.append(val)
            elif val == "true":
                out_row.append(True)
            elif val == "false":
                out_row.append(False)
            else:
                try:
                    num = int(val)
                    out_row.append(num)
                except ValueError:
                    try:
                        num_f = float(val)
                        out_row.append(num_f)
                    except ValueError:
                        out_row.append(val)
        typed.append(out_row)
    return typed


def thin_border() -> Border:
    side = Side(style="thin", color=BORDER_COLOR)
    return Border(left=side, right=side, top=side, bottom=side)


def style_table_sheet(ws, rows: list[list], freeze_cell: str = "A2", num_fmt: str | None = None) -> None:
    ws.views.sheetView[0].showGridLines = False
    header_fill = PatternFill("solid", fgColor=NAVY)
    header_font = Font(name="Calibri", size=10, bold=True, color=WHITE)
    body_font = Font(name="Calibri", size=10, color=INK)
    alt_fill = PatternFill("solid", fgColor=LIGHT)
    border = thin_border()

    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row, start=1):
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.border = border
            if r_idx == 1:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(vertical="center", wrap_text=True)
            else:
                cell.font = body_font
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                if r_idx % 2 == 1:
                    cell.fill = alt_fill
                if num_fmt and isinstance(val, float):
                    cell.number_format = num_fmt

    ws.row_dimensions[1].height = 28
    for c_idx in range(1, len(rows[0]) + 1):
        max_len = max(len(str(rows[r][c_idx - 1])) for r in range(min(len(rows), 80)))
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max(max_len + 3, 10), 42)
    ws.freeze_panes = freeze_cell


def build_workbook(root: Path) -> Path:
    data_dir = root / "outputs" / "data"
    fig_dir = root / "outputs" / "figures"
    out_path = root / "outputs" / "SPEAD_Phoneme_Analysis.xlsx"

    wb = Workbook()
    summary = wb.active
    summary.title = "Executive Summary"
    summary.views.sheetView[0].showGridLines = False

    ngram_rows = parse_typed_csv(data_dir / "transcript_and_ngram_summary.csv")
    ngram_ws = wb.create_sheet("Ngram Summary")
    style_table_sheet(ngram_ws, ngram_rows, freeze_cell="B2", num_fmt="0.00")

    # Executive Summary banner.
    summary.merge_cells("A1:N1")
    summary["A1"] = "SPEAD Script Phoneme Coverage Audit"
    summary["A1"].fill = PatternFill("solid", fgColor=NAVY)
    summary["A1"].font = Font(name="Calibri", size=16, bold=True, color=WHITE)
    summary["A1"].alignment = Alignment(vertical="center")
    summary.row_dimensions[1].height = 32

    summary.merge_cells("A2:N2")
    summary["A2"] = (
        "CMU/ARPAbet 39-phone analysis | literal dictionary with disfluency-fragment cleanup | "
        "benchmark & variant sensitivity included"
    )
    summary["A2"].fill = PatternFill("solid", fgColor=PALE)
    summary["A2"].font = Font(name="Calibri", size=10, italic=True, color=NAVY)
    summary["A2"].alignment = Alignment(vertical="center", wrap_text=True)
    summary.row_dimensions[2].height = 24

    summary.merge_cells("A4:N4")
    summary["A4"] = (
        "Verdict: DF is adequate for exploratory monophone-level diagnostics across speakers, "
        "but neither script is sufficient for comprehensive context-conditioned diphone/triphone analysis, "
        "allophonic analysis, or cross-language transfer claims."
    )
    summary["A4"].fill = PatternFill("solid", fgColor=GOLD_BG)
    summary["A4"].font = Font(name="Calibri", size=11, bold=True, color=GOLD_FG)
    summary["A4"].alignment = Alignment(vertical="center", wrap_text=True)
    summary.row_dimensions[4].height = 42

    cards = [
        ("A6:C6", "A7:C8", "DF phone inventory", "='Ngram Summary'!I3", "0"),
        ("E6:G6", "E7:G8", "LP phone inventory", "='Ngram Summary'!I2", "0"),
        ("I6:K6", "I7:K8", "Combined diphone coverage", "='Ngram Summary'!U4/100", "0.0%"),
        ("L6:N6", "L7:N8", "Combined triphone coverage", "='Ngram Summary'!V4/100", "0.0%"),
    ]
    border = thin_border()
    for label_rng, val_rng, label, formula, num_fmt in cards:
        summary.merge_cells(label_rng)
        top_left = label_rng.split(":")[0]
        summary[top_left] = label
        summary[top_left].fill = PatternFill("solid", fgColor=PALE)
        summary[top_left].font = Font(name="Calibri", size=10, bold=True, color=NAVY)
        summary[top_left].alignment = Alignment(horizontal="center", vertical="center")

        summary.merge_cells(val_rng)
        val_tl = val_rng.split(":")[0]
        summary[val_tl] = formula
        summary[val_tl].font = Font(name="Calibri", size=20, bold=True, color=NAVY)
        summary[val_tl].alignment = Alignment(horizontal="center", vertical="center")
        summary[val_tl].number_format = num_fmt
        summary[val_tl].border = border

    summary.merge_cells("A10:N10")
    summary["A10"] = "Key findings"
    summary["A10"].fill = PatternFill("solid", fgColor=NAVY)
    summary["A10"].font = Font(name="Calibri", size=11, bold=True, color=WHITE)

    findings = [
        "DF covers all 39 phones, but /UH/ and /ZH/ occur 5 times each (and 2/5 DF /UH/ tokens—pure, sure—shift to /ER/ in some GenAm accents); /OY/ occurs 7 times across 2 words.",
        "LP covers 38 of 39 phones, omits /ZH/, and tracks DF's monophone profile closely (r=0.898, JSD=0.026 bits); it is phoneme-skewed rather than low-inventory.",
        "Combined within-word coverage is 499/1,271 CMUdict-attested diphones (39.3%) and 1,086/17,720 triphones (6.13%), well below CMU ARCTIC (79.6% diphones, 13.7% triphones).",
        "Repeated speakers add acoustic replication, not new lexical/phonotactic contexts; utterance-bounded filtering removes 171 spurious cross-sentence combined triphones.",
        "Metadata contains 100 rows (Subject 65 Age='P'; race codes unlabelled; native language, accent, dialect, and script assignment absent).",
    ]
    for idx, text in enumerate(findings, start=11):
        summary.merge_cells(f"A{idx}:N{idx}")
        cell = summary[f"A{idx}"]
        cell.value = text
        cell.fill = PatternFill("solid", fgColor=LIGHT)
        cell.font = Font(name="Calibri", size=10, color=INK)
        cell.alignment = Alignment(vertical="center", wrap_text=True)
        summary.row_dimensions[idx].height = 28

    for col_idx in range(1, 15):
        summary.column_dimensions[get_column_letter(col_idx)].width = 11.5

    for img_name, anchor in [
        ("fig02_rare_phone_zoom.png", "A17"),
        ("fig09_variant_and_benchmark_comparison.png", "H17"),
    ]:
        img_path = fig_dir / img_name
        if img_path.exists():
            img = XLImage(str(img_path))
            img.width = 480
            img.height = 240
            summary.add_image(img, anchor)

    # Data sheets.
    sheet_specs = [
        ("Phone Inventory", "phone_counts_and_contexts.csv", "D2", "0.00"),
        ("Variant Sensitivity", "pronunciation_variant_sensitivity.csv", "B2", "0.0"),
        ("Distribution Divergence", "distribution_divergence_summary.csv", "B2", "0.000"),
        ("Benchmark Comparison", "benchmark_comparison.csv", "B2", None),
        ("Diphone Matrix LP", "diphone_matrix_within_word_lp.csv", "B2", "0"),
        ("Diphone Matrix DF", "diphone_matrix_within_word_df.csv", "B2", "0"),
        ("Diphone Matrix All", "diphone_matrix_within_word_combined.csv", "B2", "0"),
        ("Diphone List Combined", "diphones_within_word_combined.csv", "A2", "0"),
        ("Triphone List Combined", "triphones_within_word_combined.csv", "A2", "0"),
        ("Metadata Audit", "metadata_distributions.csv", "A2", "0.00"),
    ]
    for title, csv_name, freeze, fmt in sheet_specs:
        csv_path = data_dir / csv_name
        if csv_path.exists():
            ws = wb.create_sheet(title)
            style_table_sheet(ws, parse_typed_csv(csv_path), freeze_cell=freeze, num_fmt=fmt)

    audio_dir = root / "outputs" / "audio_audit"
    audio_specs = [
        ("Script Match Flags", "script_match_flags.csv", "B2", "0.00"),
        ("Audio VAD & ASR", "audio_vad_and_asr_per_file.csv", "B2", "0.00"),
        ("Subject Audio Summary", "subject_script_summary.csv", "B2", "0.00"),
        ("MFA Realized Phones", "mfa_vs_intended_phone_comparison.csv", "B2", "0.00"),
    ]
    for title, csv_name, freeze, fmt in audio_specs:
        csv_path = audio_dir / csv_name
        if csv_path.exists():
            ws = wb.create_sheet(title)
            style_table_sheet(ws, parse_typed_csv(csv_path), freeze_cell=freeze, num_fmt=fmt)

    wb.save(out_path)
    print(out_path)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", nargs="?", default=".")
    args = parser.parse_args()
    build_workbook(Path(args.root).resolve())


if __name__ == "__main__":
    main()
