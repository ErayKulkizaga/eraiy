"""Record verified job searches and deliver scheduled candidate summaries."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from ledger import migrate, name_key, url_key


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def setup(db):
    migrate(db)
    db.execute("""CREATE TABLE IF NOT EXISTS postings (
        id INTEGER PRIMARY KEY, company_key TEXT NOT NULL, requisition TEXT NOT NULL,
        details TEXT NOT NULL, first_seen TEXT NOT NULL, changed TEXT NOT NULL,
        last_seen TEXT NOT NULL
    )""")
    db.execute("""CREATE UNIQUE INDEX IF NOT EXISTS posting_requisition
        ON postings(company_key, requisition) WHERE requisition <> ''""")
    db.execute("""CREATE TABLE IF NOT EXISTS posting_urls (
        url TEXT PRIMARY KEY, posting_id INTEGER NOT NULL REFERENCES postings(id)
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS scan_failures (
        source TEXT PRIMARY KEY, at TEXT NOT NULL
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS report_start (cadence TEXT PRIMARY KEY, day TEXT NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS deliveries (
        period TEXT PRIMARY KEY, status TEXT NOT NULL
    )""")


def record_scan(db, data):
    now = datetime.now().astimezone().isoformat()
    counts = Counter()
    for source, available in data["sources"].items():
        if type(available) is not bool:
            raise ValueError("Each source needs a true or false availability value.")
        source = url_key(source)
        if available:
            db.execute("DELETE FROM scan_failures WHERE source = ?", (source,))
        else:
            db.execute("INSERT OR REPLACE INTO scan_failures VALUES (?,?)", (source, now))
    for posting in data["postings"]:
        fields = ("company", "role", "location", "url", "source", "state", "reason", "questions", "deadline")
        item = {field: posting[field] for field in fields}
        source = posting["source"]
        if data["sources"].get(source) is not True:
            raise ValueError("Postings must come from a successfully checked source.")
        item["url"], item["source"] = url_key(posting["url"]), url_key(source)
        if item["deadline"]:
            item["deadline"] = date.fromisoformat(item["deadline"]).isoformat()
        if item["state"] not in {"suitable", "review", "excluded", "closed"}:
            raise ValueError("Invalid posting state.")
        if not isinstance(item["questions"], list) or any(not isinstance(q, str) for q in item["questions"]):
            raise ValueError("Questions must be a list of strings.")
        company = name_key(item["company"])
        if not company or not name_key(item["role"]):
            raise ValueError("Company and role are required.")
        requisition = name_key(posting.get("requisition", ""))
        rows = db.execute("""SELECT p.* FROM postings p
            WHERE (p.company_key = ? AND p.requisition = ? AND p.requisition <> '')
            OR p.id = (SELECT posting_id FROM posting_urls WHERE url = ?)""",
            (company, requisition, item["url"])).fetchall()
        if len(rows) > 1 or (rows and requisition and rows[0]["requisition"] not in ("", requisition)):
            raise ValueError("Conflicting posting identities require review.")
        official = posting.get("official", True)
        if type(official) is not bool:
            raise ValueError("Official must be true or false.")
        item["verified"] = official and item["state"] != "closed"
        if not official and item["state"] != "closed":
            item["state"] = "review"
        if rows:
            row = rows[0]
            previous = json.loads(row["details"])
            item["discovery_source"] = previous.get("discovery_source", previous["source"])
            if not official:
                item["url"], item["source"] = previous["url"], previous["source"]
                if previous["state"] == "closed":
                    item["state"] = "closed"
            changed = item != previous
            identifier = row["id"]
            db.execute("""UPDATE postings SET details = ?, last_seen = ?, changed = ?, requisition = ?
                WHERE id = ?""", (json.dumps(item), now, now if changed else row["changed"],
                                  requisition or row["requisition"], identifier))
            counts["changed" if changed else "unchanged"] += 1
        else:
            item["discovery_source"] = item["source"]
            identifier = db.execute("""INSERT INTO postings(company_key,requisition,details,first_seen,changed,last_seen)
                VALUES (?,?,?,?,?,?)""", (company, requisition, json.dumps(item), now, now, now)).lastrowid
            counts["new"] += 1
        db.execute("INSERT OR IGNORE INTO posting_urls VALUES (?,?)", (url_key(posting["url"]), identifier))
    return dict(counts)


def report(db, start, end, today, weekly):
    postings = []
    questions = Counter()
    sources = {}
    for row in db.execute("SELECT * FROM postings"):
        item = json.loads(row["details"])
        source = urlsplit(item.get("discovery_source", item["source"])).netloc
        for alias in db.execute("SELECT url FROM posting_urls WHERE posting_id = ?", (row["id"],)):
            sources[alias["url"]] = source
        if item["state"] == "closed" or (item["deadline"] and date.fromisoformat(item["deadline"]) < today):
            continue
        changed = start <= datetime.fromisoformat(row["changed"]) < end
        approaching = item["deadline"] and date.fromisoformat(item["deadline"]) <= today + timedelta(days=7)
        if weekly and changed:
            questions.update(item["questions"])
        if (changed or approaching) and item["state"] in {"suitable", "review"}:
            label = "Yeni" if start <= datetime.fromisoformat(row["first_seen"]) < end else "Takip"
            lines = [f"{label} | {item['company']} · {item['role']}", item["url"], item["reason"]]
            if item["deadline"]:
                lines.append(f"Son tarih {item['deadline']}")
            if item["questions"]:
                lines.append("Açık sorular: " + " / ".join(item["questions"]))
            postings.append((item["deadline"] or "9999-12-31", "\n".join(lines)))
    counts = Counter()
    for row in db.execute("""SELECT a.id,a.role,a.url,e.status FROM application_events e
        JOIN applications a ON a.id = e.application_id
        WHERE CAST(strftime('%s', e.at) AS INTEGER) >= ? AND CAST(strftime('%s', e.at) AS INTEGER) < ?""", (start.timestamp(), end.timestamp())):
        if row["status"] in {"prepared", "pending", "submitted", "interview", "offer", "rejected", "withdrawn", "unverified", "blocked"}:
            status = {"prepared": "CV hazır", "pending": "Deneme", "submitted": "Gönderim teyidi", "interview": "Görüşme",
                      "offer": "Teklif", "rejected": "Ret", "withdrawn": "Geri çekilen",
                      "unverified": "Teyit bekliyor", "blocked": "Engel"}[row["status"]]
            source = sources.get(row["url"], urlsplit(row["url"]).netloc)
            counts[(source, row["role"], status, row["id"])] += 1
    grouped = Counter((source, role, status) for source, role, status, _ in counts)
    failures = [row["source"] for row in db.execute("SELECT source FROM scan_failures ORDER BY source")]
    body = [line for _, line in sorted(postings)[:12]]
    if len(postings) > 12:
        body.append(f"{len(postings) - 12} ilan daha çalışma klasöründeki takipte.")
    body.extend(f"{source} · {role} · {status} {total}" for (source, role, status), total in sorted(grouped.items()))
    if weekly and questions:
        body.extend(f"Sık açık kalan koşul ({total}): {question}" for question, total in questions.most_common(5))
    body.extend(f"Taranamadı: {source}" for source in failures)
    if not body:
        return ""
    return ("Haftalık" if weekly else "Günlük") + f" iş arama özeti · {today.isoformat()}\n\n" + "\n\n".join(body)


def queue(db, today):
    active = []
    failures = {row[0] for row in db.execute("SELECT source FROM scan_failures")}
    for row in db.execute("SELECT * FROM postings"):
        item = dict(json.loads(row["details"]), requisition=row["requisition"])
        if item["state"] not in {"suitable", "review"} or (item["deadline"] and item["deadline"] < today.isoformat()):
            continue
        matches = db.execute("""SELECT a.id,a.status FROM applications a WHERE
            (a.company_key = ? AND a.requisition = ? AND a.requisition <> '') OR
            a.url IN (SELECT url FROM posting_urls WHERE posting_id = ?)""",
            (row["company_key"], row["requisition"], row["id"])).fetchall()
        if any(match["status"] in {"submitted", "interview", "offer", "rejected", "withdrawn"} for match in matches):
            continue
        unresolved = [match["id"] for match in matches if match["status"] != "prepared"]
        if unresolved or not item.get("verified", True) or item["source"] in failures:
            item["state"] = "review"
        if unresolved:
            item["review_application_ids"] = unresolved
        active.append(item)
    return active


def telegram(chat, message):
    token = os.environ.get("ERAIY_TELEGRAM_BOT_TOKEN", "")
    if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"-?\d+", str(chat)):
        raise ValueError("Set the Telegram token in the runner environment and use a numeric chat ID.")
    request = Request(f"https://api.telegram.org/bot{token}/sendMessage",
                      json.dumps({"chat_id": chat, "text": message[:3900],
                                  "link_preview_options": {"is_disabled": True}}).encode(),
                      {"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=20) as response:
            if json.load(response).get("ok") is True:
                return True
    except HTTPError as error:
        if 400 <= error.code < 500:
            return False
        raise RuntimeError("Telegram delivery unverified.") from None
    except (OSError, ValueError):
        raise RuntimeError("Telegram delivery unverified.") from None
    raise RuntimeError("Telegram delivery unverified.")


def period(settings, now):
    cadence = settings["cadence"]
    hour, minute = (int(part) for part in settings["time"].split(":"))
    end = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if cadence == "weekly":
        day = settings["weekday"]
        if type(day) is not int or not 0 <= day <= 6:
            raise ValueError("Weekly report weekday must be 0 through 6.")
        end -= timedelta(days=(end.weekday() - day) % 7)
    elif cadence != "daily":
        raise ValueError("Report cadence must be daily or weekly.")
    length = timedelta(days=7 if cadence == "weekly" else 1)
    if end > now:
        end -= length
    return cadence, end - length, end


def run_report(db, policy, preview=False):
    settings = policy["report"]
    channel = settings["channel"]
    if channel not in {"off", "chat", "telegram"}:
        raise ValueError("Invalid report channel.")
    if channel == "off":
        return "Reports are disabled."
    now = datetime.now(ZoneInfo(policy["timezone"]))
    cadence, start, end = period(settings, now)
    key = f"{cadence}:{end.date().isoformat()}"
    step = (end.date() - start.date()).days
    if not preview:
        db.execute("INSERT OR IGNORE INTO report_start VALUES (?,?)", (cadence, end.date().isoformat()))
        retry = db.execute("SELECT period FROM deliveries WHERE status='retry' AND period LIKE ? ORDER BY period LIMIT 1",
                           (cadence + ":%",)).fetchone()
        if retry:
            key = retry[0]
            end = datetime.combine(date.fromisoformat(key.split(":", 1)[1]), end.timetz())
            start = end - timedelta(days=step)
    message = report(db, start, end, end.date(), cadence == "weekly")
    if preview:
        return message or "No activity in this period."
    delivered = db.execute("SELECT status FROM deliveries WHERE period = ?", (key,)).fetchone()
    if delivered and delivered[0] != "retry":
        return "Report already recorded. Check delivery status before retrying."
    previous = db.execute("SELECT max(period) FROM deliveries WHERE period LIKE ? AND period < ?",
                          (cadence + ":%", key)).fetchone()[0]
    baseline = db.execute("SELECT day FROM report_start WHERE cadence=?", (cadence,)).fetchone()[0]
    missed = max(0, (end.date() - date.fromisoformat(previous[-10:] if previous else baseline)).days // step
                 - bool(previous))
    if not message and not settings["send_empty"] and not delivered and not missed:
        db.execute("INSERT INTO deliveries VALUES (?, 'empty')", (key,))
        return "No activity in this period."
    message = message or f"\u0130\u015f arama \u00f6zeti \u00b7 {end.date().isoformat()}\nBu d\u00f6nemde yeni hareket yok."
    if missed:
        message = f"\u00d6nceki {missed} rapor d\u00f6nemi ka\u00e7\u0131r\u0131ld\u0131.\n\n" + message
    if delivered:
        db.execute("DELETE FROM deliveries WHERE period = ?", (key,))
    if channel == "chat":
        # The host displays this output as its scheduled task result.
        db.execute("INSERT INTO deliveries VALUES (?, 'generated')", (key,))
        return message
    db.execute("INSERT INTO deliveries VALUES (?, 'unverified')", (key,))
    db.commit()
    try:
        accepted = telegram(settings["chat_id"], message)
    except ValueError:
        db.execute("DELETE FROM deliveries WHERE period = ?", (key,))
        db.commit()
        raise
    if not accepted:
        db.execute("DELETE FROM deliveries WHERE period = ?", (key,))
        db.commit()
        raise RuntimeError("Telegram rejected the report. Check the bot and retry.")
    db.execute("UPDATE deliveries SET status = 'delivered' WHERE period = ?", (key,))
    return "Report delivered."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("command", choices=("scan", "queue", "preview", "report", "telegram-test", "deliveries", "delivery-confirm", "delivery-retry"))
    parser.add_argument("input", type=Path, nargs="?")
    args = parser.parse_args()
    try:
        with sqlite3.connect(args.database) as db:
            db.row_factory = sqlite3.Row
            db.execute("BEGIN IMMEDIATE")
            setup(db)
            if args.command == "scan":
                print(json.dumps(record_scan(db, read_json(args.input))))
            elif args.command == "queue":
                print(json.dumps(queue(db, date.today())))
            elif args.command in {"delivery-confirm", "delivery-retry"}:
                state = "delivered" if args.command == "delivery-confirm" else "retry"
                if db.execute("UPDATE deliveries SET status=? WHERE period=? AND status='unverified'",
                              (state, str(args.input))).rowcount != 1:
                    raise ValueError("An unverified delivery period is required.")
            elif args.command == "deliveries":
                print(json.dumps([dict(row) for row in db.execute("SELECT * FROM deliveries ORDER BY period")]))
            elif args.command == "telegram-test":
                settings = read_json(args.input)["report"]
                if settings["channel"] != "telegram" or not telegram(settings["chat_id"], "erAIy Careers bağlantı testi"):
                    raise ValueError("Telegram test was rejected or disabled.")
                print("Telegram test delivered.")
            else:
                print(run_report(db, read_json(args.input), args.command == "preview"))
    except (AttributeError, KeyError, TypeError, ValueError, OSError, sqlite3.Error, RuntimeError) as error:
        print(f"Workflow error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
