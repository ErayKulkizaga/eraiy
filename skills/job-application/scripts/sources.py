"""Retrieve open postings from candidate-selected public employer boards."""
import argparse
import json
import re
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen

from ledger import url_key


def board_url(source):
    parsed = urlsplit(url_key(source))
    parts = parsed.path.strip("/").split("/")
    if parsed.query or parsed.fragment or len(parts) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]+", parts[0]):
        raise ValueError("Use an employer board URL without a job ID or filters.")
    slug = parts[0]
    if parsed.hostname in {"boards.greenhouse.io", "job-boards.greenhouse.io"}:
        return "greenhouse", slug, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    if parsed.hostname in {"jobs.lever.co", "jobs.eu.lever.co"}:
        region = ".eu" if parsed.hostname == "jobs.eu.lever.co" else ""
        return "lever", slug, f"https://api{region}.lever.co/v0/postings/{slug}?mode=json"
    raise ValueError("Board must be on a supported Greenhouse or Lever hostname.")


def get_json(target):
    with urlopen(target, timeout=20) as response:
        content = response.read(12_000_001)
        if len(content) > 12_000_000:
            raise ValueError("Board response is too large.")
        return json.loads(content)


def fetch(boards):
    result = {"sources": {}, "postings": [], "errors": {}}
    for board in boards:
        source = board["url"]
        try:
            provider, slug, target = board_url(source)
            payload = get_json(target)
            jobs = payload["jobs"] if provider == "greenhouse" else payload
            batch = []
            for job in jobs:
                if provider == "greenhouse":
                    url, role = job["absolute_url"], job["title"]
                    location, description = job["location"]["name"], job.get("content", "")
                    requisition = job.get("requisition_id") or f"{provider}:{slug}:{job['id']}"
                else:
                    url, role = job["hostedUrl"], job["text"]
                    location, description = job["categories"].get("location", ""), job.get("descriptionPlain", "")
                    requisition = f"{provider}:{slug}:{job['id']}"
                batch.append({"source": source, "url": url_key(url), "company": board["company"],
                              "role": role, "location": location, "description": description,
                              "requisition": requisition, "official": True, "state": "review",
                              "reason": "Open posting from employer board. Candidate fit not yet reviewed.",
                              "questions": [], "deadline": None})
            result["sources"][source] = True
            result["postings"].extend(batch)
        except (OSError, ValueError, KeyError, TypeError) as error:
            result["sources"][source] = False
            result["errors"][source] = type(error).__name__
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("company")
    parser.add_argument("board", nargs="+")
    args = parser.parse_args()
    print(json.dumps(fetch([{"url": url, "company": args.company} for url in args.board])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
