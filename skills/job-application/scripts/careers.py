"""Private candidate setup checks, application dossiers and follow-up tracking."""
import argparse
from contextlib import closing
import csv
from datetime import date, datetime, timezone
import hashlib
from importlib import import_module
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ledger import migrate, url_key


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def doctor(folder, zone, telegram=False, gmail=False):
    checks = {}
    checks["python"] = "ready" if sys.version_info >= (3, 10) else "Install Python 3.10 or later."
    try:
        ZoneInfo(zone)
        checks["timezone"] = "ready"
    except (ValueError, ZoneInfoNotFoundError):
        checks["timezone"] = "Use a valid IANA timezone and install tzdata if needed."
    checks["dependencies"] = {}
    for module in ("docx", "reportlab", "pypdf"):
        try:
            import_module(module)
            checks["dependencies"][module] = "ready"
        except ImportError:
            checks["dependencies"][module] = "Install the packaged Python requirements."
    checks["workspace"] = checks["sample_cv"] = "not verified"
    try:
        with TemporaryDirectory(dir=folder) as temp:
            checks["workspace"] = "ready"
            if all(state == "ready" for state in checks["dependencies"].values()):
                try:
                    import_module("cv_package").build(
                        {"file_stem": "Doctor_Test", "name": "Example Candidate", "title": "Retail Assistant",
                         "contact": [], "sections": [{"heading": "Experience", "text": "Weekly stock counts"}]},
                        [{"term": "stock counts", "priority": "required", "evidence": "Synthetic fixture"}],
                        Path(temp) / "example",
                    )
                    checks["sample_cv"] = "ready"
                except (OSError, ValueError, RuntimeError) as error:
                    checks["sample_cv"] = f"CV check failed ({type(error).__name__}). Check PDF fonts."
    except OSError:
        checks["workspace"] = "Choose an existing writable private folder."
    checks["chrome"] = "Verify extension, approved destination and file upload in the Claude session."
    checks["scheduler"] = "Verify the host can run a scheduled task with the same private workspace."
    if telegram:
        checks["telegram"] = ("Token configured. Verify with an approved test message."
                              if os.getenv("ERAIY_TELEGRAM_BOT_TOKEN") else "Set the token in the task runner.")
    if gmail:
        checks["gmail"] = "Verify read access in the Claude session on the candidate-approved mailbox."
    checks["modes"] = {
        "search": "ready" if checks["workspace"] == "ready" else "workspace needed",
        "prepare": "ready" if checks["sample_cv"] == "ready" else "sample CV check needed",
        "apply": "requires host and candidate authorization checks",
    }
    return checks


def row_for(db, identifier):
    row = db.execute("SELECT * FROM applications WHERE id=?", (identifier,)).fetchone()
    if row is None:
        raise ValueError("Application ID was not found.")
    return row


def attach_dossier(db, work, identifier, path):
    row = row_for(db, identifier)
    if row["status"] != "prepared":
        raise ValueError("Attach the application artifacts while the application is prepared.")
    dossier = path.resolve()
    if not dossier.is_relative_to(work) or not dossier.is_dir():
        raise ValueError("Use a dossier directory inside the private workspace.")
    metadata = dossier / "application.json"
    if not metadata.resolve().is_relative_to(dossier):
        raise ValueError("Dossier metadata must be inside the dossier.")
    version = load(metadata)
    if url_key(version["posting_url"]) != row["url"]:
        raise ValueError("Dossier posting URL does not match the application.")
    required = {"posting.md", "review.md", "answers.md", "ats_report.txt"}
    names = set(version["files"])
    if any(Path(name).name != name or "/" in name or "\\" in name for name in names):
        raise ValueError("Dossier file names must be relative file names.")
    if not required <= names or not all(sum(n.endswith(ext) for n in names) == 1 for ext in (".pdf", ".docx")):
        raise ValueError("Include the posting, review, answers, ATS report, one PDF and one DOCX.")
    files = [dossier / name for name in sorted(names)]
    if not all(item.is_file() and item.resolve().is_relative_to(dossier) for item in files):
        raise ValueError("All dossier files must exist inside the dossier.")
    manifest = {item.name: hashlib.sha256(item.read_bytes()).hexdigest() for item in files}
    db.execute("UPDATE applications SET dossier=?, artifacts=? WHERE id=?",
               (dossier.relative_to(work).as_posix(), json.dumps(manifest), identifier))
    return manifest


def tracker(db, today):
    records = []
    for row in db.execute("""SELECT id,company,role,url,status,note,updated_at,dossier,next_action,due_on,follow_note
                           FROM applications ORDER BY id DESC"""):
        item = dict(row)
        live = item["status"] not in {"rejected", "withdrawn", "offer"}
        item["overdue"] = bool(live and item["due_on"] and item["due_on"] < today.isoformat())
        item["waiting"] = item["status"] in {"submitted", "pending", "unverified"}
        item["upcoming_interview"] = bool(item["status"] == "interview" and item["due_on"] >= today.isoformat())
        records.append(item)
    return records


def commit_mail(db, proposed):
    event = proposed["event"]
    if event not in {"submitted", "interview", "rejected"}:
        raise ValueError("Supported Gmail outcomes are submitted, interview and rejected.")
    identifier = proposed["application_id"]
    if type(identifier) is not int or not isinstance(proposed["message_id"], str) or not proposed["message_id"].strip():
        raise ValueError("A unique mailbox message ID and confirmed application ID are required.")
    at = datetime.fromisoformat(proposed["at"])
    if at.tzinfo is None:
        raise ValueError("Message time must include a timezone.")
    at = at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    if at > datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"):
        raise ValueError("Message time is in the future.")
    row = row_for(db, identifier)
    if row["status"] == "prepared":
        raise ValueError("A prepared draft has no reserved application to reconcile.")
    saved = db.execute("INSERT OR IGNORE INTO gmail_events VALUES (?,?,?,?)",
                       (proposed["message_id"], identifier, event, at))
    if not saved.rowcount:
        return {"duplicate": True}
    db.execute("INSERT INTO application_events(application_id,status,at) VALUES (?,?,?)", (identifier, event, at))
    latest = db.execute("""SELECT status FROM application_events
        WHERE application_id=? AND status IN ('submitted','interview','offer','rejected','withdrawn')
        ORDER BY at DESC, rowid DESC LIMIT 1""", (identifier,)).fetchone()[0]
    if event == "submitted" and row["status"] in {"interview", "offer", "rejected", "withdrawn"}:
        latest = row["status"]
    db.execute("UPDATE applications SET status=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (latest, identifier))
    return {"duplicate": False, "status": latest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    health = subs.add_parser("doctor")
    health.add_argument("workspace", type=Path)
    health.add_argument("--timezone", default="UTC")
    health.add_argument("--telegram", action="store_true")
    health.add_argument("--gmail", action="store_true")
    for name in ("dossier", "tracker", "followup", "export-csv", "gmail-apply"):
        sub = subs.add_parser(name)
        sub.add_argument("database", type=Path)
        if name in {"dossier", "followup"}:
            sub.add_argument("id", type=int)
        if name in {"dossier", "export-csv", "gmail-apply"}:
            sub.add_argument("path", type=Path)
        if name == "gmail-apply":
            sub.add_argument("--settings", required=True, type=Path)
            sub.add_argument("--approved", required=True, action="store_true")
        if name in {"tracker", "export-csv"}:
            sub.add_argument("--timezone", default="UTC")
        if name == "followup":
            sub.add_argument("--due", required=True)
            sub.add_argument("--action", default="")
            sub.add_argument("--note", default="")
    args = parser.parse_args()
    if args.command == "doctor":
        print(json.dumps(doctor(args.workspace, args.timezone, args.telegram, args.gmail)))
        return 0
    try:
        work = args.database.resolve().parent
        with closing(sqlite3.connect(args.database)) as db, db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            migrate(db)
            if args.command == "dossier":
                result = attach_dossier(db, work, args.id, args.path)
            elif args.command == "followup":
                due = date.fromisoformat(args.due).isoformat() if args.due else ""
                row_for(db, args.id)
                db.execute("UPDATE applications SET next_action=?,due_on=?,follow_note=? WHERE id=?",
                           (args.action, due, args.note, args.id))
                result = args.id
            elif args.command == "gmail-apply":
                if args.settings.resolve().parent != work or not args.path.resolve().is_relative_to(work):
                    raise ValueError("Gmail settings and approved events must be in the same private workspace.")
                if load(args.settings).get("gmail", {}).get("enabled") is not True:
                    raise ValueError("Gmail is disabled for this workspace.")
                result = [commit_mail(db, event) for event in load(args.path)]
            else:
                result = tracker(db, datetime.now(ZoneInfo(args.timezone)).date())
                if args.command == "export-csv":
                    output = args.path.resolve()
                    if not output.is_relative_to(work):
                        raise ValueError("Export inside the private workspace.")
                    with output.open("x", encoding="utf-8-sig", newline="") as handle:
                        fields = list(result[0]) if result else ["id", "company", "role", "url", "status",
                                  "note", "updated_at", "dossier", "next_action", "due_on", "follow_note",
                                  "overdue", "waiting", "upcoming_interview"]
                        writer = csv.DictWriter(handle, fieldnames=fields)
                        writer.writeheader()
                        for item in result:
                            writer.writerow({key: ("'" + value if isinstance(value, str)
                                             and (value.lstrip().startswith(("=", "+", "-", "@"))
                                                  or value.startswith(("\t", "\r", "\n"))) else value)
                                             for key, value in item.items()})
                    result = str(output)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        print(f"Career workflow error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
