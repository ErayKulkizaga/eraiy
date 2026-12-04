"""Render and inspect the actual artifacts that an ATS will receive."""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory

from docx import Document
from pypdf import PdfReader

from build_cv import build_docx, build_pdf


def normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def contains(text, term):
    return bool(re.search(r"(?<![\w+#])" + re.escape(normalize(term)) + r"(?![\w+#])", text))


def valid_terms(terms):
    if not isinstance(terms, list):
        raise ValueError("terms.json must contain a list.")
    seen = set()
    for entry in terms:
        term = normalize(entry["term"])
        if not term or term in seen or entry["priority"] not in {"required", "preferred"}:
            raise ValueError("Each term must be unique, nonempty, and required or preferred.")
        if not isinstance(entry["evidence"], str) or not entry["evidence"].strip():
            raise ValueError("Each term needs a source pointer or 'unsupported'.")
        seen.add(term)


def extracted_text(docx_path, pdf_path):
    docx = Document(docx_path)
    pdf = PdfReader(pdf_path)
    if not 1 <= len(pdf.pages) <= 2:
        raise ValueError("CV PDF must fit on one or two pages.")
    return {
        "DOCX": normalize("\n".join(p.text for p in docx.paragraphs)),
        "PDF": normalize("\n".join(p.extract_text() for p in pdf.pages)),
    }


def make_report(terms, texts):
    entries = []
    confirmed = {"required": 0, "preferred": 0}
    total = dict.fromkeys(confirmed, 0)
    review = not terms
    for entry in terms:
        term, priority, evidence = (entry[key] for key in ("term", "priority", "evidence"))
        found = [fmt for fmt, text in texts.items() if contains(text, term)]
        total[priority] += 1
        if normalize(evidence) == "unsupported":
            status = "unsupported term appears" if found else f"{priority} unsupported"
            review |= bool(found) or priority == "required"
        elif len(found) == len(texts):
            status = f"{priority} matched"
            confirmed[priority] += 1
        else:
            status = f"{priority} missing"
            review |= priority == "required"
        entries.append(f"- {status} | {term} | found in {', '.join(found) or 'neither file'}")
    summary = ["ATS text coverage", f"Submission review: {'needed' if review else 'clear'}"]
    summary += [f"{k.capitalize()}: {confirmed[k]}/{total[k]} evidence-listed terms present in both files"
                for k in confirmed if total[k]]
    if not terms:
        summary.append("No terms supplied; verify the posting before submission.")
    return "\n".join(summary + ["", *entries, ""])


def build(data, terms, output):
    stem = data["file_stem"]
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,99}", stem):
        raise ValueError("Invalid file_stem.")
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", stem, re.IGNORECASE):
        raise ValueError("file_stem is a reserved device name.")
    valid_terms(terms)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f"Output directory already exists: {output}")
    with TemporaryDirectory(prefix=".cv-", dir=output.parent) as staging:
        stage = Path(staging) / "deliverables"
        stage.mkdir()
        pdf_path, docx_path = stage / f"{stem}.pdf", stage / f"{stem}.docx"
        build_docx(data, docx_path)
        build_pdf(data, pdf_path)
        texts = extracted_text(docx_path, pdf_path)
        for text in texts.values():
            if any(not contains(text, data[key]) for key in ("name", "title")):
                raise ValueError("The candidate name or target title did not survive text extraction.")
        (stage / "ats_report.txt").write_text(make_report(terms, texts), encoding="utf-8")
        stage.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cv", type=Path)
    parser.add_argument("terms", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.cv.read_text(encoding="utf-8-sig"))
        terms = json.loads(args.terms.read_text(encoding="utf-8-sig"))
        build(data, terms, args.output)
    except (KeyError, OSError, TypeError, ValueError) as exc:
        print(f"CV build failed: {exc}", file=sys.stderr)
        return 1
    print(args.output.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
