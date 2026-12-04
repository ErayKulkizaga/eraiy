---
name: job-application
description: Find and screen job postings for a candidate, tailor ATS-readable PDF and DOCX resumes using their CV, experience and portfolio, and fill or submit authorized applications with Claude in Chrome. Use for job search, job-specific resumes and application tracking.
---

# Job application

Use the candidate's language for the conversation and the employer's requested language for the CV and form. Find the skill assets relative to this file. In Claude Code, the skill directory is `${CLAUDE_SKILL_DIR}`.

## Choose the scope

- **Search** means discover and shortlist. **Prepare** means generate CVs and draft answers. Both are read-only on employer sites.
- **Apply** means use Claude in Chrome to send applications within the user's explicit scope. A request to apply to named jobs or to a bounded batch authorizes those submissions together. For a search-to-apply batch, establish target roles, mandatory preferences, permitted sites or employer career pages and their official ATS destinations, and a maximum number of attempts. Get only the missing information needed to proceed. A preview or ambiguous request does not authorize data entry, uploads or submissions.
- Read [candidate.md](references/candidate.md) for the candidate record and [cv.md](references/cv.md) when producing a CV. Read [browser.md](references/browser.md) before entering candidate data, uploading files or submitting in Chrome.

## Screen the job before tailoring

1. Use the candidate-provided links or search official career pages and permitted job boards with the user's role, seniority, location, language and work-mode filters. Prefer the employer's current full posting and official application link. Capture the role, company, job URL, requisition ID when available, and hard requirements. A search snippet or inaccessible posting is insufficient for automatic submission.
2. Compare mandatory qualifications, work authorization, location and other non-negotiables against candidate facts and preferences. Skip clear mismatches. Queue unresolved hard requirements for review. Rank matches by the strength of relevant candidate evidence, including portfolio work.
3. For each suitable job in scope, create a distinct CV and term report using [cv.md](references/cv.md). Apply only when the build and checks pass and the report has no unresolved required technical terms. A high match count never overrides a mandatory eligibility requirement.
4. For apply mode, follow [browser.md](references/browser.md). Report confirmed submissions, drafts or blockers and skipped jobs. Include direct job links and the CV files for prepared applications. Keep private evidence, draft answers and the tracker in the candidate's working folder, outside the installed skill.
