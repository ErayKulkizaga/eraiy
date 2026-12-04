# Evidence-based CV and ATS check

1. Pull all relevant technical, domain, certification and language terms from the full posting using the employer's spelling. Classify each as required or preferred. Keep non-keyword eligibility checks in the screening notes. If either a short form or a long form truthfully represents the same skill, include both naturally when useful.
2. For each term record the supporting source and context, or mark it `unsupported`. A term can be `supported` only if the source proves the claimed level and type of experience. Write confirmed project evidence into achievement bullets and keep unrelated material short. Use the advertised role as a target headline only when that accurately describes the candidate's focus. Retain actual past titles and dates. Use standard localized section headings, reverse chronology and plain selectable text. Keep contact details in the main document body. Remove low-value content to fit one page when feasible. Two pages are acceptable for substantial relevant experience.
3. Save separate `cv.json` and `terms.json` files in the candidate's working folder using the shape below. Build the CV and compare the final PDF and DOCX text with the term list.

```bash
python "<skill-dir>/scripts/cv_package.py" "<work>/cv.json" "<work>/terms.json" "<work>/deliverables"
```

Use Python 3.10+ with the packages in [requirements.txt](../scripts/requirements.txt). Prefer the environment's installed packages. If the script cannot run, use the runtime's document tools and manually extract and verify the final files against the same checklist before any submission. Surface an unverified file as a draft. Use Windows Calibri, macOS Arial or Linux DejaVu Sans for Latin-script PDF output. For a language requiring another font or right-to-left/non-Latin layout, use a document engine with appropriate font and layout support and verify the final text in that language.

The script creates a new output directory with a PDF, DOCX and `ats_report.txt`. Review the report and open the rendered CV for layout and accuracy. `required missing` means the term has evidence but is missing from at least one extracted file. Add it only where truthful and rebuild to a fresh output directory. `required unsupported` means the candidate lacks evidence and belongs in the review queue. Any `unsupported term appears` is a conflict to review in context before reuse. A zero exit code confirms artifact creation, with eligibility and submission still decided from the report and verified candidate facts. Coverage measures literal text presence in both artifacts. It cannot predict how a specific employer's ATS ranks applicants. Keep source evidence and the term report private.

```json
{
  "name": "Deniz Example",
  "title": "Data Analyst",
  "file_stem": "Deniz_Example_Data_Analyst_CV",
  "contact": ["deniz@example.com", "https://example.org/portfolio"],
  "sections": [
    {"heading": "Summary", "text": "Data analyst focused on SQL reporting."},
    {"heading": "Skills", "lines": [["Analysis", "SQL, Python"]]},
    {"heading": "Projects", "items": [
      {"left": "Inventory dashboard", "right": "2025", "sub": "https://example.org/inventory",
       "bullets": ["Wrote SQL queries for monthly inventory reporting."]}
    ]}
  ]
}
```

```json
[
  {"term": "SQL", "priority": "required", "evidence": "Inventory project, monthly inventory reporting queries"},
  {"term": "Python", "priority": "preferred", "evidence": "Candidate CV, data cleaning scripts"},
  {"term": "Tableau", "priority": "preferred", "evidence": "unsupported"}
]
```

Each section takes an optional `text` string, `lines` of label/value pairs, and `items` with a left label, right date (empty when unavailable), optional subheading, and bullet list. Use an ASCII stem of up to 100 characters with letters, digits, underscores or hyphens. Keep employer-specific cover letters and screening answers separate when needed.
