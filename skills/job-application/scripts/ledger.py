"""Reserve a job application before entering data in Chrome."""
import argparse
import json
import hashlib
import sqlite3
import sys
import unicodedata
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit, urlunsplit


def name_key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def url_key(value):
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("A verified HTTPS posting URL without credentials is required.")
    # Keep query and fragment: some applicant tracking systems put the job ID there.
    return urlunsplit(("https", url.netloc.lower(), url.path.rstrip("/"), url.query, url.fragment))


OUTCOMES = ("interview", "offer", "rejected", "withdrawn")

SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    company_key TEXT NOT NULL,
    role_key TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'pending',
    note TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    requisition TEXT NOT NULL DEFAULT '',
    reserved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    standing INTEGER NOT NULL DEFAULT 0
)
"""


def migrate(db):
    db.execute(SCHEMA)
    if "requisition" not in {col[1] for col in db.execute("PRAGMA table_info(applications)")}:
        db.execute("ALTER TABLE applications RENAME TO applications_old")
        db.execute(SCHEMA)
        db.execute("""INSERT INTO applications(
            id, company, role, company_key, role_key, url, status, note, updated_at, reserved_at
        ) SELECT id, company, role, company_key, role_key, url, status, note, updated_at, updated_at
          FROM applications_old""")
        db.execute("DROP TABLE applications_old")
    columns = {col[1] for col in db.execute("PRAGMA table_info(applications)")}
    if "standing" not in columns:
        db.execute("ALTER TABLE applications ADD COLUMN standing INTEGER NOT NULL DEFAULT 0")
    for column in ("dossier", "artifacts", "next_action", "due_on", "follow_note"):
        if column not in columns:
            db.execute(f"ALTER TABLE applications ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
    db.execute("""CREATE TABLE IF NOT EXISTS gmail_events (
        message_id TEXT PRIMARY KEY, application_id INTEGER NOT NULL REFERENCES applications(id),
        status TEXT NOT NULL, at TEXT NOT NULL
    )""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS application_requisition
                  ON applications(company_key, requisition) WHERE requisition <> ''""")
    db.execute("""CREATE TABLE IF NOT EXISTS application_events (
        application_id INTEGER NOT NULL REFERENCES applications(id),
        status TEXT NOT NULL,
        at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("""INSERT INTO application_events(application_id, status, at)
        SELECT id, status, updated_at FROM applications a
        WHERE NOT EXISTS (SELECT 1 FROM application_events e WHERE e.application_id = a.id)""")


def check_policy(path, url, destination, role, location, db, count_attempts):
    policy = json.loads(path.read_text(encoding="utf-8-sig"))
    grant = policy["application"]
    zone = ZoneInfo(policy["timezone"])
    now = datetime.now(zone)
    if (policy["mode"] != "apply" or grant["state"] != "active"
            or now.date() > datetime.fromisoformat(grant["expires_on"]).date()):
        raise ValueError("Standing application authorization is inactive or expired.")
    allowed = {host.strip().lower() for host in grant["source_hosts"]}
    if any(urlsplit(url_key(address)).hostname not in allowed for address in (url, destination)):
        raise ValueError("Posting or application hostname is outside the authorization.")
    if name_key(role) not in {name_key(item) for item in grant["roles"]}:
        raise ValueError("Role is outside the authorization.")
    if name_key(location) not in {name_key(item) for item in grant["locations"]}:
        raise ValueError("Location is outside the authorization.")
    cap = grant["daily_cap"]
    if type(cap) is not int or cap < 1:
        raise ValueError("A positive daily cap is required.")
    if count_attempts:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        used = db.execute("""SELECT count(*) FROM application_events
            WHERE status = 'submit_attempt' AND CAST(strftime('%s', at) AS INTEGER) BETWEEN ? AND ?""",
            (start, now.timestamp())).fetchone()[0]
        if used >= cap:
            raise ValueError("The daily application cap has been reached.")



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    history = commands.add_parser("history")
    history.add_argument("id", type=int)
    for command in ("reserve", "prepare"):
        posting = commands.add_parser(command)
        for argument in ("company", "role", "url"):
            posting.add_argument(argument)
        posting.add_argument("--requisition", default="")
        posting.add_argument("--distinct-confirmed", action="store_true")
    reserve = commands.choices["reserve"]
    for argument in ("--policy", "--destination", "--location"):
        reserve.add_argument(argument, type=Path if argument == "--policy" else str)
    check = commands.add_parser("check")
    check.add_argument("id", type=int)
    check.add_argument("--policy", type=Path)
    check.add_argument("--destination")
    check.add_argument("--location")
    check.add_argument("--cv", type=Path)
    outcome = commands.add_parser("outcome")
    outcome.add_argument("id", type=int)
    outcome.add_argument("status", choices=OUTCOMES)
    finish = commands.add_parser("finish")
    finish.add_argument("id", type=int)
    finish.add_argument("status", choices=("submitted", "blocked", "unverified"))
    finish.add_argument("note")
    confirm = commands.add_parser("confirm", help="Record a verified receipt for an existing reservation.")
    confirm.add_argument("id", type=int)
    confirm.add_argument("note")
    args = parser.parse_args()

    try:
        with sqlite3.connect(args.database) as db:
            db.execute("BEGIN IMMEDIATE")
            migrate(db)
            if args.command in {"reserve", "prepare"}:
                company_key, role_key = name_key(args.company), name_key(args.role)
                if not company_key or not role_key:
                    raise ValueError("Company and role are required.")
                url = url_key(args.url)
                requisition = name_key(args.requisition)
                if args.command == "reserve" and args.policy:
                    check_policy(args.policy, url, args.destination, args.role, args.location, db, False)
                aliases = [url]
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='posting_urls' AND type='table'").fetchone():
                    aliases += [row[0] for row in db.execute("""SELECT url FROM posting_urls WHERE posting_id =
                        (SELECT posting_id FROM posting_urls WHERE url = ?)""", (url,))]
                placeholders = ", ".join("?" for _ in aliases)
                matches = db.execute(f"""SELECT id,status,requisition FROM applications WHERE url IN ({placeholders})
                       OR (company_key = ? AND requisition = ? AND requisition <> '')""",
                    (*aliases, company_key, requisition)).fetchall()
                if matches:
                    result, status, existing_requisition = matches[0]
                    if (len(matches) != 1 or status != "prepared"
                            or (requisition and existing_requisition not in ("", requisition))):
                        raise ValueError("A matching posting is already reserved or requires reconciliation.")
                    if args.command == "reserve":
                        db.execute("""UPDATE applications SET status = 'pending', reserved_at = CURRENT_TIMESTAMP,
                            updated_at = CURRENT_TIMESTAMP, requisition = ?, standing = ?, url = ?
                            WHERE id = ?""", (requisition or existing_requisition, bool(args.policy), url, result))
                        db.execute("INSERT INTO application_events(application_id,status) VALUES (?, 'pending')", (result,))
                else:
                    if not args.distinct_confirmed and db.execute(
                        """SELECT 1 FROM applications WHERE company_key = ? AND role_key = ?
                           AND (requisition = '' OR ? = '')""", (company_key, role_key, requisition)
                    ).fetchone():
                        raise ValueError("Matching company and role require review. Verify a distinct posting before proceeding.")
                    status = "prepared" if args.command == "prepare" else "pending"
                    result = db.execute(
                        """INSERT INTO applications(company, role, company_key, role_key, url, requisition, status, standing)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                        (args.company, args.role, company_key, role_key, url, requisition, status,
                         args.command == "reserve" and bool(args.policy)),
                    ).lastrowid
                    db.execute("INSERT INTO application_events(application_id,status) VALUES (?,?)", (result, status))
            elif args.command == "check":
                row = db.execute("SELECT url, role, standing, dossier, artifacts FROM applications WHERE id = ? AND status = 'pending'",
                                 (args.id,)).fetchone()
                if not row:
                    raise ValueError("No pending reservation.")
                if row[2] and not args.policy:
                    raise ValueError("The standing policy is required for this reservation.")
                if row[3]:
                    if args.cv is None:
                        raise ValueError("The dossier CV is required for final submission.")
                    target = args.cv.resolve()
                    dossier = (args.database.resolve().parent / row[3]).resolve()
                    if (target.parent != dossier or target.suffix.lower() not in {".pdf", ".docx"}
                            or json.loads(row[4]).get(target.name) != hashlib.sha256(target.read_bytes()).hexdigest()):
                        raise ValueError("The CV does not match the verified dossier version.")
                if db.execute("""SELECT 1 FROM application_events
                    WHERE application_id = ? AND status = 'submit_attempt'""", (args.id,)).fetchone():
                    raise ValueError("The final submission was already authorized for this reservation. Reconcile the result.")
                if args.policy:
                    check_policy(args.policy, row[0], args.destination, row[1], args.location, db, True)
                db.execute("INSERT INTO application_events(application_id,status) VALUES (?, 'submit_attempt')", (args.id,))
                result = args.id
            elif args.command == "outcome":
                changed = db.execute("""UPDATE applications SET status = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ? AND status IN ('submitted', 'interview', 'offer', 'rejected', 'withdrawn')
                    AND status <> ?""", (args.status, args.id, args.status))
                if changed.rowcount != 1:
                    raise ValueError("Outcome requires a previously confirmed application and a new status.")
                db.execute("INSERT INTO application_events(application_id,status) VALUES (?,?)", (args.id,args.status))
                result = args.id
            elif args.command in {"finish", "confirm"}:
                if not args.note.strip():
                    raise ValueError("A short confirmation or blocker is required.")
                if args.command == "finish":
                    changed = db.execute(
                        """UPDATE applications SET status = ?, note = ?, updated_at = CURRENT_TIMESTAMP
                           WHERE id = ? AND status = 'pending'""",
                        (args.status, args.note, args.id),
                    )
                else:
                    changed = db.execute(
                        """UPDATE applications SET status = 'submitted', note = ?, updated_at = CURRENT_TIMESTAMP
                           WHERE id = ? AND status IN ('pending', 'blocked', 'unverified')""",
                        (args.note, args.id),
                    )
                if changed.rowcount != 1:
                    raise ValueError("Reservation does not exist or has already been recorded.")
                result = args.id
                status = args.status if args.command == "finish" else "submitted"
                db.execute("INSERT INTO application_events(application_id,status) VALUES (?,?)", (result,status))
            elif args.command == "history":
                db.row_factory = sqlite3.Row
                rows = db.execute("SELECT status,at FROM application_events WHERE application_id = ? ORDER BY rowid",
                                  (args.id,))
                result = [dict(row) for row in rows]
            else:
                db.row_factory = sqlite3.Row
                rows = db.execute(
                    "SELECT id, company, role, url, requisition, status, note, updated_at FROM applications ORDER BY id"
                )
                result = [dict(row) for row in rows]
    except sqlite3.IntegrityError:
        print("A matching posting URL or requisition is already reserved. Check the ledger.", file=sys.stderr)
        return 1
    except (sqlite3.Error, ValueError, OSError, KeyError, AttributeError, TypeError) as exc:
        print(f"Ledger error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
