"""Reserve a job application before entering data in Chrome."""
import argparse
import json
import sqlite3
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit


def name_key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def url_key(value):
    url = urlsplit(value)
    if url.scheme != "https" or not url.hostname or url.username or url.password:
        raise ValueError("A verified HTTPS posting URL without credentials is required.")
    # Keep query and fragment: some applicant tracking systems put the job ID there.
    return urlunsplit(("https", url.netloc.lower(), url.path.rstrip("/"), url.query, url.fragment))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    reserve = commands.add_parser("reserve")
    reserve.add_argument("company")
    reserve.add_argument("role")
    reserve.add_argument("url")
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
            db.execute("""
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
                    UNIQUE(company_key, role_key)
                )
            """)
            if args.command == "reserve":
                company_key, role_key = name_key(args.company), name_key(args.role)
                if not company_key or not role_key:
                    raise ValueError("Company and role are required.")
                result = db.execute(
                    "INSERT INTO applications(company, role, company_key, role_key, url) VALUES (?, ?, ?, ?, ?)",
                    (args.company, args.role, company_key, role_key, url_key(args.url)),
                ).lastrowid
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
            else:
                db.row_factory = sqlite3.Row
                rows = db.execute(
                    "SELECT id, company, role, url, status, note, updated_at FROM applications ORDER BY id"
                )
                result = [dict(row) for row in rows]
    except sqlite3.IntegrityError:
        print("A matching URL or company and role is already reserved. Check the ledger.", file=sys.stderr)
        return 1
    except (sqlite3.Error, ValueError) as exc:
        print(f"Ledger error: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
