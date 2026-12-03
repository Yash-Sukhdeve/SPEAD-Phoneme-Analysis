import fs from "node:fs";
import path from "node:path";
import { dictionary } from "../node_modules/cmu-pronouncing-dictionary/index.js";

const PHONE_INVENTORY = [
  "AA", "AE", "AH", "AO", "AW", "AY", "EH", "ER", "EY", "IH", "IY",
  "OW", "OY", "UH", "UW",
  "B", "CH", "D", "DH", "F", "G", "HH", "JH", "K", "L", "M", "N",
  "NG", "P", "R", "S", "SH", "T", "TH", "V", "W", "Y", "Z", "ZH",
];

const VOWELS = new Set(PHONE_INVENTORY.slice(0, 15));
const CONSONANT_CLASS = {
  P: "stop", B: "stop", T: "stop", D: "stop", K: "stop", G: "stop",
  CH: "affricate", JH: "affricate",
  F: "fricative", V: "fricative", TH: "fricative", DH: "fricative",
  S: "fricative", Z: "fricative", SH: "fricative", ZH: "fricative", HH: "fricative",
  M: "nasal", N: "nasal", NG: "nasal",
  L: "liquid", R: "liquid",
  W: "glide", Y: "glide",
};

const manual = {
  metronome: ["M EH1 T R AH0 N OW2 M"],
  companionable: ["K AH0 M P AE1 N Y AH0 N AH0 B AH0 L"],
};

const CUE_AS_TARGET_PHONE = {
  s: ["S"],
  sh: ["SH"],
  th: ["TH"],
  p: ["P"],
  k: ["K"],
  l: ["L"],
  ee: ["IY1"],
};

const LETTER_NAME_OVERRIDES = {
  a_letter: ["EY1"],
};

function cleanPron(pron) {
  return pron
    .split("#")[0]
    .trim()
    .split(/\s+/)
    .filter(Boolean);
}

const variants = new Map();
for (const [rawWord, rawPron] of Object.entries(dictionary)) {
  const match = rawWord.match(/^(.*?)(?:\((\d+)\))?$/);
  const word = match[1];
  if (!variants.has(word)) variants.set(word, []);
  variants.get(word).push(cleanPron(rawPron));
}
for (const [word, prons] of Object.entries(manual)) {
  variants.set(word, prons.map(cleanPron));
}

function preprocessText(text) {
  const excludedFragments = [];
  let cleaned = text
    .normalize("NFKC")
    .replace(/\u00ad/g, "")
    .replace(/[‘’]/g, "'");

  // Flag and remove truncated false-start stutter fragments (e.g., "shi...", "s-")
  // before punctuation stripping so they are not misread as lexical words.
  cleaned = cleaned.replace(/\b(shi)(?:…|\.{3})/gi, (match) => {
    excludedFragments.push(match);
    return " ";
  });
  cleaned = cleaned.replace(/\b(s)-(?=\s|[”"']|$)/gi, (match) => {
    excludedFragments.push(match);
    return " ";
  });

  // Preserve the letter-name reading of "A" in "from A to Z" (EY1 vs article AH0).
  cleaned = cleaned.replace(/\bfrom\s+A\s+to\s+Z\b/g, "from a_letter to Z");

  return { cleaned, excludedFragments };
}

function normalizeText(text) {
  return text
    .normalize("NFKC")
    .replace(/\u00ad/g, "")
    .replace(/[‘’]/g, "'")
    .replace(/[–—−]/g, " ")
    .replace(/-/g, " ")
    .replace(/PeterPiperpickedapeckofpickledpeppers/gi,
      "Peter Piper picked a peck of pickled peppers")
    .replace(/\s+/g, " ")
    .trim();
}

function segmentUtterances(text) {
  const { cleaned, excludedFragments } = preprocessText(text);
  const rawSegments = cleaned
    .replace(/PeterPiperpickedapeckofpickledpeppers/gi,
      "Peter Piper picked a peck of pickled peppers")
    .split(/[.!?:;\f–—−]+/);

  const segments = [];
  for (const seg of rawSegments) {
    const segNorm = seg.replace(/-/g, " ").replace(/\s+/g, " ").trim();
    const matches = segNorm.match(/[A-Za-z_]+(?:'[A-Za-z]+)?/g);
    if (matches && matches.length > 0) {
      segments.push(matches.map((x) => x.toLowerCase()));
    }
  }
  return { segments, excludedFragments };
}

function tokenize(text) {
  return segmentUtterances(text).segments.flat();
}

function stripStress(phone) {
  return phone.replace(/[012]$/, "");
}

function possessiveFallback(word) {
  if (!word.endsWith("'s")) return null;
  const base = word.slice(0, -2);
  const baseVars = variants.get(base);
  if (!baseVars) return null;
  const voiceless = new Set(["P", "T", "K", "F", "TH"]);
  const sibilant = new Set(["S", "Z", "SH", "ZH", "CH", "JH"]);
  return baseVars.map((phones) => {
    const last = stripStress(phones.at(-1));
    if (sibilant.has(last)) return [...phones, "IH0", "Z"];
    if (voiceless.has(last)) return [...phones, "S"];
    return [...phones, "Z"];
  });
}

function sSuffixFallback(word) {
  if (!word.endsWith("s") || word.length < 2) return null;
  const candidates = [word.slice(0, -1)];
  if (word.endsWith("es")) candidates.push(word.slice(0, -2));
  const voiceless = new Set(["P", "T", "K", "F", "TH"]);
  const sibilant = new Set(["S", "Z", "SH", "ZH", "CH", "JH"]);
  for (const base of candidates) {
    const baseVars = variants.get(base);
    if (!baseVars) continue;
    return baseVars.map((phones) => {
      const last = stripStress(phones.at(-1));
      if (sibilant.has(last)) return [...phones, "IH0", "Z"];
      if (voiceless.has(last)) return [...phones, "S"];
      return [...phones, "Z"];
    });
  }
  return null;
}

function ingFallback(word) {
  if (!word.endsWith("ing") || word.length < 5) return null;
  const stem = word.slice(0, -3);
  const candidates = [stem, `${stem}e`];
  for (const base of candidates) {
    const baseVars = variants.get(base);
    if (baseVars) return baseVars.map((phones) => [...phones, "IH0", "NG"]);
  }
  return null;
}

function edFallback(word) {
  if (!word.endsWith("ed") || word.length < 4) return null;
  const stem = word.slice(0, -2);
  const candidates = [`${stem}e`, stem];
  const alveolar = new Set(["T", "D"]);
  const voiceless = new Set(["P", "K", "F", "TH", "S", "SH", "CH"]);
  for (const base of candidates) {
    const baseVars = variants.get(base);
    if (!baseVars) continue;
    return baseVars.map((phones) => {
      const last = stripStress(phones.at(-1));
      if (alveolar.has(last)) return [...phones, "IH0", "D"];
      if (voiceless.has(last)) return [...phones, "T"];
      return [...phones, "D"];
    });
  }
  return null;
}

function getVariants(word, cueMode = "literal_dictionary") {
  if (LETTER_NAME_OVERRIDES[word]) {
    return [LETTER_NAME_OVERRIDES[word]];
  }
  if (cueMode === "cue_as_target_phone" && CUE_AS_TARGET_PHONE[word]) {
    return [CUE_AS_TARGET_PHONE[word]];
  }
  return variants.get(word)
    ?? possessiveFallback(word)
    ?? sSuffixFallback(word)
    ?? ingFallback(word)
    ?? edFallback(word);
}

function inc(map, key, amount = 1) {
  map.set(key, (map.get(key) ?? 0) + amount);
}

function entropy(counts) {
  const n = [...counts.values()].reduce((a, b) => a + b, 0);
  let h = 0;
  for (const c of counts.values()) {
    const p = c / n;
    h -= p * Math.log2(p);
  }
  return h;
}

function analyze(name, text, cueMode = "literal_dictionary") {
  const { segments, excludedFragments } = segmentUtterances(text);
  const tokens = segments.flat();
  const oov = new Map();
  const wordCounts = new Map();
  const phoneCounts = new Map(PHONE_INVENTORY.map((p) => [p, 0]));
  const phoneMinCounts = new Map(PHONE_INVENTORY.map((p) => [p, 0]));
  const phoneMaxCounts = new Map(PHONE_INVENTORY.map((p) => [p, 0]));
  const stressedVowels = new Map();
  const wordPhoneSeqs = [];
  const segmentPhoneSeqs = [];
  const phoneWords = new Map(PHONE_INVENTORY.map((p) => [p, new Map()]));
  const altInventory = new Set();
  let altWords = 0;

  for (const segTokens of segments) {
    const segPhones = [];
    for (const word of segTokens) {
      inc(wordCounts, word);
      const prons = getVariants(word, cueMode);
      if (!prons) {
        inc(oov, word);
        continue;
      }
      if (prons.length > 1) altWords += 1;
      for (const p of prons.flat()) altInventory.add(stripStress(p));
      for (const p of PHONE_INVENTORY) {
        const counts = prons.map((pron) => pron.filter((x) => stripStress(x) === p).length);
        inc(phoneMinCounts, p, Math.min(...counts));
        inc(phoneMaxCounts, p, Math.max(...counts));
      }
      const stressed = prons[0];
      const phones = stressed.map(stripStress);
      for (const sp of stressed) {
        const p = stripStress(sp);
        inc(phoneCounts, p);
        inc(phoneWords.get(p), word);
        if (VOWELS.has(p)) inc(stressedVowels, sp);
      }
      wordPhoneSeqs.push({ word, phones, stressed });
      segPhones.push(...phones);
    }
    if (segPhones.length > 0) segmentPhoneSeqs.push(segPhones);
  }

  const allPhones = wordPhoneSeqs.flatMap((x) => x.phones);
  const diphoneCounts = new Map();
  const triphoneCounts = new Map();
  for (let i = 0; i < allPhones.length - 1; i++) {
    inc(diphoneCounts, `${allPhones[i]} ${allPhones[i + 1]}`);
  }
  for (let i = 0; i < allPhones.length - 2; i++) {
    inc(triphoneCounts, `${allPhones[i]} ${allPhones[i + 1]} ${allPhones[i + 2]}`);
  }

  const uttDiphoneCounts = new Map();
  const uttTriphoneCounts = new Map();
  for (const segPhones of segmentPhoneSeqs) {
    for (let i = 0; i < segPhones.length - 1; i++) {
      inc(uttDiphoneCounts, `${segPhones[i]} ${segPhones[i + 1]}`);
    }
    for (let i = 0; i < segPhones.length - 2; i++) {
      inc(uttTriphoneCounts, `${segPhones[i]} ${segPhones[i + 1]} ${segPhones[i + 2]}`);
    }
  }

  const withinDiphoneCounts = new Map();
  const withinTriphoneCounts = new Map();
  const position = new Map(PHONE_INVENTORY.map((p) => [p, { initial: 0, medial: 0, final: 0, singleton: 0 }]));
  const leftContexts = new Map(PHONE_INVENTORY.map((p) => [p, new Set()]));
  const rightContexts = new Map(PHONE_INVENTORY.map((p) => [p, new Set()]));
  for (const { phones } of wordPhoneSeqs) {
    if (phones.length === 1) position.get(phones[0]).singleton += 1;
    else {
      position.get(phones[0]).initial += 1;
      position.get(phones.at(-1)).final += 1;
      for (const p of phones.slice(1, -1)) position.get(p).medial += 1;
    }
    for (let i = 0; i < phones.length; i++) {
      if (i > 0) leftContexts.get(phones[i]).add(phones[i - 1]);
      if (i < phones.length - 1) rightContexts.get(phones[i]).add(phones[i + 1]);
    }
    for (let i = 0; i < phones.length - 1; i++) {
      inc(withinDiphoneCounts, `${phones[i]} ${phones[i + 1]}`);
    }
    for (let i = 0; i < phones.length - 2; i++) {
      inc(withinTriphoneCounts, `${phones[i]} ${phones[i + 1]} ${phones[i + 2]}`);
    }
  }

  const classCounts = new Map();
  for (const [p, c] of phoneCounts) {
    inc(classCounts, VOWELS.has(p) ? "vowel" : CONSONANT_CLASS[p], c);
  }

  const repetitionBins = (counts) => {
    const vals = [...counts.values()];
    return {
      singleton_types: vals.filter((x) => x === 1).length,
      doubleton_types: vals.filter((x) => x === 2).length,
      types_ge_3: vals.filter((x) => x >= 3).length,
      types_ge_5: vals.filter((x) => x >= 5).length,
      types_ge_10: vals.filter((x) => x >= 10).length,
    };
  };

  return {
    name,
    excluded_disfluency_fragments: excludedFragments,
    text_stats: {
      word_tokens: tokens.length,
      word_types: wordCounts.size,
      utterance_segments: segmentPhoneSeqs.length,
      excluded_fragment_tokens: excludedFragments.length,
      in_vocab_tokens: wordPhoneSeqs.length,
      oov_tokens: [...oov.values()].reduce((a, b) => a + b, 0),
      oov_types: oov.size,
      tokens_with_alternate_pronunciations: altWords,
      phone_tokens: allPhones.length,
      observed_phones_canonical: [...phoneCounts].filter(([, c]) => c > 0).length,
      observed_phones_any_dictionary_variant: [...altInventory].filter((p) => PHONE_INVENTORY.includes(p)).length,
      phone_entropy_bits: entropy(new Map([...phoneCounts].filter(([, c]) => c > 0))),
      normalized_phone_entropy: entropy(new Map([...phoneCounts].filter(([, c]) => c > 0))) / Math.log2(PHONE_INVENTORY.length),
    },
    oov: Object.fromEntries([...oov].sort((a, b) => b[1] - a[1])),
    phone_counts: Object.fromEntries(phoneCounts),
    phone_count_bounds_across_dictionary_variants: Object.fromEntries(PHONE_INVENTORY.map((p) => [
      p,
      { min: phoneMinCounts.get(p), canonical: phoneCounts.get(p), max: phoneMaxCounts.get(p) },
    ])),
    phone_classes: Object.fromEntries([...classCounts].sort()),
    stressed_vowel_counts: Object.fromEntries([...stressedVowels].sort()),
    phone_positions: Object.fromEntries([...position].map(([p, x]) => [
      p,
      {
        ...x,
        unique_left_within_word: leftContexts.get(p).size,
        unique_right_within_word: rightContexts.get(p).size,
      },
    ])),
    phone_lexical_contexts: Object.fromEntries(PHONE_INVENTORY.map((p) => {
      const entries = [...phoneWords.get(p)].sort((a, b) => b[1] - a[1]);
      return [p, {
        unique_words: entries.length,
        top_words: entries.slice(0, 15),
      }];
    })),
    diphones_all: {
      unique: diphoneCounts.size,
      theoretical_39x39_pct: 100 * diphoneCounts.size / (39 * 39),
      ...repetitionBins(diphoneCounts),
      top: [...diphoneCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
      rare: [...diphoneCounts].filter(([, c]) => c <= 2).sort((a, b) => a[0].localeCompare(b[0])),
    },
    diphones_utterance_bounded: {
      unique: uttDiphoneCounts.size,
      ...repetitionBins(uttDiphoneCounts),
      top: [...uttDiphoneCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
    },
    diphones_within_word: {
      unique: withinDiphoneCounts.size,
      ...repetitionBins(withinDiphoneCounts),
      top: [...withinDiphoneCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
    },
    triphones_all: {
      unique: triphoneCounts.size,
      theoretical_39cubed_pct: 100 * triphoneCounts.size / (39 ** 3),
      ...repetitionBins(triphoneCounts),
      top: [...triphoneCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
    },
    triphones_utterance_bounded: {
      unique: uttTriphoneCounts.size,
      ...repetitionBins(uttTriphoneCounts),
      top: [...uttTriphoneCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
    },
    triphones_within_word: {
      unique: withinTriphoneCounts.size,
      ...repetitionBins(withinTriphoneCounts),
      top: [...withinTriphoneCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
    },
    most_common_words: [...wordCounts].sort((a, b) => b[1] - a[1]).slice(0, 30),
    _all_diphone_counts: diphoneCounts,
    _all_triphone_counts: triphoneCounts,
    _utt_diphone_counts: uttDiphoneCounts,
    _utt_triphone_counts: uttTriphoneCounts,
    _within_diphone_counts: withinDiphoneCounts,
    _within_triphone_counts: withinTriphoneCounts,
    _within_diphone_types: [...withinDiphoneCounts.keys()],
    _within_triphone_types: [...withinTriphoneCounts.keys()],
  };
}

function referenceNgrams() {
  const diphones = new Set();
  const triphones = new Set();
  const canonicalWords = new Set();
  const refPhoneCounts = new Map(PHONE_INVENTORY.map((p) => [p, 0]));
  let refPhoneTokens = 0;
  for (const key of Object.keys(dictionary)) {
    const word = key.replace(/\(\d+\)$/, "");
    if (canonicalWords.has(word)) continue;
    canonicalWords.add(word);
    const pron = cleanPron(dictionary[key]).map(stripStress);
    if (!pron.every((p) => PHONE_INVENTORY.includes(p))) continue;
    for (const p of pron) {
      inc(refPhoneCounts, p);
      refPhoneTokens += 1;
    }
    for (let i = 0; i < pron.length - 1; i++) diphones.add(`${pron[i]} ${pron[i + 1]}`);
    for (let i = 0; i < pron.length - 2; i++) triphones.add(`${pron[i]} ${pron[i + 1]} ${pron[i + 2]}`);
  }
  return { words: canonicalWords.size, diphones, triphones, refPhoneCounts, refPhoneTokens };
}

function setStats(a, b) {
  const intersection = new Set([...a].filter((x) => b.has(x)));
  const union = new Set([...a, ...b]);
  return {
    a_unique: a.size,
    b_unique: b.size,
    intersection: intersection.size,
    union: union.size,
    jaccard: intersection.size / union.size,
    only_a: a.size - intersection.size,
    only_b: b.size - intersection.size,
  };
}

function parseArgs(argv) {
  const args = {
    lpText: "working/lp_raw.txt",
    dfText: "working/df_raw.txt",
    outputDir: "outputs/data",
    cueMode: "literal_dictionary",
  };
  for (let i = 0; i < argv.length; i += 1) {
    const flag = argv[i];
    const value = argv[i + 1];
    if (flag === "--lp-text") args.lpText = value;
    else if (flag === "--df-text") args.dfText = value;
    else if (flag === "--output-dir") args.outputDir = value;
    else if (flag === "--cue-mode") args.cueMode = value;
    else continue;
    i += 1;
  }
  if (!["literal_dictionary", "cue_as_target_phone"].includes(args.cueMode)) {
    throw new Error(`Unsupported --cue-mode: ${args.cueMode}`);
  }
  return args;
}

function csvEscape(value) {
  const text = value == null ? "" : String(value);
  return /[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function writeCsv(filePath, headers, rows) {
  const lines = [
    headers.map(csvEscape).join(","),
    ...rows.map((row) => headers.map((header) => csvEscape(row[header])).join(",")),
  ];
  fs.writeFileSync(filePath, `${lines.join("\n")}\n`);
}

function ngramRows(counts, n, scope, script) {
  return [...counts]
    .map(([key, count]) => {
      const phones = key.split(" ");
      const row = { script, scope, n, ngram: key, count };
      for (let i = 0; i < n; i += 1) row[`phone_${i + 1}`] = phones[i];
      return row;
    })
    .sort((a, b) => b.count - a.count || a.ngram.localeCompare(b.ngram));
}

function matrixRows(counts) {
  const lookup = Object.fromEntries(counts);
  return PHONE_INVENTORY.map((left) => {
    const row = { preceding_phone: left };
    for (const right of PHONE_INVENTORY) row[right] = lookup[`${left} ${right}`] ?? 0;
    return row;
  });
}

const args = parseArgs(process.argv.slice(2));
fs.mkdirSync(args.outputDir, { recursive: true });
const lp = fs.readFileSync(args.lpText, "utf8");
const df = fs.readFileSync(args.dfText, "utf8");
const results = [
  analyze("LP_script", lp, args.cueMode),
  analyze("df_script", df, args.cueMode),
  analyze("combined", `${lp}\n${df}`, args.cueMode),
];
const ref = referenceNgrams();
for (const result of results) {
  const d = new Set(result._within_diphone_types);
  const t = new Set(result._within_triphone_types);
  result.reference_coverage = {
    reference_dictionary_unique_words: ref.words,
    reference_within_word_diphones: ref.diphones.size,
    observed_within_word_diphones: d.size,
    within_word_diphone_type_coverage_pct: 100 * d.size / ref.diphones.size,
    reference_within_word_triphones: ref.triphones.size,
    observed_within_word_triphones: t.size,
    within_word_triphone_type_coverage_pct: 100 * t.size / ref.triphones.size,
  };
}
const overlaps = {
  within_word_diphones_lp_vs_df: setStats(
    new Set(results[0]._within_diphone_types),
    new Set(results[1]._within_diphone_types),
  ),
  within_word_triphones_lp_vs_df: setStats(
    new Set(results[0]._within_triphone_types),
    new Set(results[1]._within_triphone_types),
  ),
};
const serializable = results.map((r) => {
  const copy = { ...r };
  delete copy._all_diphone_counts;
  delete copy._all_triphone_counts;
  delete copy._utt_diphone_counts;
  delete copy._utt_triphone_counts;
  delete copy._within_diphone_counts;
  delete copy._within_triphone_counts;
  delete copy._within_diphone_types;
  delete copy._within_triphone_types;
  return copy;
});
const payload = {
  method: {
    inventory: "CMU/ARPAbet 39-phone American-English inventory",
    lexical_stress: "Stripped for phone counts; retained in stressed_vowel_counts",
    pronunciation_selection: "First CMUdict pronunciation is canonical; min/max bounds use every dictionary variant",
    cue_mode: args.cueMode,
    disfluency_handling: "Truncated false-start stutter fragments (shi..., s-) are logged and excluded before dictionary lookup",
    morphological_fallbacks: ["possessiveFallback", "sSuffixFallback", "ingFallback", "edFallback"],
    ngram_reference: "Unique within-word phone n-grams attested in the pinned CMU dictionary package",
  },
  results: serializable,
  overlaps,
};
fs.writeFileSync(path.join(args.outputDir, "phoneme_analysis.json"), `${JSON.stringify(payload, null, 2)}\n`);

const cmudictRefRows = PHONE_INVENTORY.map((phone) => {
  const count = ref.refPhoneCounts.get(phone);
  return {
    phone,
    broad_class: VOWELS.has(phone) ? "vowel" : CONSONANT_CLASS[phone],
    cmudict_canonical_count: count,
    cmudict_per_1000_phones: 1000 * count / ref.refPhoneTokens,
    cmudict_share_pct: 100 * count / ref.refPhoneTokens,
  };
});
writeCsv(path.join(args.outputDir, "cmudict_reference_phone_distribution.csv"), Object.keys(cmudictRefRows[0]), cmudictRefRows);

const byName = Object.fromEntries(results.map((r) => [r.name, r]));
const phoneRows = PHONE_INVENTORY.map((phone) => {
  const row = {
    phone,
    broad_class: VOWELS.has(phone) ? "vowel" : CONSONANT_CLASS[phone],
    segment_type: VOWELS.has(phone) ? "vowel" : "consonant",
  };
  for (const result of results) {
    const prefix = result.name === "LP_script" ? "lp" : result.name === "df_script" ? "df" : "combined";
    const bounds = result.phone_count_bounds_across_dictionary_variants[phone];
    const pos = result.phone_positions[phone];
    const lex = result.phone_lexical_contexts[phone];
    Object.assign(row, {
      [`${prefix}_count`]: result.phone_counts[phone],
      [`${prefix}_per_1000_phones`]: 1000 * result.phone_counts[phone] / result.text_stats.phone_tokens,
      [`${prefix}_variant_min`]: bounds.min,
      [`${prefix}_variant_max`]: bounds.max,
      [`${prefix}_unique_words`]: lex.unique_words,
      [`${prefix}_word_initial`]: pos.initial,
      [`${prefix}_word_medial`]: pos.medial,
      [`${prefix}_word_final`]: pos.final,
      [`${prefix}_singleton_word`]: pos.singleton,
      [`${prefix}_unique_left_contexts`]: pos.unique_left_within_word,
      [`${prefix}_unique_right_contexts`]: pos.unique_right_within_word,
    });
  }
  return row;
});
writeCsv(path.join(args.outputDir, "phone_counts_and_contexts.csv"), Object.keys(phoneRows[0]), phoneRows);

const statRows = results.map((r) => ({
  script: r.name,
  word_tokens: r.text_stats.word_tokens,
  word_types: r.text_stats.word_types,
  in_vocab_tokens: r.text_stats.in_vocab_tokens,
  oov_tokens: r.text_stats.oov_tokens,
  oov_types: r.text_stats.oov_types,
  tokens_with_alternate_pronunciations: r.text_stats.tokens_with_alternate_pronunciations,
  phone_tokens: r.text_stats.phone_tokens,
  observed_phones_canonical: r.text_stats.observed_phones_canonical,
  observed_phones_any_dictionary_variant: r.text_stats.observed_phones_any_dictionary_variant,
  phone_entropy_bits: r.text_stats.phone_entropy_bits,
  normalized_phone_entropy: r.text_stats.normalized_phone_entropy,
  within_word_diphones: r.diphones_within_word.unique,
  within_word_diphone_singletons: r.diphones_within_word.singleton_types,
  within_word_diphone_doubletons: r.diphones_within_word.doubleton_types,
  within_word_diphones_ge_3: r.diphones_within_word.types_ge_3,
  within_word_triphones: r.triphones_within_word.unique,
  within_word_triphone_singletons: r.triphones_within_word.singleton_types,
  within_word_triphone_doubletons: r.triphones_within_word.doubleton_types,
  within_word_triphones_ge_3: r.triphones_within_word.types_ge_3,
  within_word_diphone_reference_coverage_pct: r.reference_coverage.within_word_diphone_type_coverage_pct,
  within_word_triphone_reference_coverage_pct: r.reference_coverage.within_word_triphone_type_coverage_pct,
  utterance_segments: r.text_stats.utterance_segments,
  excluded_fragment_tokens: r.text_stats.excluded_fragment_tokens,
  utterance_bounded_diphones: r.diphones_utterance_bounded.unique,
  utterance_bounded_triphones: r.triphones_utterance_bounded.unique,
}));
writeCsv(path.join(args.outputDir, "transcript_and_ngram_summary.csv"), Object.keys(statRows[0]), statRows);

const classRows = [];
for (const result of results) {
  for (const [phoneClass, count] of Object.entries(result.phone_classes)) {
    classRows.push({
      script: result.name,
      phone_class: phoneClass,
      count,
      percentage: 100 * count / result.text_stats.phone_tokens,
    });
  }
}
writeCsv(path.join(args.outputDir, "phone_class_counts.csv"), Object.keys(classRows[0]), classRows);

const stressRows = [];
for (const result of results) {
  for (const [stressedPhone, count] of Object.entries(result.stressed_vowel_counts)) {
    stressRows.push({
      script: result.name,
      stressed_phone: stressedPhone,
      base_phone: stripStress(stressedPhone),
      stress: stressedPhone.match(/[012]$/)?.[0] ?? "",
      count,
    });
  }
}
writeCsv(path.join(args.outputDir, "stressed_vowel_counts.csv"), Object.keys(stressRows[0]), stressRows);

const lexicalRows = [];
for (const result of results) {
  for (const phone of PHONE_INVENTORY) {
    for (const [word, count] of result.phone_lexical_contexts[phone].top_words) {
      lexicalRows.push({ script: result.name, phone, word, count });
    }
  }
}
writeCsv(path.join(args.outputDir, "phone_top_lexical_contexts.csv"), Object.keys(lexicalRows[0]), lexicalRows);

for (const result of results) {
  const slug = result.name.replace("_script", "").toLowerCase();
  const diphoneWithinRows = ngramRows(result._within_diphone_counts, 2, "within_word", result.name);
  const diphoneUttRows = ngramRows(result._utt_diphone_counts, 2, "utterance_bounded", result.name);
  const diphoneAllRows = ngramRows(result._all_diphone_counts, 2, "continuous_including_word_boundaries", result.name);
  const triphoneWithinRows = ngramRows(result._within_triphone_counts, 3, "within_word", result.name);
  const triphoneUttRows = ngramRows(result._utt_triphone_counts, 3, "utterance_bounded", result.name);
  const triphoneAllRows = ngramRows(result._all_triphone_counts, 3, "continuous_including_word_boundaries", result.name);
  writeCsv(path.join(args.outputDir, `diphones_within_word_${slug}.csv`), Object.keys(diphoneWithinRows[0]), diphoneWithinRows);
  writeCsv(path.join(args.outputDir, `diphones_utterance_bounded_${slug}.csv`), Object.keys(diphoneUttRows[0]), diphoneUttRows);
  writeCsv(path.join(args.outputDir, `diphones_all_${slug}.csv`), Object.keys(diphoneAllRows[0]), diphoneAllRows);
  writeCsv(path.join(args.outputDir, `triphones_within_word_${slug}.csv`), Object.keys(triphoneWithinRows[0]), triphoneWithinRows);
  writeCsv(path.join(args.outputDir, `triphones_utterance_bounded_${slug}.csv`), Object.keys(triphoneUttRows[0]), triphoneUttRows);
  writeCsv(path.join(args.outputDir, `triphones_all_${slug}.csv`), Object.keys(triphoneAllRows[0]), triphoneAllRows);
  const matrix = matrixRows(result._within_diphone_counts);
  writeCsv(path.join(args.outputDir, `diphone_matrix_within_word_${slug}.csv`), Object.keys(matrix[0]), matrix);
}

writeCsv(path.join(args.outputDir, "script_overlap_summary.csv"),
  ["unit", "lp_unique", "df_unique", "intersection", "union", "jaccard", "lp_only", "df_only"],
  [
    {
      unit: "within_word_diphone",
      lp_unique: overlaps.within_word_diphones_lp_vs_df.a_unique,
      df_unique: overlaps.within_word_diphones_lp_vs_df.b_unique,
      intersection: overlaps.within_word_diphones_lp_vs_df.intersection,
      union: overlaps.within_word_diphones_lp_vs_df.union,
      jaccard: overlaps.within_word_diphones_lp_vs_df.jaccard,
      lp_only: overlaps.within_word_diphones_lp_vs_df.only_a,
      df_only: overlaps.within_word_diphones_lp_vs_df.only_b,
    },
    {
      unit: "within_word_triphone",
      lp_unique: overlaps.within_word_triphones_lp_vs_df.a_unique,
      df_unique: overlaps.within_word_triphones_lp_vs_df.b_unique,
      intersection: overlaps.within_word_triphones_lp_vs_df.intersection,
      union: overlaps.within_word_triphones_lp_vs_df.union,
      jaccard: overlaps.within_word_triphones_lp_vs_df.jaccard,
      lp_only: overlaps.within_word_triphones_lp_vs_df.only_a,
      df_only: overlaps.within_word_triphones_lp_vs_df.only_b,
    },
  ]);

fs.writeFileSync(path.join(args.outputDir, "LP_script_normalized.txt"), `${normalizeText(lp)}\n`);
fs.writeFileSync(path.join(args.outputDir, "df_script_normalized.txt"), `${normalizeText(df)}\n`);
for (const result of results) {
  console.log(`\n## ${result.name}`);
  console.log(JSON.stringify(result.text_stats, null, 2));
  console.log("OOV", result.oov);
  console.log("phone counts", result.phone_counts);
  console.log("diphones", result.diphones_all);
  console.log("triphones", result.triphones_all);
  console.log("reference coverage", result.reference_coverage);
}
console.log("\n## Overlap\n", overlaps);
console.log(`\nWrote analysis outputs to ${args.outputDir}`);
