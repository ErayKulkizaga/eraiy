import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "job-application" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import workflow


class AutomationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.database = self.root / "ledger.sqlite3"
        self.db = sqlite3.connect(self.database)
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        workflow.setup(self.db)
        self.db.commit()

    def ledger(self, *args, status=0):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "ledger.py"),
                                 str(self.database), *args], capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)
        return json.loads(result.stdout) if status == 0 else result.stderr

    def test_legacy_migration_and_distinct_requisitions(self):
        self.db.execute("DROP TABLE applications")
        self.db.execute("""CREATE TABLE applications (
            id INTEGER PRIMARY KEY, company TEXT, role TEXT, company_key TEXT, role_key TEXT,
            url TEXT UNIQUE, status TEXT, note TEXT, updated_at TEXT, UNIQUE(company_key, role_key))""")
        self.db.execute("""INSERT INTO applications VALUES (
            9,'Example','Lead','example','lead','https://example.org/legacy','submitted','OLD',CURRENT_TIMESTAMP)""")
        self.db.commit()
        self.assertEqual(self.ledger("list")[0]["note"], "OLD")
        self.ledger("reserve", "Example", "Lead", "https://example.org/one", "--requisition", "a", status=1)
        self.ledger("reserve", "Example", "Lead", "https://example.org/one", "--requisition", "a", "--distinct-confirmed")
        self.ledger("reserve", "Example", "Lead", "https://example.org/two", "--requisition", "b", "--distinct-confirmed")
        self.ledger("reserve", "Example", "Senior Lead", "https://example.org/copy", "--requisition", "a", status=1)

    def test_grant_cap_pause_and_prepared_record(self):
        policy = self.root / "automation.json"
        grant = {"state": "active", "roles": ["Lead"], "locations": ["Ankara"],
                 "source_hosts": ["example.org", "ats.example.org"], "daily_cap": 1,
                 "expires_on": (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()}
        settings = {"mode": "apply", "timezone": "UTC", "application": grant}
        policy.write_text(json.dumps(settings))
        options = ("--policy", str(policy), "--destination", "https://ats.example.org/form", "--location", "Ankara")
        identifier = self.ledger("prepare", "Example", "Lead", "https://example.org/one", "--requisition", "a")
        self.assertEqual(identifier, self.ledger("reserve", "Example", "Lead", "https://example.org/one",
                                                "--requisition", "a", *options))
        second = self.ledger("reserve", "Example", "Lead", "https://example.org/two", "--requisition", "b", *options)
        self.assertIn("policy is required", self.ledger("check", str(identifier), status=1))
        grant["state"] = "paused"
        policy.write_text(json.dumps(settings))
        self.assertIn("inactive", self.ledger("check", str(identifier), *options, status=1))
        grant["state"] = "active"
        policy.write_text(json.dumps(settings))
        self.ledger("check", str(identifier), *options)
        self.assertIn("daily application cap", self.ledger("check", str(second), *options, status=1))
        self.ledger("check", str(identifier), *options, status=1)
        self.ledger("finish", str(identifier), "unverified", "Connection dropped")
        self.ledger("reserve", "Example", "Lead", "https://example.org/one", "--requisition", "a", status=1)
        self.ledger("confirm", str(identifier), "Receipt 123")
        self.ledger("outcome", str(identifier), "interview")

    def test_scans_aliases_closure_and_source_failure(self):
        source = "https://example.org/careers"
        other = "https://example.net/jobs"
        posting = {"source": source, "url": source+"/1", "requisition": "1", "company": "Example",
                   "role": "Lead", "location": "Ankara", "state": "suitable",
                   "deadline": None, "reason": "Meets experience", "questions": ["Shift"]}
        self.assertEqual(workflow.record_scan(self.db, {"sources": {source: True}, "postings": [posting]}), {"new": 1})
        copy = dict(posting, source=other, url=other+"/copy")
        self.assertEqual(workflow.record_scan(self.db, {"sources": {other: True}, "postings": [copy]}), {"changed": 1})
        workflow.record_scan(self.db, {"sources": {other: False}, "postings": []})
        self.assertIn("suitable", self.db.execute("SELECT details FROM postings").fetchone()[0])
        self.assertEqual(self.db.execute("SELECT source FROM scan_failures").fetchone()[0], other)
        copy["state"] = "closed"
        self.assertEqual(workflow.record_scan(self.db, {"sources": {other: True}, "postings": [copy]}), {"changed": 1})
        self.assertEqual(self.db.execute("SELECT count(*) FROM postings").fetchone()[0], 1)

    def test_report_period_and_ambiguous_delivery_do_not_resend(self):
        settings = {"timezone": "UTC", "report": {"channel": "telegram", "cadence": "daily",
                    "time": "00:00", "chat_id": "123", "send_empty": True}}
        weekly = {"cadence": "weekly", "weekday": 4, "time": "18:00"}
        now = datetime(2026, 12, 4, 17, tzinfo=timezone.utc)
        self.assertEqual(workflow.period(weekly, now)[2].date().isoformat(), "2026-11-27")
        with patch.object(workflow, "telegram", side_effect=RuntimeError("Telegram delivery unverified.")) as send:
            with self.assertRaises(RuntimeError):
                workflow.run_report(self.db, settings)
            self.assertIn("already recorded", workflow.run_report(self.db, settings))
            self.assertEqual(send.call_count, 1)

    def test_confirmed_report_is_delivered_once(self):
        settings = {"timezone": "UTC", "report": {"channel": "telegram", "cadence": "daily",
                    "time": "00:00", "chat_id": "123", "send_empty": True}}
        with patch.object(workflow, "telegram", return_value=True) as send:
            self.assertEqual(workflow.run_report(self.db, settings), "Report delivered.")
            self.assertIn("already recorded", workflow.run_report(self.db, settings))
            self.assertEqual(send.call_count, 1)
        self.assertEqual(self.db.execute("SELECT status FROM deliveries").fetchone()[0], "delivered")
