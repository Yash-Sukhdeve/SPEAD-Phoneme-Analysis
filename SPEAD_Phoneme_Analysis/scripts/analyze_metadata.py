#!/usr/bin/env python3
"""Analyze supplied participant metadata without altering the raw CSV."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from collections import Counter
from pathlib import Path


def write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def age_bin(age: int) -> str:
    if age <= 20:
        return "18-20"
    if age <= 29:
        return "21-29"
    if age <= 39:
        return "30-39"
    return "40-49"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--metadata", default="inputs/SPEAD_metadata.csv")
    parser.add_argument("--protocol", default="config/collection_protocol.json")
    parser.add_argument("--phone-counts", default="outputs/data/phone_counts_and_contexts.csv")
    parser.add_argument("--output-dir", default="outputs/data")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    with Path(args.metadata).open(newline="", encoding="utf-8-sig") as stream:
        raw_rows = list(csv.DictReader(stream))

    cleaned = []
    invalid = []
    for row in raw_rows:
        subject = int(row["Subject "].strip())
        age_raw = row["Age"].strip()
        try:
            age = int(age_raw)
            valid_age = True
        except ValueError:
            age = None
            valid_age = False
            invalid.append({"subject": subject, "field": "Age", "value": age_raw})
        cleaned.append(
            {
                "subject": subject,
                "gender_code": row["Gender"].strip(),
                "race_code": row["Race"].strip(),
                "age": "" if age is None else age,
                "age_valid": valid_age,
                "age_bin": "" if age is None else age_bin(age),
            }
        )

    ages = [int(row["age"]) for row in cleaned if row["age_valid"]]
    gender = Counter(row["gender_code"] for row in cleaned)
    race = Counter(row["race_code"] for row in cleaned)
    age_bins = Counter(row["age_bin"] for row in cleaned if row["age_valid"])
    gender_race = Counter((row["gender_code"], row["race_code"]) for row in cleaned)

    summary = {
        "records": len(cleaned),
        "valid_age_records": len(ages),
        "invalid_cells": invalid,
        "age": {
            "min": min(ages),
            "max": max(ages),
            "mean": statistics.mean(ages),
            "median": statistics.median(ages),
            "population_sd": statistics.pstdev(ages),
        },
        "gender_codes": dict(sorted(gender.items())),
        "race_codes": dict(sorted(race.items())),
        "age_bins": dict(sorted(age_bins.items())),
        "caveats": [
            "Race values are codes; no codebook was supplied, so labels are not inferred.",
            "No native-language, accent, dialect-region, or script-assignment columns are present.",
            "Subject 65 has non-numeric Age='P'; age summaries use 99 valid ages.",
        ],
    }
    (output_dir / "metadata_analysis.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(output_dir / "metadata_cleaned_audit.csv", list(cleaned[0]), cleaned)

    distribution_rows = []
    for variable, counter in [
        ("gender_code", gender),
        ("race_code", race),
        ("age_bin", age_bins),
    ]:
        denominator = len(cleaned) if variable != "age_bin" else len(ages)
        for category, count in sorted(counter.items()):
            distribution_rows.append(
                {
                    "variable": variable,
                    "category": category,
                    "count": count,
                    "percentage": 100 * count / denominator,
                }
            )
    write_csv(
        output_dir / "metadata_distributions.csv",
        list(distribution_rows[0]),
        distribution_rows,
    )

    cross_rows = [
        {"gender_code": g, "race_code": r, "count": count}
        for (g, r), count in sorted(gender_race.items())
    ]
    write_csv(output_dir / "metadata_gender_by_race.csv", list(cross_rows[0]), cross_rows)

    protocol = json.loads(Path(args.protocol).read_text(encoding="utf-8"))
    with Path(args.phone_counts).open(newline="", encoding="utf-8") as stream:
        phone_rows = list(csv.DictReader(stream))
    projected = []
    for row in phone_rows:
        lp_per_script = int(row["lp_count"])
        df_per_script = int(row["df_count"])
        projected.append(
            {
                "phone": row["phone"],
                "lp_per_script": lp_per_script,
                "lp_declared_speakers": protocol["lp_script_recorded_speakers"],
                "lp_projected_tokens": lp_per_script
                * protocol["lp_script_recorded_speakers"],
                "df_per_script": df_per_script,
                "df_declared_speakers": protocol["df_script_recorded_speakers"],
                "df_projected_tokens": df_per_script
                * protocol["df_script_recorded_speakers"],
                "projection_warning": "Raw token projection; repeated script does not add lexical/phonotactic contexts.",
            }
        )
    write_csv(
        output_dir / "corpus_projected_phone_tokens.csv",
        list(projected[0]),
        projected,
    )


if __name__ == "__main__":
    main()
