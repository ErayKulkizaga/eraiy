import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "job-application" / "scripts"


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)

    def run_cli(self, script, *arguments, expected_status=0):
        result = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / script), *map(str, arguments)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, expected_status, result.stderr)
        return result.stdout

    def test_cv_flags_missing_terms_and_unsupported_claims(self):
        cv = {
            "name": "\u0130pek Example",
            "title": "Kaynak\u00e7\u0131",
            "file_stem": "example-welder",
            "contact": [],
            "sections": [{"heading": "Mesleki E\u011fitim", "text": "At\u00f6lyede MIG kayna\u011f\u0131 uygulad\u0131."}],
        }
        cv_path, terms_path = self.work / "cv.json", self.work / "terms.json"
        cv_path.write_text(json.dumps(cv), encoding="utf-8")
        for terms, status in (
            ([], "needed"),
            ([{"term": "MIG kayna\u011f\u0131", "priority": "required", "evidence": "Workshop record"}], "clear"),
            ([{"term": "MIG kayna\u011f\u0131", "priority": "preferred", "evidence": "unsupported"}], "needed"),
        ):
            with self.subTest(terms=terms):
                terms_path.write_text(json.dumps(terms), encoding="utf-8")
                output = Path(tempfile.mkdtemp(dir=self.work)) / "cv"
                self.run_cli("cv_package.py", cv_path, terms_path, output)
                report = (output / "ats_report.txt").read_text(encoding="utf-8")
                self.assertIn(f"Submission review: {status}", report)

    def test_receipt_reconciles_a_blocker_without_reopening_reservation(self):
        database = self.work / "applications.sqlite3"
        reserve = ("reserve", "Example Employer", "Shift Supervisor", "https://example.org/posting")
        record = json.loads(self.run_cli("ledger.py", database, *reserve))
        self.run_cli("ledger.py", database, "finish", record, "unverified", "No confirmed response")
        self.run_cli("ledger.py", database, *reserve, expected_status=1)
        self.run_cli("ledger.py", database, "confirm", record, "Receipt EX-123")
        self.run_cli("ledger.py", database, "confirm", record, "Duplicate confirmation", expected_status=1)
        records = json.loads(self.run_cli("ledger.py", database, "list"))
        self.assertEqual(records[0]["status"], "submitted")


if __name__ == "__main__":
    unittest.main()
