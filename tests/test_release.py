import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from docx import Document
from pypdf import PdfReader

SCRIPTS = Path(__file__).resolve().parents[1] / "skills/job-application/scripts"
sys.path.insert(0, str(SCRIPTS))
import careers
import cv_package
import sources
import workflow


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.path = self.work / "applications.sqlite3"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row
        workflow.setup(self.db)
        self.db.commit()

    def command(self, tool, *args):
        params = (args[0], self.path, *args[1:]) if tool == "careers" else (self.path, *args)
        return [sys.executable, "-B", str(SCRIPTS / (tool + ".py")), *map(str, params)]

    def run_cli(self, tool, *args, status=0):
        result = subprocess.run(self.command(tool, *args), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, status, result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_two_final_checks_race_across_midnight(self):
        profile = self.work / "automation.json"
        policy = {"mode": "apply", "timezone": "UTC", "application": {
            "state": "active", "expires_on": (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat(),
            "roles": ["Lead"], "locations": ["Ankara"], "source_hosts": ["example.org"], "daily_cap": 1}}
        profile.write_text(json.dumps(policy))
        opts = ("--policy", profile, "--destination", "https://example.org/apply", "--location", "Ankara")
        a = self.run_cli("ledger", "reserve", "Example", "Lead", "https://example.org/1", "--requisition", "1", *opts)
        self.db.execute("UPDATE applications SET reserved_at=datetime('now','-1 day') WHERE id=?", (a,))
        self.db.commit()
        b = self.run_cli("ledger", "reserve", "Example", "Lead", "https://example.org/2", "--requisition", "2", *opts)
        with subprocess.Popen(self.command("ledger", "check", a, *opts), stdout=subprocess.PIPE, stderr=subprocess.PIPE) as one:
            with subprocess.Popen(self.command("ledger", "check", b, *opts), stdout=subprocess.PIPE, stderr=subprocess.PIPE) as two:
                one.communicate(timeout=15)
                two.communicate(timeout=15)
                self.assertEqual(sorted([one.returncode, two.returncode]), [0, 1])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM application_events WHERE status='submit_attempt'").fetchone()[0], 1)

    def test_queue_replaces_old_url_and_uses_historic_alias(self):
        old, new = "https://example.org/jobs", "https://jobs.example.org/openings"
        item = {"source":old, "url":old+"/1", "requisition":"1", "company":"Example", "role":"Lead",
                "location":"Ankara", "state":"suitable", "reason":"Verified", "questions":[], "deadline":None}
        workflow.record_scan(self.db, {"sources":{old:True},"postings":[item]})
        workflow.record_scan(self.db, {"sources":{old:False,new:True},
                                       "postings":[dict(item,source=new,url=new+"/1")]})
        self.db.commit()
        self.assertEqual(workflow.queue(self.db,date.today())[0]["url"],new+"/1")
        self.assertEqual(workflow.queue(self.db,date.today())[0]["discovery_source"],old)
        identifier = self.run_cli("ledger","reserve","Example","Lead",old+"/1")
        self.assertEqual(workflow.queue(self.db,date.today())[0]["state"],"review")
        self.run_cli("ledger","reserve","Example","Lead",new+"/1","--distinct-confirmed",status=1)
        self.run_cli("ledger","finish",identifier,"submitted","TEST-123")
        self.assertEqual(workflow.queue(self.db,date.today()),[])

    def test_missed_weekly_report_and_explicit_retry(self):
        class Monday(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
        settings = {"timezone":"UTC","report":{"channel":"telegram","cadence":"weekly",
                    "weekday":4,"time":"18:00","chat_id":"123","send_empty":True}}
        self.db.execute("INSERT INTO deliveries VALUES ('weekly:2026-11-20','delivered')")
        with patch.object(workflow,"datetime",Monday):
            with patch.object(workflow,"telegram",side_effect=RuntimeError("unknown")):
                with self.assertRaises(RuntimeError):
                    workflow.run_report(self.db,settings)
            self.assertIn("already recorded",workflow.run_report(self.db,settings))
            self.db.commit()
            self.run_cli("workflow","delivery-retry","weekly:2026-12-04")
            with patch.object(workflow,"telegram",return_value=True) as send:
                self.assertEqual(workflow.run_report(self.db,settings),"Report delivered.")
                self.assertIn("2026-12-04",send.call_args.args[1])
                self.assertIn("1 rapor",send.call_args.args[1])

    def test_pdf_and_word_use_the_complete_url(self):
        target = "https://example.co.uk/portfolio?view=case&mode=work#one"
        cv_package.build(
            {"file_stem":"Link_Test","name":"Example Candidate","title":"Retail Lead","contact":[target],
             "sections":[{"heading":"Skills","text":"Stock counts"}]}, [], self.work / "out")
        docx=Document(self.work / "out" / "Link_Test.docx")
        targets=[r.target_ref for r in docx.part.rels.values() if r.is_external]
        self.assertIn(target,targets)
        pdf=PdfReader(self.work / "out" / "Link_Test.pdf")
        uris=[annotation.get_object().get("/A",{}).get("/URI")
              for page in pdf.pages for annotation in page.get("/Annots",[])]
        self.assertIn(target,uris)

    def test_source_failure_is_distinct_from_empty_board(self):
        with patch.object(sources,"get_json",side_effect=[{"jobs":[]},OSError("offline")]):
            payload=sources.fetch([{"company":"One","url":"https://job-boards.greenhouse.io/one"},
                                   {"company":"Two","url":"https://jobs.lever.co/two"}])
        self.assertEqual(list(payload["sources"].values()),[True, False])
        with patch.object(sources,"get_json",return_value=[{"id":"123","text":"Lead","hostedUrl":"https://jobs.lever.co/two/123",
             "categories":{"location":"Ankara"},"descriptionPlain":"Stock counts"}]):
            current=sources.fetch([{"company":"Two","url":"https://jobs.lever.co/two"}])
        self.assertEqual(current["postings"][0]["description"],"Stock counts")

    def test_gmail_disabled_ambiguous_and_duplicate_with_approved_event(self):
        identifier=self.run_cli("ledger","reserve","Example","Lead","https://example.org/1")
        settings=self.work/"automation.json"; events=self.work/"events.json"
        settings.write_text("{}")
        at=(datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()
        event={"message_id":"synthetic-1","application_id":identifier,"at":at,"event":"interview"}
        events.write_text(json.dumps([event]))
        args=("gmail-apply",events,"--settings",settings,"--approved")
        self.run_cli("careers",*args,status=1)
        settings.write_text('{"gmail":{"enabled":true}}')
        events.write_text(json.dumps([dict(event, application_id=None)]))
        self.run_cli("careers",*args,status=1)
        events.write_text(json.dumps([event]))
        self.assertEqual(self.run_cli("careers",*args),[{"duplicate":False,"status":"interview"}])
        self.assertEqual(self.run_cli("careers",*args),[{"duplicate":True}])

    def test_dossier_records_cv_version_and_detects_tampering(self):
        url="https://example.org/1"
        identifier=self.run_cli("ledger","prepare","Example","Lead",url)
        dossier=self.work/"job"; dossier.mkdir()
        names=["posting.md","review.md","answers.md","ats_report.txt","cv.pdf","cv.docx"]
        for name in names:
            (dossier/name).write_text("fixture")
        (dossier/"application.json").write_text(json.dumps({"posting_url":url,"files":names}))
        self.run_cli("careers","dossier",identifier,dossier)
        self.run_cli("ledger","reserve","Example","Lead",url)
        self.run_cli("ledger","check",identifier,status=1)
        (dossier/"cv.pdf").write_text("changed")
        self.run_cli("ledger","check",identifier,"--cv",dossier/"cv.pdf",status=1)
        (dossier/"cv.pdf").write_text("fixture")
        self.run_cli("ledger","check",identifier,"--cv",dossier/"cv.pdf")
