"""Build the custom-skill upload with an explicit file list."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "skills" / "job-application"
FILES = (
    "SKILL.md",
    "references/browser.md",
    "references/career-workflow.md",
    "references/automation.md",
    "references/candidate.md",
    "references/candidate-profile-template.md",
    "references/cv.md",
    "scripts/build_cv.py",
    "scripts/cv_package.py",
    "scripts/ledger.py",
    "scripts/workflow.py",
    "scripts/careers.py",
    "scripts/sources.py",
    "scripts/requirements.txt",
)


if __name__ == "__main__":
    content = [(f"{SKILL.name}/{name}", (SKILL / name).read_bytes()) for name in FILES]
    content.append((f"{SKILL.name}/LICENSE", (ROOT / "LICENSE").read_bytes()))
    with ZipFile(ROOT / f"{SKILL.name}.zip", "w", ZIP_DEFLATED) as archive:
        for name, data in content:
            archive.writestr(name, data)
