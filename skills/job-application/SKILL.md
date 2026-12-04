---
name: job-application
description: Set up a personal job-search profile for any occupation, screen jobs, tailor ATS-readable resumes to each posting using verified experience, and submit explicitly authorized applications with Claude in Chrome.
---

# Job application

Use the candidate's language in conversation and the employer's requested language in the application. In Claude Code, bundled files are relative to `${CLAUDE_SKILL_DIR}`.

## Identify the candidate and task

Read [candidate.md](references/candidate.md) for setup, profile reuse and privacy. Use only the current candidate's answers and sources they chose for this task. A CV or portfolio is optional. Ask about relevant experience, training or work samples when needed. This workflow applies across occupations, including trades, service, creative, office, technical and regulated jobs.

- **Set up:** Ask the initial questions, summarize the profile, and save it when the user chooses an authorized private workspace. A bare invocation with no task starts here.
- **Search:** Find and shortlist openings. Ask about unclear target work, location or work mode. Search needs neither a CV nor contact details.
- **Prepare:** Tailor a CV and draft answers from the candidate's evidence and the full posting. Read [cv.md](references/cv.md) for production and validation. Search and Prepare only read employer sites.
- **Apply:** Follow [browser.md](references/browser.md) after explicit authorization for this run or an active standing grant. Scope covers named jobs or a batch's target work, mandatory preferences, permitted sites and a maximum number of attempts. Ordinary search preferences cannot authorize submission. Ask for missing scope while continuing preparation within the existing scope.

## First run and application workspace

Use [career-workflow.md](references/career-workflow.md) for the doctor check, employer boards, versioned application dossiers, follow-up, CSV export and optional Gmail reconciliation. It defines how to prepare a CV for a specific application and how to hand off a filled form for manual submission. Keep every workspace candidate-specific. For Gmail requests use the explicit read and approval workflow in that reference.

## Recurring work

Use [automation.md](references/automation.md) to configure independent scan and report schedules, personal Telegram delivery and standing application authorization. For recurring runs, reread the chosen private settings and use the persistent tracker. For search and prepare, follow the selected mode without entering candidate data on employer sites.

## Screen before tailoring

1. Use candidate-provided links or search sources relevant to the industry, geography and language. Prefer official employers, relevant professional and local job boards, and the current full posting. Record company, role, posting URL, requisition ID if available and hard requirements. Queue inaccessible postings and snippets for review.
2. Check mandatory requirements, which may include a licence, shift availability, work authorization, language, certifications or relevant experience. Skip clear mismatches and flag unresolved requirements. Rank using relevant achievements, tasks, training, credentials and optional work samples.
3. Prepare a distinct CV for each suitable job. Before applying, verify readable final files, the evidence behind claims, the official destination, and any issues flagged by the ATS report. Literal term coverage cannot establish eligibility.
4. Return direct links, prepared files, confirmed submissions and reasons for blocked or skipped jobs. Keep evidence, files and tracking in the candidate's authorized private workspace, or hand them back in the session when persistent storage is unavailable.
