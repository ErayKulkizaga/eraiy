# Recurring searches and reports

Use a persistent private candidate folder. Alongside the Markdown candidate profile, save automation.json only after the candidate chooses the settings. Start existing users with mode "search", no standing grant and report channel "off". Candidate profile files, automation.json, the database and scan payloads stay outside Git. Ask only about settings needed for the chosen mode.

```json
{
  "mode": "search",
  "timezone": "Europe/Istanbul",
  "scan": {"cadence": "daily", "time": "09:00", "weekday": 4, "sources": []},
  "gmail": {"enabled": false},
  "report": {
    "channel": "off", "cadence": "weekly", "weekday": 4,
    "time": "18:00", "send_empty": false, "chat_id": ""
  },
  "application": {
    "state": "revoked", "expires_on": "", "source_hosts": [],
    "roles": [], "locations": [], "daily_cap": 0
  }
}
```

Modes are search, prepare and apply. Scan cadence is off, daily or weekly. Report channels are off, chat and telegram. Weekdays run from Monday (0) to Sunday (6). Times use 24-hour local time in the IANA timezone. Ask about scan timing and report timing separately. Confirm the career pages and specialty job boards to revisit, and save their public URLs in scan.sources. For apply mode, summarize exact allowed hostname destinations (including approved ATS hosts), normalized role and location labels, daily maximum and the inclusive expiry date. Populate an active grant only after the candidate explicitly agrees. A candidate may pause or revoke by setting the state to paused or revoked. Restore an active grant only at their explicit request. Use exact location and role labels from the scope and verify they truly match the posting.

## Run and record a search

Register independent tasks in the user's supported scheduler at the selected times only after the user requests recurring execution. In Cowork, use its Scheduled tasks interface when available. A scheduled task starts a separate session. Its prompt must name this skill, its candidate workspace and either the scan or report action. A scan task rereads the profile and automation settings on each run, and exits when scan cadence is off. It follows the current mode and never submits applications when candidate data, permissions, or Chrome are inaccessible. A report task only runs the report command. When a schedule changes, update the existing host task and verify its displayed next run. Pause it at the scheduler when disabled. A runtime without a scheduler supports manual runs. Run both tasks once in that host to establish access to the same private folder and, for applications, Chrome. Cloud scheduling may continue while the computer is asleep, but local files, browser sessions and environment variables can be unavailable. In that case use a compatible local scheduler while the computer and browser are running, or keep the affected task manual.

For each selected source, read the full postings with available browser or search tools. A snippet can identify a lead. Eligibility or publication status requires the official posting. Record each accessible or failed source in sources. For an unverified copy set official to false and state to review. Keep verified closures tied to official pages. Include an explicitly verified closure or expiry in the payload. Absence from one result page or a source failure does not prove closure. Compare roles and locations against the candidate plan. Explain each item's relevant requirements, candidate evidence, and remaining questions. State values are suitable, review, excluded, and closed. Use employer-issued requisition IDs and stable public URLs with known tracking parameters removed. When the same posting lacks a shared ID, merge copies only when they resolve to the same verified canonical URL. Include the candidate-safe findings only, without contact details, private document excerpts or tokenized links.

```json
{
  "sources": {"https://example.org/careers": true},
  "postings": [{
    "source": "https://example.org/careers", "url": "https://example.org/careers/123",
    "requisition": "123", "company": "Example", "role": "Shift Lead", "location": "Ankara",
    "state": "review", "deadline": null,
    "reason": "Stock-count experience meets the requirement. The evening rota is unclear.",
    "questions": ["Evening shift availability"]
  }]
}
```

Use the same applications.sqlite3 for scans and application tracking:

```text
python <skill-dir>/scripts/workflow.py <work>/applications.sqlite3 scan <work>/scan.json
python <skill-dir>/scripts/workflow.py <work>/applications.sqlite3 queue
python <skill-dir>/scripts/workflow.py <work>/applications.sqlite3 preview <work>/automation.json
python <skill-dir>/scripts/workflow.py <work>/applications.sqlite3 report <work>/automation.json
python <skill-dir>/scripts/workflow.py <work>/applications.sqlite3 deliveries
```

Use the queue for follow-up, and verify the live posting again before applying. In prepare mode record a CV draft via the ledger prepare command. In apply mode consult the current grant at reserve and immediately before submit. Report verified receipts or blockers. Record candidate-confirmed post-submission results via ledger outcome with interview, offer, rejected or withdrawn. Use ledger history with the application ID to show the timestamped status changes.

## Personal Telegram bot

Guide the user to create a bot through @BotFather, start a conversation with it and obtain the numeric chat ID through their trusted Bot API environment. Put the token in ERAIY_TELEGRAM_BOT_TOKEN in the environment of the process that actually runs the task. Keep it out of the skill, profile, chat, command arguments and logs. Save only the chat ID in the private automation settings. After the candidate authorizes a test message, run workflow.py with telegram-test and the settings file. Confirm receipt in the intended destination before scheduling. Reports are plain-text summaries. The runner reserves each report period before sending. A network interruption leaves unverified delivery state for manual reconciliation. Confirmed rejections may be retried after correction. For an unverified period, inspect the destination with the user. Use workflow.py <database> delivery-confirm <period> if receipt is confirmed or delivery-retry <period> only when they confirm it never arrived. A missed scheduled run can deliver the latest completed period later.
