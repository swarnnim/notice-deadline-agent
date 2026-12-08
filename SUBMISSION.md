# Homingo Hack Days — dashboard submission package (paste-ready)

Submit from the Hack Days dashboard between 4 Dec and 6 Dec 2026,
11:59 PM IST. Fields below map to the published requirements: public
GitHub repository with README + setup steps (required), short demo
video link (required), deployed link and pitch deck (optional).


---

## Project name

Notice-to-Deadline Agent

## Track

Automation

## Problem statements

B1 — Replace a department, not a task
B3 — The AI on-call engineer

## Tagline (one line)

Every deadline-bearing notice — mail, bill, or web page — becomes one
sorted checklist with the next action, in IST, ready for your calendar.

## Description (short, ~80 words)

Students drown in deadline-bearing notices: SIP reminders, hackathon
mails, bills, IPO refund advices, security warnings. Deadlines hide in
prose, mixed timezones and distractor dates. The Notice-to-Deadline
Agent triages them end-to-end: it extracts each deadline (converting
PT/UTC to IST), classifies the notice, states the next action, flags
low-confidence extractions instead of guessing, and outputs a sorted
checklist as text, JSON and a calendar `.ics` file. Stdlib-only
Python, zero cost, 92/92 tests passing.

## Description (long)

**Problem.** A student juggling hackathons, investments and bills gets
deadline-bearing mail from a dozen senders in a dozen formats: "due
4 Dec 2026", "submissions close 6 Dec 23:59 IST", "credit requests
close 1 Dec 12:00 PM PT", "enrol by 1 December 2026, 00:00 UTC", "your
trial ends in 3 days". The real deadline sits next to distractor dates
(when the bill was generated, when the application was submitted).
Missing one costs real money or a real opportunity. Tracking this by
hand is a part-time job — a department of one.

**What we built.** An agent that replaces that triage function
end-to-end (B1) and runs the on-call loop on personal operations (B3):
detect the time-critical signal, prioritize by urgency, state the fix.

- **Ingest** notices from files, stdin, inline text, or web pages
  fetched through the Olostep API (`--url` mode) for link-only notices.
- **Extract** deadlines across real-world formats — "4 Dec 2026",
  "Dec 4, 2026", ISO, DD/MM/YYYY, dotted and US numeric dates, ranges
  ("4-6 Dec 2026" → the end date), year-less dates, relative dates
  ("in 2 weeks") — scoring each candidate by deadline keywords in its
  own sentence and rejecting metadata dates (generated/submitted/
  received). A notice with only metadata dates reports *no deadline*
  rather than inventing one. Impossible dates (30 Feb) are skipped,
  never fatal. Times are matched within the same sentence, and
  IST/UTC/PT/ET convert to IST with the exact US DST rule — 1 Dec
  12:00 PM PT correctly lands on 2 Dec 01:30 IST.
- **Classify** each notice (investment / bill / hackathon / other),
  attach the concrete next action (set up AutoPay, verify the refund,
  enable 2FA...), compute urgency against today, and label extraction
  confidence (high/medium/low). Multi-deadline notices keep every
  plausible deadline.
- **Output** a sorted checklist (overdue first) as a readable summary,
  machine-readable JSON, and an `.ics` calendar file. `--explain`
  prints the candidate scoring behind every pick, so any deadline can
  be audited.

**Why rules, not an LLM call.** Deterministic extraction is testable:
a 92-assertion suite pins exact expected deadlines, including DST
boundary days, leap days, distractor rejection and the Olostep fetch
layer (request shape, recorded-response replay, no-key fallback, error
paths). Where the rules are unsure, the output says `low confidence —
verify` instead of guessing silently. Stdlib-only Python: zero cost,
runs offline in about two seconds (`./demo.sh`).

**Olostep (Best use of Olostep).** `--url` mode fetches notice pages
through Olostep's `/v1/scrapes` API (markdown + cleanup) so JS-rendered
registrar/hackathon pages triage like pasted text. Live verification,
4 Dec 2026: the Olostep account was created free via Google sign-in,
promo HMNG5KL was redeemed ("5,000 credits added", balance 5,500
credits), and a live Olostep scrape of the Hack Days edition page
returned 200 OK with the submission deadlines in the extracted
content ("Submissions open on Friday, 4 Dec and close on Sunday,
6 Dec 2026, 11:59 PM IST"). The same scrape was also run through
the agent itself (`agent.py --url`, 4 Dec 2026): it returned the
submission deadline 2026-12-06 23:59 IST as the primary triage
item (category hackathon, next action "Finish and submit the
project before the deadline"), with 4 Dec kept in other_deadlines —
saved at `samples/olostep/live-run-2026-12-04.json`. Judging never
depends on a key: a recorded-response replay
(`OLOSTEP_FIXTURE=samples/olostep/recorded_scrape.json`) and a plain
stdlib fallback are built in, and the demo video shows the recorded
replay triaging the Hack Days page — both deadlines survive
(registration 3 Dec primary, submission 6 Dec in other_deadlines),
and the checklist exports to
a calendar file with one event per deadline.

**AI tools used.** Built with AI assistance (code generation and
review); demo narration generated locally with Kokoro TTS. Shipped
code is Python 3.10+ standard library only; Olostep free trial for the
optional fetch.

## GitHub repository (required)

https://github.com/swarnnim/notice-deadline-agent

## Demo video link (required)

https://github.com/swarnnim/notice-deadline-agent/blob/main/demo-video.mp4
(repo-hosted, 2:56, 720p — anyone can watch; verified playing 4 Dec 2026)

## Deployed link (optional)

Not applicable — this is a local CLI agent by design (zero-cost,
offline). Judges can run it in ~2 seconds: `./demo.sh` (see README).

## Pitch deck (optional)

`pitch-deck.pdf` in the repo (4 slides: problem → pipeline → live
checklist output → Olostep + tests). Upload it if the form takes a
file; the README covers the same ground.

## Tech stack (if asked)

Python 3.10+ (standard library only), Olostep web data API (optional
`--url` fetch), Kokoro TTS (demo narration).

## Team

Solo — Swarnnim Agnihotri

---

## Pre-submit checklist (delete before pasting anywhere public)

- [x] `git push` the latest local commits to GitHub — DONE 2 Dec
      (commit 91f419b453; GitHub was stale at 46 tests, now 88).
- [x] Upload `demo-video.mp4` — DONE 4 Dec 2026 v3 re-render
      (92 tests + live Olostep scene; repo-hosted
      as demo-video.mp4 in this repository, checks clean, playback
      verified; the 2 Dec 88-test cut is superseded).
- [x] Run the Olostep live check — DONE 4 Dec 2026: account +
      HMNG5KL redeemed (5,500 credits), live Playground scrape
      200 OK, agent `--url` run returned 2026-12-06 primary
      (samples/olostep/live-run-2026-12-04.json); Olostep
      paragraphs in SUBMISSION.md + README updated with the
      verified live wording. Suite now 92/92 (4 new checks:
      future-primary rule, whole-page classification).
      + README with the verified result.
- [x] Fresh-clone test — DONE 2 Dec: clean clone prints
      "92 passed, 0 failed, 92 total", `./demo.sh` exits 0.
- [x] Submit from the dashboard (team captain submits; solo = you) — DONE 5 Dec 2026 23:04 IST: "Project submitted: Notice-to-Deadline Agent" confirmed at hackathon.homingo.co.in/me/HK26-GVQ2J3#submission; edits allowed until 6 Dec 23:59 IST. Form adaptations: no Track/Problem/Tagline fields — Automation + B1/B3 declared in Summary line 1 (account's registered track "Agents" is locked); Summary condensed to 1838/2000 chars preserving all sections (full verbatim text remains in this file); pitch deck filed as the GitHub pitch-deck.pdf link; Live website left blank (local CLI by design).
      before 6 Dec 2026, 11:59 PM IST. Submissions can be edited
      until the deadline — submit early, then polish.
