#!/usr/bin/env python3
"""Extract deterministic plain text from the two supplied PDF scripts."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def extract(pdf_path: Path) -> tuple[str, int]:
    reader = PdfReader(str(pdf_path))
    pages = [(page.extract_text() or "") for page in reader.pages]
    return "\n\f\n".join(pages).strip() + "\n", len(pages)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lp-pdf", default="inputs/LP_script.pdf")
    parser.add_argument("--df-pdf", default="inputs/df_script.pdf")
    parser.add_argument("--output-dir", default="working")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    manifest = {"extractor": "pypdf.PdfReader.extract_text", "files": []}
    for label, source, target in [
        ("LP_script", Path(args.lp_pdf), output_dir / "lp_raw.txt"),
        ("df_script", Path(args.df_pdf), output_dir / "df_raw.txt"),
    ]:
        text, pages = extract(source)
        target.write_text(text, encoding="utf-8")
        manifest["files"].append(
            {
                "label": label,
                "source": str(source),
                "source_sha256": sha256(source),
                "page_count": pages,
                "output": str(target),
                "characters": len(text),
            }
        )

    (output_dir / "extraction_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
