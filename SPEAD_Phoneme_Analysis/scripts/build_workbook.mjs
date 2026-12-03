#!/usr/bin/env node
/* Build the auditable XLSX workbook from generated CSV/PNG outputs. */

import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

Error.stackTraceLimit = 0;

const root = path.resolve(process.argv[2] ?? ".");
const dataDir = path.join(root, "outputs", "data");
const figureDir = path.join(root, "outputs", "figures");
const outPath = path.join(root, "outputs", "SPEAD_Phoneme_Analysis.xlsx");
const qaDir = path.join(root, "qa", "workbook");
await fs.mkdir(qaDir, { recursive: true });

function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        field += '"';
        i += 1;
      } else if (char === '"') quoted = false;
      else field += char;
    } else if (char === '"') quoted = true;
    else if (char === ",") {
      row.push(field);
      field = "";
    } else if (char === "\n") {
      row.push(field.replace(/\r$/, ""));
      rows.push(row);
      row = [];
      field = "";
    } else field += char;
  }
  if (field || row.length) {
    row.push(field);
    rows.push(row);
  }
  return rows.filter((r) => r.some((x) => x !== ""));
}

function typedRows(rows) {
  return rows.map((row, rowIndex) =>
    row.map((value) => {
      if (rowIndex === 0 || value === "") return value;
      if (value === "true") return true;
      if (value === "false") return false;
      const number = Number(value);
      return Number.isFinite(number) && value.trim() !== "" ? number : value;
    }),
  );
}

async function loadCsv(name) {
  return typedRows(parseCsv(await fs.readFile(path.join(dataDir, name), "utf8")));
}

function colName(index) {
  let n = index + 1;
  let name = "";
  while (n > 0) {
    n -= 1;
    name = String.fromCharCode(65 + (n % 26)) + name;
    n = Math.floor(n / 26);
  }
  return name;
}

const workbook = Workbook.create();
const NAVY = "#17324D";
const BLUE = "#4C78A8";
const RED = "#E45756";
const GREEN = "#59A14F";
const PALE = "#EAF0F6";
const GOLD = "#F2CF5B";
const LIGHT = "#F6F8FA";
const BORDER = "#D9E2EC";
const WHITE = "#FFFFFF";
const BODY_FONT = "Aptos";

function title(sheet, range, text, subtitle = null) {
  sheet.mergeCells(range);
  sheet.getRange(range).values = [[text]];
  sheet.getRange(range).format = {
    fill: NAVY,
    font: { name: BODY_FONT, size: 18, bold: true, color: WHITE },
    verticalAlignment: "center",
    rowHeight: 34,
  };
  if (subtitle) {
    const endCol = range.split(":")[1].replace(/\d+/g, "");
    sheet.mergeCells(`A2:${endCol}2`);
    sheet.getRange(`A2:${endCol}2`).values = [[subtitle]];
    sheet.getRange(`A2:${endCol}2`).format = {
      fill: PALE,
      font: { name: BODY_FONT, size: 10, italic: true, color: NAVY },
      wrapText: true,
      rowHeight: 30,
    };
  }
}

function styleDataSheet(sheet, rows, options = {}) {
  const rowCount = rows.length;
  const colCount = rows[0].length;
  const endCol = colName(colCount - 1);
  sheet.getRangeByIndexes(0, 0, rowCount, colCount).values = rows;
  sheet.getRange(`A1:${endCol}1`).format = {
    fill: NAVY,
    font: { name: BODY_FONT, bold: true, color: WHITE },
    wrapText: true,
    rowHeight: 34,
    verticalAlignment: "center",
  };
  if (rowCount > 1) {
    sheet.getRange(`A2:${endCol}${rowCount}`).format = {
      font: { name: BODY_FONT, size: 10, color: "#1F2933" },
      verticalAlignment: "center",
    };
  }
  sheet.getRange(`A1:${endCol}${rowCount}`).format.borders = {
    insideHorizontal: { style: "thin", color: BORDER },
    bottom: { style: "thin", color: BORDER },
  };
  sheet.freezePanes.freezeRows(1);
  sheet.showGridLines = false;
  if (options.autofit !== false) {
    sheet.getRange(`A1:${endCol}${Math.min(rowCount, 200)}`).format.autofitColumns();
  }
  return { rowCount, colCount, endCol };
}

// Summary sheet.
const summary = workbook.worksheets.add("Executive Summary");
const ngramSheet = workbook.worksheets.add("Ngram Summary");
summary.showGridLines = false;
title(
  summary,
  "A1:N1",
  "SPEAD Script Phoneme Coverage Audit",
  "CMU/ARPAbet 39-phone analysis | literal dictionary reading | generated from the two supplied scripts",
);
summary.getRange("A4:N4").merge();
summary.getRange("A4").values = [[
  "Verdict: DF is adequate for exploratory monophone-level diagnostics across speakers, but neither script is sufficient for comprehensive context-conditioned diphone/triphone analysis, allophonic analysis, or cross-language transfer claims.",
]];
summary.getRange("A4:N4").format = {
  fill: "#FFF7E0",
  font: { name: BODY_FONT, size: 11, bold: true, color: "#6B4F00" },
  wrapText: true,
  rowHeight: 52,
  verticalAlignment: "center",
};

const cards = [
  ["A6:C6", "A7:C8", "DF phone inventory", "='Ngram Summary'!I3", "0"],
  ["E6:G6", "E7:G8", "LP phone inventory", "='Ngram Summary'!I2", "0"],
  ["I6:K6", "I7:K8", "Combined diphone coverage", "='Ngram Summary'!U4/100", "0.0%"],
  ["L6:N6", "L7:N8", "Combined triphone coverage", "='Ngram Summary'!V4/100", "0.0%"],
];
for (const [labelRange, valueRange, label, formula, numberFormat] of cards) {
  summary.mergeCells(labelRange);
  summary.getRange(labelRange).values = [[label]];
  summary.getRange(labelRange).format = {
    fill: PALE,
      font: { name: BODY_FONT, size: 10, bold: true, color: NAVY },
    horizontalAlignment: "center",
    verticalAlignment: "center",
  };
  summary.mergeCells(valueRange);
  summary.getRange(valueRange).formulas = [[formula]];
  summary.getRange(valueRange).format = {
    fill: WHITE,
    font: { name: BODY_FONT, size: 22, bold: true, color: NAVY },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    borders: { preset: "outside", style: "thin", color: BORDER },
    numberFormat,
  };
}

summary.getRange("A10:N10").merge();
summary.getRange("A10").values = [["Key findings"]];
summary.getRange("A10:N10").format = {
  fill: NAVY,
  font: { name: BODY_FONT, size: 12, bold: true, color: WHITE },
};
const findings = [
  ["DF covers all 39 phones, but /UH/ and /ZH/ occur only 5 times each; /OY/ occurs 7 times."],
  ["LP covers 38 of 39 phones, omits /ZH/, and has only one /Y/ and two /OY/ tokens."],
  ["Combined within-word coverage is 499/1,271 CMUdict-attested diphones (39.3%) and 1,086/17,720 triphones (6.13%)."],
  ["Among observed combined within-word triphones, 561 occur once and 199 occur twice; repeated speakers add acoustic samples but not new linguistic contexts."],
  ["The metadata has 100 records, but subject 65 has invalid Age='P'; native language, accent, dialect, and script assignment are absent."],
];
for (let index = 0; index < findings.length; index += 1) {
  const row = 11 + index;
  summary.getRange(`A${row}:N${row}`).merge();
  summary.getRange(`A${row}`).values = [findings[index]];
}
summary.getRange(`A11:N${10 + findings.length}`).format = {
  fill: LIGHT,
  font: { name: BODY_FONT, size: 10, color: "#1F2933" },
  wrapText: true,
  rowHeight: 33,
  borders: { preset: "inside", style: "thin", color: BORDER },
};

async function addImage(sheet, file, from, extent) {
  const data = await fs.readFile(file);
  const dataUrl = `data:image/png;base64,${data.toString("base64")}`;
  sheet.images.add({ dataUrl, anchor: { from, extent } });
}
await addImage(
  summary,
  path.join(figureDir, "fig02_rare_phone_zoom.png"),
  { row: 17, col: 0 },
  { widthPx: 430, heightPx: 250 },
);
await addImage(
  summary,
  path.join(figureDir, "fig04_ngram_coverage_and_repetition.png"),
  { row: 17, col: 7 },
  { widthPx: 430, heightPx: 250 },
);
summary.getRange("A1:N38").format.columnWidth = 11;
summary.getRange("A1:N38").format.rowHeight = 22;
summary.getRange("A1:N4").format.columnWidth = 12;
summary.freezePanes.freezeRows(2);

// Machine-readable data sheets.
const phoneRows = await loadCsv("phone_counts_and_contexts.csv");
const phoneSheet = workbook.worksheets.add("Phone Inventory");
const phoneGeom = styleDataSheet(phoneSheet, phoneRows, { autofit: false });
phoneSheet.getRange(`A1:A${phoneGeom.rowCount}`).format.columnWidth = 9;
phoneSheet.getRange(`B1:C${phoneGeom.rowCount}`).format.columnWidth = 13;
phoneSheet.getRange(`D1:${phoneGeom.endCol}${phoneGeom.rowCount}`).format.columnWidth = 12;
phoneSheet.getRange(`D2:${phoneGeom.endCol}${phoneGeom.rowCount}`).format.numberFormat = "0.00";
phoneSheet.freezePanes.freezeColumns(3);
phoneSheet.getRange(`D2:D${phoneGeom.rowCount}`).conditionalFormats.add("dataBar", { color: BLUE });
phoneSheet.getRange(`O2:O${phoneGeom.rowCount}`).conditionalFormats.add("dataBar", { color: RED });
phoneSheet.getRange(`Z2:Z${phoneGeom.rowCount}`).conditionalFormats.add("dataBar", { color: GREEN });

const ngramRows = await loadCsv("transcript_and_ngram_summary.csv");
const ngramGeom = styleDataSheet(ngramSheet, ngramRows, { autofit: false });
ngramSheet.getRange(`A1:A${ngramGeom.rowCount}`).format.columnWidth = 16;
ngramSheet.getRange(`B1:${ngramGeom.endCol}${ngramGeom.rowCount}`).format.columnWidth = 15;
ngramSheet.getRange(`U2:V${ngramGeom.rowCount}`).format.numberFormat = "0.00";

for (const [slug, label] of [["lp", "Diphone Matrix LP"], ["df", "Diphone Matrix DF"], ["combined", "Diphone Matrix All"]]) {
  const rows = await loadCsv(`diphone_matrix_within_word_${slug}.csv`);
  const sheet = workbook.worksheets.add(label);
  const geom = styleDataSheet(sheet, rows, { autofit: false });
  sheet.getRange(`A1:A${geom.rowCount}`).format.columnWidth = 11;
  sheet.getRange(`B1:${geom.endCol}${geom.rowCount}`).format.columnWidth = 4.2;
  sheet.getRange(`A2:${geom.endCol}${geom.rowCount}`).format.rowHeight = 18;
  sheet.getRange(`B2:${geom.endCol}${geom.rowCount}`).conditionalFormats.add("colorScale", {
    criteria: [
      { type: "lowestValue", color: "#FFFFFF" },
      { type: "percentile", value: 70, color: "#9EC1E6" },
      { type: "highestValue", color: "#17324D" },
    ],
  });
  sheet.freezePanes.freezeColumns(1);
}

const diphoneCombined = await loadCsv("diphones_within_word_combined.csv");
const diphoneSheet = workbook.worksheets.add("Diphone List Combined");
const diphoneGeom = styleDataSheet(diphoneSheet, diphoneCombined);
diphoneSheet.getRange(`E2:E${diphoneGeom.rowCount}`).conditionalFormats.add("dataBar", { color: BLUE });

const triphoneCombined = await loadCsv("triphones_within_word_combined.csv");
const triphoneSheet = workbook.worksheets.add("Triphone List Combined");
const triphoneGeom = styleDataSheet(triphoneSheet, triphoneCombined);
triphoneSheet.getRange(`F2:F${triphoneGeom.rowCount}`).conditionalFormats.add("dataBar", { color: RED });

const metadataRows = await loadCsv("metadata_distributions.csv");
const metadataSheet = workbook.worksheets.add("Metadata Audit");
title(metadataSheet, "A1:H1", "SPEAD Metadata Audit", "Codes are preserved exactly; no race-code labels are inferred.");
metadataSheet.getRangeByIndexes(3, 0, metadataRows.length, metadataRows[0].length).values = metadataRows;
metadataSheet.getRange("A4:D4").format = {
  fill: NAVY,
  font: { name: BODY_FONT, bold: true, color: WHITE },
};
metadataSheet.getRange(`A4:D${metadataRows.length + 3}`).format.borders = {
  insideHorizontal: { style: "thin", color: BORDER },
};
metadataSheet.getRange("F4:H8").values = [
  ["Audit item", "Result", "Interpretation"],
  ["Records", 100, "All subject IDs 1-100 are present"],
  ["Valid ages", 99, "Subject 65 has Age='P'"],
  ["Age range", "18-41", "No older-adult coverage"],
  ["Missing metadata", "Language/accent/dialect", "Cross-language transfer cannot be tested"],
];
metadataSheet.getRange("F4:H4").format = {
  fill: NAVY,
  font: { name: BODY_FONT, bold: true, color: WHITE },
};
metadataSheet.getRange("F4:H8").format.wrapText = true;
metadataSheet.getRange("A1:H20").format.columnWidth = 18;
metadataSheet.getRange("H4:H8").format.columnWidth = 34;
metadataSheet.freezePanes.freezeRows(4);
metadataSheet.showGridLines = false;

const assumptions = workbook.worksheets.add("Methods and Assumptions");
title(assumptions, "A1:H1", "Methods and Assumptions", "Read this sheet before interpreting phone or context counts.");
const assumptionRows = [
  ["Item", "Decision / limitation"],
  ["Inventory", "CMU/ARPAbet 39-phone American-English inventory; stress removed for segment counts."],
  ["Pronunciation", "First CMUdict pronunciation is canonical; min/max columns show sensitivity across dictionary variants."],
  ["Manual OOV rules", "metronome and companionable are supplied manually; transparent possessive, plural/third-person, and -ing fallbacks are coded."],
  ["Quoted sound labels", "Primary results use literal dictionary reading. A second complete output directory tests s/sh/th/P/K/ee as isolated target phones."],
  ["Diphone/triphone reference", "Unique within-word types attested in the pinned CMU dictionary package; this is lexical type coverage, not natural-speech frequency coverage."],
  ["Speaker projections", "DF=100 and LP=18 are declared protocol counts; metadata does not encode script assignment."],
  ["Independence", "Repeating one script across speakers increases acoustic samples but does not add new lexical, positional, or phonotactic contexts."],
  ["Allophones", "Not recoverable from text. Requires audio, forced alignment, pronunciation-variant handling, and manual audit."],
  ["Cross-language transfer", "Not supported by English-only scripts or the supplied metadata."],
];
assumptions.getRangeByIndexes(3, 0, assumptionRows.length, 2).values = assumptionRows;
assumptions.getRange("A4:B4").format = {
  fill: NAVY,
  font: { name: BODY_FONT, bold: true, color: WHITE },
};
assumptions.getRange(`A5:B${assumptionRows.length + 3}`).format = {
  fill: LIGHT,
  font: { name: BODY_FONT, size: 10, color: "#1F2933" },
  wrapText: true,
  rowHeight: 42,
  verticalAlignment: "center",
  borders: { preset: "inside", style: "thin", color: BORDER },
};
assumptions.getRange("A1:A20").format.columnWidth = 24;
assumptions.getRange("B1:B20").format.columnWidth = 92;
assumptions.showGridLines = false;
assumptions.freezePanes.freezeRows(4);

const sources = workbook.worksheets.add("Sources");
title(sources, "A1:C1", "Sources", "Primary inputs and external methodological references");
const sourceRows = [
  ["Source", "Use", "Location"],
  ["LP_script.pdf", "Low-phoneme script text", "inputs/LP_script.pdf"],
  ["df_script.pdf", "Phoneme-rich script text", "inputs/df_script.pdf"],
  ["SPEAD_metadata.csv", "Participant metadata audit", "inputs/SPEAD_metadata.csv"],
  ["CMUdict", "Pronunciation inventory and lexical n-gram reference", "https://github.com/cmusphinx/cmudict"],
  ["TIMIT LDC93S1", "Reference design benchmark for phonetically rich read speech", "https://catalog.ldc.upenn.edu/LDC93S1"],
  ["NISTIR 4930", "TIMIT corpus design and context-coverage rationale", "https://nvlpubs.nist.gov/nistpubs/Legacy/IR/nistir4930.pdf"],
];
sources.getRangeByIndexes(3, 0, sourceRows.length, 3).values = sourceRows;
sources.getRange("A4:C4").format = {
  fill: NAVY,
  font: { name: BODY_FONT, bold: true, color: WHITE },
};
sources.getRange(`A5:C${sourceRows.length + 3}`).format = {
  wrapText: true,
  font: { name: BODY_FONT, size: 10, color: "#1F2933" },
  rowHeight: 36,
  borders: { preset: "inside", style: "thin", color: BORDER },
};
sources.getRange("A1:A15").format.columnWidth = 24;
sources.getRange("B1:B15").format.columnWidth = 44;
sources.getRange("C1:C15").format.columnWidth = 64;
sources.showGridLines = false;

// Compact inspection and formula error scan.
const check = await workbook.inspect({
  kind: "table",
  range: "Executive Summary!A1:N16",
  include: "values,formulas",
  tableMaxRows: 20,
  tableMaxCols: 14,
});
await fs.writeFile(path.join(qaDir, "summary_inspect.ndjson"), check.ndjson);
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
await fs.writeFile(path.join(qaDir, "formula_errors.ndjson"), errors.ndjson);

const previewRanges = {
  "Executive Summary": "A1:N38",
  "Ngram Summary": "A1:V4",
  "Phone Inventory": "A1:AJ40",
  "Diphone Matrix LP": "A1:AN40",
  "Diphone Matrix DF": "A1:AN40",
  "Diphone Matrix All": "A1:AN40",
  "Diphone List Combined": "A1:E60",
  "Triphone List Combined": "A1:F60",
  "Metadata Audit": "A1:H20",
  "Methods and Assumptions": "A1:B14",
  Sources: "A1:C11",
};
for (const sheet of workbook.worksheets.items) {
  const preview = await workbook.render({
    sheetName: sheet.name,
    range: previewRanges[sheet.name],
    scale: sheet.name.startsWith("Diphone Matrix") ? 0.8 : 1,
    format: "png",
  });
  await fs.writeFile(
    path.join(qaDir, `${sheet.name.replaceAll(" ", "_")}.png`),
    new Uint8Array(await preview.arrayBuffer()),
  );
}

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outPath);
console.log(outPath);
